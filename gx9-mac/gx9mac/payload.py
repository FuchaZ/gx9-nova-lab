# -*- coding: utf-8 -*-
"""运行载荷解析：内置 / 已下载缓存 / 邻近目录（与 gx9-win Core/PayloadResolver.cs 对齐）。

按路线（NOVA Lite / NOVA Max）动态识别：
  * 结构校验（GXLD / NVUI / NLUT 头与长度），可选 SHA256SUMS.txt 完整哈希校验；
  * 版本号从 version.txt/manifest.txt、tag、目录名或二进制文本解析（忽略机身固件 v1.5）；
  * 自动选择版本号最高的有效载荷；同版本按 非内置 > 已校验 > 路线名提示 > 修改时间 排序。
"""

from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

from . import assets, consts, route as route_mod
from .fsutil import app_dir, equals_hash, sha256_bytes, short_path, resolve_loose

MAX_PAYLOAD_BYTES = 16 * 1024 * 1024
_VERSION_RE = re.compile(r"(?i)(?<![0-9A-Za-z])v?(\d{1,2})\.(\d{1,2})(?:\.(\d{1,2}))?")


@dataclass
class PayloadInfo:
    name: str
    size: int
    sha: str
    data: bytes | None
    source: str = "内置"
    tag: str = consts.EMBEDDED_RELEASE_TAG
    verified: bool = False


@dataclass
class PayloadCandidate:
    route: str
    dir: str = ""
    source: str = ""
    tag: str = ""
    version_label: str = ""
    version: list[int] | None = None
    lut_limit: int = 64
    verified: bool = False
    embedded: bool = False
    origin_rank: int = 0
    modified_utc: float = 0.0
    files: dict[str, bytes] = field(default_factory=dict)


# ------------------------------------------------------------------ 结构/版本规则

def read_u32(b: bytes, off: int) -> int:
    return b[off] | (b[off + 1] << 8) | (b[off + 2] << 16) | (b[off + 3] << 24)


def read_u16(b: bytes, off: int) -> int:
    return b[off] | (b[off + 1] << 8)


def required_names(route) -> list[str]:
    return [f.name for f in route_mod.get(route).files]


def file_key(name: str) -> str:
    low = (name or "").lower()
    if low == consts.LDR_NAME.lower():
        return "ldr"
    if low == consts.UI_NAME.lower():
        return "ui"
    if low == consts.LUTS_NAME.lower():
        return "luts"
    return low


def validate_file(name: str, data: bytes | None) -> tuple[bool, str]:
    """只做结构/边界检查，允许后续版本使用新的哈希。"""
    if data is None:
        return False, "文件不存在或读取失败"
    if len(data) < 12:
        return False, "文件过短"
    low = (name or "").lower()
    if low == consts.LDR_NAME.lower():
        if data[:4] != b"GXLD":
            return False, "GX9LDR.BIN 不是 GXLD 格式"
        if read_u32(data, 4) != len(data):
            return False, "GX9LDR.BIN 头部声明大小与文件大小不一致"
        if read_u32(data, 8) != 0x0000000D:
            return False, "GX9LDR.BIN 入口不是 GXLD +0x0C Thumb"
        if len(data) > 512 * 1024:
            return False, "GX9LDR.BIN 超过 512 KiB 限制"
        return True, ""
    if low == consts.UI_NAME.lower():
        if data[:4] != b"NVUI":
            return False, "NOVAUI.BIN 不是 NVUI 格式"
        ver = read_u32(data, 4)
        total = read_u32(data, 8)
        if ver < 3 or ver > 16:
            return False, "NOVAUI.BIN 版本号不受支持（%d）" % ver
        if total < 100 or total > len(data):
            return False, "NOVAUI.BIN 声明长度超出文件"
        if len(data) > 4 * 1024 * 1024:
            return False, "NOVAUI.BIN 超过 4 MiB 限制"
        return True, ""
    if low == consts.LUTS_NAME.lower():
        if data[:4] != b"NLUT":
            return False, "NOVALUTS.BIN 不是 NLUT 格式"
        count = read_u16(data, 4)
        stride = read_u16(data, 6)
        if count == 0:
            return False, "NOVALUTS.BIN 记录数为 0"
        if stride == 2212 and len(data) != 8 + count * stride:
            return False, "NOVALUTS.BIN 长度与记录数不一致"
        if len(data) > MAX_PAYLOAD_BYTES:
            return False, "NOVALUTS.BIN 超过 16 MiB 限制"
        return True, ""
    return False, "未知运行文件类型：" + str(name)


