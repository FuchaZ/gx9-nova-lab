#!/usr/bin/env python3
"""Q2: 定位 GX9 自己的 OpenVG 绘制代码，并回溯它的调用链。

已知 VG 用户代码在 0x847FD4xx..0x847FFFFx（含 VG_PAINT_TYPE/COLOR 常量）。
本脚本：
  1) 识别该段内的函数边界（push.w/push 序言）
  2) 找这些函数的全部调用者
  3) 继续向上回溯两层，看最终挂在哪个渲染 pass
"""
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()

VG_USER_LO = 0x847FD000
VG_USER_HI = 0x84800000


def prologues(lo, hi):
    """识别函数序言：push {..,lr} / push.w {..,lr} / sub sp,#imm 紧随。"""
    out = []
    r = G.dis(lo, hi - lo, 4000)
    for i, (a, b, t) in enumerate(r):
        if t.startswith("push") and "lr" in t:
            out.append(a)
    return out


def callers_of(addr):
    return sorted(CALLS.get(addr, []))


def name_context(addr, span=10):
    """给出地址所在的函数（向前找最近序言）。"""
    for back in range(0, 0x2000, 2):
        a = addr - back
        if not img.contains(a):
            break
        r = G.dis(a, 4, 1)
        if not r:
            continue
        t = r[0][2]
        if t.startswith("push") and "lr" in t:
            return a
    return None


if __name__ == "__main__":
    print("=" * 74)
    print(f"VG 用户代码段 {VG_USER_LO:08X}..{VG_USER_HI:08X} 的函数序言")
    print("=" * 74)
    funcs = prologues(VG_USER_LO, VG_USER_HI)
    print(f"识别到 {len(funcs)} 个序言")
    for f in funcs:
        cs = callers_of(f)
        print(f"  {f:08X}  被调 {len(cs)} 次  {[hex(c) for c in cs[:5]]}")
