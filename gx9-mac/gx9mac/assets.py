# -*- coding: utf-8 -*-
"""内置资源、运行时载荷（内置/已更新）、引导固件与分享包 LUT 自动定位。"""

from __future__ import annotations

import os
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path

from . import consts
from .fsutil import (
    ToolError, app_dir, bundle_parent, ensure_dir, equals_hash, find_res_dir,
    format_size, is_macos, is_windows, sha256_bytes, short_hash, source_root, work_dir,
)

_cache_lock = threading.Lock()
_asset_cache: dict[str, bytes] = {}


def res_dir() -> Path:
    return find_res_dir()


def asset_path(name: str) -> Path:
    return res_dir() / name


def has_asset(name: str) -> bool:
    return asset_path(name).is_file()


def asset_bytes(name: str) -> bytes:
    with _cache_lock:
        if name in _asset_cache:
            return _asset_cache[name]
    p = asset_path(name)
    if not p.is_file():
        raise ToolError("程序内置文件缺失：%s\n请重新下载完整的应用，不要单独复制或修改它。" % name)
    data = p.read_bytes()
    with _cache_lock:
        _asset_cache[name] = data
    return data


def policy_script_name() -> str:
    """内置 EEPROM 解锁脚本的文件名（res/ 下除 bake_s5l_gx9.py 之外的 .py）。"""
    d = res_dir()
    try:
        pys = sorted([p for p in d.glob("*.py") if p.name != consts.BAKE_SCRIPT_NAME])
    except OSError:
        pys = []
    if pys:
        return pys[0].name
    return "policy_unlock.py"


def policy_script_path() -> Path:
    return asset_path(policy_script_name())


def policy_script_bytes() -> bytes:
    return asset_bytes(policy_script_name())


def ensure_payload_extracted() -> Path:
    """把内置载荷解包到缓存目录（工具箱/自测/导出脚本用）。"""
    d = ensure_dir(work_dir() / "assets")
    for name in (consts.LDR_NAME, consts.UI_NAME):
        data = asset_bytes(name)
        dst = d / name
        if not (dst.is_file() and dst.stat().st_size == len(data) and equals_hash(sha256_bytes(data), _file_sha_or_empty(dst))):
            dst.write_bytes(data)
    return d


def _file_sha_or_empty(p: Path) -> str:
    try:
        from .fsutil import sha256_file
        return sha256_file(p)
    except OSError:
        return ""


# ------------------------------------------------------------------ 更新目录与设置

_update_root_cache: str | None = None
_update_root_lock = threading.Lock()


def _app_support_dir() -> Path:
    if is_macos():
        base = Path.home() / "Library" / "Application Support"
    elif is_windows():
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "NovaGx9"


def update_root() -> Path:
    """优先使用程序旁边的「更新」目录（与 Windows 版共享载荷格式）；不可写时回退到用户目录。"""
    global _update_root_cache
    with _update_root_lock:
        if _update_root_cache:
            return Path(_update_root_cache)
        candidate = app_dir() / "更新"
        chosen = None
        try:
            ensure_dir(candidate)
            probe = candidate / ".write-check"
            probe.write_bytes(b"")
            probe.unlink()
            chosen = candidate
        except OSError:
            chosen = None
        if chosen is None:
            chosen = _app_support_dir() / "更新"
            try:
                ensure_dir(chosen)
            except OSError:
                pass
        _update_root_cache = str(chosen)
        return chosen


def settings_file() -> Path:
    d = _app_support_dir()
    try:
        ensure_dir(d)
    except OSError:
        pass
    return d / "settings.txt"


def auto_check_enabled() -> bool:
    try:
        f = settings_file()
        if not f.is_file():
            return False
        return any(line.strip() == "auto_update=1" for line in f.read_text(encoding="utf-8", errors="replace").splitlines())
    except OSError:
        return False


