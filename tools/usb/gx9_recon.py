#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 1.5 内存侦察：找主镜像、AES key 特征、固件版本串

只读。用 0x5c 逐块读，结果写 out/mem/。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

DLL = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Escrcpy\resources\extra\win\scrcpy\libusb-1.0.dll")
import ctypes.util as _cu
_orig = _cu.find_library
_cu.find_library = lambda n: DLL if n in ("usb-1.0", "libusb-1.0") else _orig(n)

from gx80_usb_probe import LibUSB, check_reply, read_packet  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "out" / "mem"
VID, PID = 0x04DA, 0x2370


def read_block(usb, addr: int, n: int) -> bytes:
    out = b""
    a = addr & ~0x3FF
    end = addr + n
    while a < end:
        out += check_reply(usb.exchange(read_packet(a), 1, 1030, 0.05))
        a += 1024
    off = addr & 0x3FF
    return out[off:off + n]


def read_window(usb, start: int, size: int, label: str) -> bytes:
    """读一段连续内存，逐 KiB 拼起来，落盘。"""
    OUT.mkdir(parents=True, exist_ok=True)
    data = bytearray()
    a = start
    end = start + size
    fails = 0
    while a < end:
        chunk = min(1024, end - a)
        try:
            data += check_reply(usb.exchange(read_packet(a), 1, 1030, 0.05))[:chunk]
            fails = 0
        except Exception as e:
            data += b"\x00" * chunk
            fails += 1
            if fails > 3:
                print(f"  ⚠ {a:#x} 连续失败 {fails} 次，中止")
                break
        a += chunk
    p = OUT / f"{label}_{start:08x}.bin"
    p.write_bytes(bytes(data))
    nz = sum(1 for b in data if b)
    print(f"  {label}: {len(data)} B 读回，非零字节 {nz} ({nz*100//max(1,len(data))}%) → {p.name}")
    return bytes(data)


def main():
    usb = LibUSB()
    try:
        usb.open(VID, PID)
        print("✓ 已连接\n")

        # 1) 验证 1.4 的镜像基址在 1.5 上是什么
        print("=== 1) 主镜像区探测 ===")
        for addr in (0x83e80000, 0x84700000, 0x84750000):
            try:
                d = read_block(usb, addr, 64)
                nz = sum(1 for b in d if b)
                print(f"  {addr:#010x}: 非零 {nz}/64  首16B={d[:16].hex()}")
            except Exception as e:
                print(f"  {addr:#010x}: ✗ {e}")

        # 2) 扫 postboot3 区（1.4 是 0x85370000，1.5 可能移位）
        print("\n=== 2) postboot 区探测 ===")
        for addr in (0x85370000, 0x85390000, 0x853b0000):
            try:
                d = read_block(usb, addr, 32)
                nz = sum(1 for b in d if b)
                print(f"  {addr:#010x}: 非零 {nz}/32  首16B={d[:16].hex()}")
            except Exception as e:
                print(f"  {addr:#010x}: ✗ {e}")

    finally:
        usb.close()


if __name__ == "__main__":
    main()
