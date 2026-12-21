#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""repack_novaui.py -- repack NOVAUI.BIN v4 (levels A / B / C).

NOVAUI.BIN v4 (little endian) layout built by gx9-studio/tools/pack_ui_assets.swift:

    header 108 B:
      +0   u32 magic = 0x4955564E ("NUVI")   +4  u32 version = 4
      +8   u32 total                         +12 u32 font_off[3]
      +24  u32 badge_off                     +28 u32 home_off[3]
      +40  u32 can_count (1..13)             +44 u32 can_off[13]
      +96  u32 (unused / zero)               +100 u32 wm_off
      +104 u32 m43_off
    segments in file order:
      font0, font1, font2, badge, home0, home1, home2, can0..canN, wm, m43

Font v2: 8 B header (u16 line_h, u16 pad, u16 cnt, u16 pad2) + cnt * 12 B table entries
(u32 off, u16 cp, i8 bx, i8 by, u8 w, u8 h, u8 adv, u8 flags; bit0=1 -> 4-bit AA, else
2-bit), entries sorted by ascending cp, glyph blobs after the table with `off` relative to
the blob start.  4-bit rows are (w+1)>>1 bytes (high nibble = even column); 2-bit rows are
(w+3)>>2 bytes, 4 pixels per byte from the MSB, shift 6 - ((x&3)<<1); firmware 2-bit LUT
{0, 96, 188, 255}.  Empty glyphs (w==0 or h==0) keep off=0 and carry no data.

Levels (the source pack must contain the original 13 canisters):
  A  drop 12 of the 13 canister sprites (keep can0), copy every other segment verbatim;
     fonts stay 4-bit but are repacked tightly (the source font segments carry 2/1/1
     trailing zero pad bytes, hence -53,476 B and not -53,472 B).
  B  A + convert the three UI fonts (f0/f1/f2) from 4-bit AA to 2-bit AA with
     q2 = (q4 * 3 + 7) // 15 and flags bit0 cleared.  The watermark (Futura) font and the
     M43 crest are not touched.
  C  B + drop every non-ASCII glyph that does not occur in a C string literal of the
     current firmware sources (`--prune-src`, *.c + *.h, comments and char constants
     skipped).  ASCII is always kept.  Per font, independently.  This is only valid for a
     firmware whose UI strings are all in the scanned sources and which does not paint
     arbitrary runtime text with these fonts.

All levels keep 1 canister because gx9_ui_init_assets() rejects can_count == 0.

Usage:
  python tools/repack_novaui.py --in NOVAUI.BIN --level A --out out/NOVAUI_A.BIN
  python tools/repack_novaui.py --in NOVAUI.BIN --level B --out out/NOVAUI_B.BIN
  python tools/repack_novaui.py --in NOVAUI.BIN --level C --out out/NOVAUI_C.BIN \
         [--prune-src ../gx9-nova-gx9/gx9-studio/src]
  python tools/repack_novaui.py --in out/NOVAUI_C.BIN --selfcheck --level C

The output is re-parsed and self-checked before it is written; a failed check leaves no
output file behind and exits with status 1.  Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

NOVAUI_MAGIC = 0x4955564E
NOVAUI_VER = 4
HEADER_SIZE = 108
FONT_COUNT = 3
HOME_COUNT = 3
CAN_SLOTS = 13
LEVELS = ("A", "B", "C")
LEVEL_DESC = {
    "A": "drop 12 of 13 canister sprites (keep can0), other segments verbatim, 4-bit fonts repacked tightly",
    "B": "A + convert fonts f0/f1/f2 from 4-bit to 2-bit AA (q2=(q4*3+7)//15, flags bit0 cleared)",
    "C": "B + drop non-ASCII glyphs absent from firmware C string literals (ASCII always kept)",
}

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PRUNE_SRC = REPO_ROOT.parent / "gx9-nova-gx9" / "gx9-studio" / "src"

# Output segment order (fixed; can0 is the only canister kept).
OUT_SEGMENT_ORDER = (
    "font0", "font1", "font2", "badge", "home0", "home1", "home2", "can0", "wm", "m43",
)


class RepackError(Exception):
    """Invalid input pack, invalid source tree or failed self-check."""


# --------------------------------------------------------------------------- data model

