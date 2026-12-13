#!/usr/bin/env python3
"""Q4: EGL 侧的 delta 验证 + VG getter 存在性确认。

EGL 锚点（独立语义证据）：GX9 0x847F8392 是 eglGetError 形态
    push {r4,lr} ; movw r4,#0x3038 ; bl getter ; cbz r0 ;
    ldr r1,[r0,#8] ; movw r2,#0x3000 ; str r2,[r0,#4] ; mov r0,r1 ; pop
  => 读 [+8] 的错误值、把 [+4] 写成 EGL_SUCCESS(0x3000)、返回旧值

VG getter 确认：delta 映射说
  s5_fw_vg_getf 0x065D9432 -> GX9 0x848D412E
  s5_fw_vg_geti 0x065D9450 -> GX9 0x848D414C
  s5_fw_vg_getfv 0x065D948C -> GX9 0x848D4188
  s5_fw_vg_get_paint 0x065D9E04 -> GX9 0x848D4B00
这四条是 HUD 保存/恢复原生 VG 状态的前提，必须逐个验证"有返回值"。
"""
import json
import os
import gx9img as G

img = G.image()
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REG = os.path.join(ROOT, "..", "_refs", "Luminol", "registry", "s5_v29.json")

VG_DELTA = 0x848D40B6 - 0x065D93BA
EGL_S5_GETERROR = 0x064C0D74
EGL_GX9_GETERROR = 0x847F8392
EGL_DELTA = EGL_GX9_GETERROR - EGL_S5_GETERROR


def load_symbols(prefix):
    with open(REG, "r", encoding="utf-8") as f:
        reg = json.load(f)
    return [(s["name"], int(s["addr"], 16), s.get("args", ""), s.get("ret", ""))
            for s in reg["symbols"] if s.get("name", "").startswith(prefix)]


def returns_value(addr, limit=0x40):
    """粗略判据：函数结尾把某个寄存器值留在 r0（mov r0,X / pop 前 r0 已装载）。"""
    ins = G.dis(addr, limit, 20)
    if not ins:
        return False, "无法解码"
    txt = [t for _, _, t in ins]
    first = txt[0]
    has_ret = any("bx\tlr" in t or "pc}" in t or "b.w" in t for t in txt)
    # 看是否有把非零值放入 r0 的动作
    fills_r0 = any(t.startswith("mov\tr0") or t.startswith("ldr\tr0")
                   or t.startswith("movs\tr0") or t.startswith("mov.w\tr0")
                   for t in txt)
    return (has_ret and fills_r0), first


if __name__ == "__main__":
    print("=" * 80)
    print("A) EGL 侧 delta 验证")
    print("=" * 80)
    print(f"锚点：S5 egl_get_error 0x{EGL_S5_GETERROR:08X} -> GX9 0x{EGL_GX9_GETERROR:08X}")
    print(f"EGL_DELTA = 0x{EGL_DELTA:08X}\n")
    egl = load_symbols("s5_fw_egl_")
    print(f"{'S5 地址':<12}{'GX9 预测':<12}{'首指令':<26}符号")
    print("-" * 92)
    for name, s5, args, ret in sorted(egl, key=lambda x: x[1]):
        gx9 = s5 + EGL_DELTA
        r = G.dis(gx9, 4, 1)
        ftxt = r[0][2] if r else "(无法解码)"
        ok = "OK " if r and (ftxt.startswith("push") or ftxt.startswith("sub")
                             or ftxt.startswith("ldr") or ftxt.startswith("mov")) else "?? "
        print(f"0x{s5:08X}  0x{gx9:08X}  {ok}{ftxt:<24} {name}")

    print()
    print("=" * 80)
    print("B) VG getter 存在性（HUD 保存/恢复原生状态的前提）")
    print("=" * 80)
    for name, s5, args, ret in sorted(load_symbols("s5_fw_vg_"), key=lambda x: x[1]):
        if "get" not in name:
            continue
        gx9 = s5 + VG_DELTA
        ok, first = returns_value(gx9)
        print(f"\n{name}   S5 0x{s5:08X} -> GX9 0x{gx9:08X}   ret={ret}")
        print(f"    返回值判据 {'通过' if ok else '未通过'}   首指令 {first}")
        for a, b, t in G.dis(gx9, 0x40, 14):
            print(f"      {a:08X}  {b:<12} {t}")
