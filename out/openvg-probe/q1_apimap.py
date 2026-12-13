#!/usr/bin/env python3
"""Q1 核心交付：建立 GX9 的 OpenVG API 地址映射表。

方法：
  VG API 实现簇在 0x848D3000..0x848D6000。对簇内每个"被 BL 到的函数入口"，
  统计它内部（到下一个入口之前）出现的 VG 参数常量（movw 0x11xx/0x14xx/0x1Axx/0x1Bxx/0x19xx/0x2001…），
  再结合函数签名形态（参数个数、是否取上下文 0x848D57B0）推断 API 名。

已知对照锚点（由固件调用点反推，逐字节可验）：
  0x848D40D2  vgSeti(param, value)
              ← 0x8480A3C6: movw r0,#0x1131 ; movs r1,#0     => vgSeti(VG_SCISSORING, 0)
              ← 0x848152DE/152E2: r1=0x2001, r0=0x1104        => vgSeti(VG_BLEND_MODE, VG_BLEND_SRC_OVER)
              ← 0x848152F0: r0=0x1170, r1=1                   => vgSeti(VG_COLOR_TRANSFORM, 1)
              ← 0x8481531A/15320: r0=0x1100, r1=0x1400        => vgSeti(VG_MATRIX_MODE, VG_MATRIX_PATH_U2S)
  0x848D40EE  vgSetfv(param, count, values)
              ← 0x8480A3C6: movw r0,#0x1121 ; movs r1,#4      => vgSetfv(VG_CLEAR_COLOR, 4, sp)
              ← 0x847FF62A 附近 r0=?, r1=0x1A01              => vgGetPaintParameterVector / vgSetPaintParameterVector
  0x848D3FEE  vgLoadIdentity
              ← 0x84815326 紧接 vgSeti(VG_MATRIX_MODE, PATH_U2S) 之后
"""
import bisect
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
MV = T.scan_movw()

VG_LO, VG_HI = 0x848D3000, 0x848D6000

PARAM_NAMES = {
    0x1100: "VG_MATRIX_MODE", 0x1101: "VG_FILL_RULE", 0x1102: "VG_IMAGE_QUALITY",
    0x1103: "VG_RENDERING_QUALITY", 0x1104: "VG_BLEND_MODE", 0x1105: "VG_IMAGE_MODE",
    0x1106: "VG_IMAGE_TRANSFORM?", 0x1110: "VG_STROKE_LINE_WIDTH",
    0x1111: "VG_STROKE_CAP_STYLE", 0x1112: "VG_STROKE_JOIN_STYLE",
    0x1113: "VG_STROKE_MITER_LIMIT", 0x1121: "VG_CLEAR_COLOR",
    0x1130: "VG_MASKING", 0x1131: "VG_SCISSORING", 0x1132: "VG_SCISSOR_RECTS",
    0x1140: "VG_STROKE_CAP_STYLE?", 0x1141: "VG_STROKE_DASH_PATTERN",
    0x1170: "VG_COLOR_TRANSFORM", 0x1174: "VG_COLOR_TRANSFORM_VALUES",
    0x1400: "VG_MATRIX_PATH_USER_TO_SURFACE", 0x1401: "VG_MATRIX_IMAGE_USER_TO_SURFACE",
    0x1402: "VG_MATRIX_FILL_PAINT_TO_USER", 0x1403: "VG_MATRIX_STROKE_PAINT_TO_USER",
    0x1901: "VG_NON_ZERO", 0x1A00: "VG_PAINT_TYPE", 0x1A01: "VG_PAINT_COLOR",
    0x1A02: "VG_PAINT_COLOR_RAMP_STOPS", 0x1B00: "VG_PAINT_TYPE_COLOR",
    0x1B01: "VG_PAINT_TYPE_LINEAR_GRADIENT", 0x1B02: "VG_PAINT_TYPE_RADIAL_GRADIENT",
    0x1B03: "VG_PAINT_TYPE_PATTERN", 0x2001: "VG_BLEND_SRC_OVER",
    0x1F00: "VG_DRAW_IMAGE_NORMAL",
}


def entries_in(lo, hi):
    return sorted(e for e in set(CALLS) | set(JUMPS) if lo <= e < hi)


def consts_in_func(addr, ents):
    nxt = next((e for e in ents if e > addr), VG_HI)
    found = []
    for site, imm, is_movt, rd in MV:
        if is_movt:
            continue
        if addr <= site < nxt and imm in PARAM_NAMES:
            found.append((site, imm))
    return nxt, found


def takes_ctx(addr, nxt):
    """是否先 bl 0x848D57B0 取上下文。"""
    for a, b, t in G.dis(addr, min(0x20, nxt - addr), 8):
        if "0x848d57b0" in t:
            return True
    return False


if __name__ == "__main__":
    ents = entries_in(VG_LO, VG_HI)
    print(f"VG 实现簇内函数入口 {len(ents)} 个（0x{VG_LO:X}..0x{VG_HI:X}）\n")
    print(f"{'入口':<10} {'结束':<10} {'取ctx':<6} {'被调':<5} 内部 VG 参数常量")
    print("-" * 96)
    rows = []
    for e in ents:
        nxt, c = consts_in_func(e, ents)
        ctx = takes_ctx(e, nxt)
        uniq = []
        for _, imm in c:
            nm = PARAM_NAMES[imm]
            if nm not in uniq:
                uniq.append(nm)
        n_call = len(set(CALLS.get(e, [])))
        print(f"0x{e:08X}  0x{nxt:08X}  {'Y' if ctx else 'N':<6} {n_call:<5} "
              f"{', '.join(uniq[:4])}{' …' if len(uniq) > 4 else ''}")
        rows.append((e, nxt, ctx, n_call, uniq))

    print()
    print("=" * 96)
    print("高频被调（>=50 次），最可能是核心 API：")
    print("=" * 96)
    for e, nxt, ctx, n_call, uniq in sorted(rows, key=lambda r: -r[3]):
        if n_call >= 50:
            print(f"0x{e:08X}  被调 {n_call:4d}  ctx={ctx}  {', '.join(uniq[:5])}")
