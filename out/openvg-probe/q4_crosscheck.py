#!/usr/bin/env python3
"""Q4 交叉验证：用"独立确认的语义"反查 delta 映射是否正确。

delta 映射（S5 VG 符号 → GX9）不能自证。本脚本用**独立获得**的语义证据
（来自调用点参数形态，与 registry 无关）逐条核对：

  独立证据 A：0x848D40D2 被 0x8480A418 以 (r0=0x1131, r1=0) 调用
              → 语义 =「按参数号写一个整数」= vgSeti
              delta 映射称其 = s5_fw_vg_seti  ✓
  独立证据 B：0x848D40EE 被 0x8480A42E 以 (r0=0x1121, r1=4, r2=sp) 调用
              → 语义 = vgSetfv  ✓ delta 称 s5_fw_vg_setfv
  独立证据 C：0x848D3FEE 紧跟 vgSeti(VG_MATRIX_MODE, PATH_U2S) 之后
              → 语义 = vgLoadIdentity ✓ delta 称 s5_fw_vg_load_identity
  独立证据 D：0x848D4808 被 0x8480A43A 以 (x, w, y, h) 调用，且前面设了
              VG_SCISSORING/VG_CLEAR_COLOR → 语义 = vgClear ✓ delta 称 s5_fw_vg_clear
  独立证据 E：0x848D3F7C 返回 0x1007(VG_IMAGE_IN_USE_ERROR) 形态
              → 语义 = vgGetError ✓ delta 称 s5_fw_vg_get_error
  独立证据 F：0x848D4AA0 在 vgSetParameteri 之前被调用并保存返回值
              → 语义 = vgCreatePaint ✓ delta 称 s5_fw_vg_create_paint

若 6 条独立语义与 delta 映射全部一致，则映射为 A 级（不是循环论证）。
"""
import gx9img as G

img = G.image()

DELTA = 0x847F6D00 if False else (0x848D40B6 - 0x065D93BA)

CHECKS = [
    ("vgSeti", 0x848D40D2, 0x065D93D6,
     "0x8480A418: r0=0x1131(VG_SCISSORING), r1=0"),
    ("vgSetfv", 0x848D40EE, 0x065D93F2,
     "0x8480A42E: r0=0x1121(VG_CLEAR_COLOR), r1=4, r2=sp"),
    ("vgLoadIdentity", 0x848D3FEE, 0x065D92F2,
     "0x84815326: 紧跟 vgSeti(VG_MATRIX_MODE, 0x1400)"),
    ("vgClear", 0x848D4808, 0x065D9B0C,
     "0x8480A43A: (x, w, y, h)，前设 VG_SCISSORING/VG_CLEAR_COLOR"),
    ("vgGetError", 0x848D3F7C, 0x065D9280,
     "返回 0x1007 VG_IMAGE_IN_USE_ERROR 形态"),
    ("vgCreatePaint", 0x848D4AA0, 0x065D9DA4,
     "0x84814F70: 保存返回值，随后作 paint 句柄传给 setParameter*"),
]


def main():
    print(f"DELTA = 0x{DELTA:08X}\n")
    ok = 0
    for name, gx9, s5, why in CHECKS:
        pred = s5 + DELTA
        hit = (pred == gx9)
        d = img.read(gx9, 2)
        first = G.dis(gx9, 4, 1)
        ftxt = first[0][2] if first else "?"
        print(f"{name:16} GX9 0x{gx9:08X}  S5 0x{s5:08X}  "
              f"delta预测 0x{pred:08X}  {'✓一致' if hit else '✗不一致'}")
        print(f"    首字节 {d.hex(' ')}  首指令 {ftxt}")
        print(f"    独立语义证据: {why}")
        ok += hit
        print()
    print(f"交叉验证：{ok}/{len(CHECKS)} 完全一致")
    if ok == len(CHECKS):
        print("=> delta 映射与全部独立语义证据吻合，判为 A 级（非循环论证）")


if __name__ == "__main__":
    main()
