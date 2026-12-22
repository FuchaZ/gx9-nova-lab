#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 blob 候选区运行期验证（纯只读）。

对 program 里的每个候选擦除区，读若干采样点，判断运行期是否保持 0xFF。
静态检查（gx9_analyze.py holecheck）只能证明「没被代码引用」，
不能证明「运行期没被占用」——上一个洞就是这样翻车的。

用法：
    python usb/gx9_blobscan.py            # 扫全部候选（默认采样）
    python usb/gx9_blobscan.py --full     # 逐 KiB 全读（慢，但最准）

⚠️ 只读，所有地址过白名单（0x80000000..0x84800000）。
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gx9_loader_probe as P  # noqa: E402

PORT = P.LibUSB()
VID, PID = P.VID, P.PID

# 候选区：(起始, 长度, 名称)
CANDS = [
    (0x84758000, 622592, "A · program 尾部大块"),
    (0x83F20000, 262144, "B · program 中部"),
    (0x83E81000, 126976, "C · 紧邻原洞之后"),
]

SAMPLE = 0x40          # 每个采样点读多少字节
TIMES = 2              # 读几次（判断稳定性）


def read_block(addr: int) -> tuple[int, bytes]:
    P.check_forbidden(addr)
    blk = addr & ~0x3FF
    data = P.check_reply(PORT.exchange(P.read_packet(blk), 1, 1030, 0.05))
    return blk, data


def probe_region(lo: int, ln: int, full: bool) -> dict:
    """在区域内采样，返回统计。"""
    hi = lo + ln
    step = 0x400 if full else 0x4000        # 全读按 1 KiB 块，采样按 16 KiB
    pts = []
    a = lo
    while a < hi:
        try:
            blk, data = read_block(a)
            off = a - blk
            seg = data[off:off + SAMPLE]
            pts.append((a, seg))
        except SystemExit:
            raise
        except Exception as e:
            pts.append((a, None))
        a += step
    return {"pts": pts, "lo": lo, "hi": hi, "step": step}


def classify(pts) -> tuple[str, list]:
    """返回 (判定, 异常点列表)。"""
    bad = []
    err = 0
    for a, seg in pts:
        if seg is None:
            err += 1
            continue
        if any(b != 0xFF for b in seg):
            bad.append(a)
    if bad:
        return "❌ 运行期被写", bad
    if err == len(pts):
        return "⛔ 完全读不到", []
    if err:
        return "⚠️ 部分读失败（其余为 FF）", []
    return "✅ 全 FF", []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="逐 KiB 全读（慢）")
    args = ap.parse_args()

    try:
        PORT.open(VID, PID)
    except Exception as e:
        print(f"⛔ 打不开相机 USB：{type(e).__name__}: {e}")
        return 1

    try:
        # 先读对照点
        blk, base = read_block(0x83E80000)
        want = b"\x74\xf0\x9f\xe5\xb0\x2f\x10\xee"
        ok = base[:8] == want
        print(f"对照 0x83E80000: {'✅' if ok else '⚠️'} {base[:8].hex(' ')}")
        if not ok:
            print("地址映射异常，结论不可信。停止。")
            return 1
        print()

        results = []
        for lo, ln, name in CANDS:
            print(f"=== {name}  {lo:#010x}..{lo+ln:#010x} ({ln/1024:.0f} KiB) ===")
            r = probe_region(lo, ln, args.full)
            verdict, bad = classify(r["pts"])
            print(f"  采样 {len(r['pts'])} 点（步长 {r['step']//1024} KiB）")

            # 稳定性：选前几个点再读一次
            unstable = []
            for a, seg in r["pts"][:8]:
                if seg is None:
                    continue
                try:
                    blk2, d2 = read_block(a)
                    s2 = d2[a - blk2:a - blk2 + SAMPLE]
                    if s2 != seg:
                        unstable.append(a)
                except Exception:
                    pass
            if unstable:
                print(f"  ⚠️ 重读不一致（运行期在变）: {[hex(x) for x in unstable[:5]]}")

            print(f"  判定: {verdict}")
            if bad:
                print(f"  被写的点（前 10）: {[hex(x) for x in bad[:10]]}")
                # 展示第一个被写点
                a0 = bad[0]
                for a, seg in r["pts"]:
                    if a == a0 and seg:
                        print(f"    {a0:#010x}: {seg[:32].hex(' ')}")
                        break
            print()
            results.append((name, lo, ln, verdict))

        print("=" * 60)
        print("汇总：")
        usable = []
        for name, lo, ln, v in results:
            print(f"  {v:22}  {name}")
            if v.startswith("✅"):
                usable.append((lo, ln, name))
        print()
        if usable:
            print("可用候选（按大小排序）：")
            for lo, ln, name in sorted(usable, key=lambda x: -x[1]):
                print(f"  {lo:#010x}  {ln/1024:.0f} KiB   {name}")
            print()
            print("下一步：对这些区做静态引用检查（holecheck），再决定放 blob 的位置。")
        else:
            print("❌ 没有可用候选。需要重新考虑 blob 策略。")
    finally:
        try:
            PORT.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
