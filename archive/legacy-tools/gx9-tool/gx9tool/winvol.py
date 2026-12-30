# -*- coding: utf-8 -*-
"""Windows 卷探测（只读；ctypes 调 kernel32，无外部依赖）。

只接受盘符 D:–Z: 的可移动磁盘（``GetDriveTypeW == DRIVE_REMOVABLE``）且文件系统为
FAT32/exFAT。非 Windows 平台：``list_removable_drives`` 返回空列表、``probe_root`` 返回 None；
测试通过注入假的 ``VolumeTarget.probe`` 或直接构造 ``VolumeInfo``。
"""

from __future__ import annotations

import ctypes
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .errors import SafetyError

__all__ = [
    "DRIVE_REMOVABLE",
    "DRIVE_FIXED",
    "DRIVE_REMOTE",
    "DRIVE_CDROM",
    "DRIVE_RAMDISK",
    "SUPPORTED_FS",
    "VolumeInfo",
    "is_windows",
    "normalize_drive",
    "probe_root",
    "list_removable_drives",
    "drive_of_path",
    "drive_type_for_path",
    "assert_local_fixed_path",
    "assert_writable_volume",
]

DRIVE_UNKNOWN = 0
DRIVE_NO_ROOT_DIR = 1
DRIVE_REMOVABLE = 2
DRIVE_FIXED = 3
DRIVE_REMOTE = 4
DRIVE_CDROM = 5
DRIVE_RAMDISK = 6

SUPPORTED_FS = ("FAT32", "EXFAT")

_DRIVE_RE = re.compile(r"^[D-Zd-z]:$")
_K32 = None


def is_windows() -> bool:
    return os.name == "nt"


def _kernel32():
    global _K32
    if _K32 is None:
        if not is_windows():
            raise OSError("kernel32 仅在 Windows 上可用")
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
        k.GetDriveTypeW.restype = ctypes.c_uint
        k.GetVolumeInformationW.argtypes = [
            ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_wchar_p, ctypes.c_uint32,
        ]
        k.GetVolumeInformationW.restype = ctypes.c_int
        k.GetDiskFreeSpaceExW.argtypes = [
            ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_uint64),
        ]
        k.GetDiskFreeSpaceExW.restype = ctypes.c_int
        _K32 = k
    return _K32


@dataclass(frozen=True)
class VolumeInfo:
    root: str            # 卷根，例如 "E:\\"
    drive: str           # 盘符，例如 "E:"
    label: str
    fs_type: str
    serial: int          # 卷序列号（GetVolumeInformationW 的无符号值）
    total_bytes: int
    free_bytes: int
    drive_type: int      # 2=可移动，3=固定，4=网络 …

    @property
    def is_removable(self) -> bool:
        return self.drive_type == DRIVE_REMOVABLE

    @property
    def fs_supported(self) -> bool:
        return self.fs_type.upper() in SUPPORTED_FS

    @property
    def serial_text(self) -> str:
        return f"{self.serial & 0xFFFFFFFF:08X}"

    def identity(self) -> tuple:
        """卷身份（用于写前/写中/写后核对；不含会变化的剩余空间）。"""
        return (self.drive.upper(), self.label, self.fs_type.upper(), int(self.serial), int(self.total_bytes))

    def public(self) -> dict:
        return {
            "drive": self.drive,
            "root": self.root,
            "label": self.label,
            "fs_type": self.fs_type,
            "serial": self.serial_text,
            "total_bytes": self.total_bytes,
            "free_bytes": self.free_bytes,
            "drive_type": self.drive_type,
            "is_removable": self.is_removable,
            "fs_supported": self.fs_supported,
        }


def normalize_drive(drive: str) -> str:
    """接受 ``E`` / ``E:`` / ``e:\\`` / ``E:/``；只允许 D:–Z:；返回 ``E:``。"""
    if not isinstance(drive, str) or not drive.strip():
        raise SafetyError("未提供 SD 卡盘符（只接受 D:–Z: 的可移动磁盘）")
    d = drive.strip().upper()
    if re.fullmatch(r"[D-Z]", d):
        d = d + ":"
    elif re.fullmatch(r"[D-Z]:[\\/]?", d):
        d = d[:2]
    elif len(d) == 2 and _DRIVE_RE.match(d):
        pass
    else:
        raise SafetyError(f"盘符不合法：{drive!r}（只接受 D:–Z: 的可移动磁盘，拒绝 C: 系统盘）")
    if not _DRIVE_RE.match(d):
        raise SafetyError(f"盘符不合法：{drive!r}（只接受 D:–Z:）")
    return d


