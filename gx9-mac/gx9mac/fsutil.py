# -*- coding: utf-8 -*-
"""通用文件/哈希/路径工具（macOS 优先，亦可在其他平台运行以做离线自测）。"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path


class ToolError(Exception):
    """面向用户的错误：消息会直接显示在界面上。"""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path, chunk_size: int = 1 << 20, progress=None) -> str:
    """计算文件 SHA-256；progress(done, total) 可选。"""
    p = Path(path)
    total = p.stat().st_size
    done = 0
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    return h.hexdigest()


def equals_hash(a: str, b: str) -> bool:
    return (a or "").strip().lower() == (b or "").strip().lower()


def short_hash(sha: str) -> str:
    if not sha:
        return ""
    s = sha.upper()
    return s if len(s) <= 16 else s[:16] + "…"


def format_size(n: int) -> str:
    n = float(n or 0)
    if n < 1024:
        return "%d B" % int(n)
    if n < 1024 * 1024:
        return "%.1f KB" % (n / 1024.0)
    if n < 1024 * 1024 * 1024:
        return "%.1f MB" % (n / (1024.0 * 1024.0))
    return "%.2f GB" % (n / (1024.0 * 1024.0 * 1024.0))


def short_path(path: str, limit: int = 56) -> str:
    s = str(path or "")
    if len(s) <= limit:
        return s
    return "…" + s[-(limit - 1):]


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def is_macos() -> bool:
    return sys.platform == "darwin"


def is_translocated() -> bool:
    """macOS Gatekeeper 的 App Translocation：应用被放在随机只读路径运行，读不到旁边文件。"""
    try:
        return "AppTranslocation" in str(executable_path()) or "AppTranslocation" in str(find_res_dir())
    except Exception:  # noqa: BLE001
        return False


def is_windows() -> bool:
    return os.name == "nt"


def safe_name(name: str) -> str:
    bad = '<>:"/\\|?*'
    out = "".join("_" if (c in bad or ord(c) < 32) else c for c in (name or ""))
    return out.strip() or "untitled"


def stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


# ---------------------------------------------------------------- 应用目录与资源

_FROZEN = bool(getattr(sys, "frozen", False))


def is_frozen() -> bool:
    return _FROZEN


def executable_path() -> Path:
    """冻结时为 .app/Contents/MacOS/<exe>；源码运行时为 gx9_mac.py 的路径。"""
    if _FROZEN:
        return Path(sys.executable).resolve()
    return Path(sys.argv[0]).resolve() if sys.argv and sys.argv[0] else Path.cwd()


def app_bundle_path() -> Path | None:
    """冻结在 .app 内时返回 .app 路径，否则 None。"""
    if not _FROZEN:
        return None
    p = executable_path()
    for parent in p.parents:
        if parent.suffix.lower() == ".app":
            return parent
    return None


def bundle_parent() -> Path:
    """放置 .app 的文件夹（分享包文件夹）；源码运行时为工程目录。"""
    b = app_bundle_path()
    if b is not None:
        return b.parent
    return source_root()


def source_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _looks_like_res_dir(p: Path) -> bool:
    try:
        return (p / "GX9LDR.BIN").is_file() and (p / "NOVAUI.BIN").is_file()
    except OSError:
        return False


def find_res_dir() -> Path:
    """定位内置资源目录（源码 res/ 或 PyInstaller .app 内的 res/）。"""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mp = Path(meipass)
        candidates += [mp / "res", mp, mp / "Resources" / "res", mp.parent / "Resources" / "res"]
    exe = executable_path()
    candidates += [
        exe.parent / "res",
        exe.parent.parent / "Resources" / "res",
        exe.parent.parent / "Resources",
        source_root() / "res",
    ]
    # Contents 下逐层兜底
    b = app_bundle_path()
    if b is not None:
        for sub in ("Resources", "Frameworks", "MacOS"):
            candidates.append(b / "Contents" / sub / "res")
            candidates.append(b / "Contents" / sub)
    seen = set()
    for c in candidates:
        try:
            key = str(c.resolve())
        except OSError:
            key = str(c)
        if key in seen:
            continue
        seen.add(key)
        if _looks_like_res_dir(c):
            return c
    # 最后在 sys.path 引用的包里找（源码运行时）
    fallback = source_root() / "res"
    return fallback


def app_dir() -> Path:
    """程序所在目录：源码运行 = gx9-mac/；冻结 = .app 所在文件夹（分享包文件夹）。"""
    b = app_bundle_path()
    if b is not None:
        return b.parent
    return source_root()


def work_dir() -> Path:
    d = Path.home() / "Library" / "Caches" / "NovaGx9" if is_macos() else Path(os.environ.get("TEMP", "/tmp")) / "NovaGx9"
    return ensure_dir(d)


def documents_new() -> Path:
    docs = Path.home() / "Documents"
    if not docs.exists():
        docs = Path.home()
    return docs / "NOVA-GX9 备份"


def open_in_file_manager(path: str | Path) -> None:
    p = Path(path)
    target = p if p.exists() else p.parent
    try:
        if is_macos():
            if p.is_file():
                subprocess.Popen(["open", "-R", str(p)])
            else:
                subprocess.Popen(["open", str(target)])
        elif is_windows():
            if p.is_file():
                subprocess.Popen(["explorer", "/select,", str(p)])
            else:
                os.startfile(str(target))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(target)])
    except Exception:
        pass


def open_url(url: str) -> None:
    try:
        if is_macos():
            subprocess.Popen(["open", url])
        elif is_windows():
            os.startfile(url)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", url])
    except Exception:
        pass


def copy_verify(src: str | Path, dst: str | Path, progress=None) -> str:
    """复制文件并回读 SHA-256 校验，返回目标哈希。"""
    src_p = Path(src)
    dst_p = Path(dst)
    ensure_dir(dst_p.parent)
    total = src_p.stat().st_size
    done = 0
    buf_size = 1 << 20
    with open(src_p, "rb") as fi, open(dst_p, "wb") as fo:
        while True:
            chunk = fi.read(buf_size)
            if not chunk:
                break
            fo.write(chunk)
            done += len(chunk)
            if progress and total > 0:
                progress(min(99, int(done * 100 / total)))
        try:
            fo.flush()
            os.fsync(fo.fileno())
        except OSError:
            pass
    if progress:
        progress(100)
    a = sha256_file(src_p)
    b = sha256_file(dst_p)
    if not equals_hash(a, b):
        raise ToolError("写入后校验不一致：\n%s\n源文件 %s\n目标文件 %s" % (dst_p, a, b))
    return b


def write_verify_bytes(data: bytes, dst: str | Path) -> str:
    dst_p = Path(dst)
    ensure_dir(dst_p.parent)
    with open(dst_p, "wb") as f:
        f.write(data)
    a = sha256_bytes(data)
    b = sha256_file(dst_p)
    if not equals_hash(a, b):
        raise ToolError("写入后校验不一致：" + str(dst_p))
    return b


def resolve_loose(directory: str | Path, name: str) -> Path:
    """在目录里大小写不敏感地定位文件，返回精确路径（不存在时返回拼接路径）。"""
    exact = Path(directory) / name
    if exact.exists():
        return exact
    try:
        for p in Path(directory).iterdir():
            if p.name.lower() == name.lower() and p.is_file():
                return p
    except OSError:
        pass
    return exact


def file_exists_loose(directory: str | Path, name: str) -> bool:
    return resolve_loose(directory, name).is_file()
