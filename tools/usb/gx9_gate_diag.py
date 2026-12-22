#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 三键更新入口 · 只读诊断（service mode，04DA:2370）

只发只读命令：`0x5c`（1 KiB 读，仅作对照）和 `0x9b`（半字读）。**不写任何东西。**

## 读的是什么

固件里有一个周期运行的键扫描任务（`0x841B58A6`，入参 = `0x062191A8`），它每周期把
几个硬件输入和按键解码结果存进 RAM。这里按 CPU 实际使用的虚拟地址（字面量里的低位
地址，不加 0x80000000）去读它们：

| 地址 | 含义 | 依据 |
|---|---|---|
| `0x062191A8` | 扫描上下文 `+0x00`：消抖后的合并键掩码 (u32) | `0x841B59F0 str r1,[r4]` |
| `0x062191B5` | 上下文 `+0x0D`：`!(0x7F093080 bit5)`，**1 = 三键入口第一道门放行** | `0x841B5AF4..0x841B5B00` |
| `0x062191BE` | 上下文 `+0x16`：`!(0x7F083010 bit2)`（另一块 GPIO 的同类输入） | `0x841B5B0C..0x841B5B18` |
| `0x0621935A/5C/5E` | 三路按键 ADC 原始值（`keys+0x1E/+0x20/+0x22`） | `0x841B5DE6` 等 |
| `0x05ECA8D0` | 第二道门（`0x7F088010` bit2）的 RAM 镜像：bit0 = 1 表示 bit2 为 0 | `0x841E7DE0` |
| `0x05ECAC63` | 键扫描任务对 bit2 的 10 次采样缓存，1 = bit2 为 0 | `r6=0x05ECAC60`，`[r6+3]` |
| `0x05ECAC90` | 消抖后的方向键掩码 (u32)，`0x008` = ↑ | `[r6+0x30]`，`0x841B597C` |

## 用法

    python usb/gx9_gate_diag.py            # 只打印帧，不碰相机
    python usb/gx9_gate_diag.py --send     # 读一次快照
    python usb/gx9_gate_diag.py --send --hold 25   # 快照后连续采样 25 秒按键原始值

