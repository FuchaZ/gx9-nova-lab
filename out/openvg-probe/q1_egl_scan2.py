#!/usr/bin/env python3
"""Q1: EGL/VG 库边界与结构。用十六进制输出聚类。"""
import thumbscan as T
import gx9probe as P

calls, jumps = T.scan_branches()


def show(t, label):
    ls = sorted(calls.get(t, []))
    print(f"{label} 0x{t:08X}: BL 调用者 {len(ls)} 个")
    for a in ls:
        print(f"    {a:08X}")
    if jumps.get(t):
        print(f"    B.W 跳转来: {[hex(x) for x in jumps[t]]}")


print("=" * 74)
print("EGL 线程状态 getter / 核心原语 的调用者分布")
print("=" * 74)
show(0x847F6D3E, "getter")
print()
show(0x847F7024, "core  ")

print()
print("=" * 74)
print("调用者聚类（按 0x100 页）")
print("=" * 74)
from collections import Counter
c = Counter()
for t in (0x847F6D3E, 0x847F7024):
    for a in calls.get(t, []):
        c[a >> 8] += 1
for page, n in sorted(c.items()):
    print(f"  0x{page << 8:08X}..0x{(page << 8) + 0xFF:08X}  x{n}")

# 哪些函数调用 getter 最频繁 -> EGL 导出面
print()
print("=" * 74)
print("dump 内 BL 目标密度最高者（前 20）——可能是分派跳板")
print("=" * 74)
for t, sites in sorted(calls.items(), key=lambda kv: -len(kv[1]))[:20]:
    print(f"  0x{t:08X}  x{len(sites):5d}  首站 0x{min(sites):08X}")
