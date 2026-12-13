#!/usr/bin/env python3
"""Q3: 还原 FDL 字体扩展名判定函数 0x848016F8 的完整扩展名表。

Thumb ADR 编码： adr rX, #imm  => 目标 = ((pc + 4) & ~3) + imm，pc = 该指令地址。
本函数把输入路径末尾 4 字节依次与若干 4 字节常量 memcmp，命中即返回格式号。
"""
import gx9img as G

img = G.image()
FUNC = 0x848016F8


def adr_target(ins_addr, b):
    """adr r1, #imm —— 从机器码里取 imm（Thumb ADR = ADD Rd, PC, #imm8*4）。"""
    hw = b[0] | (b[1] << 8)
    imm8 = hw & 0xFF
    pc = (ins_addr + 4) & ~3
    return pc + imm8 * 4, (hw >> 8) & 7


def main():
    print(f"反汇编 {FUNC:08X} 并解析每处 ADR 的字符串目标\n")
    for a, b, t in G.dis(FUNC, 0x100, 40):
        if t.startswith("adr"):
            raw = img.read(a, 2)
            tgt, rd = adr_target(a, raw)
            s = img.cstr(tgt, 8)
            print(f"{a:08X}  adr r{rd}, -> 0x{tgt:08X}  = {s!r}")
        elif t.startswith("cmp") and "r0" in t:
            print(f"{a:08X}  {t}      ; 命中/未命中判断")
        elif t.startswith("bl") and "0x84823814" in t:
            print(f"{a:08X}  {t}   ; memcmp(dst, const, 4)")
        elif t.startswith("bl") and "0x848237fe" in t:
            print(f"{a:08X}  {t}   ; strlen")
        else:
            print(f"{a:08X}  {t}")


if __name__ == "__main__":
    main()
