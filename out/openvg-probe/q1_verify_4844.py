#!/usr/bin/env python3
"""核准 0x848D4844 的身份（此前误记为 vgDrawPath）。

方法：反向用 VG delta 把它换算回 S5 地址，再去 registry 里查最近符号。
同时看它调用的底层 0x84840596 的错误码语义（image vs path）。
"""
import json
import os
import gx9img as G

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REG = os.path.join(ROOT, "..", "_refs", "Luminol", "registry", "s5_v29.json")
VG_DELTA = 0x848D40B6 - 0x065D93BA

img = G.image()

with open(REG, "r", encoding="utf-8") as f:
    reg = json.load(f)

SYMS = sorted((int(s["addr"], 16), s["name"], s.get("args", ""), s.get("ret", ""))
              for s in reg["symbols"])


def nearest(s5addr):
    """返回 (前一个符号, 后一个符号)。"""
    prev = nxt = None
    for a, n, args, ret in SYMS:
        if a <= s5addr:
            prev = (a, n, args, ret)
        elif nxt is None:
            nxt = (a, n, args, ret)
            break
    return prev, nxt


CANDS = [0x848D4844, 0x848D487C, 0x848D4898, 0x848D48C2,
         0x848D4A4A, 0x848D4AA0, 0x848D4808]
KNOWN = {
    0x848D4808: "s5_fw_vg_clear        (+0x752)",
    0x848D4A4A: "s5_fw_vg_draw_path    (+0x994)",
    0x848D4AA0: "s5_fw_vg_create_paint (+0x9EA)",
}

if __name__ == "__main__":
    print(f"VG_DELTA = 0x{VG_DELTA:08X}\n")
    for g in CANDS:
        s5 = g - VG_DELTA
        prev, nxt = nearest(s5)
        print(f"GX9 0x{g:08X}  ->  S5 0x{s5:08X}")
        if g in KNOWN:
            print(f"    registry 已确认: {KNOWN[g]}")
        print(f"    前一个符号: 0x{prev[0]:08X} {prev[1]:28} (+0x{s5 - prev[0]:X})")
        if nxt:
            print(f"    后一个符号: 0x{nxt[0]:08X} {nxt[1]:28} (-0x{nxt[0] - s5:X})")
        print()

    print("=" * 76)
    print("底层 0x84840596 的校验语义（判断 caller 是 image 还是 path）")
    print("=" * 76)
    for a, b, t in G.dis(0x84840596, 0x30, 16):
        note = ""
        if "0x1005" in t:
            note = "  ; VG_UNSUPPORTED_IMAGE_FORMAT_ERROR -> image 语义"
        elif "0x1001" in t:
            note = "  ; VG_BAD_HANDLE_ERROR"
        print(f"  {a:08X}  {b:<12} {t}{note}")
