# -*- coding: utf-8 -*-
"""首次安装 6 步向导与回滚指引。

原则：**危险动作永不自动化**——
  * 相机工程菜单（ROM BACKUP DSC→SD / SD→DSC）、回放键刷写固件全部由用户在相机上操作；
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
        "title": "核对机身、固件版本与电量",
        "risk": "caution",
        "tool": "显示检查清单并记录你的确认（不连接相机、不改任何东西）。",
        "user": "相机菜单 设置 → 版本显示：确认官方固件严格为 Ver. 1.5；电池满电（3 格）；"
                "建议先在相机内格式化 SD 卡，再把卡插到电脑读卡器；模式转盘拨到 P。",
        "done": "你确认：机型 DC-GX9 / GX7 Mark III（MC282），官方固件 Ver. 1.5（0x0151），电量充足。",
    },
    {
        "id": 2,
        "title": "备份原厂 EEPROM（DSC→SD）",
        "risk": "caution",
        "tool": "从 SD 卡根读取 GX9F.TXT / GX9A.TXT / GX9U.TXT 三件套，校验结构后复制到电脑"
                "本地固定磁盘的“母版备份”目录（永久保存，记录 SHA-256）。",
        "user": "关机，插卡，P 模式；同时按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，拨电源开关开机；"
                "开机后松开，立即同时按 AF/AE LOCK + MENU/SET + 左方向键 进工程菜单；"
                "选择 ROM BACKUP → DSC→SD；完成后关机取卡，插读卡器到电脑。",
        "done": "卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT 三件套齐全；工具已复制到电脑母版备份并记录 SHA-256。",
    },
    {
        "id": 3,
        "title": "生成解锁版 GX9F.TXT 并写入卡根三件套",
        "risk": "danger",
        "tool": "调用你提供的 policy 解锁脚本：校验原厂母版（policy 0x0000）→ 生成解锁版候选 "
                "GX9F_policy1.txt（policy 0x0001，只改 1 字节）→ 验证；然后事务写卡："
                "解锁版 GX9F.TXT + 原版 GX9A.TXT + 原版 GX9U.TXT 三件套（缺一会报“读取错误请检查此卡”）。",
        "user": "确认电脑上的永久母版已安全保存；核对工具显示的目标卡与三件套清单后确认写卡。",
        "done": "解锁版 policy byte = 0x01；卡根三件套齐全（写前已自动备份卡上原文件）。",
    },
    {
        "id": 4,
        "title": "写回 policy（SD→DSC，仅需一次）",
        "risk": "danger",
        "tool": "只给步骤与判据，不代刷、不写 EEPROM。你确认相机写回完成后，工具可代删卡根三件套"
                "（需再次确认；删除前会先备份到电脑）。",
        "user": "满电插卡，再按第 2 步的方法进入工程菜单；选择 ROM BACKUP → SD→DSC，等待写回完成，关机取卡。"
                "完成后在工具里确认“写回完成”，并删除卡根三件套（电脑母版永久保留）。",
        "done": "相机写回完成；卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT 已删除。",
    },
    {
        "id": 5,
        "title": "刷写修改版引导固件 GX9__V15.bin（Ver 1.6）",
        "risk": "danger",
        "tool": "校验引导固件 GX9__V15.bin（必须 e74d9bc9…，102,538,240 B）并事务写卡到卡根；"
                "你确认相机刷写完成后，工具可代删卡根 GX9__V15.bin。本工具绝不自动刷写。",
        "user": "关机、满电插卡：按住回放键（▶）不放，再拨电源开关开机；屏幕提示 Ver. 1.6 更新 → 确认；"
                "等约 2 分钟（禁止断电/关机/拔卡/按键），完成后自动重启（菜单版本显示仍是 1.5，正常）；"
                "关机取卡，立刻删除卡根 GX9__V15.bin。",
        "done": "相机更新完成并重启；卡根 GX9__V15.bin 已删除。",
    },
    {
        "id": 6,
        "title": "写入运行卡文件并冷启动",
        "risk": "normal",
        "tool": "事务写入运行卡：GX9LDR.BIN + NOVAUI.BIN（旧构建另需 NOVALUTS.BIN；可选预烘焙 LUTS/）"
                "+ 清理旧 navv 文件；写后读回校验，失败自动回滚。",
        "user": "插卡；拔掉电池等约 30 秒再装回电池开机（冷启动）；取景约 1 秒后长按 MENU/SET ≥ 0.5 秒进入 "
                "NOVA GX9；需要 LUT 浮窗时长按 AF/AE ≥ 0.6 秒。",
        "done": "读回校验 PASS；你确认看到 NOVA GX9 菜单（长按 MENU/SET）或 LUT 浮窗（长按 AF/AE）。",
    },
]

ROLLBACK_GUIDE = """回滚 / 恢复原厂（按影响范围分级）：

