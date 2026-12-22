# -*- coding: utf-8 -*-
"""LUT 烘焙与命名/格调规则（bake_s5l_gx9.py + gx9-win LutBaker/LutNaming 的 Python 移植）。

只使用 Python 标准库；输出与 C# 版逐字节一致（同一 double 运算顺序 + 相同 CRC32）。
"""

from __future__ import annotations

import math
import re
import struct
import unicodedata
from pathlib import Path

from .fsutil import ToolError

S5L_MAGIC = 0x314C3553  # "S5L1"
S5L_VERSION = 1
FLAG_BEEF9 = 0x01
FLAG_YCBCR17 = 0x02
FLAG_YCBCR33 = 0x04
HEADER_SIZE = 64
BEEF_SIZE = 2944
BODY_OFFSET = HEADER_SIZE + BEEF_SIZE
GRID17 = 17
GRID33 = 33
SIZE17 = HEADER_SIZE + BEEF_SIZE + GRID17 * GRID17 * GRID17 * 4
SIZE33 = HEADER_SIZE + BEEF_SIZE + GRID33 * GRID33 * GRID33 * 4

STYLE_TAGS = [
    "", "VLOG", "STD", "NAT", "VIVD", "LCLASN", "FLAT", "LAND", "PORT",
    "MONO", "LMONO", "LMONOD", "LMONOS", "CNED2", "CNEV2", "709L", "2100HLG",
]

_STYLE_ALIASES = {
    "V-LOG": "VLOG", "V_LOG": "VLOG", "STANDARD": "STD", "NATURAL": "NAT",
    "VIVID": "VIVD", "SCENERY": "LAND", "LANDSCAPE": "LAND", "PORTRAIT": "PORT",
    "LIKE709": "709L", "HLG": "2100HLG", "2100HLGF": "2100HLG",
}


def style_name(style: int) -> str:
    if 0 <= style < len(STYLE_TAGS):
        t = STYLE_TAGS[style]
        return "none" if not t else t.lower()
    return str(style)


def style_from_token(token: str) -> int:
    t = (token or "").strip().upper()
    t = _STYLE_ALIASES.get(t, t)
    try:
        return STYLE_TAGS.index(t)
    except ValueError:
        return 0


def _parse_float(s: str):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


class Cube:
    def __init__(self):
        self.size = 0
        self.rows: list[tuple[float, float, float]] = []
        self.domain_min = [0.0, 0.0, 0.0]
        self.domain_max = [1.0, 1.0, 1.0]
        self.title = ""
        self.photo_style = 0
        self.source = ""


def _parse3(parts, fallback):
    if len(parts) < 4:
        return fallback
    a, b, c = _parse_float(parts[1]), _parse_float(parts[2]), _parse_float(parts[3])
    if a is None or b is None or c is None:
        return fallback
    return [a, b, c]


def read_photo_style(cube_path: str | Path) -> int:
    try:
        with open(cube_path, "r", encoding="utf-8-sig", errors="replace") as f:
            for raw in f:
                s = raw.lstrip("\ufeff").strip()
                if not s:
                    continue
                if s[0] in "0123456789.-+":
                    break
                m = re.search(r"#\s*LUMIXPHOTOSTYLE\s+(\S+)", s, re.IGNORECASE)
                if m:
                    return style_from_token(m.group(1))
    except OSError:
        return 0
    return 0


