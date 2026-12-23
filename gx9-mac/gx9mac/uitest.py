# -*- coding: utf-8 -*-
"""界面冒烟测试：在临时假 SD 卡上走完升级流程、打开工具箱/使用说明/更新日志并截图。

不会接触真实 SD 卡（通过 FakeVolumeBackend 注入假卷），也不会访问网络。
"""

from __future__ import annotations

import shutil
import sys
import traceback
from pathlib import Path

from . import assets, cardops, consts, fsutil, lut, payload, selftest, volumes
from .safety import set_tx_root_override
from .state import InstallMode

_errors: list[str] = []
_snap_warned = False


def _snap(widget, out_dir: Path, name: str) -> None:
    """保存页面截图（开发辅助）。打包后的 app 不含 Pillow 时静默跳过。"""
    global _snap_warned
    try:
        widget.update_idletasks()
        widget.update()
        try:
            widget.lift()
            widget.attributes("-topmost", True)
            widget.update()
            import time as _time
            _time.sleep(0.12)
        except Exception:  # noqa: BLE001
            pass
        from PIL import ImageGrab
        x = widget.winfo_rootx()
        y = widget.winfo_rooty()
        w = widget.winfo_width()
        h = widget.winfo_height()
        if w < 10 or h < 10:
            return
        full = ImageGrab.grab()
        try:
            scale = full.width / float(widget.winfo_screenwidth())
        except Exception:  # noqa: BLE001
            scale = 1.0
        box = (int(x * scale), int(y * scale), int((x + w) * scale), int((y + h) * scale))
        img = full.crop(box)
        img.save(str(out_dir / (name + ".png")))
        try:
            widget.attributes("-topmost", False)
        except Exception:  # noqa: BLE001
            pass
    except Exception as ex:  # noqa: BLE001
        if not _snap_warned:
            _snap_warned = True
            print("snapshot skipped: %s" % ex, flush=True)


