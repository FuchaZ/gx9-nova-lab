#!/usr/bin/env python3
r"""bake_s5l_gx9.py -- bake a .cube/.vlt into the S5L1 container with the GX9 delta convention.

WHY THIS EXISTS
  S5's .S5L is a good compact carrier: 64 B header + a 2,944 B 9^3 0xBEEF block + a
  17^3 (19,652 B) or 33^3 (143,748 B) Direct-YCbCr table.  The GX9 hardware LUT is also
  9^3, and the 17^3 nodes (0,16,32,...,255) are a superset of the GX9 nodes
  (0,32,...,224,255).  A payload can therefore read ~20 KB and take a 729-node subset
  instead of reading a 1 MB cube and parsing 35,937 lines.

  The S5 baker clips the cube input before sampling.  GX9's cube path uses the upstream
  "delta" rule (out = rgb + (cube(clip(rgb)) - clip(rgb))).  This tool bakes the 17^3 /
  33^3 table with that delta rule, so the 9^3 subset matches the GX9 cube path within one
  6-bit code (GL200 / Kodak 2383 verified; see docs/analysis/s5l-lut.md).

CONTAINER (S5L1, little endian)
  0x000..0x03F  header: magic 'S5L1', version 1, flags (bit0 BEEF9 | bit1 YCBCR17 | bit2 YCBCR33),
                CRC32 of the body, title[24], reserved[23] + photo_style byte at +0x3F
  0x040..0xBBF  0xBEEF 9^3 octant-mapped 6-bit RGB block (2,944 B).  GX9 ignores it; this
                tool writes {0xBEEF, 1} + zeros by default (--beef zero).  Use --beef clip
                only if you also keep the S5 octant map (future GUI option).
  0xBC0..       Direct-YCbCr table: 4,913 u32 (17^3) or 35,937 u32 (33^3);
                entry = Y | Cb<<8 | Cr<<16, index [cr*N*N + cb*N + y].

USAGE
  python tools/bake_s5l_gx9.py --input film.cube --out LUT00.S5L --title "Kodak 2383"
  python tools/bake_s5l_gx9.py --input film.cube --out 57.S5L --size 17
  python tools/bake_s5l_gx9.py --batch cubes/ --out-dir sd/LUTS --nova-slots --start 57 --size 17
  python tools/bake_s5l_gx9.py --info LUT00.S5L

CARD NAMES
  - nova-gx9 route (2026-12-15+): all LUTs (built-in + user) are S5L files in
    A:\LUTS\1.S5L .. A:\LUTS\64.S5L (total limit 64; built-in 56 occupy 1..56, use --start 57
    for new LUTs, or replace a built-in slot to customize it).  Root A:\CUSTOM1..8.S5L is also
    scanned if fewer than 64 slots exist; .CUB is only a fallback.
  - old navv route: a:\LUT00.S5L .. a:\LUT03.S5L (--gx9-slots)
  - generic batch: 001.S5L, 002.S5L, ...
  The title (<=23 UTF-8 bytes in the menu) is shown in the LUT page; keep it ASCII for the
  current fonts.
"""
from __future__ import annotations

import argparse
import math
import re
import struct
import sys
import zlib
from pathlib import Path

S5L_MAGIC = 0x314C3553
S5L_VERSION = 1
S5L_FLAG_BEEF9 = 0x01
S5L_FLAG_YCBCR17 = 0x02
S5L_FLAG_YCBCR33 = 0x04
S5L_HDR = 64
S5L_BEEF = 2944
S5L_OFF = S5L_HDR + S5L_BEEF
S5L17_N = 17
S5L33_N = 33
S5L17_SIZE = S5L_HDR + S5L_BEEF + S5L17_N ** 3 * 4
S5L33_SIZE = S5L_HDR + S5L_BEEF + S5L33_N ** 3 * 4

STYLE_TAGS = ("", "VLOG", "STD", "NAT", "VIVD", "LCLASN", "FLAT", "LAND", "PORT",
              "MONO", "LMONO", "LMONOD", "LMONOS", "CNED2", "CNEV2", "709L", "2100HLG")
STYLE_NAMES = {i: (t.lower() if t else "none") for i, t in enumerate(STYLE_TAGS)}


