#!/usr/bin/env python3
"""Q2: 解构 0x847F2xxx..0x847F36xx 这一 UI/绘制 pass。

已知：
  0x8480A3C6  填充矩形（vgSeti 0x1131 VG_SCISSORING / vgSetfv 0x1121 VG_CLEAR_COLOR / vgClear）
             被 0x847F3036/3064/3078/308C 四段调用
  0x847F420A  present 封装（bl 0x8480A442），被 0x847F2E46/2E5A/3314/3328/3454/3490 调用
  => 0x847F2xxx..0x847F35xx 是 GX9 的 UI 绘制层

本脚本把该区间的函数入口、它们调用的 VG 常量、以及向上调用者全部列出。
"""
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
ENTRIES = set(CALLS) | set(JUMPS)

LO, HI = 0x847F2C00, 0x847F3700


def is_prologue(a):
    r = G.dis(a, 8, 2)
    if not r:
        return False
    t = r[0][2]
    return (t.startswith("push") and "lr" in t) or t.startswith("sub")


def vg_consts_in(lo, hi):
    """该区间内出现的 VG 关键常量。"""
    want = {0x1131: "VG_SCISSORING", 0x1121: "VG_CLEAR_COLOR", 0x1100: "VG_MATRIX_MODE",
            0x1101: "VG_FILL_RULE", 0x1104: "VG_BLEND_MODE", 0x1110: "VG_STROKE_LINE_WIDTH",
            0x1112: "VG_STROKE_JOIN_STYLE", 0x1130: "VG_MASKING", 0x1170: "VG_COLOR_TRANSFORM",
            0x1400: "VG_MATRIX_PATH_U2S", 0x1401: "VG_MATRIX_IMAGE_U2S",
            0x1402: "VG_MATRIX_FILL_P2U", 0x1403: "VG_MATRIX_STROKE_P2U",
            0x1A00: "VG_PAINT_TYPE", 0x1A01: "VG_PAINT_COLOR", 0x1B00: "VG_PAINT_TYPE_COLOR"}
    found = defaultdict(list)
    for a, b, t in G.dis(lo, hi - lo, 20000):
        if t.startswith("movw"):
            s = t.split("#")
            if len(s) > 1:
                try:
                    imm = int(s[1].split(",")[0], 0)
                except ValueError:
                    continue
                if imm in want:
                    found[want[imm]].append(a)
    return found


if __name__ == "__main__":
    print(f"区间 {LO:08X}..{HI:08X} 内的函数入口（被 BL 到且是序言）")
    ents = sorted(e for e in ENTRIES if LO <= e < HI and is_prologue(e))
    for e in ents:
        cs = sorted(set(CALLS.get(e, [])))
        print(f"  {e:08X}  调用者 {len(cs)}: {[hex(c) for c in cs[:6]]}")

    print()
    print("VG 常量使用点：")
    for name, sites in sorted(vg_consts_in(LO, HI).items()):
        print(f"  {name:26} {len(sites):3d} 处  {[hex(s) for s in sites[:6]]}")