@dataclass
class Glyph:
    cp: int
    bx: int
    by: int
    w: int
    h: int
    adv: int
    flags: int
    data: bytes = b""

    @property
    def is_empty(self) -> bool:
        return self.w == 0 or self.h == 0

    @property
    def is_4bit(self) -> bool:
        return bool(self.flags & 1)

    def glyph_size(self) -> int:
        """Bytes occupied by this glyph's pixel data (0 for an empty glyph)."""
        if self.is_empty:
            return 0
        row_bytes = ((self.w + 1) >> 1) if self.is_4bit else ((self.w + 3) >> 2)
        return row_bytes * self.h


@dataclass
class Font:
    line_h: int
    pad: int
    pad2: int
    glyphs: list[Glyph] = field(default_factory=list)

    @property
    def codes(self) -> list[int]:
        return [g.cp for g in self.glyphs]


@dataclass
class Pack:
    header: bytes
    fonts: list[Font]
    badge: bytes
    homes: list[bytes]
    cans: list[bytes]
    wm: bytes
    m43: bytes
    layout: list[tuple[str, int, int]] = field(default_factory=list)  # (name, offset, size)
    can_count: int = 1
    single_font: bool = False


# --------------------------------------------------------------------------- parsing

def _u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def parse_font(seg: bytes, label: str) -> Font:
    """Parse a font v2 segment (whole font segment, including trailing pad if any)."""
    if len(seg) < 8:
        raise RepackError(f"{label}: font segment too short ({len(seg)} B)")
    line_h, pad, cnt, pad2 = struct.unpack_from("<HHHH", seg, 0)
    table_end = 8 + cnt * 12
    if table_end > len(seg):
        raise RepackError(f"{label}: glyph table ({cnt} entries) exceeds segment ({len(seg)} B)")
    blob = seg[table_end:]
    glyphs: list[Glyph] = []
    prev_cp = -1
    spans: list[tuple[int, int, int]] = []
    for i in range(cnt):
        off, cp, bx, by, w, h, adv, flags = struct.unpack_from("<IHbbBBBB", seg, 8 + i * 12)
        if cp <= prev_cp:
            raise RepackError(
                f"{label}: glyph table is not strictly ascending by codepoint at entry {i} "
                f"(cp=U+{cp:04X} after U+{prev_cp:04X})"
            )
        prev_cp = cp
        if w == 0 or h == 0:
            if off != 0:
                raise RepackError(f"{label}: empty glyph U+{cp:04X} has off={off}, expected 0")
            data = b""
        else:
            row_bytes = ((w + 1) >> 1) if (flags & 1) else ((w + 3) >> 2)
            size = row_bytes * h
            if off + size > len(blob):
                raise RepackError(
                    f"{label}: glyph U+{cp:04X} data [{off}:{off + size}] exceeds glyph blob "
                    f"({len(blob)} B)"
                )
            data = blob[off:off + size]
            spans.append((off, off + size, cp))
        glyphs.append(Glyph(cp=cp, bx=bx, by=by, w=w, h=h, adv=adv, flags=flags, data=data))
    spans.sort()
    for (a0, a1, acp), (b0, b1, bcp) in zip(spans, spans[1:]):
        if a1 > b0:
            raise RepackError(
                f"{label}: glyph data overlap: U+{acp:04X} ends at {a1}, U+{bcp:04X} starts at {b0}"
            )
    return Font(line_h=line_h, pad=pad, pad2=pad2, glyphs=glyphs)


