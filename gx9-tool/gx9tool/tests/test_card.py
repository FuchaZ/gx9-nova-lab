# -*- coding: utf-8 -*-
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from gx9tool import card, winvol
from gx9tool.errors import ConfirmationError, SafetyError
from gx9tool.tests.helpers import make_target, write


class PathRulesTest(unittest.TestCase):
    def test_normalize_rel_rejects(self):
        bad = ["", "   ", "/abs", "\\abs", "C:\\x", "a/../../b", "../x", "a/./b", "a//b",
               "bad<name", "bad:name", "bad?name", "trail ", "trail.", "CON", "nul.txt", "aux"]
        for raw in bad:
            with self.assertRaises(SafetyError, msg=raw):
                card.normalize_rel(raw)
        self.assertEqual(card.normalize_rel("GX9LDR.BIN"), "GX9LDR.BIN")
        self.assertEqual(card.normalize_rel("LUTS\\1.S5L"), "LUTS/1.S5L")

    def test_whitelist(self):
        for rel in ("GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN", "GX9__V15.bin", "GX9F.TXT", "GX9A.TXT", "GX9U.TXT",
                    "LUTS/1.S5L", "LUTS/56.S5L", "LUTS/64.S5L", "LUTS/S5L.TXT"):
            self.assertTrue(card.is_writable_rel(rel), rel)
        for rel in ("foo.txt", "LUTS/0.S5L", "LUTS/65.S5L", "LUTS/1.S5L.bak", "LUTS/01.S5L", "LUTS/x.S5L",
                    "CUSTOM1.S5L", "LUTS/../GX9LDR.BIN", "GX9CFG.BIN", "NOVAHOLD.CFG", "photo.JPG"):
            self.assertFalse(card.is_writable_rel(rel), rel)
        for rel in ("NOVAHOLD.CFG", "NOVAHOLD.LOG", "NOVALANG.BIN", "NOVAUI.CFG", "NOVAUI.LUT",
                    "GX9BOOT.RUN", "NOVADBG.TXT", "GX9F.TXT", "GX9A.TXT", "GX9U.TXT", "GX9__V15.bin", "LUTS/3.S5L"):
            self.assertTrue(card.is_deletable_rel(rel), rel)
        for rel in ("GX9LDR.BIN", "GX9CFG.BIN", "LUTS/99.S5L", "photo.JPG"):
            self.assertFalse(card.is_deletable_rel(rel), rel)

    def test_assert_writable_volume(self):
        base = dict(root="T:\\", drive="T:", label="X", fs_type="FAT32", serial=1,
                    total_bytes=1 << 30, free_bytes=1 << 29, drive_type=winvol.DRIVE_REMOVABLE)
        winvol.assert_writable_volume(winvol.VolumeInfo(**base))
        bads = [
            dict(base, drive_type=winvol.DRIVE_FIXED),
            dict(base, drive_type=winvol.DRIVE_REMOTE),
            dict(base, fs_type="NTFS"),
            dict(base, drive="C:"),
            dict(base, total_bytes=0),
        ]
        for b in bads:
            with self.assertRaises(SafetyError):
                winvol.assert_writable_volume(winvol.VolumeInfo(**b))

    def test_normalize_drive(self):
        self.assertEqual(winvol.normalize_drive("e"), "E:")
        self.assertEqual(winvol.normalize_drive("f:\\"), "F:")
        for bad in ("C:", "C:\\", "Z:/foo", "", "1:", "AB"):
            with self.assertRaises(SafetyError):
                winvol.normalize_drive(bad)


class TransactionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-card-"))
        self.target, self.root, self.state = make_target(self.tmp)
        self.backup_root = self.tmp / "backups"
        self.src = self.tmp / "src"
        self.new_ldr = write(self.src / "GX9LDR.BIN", b"new-ldr-" + b"L" * 128)
        self.new_ui = write(self.src / "NOVAUI.BIN", b"new-ui-" + b"U" * 64)
        write(self.root / "GX9LDR.BIN", b"old-ldr")
        write(self.root / "GX9CFG.BIN", b"cfg-keep")
        write(self.root / "NOVAHOLD.CFG", b"QUIET=1")
        write(self.root / "GX9BOOT.RUN", b"3")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _plan(self, **kw):
        return card.build_plan(self.target,
                               writes={"GX9LDR.BIN": self.new_ldr, "NOVAUI.BIN": self.new_ui},
                               deletes=["NOVAHOLD.CFG", "GX9BOOT.RUN"], **kw)

    def test_full_cycle_backup_readback(self):
        plan = self._plan()
        rows, vol = card.preview_plan(plan)
        ops = {(r.rel, r.operation) for r in rows}
        self.assertIn(("GX9LDR.BIN", "替换"), ops)
        self.assertIn(("NOVAUI.BIN", "新增"), ops)
        self.assertIn(("NOVAHOLD.CFG", "删除"), ops)
        self.assertEqual(vol["drive"], "T:")
        res = card.commit(plan, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(res.stage, "done")
        self.assertFalse(res.card_untouched)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), self.new_ldr.read_bytes())
        self.assertEqual((self.root / "NOVAUI.BIN").read_bytes(), self.new_ui.read_bytes())
        self.assertFalse((self.root / "NOVAHOLD.CFG").exists())
        self.assertFalse((self.root / "GX9BOOT.RUN").exists())
        self.assertEqual((self.root / "GX9CFG.BIN").read_bytes(), b"cfg-keep")
        self.assertFalse((self.root / card.MARKER_NAME).exists())
        self.assertFalse((self.root / card.STAGE_DIR_NAME).exists())
        self.assertIsNotNone(res.backup_dir)
        bd = res.backup_dir
        self.assertEqual((bd / "before" / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertEqual((bd / "before" / "NOVAHOLD.CFG").read_bytes(), b"QUIET=1")
        self.assertFalse((bd / "before" / "NOVAUI.BIN").exists())
        self.assertEqual((bd / "before" / "GX9CFG.BIN").read_bytes(), b"cfg-keep")
        self.assertTrue((bd / "transaction.json").is_file())
        self.assertTrue((bd / "transaction.sha256").is_file())
        self.assertTrue((bd / "result.json").is_file())
        data = card.load_transaction(bd)
        self.assertEqual(data["volume"]["serial"], self.state["info"].serial_text)
        self.assertEqual(len(data["actions"]), 4)

    def test_unchanged_files_are_skipped(self):
        # 让卡上 GX9LDR.BIN 与源一致 → 只写 NOVAUI + 删两个
        write(self.root / "GX9LDR.BIN", self.new_ldr.read_bytes())
        plan = self._plan()
        self.assertEqual({a.rel for a in plan.actions}, {"NOVAUI.BIN", "NOVAHOLD.CFG", "GX9BOOT.RUN"})
        self.assertTrue(any("跳过" in n for n in plan.notes))
        # 全部一致时 noop
        write(self.root / "NOVAUI.BIN", self.new_ui.read_bytes())
        write(self.root / "GX9BOOT.RUN", b"3")
        write(self.root / "NOVAHOLD.CFG", b"QUIET=1")
        plan2 = card.build_plan(self.target, writes={"GX9LDR.BIN": self.new_ldr, "NOVAUI.BIN": self.new_ui}, deletes=["NOVALANG.BIN"])
        self.assertTrue(plan2.is_noop)
        res = card.commit(plan2, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(res.ok)
        self.assertEqual(res.stage, "noop")

    def test_free_space_insufficient(self):
        small = winvol.VolumeInfo(root=str(self.root), drive="T:", label="GX9TEST", fs_type="FAT32",
                                  serial=self.state["info"].serial, total_bytes=1 << 20, free_bytes=100,
                                  drive_type=winvol.DRIVE_REMOVABLE)
        target = card.VolumeTarget(info=small, probe=lambda _r: small)
        with self.assertRaises(SafetyError) as cm:
            card.build_plan(target, writes={"GX9LDR.BIN": self.new_ldr}, deletes=[])
        self.assertIn("空间不足", str(cm.exception))

    def test_confirmation_required(self):
        plan = self._plan()
        with self.assertRaises(ConfirmationError):
            card.commit(plan, backup_root=self.backup_root, confirmed=False)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertFalse(self.backup_root.exists())

    def test_marker_blocks_new_plan(self):
        write(self.root / card.MARKER_NAME, b"GX9TOOL TX\nleftover\n")
        with self.assertRaises(SafetyError):
            self._plan()
        plan = self._plan(allow_existing_marker=True)
        self.assertTrue(plan.actions)

    def test_source_changed_after_plan_rejected(self):
        plan = self._plan()
        write(self.new_ldr, b"tampered")
        with self.assertRaises(SafetyError):
            card.commit(plan, backup_root=self.backup_root, confirmed=True)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertFalse((self.root / card.MARKER_NAME).exists())

    def test_backup_root_inside_card_rejected(self):
        plan = self._plan()
        with self.assertRaises(SafetyError):
            card.commit(plan, backup_root=self.root / "bk", confirmed=True)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")

    def test_fail_mid_install_rolls_back(self):
        plan = self._plan()

        def boom(idx, action):
            if idx == 1:
                raise OSError("simulated disk error")

        res = card.commit(plan, backup_root=self.backup_root, confirmed=True,
                          hooks={"before_action": boom})
        self.assertFalse(res.ok)
        self.assertTrue(res.rolled_back, res.message)
        self.assertEqual(res.stage, "install")
        self.assertIn("simulated disk error", res.error)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertFalse((self.root / "NOVAUI.BIN").exists())
        self.assertEqual((self.root / "NOVAHOLD.CFG").read_bytes(), b"QUIET=1")
        self.assertEqual((self.root / "GX9BOOT.RUN").read_bytes(), b"3")
        self.assertEqual((self.root / "GX9CFG.BIN").read_bytes(), b"cfg-keep")
        self.assertFalse((self.root / card.MARKER_NAME).exists())
        self.assertFalse((self.root / card.STAGE_DIR_NAME).exists())
        self.assertTrue((res.backup_dir / "result.json").is_file())

    def test_fail_readback_rolls_back(self):
        plan = self._plan()

        def boom():
            raise RuntimeError("simulated readback mismatch")

        res = card.commit(plan, backup_root=self.backup_root, confirmed=True,
                          hooks={"after_install": boom})
        self.assertFalse(res.ok)
        self.assertTrue(res.rolled_back)
        self.assertEqual(res.stage, "readback")
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertFalse((self.root / "NOVAUI.BIN").exists())
        self.assertEqual((self.root / "NOVAHOLD.CFG").read_bytes(), b"QUIET=1")
        self.assertFalse((self.root / card.MARKER_NAME).exists())

    def test_fail_during_stage_leaves_card_untouched(self):
        plan = self._plan()

        def boom():
            raise RuntimeError("stage failure")

        res = card.commit(plan, backup_root=self.backup_root, confirmed=True,
                          hooks={"after_stage": boom})
        # after_stage 失败时标记已写但卡未改：应回滚成功，卡保持原样
        self.assertFalse(res.ok)
        self.assertTrue(res.rolled_back)
        self.assertEqual(res.stage, "stage")
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertFalse((self.root / card.MARKER_NAME).exists())
        self.assertFalse((self.root / card.STAGE_DIR_NAME).exists())

    def test_volume_change_during_install_aborts_and_rolls_back(self):
        plan = self._plan()
        state = self.state

        def change_probe(idx, action):
            if idx == 1:
                info = state["info"]
                state["info"] = winvol.VolumeInfo(
                    root=info.root, drive=info.drive, label="CHANGED", fs_type=info.fs_type,
                    serial=info.serial, total_bytes=info.total_bytes, free_bytes=info.free_bytes,
                    drive_type=info.drive_type)

        res = card.commit(plan, backup_root=self.backup_root, confirmed=True,
                          hooks={"before_action": change_probe})
        self.assertFalse(res.ok)
        self.assertTrue(res.rolled_back, res.message)
        self.assertIn("身份发生变化", res.error)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertFalse((self.root / "NOVAUI.BIN").exists())
        self.assertFalse((self.root / card.MARKER_NAME).exists())

    def test_delete_only_plan(self):
        plan = card.build_plan(self.target, writes={}, deletes=["NOVAHOLD.CFG"])
        res = card.commit(plan, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(res.ok)
        self.assertFalse((self.root / "NOVAHOLD.CFG").exists())
        self.assertEqual((self.root / "GX9BOOT.RUN").read_bytes(), b"3")

    def test_reparse_rejected(self):
        # 尝试在卡内创建符号链接指向外部；无权限则跳过
        outside = write(self.tmp / "outside.txt", b"outside")
        link = self.root / "GX9LDR.BIN"
        link.unlink()
        try:
            os.symlink(outside, link)
        except (OSError, NotImplementedError):
            write(link, b"old-ldr")
            self.skipTest("当前环境无法创建符号链接")
        try:
            with self.assertRaises(SafetyError):
                card.build_plan(self.target, writes={"GX9LDR.BIN": self.new_ldr}, deletes=[])
            with self.assertRaises(SafetyError):
                card.target_path(self.root, "GX9LDR.BIN")
        finally:
            link.unlink()


class RestoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-restore-"))
        self.target, self.root, self.state = make_target(self.tmp)
        self.backup_root = self.tmp / "backups"
        self.new_ldr = write(self.tmp / "src" / "GX9LDR.BIN", b"new-ldr-data")
        self.new_ui = write(self.tmp / "src" / "NOVAUI.BIN", b"new-ui-data")
        write(self.root / "GX9LDR.BIN", b"old-ldr")
        write(self.root / "GX9CFG.BIN", b"cfg")
        write(self.root / "NOVAHOLD.CFG", b"legacy")
        plan = card.build_plan(self.target, writes={"GX9LDR.BIN": self.new_ldr, "NOVAUI.BIN": self.new_ui},
                               deletes=["NOVAHOLD.CFG"])
        self.res = card.commit(plan, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(self.res.ok)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_restore_completed_transaction(self):
        # 预览
        insp_rows = card.load_transaction(self.res.backup_dir)["actions"]
        self.assertEqual(len(insp_rows), 3)
        res = card.restore_from_backup(self.res.backup_dir, self.target, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(res.ok, res.message)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertFalse((self.root / "NOVAUI.BIN").exists())
        self.assertEqual((self.root / "NOVAHOLD.CFG").read_bytes(), b"legacy")
        self.assertEqual((self.root / "GX9CFG.BIN").read_bytes(), b"cfg")
        self.assertEqual(res.restore_of, self.res.backup_dir.name)
        # 再次恢复 → noop
        res2 = card.restore_from_backup(self.res.backup_dir, self.target, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(res2.ok)
        self.assertEqual(res2.stage, "noop")
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")

    def test_restore_requires_confirmation(self):
        with self.assertRaises(ConfirmationError):
            card.restore_from_backup(self.res.backup_dir, self.target, backup_root=self.backup_root, confirmed=False)

    def test_restore_refuses_if_card_modified_after_tx(self):
        write(self.root / "GX9LDR.BIN", b"modified-by-camera")
        with self.assertRaises(SafetyError):
            card.restore_from_backup(self.res.backup_dir, self.target, backup_root=self.backup_root, confirmed=True)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"modified-by-camera")

    def test_restore_allows_partial_state_when_marker_present(self):
        write(self.root / card.MARKER_NAME, b"GX9TOOL TX\nincomplete\n")
        write(self.root / "GX9LDR.BIN", b"partial")
        res = card.restore_from_backup(self.res.backup_dir, self.target, backup_root=self.backup_root, confirmed=True)
        self.assertTrue(res.ok, res.message)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"old-ldr")
        self.assertFalse((self.root / card.MARKER_NAME).exists())

    def test_restore_refuses_foreign_volume(self):
        info = self.state["info"]
        self.state["info"] = winvol.VolumeInfo(
            root=info.root, drive=info.drive, label=info.label, fs_type=info.fs_type,
            serial=info.serial + 1, total_bytes=info.total_bytes, free_bytes=info.free_bytes,
            drive_type=info.drive_type)
        with self.assertRaises(SafetyError):
            card.restore_from_backup(self.res.backup_dir, self.target, backup_root=self.backup_root, confirmed=True)
        self.assertEqual((self.root / "GX9LDR.BIN").read_bytes(), b"new-ldr-data")

    def test_tampered_transaction_json_rejected(self):
        tj = self.res.backup_dir / "transaction.json"
        text = tj.read_text(encoding="utf-8")
        tj.write_text(text.replace("new-ldr", "evil-ldr") if "new-ldr" in text else text + " ", encoding="utf-8")
        # 保证内容确实变了
        if tj.read_text(encoding="utf-8") == text:
            tj.write_text(text + "\n", encoding="utf-8")
        with self.assertRaises(SafetyError):
            card.load_transaction(self.res.backup_dir)
        with self.assertRaises(SafetyError):
            card.restore_from_backup(self.res.backup_dir, self.target, backup_root=self.backup_root, confirmed=True)

    def test_latest_backup_dir(self):
        self.assertEqual(card.latest_backup_dir(self.backup_root), self.res.backup_dir)
        self.assertIn(self.res.backup_dir, card.list_backup_dirs(self.backup_root))
        self.assertIsNone(card.latest_backup_dir(self.tmp / "none"))


if __name__ == "__main__":
    unittest.main()