def probe_root(root: str | Path) -> Optional[VolumeInfo]:
    """探测一个卷根（Windows）。失败返回 None（不抛异常）。"""
    if not is_windows():
        return None
    try:
        r = str(root)
        if len(r) == 2 and r[1] == ":":
            r = r + "\\"
        k = _kernel32()
        dtype = int(k.GetDriveTypeW(r))
        if dtype == DRIVE_UNKNOWN or dtype == DRIVE_NO_ROOT_DIR:
            return None
        serial = ctypes.c_uint32(0)
        max_comp = ctypes.c_uint32(0)
        flags = ctypes.c_uint32(0)
        label_buf = ctypes.create_unicode_buffer(261)
        fs_buf = ctypes.create_unicode_buffer(261)
        ok = k.GetVolumeInformationW(r, label_buf, 261, ctypes.byref(serial),
                                     ctypes.byref(max_comp), ctypes.byref(flags), fs_buf, 261)
        if not ok:
            return None
        avail = ctypes.c_uint64(0)
        total = ctypes.c_uint64(0)
        free = ctypes.c_uint64(0)
        if not k.GetDiskFreeSpaceExW(r, ctypes.byref(avail), ctypes.byref(total), ctypes.byref(free)):
            return None
        drv = os.path.splitdrive(os.path.abspath(r))[0].upper()
        root_norm = drv + "\\" if drv else r
        return VolumeInfo(
            root=root_norm,
            drive=drv or r[:2].upper(),
            label=label_buf.value or "",
            fs_type=(fs_buf.value or "").upper(),
            serial=int(serial.value),
            total_bytes=int(total.value),
            free_bytes=int(free.value),
            drive_type=dtype,
        )
    except Exception:
        return None


def list_removable_drives(letters: str = "DEFGHIJKLMNOPQRSTUVWXYZ") -> list[VolumeInfo]:
    """枚举 D:–Z: 中所有可移动磁盘（含文件系统不受支持的，用 ``fs_supported`` 区分）。"""
    if not is_windows():
        return []
    out: list[VolumeInfo] = []
    for ch in letters:
        d = f"{ch.upper()}:"
        try:
            if _kernel32().GetDriveTypeW(d + "\\") != DRIVE_REMOVABLE:
                continue
        except Exception:
            break
        info = probe_root(d + "\\")
        if info is not None and info.is_removable:
            out.append(info)
    return out


def drive_of_path(path: str | Path) -> str:
    try:
        return os.path.splitdrive(os.path.abspath(str(path)))[0].upper()
    except Exception:
        return ""


def drive_type_for_path(path: str | Path) -> Optional[int]:
    """返回路径所在卷的 drive type；非 Windows 或无法判断返回 None。"""
    if not is_windows():
        return None
    try:
        drv = drive_of_path(path)
        if not drv:
            return None
        return int(_kernel32().GetDriveTypeW(drv + "\\"))
    except Exception:
        return None


def assert_local_fixed_path(path: str | Path) -> Optional[int]:
    """备份目录必须在本地固定磁盘（不能是 SD 卡/网络盘/光驱/内存盘）。"""
    dt = drive_type_for_path(path)
    if dt is None:
        return None
    if dt != DRIVE_FIXED:
        names = {DRIVE_REMOVABLE: "可移动磁盘（SD 卡/U 盘）", DRIVE_REMOTE: "网络盘",
                 DRIVE_CDROM: "光驱", DRIVE_RAMDISK: "内存盘", DRIVE_UNKNOWN: "未知类型",
                 DRIVE_NO_ROOT_DIR: "不存在的盘符"}
        raise SafetyError(
            f"备份/母版目录必须位于电脑本地固定磁盘（例如 C: 或内置硬盘），"
            f"不能放在{names.get(dt, f'类型 {dt}')}：{path}"
        )
    return dt


def assert_writable_volume(vol: VolumeInfo) -> None:
    """写卡前的卷护栏。不通过抛 SafetyError。"""
    if not _DRIVE_RE.match(str(vol.drive).upper()):
        raise SafetyError(f"只接受 D:–Z: 盘符（拒绝系统盘或非法盘符）：{vol.drive!r}")
    if vol.drive_type != DRIVE_REMOVABLE:
        raise SafetyError(
            f"只接受可移动磁盘（SD 卡/读卡器），拒绝固定盘/系统盘/网络盘：{vol.drive}（类型 {vol.drive_type}）"
        )
    if not vol.fs_supported:
        raise SafetyError(f"卡的文件系统为 {vol.fs_type or '未知'}，仅支持 FAT32 / exFAT")
    if vol.total_bytes <= 0:
        raise SafetyError("无法读取 SD 卡容量")
    if vol.free_bytes < 0:
        raise SafetyError("无法读取 SD 卡剩余空间")