def parse_pack(data: bytes, label: str = "NOVAUI.BIN") -> Pack:
    """Parse and validate a NOVAUI.BIN v4 pack (strict structural checks)."""
    n = len(data)
    if n < HEADER_SIZE:
        raise RepackError(f"{label}: file too short ({n} B, need >= {HEADER_SIZE})")
    magic, ver, total = struct.unpack_from("<III", data, 0)
    if magic != NOVAUI_MAGIC:
        raise RepackError(f"{label}: bad magic 0x{magic:08X} (expected 0x{NOVAUI_MAGIC:08X})")
    if ver != NOVAUI_VER:
        raise RepackError(f"{label}: unsupported version {ver} (expected {NOVAUI_VER})")
    if total != n:
        raise RepackError(f"{label}: header total={total} != file size {n}")

    font_off = struct.unpack_from("<3I", data, 12)
    single_font = (font_off[0] == font_off[1] == font_off[2])
    badge_off = _u32(data, 24)
    home_off = struct.unpack_from("<3I", data, 28)
    can_count = _u32(data, 40)
    can_off_all = struct.unpack_from("<13I", data, 44)
    wm_off = _u32(data, 100)
    m43_off = _u32(data, 104)
    if not 1 <= can_count <= CAN_SLOTS:
        raise RepackError(f"{label}: can_count={can_count} outside 1..{CAN_SLOTS}")
    can_off = can_off_all[:can_count]

    named: list[tuple[str, int]] = []
    if single_font:
        named.append(("font0", font_off[0]))
    else:
        for i, o in enumerate(font_off):
            named.append((f"font{i}", o))
    named.append(("badge", badge_off))
    for i, o in enumerate(home_off):
        named.append((f"home{i}", o))
    for i, o in enumerate(can_off):
        named.append((f"can{i}", o))
    named.append(("wm", wm_off))
    named.append(("m43", m43_off))

    for name, off in named:
        if off < HEADER_SIZE or off >= n:
            raise RepackError(f"{label}: segment {name} offset {off} out of range [{HEADER_SIZE}, {n})")

    ordered = sorted(named, key=lambda kv: kv[1])
    for (na, oa), (nb, ob) in zip(ordered, ordered[1:]):
        if oa == ob:
            raise RepackError(f"{label}: segments {na} and {nb} share offset {oa}")
    if ordered[0][1] != HEADER_SIZE:
        raise RepackError(
            f"{label}: first segment {ordered[0][0]} starts at {ordered[0][1]} (expected {HEADER_SIZE})"
        )

    layout: list[tuple[str, int, int]] = []
    seg: dict[str, bytes] = {}
    for idx, (name, off) in enumerate(ordered):
        end = ordered[idx + 1][1] if idx + 1 < len(ordered) else n
        layout.append((name, off, end - off))
        seg[name] = data[off:end]

    if single_font:
        f = parse_font(seg["font0"], f"{label}:font0")
        fonts = [f, f, f]
    else:
        fonts = [parse_font(seg[f"font{i}"], f"{label}:font{i}") for i in range(FONT_COUNT)]
    return Pack(
        header=data[:HEADER_SIZE],
        fonts=fonts,
        badge=seg["badge"],
        homes=[seg[f"home{i}"] for i in range(HOME_COUNT)],
        cans=[seg[f"can{i}"] for i in range(can_count)],
        wm=seg["wm"],
        m43=seg["m43"],
        layout=layout,
        can_count=can_count,
        single_font=single_font,
    )


# --------------------------------------------------------------------------- transforms

def convert_4bit_to_2bit(data: bytes, w: int, h: int) -> bytes:
    """Convert one 4-bit AA glyph (w x h) to 2-bit AA using q2 = (q4*3 + 7) // 15."""
    if w == 0 or h == 0:
        return b""
    rb4 = (w + 1) >> 1
    rb2 = (w + 3) >> 2
    if len(data) < rb4 * h:
        raise RepackError(f"4-bit glyph data too short ({len(data)} B, need {rb4 * h} B)")
    out = bytearray(rb2 * h)
    for y in range(h):
        row = data[y * rb4:(y + 1) * rb4]
        base = y * rb2
        for x in range(w):
            b = row[x >> 1]
            q4 = (b >> 4) if (x & 1) == 0 else (b & 0x0F)
            q2 = (q4 * 3 + 7) // 15
            out[base + (x >> 2)] |= q2 << (6 - ((x & 3) << 1))
    return bytes(out)


def build_font(
    font: Font,
    *,
    to_2bit: bool,
    keep: Optional[Callable[[int], bool]] = None,
) -> tuple[bytes, int]:
    """Serialize a font tightly (no trailing pad).  Returns (segment bytes, glyph count)."""
    kept = [g for g in font.glyphs if keep is None or keep(g.cp)]
    table = bytearray()
    blob = bytearray()
    for g in kept:
        flags = g.flags
        if g.is_empty:
            off = 0
            if to_2bit:
                flags &= ~1
        else:
            if to_2bit and g.is_4bit:
                data = convert_4bit_to_2bit(g.data, g.w, g.h)
                flags = g.flags & ~1
            else:
                data = g.data
            off = len(blob)
            blob += data
        table += struct.pack(
            "<IHbbBBBB", off, g.cp, g.bx, g.by, g.w, g.h, g.adv, flags
        )
    head = struct.pack("<HHHH", font.line_h, font.pad, len(kept), font.pad2)
    return head + bytes(table) + bytes(blob), len(kept)


