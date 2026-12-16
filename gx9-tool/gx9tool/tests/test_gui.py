# -*- coding: utf-8 -*-
"""GUI 构建冒烟测试（不点击会写卡/弹窗的流程；不碰真实 SD 卡、相机）。"""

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
        self.assertEqual(set(app.pages.keys()), {"pipeline", "selfcheck", "update", "first", "recovery", "help"})
        self.assertEqual(set(app.nav_buttons.keys()), set(app.pages.keys()))
        self.assertEqual(list(app.update_subtabs.keys()), ["upgrade", "lut", "cleanup"])
        self.assertEqual(len(app.guide_cards), 6)
        self.assertEqual([k for k, _ in gui.UPDATE_STEPS], ["scan", "assets", "preview", "write", "readback"])
        self.assertEqual(set(app.step_vars.keys()), {"scan", "assets", "preview", "write", "readback"})
        self.assertEqual(app.card_combo.get(), gui.PLACEHOLDER_CARD)
        self.assertIn("目标卡：", app.target_status_var.get())
        self.assertEqual(app.current_page, "pipeline")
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
        for name in ("update", "first", "recovery", "help", "selfcheck"):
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
        self.assertEqual(app.guide_cards[2]["status_var"].get(), "请先完成上一步")
        self.assertEqual(str(app.guide_cards[2]["buttons"][0].cget("state")), "disabled")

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

    def test_pipeline_page_and_asset_status(self):
        app = self._make_app()
        self.assertIn("pipeline", app.pages)
        self.assertIn("pipeline", app.nav_buttons)
        self.assertEqual(app.current_page, "pipeline")
        cubes_dir = self.tmp / "cubes"
        cubes_dir.mkdir()
        (cubes_dir / "a.cube").write_text("x", encoding="utf-8")
        (cubes_dir / "b.cube").write_text("x", encoding="utf-8")
        synthetic = {
            "overall_runtime_ok": True,
            "items": {
                "GX9LDR.BIN": {"status": "ok", "kind": "runtime", "label": "test"},
                "NOVAUI.BIN": {"status": "ok", "kind": "ui", "label": "test"},
                "GX9__V15.bin": {"status": "ok", "kind": "boot", "label": "boot"},
                "gx9_setpolicy.py": {"status": "ok", "kind": "policy", "label": "policy"},
            },
            "cubes_dir": str(cubes_dir),
            "first_install": {"runtime_ok": True, "bootfw_ok": True, "policy_ok": True,
                              "bootfw_kind": "boot", "ready": True},
        }
        app._apply_asset_report(synthetic)
        self.root.update()
        self.assertIn("文件已就绪", app.pipe_asset_status_var.get())
        self.assertIn("2 个 .cube", app.pipe_asset_detail_var.get())
        self.assertEqual(app.asset_route_status_var.get().count("已就绪"), 2)
        self.assertEqual(str(app.pipe_lut_cb.cget("state")), "normal")
        # 缺失首次安装文件时，标题提醒但运行文件仍可用
        synthetic["first_install"] = {"runtime_ok": True, "bootfw_ok": False, "policy_ok": False,
                                      "bootfw_kind": None, "ready": False}
        app._apply_asset_report(synthetic)
        self.root.update()
        self.assertIn("运行文件已就绪", app.pipe_asset_status_var.get())

    def test_pipeline_step_flow_and_done_screen(self):
        app = self._make_app()
        app.pipe = {"mode": "install", "step": 0, "completed": [], "master_dir": None, "last_note": ""}
        app._pipe_render()
        self.root.update()
        self.assertIn("第 1 步 / 共 8 步", app.pipe_step_kicker_var.get())
        self.assertEqual(app.pipe_step_title_var.get(), "确认相机与 SD 卡")
        self.assertIn("Ver. 1.5", app.pipe_step_body_var.get())
        app._pipe_dispatch("install_confirm")
        self.root.update()
        self.assertEqual(app.pipe["step"], 1)
        self.assertIn("第 2 步 / 共 8 步", app.pipe_step_kicker_var.get())
        self.assertEqual(app.pipe_step_title_var.get(), "在相机上导出原始数据")
        self.assertIn("ROM BACKUP", app.pipe_step_body_var.get())
        # 直接推进到完成，检查完成页
        for i in range(1, 8):
            app._pipe_mark_step(i, f"step {i} done")
        self.root.update()
        self.assertIn("首次安装完成", app.pipe_step_title_var.get())
        self.assertIn("MENU/SET", app.pipe_step_body_var.get())

    def test_pipeline_update_step_content(self):
        app = self._make_app()
        app.pipe = {"mode": "update", "step": 0, "completed": [], "master_dir": None, "last_note": ""}
        app._pipe_render()
        self.root.update()
        self.assertIn("第 1 步 / 共 3 步", app.pipe_step_kicker_var.get())
        self.assertEqual(app.pipe_step_title_var.get(), "确认 SD 卡")
        self.assertEqual(app.pipe["mode"], "update")

    def test_pipeline_state_restore(self):
        session_file = self.tmp / "restore.json"
        session_file.write_text(
            '{"pipeline": {"mode": "update", "step": 1, "completed": [0], "master_dir": null}}',
            encoding="utf-8")
        patches = [
            mock.patch.object(gui, "default_backup_root", return_value=self.tmp / "backups"),
            mock.patch.object(gui.winvol, "list_removable_drives", return_value=[]),
        ]
        with patches[0], patches[1]:
            self.app = gui.Gx9ToolApp(self.root, quiet=True,
                                      session_path=session_file, auto_refresh=False)
        self.root.update()
        self.assertEqual(self.app.pipe["mode"], "update")
        self.assertEqual(self.app.pipe["step"], 1)
        self.assertEqual(self.app.pipe["completed"], [0])
        self.assertIn("第 2 步 / 共 3 步", self.app.pipe_step_kicker_var.get())
        self.assertEqual(self.app.pipe_step_title_var.get(), "写入运行文件到 SD 卡")


if __name__ == "__main__":
    unittest.main()
