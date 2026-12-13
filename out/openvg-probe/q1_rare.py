#!/usr/bin/env python3
"""Q1: 用"稀有且专有"的 OpenVG 常量做判别。

为什么不用 0x1000-0x1008：0x1000=4096 是极常见的缓冲区大小常量，
全部命中都是巧合（已验证：393 处散布在 0x83F6xxxx..0x8432xxxx）。
同理 0x11xx 在 0x84129000 段是"寄存器 ID"命名空间
（0x8413CACE 是按 u16 key 查 8 字节表项的 setter，见 disrange.py 8413CACE）。

改用 VG 专有常量（出现频率低、语义唯一）：
  0x1A00 VG_PAINT_TYPE          0x1A01 VG_PAINT_COLOR
  0x1B00 VG_PAINT_TYPE_COLOR    0x1B01 VG_PAINT_TYPE_LINEAR_GRADIENT
  0x1400..0x1403 VG_MATRIX_*    0x1901 VG_NON_ZERO
  0x1F00 VG_DRAW_IMAGE_NORMAL   0x1140/0x1141 VG_STROKE_CAP/DASH
  0x11C0/0x11C2 VG_STENCIL_*    0x2001 VG_BLEND_SRC_OVER
"""
from collections import Counter, defaultdict
import thumbscan as T

mv = T.scan_movw()

RARE = {
    0x1A00: "VG_PAINT_TYPE",
    0x1A01: "VG_PAINT_COLOR",
    0x1A02: "VG_PAINT_COLOR_RAMP_STOPS",
    0x1B00: "VG_PAINT_TYPE_COLOR",
    0x1B01: "VG_PAINT_TYPE_LINEAR_GRADIENT",
    0x1B02: "VG_PAINT_TYPE_RADIAL_GRADIENT",
    0x1B03: "VG_PAINT_TYPE_PATTERN",
    0x1400: "VG_MATRIX_PATH_USER_TO_SURFACE",
    0x1401: "VG_MATRIX_IMAGE_USER_TO_SURFACE",
    0x1402: "VG_MATRIX_FILL_PAINT_TO_USER",
    0x1403: "VG_MATRIX_STROKE_PAINT_TO_USER",
    0x1901: "VG_NON_ZERO",
    0x1F00: "VG_DRAW_IMAGE_NORMAL",
    0x1140: "VG_STROKE_CAP_STYLE",
    0x1141: "VG_STROKE_DASH_PATTERN",
    0x11C0: "VG_STENCIL_MASK?",
    0x11C2: "VG_STENCIL_FUNC?",
    0x2001: "VG_BLEND_SRC_OVER",
    0x2100: "VG_JOIN_MITER",
    0x2200: "VG_CAP_BUTT",
    0x1D00: "VG_TILING_FILL?",
}

hits = defaultdict(list)
for site, imm, is_movt, rd in mv:
    if not is_movt and imm in RARE:
        hits[imm].append(site)

print("=" * 72)
print("VG 专有常量命中")
print("=" * 72)
for imm in sorted(RARE):
    s = hits.get(imm, [])
    print(f"  0x{imm:04X} {RARE[imm]:<34} x{len(s)}  {[hex(x) for x in s[:5]]}")

blk = Counter()
for imm, sites in hits.items():
    for s in sites:
        blk[s >> 12] += 1
print()
print("=" * 72)
print("4 KiB 段聚类")
print("=" * 72)
for b, n in blk.most_common(20):
    print(f"  0x{b << 12:08X}..0x{(b << 12) + 0xFFF:08X}  x{n}")