def style_from_token(tok: str) -> int:
    tok = tok.strip().upper()
    aliases = {"V-LOG": "VLOG", "V_LOG": "VLOG", "STANDARD": "STD", "NATURAL": "NAT",
               "VIVID": "VIVD", "SCENERY": "LAND", "LANDSCAPE": "LAND", "PORTRAIT": "PORT",
               "LIKE709": "709L", "HLG": "2100HLG", "2100HLGF": "2100HLG"}
    tok = aliases.get(tok, tok)
    try:
        return STYLE_TAGS.index(tok)
    except ValueError:
        return 0


def read_photo_style(cube_path: Path) -> int:
    try:
        with cube_path.open("r", encoding="utf-8", errors="ignore") as fh:
            for raw in fh:
                s = raw.lstrip("\ufeff").strip()
                if not s:
                    continue
                if s[0] in "0123456789.-+":
                    break
                m = re.match(r"#\s*LUMIXPHOTOSTYLE\s+(\S+)", s, re.IGNORECASE)
                if m:
                    return style_from_token(m.group(1))
    except OSError:
        pass
    return 0


def truncate_utf8(text: str, limit: int = 23) -> bytes:
    b = text.encode("utf-8")
    if len(b) <= limit:
        return b
    b = b[:limit]
    while b:
        try:
            b.decode("utf-8")
            return b
        except UnicodeDecodeError:
            b = b[:-1]
    return b


# ---------------------------------------------------------------- cube parsing / sampling
def read_cube(path: Path) -> tuple[int, list[tuple[float, float, float]], tuple[float, ...], tuple[float, ...], str]:
    size = None
    dmin = [0.0, 0.0, 0.0]
    dmax = [1.0, 1.0, 1.0]
    rows: list[tuple[float, float, float]] = []
    title = path.stem

    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            key = parts[0].upper()
            if key == "TITLE":
                title = s[5:].strip().strip('"')
                continue
            if key == "LUT_3D_SIZE":
                size = int(parts[1])
                continue
            if key == "LUT_1D_SIZE":
                raise SystemExit(f"{path}: 1D shaper LUTs are not supported")
            if key == "DOMAIN_MIN":
                dmin = [float(x) for x in parts[1:4]]
                continue
            if key == "DOMAIN_MAX":
                dmax = [float(x) for x in parts[1:4]]
                continue
            if key == "LUT_3D_INPUT_RANGE":
                dmin = [float(parts[1])] * 3
                dmax = [float(parts[2])] * 3
                continue
            if key in ("LUT_1D_INPUT_RANGE", "TITLE"):
                continue
            try:
                rows.append((float(parts[0]), float(parts[1]), float(parts[2])))
            except (ValueError, IndexError):
                continue
    if size is None:
        raise SystemExit(f"{path}: no LUT_3D_SIZE")
    if size < 2 or size > 65:
        raise SystemExit(f"{path}: LUT_3D_SIZE={size} outside 2..65")
    if len(rows) != size ** 3:
        raise SystemExit(f"{path}: {len(rows)} rows, expected {size ** 3}")
    return size, rows, tuple(dmin), tuple(dmax), title


def sample_cube(size: int, rows, dmin, dmax, r: float, g: float, b: float):
    def pos(v: float, ch: int):
        x = (v - dmin[ch]) / (dmax[ch] - dmin[ch])
        x = max(0.0, min(1.0, x)) * (size - 1)
        i = int(x)
        if i >= size - 1:
            return size - 2, 1.0
        return i, x - i

    ri, rf = pos(r, 0)
    gi, gf = pos(g, 1)
    bi, bf = pos(b, 2)

    def at(i, j, k):
        return rows[(k * size + j) * size + i]

    out = [0.0, 0.0, 0.0]
    for c in range(3):
        c000 = at(ri, gi, bi)[c]
        c100 = at(ri + 1, gi, bi)[c]
        c010 = at(ri, gi + 1, bi)[c]
        c110 = at(ri + 1, gi + 1, bi)[c]
        c001 = at(ri, gi, bi + 1)[c]
        c101 = at(ri + 1, gi, bi + 1)[c]
        c011 = at(ri, gi + 1, bi + 1)[c]
        c111 = at(ri + 1, gi + 1, bi + 1)[c]
        c00 = c000 + (c100 - c000) * rf
        c01 = c010 + (c110 - c010) * rf
        c10 = c001 + (c101 - c001) * rf
        c11 = c011 + (c111 - c011) * rf
        c0 = c00 + (c01 - c00) * gf
        c1 = c10 + (c11 - c10) * gf
        out[c] = c0 + (c1 - c0) * bf
    return out


