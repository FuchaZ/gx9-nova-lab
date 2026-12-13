#!/usr/bin/env python3
"""Q4 前置：确认 GX9 是否有 vgGeti / vgGetfv / vgGetPaint 这类"读状态"入口。

Luminol 的 overlay 依赖 13 个 vgGeti + 1 个 vgGetf + 1 个 vgGetfv + 2 个 vgGetPaint
来保存原生状态、画完再恢复。若 GX9 缺这些，HUD 会污染原生 UI 状态 —— 这是
可行性的关键分水岭。

判据：VG API 簇 (0x848D3000..0x848D6000) 内，找「按 param 号分支取字段」
形态的函数：cmp r1,#0x11xx 系列 + 从上下文结构读值返回。
"""
import bisect
from collections import Counter
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
MV = T.scan_movw()
VG_LO, VG_HI = 0x848D3000, 0x848D6000
ENTS = sorted(e for e in set(CALLS) | set(JUMPS) if VG_LO <= e < VG_HI)


def func_range(a):
    i = bisect.bisect_right(ENTS, a)
    return a, (ENTS[i] if i < len(ENTS) else VG_HI)


def scan_params():
    """统计每个函数内出现的 0x11xx / 0x14xx / 0x1Axx 参数号数量。"""
    out = {}
    for idx, e in enumerate(ENTS):
        nxt = ENTS[idx + 1] if idx + 1 < len(ENTS) else VG_HI
        params = []
        for site, imm, is_movt, rd in MV:
            if is_movt or not (e <= site < nxt):
                continue
            if 0x1100 <= imm <= 0x14FF or 0x1A00 <= imm <= 0x1BFF:
                params.append(imm)
        if params:
            out[e] = (nxt, sorted(set(params)))
    return out


if __name__ == "__main__":
    res = scan_params()
    print("=" * 84)
    print("VG 簇内含多个参数号常量的函数（vgGetXxx / vgSetXxx 的分支表特征）")
    print("=" * 84)
    for e, (nxt, params) in sorted(res.items(), key=lambda kv: -len(kv[1][1])):
        if len(params) < 3:
            continue
        print(f"\n0x{e:08X}..0x{nxt:08X}  {len(params)} 个参数号  被调 {len(set(CALLS.get(e, [])))}")
        print(f"    {[hex(p) for p in params]}")

    print()
    print("=" * 84)
    print("参数号 > 6 个的函数（最可能是 vgGet/vgSet 的总入口）")
    print("=" * 84)
    big = [(e, v) for e, v in res.items() if len(v[1]) > 6]
    for e, (nxt, params) in sorted(big, key=lambda kv: -len(kv[1][1])):
        print(f"  0x{e:08X}..0x{nxt:08X}  {len(params)} 个参数号")