def compare_version(a, b) -> int:
    a = a or []
    b = b or []
    n = max(len(a), len(b))
    for i in range(n):
        x = a[i] if i < len(a) else 0
        y = b[i] if i < len(b) else 0
        if x != y:
            return -1 if x < y else 1
    return 0


def try_parse_version(text: str | None):
    """从版本字符串、tag、目录名或二进制文本中提取 NOVA 版本（忽略相机固件 v1.5）。"""
    if not text:
        return None
    best = None
    for m in _VERSION_RE.finditer(str(text)):
        major = int(m.group(1))
        minor = int(m.group(2))
        patch = int(m.group(3)) if m.group(3) else 0
        if major < 9:  # 忽略机身固件版本 v1.5 等
            continue
        v = [major, minor, patch]
        if best is None or compare_version(v, best) > 0:
            best = v
    return best


def version_text(v) -> str:
    if not v or len(v) < 2:
        return ""
    s = "v%d.%d" % (v[0], v[1])
    if len(v) > 2 and v[2] > 0:
        s += ".%d" % v[2]
    return s


def default_lut_limit(route, version) -> int:
    if route_mod.normalize_route(route) == route_mod.MAX:
        return 24
    if version is not None and compare_version(version, [15, 4]) >= 0:
        return 96
    return 64


# ------------------------------------------------------------------ 候选加载

def _display_dir(dir_path: str) -> str:
    try:
        base = str(app_dir().resolve()).rstrip(os.sep)
        d = str(Path(dir_path).resolve()).rstrip(os.sep)
        if d.lower() == base.lower():
            return "本目录"
        if d.lower().startswith(base.lower() + os.sep.lower()):
            return "本目录/" + d[len(base) + 1:]
        parent = str(Path(base).parent)
        if d.lower() == parent.lower():
            return "上级目录"
        if d.lower().startswith(parent.lower() + os.sep.lower()):
            return "上级目录/" + d[len(parent) + 1:]
    except Exception:  # noqa: BLE001
        pass
    return short_path(dir_path, 56)


def _try_read(path: Path) -> bytes | None:
    try:
        if not path or not path.is_file():
            return None
        size = path.stat().st_size
        if size <= 0 or size > MAX_PAYLOAD_BYTES:
            return None
        return path.read_bytes()
    except OSError:
        return None


def _read_sums(dir_path: str | Path) -> dict[str, str]:
    out: dict[str, str] = {}
    path = None
    for n in ("SHA256SUMS.txt", "SHA256SUMS", "sha256sums.txt"):
        p = resolve_loose(dir_path, n)
        if p.is_file():
            path = p
            break
    if path is None:
        return out
    try:
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            idx = line.find(" *")
            if idx < 0:
                idx = line.find("  ")
            if idx <= 0:
                continue
            hash_s = line[:idx].strip()
            name = line[idx + 2:].strip()
            if name.startswith("./"):
                name = name[2:]
            if re.fullmatch(r"[0-9a-fA-F]{64}", hash_s):
                out[Path(name).name.lower()] = hash_s.lower()
    except OSError:
        pass
    return out


def _read_meta(dir_path: str | Path) -> tuple[str, str, int]:
    version = ""
    tag = ""
    lut_limit = 0
    for n in ("version.txt", "manifest.txt", "VERSION", "version", "NOVA.txt"):
        p = resolve_loose(dir_path, n)
        if not p.is_file():
            continue
        try:
            text = p.read_bytes()[:8192].decode("utf-8", errors="replace")
            for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
                line = raw.strip()
                if not line:
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip().lower()
                    v = v.strip()
                    if k in ("version", "nova_version") and not version:
                        version = v
                    elif k in ("tag", "release", "release_tag") and not tag:
                        tag = v
                    elif k in ("lut_limit", "lutlimit", "max_luts"):
                        try:
                            n2 = int(v)
                            if 0 < n2 <= 512:
                                lut_limit = n2
                        except ValueError:
                            pass
                elif not version and len(line) <= 64 and try_parse_version(line) is not None:
                    version = line
        except OSError:
            pass
        if version or tag or lut_limit > 0:
            break
    return version, tag, lut_limit


def _make_version_label(route, manifest_version: str, ver) -> str:
    if manifest_version:
        return manifest_version
    if ver is not None:
        vt = version_text(ver)
        if route_mod.normalize_route(route) == route_mod.MAX:
            return "NOVA GX9 %s（xwx-maker/nova 上游版）" % vt
        return "NOVA GX9 %s 移植版" % vt
    if route_mod.normalize_route(route) == route_mod.MAX:
        return "NOVA GX9 本地版本（NOVA Max）"
    return "NOVA GX9 本地版本（NOVA Lite）"


