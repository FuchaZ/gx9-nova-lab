#!/usr/bin/env python3
"""Q1: 固件自身调用 OpenVG 的全清单（按目标函数聚类）。

这是"GX9 能不能用 OpenVG"最直接的实证：固件自己就在用。
同时能反推每个 VG API 的签名（从调用点看参数怎么摆）。
"""
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()

VG_IMPL = (0x848D3000, 0x848D6000)


def dump_callsite(site, back=6):
    """从 site 往回看几条指令，还原参数。"""
    start = site - back * 4
    r = G.dis(start, 4 * (back + 1), back + 1)
    for a, b, t in r:
        mark = "  <<<" if a == site else ""
        print(f"      {a:08X}  {b:<12} {t}{mark}")


def main():
    calls, jumps = T.scan()
    print(f"全镜像 BL {sum(len(v) for v in calls.values())}, 目标 {len(calls)}")

    tgts = sorted(t for t in calls if VG_IMPL[0] <= t < VG_IMPL[1])
    print(f"\n指向 VG 实现簇（{VG_IMPL[0]:08X}..{VG_IMPL[1]:08X}）的目标：{len(tgts)} 个")
    for t in tgts:
        sites = sorted(calls[t])
        inside = [s for s in sites if 0x847F0000 <= s < 0x84C30000]
        outside = [s for s in sites if not (0x847F0000 <= s < 0x84C30000)]
        print(f"\n  {t:08X}  共 {len(sites)} 处 (postboot1 {len(inside)} / program {len(outside)})")
        for s in sites[:6]:
            print(f"    call@{s:08X}")


if __name__ == "__main__":
    main()