def read_cube(path: str | Path) -> Cube:
    p = Path(path)
    cube = Cube()
    cube.source = str(p)
    cube.title = p.stem
    size = None
    dmin = [0.0, 0.0, 0.0]
    dmax = [1.0, 1.0, 1.0]
    text = p.read_text(encoding="utf-8-sig", errors="replace")
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if not parts:
            continue
        key = parts[0].upper()
        if key == "TITLE":
            cube.title = s[5:].strip().strip('"') if len(s) > 5 else ""
            continue
        if key == "LUT_3D_SIZE":
            if len(parts) > 1:
                try:
                    size = int(parts[1])
                except ValueError:
                    pass
            continue
        if key == "LUT_1D_SIZE":
            raise ToolError(p.name + "：这是带 1D shaper 的 LUT，相机不支持。请用 Resolve 等工具导出为纯 3D .cube。")
        if key == "DOMAIN_MIN":
            dmin = _parse3(parts, dmin)
            continue
        if key == "DOMAIN_MAX":
            dmax = _parse3(parts, dmax)
            continue
        if key == "LUT_3D_INPUT_RANGE":
            if len(parts) >= 3:
                lo = _parse_float(parts[1])
                hi = _parse_float(parts[2])
                if lo is not None and hi is not None:
                    dmin = [lo, lo, lo]
                    dmax = [hi, hi, hi]
            continue
        if key == "LUT_1D_INPUT_RANGE":
            continue
        if len(parts) >= 3:
            r, g, b = _parse_float(parts[0]), _parse_float(parts[1]), _parse_float(parts[2])
            if r is not None and g is not None and b is not None:
                cube.rows.append((r, g, b))
    if size is None:
        raise ToolError(p.name + "：文件里没有 LUT_3D_SIZE，不是有效的 3D LUT。")
    if size < 2 or size > 65:
        raise ToolError(p.name + "：LUT_3D_SIZE=%d，超出 2..65 的范围。" % size)
    expected = size * size * size
    if len(cube.rows) != expected:
        raise ToolError(
            "%s：读到 %d 行数据，但 %d³ 应该是 %d 行。文件可能被截断或格式不对。"
            % (p.name, len(cube.rows), size, expected)
        )
    cube.size = size
    cube.domain_min = dmin
    cube.domain_max = dmax
    cube.photo_style = read_photo_style(p)
    return cube


def _truncate_utf8(text: str, limit: int) -> bytes:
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


def _sample_pos(v: float, dmin: float, dmax: float, size: int):
    x = (v - dmin) / (dmax - dmin) if dmax != dmin else 0.0
    if x < 0:
        x = 0.0
    if x > 1:
        x = 1.0
    x *= (size - 1)
    i = int(x)  # Python int() 向零截断，与 C# (int) 一致（x>=0）
    if i >= size - 1:
        return size - 2, 1.0
    return i, x - i


def _sample_cube(cube: Cube, r: float, g: float, b: float):
    ri, rf = _sample_pos(r, cube.domain_min[0], cube.domain_max[0], cube.size)
    gi, gf = _sample_pos(g, cube.domain_min[1], cube.domain_max[1], cube.size)
    bi, bf = _sample_pos(b, cube.domain_min[2], cube.domain_max[2], cube.size)
    size = cube.size
    rows = cube.rows

    def at(i, j, k):
        return rows[(k * size + j) * size + i]

    c000 = at(ri, gi, bi)
    c100 = at(ri + 1, gi, bi)
    c010 = at(ri, gi + 1, bi)
    c110 = at(ri + 1, gi + 1, bi)
    c001 = at(ri, gi, bi + 1)
    c101 = at(ri + 1, gi, bi + 1)
    c011 = at(ri, gi + 1, bi + 1)
    c111 = at(ri + 1, gi + 1, bi + 1)
    out = [0.0, 0.0, 0.0]
    for c in range(3):
        c00 = c000[c] + (c100[c] - c000[c]) * rf
        c01 = c010[c] + (c110[c] - c010[c]) * rf
        c10 = c001[c] + (c101[c] - c001[c]) * rf
        c11 = c011[c] + (c111[c] - c011[c]) * rf
        c0 = c00 + (c01 - c00) * gf
        c1 = c10 + (c11 - c10) * gf
        out[c] = c0 + (c1 - c0) * bf
    return out


def _ycc_to_rgb(y, cb, cr):
    cb -= 128.0
    cr -= 128.0
    return (y + 1.402 * cr, y - 0.344136 * cb - 0.714136 * cr, y + 1.772 * cb)


