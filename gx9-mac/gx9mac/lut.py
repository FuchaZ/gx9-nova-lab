# -*- coding: utf-8 -*-
"""直接 .cube 模式：读取/校验 .cube，写入 TITLE，以及机内名称规划。

与 gx9-win/src/Core/CubeFile.cs + LutNaming.cs 行为一致：
  * 只接受纯 3D .cube（LUT_3D_SIZE 2..65，数据行数 = N³，不含 LUT_1D_SIZE）；
  * 写入 SD 卡时在文件最前面写入 TITLE "机内名称"（UTF-8，最多 25 字节），
    移除原头部 TITLE 与 BOM，其余字节原样保留；
  * 机内名称默认取 TITLE（没有则文件名），同批重名自动 -2/-3。
"""

from __future__ import annotations

import os
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .fsutil import ToolError

TITLE_MAX_BYTES = 25
MAX_NAME_BYTES = 55


@dataclass
class CubeInfo:
    size: int
    rows: int
    title: str = ""


def _try_num(s: str) -> bool:
    try:
        float(s)
        return True
    except (TypeError, ValueError):
        return False


def read_cube(path: str | Path) -> CubeInfo:
    """完整校验一个 .cube：有 LUT_3D_SIZE（2..65）、不含 1D shaper、数据行数 = N³。"""
    p = Path(path)
    size = None
    rows = 0
    title = ""
    try:
        with open(p, "r", encoding="utf-8-sig", errors="replace") as f:
            for raw in f:
                s = raw.lstrip("\ufeff").strip()
                if not s or s.startswith("#"):
                    continue
                parts = s.split()
                if not parts:
                    continue
                key = parts[0].upper()
                if key == "TITLE":
                    title = s[5:].strip().strip('"') if len(s) > 5 else ""
                    continue
                if key == "LUT_3D_SIZE":
                    if len(parts) > 1:
                        try:
                            size = int(parts[1])
                        except ValueError:
                            pass
                    continue
                if key == "LUT_1D_SIZE":
                    raise ToolError(
                        p.name + "：这是带 1D shaper 的 LUT（含 LUT_1D_SIZE），相机不支持。"
                        "请用 Resolve 等工具导出为纯 3D .cube。")
                if key in ("DOMAIN_MIN", "DOMAIN_MAX", "LUT_3D_INPUT_RANGE", "LUT_1D_INPUT_RANGE"):
                    continue
                if len(parts) >= 3 and _try_num(parts[0]) and _try_num(parts[1]) and _try_num(parts[2]):
                    rows += 1
    except OSError as ex:
        raise ToolError("无法读取 %s：%s" % (p.name, ex))
    if size is None:
        raise ToolError(p.name + "：文件里没有 LUT_3D_SIZE，不是有效的 3D LUT。")
    if size < 2 or size > 65:
        raise ToolError("%s：LUT_3D_SIZE=%d，超出 2..65 的范围。" % (p.name, size))
    expected = size * size * size
    if rows != expected:
        raise ToolError("%s：读到 %d 行数据，但 %d³ 应该是 %d 行。文件可能被截断或格式不对。"
                        % (p.name, rows, size, expected))
    return CubeInfo(size=size, rows=rows, title=title or "")


def clean_title(title: str) -> str:
    """去掉标题里的控制字符与双引号，避免破坏 TITLE "..." 行。"""
    out = []
    for ch in (title or ""):
        o = ord(ch)
        if o < 0x20 or o == 0x7F or ch == '"':
            continue
        if ch in ("\u2028", "\u2029"):
            continue
        out.append(ch)
    return "".join(out).strip()


def truncate_utf8(text: str, limit: int) -> bytes:
    b = (text or "").encode("utf-8")
    if len(b) <= limit:
        return b
    n = limit
    while n > 0:
        try:
            b[:n].decode("utf-8")
            break
        except UnicodeDecodeError:
            n -= 1
    return b[:n]


def expected_title(title: str) -> str:
    """WithTitle 实际写入文件的机内名称（清洗 + 25 字节 UTF-8 截断后）。"""
    tb = truncate_utf8(clean_title(title), TITLE_MAX_BYTES)
    if not tb:
        tb = truncate_utf8("LUT", TITLE_MAX_BYTES)
    return tb.decode("utf-8")


def _first_token(line: str) -> str:
    for i, ch in enumerate(line):
        if ch in (" ", "\t"):
            return line[:i]
    return line


_HEADER_KEYS = {"LUT_3D_SIZE", "DOMAIN_MIN", "DOMAIN_MAX", "LUT_3D_INPUT_RANGE", "LUT_1D_INPUT_RANGE"}


