#!/usr/bin/env python3
"""gen_lut_bin.py -- minimal local replacement for the sibling repo's missing tools/gen_lut_bin.py.

Writes a card file the navv13-style LUT engine accepts:

    a:/NOVALUT.BIN = 32-byte header + 729 packed nodes (2916 B)

    header  "NVLUTBIN" | u16 version 1 | u16 hdr_size 32 | u32 nodes 729
            | u32 mode 7 | u32 flags 7 | u32 serial | u32 crc32(body)
    body    the packed nodes in NOVA's parity sub-lattice order
            (lut3d_lite.c lut3d_pack: groups {0,4,1,2,5,6,3,7}, per parity class)

Default output is the identity table (the same 2916 bytes the C packer produces for
lut3d_identity_lut()).  --lut FILE packs a raw 729*3 byte table (Y,Cb,Cr per node,
index (iy*9+icb)*9+icr).  Only what the static tests need: no full .cube pipeline.

Adapted for port/gx9/navv4/lut3d_exp (2026-12-10) from the sibling test
test_lut3d_pack.py's expectations.  No licence-bearing code was copied; the packing
order is NOVA's (MIT + Commons Clause).
"""
from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

NODES = 729
HDR = 32
GRP = (0, 4, 1, 2, 5, 6, 3, 7)


def identity_table() -> bytes:
    """729*3 table {Y,Cb,Cr}, entry index (iy*9+icb)*9+icr, 6-bit values."""
    t = bytearray(NODES * 3)
    at = 0
    for iy in range(9):
        for icb in range(9):
            for icr in range(9):
                t[at + 0] = min(8 * iy, 63)
                t[at + 1] = min(8 * icb, 63)
                t[at + 2] = min(8 * icr, 63)
                at += 3
    return bytes(t)


def pack_nodes(table: bytes) -> bytes:
    """Pack 729*3 into the 2916-byte hardware node order (NOVA lut3d_pack)."""
    if len(table) != NODES * 3:
        raise ValueError("table must be 729*3 bytes, got %d" % len(table))
    out = bytearray(NODES * 4)
    n = 0
    for d in range(8):
        pb = d & 1
        pc = (d >> 1) & 1
        pa = (d >> 2) & 1
        for g in range(8):
            want = GRP[g]
            for i in range(pa, 9, 2):
                for k in range(pc, 9, 2):
                    for j in range(pb, 9, 2):
                        m = ((1 if i == 8 else 0) << 2) | ((1 if j == 8 else 0) << 1) | (1 if k == 8 else 0)
                        if m != want:
                            continue
                        e = (i * 9 + k) * 9 + j
                        y = table[e * 3 + 0] & 63
                        cb = table[e * 3 + 1] & 63
                        cr = table[e * 3 + 2] & 63
                        struct.pack_into("<HH", out, n * 4, y, cr | (cb << 6))
                        n += 1
    if n != NODES:
        raise ValueError("packed %d nodes, expected %d" % (n, NODES))
    return bytes(out)


def build_file(nodes: bytes, serial: int = 0x0BADF00D) -> bytes:
    """32-byte header + 2916-byte body (2948 bytes total)."""
    if len(nodes) != NODES * 4:
        raise ValueError("nodes must be 2916 bytes, got %d" % len(nodes))
    hdr = b"NVLUTBIN" + struct.pack("<HHIIII", 1, HDR, NODES, 7, 7, serial)
    return hdr + struct.pack("<I", zlib.crc32(nodes) & 0xFFFFFFFF) + nodes


def read_cube(path) -> tuple:
    """Minimal .cube reader -> (size, dmin, dmax, rows); rows are (r,g,b), red fastest."""
    size = 0
    dmin = [0.0, 0.0, 0.0]
    dmax = [1.0, 1.0, 1.0]
    vals = []
    for raw in Path(path).read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        key = parts[0].upper()
        if key == "LUT_3D_SIZE":
            size = int(parts[1])
        elif key == "DOMAIN_MIN":
            dmin = [float(x) for x in parts[1:4]]
        elif key == "DOMAIN_MAX":
            dmax = [float(x) for x in parts[1:4]]
        elif key == "TITLE":
            pass
        elif len(parts) == 3:
            vals.append((float(parts[0]), float(parts[1]), float(parts[2])))
    if size < 2 or len(vals) != size ** 3:
        raise ValueError("cube: size=%d rows=%d" % (size, len(vals)))
    return size, dmin, dmax, vals


def cube_to_table(size: int, dmin, dmax, vals) -> bytes:
    """Trilinear 3D-cube -> 729*3 table, quantised to 6 bits (0..63)."""
    def at(r, g, b):
        return vals[(b * size + g) * size + r]

    def mix(c0, c1, t):
        return (c0[0] + (c1[0] - c0[0]) * t,
                c0[1] + (c1[1] - c0[1]) * t,
                c0[2] + (c1[2] - c0[2]) * t)

    out = bytearray(NODES * 3)
    n = 0
    for iy in range(9):
        for icb in range(9):
            for icr in range(9):
                fr = iy / 8.0 * (size - 1)
                fg = icb / 8.0 * (size - 1)
                fb = icr / 8.0 * (size - 1)
                r0 = min(int(fr), size - 2)
                g0 = min(int(fg), size - 2)
                b0 = min(int(fb), size - 2)
                tr, tg, tb = fr - r0, fg - g0, fb - b0
                c000 = at(r0, g0, b0)
                c100 = at(min(r0 + 1, size - 1), g0, b0)
                c010 = at(r0, min(g0 + 1, size - 1), b0)
                c110 = at(min(r0 + 1, size - 1), min(g0 + 1, size - 1), b0)
                c001 = at(r0, g0, min(b0 + 1, size - 1))
                c101 = at(min(r0 + 1, size - 1), g0, min(b0 + 1, size - 1))
                c011 = at(r0, min(g0 + 1, size - 1), min(b0 + 1, size - 1))
                c111 = at(min(r0 + 1, size - 1), min(g0 + 1, size - 1), min(b0 + 1, size - 1))
                c0 = mix(mix(c000, c100, tr), mix(c010, c110, tr), tg)
                c1 = mix(mix(c001, c101, tr), mix(c011, c111, tr), tg)
                rgb = mix(c0, c1, tb)
                out[n * 3 + 0] = max(0, min(63, int(round(rgb[0] * 63))))
                out[n * 3 + 1] = max(0, min(63, int(round(rgb[1] * 63))))
                out[n * 3 + 2] = max(0, min(63, int(round(rgb[2] * 63))))
                n += 1
    return bytes(out)


def main(argv) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="NOVALUT.BIN")
    ap.add_argument("--lut", help="raw 729*3 byte table (Y,Cb,Cr) instead of identity")
    ap.add_argument("--serial", type=lambda s: int(s, 0), default=0x0BADF00D)
    a = ap.parse_args(argv)
    if a.lut:
        table = Path(a.lut).read_bytes()
        if len(table) != NODES * 3:
            raise SystemExit("--lut must be 729*3 bytes")
    else:
        table = identity_table()
    Path(a.out).write_bytes(build_file(pack_nodes(table), a.serial))
    print("wrote %s (%d bytes)" % (a.out, HDR + NODES * 4))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
