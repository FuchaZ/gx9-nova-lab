#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-tests for tools/repack_novaui.py -- run: python tools/test_repack_novaui.py -v"""
from __future__ import annotations

import io
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import repack_novaui as R  # noqa: E402

REPO_ROOT = HERE.parent
ORIGINAL = REPO_ROOT.parent / "gx9-nova-gx9" / "gx9-studio" / "dist" / "NOVAUI.BIN"
SRC_DIR = REPO_ROOT.parent / "gx9-nova-gx9" / "gx9-studio" / "src"

SRC_C = (
    "/* block comment: 未 用 */\n"
    "// line comment: 未 用\n"
    'static const char *s = "中文字";\n'
    'static const char *hex = "\\xe4\\xb8\\xad";\n'
    'static const char *oct = "\\344\\270\\255";\n'
    "static char q = '\"';\n"
    'static const char *u = "\\u5b57";\n'
    'static const char *after = "A"; /* 未 */\n'
)
SRC_H = '#define HDR_TITLE "中"\n/* 未 */\n'


def data4(w: int, h: int, seed: int = 0) -> bytes:
    rb = (w + 1) >> 1
    out = bytearray()
    for y in range(h):
        for b in range(rb):
            hi = (seed + y * 3 + b * 5) % 16
            lo = (seed + y * 7 + b * 2 + 1) % 16
            out.append((hi << 4) | lo)
    return bytes(out)


def font_seg(glyphs, line_h=20, pad=4, pad2=1) -> bytes:
    table = bytearray()
    blob = bytearray()
    for cp, bx, by, w, h, adv, flags, data in glyphs:
        if w == 0 or h == 0:
            off = 0
        else:
            off = len(blob)
            blob += data
        table += struct.pack("<IHbbBBBB", off, cp, bx, by, w, h, adv, flags)
    return struct.pack("<HHHH", line_h, pad, len(glyphs), pad2) + bytes(table) + bytes(blob)


def synthetic_pack() -> bytes:
    space = (0x20, 0, 0, 0, 0, 6, 1, b"")

    def g(cp, w=4, h=3, seed=1):
        return (cp, 1, -1, w, h, w + 2, 1, data4(w, h, seed))

    f0 = [space, g(0x41, seed=1), g(0x42, seed=2), g(0x4E2D, 5, 4, 3), g(0x672A, 3, 2, 4), g(0x7528, 2, 2, 5)]
    f1 = [space, g(0x41, seed=6), g(0x42, seed=7), g(0x4E2D, 5, 4, 8), g(0x5B57, 6, 3, 9), g(0x672A, 3, 2, 10)]
    f2 = [space, g(0x41, seed=11), g(0x42, seed=12), g(0x4E2D, 5, 4, 13), g(0x672A, 3, 2, 14)]
    wm = [space, g(0x41, seed=20), g(0x42, seed=21)]

    segs = [
        ("font0", font_seg(f0, 24)),
        ("font1", font_seg(f1, 29)),
        ("font2", font_seg(f2, 38)),
        ("badge", b"BADGE" * 4),
        ("home0", b"homeA" * 3),
        ("home1", b"homeB" * 3),
        ("home2", b"homeC" * 3),
    ]
    segs += [("can%d" % i, bytes([0x30 + i]) * (17 + i)) for i in range(13)]
    segs += [("wm", font_seg(wm, 35)), ("m43", b"M43!" * 5)]

    header = bytearray(108)
    offs = {}
    body = bytearray()
    cur = 108
    for name, seg in segs:
        offs[name] = cur
        body += seg
        cur += len(seg)
    total = cur
    struct.pack_into("<III", header, 0, R.NOVAUI_MAGIC, R.NOVAUI_VER, total)
    struct.pack_into("<3I", header, 12, offs["font0"], offs["font1"], offs["font2"])
    struct.pack_into("<I", header, 24, offs["badge"])
    struct.pack_into("<3I", header, 28, offs["home0"], offs["home1"], offs["home2"])
    struct.pack_into("<I", header, 40, 13)
    struct.pack_into("<13I", header, 44, *[offs["can%d" % i] for i in range(13)])
    struct.pack_into("<II", header, 100, offs["wm"], offs["m43"])
    return bytes(header) + bytes(body)


