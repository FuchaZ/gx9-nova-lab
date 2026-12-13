#!/usr/bin/env python3
"""全镜像（program + postboot1）Thumb-2 指令扫描。

与 thumbscan.py 同一套手工解码，但数据源换成 gx9img 的两段拼接，
因此 postboot1 的全长 4.45 MB 也在覆盖内 —— 这是能把 OpenVG 实现体
（0x848D4xxx 等）真正反汇编出来的前提。
"""
import struct

import gx9img

BL = "bl"
BW = "bw"
MOVW = "movw"
MOVT = "movt"
LDRL = "ldrl"


def _segments():
    img = gx9img.image()
    return [(gx9img.PROGRAM_BASE, img.prog), (gx9img.POSTBOOT1_BASE, img.pb1)]


def _decode_bl(hw1, hw2):
    if (hw1 & 0xF800) != 0xF000:
        return None
    op2 = hw2 & 0xD000
    if op2 == 0xD000:
        link = True
    elif op2 == 0x9000:
        link = False
    else:
        return None
    s = (hw1 >> 10) & 1
    j1 = (hw2 >> 13) & 1
    j2 = (hw2 >> 11) & 1
    i1 = 1 - (j1 ^ s)
    i2 = 1 - (j2 ^ s)
    imm10 = hw1 & 0x3FF
    imm11 = hw2 & 0x7FF
    off = (s << 24) | (i1 << 23) | (i2 << 22) | (imm10 << 12) | (imm11 << 1)
    if off & 0x1000000:
        off -= 0x2000000
    return off


def scan():
    """返回 (calls, jumps)：dict target -> [site...]。"""
    calls, jumps = {}, {}
    for base, buf in _segments():
        n = len(buf)
        for o in range(0, n - 3, 2):
            hw1 = buf[o] | (buf[o + 1] << 8)
            if (hw1 & 0xF800) != 0xF000:
                continue
            hw2 = buf[o + 2] | (buf[o + 3] << 8)
            r = _decode_bl(hw1, hw2)
            if r is None:
                continue
            site = base + o
            tgt = site + 4 + r
            d = calls if (hw2 & 0xD000) == 0xD000 else jumps
            d.setdefault(tgt, []).append(site)
    return calls, jumps


def scan_movw():
    """返回 [(site, imm, is_movt, rd)]。"""
    out = []
    for base, buf in _segments():
        n = len(buf)
        for o in range(0, n - 3, 2):
            hw1 = buf[o] | (buf[o + 1] << 8)
            if (hw1 & 0xFB00) != 0xF200:
                continue
            hw2 = buf[o + 2] | (buf[o + 3] << 8)
            if hw2 & 0x8000:
                continue
            i = (hw1 >> 10) & 1
            imm4 = hw1 & 0xF
            imm3 = (hw2 >> 12) & 0x7
            rd = (hw2 >> 8) & 0xF
            imm8 = hw2 & 0xFF
            imm = (imm4 << 12) | (i << 11) | (imm3 << 8) | imm8
            out.append((base + o, imm, bool(hw1 & 0x0080), rd))
    return out


def scan_literals():
    """LDR (literal) T1：返回 [(site, target, rt)]。"""
    out = []
    for base, buf in _segments():
        n = len(buf)
        for o in range(0, n - 1, 2):
            hw1 = buf[o] | (buf[o + 1] << 8)
            if (hw1 & 0xF800) != 0x4800:
                continue
            rt = (hw1 >> 8) & 7
            imm8 = hw1 & 0xFF
            site = base + o
            tgt = ((site + 4) & ~3) + imm8 * 4
            out.append((site, tgt, rt))
    return out


if __name__ == "__main__":
    calls, jumps = scan()
    print(f"BL   站点 {sum(len(v) for v in calls.values()):8d}  唯一目标 {len(calls)}")
    print(f"B.W  站点 {sum(len(v) for v in jumps.values()):8d}  唯一目标 {len(jumps)}")
    mv = scan_movw()
    print(f"MOVW/MOVT {len(mv)}")
    lit = scan_literals()
    print(f"LDR-literal {len(lit)}")
