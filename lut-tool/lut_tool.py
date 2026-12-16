#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LUT 转换工具：把 .cube LUT 批量转换成 GX9 相机可用的 S5L1 文件。

只做本地转换，不读写 SD 卡、不碰相机、不访问网络。
输出：每批新建结果文件夹，内含 N.S5L（N 为 1..64 槽位）+ S5L.TXT + MAP.TXT。

行为参考 S5助手 的 LUT 转换：机内名称可编辑（23 UTF-8 字节、完整字符截短、
重名自动 -2/-3）、照片格调可保留/指定/清除、每批单独保存并生成对照表；
但采样保持 GX9 的 delta 约定，输出文件名保持 GX9 固件要求的槽位号 N.S5L。

源码运行：
    python lut-tool/lut_tool.py

打包（PyInstaller onefile，无控制台）：
    python lut-tool/build_exe.py
"""

from __future__ import annotations

import importlib.util
import os
import queue
import re
import struct
import sys
import threading
import zlib
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from itertools import count
from pathlib import Path
from typing import Callable, Optional
import unicodedata

__all__ = [
    "S5L17_SIZE", "S5L33_SIZE", "MAX_SLOTS", "TITLE_BYTES",
    "LutToolError", "BakedFile", "BakeSummary", "TitlePlan",
    "STYLE_TAGS", "validate_s5l", "bake_cubes", "render_manifest",
    "resolve_cubes", "cube_meta", "build_title_plans",
    "bake_paths", "convert_batch",
]

S5L_MAGIC = 0x314C3553
S5L_VERSION = 1
S5L_HEADER = 64
S5L17_SIZE = 22660      # 64 + 2944 + 17^3 * 4
S5L33_SIZE = 146756     # 64 + 2944 + 33^3 * 4
S5L_FLAG_BEEF9 = 0x01
S5L_FLAG_YCBCR17 = 0x02
S5L_FLAG_YCBCR33 = 0x04
MAX_SLOTS = 64
TITLE_BYTES = 23

STYLE_TAGS = (
    "", "VLOG", "STD", "NAT", "VIVD", "LCLASN", "FLAT", "LAND", "PORT",
    "MONO", "LMONO", "LMONOD", "LMONOS", "CNED2", "CNEV2", "709L", "2100HLG",
)
_STYLE_ALIASES = {
    "V-LOG": "VLOG", "V_LOG": "VLOG", "STANDARD": "STD", "NATURAL": "NAT",
    "VIVID": "VIVD", "SCENERY": "LAND", "LANDSCAPE": "LAND", "PORTRAIT": "PORT",
    "LIKE709": "709L", "HLG": "2100HLG", "2100HLGF": "2100HLG",
}

STYLE_CHOICES = (
    ("保留原标注", "AUTO"),
    ("不标注", "NONE"),
    ("V-Log", "VLOG"),
    ("标准", "STD"),
    ("自然", "NAT"),
    ("鲜明", "VIVD"),
    ("L.经典", "LCLASN"),
    ("平坦", "FLAT"),
    ("风景", "LAND"),
    ("肖像", "PORT"),
    ("单色", "MONO"),
    ("L.单色", "LMONO"),
    ("L.单色D", "LMONOD"),
    ("L.单色S", "LMONOS"),
    ("电影D2", "CNED2"),
    ("电影V2", "CNEV2"),
    ("Like709", "709L"),
    ("2100HLG", "2100HLG"),
)
STYLE_LABEL_TO_VALUE = dict(STYLE_CHOICES)


class LutToolError(Exception):
    """可预期的、面向用户的错误。"""


@dataclass(frozen=True)
class BakedFile:
    slot: int
    name: str
    path: Path
    size: int
    title: str
    grid: int


@dataclass
class BakeSummary:
    outputs: list[BakedFile] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    manifest_path: Optional[Path] = None
    batch_dir: Optional[Path] = None
    map_path: Optional[Path] = None


@dataclass(frozen=True)
class TitlePlan:
    source: Path
    default_title: str
    selected_title: str
    title: str
    style_code: int
    shortened: bool = False
    disambiguated: bool = False
    style_cleared: bool = False


def style_from_token(token: str) -> int:
    tok = token.strip().upper()
    tok = _STYLE_ALIASES.get(tok, tok)
    return STYLE_TAGS.index(tok) if tok in STYLE_TAGS else 0


def style_from_title(title: str) -> int:
    opening, closing = title.rfind("("), title.rfind(")")
    if opening < 0 or closing <= opening + 1:
        return 0
    token = title[opening + 1:closing].removesuffix("?")
    if token != token.strip():
        return 0
    return style_from_token(token)


def clear_title_style(title: str) -> str:
    """移除机内可识别为格调的末尾括号标签（如 Warm (STD) -> Warm）。"""
    while style_from_title(title):
        opening, closing = title.rfind("("), title.rfind(")")
        title = (title[:opening] + title[closing + 1:]).rstrip()
    return title or "LUT"


def truncate_title(text: str, limit: int = TITLE_BYTES) -> str:
    """按 UTF-8 字节上限截断，只保留完整字符。"""
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    return raw[:limit].decode("utf-8", errors="ignore")


def _path_key(path: Path) -> str:
    try:
        return str(path.resolve()).casefold()
    except OSError:
        return str(path).casefold()


@lru_cache(maxsize=512)
def cube_meta(path_str: str) -> tuple[str, str, int]:
    """读取 cube 头部的默认机内名称、原始 TITLE 与自动识别的照片格调码。"""
    path = Path(path_str)
    title: Optional[str] = None
    style = 0
    try:
        with path.open("r", encoding="utf-8-sig", errors="replace") as fh:
            for raw_line in fh:
                s = raw_line.strip()
                if not s:
                    continue
                if s[0] in "0123456789.-+":
                    break
                m = re.match(r"#\s*LUMIXPHOTOSTYLE\s+(\S+)", s, re.IGNORECASE)
                if m:
                    style = style_from_token(m.group(1))
                    continue
                parts = s.split()
                if parts and parts[0].upper() == "TITLE":
                    title = s[5:].strip().strip('"')
    except OSError:
        pass
    if not style and title:
        style = style_from_title(title)
    default_title = (title or "").strip() or path.stem.strip() or "LUT"
    return default_title, title or "", style


def build_title_plans(paths, title_overrides: Optional[dict] = None,
                      style_overrides: Optional[dict] = None) -> list[TitlePlan]:
    """按 S5助手 的命名规则生成机内名称：23 字节截短、重名 -2/-3、清格调标签。"""
    title_overrides = title_overrides or {}
    style_overrides = style_overrides or {}
    used: set[str] = set()
    plans: list[TitlePlan] = []
    for src in paths:
        src = Path(src)
        key = _path_key(src)
        default_title, _source_title, auto_style = cube_meta(str(src))
        style_sel = str(style_overrides.get(key, "AUTO") or "AUTO").strip().upper()
        if style_sel not in ("AUTO", "NONE") and style_sel not in STYLE_TAGS[1:]:
            raise LutToolError(f"照片格调无效：{style_sel}")
        if style_sel == "AUTO":
            style_code = auto_style
        elif style_sel == "NONE":
            style_code = 0
        else:
            style_code = style_from_token(style_sel)
        override = title_overrides.get(key)
        selected = (override.strip() if isinstance(override, str) and override.strip() else default_title)
        if re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]", selected):
            raise LutToolError(f"{src.name}：机内名称含有换行或无效字符，请重新输入。")
        clipped = truncate_title(selected).rstrip() or "LUT"
        base = clear_title_style(clipped) if style_sel == "NONE" else clipped
        base = base or "LUT"
        title = base
        disambiguated = False
        short = (clipped != selected)
        for number in count(1):
            suffix = "" if number == 1 else f"-{number}"
            if suffix:
                prefix = truncate_title(base, TITLE_BYTES - len(suffix.encode("utf-8"))).rstrip()
                if style_sel == "NONE":
                    prefix = clear_title_style(prefix)
                prefix = prefix or "LUT"
            else:
                prefix = base
            candidate = prefix + suffix
            nkey = unicodedata.normalize("NFC", candidate.casefold())
            if nkey not in used:
                used.add(nkey)
                title = candidate
                disambiguated = bool(suffix)
                if prefix != base:
                    short = True
                break
        plans.append(TitlePlan(
            source=src,
            default_title=default_title,
            selected_title=selected,
            title=title,
            style_code=style_code,
            shortened=short,
            disambiguated=disambiguated,
            style_cleared=(base != clipped),
        ))
    return plans


def _bake_script_path() -> Path:
    cands: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            cands.append(Path(meipass) / "tools" / "bake_s5l_gx9.py")
        cands.append(Path(sys.executable).resolve().parent / "tools" / "bake_s5l_gx9.py")
    else:
        cands.append(Path(__file__).resolve().parent.parent / "tools" / "bake_s5l_gx9.py")
    for p in cands:
        if p.is_file():
            return p
    raise LutToolError("找不到转换核心 tools/bake_s5l_gx9.py（请保持与仓库 tools 目录同级，或重新打包 exe）。")


_BAKE_MODULE = None


def _load_bake_module():
    global _BAKE_MODULE
    if _BAKE_MODULE is not None:
        return _BAKE_MODULE
    path = _bake_script_path()
    spec = importlib.util.spec_from_file_location("bake_s5l_gx9", str(path))
    if spec is None or spec.loader is None:
        raise LutToolError(f"无法加载转换核心：{path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _BAKE_MODULE = mod
    return mod


def validate_s5l(path: str | Path) -> tuple[int, str, int, int]:
    """校验 S5L1（大小 / magic / version / flags / CRC32），返回 (grid, title, size, style)。"""
    p = Path(path)
    raw = p.read_bytes()
    if len(raw) not in (S5L17_SIZE, S5L33_SIZE):
        raise LutToolError(f"{p.name}：输出文件大小不对（{len(raw)} B），转换可能失败。")
    magic, ver, flags, crc, title_b, reserved = struct.unpack_from("<4I24s24s", raw, 0)
    grid = 17 if len(raw) == S5L17_SIZE else 33
    want_flag = S5L_FLAG_YCBCR17 if grid == 17 else S5L_FLAG_YCBCR33
    if magic != S5L_MAGIC or ver != S5L_VERSION:
        raise LutToolError(f"{p.name}：输出文件头无效。")
    if (flags & (S5L_FLAG_BEEF9 | want_flag)) != (S5L_FLAG_BEEF9 | want_flag):
        raise LutToolError(f"{p.name}：输出格式标记无效。")
    if (zlib.crc32(raw[S5L_HEADER:]) & 0xFFFFFFFF) != crc:
        raise LutToolError(f"{p.name}：输出文件校验失败（CRC 不一致）。")
    title = title_b.split(b"\x00", 1)[0].decode("utf-8", errors="replace")
    return grid, title, len(raw), reserved[23]


def render_manifest(entries: dict[int, tuple[str, str]]) -> str:
    """生成 LUTS/S5L.TXT 清单文本。entries: slot -> (文件名, 标题)。"""
    lines = ["# LUTS manifest (1..64.S5L; generated by LUT转换工具)"]
    for slot in sorted(entries):
        name, title = entries[slot]
        title = (title or "").replace("\t", " ").strip()
        lines.append(f"{name}\t{title}" if title else name)
    return "\n".join(lines) + "\n"


def resolve_cubes(inputs) -> list[Path]:
    """把文件夹 / .cube 文件路径列表展开成待转换的 LUT 文件列表（保留输入顺序）。"""
    raw = [inputs] if isinstance(inputs, (str, os.PathLike)) else list(inputs)
    if not raw:
        raise LutToolError("请先拖入或选择 .cube 文件或文件夹。")
    found: list[Path] = []
    for item in raw:
        p = Path(item)
        if p.is_dir():
            found.extend(sorted(
                (q for q in p.iterdir() if q.is_file() and q.suffix.lower() in (".cube", ".vlt")),
                key=lambda q: q.name.lower(),
            ))
        elif p.is_file() and p.suffix.lower() in (".cube", ".vlt"):
            found.append(p)
        elif p.is_file():
            raise LutToolError(f"不支持的文件：{p.name}（只接受 .cube 文件或文件夹）。")
        else:
            raise LutToolError(f"路径不存在：{p}")
    seen: set[str] = set()
    unique: list[Path] = []
    for p in found:
        key = _path_key(p)
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def _validate_entries(entries: list[Path], start: int) -> None:
    if not entries:
        raise LutToolError("没有找到 .cube 文件。")
    vlts = [p.name for p in entries if p.suffix.lower() == ".vlt"]
    if vlts:
        raise LutToolError("目前只支持 .cube 文件，暂不支持 .vlt：\n" + "\n".join(vlts) +
                           "\n请先把 .VLT 转成 .cube。")
    if start < 1 or start + len(entries) - 1 > MAX_SLOTS:
        raise LutToolError(f"起始编号 {start} 加上 {len(entries)} 个 LUT 后超出了 1..{MAX_SLOTS} 的范围。")


def plan_outputs(inputs, out_dir: Path, start: int, overwrite: bool) -> list[tuple[Path, Path, int]]:
    """扫描输入（文件夹/文件列表），返回 [(cube 路径, 输出 S5L 路径, 槽位)]。"""
    entries = resolve_cubes(inputs)
    _validate_entries(entries, start)
    out_dir.mkdir(parents=True, exist_ok=True)
    plan: list[tuple[Path, Path, int]] = []
    conflicts: list[str] = []
    for i, src in enumerate(entries):
        slot = start + i
        dst = out_dir / f"{slot}.S5L"
        if dst.exists() and not overwrite:
            conflicts.append(dst.name)
        plan.append((src, dst, slot))
    if conflicts and not overwrite:
        raise LutToolError(f"输出文件夹里已经有这些文件：{'、'.join(conflicts)}。\n"
                           "如需覆盖，请确认覆盖后再转换。")
    return plan


def bake_paths(inputs, out_dir: str | Path, *, size: int = 17, start: int = 1,
               overwrite: bool = False,
               titles: Optional[dict] = None, styles: Optional[dict] = None,
               progress: Optional[Callable[[int, int, str], None]] = None) -> BakeSummary:
    """把文件夹/若干 .cube 文件批量烘焙到 out_dir：N.S5L + S5L.TXT。"""
    if size not in (17, 33):
        raise LutToolError("LUT 精度只能是 17 或 33。")
    entries = resolve_cubes(inputs)
    _validate_entries(entries, int(start))
    tplans = build_title_plans(entries, titles, styles)
    dst_dir = Path(out_dir)
    plan = plan_outputs(entries, dst_dir, int(start), overwrite)
    mod = _load_bake_module()
    summary = BakeSummary()
    manifest_entries: dict[int, tuple[str, str]] = {}

    for idx, ((src, dst, slot), tp) in enumerate(zip(plan, tplans), 1):
        if progress:
            progress(idx - 1, len(plan), src.name)
        try:
            blob = mod.make_s5l(src, title=tp.title, size=size, style=tp.style_code)
        except SystemExit as exc:
            raise LutToolError(f"{src.name}：{exc}") from exc
        except Exception as exc:
            raise LutToolError(f"{src.name}：转换失败（{exc}）") from exc
        if len(blob) not in (S5L17_SIZE, S5L33_SIZE):
            raise LutToolError(f"{src.name}：生成的数据大小异常（{len(blob)} B）。")
        tmp = dst.with_name(dst.name + ".tmp")
        tmp.write_bytes(blob)
        os.replace(tmp, dst)
        grid, title, file_size, style_byte = validate_s5l(dst)
        name = dst.name
        summary.outputs.append(BakedFile(slot=slot, name=name, path=dst, size=file_size,
                                         title=title, grid=grid))
        manifest_entries[slot] = (name, title)
        style_name = STYLE_TAGS[style_byte] if 0 <= style_byte < len(STYLE_TAGS) and style_byte else "未标注"
        summary.log.append(
            f"{src.name}  →  {name}  （{grid}³，{file_size:,} B，标题：{title or '无'}，格调：{style_name}）"
        )
        if progress:
            progress(idx, len(plan), src.name)

    manifest_path = dst_dir / "S5L.TXT"
    manifest_path.write_text(render_manifest(manifest_entries), encoding="utf-8")
    summary.manifest_path = manifest_path
    summary.log.append(f"清单已生成：{manifest_path}")
    return summary


def bake_cubes(cubes_dir: str | Path, out_dir: str | Path, *, size: int = 17, start: int = 1,
               overwrite: bool = False,
               titles: Optional[dict] = None, styles: Optional[dict] = None,
               progress: Optional[Callable[[int, int, str], None]] = None) -> BakeSummary:
    """把 cubes_dir 里的 .cube 批量烘焙到 out_dir：N.S5L + S5L.TXT。"""
    return bake_paths([cubes_dir], out_dir, size=size, start=start, overwrite=overwrite,
                      titles=titles, styles=styles, progress=progress)


def make_batch_dir(output_root: str | Path) -> Path:
    """在输出根目录下新建唯一的批次结果文件夹。"""
    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"S5L_{stamp}"
    for n in count(1):
        cand = root / (base if n == 1 else f"{base}_{n}")
        try:
            cand.mkdir()
            return cand
        except FileExistsError:
            continue
    raise LutToolError("无法创建批次结果文件夹。")


def convert_batch(inputs, output_root: str | Path, *, size: int = 17, start: int = 1,
                  titles: Optional[dict] = None, styles: Optional[dict] = None,
                  progress: Optional[Callable[[int, int, str], None]] = None) -> BakeSummary:
    """每批新建结果文件夹并转换，生成 N.S5L + S5L.TXT + MAP.TXT。"""
    if size not in (17, 33):
        raise LutToolError("LUT 精度只能是 17 或 33。")
    entries = resolve_cubes(inputs)
    _validate_entries(entries, int(start))
    tplans = build_title_plans(entries, titles, styles)
    root = Path(output_root)
    batch_dir = make_batch_dir(root)
    try:
        summary = bake_paths(entries, batch_dir, size=size, start=int(start),
                             titles=titles, styles=styles, progress=progress)
    except Exception as exc:
        try:
            (batch_dir / "FAILED.TXT").write_text(f"本批转换未全部完成：{exc}\n", encoding="utf-8")
        except OSError:
            pass
        raise LutToolError(f"本批转换未全部完成：{exc}\n部分结果可能保留在：{batch_dir}\n"
                           "请勿把这批文件当作完整结果。") from exc
    lines = ["S5L 文件\t机内名称\t照片格调\t源文件"]
    for out_file, tp, src in zip(summary.outputs, tplans, entries):
        style_name = (STYLE_TAGS[tp.style_code]
                      if 0 <= tp.style_code < len(STYLE_TAGS) and tp.style_code else "未标注")
        lines.append(f"{out_file.name}\t{out_file.title}\t{style_name}\t{src.name}")
    map_path = batch_dir / "MAP.TXT"
    map_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary.batch_dir = batch_dir
    summary.map_path = map_path
    summary.log.append(f"本批结果文件夹：{batch_dir}")
    return summary


# --------------------------------------------------------------------------------------- GUI

def _enable_windows_drop(root, callback) -> bool:
    """给 tkinter 顶层窗口启用 Windows 文件拖放（WM_DROPFILES），成功后返回 True。"""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
    except Exception:
        return False
    user32 = ctypes.windll.user32
    shell32 = ctypes.windll.shell32
    WM_DROPFILES = 0x0233
    GWLP_WNDPROC = -4
    try:
        root.update_idletasks()
        try:
            hwnd = int(root.wm_frame(), 16)
        except Exception:
            hwnd = user32.GetParent(root.winfo_id())
        if not hwnd:
            return False
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                                     wintypes.WPARAM, wintypes.LPARAM)
        set_long = user32.SetWindowLongPtrW
        set_long.restype = ctypes.c_void_p
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        call_proc = user32.CallWindowProcW
        call_proc.restype = LRESULT
        call_proc.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                              wintypes.WPARAM, wintypes.LPARAM]
        shell32.DragQueryFileW.restype = wintypes.UINT
        shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT,
                                           wintypes.LPWSTR, wintypes.UINT]
        shell32.DragFinish.argtypes = [ctypes.c_void_p]
        shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]

        state = {"old": None, "proc": None}

        def proc(h, msg, wp, lp):
            if msg == WM_DROPFILES:
                try:
                    hdrop = ctypes.c_void_p(wp)
                    count_n = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                    paths: list[str] = []
                    for i in range(count_n):
                        ln = shell32.DragQueryFileW(hdrop, i, None, 0)
                        if ln <= 0:
                            continue
                        buf = ctypes.create_unicode_buffer(ln + 1)
                        shell32.DragQueryFileW(hdrop, i, buf, ln + 1)
                        if buf.value:
                            paths.append(buf.value)
                    shell32.DragFinish(hdrop)
                    if paths:
                        root.after(0, lambda p=paths: callback(p))
                except Exception:
                    pass
                return 0
            return call_proc(state["old"], h, msg, wp, lp)

        wndproc = WNDPROC(proc)
        old = set_long(hwnd, GWLP_WNDPROC, ctypes.cast(wndproc, ctypes.c_void_p))
        state["old"] = old
        state["proc"] = wndproc
        root._dnd_state = state  # 防止回调被 GC
        shell32.DragAcceptFiles(hwnd, True)
        return True
    except Exception:
        return False


def _run_gui() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    BG = "#F5F6F8"
    CARD = "#FFFFFF"
    TEXT = "#1F2328"
    MUTED = "#59636E"
    ACCENT = "#2563EB"
    BORDER = "#D0D7DE"
    RED = "#B42318"

    root = tk.Tk()
    root.title("LUT 转换工具 · cube → S5L")
    root.geometry("1020x800")
    root.minsize(900, 700)
    root.configure(bg=BG)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=CARD, relief="flat")
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Card.TLabel", background=CARD, foreground=TEXT)
    style.configure("Muted.TLabel", background=CARD, foreground=MUTED)
    style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("Microsoft YaHei UI", 16, "bold"))
    style.configure("TCheckbutton", background=CARD)

    ttk.Label(root, text="LUT 转换工具", style="Title.TLabel").pack(anchor="w", padx=20, pady=(14, 2))
    ttk.Label(root, text="把 .cube 文件拖进窗口，批量转换成相机可用的 S5L 文件（只做本地转换，不写 SD 卡）",
              foreground=MUTED, background=BG).pack(anchor="w", padx=20, pady=(0, 8))

    out_var = tk.StringVar()
    size_var = tk.IntVar(value=17)
    start_var = tk.IntVar(value=1)
    status_var = tk.StringVar(value="就绪")
    auto_out = {"path": ""}
    queue_items: list[dict] = []
    state = {"running": False, "out_dir": None, "plans": []}

    # ---- 输入拖放区
    input_card = ttk.Frame(root, style="Card.TFrame")
    input_card.pack(fill="x", padx=20, pady=(0, 8))

    def _pick_input():
        d = filedialog.askdirectory(title="选择存放 .cube 文件的文件夹", parent=root)
        if d:
            _add_inputs([d])

    def _pick_files():
        files = filedialog.askopenfilenames(
            title="选择 .cube 文件（可多选）", parent=root,
            filetypes=[("Cube LUT", "*.cube"), ("所有文件", "*.*")],
        )
        if files:
            _add_inputs(list(files))

    def _suggest_output(paths: list[Path]) -> None:
        if not paths:
            return
        if out_var.get().strip() and out_var.get().strip() != auto_out["path"]:
            return
        first = paths[0]
        if first.is_dir():
            base = first.parent / (first.name + "_S5L")
        else:
            base = first.parent / "S5L输出"
        suggested = str(base)
        out_var.set(suggested)
        auto_out["path"] = suggested

    drop_zone = tk.Label(input_card, text="把 .cube 文件或文件夹拖到这里\n（也可以点击这里选择文件夹）",
                         bg="#EEF4FF", fg="#1D4ED8", height=3, relief="groove", bd=1,
                         cursor="hand2", font=("Microsoft YaHei UI", 11), justify="center")
    drop_zone.pack(fill="x", padx=16, pady=(12, 6))
    drop_zone.bind("<Button-1>", lambda _e: _pick_input())

    row_in = ttk.Frame(input_card, style="Card.TFrame")
    row_in.pack(fill="x", padx=16, pady=(0, 12))
    ttk.Button(row_in, text="选择文件夹…", command=_pick_input, width=14).pack(side="left")
    ttk.Button(row_in, text="选择 .cube 文件…", command=_pick_files, width=16).pack(side="left", padx=(8, 0))
    clear_btn = ttk.Button(row_in, text="清空队列", command=lambda: _clear_queue())
    clear_btn.pack(side="left", padx=(8, 0))
    queue_count_label = ttk.Label(row_in, text="队列：0 个文件", style="Muted.TLabel")
    queue_count_label.pack(side="left", padx=(12, 0))
    ttk.Label(row_in, text="最多 64 个（对应机内 LUT 槽位）", style="Muted.TLabel").pack(side="left", padx=(8, 0))

    # ---- 转换队列
    queue_card = ttk.Frame(root, style="Card.TFrame")
    queue_card.pack(fill="x", padx=20, pady=(0, 8))
    hdr = tk.Frame(queue_card, bg=CARD)
    hdr.pack(fill="x", padx=12, pady=(8, 2))
    tk.Label(hdr, text="源文件", bg=CARD, fg=MUTED, font=("Microsoft YaHei UI", 9),
             width=28, anchor="w").grid(row=0, column=0, sticky="w")
    tk.Label(hdr, text="机内名称（可编辑，最多 23 个 UTF-8 字节）", bg=CARD, fg=MUTED,
             font=("Microsoft YaHei UI", 9), anchor="w").grid(row=0, column=1, sticky="w")
    tk.Label(hdr, text="照片格调", bg=CARD, fg=MUTED, font=("Microsoft YaHei UI", 9),
             anchor="w").grid(row=0, column=2, sticky="w", padx=(8, 0))
    tk.Label(hdr, text="输出文件名", bg=CARD, fg=MUTED, font=("Microsoft YaHei UI", 9),
             anchor="w").grid(row=0, column=3, sticky="w", padx=(8, 0))
    hdr.grid_columnconfigure(1, weight=1)

    queue_wrap = tk.Frame(queue_card, bg=CARD)
    queue_wrap.pack(fill="x", padx=12, pady=(0, 10))
    queue_canvas = tk.Canvas(queue_wrap, height=210, bg=CARD, highlightthickness=0)
    qscroll = ttk.Scrollbar(queue_wrap, orient="vertical", command=queue_canvas.yview)
    queue_canvas.configure(yscrollcommand=qscroll.set)
    queue_canvas.pack(side="left", fill="both", expand=True)
    qscroll.pack(side="right", fill="y")
    qinner = tk.Frame(queue_canvas, bg=CARD)
    qwin = queue_canvas.create_window((0, 0), window=qinner, anchor="nw")
    qinner.bind("<Configure>", lambda _e: queue_canvas.configure(scrollregion=queue_canvas.bbox("all")))
    queue_canvas.bind("<Configure>", lambda e: queue_canvas.itemconfigure(qwin, width=e.width))

    def _on_wheel(event):
        try:
            queue_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass

    queue_canvas.bind("<Enter>", lambda _e: root.bind_all("<MouseWheel>", _on_wheel))
    queue_canvas.bind("<Leave>", lambda _e: root.unbind_all("<MouseWheel>"))

    # ---- 输出与选项
    opt_card = ttk.Frame(root, style="Card.TFrame")
    opt_card.pack(fill="x", padx=20, pady=(0, 8))

    out_row = ttk.Frame(opt_card, style="Card.TFrame")
    out_row.pack(fill="x", padx=16, pady=(10, 4))
    ttk.Label(out_row, text="输出文件夹", style="Card.TLabel",
              font=("Microsoft YaHei UI", 10, "bold")).pack(side="left")
    ttk.Label(out_row, text="（每批自动新建 S5L_日期_时间 子文件夹）", style="Muted.TLabel").pack(side="left", padx=(6, 8))

    def _pick_output():
        d = filedialog.askdirectory(title="选择输出根目录", parent=root)
        if d:
            out_var.set(d)
            auto_out["path"] = ""

    out_entry_row = ttk.Frame(opt_card, style="Card.TFrame")
    out_entry_row.pack(fill="x", padx=16, pady=(0, 8))
    ttk.Entry(out_entry_row, textvariable=out_var).pack(side="left", fill="x", expand=True)
    ttk.Button(out_entry_row, text="浏览…", command=_pick_output, width=9).pack(side="left", padx=(8, 0))

    row_opt = ttk.Frame(opt_card, style="Card.TFrame")
    row_opt.pack(fill="x", padx=16, pady=(0, 4))
    ttk.Label(row_opt, text="采样网格：", style="Card.TLabel").pack(side="left")
    ttk.Radiobutton(row_opt, text="17³ 标准（推荐）", variable=size_var, value=17).pack(side="left", padx=(0, 12))
    ttk.Radiobutton(row_opt, text="33³ 精细（GX9 无额外收益）", variable=size_var, value=33).pack(side="left", padx=(0, 18))
    ttk.Label(row_opt, text="起始编号：", style="Card.TLabel").pack(side="left")
    start_spin = ttk.Spinbox(row_opt, from_=1, to=64, textvariable=start_var, width=5)
    start_spin.pack(side="left", padx=(0, 6))
    ttk.Label(row_opt, text="（对应卡上 1.S5L..64.S5L）", style="Muted.TLabel").pack(side="left")

    ttk.Label(opt_card, text="提示：GX9 使用 delta 采样，超范围颜色按 GX9 规则保留；输出文件名必须是槽位号 N.S5L。",
              style="Muted.TLabel").pack(anchor="w", padx=16, pady=(2, 10))

    # ---- 操作栏与日志
    action = ttk.Frame(root, style="TFrame")
    action.pack(fill="x", padx=20, pady=(0, 6))
    start_btn = ttk.Button(action, text="开始转换")
    start_btn.pack(side="left")
    open_out_btn = ttk.Button(action, text="打开结果文件夹", state="disabled")
    open_out_btn.pack(side="left", padx=(8, 0))

    pb = ttk.Progressbar(root, mode="determinate", maximum=100)
    pb.pack(fill="x", padx=20, pady=(0, 3))
    ttk.Label(root, textvariable=status_var, background=BG, foreground=MUTED).pack(anchor="w", padx=20, pady=(0, 6))

    log_frame = ttk.Frame(root, style="TFrame")
    log_frame.pack(fill="both", expand=True, padx=20, pady=(0, 12))
    log_box = tk.Text(log_frame, height=6, wrap="word", bg=CARD, fg=TEXT, relief="solid",
                      borderwidth=1, highlightthickness=1, highlightbackground=BORDER,
                      font=("Consolas", 9))
    scroll = ttk.Scrollbar(log_frame, orient="vertical", command=log_box.yview)
    log_box.configure(yscrollcommand=scroll.set)
    log_box.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    log_box.insert("end", "提示：把 .cube 文件或文件夹拖进窗口；机内名称可直接修改，中文会按 UTF-8 写入（最多 23 字节）。\n")
    log_box.configure(state="disabled")

    q: "queue.Queue[tuple]" = queue.Queue()

    def log_line(text: str):
        log_box.configure(state="normal")
        log_box.insert("end", text + "\n")
        log_box.see("end")
        log_box.configure(state="disabled")

    def _update_drop_text():
        if queue_items:
            drop_zone.configure(text=f"已加入 {len(queue_items)} 个 .cube 文件\n继续拖入可追加到队列，或点击这里添加文件夹")
        else:
            drop_zone.configure(text="把 .cube 文件或文件夹拖到这里\n（也可以点击这里选择文件夹）")
        queue_count_label.configure(text=f"队列：{len(queue_items)} 个文件")

    def _item_style_value(item) -> str:
        return STYLE_LABEL_TO_VALUE.get(item["style_var"].get(), "AUTO")

    def _compute_plans(show_error: bool = False):
        if not queue_items:
            state["plans"] = []
            return []
        paths = [it["path"] for it in queue_items]
        titles = {it["key"]: it["title_var"].get() for it in queue_items}
        styles = {it["key"]: _item_style_value(it) for it in queue_items}
        try:
            plans = build_title_plans(paths, titles, styles)
        except LutToolError as exc:
            if show_error:
                messagebox.showerror("名称/格调错误", str(exc), parent=root)
            return None
        state["plans"] = plans
        return plans

    def _update_row_hints():
        plans = _compute_plans()
        try:
            start = int(start_var.get())
        except Exception:
            start = 1
        for idx, item in enumerate(queue_items):
            selected = item["title_var"].get().strip() or item.get("default_title", "LUT")
            nbytes = len(selected.encode("utf-8"))
            hint = f"{nbytes} / 23 字节"
            fg = MUTED
            if plans is not None and idx < len(plans):
                tp = plans[idx]
                if tp.title != selected:
                    hint += f"  →  实际显示「{tp.title}」"
                if tp.shortened or tp.disambiguated or nbytes > 23:
                    fg = RED
                if tp.style_cleared:
                    hint += "（已清除格调标签）"
            elif nbytes > 23:
                fg = RED
            item["hint_label"].configure(text=hint, fg=fg)
            item["out_label"].configure(text=f"{start + idx}.S5L")

    def _render_queue():
        for child in qinner.winfo_children():
            child.destroy()
        try:
            cur_start = int(start_var.get())
        except Exception:
            cur_start = 1
        if not queue_items:
            tk.Label(qinner, text="还没有文件，把 .cube 文件或文件夹拖进来", bg=CARD, fg=MUTED,
                     font=("Microsoft YaHei UI", 10)).pack(pady=36)
            _update_drop_text()
            _update_row_hints()
            return
        for idx, item in enumerate(queue_items):
            row = tk.Frame(qinner, bg=CARD)
            row.pack(fill="x", pady=2)
            row.grid_columnconfigure(1, weight=1)

            src_lbl = tk.Label(row, text=item["path"].name, bg=CARD, fg=TEXT,
                               font=("Microsoft YaHei UI", 10), width=28, anchor="w")
            src_lbl.grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
            src_lbl.bind("<Enter>", lambda _e, p=item["path"]: status_var.set(str(p)))
            src_lbl.bind("<Leave>", lambda _e: status_var.set("就绪"))

            title_box = tk.Frame(row, bg=CARD)
            title_box.grid(row=0, column=1, sticky="ew", padx=(0, 6), pady=3)
            ttk.Entry(title_box, textvariable=item["title_var"]).pack(fill="x")
            hint_lbl = tk.Label(title_box, text="", bg=CARD, fg=MUTED, anchor="w",
                                font=("Microsoft YaHei UI", 8))
            hint_lbl.pack(fill="x", pady=(1, 0))
            item["hint_label"] = hint_lbl

            cb = ttk.Combobox(row, textvariable=item["style_var"], values=[c[0] for c in STYLE_CHOICES],
                              state="readonly", width=11)
            cb.grid(row=0, column=2, padx=(0, 8), pady=4)
            cb.bind("<<ComboboxSelected>>", lambda _e: _update_row_hints())

            out_lbl = tk.Label(row, text=f"{cur_start + idx}.S5L", bg=CARD,
                               fg=ACCENT, font=("Microsoft YaHei UI", 10, "bold"), width=8, anchor="w")
            out_lbl.grid(row=0, column=3, padx=(0, 6))
            item["out_label"] = out_lbl

            restore_btn = ttk.Button(row, text="恢复", width=5,
                                     command=lambda it=item: _restore_title(it))
            restore_btn.grid(row=0, column=4, padx=(0, 4))
            remove_btn = ttk.Button(row, text="移除", width=5,
                                    command=lambda it=item: _remove_item(it))
            remove_btn.grid(row=0, column=5, padx=(0, 4))
        _update_drop_text()
        _update_row_hints()

    def _restore_title(item):
        item["title_var"].set(item["default_title"])
        _update_row_hints()

    def _remove_item(item):
        try:
            queue_items.remove(item)
        except ValueError:
            return
        _render_queue()

    def _clear_queue():
        if state["running"]:
            return
        queue_items.clear()
        _render_queue()

    def _add_inputs(raw_paths):
        if state["running"]:
            return
        new_paths: list[Path] = []
        skipped: list[str] = []
        for raw in raw_paths:
            p = Path(raw)
            if p.is_dir():
                cubes = sorted(
                    (q for q in p.iterdir() if q.is_file() and q.suffix.lower() in (".cube", ".vlt")),
                    key=lambda q: q.name.lower(),
                )
                for c in cubes:
                    if c.suffix.lower() == ".vlt":
                        skipped.append(c.name)
                    else:
                        new_paths.append(c)
            elif p.is_file() and p.suffix.lower() == ".cube":
                new_paths.append(p)
            elif p.is_file():
                skipped.append(p.name)
        existing = {it["key"] for it in queue_items}
        added = 0
        for p in new_paths:
            key = _path_key(p)
            if key in existing:
                continue
            if len(queue_items) >= MAX_SLOTS:
                messagebox.showwarning("队列已满", f"最多只能转换 {MAX_SLOTS} 个 LUT（对应机内 1..64 槽位）。",
                                       parent=root)
                break
            default_title, _src_title, _auto_style = cube_meta(str(p))
            title_var = tk.StringVar(value=default_title)
            title_var.trace_add("write", lambda *_args: _update_row_hints())
            style_var = tk.StringVar(value=STYLE_CHOICES[0][0])
            queue_items.append({
                "path": p,
                "key": key,
                "default_title": default_title,
                "title_var": title_var,
                "style_var": style_var,
            })
            existing.add(key)
            added += 1
        if added:
            _suggest_output([p for p in raw_paths if Path(p).exists()])
            _render_queue()
        else:
            _render_queue()
        if skipped:
            status_var.set("已跳过不支持的文件：" + "、".join(skipped[:4]))
        elif added:
            status_var.set(f"已加入 {added} 个 LUT")
        elif raw_paths:
            messagebox.showinfo("没有可添加的文件", "没有找到新的 .cube 文件（或已经在队列中）。", parent=root)

    def poll():
        try:
            while True:
                kind, payload = q.get_nowait()
                if kind == "progress":
                    done, total, name = payload
                    pb["value"] = (done / total * 100) if total else 0
                    status_var.set(f"正在转换 {done}/{total}：{name}" if done < total else f"已完成 {total} 个")
                elif kind == "log":
                    log_line(payload)
                elif kind == "done":
                    summary = payload
                    state["running"] = False
                    start_btn.configure(state="normal")
                    pb["value"] = 100
                    status_var.set(f"完成：已转换 {len(summary.outputs)} 个 LUT")
                    for ln in summary.log:
                        log_line(ln)
                    state["out_dir"] = summary.batch_dir
                    open_out_btn.configure(state="normal" if state["out_dir"] else "disabled")
                    log_line("")
                    messagebox.showinfo(
                        "转换完成",
                        f"已转换 {len(summary.outputs)} 个 LUT。\n\n"
                        f"结果文件夹：\n{summary.batch_dir}\n\n"
                        "把里面的 .S5L 文件和 S5L.TXT 拷到 SD 卡的 LUTS 文件夹即可；\n"
                        "MAP.TXT 是源文件与机内名称的对照表。",
                        parent=root)
                elif kind == "error":
                    state["running"] = False
                    start_btn.configure(state="normal")
                    status_var.set("转换失败")
                    log_line("错误：" + str(payload))
                    messagebox.showerror("转换失败", str(payload), parent=root)
        except queue.Empty:
            pass
        root.after(100, poll)

    def worker(paths: list[str], dst_root: str, size: int, start: int,
               titles: dict, styles: dict):
        try:
            summary = convert_batch(
                paths, dst_root, size=size, start=start, titles=titles, styles=styles,
                progress=lambda d, t, n: q.put(("progress", (d, t, n))),
            )
            q.put(("done", summary))
        except LutToolError as exc:
            q.put(("error", str(exc)))
        except Exception as exc:
            q.put(("error", f"发生未预期的错误：{exc}"))

    def on_start():
        if state["running"]:
            return
        if not queue_items:
            messagebox.showwarning("缺少输入", "请先把 .cube 文件或文件夹拖进窗口，或点击选择。", parent=root)
            return
        dst_root = out_var.get().strip()
        if not dst_root:
            messagebox.showwarning("缺少输出", "请选择输出文件夹。", parent=root)
            return
        try:
            size = int(size_var.get())
            start = int(start_var.get())
        except Exception:
            messagebox.showerror("选项错误", "精度或起始编号无效。", parent=root)
            return
        if start < 1 or start > MAX_SLOTS:
            messagebox.showerror("起始编号错误", "起始编号必须在 1 到 64 之间。", parent=root)
            return
        if start + len(queue_items) - 1 > MAX_SLOTS:
            messagebox.showerror("超出槽位范围",
                                 f"从第 {start} 个开始放 {len(queue_items)} 个会超过 64 个槽位。", parent=root)
            return
        plans = _compute_plans(show_error=True)
        if plans is None:
            return
        paths = [it["path"] for it in queue_items]
        titles = {it["key"]: it["title_var"].get() for it in queue_items}
        styles = {it["key"]: _item_style_value(it) for it in queue_items}
        state["running"] = True
        start_btn.configure(state="disabled")
        open_out_btn.configure(state="disabled")
        pb["value"] = 0
        status_var.set("准备转换…")
        log_line("")
        log_line(f"开始转换：{len(paths)} 个 LUT，{size}³，从第 {start} 个开始；结果将保存到 {dst_root} 下新建的子文件夹")
        threading.Thread(
            target=worker,
            args=([str(p) for p in paths], dst_root, size, start, titles, styles),
            daemon=True,
        ).start()

    start_btn.configure(command=on_start)

    def open_output():
        out = state.get("out_dir")
        if out and Path(out).is_dir():
            try:
                os.startfile(str(out))  # type: ignore[attr-defined]
            except Exception as exc:
                messagebox.showerror("无法打开", str(exc), parent=root)

    open_out_btn.configure(command=open_output)

    def _on_start_trace(*_args):
        _update_row_hints()

    start_var.trace_add("write", _on_start_trace)
    _render_queue()

    root.update_idletasks()
    _enable_windows_drop(root, _add_inputs)
    root.after(100, poll)
    root.mainloop()
    return 0


def _selftest(report_path: str) -> int:
    """打包自检：在临时目录合成一个 cube 并完整转换，把结果写入 report_path。"""
    import tempfile

    d = Path(tempfile.mkdtemp(prefix="lut-selftest-"))
    src = d / "cubes"
    src.mkdir()
    n = 17
    lines = ['TITLE "SelfTest"', f"LUT_3D_SIZE {n}", "DOMAIN_MIN 0.0 0.0 0.0", "DOMAIN_MAX 1.0 1.0 1.0"]
    for b in range(n):
        for g in range(n):
            for r in range(n):
                lines.append(f"{r/(n-1):.6f} {g/(n-1):.6f} {b/(n-1):.6f}")
    (src / "selftest.cube").write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        res = convert_batch(src, d / "out", size=17, start=1)
        o = res.outputs[0]
        ok = (o.name == "1.S5L" and o.grid == 17 and o.title == "SelfTest"
              and o.size == S5L17_SIZE and (res.batch_dir / "S5L.TXT").is_file()
              and (res.batch_dir / "MAP.TXT").is_file())
        report = f"ok={ok} name={o.name} grid={o.grid} size={o.size} title={o.title!r}\n"
        rc = 0 if ok else 1
    except Exception as exc:
        report = f"ok=False error={exc}\n"
        rc = 1
    Path(report_path).write_text(report, encoding="utf-8")
    return rc


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":
        sys.exit(_selftest(sys.argv[2]))
    sys.exit(_run_gui())
