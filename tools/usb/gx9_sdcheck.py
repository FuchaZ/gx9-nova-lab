#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 只读判定探针 —— 回答「SD 卡启动通路是否存在」和「blob 洞运行期是否被写」。

全程只读，不写任何内存/flash/SD。所有地址都过 usb/gx9_loader_probe 的白名单。

用法：
    python usb/gx9_sdcheck.py                 # 默认三项检查
    python usb/gx9_sdcheck.py marker          # 只看 SD 启动通路（需先在卡上放 TESTLDR.BIN）
    python usb/gx9_sdcheck.py hole            # 只看 blob 洞运行期是否被写
    python usb/gx9_sdcheck.py version         # 只看 version word

三项检查各自回答什么：

  1. marker   —— 卡上放一个已知内容的 TESTLDR.BIN，开机后读 0x80000000。
                 内存里出现该内容 → GX9 有「挂载即加载卡上文件」的通路（路线 B 可行）。
                 没有 → 该通路不成立，只能走「编进 program」（路线 A）。
  2. hole     —— 反复读 0x83E80000 那个 1 KiB 块，看 0x83E80160 起的 17 字节是否稳定。
                 稳定  → 静态内容，可作为 blob 洞。
                 变化  → 运行期被内存管理使用，洞不可用。
  3. version  —— 读 version word 候选位置（GX80 在 0xa0002，GX9 未知），
                 配合 program 镜像里的 0x0150/0x0151 字面量缩小范围。

⚠️ 安全：白名单里只有 0x80000000..0x84800000 与 0x90000000..0x94000000。
   0x40000000 / 0x70000000..0x80000000 一律拦截（读它会冻结相机）。
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

# 复用 gx9_loader_probe 的 libusb 定位 + 白名单 + 协议
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gx9_loader_probe as P  # noqa: E402

PORT = P.LibUSB()
VID, PID = P.VID, P.PID

# ---- 判定用常量 ----
HOLE_LO, HOLE_HI = 0x83E80160, 0x83EA0000
HOLE_WINDOW_BYTES = 0x40          # 看洞开头 64 字节就够

# 官方明文里洞开头本应是全 0xFF
HOLE_EXPECTED = b"\xff" * HOLE_WINDOW_BYTES

# SD 通路检测：卡上放 TESTLDR.BIN，内容为下面这 32 字节（好认、不像正常数据）
MARKER = bytes.fromhex("4e4f5641c0de1234deadbeef5a5a0f1e9e3779b97f4a7c15f39cc0605cedc834")


def read_block(addr: int) -> tuple[int, bytes]:
    """读 addr 所在的 1 KiB 对齐块，返回 (块基址, 数据)。"""
    P.check_forbidden(addr)
    block = addr & ~0x3FF
    data = P.check_reply(PORT.exchange(P.read_packet(block), 1, 1030, 0.05))
    return block, data


def read_bytes(addr: int, n: int) -> bytes:
    """跨块读 n 字节。"""
    out = bytearray()
    cur = addr & ~0x3FF
    while len(out) < n + (addr - cur):
        blk, data = read_block(cur)
        if blk != cur:
            raise RuntimeError(f"块基址不符：要 {cur:#x} 得 {blk:#x}")
        out += data
        cur += 0x400
        if len(out) > 0x10000:      # 安全上限
            break
    start = addr - (addr & ~0x3FF)
    return bytes(out[start:start + n])


# ---------------------------------------------------------------- 检查 1
def check_marker() -> bool:
    print("=== 检查 1：SD 卡启动通路（marker）===")
    print(f"前提：SD 卡根目录放了 TESTLDR.BIN，内容为")
    print(f"      {MARKER.hex()}")
    print()
    # 先读对照点，确认链路
    try:
        blk, base = read_block(0x83E80000)
        want = b"\x74\xf0\x9f\xe5\xb0\x2f\x10\xee"     # program 启动代码
        ok = base[:8] == want
        print(f"对照点 0x83E80000: {'✅ 正常' if ok else '⚠️ 内容不符，判读需谨慎'}  {base[:8].hex(' ')}")
        if not ok:
            print("   → 地址映射异常，后续结论不可信。停止。")
            return False
    except Exception as e:
        print(f"⛔ 对照点读取失败：{type(e).__name__}: {e}")
        print("   检查：相机是否在 service mode / 线是否直连 / WinUSB 是否绑定。")
        return False

    print()
    # 扫描 0x80000000..0x80200000 找 marker（GX80 的 loader 就加载在这个范围）
    lo, hi = 0x80000000, 0x80200000
    found = []
    a = lo
    t0 = time.time()
    while a < hi:
        try:
            blk, data = read_block(a)
        except Exception as e:
            print(f"  {a:#010x} 读失败: {type(e).__name__}")
            a += 0x400
            continue
        if MARKER in data:
            found.append((blk, data.index(MARKER)))
        else:
            # marker 可能跨块，检查尾部
            tail = data[-(len(MARKER) - 1):] if len(data) >= len(MARKER) else b""
            if tail and (tail + b"\x00" * len(MARKER)).find(MARKER) == 0:
                pass
        a += 0x400
    dt = time.time() - t0
    print(f"扫完 {lo:#010x}..{hi:#010x}（{dt:.1f}s）")

    if found:
        print()
        print("★ 找到 marker！GX9 存在「挂载卡后加载卡上文件」的通路。")
        for blk, off in found:
            print(f"   @ {blk + off:#010x}")
        print()
        print("→ 路线 B 可行：可以照搬 NOVA 的 SD loader 设计。")
        return True

    print()
    print("✗ 未找到 marker。")
    print("  结论：GX9 没有把卡上的 TESTLDR.BIN 加载到 0x80000000..0x80200000。")
    print("  但注意：这不代表通路完全不存在——文件可能被加载到别处，或需要特定文件名。")
    print("  建议：再用官方 updater 的命名规则试一次（a:\\<型号>.upd 形式）。")
    return False


