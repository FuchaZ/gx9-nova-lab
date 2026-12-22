# -*- coding: utf-8 -*-
"""离线测试辅助：临时目录、假卷（可移动盘）、合成资产锚点、合成 cube 与 EEPROM dump。"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional

from gx9tool import assets, card, winvol

HDR0 = "###### EEPROM DATA INFORMATION ######"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def make_target(tmp: Path, *, free: int = 1 << 30, total: int = 4 << 30, fs: str = "FAT32",
                drive: str = "T:", serial: int = 0x1234ABCD, label: str = "GX9TEST",
                dtype: int = winvol.DRIVE_REMOVABLE):
    """在临时目录创建假 SD 卡（可移动盘 FAT32）。返回 (target, root, state)。"""
    root = tmp / "card"
    root.mkdir(parents=True, exist_ok=True)
    info = winvol.VolumeInfo(root=str(root), drive=drive, label=label, fs_type=fs, serial=serial,
                             total_bytes=total, free_bytes=free, drive_type=dtype)
    state = {"info": info}

    def probe(_root):
        return state["info"]

    target = card.VolumeTarget(info=info, probe=probe)
    return target, root, state


def make_anchor(key: str, data: bytes, *, kind: str = "runtime", requires_novaluts: bool = False,
                verified_hw: bool = False, label: Optional[str] = None) -> assets.Anchor:
    return assets.Anchor(key=key, sha256=sha256_bytes(data), size=len(data),
                         label=label or f"测试 {key}", kind=kind, verified_hw=verified_hw,
                         requires_novaluts=requires_novaluts)


def make_cube_dir(directory: Path, count: int = 1, n: int = 3, title_prefix: str = "Test") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    for idx in range(count):
        lines = [f'TITLE "{title_prefix}{idx + 1}"', f"LUT_3D_SIZE {n}"]
        for b in range(n):
            for g in range(n):
                for r in range(n):
                    lines.append(f"{r/(n-1):.6f} {g/(n-1):.6f} {b/(n-1):.6f}")
        (directory / f"{chr(ord('a') + idx)}.cube").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return directory


def make_eeprom_dump(path: Path, policy_word: int = 0x0000, nwords: int = 0x10000) -> Path:
    """生成与相机 ROM BACKUP 相同格式的合成 FIX dump（policy word 0xc00d 可设）。"""
    words = [(i & 0xFFFF) for i in range(nwords)]
    if 0xc00d < nwords:
        words[0xc00d] = policy_word
    lines = [
        HDR0,
        "#@1:22     : AREA          : FIX ONLY ",
        "#@2:00     : TYPE          : ROM ",
        "#@3:0000   : START ADDRESS : 0x0000h ",
        f"#@4:{nwords:05x}  : DATA  SIZE    : 0x{nwords:05x}h ",
        "#####################################",
        "     " + "  ".join("L%x" % i for i in range(16)) + "  ",
    ]
    for row in range(nwords // 16):
        lines.append("H%03x " % row + "".join("%04x," % words[row * 16 + c] for c in range(16)))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("ascii"))
    return path


def make_structural_txt(path: Path, magic_word: str = "1234") -> Path:
    """小号“结构合法”的 EEPROM 文本（只用于不需要 policy 覆盖的备份/恢复测试）。"""
    lines = [
        HDR0,
        "#@1:22     : AREA          : FIX ONLY ",
        "#@2:00     : TYPE          : ROM ",
        "#@3:0000   : START ADDRESS : 0x0000h ",
        "#@4:0010  : DATA  SIZE    : 0x00010h ",
        "#####################################",
        "     " + "  ".join("L%x" % i for i in range(16)) + "  ",
        "H000 " + "".join(f"{magic_word}," for _ in range(16)),
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("ascii"))
    return path
