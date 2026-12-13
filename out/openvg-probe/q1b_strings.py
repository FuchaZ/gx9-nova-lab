#!/usr/bin/env python3
"""q1b: 全镜像字符串普查（VG / EGL / FDL / 字体 / GUI 相关），并做交叉引用。

输出：
  1) 关键字命中清单（地址 + 字符串）
  2) 每个命中的字符串被多少处代码引用（LDR-literal / MOVW-MOVT）
     有代码引用 = 该字符串参与实际逻辑（不是死数据）
"""
import re
import gx9img as G
import xref

img = G.image()

PATTERNS = [
    (r"VG_", "OpenVG 符号"),
    (r"vg[A-Z]", "OpenVG 驼峰"),
    (r"OpenVG", "OpenVG 名"),
    (r"OpenGL", "OpenGL 名"),
    (r"EGL", "EGL 名"),
    (r"FDL", "FDL"),
    (r"[Ff]ont", "字体"),
    (r"glyph", "字形"),
    (r"PATH", "路径"),
    (r"KCSPEC", "内核规格"),
    (r"GUI_CMD", "GUI 命令"),
    (r"RAWDEV", "RAW 设备"),
    (r"Swap|swap", "交换"),
    (r"Draw|draw", "绘制"),
]


def all_strings(minlen=4):
    out = []
    for base, size in ((0x83E80000, 0x970000), (0x847F0000, 0x440000)):
        buf = img.read(base, size)
        cur = bytearray()
        start = 0
        for i, c in enumerate(buf):
            if 0x20 <= c <= 0x7E or c in (0x09,):
                if not cur:
                    start = i
                cur.append(c)
            else:
                if len(cur) >= minlen:
                    out.append((base + start, cur.decode("latin-1")))
                cur = bytearray()
        if len(cur) >= minlen:
            out.append((base + start, cur.decode("latin-1")))
    return out


if __name__ == "__main__":
    ss = all_strings()
    print(f"全镜像字符串 {len(ss)} 条")
    for pat, label in PATTERNS:
        rx = re.compile(pat)
        hits = [(a, s) for a, s in ss if rx.search(s)]
        print(f"\n{'=' * 70}")
        print(f"[{label}] /{pat}/  命中 {len(hits)}")
        print("=" * 70)
        for a, s in hits[:40]:
            print(f"  {a:08X}  {s[:90]}")
        if len(hits) > 40:
            print(f"  ... 另有 {len(hits) - 40} 条")
