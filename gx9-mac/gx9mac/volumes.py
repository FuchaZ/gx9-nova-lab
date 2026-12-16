# -*- coding: utf-8 -*-
"""SD 卡（卷）探测：macOS 使用 /Volumes + diskutil（只读查询），测试可注入假后端。"""

from __future__ import annotations

import os
import plistlib
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .fsutil import ToolError, format_size, is_macos

SUPPORTED_FS = ("FAT32", "EXFAT")
EXTERNAL_BUSES = ("USB", "Secure Digital", "Card Reader", "SD Card", "SDXC")


@dataclass
class VolumeInfo:
    root: str                     # 挂载点，例如 /Volumes/CARD
    label: str = ""
    fs_type: str = "EXFAT"        # 归一化为 EXFAT / FAT32
    uuid: str = ""                # VolumeUUID / DiskUUID（可能为空）
    total: int = 0
    free: int = 0
    removable: bool = True
    device: str = ""              # 例如 disk4s1
    bus: str = ""

    @property
    def serial_text(self) -> str:
        return self.uuid or self.device or ""

    def public(self) -> dict:
        return {
            "root": self.root, "label": self.label, "fs_type": self.fs_type,
            "uuid": self.uuid, "total": self.total, "free": self.free,
            "removable": self.removable, "device": self.device, "bus": self.bus,
        }

    def display(self) -> str:
        label = self.label or "（无卷标）"
        return "%s  ·  %s  ·  %s  可用 %s / %s" % (
            label, self.fs_type, self.root, format_size(self.free), format_size(self.total))


def normalize_fs(fs_type: str, fs_name: str = "") -> str:
    t = (fs_type or "").strip().lower()
    n = (fs_name or "").strip().lower()
    if t == "exfat" or "exfat" in n:
        return "EXFAT"
    if t in ("msdos", "vfat", "fat32", "fat") or "fat32" in n or "ms-dos" in n:
        return "FAT32"
    return ""


def _classify_ext_error(root: Path) -> str:
    """不是有效 Mac 卷时给用户看的原因。"""
    if not root.exists():
        return "找不到这个卷（SD 卡可能已拔出或未挂载）。"
    return "只接受 FAT32/exFAT 的可移动 SD 卡（拒绝固定硬盘、系统盘或其他格式）。"


class MacVolumeBackend:
    """macOS 原生实现：列出 /Volumes 下可移动 FAT32/exFAT 卷。"""

    def __init__(self):
        self._cache: dict[str, VolumeInfo | None] = {}

    def _diskutil(self, path: str) -> dict | None:
        try:
            cp = subprocess.run(
                ["diskutil", "info", "-plist", path],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, check=False,
            )
            if cp.returncode != 0 or not cp.stdout:
                return None
            return plistlib.loads(cp.stdout)
        except Exception:
            return None

    def probe_with_reason(self, root: str | Path) -> tuple[VolumeInfo | None, str]:
        p = Path(root)
        try:
            p = p.resolve()
        except OSError:
            pass
        if not p.is_dir():
            return None, _classify_ext_error(p)
        root_s = str(p)
        if is_macos():
            if not root_s.startswith("/Volumes/"):
                return None, "请选择 /Volumes 下的 SD 卡挂载点，不能选择系统盘或普通文件夹。"
        info = self._diskutil(root_s)
        if not info:
            return None, "无法读取这个卷的信息（diskutil 失败）。请确认它是读卡器里的 SD 卡。"
        mount = info.get("MountPoint") or root_s
        try:
            if str(Path(mount).resolve()) != str(p):
                return None, "挂载点不一致，已拒绝。"
        except OSError:
            pass
        fs_type = normalize_fs(str(info.get("FilesystemType") or ""), str(info.get("FilesystemName") or ""))
        if not fs_type:
            return None, "这张卡的文件系统不是 FAT32/exFAT（当前：%s），已拒绝写入。" % (
                info.get("FilesystemName") or info.get("FilesystemType") or "未知")
        bus = str(info.get("BusProtocol") or "")
        removable = bool(info.get("RemovableMedia") or info.get("RemovableMediaOrExternalDevice")
                         or info.get("Ejectable"))
        external = removable or bus in EXTERNAL_BUSES
        if is_macos() and not external:
            return None, "这不是可移动 SD 卡（总线：%s），已拒绝写入。" % (bus or "未知")
        total = 0
        for k in ("TotalSize", "VolumeTotalSpace", "Size", "MediaSize"):
            v = info.get(k)
            if isinstance(v, int) and v > 0:
                total = v
                break
        free = 0
        for k in ("FreeSpace", "VolumeFreeSpace"):
            v = info.get(k)
            if isinstance(v, int) and v >= 0:
                free = v
                break
        try:
            du = shutil.disk_usage(root_s)
            if total <= 0:
                total = du.total
            if free <= 0:
                free = du.free
        except OSError:
            pass
        uuid = str(info.get("VolumeUUID") or info.get("DiskUUID") or "")
        label = str(info.get("VolumeName") or info.get("MediaName") or p.name)
        device = str(info.get("DeviceIdentifier") or info.get("DeviceNode") or "")
        return VolumeInfo(root=root_s, label=label, fs_type=fs_type, uuid=uuid,
                          total=total, free=free, removable=external, device=device, bus=bus), ""

    def probe(self, root: str | Path) -> VolumeInfo | None:
        vol, _ = self.probe_with_reason(root)
        return vol

    def list_volumes(self) -> list[VolumeInfo]:
        result: list[VolumeInfo] = []
        if not is_macos():
            return result
        base = Path("/Volumes")
        try:
            entries = sorted(base.iterdir(), key=lambda x: x.name.lower())
        except OSError:
            return result
        for entry in entries:
            try:
                if entry.name.startswith(".") or entry.is_symlink():
                    continue
                if not entry.is_dir():
                    continue
                vol = self.probe(entry)
                if vol is not None:
                    result.append(vol)
            except OSError:
                continue
        return result