def build_pack(src: Pack, level: str, used_nonascii: Optional[set[int]] = None,
               single_font: bool = False) -> bytes:
    """Build the repacked NOVAUI.BIN bytes for the requested level."""
    if level not in LEVELS:
        raise RepackError(f"unknown level {level!r} (expected one of {', '.join(LEVELS)})")
    if len(src.fonts) != FONT_COUNT:
        raise RepackError("source pack must contain exactly 3 UI fonts")
    if len(src.cans) < 1:
        raise RepackError("source pack has no canister segment")
    to_2bit = level in ("B", "C")
    if level == "C":
        if used_nonascii is None:
            raise RepackError("level C requires the non-ASCII charset of the firmware sources")
        keep: Optional[Callable[[int], bool]] = (
            lambda cp: cp <= 0x7F or cp in used_nonascii
        )
    else:
        keep = None

    segments: list[tuple[str, bytes]] = []
    if single_font:
        seg, _ = build_font(src.fonts[FONT_COUNT - 1], to_2bit=to_2bit, keep=keep)
        segments.append(("font0", seg))
    else:
        for i, font in enumerate(src.fonts):
            seg, _ = build_font(font, to_2bit=to_2bit, keep=keep)
            segments.append((f"font{i}", seg))
    segments.append(("badge", src.badge))
    for i in range(HOME_COUNT):
        segments.append((f"home{i}", src.homes[i]))
    segments.append(("can0", src.cans[0]))
    segments.append(("wm", src.wm))
    segments.append(("m43", src.m43))

    header = bytearray(src.header[:HEADER_SIZE])
    struct.pack_into("<13I", header, 44, *([0] * CAN_SLOTS))

    offsets: dict[str, int] = {}
    body = bytearray()
    cur = HEADER_SIZE
    for name, seg in segments:
        offsets[name] = cur
        body += seg
        cur += len(seg)
    total = cur

    struct.pack_into("<III", header, 0, NOVAUI_MAGIC, NOVAUI_VER, total)
    if single_font:
        struct.pack_into("<3I", header, 12, offsets["font0"], offsets["font0"], offsets["font0"])
    else:
        struct.pack_into("<3I", header, 12, offsets["font0"], offsets["font1"], offsets["font2"])
    struct.pack_into("<I", header, 24, offsets["badge"])
    struct.pack_into("<3I", header, 28, offsets["home0"], offsets["home1"], offsets["home2"])
    struct.pack_into("<I", header, 40, 1)
    struct.pack_into("<I", header, 44, offsets["can0"])
    struct.pack_into("<II", header, 100, offsets["wm"], offsets["m43"])
    return bytes(header) + bytes(body)


# --------------------------------------------------------------------------- source scan

def scan_c_string_literals(text: str) -> set[int]:
    """Return all Unicode code points found in C string literals of `text`.

    Comments (// and /* */) and character constants are skipped.  Backslash escapes are
    decoded: simple escapes, octal/hex byte escapes (buffered and UTF-8 decoded together,
    so "\\xe4\\xb8\\xad" yields U+4E2D) and \\uXXXX / \\UXXXXXXXX universal names.
    """
    out: set[int] = set()
    pending = bytearray()

    def flush_bytes() -> None:
        if not pending:
            return
        raw = bytes(pending)
        pending.clear()
        try:
            decoded = raw.decode("utf-8")
        except UnicodeDecodeError:
            decoded = raw.decode("utf-8", errors="replace")
        for ch in decoded:
            if ch != "\ufffd":
                out.add(ord(ch))

    hexdigits = "0123456789abcdefABCDEF"
    octdigits = "01234567"
    simple = {
        "n": 10, "t": 9, "r": 13, "0": 0, "\\": 92, '"': 34, "'": 39, "?": 63,
        "a": 7, "b": 8, "f": 12, "v": 11,
    }

    i = 0
    n = len(text)
    state = "code"  # code | line_comment | block_comment | string | char
    while i < n:
        c = text[i]
        if state == "code":
            if c == "/" and i + 1 < n and text[i + 1] == "/":
                state = "line_comment"
                i += 2
                continue
            if c == "/" and i + 1 < n and text[i + 1] == "*":
                state = "block_comment"
                i += 2
                continue
            if c == '"':
                flush_bytes()
                state = "string"
                i += 1
                continue
            if c == "'":
                state = "char"
                i += 1
                continue
            if c == "\\" and i + 1 < n and text[i + 1] == "\n":
                i += 2
                continue
            if c == "\\" and i + 2 < n and text[i + 1] == "\r" and text[i + 2] == "\n":
                i += 3
                continue
            i += 1
            continue

        if state == "line_comment":
            if c == "\\" and i + 1 < n and text[i + 1] == "\n":
                i += 2
                continue
            if c == "\\" and i + 2 < n and text[i + 1] == "\r" and text[i + 2] == "\n":
                i += 3
                continue
            if c == "\n":
                state = "code"
            i += 1
            continue

        if state == "block_comment":
            if c == "*" and i + 1 < n and text[i + 1] == "/":
                state = "code"
                i += 2
                continue
            i += 1
            continue

        if state == "char":
            if c == "\\":
                i += 2
                continue
            if c == "'" or c == "\n":
                state = "code"
            i += 1
            continue

        # state == "string"
        if c == '"':
            flush_bytes()
            state = "code"
            i += 1
            continue
        if c == "\n":
            flush_bytes()
            state = "code"
            i += 1
            continue
        if c == "\\":
            if i + 1 >= n:
                i += 1
                continue
            e = text[i + 1]
            if e == "\n":  # line splice inside a string literal
                i += 2
                continue
            if e == "\r" and i + 2 < n and text[i + 2] == "\n":
                i += 3
                continue
            if e == "x":
                j = i + 2
                hs = ""
                while j < n and len(hs) < 2 and text[j] in hexdigits:
                    hs += text[j]
                    j += 1
                pending.append(int(hs, 16) if hs else 0)
                i = j
                continue
            if e in octdigits:
                j = i + 1
                oc = ""
                while j < n and len(oc) < 3 and text[j] in octdigits:
                    oc += text[j]
                    j += 1
                pending.append(int(oc, 8) & 0xFF)
                i = j
                continue
            if e in ("u", "U"):
                width = 4 if e == "u" else 8
                j = i + 2
                hs = ""
                while j < n and len(hs) < width and text[j] in hexdigits:
                    hs += text[j]
                    j += 1
                if len(hs) == width:
                    flush_bytes()
                    out.add(int(hs, 16))
                i = j
                continue
            flush_bytes()
            if e in simple:
                out.add(simple[e])
            else:
                out.add(ord(e))
            i += 2
            continue
        flush_bytes()
        out.add(ord(c))
        i += 1

    flush_bytes()
    return out


