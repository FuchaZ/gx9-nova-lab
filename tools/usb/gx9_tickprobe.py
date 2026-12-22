#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 sys_ticks 单调性验证（纯只读）。

目的：静态分析试了 9 条判据都没能定位 sys_ticks。本脚本改用**真机行为**判定：
      tick 计数器的本质特征是「只升不降」。同一地址隔一段时间读两次，
      递增的那个就是 tick，不变或乱跳的不是。

为什么这是决定性的：
      静态判据全在猜「形态」，而单调递增是无法伪装的语义特征。
      同时还能顺带排除「被别的模块周期性改写」的候选。

用法：
    python usb/gx9_tickprobe.py            # 默认 4 轮，每轮间隔 1.5 秒
    python usb/gx9_tickprobe.py --rounds 8 --gap 2.0

⚠️ 只读。所有地址过白名单（已含 RAM 工作区 0x85C00000..0x87000000）。
⚠️ service mode 4 分钟自动关机，且 USB 读取不重置计时器 —— 必须每 1-2 分钟点触屏。
"""
from __future__ import annotations

import argparse
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gx9_loader_probe as P  # noqa: E402

PORT = P.LibUSB()
VID, PID = P.VID, P.PID

# 候选 (linked 地址, 说明)。运行时 = linked + 0x80000000
CANDS = [
    (0x05ED1BE0, "dly_tsk 内部自增点（0x841B2FA4 序列）", "u32"),
    (0x0613B0E2, "高频无参叶子函数的读取目标（x710，ldrh）", "u16"),
    (0x05EC0B4C, "0x841B2EB4 读取的硬件状态", "u16"),
    (0x05ECB188, "锁保护读取的高频全局", "u32"),
    (0x05EC6328, "锁保护读取的高频全局（另一）", "u32"),
    (0x06137C90, "结构基址：清零点用", "u32"),
    (0x06126B28, "结构基址：另一清零点", "u32"),
    (0x0634FCB8, "settings 本体", "u32"),
]

# 对照点：已知稳定的镜像区（用于证明链路正常）
BASELINE = 0x83E80000
BASELINE_WANT = bytes.fromhex("74f09fe5b02f10ee032002e29f00a0e3")


def read_u32(addr: int) -> int | None:
    """读 1 KiB 块，返回 addr 处的 u32。失败返回 None。"""
    try:
        blk = addr & ~0x3FF
        data = P.check_reply(PORT.exchange(P.read_packet(blk), 1, 1030, 0.05))
        off = addr - blk
        return struct.unpack_from("<I", data, off)[0]
    except SystemExit:
        raise
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=4, help="读几轮（默认 4）")
    ap.add_argument("--gap", type=float, default=1.5, help="轮间间隔秒（默认 1.5）")
    args = ap.parse_args()

    try:
        PORT.open(VID, PID)
    except Exception as e:
        print(f"⛔ 打不开相机 USB：{type(e).__name__}: {e}")
        print("   检查：service mode 是否已进？USB 线直连？Zadig 绑定 WinUSB？")
        return 1

    try:
        # 1) 对照点：证明链路正常、地址映射正确
        print("=== 对照点校验（链路 + 地址映射）===")
        got = read_u32(BASELINE)
        if got is None:
            print("⛔ 对照点读不到 → USB 链路有问题，停止。")
            return 1
        raw = struct.pack("<I", got)
        # 读 16 字节比对
        blk = BASELINE & ~0x3FF
        data = P.check_reply(PORT.exchange(P.read_packet(blk), 1, 1030, 0.05))
        head = data[BASELINE - blk: BASELINE - blk + len(BASELINE_WANT)]
        ok = head == BASELINE_WANT
        print(f"  0x{BASELINE:08x}: {head.hex(' ')}  {'✅ 与已知内容一致' if ok else '⚠️ 不一致！'}")
        if not ok:
            print("  地址映射异常，结论不可信。停止。")
            return 1
        print()

        # 2) 采集
        print(f"=== 单调性采集：{args.rounds} 轮，间隔 {args.gap}s ===")
        print("（service mode 4 分钟自动关机，请每 1-2 分钟点触屏保活）\n")

        series: dict[int, list[int | None]] = {g: [] for g, _, _ in CANDS}
        for r in range(args.rounds):
            t0 = time.time()
            for g, _note, _w in CANDS:
                series[g].append(read_u32(g + 0x80000000))
            print(f"  第 {r+1}/{args.rounds} 轮完成 ({(time.time()-t0)*1000:.0f} ms)")
            if r + 1 < args.rounds:
                time.sleep(args.gap)
        print()

        # 3) 判定
        print("=" * 76)
        print(f"{'候选':>12}  {'说明':<34} {'单调?':^6}  值序列")
        print("-" * 76)
        verdicts = []
        for g, note, width in CANDS:
            vals = series[g]
            if any(v is None for v in vals):
                print(f"  {g + 0x80000000:#010x}  {note[:34]:<34} {'读失败':^6}  {vals}")
                verdicts.append((g, note, "读失败", vals))
                continue

            diffs = [b - a for a, b in zip(vals, vals[1:])]
            # 单调递增：每步差 > 0（用无符号 wrap 语义处理溢出）
            mono = all(d > 0 for d in diffs) if diffs else False
            # 也接受 32 位回绕：差为负数但绝对值很大
            if not mono and diffs:
                as_signed = [d if d < 0x80000000 else d - 0x100000000 for d in diffs]
                mono = all(d > 0 for d in as_signed)
            steps = "  +".join(str(d if d < 0x80000000 else d - 0x100000000) for d in diffs)

            if len(set(vals)) == 1:
                mark = "不变"
            elif mono:
                mark = "★递增"
            else:
                mark = "乱跳"
            shown = " ".join(f"{v:#010x}" for v in vals)
            print(f"  {g + 0x80000000:#010x}  {note[:34]:<34} {mark:^6}  {shown}")
            if mono:
                print(f"  {'':>12}  每次增量: {steps}")
            verdicts.append((g, note, mark, vals))

        print()
        print("=" * 76)
        winners = [v for v in verdicts if v[2] == "★递增"]
        if winners:
            print("✅ 找到单调递增的候选 —— 这就是 sys_ticks（或它读的计数器）：")
            for g, note, _m, vals in winners:
                print(f"     linked {g:#010x}  运行时 {g + 0x80000000:#010x}")
                print(f"     {note}")
                print(f"     增量: {vals}")
            print()
            print("下一步：确认它的调用者形态，然后与 NOVA 的 p_ticks() 对接。")
            print("顺便：若增量与实测间隔接近 ms 数，可再次佐证单位=毫秒。")
        else:
            print("❌ 本轮没有监测到单调递增的候选。")
            print("   可能原因：")
            print("   · tick 计数器不在这些候选里（需要扩充候选集）")
            print("   · 增量太小，读间隔内没变化（试 --gap 5 拉长间隔）")
            print("   · 该地址被周期性重置（说明不是自由运行的计数器）")
            print()
            print("   建议：用 --gap 5 --rounds 3 重跑，或加更多候选。")

        # 4) 稳定性补充：同一地址连读两次是否一致（排除「活跃改写」）
        print()
        print("=== 补充：其余候选的活跃度 ===")
        for g, note, mark, vals in verdicts:
            if mark in ("不变", "乱跳"):
                changes = sum(1 for a, b in zip(vals, vals[1:]) if a != b)
                print(f"  {g + 0x80000000:#010x}  {mark}  （{changes}/{len(vals)-1} 次间有变化）")
        return 0
    finally:
        try:
            PORT.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
