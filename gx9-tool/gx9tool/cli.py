# -*- coding: utf-8 -*-
"""命令行入口（与 GUI 同源，共用 service/card/guide/lut/usb_driver）。

所有会写卡的子命令默认只做**只读预览**；加 ``--apply --confirm-word GX9`` 才会真正写卡。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from . import APP_NAME, APP_TITLE, TARGET_FIRMWARE, TARGET_MODEL, VERSION
from . import assets, card, guide, lut, policy, selftest, service, usb_driver, winvol
from .errors import ConfirmationError, Gx9ToolError, SafetyError
from .logutil import default_backup_root, make_logger

__all__ = ["build_parser", "main"]


def _fmt_size(n) -> str:
    if n is None:
        return "—"
    n = int(n)
    if n >= 1 << 20:
        return f"{n:,} B ({n / (1 << 20):.1f} MiB)"
    if n >= 1024:
        return f"{n:,} B ({n / 1024:.1f} KiB)"
    return f"{n:,} B"


def _out_json(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _confirm(word: Optional[str], prompt: str, required: str = "GX9") -> None:
    if word is not None:
        if word.strip().upper() != required:
            raise ConfirmationError(f"确认词不正确（需要 {required}）；SD 卡未改动")
        return
    if not sys.stdin.isatty():
        raise ConfirmationError(f"需要明确确认：请加 --confirm-word {required}（当前不是交互终端）")
    try:
        ans = input(prompt).strip()
    except EOFError as exc:
        raise ConfirmationError("未获得确认；操作已取消（SD 卡未改动）") from exc
    if ans.upper() != required:
        raise ConfirmationError(f"未输入 {required}，已取消（SD 卡未改动）")


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--log-dir", help="日志目录（默认 %%LOCALAPPDATA%%\\gx9tool\\logs）")
    p.add_argument("--quiet", action="store_true", help="不写日志文件")


def _add_asset_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--assets-dir", help="统一资产目录（GX9LDR.BIN / NOVAUI.BIN / 可选 NOVALUTS.BIN / 可选 LUTS/）")
    p.add_argument("--ldr", help="GX9LDR.BIN 路径（覆盖）")
    p.add_argument("--ui", help="NOVAUI.BIN 路径（覆盖）")
    p.add_argument("--luts", help="NOVALUTS.BIN 路径（可选；旧构建需要）")
    p.add_argument("--luts-dir", help="预烘焙 LUTS 目录（1..64.S5L，例如统一资产包的 LUTS/）")
    p.add_argument("--bootfw", help="引导固件 GX9__V15.bin 路径（首次安装步骤 5）")
    p.add_argument("--policy-script", help="gx9_setpolicy.py 路径（用户自备）")
    p.add_argument("--official-fw", help="官方固件 v1.5 路径（回滚用）")


def _ap_from_args(a) -> service.AssetPaths:
    return service.resolve_assets(
        assets_dir=getattr(a, "assets_dir", None), ldr=getattr(a, "ldr", None),
        ui=getattr(a, "ui", None), luts=getattr(a, "luts", None),
        bootfw=getattr(a, "bootfw", None), luts_dir=getattr(a, "luts_dir", None),
        policy_script=getattr(a, "policy_script", None), official_fw=getattr(a, "official_fw", None),
    )


def _print_scan(sc) -> None:
    v = sc.volume
    print(f"目标卡：{v.drive}  卷标={v.label or '(无)'}  文件系统={v.fs_type}  "
          f"容量={_fmt_size(v.total_bytes)}  剩余={_fmt_size(v.free_bytes)}  卷序列号={v.serial_text}")
    print(f"结论：{sc.headline}")
    for h in sc.hints:
        print(f"  · {h}")
    if sc.files:
        print("卡根文件：")
        for f in sc.files:
            sha = f"  sha256 {f.sha256[:16]}…" if f.sha256 else ""
            print(f"  {f.name:<16} {_fmt_size(f.size):<22}{sha}  {f.detail}")
    if sc.luts:
        print(f"LUTS/：{len(sc.luts)} 项（S5L {sc.flags.get('luts_s5l_count', 0)} 个，"
              f"清单 S5L.TXT={'有' if sc.flags.get('luts_manifest') else '无'}，.cube/.CUB {sc.flags.get('luts_cube_count', 0)} 个）")
    print("推荐动作：" + ", ".join(sc.recommended_actions or ["（无）"]))


def _print_preview(preview: dict) -> None:
    v = preview["volume"]
    print(f"目标卡：{v['drive']}  卷标={v['label'] or '(无)'}  文件系统={v['fs_type']}  "
          f"容量={_fmt_size(v['total_bytes'])}  剩余={_fmt_size(v['free_bytes'])}  卷序列号={v['serial']}")
    rows = preview["rows"]
    if not rows:
        print("计划改动：无（卡上内容已一致）")
    else:
        print(f"计划改动（{len(rows)} 项）：")
        for r in rows:
            sha = (r.get("sha256") or "")[:16]
            old = (r.get("old_sha256") or "")[:16]
            if r["operation"] == "删除":
                extra = f"（旧文件 {_fmt_size(r.get('old_size'))} / {old}…）" if old else ""
                print(f"  {r['operation']:<4} {r['rel']:<28}{extra}")
            else:
                extra = f"（替换旧文件 {_fmt_size(r.get('old_size'))} / {old}…）" if r.get("old_sha256") else ""
                print(f"  {r['operation']:<4} {r['rel']:<28}{_fmt_size(r.get('size'))}  sha256 {sha}… {extra}")
    for n in preview.get("notes", []):
        print(f"  · {n}")
    for w in preview.get("warnings", []):
        print(f"  ⚠ {w}")


def _print_result(res: card.TransactionResult) -> None:
    print(("成功：" if res.ok else "失败：") + res.message)
    if res.backup_dir:
        print(f"  电脑端备份：{res.backup_dir}")
    if res.rollback_errors:
        for e in res.rollback_errors:
            print(f"  回滚问题：{e}")


# --------------------------------------------------------------------------- 子命令


def cmd_scan(a, log) -> int:
    if not a.drive:
        drives = winvol.list_removable_drives()
        if a.json:
            _out_json({"drives": [v.public() for v in drives]})
            return 0
        if not drives:
            print("未发现可移动磁盘（D:–Z:）。请插入读卡器/确认盘符；只接受 FAT32/exFAT 可移动盘。")
            return 0
        print("可移动磁盘：")
        for v in drives:
            ok = "支持" if v.fs_supported else "文件系统不受支持"
            print(f"  {v.drive}  卷标={v.label or '(无)'}  {v.fs_type}  {_fmt_size(v.total_bytes)} "
                  f"剩余 {_fmt_size(v.free_bytes)}  序列号={v.serial_text}  [{ok}]")
        return 0
    target = service.load_card(a.drive)
    sc = scan_mod_scan(target.info)
    if a.json:
        _out_json(sc.to_dict())
    else:
        _print_scan(sc)
    return 0


def scan_mod_scan(info):
    from .scan import scan_card
    return scan_card(info)


def cmd_check(a, log) -> int:
    target = service.load_card(a.drive)
    sc = scan_mod_scan(target.info)
    ap = _ap_from_args(a)
    rep = service.verify_assets(ap)
    if a.json:
        _out_json({"scan": sc.to_dict(), "assets": {k: v for k, v in rep.items() if k not in ("checks",)}})
        return 0
    print("==== 只读体检（不写卡、不连相机） ====")
    _print_scan(sc)
    print("\n资产校验：")
    print(service.asset_report_text(rep))
    return 0


def cmd_verify_assets(a, log) -> int:
    ap = _ap_from_args(a)
    rep = service.verify_assets(ap)
    if a.json:
        _out_json({k: v for k, v in rep.items() if k != "checks"})
    else:
        print("资产校验（只读，仅记录哈希；工具不随附二进制）：")
        print(service.asset_report_text(rep))
    return 0 if rep["overall_runtime_ok"] else 1


def cmd_upgrade(a, log) -> int:
    target = service.load_card(a.drive)
    ap = _ap_from_args(a)
    plan = service.build_upgrade_plan(
        target, ap, clean_legacy=not a.keep_legacy, include_prebaked_luts=not a.no_prebaked_luts,
        overwrite_luts=a.overwrite_luts, allow_unknown_runtime=a.allow_unknown_runtime, logger=log,
    )
    try:
        preview = service.preview_plan(plan)
        if a.json and not a.apply:
            _out_json({"mode": "preview", "preview": preview})
            return 0
        if not a.json:
            print("==== 升级 / 写运行卡：预览（SD 卡未改动） ====")
            _print_preview(preview)
        if not a.apply:
            if not a.json:
                print("\n预览模式：SD 卡未改动。确认无误后加 --apply --confirm-word GX9 执行。")
            return 0
        _confirm(a.confirm_word,
                 f"\n即将写卡到 {target.info.drive}（{len(plan.actions)} 项改动，先备份、写后读回、失败自动回滚）。\n"
                 "输入 GX9 确认写卡：")
        res = service.apply_plan(plan, confirmed=True, backup_root=a.backup_root, logger=log)
        if a.json:
            _out_json({"mode": "apply", "result": res.to_dict()})
        else:
            _print_result(res)
            if res.ok:
                print("\n下一步：安全弹出 SD 卡 → 插回相机 → 拔掉电池约 30 秒再装回开机（冷启动）→ "
                      "取景约 1 秒后长按 MENU/SET ≥ 0.5 秒；长按 AF/AE ≥ 0.6 秒唤出 LUT 浮窗。")
        return 0 if res.ok else 1
    finally:
        service.cleanup_plan(plan)


def cmd_clean_legacy(a, log) -> int:
    target = service.load_card(a.drive)
    plan = service.build_clean_legacy_plan(target)
    try:
        preview = service.preview_plan(plan)
        if a.json and not a.apply:
            _out_json({"mode": "preview", "preview": preview})
            return 0
        if not a.json:
            print("==== 清理旧 navv 文件：预览（SD 卡未改动） ====")
            _print_preview(preview)
        if not a.apply:
            if not a.json:
                print("\n预览模式：SD 卡未改动。确认后加 --apply --confirm-word GX9。")
            return 0
        _confirm(a.confirm_word, f"\n即将删除 {target.info.drive} 上的旧 navv 文件（先备份）。输入 GX9 确认：")
        res = service.apply_plan(plan, confirmed=True, backup_root=a.backup_root, logger=log)
        if a.json:
            _out_json({"mode": "apply", "result": res.to_dict()})
        else:
            _print_result(res)
        return 0 if res.ok else 1
    finally:
        service.cleanup_plan(plan)


def cmd_bake_lut(a, log) -> int:
    res = lut.bake_batch(a.input, a.out, size=a.size, start=a.start)
    if a.json:
        _out_json(res.to_dict())
    else:
        print(res.message)
        for o in res.outputs:
            print(f"  {o.name:<8} {o.grid}³  {_fmt_size(o.size)}  sha256 {o.sha256[:16]}…  title={o.title!r}")
    return 0


def cmd_write_luts(a, log) -> int:
    target = service.load_card(a.drive)
    plan = service.build_lut_plan(target, cubes_dir=a.input, luts_dir=a.luts_dir, size=a.size,
                                  start=a.start, overwrite=a.overwrite, logger=log)
    try:
        preview = service.preview_plan(plan)
        if a.json and not a.apply:
            _out_json({"mode": "preview", "preview": preview})
            return 0
        if not a.json:
            print("==== 写入 LUT（S5L）：预览（SD 卡未改动） ====")
            _print_preview(preview)
        if not a.apply:
            if not a.json:
                print("\n预览模式：SD 卡未改动。确认后加 --apply --confirm-word GX9。")
            return 0
        _confirm(a.confirm_word, f"\n即将向 {target.info.drive} 写入 LUT（先备份、写后读回）。输入 GX9 确认：")
        res = service.apply_plan(plan, confirmed=True, backup_root=a.backup_root, logger=log)
        if a.json:
            _out_json({"mode": "apply", "result": res.to_dict()})
        else:
            _print_result(res)
        return 0 if res.ok else 1
    finally:
        service.cleanup_plan(plan)


def cmd_restore_last(a, log) -> int:
    target = service.load_card(a.drive)
    br = Path(a.backup_root) if a.backup_root else default_backup_root()
    bd = Path(a.backup_dir) if a.backup_dir else card.latest_backup_dir(br)
    if bd is None:
        raise Gx9ToolError(f"在 {br} 下没有找到任何写卡事务备份")
    insp = service.inspect_restore(bd, target)
    if a.json and not a.apply:
        _out_json({"mode": "preview", "inspect": insp})
        return 0
    if not a.json:
        print(f"==== 恢复最近一次写卡前状态：预览（SD 卡未改动） ====")
        print(f"备份目录：{insp['backup_dir']}（tx={insp['tx_id']}，时间 {insp['created_utc']}）")
        print(f"卷身份匹配：{'是' if insp['volume_matches'] else '否（将拒绝）'}；"
              f"未完成事务标记：{'有' if insp['marker_present'] else '无'}")
        for n in insp["notes"]:
            print(f"  · {n}")
        print(f"恢复动作（{len(insp['rows'])} 项）：")
        for r in insp["rows"]:
            sha = (r.get("sha256") or "")[:16]
            print(f"  {r['operation']:<10} {r['rel']:<28}{_fmt_size(r.get('size'))}  sha256 {sha}…")
    if not a.apply:
        if not a.json:
            print("\n预览模式：SD 卡未改动。确认后加 --apply --confirm-word GX9。")
        return 0
    if not insp["volume_matches"]:
        raise SafetyError("该备份不属于当前这张卡（卷身份不一致），拒绝恢复")
    _confirm(a.confirm_word, f"\n即将用备份 {bd.name} 还原 {target.info.drive}（先备份当前卡、写后读回）。输入 GX9 确认：")
    res = service.restore_last(target, backup_root=br, backup_dir=bd, confirmed=True, logger=log)
    if a.json:
        _out_json({"mode": "apply", "result": res.to_dict()})
    else:
        _print_result(res)
    return 0 if res.ok else 1


# ---- 首次安装向导（交互） ----


def _ask(prompt: str) -> str:
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return "q"


def _print_step(step: dict, done: bool) -> None:
    print(f"\n—— 第 {step['id']} 步 / 6：{step['title']} {'[已完成]' if done else ''} ——")
    print(f"  工具：{step['tool']}")
    print(f"  你在相机/电脑上：{step['user']}")
    print(f"  完成判据：{step['done']}")
    if step.get("risk") == "danger":
        print("  ⚠ 高风险步骤：必须由你在相机上操作，本工具不会自动刷写 EEPROM/固件。")


def _print_guide_status(session: guide.GuideSession) -> None:
    st = session.state
    print(f"首次安装向导进度（状态文件：{session.path}）")
    completed = set(st.get("completed", []))
    for s in guide.FIRST_INSTALL_STEPS:
        mark = "✔" if s["id"] in completed else " "
        print(f"  [{mark}] 第 {s['id']} 步：{s['title']}")
    print(f"  当前步骤：{st.get('current_step')}  母版目录：{st.get('master_dir') or '（未记录）'}")


def cmd_first_install(a, log) -> int:
    session = guide.GuideSession(a.state)
    if a.status:
        _print_guide_status(session)
        return 0
    if a.step:
        s = next((x for x in guide.FIRST_INSTALL_STEPS if x["id"] == a.step), None)
        if s is None:
            raise Gx9ToolError(f"没有第 {a.step} 步（共 6 步）")
        _print_step(s, session.is_done(a.step))
        return 0
    if not sys.stdin.isatty():
        raise Gx9ToolError("首次安装向导需要交互终端；非交互请用子命令（scan / upgrade / restore-last 等）或 GUI")
    if a.reset:
        session.reset()
    ap = _ap_from_args(a)
    backup_root = Path(a.backup_root) if a.backup_root else default_backup_root()
    drive = a.drive or session.state.get("drive")
    target: Optional[card.VolumeTarget] = None
    master_dir = a.master_dir or session.state.get("master_dir")
    policy_script = a.policy_script or (str(ap.policy_script) if ap.policy_script else None)

    print(f"{APP_TITLE} v{VERSION}")
    print(f"仅适用于 {TARGET_MODEL} · {TARGET_FIRMWARE}。写卡前都会备份并预览；刷写/EEPROM 写回由你在相机上完成。")
    _print_guide_status(session)

    def ensure_target() -> card.VolumeTarget:
        nonlocal target, drive
        if target is not None:
            return target
        if not drive:
            drive = input("请输入 SD 卡盘符（D:–Z:，例如 F:）：").strip()
        target = service.load_card(drive)
        session.set_value("drive", target.info.drive)
        print(f"目标卡：{target.info.drive}　卷标={target.info.label or '(无)'}　{target.info.fs_type}　"
              f"剩余={_fmt_size(target.info.free_bytes)}　序列号={target.info.serial_text}")
        return target

    step = int(session.state.get("current_step", 1))
    while step <= len(guide.FIRST_INSTALL_STEPS):
        s = guide.FIRST_INSTALL_STEPS[step - 1]
        _print_step(s, session.is_done(step))
        if s["id"] == 1:
            ans = _ask("\n完成第 1 步检查了吗？输入 y 确认，s 跳过，q 退出：")
            if ans == "q":
                return 0
            if ans == "y":
                session.mark_done(1, "用户确认：MC282 / 固件 Ver.1.5 / 电量充足")
                step += 1
            else:
                step += 1
        elif s["id"] == 2:
            ans = _ask("\n已用相机 ROM BACKUP → DSC→SD 导出三件套并插卡到电脑？输入 r 备份到电脑母版，s 跳过，q 退出：")
            if ans == "q":
                return 0
            if ans == "r":
                t = ensure_target()
                res = guide.backup_eeprom_master(t.root, backup_root, logger=log)
                print(res["message"])
                print(f"母版目录：{res['dir']}")
                master_dir = res["dir"]
                session.set_value("master_dir", master_dir)
                session.mark_done(2, master_dir)
                step += 1
            else:
                step += 1
        elif s["id"] == 3:
            if not master_dir:
                master_dir = input("请输入电脑上的母版备份目录路径：").strip()
            if not policy_script:
                policy_script = input("请输入 gx9_setpolicy.py 的路径：").strip()
            print(f"  母版目录：{master_dir}\n  policy 脚本：{policy_script}")
            ans = _ask("\n以上信息正确？输入 r 生成解锁版并写入卡根三件套（先备份），s 跳过，q 退出：")
            if ans == "q":
                return 0
            if ans == "r":
                t = ensure_target()
                _confirm(a.confirm_word,
                         f"即将向 {t.info.drive} 写入解锁版三件套（GX9F.TXT/GX9A.TXT/GX9U.TXT，先备份）。输入 GX9 确认：")
                res = guide.prepare_unlocked_trio(t, master_dir, policy_script, confirmed=True,
                                                  backup_root=backup_root, logger=log)
                print(res["message"])
                if res.get("result"):
                    _print_result(card.TransactionResult(**{**res["result"], "backup_dir": Path(res["result"]["backup_dir"]) if res["result"].get("backup_dir") else None}))
                if res["ok"]:
                    session.mark_done(3, res["message"])
                    step += 1
                else:
                    return 1
            else:
                step += 1
        elif s["id"] == 4:
            ans = _ask("\n已在相机工程菜单完成 ROM BACKUP → SD→DSC 写回？输入 y 记录完成，s 跳过，q 退出：")
            if ans == "q":
                return 0
            if ans != "y":
                step += 1
                continue
            session.mark_done(4, "用户确认相机 SD→DSC 写回完成")
            ans2 = _ask("现在删除卡根三件套吗（电脑母版永久保留）？输入 r 删除，n 稍后手动删除：")
            if ans2 == "r":
                try:
                    t = ensure_target()
                    _confirm(a.confirm_word, f"即将删除 {t.info.drive} 卡根三件套（先备份）。输入 GX9 确认：")
                    res = guide.delete_trio_from_card(t, confirmed=True, backup_root=backup_root, logger=log)
                    print(res["message"])
                except Gx9ToolError as exc:
                    print(f"未删除：{exc}（请稍后手动删除卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT）")
            else:
                print("请稍后手动删除卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT（电脑母版永久保留）。")
            step += 1
        elif s["id"] == 5:
            bootfw = a.bootfw or (str(ap.bootfw) if ap.bootfw else None)
            if not bootfw:
                bootfw = input("请输入引导固件 GX9__V15.bin（e74d9bc9…）的路径：").strip()
            print(f"  引导固件：{bootfw}")
            ans = _ask("\n输入 r 校验并写入卡根 GX9__V15.bin（不自动刷写），s 跳过，q 退出：")
            if ans == "q":
                return 0
            if ans != "r":
                step += 1
                continue
            t = ensure_target()
            _confirm(a.confirm_word, f"即将向 {t.info.drive} 写入引导固件 GX9__V15.bin（刷机文件，先备份）。输入 GX9 确认：")
            res = guide.write_boot_firmware(t, bootfw, confirmed=True, backup_root=backup_root, logger=log)
            print(res["message"])
            if not res["ok"]:
                return 1
            ans2 = _ask("\n已在相机上完成 Ver. 1.6 更新并自动重启？输入 y 记录完成，s 稍后再说：")
            if ans2 != "y":
                continue
            ans3 = _ask("现在删除卡根 GX9__V15.bin 吗？输入 r 删除，n 稍后手动删除：")
            if ans3 == "r":
                res2 = guide.delete_boot_firmware(t, confirmed=True, backup_root=backup_root, logger=log)
                print(res2["message"])
            else:
                print("请立刻手动删除卡根 GX9__V15.bin（避免以后误触发更新提示）。")
            session.mark_done(5, "用户确认 Ver.1.6 更新完成")
            step += 1
        elif s["id"] == 6:
            ans = _ask("\n输入 r 预览并写入运行卡（GX9LDR.BIN + NOVAUI.BIN 等），s 跳过，q 退出：")
            if ans == "q":
                return 0
            if ans != "r":
                step += 1
                continue
            t = ensure_target()
            plan = service.build_upgrade_plan(t, ap, clean_legacy=True, include_prebaked_luts=True,
                                              logger=log)
            try:
                _print_preview(service.preview_plan(plan))
                _confirm(a.confirm_word, f"\n即将写运行卡到 {t.info.drive}（{len(plan.actions)} 项改动）。输入 GX9 确认：")
                res = service.apply_plan(plan, confirmed=True, backup_root=backup_root, logger=log)
                _print_result(res)
                if not res.ok:
                    return 1
            finally:
                service.cleanup_plan(plan)
            session.mark_done(6, "运行卡已写入并读回校验 PASS（待冷启动验证）")
            print("\n完成！插卡 → 拔电池约 30 秒 → 装回开机 → 长按 MENU/SET ≥ 0.5 秒；长按 AF/AE ≥ 0.6 秒唤出 LUT 浮窗。")
            step += 1
    _print_guide_status(session)
    return 0


def cmd_rollback(a, log) -> int:
    action = a.action or "guide"
    if action == "guide":
        print(guide.rollback_guide_text())
        return 0
    if action == "prepare-trio":
        if not a.drive or not a.master_dir:
            raise Gx9ToolError("--action prepare-trio 需要 --drive 与 --master-dir")
        target = service.load_card(a.drive)
        _confirm(a.confirm_word, f"即将把原厂母版三件套写入 {target.info.drive} 卡根（供相机 SD→DSC 写回，先备份）。输入 GX9 确认：")
        res = guide.prepare_recovery_trio(target, a.master_dir, confirmed=True,
                                          backup_root=a.backup_root or default_backup_root(),
                                          policy_script=a.policy_script or _ap_from_args(a).policy_script,
                                          logger=log)
        print(res["message"])
        if res.get("result"):
            _print_result(card.TransactionResult(**{**res["result"], "backup_dir": Path(res["result"]["backup_dir"]) if res["result"].get("backup_dir") else None}))
        return 0 if res["ok"] else 1
    if action == "prepare-official":
        if not a.drive:
            raise Gx9ToolError("--action prepare-official 需要 --drive")
        official = a.official_fw or _ap_from_args(a).official_fw
        if not official:
            raise Gx9ToolError("请用 --official-fw 指定官方 v1.5 固件（c08354c9…）")
        target = service.load_card(a.drive)
        _confirm(a.confirm_word, f"即将把官方固件回滚包写入 {target.info.drive} 卡根 GX9__V15.bin（不自动刷写）。输入 GX9 确认：")
        res = guide.prepare_official_firmware(target, official, confirmed=True,
                                              backup_root=a.backup_root or default_backup_root(), logger=log)
        print(res["message"])
        if res.get("result"):
            _print_result(card.TransactionResult(**{**res["result"], "backup_dir": Path(res["result"]["backup_dir"]) if res["result"].get("backup_dir") else None}))
        return 0 if res["ok"] else 1
    raise Gx9ToolError(f"未知回滚动作：{action}（可选 guide / prepare-trio / prepare-official）")


def cmd_usb_status(a, log) -> int:
    st = usb_driver.detect_usb_driver()
    try:
        zc = usb_driver.find_zadig(repo_root=service.REPO_ROOT, explicit=a.zadig)
    except Gx9ToolError as exc:
        zc = None
        log.warn(str(exc))
    inf = usb_driver.find_service_inf(service.REPO_ROOT)
    out = {
        "status": st.to_dict(),
        "zadig": zc.to_dict() if zc else None,
        "service_inf": str(inf) if inf else None,
    }
    if a.json:
        _out_json(out)
        return 0
    print("==== service 模式 USB（04DA:2370）驱动状态（只读） ====")
    print(usb_driver.format_driver_status(st))
    print("\n本地 Zadig：")
    if zc:
        print(f"  {zc.path}\n  来源：{zc.source}\n  大小：{zc.size:,} B\n  SHA-256：{zc.sha256}")
    else:
        print("  未找到本地 Zadig。可放到 tools/zadig/zadig.exe（不入库）、设置 GX9TOOL_ZADIG、"
              "或用 driver-download 从你信任且已核对 SHA-256 的 https 来源下载到用户缓存。")
    if inf:
        print(f"\n本地还有 gx9service.inf：{inf}（inbox WinUSB INF；初版仅提示，不自动调用 pnputil 安装）")
    print("\n说明：本工具只读查询 PnP 驱动状态；不会向相机发送 USB 命令，不会自动安装未知驱动。")
    return 0


def cmd_driver_download(a, log) -> int:
    if a.manifest:
        sources = usb_driver.load_zadig_manifest(a.manifest)
        idx = (a.index or 1) - 1
        if idx < 0 or idx >= len(sources):
            raise Gx9ToolError(f"--index 超出范围（清单共 {len(sources)} 个来源）")
        src = sources[idx]
    else:
        if not a.url or not a.sha256:
            raise Gx9ToolError("请用 --manifest，或同时提供 --url 与 --sha256")
        src = {"url": a.url.strip(), "sha256": a.sha256.strip().lower(), "size": None, "note": ""}
    print("下载来源：")
    print(f"  URL：{src['url']}")
    print(f"  SHA-256（必须匹配）：{src['sha256']}")
    if src.get("note"):
        print(f"  说明：{src['note']}")
    print("将下载到用户缓存（不写入仓库）：" + str(Path(a.dest) if a.dest else "默认用户缓存 drivers/"))
    if not a.apply:
        print("预览模式：未下载。确认来源可信后加 --apply --confirm-word GX9。")
        return 0
    _confirm(a.confirm_word, "确认从上述 https 来源下载 Zadig 到用户缓存（SHA-256 不符会自动丢弃）？输入 GX9 确认：")
    cand = usb_driver.download_zadig(src["url"], src["sha256"], dest_dir=a.dest, confirmed=True,
                                     expected_size=src.get("size"))
    if a.json:
        _out_json(cand.to_dict())
    else:
        print(f"下载完成并通过 SHA-256 校验：{cand.path}（{cand.size:,} B）")
    return 0


def cmd_driver_install(a, log) -> int:
    st = usb_driver.detect_usb_driver()
    print("==== service 模式 USB 驱动安装编排 ====")
    print(usb_driver.format_driver_status(st))
    if st.code == "ready":
        print("驱动已就绪，无需安装。")
        return 0
    try:
        zc = usb_driver.find_zadig(repo_root=service.REPO_ROOT, explicit=a.zadig)
    except Gx9ToolError:
        zc = None
    if zc is None:
        print("\n未找到本地 Zadig。请提供 --zadig PATH，或你先手动下载并用 driver-download 校验到用户缓存。")
        print("也可按上面的手动步骤在已有 Zadig 中安装 WinUSB。")
        return 1 if a.apply else 0
    print(f"\n本地 Zadig：{zc.path}\n  来源：{zc.source}\n  大小：{zc.size:,} B\n  SHA-256：{zc.sha256}")
    for s in usb_driver.driver_steps(st, zc):
        print(f"  · {s}")
    if not a.apply:
        print("\n预览模式：未启动 Zadig。确认路径/哈希后加 --apply --confirm-word GX9。")
        return 0
    if st.code != "missing_driver":
        raise SafetyError(f"当前状态 {st.code} 不适合自动启动 Zadig 安装；请按提示手动处理")
    _confirm(a.confirm_word,
             f"\n即将启动本地 Zadig：{zc.path}\nSHA-256：{zc.sha256}\n"
             "工具不会静默安装驱动；启动后请在 Zadig 中选择 04DA:2370 → WinUSB → Install/Replace Driver。\n"
             "输入 GX9 确认启动：")
    res = usb_driver.install_driver_via_zadig(
        st, zc.path, confirmed=True, expected_sha256=a.expected_sha256,
        wait_seconds=a.wait, logger=log,
    )
    if a.json:
        _out_json(res.to_dict())
    else:
        print(("成功：" if res.ok else "未完成：") + res.message)
    return 0 if res.ok else 1


def cmd_selftest(a, log) -> int:
    rep = selftest.run_selftest()
    if a.json:
        _out_json(rep)
    else:
        print(selftest.selftest_text(rep))
    return 0 if rep["ok"] else 1


def cmd_version(a, log) -> int:
    print(f"{APP_NAME} v{VERSION} — {TARGET_MODEL} · {TARGET_FIRMWARE}")
    return 0


def cmd_gui(a, log) -> int:
    try:
        from . import gui
    except Exception as exc:  # tkinter 缺失等
        raise Gx9ToolError(f"无法加载图形界面（{exc}）；请改用命令行子命令，例如 --help") from exc
    return gui.launch_gui(log_dir=a.log_dir, quiet=a.quiet)


# --------------------------------------------------------------------------- 解析器


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="gx9_tool.py",
        description=f"{APP_NAME} v{VERSION} — DC-GX9 / GX7 Mark III (MC282) NOVA GX9 部署助手（初版）。"
                    "无子命令时启动图形界面。所有写卡命令默认只读预览，需 --apply --confirm-word GX9。",
    )
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("gui", help="启动图形界面")
    _add_common(p); p.set_defaults(func=cmd_gui)

    p = sub.add_parser("version", help="显示版本")
    _add_common(p); p.set_defaults(func=cmd_version)

    p = sub.add_parser("scan", help="只读：列出可移动盘或扫描某张卡的状态")
    p.add_argument("--drive", help="SD 卡盘符（D:–Z:）；省略则列出可移动盘")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_scan)

    p = sub.add_parser("check", help="只读体检：扫卡 + 校验资产 + 推荐路径")
    p.add_argument("--drive", required=True)
    p.add_argument("--json", action="store_true")
    _add_asset_args(p); _add_common(p); p.set_defaults(func=cmd_check)

    p = sub.add_parser("verify-assets", help="只读：按锚点表校验资产哈希")
    p.add_argument("--json", action="store_true")
    _add_asset_args(p); _add_common(p); p.set_defaults(func=cmd_verify_assets)

    p = sub.add_parser("upgrade", help="升级/写运行卡（默认只读预览；--apply 才写）")
    p.add_argument("--drive", required=True)
    p.add_argument("--keep-legacy", action="store_true", help="不清理旧 navv 文件")
    p.add_argument("--no-prebaked-luts", action="store_true", help="不写入预烘焙 LUTS 目录")
    p.add_argument("--overwrite-luts", action="store_true", help="允许覆盖卡上内容不同的 LUT 槽位")
    p.add_argument("--allow-unknown-runtime", action="store_true", help="允许写入不在锚点表内的 GX9LDR.BIN（显示实际哈希）")
    p.add_argument("--backup-root", help="电脑端备份根目录（默认用户数据目录 backups）")
    p.add_argument("--apply", action="store_true", help="真正写卡（需 --confirm-word GX9）")
    p.add_argument("--confirm-word", help="明确确认词：GX9")
    p.add_argument("--json", action="store_true")
    _add_asset_args(p); _add_common(p); p.set_defaults(func=cmd_upgrade)

    p = sub.add_parser("clean-legacy", help="清理旧 navv 文件（默认预览；--apply 才删）")
    p.add_argument("--drive", required=True)
    p.add_argument("--backup-root")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirm-word")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_clean_legacy)

    p = sub.add_parser("bake-lut", help="把 .cube 烘焙成 S5L 到本地目录（不写卡）")
    p.add_argument("--input", required=True, help=".cube 目录")
    p.add_argument("--out", required=True, help="本地输出目录")
    p.add_argument("--size", type=int, choices=(17, 33), default=17)
    p.add_argument("--start", type=int, default=None, help="起始槽位号（默认 1）")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_bake_lut)

    p = sub.add_parser("write-luts", help="烘焙/读取 LUT 并写入卡 LUTS/（默认预览；--apply 才写）")
    p.add_argument("--drive", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--input", help=".cube 目录（烘焙后写入）")
    g.add_argument("--luts-dir", help="预烘焙 LUTS 目录（1..64.S5L）")
    p.add_argument("--size", type=int, choices=(17, 33), default=17)
    p.add_argument("--start", type=int, default=None, help="起始槽位号（默认自动选第一段连续空闲槽）")
    p.add_argument("--overwrite", action="store_true", help="允许覆盖内容不同的已有槽位")
    p.add_argument("--backup-root")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirm-word")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_write_luts)

    p = sub.add_parser("restore-last", help="用最近一次/指定备份还原卡内容（默认预览；--apply 才写）")
    p.add_argument("--drive", required=True)
    p.add_argument("--backup-root")
    p.add_argument("--backup-dir", help="指定某次备份目录（默认最近一次）")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirm-word")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_restore_last)

    p = sub.add_parser("first-install", help="首次安装 6 步交互向导（只做文件准备与校验）")
    p.add_argument("--drive", help="SD 卡盘符")
    p.add_argument("--master-dir", help="电脑上的 EEPROM 母版备份目录")
    p.add_argument("--backup-root")
    p.add_argument("--state", help="向导状态文件（默认用户数据目录 guide_state.json）")
    p.add_argument("--status", action="store_true", help="只显示进度")
    p.add_argument("--step", type=int, help="只显示第 N 步详情")
    p.add_argument("--reset", action="store_true", help="重置向导进度")
    p.add_argument("--confirm-word")
    _add_asset_args(p); _add_common(p); p.set_defaults(func=cmd_first_install)

    p = sub.add_parser("rollback", help="回滚/恢复指引与文件准备（不自动刷写）")
    p.add_argument("--action", default="guide", choices=("guide", "prepare-trio", "prepare-official"))
    p.add_argument("--drive")
    p.add_argument("--master-dir")
    p.add_argument("--official-fw")
    p.add_argument("--policy-script")
    p.add_argument("--backup-root")
    p.add_argument("--confirm-word")
    _add_common(p); p.set_defaults(func=cmd_rollback)

    p = sub.add_parser("usb-status", help="只读：检测 04DA:2370 service 模式设备与 WinUSB 绑定状态")
    p.add_argument("--zadig", help="本地 Zadig 路径（可选）")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_usb_status)

    p = sub.add_parser("driver-download", help="下载 Zadig 到用户缓存（需清单/URL+SHA-256 与确认）")
    p.add_argument("--manifest", help="zadig_sources.json（https URL + SHA-256）")
    p.add_argument("--index", type=int, default=1, help="清单中的来源序号（从 1 开始）")
    p.add_argument("--url", help="https 下载地址")
    p.add_argument("--sha256", help="期望的 SHA-256（64 位十六进制）")
    p.add_argument("--dest", help="缓存目录（默认用户数据目录 drivers/）")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirm-word")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_driver_download)

    p = sub.add_parser("driver-install", help="编排：启动本地 Zadig 安装 WinUSB 并轮询状态（默认预览）")
    p.add_argument("--zadig", help="本地 zadig.exe 路径（默认自动查找）")
    p.add_argument("--expected-sha256", help="期望的 Zadig SHA-256（可选；不匹配拒绝启动）")
    p.add_argument("--wait", type=float, default=180.0, help="等待就绪秒数（默认 180）")
    p.add_argument("--apply", action="store_true", help="真正启动 Zadig（需 --confirm-word GX9）")
    p.add_argument("--confirm-word")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_driver_install)

    p = sub.add_parser("selftest", help="离线自检（假卷 + 合成资产，不碰真实 SD 卡/相机/驱动）")
    p.add_argument("--json", action="store_true")
    _add_common(p); p.set_defaults(func=cmd_selftest)

    return ap


def main(argv: Optional[list[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "cmd", None):
        args = parser.parse_args(["gui"] + (argv or []))
    log = make_logger(log_dir=getattr(args, "log_dir", None), enabled=not getattr(args, "quiet", False))
    try:
        return int(args.func(args, log) or 0)
    except ConfirmationError as exc:
        print(f"已取消：{exc}", file=sys.stderr)
        log.warn(f"已取消：{exc}")
        return 2
    except SafetyError as exc:
        print(f"安全护栏拒绝：{exc}", file=sys.stderr)
        log.error(f"安全护栏拒绝：{exc}")
        return 3
    except Gx9ToolError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        log.error(str(exc))
        return 1
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130
    finally:
        try:
            log.close()  # type: ignore[attr-defined]
        except Exception:
            pass