def collect_source_charset(prune_src: Path) -> tuple[set[int], list[dict]]:
    """Collect non-ASCII code points from all C string literals under `prune_src`."""
    src_dir = Path(prune_src)
    if not src_dir.is_dir():
        raise RepackError(f"--prune-src: directory not found: {src_dir}")
    files = sorted(
        p for p in src_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in (".c", ".h")
    )
    if not files:
        raise RepackError(f"--prune-src: no *.c / *.h files under {src_dir}")
    used: set[int] = set()
    per_file: list[dict] = []
    for p in files:
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("utf-8-sig", errors="replace")
        cps = scan_c_string_literals(text)
        na = {c for c in cps if c >= 0x80 and c != 0xFFFD}
        used |= na
        per_file.append({"file": p.name, "nonascii": len(na)})
    return used, per_file


# --------------------------------------------------------------------------- self-check

def selfcheck_structure(data: bytes) -> list[str]:
    """Policy-free structural validation (parse + container invariants)."""
    problems: list[str] = []
    try:
        pack = parse_pack(data, "output")
    except RepackError as exc:
        return [str(exc)]
    n = len(data)
    magic, ver, total = struct.unpack_from("<III", data, 0)
    if magic != NOVAUI_MAGIC or ver != NOVAUI_VER:
        problems.append("magic/version mismatch")
    if total != n:
        problems.append(f"total={total} != file size {n}")
    # Segment table must tile the file without gaps or overlaps (parse_pack starts at 108
    # and each segment ends where the next starts, so only the final end needs checking).
    if pack.layout:
        last_name, last_off, last_size = pack.layout[-1]
        if last_off + last_size != n:
            problems.append(f"last segment {last_name} ends at {last_off + last_size}, not {n}")
    for i, font in enumerate(pack.fonts):
        if not font.glyphs:
            problems.append(f"font{i}: empty glyph table")
        for g in font.glyphs:
            if not -128 <= g.bx <= 127 or not -128 <= g.by <= 127:
                problems.append(f"font{i}: U+{g.cp:04X} bx/by out of i8 range")
            if len(g.data) != g.glyph_size():
                problems.append(
                    f"font{i}: U+{g.cp:04X} data size {len(g.data)} != expected {g.glyph_size()}"
                )
    return problems


