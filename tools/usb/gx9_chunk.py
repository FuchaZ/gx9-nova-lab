#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 内存分块扫描（带进度 / 自动跳过失败块 / 断点续扫）

用法:
    python usb/gx9_chunk.py 0x83e80000 0x83f00000 [--gap 0.01] [--out prefix]

设计要点（踩坑换来的）:
  1. 每次只扫一小段，控制在 service mode 4 分钟定时器以内
  2. 失败块自动跳过，连续失败 N 次就停下（不要继续往死里打）
  3. 每块都打进度，能看到到哪了
  4. 支持 --start 续扫
"""
from __future__ import annotations

import argparse
import sys
import os
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
DLL = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Escrcpy\resources\extra\win\scrcpy\libusb-1.0.dll")
import ctypes.util as _cu
_o = _cu.find_library
_cu.find_library = lambda n: DLL if n in ("usb-1.0", "libusb-1.0") else _o(n)
from gx80_usb_probe import LibUSB, check_reply, read_packet  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "out" / "mem"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("lo", type=lambda s: int(s, 0))
    ap.add_argument("hi", type=lambda s: int(s, 0))
    ap.add_argument("--gap", type=float, default=0.01, help="每块之后的延迟（秒）")
    ap.add_argument("--out", default="chunk", help="输出文件前缀")
    ap.add_argument("--maxfail", type=int, default=5, help="连续失败几次就停")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    lo = args.lo & ~0x3FF
    size = args.hi - lo
    buf = bytearray(size)
    ok = bytearray(size)          # 1 = 读成功

    usb = LibUSB()
    try:
        usb.open(0x04DA, 0x2370)
        print(f"扫描 {lo:#x}..{lo+size:#x}  ({size//1024} 块, gap={args.gap}s)", flush=True)
        t0 = time.time()
        fails = 0
        n = 0
        a = lo
        while a < lo + size:
            off = a - lo
            try:
                d = check_reply(usb.exchange(read_packet(a), 1, 1030, args.gap))
                buf[off:off + 1024] = d[:1024]
                ok[off:off + 1024] = b"\x01" * 1024
                fails = 0
            except Exception as e:
                fails += 1
                print(f"  ✗ {a:#010x} 失败({fails}): {type(e).__name__}", flush=True)
                if fails >= args.maxfail:
                    print(f"  连续失败 {fails} 次，提前停止（相机可能卡住）", flush=True)
                    break
            a += 1024
            n += 1
            if n % 128 == 0:
                el = time.time() - t0
                rate = n / el if el else 0
                eta = (size // 1024 - n) / rate if rate else 0
                print(f"  ... {a:#010x}  {n} 块  {el:.0f}s  ETA {eta:.0f}s", flush=True)

        el = time.time() - t0
        good = sum(ok)
        print(f"\n完成: {n} 块, 成功 {good//1024} 块, 用时 {el:.1f}s", flush=True)

        p = OUT / f"{args.out}_{lo:08x}_{size:08x}.bin"
        p.write_bytes(bytes(buf))
        m = OUT / f"{args.out}_{lo:08x}_{size:08x}.okmap"
        m.write_bytes(bytes(ok))
        print(f"数据: {p}", flush=True)
        print(f"位图: {m}", flush=True)
        return 0 if good == size else 2
    except RuntimeError as e:
        print(f"✗ {e}", flush=True)
        return 1
    finally:
        usb.close()


if __name__ == "__main__":
    raise SystemExit(main())