A. 临时停用（不写卡）
   · 拔掉 SD 卡，或开机时按住 DISP 1 秒跳过本次加载；相机按原厂方式启动。
   · 也可删除/改名卡根 GX9LDR.BIN（先备份）。

B. 还原卡内容（推荐先用工具）
   · 用“恢复到最近一次写卡前”（电脑端备份 + 事务读回校验）还原最近一次写卡；
   · 或把电脑里 _backups 的对应备份目录内容手工复制回卡根（GX9CFG.BIN 与 LUTS/ 保留）。

C. 彻底恢复原厂（需相机操作；工具只准备文件与校验，不代刷）
   1) 把电脑里永久保存的【你自己的原厂母版】GX9F.TXT + GX9A.TXT + GX9U.TXT 写回卡根
      （工具可用母版备份准备三件套；绝不能用别人的 EEPROM 备份）。
   2) 相机工程菜单 ROM BACKUP → SD→DSC 写回 EEPROM；完成后删除卡根三件套。
   3) 刷回松下官方 v1.5 固件（官方包 c08354c9…，命名 GX9__V15.bin，按住回放键 ▶ 开机确认更新）；
      完成后立刻删除卡根 GX9__V15.bin。
   4) 若相机异常/黑屏：拔电池 ≥2 分钟 → 卡根放回滚包 → 先插卡 → 按住 PLAYBACK + Q.MENU 上电 →
      进回放模式 → 更新确认（事故态三键不可靠）。

详细决策树与只读核对清单：docs/operations/rescue.md、docs/operations/flash.md、docs/operations/nova-gx9-migration.md。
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
        raise SafetyError(f"SD 卡根目录不可读：{root}")
    broot = Path(backup_root)
    winvol.assert_local_fixed_path(broot)
    if card._is_under(root, broot):
        raise SafetyError("母版备份目录不能放在 SD 卡内，请选电脑本地固定磁盘上的目录")
    found: dict[str, Path] = {}
    missing: list[str] = []
    for name in card.EEPROM_TRIO:
        p = _find_ci(root, name)
        if p is None:
            missing.append(name)
            continue
        if p.stat().st_size <= 0:
            raise SafetyError(f"{name} 是空文件，不能作为 EEPROM 母版备份")
        if not dump_structure_ok(p):
            raise SafetyError(f"{name} 未识别到 EEPROM 备份头（###### EEPROM DATA INFORMATION ######），"
                              "请确认是相机工程菜单 ROM BACKUP → DSC→SD 生成的文件")
        found[name] = p
    if missing:
        raise SafetyError("卡根缺少 EEPROM 三件套：" + "、".join(missing) +
                          "；请在相机工程菜单 ROM BACKUP → DSC→SD 重新导出（三件套必须齐全）")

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
        "warning": "本机 EEPROM 母版（每台机身唯一校准数据）：绝不能外传，绝不能用别人的备份。",
    }
    (dest / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8", newline="\n")
    log.info(f"EEPROM 母版已备份到 {dest}（3 个文件，仅记录哈希）")
    return {
        "ok": True, "dir": str(dest), "files": files_meta,
        "message": "三件套已复制到电脑母版备份目录。这是你的相机唯一校准数据：请永久保存，不要外传。",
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
        raise ConfirmationError("写入解锁版三件套需要用户明确确认（未确认，SD 卡未改动）")
    log = logger or NullLogger()
    md = Path(master_dir)
    if not md.is_dir():
        raise SafetyError(f"母版备份目录不存在：{md}")
    master: dict[str, Path] = {}
    for name in card.EEPROM_TRIO:
        p = _find_ci(md, name)
        if p is None:
            raise SafetyError(f"母版备份目录缺少 {name}（需要你自己的 GX9F.TXT / GX9A.TXT / GX9U.TXT）")
        if not dump_structure_ok(p):
            raise SafetyError(f"母版 {name} 未识别到 EEPROM 备份头，拒绝使用")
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
            "写入卡根三件套：GX9F.TXT（解锁版 policy 0x0001）+ 原版 GX9A.TXT + 原版 GX9U.TXT（缺一会报“读取错误请检查此卡”）",
            "三件套是本机唯一校准数据：只在你的电脑与卡之间传输，不要外传。",
        ]
        plan = card.build_plan(target, writes=writes, deletes=[], notes=notes)
        if plan.is_noop:
            return {"ok": True, "stage": "noop", "message": "卡根三件套已是解锁版，无需改写",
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
        raise ConfirmationError("删除卡根三件套需要用户明确确认")
    plan = card.build_plan(target, writes={}, deletes=list(card.EEPROM_TRIO),
                           notes=["删除卡根 EEPROM 三件套（电脑母版永久保留；删除前会先备份到电脑）"])
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "卡根没有三件套，无需删除", "result": None}
    res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=logger)
    return {"ok": res.ok, "stage": res.stage, "message": res.message, "result": res.to_dict(), "commit": res}


