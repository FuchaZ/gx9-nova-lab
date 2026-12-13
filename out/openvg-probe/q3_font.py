#!/usr/bin/env python3
"""Q3: FDL 字体 blob 结构与字体引擎定位。

已知三处 'FDL Font':
  0x8401586C  program  —— 与 "OSD_DATA data addr mismatch." 同区，是地址校验日志
  0x84801B54  postboot1 —— 在 .FDL/.BDF/.TTF 扩展名表之后，是格式名表
  0x849883D0  postboot1 —— 数据段，后跟 u16 单调递增偏移表 => 真字体 blob

本脚本量出 blob 尺寸、统计字形数、判断是位图(点阵)还是路径(矢量)。
"""
import struct
import gx9img as G

img = G.image()


def dump_u16_table(at, n):
    return [img.u16(at + 2 * i) for i in range(n)]


def analyze_blob(at):
    print(f"\n===== FDL blob @ {at:08X} =====")
    head = img.read(at, 0x20)
    print(f"  header: {head.hex(' ')}")
    # 'FDL Font\0' 从 +0x10 开始
    name = img.cstr(at + 0x10, 16)
    print(f"  +0x10 name: {name!r}")

    # +0x28 起是 u16 表
    tbl_at = at + 0x28
    vals = dump_u16_table(tbl_at, 48)
    print(f"  +0x28 u16 表前 48 项: {vals[:24]}")
    mono = all(vals[i] <= vals[i + 1] for i in range(len(vals) - 1))
    print(f"  单调不减: {mono}")

    # 找表尾：遇到不单调或 0xFFFF
    n = 0
    prev = -1
    while n < 4096:
        v = img.u16(tbl_at + 2 * n)
        if v is None or v == 0xFFFF or v < prev:
            break
        prev = v
        n += 1
    print(f"  连续单调条目数 ≈ {n}（≈ 字形数）")
    if n >= 2:
        print(f"  偏移范围 {vals[0]}..{prev}  （跨度 {prev - vals[0]} B）")
    return n, prev


def scan_glyph_bitmap_likeness(at, size):
    """位图点阵会有大量 0x00/0xFF 字节长串；矢量路径多为小整数与曲线命令。"""
    d = img.read(at, min(size, 0x2000))
    zeros = d.count(0)
    ff = d.count(0xFF)
    print(f"  采样 {len(d)} B: 0x00 {zeros} ({zeros / len(d):.1%}), 0xFF {ff} ({ff / len(d):.1%})")


if __name__ == "__main__":
    for at in (0x849883D0,):
        n, span = analyze_blob(at)
        scan_glyph_bitmap_likeness(at, 0x4000)
