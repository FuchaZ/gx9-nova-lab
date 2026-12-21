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
            entry = FileEntry(name=p.name, size=size, role="other", detail="其他文件（程序不会改动）")
            # 未知 .bin/.upd 只列名，不计算哈希（可能是用户照片/其他文件）
            if u.endswith(".BIN") or u.endswith(".UPD"):
                entry.detail = "认不出的二进制文件（程序不会改动；刷机前请确认 SD 卡只放需要的文件）"
            scan.files.append(entry)
            continue

        if u == "GX9LDR.BIN":
            chk = assets.check_file("GX9LDR.BIN", p, catalog)
            entry.sha256 = chk.sha256
            entry.role = "runtime"
            flags["has_runtime"] = True
            if chk.ok and chk.anchor is not None:
                flags["runtime_known"] = True
                entry.detail = f"已安装：{chk.anchor.label}"
            else:
                flags["runtime_unknown"] = True
                entry.detail = "认不出的版本（不在已知列表里），写入前需要再确认"
        elif u == "NOVAUI.BIN":
            chk = assets.check_file("NOVAUI.BIN", p, catalog)
            entry.sha256 = chk.sha256
            entry.role = "ui"
            flags["has_ui"] = True
            flags["ui_known"] = chk.ok
            entry.detail = "已核对" if chk.ok else ("不是已知版本" if chk.status == "unknown" else chk.message)
        elif u == "NOVALUTS.BIN":
            chk = assets.check_file("NOVALUTS.BIN", p, catalog)
            entry.sha256 = chk.sha256
            entry.role = "luts"
            flags["has_novaluts"] = True
            flags["novaluts_known"] = chk.ok
            entry.detail = "已核对" if chk.ok else ("不是已知版本" if chk.status == "unknown" else chk.message)
        elif u == "GX9__V15.BIN":
            chk = assets.check_file("GX9__V15.bin", p, catalog)
            entry.sha256 = chk.sha256
            entry.role = "firmware"
            if chk.ok and chk.anchor is not None and chk.anchor.kind == "boot":
                flags["has_boot_fw"] = True
                entry.detail = "引导固件 GX9__V15.bin（Ver. 1.6）：用完要删除"
            elif chk.ok and chk.anchor is not None and chk.anchor.kind == "official":
                flags["has_official_fw"] = True
                entry.detail = "官方固件 v1.5：只在恢复原厂时使用，用完要删除"
            else:
                flags["fw_unknown"] = True
                entry.detail = "认不出的固件文件：请不要用它刷机"
        elif u in card.EEPROM_TRIO:
            entry.role = "eeprom"
            entry.detail = "相机原始数据备份（你这台相机独有，不要外传，也不要用别人的）"
            if not _read_eeprom_header_ok(p):
                entry.detail += "；⚠ 文件头不对"
            flags["eeprom_files"].append(u)
        elif u in card.LEGACY_CLEANUP:
            entry.role = "legacy"
            entry.detail = "旧版程序留下的文件，更新时会清理（先备份）"
            flags["legacy_files"].append(u)
        elif u == "GX9CFG.BIN":
            entry.role = "config"
            entry.detail = "相机设置：会保留，不删除"
            flags["cfg_present"] = True
        elif u == card.MARKER_NAME:
            entry.role = "marker"
            entry.detail = "上次写卡没有完成的标记（建议先还原）"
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
        scan.headline = "上一次写卡没有完成（SD 卡里有中断标记）"
        hints.append("请先用“恢复到最近一次写卡前”还原，或者查看备份文件夹。")
        hints.append("在还原之前，不要把这张卡插回相机。")
        modes.extend(["unfinished_transaction", "recovery"])
        actions.append("restore-last")
    elif flags["eeprom_files"]:
        scan.primary_mode = "eeprom_step"
        if flags["eeprom_complete"]:
            scan.headline = "SD 卡里放着相机的数据文件（GX9F.TXT / GX9A.TXT / GX9U.TXT，三个都在）"
            hints.append("这些文件用于服务菜单的 ROM BACKUP 备份/写回，是你这台相机独有的数据，不能外传，也不要用别人的。")
            hints.append("在相机服务菜单写回（SDALL→DSC(FORCE)）后，请删除 SD 卡上的这三个文件；电脑里的备份要永久保留。")
            modes.extend(["eeprom_step", "recovery"])
        else:
            missing = [n for n in card.EEPROM_TRIO if n not in flags["eeprom_files"]]
            scan.headline = "相机的数据文件不完整（缺少 " + "、".join(missing) + "）"
            hints.append("缺少：" + "、".join(missing) +
                         "。相机服务菜单的 ROM BACKUP → SDALL→DSC(FORCE) 需要三个文件都在 SD 卡里，否则相机会提示“读取错误请检查此卡”。")
            modes.extend(["eeprom_step", "recovery"])
    elif flags["has_boot_fw"] or flags["has_official_fw"] or flags["fw_unknown"]:
        scan.primary_mode = "firmware_residue"
        if flags["has_boot_fw"]:
            scan.headline = "SD 卡上有引导固件 GX9__V15.bin（Ver. 1.6）"
            hints.append("在相机上按住回放键 ▶ 开机，确认 Ver. 1.6 更新。更新完成后请立刻删除 SD 卡上的 GX9__V15.bin，避免以后开机又弹出更新提示。")
            modes.extend(["firmware_residue", "first_install", "recovery"])
        elif flags["has_official_fw"]:
            scan.headline = "SD 卡上是官方固件 v1.5（恢复原厂用）"
            hints.append("只在彻底恢复原厂时使用：先用你自己的原厂数据写回相机，再用它刷回官方固件；刷完后删除 SD 卡上的 GX9__V15.bin。")
            modes.extend(["firmware_residue", "recovery"])
        else:
            scan.headline = "SD 卡上有一个认不出的固件文件 GX9__V15.bin"
            hints.append("这个文件不是已知的固件，请不要用它刷机。请核对文件，或者先把它移走。")
            modes.extend(["firmware_residue"])
        actions.append("remove_firmware_residue")
    elif flags["has_runtime"]:
        if flags["runtime_known"]:
            scan.primary_mode = "upgrade"
            scan.headline = "SD 卡上已经安装 NOVA GX9，可以更新"
            hints.append("更新不需要重新刷机：程序会把新文件写入 SD 卡，先备份，写完自动核对，失败自动还原。")
            modes.extend(["upgrade"])
            actions.append("upgrade")
        else:
            scan.primary_mode = "unknown_runtime"
            scan.headline = "认不出 SD 卡上的主程序版本（GX9LDR.BIN）"
            hints.append("这个主程序的 SHA-256 不在已知列表里。如果这是你自己编译的版本，可以继续，但写入前会再确认一次。")
            modes.extend(["upgrade_unknown"])
            actions.append("upgrade")
    elif flags["has_ui"] or flags["has_novaluts"] or flags["luts_s5l_count"] or flags["luts_cube_count"]:
        scan.primary_mode = "first_install"
        scan.headline = "SD 卡上有 NOVA 文件，但缺少主程序 GX9LDR.BIN"
        hints.append("如果相机从未安装过 NOVA GX9，请按“首次安装准备”的 6 步操作；已经安装过的相机可以直接写入运行程序。")
        modes.extend(["first_install", "write_runtime"])
        actions.extend(["write_runtime", "first_install_guide"])
    else:
        scan.primary_mode = "first_install"
        scan.headline = "还没有安装 NOVA GX9：请按“首次安装准备”的 6 步操作"
        hints.append("仅适用于 DC-GX9 / GX7 Mark III（官方固件 v1.5）。")
        modes.extend(["first_install"])
        actions.append("first_install_guide")

    if flags["legacy_files"]:
        hints.append("SD 卡上有旧版程序留下的文件：" + "、".join(flags["legacy_files"]) +
                     "；更新时可以一起清理（会先备份）。相机设置 GX9CFG.BIN 会保留。")
        modes.append("clean_legacy")
        actions.append("clean_legacy")
    if scan.primary_mode != "unfinished_transaction":
        if runtime_anchor is not None:
            if runtime_anchor.requires_novaluts and not flags["has_novaluts"]:
                hints.append("当前主程序版本还需要 NOVALUTS.BIN，但 SD 卡上没有，请一并写入。")
            if (not runtime_anchor.requires_novaluts) and flags["has_runtime"]:
                if flags["luts_s5l_count"] == 0:
                    hints.append("新版本主程序不再需要 NOVALUTS.BIN；自定义 LUT 要放在 SD 卡的 LUTS 文件夹里（1..64.S5L，目前还没有检测到）。")
                if not flags["has_ui"]:
                    hints.append("⚠ SD 卡上缺少界面文件 NOVAUI.BIN，运行时需要它。")
        if flags["has_runtime"] and not flags["has_ui"]:
            if not any("NOVAUI.BIN" in h for h in hints):
                hints.append("⚠ SD 卡上缺少界面文件 NOVAUI.BIN，运行时需要它。")
    if flags["stage_dir_present"] and not flags["marker_present"]:
        hints.append("SD 卡上有上次写卡留下的临时文件夹 GX9TMP，下次写卡时会自动清理。")
    if volume.fs_supported is False:
        hints.append(f"⚠ 文件系统 {volume.fs_type} 不受支持（需要 FAT32 或 exFAT）；请先在相机里格式化。")

    scan.modes = list(dict.fromkeys(modes))
    scan.recommended_actions = list(dict.fromkeys(actions))
    return scan
