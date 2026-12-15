# -*- coding: utf-8 -*-
import shutil
import tempfile
import unittest
from pathlib import Path

from gx9tool import assets, card, guide, policy, service
from gx9tool.errors import ConfirmationError, SafetyError
from gx9tool.logutil import ToolLogger
from gx9tool.tests.helpers import (make_anchor, make_eeprom_dump, make_structural_txt, make_target, write)

REAL_SCRIPT = policy.find_policy_script(service.REPO_ROOT)


def _make_trio(directory: Path, policy_word: int = 0x0000, full: bool = False) -> dict:
    """创建三件套测试文件：GX9F 用完整 dump（可被 policy 脚本定位），A/U 用小结构文件。"""
    directory.mkdir(parents=True, exist_ok=True)
    if full:
        f = make_eeprom_dump(directory / "GX9F.TXT", policy_word=policy_word)
    else:
        f = make_structural_txt(directory / "GX9F.TXT", "f00d")
    a = make_structural_txt(directory / "GX9A.TXT", "0a0a")
    u = make_structural_txt(directory / "GX9U.TXT", "0b0b")
    return {"GX9F.TXT": f, "GX9A.TXT": a, "GX9U.TXT": u}


class EepromBackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-eeprom-"))
        self.card_root = self.tmp / "card"
        self.card_root.mkdir()
        self.backup_root = self.tmp / "backups"
        self.lines: list[str] = []
        self.logger = ToolLogger(log_dir=self.tmp / "logs", sink=lambda lvl, line: self.lines.append(line))

    def tearDown(self):
        self.logger.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_backup_master_ok_and_redacted_log(self):
        _make_trio(self.card_root)
        res = guide.backup_eeprom_master(self.card_root, self.backup_root, logger=self.logger)
        self.assertTrue(res["ok"])
        dest = Path(res["dir"])
        self.assertTrue(dest.is_dir())
        self.assertEqual(len(res["files"]), 3)
        for name in ("GX9F.TXT", "GX9A.TXT", "GX9U.TXT"):
            src = self.card_root / name
            dst = dest / name
            self.assertEqual(dst.read_bytes(), src.read_bytes())
            meta = next(f for f in res["files"] if f["name"] == name)
            self.assertEqual(meta["sha256"], assets.sha256_file(src))
            self.assertEqual(meta["size"], src.stat().st_size)
        man = (dest / "manifest.json").read_text(encoding="utf-8")
        self.assertIn("eeprom-master", man)
        joined = "\n".join(self.lines)
        self.assertNotIn("H000 ", joined)
        self.assertNotIn("f00d,f00d", joined)
        log_file = self.logger.path.read_text(encoding="utf-8")
        self.assertNotIn("H000 ", log_file)
        self.assertNotIn("0a0a,0a0a", log_file)

    def test_backup_missing_or_invalid_trio(self):
        _make_trio(self.card_root)
        (self.card_root / "GX9U.TXT").unlink()
        with self.assertRaises(SafetyError) as cm:
            guide.backup_eeprom_master(self.card_root, self.backup_root)
        self.assertIn("GX9U.TXT", str(cm.exception))
        write(self.card_root / "GX9U.TXT", b"this is not an eeprom dump")
        with self.assertRaises(SafetyError) as cm2:
            guide.backup_eeprom_master(self.card_root, self.backup_root)
        self.assertIn("EEPROM", str(cm2.exception))

    def test_backup_rejects_inside_card_root(self):
        _make_trio(self.card_root)
        with self.assertRaises(SafetyError):
            guide.backup_eeprom_master(self.card_root, self.card_root / "bk")

    def test_backup_missing_card_dir(self):
        with self.assertRaises(SafetyError):
            guide.backup_eeprom_master(self.tmp / "no-card", self.backup_root)


class GuideSessionTest(unittest.TestCase):
    def test_state_roundtrip(self):
        tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-session-"))
        try:
            path = tmp / "guide_state.json"
            s = guide.GuideSession(path)
            self.assertEqual(len(guide.FIRST_INSTALL_STEPS), 6)
            for st in guide.FIRST_INSTALL_STEPS:
                for key in ("id", "title", "tool", "user", "done", "risk"):
                    self.assertIn(key, st)
            s.mark_done(1, "note1")
            self.assertEqual(s.state["current_step"], 2)
            self.assertTrue(s.is_done(1))
            self.assertIn("at", s.state["checkpoints"]["1"])
            s2 = guide.GuideSession(path)
            self.assertTrue(s2.is_done(1))
            self.assertEqual(s2.state["current_step"], 2)
            s2.set_value("master_dir", str(tmp / "master"))
            self.assertEqual(guide.GuideSession(path).state["master_dir"], str(tmp / "master"))
            s2.unmark(1)
            self.assertFalse(s2.is_done(1))
            self.assertEqual(s2.state["current_step"], 1)
            s2.mark_done(1); s2.mark_done(2); s2.mark_done(3); s2.mark_done(4); s2.mark_done(5); s2.mark_done(6)
            self.assertEqual(s2.state["current_step"], 7)
            s2.reset()
            self.assertEqual(s2.state["completed"], [])
            with self.assertRaises(Exception):
                s2.mark_done(99)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_rollback_guide_text(self):
        text = guide.rollback_guide_text()
        for kw in ("临时停用", "还原卡内容", "彻底恢复原厂", "recovery.md", "绝对不能"):
            self.assertIn(kw, text)


class GuideStepsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-guide-"))
        self.target, self.root, self.state = make_target(self.tmp)
        self.backup_root = self.tmp / "backups"
        self.master = self.tmp / "master"
        self.lines: list[str] = []
        self.logger = ToolLogger(log_dir=self.tmp / "logs", sink=lambda lvl, line: self.lines.append(line))

    def tearDown(self):
        self.logger.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 各测试共用的小工具 ----

    def _write_boot_anchor_catalog(self, fw_bytes: bytes):
        return assets.AssetCatalog(anchors=(
            make_anchor("GX9__V15.bin", fw_bytes, kind="boot"),
        ))

    def test_write_boot_firmware_rules(self):
        fw_bytes = b"boot-firmware-bytes"
        fw = write(self.tmp / "fw" / "GX9__V15.bin", fw_bytes)
        cat = self._write_boot_anchor_catalog(fw_bytes)
        with self.assertRaises(ConfirmationError):
            guide.write_boot_firmware(self.target, fw, confirmed=False, backup_root=self.backup_root, catalog=cat)
        res = guide.write_boot_firmware(self.target, fw, confirmed=True, backup_root=self.backup_root,
                                        catalog=cat, logger=self.logger)
        self.assertTrue(res["ok"], res["message"])
        self.assertEqual((self.root / "GX9__V15.bin").read_bytes(), fw_bytes)
        self.assertTrue(any("刷机文件" in w for w in res["plan"].warnings))
        # 未匹配锚点的固件被拒绝
        wrong = write(self.tmp / "fw2" / "GX9__V15.bin", b"not-boot")
        with self.assertRaises(SafetyError):
            guide.write_boot_firmware(self.target, wrong, confirmed=True, backup_root=self.backup_root,
                                      catalog=cat, logger=self.logger)
        # 同内容再次写入 → noop
        res_noop = guide.write_boot_firmware(self.target, fw, confirmed=True, backup_root=self.backup_root,
                                             catalog=cat, logger=self.logger)
        self.assertTrue(res_noop["ok"])
        self.assertEqual(res_noop["stage"], "noop")
        # 删除：只允许已知引导固件哈希
        dres = guide.delete_boot_firmware(self.target, confirmed=True, backup_root=self.backup_root,
                                          catalog=cat, logger=self.logger)
        self.assertTrue(dres["ok"], dres["message"])
        self.assertFalse((self.root / "GX9__V15.bin").exists())
        write(self.root / "GX9__V15.bin", b"unknown-fw")
        with self.assertRaises(SafetyError):
            guide.delete_boot_firmware(self.target, confirmed=True, backup_root=self.backup_root,
                                       catalog=cat, logger=self.logger)
        self.assertTrue((self.root / "GX9__V15.bin").exists())

    def test_write_boot_firmware_rejects_unexpected_binaries(self):
        fw_bytes = b"boot-firmware-bytes"
        fw = write(self.tmp / "fw3" / "GX9__V15.bin", fw_bytes)
        cat = self._write_boot_anchor_catalog(fw_bytes)
        write(self.root / "OTHER.UPD", b"x")
        with self.assertRaises(SafetyError) as cm:
            guide.write_boot_firmware(self.target, fw, confirmed=True, backup_root=self.backup_root, catalog=cat)
        self.assertIn("OTHER.UPD", str(cm.exception))
        self.assertFalse((self.root / "GX9__V15.bin").exists())

    def test_prepare_official_firmware(self):
        off_bytes = b"official-v15"
        off = write(self.tmp / "off" / "GX9__V15.bin", off_bytes)
        cat = assets.AssetCatalog(anchors=(make_anchor("GX9__V15.bin", off_bytes, kind="official"),))
        with self.assertRaises(ConfirmationError):
            guide.prepare_official_firmware(self.target, off, confirmed=False, backup_root=self.backup_root, catalog=cat)
        res = guide.prepare_official_firmware(self.target, off, confirmed=True, backup_root=self.backup_root,
                                              catalog=cat, logger=self.logger)
        self.assertTrue(res["ok"], res["message"])
        self.assertEqual((self.root / "GX9__V15.bin").read_bytes(), off_bytes)
        boot_bytes = b"boot-not-official"
        boot = write(self.tmp / "off2" / "GX9__V15.bin", boot_bytes)
        with self.assertRaises(SafetyError):
            guide.prepare_official_firmware(self.target, boot, confirmed=True, backup_root=self.backup_root,
                                            catalog=cat, logger=self.logger)

    def test_prepare_recovery_trio_without_policy_script(self):
        _make_trio(self.master)
        res = guide.prepare_recovery_trio(self.target, self.master, confirmed=True,
                                          backup_root=self.backup_root, logger=self.logger)
        self.assertTrue(res["ok"], res["message"])
        for name in ("GX9F.TXT", "GX9A.TXT", "GX9U.TXT"):
            self.assertEqual((self.root / name).read_bytes(), (self.master / name).read_bytes())
        with self.assertRaises(ConfirmationError):
            guide.prepare_recovery_trio(self.target, self.master, confirmed=False, backup_root=self.backup_root)

    @unittest.skipUnless(REAL_SCRIPT is not None, "找不到外部 policy 解锁脚本（用户自备，不在本仓库）")
    def test_prepare_unlocked_trio_and_delete(self):
        _make_trio(self.master, policy_word=0x0000, full=True)
        # 卡上已有旧的原版三件套（应被备份）
        write(self.root / "GX9F.TXT", b"old-f")
        write(self.root / "GX9A.TXT", b"old-a")
        write(self.root / "GX9U.TXT", b"old-u")
        with self.assertRaises(ConfirmationError):
            guide.prepare_unlocked_trio(self.target, self.master, REAL_SCRIPT, confirmed=False,
                                        backup_root=self.backup_root)
        res = guide.prepare_unlocked_trio(self.target, self.master, REAL_SCRIPT, confirmed=True,
                                          backup_root=self.backup_root, logger=self.logger)
        self.assertTrue(res["ok"], res["message"])
        card_gx9f = self.root / "GX9F.TXT"
        self.assertNotEqual(card_gx9f.read_bytes(), (self.master / "GX9F.TXT").read_bytes())
        loc = policy.locate_policy(REAL_SCRIPT, card_gx9f)
        self.assertTrue(loc.ok, loc.message)
        self.assertEqual(loc.policy_value, 1)
        self.assertEqual((self.root / "GX9A.TXT").read_bytes(), (self.master / "GX9A.TXT").read_bytes())
        self.assertEqual((self.root / "GX9U.TXT").read_bytes(), (self.master / "GX9U.TXT").read_bytes())
        backup_dir = Path(res["result"]["backup_dir"])
        self.assertEqual((backup_dir / "before" / "GX9F.TXT").read_bytes(), b"old-f")
        # 日志不包含 EEPROM 数据行
        joined = "\n".join(self.lines)
        self.assertNotIn("H000 ", joined)
        self.assertNotIn("f00d,f00d", joined)
        # 步骤 4：删卡根三件套（先备份）
        unlocked_bytes = card_gx9f.read_bytes()
        dres = guide.delete_trio_from_card(self.target, confirmed=True, backup_root=self.backup_root,
                                           logger=self.logger)
        self.assertTrue(dres["ok"], dres["message"])
        for name in ("GX9F.TXT", "GX9A.TXT", "GX9U.TXT"):
            self.assertFalse((self.root / name).exists())
        dbackup = Path(dres["result"]["backup_dir"])
        self.assertEqual((dbackup / "before" / "GX9F.TXT").read_bytes(), unlocked_bytes)
        self.assertTrue((dbackup / "before" / "GX9A.TXT").is_file())
        self.assertTrue((dbackup / "before" / "GX9U.TXT").is_file())

    @unittest.skipUnless(REAL_SCRIPT is not None, "找不到外部 policy 解锁脚本（用户自备，不在本仓库）")
    def test_prepare_recovery_trio_policy_checks(self):
        _make_trio(self.master, policy_word=0x0000, full=True)
        res = guide.prepare_recovery_trio(self.target, self.master, confirmed=True,
                                          backup_root=self.backup_root, policy_script=REAL_SCRIPT,
                                          logger=self.logger)
        self.assertTrue(res["ok"], res["message"])
        self.assertEqual((self.root / "GX9F.TXT").read_bytes(), (self.master / "GX9F.TXT").read_bytes())
        # 解锁版母版（policy=1）必须被拒绝用于恢复原厂
        bad_master = self.tmp / "bad-master"
        _make_trio(bad_master, policy_word=0x0001, full=True)
        with self.assertRaises(SafetyError) as cm:
            guide.prepare_recovery_trio(self.target, bad_master, confirmed=True,
                                        backup_root=self.backup_root, policy_script=REAL_SCRIPT)
        self.assertIn("解锁版", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