def _clamp(v):
    return 0.0 if v < 0 else (255.0 if v > 255 else v)


def _rgb_to_ycc(r, g, b):
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b
    return (_clamp(y), _clamp(cb), _clamp(cr))


def _u8(v: float) -> int:
    x = int(math.floor(v + 0.5))
    if x < 0:
        return 0
    if x > 255:
        return 255
    return x


def _bake_table(n: int, cube: Cube) -> bytes:
    step = 16 if n == 17 else 8
    out = bytearray(n * n * n * 4)
    o = 0
    for cr_i in range(n):
        cr = min(cr_i * step, 255)
        for cb_i in range(n):
            cb = min(cb_i * step, 255)
            for y_i in range(n):
                y = min(y_i * step, 255)
                rgb = _ycc_to_rgb(y, cb, cr)
                rgbc = (_clamp(rgb[0]), _clamp(rgb[1]), _clamp(rgb[2]))
                sampled = _sample_cube(cube, rgbc[0] / 255.0, rgbc[1] / 255.0, rgbc[2] / 255.0)
                out_rgb = [rgb[c] + (sampled[c] * 255.0 - rgbc[c]) for c in range(3)]
                ycc = _rgb_to_ycc(out_rgb[0], out_rgb[1], out_rgb[2])
                v = _u8(ycc[0]) | (_u8(ycc[1]) << 8) | (_u8(ycc[2]) << 16)
                out[o] = v & 0xFF
                out[o + 1] = (v >> 8) & 0xFF
                out[o + 2] = (v >> 16) & 0xFF
                out[o + 3] = (v >> 24) & 0xFF
                o += 4
    return bytes(out)


def _beef_zero_block() -> bytes:
    b = bytearray(BEEF_SIZE)
    b[0] = 0xEF
    b[1] = 0xBE
    b[2] = 1
    b[3] = 0
    return bytes(b)


_CRC_TABLE = None


def crc32(data: bytes) -> int:
    global _CRC_TABLE
    if _CRC_TABLE is None:
        table = []
        for i in range(256):
            c = i
            for _ in range(8):
                c = (0xEDB88320 ^ (c >> 1)) if (c & 1) else (c >> 1)
            table.append(c)
        _CRC_TABLE = table
    crc = 0xFFFFFFFF
    table = _CRC_TABLE
    for b in data:
        crc = (crc >> 8) ^ table[(crc ^ b) & 0xFF]
    return (~crc) & 0xFFFFFFFF


def make_s5l(cube: Cube, title: str | None, size: int = 17, style: int = 0) -> bytes:
    if size not in (17, 33):
        raise ToolError("输出网格只能是 17 或 33。")
    t = title or cube.title or "LUT"
    title_bytes = _truncate_utf8(t, 23)
    table = _bake_table(size, cube)
    body = _beef_zero_block() + table
    crc = crc32(body)
    flags = FLAG_BEEF9 | (FLAG_YCBCR17 if size == 17 else FLAG_YCBCR33)
    header = bytearray(HEADER_SIZE)
    struct.pack_into("<IIII", header, 0, S5L_MAGIC, S5L_VERSION, flags, crc)
    header[16:16 + len(title_bytes)] = title_bytes
    header[63] = style & 0xFF
    blob = bytes(header) + body
    want = SIZE17 if size == 17 else SIZE33
    if len(blob) != want:
        raise ToolError("内部错误：S5L 长度不正确。")
    return blob


