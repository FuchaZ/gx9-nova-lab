# -*- coding: utf-8 -*-
"""界面冒烟测试：在临时假 SD 卡上走完升级流程、打开工具箱和 LUT 转换窗口并截图。

不会接触真实 SD 卡（通过 FakeVolumeBackend 注入假卷），也不会访问网络。
"""

from __future__ import annotations

import shutil
import sys
import traceback
from pathlib import Path

from . import assets, consts, fsutil, selftest, volumes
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
    app = None
    try:
        from .ui import AssistantApp
        from .dialogs import ToolsDialog, LutBatchDialog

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

        # ---- 升级流程 ----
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
        app.update_nav()
        app.update()
        _snap(app, out_dir, "02-card")
        app.next_clicked()
        app.update()
        _snap(app, out_dir, "03-assets")
        app.next_clicked()
        app.update()
        backup_page = app.pages["backup"]
        _snap(app, out_dir, "04-backup-before")
        backup_page.run_backup()
        app.update()
        _snap(app, out_dir, "04-backup-done")
        if not backup_page.S.backup_done:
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
        app.next_clicked()
        app.update()
        lut_page = app.pages["lut"]
        _snap(app, out_dir, "06-lut-empty")
        cube_path = out_dir / "smoke.cube"
        selftest.write_test_cube(cube_path, 5)
        lut_page.add_paths([str(cube_path)])
        app.update()
        _snap(app, out_dir, "06-lut-added")
        lut_page.bake_all()
        app.update()
        _snap(app, out_dir, "06-lut-baked")
        if not (card / "LUTS" / "1.S5L").is_file():
            _errors.append("lut page: 1.S5L missing after bake")
        app.next_clicked()
        app.update()
        _snap(app, out_dir, "07-verify")
        app.next_clicked()
        app.update()
        _snap(app, out_dir, "08-done")

        # ---- 工具箱 ----
        dlg = ToolsDialog(app)
        dlg.geometry("+60+40")
        dlg.update()
        for i in range(len(dlg.nb.tabs())):
            dlg.nb.select(i)
            dlg.update()
            _snap(dlg, out_dir, "09-tools-%d" % (i + 1))
        dlg.nb.select(1)
        dlg.policy_src.set(str(out_dir / "GX9F.TXT"))
        (out_dir / "GX9F.TXT").write_bytes(__import__("gx9mac.policy", fromlist=["x"]).build_synthetic_fix_dump())
        dlg._verify_policy()
        dlg.update()
        _snap(dlg, out_dir, "09-tools-policy-verified")
        dlg.nb.select(4)
        dlg._refresh_tx()
        dlg.update()
        _snap(dlg, out_dir, "09-tools-recovery")
        dlg._close()
        app.update()

        # ---- LUT 批量转换窗口 ----
        batch = LutBatchDialog(app, app)
        batch.geometry("+80+50")
        batch._add_paths([str(cube_path)])
        batch.out_root.set(str(out_dir / "lut-batch"))
        batch.update()
        _snap(batch, out_dir, "10-lut-batch")
        batch._convert_all()
        batch.update()
        _snap(batch, out_dir, "10-lut-batch-done")
        batch_dirs = list((out_dir / "lut-batch").glob("S5L_*"))
        if not batch_dirs or not (batch_dirs[0] / "MAP.TXT").is_file():
            _errors.append("lut batch: output missing")
        batch._close()
        app.update()

        # ---- 首次安装流程页面 ----
        app.go(0)
        start = app.pages["start"]
        start.pick(InstallMode.FIRST_INSTALL)
        app.update()
        _snap(app, out_dir, "11-first-start")
        for i in range(1, len(app.flow)):
            app.go(i)
            app.update()
            _snap(app, out_dir, "12-first-%02d-%s" % (i, app.flow[i]))
        app.update()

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
        try:
            if app is not None:
                app.destroy()
        except Exception:  # noqa: BLE001
            pass
    return code
