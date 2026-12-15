# -*- coding: utf-8 -*-
"""GUI 构建冒烟测试（不点击会写卡/弹窗的流程；不碰真实 SD 卡、相机、驱动）。"""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gx9tool import gui


@unittest.skipUnless(gui.tk is not None, "tkinter 不可用")
class GuiSmokeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-gui-"))
        try:
            self.root = gui.tk.Tk()
        except Exception as exc:  # 无显示环境
            shutil.rmtree(self.tmp, ignore_errors=True)
            self.skipTest(f"无法创建 Tk 窗口：{exc}")
        self.root.withdraw()
        self.app = None

    def tearDown(self):
        if self.app is not None:
            try:
                self.app._on_close_now()
                self.app.shutdown()
            except Exception:
                pass
        else:
            try:
                self.root.destroy()
            except Exception:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_app(self):
        patches = [
            mock.patch.object(gui, "default_backup_root", return_value=self.tmp / "backups"),
            mock.patch.object(gui.winvol, "list_removable_drives", return_value=[]),
        ]
        with patches[0], patches[1]:
            self.app = gui.Gx9ToolApp(self.root, quiet=True, session_path=self.tmp / "guide.json",
                                      auto_refresh=False)
        self.root.update()
        return self.app

    def test_pages_nav_and_cards(self):
        app = self._make_app()
        self.assertEqual(set(app.pages.keys()), {"selfcheck", "update", "first", "recovery", "usb", "help"})
        self.assertEqual(set(app.nav_buttons.keys()), set(app.pages.keys()))
        self.assertEqual(list(app.update_subtabs.keys()), ["upgrade", "lut", "cleanup"])
        self.assertEqual(len(app.guide_cards), 6)
        self.assertEqual([k for k, _ in gui.UPDATE_STEPS], ["scan", "assets", "preview", "write", "readback"])
        self.assertEqual(set(app.step_vars.keys()), {"scan", "assets", "preview", "write", "readback"})
        self.assertEqual(app.card_combo.get(), gui.PLACEHOLDER_CARD)
        self.assertIn("目标卡：尚未选择", app.target_status_var.get())
        self.assertEqual(app.current_page, "selfcheck")
        self.assertIn("就绪", app.status_var.get())
        # 初始摘要卡片与资产列表
        self.assertIn("源码版", app.selfcheck_vars["env"].get())
        self.assertEqual(app.selfcheck_vars["card"].get(), "未选择 SD 卡")
        for key, _ in gui.ASSET_ROWS:
            self.assertIn(key, app.asset_summary_vars)
            self.assertIn(key, app.asset_vars)
            self.assertTrue(app.asset_summary_path_vars[key].get())

    def test_page_and_subtab_switching(self):
        app = self._make_app()
        for name in ("update", "first", "recovery", "usb", "help", "selfcheck"):
            app._show_page(name)
            self.root.update()
            self.assertEqual(app.current_page, name)
            self.assertIs(app.current_scroll, app.pages[name])
            self.assertEqual(app.nav_buttons[name].cget("bg"), gui.BLUE)
        app._show_page("update")
        for sub in ("upgrade", "lut", "cleanup"):
            app._show_update_subtab(sub)
            self.root.update()
            self.assertEqual(app.update_subtab, sub)
        self.assertNotEqual(app.update_subtab_buttons["lut"].cget("bg"), app.update_subtab_buttons["cleanup"].cget("bg"))

    def test_guide_selection_and_state(self):
        app = self._make_app()
        app._show_page("first")
        app._select_guide_step(3)
        self.root.update()
        self.assertEqual(app.guide_selected_step, 3)
        self.assertTrue(app.guide_detail_title_var.get().startswith("第 3 步详细步骤"))
        self.assertIn("解锁", app.guide_detail_title_var.get())
        body = app.guide_detail_text.get("1.0", "end")
        self.assertIn("【程序会做什么】", body)
        self.assertIn("【你要做什么】", body)
        app._guide_mark(1, "unit-test")
        self.root.update()
        self.assertIn("已完成", app.guide_cards[1]["status_var"].get())
        self.assertTrue(app.session.is_done(1))
        app._guide_mark(2, "unit-test")
        self.root.update()
        self.assertIn("已完成", app.guide_cards[2]["status_var"].get())
        app.session.unmark(1)
        app.session.unmark(2)
        app.refresh_guide_view()
        self.root.update()
        self.assertEqual(app.guide_cards[2]["status_var"].get(), "→ 当前步骤")

    def test_step_status_and_selfcheck_cards(self):
        app = self._make_app()
        app._set_step("scan", "完成", "ok")
        self.root.update()
        self.assertEqual(app.step_vars["scan"].get(), "完成")
        self.assertEqual(app.step_labels["scan"].cget("fg"), gui.GREEN)
        app._set_step("write", "失败 · 已自动回滚", "err")
        self.assertEqual(app.step_labels["write"].cget("fg"), gui.RED)
        app._reset_update_steps()
        self.root.update()
        self.assertTrue(all(app.step_vars[k].get() == "待开始" for k, _ in gui.UPDATE_STEPS))
        app._set_selfcheck_card("assets", "通过 · 可写卡", gui.GREEN)
        self.root.update()
        self.assertEqual(app.selfcheck_vars["assets"].get(), "通过 · 可写卡")

    def test_asset_report_summary_update(self):
        app = self._make_app()
        # 用合成报告驱动摘要更新，不读写真实资产
        from gx9tool import assets

        synthetic = {
            "overall_runtime_ok": True,
            "items": {
                "GX9LDR.BIN": {"status": "ok", "size": 113404, "sha256": "a" * 64, "label": "test", "kind": "runtime"},
                "NOVAUI.BIN": {"status": "ok", "size": 321924, "sha256": "b" * 64, "label": "ui", "kind": "ui"},
                "NOVALUTS.BIN": {"status": "missing", "message": "未提供文件"},
                "GX9__V15.bin": {"status": "ok", "size": 102538240, "sha256": "c" * 64, "label": "官方", "kind": "official"},
                "gx9_setpolicy.py": {"status": "unknown", "size": 100, "sha256": "d" * 64, "message": "未知"},
            },
        }
        app._apply_asset_report(synthetic)
        self.root.update()
        self.assertIn("已核对", app.asset_summary_vars["GX9LDR.BIN"].get())
        self.assertIn("官方固件", app.asset_summary_vars["GX9__V15.bin"].get())
        self.assertEqual(app.asset_summary_vars["NOVALUTS.BIN"].get(), "未选择（旧版需要）")
        self.assertIn("不是已知版本", app.asset_summary_vars["gx9_setpolicy.py"].get())
        self.assertIn("通过", app.selfcheck_vars["assets"].get())
        self.assertEqual(app.step_vars["assets"].get(), "通过")
        # 选卡摘要文案（不触发扫描线程）
        app.target_status_var.set("x")
        app._set_target_status(None)
        self.assertIn("尚未选择", app.target_status_var.get())

    def test_target_status_helpers(self):
        from gx9tool import winvol

        app = self._make_app()
        good = winvol.VolumeInfo(root="T:\\", drive="T:", label="CARD", fs_type="FAT32", serial=0x1234,
                                 total_bytes=8 << 30, free_bytes=4 << 30, drive_type=winvol.DRIVE_REMOVABLE)
        badinfo = winvol.VolumeInfo(root="T:\\", drive="T:", label="CARD", fs_type="NTFS", serial=0x1234,
                                    total_bytes=8 << 30, free_bytes=4 << 30, drive_type=winvol.DRIVE_REMOVABLE)
        app._set_target_status(good)
        self.assertIn("T:", app.target_status_var.get())
        self.assertIn("FAT32", app.target_status_var.get())
        self.assertIn("T:", app.log_status_var.get())
        app._set_target_status(badinfo, invalid=True)
        self.assertIn("不可写", app.target_status_var.get())


if __name__ == "__main__":
    unittest.main()