def inspect_s5l(path: str | Path) -> dict:
    raw = Path(path).read_bytes()
    r = {"ok": False, "size": len(raw), "grid": 0, "magic_ok": False, "version": 0,
         "flags": 0, "crc_ok": False, "title": "", "style": 0, "text": ""}
    if len(raw) not in (SIZE17, SIZE33):
        r["text"] = "文件大小 %d 不对（应为 %d 或 %d 字节）。" % (len(raw), SIZE17, SIZE33)
        return r
    r["grid"] = 17 if len(raw) == SIZE17 else 33
    magic, ver, flags, crc = struct.unpack_from("<IIII", raw, 0)
    r["magic_ok"] = magic == S5L_MAGIC
    r["version"] = ver
    r["flags"] = flags
    want_flag = FLAG_YCBCR17 if r["grid"] == 17 else FLAG_YCBCR33
    flag_ok = (flags & (FLAG_BEEF9 | want_flag)) == (FLAG_BEEF9 | want_flag)
    calc = crc32(raw[HEADER_SIZE:])
    r["crc_ok"] = calc == crc
    title_len = 0
    while title_len < 24 and raw[16 + title_len] != 0:
        title_len += 1
    r["title"] = raw[16:16 + title_len].decode("utf-8", errors="replace")
    r["style"] = raw[63]
    r["ok"] = r["magic_ok"] and r["version"] == S5L_VERSION and flag_ok and r["crc_ok"]
    r["text"] = "%s：%d 字节，%d³，magic=%s，ver=%d，flags=0x%X，crc=%s，标题=\"%s\"，样式=%s" % (
        Path(path).name, len(raw), r["grid"], "正常" if r["magic_ok"] else "错误",
        r["version"], r["flags"], "正常" if r["crc_ok"] else "错误", r["title"], style_name(r["style"]),
    )
    return r


# ------------------------------------------------------------------ 命名 / 格调

TITLE_BYTES = 23

CHOICE_LABELS = [
    "保留原标注", "不标注", "V-Log", "标准", "自然", "鲜明", "L.经典", "平坦",
    "风景", "肖像", "单色", "L.单色", "L.单色D", "L.单色S", "电影D2", "电影V2",
    "Like709", "2100HLG",
]
CHOICE_VALUES = [
    "AUTO", "NONE", "VLOG", "STD", "NAT", "VIVD", "LCLASN", "FLAT",
    "LAND", "PORT", "MONO", "LMONO", "LMONOD", "LMONOS", "CNED2", "CNEV2",
    "709L", "2100HLG",
]


def key(path: str | Path) -> str:
    try:
        return str(Path(path).resolve()).lower()
    except OSError:
        return str(path or "").lower()


def choice_index(value: str) -> int:
    v = (value or "").strip().upper()
    for i, x in enumerate(CHOICE_VALUES):
        if x == v:
            return i
    return 0


def style_from_title(title: str) -> int:
    if not title:
        return 0
    opening = title.rfind("(")
    closing = title.rfind(")")
    if opening < 0 or closing <= opening + 1:
        return 0
    token = title[opening + 1:closing]
    if token.endswith("?"):
        token = token[:-1]
    if token != token.strip():
        return 0
    return style_from_token(token)


def clear_title_style(title: str) -> str:
    t = title or ""
    while style_from_title(t) > 0:
        opening = t.rfind("(")
        closing = t.rfind(")")
        if opening < 0 or closing <= opening:
            break
        t = (t[:opening] + t[closing + 1:]).rstrip()
    return t if t else "LUT"


def truncate_title(text: str, limit: int = TITLE_BYTES) -> str:
    if text is None:
        return ""
    return _truncate_utf8(text, limit).decode("utf-8", errors="ignore")


