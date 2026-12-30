# -*- coding: utf-8 -*-
"""首次安装 6 步向导与回滚指引。

原则：**危险动作永不自动化**——
  * 相机服务菜单（ROM BACKUP DSC→SD / SDALL→DSC(FORCE)）、回放键刷写固件全部由用户在相机上操作；
  * 工具只做文件准备、校验、事务写卡、检查点记录与完成判据提示；
  * 三件套 ``GX9F.TXT`` / ``GX9A.TXT`` / ``GX9U.TXT`` 是每台机身唯一校准数据：只复制到用户电脑本地固定
    磁盘的母版目录，日志只记文件名/大小/SHA-256，绝不记录内容、绝不上传、绝不使用别人的母版。
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import secrets
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from . import assets, card, policy, service, winvol
from .errors import ConfirmationError, Gx9ToolError, SafetyError
from .logutil import NullLogger, sanitize_eeprom_text, utc_stamp

__all__ = [
    "ASCII_EEPROM_HEADER",
    "FIRST_INSTALL_STEPS",
    "ROLLBACK_GUIDE",
    "GuideSession",
    "dump_structure_ok",
    "backup_eeprom_master",
    "prepare_unlocked_trio",
    "delete_trio_from_card",
    "write_boot_firmware",
    "delete_boot_firmware",
    "write_runtime_card",
    "prepare_recovery_trio",
    "prepare_official_firmware",
    "rollback_guide_text",
]

ASCII_EEPROM_HEADER = b"###### EEPROM DATA INFORMATION ######"

FIRST_INSTALL_STEPS: list[dict] = [
    {
        "id": 1,
        "title": "确认相机和电量",
        "risk": "caution",
        "tool": "显示检查清单，并记录你的确认。不会连接相机，也不会改动任何文件。",
        "user": "在相机菜单打开“设置 → 版本显示”，确认固件是 Ver. 1.5；把电池充满；"
                "最好先在相机里格式化 SD 卡，再插到电脑；模式转盘拨到 P。",
        "done": "你确认：相机是 DC-GX9 / GX7 Mark III，固件是 Ver. 1.5，电量充足。",
    },
    {
        "id": 2,
        "title": "备份相机里的原始数据",
        "risk": "caution",
        "tool": "从 SD 卡读取 GX9F.TXT、GX9A.TXT、GX9U.TXT 三个文件，检查后备份到电脑的固定位置，并记下校验值。",
        "user": "关机、插卡，模式转到 P。按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机（进入 service mode，黑屏正常）；"
                "开机后松开按键，按 MENU/SET 打开服务菜单（第一屏不是菜单），翻到扳手（设置）页最后一页（4/4）；"
                "选择 ROM BACKUP → DSC→SD；完成后关机取卡，把卡插到电脑。",
        "done": "SD 卡里有 GX9F.TXT、GX9A.TXT、GX9U.TXT 三个文件，并且已经备份到电脑。",
    },
    {
        "id": 3,
        "title": "生成解锁文件并写回 SD 卡",
        "risk": "danger",
        "tool": "用你的解锁脚本（gx9_setpolicy.py）检查原厂 GX9F.TXT，把里面 1 个字节改成解锁状态，"
                "确认无误后把 GX9F.TXT、GX9A.TXT、GX9U.TXT 三个文件写入 SD 卡（先备份，写后核对）。",
        "user": "确认电脑里的原始数据备份已经保存好，核对程序显示的目标卡和文件清单后确认写卡。",
        "done": "生成了解锁版 GX9F.TXT，三个文件都在 SD 卡里，并且写入前已经自动备份。",
    },
    {
        "id": 4,
        "title": "在相机上写回解锁状态",
        "risk": "danger",
        "tool": "这一步只给操作说明，本程序不会写相机。你在相机上写回完成后，程序可以帮你删除 SD 卡上的三个数据文件"
                "（删除前会再次确认并备份到电脑）。",
        "user": "电池满电，插卡，再按第 2 步的方法进入服务菜单；选择 ROM BACKUP → SDALL→DSC(FORCE)（不要选只校验的 SDALL→DSC(ID CHECK)），等写回完成，关机取卡。"
                "完成后回到本页确认，并删除 SD 卡上的 GX9F.TXT、GX9A.TXT、GX9U.TXT（电脑里的备份要永久保留）。",
        "done": "相机已经写回完成；SD 卡上的三个数据文件已经删除。",
    },
    {
        "id": 5,
        "title": "刷写引导固件",
        "risk": "danger",
        "tool": "检查 GX9__V15.bin 是否正确，然后写入 SD 卡。本程序不会刷写相机；你在相机上刷写完成后，"
                "程序可以帮你删除这个文件。",
        "user": "关机、电池满电、插卡；只按住回放键（▶）不放，再拨电源开关开机（刷机不是 service mode 的按键组合）；屏幕提示 Ver. 1.6 更新时点确认；"
                "等约 2 分钟，期间不要断电、关机、拔卡或按键；相机会自动重启（版本仍显示 1.5 是正常的）；"
                "之后关机取卡，删除 SD 卡上的 GX9__V15.bin。",
        "done": "相机已经完成 Ver. 1.6 更新并正常重启；SD 卡上的 GX9__V15.bin 已经删除。",
    },
    {
        "id": 6,
        "title": "写入运行程序",
        "risk": "normal",
        "tool": "把 GX9LDR.BIN、NOVAUI.BIN 以及可选的 LUT（LUTS/1..64.S5L）写入 SD 卡，"
                "同时清理旧版遗留文件；写入后自动核对，失败会自动还原。",
        "user": "插卡；拔掉电池等约 30 秒，再装回电池开机；进入取景画面约 1 秒后，长按 MENU/SET 半秒以上进入 NOVA GX9；"
                "长按 AF/AE 约 0.6 秒打开 LUT 浮窗。",
        "done": "写入结果核对通过；你确认能看到 NOVA GX9 菜单（长按 MENU/SET）或 LUT 浮窗（长按 AF/AE）。",
    },
]

ROLLBACK_GUIDE = """需要还原时，按下面的情况选择：

