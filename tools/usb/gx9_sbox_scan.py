#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫 AES S-box 定位加密实现。慢（每次 1 KiB），建议后台跑。"""
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
DLL = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Escrcpy\resources\extra\win\scrcpy\libusb-1.0.dll")
import ctypes.util as _cu
_o = _cu.find_library
_cu.find_library = lambda n: DLL if n in ("usb-1.0", "libusb-1.0") else _o(n)
from gx80_usb_probe import LibUSB, check_reply, read_packet  # noqa: E402

SBOX = bytes([0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76])
INV  = bytes([0x52,0x09,0x6a,0xd5,0x30,0x36,0xa5,0x38,0xbf,0x40,0xa3,0x9e,0x81,0xf3,0xd7,0xfb])

LO, HI = 0x83e80000, 0x84800000

def main():
    usb = LibUSB()
    try:
        usb.open(0x04DA, 0x2370)
        print(f"扫描 {LO:#x}..{HI:#x}，每 1 KiB 一块", flush=True)
        hs, hi_ = [], []
        a = LO
        n = 0
        while a < HI:
            try:
                d = check_reply(usb.exchange(read_packet(a), 1, 1030, 0.03))
            except Exception:
                a += 0x400
                continue
            for pat, acc, tag in ((SBOX, hs, "S"), (INV, hi_, "I")):
                i = d.find(pat)
                while i >= 0:
                    acc.append(a + i)
                    print(f"  ✓ {tag}-box @ {a+i:#010x}", flush=True)
                    i = d.find(pat, i + 1)
            a += 0x400
            n += 1
            if n % 256 == 0:
                print(f"  ... {a:#010x} ({n*1024//1024} KiB)", flush=True)
        print(f"\n完成。S-box {len(hs)} 处，Inv {len(hi_)} 处", flush=True)
        print("S:", [hex(x) for x in hs], flush=True)
        print("I:", [hex(x) for x in hi_], flush=True)
    finally:
        usb.close()

if __name__ == "__main__":
    main()