def write_boot_firmware(target: card.VolumeTarget, bootfw_path: str | Path, *, confirmed: bool,
                        backup_root: str | Path, catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG,
                        logger=None) -> dict:
    """校验引导固件并事务写入卡根 GX9__V15.bin（步骤 5 的文件准备；绝不自动刷写）。"""
    if confirmed is not True:
        raise ConfirmationError("写入 GX9__V15.bin 需要用户明确确认")
    chk = assets.check_file("GX9__V15.bin", Path(bootfw_path), catalog)
    if not chk.ok or chk.anchor is None or chk.anchor.kind != "boot":
        raise SafetyError(f"引导固件校验失败：必须是修改版引导固件 GX9__V15.bin（e74d9bc9…，102,538,240 B）。"
                          f"实际：{chk.message}")
    root = target.root
    if (root / card.MARKER_NAME).exists():
        raise SafetyError(f"卡根存在未完成的写卡事务标记 {card.MARKER_NAME}；请先用 restore-last 恢复")
    unexpected = _check_unexpected_binaries(root)
    if unexpected:
        raise SafetyError("卡根存在其它固件/二进制文件：" + "、".join(unexpected) +
                          "；刷机前请先移走，只保留本次需要的 GX9__V15.bin（运行卡文件可之后第 6 步再写）")
    warnings = ["这是刷机文件：写卡后请在相机上按步骤操作（按住回放键 ▶ 开机，确认 Ver. 1.6 更新，约 2 分钟），"
                "刷写完成后立刻删除卡根 GX9__V15.bin。本工具不会自动刷写。"]
    plan = card.build_plan(target, writes={"GX9__V15.bin": Path(bootfw_path)}, deletes=[], warnings=warnings)
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "卡根 GX9__V15.bin 已是同一引导固件，无需重写",
                "result": None, "plan": plan}
    res = card.commit(plan, backup_root=Path(backup_root), confirmed=True, logger=logger)
    return {"ok": res.ok, "stage": res.stage, "message": res.message, "result": res.to_dict(),
            "commit": res, "plan": plan}