A. 临时停用（不写卡）
   · 拔掉 SD 卡，或者开机时按住 DISP 约 1 秒，相机就会按原厂方式启动。
   · 也可以删除或改名 SD 卡上的 GX9LDR.BIN（先备份）。

B. 还原卡内容（推荐）
   · 点“恢复到最近一次写卡前…”，程序会用电脑里的自动备份把 SD 卡还原。
   · 还原前会核对备份和 SD 卡，恢复本身也会先备份当前内容。

C. 彻底恢复原厂（需要在相机上手动操作）
   1) 在“回滚与恢复”页点“准备相机原始数据写回文件…”，用你自己的原厂备份 GX9F.TXT、GX9A.TXT、GX9U.TXT
      写入 SD 卡；绝对不能使用别人的备份。
   2) 在相机服务菜单选择 ROM BACKUP → SDALL→DSC(FORCE)，把数据写回相机；完成后删除 SD 卡上的三个 TXT 文件。
   3) 刷回松下官方 v1.5 固件：把官方 GX9__V15.bin 放到 SD 卡，按住回放键（▶）开机并确认更新；
      完成后立刻删除 SD 卡上的 GX9__V15.bin。
   4) 如果相机黑屏或反复重启：拔掉电池至少 2 分钟，把回滚文件放到 SD 卡，先插卡，
      再按住 PLAYBACK + Q.MENU 开机，进入回放模式并确认更新。

