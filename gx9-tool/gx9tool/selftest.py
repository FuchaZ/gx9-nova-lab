# -*- coding: utf-8 -*-
"""离线自检：在系统临时目录里用假卷 + 合成资产完整走一遍写卡/读回/回滚/恢复/LUT 烘焙。

不会接触真实 SD 卡、相机、USB 驱动或任何外部网络。
"""

from __future__ import annotations

import hashlib
import shutil
import tempfile
from pathlib import Path

from . import assets, card, guide, lut, service, usb_driver, winvol


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _make_cube(path: Path, n: int = 3) -> None:
    lines = ['TITLE "Selftest"', f"LUT_3D_SIZE {n}"]
    for b in range(n):
        for g in range(n):
            for r in range(n):
                lines.append(f"{r/(n-1):.6f} {g/(n-1):.6f} {b/(n-1):.6f}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def run_selftest() -> dict:
    steps: list[dict] = []

    def rec(name: str, ok: bool, detail: str = "") -> None:
        steps.append({"name": name, "ok": bool(ok), "detail": detail})

    tmp = Path(tempfile.mkdtemp(prefix="gx9tool-selftest-"))
    try:
        card_root = tmp / "card"
        card_root.mkdir()
        backup_root = tmp / "backups"
        assets_dir = tmp / "assets"
        cubes_dir = tmp / "cubes"

        ldr = _write(assets_dir / "GX9LDR.BIN", b"selftest-ldr-" + b"L" * 512)
        ui = _write(assets_dir / "NOVAUI.BIN", b"selftest-ui-" + b"U" * 256)
        luts = _write(assets_dir / "NOVALUTS.BIN", b"selftest-luts-" + b"T" * 128)
        old_ldr_bytes = b"old-ldr"
        catalog = assets.AssetCatalog(anchors=(
            assets.Anchor("GX9LDR.BIN", _sha(ldr.read_bytes()), ldr.stat().st_size,
                          "自检合成 GX9LDR.BIN", kind="runtime", requires_novaluts=False),
            assets.Anchor("GX9LDR.BIN", _sha(old_ldr_bytes), len(old_ldr_bytes),
                          "自检旧版 GX9LDR.BIN", kind="runtime", requires_novaluts=True),
            assets.Anchor("NOVAUI.BIN", _sha(ui.read_bytes()), ui.stat().st_size,
                          "自检合成 NOVAUI.BIN", kind="ui"),
            assets.Anchor("NOVALUTS.BIN", _sha(luts.read_bytes()), luts.stat().st_size,
                          "自检合成 NOVALUTS.BIN", kind="luts"),
        ))

        info = winvol.VolumeInfo(
            root=str(card_root), drive="T:", label="GX9TEST", fs_type="FAT32",
            serial=0x12345678, total_bytes=1 << 30, free_bytes=512 << 20,
            drive_type=winvol.DRIVE_REMOVABLE,
        )
        target = card.VolumeTarget(info=info, probe=lambda _root: info)

        _write(card_root / "GX9LDR.BIN", old_ldr_bytes)
        _write(card_root / "GX9CFG.BIN", b"cfg-keep")
        _write(card_root / "NOVAHOLD.CFG", b"QUIET=1")
        _write(card_root / "GX9BOOT.RUN", b"3")

        # 1) 护栏：固定盘被拒绝
        bad_info = winvol.VolumeInfo(root=str(card_root), drive="T:", label="BAD", fs_type="FAT32",
                                     serial=1, total_bytes=1 << 30, free_bytes=1 << 29,
                                     drive_type=winvol.DRIVE_FIXED)
        try:
            card.build_plan(card.VolumeTarget(info=bad_info, probe=lambda _r: bad_info), writes={}, deletes=[])
            rec("护栏：固定盘被拒绝", False, "未拒绝")
        except Exception as exc:
            rec("护栏：固定盘被拒绝", True, str(exc))

        # 2) 扫描
        from . import scan as scan_mod
        sc = scan_mod.scan_card(info, catalog)
        rec("扫描识别为升级模式", sc.primary_mode == "upgrade", sc.headline)
        rec("扫描发现旧 navv 残留", "clean_legacy" in sc.modes, "、".join(sc.flags.get("legacy_files", [])))

        # 3) 升级计划 + 预览 + 提交
        ap = service.AssetPaths(ldr=ldr, ui=ui, luts=None, luts_dir=None)
        plan = service.build_upgrade_plan(target, ap, clean_legacy=True, include_prebaked_luts=False,
                                         catalog=catalog)
        preview = service.preview_plan(plan)
        rec("升级预览包含改写与清理", len(preview["rows"]) == 4, f"rows={len(preview['rows'])}")
        res = card.commit(plan, backup_root=backup_root, confirmed=True)
        service.cleanup_plan(plan)
        rec("事务写卡成功并读回校验", res.ok and res.stage == "done", res.message)
        rec("旧 navv 已清理且 GX9CFG.BIN 保留",
            not (card_root / "NOVAHOLD.CFG").exists() and (card_root / "GX9CFG.BIN").read_bytes() == b"cfg-keep",
            "GX9BOOT.RUN 存在=" + str((card_root / "GX9BOOT.RUN").exists()))
        rec("运行文件已写入", (card_root / "GX9LDR.BIN").read_bytes() == ldr.read_bytes()
            and (card_root / "NOVAUI.BIN").read_bytes() == ui.read_bytes(), "")
        rec("事务标记与暂存目录已清理",
            not (card_root / card.MARKER_NAME).exists() and not (card_root / card.STAGE_DIR_NAME).exists(), "")
        rec("备份清单存在", bool(res.backup_dir and (res.backup_dir / "transaction.json").is_file()),
            str(res.backup_dir))

        # 4) 恢复最近一次事务
        rs = service.restore_last(target, backup_root=backup_root, confirmed=True)
        rec("restore-last 恢复成功", rs.ok, rs.message)
        rec("旧卡内容逐字节还原",
            (card_root / "GX9LDR.BIN").read_bytes() == b"old-ldr"
            and not (card_root / "NOVAUI.BIN").exists()
            and (card_root / "NOVAHOLD.CFG").read_bytes() == b"QUIET=1"
            and (card_root / "GX9BOOT.RUN").read_bytes() == b"3"
            and (card_root / "GX9CFG.BIN").read_bytes() == b"cfg-keep", "")

        # 5) 无确认词/未确认拒绝
        try:
            card.commit(plan, backup_root=backup_root, confirmed=False)  # plan 已清理但确认检查在最前
            rec("未确认拒绝写卡", False, "未拒绝")
        except Exception as exc:
            rec("未确认拒绝写卡", True, str(exc))

        # 6) LUT 烘焙 + 写卡
        _make_cube(cubes_dir / "a.cube", 3)
        lplan = service.build_lut_plan(target, cubes_dir=cubes_dir, size=17)
        lres = card.commit(lplan, backup_root=backup_root, confirmed=True)
        service.cleanup_plan(lplan)
        luts_root = card_root / "LUTS"
        rec("LUT 烘焙写卡成功", lres.ok and (luts_root / "1.S5L").is_file(), lres.message)
        try:
            info_s5l = lut.validate_s5l(luts_root / "1.S5L")
            rec("S5L1 校验通过", info_s5l.grid == 17 and info_s5l.size == lut.S5L17_SIZE,
                f"{info_s5l.size} B / title={info_s5l.title!r}")
        except Exception as exc:
            rec("S5L1 校验通过", False, str(exc))
        manifest_text = (luts_root / "S5L.TXT").read_text(encoding="utf-8") if (luts_root / "S5L.TXT").is_file() else ""
        rec("生成 LUTS/S5L.TXT 清单", "1.S5L" in manifest_text, manifest_text.strip().splitlines()[-1] if manifest_text else "")

        # 7) USB 驱动状态分类（离线，仅分类函数）
        st_ready = usb_driver.classify_devices([{"Status": "OK", "Class": "USBDevice", "FriendlyName": "GX9",
                                                 "ProblemCode": 0, "Service": "WinUSB"}])
        st_missing = usb_driver.classify_devices([{"Status": "Error", "Class": "Unknown", "FriendlyName": "GX9",
                                                   "ProblemCode": 28, "Service": ""}])
        rec("USB 状态分类（ready/missing_driver）",
            st_ready.code == "ready" and st_missing.code == "missing_driver" and st_missing.can_install,
            f"{st_ready.code}/{st_missing.code}")

        # 8) 五步/六步向导文案与状态机
        session = guide.GuideSession(tmp / "guide_state.json")
        session.mark_done(1, "selftest")
        rec("向导状态机保存/加载",
            guide.GuideSession(tmp / "guide_state.json").is_done(1)
            and len(guide.FIRST_INSTALL_STEPS) == 6, "6 步")

        ok = all(s["ok"] for s in steps)
        return {"ok": ok, "steps": steps, "temp_dir": str(tmp)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest_text(report: dict) -> str:
    lines = []
    for s in report["steps"]:
        lines.append(f"[{'PASS' if s['ok'] else 'FAIL'}] {s['name']}" + (f" — {s['detail']}" if s["detail"] else ""))
    lines.append("")
    lines.append("离线自检：" + ("全部 PASS" if report["ok"] else "存在 FAIL"))
    return "\n".join(lines)
