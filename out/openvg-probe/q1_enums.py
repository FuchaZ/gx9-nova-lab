#!/usr/bin/env python3
"""Q1: 枚举常量的具体站点与上下文。

重点：
  - EGL_OPENVG_API (0x30A1) / EGL_OPENGL_ES_API (0x30A0) 使用点
    -> 直接决定 GX9 的 EGL 客户端 API 是否为 OpenVG
  - 0x1125 异常热点（123 次）判定其真实语义
"""
from collections import Counter
import thumbscan as T
import gx9probe as P

mv = T.scan_movw()


def sites_for(imm, limit=None):
    s = [(a, is_movt, rd) for a, im, is_movt, rd in mv if im == imm]
    return s[:limit] if limit else s


for imm in (0x30A1, 0x30A0, 0x11A1) :
    s = sites_for(imm)
    print(f"\n=== 0x{imm:04X}: {len(s)} 处 ===")
    for a, m, rd in s:
        print(f"  0x{a:08X}  movt={m} rd=r{rd}")

print("\n=== 0x1125: 站点分布 ===")
s = sites_for(0x1125)
c = Counter(a >> 8 for a, _, _ in s)
for page, n in c.most_common(20):
    print(f"  0x{page << 8:08X}..0x{(page << 8) + 0xFF:08X}  x{n}")

print("\n=== 0x1100 (VG_MATRIX_MODE?): 站点 ===")
for a, m, rd in sites_for(0x1100):
    print(f"  0x{a:08X}  movt={m} rd=r{rd}")
