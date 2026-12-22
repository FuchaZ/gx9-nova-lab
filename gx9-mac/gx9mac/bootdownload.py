# -*- coding: utf-8 -*-
"""修改版引导固件 GX9__V15.bin 一键下载（来自 hoangphi01/novax9 v0.1.0，GPLv3）。

下载到 .app 旁「素材/引导固件-修改版/GX9__V15.bin」（应用目录不可写时回退到
「文稿/NOVA-GX9 备份/引导固件/」），流式写 .part，完成后核对大小与 SHA-256；
文件本来就在且校验通过则不重复下载。与 gx9-win Core/BootDownload.cs 对齐。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import assets, consts
from .fsutil import (
    ToolError, documents_new, ensure_dir, equals_hash, format_size, sha256_file, short_hash,
)

DIRECT_URL = "https://github.com/hoangphi01/novax9/releases/download/v0.1.0/GX9__V15.bin"
API_TAG_URL = "https://api.github.com/repos/hoangphi01/novax9/releases/tags/v0.1.0"
RELEASE_PAGE = "https://github.com/hoangphi01/novax9/releases/tag/v0.1.0"
USER_AGENT = "NovaGx9Assistant/" + consts.APP_VERSION + " (+" + consts.PROJECT_URL + ")"


def target_dir() -> Path:
    from .fsutil import app_dir
    return app_dir() / "素材" / "引导固件-修改版"


def target_path() -> Path:
    return target_dir() / consts.BOOT_NAME


def fallback_dir() -> Path:
    return documents_new() / "引导固件"


def _ssl_context():
    try:
        import certifi
        return urllib.request.ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa: BLE001
        import ssl
        return ssl.create_default_context()


def _http_get_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as ex:  # noqa: BLE001
        raise ToolError("读取 GitHub API 失败：%s" % ex)


def _resolve_api_asset_url() -> str:
    text = _http_get_text(API_TAG_URL)
    try:
        data = json.loads(text)
        for a in data.get("assets") or []:
            if str(a.get("name") or "").lower() == consts.BOOT_NAME.lower():
                return str(a.get("browser_download_url") or "")
    except ValueError:
        pass
    return ""


def _candidate_urls():
    yield DIRECT_URL
    try:
        api = _resolve_api_asset_url()
    except Exception:  # noqa: BLE001
        api = ""
    if api and api.lower() != DIRECT_URL.lower():
        yield api


def _download_urllib(url: str, part: Path, progress=None) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            last = 0
            with open(part, "wb") as fs:
                while True:
                    buf = resp.read(65536)
                    if not buf:
                        break
                    fs.write(buf)
                    done += len(buf)
                    if progress and (done - last >= 524288 or (total > 0 and done >= total)):
                        progress(min(99, int(done * 100 / total)) if total > 0 else 0, done)
                        last = done
                fs.flush()
                try:
                    os.fsync(fs.fileno())
                except OSError:
                    pass
            if progress:
                progress(100, done)
    except urllib.error.HTTPError as ex:
        raise ToolError("下载失败 HTTP %s：%s" % (ex.code, ex.reason))
    except urllib.error.URLError as ex:
        raise ToolError("下载失败：%s" % (ex.reason,))


def _curl_download(curl: str, url: str, part: Path, progress=None) -> None:
    cmd = [curl, "-L", "--fail", "--silent", "--show-error", "--connect-timeout", "20",
           "--retry", "2", "-A", USER_AGENT, "-o", str(part), url]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    last_pct = -1
    try:
        while proc.poll() is None:
            if progress and part.is_file():
                try:
                    size = part.stat().st_size
                except OSError:
                    size = 0
                pct = min(99, int(size * 100 / consts.BOOT_SIZE))
                if pct != last_pct:
                    progress(pct, size)
                    last_pct = pct
            time.sleep(0.3)
        _out, err = proc.communicate(timeout=5)
        if proc.returncode != 0:
            msg = (err or b"").decode("utf-8", errors="replace").strip()
            raise ToolError("下载失败（curl）：" + (msg[:400] or ("exit %d" % proc.returncode)))
        if progress and part.is_file():
            progress(100, part.stat().st_size)
    finally:
        if proc.poll() is None:
            proc.kill()


def _verify_part(part: Path) -> None:
    size = part.stat().st_size
    if size != consts.BOOT_SIZE:
        raise ToolError("下载的文件大小不对：%d 字节（应为 %s）。" % (size, format_size(consts.BOOT_SIZE)))
    sha = sha256_file(part)
    if not equals_hash(sha, consts.BOOT_SHA):
        raise ToolError("下载文件的 SHA-256 与预期不一致：%s…（应为 %s…）。"
                        % (short_hash(sha), short_hash(consts.BOOT_SHA)))


def download(progress=None) -> str:
    """下载并校验，返回落盘路径；progress(百分比 0..100, 已下载字节)。"""
    existing = target_path()
    if existing.is_file():
        try:
            if assets.classify_file(existing) == "boot":
                return str(existing)
        except Exception:  # noqa: BLE001
            pass

    try:
        ensure_dir(target_dir())
        dest = target_path()
        # 确认目录可写
        probe = target_dir() / ".write-check"
        probe.write_bytes(b"")
        probe.unlink()
    except OSError:
        ensure_dir(fallback_dir())
        dest = fallback_dir() / consts.BOOT_NAME

    part = Path(str(dest) + ".part")
    last_err = None
    for url in _candidate_urls():
        try:
            if part.exists():
                part.unlink()
            curl = shutil.which("curl")
            if curl:
                _curl_download(curl, url, part, progress)
            else:
                _download_urllib(url, part, progress)
            _verify_part(part)
            if dest.exists():
                dest.unlink()
            part.replace(dest)
            assets.forget_locator()
            return str(dest)
        except Exception as ex:  # noqa: BLE001
            last_err = ex
            try:
                if part.exists():
                    part.unlink()
            except OSError:
                pass
    raise ToolError(
        "下载修改版引导固件失败：%s\n\n"
        "也可以手动下载（%s）：\n"
        "把 GX9__V15.bin（%s，SHA-256 %s…）放到程序旁边的「素材/引导固件-修改版」文件夹，或点「手动选择引导固件…」。"
        % (last_err or "未知错误", RELEASE_PAGE, format_size(consts.BOOT_SIZE),
           short_hash(consts.BOOT_SHA)))