更详细的说明见 docs/operations/recovery.md（相机异常时按里面的顺序操作）。
"""

def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def dump_structure_ok(path: str | Path) -> bool:
    """只读检查文件头是否含 ROM-BACKUP 头（不解析、不输出内容）。"""
    try:
        with open(path, "rb") as fh:
            head = fh.read(160)
        return ASCII_EEPROM_HEADER in head
    except OSError:
        return False


def _find_ci(directory: Path, name: str) -> Optional[Path]:
    target = name.upper()
    try:
        for p in directory.iterdir():
            if p.is_file() and p.name.upper() == target and not card._is_reparse_path(p):
                return p
    except OSError:
        return None
    return None


def _copy_backup(src: Path, dst: Path, expected_sha: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    h = hashlib.sha256()
    try:
        with open(src, "rb") as fi, open(tmp, "wb") as fo:
            while True:
                chunk = fi.read(1 << 20)
                if not chunk:
                    break
                fo.write(chunk)
                h.update(chunk)
            fo.flush()
        if h.hexdigest() != expected_sha:
            raise Gx9ToolError(f"备份复制校验失败：{src.name}")
        tmp.replace(dst)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def backup_eeprom_master(card_root: str | Path, backup_root: str | Path, *, logger=None) -> dict:
    """把卡根三件套复制到电脑母版备份目录。只记录哈希，不读入日志内容。"""
    log = logger or NullLogger()
    root = Path(card_root)
    if not root.is_dir():
        raise SafetyError(f"读不到 SD 卡：{root}")
    broot = Path(backup_root)
    winvol.assert_local_fixed_path(broot)
    if card._is_under(root, broot):
        raise SafetyError("备份文件夹不能放在 SD 卡里，请选择电脑上的文件夹。")
    found: dict[str, Path] = {}
    missing: list[str] = []
    for name in card.EEPROM_TRIO:
        p = _find_ci(root, name)
        if p is None:
            missing.append(name)
            continue
        if p.stat().st_size <= 0:
            raise SafetyError(f"{name} 是空文件，无法备份。")
        if not dump_structure_ok(p):
            raise SafetyError(f"{name} 看起来不是相机导出的数据文件（缺少 EEPROM 文件头）。"
                              "请在相机服务菜单 ROM BACKUP → DSC→SD 重新导出。")
        found[name] = p
    if missing:
        raise SafetyError("SD 卡里缺少这些数据文件：" + "、".join(missing) +
                          "。请在相机服务菜单 ROM BACKUP → DSC→SD 重新导出，三个文件必须齐全。")

    stamp = utc_stamp()
    dest = broot / "eeprom-master" / f"{stamp}_{secrets.token_hex(2)}"
    n = 1
    while dest.exists():
        dest = broot / "eeprom-master" / f"{stamp}_{secrets.token_hex(2)}-{n}"
        n += 1
    dest.mkdir(parents=True, exist_ok=True)
    files_meta = []
    for name in card.EEPROM_TRIO:
        src = found[name]
        size = src.stat().st_size
        digest = assets.sha256_file(src)
        _copy_backup(src, dest / name, digest)
        files_meta.append({"name": name, "size": size, "sha256": digest})
    manifest = {
        "kind": "eeprom-master",
        "created_utc": _now_iso(),
        "files": files_meta,
        "warning": "这是你这台相机独有的原始数据：不要外传，也不要用别人的备份。",
    }
    (dest / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8", newline="\n")
    log.info(f"相机原始数据已备份到 {dest}（3 个文件）")
    return {
        "ok": True, "dir": str(dest), "files": files_meta,
        "message": "三个文件已经备份到电脑。这是你这台相机独有的数据，请永久保存，不要外传。",
    }


def _check_unexpected_binaries(root: Path) -> list[str]:
    allowed = {"GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN", "GX9CFG.BIN", "GX9__V15.BIN"}
    bad = []
    try:
        for p in root.iterdir():
            if p.is_file() and p.name.upper() not in allowed:
                u = p.name.upper()
                if u.endswith(".BIN") or u.endswith(".UPD"):
                    bad.append(p.name)
    except OSError:
        pass
    return sorted(bad)


def prepare_unlocked_trio(
    target: card.VolumeTarget,
    master_dir: str | Path,
    policy_script: str | Path,
    *,
    confirmed: bool,
    backup_root: str | Path,
    logger=None,
) -> dict:
    """从用户母版生成解锁版 GX9F 并把三件套事务写入卡根（步骤 3）。"""
    if confirmed is not True:
        raise ConfirmationError("写入解锁文件前需要你确认（还没有改动 SD 卡）")
    log = logger or NullLogger()
    md = Path(master_dir)
    if not md.is_dir():
        raise SafetyError(f"备份文件夹不存在：{md}")
    master: dict[str, Path] = {}
    for name in card.EEPROM_TRIO:
        p = _find_ci(md, name)
        if p is None:
            raise SafetyError(f"备份文件夹里缺少 {name}（需要你自己相机的 GX9F.TXT、GX9A.TXT、GX9U.TXT）")
        if not dump_structure_ok(p):
            raise SafetyError(f"{name} 看起来不是相机导出的数据文件，无法使用。")
        master[name] = p

    tmp = Path(tempfile.mkdtemp(prefix="gx9tool-policy-"))
    try:
        pres = policy.prepare_unlocked_gx9f(policy_script, master["GX9F.TXT"], tmp)
        if not pres.ok or pres.output_path is None:
            return {"ok": False, "stage": pres.stage, "message": pres.message,
                    "policy": pres.to_dict(), "result": None}
        writes = {
            "GX9F.TXT": Path(pres.output_path),
            "GX9A.TXT": master["GX9A.TXT"],
            "GX9U.TXT": master["GX9U.TXT"],
        }
        notes = [
            "将写入 SD 卡：解锁版 GX9F.TXT、原版 GX9A.TXT、GX9U.TXT（三个文件缺一不可）。",
            "这三个文件是你相机独有的数据，只会复制到你的 SD 卡，不要外传。",
        ]
        plan = card.build_plan(target, writes=writes, deletes=[], notes=notes)
        if plan.is_noop:
            return {"ok": True, "stage": "noop", "message": "SD 卡上已经是解锁版文件，不用再写。",
                    "policy": pres.to_dict(), "result": None, "plan": plan}
        res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=log)
        return {"ok": res.ok, "stage": res.stage, "message": res.message, "policy": pres.to_dict(),
                "result": res.to_dict(), "plan": plan, "commit": res}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def delete_trio_from_card(target: card.VolumeTarget, *, confirmed: bool, backup_root: str | Path,
                          logger=None) -> dict:
    """写回完成后删除卡根三件套（步骤 4 的清理；先备份）。"""
    if confirmed is not True:
        raise ConfirmationError("删除文件前需要你确认")
    plan = card.build_plan(target, writes={}, deletes=list(card.EEPROM_TRIO),
                           notes=["删除 SD 卡上的 GX9F.TXT、GX9A.TXT、GX9U.TXT（电脑里的备份会保留；删除前先备份）"])
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "SD 卡上没有这三个文件，不用删除。", "result": None}
    res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=logger)
    return {"ok": res.ok, "stage": res.stage, "message": res.message, "result": res.to_dict(), "commit": res}


def write_boot_firmware(target: card.VolumeTarget, bootfw_path: str | Path, *, confirmed: bool,
                        backup_root: str | Path, catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG,
                        logger=None) -> dict:
    """校验引导固件并事务写入卡根 GX9__V15.bin（步骤 5 的文件准备；绝不自动刷写）。"""
    if confirmed is not True:
        raise ConfirmationError("写入固件文件前需要你确认")
    chk = assets.check_file("GX9__V15.bin", Path(bootfw_path), catalog)
    if not chk.ok or chk.anchor is None or chk.anchor.kind != "boot":
        raise SafetyError(f"这个 GX9__V15.bin 不正确：需要用修改版引导固件（大小 102,538,240 B，"
                          f"SHA-256 以 e74d9bc9 开头）。实际：{chk.message}")
    root = target.root
    if (root / card.MARKER_NAME).exists():
        raise SafetyError(f"SD 卡上有上次没写完的标记 {card.MARKER_NAME}。请先用“恢复到最近一次写卡前”。")
    unexpected = _check_unexpected_binaries(root)
    if unexpected:
        raise SafetyError("SD 卡上还有别的固件或二进制文件：" + "、".join(unexpected) +
                          "。刷机前请先把它们移走，只保留本次要用的 GX9__V15.bin（运行程序可以第 6 步再写入）。")
    warnings = ["这是刷机文件：写卡后请按步骤在相机上完成 Ver. 1.6 更新（按住回放键 ▶ 开机，约 2 分钟），"
                "完成后立刻删除 SD 卡上的 GX9__V15.bin。本程序不会自动刷写。"]
    plan = card.build_plan(target, writes={"GX9__V15.bin": Path(bootfw_path)}, deletes=[], warnings=warnings)
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "SD 卡上的 GX9__V15.bin 已经是同一个文件，不用重写。",
                "result": None, "plan": plan}
    res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=logger)
    return {"ok": res.ok, "stage": res.stage, "message": res.message, "result": res.to_dict(),
            "commit": res, "plan": plan}


def delete_boot_firmware(target: card.VolumeTarget, *, confirmed: bool, backup_root: str | Path,
                         catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG, logger=None) -> dict:
    """刷写完成后删除卡根 GX9__V15.bin（只删已知引导固件哈希，避免误删未知文件）。"""
    if confirmed is not True:
        raise ConfirmationError("删除 GX9__V15.bin 前需要你确认")
    root = target.root
    fw = root / "GX9__V15.bin"
    if not fw.is_file():
        return {"ok": True, "stage": "noop", "message": "SD 卡上没有 GX9__V15.bin，不用删除。", "result": None}
    chk = assets.check_file("GX9__V15.bin", fw, catalog)
    if not (chk.ok and chk.anchor is not None and chk.anchor.kind == "boot"):
        raise SafetyError("SD 卡上的 GX9__V15.bin 不是已知的引导固件（SHA-256 应以 e74d9bc9 开头），为了安全没有删除，请你自己核对。")
    plan = card.build_plan(target, writes={}, deletes=["GX9__V15.bin"],
                           notes=["删除已经用完的固件文件（避免以后开机又提示更新）"])
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "卡根没有 GX9__V15.bin，无需删除", "result": None}
    res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=logger)
    return {"ok": res.ok, "stage": res.stage, "message": res.message, "result": res.to_dict(), "commit": res}


def write_runtime_card(
    target: card.VolumeTarget,
    ap: service.AssetPaths,
    *,
    confirmed: bool,
    backup_root: str | Path,
    clean_legacy: bool = True,
    include_prebaked_luts: bool = True,
    overwrite_luts: bool = False,
    allow_unknown_runtime: bool = False,
    catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG,
    logger=None,
) -> dict:
    """步骤 6 / 升级：事务写运行卡（写后读回，失败自动回滚）。"""
    if confirmed is not True:
        raise ConfirmationError("写入运行程序前需要你确认")
    plan = service.build_upgrade_plan(
        target, ap, clean_legacy=clean_legacy, include_prebaked_luts=include_prebaked_luts,
        overwrite_luts=overwrite_luts, allow_unknown_runtime=allow_unknown_runtime,
        catalog=catalog, logger=logger,
    )
    try:
        if plan.is_noop:
            return {"ok": True, "stage": "noop", "message": "SD 卡上的运行程序已经是最新，不用写入。",
                    "result": None, "plan": plan}
        res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=logger)
        return {"ok": res.ok, "stage": res.stage, "message": res.message, "result": res.to_dict(),
                "plan": plan, "commit": res}
    finally:
        service.cleanup_plan(plan)


def prepare_recovery_trio(
    target: card.VolumeTarget,
    master_dir: str | Path,
    *,
    confirmed: bool,
    backup_root: str | Path,
    policy_script: Optional[str | Path] = None,
    logger=None,
) -> dict:
    """回滚 C：把用户自己的原厂母版三件套写回卡根（供相机服务菜单 SDALL→DSC(FORCE) 写回 EEPROM）。"""
    if confirmed is not True:
        raise ConfirmationError("写入相机原始数据前需要你确认")
    md = Path(master_dir)
    if not md.is_dir():
        raise SafetyError(f"备份文件夹不存在：{md}")
    master: dict[str, Path] = {}
    for name in card.EEPROM_TRIO:
        p = _find_ci(md, name)
        if p is None:
            raise SafetyError(f"备份文件夹里缺少 {name}；恢复到原厂需要三个文件齐全。")
        if not dump_structure_ok(p):
            raise SafetyError(f"{name} 看起来不是相机导出的数据文件，不能用于恢复。")
        master[name] = p
    notes = ["写入 SD 卡的是你自己的原厂数据备份。写入后请在相机服务菜单选择 ROM BACKUP → SDALL→DSC(FORCE) 写回。"]
    if policy_script:
        loc = policy.locate_policy(policy_script, master["GX9F.TXT"])
        if loc.ok and loc.policy_value == 0:
            notes.append("已确认 GX9F.TXT 是原厂未解锁状态。")
        elif loc.ok and loc.policy_value == 1:
            raise SafetyError("这个 GX9F.TXT 是解锁版（0x01），不是原厂备份，不能用来恢复原厂。")
        else:
            raise SafetyError(f"无法确认 GX9F.TXT 是不是原厂备份（{loc.message}）；请选择解锁脚本，或者换用你自己的原厂备份。")
    manifest_p = md / "manifest.json"
    if manifest_p.is_file():
        try:
            man = json.loads(manifest_p.read_text(encoding="utf-8"))
            listed = {x["name"]: x["sha256"] for x in man.get("files", [])}
            if all(listed.get(n, "").lower() == assets.sha256_file(master[n]) for n in card.EEPROM_TRIO):
                notes.append("备份里的三个文件与当时记录的校验值一致。")
            else:
                notes.append("⚠ 这些备份文件与当时记录的校验值不一致，请确认是不是你自己改过。")
        except Exception:
            pass
    plan = card.build_plan(target, writes=master, deletes=[], notes=notes)
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "SD 卡上的文件已经和原厂备份一样，不用写入。",
                "result": None, "plan": plan}
    res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=logger)
    return {"ok": res.ok, "stage": res.stage, "message": res.message, "result": res.to_dict(),
            "plan": plan, "commit": res}


def prepare_official_firmware(
    target: card.VolumeTarget,
    official_fw_path: str | Path,
    *,
    confirmed: bool,
    backup_root: str | Path,
    catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG,
    logger=None,
) -> dict:
    """回滚 C：把官方固件 v1.5（c08354c9…）写为卡根 GX9__V15.bin（由用户在相机回放更新）。"""
    if confirmed is not True:
        raise ConfirmationError("写入官方固件前需要你确认")
    chk = assets.check_file("GX9__V15.bin", Path(official_fw_path), catalog)
    if not chk.ok or chk.anchor is None or chk.anchor.kind != "official":
        raise SafetyError(f"这个 GX9__V15.bin 不是官方 v1.5 固件（SHA-256 应以 c08354c9 开头，"
                          f"大小 102,538,240 B）。实际：{chk.message}")
    unexpected = _check_unexpected_binaries(target.root)
    if unexpected:
        raise SafetyError("SD 卡上还有别的固件或二进制文件：" + "、".join(unexpected) +
                          "。刷回官方固件前请先移走，只保留本次要用的 GX9__V15.bin。")
    warnings = ["这是用来恢复原厂的官方固件：写卡后按住回放键 ▶ 开机并确认更新，完成后立刻删除 SD 卡上的 GX9__V15.bin。"
                "恢复原厂前请先写回你自己的原厂数据备份（见 docs/operations/recovery.md）。"]
    plan = card.build_plan(target, writes={"GX9__V15.bin": Path(official_fw_path)}, deletes=[], warnings=warnings)
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "SD 卡上已经是同一个官方固件，不用重写。", "result": None}
    res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=logger)
    return {"ok": res.ok, "stage": res.stage, "message": res.message, "result": res.to_dict(), "plan": plan,
            "commit": res}


def rollback_guide_text() -> str:
    return ROLLBACK_GUIDE


class GuideSession:
    """向导进度持久化（默认在用户数据目录，不写仓库；不含任何 EEPROM 内容）。"""

    def __init__(self, state_path: Optional[str | Path] = None):
        from .logutil import default_data_dir
        self.path = Path(state_path) if state_path else default_data_dir() / "guide_state.json"
        self.state: dict = {
            "version": 1, "mode": "first_install", "current_step": 1,
            "completed": [], "checkpoints": {}, "master_dir": None,
        }
        self.load()

    def load(self) -> None:
        try:
            if self.path.is_file():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self.state.update(data)
        except Exception:
            pass

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8", newline="\n")
            tmp.replace(self.path)
        except OSError:
            pass

    def mark_done(self, step: int, note: str = "") -> None:
        if step < 1 or step > len(FIRST_INSTALL_STEPS):
            raise Gx9ToolError(f"没有第 {step} 步")
        completed = set(int(x) for x in self.state.get("completed", []))
        completed.add(step)
        self.state["completed"] = sorted(completed)
        self.state.setdefault("checkpoints", {})[str(step)] = {"done": True, "at": _now_iso(), "note": note}
        nxt = 1
        for s in range(1, len(FIRST_INSTALL_STEPS) + 1):
            if s not in completed:
                nxt = s
                break
        else:
            nxt = len(FIRST_INSTALL_STEPS) + 1
        self.state["current_step"] = nxt
        self.save()

    def unmark(self, step: int) -> None:
        completed = set(int(x) for x in self.state.get("completed", []))
        completed.discard(step)
        self.state["completed"] = sorted(completed)
        self.state.setdefault("checkpoints", {}).pop(str(step), None)
        self.state["current_step"] = step
        self.save()

    def set_value(self, key: str, value) -> None:
        self.state[key] = value
        self.save()

    def reset(self) -> None:
        self.state = {"version": 1, "mode": "first_install", "current_step": 1,
                      "completed": [], "checkpoints": {}, "master_dir": None}
        self.save()

    def is_done(self, step: int) -> bool:
        return step in set(int(x) for x in self.state.get("completed", []))