class ConvertTest(unittest.TestCase):
    def test_4bit_to_2bit_formula(self):
        w, h = 5, 2
        data = data4(w, h, 7)
        out = R.convert_4bit_to_2bit(data, w, h)
        self.assertEqual(len(out), ((w + 3) >> 2) * h)
        rb4 = (w + 1) >> 1
        for y in range(h):
            for x in range(w):
                b = data[y * rb4 + (x >> 1)]
                q4 = (b >> 4) if (x & 1) == 0 else (b & 15)
                q2 = (q4 * 3 + 7) // 15
                got = (out[y * 2 + (x >> 2)] >> (6 - ((x & 3) << 1))) & 3
                self.assertEqual(got, q2)
        # unused pixel slots in the last byte of each row must stay zero (w=5 -> 3 slots)
        self.assertEqual(out[1] & 0x3F, 0)
        self.assertEqual(out[3] & 0x3F, 0)
        # endpoint values
        self.assertEqual((0 * 3 + 7) // 15, 0)
        self.assertEqual((15 * 3 + 7) // 15, 3)

    def test_scan_c_string_literals(self):
        cps = R.scan_c_string_literals(SRC_C + SRC_H)
        for ch in "中文字A":
            self.assertIn(ord(ch), cps, ch)
        for ch in "未用":
            self.assertNotIn(ord(ch), cps, ch)
        self.assertNotIn(34, cps)  # '"' inside a char constant must not open a string


class SyntheticRepackTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="repack-novaui-test-")
        self.tmp = Path(self._tmp.name)
        self.pack = synthetic_pack()
        self.inp = self.tmp / "NOVAUI.BIN"
        self.inp.write_bytes(self.pack)
        self.src = self.tmp / "src"
        self.src.mkdir()
        (self.src / "a.c").write_text(SRC_C, encoding="utf-8")
        (self.src / "b.h").write_text(SRC_H, encoding="utf-8")
        self.used = R.collect_source_charset(self.src)[0]

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, *argv):
        buf_out, buf_err = io.StringIO(), io.StringIO()
        with redirect_stdout(buf_out), redirect_stderr(buf_err):
            rc = R.main(list(argv))
        return rc, buf_out.getvalue(), buf_err.getvalue()

    def _repack(self, level: str, name: str | None = None) -> bytes:
        out = self.tmp / "sub" / (name or f"NOVAUI_{level}.BIN")
        rc, so, se = self._run("--in", str(self.inp), "--level", level,
                               "--out", str(out), "--prune-src", str(self.src))
        self.assertEqual(rc, 0, se)
        self.assertIn("selfcheck: PASS", so)
        return out.read_bytes()

    def test_source_charset(self):
        self.assertEqual(self.used, {0x4E2D, 0x6587, 0x5B57})

    def test_levels_policy(self):
        src = R.parse_pack(self.pack)
        blobs = {lvl: self._repack(lvl) for lvl in ("A", "B", "C")}
        sizes = {lvl: len(b) for lvl, b in blobs.items()}
        self.assertLess(sizes["B"], sizes["A"])
        self.assertLess(sizes["C"], sizes["B"])

        pa, pb, pc = (R.parse_pack(blobs[lvl]) for lvl in ("A", "B", "C"))
        # canister trimming: keep can0 only, identical bytes
        for p in (pa, pb, pc):
            self.assertEqual(p.can_count, 1)
            self.assertEqual(p.cans, [src.cans[0]])
            self.assertEqual(struct.unpack_from("<12I", p.header, 48), (0,) * 12)
        # untouched segments survive byte-for-byte (also checked by verify_repack)
        self.assertEqual(pa.badge, src.badge)
        self.assertEqual(pa.wm, src.wm)
        self.assertEqual(pa.m43, src.m43)
        # A keeps the code point sets and 4-bit flags
        for i in range(3):
            self.assertEqual(pa.fonts[i].codes, src.fonts[i].codes)
            self.assertTrue(all(g.flags & 1 for g in pa.fonts[i].glyphs))
        # B: all 2-bit, same code points
        for i in range(3):
            self.assertEqual(pb.fonts[i].codes, src.fonts[i].codes)
            self.assertTrue(all((g.flags & 1) == 0 for g in pb.fonts[i].glyphs))
        # C: unused non-ASCII removed, ASCII and used chars kept
        self.assertEqual(pc.fonts[0].codes, [0x20, 0x41, 0x42, 0x4E2D])
        self.assertEqual(pc.fonts[1].codes, [0x20, 0x41, 0x42, 0x4E2D, 0x5B57])
        self.assertEqual(pc.fonts[2].codes, [0x20, 0x41, 0x42, 0x4E2D])
        for i in range(3):
            self.assertNotIn(0x672A, pc.fonts[i].codes)
            self.assertNotIn(0x7528, pc.fonts[i].codes)
            self.assertTrue(all(g.cp <= 0x7F or g.cp in self.used for g in pc.fonts[i].glyphs))
        # empty glyphs carry no data (parse_font enforces off=0 for them)
        for p in (pa, pb, pc):
            for g in p.fonts[0].glyphs:
                if g.is_empty:
                    self.assertEqual(g.data, b"")

    def test_verify_rejects_wrong_level(self):
        blobs = {lvl: self._repack(lvl) for lvl in ("A", "B", "C")}
        src = R.parse_pack(self.pack)
        self.assertEqual(R.verify_repack(src, blobs["A"], "A", None), [])
        self.assertEqual(R.verify_repack(src, blobs["B"], "B", None), [])
        self.assertEqual(R.verify_repack(src, blobs["C"], "C", self.used), [])
        self.assertNotEqual(R.verify_repack(src, blobs["A"], "B", self.used), [])
        self.assertNotEqual(R.verify_repack(src, blobs["B"], "C", self.used), [])

    def test_selfcheck_cli_and_corruption(self):
        c_path = self.tmp / "C.BIN"
        c_path.write_bytes(self._repack("C"))
        rc, so, se = self._run("--in", str(c_path), "--selfcheck", "--level", "C",
                               "--prune-src", str(self.src))
        self.assertEqual(rc, 0, se)
        self.assertIn("selfcheck: PASS", so)
        # structure selfcheck (no level) also passes
        rc, _, se = self._run("--in", str(c_path), "--selfcheck", "--quiet")
        self.assertEqual(rc, 0, se)

        blob = bytearray(c_path.read_bytes())
        # 1) total field mismatch
        bad = bytearray(blob)
        struct.pack_into("<I", bad, 8, len(bad) + 1)
        self.assertNotEqual(R.selfcheck_structure(bytes(bad)), [])
        # 2) descending glyph table (swap cp of entries 0 and 1 in font0)
        bad = bytearray(blob)
        font0_off = struct.unpack_from("<I", bad, 12)[0]
        struct.pack_into("<H", bad, font0_off + 8 + 4, 0x42)
        struct.pack_into("<H", bad, font0_off + 8 + 12 + 4, 0x20)
        self.assertNotEqual(R.selfcheck_structure(bytes(bad)), [])
        # 3) bad magic
        bad = bytearray(blob)
        struct.pack_into("<I", bad, 0, 0x12345678)
        self.assertNotEqual(R.selfcheck_structure(bytes(bad)), [])

    def test_refuses_c_without_sources(self):
        out = self.tmp / "no_src.BIN"
        rc, _, se = self._run("--in", str(self.inp), "--level", "C", "--out", str(out),
                              "--prune-src", str(self.tmp / "does-not-exist"))
        self.assertEqual(rc, 1)
        self.assertFalse(out.exists())
        self.assertIn("--prune-src", se)


