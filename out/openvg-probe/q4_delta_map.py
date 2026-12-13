#!/usr/bin/env python3
"""Q4 核心：用「S5 函数族相对间距」把整张 VG API 表映射到 GX9，并逐条验证。

发现过程（实测）：
  S5(MC801 2.90) 的 VG 入口在 program 域相邻排列，间距是：
    vg_setf   0x065D93BA
    vg_seti   0x065D93D6  +0x1C
    vg_setfv  0x065D93F2  +0x38
    vg_getf   0x065D9432  +0x78
    vg_geti   0x065D9450  +0x96
    vg_getfv  0x065D948C  +0xD2
  GX9 在 postboot1 的对应函数（已独立确认 vgSeti/vgSetfv 语义）间距完全相同：
    (setf)   0x848D40B6
    vgSeti   0x848D40D2  +0x1C
    vgSetfv  0x848D40EE  +0x38
    (getf)   0x848D412E  +0x78
    (geti)   0x848D414C  +0x96
    (getfv)  0x848D4188  +0xD2

=> GX9 的 VG 库与 S5 的 VG 库是同一份源码、同顺序编译，只是基址不同。
   因此可以用 DELTA = 0x848D40B6 - 0x065D93BA 把 S5 的每个 VG 入口精确搬到 GX9。

注意：这个 DELTA 只对 VG 库内部成立（S5 的 VG 在 program，GX9 的在 postboot1）。
      EGL 库与 FDL 文本库要各自另定锚点，不能套用同一个 DELTA。
"""
import json
import os
import gx9img as G

img = G.image()
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REG = os.path.join(ROOT, "..", "_refs", "Luminol", "registry", "s5_v29.json")

S5_ANCHOR = 0x065D93BA          # s5_fw_vg_setf
GX9_ANCHOR = 0x848D40B6         # GX9 同位置（间距链验证得出）
DELTA = GX9_ANCHOR - S5_ANCHOR


def load_vg_symbols():
    with open(REG, "r", encoding="utf-8") as f:
        reg = json.load(f)
    out = []
    for s in reg["symbols"]:
        n = s.get("name", "")
        if n.startswith("s5_fw_vg_"):
            out.append((n, int(s["addr"], 16), s.get("args", ""), s.get("ret", "")))
    return sorted(out, key=lambda x: x[1])


def looks_like_thumb_func(addr):
    """粗略判据：能解码出至少 3 条指令，且首指令是 push/sub/ldr/mov 等函数开局常见形态。"""
    d = img.read(addr, 4)
    if d is None:
        return False, "不可读"
    r = G.dis(addr, 8, 2)
    if not r:
        return False, "无法解码"
    t = r[0][2]
    ok = (t.startswith("push") or t.startswith("sub") or t.startswith("ldr")
          or t.startswith("mov") or t.startswith("cmp") or t.startswith("b.w"))
    return ok, t


def main():
    print(f"S5 锚点 0x{S5_ANCHOR:08X} -> GX9 锚点 0x{GX9_ANCHOR:08X}")
    print(f"DELTA = 0x{DELTA:08X}\n")

    syms = load_vg_symbols()
    print(f"registry 中 s5_fw_vg_* 共 {len(syms)} 个\n")
    print(f"{'S5 地址':<12}{'−锚点':<9}{'GX9 地址':<12}{'首指令':<22}符号")
    print("-" * 108)

    good = bad = 0
    for name, s5, args, ret in syms:
        rel = s5 - S5_ANCHOR
        gx9 = GX9_ANCHOR + rel
        ok, first = looks_like_thumb_func(gx9)
        mark = "OK " if ok else "?? "
        if ok:
            good += 1
        else:
            bad += 1
        print(f"0x{s5:08X}  {rel:+8X} 0x{gx9:08X}  {mark}{first:<18} {name}")
    print(f"\n可解码 {good} / 异常 {bad}  (共 {len(syms)})")


if __name__ == "__main__":
    main()
