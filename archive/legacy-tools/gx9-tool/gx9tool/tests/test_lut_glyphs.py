# -*- coding: utf-8 -*-
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

from gx9tool import lut, service
from gx9tool.tests.helpers import make_cube_dir, make_target

HAVE_BAKE = (service.REPO_ROOT / "tools" / "bake_s5l_gx9.py").is_file()


def make_novaui(path: Path, covered: str) -> None:
    entries = bytearray()
    for ch in covered:
        entries += struct.pack("<IHbbBBBB", 0, ord(ch), 0, 0, 0, 0, 1, 0)
    font = struct.pack("<HHHH", 24, 18, len(covered), 0) + bytes(entries)
    hdr = bytearray(108)
    struct.pack_into("<III", hdr, 0, 0x4955564E, 4, 108 + len(font))
    for i in range(3):
        struct.pack_into("<I", hdr, 12 + 4 * i, 108)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(hdr) + font)


class LutGlyphCoverageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-glyph-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_ui_font_chars_and_missing_title_chars(self):
        ui = self.tmp / "NOVAUI.BIN"
        make_novaui(ui, "理光A")
        cov = lut.ui_font_chars(ui)
        self.assertIsNotNone(cov)
        self.assertEqual({"理", "光", "A"} - cov, set())
        self.assertNotIn("宝", cov)
        miss = lut.missing_title_chars(["理光负片", "宝丽来 600", "Test1", "理光负片"], ui)
        self.assertEqual(miss, [("理光负片", "负片"), ("宝丽来 600", "宝丽来")])

    def test_bad_or_missing_ui_returns_empty(self):
        self.assertIsNone(lut.ui_font_chars(self.tmp / "nope.bin"))
        bad = self.tmp / "bad.bin"
        bad.write_bytes(b"xxxx")
        self.assertIsNone(lut.ui_font_chars(bad))
        self.assertEqual(lut.missing_title_chars(["宝丽"], bad), [])
        self.assertEqual(lut.missing_title_chars(["宝丽"], self.tmp / "nope.bin"), [])

    def test_lut_glyph_warnings_helper(self):
        ui = self.tmp / "NOVAUI.BIN"
        make_novaui(ui, "理光")
        warns = service._lut_glyph_warnings(["宝丽来 600", "理光负片"], ui)
        self.assertEqual(len(warns), 1)
        self.assertIn("宝丽来", warns[0])
        self.assertIn("负片", warns[0])
        self.assertEqual(service._lut_glyph_warnings(["理光"], ui), [])
        self.assertEqual(service._lut_glyph_warnings(["宝丽"], None), [])

    @unittest.skipUnless(HAVE_BAKE, "tools/bake_s5l_gx9.py 不在")
    def test_build_lut_plan_warns_missing_glyphs(self):
        target, root, _state = make_target(self.tmp)
        make_novaui(root / "NOVAUI.BIN", "理光")
        cubes = make_cube_dir(self.tmp / "cubes", count=1, title_prefix="宝丽来")
        plan = service.build_lut_plan(target, cubes_dir=cubes)
        try:
            self.assertTrue(any("宝丽来" in w and "缺" in w for w in plan.warnings), plan.warnings)
        finally:
            service.cleanup_plan(plan)


if __name__ == "__main__":
    unittest.main()
