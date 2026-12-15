# -*- coding: utf-8 -*-
"""只读扫描 SD 卡内容并给出推荐路径（升级 / 首次安装 / 恢复 / 清理 / 未完成事务）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import assets, card
from .winvol import VolumeInfo

__all__ = ["FileEntry", "CardScan", "scan_card"]

_EEPROM_HEADER = b"###### EEPROM DATA INFORMATION ######"
_BOOT_FW = assets.BOOT_GUIDE_FW.sha256
_OFFICIAL_FW = assets.OFFICIAL_FW.sha256


@dataclass
class FileEntry:
    name: str
    size: int
    sha256: Optional[str] = None
    role: str = "other"
    detail: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "size": self.size, "sha256": self.sha256,
                "role": self.role, "detail": self.detail}


@dataclass
class CardScan:
    volume: VolumeInfo
    files: list[FileEntry] = field(default_factory=list)
    luts: list[dict] = field(default_factory=list)
    flags: dict = field(default_factory=dict)
    primary_mode: str = "first_install"
    modes: list[str] = field(default_factory=list)
    headline: str = ""
    hints: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "volume": self.volume.public(),
            "files": [f.to_dict() for f in self.files],
            "luts": list(self.luts),
            "flags": dict(self.flags),
            "primary_mode": self.primary_mode,
            "modes": list(self.modes),
            "headline": self.headline,
            "hints": list(self.hints),
            "recommended_actions": list(self.recommended_actions),
        }


def _read_eeprom_header_ok(path: Path) -> bool:
    try:
        with open(path, "rb") as fh:
            head = fh.read(128)
        return _EEPROM_HEADER in head
    except OSError:
        return False


def scan_card(volume: VolumeInfo, catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG) -> CardScan:
    """只读扫描卡根与 ``LUTS/``；不写任何文件。"""
    root = Path(volume.root)
    if not root.is_dir():
        raise card.SafetyError(f"SD 卡根目录不可读：{root}")
    scan = CardScan(volume=volume)
    flags: dict = {
        "has_runtime": False, "runtime_known": False, "runtime_unknown": False,
        "has_ui": False, "ui_known": False, "has_novaluts": False, "novaluts_known": False,
        "has_boot_fw": False, "has_official_fw": False, "fw_unknown": False,
        "eeprom_files": [], "eeprom_complete": False,
        "legacy_files": [], "cfg_present": False,
        "marker_present": False, "stage_dir_present": False,
        "luts_dir": False, "luts_s5l_count": 0, "luts_manifest": False, "luts_cube_count": 0,
    }
    root_files: list[Path] = []
    try:
        for p in sorted(root.iterdir(), key=lambda x: x.name.upper()):
            if p.is_dir():
                if p.name.upper() == "LUTS" and not card._is_reparse_path(p):
                    flags["luts_dir"] = True
                continue
            if card._is_reparse_path(p):
                continue
            root_files.append(p)
    except OSError as exc:
        raise card.SafetyError(f"无法读取 SD 卡目录：{exc}") from exc

    upper_map = {p.name.upper(): p for p in root_files}
    known_root = ({n.upper() for n in card.ROOT_WRITABLE} | {n.upper() for n in card.LEGACY_CLEANUP}
                  | {n.upper() for n in card.EEPROM_TRIO} | {n.upper() for n in card.PRESERVED})

    for p in root_files:
        u = p.name.upper()
        size = p.stat().st_size if p.exists() else 0
        if u in known_root:
            entry = FileEntry(name=p.name, size=size)
        else:
            entry = FileEntry(name=p.name, size=size, role="other", detail="其他文件（本工具不改动）")
            # 未知 .bin/.upd 只列名，不计算哈希（可能是用户照片/其他文件）
            if u.endswith(".BIN") or u.endswith(".UPD"):
                entry.detail = "未识别的固件/二进制文件（本工具不会修改；刷机前请确认卡根只放需要的固件包）"
            scan.files.append(entry)
            continue

        if u == "GX9LDR.BIN":
            chk = assets.check_file("GX9LDR.BIN", p, catalog)
            entry.sha256 = chk.sha256
            entry.role = "runtime"
            flags["has_runtime"] = True
            if chk.ok and chk.anchor is not None:
                flags["runtime_known"] = True
                entry.detail = f"已知构建：{chk.anchor.label}" + ("" if chk.anchor.verified_hw else "（未上机）")
            else:
                flags["runtime_unknown"] = True
                entry.detail = "未知构建（不在锚点表内）：写入需显式确认"
        elif u == "NOVAUI.BIN":
            chk = assets.check_file("NOVAUI.BIN", p, catalog)
            entry.sha256 = chk.sha256
            entry.role = "ui"
            flags["has_ui"] = True
            flags["ui_known"] = chk.ok
            entry.detail = chk.message
        elif u == "NOVALUTS.BIN":
            chk = assets.check_file("NOVALUTS.BIN", p, catalog)
            entry.sha256 = chk.sha256
            entry.role = "luts"
            flags["has_novaluts"] = True
            flags["novaluts_known"] = chk.ok
            entry.detail = chk.message
        elif u == "GX9__V15.BIN":
            chk = assets.check_file("GX9__V15.bin", p, catalog)
            entry.sha256 = chk.sha256
            entry.role = "firmware"
            if chk.ok and chk.anchor is not None and chk.anchor.kind == "boot":
                flags["has_boot_fw"] = True
                entry.detail = "修改版引导固件 GX9__V15.bin（Ver 1.6）：刷写完成后必须删除"
            elif chk.ok and chk.anchor is not None and chk.anchor.kind == "official":
                flags["has_official_fw"] = True
                entry.detail = "官方固件 v1.5 回滚包：仅彻底回滚原厂时使用，刷写完成后必须删除"
            else:
                flags["fw_unknown"] = True
                entry.detail = "未知固件包（哈希不在锚点表）：请勿用于刷机"
        elif u in card.EEPROM_TRIO:
            entry.role = "eeprom"
            entry.detail = "本机 EEPROM 备份（每台机身唯一校准数据，绝不能外传/不要用别人的）"
            if not _read_eeprom_header_ok(p):
                entry.detail += "；⚠ 未识别到 EEPROM 头"
            flags["eeprom_files"].append(u)
        elif u in card.LEGACY_CLEANUP:
            entry.role = "legacy"
            entry.detail = "旧 navv 路线残留，升级时需要清理（先备份）"
            flags["legacy_files"].append(u)
        elif u == "GX9CFG.BIN":
            entry.role = "config"
            entry.detail = "相机运行时配置：升级时保留，不删除"
            flags["cfg_present"] = True
        elif u == card.MARKER_NAME:
            entry.role = "marker"
            entry.detail = "未完成的写卡事务标记（建议先恢复）"
            flags["marker_present"] = True
        scan.files.append(entry)

    flags["eeprom_files"] = sorted(flags["eeprom_files"])
    flags["eeprom_complete"] = all(n in flags["eeprom_files"] for n in card.EEPROM_TRIO)
    flags["legacy_files"] = sorted(flags["legacy_files"])
    if (root / card.MARKER_NAME).exists():
        flags["marker_present"] = True
    if (root / card.STAGE_DIR_NAME).is_dir():
        flags["stage_dir_present"] = True

    # LUTS 目录
    luts_dir = root / "LUTS"
    if luts_dir.is_dir() and not card._is_reparse_path(luts_dir):
        try:
            entries = sorted(luts_dir.iterdir(), key=lambda x: x.name.upper())
        except OSError:
            entries = []
        for p in entries:
            if card._is_reparse_path(p) or not p.is_file():
                continue
            u = p.name.upper()
            if card.LUTS_NAME_RE.match(u):
                slot = int(u.split(".", 1)[0])
                title = ""
                try:
                    with open(p, "rb") as fh:
                        head = fh.read(64)
                    if len(head) >= 64:
                        t = head[16:40].split(b"\x00", 1)[0]
                        title = t.decode("utf-8", errors="replace")
                except OSError:
                    pass
                scan.luts.append({"name": p.name, "slot": slot, "size": p.stat().st_size, "title": title})
                flags["luts_s5l_count"] += 1
            elif u == "S5L.TXT":
                flags["luts_manifest"] = True
            elif u.endswith(".CUB") or u.endswith(".CUBE"):
                scan.luts.append({"name": p.name, "slot": None, "size": p.stat().st_size, "title": ""})
                flags["luts_cube_count"] += 1
    scan.flags = flags

    hints = scan.hints
    modes: list[str] = []
    actions: list[str] = []

    runtime_entry = next((f for f in scan.files if f.role == "runtime"), None)
    runtime_anchor = None
    if runtime_entry is not None:
        chk = assets.check_file("GX9LDR.BIN", root / runtime_entry.name, catalog)
        runtime_anchor = chk.anchor

    if flags["marker_present"]:
        scan.primary_mode = "unfinished_transaction"
        scan.headline = "检测到未完成的写卡事务（卡根 GX9TOOL.TMP）：卡内容可能不完整"
        hints.append("请使用“恢复到最近一次写卡前”（restore-last）从电脑端备份还原，或先人工核对备份目录。")
        hints.append("不要在未恢复前把卡插回相机。")
        modes.extend(["unfinished_transaction", "recovery"])
        actions.append("restore-last")
    elif flags["eeprom_files"]:
        scan.primary_mode = "eeprom_step"
        if flags["eeprom_complete"]:
            scan.headline = "EEPROM 步骤卡：GX9F.TXT / GX9A.TXT / GX9U.TXT 三件套齐全"
            hints.append("这是工程菜单 ROM BACKUP 备份/写回用卡：三件套含本机唯一校准数据，绝不能外传或使用别人的。")
            hints.append("写回（SD→DSC）后请删除卡根三件套；电脑端母版永久保留。")
            modes.extend(["eeprom_step", "recovery"])
        else:
            missing = [n for n in card.EEPROM_TRIO if n not in flags["eeprom_files"]]
            scan.headline = "EEPROM 步骤卡：三件套不完整（缺少 " + "、".join(missing) + "）"
            hints.append("缺少：" + "、".join(missing) +
                         "。ROM BACKUP → SD→DSC 需要三件套齐全，否则相机会提示“读取错误请检查此卡”。")
            modes.extend(["eeprom_step", "recovery"])
    elif flags["has_boot_fw"] or flags["has_official_fw"] or flags["fw_unknown"]:
        scan.primary_mode = "firmware_residue"
        if flags["has_boot_fw"]:
            scan.headline = "卡根残留修改版引导固件 GX9__V15.bin（Ver 1.6，哈希 e74d9bc9…）"
            hints.append("刷写（回放键 ▶ 开机，确认 Ver 1.6 更新）完成后必须立刻删除卡根 GX9__V15.bin，避免以后误触发更新。")
            modes.extend(["firmware_residue", "first_install", "recovery"])
        elif flags["has_official_fw"]:
            scan.headline = "卡根是官方固件 v1.5（c08354c9…）回滚包"
            hints.append("仅用于彻底回滚原厂（先写回自己的原厂 EEPROM 母版）；刷写完成后必须删除卡根 GX9__V15.bin。")
            modes.extend(["firmware_residue", "recovery"])
        else:
            scan.headline = "卡根有未知固件包 GX9__V15.bin（哈希不在锚点表内）"
            hints.append("请勿用于刷机！请核对哈希并移走该文件（官方 v1.5 为 c08354c9…，引导固件为 e74d9bc9…）。")
            modes.extend(["firmware_residue"])
        actions.append("remove_firmware_residue")
    elif flags["has_runtime"]:
        if flags["runtime_known"]:
            scan.primary_mode = "upgrade"
            scan.headline = "已检测到 NOVA GX9 运行时：推荐“升级 / 更新卡文件”（约 30 秒 + 拔电池冷启动）"
            hints.append("升级不需要重新刷机；写入前会自动备份卡上现有文件，写后读回校验，失败自动回滚。")
            modes.extend(["upgrade"])
            actions.append("upgrade")
        else:
            scan.primary_mode = "unknown_runtime"
            scan.headline = "检测到未知的 GX9LDR.BIN 构建（不在已知哈希锚点表内）"
            hints.append("已显示实际 SHA-256；写入未知构建需要额外二次确认。若这是你从源码构建的版本，可继续升级。")
            modes.extend(["upgrade_unknown"])
            actions.append("upgrade")
    elif flags["has_ui"] or flags["has_novaluts"] or flags["luts_s5l_count"] or flags["luts_cube_count"]:
        scan.primary_mode = "first_install"
        scan.headline = "未检测到 GX9LDR.BIN：若机身从未安装过请走首次安装向导；已解锁机身可直接写运行卡"
        hints.append("首次安装需要先在相机工程菜单备份 EEPROM、解锁 policy 并刷写一次引导固件（见向导 6 步）。")
        modes.extend(["first_install", "write_runtime"])
        actions.extend(["write_runtime", "first_install_guide"])
    else:
        scan.primary_mode = "first_install"
        scan.headline = "空卡或未检测到 NOVA 文件：首次安装请走 6 步向导（备份 EEPROM → 解锁 policy → 写回 → 刷引导固件 → 写运行卡）"
        hints.append("仅适用于 DC-GX9 / GX7 Mark III（MC282）官方固件 v1.5（0x0151）。")
        modes.extend(["first_install"])
        actions.append("first_install_guide")

    if flags["legacy_files"]:
        hints.append("检测到旧 navv 残留文件：" + "、".join(flags["legacy_files"]) +
                     "；升级时可一并清理（会先备份）。GX9CFG.BIN 保留。")
        modes.append("clean_legacy")
        actions.append("clean_legacy")
    if scan.primary_mode != "unfinished_transaction":
        if runtime_anchor is not None:
            if runtime_anchor.requires_novaluts and not flags["has_novaluts"]:
                hints.append(f"⚠ 当前 GX9LDR.BIN（{runtime_anchor.label}）需要卡根 NOVALUTS.BIN，但卡上没有；请一并写入。")
            if (not runtime_anchor.requires_novaluts) and flags["has_runtime"]:
                if flags["luts_s5l_count"] == 0:
                    hints.append("统一 S5L 模型：卡上尚无 LUTS/*.S5L；自带 56 条与自定义 LUT 都以 S5L 文件放卡"
                                 "（可从统一资产包的 LUTS/ 目录写入）。")
                if not flags["has_ui"]:
                    hints.append("⚠ 卡根缺少 NOVAUI.BIN（UI 资源）；运行时需要它。")
        if flags["has_runtime"] and not flags["has_ui"]:
            if not any("NOVAUI.BIN" in h for h in hints):
                hints.append("⚠ 卡根缺少 NOVAUI.BIN（UI 资源）；运行时需要它。")
    if flags["stage_dir_present"] and not flags["marker_present"]:
        hints.append("检测到遗留的暂存目录 GX9TMP（上次事务未清理完毕）；下次写卡会自动清理。")
    if volume.fs_supported is False:
        hints.append(f"⚠ 文件系统 {volume.fs_type} 不受支持（仅 FAT32/exFAT）；建议先在相机内格式化。")

    scan.modes = list(dict.fromkeys(modes))
    scan.recommended_actions = list(dict.fromkeys(actions))
    return scan
