#!/usr/bin/env python3
"""Q3: 字形记录级分析 —— 判定矢量路径 vs 位图点阵。

osdover 内 7 个 'FDL Font' 块，每块后接 u16 单调偏移表（字形目录）。
若单字形平均 30~200 B，则不可能是位图（32x32 单色位图即需 128 B），
必然是路径/轮廓描述。本脚本给出每块的统计与单个字形记录的逐字节解读。
"""
import struct

BUF = open("osdover.bin", "rb").read()
import re


def find_blocks():
    out = []
    i = BUF.find(b"FDL Font")
    while i >= 0:
        out.append(i)
        i = BUF.find(b"FDL Font", i + 1)
    return out


def find_table(at):
    """在块头 0x10..0x80 内找最长单调不减 u16 表。"""
    best = (None, [], 0)
    for start in range(0x10, 0x90, 2):
        vals, prev, p = [], -1, at + start
        while len(vals) < 8192:
            if p + 2 > len(BUF):
                break
            v = struct.unpack_from("<H", BUF, p)[0]
            if v == 0xFFFF:
                break
            if vals and v < prev:
                break
            vals.append(v)
            prev = v
            p += 2
        # 首项应为 0，且要有规模
        if len(vals) > 16 and vals[0] == 0 and vals[-1] > 0x400:
            if len(vals) > len(best[1]):
                best = (start, vals, vals[-1])
    return best


def glyph_stats(at, start, vals):
    n = len(vals)
    sizes = [vals[i + 1] - vals[i] for i in range(n - 1) if vals[i + 1] >= vals[i]]
    sizes = [s for s in sizes if s > 0]
    if not sizes:
        return None
    sizes.sort()
    total = vals[-1]
    return dict(
        glyphs=n - 1,
        total=total,
        avg=total / max(1, n - 1),
        mn=sizes[0],
        med=sizes[len(sizes) // 2],
        mx=sizes[-1],
    )


def dump_glyph(at, start, vals, idx, limit=96):
    s = at + start + vals[idx]
    e = at + start + vals[idx + 1]
    d = BUF[s:min(e, s + limit)]
    print(f"      字形#{idx}: off={vals[idx]} size={e - s}")
    for r in range(0, min(len(d), 48), 16):
        print(f"        {' '.join(f'{x:02x}' for x in d[r:r + 16])}")


if __name__ == "__main__":
    blocks = find_blocks()
    print(f"osdover 'FDL Font' 块 {len(blocks)} 处\n")
    for bi, at in enumerate(blocks):
        start, vals, span = find_table(at)
        if not vals:
            print(f"块 #{bi} @0x{at:08X}: 未找到偏移表")
            continue
        st = glyph_stats(at, start, vals)
        print(f"块 #{bi} @0x{at:08X}  目录 +0x{start:03X}  {len(vals)} 项")
        print(f"   字形 {st['glyphs']} 个, 数据 {st['total']} B "
              f"(平均 {st['avg']:.1f} B, 中位 {st['med']} B, 最小 {st['mn']} B, 最大 {st['mx']} B)")
        # 判据：位图不可能这么小
        verdict = "矢量路径(轮廓)" if st["avg"] < 400 else "疑似位图"
        print(f"   判定: {verdict}  [平均 {st['avg']:.0f} B/字形]")
        dump_glyph(at, start, vals, min(4, st["glyphs"] - 1))
        dump_glyph(at, start, vals, min(40, st["glyphs"] - 1))
        print()