def _volume_space(root: str | Path) -> tuple[int, int, bool]:
    """返回 (总容量, 可用容量, 是否只读挂载)；macOS/Linux 用 statvfs，Windows 用 disk_usage。"""
    p = str(root)
    try:
        st = os.statvfs(p)
        flag = getattr(os, "ST_RDONLY", 1)
        return st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize, bool(st.f_flag & flag)
    except (AttributeError, OSError):
        try:
            du = shutil.disk_usage(p)
            return du.total, du.free, False
        except OSError:
            return 0, 0, False


class FakeVolumeBackend:
    """离线自测用：预先登记的目录视为可移动 FAT32/exFAT 卡（不接触真实磁盘）。"""

    def __init__(self):
        self.volumes: dict[str, VolumeInfo] = {}

    def register(self, root: str | Path, label: str = "TESTCARD", fs_type: str = "EXFAT",
                 uuid: str = "TEST-UUID-0001", removable: bool = True) -> VolumeInfo:
        p = str(Path(root).resolve())
        total, free, _ro = _volume_space(p)
        vol = VolumeInfo(root=p, label=label, fs_type=fs_type, uuid=uuid,
                         total=total, free=free, removable=removable, device="disk99s1", bus="USB")
        self.volumes[p] = vol
        return vol

    def probe_with_reason(self, root):
        p = str(Path(root).resolve())
        vol = self.volumes.get(p)
        if vol is None:
            return None, _classify_ext_error(Path(root))
        _total, free, _ro = _volume_space(p)
        vol = VolumeInfo(root=vol.root, label=vol.label, fs_type=vol.fs_type, uuid=vol.uuid,
                         total=vol.total, free=free, removable=vol.removable,
                         device=vol.device, bus=vol.bus)
        return vol, ""

    def probe(self, root):
        vol, _ = self.probe_with_reason(root)
        return vol

    def list_volumes(self):
        return [self.probe_with_reason(v.root)[0] for v in list(self.volumes.values())]


_backend = None
_test_backend: FakeVolumeBackend | None = None


def backend():
    global _backend
    if _test_backend is not None:
        return _test_backend
    if _backend is None:
        _backend = MacVolumeBackend()
    return _backend


def set_test_backend(fake: FakeVolumeBackend | None) -> None:
    """自测时注入假卷后端；传 None 恢复真实 macOS 探测。"""
    global _test_backend
    _test_backend = fake


def list_volumes() -> list[VolumeInfo]:
    return backend().list_volumes()


def probe_with_reason(root: str | Path) -> tuple[VolumeInfo | None, str]:
    return backend().probe_with_reason(root)


def probe(root: str | Path) -> VolumeInfo | None:
    return backend().probe(root)


def is_readonly_mount(root: str | Path) -> bool:
    return _volume_space(root)[2]


def free_bytes(root: str | Path) -> int:
    return _volume_space(root)[1]