def set_auto_check_enabled(value: bool) -> None:
    try:
        f = settings_file()
        other = []
        if f.is_file():
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.startswith("auto_update="):
                    other.append(line)
        other.append("auto_update=" + ("1" if value else "0"))
        f.write_text("\n".join(other) + "\n", encoding="utf-8")
    except OSError:
        pass


# ------------------------------------------------------------------ 运行时载荷

@dataclass
class PayloadInfo:
    name: str
    size: int
    sha: str
    data: bytes
    source: str = "内置"
    tag: str = consts.EMBEDDED_RELEASE_TAG


_payload_lock = threading.Lock()
_cached_ldr: PayloadInfo | None = None
_cached_ui: PayloadInfo | None = None


def _read_active() -> dict[str, str]:
    root = update_root()
    f = root / "active.txt"
    m: dict[str, str] = {}
    if not f.is_file():
        return m
    try:
        for raw in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in raw:
                k, v = raw.split("=", 1)
                m[k.strip().lower()] = v
    except OSError:
        pass
    return m


def _load_payload(name: str) -> PayloadInfo:
    m = _read_active()
    tag = m.get("tag", "")
    prefix = "ldr" if name.lower() == consts.LDR_NAME.lower() else "ui"
    sha = m.get(prefix + "_sha", "")
    size = 0
    try:
        size = int(m.get(prefix + "_size", "0") or 0)
    except ValueError:
        size = 0
    if sha and size > 0:
        ext = update_root() / "payload" / name
        try:
            if ext.is_file() and ext.stat().st_size == size:
                data = ext.read_bytes()
                if equals_hash(sha256_bytes(data), sha):
                    return PayloadInfo(name=name, size=len(data), sha=sha, data=data,
                                       source="已更新" + (("（%s）" % tag) if tag else ""), tag=tag)
        except OSError:
            pass
    data = asset_bytes(name)
    return PayloadInfo(name=name, size=len(data), sha=sha256_bytes(data), data=data,
                       source="内置", tag=consts.EMBEDDED_RELEASE_TAG)


def get_ldr_info() -> PayloadInfo:
    global _cached_ldr
    with _payload_lock:
        if _cached_ldr is None:
            _cached_ldr = _load_payload(consts.LDR_NAME)
        return _cached_ldr


def get_ui_info() -> PayloadInfo:
    global _cached_ui
    with _payload_lock:
        if _cached_ui is None:
            _cached_ui = _load_payload(consts.UI_NAME)
        return _cached_ui


def ldr_bytes() -> bytes:
    return get_ldr_info().data


def ui_bytes() -> bytes:
    return get_ui_info().data


def refresh_payload() -> None:
    global _cached_ldr, _cached_ui
    with _payload_lock:
        _cached_ldr = None
        _cached_ui = None


# ------------------------------------------------------------------ 引导固件 / LUT 定位

_classified: dict[str, tuple] = {}
_SKIP_DIRS = {".git", "node_modules", "__pycache__", "更新", ".pytest_cache", "build", "dist"}


def _collect_bin_candidates(root: Path, depth: int, out: list[Path]) -> None:
    if not root or not root.is_dir():
        return
    try:
        for p in root.iterdir():
            try:
                if p.is_file():
                    nm = p.name.lower()
                    if consts.is_boot_filename(p.name):
                        out.append(p)
            except OSError:
                continue
        if depth <= 0:
            return
        for d in root.iterdir():
            try:
                if not d.is_dir() or d.is_symlink():
                    continue
                nm = d.name
                if nm.startswith(".") or nm in _SKIP_DIRS or nm.lower().endswith(".app"):
                    continue
                _collect_bin_candidates(d, depth - 1, out)
            except OSError:
                continue
    except OSError:
        return


