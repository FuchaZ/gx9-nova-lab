#!/usr/bin/env python3
"""Q2: 用自研 movw 扫描定位 VG 常量使用点（capstone 文本解析不可靠，弃用）。

同时向上追溯 UI 绘制层（0x847F2Cxx..0x847F36xx）的顶层调用者。
"""
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
MV = T.scan_movw()

VG_NAMES = {
    0x1100: "VG_MATRIX_MODE", 0x1101: "VG_FILL_RULE", 0x1102: "VG_IMAGE_QUALITY",
    0x1103: "VG_RENDERING_QUALITY", 0x1104: "VG_BLEND_MODE", 0x1105: "VG_IMAGE_MODE",
    0x1110: "VG_STROKE_LINE_WIDTH", 0x1112: "VG_STROKE_JOIN_STYLE",
    0x1121: "VG_CLEAR_COLOR", 0x1130: "VG_MASKING", 0x1131: "VG_SCISSORING",
    0x1170: "VG_COLOR_TRANSFORM",
    0x1400: "VG_MATRIX_PATH_USER_TO_SURFACE", 0x1401: "VG_MATRIX_IMAGE_USER_TO_SURFACE",
    0x1402: "VG_MATRIX_FILL_PAINT_TO_USER", 0x1403: "VG_MATRIX_STROKE_PAINT_TO_USER",
    0x1A00: "VG_PAINT_TYPE", 0x1A01: "VG_PAINT_COLOR", 0x1B00: "VG_PAINT_TYPE_COLOR",
}


def consts_in(lo, hi, extra=None):
    want = dict(VG_NAMES)
    if extra:
        want.update(extra)
    found = defaultdict(list)
    for site, imm, is_movt, rd in MV:
        if is_movt:
            continue
        if lo <= site < hi and imm in want:
            found[want[imm]].append(site)
    return found


def trace_up(start, depth=4, max_show=10):
    seen, frontier = set(), [(start, 0)]
    while frontier:
        addr, d = frontier.pop(0)
        if d > depth or addr in seen:
            continue
        seen.add(addr)
        cs = sorted(set(CALLS.get(addr, [])))
        print(f"{'  ' * d}0x{addr:08X}  调用者 {len(cs)}: {[hex(c) for c in cs[:max_show]]}")
        for c in cs[:max_show]:
            frontier.append((c, d + 1))


if __name__ == "__main__":
    print("=" * 74)
    print("UI 绘制层 0x847F2C00..0x847F3700 的 VG 常量使用")
    print("=" * 74)
    f = consts_in(0x847F2C00, 0x847F3700)
    if not f:
        print("  （本区间内未找到 movw 常量；说明常量在更深层函数或经寄存器传入）")
    for k, v in sorted(f.items()):
        print(f"  {k:32} {len(v):3d} 处 {[hex(x) for x in v[:8]]}")

    print()
    print("=" * 74)
    print("全镜像 VG 注册表常量总体分布（movw 命中）")
    print("=" * 74)
    g = consts_in(0x83E80000, 0x84C30000)
    for k, v in sorted(g.items(), key=lambda kv: -len(kv[1])):
        pages = sorted({x >> 12 for x in v})
        print(f"  {k:32} {len(v):4d} 处, 分布 {len(pages)} 个 4K 段")
        # 打印最密集的三段
        from collections import Counter
        c = Counter(x >> 12 for x in v)
        top = ", ".join(f"0x{(p << 12):08X}x{n}" for p, n in c.most_common(3))
        print(f"       热点: {top}")

    print()
    print("=" * 74)
    print("0x847F3588 / 0x847F35C0 / 0x847F36FE 向上追溯")
    print("=" * 74)
    for t in (0x847F3588, 0x847F35C0, 0x847F36FE, 0x847F2C48):
        print(f"\n--- 0x{t:08X} ---")
        trace_up(t, depth=3)
