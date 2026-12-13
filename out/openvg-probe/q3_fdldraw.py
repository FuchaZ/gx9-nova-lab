#!/usr/bin/env python3
"""Q3: 反汇编 FDL 文字绘制函数，列出全部 BL 目标并分类。

分类规则：
  VG API thunk   : 0x848D3000..0x848D6000（OpenVG 实现簇）
  FDL 字体引擎   : 0x84801600..0x84801B00（字体槽/格式判定）
  其它           : 其余

目的：证明「字形 → OpenVG 路径 → vgDrawPath」这条链，从而确认 GX9 的
FDL 字体是 PATH 矢量字形（与 Luminol 同构）。
"""
import gx9img as G
import thumbscan_all as T

CALLS, JUMPS = T.scan()
img = G.image()


def cls(t):
    if 0x848D3000 <= t < 0x848D6000:
        return "VG-API"
    if 0x84801600 <= t < 0x84801B00:
        return "FDL引擎"
    if 0x8482A000 <= t < 0x8482C000:
        return "VG-path-op"
    return "其它"


def dump_func(start, nbytes):
    print(f"\n{'=' * 78}\n函数 0x{start:08X}  ({nbytes} B)\n{'=' * 78}")
    seen = []
    for a, b, t in G.dis(start, nbytes, 400):
        line = f"{a:08X}  {b:<12} {t}"
        if t.startswith("bl"):
            tgt = None
            if t.startswith("bl\t#0x"):
                tgt = int(t.split("#0x")[1], 16)
            if tgt is not None:
                line += f"      [{cls(tgt)}]"
                seen.append(tgt)
        print(line)
    print(f"\n  本函数调用的唯一目标 {len(set(seen))} 个：")
    for t in sorted(set(seen)):
        print(f"    {t:08X}  {cls(t)}  (被调 {len(set(CALLS.get(t, [])))} 处)")


if __name__ == "__main__":
    dump_func(0x847FD316, 0x140)
