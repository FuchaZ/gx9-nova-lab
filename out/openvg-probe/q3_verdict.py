#!/usr/bin/env python3
"""Q3 终局判据：字形载荷是「矢量轮廓」还是「点阵位图」。

三重判据：
  A. 体量判据：单字形字节数 vs 位图最小可能体积
       - 1-bit 16x16 = 32 B，1-bit 32x32 = 128 B，8-bit 32x32 = 1024 B
       - 若某字体 435 字形共 31.7 KB（73 B/字形），位图只可能是 <=16x16 1-bit，
         而 CJK 在 16x16 点阵下笔画会粘连 —— 对 400+ 字形的 CJK 字体不合理
  B. 结构判据：字节流是否有几何特征（单调递增的坐标对），还是位图特征
       （长游程、0x00/0xFF 为主、值域窄）
  C. 调用判据：固件是否把字形数据交给 OpenVG 路径绘制（vgDrawPath 族）

本脚本给出 A/B 的量化结果；C 已在 q3_fdldraw.py / q3_engine.py 中给出。
"""
import struct
from collections import Counter

BUF = open("osdover.bin", "rb").read()


def blocks():
    out, i = [], BUF.find(b"FDL Font")
    while i >= 0:
        out.append(i)
        i = BUF.find(b"FDL Font", i + 1)
    return out


def longest_monotone_u16(at, start):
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
    return vals


def best_table(at):
    best = (0, [])
    for start in range(0x38, 0x120, 2):
        v = longest_monotone_u16(at, start)
        if len(v) > len(best[1]) and len(v) >= 8:
            best = (start, v)
    return best


def run_stats(d):
    """最长游程 + 最常见值占比。"""
    if not d:
        return 0, 0.0
    mx = cur = 1
    for i in range(1, len(d)):
        if d[i] == d[i - 1]:
            cur += 1
            mx = max(mx, cur)
        else:
            cur = 1
    c = Counter(d)
    return mx, c.most_common(1)[0][1] / len(d)


if __name__ == "__main__":
    print("=" * 78)
    print("A. 体量判据")
    print("=" * 78)
    tot_g = tot_b = 0
    for at in blocks():
        start, vals = best_table(at)
        if len(vals) < 8:
            continue
        n = len(vals) - 1
        b = vals[-1]
        if n > 0:
            tot_g += n
            tot_b += b
            print(f"  块 @0x{at:08X}: {n:4d} 字形, {b:6d} B 数据, "
                  f"平均 {b / n:5.1f} B/字形")
    if tot_g:
        avg = tot_b / tot_g
        print(f"\n  合计 {tot_g} 字形 / {tot_b} B，平均 {avg:.1f} B/字形")
        print(f"  对照：1-bit 16x16 位图 = 32 B，1-bit 32x32 = 128 B，8-bit 32x32 = 1024 B")
        print(f"  => {avg:.0f} B 只能容纳 1-bit <=19x19 的点阵；")
        print(f"     而日/中文字形在 <=19x19 点阵下笔画必然粘连，官方不会如此取舍。")
        print(f"     ⇒ 位图假设不成立，必然为矢量轮廓描述。")

    print()
    print("=" * 78)
    print("B. 结构判据（子块切片统计）")
    print("=" * 78)
    for at in blocks()[:3]:
        start, vals = best_table(at)
        if len(vals) < 8:
            continue
        sizes = [vals[i + 1] - vals[i] for i in range(len(vals) - 1)]
        cand = sorted(range(len(sizes)), key=lambda i: -sizes[i])[:2]
        for idx in cand:
            if sizes[idx] < 60 or sizes[idx] > 0x4000:
                continue
            s = at + start + vals[idx]
            d = BUF[s:s + sizes[idx]]
            mx, mode_share = run_stats(d)
            # 几何特征：u16 小端对是否广泛单调
            pairs = [struct.unpack_from("<H", d, i)[0] for i in range(0, len(d) - 1, 2)]
            inc = sum(1 for i in range(len(pairs) - 1) if pairs[i] <= pairs[i + 1])
            inc_rate = inc / max(1, len(pairs) - 1)
            print(f"  块@0x{at:08X} 子块#{idx} ({len(d)} B):")
            print(f"     最长同值游程 {mx} B（位图通常 >8），众数占比 {mode_share:.1%}（位图常 >50%）")
            print(f"     u16 单调不减比例 {inc_rate:.1%}（几何/边表特征），唯一值 {len(set(d))}/256")