def try_load_dir(route, dir_path: str | Path) -> PayloadCandidate | None:
    route = route_mod.normalize_route(route)
    names = required_names(route)
    leaf = Path(str(dir_path).rstrip("/\\")).name
    low_leaf = leaf.lower()
    # 路线隔离：Lite 不采用 Max 三件套目录（含 NOVALUTS.BIN 或名称带 max/xwx/upstream）；
    # Max 不采用明显是 Lite 的目录。
    if route == route_mod.LITE:
        if low_leaf and ("max" in low_leaf or "xwx" in low_leaf or "upstream" in low_leaf):
            return None
        if resolve_loose(dir_path, consts.LUTS_NAME).is_file():
            return None
    else:
        if "lite" in low_leaf and "max" not in low_leaf:
            return None
    c = PayloadCandidate(route=route, dir=str(dir_path))
    newest = 0.0
    for name in names:
        p = resolve_loose(dir_path, name)
        data = _try_read(p)
        if data is None:
            return None
        ok, _err = validate_file(name, data)
        if not ok:
            return None
        c.files[name] = data
        try:
            newest = max(newest, p.stat().st_mtime)
        except OSError:
            pass
    c.modified_utc = newest

    sums = _read_sums(dir_path)
    sums_used = False
    if sums:
        if any(name.lower() in sums for name in names):
            for name in names:
                sha = sums.get(name.lower())
                if not sha or not equals_hash(sha, sha256_bytes(c.files[name])):
                    return None
            sums_used = True

    mver, mtag, mlut = _read_meta(dir_path)
    ver = try_parse_version(mver) or try_parse_version(mtag) or try_parse_version(leaf)
    if ver is None:
        try:
            ver = try_parse_version(c.files[names[0]].decode("latin-1", errors="ignore"))
        except Exception:  # noqa: BLE001
            ver = None
    c.version = ver
    c.tag = mtag or (version_text(ver) if ver is not None else leaf)
    c.version_label = _make_version_label(route, mver, ver)
    c.lut_limit = mlut if mlut > 0 else default_lut_limit(route, ver)
    c.verified = sums_used
    c.embedded = False
    c.origin_rank = 21 if sums_used else 20
    low_leaf = leaf.lower()
    if route == route_mod.LITE:
        if "lite" in low_leaf or "gx9-nova" in low_leaf:
            c.origin_rank += 4
        if "max" in low_leaf:
            c.origin_rank -= 3
    else:
        if "max" in low_leaf or "xwx" in low_leaf or "upstream" in low_leaf:
            c.origin_rank += 4
        if "lite" in low_leaf:
            c.origin_rank -= 3
    c.source = "邻近目录（%s）%s" % (_display_dir(c.dir), " · SHA256 已校验" if sums_used else " · 结构校验")
    return c


def try_load_cache(route) -> PayloadCandidate | None:
    route = route_mod.normalize_route(route)
    root = assets.update_root()
    cache_dir = root / ("nova-max" if route == route_mod.MAX else "payload")
    if not cache_dir.is_dir():
        return None
    active_path = cache_dir / "active.txt" if route == route_mod.MAX else root / "active.txt"
    active: dict[str, str] = {}
    if active_path.is_file():
        try:
            for raw in active_path.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" in raw:
                    k, v = raw.split("=", 1)
                    active[k.strip().lower()] = v.strip()
        except OSError:
            pass
    has_active = bool(active)
    names = required_names(route)
    c = PayloadCandidate(route=route, dir=str(cache_dir))
    newest = 0.0
    for name in names:
        p = resolve_loose(cache_dir, name)
        data = _try_read(p)
        if data is None:
            return None
        ok, _err = validate_file(name, data)
        if not ok:
            return None
        if has_active:
            key = file_key(name)
            exp_sha = active.get(key + "_sha", "")
            exp_size = active.get(key + "_size", "")
            try:
                sz = int(exp_size or 0)
            except ValueError:
                sz = 0
            if len(exp_sha) != 64 or sz != len(data) or not equals_hash(exp_sha, sha256_bytes(data)):
                return None
        c.files[name] = data
        try:
            newest = max(newest, p.stat().st_mtime)
        except OSError:
            pass
    c.modified_utc = newest
    tag = active.get("tag", "")
    name_meta = active.get("name", "")
    mver, mtag, mlut = _read_meta(cache_dir)
    ver = (try_parse_version(tag) or try_parse_version(name_meta) or
           try_parse_version(mver) or try_parse_version(mtag) or
           try_parse_version(Path(cache_dir).name))
    if ver is None:
        try:
            ver = try_parse_version(c.files[names[0]].decode("latin-1", errors="ignore"))
        except Exception:  # noqa: BLE001
            ver = None
    c.version = ver
    c.tag = tag or mtag or (version_text(ver) if ver is not None else "cache")
    c.version_label = _make_version_label(route, mver, ver)
    active_lut = 0
    try:
        active_lut = int(active.get("lut_limit", "0") or 0)
    except ValueError:
        active_lut = 0
    if active_lut > 0:
        c.lut_limit = active_lut
    elif mlut > 0:
        c.lut_limit = mlut
    else:
        c.lut_limit = default_lut_limit(route, ver)
    c.verified = has_active
    if not has_active:
        # 旧版 Max 缓存没有 active.txt：匹配旧固定规格时视为已校验。
        matches_old = True
        for f in route_mod.get(route).files:
            data = c.files.get(f.name)
            if data is None or not equals_hash(sha256_bytes(data), f.sha):
                matches_old = False
                break
        c.verified = matches_old
    c.embedded = False
    c.origin_rank = 30
    c.source = "已下载（缓存）"
    return c


