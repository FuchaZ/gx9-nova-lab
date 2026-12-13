#!/usr/bin/env python3
"""Q3 收尾：解析 postboot1 内置的 FDL 字体 blob @0x849883D0。

若它与 osdover 内的块同构（FDL Font 魔数 + u16 单调偏移表 + 小记录），
则说明 GX9 的 postboot1 自带一份 FDL 字体，无需外部文件即可绘制文字。
"""
import struct
import gx9img as G

img = G.image()
AT = 0x849883D0


def monotone(at, start, limit=4096):
    vals, prev, p = [], -1, at + start
    while len(vals) < limit:
        if p + 2 > G.END:
            break
        v = img.u16(p)
        if v is None or v == 0xFFFF or (vals and v < prev):
            break
        vals.append(v)
        prev = v
        p += 2
    return vals


def main():
    print(f"内置 blob @0x{AT:08X}")
    print("  头部 0x00..0x40:")
    for r in range(0, 0x40, 16):
        d = img.read(AT + r, 16)
        print(f"    +{r:03X}  " + " ".join(f"{x:02x}" for x in d))

    best = (0, [])
    for start in range(0x18, 0x120, 2):
        v = monotone(AT, start)
        if len(v) > len(best[1]) and len(v) >= 8:
            best = (start, v)
    start, vals = best
    print(f"\n  最长单调 u16 表 @ +0x{start:03X}，{len(vals)} 项")
    if len(vals) >= 8:
        print(f"    前 16 项 {vals[:16]}")
        print(f"    末项 {vals[-1]}")
        n = len(vals) - 1
        print(f"    => 若为字形目录：{n} 个字形 / {vals[-1]} B，平均 {vals[-1] / max(1, n):.1f} B/字形")

    # 前后邻域：看这个 blob 后面是什么，判断 blob 正常边界
    print("\n  后续 0x80 B（判断 blob 结束位置）:")
    for r in range(0x80, 0x100, 16):
        d = img.read(AT + r, 16)
        print(f"    +{r:03X}  " + " ".join(f"{x:02x}" for x in d))
    print("\n  'FDL Font' 在 postboot1 内的全部出现:")
    buf = img.pb1
    i = buf.find(b"FDL Font")
    while i >= 0:
        print(f"    0x{0x847F0000 + i:08X}")
        i = buf.find(b"FDL Font", i + 1)


if __name__ == "__main__":
    main()