def delete_boot_firmware(target: card.VolumeTarget, *, confirmed: bool, backup_root: str | Path,
                         catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG, logger=None) -> dict:
    """刷写完成后删除卡根 GX9__V15.bin（只删已知引导固件哈希，避免误删未知文件）。"""
    if confirmed is not True:
        raise ConfirmationError("删除卡根 GX9__V15.bin 需要用户明确确认")
    root = target.root
    fw = root / "GX9__V15.bin"
    if not fw.is_file():
        return {"ok": True, "stage": "noop", "message": "卡根没有 GX9__V15.bin，无需删除", "result": None}
    chk = assets.check_file("GX9__V15.bin", fw, catalog)
    if not (chk.ok and chk.anchor is not None and chk.anchor.kind == "boot"):
        raise SafetyError("卡根 GX9__V15.bin 不是已知的引导固件（e74d9bc9…），为安全起见未删除；请人工核对")
    plan = card.build_plan(target, writes={}, deletes=["GX9__V15.bin"],
                           notes=["删除刷写完成的引导固件包（避免以后误触发更新提示）"])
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
        raise ConfirmationError("写入运行卡需要用户明确确认")
    plan = service.build_upgrade_plan(
        target, ap, clean_legacy=clean_legacy, include_prebaked_luts=include_prebaked_luts,
        overwrite_luts=overwrite_luts, allow_unknown_runtime=allow_unknown_runtime,
        catalog=catalog, logger=logger,
    )
    try:
        if plan.is_noop:
            return {"ok": True, "stage": "noop", "message": "卡上运行文件已是最新，无需写入",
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
    """回滚 C：把用户自己的原厂母版三件套写回卡根（供相机 SD→DSC 写回 EEPROM）。"""
    if confirmed is not True:
        raise ConfirmationError("准备原厂 EEPROM 写回三件套需要用户明确确认")
    md = Path(master_dir)
    if not md.is_dir():
        raise SafetyError(f"母版目录不存在：{md}")
    master: dict[str, Path] = {}
    for name in card.EEPROM_TRIO:
        p = _find_ci(md, name)
        if p is None:
            raise SafetyError(f"母版目录缺少 {name}；写回原厂需要三件套齐全")
        if not dump_structure_ok(p):
            raise SafetyError(f"{name} 未识别到 EEPROM 备份头，拒绝写入")
        master[name] = p
    notes = ["原厂 EEPROM 写回三件套（必须是你自己的原厂母版；写回后在相机工程菜单 ROM BACKUP → SD→DSC 执行）"]
    if policy_script:
        loc = policy.locate_policy(policy_script, master["GX9F.TXT"])
        if loc.ok and loc.policy_value == 0:
            notes.append("已核对 GX9F.TXT policy byte = 0x00（原厂状态）")
        elif loc.ok and loc.policy_value == 1:
            raise SafetyError("该 GX9F.TXT 的 policy 已是 0x01（解锁版），不是原厂母版；拒绝用于恢复原厂")
        else:
            raise SafetyError(f"无法核对 GX9F.TXT 的 policy（{loc.message}）；请提供 policy 脚本或改用正确的原厂母版")
    manifest_p = md / "manifest.json"
    if manifest_p.is_file():
        try:
            man = json.loads(manifest_p.read_text(encoding="utf-8"))
            listed = {x["name"]: x["sha256"] for x in man.get("files", [])}
            if all(listed.get(n, "").lower() == assets.sha256_file(master[n]) for n in card.EEPROM_TRIO):
                notes.append("母版三件套与本工具登记的 eeprom-master 清单哈希一致")
            else:
                notes.append("⚠ 母版文件与同目录 manifest.json 记录不一致；请确认是否你自己修改过")
        except Exception:
            pass
    plan = card.build_plan(target, writes=master, deletes=[], notes=notes)
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "卡根三件套已与原厂母版一致，无需写入",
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
        raise ConfirmationError("准备官方固件回滚包需要用户明确确认")
    chk = assets.check_file("GX9__V15.bin", Path(official_fw_path), catalog)
    if not chk.ok or chk.anchor is None or chk.anchor.kind != "official":
        raise SafetyError("官方固件校验失败：必须是官方 v1.5 包 GX9__V15.bin（c08354c9…，102,538,240 B）。"
                          f"实际：{chk.message}")
    unexpected = _check_unexpected_binaries(target.root)
    if unexpected:
        raise SafetyError("卡根存在其它固件/二进制文件：" + "、".join(unexpected) +
                          "；回滚刷写前请先移走，只保留本次需要的 GX9__V15.bin")
    warnings = ["这是回滚官方固件用的固件包：写卡后按住回放键 ▶ 开机确认更新；刷完立刻删除卡根 GX9__V15.bin。"
                "彻底恢复原厂请先完成原厂 EEPROM 母版写回（见 docs/operations/rescue.md）。"]
    plan = card.build_plan(target, writes={"GX9__V15.bin": Path(official_fw_path)}, deletes=[], warnings=warnings)
    if plan.is_noop:
        return {"ok": True, "stage": "noop", "message": "卡根已是同一官方固件，无需重写", "result": None}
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
            raise Gx9ToolError(f"步骤号不合法：{step}")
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
