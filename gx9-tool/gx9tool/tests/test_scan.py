# -*- coding: utf-8 -*-
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from gx9tool import assets
from gx9tool.scan import scan_card
from gx9tool.tests.helpers import make_anchor, make_target, write


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-scan-"))
        self.target, self.root, self.state = make_target(self.tmp)
        self.info = self.state["info"]
        self.ldr_new = b"new-unified-ldr"
        self.ldr_old = b"old-ldr-needs-novaluts"
        self.ui = b"ui-bytes"
        self.luts = b"novaluts-bytes"
        self.boot = b"boot-fw-bytes"
        self.official = b"official-fw-bytes"
        self.catalog = assets.AssetCatalog(anchors=(
            make_anchor("GX9LDR.BIN", self.ldr_new, requires_novaluts=False, label="新统一构建"),
            make_anchor("GX9LDR.BIN", self.ldr_old, requires_novaluts=True, label="旧构建"),
            make_anchor("NOVAUI.BIN", self.ui, kind="ui"),
            make_anchor("NOVALUTS.BIN", self.luts, kind="luts"),
            make_anchor("GX9__V15.bin", self.boot, kind="boot"),
            make_anchor("GX9__V15.bin", self.official, kind="official"),
        ))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _scan(self):
        sc = scan_card(self.info, self.catalog)
        json.dumps(sc.to_dict(), ensure_ascii=False)  # 可序列化
        return sc

    def test_empty_card_first_install(self):
        sc = self._scan()
        self.assertEqual(sc.primary_mode, "first_install")
        self.assertIn("first_install_guide", sc.recommended_actions)
        self.assertIn("首次安装", sc.headline)
        self.assertFalse(sc.flags["marker_present"])

    def test_known_unified_runtime_upgrade(self):
        write(self.root / "GX9LDR.BIN", self.ldr_new)
        write(self.root / "NOVAUI.BIN", self.ui)
        write(self.root / "GX9CFG.BIN", b"cfg")
        sc = self._scan()
        self.assertEqual(sc.primary_mode, "upgrade")
        self.assertIn("upgrade", sc.modes)
        self.assertTrue(sc.flags["runtime_known"])
        self.assertTrue(sc.flags["cfg_present"])
        self.assertTrue(any("LUTS" in h for h in sc.hints))  # 统一构建但卡上无 LUTS

    def test_old_runtime_needs_novaluts_hint(self):
        write(self.root / "GX9LDR.BIN", self.ldr_old)
        write(self.root / "NOVAUI.BIN", self.ui)
        sc = self._scan()
        self.assertEqual(sc.primary_mode, "upgrade")
        self.assertTrue(any("NOVALUTS.BIN" in h for h in sc.hints))
        write(self.root / "NOVALUTS.BIN", self.luts)
        sc2 = self._scan()
        self.assertFalse(any("需要卡根 NOVALUTS.BIN" in h for h in sc2.hints))
        self.assertTrue(sc2.flags["has_novaluts"] and sc2.flags["novaluts_known"])

    def test_unknown_runtime(self):
        write(self.root / "GX9LDR.BIN", b"unknown-ldr")
        sc = self._scan()
        self.assertEqual(sc.primary_mode, "unknown_runtime")
        self.assertIn("upgrade_unknown", sc.modes)
        self.assertTrue(sc.flags["runtime_unknown"])
        entry = next(f for f in sc.files if f.role == "runtime")
        self.assertEqual(len(entry.sha256 or ""), 64)

    def test_legacy_cleanup_hint(self):
        write(self.root / "GX9LDR.BIN", self.ldr_new)
        write(self.root / "NOVAUI.BIN", self.ui)
        write(self.root / "NOVAHOLD.CFG", b"x")
        write(self.root / "GX9BOOT.RUN", b"3")
        write(self.root / "NOVADBG.TXT", b"1")
        sc = self._scan()
        self.assertIn("clean_legacy", sc.modes)
        self.assertEqual(sc.flags["legacy_files"], ["GX9BOOT.RUN", "NOVADBG.TXT", "NOVAHOLD.CFG"])
        self.assertIn("clean_legacy", sc.recommended_actions)

    def test_eeprom_trio_complete_and_partial(self):
        for name in ("GX9F.TXT", "GX9A.TXT", "GX9U.TXT"):
            write(self.root / name, b"###### EEPROM DATA INFORMATION ######\r\nH000 0001,0002,\r\n")
        sc = self._scan()
        self.assertEqual(sc.primary_mode, "eeprom_step")
        self.assertTrue(sc.flags["eeprom_complete"])
        self.assertIn("三件套齐全", sc.headline)
        (self.root / "GX9U.TXT").unlink()
        sc2 = self._scan()
        self.assertEqual(sc2.primary_mode, "eeprom_step")
        self.assertFalse(sc2.flags["eeprom_complete"])
        self.assertTrue(any("GX9U.TXT" in h for h in sc2.hints))
        self.assertIn("读取错误", " ".join(sc2.hints))

    def test_firmware_residue_variants(self):
        write(self.root / "GX9__V15.bin", self.boot)
        sc = self._scan()
        self.assertEqual(sc.primary_mode, "firmware_residue")
        self.assertTrue(sc.flags["has_boot_fw"])
        self.assertTrue(any("删除" in h for h in sc.hints))
        write(self.root / "GX9__V15.bin", self.official)
        sc2 = self._scan()
        self.assertTrue(sc2.flags["has_official_fw"])
        self.assertIn("recovery", sc2.modes)
        write(self.root / "GX9__V15.bin", b"unknown-fw")
        sc3 = self._scan()
        self.assertTrue(sc3.flags["fw_unknown"])
        self.assertTrue(any("请勿用于刷机" in h for h in sc3.hints))

    def test_unfinished_transaction_marker(self):
        write(self.root / "GX9LDR.BIN", self.ldr_new)
        write(self.root / "GX9TOOL.TMP", b"GX9TOOL TX\nleftover\n")
        sc = self._scan()
        self.assertEqual(sc.primary_mode, "unfinished_transaction")
        self.assertTrue(sc.flags["marker_present"])
        self.assertIn("restore-last", sc.recommended_actions)
        self.assertTrue(any("不要" in h for h in sc.hints))

    def test_luts_dir_entries(self):
        luts = self.root / "LUTS"
        luts.mkdir()
        title = b"Classic Chrome".ljust(24, b"\x00")
        (luts / "1.S5L").write_bytes(b"S5L1" + b"\x00" * 12 + title + b"\x00" * 23 + b"\x00")
        (luts / "12.CUB").write_bytes(b"cube")
        (luts / "S5L.TXT").write_text("1.S5L\tClassic Chrome\n", encoding="utf-8")
        sc = self._scan()
        self.assertEqual(sc.flags["luts_s5l_count"], 1)
        self.assertEqual(sc.flags["luts_cube_count"], 1)
        self.assertTrue(sc.flags["luts_manifest"])
        entry = next(x for x in sc.luts if x["name"] == "1.S5L")
        self.assertEqual(entry["slot"], 1)
        self.assertEqual(entry["title"], "Classic Chrome")

    def test_non_fat_hint_and_unknown_bin(self):
        write(self.root / "CUSTOM.BIN", b"x")
        sc = self._scan()
        self.assertTrue(any("CUSTOM.BIN" in f.name for f in sc.files))
        # 非 FAT 卷
        import dataclasses
        bad = dataclasses.replace(self.info, fs_type="NTFS")
        sc2 = scan_card(bad, self.catalog)
        self.assertTrue(any("文件系统" in h for h in sc2.hints))


if __name__ == "__main__":
    unittest.main()
