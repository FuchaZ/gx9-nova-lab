# -*- coding: utf-8 -*-
"""SD 卡上的 NOVA 文件扫描、电脑端备份与运行文件写入（与 gx9-win CardOps 对齐）。"""

from __future__ import annotations

import time
from pathlib import Path

from . import consts, lut, payload
from .fsutil import (
    ToolError, copy_verify, ensure_dir, resolve_loose, sha256_bytes, sha256_file,
)

PAYLOAD_NAMES = ["GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN", "GX9CFG.BIN"]
MAX_SLOT_NUMBER = 96


class Existing:
    def __init__(self, name: str, size: int):
        self.name = name
        self.size = size

    def __repr__(self):
        return "Existing(%s,%d)" % (self.name, self.size)


def scan_payload(root: str | Path) -> list[Existing]:
    out: list[Existing] = []
    for name in PAYLOAD_NAMES:
        p = resolve_loose(root, name)
        if p.is_file():
            out.append(Existing(name, p.stat().st_size))
    return out


def scan_legacy(root: str | Path) -> list[Existing]:
    out: list[Existing] = []
    for name in consts.LEGACY_FILES:
        p = resolve_loose(root, name)
        if p.is_file():
            out.append(Existing(name, p.stat().st_size))
    return out


def _hidden(name: str) -> bool:
    return name.startswith(".")


def lut_counts(root: str | Path) -> tuple[int, int]:
    """LUTS/ 下的 .cube/.CUB 与旧 .S5L 数量（固件两者都读）。"""
    cubes = 0
    s5l = 0
    d = Path(root) / "LUTS"
    if not d.is_dir():
        return cubes, s5l
    try:
        for p in d.iterdir():
            if not p.is_file() or _hidden(p.name):
                continue
            if lut.has_cube_ext(p.name):
                cubes += 1
            elif p.name.lower().endswith(".s5l"):
                s5l += 1
    except OSError:
        pass
    return cubes, s5l


def count_luts(root: str | Path) -> int:
    cubes, s5l = lut_counts(root)
    return cubes + s5l


def occupied_slots(root: str | Path) -> list[int]:
    """LUTS/ 下数字编号 1..96 的槽位（.cube/.CUB 与旧 .S5L 共用编号空间）。"""
    slots: list[int] = []
    d = Path(root) / "LUTS"
    if not d.is_dir():
        return slots
    try:
        for p in d.iterdir():
            if not p.is_file() or _hidden(p.name):
                continue
            if not lut.is_cube_or_s5l(p.name):
                continue
            try:
                n = int(p.stem)
            except ValueError:
                continue
            if 1 <= n <= MAX_SLOT_NUMBER and n not in slots:
                slots.append(n)
    except OSError:
        pass
    slots.sort()
    return slots


def list_lut_names(root: str | Path) -> list[str]:
    d = Path(root) / "LUTS"
    names: list[str] = []
    if not d.is_dir():
        return names
    try:
        for p in d.iterdir():
            if p.is_file() and not _hidden(p.name) and lut.has_cube_ext(p.name):
                names.append(p.name)
    except OSError:
        pass
    names.sort(key=lambda s: s.lower())
    return names


def backup(root: str | Path, backup_dir: str | Path, with_luts: bool = False) -> tuple[list[str], list[str]]:
    """只读 SD 卡，把将被替换/清理的文件复制到电脑并校验。返回 (copied, manifest)。"""
    manifest: list[str] = []
    copied: list[str] = []
    ensure_dir(backup_dir)
    for e in scan_payload(root):
        src = resolve_loose(root, e.name)
        dst = Path(backup_dir) / e.name
        sha = copy_verify(src, dst)
        manifest.append("%s  %s  (%d B)" % (sha, e.name, e.size))
        copied.append(e.name)
    if with_luts:
        luts = Path(root) / "LUTS"
        if luts.is_dir():
            dst_dir = ensure_dir(Path(backup_dir) / "LUTS")
            n = 0
            try:
                for p in sorted(luts.iterdir(), key=lambda x: x.name.lower()):
                    if not p.is_file() or _hidden(p.name):
                        continue
                    sha = copy_verify(p, dst_dir / p.name)
                    manifest.append("%s  LUTS/%s" % (sha, p.name))
                    n += 1
            except OSError as ex:
                raise ToolError("备份 LUTS 失败：%s" % ex)
            copied.append("LUTS/（%d 个文件）" % n)
    (Path(backup_dir) / "备份清单.txt").write_text(
        "NOVA GX9 安装助手备份\n时间：%s\n来源：%s\n\n%s\n" % (
            time.strftime("%Y-%m-%d %H:%M:%S"), root, "\n".join(manifest)),
        encoding="utf-8")
    return copied, manifest


def clean_legacy(root: str | Path) -> list[str]:
    """非事务式清理（仅自测/兼容用；界面走 CardTx 事务）。"""
    removed: list[str] = []
    for e in scan_legacy(root):
        try:
            resolve_loose(root, e.name).unlink()
            removed.append(e.name)
        except OSError:
            pass
    return removed


def write_runtime(root: str | Path, include_luts: bool = False) -> list[dict]:
    """非事务式写入运行文件（仅自测/兼容用；界面走 CardTx + Payload）。"""
    root_p = Path(root)
    ensure_dir(root_p)
    names = [consts.LDR_NAME, consts.UI_NAME]
    if include_luts:
        names.append(consts.LUTS_NAME)
    result: list[dict] = []
    for name in names:
        info = payload.get_info(name)
        if info is None or not info.data:
            raise ToolError("找不到运行文件 %s，无法写入。" % name)
        dst = root_p / name
        dst.write_bytes(info.data)
        if not (dst.is_file() and sha256_file(dst) == sha256_bytes(info.data)):
            raise ToolError("写入后校验不一致：" + str(dst))
        result.append({"name": name, "size": len(info.data), "sha": sha256_bytes(info.data), "path": str(dst)})
    if not include_luts:
        for old in (root_p / consts.LUTS_NAME,):
            try:
                if old.is_file():
                    old.unlink()
            except OSError:
                pass
    return result


def rename_boot_file(root: str | Path, old_name: str, new_name: str) -> str:
    """按相机机型把卡根已写入的引导固件改名（GX9__V15.bin ↔ GX7M3V15.bin），保留内容并自动备份。"""
    if not root:
        raise ToolError("还没有选择 SD 卡。")
    if not old_name or not new_name:
        raise ToolError("引导固件文件名无效。")
    if old_name.lower() == new_name.lower():
        return ""
    old_path = resolve_loose(root, old_name)
    if not old_path.is_file():
        raise ToolError("卡根找不到待改名的引导固件：" + old_name)
    data = old_path.read_bytes()
    from .safety import CardTx
    tx = None
    try:
        tx = CardTx.begin(root, "按机型重命名引导固件")
        tx.write_bytes(new_name, data)
        tx.delete(old_name)
        tx.commit()
        return tx.dir
    except Exception as ex:
        rb = ""
        if tx is not None:
            errs = tx.rollback()
            rb = "（已自动回滚）" if not errs else "（回滚问题：" + "；".join(errs) + "）"
        raise ToolError("改名失败：%s%s" % (ex, rb))


def find_eeprom_files(root: str | Path) -> list[Path]:
    found: list[Path] = []
    for name in (consts.EEPROM_F_FILE, consts.EEPROM_A_FILE, consts.EEPROM_U_FILE):
        p = resolve_loose(root, name)
        if p.is_file():
            found.append(p)
    return found
