#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 (DC-GX9 / DC-GX7MK3) USB service 只读探测

基于 NOVA 仓库 installer/project/gx80_usb_probe.py（协议与 GX9 相同）。
本工具**只读**：只用 0x5c 读 1 KiB / 0x9b 读半字，绝不写。

前提：
  · 相机进 service mode（P 模式，按住 PLAYBACK + AF/AE LOCK + → 开机）
  · USB 线连电脑，设备出现在 04DA:2370
  · Windows 需用 Zadig 给 04DA:2370 绑定 WinUSB
  · service mode 4 分钟自动关机，每 2 分钟点一下触摸屏保活

用法：
    python usb/gx9_usb_read.py --list                      # 只枚举，不发命令
    python usb/gx9_usb_read.py --read 0x83e80000 256       # 读 256 字节
    python usb/gx9_usb_read.py --scan-key                  # 扫 AES key 特征
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# 让 ctypes 找到 libusb-1.0.dll
_DLL_CANDIDATES = [
    os.environ.get("GX80_LIBUSB", ""),
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Escrcpy\resources\extra\win\scrcpy\libusb-1.0.dll"),
]

def _install_libusb_path() -> str | None:
    """把存在的 libusb DLL 目录加进 PATH，让 CDLL("libusb-1.0.dll") 能找到。"""
    for c in _DLL_CANDIDATES:
        if c and Path(c).is_file():
            d = str(Path(c).parent)
            if d not in os.environ.get("PATH", ""):
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            return c
    return None

DLL = _install_libusb_path()

# 修补 ctypes.util.find_library：Windows 上它找不到 usb-1.0，
# gx80_usb_probe 会退回 "libusb-1.0.so.0"（Linux 名）。
import ctypes.util as _cu  # noqa: E402
_orig_find = _cu.find_library
def _find(name):
    if name in ("usb-1.0", "libusb-1.0") and DLL:
        return DLL
    return _orig_find(name)
_cu.find_library = _find

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gx80_usb_probe import LibUSB, check_reply, read_packet  # noqa: E402

VID, PID = 0x04DA, 0x2370


def read_block(usb: LibUSB, addr: int, n: int) -> bytes:
    """按 0x5c 逐块读。GX9 用绝对地址，不加 SERVICE 偏移。"""
    out = b""
    a = addr & ~0x3FF
    end = addr + n
    while a < end:
        out += check_reply(usb.exchange(read_packet(a), 1, 1030, 0.05))
        a += 1024
    off = addr & 0x3FF
    return out[off:off + n]


def hexdump(data: bytes, base: int = 0, width: int = 16) -> None:
    for i in range(0, len(data), width):
        chunk = data[i:i + width]
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  {base + i:08x}  {hx:<{width*3}}  |{asc}|")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="只枚举设备和接口")
    ap.add_argument("--read", nargs=2, metavar=("ADDR", "N"), help="读 N 字节（绝对地址）")
    args = ap.parse_args()

    print(f"libusb DLL : {DLL or '(未找到，尝试系统搜索)'}")
    usb = LibUSB()
    try:
        usb.open(VID, PID)
        print(f"✓ 已连接 {VID:04X}:{PID:04X}")
        if args.list or not args.read:
            print("（只枚举，未发送任何命令）")
            return 0

        addr = int(args.read[0], 0)
        n = int(args.read[1], 0)
        if addr % 1024:
            print(f"⚠ 地址 {addr:#x} 未按 1 KiB 对齐，将向下取整到 {addr & ~0x3FF:#x}")
        print(f"\n读取 {addr:#x} 起 {n} 字节 ...")
        data = read_block(usb, addr, n)
        hexdump(data, addr & ~0x3FF)
        return 0
    except RuntimeError as e:
        print(f"✗ {e}")
        return 1
    finally:
        usb.close()


if __name__ == "__main__":
    raise SystemExit(main())