def selfcheck_level(data: bytes, level: str, used_nonascii: Optional[set[int]]) -> tuple[list[str], list[str]]:
    """Validate a repacked file against level policy.  Returns (problems, warnings)."""
    problems = selfcheck_structure(data)
    warnings: list[str] = []
    if problems:
        return problems, warnings
    pack = parse_pack(data, "output")
    if pack.can_count != 1 or len(pack.cans) != 1:
        problems.append(f"can_count={pack.can_count} (expected 1)")
    leftover = struct.unpack_from("<12I", pack.header, 48)
    if any(leftover):
        problems.append("can_off[1..12] must be zero")
    if level == "A":
        for i, font in enumerate(pack.fonts):
            for g in font.glyphs:
                if not g.is_4bit:
                    problems.append(f"font{i}: U+{g.cp:04X} is not 4-bit (flags={g.flags}) at level A")
                    break
    if level in ("B", "C"):
        for i, font in enumerate(pack.fonts):
            for g in font.glyphs:
                if g.flags & 1:
                    problems.append(f"font{i}: U+{g.cp:04X} still has the 4-bit flag set")
                    break
    if level == "C":
        if used_nonascii is None:
            problems.append("level C self-check needs the source charset")
        else:
            for i, font in enumerate(pack.fonts):
                stale = [g.cp for g in font.glyphs if g.cp > 0x7F and g.cp not in used_nonascii]
                if stale:
                    shown = "".join(chr(c) for c in stale[:20])
                    problems.append(
                        f"font{i}: {len(stale)} unused non-ASCII glyph(s) still present: {shown}"
                    )
            union = {g.cp for f in pack.fonts for g in f.glyphs}
            absent = sorted(c for c in used_nonascii if c not in union)
            if absent:
                warnings.append(
                    "{0} source-string character(s) are absent from every font (pre-existing "
                    "missing glyphs, not introduced by this repack): {1}".format(
                        len(absent), "".join(chr(c) for c in absent)
                    )
                )
    return problems, warnings


def verify_repack(
    src: Pack,
    blob: bytes,
    level: str,
    used_nonascii: Optional[set[int]],
) -> list[str]:
    """Full check of a built output blob against the source pack and the level policy."""
    problems: list[str] = []
    if level == "C" and used_nonascii is None:
        return ["level C verification needs the source charset"]
    problems.extend(selfcheck_structure(blob))
    if problems:
        return problems
    out = parse_pack(blob, "output")

    # --- fixed output layout: contiguous, fixed segment order, single canister ---
    names = [name for name, _, _ in out.layout]
    if names != list(OUT_SEGMENT_ORDER):
        problems.append(f"unexpected output segment order: {names}")
    cur = HEADER_SIZE
    for name, off, size in out.layout:
        if off != cur:
            problems.append(f"segment {name} offset {off} is not contiguous (expected {cur})")
        cur = off + size
    if cur != len(blob):
        problems.append(f"segments end at {cur}, file size is {len(blob)}")
    if out.can_count != 1 or len(out.cans) != 1:
        problems.append(f"output can_count={out.can_count} (expected 1)")
    leftover = struct.unpack_from("<12I", out.header, 48)
    if any(leftover):
        problems.append("output can_off[1..12] not zeroed")
    if struct.unpack_from("<I", out.header, 96)[0] != struct.unpack_from("<I", src.header, 96)[0]:
        problems.append("header bytes 96..100 changed")

    # --- untouched segments must be byte-identical to the source ---
    if out.badge != src.badge:
        problems.append("badge segment differs from source")
    for i in range(HOME_COUNT):
        if out.homes[i] != src.homes[i]:
            problems.append(f"home{i} segment differs from source")
    if out.cans[0] != src.cans[0]:
        problems.append("can0 segment differs from source")
    if out.wm != src.wm:
        problems.append("wm segment differs from source")
    if out.m43 != src.m43:
        problems.append("m43 segment differs from source")

    # --- fonts ---
    keep = (
        (lambda cp: cp <= 0x7F or cp in (used_nonascii or set()))
        if level == "C"
        else (lambda cp: True)
    )
    for i in range(FONT_COUNT):
        sf, of = src.fonts[i], out.fonts[i]
        if (of.line_h, of.pad, of.pad2) != (sf.line_h, sf.pad, sf.pad2):
            problems.append(f"font{i}: header fields changed")
        expected_cps = [g.cp for g in sf.glyphs if keep(g.cp)]
        got_cps = [g.cp for g in of.glyphs]
        if got_cps != expected_cps:
            missing = sorted(set(expected_cps) - set(got_cps))
            extra = sorted(set(got_cps) - set(expected_cps))
            problems.append(
                f"font{i}: code point list mismatch (missing={len(missing)}, extra={len(extra)})"
            )
            continue
        sg_map = {g.cp: g for g in sf.glyphs}
        for g in of.glyphs:
            sg = sg_map[g.cp]
            if (g.bx, g.by, g.w, g.h, g.adv) != (sg.bx, sg.by, sg.w, sg.h, sg.adv):
                problems.append(f"font{i}: U+{g.cp:04X} metrics changed")
                continue
            if level in ("B", "C"):
                if g.flags != (sg.flags & ~1):
                    problems.append(f"font{i}: U+{g.cp:04X} flags {g.flags} != {sg.flags & ~1}")
                if sg.is_empty:
                    if g.data != b"":
                        problems.append(f"font{i}: empty glyph U+{g.cp:04X} carries data")
                elif sg.is_4bit:
                    if g.data != convert_4bit_to_2bit(sg.data, sg.w, sg.h):
                        problems.append(f"font{i}: U+{g.cp:04X} 2-bit data mismatch")
                else:
                    if g.data != sg.data:
                        problems.append(f"font{i}: U+{g.cp:04X} 2-bit data changed unexpectedly")
            else:
                if g.flags != sg.flags:
                    problems.append(f"font{i}: U+{g.cp:04X} flags changed at level A")
                if g.data != sg.data:
                    problems.append(f"font{i}: U+{g.cp:04X} glyph data changed at level A")

    # --- C-level coverage ---
    if level == "C" and used_nonascii is not None:
        src_union = {g.cp for f in src.fonts for g in f.glyphs}
        out_union = {g.cp for f in out.fonts for g in f.glyphs}
        lost = sorted(c for c in used_nonascii if c in src_union and c not in out_union)
        if lost:
            problems.append(
                "source-string glyph(s) lost: " + "".join(chr(c) for c in lost[:40])
            )
        for i in range(FONT_COUNT):
            sa = {g.cp for g in src.fonts[i].glyphs if g.cp <= 0x7F}
            oa = {g.cp for g in out.fonts[i].glyphs if g.cp <= 0x7F}
            if sa != oa:
                problems.append(f"font{i}: ASCII glyph set changed at level C")
    return problems