def load_embedded_lite() -> PayloadCandidate:
    c = PayloadCandidate(route=route_mod.LITE)
    c.dir = ""
    c.source = "内置"
    c.tag = consts.EMBEDDED_RELEASE_TAG
    c.version_label = consts.NOVA_VERSION
    ver = try_parse_version(consts.EMBEDDED_RELEASE_TAG)
    c.version = ver
    c.lut_limit = default_lut_limit(route_mod.LITE, ver)
    c.verified = True
    c.embedded = True
    c.origin_rank = 0
    c.files[consts.LDR_NAME] = assets.asset_bytes(consts.LDR_NAME)
    c.files[consts.UI_NAME] = assets.asset_bytes(consts.UI_NAME)
    return c


def _compare_candidates(a: PayloadCandidate | None, b: PayloadCandidate | None) -> int:
    if a is None:
        return 0 if b is None else -1
    if b is None:
        return 1
    av = a.version is not None
    bv = b.version is not None
    if av and bv:
        c = compare_version(a.version, b.version)
        if c != 0:
            return c
    elif av != bv:
        # 未识别出版本号的本地/缓存文件，视为用户新放的文件，优先于旧内置载荷。
        if not av and not a.embedded and b.embedded:
            return 1
        if not bv and not b.embedded and a.embedded:
            return -1
        return 1 if av else -1
    if a.embedded != b.embedded:
        return -1 if a.embedded else 1
    if a.verified != b.verified:
        return 1 if a.verified else -1
    if a.origin_rank != b.origin_rank:
        return 1 if a.origin_rank > b.origin_rank else -1
    if a.modified_utc != b.modified_utc:
        return 1 if a.modified_utc > b.modified_utc else -1
    da = (a.dir or "").lower()
    db = (b.dir or "").lower()
    if da != db:
        return 1 if da > db else -1
    return 0


# ------------------------------------------------------------------ 邻近目录搜索

SKIP_DIRS = {
    "node_modules", "system volume information", "res", "obj", "bin", "out",
    "更新", "gx9-studio", "archive", "docs", "site", "webcam",
    "test-selftest", "test-selftest-new", "__pycache__", "build", "dist",
}
SKIP_PREFIXES = ("test-uitest",)


def _skip_dir(name: str) -> bool:
    if not name or name.startswith(".") or name.startswith("$"):
        return True
    low = name.lower()
    if low in SKIP_DIRS:
        return True
    return any(low.startswith(p) for p in SKIP_PREFIXES)


def _collect_payload_dirs(root: str, depth: int, names: list[str], out: list[str],
                          budget: list[int], seen: set[str]) -> None:
    if budget[0] <= 0 or not root or not os.path.isdir(root):
        return
    budget[0] -= 1
    try:
        if all(resolve_loose(root, name).is_file() for name in names):
            full = str(Path(root).resolve())
            if full not in seen:
                seen.add(full)
                out.append(full)
        if depth <= 0:
            return
        try:
            entries = list(Path(root).iterdir())
        except OSError:
            return
        for sub in entries:
            if budget[0] <= 0:
                break
            try:
                if not sub.is_dir() or sub.is_symlink():
                    continue
                if _skip_dir(sub.name):
                    continue
                _collect_payload_dirs(str(sub), depth - 1, names, out, budget, seen)
            except OSError:
                continue
    except OSError:
        return