def ycc_to_rgb_unclipped(y: float, cb: float, cr: float):
    cb -= 128.0
    cr -= 128.0
    return (y + 1.402 * cr,
            y - 0.344136 * cb - 0.714136 * cr,
            y + 1.772 * cb)


def rgb_to_ycc(r: float, g: float, b: float):
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b
    return (max(0.0, min(255.0, y)), max(0.0, min(255.0, cb)), max(0.0, min(255.0, cr)))


def _u8(v: float) -> int:
    return max(0, min(255, int(math.floor(v + 0.5))))


def bake_ycbcr_table(n_out: int, cube_size: int, cube, dmin, dmax) -> bytes:
    """Direct-YCbCr N^3 table with the GX9 delta rule (upstream cube.c default)."""
    n = n_out
    step = 16 if n == 17 else 8
    out = bytearray(n * n * n * 4)
    o = 0
    for cr_i in range(n):
        cr = float(min(cr_i * step, 255))
        for cb_i in range(n):
            cb = float(min(cb_i * step, 255))
            for y_i in range(n):
                y = float(min(y_i * step, 255))
                rgb = ycc_to_rgb_unclipped(y, cb, cr)
                rgbc = tuple(max(0.0, min(255.0, c)) for c in rgb)
                sampled = sample_cube(cube_size, cube, dmin, dmax,
                                      rgbc[0] / 255.0, rgbc[1] / 255.0, rgbc[2] / 255.0)
                # delta: keep the unclipped input's own colour and add the cube's correction
                out_rgb = tuple(rgb[c] + (sampled[c] * 255.0 - rgbc[c]) for c in range(3))
                ycc = rgb_to_ycc(*out_rgb)
                v = (_u8(ycc[0]) | (_u8(ycc[1]) << 8) | (_u8(ycc[2]) << 16))
                struct.pack_into("<I", out, o, v)
                o += 4
    return bytes(out)


def beef_zero_block() -> bytes:
    """{0xBEEF, 1} + zero payload.  GX9 does not read this block; --beef clip is a future option."""
    return struct.pack("<2H", 0xBEEF, 1) + b"\x00" * (S5L_BEEF - 4)


def make_s5l(cube_path: Path, title: str | None = None, size: int = 17, style: int | None = None,
             beef: str = "zero") -> bytes:
    if size not in (17, 33):
        raise SystemExit("--size must be 17 or 33")
    cube, rows, dmin, dmax, parsed_title = read_cube(cube_path)
    if beef != "zero":
        raise SystemExit("--beef clip requires the S5 octant map; use zero for the GX9 payload")
    st = read_photo_style(cube_path) if style is None else style
    t = truncate_utf8(title or parsed_title or cube_path.stem)
    table = bake_ycbcr_table(size, cube, rows, dmin, dmax)
    body = beef_zero_block() + table
    crc = zlib.crc32(body) & 0xFFFFFFFF
    flags = S5L_FLAG_BEEF9 | (S5L_FLAG_YCBCR17 if size == 17 else S5L_FLAG_YCBCR33)
    reserved = b"\x00" * 23 + bytes([st & 0xFF])
    hdr = struct.pack("<4I24s24s", S5L_MAGIC, S5L_VERSION, flags, crc,
                      t + b"\x00" * (24 - len(t)), reserved)
    assert len(hdr) == S5L_HDR
    blob = hdr + body
    want = S5L17_SIZE if size == 17 else S5L33_SIZE
    assert len(blob) == want, (len(blob), want)
    return blob


def inspect(path: Path) -> int:
    raw = path.read_bytes()
    if len(raw) not in (S5L17_SIZE, S5L33_SIZE):
        print(f"{path}: bad size {len(raw)} (expected {S5L17_SIZE} or {S5L33_SIZE})")
        return 1
    magic, ver, flags, crc, title, reserved = struct.unpack_from("<4I24s24s", raw)
    grid = 17 if len(raw) == S5L17_SIZE else 33
    want_flag = S5L_FLAG_YCBCR17 if grid == 17 else S5L_FLAG_YCBCR33
    ok = magic == S5L_MAGIC and ver == S5L_VERSION and (flags & (S5L_FLAG_BEEF9 | want_flag)) == (S5L_FLAG_BEEF9 | want_flag)
    calc = zlib.crc32(raw[S5L_HDR:]) & 0xFFFFFFFF
    name = title.split(b"\x00", 1)[0].decode("utf-8", errors="replace")
    style = reserved[23]
    print(f"{path}: {len(raw)} B, {grid}^3, magic={'OK' if magic == S5L_MAGIC else 'BAD'}, "
          f"ver={ver}, flags=0x{flags:X}, crc={'OK' if calc == crc else 'BAD'}, "
          f"title={name!r}, style={STYLE_NAMES.get(style, style)}")
    return 0 if ok and calc == crc else 1


