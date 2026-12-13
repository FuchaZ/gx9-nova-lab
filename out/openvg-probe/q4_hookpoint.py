#!/usr/bin/env python3
"""Q4 收尾：挂点可行性与 FDL 文本入口定位。

要回答两件事：
 A. 在哪个地址插入 HUD 绘制调用，才能保证「VG 上下文已就绪、且在同一帧的 present 之前」？
 B. S5 的三处 FDL text 入口能否用 postboot1 的 delta 搬到 GX9？如果不能，
    我们已经定位到的 GX9 自有 FDL 引擎入口是哪几个？
"""
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()

S5_PB1 = 0x07267000
GX9_PB1 = 0x847F0000
PB1_DELTA = GX9_PB1 - S5_PB1


def main():
    print("=" * 84)
    print("A) 挂点：present 前后的调用链与可插入位置")
    print("=" * 84)
    chain = [
        (0x84878A44, "框架回调/任务入口（无 BL 调用者）"),
        (0x848782DE, "显示模式切换（cmp r4,#3/5/6）"),
        (0x848E4B20, "渲染封装（末尾写全局 +0x40）"),
        (0x847F32A0, "UI 渲染主函数"),
        (0x847F420A, "present 封装 → 0x8480A442"),
    ]
    for a, note in chain:
        # 找对该函数的调用点
        sites = sorted(set(CALLS.get(a, [])))
        r = G.dis(a, 4, 1)
        first = r[0][2] if r else "?"
        print(f"\n0x{a:08X}  {note}")
        print(f"    首指令 {first}")
        print(f"    调用点 {[hex(s) for s in sites[:6]]}")

    print()
    print("    => 渲染主函数 0x847F32A0 内部，present（bl 0x847F420A @0x847F3314）之前")
    print("       是 HUD 绘制的天然位置：此时 VG 上下文已由 0x847F32A0 的调用者建立。")

    print()
    print("=" * 84)
    print("B) FDL text 入口：S5 delta 是否适用")
    print("=" * 84)
    print(f"PB1_DELTA = 0x{PB1_DELTA:08X}（S5 postboot1 0x{S5_PB1:08X} -> GX9 0x{GX9_PB1:08X}）\n")
    for name, s5 in (("text_create_path", 0x072A09B6),
                     ("text_release_path", 0x072A09BE),
                     ("text_draw_path", 0x072A09F0)):
        gx9 = s5 + PB1_DELTA
        d = img.read(gx9, 8)
        r = G.dis(gx9, 4, 1)
        first = r[0][2] if r else "(无法解码)"
        print(f"  {name:20} S5 0x{s5:08X} -> GX9 0x{gx9:08X}")
        print(f"      首字节 {d.hex(' ') if d else '-':<24} 首指令 {first}")
    print("\n  => 若首指令不是 push/sub，说明 postboot1 内部布局与 S5 不同，delta 不可用")
    print("     （已单独定位到 GX9 自有的 FDL 引擎入口，见下）")

    print()
    print("=" * 84)
    print("C) GX9 自有 FDL 引擎入口（已独立确认）")
    print("=" * 84)
    own = [
        (0x848016F8, "字体格式判定（按 .FDL/.fdl/.BDF/.bdf/.DIF 扩展名）"),
        (0x848017B6, "格式判定 2（按 8/9 字节魔数）"),
        (0x848018EE, "字体槽索引：slot_table + idx*0x44"),
        (0x848018FA, "字体槽查找 / 装载"),
        (0x848019EA, "字体表遍历（上限 0x20 槽）"),
        (0x848019EA, "↑ 同上"),
        (0x847FD316, "文字布局/绘制（含 UTF-8 处理、调 FDL 引擎）"),
        (0x847FD962, "文字绘制（6 参数，调 0x848018FA 三次）"),
    ]
    seen = set()
    for a, note in own:
        if a in seen:
            continue
        seen.add(a)
        sites = sorted(set(CALLS.get(a, [])))
        r = G.dis(a, 4, 1)
        first = r[0][2] if r else "?"
        print(f"  0x{a:08X}  {first:<22} 被调 {len(sites):2d}  {note}")


if __name__ == "__main__":
    main()
