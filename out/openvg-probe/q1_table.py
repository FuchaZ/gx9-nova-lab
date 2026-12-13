#!/usr/bin/env python3
"""Q1: 找 OpenVG API 导出表。

判据：一张表，其条目绝大多数落在 VG 实现体地址簇内
（0x848D3xxx..0x848D6xxx，以及它调用的 0x848234xx/0x84842xxx/0x84851xxx 等）。
不要求 Thumb 标记位 —— 表里也可能存偶数地址。
"""
import struct
import gx9img as G

img = G.image()

VG_CLUSTERS = [
    (0x848D3000, 0x848D6000),   # VG API thunk 簇
    (0x84823000, 0x84824000),   # 被 VG 调用的实现
    (0x84842000, 0x84844000),
    (0x8484E000, 0x84853000),
]


def in_vg(v):
    return any(lo <= v < hi for lo, hi in VG_CLUSTERS)


def scan(base, size, step=4, min_run=8):
    buf = img.read(base, size)
    if buf is None:
        return []
    runs = []
    i = 0
    n = len(buf)
    while i + step <= n:
        v = struct.unpack_from("<I", buf, i)[0]
        if in_vg(v & ~1) and img.contains(v & ~1):
            j = i
            k = 0
            while j + step <= n:
                w = struct.unpack_from("<I", buf, j)[0]
                if not (in_vg(w & ~1) and img.contains(w & ~1)):
                    break
                k += 1
                j += step
            if k >= min_run:
                runs.append((base + i, k))
                i = j
                continue
        i += step
    return runs


if __name__ == "__main__":
    print("扫描指向 VG 实现簇的指针表：")
    for seg, size in ((0x83E80000, 0x970000), (0x847F0000, 0x440000)):
        for at, n in scan(seg, size):
            print(f"  {at:08X}  x{n} 条目")
            for r in range(0, min(n, 12)):
                v = img.u32(at + 4 * r)
                print(f"      [{r:2d}] {v:08X}")
