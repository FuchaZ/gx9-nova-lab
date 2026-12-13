#!/usr/bin/env python3
"""Q2: 以「最近的 BL 目标」为函数边界，向上追溯 UI 绘制层与 present 链。

理由：全镜像有 5.5 万个 BL 目标，凡是被 BL 到的地址几乎必然是函数入口。
对任意站点地址，取 <= 它的最大 BL 目标即为所在函数起点（比序言扫描稳健）。
"""
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
ENTRIES = sorted(set(CALLS) | set(JUMPS))


def func_start(addr):
    lo, hi = 0, len(ENTRIES) - 1
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        if ENTRIES[mid] <= addr:
            best = ENTRIES[mid]
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def callers(addr):
    return sorted(set(CALLS.get(addr, [])))


def chain(addr, depth=4, seen=None):
    """打印从 addr 向上 depth 层的调用图。"""
    if seen is None:
        seen = set()
    if depth == 0 or addr in seen:
        return
    seen.add(addr)
    fs = func_start(addr)
    cs = callers(fs) if fs else []
    print(f"{'  ' * (4 - depth)}0x{fs:08X}  调用者 {len(cs)}: {[hex(c) for c in cs[:8]]}")
    for c in cs[:8]:
        chain(c, depth - 1, seen)


if __name__ == "__main__":
    SITES = [0x847F2E46, 0x847F3314, 0x847F3454, 0x847F2E62, 0x847F309A,
             0x847F3164, 0x847F2F3E]
    for s in SITES:
        fs = func_start(s)
        print(f"\n=== 站点 {s:08X} 属函数 {fs:08X} ===")
        chain(s, depth=3)
