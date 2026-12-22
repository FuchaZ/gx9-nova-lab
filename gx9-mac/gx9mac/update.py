# -*- coding: utf-8 -*-
"""自动更新：按路线检查 GitHub 最新 Release，下载并校验运行卡载荷。

只更新运行卡载荷（Lite：GX9LDR.BIN / NOVAUI.BIN；Max：再加 NOVALUTS.BIN）；
不替换应用本身，也不下载 102 MB 引导固件。
更新格式与 gx9-win 完全一致：<更新目录>/payload/*.BIN + active.txt（Lite），
<更新目录>/nova-max/*.BIN + active.txt（Max）。
"""

from __future__ import annotations

import json
import re
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import assets, consts, payload as payload_mod, route as route_mod
from .fsutil import ToolError, ensure_dir, equals_hash, format_size, sha256_bytes, short_hash

API_LATEST = "https://api.github.com/repos/FuchaZ/gx9-nova-lab/releases/latest"
API_LATEST_MAX = "https://api.github.com/repos/xwx-maker/nova/releases/latest"
REPO_URL = consts.PROJECT_URL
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
        if a["name"].lower() == (name or "").lower():
            return a
    return None


def check_latest(route=None) -> dict:
    route = route_mod.normalize_route(route)
    url = API_LATEST_MAX if route == route_mod.MAX else API_LATEST
    raw = _http_get(url)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as ex:
        raise ToolError("GitHub 返回的数据无法解析：%s" % ex)
    rel = {
        "route": route,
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
        file_s = line[idx + 2:].strip()
        if file_s.startswith("./"):
            file_s = file_s[2:]
        if file_s.lower() == name.lower() and re.fullmatch(r"[0-9a-fA-F]{64}", hash_s):
            return hash_s.lower()
    return ""


def _expected_sha(rel: dict, asset: dict, sums_text: str) -> str:
    if asset.get("sha") and len(asset["sha"]) == 64:
        return asset["sha"].lower()
    return parse_sum_file(sums_text, asset["name"])


def _tag_version(tag: str):
    if not tag:
        return None
    ms = re.findall(r"[vV](\d+(?:\.\d+)*)", str(tag))
    if not ms:
        return None
    try:
        return tuple(int(x) for x in ms[-1].split("."))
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


def is_update_available(route, rel: dict) -> tuple[bool, str]:
    route = route_mod.normalize_route(route)
    spec = route_mod.get(route)
    for f in spec.files:
        if find_asset(rel, f.name) is None:
            return False, "最新 Release 里没有找到 %s，无法自动更新 %s 运行文件。" % (f.name, spec.label)
    cur_ldr = payload_mod.get_info(route, consts.LDR_NAME)
    cur_tag = cur_ldr.tag if cur_ldr else ""
    rel_v = _tag_version(rel.get("tag", ""))
    cur_v = _tag_version(cur_tag)
    if rel_v is not None and cur_v is not None and _version_cmp(rel_v, cur_v) <= 0:
        return False, "当前运行文件已是最新标签 %s（%s），无需更新。" % (
            cur_tag, cur_ldr.source if cur_ldr else "")
    any_known = False
    different = False
    for f in spec.files:
        a = find_asset(rel, f.name)
        if a and a.get("sha"):
            any_known = True
            pi = payload_mod.get_info(route, f.name)
            if pi is None or not equals_hash(pi.sha, a["sha"]):
                different = True
    if not any_known and rel.get("tag") != cur_tag:
        different = True
    if not different:
        return False, "当前运行文件已经是 %s 的最新载荷（%s）。" % (
            rel.get("tag", ""), cur_ldr.source if cur_ldr else "")
    return True, "发现新版本 %s：%s" % (rel.get("tag", ""), rel.get("name", ""))


def download_payload(route, rel: dict, status=None) -> str:
    route = route_mod.normalize_route(route)
    spec = route_mod.get(route)
    for f in spec.files:
        if find_asset(rel, f.name) is None:
            raise ToolError("Release 里没有找到 %s，无法自动更新 %s。" % (f.name, spec.label))
    need_sums = False
    for f in spec.files:
        a = find_asset(rel, f.name)
        if not a.get("sha") or len(a["sha"]) != 64:
            need_sums = True
    sums_text = ""
    if need_sums:
        sums_asset = find_asset(rel, "SHA256SUMS.txt")
        if sums_asset is None:
            raise ToolError("Release 没有提供资产校验值（digest 或 SHA256SUMS.txt），拒绝自动更新。")
        if status:
            status("读取 SHA256SUMS.txt …")
        sums_text = _http_download(sums_asset["url"]).decode("utf-8", errors="replace")

    datas: dict[str, bytes] = {}
    shas: dict[str, str] = {}
    for f in spec.files:
        a = find_asset(rel, f.name)
        sha = _expected_sha(rel, a, sums_text)
        if len(sha) != 64:
            raise ToolError("无法取得 %s 的 SHA-256 校验值，已停止自动更新。" % f.name)
        if status:
            status("下载 %s …" % f.name)
        data = _http_download(a["url"])
        if not equals_hash(sha256_bytes(data), sha):
            raise ToolError("%s 下载后 SHA-256 与 Release 不一致，已拒绝写入更新目录。" % f.name)
        ok, err = payload_mod.validate_file(f.name, data)
        if not ok:
            raise ToolError("%s 下载后结构校验失败：%s" % (f.name, err))
        datas[f.name] = data
        shas[f.name] = sha

    root = assets.update_root()
    payload_dir = ensure_dir(root / ("nova-max" if route == route_mod.MAX else "payload"))
    for f in spec.files:
        tmp = payload_dir / (f.name + ".tmp")
        dst = payload_dir / f.name
        tmp.write_bytes(datas[f.name])
        if dst.exists():
            dst.unlink()
        tmp.replace(dst)
    rel_ver = _tag_version(rel.get("tag", ""))
    lut_limit = payload_mod.default_lut_limit(route, list(rel_ver) if rel_ver else None)
    lines = [
        "tag=" + rel.get("tag", ""),
        "name=" + (rel.get("name", "") or "").replace("\r", " ").replace("\n", " "),
        "html_url=" + rel.get("html_url", ""),
        "updated=" + time.strftime("%Y-%m-%d %H:%M:%S"),
        "lut_limit=%d" % lut_limit,
    ]
    for f in spec.files:
        key = payload_mod.file_key(f.name)
        lines.append("%s_sha=%s" % (key, shas[f.name]))
        lines.append("%s_size=%d" % (key, len(datas[f.name])))
    active_path = (payload_dir / "active.txt") if route == route_mod.MAX else (root / "active.txt")
    active_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload_mod.refresh()
    parts = ["已下载并校验 %s %s 运行文件：" % (spec.label, rel.get("tag", ""))]
    for f in spec.files:
        parts.append("%s  %s（%s）" % (f.name, short_hash(shas[f.name]), format_size(len(datas[f.name]))))
    parts.append("保存位置：" + str(payload_dir))
    parts.append("后续写入 SD 卡会自动使用这套已校验的新载荷。")
    return "\n".join(parts)


def download_max_payload(status=None) -> str:
    """下载上游 xwx-maker/nova 最新 Release 的 NOVA Max 三件套（动态 tag/资产哈希）。"""
    rel = check_latest(route_mod.MAX)
    return download_payload(route_mod.MAX, rel, status)


def active_tag(route=None) -> str:
    route = route_mod.normalize_route(route)
    ldr = payload_mod.get_info(route, consts.LDR_NAME)
    return (ldr.tag if ldr and ldr.tag else
            (consts.EMBEDDED_RELEASE_TAG if route == route_mod.LITE else route_mod.MAX_TAG))
