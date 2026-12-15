# -*- coding: utf-8 -*-
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gx9tool import assets, card, lut, selftest, service
from gx9tool.errors import SafetyError
from gx9tool.tests.helpers import make_anchor, make_cube_dir, make_target, write

TOOL = service.REPO_ROOT / "gx9-tool" / "gx9_tool.py"
HAVE_BAKE = (service.REPO_ROOT / "tools" / "bake_s5l_gx9.py").is_file()


def _run_cli(*args, timeout=180):
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


class OfflineSelfTest(unittest.TestCase):
    def test_selftest_all_pass(self):
        rep = selftest.run_selftest()
        failed = [s for s in rep["steps"] if not s["ok"]]
        self.assertTrue(rep["ok"], f"failed: {failed}")
        self.assertGreaterEqual(len(rep["steps"]), 15)
        self.assertIn("离线自检", selftest.selftest_text(rep))


@unittest.skipUnless(HAVE_BAKE, "tools/bake_s5l_gx9.py 不在")
class UpgradeWithPrebakedLutsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-e2e-"))
        self.target, self.root, self.state = make_target(self.tmp)
        self.backup_root = self.tmp / "backups"
        self.ldr_bytes = b"unified-ldr-e2e"
        self.ui_bytes = b"ui-e2e"
        self.old_ldr_bytes = b"old-ldr-e2e"
        self.luts_extra = b"extra-luts"
        self.ldr = write(self.tmp / "assets" / "GX9LDR.BIN", self.ldr_bytes)
        self.ui = write(self.tmp / "assets" / "NOVAUI.BIN", self.ui_bytes)
        self.extra_luts = write(self.tmp / "assets" / "NOVALUTS.BIN", self.luts_extra)
        self.catalog = assets.AssetCatalog(anchors=(
            make_anchor("GX9LDR.BIN", self.ldr_bytes, requires_novaluts=False),
            make_anchor("GX9LDR.BIN", self.old_ldr_bytes, requires_novaluts=True),
            make_anchor("NOVAUI.BIN", self.ui_bytes, kind="ui"),
            make_anchor("NOVALUTS.BIN", self.luts_extra, kind="luts"),
        ))
        self.luts_dir = self.tmp / "preluts"
        lut.bake_batch(make_cube_dir(self.tmp / "pre_cubes", count=2, title_prefix="Pre"), self.luts_dir, size=17)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _ap(self, **kw):
        base = dict(ldr=self.ldr, ui=self.ui, luts=None, luts_dir=self.luts_dir)
        base.update(kw)
        return service.AssetPaths(**base)

    def test_unified_upgrade_with_prebaked_luts_and_restore(self):
        write(self.root / "GX9CFG.BIN", b"cfg-keep")
        write(self.root / "NOVAHOLD.CFG", b"legacy")
        plan = service.build_upgrade_plan(self.target, self._ap(), clean_legacy=True,
                                          include_prebaked_luts=True, catalog=self.catalog)
        try:
            rels = {a.rel for a in plan.actions}
            self.assertEqual(rels, {"GX9LDR.BIN", "NOVAUI.BIN", "LUTS/1.S5L", "LUTS/2.S5L",
                                    "LUTS/S5L.TXT", "NOVAHOLD.CFG"})
            res = card.commit(plan, backup_root=self.backup_root, confirmed=True)
            self.assertTrue(res.ok, res.message)
        finally:
            service.cleanup_plan(plan)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), self.ldr_bytes)
        self.assertFalse((self.root / "NOVALUTS.BIN").exists())  # 统一构建省略 NOVALUTS
        self.assertFalse((self.root / "NOVAHOLD.CFG").exists())
        self.assertEqual(lut.validate_s5l(self.root / "LUTS" / "1.S5L").title, "Pre1")
        self.assertEqual(lut.validate_s5l(self.root / "LUTS" / "2.S5L").title, "Pre2")
        manifest = (self.root / "LUTS" / "S5L.TXT").read_text(encoding="utf-8")
        self.assertIn("1.S5L\tPre1", manifest)
        self.assertIn("2.S5L\tPre2", manifest)
        # 恢复：全部还原
        rs = service.restore_last(self.target, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(rs.ok, rs.message)
        self.assertFalse((self.root / "GX9LDR.BIN").exists())
        self.assertFalse((self.root / "NOVAUI.BIN").exists())
        luts_p = self.root / "LUTS"
        self.assertTrue((not luts_p.exists()) or not any(luts_p.iterdir()))
        self.assertEqual((self.root / "GX9CFG.BIN").read_bytes(), b"cfg-keep")

    def test_old_build_requires_novaluts(self):
        write(self.root / "GX9LDR.BIN", b"some-older-ldr")
        write(self.tmp / "assets" / "old_ldr.bin", self.old_ldr_bytes)
        ap_no = self._ap(ldr=self.tmp / "assets" / "old_ldr.bin")
        with self.assertRaises(SafetyError) as cm:
            service.build_upgrade_plan(self.target, ap_no, include_prebaked_luts=False, catalog=self.catalog)
        self.assertIn("NOVALUTS.BIN", str(cm.exception))
        plan = service.build_upgrade_plan(self.target, self._ap(ldr=self.tmp / "assets" / "old_ldr.bin",
                                                               luts=self.extra_luts),
                                          include_prebaked_luts=False, catalog=self.catalog)
        try:
            rels = {a.rel for a in plan.actions}
            self.assertEqual(rels, {"GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN"})
        finally:
            service.cleanup_plan(plan)

    def test_prebaked_lut_conflict_and_overwrite(self):
        old_dir = self.tmp / "oldpre"
        lut.bake_batch(make_cube_dir(self.tmp / "old_cubes", count=1, title_prefix="Old"), old_dir, size=17)
        write(self.root / "LUTS" / "1.S5L", (old_dir / "1.S5L").read_bytes())
        with self.assertRaises(SafetyError) as cm:
            service.build_upgrade_plan(self.target, self._ap(), include_prebaked_luts=True, catalog=self.catalog)
        self.assertIn("LUTS/1.S5L", str(cm.exception))
        plan = service.build_upgrade_plan(self.target, self._ap(), include_prebaked_luts=True,
                                          overwrite_luts=True, catalog=self.catalog)
        try:
            res = card.commit(plan, backup_root=self.backup_root, confirmed=True)
            self.assertTrue(res.ok, res.message)
        finally:
            service.cleanup_plan(plan)
        self.assertEqual(lut.validate_s5l(self.root / "LUTS" / "1.S5L").title, "Pre1")
        self.assertEqual((res.backup_dir / "before" / "LUTS" / "1.S5L").read_bytes(),
                         (old_dir / "1.S5L").read_bytes())

    def test_unified_warns_when_no_luts_available(self):
        plan = service.build_upgrade_plan(self.target, self._ap(luts_dir=None), include_prebaked_luts=False,
                                          catalog=self.catalog)
        try:
            self.assertEqual({a.rel for a in plan.actions}, {"GX9LDR.BIN", "NOVAUI.BIN"})
            self.assertTrue(any("LUTS" in w for w in plan.warnings))
        finally:
            service.cleanup_plan(plan)

    def test_unknown_runtime_requires_explicit_allow(self):
        unknown = write(self.tmp / "assets" / "unknown_ldr.bin", b"some-custom-ldr")
        ap = self._ap(ldr=unknown, luts_dir=None)
        with self.assertRaises(SafetyError) as cm:
            service.build_upgrade_plan(self.target, ap, include_prebaked_luts=False, catalog=self.catalog)
        self.assertIn("不在已知哈希锚点表内", str(cm.exception))
        plan = service.build_upgrade_plan(self.target, ap, include_prebaked_luts=False,
                                          allow_unknown_runtime=True, catalog=self.catalog)
        try:
            self.assertTrue(any("未知 GX9LDR.BIN" in w for w in plan.warnings))
            self.assertIn("GX9LDR.BIN", {a.rel for a in plan.actions})
        finally:
            service.cleanup_plan(plan)

    def test_ui_hash_mismatch_rejected(self):
        bad_ui = write(self.tmp / "assets" / "bad_ui.bin", b"tampered-ui")
        with self.assertRaises(SafetyError):
            service.build_upgrade_plan(self.target, self._ap(ui=bad_ui), include_prebaked_luts=False,
                                       catalog=self.catalog)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-cli-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_version_and_help(self):
        r = _run_cli("version", "--quiet")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("gx9工具", r.stdout)
        r2 = _run_cli("--help")
        self.assertEqual(r2.returncode, 0)
        self.assertIn("selftest", r2.stdout)
        self.assertIn("first-install", r2.stdout)

    def test_selftest_json(self):
        r = _run_cli("selftest", "--json", "--quiet")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data["ok"])

    def test_verify_assets_json(self):
        adir = self.tmp / "assets"
        write(adir / "GX9LDR.BIN", b"unknown-ldr")
        write(adir / "NOVAUI.BIN", b"unknown-ui")
        r = _run_cli("verify-assets", "--assets-dir", str(adir), "--json", "--quiet")
        self.assertIn(r.returncode, (0, 1))
        data = json.loads(r.stdout)
        self.assertFalse(data["overall_runtime_ok"])
        self.assertEqual(data["items"]["GX9LDR.BIN"]["status"], "unknown")
        self.assertEqual(data["items"]["NOVAUI.BIN"]["status"], "unknown")
        self.assertEqual(data["items"]["NOVALUTS.BIN"]["status"], "missing")
        self.assertEqual(data["items"]["GX9__V15.bin"]["status"], "missing")

    @unittest.skipUnless(HAVE_BAKE, "tools/bake_s5l_gx9.py 不在")
    def test_bake_lut_json(self):
        cubes = make_cube_dir(self.tmp / "cubes", count=2)
        out = self.tmp / "out"
        r = _run_cli("bake-lut", "--input", str(cubes), "--out", str(out), "--quiet", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual([o["name"] for o in data["outputs"]], ["1.S5L", "2.S5L"])
        self.assertTrue((out / "1.S5L").is_file())

    def test_scan_no_drive_json(self):
        r = _run_cli("scan", "--json", "--quiet")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertIn("drives", data)
        self.assertIsInstance(data["drives"], list)

    def test_upgrade_without_confirm_refused_before_card_access(self):
        # 真实盘符 D: 不存在时应在打开卷阶段报错（不会写卡）；仅验证不崩溃、无副作用
        r = _run_cli("upgrade", "--drive", "D:", "--quiet")
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(("找不到盘符" in r.stderr) or ("只接受" in r.stderr) or ("安全护栏" in r.stderr))

    def test_restore_missing_backup_dir(self):
        r = _run_cli("restore-last", "--drive", "D:", "--backup-root", str(self.tmp / "nobackups"),
                     "--quiet", "--json")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