def check_83(p: Path) -> None:
    stem, ext = p.stem, p.suffix.lstrip(".")
    if not (1 <= len(stem) <= 8 and 1 <= len(ext) <= 3 and
            all(c.isalnum() or c in "_-" for c in stem + ext)):
        print(f"[WARN] {p.name}: not FAT32 8.3 (use e.g. LUT00.S5L / 001.S5L)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", type=Path, help=".cube / .vlt source")
    ap.add_argument("--out", type=Path, help="output .S5L")
    ap.add_argument("--title", help="menu title (UTF-8, <=23 bytes)")
    ap.add_argument("--size", type=int, choices=(17, 33), default=17, help="Direct-YCbCr grid")
    ap.add_argument("--style", choices=("auto", "none") + tuple(t.lower() for t in STYLE_TAGS if t),
                    default="auto", type=str.lower, help="Photo Style tag stored at +0x3F")
    ap.add_argument("--beef", choices=("zero",), default="zero",
                    help="9^3 BEEF block (zero: GX9-only; clip needs the S5 map)")
    ap.add_argument("--batch", type=Path, help="directory of .cube files")
    ap.add_argument("--out-dir", type=Path, help="output directory for --batch")
    ap.add_argument("--gx9-slots", action="store_true",
                    help="batch output LUT00.S5L..LUT03.S5L (old navv 4-slot names) instead of 001.S5L..")
    ap.add_argument("--nova-slots", action="store_true",
                    help="batch output N.S5L.. for A:\\LUTS\\ (default start 1; nova-gx9 limit 64 slots)")
    ap.add_argument("--start", type=int, default=1, help="first numeric slot for --nova-slots (default 1)")
    ap.add_argument("--info", type=Path, help="inspect an .S5L")
    args = ap.parse_args()

    if args.info:
        return inspect(args.info)

    style = 0 if args.style == "none" else (None if args.style == "auto" else style_from_token(args.style))

    if args.batch:
        if not args.out_dir:
            ap.error("--batch requires --out-dir")
        srcs = sorted(p for p in args.batch.iterdir()
                      if p.is_file() and p.suffix.lower() in (".cube", ".vlt"))
        if not srcs:
            ap.error(f"no .cube/.vlt in {args.batch}")
        if args.gx9_slots and args.nova_slots:
            ap.error("--gx9-slots and --nova-slots are mutually exclusive")
        if args.gx9_slots and len(srcs) > 4:
            ap.error("--gx9-slots supports at most 4 files (LUT00..LUT03)")
        if args.nova_slots and (args.start < 1 or args.start + len(srcs) - 1 > 64):
            ap.error("--nova-slots supports 64 slots total (A:\\LUTS\\1.S5L..64.S5L); adjust --start")
        args.out_dir.mkdir(parents=True, exist_ok=True)
        manifest = ["# GX9-delta S5L manifest\n"]
        for i, src in enumerate(srcs[:256], 1):
            if src.suffix.lower() == ".vlt":
                raise SystemExit(f"{src}: .VLT is not implemented yet; convert to .cube first")
            if args.gx9_slots:
                name = f"LUT{i-1:02d}.S5L"
            elif args.nova_slots:
                name = f"{args.start + i - 1}.S5L"
            else:
                name = f"{i:03d}.S5L"
            out = args.out_dir / name
            blob = make_s5l(src, title=None, size=args.size, style=style, beef=args.beef)
            out.write_bytes(blob)
            manifest.append(f"{out.name}\n")
            print(f"[BAKED] {src.name} -> {out.name} ({len(blob)} B, {args.size}^3)")
        (args.out_dir / "S5L.TXT").write_text("".join(manifest), encoding="ascii")
        return 0

    if not args.input or not args.out:
        ap.error("specify --input and --out, or --batch/--info")
    if args.input.suffix.lower() == ".vlt":
        raise SystemExit(".VLT is not implemented yet; convert to .cube first")
    blob = make_s5l(args.input, title=args.title, size=args.size, style=style, beef=args.beef)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(blob)
    check_83(args.out)
    print(f"[BAKED] {args.input} -> {args.out} ({len(blob)} B, {args.size}^3)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