⚠️ service mode 约 4 分钟自动关机，USB 读取不重置计时器。读不到预期位置时相机可能
假死，拔电池即恢复（本项目此前两次都是这样恢复的，无永久损坏）。
"""
from __future__ import annotations

import argparse
import ctypes.util as _cu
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

_orig_find = _cu.find_library


def _find(n):
    if n in ("usb-1.0", "libusb-1.0") and _FOUND_DLL:
        return _FOUND_DLL
    return _orig_find(n)


_cu.find_library = _find

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gx80_usb_probe import LibUSB, check_reply, checksum, read_packet, word_reply  # noqa: E402

VID, PID = 0x04DA, 0x2370

# 对照基准：program 启动代码，已知可读（usb/gx9_loader_probe.py 的 BASELINES）
CONTROL_ADDR = 0x83E80000
CONTROL_HEAD = bytes.fromhex("74f09fe5b02f10ee032002e29f00a0e3")

CTX = 0x062191A8      # 键扫描上下文
KEYS = 0x0621933C     # 按键原始值结构
MIRROR = 0x05ECA8D0   # bit2 镜像
MISC = 0x05ECAC60     # 键扫描杂项（+3 = bit2 缓存，+0x30 = 方向键掩码）


def half_request(addr: int) -> bytes:
    p = bytearray(16)
    p[0] = 8
    p[2] = 0xFF
    p[3] = 0x9B
    p[4:8] = addr.to_bytes(4, "little")
    p[14] = checksum(p)
    return bytes(p)


def read_half(usb: LibUSB, addr: int, delay: float = 0.05) -> int:
    """0x9b：读指定地址的 2 字节。非 0x36 应答直接抛出（调用方决定是否继续）。"""
    data = usb.exchange(half_request(addr), 8, 16, delay)
    if data[:4] != b"\x08\0\xff\x36":
        raise RuntimeError(f"0x9b @0x{addr:08x} -> {data.hex(' ')}")
    return word_reply(data)


def read_u32(usb: LibUSB, addr: int) -> int:
    return read_half(usb, addr) | (read_half(usb, addr + 2) << 16)


def describe(addr: int, value: int, note: str) -> str:
    return f"  0x{addr:08x} = 0x{value:04x}   {note}"


def snapshot(usb: LibUSB, verbose: bool = True) -> dict:
    out = {}
    # ---- 对照：已知可读的 program 启动代码 ----
    blk = check_reply(usb.exchange(read_packet(CONTROL_ADDR), 1, 1030, 0.05))
    if blk[:16] != CONTROL_HEAD:
        raise RuntimeError("对照块与已知内容不一致，地址映射可能不对，停止")
    print(f"对照 0x{CONTROL_ADDR:08x}: 与已知启动代码逐字节一致")

    # ---- 上下文结构 ----
    ctx = bytearray()
    for i in range(0, 0x30, 2):
        ctx += read_half(usb, CTX + i).to_bytes(2, "little")
    out["ctx"] = bytes(ctx)
    if verbose:
        print(f"键扫描上下文 0x{CTX:08x}..+0x30: {out['ctx'].hex(' ')}")
        print(f"  +0x00 合并键掩码      = 0x{int.from_bytes(ctx[0:4], 'little'):08x}")
        print(f"  +0x0D !(bit5)        = {ctx[0x0D]}   ← 1 = 第一道门放行，0 = 被 bit5 拦")
        print(f"  +0x16 !(0x7F083010.2)= {ctx[0x16]}")

    # ---- 按键原始值 ----
    keys = bytearray()
    for i in range(0x10, 0x28, 2):
        keys += read_half(usb, KEYS + i).to_bytes(2, "little")
    out["keys"] = bytes(keys)
    if verbose:
        print(f"按键结构 0x{KEYS:08x}+0x10..+0x28: {out['keys'].hex(' ')}")
        print(f"  raw +0x1E = 0x{int.from_bytes(keys[0x0E:0x10], 'little'):04x}"
              f"   raw +0x20 = 0x{int.from_bytes(keys[0x10:0x12], 'little'):04x}"
              f"   raw +0x22 = 0x{int.from_bytes(keys[0x12:0x14], 'little'):04x}   ← +0x22 是方向键 ADC")

    # ---- bit2 镜像与缓存 ----
    mirror = read_half(usb, MIRROR)
    misc = bytearray()
    for i in range(0, 0x40, 2):
        misc += read_half(usb, MISC + i).to_bytes(2, "little")
    out["mirror"] = mirror
    out["misc"] = bytes(misc)
    dirs = int.from_bytes(misc[0x30:0x34], "little")
    if verbose:
        print(f"bit2 镜像 0x{MIRROR:08x} = 0x{mirror:04x}   bit0={mirror & 1} ← 1 = 第二道门放行")
        print(f"键扫描杂项 0x{MISC:08x}..+0x40: {out['misc'].hex(' ')}")
        print(f"  +0x03 bit2 采样缓存  = {misc[3]}   ← 1 = bit2 为 0")
        print(f"  +0x30 方向键掩码     = 0x{dirs:08x}   bit3(0x008)=↑ {(dirs >> 3) & 1}")
    return out


def hold(usb: LibUSB, seconds: float) -> None:
    print(f"\n连续采样 {seconds:.0f} 秒：请按住 ↑ 键 3–5 秒再松开（只打印变化的采样）")
    t0 = time.time()
    last = None
    while time.time() - t0 < seconds:
        a = read_half(usb, KEYS + 0x1E)
        b = read_half(usb, KEYS + 0x20)
        c = read_half(usb, KEYS + 0x22)
        mask = read_u32(usb, MISC + 0x30)
        cur = (a, b, c, mask)
        if cur != last:
            print(f"  t={time.time() - t0:5.1f}s  raw=({a:#06x}, {b:#06x}, {c:#06x})  "
                  f"方向掩码=0x{mask:08x}  {'↑ 已识别' if mask & 8 else ''}")
            last = cur
        time.sleep(0.2)
    print("采样结束")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--send", action="store_true", help="真正打开 04DA:2370（默认只打印帧）")
    ap.add_argument("--hold", type=float, default=0.0, help="快照后连续采样按键的秒数")
    args = ap.parse_args()
    if not args.send:
        for a in (CONTROL_ADDR, CTX + 0x0C, MIRROR, MISC + 2):
            print(f"0x9b 帧 @0x{a:08x}: {half_request(a).hex(' ')}")
        print("dry-run: nothing sent")
        return 0
    usb = LibUSB()
    try:
        usb.open(VID, PID)
        print(f"已连接 {VID:04X}:{PID:04X}  libusb: {_FOUND_DLL or '(系统搜索)'}")
        snapshot(usb)
        if args.hold > 0:
            hold(usb, args.hold)
        return 0
    except Exception as exc:
        print(f"\n读取中断: {type(exc).__name__}: {exc}")
        print("若相机无响应：这是读到了未映射地址，拔电池 10 秒即恢复。")
        return 1
    finally:
        usb.close()


if __name__ == "__main__":
    raise SystemExit(main())
