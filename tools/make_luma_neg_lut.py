# -*- coding: utf-8 -*-
"""make_luma_neg_lut.py -- build a single-table NOVALUTS.BIN for the 0x07-vs-0x05 A/B.

The table is a "pure luma negative": Y is inverted, Cb/Cr are identity.
Per docs/CAPTURE-LUT-SPEC.md §3 (upstream novax9):
  flags 0x07 = Y + Cb + Cr through the LUT  -> the image becomes a negative
  flags 0x05 = chroma only, Y dropped       -> with Cb/Cr identity, nothing changes

So one look gives a decisive A/B on real hardware: switch LUTFLAGS in NOVAHOLD.CFG
and compare the saved JPEG on a computer.

Table layout (see archive/legacy/port/gx9/navv4/nav_lut.c and tools/cube2novaluts.py):
  header 8 B : 'N','L','U','T', count_u16_le, rec_u16_le (2212)
  record 2212 B: +0..18 name (19 B, NUL padded), +20 group (=11), +24 729x3 bytes
  entry order: (iy*9 + icb)*9 + icr, each channel 0..63
  entry bytes: [Y, Cr, Cb]

6-bit lattice codes for input index n (0..8), see lut3d.h:
  Y  = 32*n            (n=8 -> 255)
  Cb = 128 + 32*(n-4)
  Cr = same as Cb
so the 6-bit value of an identity channel is min(8*n, 63) (n=8 -> 255/4 -> 63).

usage: py tools/make_luma_neg_lut.py [out_dir]
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

NODES = 729
REC = 2212
GROUP_CARD = 11
NAME = "LUMA-NEG"


def in6(n: int) -> int:
    """6-bit value of the identity mapping for lattice index n (0..8)."""
    return min(8 * n, 63)


def build_table() -> bytes:
    out = bytearray()
    for iy in range(9):
        for icb in range(9):
            for icr in range(9):
                y_out = 63 - in6(iy)          # invert luma
                cr_out = in6(icr)             # identity chroma
                cb_out = in6(icb)
                out += bytes((y_out, cr_out, cb_out))
    assert len(out) == NODES * 3, len(out)
    return bytes(out)


def build_file(table: bytes) -> bytes:
    rec = bytearray(REC)
    nb = NAME.encode("ascii")
    assert len(nb) < 19
    rec[0:len(nb)] = nb
    rec[20] = GROUP_CARD
    rec[24:24 + len(table)] = table
    hdr = b"NLUT" + struct.pack("<HH", 1, REC)
    return hdr + bytes(rec)


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("out/lut-ab-2026-12-11")
    out_dir.mkdir(parents=True, exist_ok=True)
    table = build_table()
    data = build_file(table)
    path = out_dir / "NOVALUTS.BIN"
    path.write_bytes(data)

    # self-checks: the corners and the neutral centre
    def node(iy, icb, icr):
        i = (iy * 9 + icb) * 9 + icr
        return tuple(table[i * 3:i * 3 + 3])

    assert node(0, 4, 4) == (63, 32, 32), node(0, 4, 4)   # black -> white
    assert node(8, 4, 4) == (0, 32, 32), node(8, 4, 4)    # white -> black
    assert node(4, 4, 4) == (31, 32, 32), node(4, 4, 4)   # mid grey -> mid grey (31/32)
    assert node(4, 0, 8) == (31, 63, 0), node(4, 0, 8)    # chroma identity

    print(f"wrote {path} ({len(data)} B)")
    print(f"  header : {data[:4]!r} count={struct.unpack('<H', data[4:6])[0]} rec={struct.unpack('<H', data[6:8])[0]}")
    print(f"  name   : {data[8:8 + 19].rstrip(bytes([0])).decode()}")
    print(f"  group  : {data[8 + 20]}")
    print(f"  table  : {len(table)} B, order (iy*9+icb)*9+icr, bytes [Y, Cr, Cb]")
    print("  corners: black->%s  white->%s  mid->%s" % (node(0, 4, 4), node(8, 4, 4), node(4, 4, 4)))


if __name__ == "__main__":
    main()
