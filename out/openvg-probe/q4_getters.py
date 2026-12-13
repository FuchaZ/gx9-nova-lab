#!/usr/bin/env python3
"""Q4 关键：判定 GX9 是否存在 VG 状态「读取」入口（vgGeti 族）。

为什么这是可行性判别点：
  Luminol 的 overlay 在绘制前保存 13 个 vgGeti + vgGetf + vgGetfv + 2×vgGetPaint，
  画完严格逆序恢复。没有 getter 就只能"只写不恢复"，必然污染原生 UI 状态
  （原生菜单设的 VG_MASKING/VG_SCISSORING/矩阵会被我们的 HUD 改掉）。

getter 的可识别形态（ARM 上很短，通常是叶子）：
    push {r4,lr} / push {rl}
    bl   0x848D57B0            ; 取上下文
    ldr  rX, [r0, #0x1c]       ; 上下文核心
    ldr  r0, [rX, #imm]        ; 读字段
    bx   lr
本脚本在整个镜像里找"bl 0x848D57B0 → 读结构体字段 → 返回"的短函数。
"""
import bisect
from collections import Counter
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
ALL_ENTS = sorted(set(CALLS) | set(JUMPS))


def next_entry(a):
    i = bisect.bisect_right(ALL_ENTS, a)
    return ALL_ENTS[i] if i < len(ALL_ENTS) else a + 0x400


def is_reader(start):
    """识别 getter 形态。返回 (是否, 说明)。"""
    end = min(next_entry(start), start + 0x60)
    ins = G.dis(start, end - start, 30)
    if not ins:
        return False, ""
    txt = [t for _, _, t in ins]
    has_ctx = any("0x848d57b0" in t for t in txt)
    if not has_ctx:
        return False, ""
    # 取上下文后，加载 [r?, #imm] 并最终返回
    loads = [t for t in txt if t.startswith("ldr") and "#0x" in t]
    rets_via_r0 = any(t.strip() == "bx\tlr" for t in txt)
    if loads and rets_via_r0 and len(ins) <= 12:
        return True, f"{len(ins)} 条, 字段读 {len(loads)} 次"
    return False, ""


def scan_region(lo, hi, label):
    found = []
    for e in ALL_ENTS:
        if not (lo <= e < hi):
            continue
        ok, why = is_reader(e)
        if ok:
            found.append((e, why))
    print(f"\n{label}  0x{lo:08X}..0x{hi:08X}: 识别到 {len(found)} 个 getter 形态函数")
    for e, why in found:
        print(f"    0x{e:08X}  {why}  被调 {len(set(CALLS.get(e, [])))}")
    return found


if __name__ == "__main__":
    a = scan_region(0x848D3000, 0x848D6000, "VG API 簇")
    b = scan_region(0x84823000, 0x84824000, "VG 底层 23xx")
    c = scan_region(0x84842000, 0x84844000, "VG 底层 42xx")
    d = scan_region(0x8484E000, 0x84853000, "VG 底层 4Exx")
    print()
    print(f"合计 {len(a) + len(b) + len(c) + len(d)} 个候选 getter")

    # 已知的 setter 对照
    print("\n对照：已知 setter（有 store，无 return value）")
    for s in (0x848D40D2, 0x848D40EE, 0x848D3FEE):
        end = next_entry(s)
        ins = G.dis(s, min(end - s, 0x40), 20)
        stores = [t for _, _, t in ins if t.startswith("str")]
        print(f"  0x{s:08X}: 非 LDR_{len([t for _,_,t in ins if t.startswith('ldr')])}_STORE_{len(stores)}")