def run(args=None) -> int:
    args = list(args or [])
    out_dir = Path(args[0]) if args else (fsutil.work_dir() / "uitest")
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)
    fsutil.ensure_dir(out_dir)
    global _errors
    _errors = []
    old_update_root = assets._update_root_cache
    old_extras = list(payload.PayloadResolver.extra_search_roots)
    old_find_lut = assets.find_lut_folder
    app = None
    try:
        # 冒烟测试不自动导入工作区里的真实 LUT 文件夹，避免干扰断言。
        assets.find_lut_folder = lambda: ""
        assets._update_root_cache = str(out_dir / "update-root")
        fsutil.ensure_dir(out_dir / "update-root")
        payload.PayloadResolver.extra_search_roots = []
        payload.refresh()
        from .ui import AssistantApp

        app = AssistantApp(auto_update=False)
        app.geometry("+30+20")
        app.report_callback_exception = lambda exc, val, tb: _errors.append(
            "".join(traceback.format_exception(exc, val, tb)))
        app.update()

        # 假 SD 卡（只在临时目录里写）
        card = out_dir / "fake-sd"
        fsutil.ensure_dir(card)
        (card / "GX9LDR.BIN").write_text("old-ldr", encoding="utf-8")
        (card / "NOVAUI.BIN").write_text("old-ui", encoding="utf-8")
        (card / "NOVAUI.CFG").write_text("legacy", encoding="utf-8")
        fake = volumes.FakeVolumeBackend()
        fake.register(card, label="GX9TEST", fs_type="EXFAT", uuid="UI-TEST-CARD")
        volumes.set_test_backend(fake)
        set_tx_root_override(out_dir / "tx-backups")
        app.S.backup_dir = str(out_dir / "backup")

        # ---- 升级流程（NOVA Lite，直接 .cube） ----
        start = app.pages["start"]
        start.agree_var.set(True)
        start._on_agree()
        start.pick(InstallMode.UPGRADE)
        app.update()
        _snap(app, out_dir, "01-start")
        app.next_clicked()
        app.update()
        card_page = app.pages["card"]
        card_page.confirm_var.set(True)
        card_page._on_agree if False else None
        app.update_nav()
        app.update()
        _snap(app, out_dir, "02-card")
        app.next_clicked()
        app.update()
        _snap(app, out_dir, "03-assets")
        assets_page = app.pages["assets"]
        if not assets_page.can_next:
            _errors.append("assets page: can_next False in upgrade flow")
        app.next_clicked()
        app.update()
        backup_page = app.pages["backup"]
        _snap(app, out_dir, "04-backup-before")
        backup_page.run_backup()
        app.update()
        _snap(app, out_dir, "04-backup-done")
        if not app.S.backup_done:
            _errors.append("backup page: backup_done is False")
        app.next_clicked()
        app.update()
        write_page = app.pages["write"]
        _snap(app, out_dir, "05-write-before")
        write_page.confirm_var.set(True)
        app.update_nav()
        write_page.run_write()
        app.update()
        _snap(app, out_dir, "05-write-done")
        if not (card / consts.LDR_NAME).is_file() or not (card / consts.UI_NAME).is_file():
            _errors.append("write page: runtime files missing after write")
        if not fsutil.equals_hash(fsutil.sha256_file(card / consts.LDR_NAME), consts.LDR_SHA):
            _errors.append("write page: GX9LDR.BIN hash mismatch")
        app.next_clicked()
        app.update()
        lut_page = app.pages["lut"]
        _snap(app, out_dir, "06-lut-empty")
        cube_path = out_dir / "smoke.cube"
        selftest.write_test_cube(cube_path, 5)
        lut_page.add_paths([str(cube_path)])
        app.update()
        _snap(app, out_dir, "06-lut-added")
        lut_page.write_all()
        app.update()
        _snap(app, out_dir, "06-lut-written")
        lut_card_path = card / "LUTS" / "1.cube"
        if not lut_card_path.is_file():
            _errors.append("lut page: LUTS/1.cube missing after write")
        else:
            try:
                info = lut.read_cube(lut_card_path)
                if info.title != "Test Pattern":
                    _errors.append("lut page: TITLE mismatch: " + info.title)
                if not lut_card_path.read_bytes().startswith(b'TITLE "Test Pattern"\n'):
                    _errors.append("lut page: TITLE line not at file start")
            except Exception as ex:  # noqa: BLE001
                _errors.append("lut page: written cube invalid: %s" % ex)
        app.next_clicked()
        app.update()
        _snap(app, out_dir, "07-verify")
        app.next_clicked()
        app.update()
        _snap(app, out_dir, "08-done")

        # ---- 工具箱 ----
        from .dialogs import ToolsDialog
        dlg = ToolsDialog(app)
        dlg.geometry("+60+40")
        dlg.update()
        for i in range(len(dlg.nb.tabs())):
            dlg.nb.select(i)
            dlg.update()
            _snap(dlg, out_dir, "09-tools-%d" % (i + 1))
        dlg.nb.select(0)
        dlg.policy_src.set(str(out_dir / "GX9F.TXT"))
        (out_dir / "GX9F.TXT").write_bytes(
            __import__("gx9mac.policy", fromlist=["x"]).build_synthetic_fix_dump())
        dlg._verify_policy()
        dlg.update()
        _snap(dlg, out_dir, "09-tools-policy-verified")
        dlg.nb.select(3)
        dlg._refresh_tx()
        dlg.update()
        _snap(dlg, out_dir, "09-tools-recovery")
        dlg._close()
        app.update()

        # ---- 使用说明 / 更新日志 ----
        from .helpdialogs import ChangelogDialog, HelpDialog
        help_dlg = HelpDialog(app, app.S.route)
        help_dlg.geometry("+70+40")
        help_dlg.update()
        _snap(help_dlg, out_dir, "10-help-lite")
        help_dlg.tabs.select(1)
        help_dlg.update()
        _snap(help_dlg, out_dir, "10-help-max")
        help_dlg._close()
        app.update()
        ch_dlg = ChangelogDialog(app)
        ch_dlg.geometry("+80+60")
        ch_dlg.update()
        _snap(ch_dlg, out_dir, "11-changelog")
        ch_dlg._close()
        app.update()

        # ---- 首次安装流程页面 ----
        app.go(0)
        start = app.pages["start"]
        start.pick(InstallMode.FIRST_INSTALL)
        app.update()
        _snap(app, out_dir, "12-first-start")
        for i in range(1, len(app.flow)):
            app.go(i)
            app.update()
            _snap(app, out_dir, "12-first-%02d-%s" % (i, app.flow[i]))
        app.update()

        # ---- 预览/演示模式（Lite/Max 路线、恢复原厂、首次安装） ----
        app.enter_preview()
        app.update()
        _snap(app, out_dir, "13-preview-start")
        app.preview_select_route("max")
        app.preview_select_mode(InstallMode.UPGRADE)
        app.update()
        _snap(app, out_dir, "13-preview-max-start")
        for i in range(1, len(app.flow)):
            app.go(i)
            app.update()
            _snap(app, out_dir, "13-preview-max-%02d-%s" % (i, app.flow[i]))
        app.preview_select_mode(InstallMode.RESTORE)
        app.update()
        _snap(app, out_dir, "14-preview-restore-start")
        for i in range(1, len(app.flow)):
            app.go(i)
            app.update()
            _snap(app, out_dir, "14-preview-restore-%02d-%s" % (i, app.flow[i]))
        app.preview_select_mode(InstallMode.FIRST_INSTALL)
        for i in range(0, len(app.flow)):
            app.go(i)
            app.update()
            _snap(app, out_dir, "15-preview-first-%02d-%s" % (i, app.flow[i]))

        if _errors:
            (out_dir / "uitest-errors.txt").write_text("\n\n".join(_errors), encoding="utf-8")
            print("UI TEST FAILED: %d issue(s)" % len(_errors), flush=True)
            for e in _errors:
                print(e, flush=True)
            code = 1
        else:
            print("UI TEST OK -> %s" % out_dir, flush=True)
            code = 0
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc()
        print("UI TEST EXCEPTION:\n" + tb, flush=True)
        (out_dir / "uitest-errors.txt").write_text(tb, encoding="utf-8")
        code = 2
    finally:
        set_tx_root_override(None)
        volumes.set_test_backend(None)
        payload.PayloadResolver.extra_search_roots = old_extras
        assets._update_root_cache = old_update_root
        payload.reset_cache_for_tests()
        assets.find_lut_folder = old_find_lut
        try:
            if app is not None:
                app.destroy()
        except Exception:  # noqa: BLE001
            pass
    return code