def _search_roots() -> list[Path]:
    roots: list[Path] = []
    for p in (res_dir(), app_dir(), bundle_parent(), Path.cwd()):
        try:
            rp = p.resolve()
        except OSError:
            rp = p
        if rp not in roots:
            roots.append(rp)
    if not getattr(sys, "frozen", False):
        sr = source_root()
        for p in (sr, sr.parent):
            try:
                rp = p.resolve()
            except OSError:
                rp = p
            if rp not in roots:
                roots.append(rp)
    return roots


def classify_file(path: str | Path) -> str:
    """返回 'boot' / 'official' / 'other'。"""
    p = Path(path)
    try:
        st = p.stat()
        key = (str(p.resolve()), st.st_size, st.st_mtime_ns)
    except OSError:
        return "other"
    hit = _classified.get(key[0])
    if hit is not None and hit[0] == key[1:]:
        return hit[1]
    kind = "other"
    try:
        if st.st_size == consts.BOOT_SIZE:
            from .fsutil import sha256_file
            sha = sha256_file(p)
            if equals_hash(sha, consts.BOOT_SHA):
                kind = "boot"
            elif equals_hash(sha, consts.OFFICIAL_SHA):
                kind = "official"
    except OSError:
        pass
    _classified[key[0]] = (key[1:], kind)
    return kind


def find_boot_firmware() -> tuple[str, str]:
    """返回 (路径, 说明)。找到修改版引导固件时路径非空。"""
    candidates: list[Path] = []
    roots = _search_roots()
    for i, root in enumerate(roots):
        _collect_bin_candidates(root, 3 if i == 0 else 2, candidates)
    seen = set()
    saw_official = False
    for path in candidates:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        kind = classify_file(path)
        if kind == "boot":
            return str(path), "已自动找到修改版引导固件：" + str(path)
        if kind == "official":
            saw_official = True
    if saw_official:
        return "", "找到的是官方原厂 v1.5 固件（哈希 %s），它不能当作引导固件使用。" % short_hash(consts.OFFICIAL_SHA)
    return "", "未找到 GX9__V15.bin 或 GX7M3V15.bin（修改版引导固件，内容相同，按机型选用文件名）。"


def find_official_firmware() -> str:
    candidates: list[Path] = []
    for i, root in enumerate(_search_roots()):
        _collect_bin_candidates(root, 3 if i == 0 else 2, candidates)
    for path in candidates:
        if classify_file(path) == "official":
            return str(path)
    return ""


def find_lut_folder() -> str:
    """在程序/应用旁边查找分享包里的 .cube 文件夹（返回 .cube 最多的目录）。"""
    roots: list[Path] = []
    for p in (bundle_parent(), app_dir(), Path.cwd()):
        try:
            rp = p.resolve()
        except OSError:
            rp = p
        if rp not in roots:
            roots.append(rp)
    best = ""
    best_count = 0
    skip_named = {"res", "out", "更新", "build", "dist"}

    def scan_dir(d: Path, depth: int, budget: list[int]) -> None:
        nonlocal best, best_count
        if budget[0] <= 0 or depth < 0:
            return
        try:
            entries = sorted(d.iterdir(), key=lambda x: x.name.lower())
        except OSError:
            return
        for sub in entries:
            if budget[0] <= 0:
                break
            try:
                if not sub.is_dir() or sub.is_symlink():
                    continue
                nm = sub.name
                if nm.startswith(".") or nm.lower().endswith(".app") or nm in _SKIP_DIRS or nm in skip_named:
                    continue
                budget[0] -= 1
                count = 0
                for f in sub.iterdir():
                    try:
                        if f.is_file() and f.name.lower().endswith(".cube"):
                            count += 1
                    except OSError:
                        continue
                if count > best_count:
                    best_count = count
                    best = str(sub)
                if depth > 0:
                    scan_dir(sub, depth - 1, budget)
            except OSError:
                continue

    for root in roots:
        if not root.is_dir():
            continue
        budget = [120]
        scan_dir(root, 1, budget)
        if best_count > 0:
            break
    return best


def forget_locator() -> None:
    _classified.clear()