# --------------------------------------------------------------------------- helpers

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def format_layout(pack: Pack) -> list[str]:
    lines = []
    for name, off, size in pack.layout:
        extra = ""
        if name.startswith("font"):
            idx = int(name[4:])
            f = pack.fonts[idx]
            four = sum(1 for g in f.glyphs if g.is_4bit and not g.is_empty)
            two = sum(1 for g in f.glyphs if not g.is_4bit and not g.is_empty)
            extra = f"  glyphs={len(f.glyphs)} (4-bit={four}, 2-bit={two})"
        lines.append(f"  {name:<6} @{off:>7}  {size:>7} B{extra}")
    return lines


def _fmt_chars(cps: Iterable[int], limit: int = 60) -> str:
    s = "".join(chr(c) for c in sorted(cps))
    return s if len(s) <= limit else s[:limit] + "…"


# --------------------------------------------------------------------------- CLI

def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Repack NOVAUI.BIN v4 (level A: trim canisters, B: +2-bit fonts, C: +prune unused glyphs).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Usage:", 1)[1] if "Usage:" in __doc__ else None,
    )
    ap.add_argument("--in", dest="in_path", required=True, help="input NOVAUI.BIN v4")
    ap.add_argument("--level", choices=LEVELS, help="optimization level (A, B or C)")
    ap.add_argument("--out", help="output path (required unless --selfcheck)")
    ap.add_argument(
        "--prune-src",
        default=str(DEFAULT_PRUNE_SRC),
        help="C level: firmware source directory (*.c/*.h); default ../gx9-nova-gx9/gx9-studio/src",
    )
    ap.add_argument(
        "--selfcheck",
        action="store_true",
        help="only validate the --in file (structure; level policy if --level is given); write nothing",
    )
    ap.add_argument("--quiet", action="store_true", help="only print errors")
    return ap