# ---------------------------------------------------------------- 检查 2
def check_hole() -> None:
    print("=== 检查 2：blob 洞运行期是否被写（hole）===")
    print(f"范围 {HOLE_LO:#010x}..{HOLE_HI:#010x}，看开头 {HOLE_WINDOW_BYTES} 字节")
    print()
    results = []
    for i in range(3):
        try:
            data = read_bytes(HOLE_LO, HOLE_WINDOW_BYTES)
        except Exception as e:
            print(f"  第 {i+1} 次读取失败：{type(e).__name__}: {e}")
            return
        results.append(data)
        print(f"  第 {i+1} 次: {data[:32].hex(' ')}")
        if i < 2:
            time.sleep(2.0)

    print()
    stable = all(r == results[0] for r in results)
    all_ff = all(b == 0xFF for b in results[0])

    if all_ff:
        print("✅ 全 0xFF，与官方明文一致 → 洞**当前**未被写。")
        print("   （仍需：开关机一次后再测，确认不是「此刻恰好还没写」）")
    elif stable:
        print("⚠️ 非全 0xFF，但三次读一致 → 静态内容，不是运行期临时数据。")
        print(f"   实际内容：{results[0][:32].hex(' ')}")
        print("   与官方明文对比：")
        print(f"   官方：{HOLE_EXPECTED[:32].hex(' ')}")
        diff = [i for i, (a, b) in enumerate(zip(results[0], HOLE_EXPECTED)) if a != b]
        print(f"   差异字节数：{len(diff)}，位置：{[hex(HOLE_LO + i) for i in diff[:10]]}")
    else:
        print("❌ 三次读不一致 → 这段在运行期被改写！")
        print("   → blob 洞**不可用**，往这里放 payload 会被覆盖或破坏数据。")
        for i, r in enumerate(results):
            print(f"   第 {i+1} 次: {r[:32].hex(' ')}")


# ---------------------------------------------------------------- 检查 3
def check_version() -> None:
    print("=== 检查 3：version word（决定能否回滚）===")
    print("GX80 的 version word 在 0xa0002（2 字节）。GX9 位置未知，先按同构假设试。")
    print()
    # GX80 的 0xa0002 是 program linked 地址空间，服务地址 = +0x80000000 - 0x20000
    # 但 GX9 的 program linked 基址是 0x03E80000，所以同构位置是 0x80000000+0x080002?
    # 更稳妥：直接看 GX9 program 里 0x0150/0x0151 字面量附近的代码，找谁以 u16 读它
    cands = []
    try:
        blk, base = read_block(0x83E80000)
        print(f"对照 0x83E80000: {base[:8].hex(' ')}  {'✅' if base[:8] == b'\x74\xf0\x9f\xe5\xb0\x2f\x10\xee' else '⚠️'}")
    except Exception as e:
        print(f"对照点读取失败：{type(e).__name__}: {e}")
        return

    # 试读 GX80 同构位置：GX80 program linked 0x20000，GX9 0x3E80000
    # GX80 的 0xa0002 若按「program 起点 + 偏移」算 = 0x20000 + 0x80002？不对。
    # 实际 0xa0002 是绝对服务地址（GX80 program 加载在 0x80xxxxxx 区）。
    # 先试几个 GX9 候选：
    for addr, label in [
        (0x80A00002, "GX80 同构（0xa0002 服务地址）"),
        (0x840A0002, "program 内偏移 +0x220002"),
    ]:
        try:
            raw = read_bytes(addr, 2)
            v = int.from_bytes(raw, "little")
            print(f"  {addr:#010x} [{label}] = {v:#06x}")
            if v in (0x0150, 0x0151, 0x0152, 0x0130, 0x0120):
                cands.append((addr, v))
        except SystemExit:
            print(f"  {addr:#010x} [{label}] 被白名单拦截")
        except Exception as e:
            print(f"  {addr:#010x} [{label}] 读取失败：{type(e).__name__}")

    print()
    if cands:
        print("★ 找到像 version word 的值：")
        for addr, v in cands:
            print(f"   {addr:#010x} = {v:#06x}")
        print("→ 若为 0x0150，说明官方包 header 0x0151 是 +1；用 0x0152 造包可回滚到原厂。")
        print("→ 若为 0x0151，用 0x0152 造包也可以，但 Remove NOVA 需要原厂包 header 也 > 0x0151。")
    else:
        print("未定位到 version word。")
        print("下一步：在 program 里找读它的代码（u16 load），而非盲试地址。")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="?", default="all",
                    choices=["all", "marker", "hole", "version"])
    args = ap.parse_args()

    try:
        PORT.open(VID, PID)
    except Exception as e:
        print(f"⛔ 打不开相机 USB：{type(e).__name__}: {e}")
        print("   检查：service mode / WinUSB 绑定 / 线直连（非 hub）/ 没有别的程序占用。")
        return 1

    try:
        if args.what in ("all", "hole"):
            check_hole()
            print()
        if args.what in ("all", "marker"):
            check_marker()
            print()
        if args.what in ("all", "version"):
            check_version()
    finally:
        try:
            PORT.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
