#!/usr/bin/env python3
"""Q1: 用 OpenVG 错误码族做判据。

关键判别：OpenVG 1.1 错误码是 0x1000..0x1007
    VG_NO_ERROR                     0x1000
    VG_BAD_HANDLE_ERROR             0x1001
    VG_ILLEGAL_ARGUMENT_ERROR       0x1002
    VG_OUT_OF_MEMORY_ERROR          0x1003
    VG_PATH_CAPABILITY_ERROR        0x1004
    VG_UNSUPPORTED_IMAGE_FORMAT_ERR 0x1005
    VG_UNSUPPORTED_PATH_FORMAT_ERR  0x1006
    VG_IMAGE_IN_USE_ERROR           0x1007
    VG_NO_CONTEXT_ERROR             0x1008

如果 GX9 有 OpenVG，这些立即数应成组出现在同一代码区，且与
EGL_OPENVG_API(0x30A1) 使用点（0x847F83EE / 0x847F7164）邻近。
"""
from collections import Counter, defaultdict
import thumbscan as T
import gx9probe as P

mv = T.scan_movw()

VG_ERR = range(0x1000, 0x1009)
by_imm = defaultdict(list)
for site, imm, is_movt, rd in mv:
    if imm in VG_ERR and not is_movt:
        by_imm[imm].append(site)

print("=" * 72)
print("OpenVG 错误码 immediate 分布")
print("=" * 72)
total = 0
for imm in sorted(by_imm):
    sites = by_imm[imm]
    total += len(sites)
    print(f"  0x{imm:04X}: {len(sites):3d} 处  首几个: {[hex(s) for s in sites[:6]]}")
print(f"  合计 {total} 处")

print()
print("=" * 72)
print("按 4 KiB 段聚类（错误码热点 = OpenVG 实现候选）")
print("=" * 72)
blk = Counter()
for imm, sites in by_imm.items():
    for s in sites:
        blk[s >> 12] += 1
for b, n in blk.most_common(15):
    print(f"  0x{b << 12:08X}..0x{(b << 12) + 0xFFF:08X}  x{n}")

print()
print("=" * 72)
print("距 EGL OpenVG 判定点 0x847F83EE 最近的错误码站点")
print("=" * 72)
all_sites = sorted(s for ss in by_imm.values() for s in ss)
near = sorted(all_sites, key=lambda s: abs(s - 0x847F83EE))[:12]
for s in near:
    print(f"  0x{s:08X}  Δ={s - 0x847F83EE:+#x}")
