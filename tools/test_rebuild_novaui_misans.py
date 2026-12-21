#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-tests for tools/rebuild_novaui_misans.py (LUT title scan + auto extra chars).

Run: python tools/test_rebuild_novaui_misans.py -v
"""
from __future__ import annotations

import contextlib
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_novaui_misans as M  # noqa: E402

REPO_ROOT = HERE.parent
BASE_C = REPO_ROOT / "out" / "novaui-opt" / "NOVAUI_C.BIN"
EXTRA = REPO_ROOT / "out" / "novaui-opt" / "misans_extra_chars.txt"


def _find_font():
    env = os.environ.get("MISANS_FONT", "").strip()
    cands = [Path(env)] if env else []
    for env_name in ("APPDATA", "LOCALAPPDATA"):
        base = os.environ.get(env_name, "")
        if base:
            cands.append(Path(base) / "misyrup" / "fonts" / "MiSans-Medium.ttf")
    cands.append(Path.home() / "AppData" / "Roaming" / "misyrup" / "fonts" / "MiSans-Medium.ttf")
    for p in cands:
        if p.is_file():
            return p
    return None


FONT = _find_font()


def make_s5l_with_title(path: Path, title: str) -> None:
    hdr = bytearray(64)
    struct.pack_into("<4I24s", hdr, 0, 0x314C3553, 1, 0, 0, b"")
    tb = title.encode("utf-8")[:23]
    hdr[16:16 + len(tb)] = tb
    path.write_bytes(bytes(hdr))


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rebuild-misans-test-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_scan_s5l_and_cube_titles(self):
        make_s5l_with_title(self.tmp / "1.S5L", "理光负片")
        (self.tmp / "宝丽来·600.cube").write_text(
            'TITLE "宝丽来·600"\nLUT_3D_SIZE 2\n0 0 0\n', encoding="utf-8")
        sub = self.tmp / "sub"
        sub.mkdir()
        (sub / "x.CUB").write_text('LUT_3D_SIZE 2\nTITLE "宝丽"\n', encoding="utf-8")
        (sub / "note.txt").write_text("宝丽来", encoding="utf-8")  # ignored suffix
        cps, ignored, n = M.scan_lut_title_chars([self.tmp])
        self.assertEqual(n, 3)
        text = "".join(chr(c) for c in cps)
        for ch in "理光负片宝丽来":
            self.assertIn(ch, text)
        self.assertEqual(ignored, ["·"])

    def test_scan_missing_path_raises(self):
        with self.assertRaises(M.R.RepackError):
            M.scan_lut_title_chars([self.tmp / "nope"])

    def test_append_extra_chars_adds_only_new(self):
        p = self.tmp / "extra.txt"
        p.write_text("# comment\n理光\n", encoding="utf-8")
        added = M.append_extra_chars(p, [ord("理"), ord("宝"), ord("光")])
        self.assertEqual(added, [ord("宝")])
        text = p.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# comment\n"))
        self.assertIn("宝", text)
        self.assertEqual(M.append_extra_chars(p, [ord("宝")]), [])


@unittest.skipUnless(BASE_C.is_file() and EXTRA.is_file() and FONT is not None,
                     "local NOVAUI_C.BIN / misans_extra_chars.txt / MiSans-Medium.ttf not available")
class RebuildWithLutsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rebuild-misans-int-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_rebuild_auto_adds_lut_chars_and_updates_extra(self):
        target_cps = [ord("丽"), ord("塔")]  # common chars, not in base C
        base = M.R.parse_pack(BASE_C.read_bytes())
        base_cps = {g.cp for f in base.fonts for g in f.glyphs if M.is_cjk(g.cp)}
        for cp in target_cps:
            self.assertNotIn(cp, base_cps)
        extra_text = EXTRA.read_text(encoding="utf-8-sig")
        tmp_extra = self.tmp / "extra.txt"
        lines = []
        for line in extra_text.splitlines():
            s = line.strip()
            if s and not s.startswith("#"):
                s = "".join(ch for ch in s if ord(ch) not in target_cps)
            lines.append(s)
        tmp_extra.write_text("\n".join(lines) + "\n", encoding="utf-8")

        lut_dir = self.tmp / "LUTS"
        lut_dir.mkdir()
        title = "".join(chr(cp) for cp in sorted(target_cps))
        make_s5l_with_title(lut_dir / "1.S5L", title)

        out = self.tmp / "NOVAUI_M.BIN"
        stdout_buf, stderr_buf = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            rc = M.main([
                "--in", str(BASE_C), "--font", str(FONT),
                "--extra-chars-file", str(tmp_extra), "--out", str(out),
                "--single-font", "--lut-dir", str(lut_dir), "--update-extra-file",
            ])
        self.assertEqual(rc, 0, stderr_buf.getvalue())
        self.assertTrue(out.is_file())
        report = stdout_buf.getvalue()
        self.assertIn("selfcheck: PASS", report)
        self.assertIn(f"{title}", report)
        after = tmp_extra.read_text(encoding="utf-8")
        self.assertIn(title, after)
        raw = out.read_bytes()
        self.assertLessEqual(len(raw), M.NOVAUI_MAX_SZ)
        self.assertEqual(struct.unpack_from("<3I", raw, 12), (108, 108, 108))
        pack = M.R.parse_pack(raw)
        self.assertTrue(pack.single_font)
        for cp in target_cps:
            for f in pack.fonts:
                self.assertIn(cp, {g.cp for g in f.glyphs})


if __name__ == "__main__":
    unittest.main(verbosity=2)
