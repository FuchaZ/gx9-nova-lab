#!/usr/bin/env python3
"""nova_builtin_to_s5l.py -- export the built-in curated LUTs to SD-card S5L files.

Model (2026-12-15): every LUT (built-in + user) lives on the SD card as an S5L file under
A:\\LUTS\\1..64.S5L (total limit 64).  The firmware no longer needs to read the built-in 9^3
tables from NOVALUTS.BIN; this tool converts the 56 curated 9^3 tables (selected by the
g_curated_films[] list in gx9-studio/src/gx9_ldr.c) into 17^3 Direct-YCbCr S5L files.

The S5L 17^3 grid contains the GX9 9^3 grid exactly (17^3 index = 0,2,...,14,16 for
0,32,...,224,255).  Even grid nodes are filled with the original 6-bit values multiplied by 4
so the firmware's `(v + 2) >> 2` quantisation recovers the original 6-bit table bit-exactly.
Odd (non-GX9) nodes are trilinearly interpolated for other S5 readers.

Usage:
  python tools/nova_builtin_to_s5l.py --out-dir <dir>
  python tools/nova_builtin_to_s5l.py --nlut <NOVALUTS.BIN> --src <gx9_ldr.c> --out-dir <dir>
  python tools/nova_builtin_to_s5l.py --out-dir out/card-s5l-unified-20261215/LUTS
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
import zlib
from pathlib import Path

NLUT_STRIDE = 2212
NLUT_TABLE_OFF = 24
NLUT_TABLE_LEN = 2187  # 9^3 * 3
S5L_MAGIC = 0x314C3553
S5L_VERSION = 1
S5L_FLAGS = 0x01 | 0x02  # BEEF9 | YCBCR17
S5L_HDR = 64
S5L_BEEF = 2944
S5L17_N = 17
S5L17_SIZE = S5L_HDR + S5L_BEEF + S5L17_N ** 3 * 4


def load_curated(src: Path) -> list[tuple[int, int, str]]:
    text = src.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"static const curated_film_t g_curated_films\[\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        raise SystemExit(f"{src}: g_curated_films[] not found")
    entries = re.findall(r"\{\s*(\d+)u\s*,\s*(\d+)u\s*,\s*\"([^\"]+)\"\s*\}", m.group(1))
    if len(entries) != 56:
        raise SystemExit(f"{src}: expected 56 curated entries, found {len(entries)}")
    return [(int(a), int(b), c) for a, b, c in entries]


def load_nlut(path: Path) -> tuple[int, bytes]:
    raw = path.read_bytes()
    if raw[:4] != b"NLUT":
        raise SystemExit(f"{path}: not an NLUT pack")
    count = raw[4] | (raw[5] << 8)
    stride = raw[6] | (raw[7] << 8)
    if stride != NLUT_STRIDE:
        raise SystemExit(f"{path}: unexpected stride {stride}")
    return count, raw


def nlut_record(raw: bytes, rec_idx: int) -> bytes:
    off = 8 + rec_idx * NLUT_STRIDE + NLUT_TABLE_OFF
    return raw[off:off + NLUT_TABLE_LEN]


def sample9(table: bytes, y: float, cb: float, cr: float, ch: int) -> float:
    def cl(v: float) -> float:
        return 0.0 if v < 0.0 else (8.0 if v > 8.0 else v)

    y = cl(y); cb = cl(cb); cr = cl(cr)
    y0 = min(int(y), 8); cb0 = min(int(cb), 8); cr0 = min(int(cr), 8)
    y1 = min(y0 + 1, 8); cb1 = min(cb0 + 1, 8); cr1 = min(cr0 + 1, 8)
    fy = y - y0; fcb = cb - cb0; fcr = cr - cr0

    def at(iy: int, icb: int, icr: int) -> float:
        return float(table[((iy * 9 + icb) * 9 + icr) * 3 + ch])

    c00 = at(y0, cb0, cr0) + (at(y0, cb0, cr1) - at(y0, cb0, cr0)) * fcr
    c01 = at(y0, cb1, cr0) + (at(y0, cb1, cr1) - at(y0, cb1, cr0)) * fcr
    c10 = at(y1, cb0, cr0) + (at(y1, cb0, cr1) - at(y1, cb0, cr0)) * fcr
    c11 = at(y1, cb1, cr0) + (at(y1, cb1, cr1) - at(y1, cb1, cr0)) * fcr
    c0 = c00 + (c01 - c00) * fcb
    c1 = c10 + (c11 - c10) * fcb
    return c0 + (c1 - c0) * fy


def pos17(k: int) -> float:
    return 8.0 if k == 16 else k / 2.0


def build_s5l(name: str, table9: bytes) -> bytes:
    tab = bytearray(S5L17_N ** 3 * 4)
    for cr_i in range(S5L17_N):
        pcr = pos17(cr_i)
        for cb_i in range(S5L17_N):
            pcb = pos17(cb_i)
            for y_i in range(S5L17_N):
                py = pos17(y_i)
                vals = [max(0, min(63, int(round(sample9(table9, py, pcb, pcr, ch))))) for ch in range(3)]
                word = (vals[0] * 4) | ((vals[1] * 4) << 8) | ((vals[2] * 4) << 16)
                struct.pack_into("<I", tab, ((cr_i * S5L17_N + cb_i) * S5L17_N + y_i) * 4, word)

    beef = struct.pack("<2H", 0xBEEF, 1) + bytes(S5L_BEEF - 4)
    body = beef + bytes(tab)
    crc = zlib.crc32(body) & 0xFFFFFFFF
    title = name.encode("utf-8")[:23]
    title += bytes(24 - len(title))
    reserved = bytes(23) + bytes([0])  # photo_style = none
    hdr = struct.pack("<4I24s24s", S5L_MAGIC, S5L_VERSION, S5L_FLAGS, crc, title, reserved)
    assert len(hdr) == S5L_HDR
    blob = hdr + body
    assert len(blob) == S5L17_SIZE
    return blob


def verify_roundtrip(blob: bytes, table9: bytes) -> None:
    tab = blob[S5L_HDR + S5L_BEEF:]
    for iy9 in range(9):
        yi = 16 if iy9 == 8 else iy9 * 2
        for icb9 in range(9):
            cbi = 16 if icb9 == 8 else icb9 * 2
            for icr9 in range(9):
                cri = 16 if icr9 == 8 else icr9 * 2
                off = ((cri * 17 + cbi) * 17 + yi) * 4
                word = struct.unpack_from("<I", tab, off)[0]
                base = ((iy9 * 9 + icb9) * 9 + icr9) * 3
                for cc in range(3):
                    v = (word >> (8 * cc)) & 0xFF
                    q = (v + 2) >> 2
                    if q != table9[base + cc]:
                        raise SystemExit(f"roundtrip mismatch at ({iy9},{icb9},{icr9}) ch{cc}")


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    sibling = root.parent / "gx9-nova-gx9" / "gx9-studio"
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nlut", type=Path, default=sibling / "dist" / "NOVALUTS.BIN")
    ap.add_argument("--src", type=Path, default=sibling / "src" / "gx9_ldr.c")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--start", type=int, default=1, help="first output slot number (default 1)")
    args = ap.parse_args()

    curated = load_curated(args.src)
    count, raw = load_nlut(args.nlut)
    missing = [rec for rec, _cat, _name in curated if rec >= count]
    if missing:
        raise SystemExit(f"{args.nlut}: curated rec_idx out of range {missing[:3]} (count={count})")
    if args.start < 1 or args.start + len(curated) - 1 > 64:
        raise SystemExit("--start must leave all 56 built-in files within slots 1..64")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest = ["# built-in curated LUTs -> S5L 17^3 (GX9 9^3 subset bit-exact)\n"]
    for i, (rec, cat, name) in enumerate(curated):
        table9 = nlut_record(raw, rec)
        blob = build_s5l(name, table9)
        verify_roundtrip(blob, table9)
        out = args.out_dir / f"{args.start + i}.S5L"
        out.write_bytes(blob)
        manifest.append(f"{out.name}\t{name}\n")
    (args.out_dir / "S5L.TXT").write_text("".join(manifest), encoding="utf-8")
    print(f"[BAKED] {len(curated)} built-in LUTs -> {args.out_dir}/{args.start}.S5L..{args.start + len(curated) - 1}.S5L "
          f"({S5L17_SIZE} B each; 9^3 subset verified bit-exact)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
