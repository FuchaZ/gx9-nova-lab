#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 「BOOT 更新 / 恢复通道」静态分析（只读）

背景：交接文档说 GX9 的恢复方案「只找到 MC282.upd / MC282e.upd 的选择逻辑，物理按键组合未确认」。
本脚本把这条逻辑从固件里完整逆出来，回答三个问题：

  1. "a:\\%s.upd" / "a:\\%se.upd" 这两个格式串是谁在用、参数是什么
  2. MC282（基础名）在哪里被拼进去
  3. 触发条件是什么（按键？标志？EEPROM 状态？）

方法：Thumb-2 BL/BLX 编码解析 + 字面量池（PC-relative load）回溯。
不依赖线性反汇编连续性，因为那会被数据段打断。
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

BIN = Path(__file__).resolve().parents[3] / "out" / "mem" / "main_83e80000_00980000.bin"
BASE = 0x83E80000


def load() -> bytes:
    if not BIN.exists():
        raise SystemExit(f"找不到 {BIN}")
    return BIN.read_bytes()


def thumb_bl_sites(d, base, target):
    out = []
    n = len(d)
    for i in range(0, n - 3, 2):
        h1 = struct.unpack_from("<H", d, i)[0]
        if (h1 & 0xF800) != 0xF000:
            continue
        h2 = struct.unpack_from("<H", d, i + 2)[0]
        if (h2 & 0x8000) == 0:
            continue
        s = (h1 >> 10) & 1
        j1 = (h2 >> 13) & 1
        j2 = (h2 >> 11) & 1
        i1 = 1 - (j1 ^ s)
        i2 = 1 - (j2 ^ s)
        imm = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
        if imm & (1 << 24):
            imm -= 1 << 25
        site = base + i
        if site + 4 + imm == target:
            out.append((site, "BLX" if (h2 >> 12) & 1 else "BL"))
    return out


def ldr_literal_targets(d, base, want_lo, want_hi):
    """找 ldr rX,[pc,#imm] 且目标地址落在 [want_lo,want_hi) 的站点。

    Thumb-2: ldr.w Rt,[pc,#imm12] = F8DF Rt 0 imm12
    Thumb-1: ldr   Rt,[pc,#imm8]  = 01001 Rt imm8（目标按 4 字节对齐）
    """
    out = []
    n = len(d)
    for i in range(0, n - 3, 2):
        h1 = struct.unpack_from("<H", d, i)[0]
        # Thumb-1 ldr literal
        if (h1 & 0xF800) == 0x4800:
            rt = (h1 >> 8) & 7
            imm = (h1 & 0xFF) * 4
            site = base + i
            pc = (site + 4) & ~3
            tgt = pc + imm
            if want_lo <= tgt < want_hi:
                out.append((site, tgt, f"r{rt}", 2))
        # Thumb-2 ldr.w literal
        if (h1 & 0xFF7F) == 0xF8DF:
            h2 = struct.unpack_from("<H", d, i + 2)[0]
            if h2 & 0x0800:      # imm12 flag
                rt = (h2 >> 12) & 0xF
                imm = h2 & 0xFFF
                site = base + i
                pc = (site + 4) & ~3
                tgt = pc + imm
                if want_lo <= tgt < want_hi:
                    out.append((site, tgt, f"r{rt}", 4))
    return out


def cstr(d, addr, maxlen=64):
    o = addr - BASE
    if o < 0 or o >= len(d):
        return None
    end = d.find(b"\x00", o, o + maxlen)
    if end < 0:
        return None
    try:
        return d[o:end].decode("ascii")
    except UnicodeDecodeError:
        return None


def disasm(d, addr, count=40):
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    o = addr - BASE
    out = []
    for ins in md.disasm(d[o:o + count * 4], addr):
        out.append((ins.address, ins.mnemonic, ins.op_str, ins.bytes.hex()))
    return out


def main():
    d = load()
    print(f"dump {BIN.name}  {len(d):,} B\n")

    print("=" * 68)
    print("§1  格式串 \"a:\\%s.upd\" / \"a:\\%se.upd\" 在哪里")
    print("=" * 68)
    for pat in (b"a:\\%s.upd", b"a:\\%se.upd"):
        i = d.find(pat)
        print(f"  {pat.decode()!r:16} @ {BASE+i:#010x}")

    lo, hi = 0x83F7C110, 0x83F7C130
    print(f"\n  引用这两个串的指令（ldr literal → [{lo:#x},{hi:#x})）:")
    refs = ldr_literal_targets(d, BASE, lo, hi)
    for site, tgt, rt, ln in refs:
        s = cstr(d, tgt)
        print(f"    {site:#010x}  {rt} ← {tgt:#010x}  {s!r}")

    if refs:
        print("\n  第一个引用点所在函数（往前 0x60 字节）:")
        first = min(r[0] for r in refs)
        for a, m, ops, _ in disasm(d, first - 0x60, 48):
            mark = "  <<<" if any(a == r[0] for r in refs) else ""
            print(f"    {a:#010x}  {m:9} {ops}{mark}")

    print()
    print("=" * 68)
    print("§2  \"MC282\" 基础名的引用")
    print("=" * 68)
    for pat in (b"MC282",):
        start = 0
        while True:
            i = d.find(pat, start)
            if i < 0:
                break
            print(f"  {BASE+i:#010x}  {d[i:i+16]!r}")
            start = i + 1
            lo2, hi2 = BASE + i - 8, BASE + i + 16
            refs2 = ldr_literal_targets(d, BASE, lo2, hi2)
            for site, tgt, rt, ln in refs2:
                print(f"       ← {site:#010x}  {rt} → {tgt:#010x}")

    print()
    print("=" * 68)
    print("§3  谁调用了 updater 入口（含 .upd 路径的那个函数）")
    print("=" * 68)
    if refs:
        first = min(r[0] for r in refs)
        # 找该函数的 push 起点
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
        md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        cand = None
        for ins in md.disasm(d[first - BASE - 0x200:first - BASE], first - 0x200):
            if ins.mnemonic.startswith("push"):
                cand = ins.address
        print(f"  函数起点候选: {cand:#010x}" if cand else "  未找到 push 起点")
        if cand:
            callers = thumb_bl_sites(d, BASE, cand)
            print(f"  调用者 {len(callers)} 处:")
            for a, m in callers:
                print(f"    {a:#010x}  {m}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
