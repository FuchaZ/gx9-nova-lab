#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 1.5 内存搜索：按字符串/字节模式搜 RAM

只读。用于定位版本串、ELF 头、AES S-box 等已知特征。
"""
from __future__ import annotations

import re
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

DLL = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Escrcpy\resources\extra\win\scrcpy\libusb-1.0.dll")
import ctypes.util as _cu
_orig = _cu.find_library
_cu.find_library = lambda n: DLL if n in ("usb-1.0", "libusb-1.0") else _orig(n)

from gx80_usb_probe import LibUSB, check_reply, read_packet  # noqa: E402

VID, PID = 0x04DA, 0x2370


def rd(usb, addr: int) -> bytes:
    return check_reply(usb.exchange(read_packet(addr & ~0x3FF), 1, 1030, 0.03))


def scan(usb, lo: int, hi: int, patterns: dict[str, bytes], step: int = 0x10000) -> dict:
    """按 step 步进扫描 [lo,hi)，返回每个 pattern 的命中列表。"""
    hits: dict[str, list[int]] = {k: [] for k in patterns}
    a = lo & ~0x3FF
    while a < hi:
        try:
            blk = rd(usb, a)
        except Exception:
            a += step
            continue
        for name, pat in patterns.items():
            idx = blk.find(pat)
            while idx >= 0:
                hits[name].append(a + idx)
                idx = blk.find(pat, idx + 1)
        a += step
    return hits


def main():
    patterns = {
        "V1.5":        b"V1.5",
        "GX7M3":       b"GX7M3",
        "GX9":         b"GX9",
        "ELF":         b"\x7fELF",
        "UPD":         b"UPD\x00",
        "panasonic":   b"panasonic",
    }
    usb = LibUSB()
    try:
        usb.open(VID, PID)
        print("✓ 已连接\n")
        # 只扫主镜像头部 512 KiB（连续，不跳）
        regions = [
            ("main-head",   0x83e80000, 0x83f00000),
            ("postboot3",   0x85370000, 0x85380000),
        ]
        for label, lo, hi in regions:
            print(f"=== 连续扫描 {label}: {lo:#010x}..{hi:#010x} ===")
            h = scan(usb, lo, hi, patterns, step=0x400)   # 每 1 KiB 读一次
            found = False
            for name, addrs in h.items():
                if addrs:
                    found = True
                    print(f"  {name:10s}: {len(addrs)} 处 → " +
                          ", ".join(f"{a:#010x}" for a in addrs[:6]))
            if not found:
                print("  （全部未命中）")
            print()
    finally:
        usb.close()


if __name__ == "__main__":
    main()
