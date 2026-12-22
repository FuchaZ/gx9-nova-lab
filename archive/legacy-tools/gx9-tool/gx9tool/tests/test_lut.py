# -*- coding: utf-8 -*-
import shutil
import tempfile
import unittest
from pathlib import Path

from gx9tool import assets, card, lut, service
from gx9tool.errors import ExternalToolError, Gx9ToolError, SafetyError
from gx9tool.tests.helpers import make_anchor, make_cube_dir, make_target, write

HAVE_BAKE = (service.REPO_ROOT / "tools" / "bake_s5l_gx9.py").is_file()


@unittest.skipUnless(HAVE_BAKE, "tools/bake_s5l_gx9.py 不在")
class LutBakeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-lut-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bake_batch_and_validate(self):
        cubes = make_cube_dir(self.tmp / "cubes", count=2)
        out = self.tmp / "out"
        res = lut.bake_batch(cubes, out, size=17)
        self.assertTrue(res.ok)
        self.assertEqual([o.name for o in res.outputs], ["1.S5L", "2.S5L"])
        self.assertEqual([o.title for o in res.outputs], ["Test1", "Test2"])
        for o in res.outputs:
            self.assertEqual(o.size, lut.S5L17_SIZE)
            self.assertEqual(o.grid, 17)
            info = lut.validate_s5l(o.path)
            self.assertEqual(info.sha256, o.sha256)
            self.assertEqual(info.size, 22660)
        self.assertTrue((out / "S5L.TXT").is_file())

    def test_bake_33_grid(self):
        cubes = make_cube_dir(self.tmp / "cubes33", count=1)
        res = lut.bake_batch(cubes, self.tmp / "out33", size=33)
        self.assertEqual(res.outputs[0].size, lut.S5L33_SIZE)
        self.assertEqual(res.outputs[0].grid, 33)
        self.assertEqual(lut.validate_s5l(res.outputs[0].path).grid, 33)

    def test_bake_start_and_bounds(self):
        cubes = make_cube_dir(self.tmp / "cubes2", count=2)
        script = lut.find_bake_script(service.REPO_ROOT)
        script_supports_start = lut._supports_start(script)
        if script_supports_start:
            res = lut.bake_batch(cubes, self.tmp / "out57", size=17, start=57)
            self.assertEqual([o.slot for o in res.outputs], [57, 58])
            self.assertEqual([o.name for o in res.outputs], ["57.S5L", "58.S5L"])
        with self.assertRaises(SafetyError):
            lut.bake_batch(cubes, self.tmp / "outx", size=17, start=64)
        with self.assertRaises(SafetyError):
            lut.bake_batch(cubes, self.tmp / "outx", size=17, start=0)

    def test_bake_rejects_empty_and_vlt(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        with self.assertRaises(Gx9ToolError):
            lut.bake_batch(empty, self.tmp / "o1")
        vdir = self.tmp / "vlt"
        vdir.mkdir()
        (vdir / "a.vlt").write_bytes(b"vlt")
        with self.assertRaises(ExternalToolError):
            lut.bake_batch(vdir, self.tmp / "o2")

    def test_validate_rejects_corrupt(self):
        cubes = make_cube_dir(self.tmp / "cubes3", count=1)
        res = lut.bake_batch(cubes, self.tmp / "o3", size=17)
        good = (res.outputs[0].path).read_bytes()
        bad = bytearray(good)
        bad[-1] ^= 0xFF
        p = write(self.tmp / "badcrc.S5L", bytes(bad))
        with self.assertRaises(SafetyError):
            lut.validate_s5l(p)
        p2 = write(self.tmp / "badmagic.S5L", b"XXXX" + good[4:])
        with self.assertRaises(SafetyError):
            lut.validate_s5l(p2)
        p3 = write(self.tmp / "short.S5L", good[:100])
        with self.assertRaises(SafetyError):
            lut.validate_s5l(p3)


class LutHelpersTest(unittest.TestCase):
    def test_plan_slots(self):
        self.assertEqual(lut.plan_slots([], 1), 1)
        self.assertEqual(lut.plan_slots([], 3), 1)
        self.assertEqual(lut.plan_slots([1, 2, 3], 2), 4)
        self.assertEqual(lut.plan_slots([1, 2, 59], 2), 3)
        self.assertEqual(lut.plan_slots([1, 2], 2, start=10), 10)
        self.assertEqual(lut.plan_slots([1, 2], 2, start=1, overwrite=True), 1)
        with self.assertRaises(SafetyError):
            lut.plan_slots([1, 2], 2, start=1)
        with self.assertRaises(SafetyError):
            lut.plan_slots([], 2, start=64)
        with self.assertRaises(SafetyError):
            lut.plan_slots(range(1, 65), 1)
        self.assertEqual(lut.plan_slots(range(1, 64), 1), 64)

    def test_render_manifest(self):
        text = lut.render_manifest({2: ("2.S5L", "Second"), 1: ("1.S5L", "First")})
        lines = text.strip().splitlines()
        self.assertTrue(lines[0].startswith("#"))
        self.assertEqual(lines[1], "1.S5L\tFirst")
        self.assertEqual(lines[2], "2.S5L\tSecond")
        self.assertTrue(text.endswith("\n"))

    @unittest.skipUnless((service.REPO_ROOT / "out" / "card-s5l-unified-20261215" / "LUTS").is_dir(),
                         "本地统一 LUTS 资产不在")
    def test_collect_prebaked_local_assets(self):
        d = service.REPO_ROOT / "out" / "card-s5l-unified-20261215" / "LUTS"
        outputs, manifest = lut.collect_luts_dir(d)
        self.assertEqual(len(outputs), 56)
        self.assertEqual(sorted(o.slot for o in outputs), list(range(1, 57)))
        self.assertTrue(all(o.size == 22660 and o.grid == 17 for o in outputs))
        self.assertEqual(outputs[0].title, "Classic Chrome")
        self.assertIsNotNone(manifest)


@unittest.skipUnless(HAVE_BAKE, "tools/bake_s5l_gx9.py 不在")
class LutPlanWriteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-lutplan-"))
        self.target, self.root, self.state = make_target(self.tmp)
        self.backup_root = self.tmp / "backups"
        self.old_cubes = make_cube_dir(self.tmp / "oldcubes", count=1, title_prefix="Old")
        self.new_cubes = make_cube_dir(self.tmp / "newcubes", count=1, title_prefix="New")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_write_luts_auto_slot_and_manifest_merge(self):
        # 1) 先烘一个旧 LUT 直接放到卡上 LUTS/1.S5L（模拟已有自带 LUT）
        old_out = self.tmp / "oldout"
        old_res = lut.bake_batch(self.old_cubes, old_out, size=17)
        write(self.root / "LUTS" / "1.S5L", old_res.outputs[0].path.read_bytes())
        write(self.root / "GX9LDR.BIN", b"ldr")
        # 2) 用新 cube 建计划：应自动选槽位 2
        plan = service.build_lut_plan(self.target, cubes_dir=self.new_cubes, size=17)
        try:
            rels = {a.rel for a in plan.actions}
            self.assertIn("LUTS/2.S5L", rels)
            self.assertIn("LUTS/S5L.TXT", rels)
            self.assertNotIn("LUTS/1.S5L", rels)
            res = card.commit(plan, backup_root=self.backup_root, confirmed=True)
            self.assertTrue(res.ok, res.message)
        finally:
            service.cleanup_plan(plan)
        info = lut.validate_s5l(self.root / "LUTS" / "2.S5L")
        self.assertEqual(info.title, "New1")
        manifest = (self.root / "LUTS" / "S5L.TXT").read_text(encoding="utf-8")
        self.assertIn("1.S5L\tOld", manifest)
        self.assertIn("2.S5L\tNew", manifest)
        # 已写入的文件不具备可写白名单但 restore 可还原
        res2 = card.restore_from_backup(res.backup_dir, self.target, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(res2.ok, res2.message)
        self.assertFalse((self.root / "LUTS" / "2.S5L").exists())
        self.assertEqual((self.root / "LUTS" / "1.S5L").read_bytes(), old_res.outputs[0].path.read_bytes())

    def test_slot_conflict_and_overwrite(self):
        old_out = self.tmp / "oldout2"
        old_res = lut.bake_batch(self.old_cubes, old_out, size=17)
        write(self.root / "LUTS" / "1.S5L", old_res.outputs[0].path.read_bytes())
        with self.assertRaises(SafetyError):
            service.build_lut_plan(self.target, cubes_dir=self.new_cubes, size=17, start=1)
        plan = service.build_lut_plan(self.target, cubes_dir=self.new_cubes, size=17, start=1, overwrite=True)
        try:
            rels = {a.rel for a in plan.actions}
            self.assertIn("LUTS/1.S5L", rels)
            res = card.commit(plan, backup_root=self.backup_root, confirmed=True)
            self.assertTrue(res.ok, res.message)
        finally:
            service.cleanup_plan(plan)
        self.assertEqual(lut.validate_s5l(self.root / "LUTS" / "1.S5L").title, "New1")
        self.assertEqual((res.backup_dir / "before" / "LUTS" / "1.S5L").read_bytes(),
                         old_res.outputs[0].path.read_bytes())

    def test_prebaked_luts_dir_plan(self):
        pre_dir = self.tmp / "pre"
        lut.bake_batch(make_cube_dir(self.tmp / "pre_cubes", count=2, title_prefix="Pre"), pre_dir, size=17)
        plan = service.build_lut_plan(self.target, luts_dir=pre_dir, size=17)
        try:
            rels = {a.rel for a in plan.actions}
            self.assertEqual(rels, {"LUTS/1.S5L", "LUTS/2.S5L", "LUTS/S5L.TXT"})
            res = card.commit(plan, backup_root=self.backup_root, confirmed=True)
            self.assertTrue(res.ok, res.message)
        finally:
            service.cleanup_plan(plan)
        self.assertTrue((self.root / "LUTS" / "1.S5L").is_file())
        self.assertTrue((self.root / "LUTS" / "2.S5L").is_file())
        self.assertIn("2.S5L\tPre2", (self.root / "LUTS" / "S5L.TXT").read_text(encoding="utf-8"))

    def test_requires_exactly_one_source(self):
        with self.assertRaises(Gx9ToolError):
            service.build_lut_plan(self.target)
        with self.assertRaises(Gx9ToolError):
            service.build_lut_plan(self.target, cubes_dir=self.new_cubes, luts_dir=self.tmp)


if __name__ == "__main__":
    unittest.main()
