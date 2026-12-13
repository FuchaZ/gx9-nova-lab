#!/usr/bin/env python3
"""Q2: 找 UI 绘制层的注册表。

0x847F2C48/2CD4/2D1C/2D44/3588/35C0 等函数 BL 调用者为 0，
说明它们的地址被存进某张表（函数指针表）后被间接调用。
本脚本在 postboot1 数据段里搜这些地址的 u32 出现位置，
并把周边若干 u32 一并列出，判断表结构与长度。
"""
import struct
import gx9img as G

img = G.image()
TARGETS = [0x847F2C48, 0x847F2CD4, 0x847F2D1C, 0x847F2D44,
           0x847F3588, 0x847F35C0, 0x847F2E62, 0x847F309A]

SEGS = ((0x83E80000, 0x970000), (0x847F0000, 0x440000))


def find_refs(val):
    out = []
    for tint in (val, val | 1):
        pat = struct.pack("<I", tint)
        for base, size in SEGS:
            buf = img.read(base, size)
            i = buf.find(pat)
            while i >= 0:
                if i % 4 == 0:
                    out.append((base + i, tint))
                i = buf.find(pat, i + 1)
    return out


def show_table(at, width=8):
    """从 at 往回找到表头，向前打印。"""
    # 往回退到不再是函数指针的位置
    lo = at
    for _ in range(64):
        v = img.u32(lo - 4)
        if v is None or not img.contains(v & ~1) or not (v & 1):
            break
        lo -= 4
    print(f"    表起点约 {lo:08X}，从该处连续 {width} 项：")
    for k in range(width):
        v = img.u32(lo + 4 * k)
        mark = "  <<<" if lo + 4 * k == at else ""
        print(f"      [{k:2d}] {lo + 4 * k:08X}: {v:08X}{mark}")


if __name__ == "__main__":
    for t in TARGETS:
        refs = find_refs(t)
        print(f"\n0x{t:08X}: u32 引用 {len(refs)} 处")
        for at, tint in refs[:4]:
            print(f"    @{at:08X} (值 0x{tint:08X})")
            show_table(at)
