#!/usr/bin/env python3
"""Q1: 反汇编指定运行时地址区间（批量）。"""
import sys
import gx9probe as P

buf = P.load()


def show(start, nbytes=0xC0, maxins=40):
    o = P.off(start)
    if o is None:
        print(f"{start:08X}: 超出 dump 覆盖范围")
        return
    print(f"\n===== {start:08X} ({nbytes} B) =====")
    for a, b, t in P.dis_thumb(buf[o:o + nbytes], start, maxins):
        print(f"{a:08X}  {b:<10} {t}")


if __name__ == "__main__":
    args = [int(x, 16) for x in sys.argv[1:]]
    if not args:
        args = [0x84129400, 0x84129500, 0x8412A500]
    for a in args:
        show(a)
