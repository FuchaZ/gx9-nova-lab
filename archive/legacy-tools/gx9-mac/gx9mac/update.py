# -*- coding: utf-8 -*-
"""自动更新：检查 GitHub 最新 Release，下载并校验运行卡载荷（GX9LDR.BIN / NOVAUI.BIN）。

只更新运行卡载荷；不替换应用本身，也不下载 102 MB 引导固件。
更新格式与 gx9-win 完全一致（<更新目录>/payload/*.BIN + active.txt），同一分享包下可共用。
"""

from __future__ import annotations

import json
import re
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import assets, consts
from .fsutil import ToolError, ensure_dir, equals_hash, format_size, sha256_bytes, short_hash

API_LATEST = "https://api.github.com/repos/FuchaZ/gx9-nova-lab/releases/latest"
REPO_URL = "https://github.com/FuchaZ/gx9-nova-lab"
USER_AGENT = "NovaGx9Assistant/" + consts.APP_VERSION + " (+" + REPO_URL + ")"


def _ssl_context():
    """优先用 certifi 的 CA 证书（python.org macOS 版默认可能没有安装证书）。"""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa: BLE001
        return ssl.create_default_context()


def _http_get(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            return resp.read()
    except urllib.error.HTTPError as ex:
        raise ToolError("GitHub 返回 HTTP %s：%s" % (ex.code, ex.reason))
    except urllib.error.URLError as ex:
        raise ToolError("网络连接失败：%s" % (ex.reason,))


def _http_download(url: str, progress=None, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            chunks = []
            done = 0
            while True:
                buf = resp.read(65536)
                if not buf:
                    break
                chunks.append(buf)
                done += len(buf)
                if progress and total > 0:
                    progress(min(99, int(done * 100 / total)))
            if progress:
                progress(100)
            return b"".join(chunks)
    except urllib.error.HTTPError as ex:
        raise ToolError("下载失败 HTTP %s：%s" % (ex.code, ex.reason))
    except urllib.error.URLError as ex:
        raise ToolError("下载失败：%s" % (ex.reason,))


def _asset_from_json(a: dict) -> dict:
    digest = str(a.get("digest") or "")
    sha = digest[7:].strip().lower() if digest.lower().startswith("sha256:") else ""
    return {
        "name": str(a.get("name") or ""),
        "size": int(a.get("size") or 0),
        "url": str(a.get("browser_download_url") or ""),
        "sha": sha,
    }


def find_asset(rel: dict, name: str):
    for a in rel.get("assets", []):
        if a["name"].lower() == name.lower():
            return a
    return None


def check_latest() -> dict:
    raw = _http_get(API_LATEST)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as ex:
        raise ToolError("GitHub 返回的数据无法解析：%s" % ex)
    rel = {
        "tag": str(data.get("tag_name") or ""),
        "name": str(data.get("name") or ""),
        "html_url": str(data.get("html_url") or ""),
        "published_at": str(data.get("published_at") or ""),
        "assets": [_asset_from_json(a) for a in (data.get("assets") or []) if isinstance(a, dict)],
    }
    if not rel["tag"]:
        raise ToolError("GitHub 返回的数据里没有 release 标签，请稍后重试。")
    return rel


def parse_sum_file(sums_text: str, name: str) -> str:
    for raw in (sums_text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        idx = line.find(" *")
        if idx < 0:
            idx = line.find("  ")
        if idx <= 0:
            continue
        hash_s = line[:idx].strip()
        file_s = line[idx + (1 if line[idx] == "*" else 2):].strip()
        if file_s.startswith("./"):
            file_s = file_s[2:]
        if file_s.lower() == name.lower() and len(hash_s) == 64 and all(c in "0123456789abcdefABCDEF" for c in hash_s):
            return hash_s.lower()
    return ""


def _expected_sha(rel: dict, asset: dict, sums_text: str) -> str:
    if asset.get("sha") and len(asset["sha"]) == 64:
        return asset["sha"].lower()
    return parse_sum_file(sums_text, asset["name"])


def _tag_version(tag: str):
    if not tag:
        return None
    m = re.search(r"[vV](\d+(?:\.\d+)*)", str(tag))
    if not m:
        return None
    try:
        return tuple(int(x) for x in m.group(1).split("."))
    except ValueError:
        return None


def _version_cmp(a, b) -> int:
    n = max(len(a), len(b))
    for i in range(n):
        x = a[i] if i < len(a) else 0
        y = b[i] if i < len(b) else 0
        if x != y:
            return -1 if x < y else 1
    return 0


def is_update_available(rel: dict) -> tuple[bool, str]:
    ldr = find_asset(rel, consts.LDR_NAME)
    ui = find_asset(rel, consts.UI_NAME)
    if ldr is None or ui is None:
        return False, "最新 Release 里没有同时找到 GX9LDR.BIN 和 NOVAUI.BIN，无法自动更新运行文件。"
    cur_ldr = assets.get_ldr_info()
    cur_ui = assets.get_ui_info()
    rel_v = _tag_version(rel.get("tag", ""))
    cur_v = _tag_version(cur_ldr.tag or cur_ui.tag)
    if rel_v is not None and cur_v is not None and _version_cmp(rel_v, cur_v) <= 0:
        return False, "当前运行文件已是最新标签 %s（%s），无需更新。" % (cur_ldr.tag, cur_ldr.source)
    ldr_known = bool(ldr.get("sha"))
    ui_known = bool(ui.get("sha"))
    different = False
    if ldr_known and not equals_hash(cur_ldr.sha, ldr["sha"]):
        different = True
    if ui_known and not equals_hash(cur_ui.sha, ui["sha"]):
        different = True
    if not ldr_known and not ui_known and rel.get("tag") not in (cur_ldr.tag, cur_ui.tag):
        different = True
    if not different:
        return False, "当前运行文件已经是 %s 的最新载荷（%s）。" % (rel.get("tag", ""), cur_ldr.source)
    return True, "发现新版本 %s：%s" % (rel.get("tag", ""), rel.get("name", ""))


def download_payload(rel: dict, status=None) -> str:
    ldr = find_asset(rel, consts.LDR_NAME)
    ui = find_asset(rel, consts.UI_NAME)
    if ldr is None or ui is None:
        raise ToolError("Release 里没有同时找到 GX9LDR.BIN 和 NOVAUI.BIN，无法自动更新。")
    sums_text = ""
    if not ldr.get("sha") or not ui.get("sha"):
        sums_asset = find_asset(rel, "SHA256SUMS.txt")
        if sums_asset is None:
            raise ToolError("Release 没有提供资产校验值（digest 或 SHA256SUMS.txt），拒绝自动更新。")
        if status:
            status("读取 SHA256SUMS.txt …")
        sums_text = _http_download(sums_asset["url"]).decode("utf-8", errors="replace")
    ldr_sha = _expected_sha(rel, ldr, sums_text)
    ui_sha = _expected_sha(rel, ui, sums_text)
    if len(ldr_sha) != 64 or len(ui_sha) != 64:
        raise ToolError("无法取得最新载荷的 SHA-256 校验值，已停止自动更新。")

    if status:
        status("下载 GX9LDR.BIN …")
    ldr_data = _http_download(ldr["url"])
    if not equals_hash(sha256_bytes(ldr_data), ldr_sha):
        raise ToolError("GX9LDR.BIN 下载后 SHA-256 与 Release 不一致，已拒绝写入更新目录。")
    if status:
        status("下载 NOVAUI.BIN …")
    ui_data = _http_download(ui["url"])
    if not equals_hash(sha256_bytes(ui_data), ui_sha):
        raise ToolError("NOVAUI.BIN 下载后 SHA-256 与 Release 不一致，已拒绝写入更新目录。")

    root = assets.update_root()
    payload_dir = ensure_dir(root / "payload")
    ldr_tmp = payload_dir / (consts.LDR_NAME + ".tmp")
    ui_tmp = payload_dir / (consts.UI_NAME + ".tmp")
    ldr_tmp.write_bytes(ldr_data)
    ui_tmp.write_bytes(ui_data)
    ldr_dst = payload_dir / consts.LDR_NAME
    ui_dst = payload_dir / consts.UI_NAME
    try:
        if ldr_dst.exists():
            ldr_dst.unlink()
        if ui_dst.exists():
            ui_dst.unlink()
        ldr_tmp.replace(ldr_dst)
        ui_tmp.replace(ui_dst)
    except OSError as ex:
        raise ToolError("无法写入更新目录：%s" % ex)
    lines = [
        "tag=" + rel.get("tag", ""),
        "name=" + (rel.get("name", "") or "").replace("\r", " ").replace("\n", " "),
        "html_url=" + rel.get("html_url", ""),
        "updated=" + time.strftime("%Y-%m-%d %H:%M:%S"),
        "ldr_sha=" + ldr_sha,
        "ldr_size=%d" % len(ldr_data),
        "ui_sha=" + ui_sha,
        "ui_size=%d" % len(ui_data),
    ]
    (root / "active.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    assets.refresh_payload()
    return ("已下载并校验 %s 运行文件：\nGX9LDR.BIN  %s（%s）\nNOVAUI.BIN  %s（%s）\n保存位置：%s\n后续写入 SD 卡会自动使用这套已校验的新载荷。"
            % (rel.get("tag", ""), short_hash(ldr_sha), format_size(len(ldr_data)),
               short_hash(ui_sha), format_size(len(ui_data)), payload_dir))


def active_tag() -> str:
    ldr = assets.get_ldr_info()
    return ldr.tag or consts.EMBEDDED_RELEASE_TAG