def main(argv: Optional[list[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    in_path = Path(args.in_path)
    try:
        data = in_path.read_bytes()
    except OSError as exc:
        print(f"repack_novaui: cannot read {in_path}: {exc}", file=sys.stderr)
        return 1

    if args.selfcheck:
        used: Optional[set[int]] = None
        if args.level == "C":
            try:
                used, _ = collect_source_charset(Path(args.prune_src))
            except RepackError as exc:
                print(f"repack_novaui: {exc}", file=sys.stderr)
                return 1
        try:
            pack = parse_pack(data, str(in_path))
        except RepackError as exc:
            print(f"repack_novaui: selfcheck FAILED: {exc}", file=sys.stderr)
            return 1
        if args.level:
            problems, warnings = selfcheck_level(data, args.level, used)
        else:
            problems, warnings = selfcheck_structure(data), []
        if not args.quiet:
            print(f"input : {in_path}  {len(data)} B  sha256 {sha256_hex(data)}")
            print(f"level : {args.level or '(structure only)'}")
            print("layout:")
            for line in format_layout(pack):
                print(line)
            if used is not None:
                union = {g.cp for f in pack.fonts for g in f.glyphs}
                print(f"source charset: {len(used)} non-ASCII code points; "
                      f"not in any font: {len([c for c in used if c not in union])}")
            for w in warnings:
                print(f"WARN: {w}")
        if problems:
            print(f"repack_novaui: selfcheck FAILED ({len(problems)} problem(s)):", file=sys.stderr)
            for p in problems:
                print(f"  - {p}", file=sys.stderr)
            return 1
        if not args.quiet:
            print("selfcheck: PASS")
        return 0

    # ---- repack mode ----
    if not args.level:
        print("repack_novaui: --level A|B|C is required (or use --selfcheck)", file=sys.stderr)
        return 1
    if not args.out:
        print("repack_novaui: --out is required (or use --selfcheck)", file=sys.stderr)
        return 1
    out_path = Path(args.out)

    try:
        src = parse_pack(data, str(in_path))
    except RepackError as exc:
        print(f"repack_novaui: {exc}", file=sys.stderr)
        return 1

    used_nonascii: Optional[set[int]] = None
    per_file: list[dict] = []
    if args.level == "C":
        try:
            used_nonascii, per_file = collect_source_charset(Path(args.prune_src))
        except RepackError as exc:
            print(f"repack_novaui: {exc}", file=sys.stderr)
            return 1

    try:
        blob = build_pack(src, args.level, used_nonascii)
    except RepackError as exc:
        print(f"repack_novaui: {exc}", file=sys.stderr)
        return 1

    problems = verify_repack(src, blob, args.level, used_nonascii)
    if problems:
        print(f"repack_novaui: self-check FAILED ({len(problems)} problem(s)); "
              f"{out_path} not written:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1

    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(blob)
    except OSError as exc:
        print(f"repack_novaui: cannot write {out_path}: {exc}", file=sys.stderr)
        return 1

    # Re-read the written file and verify the bytes on disk as well.
    try:
        on_disk = out_path.read_bytes()
    except OSError as exc:
        print(f"repack_novaui: cannot re-read {out_path}: {exc}", file=sys.stderr)
        return 1
    if on_disk != blob:
        print(f"repack_novaui: {out_path} read-back differs from the built image", file=sys.stderr)
        return 1
    problems = verify_repack(src, on_disk, args.level, used_nonascii)
    if problems:
        print("repack_novaui: on-disk self-check FAILED:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1

    if not args.quiet:
        out_pack = parse_pack(on_disk, str(out_path))
        print(f"input : {in_path}  {len(data)} B  sha256 {sha256_hex(data)}")
        print(f"level : {args.level} -- {LEVEL_DESC[args.level]}")
        if args.level == "C":
            union = {g.cp for f in src.fonts for g in f.glyphs}
            absent = sorted(c for c in (used_nonascii or set()) if c not in union)
            print(f"prune : {len(per_file)} files under {args.prune_src}; "
                  f"{len(used_nonascii or set())} non-ASCII code points in string literals")
            if absent:
                print(f"WARN  : {len(absent)} source-string character(s) absent from every font "
                      f"(pre-existing missing glyphs): {_fmt_chars(absent)}")
        print(f"output: {out_path}  {len(on_disk)} B  sha256 {sha256_hex(on_disk)}  "
              f"({len(on_disk) - len(data):+,} B)")
        print("fonts :")
        for i in range(FONT_COUNT):
            sf, of = src.fonts[i], out_pack.fonts[i]
            old_size = len(build_font(sf, to_2bit=False)[0])
            # old_size is the tightly repacked 4-bit size; the source segment may carry pad
            seg_size = dict((n, s) for n, _, s in out_pack.layout)[f"font{i}"]
            print(f"  font{i}: glyphs {len(sf.glyphs)} -> {len(of.glyphs)}, "
                  f"segment {seg_size} B (source tightly-repacked 4-bit {old_size} B)")
        print("layout:")
        for line in format_layout(out_pack):
            print(line)
        print("selfcheck: PASS (magic/version/total/offsets, ascending glyph tables, level policy)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
