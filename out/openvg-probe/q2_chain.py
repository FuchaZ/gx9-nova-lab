#!/usr/bin/env python3
"""Q2: 用 BL 目标 + 序言验证 识别函数入口，回溯 VG 绘制代码的调用链。

比"纯序言扫描"稳健：候选入口 = 所有被 BL 到的地址（union 序言命中），
再逐个向下验证首指令确实是 push{..lr} 或 add.w/sub sp 形态。
"""
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
ENTRY_CANDIDATES = set(CALLS) | set(JUMPS)


def is_prologue(addr):
    r = G.dis(addr, 8, 2)
    if not r:
        return False
    t = r[0][2]
    if t.startswith("push") and "lr" in t:
        return True
    if t.startswith("sub") and "sp" in t:
        return True
    return False


def callers(addr):
    return sorted(set(CALLS.get(addr, [])))


def func_of(addr, max_back=0x4000):
    """向前找最近的真函数入口（候选集合内 + 序言验证）。"""
    cands = sorted(e for e in ENTRY_CANDIDATES if addr - max_back <= e <= addr)
    for e in reversed(cands):
        if is_prologue(e):
            return e
    return None


def trace(start, depth=3, max_show=8):
    """向上追溯调用链。"""
    seen = set()
    frontier = [(start, 0)]
    while frontier:
        addr, d = frontier.pop(0)
        if d > depth or addr in seen:
            continue
        seen.add(addr)
        cs = callers(addr)
        f = func_of(addr)
        tag = "函数入口" if f == addr else f"属函数 {f:08X}" if f else "未归属"
        print(f"{'  ' * d}0x{addr:08X}  ({tag})  调用者 {len(cs)}")
        for c in cs[:max_show]:
            fc = func_of(c)
            print(f"{'  ' * (d + 1)}<- 0x{c:08X}  在函数 {fc:08X}" if fc else f"{'  ' * (d + 1)}<- 0x{c:08X}")
            frontier.append((c, d + 1))


if __name__ == "__main__":
    import sys
    targets = [int(a, 16) for a in sys.argv[1:]] or [0x847FF624, 0x847FD316]
    for t in targets:
        print("=" * 74)
        print(f"调用链回溯：0x{t:08X}")
        print("=" * 74)
        trace(t)
        print()
