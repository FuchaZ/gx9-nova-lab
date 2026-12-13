#!/usr/bin/env python3
"""Q3: 定位 FDL 文本引擎 API 面（对应 Luminol 的 text_create_path / release_path / draw_path）。

已知锚点：
  0x848018EE  字体槽索引：r0 = slot_table; 每项 0x44 B (r1*17*4)
  0x848018FA  字体槽查找/装载（返回 4 / -2）
  0x848019EA  遍历字体表（上限 0x20）
  FDL blob    0x849883D0（osdover 已确认同为 'FDL Font' 容器）

本脚本：列出这些函数的调用者、以及调用 VG 路径绘制（vgDrawPath/SEG 命令）的函数。
"""
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
MV = T.scan_movw()

ANCHORS = {
    0x848018EE: "字体槽索引",
    0x848018FA: "字体槽查找/装载",
    0x848019EA: "字体表遍历",
    0x848017B6: "格式判定?",
    0x848016F8: "格式判定2?",
}


def callers(t):
    return sorted(set(CALLS.get(t, [])))


if __name__ == "__main__":
    print("=" * 74)
    print("FDL 字体函数锚点的调用者")
    print("=" * 74)
    for t, name in ANCHORS.items():
        cs = callers(t)
        print(f"\n0x{t:08X} [{name}]  BL {len(cs)} 处")
        for c in cs[:12]:
            print(f"    call@{c:08X}")

    print()
    print("=" * 74)
    print("VG 路径绘制相关常量（SEG_* / VG_PATH_DATATYPE）使用点")
    print("=" * 74)
    # SEG 命令以低两位编码在 u8 中：MOVE_TO=2, LINE_TO=4, QUAD_TO=0xA, CUBIC_TO=0xC, CLOSE=0
    # 更可靠的判据：找 vgDrawPath 的候选（bl 到 0x848D4844 等）
    for t in (0x848D4844, 0x848D46A2, 0x848D4808):
        cs = callers(t)
        print(f"  0x{t:08X}: {len(cs)} 处 {[hex(c) for c in cs[:8]]}")
