#!/usr/bin/env python3
"""Q1: 库边界聚类。

把 VG(0x1100-0x11FF) / EGL(0x3000-0x30FF) 枚举立即数的 movw 站点按页聚类，
判断 OpenVG 实现是否独立存在、落在哪个地址段。
"""
from collections import Counter
import thumbscan as T
import gx9probe as P

mv = T.scan_movw()


def cluster(lo_imm, hi_imm, label):
    sites = [(a, imm) for a, imm, is_movt, rd in mv if lo_imm <= imm <= hi_imm]
    c = Counter(a >> 8 for a, _ in sites)
    print(f"\n{'=' * 70}\n{label}: {len(sites)} 个 movw 站点，{len(c)} 个 256B 页")
    print(f"{'=' * 70}")
    for page, n in c.most_common(25):
        base = page << 8
        print(f"  0x{base:08X}..0x{base + 0xFF:08X}  x{n}")
    return c


egl = cluster(0x3000, 0x30FF, "EGL 枚举 0x30xx")
vg = cluster(0x1100, 0x11FF, "VG 枚举 0x11xx")

print(f"\n{'=' * 70}\n重叠页（同时含 EGL 与 VG 枚举）\n{'=' * 70}")
both = set(egl) & set(vg)
for page in sorted(both):
    base = page << 8
    print(f"  0x{base:08X}  EGL x{egl[page]}  VG x{vg[page]}")

print(f"\n{'=' * 70}\nVG 枚举密度最高的连续 4KiB 段\n{'=' * 70}")
pg4 = Counter()
for a, imm, _, _ in mv:
    if 0x1100 <= imm <= 0x11FF:
        pg4[a >> 12] += 1
for blk, n in pg4.most_common(12):
    base = blk << 12
    print(f"  0x{base:08X}..0x{base + 0xFFF:08X}  x{n}")
