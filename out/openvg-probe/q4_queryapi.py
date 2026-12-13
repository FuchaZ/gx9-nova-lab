#!/usr/bin/env python3
"""Q4 收尾二：定位 eglQueryAPI，并给出挂点的精确字节。

eglQueryAPI 的形态（最短的 EGL 查询）：
    push {r4,lr}
    bl   0x847F6D3E          ; 取线程状态
    cbz  r0, 失败
    ldr  r0, [r0, #8]        ; [+8] = 当前 client API
    pop  {r4,pc}
即：只有一次 ldr [#8]，且没有后续分派/写入。
"""
import bisect
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
ALL_ENTS = sorted(set(CALLS) | set(JUMPS))
EGL_LO, EGL_HI = 0x847F6C00, 0x847FA600


def scan_queryapi():
    out = []
    for e in ALL_ENTS:
        if not (EGL_LO <= e < EGL_HI):
            continue
        ins = G.dis(e, 0x1C, 10)
        if not ins:
            continue
        txt = [(a, t) for a, _, t in ins]
        if not any("0x847f6d3e" in t for _, t in txt):
            continue
        # 取上下文后只读一次 [+8] 并返回
        loads8 = [a for a, t in txt if t.startswith("ldr\tr0, [r0, #8]")]
        stores = [t for _, t in txt if t.startswith("str")]
        rets = [t for _, t in txt if "pop" in t and "pc" in t]
        if loads8 and not stores and rets and len(ins) <= 8:
            out.append((e, len(ins)))
    return out


PRESENT_CALLS = [0x847F3314, 0x847F3328, 0x847F3454, 0x847F3490, 0x847F2E46, 0x847F2E5A]


def show_hook_sites():
    print("\n" + "=" * 80)
    print("挂点候选：渲染主函数内 present 调用点及其前后字节")
    print("=" * 80)
    for s in PRESENT_CALLS:
        print(f"\n--- 0x{s:08X} ---")
        for a, b, t in G.dis(s - 8, 0x18, 6):
            mark = "  <<< 调 present" if a == s else ""
            print(f"    {a:08X}  {b:<12} {t}{mark}")


if __name__ == "__main__":
    print("=" * 80)
    print("eglQueryAPI 候选")
    print("=" * 80)
    r = scan_queryapi()
    if not r:
        print("  未找到严格形态；列出所有只读 [+8] 的短函数：")
        for e in ALL_ENTS:
            if not (EGL_LO <= e < EGL_HI):
                continue
            ins = G.dis(e, 0x18, 8)
            if ins and any(t.startswith("ldr\tr0, [r0, #8]") for _, _, t in ins):
                print(f"    0x{e:08X}  {len(ins)} 条")
                for a, b, t in ins:
                    print(f"        {a:08X}  {t}")
    else:
        for e, n in r:
            print(f"  0x{e:08X}  {n} 条")
            for a, b, t in G.dis(e, 0x1C, 8):
                print(f"      {a:08X}  {b:<12} {t}")

    show_hook_sites()
