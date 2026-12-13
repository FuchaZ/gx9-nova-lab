#!/usr/bin/env python3
"""Q4: 提取运行时关键全局变量的地址（EGL 状态结构、VG 上下文、FDL 引擎句柄）。

方法：从已知函数里的 PC 相对 LDR（literal pool）解析出全局指针地址。
LDR (literal) T1 编码： hw = 01001 Rt imm8 ; 目标 = ((addr+4) & ~3) + imm8*4
目标处存的是"全局变量地址"（该变量再解引用才是结构体）。
"""
import struct
import gx9img as G

img = G.image()


def ldr_literal_value(at):
    """取 at 处 LDR(literal) 指令的字面量值。"""
    b = img.read(at, 2)
    if not b:
        return None, None
    hw = b[0] | (b[1] << 8)
    if (hw & 0xF800) != 0x4800:
        return None, None
    rt = (hw >> 8) & 7
    imm8 = hw & 0xFF
    tgt = ((at + 4) & ~3) + imm8 * 4
    val = img.u32(tgt)
    return rt, val, tgt


def probe(name, sites):
    print(f"\n=== {name} ===")
    for s in sites:
        r = ldr_literal_value(s)
        if r[0] is None:
            print(f"  {s:08X}: 不是 LDR(literal)")
            continue
        rt, val, pool = r
        print(f"  {s:08X}: ldr r{rt}, [pool@{pool:08X}] = 0x{val:08X}")


if __name__ == "__main__":
    # EGL 线程状态 getter 0x847F6D3E 的第一条 ldr r4,[pc,#0x39c]
    probe("EGL 状态全局 (0x847F6D3E 首条 LDR)", [0x847F6D40])
    # 0x847F6E48: ldr r4,[pc,#0x294]
    probe("EGL 表基址 (0x847F6E48)", [0x847F6E4A])
    # 0x848D3E0C 等访问器用的全局
    probe("VG 全局结构 (0x848D3E0C/3E12/3E9A/3EA0/3E6A/3E70)",
          [0x848D3E0C, 0x848D3E12, 0x848D3E9A, 0x848D3EA0, 0x848D3E6A, 0x848D3E70,
           0x848D3E8E, 0x848D3E76, 0x848D3E8E + 2])
    # 0x848D57B0 里没有 ldr，但 0x848D57D0/57D6 有
    probe("VG 错误槽 (0x848D57D0/57D6)", [0x848D57D0, 0x848D57D6])
    # FDL 引擎
    probe("FDL 引擎 (0x847FD33C 段用 r4 传入，另查 0x8481EB90 上下文)", [0x8481EB90])
