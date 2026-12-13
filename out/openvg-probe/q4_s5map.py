#!/usr/bin/env python3
"""交叉验证：S5 相对偏移映射法 + FDL 载荷格式判据。

1) S5(MC801 2.90) 的 VG 入口在 program 域 0x065D9280 附近，
   GX9(program 0x83E80000) 若同布局，应在 0x841D9280。
   检查该处及邻近是否为 VG 实现，以判断"整栈换位置"还是"同位置"。
2) FDL 载荷：对每个子块尝试 OpenVG SEG 流解析，统计合法率。
"""
import struct
import gx9img as G

img = G.image()
S5_PROG = 0x06280000
GX9_PROG = 0x83E80000


def s5_to_gx9(addr):
    return GX9_PROG + (addr - S5_PROG)


if __name__ == "__main__":
    print("=" * 74)
    print("S5 program 域图形入口 → GX9 同偏移处")
    print("=" * 74)
    TARGETS = {
        "vg_get_error": 0x065D9280,
        "vg_seti": 0x065D93D6,
        "vg_clear": 0x065D9B0C,
        "vg_draw_path": 0x065D9D4E,
        "vg_create_paint": 0x065D9DA4,
        "egl_get_current_surf": 0x064C3952,
        "egl_swap_buffers": 0x064C3CDA,
        "egl_get_error": 0x064C0D74,
    }
    for name, a in TARGETS.items():
        g = s5_to_gx9(a)
        d = img.read(g, 16)
        print(f"  {name:22} S5 0x{a:08X} -> GX9 0x{g:08X}: "
              f"{d.hex(' ') if d else '不可读'}")