def find_payload_dirs(route) -> list[str]:
    names = required_names(route)
    out: list[str] = []
    seen: set[str] = set()
    base = str(app_dir().resolve())
    _collect_payload_dirs(base, 2, names, out, [250], seen)
    try:
        parent = str(Path(base).parent)
        if parent and parent != base and len(parent) > 3:
            _collect_payload_dirs(parent, 1, names, out, [150], seen)
    except Exception:  # noqa: BLE001
        pass
    try:
        cwd = str(Path.cwd().resolve())
        if cwd.lower() != base.lower():
            _collect_payload_dirs(cwd, 1, names, out, [100], seen)
    except Exception:  # noqa: BLE001
        pass
    for extra in PayloadResolver.extra_search_roots:
        _collect_payload_dirs(str(extra), 3, names, out, [200], seen)
    return out


class PayloadResolver:
    extra_search_roots: list[str] = []

    @classmethod
    def resolve(cls, route) -> PayloadCandidate | None:
        route = route_mod.normalize_route(route)
        route_mod.reset_defaults(route)
        candidates: list[PayloadCandidate] = []
        if route == route_mod.LITE:
            try:
                candidates.append(load_embedded_lite())
            except Exception:  # noqa: BLE001
                pass
        cache = try_load_cache(route)
        if cache is not None:
            candidates.append(cache)
        for d in find_payload_dirs(route):
            c = try_load_dir(route, d)
            if c is not None:
                candidates.append(c)
        best = None
        for c in candidates:
            if _compare_candidates(c, best) > 0:
                best = c
        if best is not None:
            route_mod.set_effective(route, best.version_label, best.tag, best.lut_limit)
        return best


# ------------------------------------------------------------------ 门面（与 gx9-win Payload 对齐）

_lock = threading.Lock()
_resolved: dict[str, PayloadCandidate | None] = {}


def _ensure(route) -> PayloadCandidate | None:
    route = route_mod.normalize_route(route)
    with _lock:
        if route not in _resolved:
            _resolved[route] = PayloadResolver.resolve(route)
        return _resolved[route]


def get_info(route, file_name: str) -> PayloadInfo | None:
    route = route_mod.normalize_route(route)
    spec = route_mod.get(route)
    f = spec.find_file(file_name)
    if f is None:
        return None
    c = _ensure(route)
    data = None
    if c is not None:
        for k, v in c.files.items():
            if k.lower() == file_name.lower():
                data = v
                break
    info = PayloadInfo(name=f.name, size=f.size, sha=f.sha, data=None,
                       source="未找到", tag=spec.tag, verified=False)
    if data:
        info.data = data
        info.size = len(data)
        info.sha = sha256_bytes(data)
        info.source = c.source
        info.tag = c.tag
        info.verified = c.verified
    return info


def get_route_infos(route) -> list[PayloadInfo]:
    out: list[PayloadInfo] = []
    for f in route_mod.get(route).files:
        info = get_info(route, f.name)
        if info is not None:
            out.append(info)
    return out


def max_status_text() -> str:
    infos = get_route_infos(route_mod.MAX)
    for i in infos:
        if i is None or not i.data:
            return "未就绪（把三件套放到程序旁/上级目录，或点「下载最新 NOVA Max 运行文件」）"
    return "已就绪（%s · %s）" % (infos[0].source, infos[0].tag)


def get_ldr_info() -> PayloadInfo:
    return get_info(route_mod.LITE, consts.LDR_NAME)


def get_ui_info() -> PayloadInfo:
    return get_info(route_mod.LITE, consts.UI_NAME)


def ldr_bytes() -> bytes:
    info = get_ldr_info()
    if not info or not info.data:
        from .fsutil import ToolError
        raise ToolError("找不到运行文件 " + consts.LDR_NAME + "（NOVA Lite）")
    return info.data


def ui_bytes() -> bytes:
    info = get_ui_info()
    if not info or not info.data:
        from .fsutil import ToolError
        raise ToolError("找不到运行文件 " + consts.UI_NAME + "（NOVA Lite）")
    return info.data


def refresh() -> None:
    with _lock:
        _resolved.clear()
    route_mod.reset_defaults()
    assets.forget_locator()


def reset_cache_for_tests() -> None:
    """测试用：清空解析缓存，不重置路线默认值。"""
    with _lock:
        _resolved.clear()