def read_cube_meta(path: str | Path) -> dict:
    p = Path(path)
    meta = {
        "source": str(p), "file_name": p.name, "default_title": "",
        "source_title": "", "selected_title": "", "title": "",
        "style_choice": "AUTO", "auto_style": 0, "style_code": 0,
        "shortened": False, "disambiguated": False, "style_cleared": False,
    }
    title = None
    style = 0
    try:
        with open(p, "r", encoding="utf-8-sig", errors="replace") as f:
            for raw in f:
                s = raw.lstrip("\ufeff").strip()
                if not s:
                    continue
                if s[0] in "0123456789.-+":
                    break
                m = re.search(r"#\s*LUMIXPHOTOSTYLE\s+(\S+)", s, re.IGNORECASE)
                if m:
                    style = style_from_token(m.group(1))
                    continue
                parts = s.split(None, 1)
                if parts and parts[0].upper() == "TITLE":
                    v = s[5:].strip() if len(s) > 5 else ""
                    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                        v = v[1:-1]
                    title = v
    except OSError:
        pass
    if style == 0 and title:
        style = style_from_title(title)
    default_title = (title or "").strip() or p.stem or "LUT"
    meta["default_title"] = default_title
    meta["source_title"] = title or ""
    meta["auto_style"] = style
    meta["selected_title"] = default_title
    meta["title"] = truncate_title(default_title, TITLE_BYTES)
    meta["style_code"] = style
    return meta


def _has_invalid_title_chars(s: str) -> bool:
    for c in s or "":
        o = ord(c)
        if o < 0x20 or 0x7F <= o <= 0x9F or o in (0x2028, 0x2029):
            return True
    return False


def build_plans(paths, title_overrides=None, style_choices=None):
    title_overrides = title_overrides or {}
    style_choices = style_choices or {}
    plans = []
    used = set()
    for path in paths:
        tp = read_cube_meta(path)
        k = key(path)
        title_ov = title_overrides.get(k, "")
        style_ov = style_choices.get(k, "")
        style_choice = (style_ov or "AUTO").strip().upper()
        if style_choice not in ("AUTO", "NONE") and style_from_token(style_choice) == 0:
            raise ToolError(tp["file_name"] + "：照片格调无效：" + style_choice)
        tp["style_choice"] = style_choice
        if style_choice == "AUTO":
            style_code = tp["auto_style"]
        elif style_choice == "NONE":
            style_code = 0
        else:
            style_code = style_from_token(style_choice)
        tp["style_code"] = style_code

        selected = (title_ov or "").strip() or tp["default_title"]
        if _has_invalid_title_chars(selected):
            raise ToolError(tp["file_name"] + "：机内名称含有换行或无效字符，请重新输入。")
        tp["selected_title"] = selected
        clipped = truncate_title(selected, TITLE_BYTES).rstrip()
        if not clipped:
            clipped = "LUT"
        base_title = clear_title_style(clipped) if style_choice == "NONE" else clipped
        if not base_title:
            base_title = "LUT"
        tp["style_cleared"] = style_choice == "NONE" and base_title != clipped
        tp["shortened"] = clipped != selected

        title = base_title
        disambiguated = False
        number = 1
        while True:
            suffix = "" if number == 1 else "-%d" % number
            prefix = base_title
            if suffix:
                limit = TITLE_BYTES - len(suffix.encode("utf-8"))
                prefix = truncate_title(base_title, max(1, limit)).rstrip()
                if style_choice == "NONE":
                    prefix = clear_title_style(prefix)
                if not prefix:
                    prefix = "LUT"
            candidate = prefix + suffix
            nkey = unicodedata.normalize("NFC", candidate).lower()
            if nkey not in used:
                used.add(nkey)
                title = candidate
                disambiguated = bool(suffix)
                if prefix != base_title:
                    tp["shortened"] = True
                break
            number += 1
        tp["title"] = title
        tp["disambiguated"] = disambiguated
        plans.append(tp)
    return plans


def style_display(style_choice: str, resolved_code: int) -> str:
    choice = (style_choice or "AUTO").strip().upper()
    if choice == "AUTO":
        if resolved_code == 0:
            return "原标注（无）"
        return "原标注（%s）" % style_name(resolved_code)
    if choice == "NONE":
        return "不标注"
    return CHOICE_LABELS[max(0, choice_index(choice))]


def style_name_for_map(code: int) -> str:
    if code <= 0 or code >= len(STYLE_TAGS):
        return "未标注"
    t = STYLE_TAGS[code]
    return t if t else "未标注"
