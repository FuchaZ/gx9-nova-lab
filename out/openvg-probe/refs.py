#!/usr/bin/env python3
"""在 dump 中查找对某运行时地址的引用（u32 字面量，运行时/链接两种形式）。"""
import sys
import struct
import gx9probe as P

buf = P.load()
LINK_BASE = 0x80000000


def refs(rt_addr):
    """返回引用站点列表。"""
    out = []
    for v, tag in ((rt_addr, "rt"), (rt_addr - LINK_BASE, "linked")):
        b = struct.pack("<I", v)
        i = buf.find(b)
        while i >= 0:
            if i % 4 == 0:
                out.append((P.DUMP_BASE + i, tag, v))
            i = buf.find(b, i + 1)
    # Thumb 函数指针形式
    for v, tag in ((rt_addr | 1, "rt|1"), ((rt_addr - LINK_BASE) | 1, "linked|1")):
        b = struct.pack("<I", v)
        i = buf.find(b)
        while i >= 0:
            if i % 4 == 0:
                out.append((P.DUMP_BASE + i, tag, v))
            i = buf.find(b, i + 1)
    return out


def halfword_refs(rt_addr):
    """movw 形式：低 16 位立即数出现处（粗筛）。"""
    lo = rt_addr & 0xFFFF
    hiw = rt_addr & 0xFFFF0000
    return lo, hiw


if __name__ == "__main__":
    for a in sys.argv[1:]:
        t = int(a, 16)
        r = refs(t)
        print(f"\n=== 0x{t:08X} 引用 {len(r)} 处 ===")
        for site, tag, v in r:
            print(f"  {site:08X}  [{tag}] = 0x{v:08X}")