def with_title(src: bytes, title: str) -> bytes:
    """生成写入 SD 卡的 .cube 副本：最前面写入 TITLE，移除旧 TITLE 行与 BOM，其余字节保持原样。"""
    if not src:
        raise ToolError("LUT 文件是空的。")
    title_line = ('TITLE "' + expected_title(title) + '"').encode("utf-8")
    start = 3 if (len(src) >= 3 and src[:3] == b"\xef\xbb\xbf") else 0

    title_ranges: list[tuple[int, int]] = []
    pos = start
    n = len(src)
    while pos < n:
        line_end = pos
        while line_end < n and src[line_end] not in (0x0D, 0x0A):
            line_end += 1
        nxt = line_end
        if nxt < n and src[nxt] == 0x0D:
            nxt += 1
        if nxt < n and src[nxt] == 0x0A:
            nxt += 1
        try:
            line = src[pos:line_end].decode("utf-8", errors="replace").strip().lstrip("\ufeff")
        except Exception:  # noqa: BLE001
            line = ""
        if line and not line.startswith("#"):
            token = _first_token(line).upper()
            if token == "TITLE":
                title_ranges.append((pos, nxt))
                pos = nxt
                continue
            if token in _HEADER_KEYS:
                pos = nxt
                continue
            break  # 数据行开始：头部结束
        pos = nxt

    out = bytearray(title_line)
    out.append(0x0A)
    cursor = start
    for r0, r1 in title_ranges:
        if r1 <= cursor:
            continue
        if r0 > cursor:
            out.extend(src[cursor:r0])
        cursor = r1
    if cursor < n:
        out.extend(src[cursor:])
    return bytes(out)


def has_cube_ext(name: str) -> bool:
    """扩展名是否为固件支持的 .cube 或 .CUB（忽略大小写；注意 .CUB 少一个 e）。"""
    if not name:
        return False
    dot = name.rfind(".")
    if dot <= 0:
        return False
    return name[dot:].lower() in (".cube", ".cub")


def is_valid_card_name(name: str) -> bool:
    """卡上 LUTS/ 下 .cube / .CUB 文件名是否会被固件收录（任意名称、最长 55 字节、非隐藏）。"""
    if not name:
        return False
    if name.startswith("."):
        return False
    nb = len(name.encode("utf-8"))
    if nb < 5 or nb > MAX_NAME_BYTES:
        return False
    for ch in name:
        if ord(ch) < 0x20 or ch in ("/", "\\", ":"):
            return False
    return has_cube_ext(name)


def is_cube_or_s5l(name: str) -> bool:
    if not name:
        return False
    return has_cube_ext(name) or name.lower().endswith(".s5l")


# ------------------------------------------------------------------ 机内名称规划

def key(path: str | Path) -> str:
    try:
        return str(Path(path).resolve()).lower()
    except OSError:
        return str(path or "").lower()


def truncate_title(text: str, limit: int = TITLE_MAX_BYTES) -> str:
    if text is None:
        return ""
    b = text.encode("utf-8")
    if len(b) <= limit:
        return text
    n = limit
    while n > 0:
        try:
            b[:n].decode("utf-8")
            break
        except UnicodeDecodeError:
            n -= 1
    return b[:n].decode("utf-8")


def read_cube_title(path: str | Path) -> str:
    """只读 .cube 头部（注释/参数区）里的 TITLE，找不到返回空串。"""
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            for raw in f:
                s = raw.lstrip("\ufeff").strip()
                if not s:
                    continue
                c = s[0]
                if c in "0123456789.-+":
                    break
                if c == "#":
                    continue
                first = _first_token(s)
                if first.upper() == "TITLE":
                    v = s[5:].strip() if len(s) > 5 else ""
                    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                        v = v[1:-1]
                    return v.strip()
    except OSError:
        pass
    return ""


def read_meta(path: str | Path) -> dict:
    p = Path(path)
    title = read_cube_title(p)
    default = (title or "").strip() or p.stem or "LUT"
    return {
        "source": str(path),
        "file_name": p.name,
        "default_title": default,
        "source_title": title or "",
        "selected_title": default,
        "title": truncate_title(default, TITLE_MAX_BYTES),
        "shortened": False,
        "disambiguated": False,
    }


def _has_invalid_title_chars(s: str) -> bool:
    for c in (s or ""):
        o = ord(c)
        if o < 0x20 or (0x7F <= o <= 0x9F) or c in ("\u2028", "\u2029"):
            return True
    return False


def build_plans(paths, title_overrides: dict | None = None) -> list[dict]:
    plans: list[dict] = []
    used: set[str] = set()
    overrides = title_overrides or {}
    for path in paths:
        tp = read_meta(path)
        k = key(path)
        title_ov = overrides.get(k, "")
        selected = title_ov.strip() if title_ov else tp["default_title"]
        if not selected:
            selected = tp["default_title"]
        if _has_invalid_title_chars(selected):
            raise ToolError(tp["file_name"] + "：机内名称含有换行或无效字符，请重新输入。")
        tp["selected_title"] = selected
        clipped = truncate_title(selected, TITLE_MAX_BYTES).rstrip()
        if not clipped:
            clipped = "LUT"
        tp["shortened"] = (clipped != selected)

        title = clipped
        disambiguated = False
        number = 1
        while True:
            suffix = "" if number == 1 else ("-%d" % number)
            prefix = clipped
            if suffix:
                limit = TITLE_MAX_BYTES - len(suffix.encode("utf-8"))
                prefix = truncate_title(clipped, max(1, limit)).rstrip()
                if not prefix:
                    prefix = "LUT"
            candidate = prefix + suffix
            nkey = unicodedata.normalize("NFC", candidate).lower()
            if nkey not in used:
                used.add(nkey)
                title = candidate
                disambiguated = bool(suffix)
                if prefix != clipped:
                    tp["shortened"] = True
                break
            number += 1
        tp["title"] = title
        tp["disambiguated"] = disambiguated
        plans.append(tp)
    return plans