@unittest.skipUnless(ORIGINAL.is_file() and SRC_DIR.is_dir(),
                     "original NOVAUI.BIN / firmware src tree not present")
class RealPackTest(unittest.TestCase):
    def test_original_sizes_and_policy(self):
        data = ORIGINAL.read_bytes()
        src = R.parse_pack(data)
        self.assertEqual(len(src.cans), 13)
        used, per_file = R.collect_source_charset(SRC_DIR)
        self.assertGreater(len(per_file), 0)
        a = R.build_pack(src, "A")
        b = R.build_pack(src, "B")
        c = R.build_pack(src, "C", used)
        self.assertEqual(len(a), 268448)
        self.assertEqual(len(b), 162125)
        self.assertLess(len(c), len(b))
        self.assertEqual(R.verify_repack(src, a, "A", None), [])
        self.assertEqual(R.verify_repack(src, b, "B", None), [])
        self.assertEqual(R.verify_repack(src, c, "C", used), [])
        pc = R.parse_pack(c)
        for font in pc.fonts:
            for g in font.glyphs:
                if g.cp > 0x7F:
                    self.assertIn(g.cp, used)
        # source-string glyphs that existed in any source font survive somewhere
        union_in = {g.cp for f in src.fonts for g in f.glyphs}
        union_out = {g.cp for f in pc.fonts for g in f.glyphs}
        self.assertEqual({x for x in used if x in union_in}, {x for x in used if x in union_out})
        # stand-alone selfcheck on the C output
        problems, warnings = R.selfcheck_level(c, "C", used)
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
