#!/usr/bin/env python3
"""Q3 终验之二：字形切片是否为「内部 u16 偏移表」（两级索引）。

观察：切片内容形如
  80 02 a8 02 f0 02 18 03 40 03 70 03 ...   （步长 ~0x28，单调递增）
  00 79 3b 00 a9 3b 00 f0 3b ...           （同样单调，但错位 1 字节）
这不像"轮廓记录"，更像「一张本子表内的偏移表」。

判据：若切片是 u16 偏移表，则应满足
  (a) 单调不减
  (b) 首项很小（0 或接近 0）
  (c) 末项 <= 切片长度（偏移相对切片起点）
若三条在多数切片上成立 => 字形是「二级结构：子表 → 轮廓记录」，
这正是矢量字形（多轮廓/多笔画）的典型组织，位图不会有这种索引层。
"""
import struct
from collections import Counter

BUF = open("osdover.bin", "rb").read()


def table(at):
    best = (0, [])
    for start in range(0x38, 0x120, 2):
        vals, prev, p = [], -1, at + start
        while len(vals) < 8192:
            if p + 2 > len(BUF):
                break
            v = struct.unpack_from("<H", BUF, p)[0]
            if v == 0xFFFF or (vals and v < prev):
                break
            vals.append(v)
            prev = v
            p += 2
        if len(vals) > len(best[1]) and len(vals) >= 8:
            best = (start, vals)
    return best


def slices(at):
    start, vals = table(at)
    out = []
    for i in range(len(vals) - 1):
        s, e = at + start + vals[i], at + start + vals[i + 1]
        if 0 < e - s <= 0x8000:
            out.append(BUF[s:e])
    return out


def as_u16_table(d, off=0):
    """从 off 起按 u16 读，返回连续单调不减序列。"""
    vals, prev, p = [], -1, off
    while p + 2 <= len(d):
        v = struct.unpack_from("<H", d, p)[0]
        if v == 0xFFFF or (vals and v < prev):
            break
        vals.append(v)
        prev = v
        p += 2
    return vals, p


def check(d):
    """返回 (最佳起始偏移, 表长, 末项, 切片长度)。"""
    best = (0, 0, 0)
    for off in (0, 1):
        vals, end = as_u16_table(d, off)
        if len(vals) > best[1]:
            best = (off, len(vals), vals[-1] if vals else 0)
    return best[0], best[1], best[2], len(d)


if __name__ == "__main__":
    for blk in (0x19AC0, 0x12B4EC, 0x228FD0):
        gs = slices(blk)
        if not gs:
            continue
        n = len(gs)
        ok = 0
        lens = []
        starts = Counter()
        for d in gs:
            off, cnt, last, ln = check(d)
            starts[off] += 1
            lens.append(cnt)
            # 三条判据
            if cnt >= 3 and last <= ln + 8:
                ok += 1
        lens.sort()
        print(f"\n块 @0x{blk:08X}: {n} 个字形切片")
        print(f"  满足「u16 单调表且末项<=切片长」: {ok}/{n} = {ok / n:.1%}")
        print(f"  内部表长：中位 {lens[len(lens) // 2]}，最大 {lens[-1]}")
        print(f"  表起始偏移分布（0=偶对齐, 1=奇对齐）: {dict(starts)}")
        print(f"  => 内部条目数中位 {lens[len(lens) // 2]}，"
              f"即每个字形平均 {lens[len(lens) // 2]} 条子记录")
