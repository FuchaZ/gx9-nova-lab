#!/usr/bin/env python3
"""Q4 汇总：列出所有静态提取到的运行时全局变量地址，并给出 dump 需求区间。

静态镜像（program 0x83E80000..0x847F0000、postboot1 0x847F0000..0x84C30000）
里代码是 PC 相对 + 字面量池，全局变量地址在字面量池中以
"链接地址"形式出现（0x07xxxxxx），运行时 = 链接 + 0x80000000。
这些 0x87xxxxxx 地址落在静态镜像之外 => 只有它们的"内容"需要上机读。
"""
import struct
import gx9img
import gx9img as G

img = G.image()
LINK_TO_RT = 0x80000000

# 已静态定位的运行时全局槽（来自 q4_globals.py 的实测字面量）
GLOBALS = [
    ("EGL 线程状态结构指针槽", 0x07E67774, "0x847F6D3E/0x847F6E48 等 37 处 getter 调用者共用"),
    ("VG 全局结构基址槽", 0x07E5BEE0, "0x848D3E0C/3E12/3E6A/3E70/3E8E/3E9A/3EA0 访问器共用"),
    ("VG 错误码槽", 0x07E5FB34, "0x848D57D0/57D6 读写"),
]

# VG 上下文结构内偏移（从 0x848D57B0 / 0x848D3F7C / 0x84865174 反汇编实测）
VG_CTX_FIELDS = [
    (0x10, "非空校验对象（0x848D57B0/0x848D3F7C 要求非 0）"),
    (0x1C, "VG 上下文核心指针（0x84865174 取其 +0x74/+0x78/+0x7C/+0x80）"),
    (0x28, "非空校验对象（0x848D57B0/0x848D3F7C 要求非 0）"),
]

if __name__ == "__main__":
    print("=" * 88)
    print("运行时全局变量（静态可定位，内容需上机读）")
    print("=" * 88)
    lo = hi = None
    for name, link, note in GLOBALS:
        rt = link + LINK_TO_RT
        ins = img.contains(rt)
        lo = rt if lo is None else min(lo, rt)
        hi = rt if hi is None else max(hi, rt)
        print(f"  {name:26} 链接 0x{link:08X} -> 运行 0x{rt:08X}")
        print(f"      在静态镜像内? {'是' if ins else '否（需上机读）'}   用途: {note}")
    print(f"\n  三者跨度 0x{lo:08X}..0x{hi:08X}，共 0x{hi - lo:X} B")

    print()
    print("=" * 88)
    print("VG 上下文结构内字段偏移（反汇编实测）")
    print("=" * 88)
    for off, note in VG_CTX_FIELDS:
        print(f"  [+0x{off:02X}]  {note}")

    print()
    print("=" * 88)
    print("静态覆盖核对")
    print("=" * 88)
    print(f"  program   0x{gx9img.PROGRAM_BASE:08X}..0x{gx9img.PROGRAM_BASE + gx9img.PROGRAM_LEN:08X}")
    print(f"  postboot1 0x{gx9img.POSTBOOT1_BASE:08X}..0x{gx9img.END:08X}")
    print(f"  => 代码/常量/字体 全部在覆盖内；仅有 {len(GLOBALS)} 个运行时槽需上机读")
