#!/usr/bin/env python3
"""Q3: osdover 组件内的 FDL 字体普查。

GX9 的 UPD 里 osdover = 8,781,824 B。Luminol 记录 S5 的字形数据在
20_osdover.bin（10 MiB）。这里核查 GX9 的 osdover 是否是同一种容器，
并统计 'FDL Font' 块与字形偏移表。
"""
import struct

PB = "osdover.bin"


def load():
    return open(PB, "rb").read()


def find_all(buf, pat):
    out = []
    i = buf.find(pat)
    while i >= 0:
        out.append(i)
        i = buf.find(pat, i + 1)
    return out


def analyze_block(buf, at):
    """解析一个 'FDL Font' 块的内嵌信息。"""
    print(f"\n--- FDL 块 @ file 0x{at:08X} ---")
    print(f"    magic: {buf[at:at + 16]!r}")
    # 搜索块内 0x40..0x200 范围内的 u16 单调递增表
    for start in range(0x28, 0x120, 2):
        vals = []
        prev = -1
        p = at + start
        ok = 0
        while ok < 256:
            if p + 2 > len(buf):
                break
            v = struct.unpack_from("<H", buf, p)[0]
            if v == 0xFFFF or v < prev or v - (vals[0] if vals else 0) > 0x8000:
                break
            vals.append(v)
            prev = v
            ok += 1
            p += 2
        if ok >= 16 and vals[0] < 0x100:
            print(f"    +0x{start:03X}: 单调 u16 表 {ok} 项, 首项 {vals[0]}, 末项 {vals[-1]}")
            print(f"          前 12 项 {vals[:12]}")
            # 检查是否是 u32 表（间隔 4 字节）
            vals32 = []
            p = at + start
            prev = -1
            for _ in range(32):
                if p + 4 > len(buf):
                    break
                v = struct.unpack_from("<I", buf, p)[0]
                if v == 0xFFFFFFFF or v < prev:
                    break
                vals32.append(v)
                prev = v
                p += 4
            if len(vals32) >= 8:
                print(f"          同一位置按 u32 读: {len(vals32)} 项 前 8 {vals32[:8]}")
            return start


if __name__ == "__main__":
    buf = load()
    print(f"osdover: {len(buf):,} B")
    hits = find_all(buf, b"FDL Font")
    print(f"'FDL Font' 出现 {len(hits)} 处: {[hex(h) for h in hits[:20]]}")
    # 也看其他字体格式
    for pat in (b"STARTFONT", b".FDL", b".BDF", b".TTF", b"DCW ICON"):
        h = find_all(buf, pat)
        print(f"  {pat!r}: {len(h)} 处 {[hex(x) for x in h[:6]]}")
    for h in hits[:3]:
        analyze_block(buf, h)
