#!/usr/bin/env python3
"""GX9 全量 Thumb-2 指令扫描器（手工解码，不依赖线性反汇编游标）。

capstone 的线性反汇编会在第一个非法指令处停止，9.9 MB 混合代码/数据区不可用。
这里直接按 16 位半字对齐扫描，识别：

  BL   (T1): hw1 = 11110 S imm10 ; hw2 = 11 J1 1 J2 imm11
             (hw1 & 0xF800) == 0xF000 and (hw2 & 0xD000) == 0xD000
  B.W  (T4): hw1 = 11110 S imm10 ; hw2 = 10 J1 1 J2 imm11
             (hw1 & 0xF800) == 0xF000 and (hw2 & 0xD000) == 0x9000
  MOVW (T3): hw1 = 11110 i 10 0100 imm4 -> (hw1 & 0xFBF0) == 0xF240, hw2 bit15 == 0
  MOVT (T1): 同上但 hw2 bit15 == 1
  LDR  literal (T1): hw1 = 01001 Rt imm8 -> (hw1 & 0xF800) == 0x4800, PC 相对字面量

地址语义：全部为运行时地址（dump base 0x83E80000）。
"""
import struct
import gx9probe as P

BUF = P.load()
BASE = P.DUMP_BASE
N = len(BUF)


def _sw(v):
    return v - 0x10000 if v & 0x8000 else v


def decode_bl(hw1, hw2):
    """返回 (target, is_link)。非 BL/B.W 返回 None。"""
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


def scan_branches():
    """返回 (calls, jumps)：dict target -> [site...]"""
    calls, jumps = {}, {}
    for o in range(0, N - 3, 2):
        hw1 = BUF[o] | (BUF[o + 1] << 8)
        if (hw1 & 0xF800) != 0xF000:
            continue
        hw2 = BUF[o + 2] | (BUF[o + 3] << 8)
        r = decode_bl(hw1, hw2)
        if r is None:
            continue
        site = BASE + o
        tgt = site + 4 + r
        d = calls if (hw2 & 0xD000) == 0xD000 else jumps
        d.setdefault(tgt, []).append(site)
    return calls, jumps


def scan_movw():
    """扫 MOVW/MOVT，返回 [(site, imm, is_movt, rd)]。

    编码（Thumb-2）：
      hw1 = 1111 0 i 10 op 100 imm4      op=0 -> MOVW, op=1 -> MOVT
      hw2 = 0 imm3 Rd imm8
    因此 hw1 & 0xFB00 == 0xF200 同时命中两者，bit7(hw1 & 0x80) 区分 MOVW/MOVT。
    （早期版本用 (hw1 & 0xFBF0)==0xF240，会漏掉全部 MOVT —— 0xF2Cx & 0xFBF0 == 0xF260。）
    """
    out = []
    for o in range(0, N - 3, 2):
        hw1 = BUF[o] | (BUF[o + 1] << 8)
        if (hw1 & 0xFB00) != 0xF200:
            continue
        hw2 = BUF[o + 2] | (BUF[o + 3] << 8)
        if hw2 & 0x8000:          # MOVW/MOVT 的 hw2 bit15 必须为 0
            continue
        i = (hw1 >> 10) & 1
        imm4 = hw1 & 0xF
        imm3 = (hw2 >> 12) & 0x7
        rd = (hw2 >> 8) & 0xF
        imm8 = hw2 & 0xFF
        imm = (imm4 << 12) | (i << 11) | (imm3 << 8) | imm8
        out.append((BASE + o, imm, bool(hw1 & 0x0080), rd))
    return out


def scan_literals():
    """LDR (literal) T1: 返回 [(site, target, rt)]。"""
    out = []
    for o in range(0, N - 1, 2):
        hw1 = BUF[o] | (BUF[o + 1] << 8)
        if (hw1 & 0xF800) != 0x4800:
            continue
        rt = (hw1 >> 8) & 7
        imm8 = hw1 & 0xFF
        site = BASE + o
        tgt = ((site + 4) & ~3) + imm8 * 4
        out.append((site, tgt, rt))
    return out


if __name__ == "__main__":
    import sys
    calls, jumps = scan_branches()
    print(f"BL 站点数 {sum(len(v) for v in calls.values())}, 唯一目标 {len(calls)}")
    print(f"B.W 站点数 {sum(len(v) for v in jumps.values())}, 唯一目标 {len(jumps)}")
    for name in ("0x847F6D3E", "0x847F7024"):
        t = int(name, 16)
        print(f"\n{name}: BL 调用者 {calls.get(t, [])}")
        print(f"{name}: B.W 跳转来 {jumps.get(t, [])}")
