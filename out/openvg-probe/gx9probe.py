#!/usr/bin/env python3
"""GX9 OpenVG 可行性研究 — 通用探查工具。

用途：加载 out/mem/main_83e80000_00980000.bin，做地址换算 / 字符串搜索 /
Thumb 反汇编 / 指针表扫描。只读，不写任何固件。

地址约定（见 docs/analysis/GX9-地址表-v0.md §1）：
  RAM 运行时地址 = 0x83E80000 + file offset      （dump 直接映射）
  program   链接基址 0x03E80000，长度 0x970000  -> 止于 0x047F0000
  postboot1 链接基址 0x047F0000，长度 0x440000  -> 止于 0x04C30000
  dump 覆盖 0x83E80000 .. 0x84800000（9,961,472 B），postboot1 仅头 64 KiB。
"""
import os
import struct
import sys

DUMP = os.path.join(os.path.dirname(__file__), "..", "mem", "main_83e80000_00980000.bin")
DUMP_BASE = 0x83E80000
DUMP_LEN = 9961472
POSTBOOT1_RT = 0x847F0000      # postboot1 运行时基址
PROGRAM_RT = 0x83E80000        # program 运行时基址
PROGRAM_LEN = 0x970000         # 9,895,936


def load(path=DUMP):
    with open(path, "rb") as f:
        data = f.read()
    return data


def off(rt_addr, base=DUMP_BASE):
    """运行时地址 -> dump 内文件偏移；越界返回 None。"""
    o = rt_addr - base
    if 0 <= o < DUMP_LEN:
        return o
    return None


def rd32(buf, o):
    return struct.unpack_from("<I", buf, o)[0]


def strings(buf, minlen=4, lo=0, hi=None, printable=None):
    """提取可打印 ASCII 串，返回 (偏移, 串) 列表。"""
    hi = len(buf) if hi is None else hi
    out = []
    cur = bytearray()
    start = lo
    for i in range(lo, hi):
        c = buf[i]
        ok = 0x20 <= c <= 0x7E
        if ok:
            if not cur:
                start = i
            cur.append(c)
        else:
            if len(cur) >= minlen:
                out.append((start, cur.decode("ascii")))
            cur = bytearray()
    if len(cur) >= minlen:
        out.append((start, cur.decode("ascii")))
    return out


def find(patt, buf=None, lo=0, hi=None):
    """字节串搜索，返回偏移列表。"""
    buf = load() if buf is None else buf
    hi = len(buf) if hi is None else hi
    res = []
    i = buf.find(patt, lo, hi)
    while i >= 0:
        res.append(i)
        i = buf.find(patt, i + 1, hi)
    return res


def scan_ptr_table(buf, lo, hi, step=4, min_run=4, base=DUMP_BASE):
    """扫描连续递增的函数指针（Thumb 标记位 |1）区间。

    返回 [(起始偏移, 条目数, 首个目标地址)]。
    """
    runs = []
    i = lo
    while i + step <= hi:
        v = rd32(buf, i)
        if v & 1 and (v - 1) - base >= 0 and (v - 1) - base < DUMP_LEN:
            j = i + step
            n = 1
            last = v
            while j + step <= hi:
                w = rd32(buf, j)
                if not (w & 1):
                    break
                t = w - 1
                if not (0 <= t - base < DUMP_LEN):
                    break
                # 允许小幅跳跃（导出表不保证有序），但拒绝巨大跨度
                if abs(t - last) > 0x20000:
                    break
                last = w
                n += 1
                j += step
            if n >= min_run:
                runs.append((i, n, rd32(buf, i) - 1))
                i = j
                continue
        i += step
    return runs


def dis_thumb(data, addr, count=40):
    """Thumb-2 反汇编 count 条指令；返回 [(地址, 字节, 文本)]。"""
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    md.detail = True
    out = []
    for ins in md.disasm(data, addr):
        out.append((ins.address, bytes(ins.bytes).hex(), f"{ins.mnemonic}\t{ins.op_str}"))
        if len(out) >= count:
            break
    return out


def dis_range(buf, rt_start, rt_end, base=DUMP_BASE):
    """按运行时地址范围反汇编。"""
    o0 = off(rt_start, base)
    o1 = off(rt_end, base)
    if o0 is None or o1 is None:
        return []
    return dis_thumb(buf[o0:o1], rt_start, count=10 ** 9)


def hexdump(buf, o, n):
    for r in range(0, n, 16):
        chunk = buf[o + r:o + r + 16]
        hx = " ".join(f"{c:02x}" for c in chunk)
        asc = "".join(chr(c) if 0x20 <= c <= 0x7E else "." for c in chunk)
        print(f"  {DUMP_BASE + o + r:08X}  {hx:<48}  {asc}")


def main():
    buf = load()
    print(f"dump: {len(buf)} B, base 0x{DUMP_BASE:08X} .. 0x{DUMP_BASE + len(buf):08X}")
    print(f"postboot1 offset in dump: 0x{POSTBOOT1_RT - DUMP_BASE:06X}")
    print(f"program  length 0x{PROGRAM_LEN:X} -> 0x{PROGRAM_RT + PROGRAM_LEN:08X}")


if __name__ == "__main__":
    main()
