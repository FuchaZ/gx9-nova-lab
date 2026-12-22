# -*- coding: utf-8 -*-
"""SD 卡上的 NOVA 文件扫描、电脑端备份与清单（与 gx9-win CardOps 行为对齐）。"""

from __future__ import annotations

import time
from pathlib import Path

from . import consts
from .fsutil import (
    ToolError, copy_verify, ensure_dir, file_exists_loose, format_size,
    resolve_loose, sha256_bytes, stamp,
)

PAYLOAD_NAMES = ["GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN", "GX9CFG.BIN"]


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


def count_luts(root: str | Path) -> int:
    d = Path(root) / "LUTS"
    if not d.is_dir():
        return 0
    try:
        return sum(1 for p in d.iterdir() if p.is_file() and p.name.lower().endswith(".s5l"))
    except OSError:
        return 0


def occupied_slots(root: str | Path) -> list[int]:
    slots: list[int] = []
    d = Path(root) / "LUTS"
    if not d.is_dir():
        return slots
    try:
        for p in d.iterdir():
            if not p.is_file() or not p.name.lower().endswith(".s5l"):
                continue
            try:
                n = int(p.stem)
            except ValueError:
                continue
            if 1 <= n <= 64:
                slots.append(n)
    except OSError:
        pass
    slots.sort()
    return slots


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
                    if not p.is_file():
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


def write_runtime(root: str | Path) -> list[dict]:
    """非事务式写入运行文件（仅自测/兼容用；界面走 CardTx + Payload）。"""
    from . import assets
    ldr = assets.ldr_bytes()
    ui = assets.ui_bytes()
    root_p = Path(root)
    ldr_dst = root_p / consts.LDR_NAME
    ui_dst = root_p / consts.UI_NAME
    ldr_dst.write_bytes(ldr)
    ui_dst.write_bytes(ui)
    if sha256_bytes(ldr) != sha256_bytes(ldr_dst.read_bytes()):
        raise ToolError("写入后校验不一致：" + str(ldr_dst))
    if sha256_bytes(ui) != sha256_bytes(ui_dst.read_bytes()):
        raise ToolError("写入后校验不一致：" + str(ui_dst))
    return [
        {"name": consts.LDR_NAME, "size": len(ldr), "sha": sha256_bytes(ldr), "path": str(ldr_dst)},
        {"name": consts.UI_NAME, "size": len(ui), "sha": sha256_bytes(ui), "path": str(ui_dst)},
    ]


def write_s5l(root: str | Path, slot: int, blob: bytes) -> None:
    d = ensure_dir(Path(root) / "LUTS")
    (d / ("%d.S5L" % slot)).write_bytes(blob)


def lut_manifest_text(root: str | Path) -> str:
    lines = ["# GX9-delta S5L manifest"]
    d = Path(root) / "LUTS"
    for n in occupied_slots(root):
        line = "%d.S5L" % n
        try:
            raw = (d / ("%d.S5L" % n)).read_bytes()
            if len(raw) >= 40:
                ln = 0
                while ln < 24 and raw[16 + ln] != 0:
                    ln += 1
                title = raw[16:16 + ln].decode("utf-8", errors="replace")
                title = title.replace("\t", " ").replace("\r", " ").replace("\n", " ").strip()
                if title:
                    line += "\t" + title
        except OSError:
            pass
        lines.append(line)
    return "\n".join(lines) + "\n"


def write_lut_manifest(root: str | Path) -> None:
    d = ensure_dir(Path(root) / "LUTS")
    (d / "S5L.TXT").write_text(lut_manifest_text(root), encoding="utf-8")


def find_eeprom_files(root: str | Path) -> list[Path]:
    found: list[Path] = []
    for name in (consts.EEPROM_F_FILE, consts.EEPROM_A_FILE, consts.EEPROM_U_FILE):
        p = resolve_loose(root, name)
        if p.is_file():
            found.append(p)
    return found
