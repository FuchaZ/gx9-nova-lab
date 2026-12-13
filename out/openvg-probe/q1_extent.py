#!/usr/bin/env python3
"""Q1/Q4: postboot1 头 64 KiB 内的全部调用目标分类。

目的：确定哪些 OpenVG/EGL 实现体在 dump 内、哪些在 dump 外，
      并给出需要补 dump 的精确地址区间。
"""
from collections import Counter, defaultdict
import thumbscan as T
import gx9probe as P

BUF = P.load()
DUMP_LO = P.DUMP_BASE
DUMP_HI = P.DUMP_BASE + len(BUF)
calls, jumps = T.scan_branches()

PB1_LO = 0x847F0000
PB1_HI = 0x847F0000 + 0x440000          # 0x84C30000，postboot1 名义末端

in_dump = []
outside = []
for tgt, sites in calls.items():
    for s in sites:
        if not (PB1_LO <= s < DUMP_HI):
            continue                        # 只看头 64 KiB 里的站点
        if DUMP_LO <= tgt < DUMP_HI:
            in_dump.append((s, tgt))
        else:
            outside.append((s, tgt))

print("=" * 74)
print("postboot1 头 64 KiB 内的 BL 站点")
print("=" * 74)
print(f"  目标在 dump 内 : {len(in_dump)}")
print(f"  目标在 dump 外 : {len(outside)}")

print()
print("=" * 74)
print("dump 外目标按 4 KiB 段聚类（= 需要补 dump 的区间）")
print("=" * 74)
blk = defaultdict(list)
for s, t in outside:
    blk[t >> 12].append((s, t))
for b in sorted(blk):
    items = blk[b]
    print(f"  0x{b << 12:08X}..0x{(b << 12) + 0xFFF:08X}  x{len(items):3d}"
          f"   站点 {[hex(x[0]) for x in items[:3]]}")

print()
print("=" * 74)
print("dump 外目标全清单（去重、升序）")
print("=" * 74)
tg = sorted({t for _, t in outside})
print(f"唯一 {len(tg)} 个")
for i in range(0, len(tg), 8):
    print("  " + "  ".join(f"{x:08X}" for x in tg[i:i + 8]))
