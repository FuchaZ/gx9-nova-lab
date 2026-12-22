#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 三键入口 · 硬件位旁路（RAM 字面量补丁，service mode，04DA:2370）

## 原理

三键入口 `0x83F7901E` 的两个放行条件各读一个硬件位：

    [0x7F093080] bit5 必须为 0     ← 基址来自字面量 0x83F790EC（原值 0x7F093000）
    [0x7F088010] bit2 必须为 0     ← 基址来自字面量 0x841E7E6C（原值 0x7F088000）

这里**不改指令**，只把这两个字面量改指向程序代码区里一个固定的半字，让读到的位恒为 0：

    0x841E7E6C: 0x7F088000 -> 0x841E7E32   (读 [0x841E7E42] = 0x4A0A，bit2 = 0)
    0x83F790EC: 0x7F093000 -> 0x83F78FAE   (读 [0x83F7902E] = 0xF04F，bit5 = 0)

为什么这样能生效而之前改指令不行：`0x9c` 是 CPU 的 `strh`（`0x853FB4D8`），写进去的数据
走 D-cache；字面量加载也是 D-cache 读，同一个缓存行，CPU 立刻看到新值。指令本身没动，
所以 I-cache 里是不是旧指令无关紧要。

## 安全性

- 纯 RAM，拔电池即消失。只影响三键入口（0x508 / 0x510）和按键判定里的同一道门。
- 两个新基址都落在已验证可读的 program 代码区，目标半字在官方明文与 RAM dump 中一致。
- 先写高半字再写低半字：中间态 0x841E8000 / 0x83F73000 也都在 RAM 里，读到也无害。
- 写前校验原值，不符即停；写后逐字回读。

## 用法

    python usb/gx9_gate_patch.py              # 只打印帧
    python usb/gx9_gate_patch.py --send       # 打补丁
    python usb/gx9_gate_patch.py --send --restore   # 写回原值
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

_DLL_CANDIDATES = [
    os.environ.get("GX80_LIBUSB", ""),
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Escrcpy\resources\extra\win\scrcpy\libusb-1.0.dll"),
]
for _c in _DLL_CANDIDATES:
    if _c and Path(_c).is_file():
        _d = str(Path(_c).parent)
        if _d not in os.environ.get("PATH", ""):
            os.environ["PATH"] = _d + os.pathsep + os.environ.get("PATH", "")
        _FOUND_DLL = _c
        break
else:
    _FOUND_DLL = None

import ctypes.util as _cu  # noqa: E402
_orig_find = _cu.find_library


def _find(n):
    if n in ("usb-1.0", "libusb-1.0") and _FOUND_DLL:
        return _FOUND_DLL
    return _orig_find(n)


_cu.find_library = _find

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gx80_usb_probe import LibUSB, check_reply, checksum, read_packet, word_reply  # noqa: E402

VID, PID = 0x04DA, 0x2370
CONTROL_ADDR = 0x83E80000
CONTROL_HEAD = bytes.fromhex("74f09fe5b02f10ee032002e29f00a0e3")
ACK = bytes.fromhex("0800ff01000000000000000000000000")

# (字面量地址, 原值, 补丁值, 说明)
PATCHES = (
    (0x841E7E6C, 0x7F088000, 0x841E7E32, "第二道门 bit2 (0x7F088010) 旁路"),
    (0x83F790EC, 0x7F093000, 0x83F78FAE, "第一道门 bit5 (0x7F093080) 旁路"),
)


def read_frame(addr: int) -> bytes:
    p = bytearray(16)
    p[0] = 8
    p[2] = 0xFF
    p[3] = 0x9B
    p[4:8] = addr.to_bytes(4, "little")
    p[14] = checksum(p)
    return bytes(p)


def write_frame(addr: int, value: int) -> bytes:
    p = bytearray(16)
    p[0] = 8
    p[2] = 0xFF
    p[3] = 0x9C
    p[4:8] = addr.to_bytes(4, "little")
    p[8:10] = (value & 0xFFFF).to_bytes(2, "little")
    p[14] = checksum(p)
    return bytes(p)


def read_half(usb: LibUSB, addr: int) -> int:
    data = usb.exchange(read_frame(addr), 8, 16, 0.05)
    if data[:4] != b"\x08\0\xff\x36":
        raise RuntimeError(f"0x9b @0x{addr:08x} -> {data.hex(' ')}")
    return word_reply(data)


def read_u32(usb: LibUSB, addr: int) -> int:
    return read_half(usb, addr) | (read_half(usb, addr + 2) << 16)


def write_half(usb: LibUSB, addr: int, value: int) -> None:
    data = usb.exchange(write_frame(addr, value), 8, 16, 0.05)
    if data != ACK:
        raise RuntimeError(f"0x9c @0x{addr:08x} 应答异常: {data.hex(' ')}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--send", action="store_true")
    ap.add_argument("--restore", action="store_true", help="写回原值而不是补丁值")
    args = ap.parse_args()

    if not args.send:
        for addr, old, new, note in PATCHES:
            target = old if args.restore else new
            print(f"{note}")
            print(f"  校验读 0x9b @0x{addr:08x}: {read_frame(addr).hex(' ')}  (应为 0x{old:08x})")
            print(f"  写高半字 @0x{addr + 2:08x} <- 0x{(target >> 16) & 0xFFFF:04x}: "
                  f"{write_frame(addr + 2, target >> 16).hex(' ')}")
            print(f"  写低半字 @0x{addr:08x} <- 0x{target & 0xFFFF:04x}: "
                  f"{write_frame(addr, target & 0xFFFF).hex(' ')}")
        print("dry-run: nothing sent")
        return 0

    usb = LibUSB()
    try:
        usb.open(VID, PID)
        print(f"已连接 {VID:04X}:{PID:04X}")
        blk = check_reply(usb.exchange(read_packet(CONTROL_ADDR), 1, 1030, 0.05))
        if blk[:16] != CONTROL_HEAD:
            raise RuntimeError("对照块与已知启动代码不一致，停止")

        cur = {a: read_u32(usb, a) for a, _, _, _ in PATCHES}
        for addr, old, new, note in PATCHES:
            print(f"{note}: 当前 0x{cur[addr]:08x}")
            if args.restore:
                if cur[addr] not in (old, new):
                    raise RuntimeError(f"0x{addr:08x} 既不是原值也不是补丁值，拒绝覆盖")
            elif cur[addr] != old:
                raise RuntimeError(f"0x{addr:08x} 当前值不是原值 0x{old:08x}，停止（已打过补丁？）")

        for addr, old, new, note in PATCHES:
            target = old if args.restore else new
            write_half(usb, addr + 2, target >> 16)      # 高半字先行，中间态仍在 RAM 内
            time.sleep(0.05)
            write_half(usb, addr, target & 0xFFFF)
            time.sleep(0.05)
            after = read_u32(usb, addr)
            print(f"  0x{addr:08x}: 0x{cur[addr]:08x} -> 0x{after:08x} "
                  f"{'OK' if after == target else '回读不符!'}")
            if after != target:
                raise RuntimeError("回读不符，建议立即 --restore 或拔电池")
        print("完成。" + ("已写回原值。" if args.restore else
                         "现在可以关机、按住 AF/AE LOCK + PLAYBACK + ↑ 开机观察。"))
        return 0
    except Exception as exc:
        print(f"\n中断: {type(exc).__name__}: {exc}")
        return 1
    finally:
        usb.close()


if __name__ == "__main__":
    raise SystemExit(main())
