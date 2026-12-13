#!/usr/bin/env python3
"""Q4: EGL 关键函数单独定位（delta 法在 EGL 侧不成立，必须用特征匹配）。

Luminol overlay 的前置校验需要这 5 个：
  eglQueryAPI()                     -> 必须 == EGL_OPENVG_API(0x30A1)
  eglGetCurrentContext()            -> 非 0
  eglGetCurrentSurface(EGL_DRAW)    -> 与 surf 匹配（0x3059）
  eglQuerySurface(dpy,surf,attr,*v) -> EGL_WIDTH(0x3057) / EGL_HEIGHT(0x3056)
  eglSwapBuffers(dpy,surf)          -> 挂载点

本脚本用"函数体内的 movw 常量"做指纹定位，不依赖地址偏移。
"""
import bisect
from collections import defaultdict
import gx9img as G
import thumbscan_all as T

img = G.image()
CALLS, JUMPS = T.scan()
MV = T.scan_movw()
ALL_ENTS = sorted(set(CALLS) | set(JUMPS))

EGL_LO, EGL_HI = 0x847F6C00, 0x847FA600

WANT = {
    0x3056: "EGL_HEIGHT", 0x3057: "EGL_WIDTH", 0x3059: "EGL_DRAW",
    0x305A: "EGL_READ", 0x30A0: "EGL_OPENGL_ES_API", 0x30A1: "EGL_OPENVG_API",
    0x30A2: "EGL_OPENGL_API", 0x3008: "EGL_BAD_PARAMETER",
    0x300C: "EGL_BAD_ACCESS", 0x300D: "EGL_BAD_ALLOC", 0x3001: "EGL_NOT_INITIALIZED",
    0x3000: "EGL_SUCCESS", 0x3054: "EGL_CONFIG_CAVEAT",
}


def func_of(a):
    i = bisect.bisect_right(ALL_ENTS, a) - 1
    return ALL_ENTS[i] if i >= 0 else None


def main():
    print("=" * 88)
    print("EGL 层内 EGL 常量 → 所属函数（指纹定位）")
    print("=" * 88)
    by_func = defaultdict(list)
    for site, imm, is_movt, rd in MV:
        if is_movt or not (EGL_LO <= site < EGL_HI):
            continue
        if imm in WANT:
            f = func_of(site)
            by_func[f].append((site, WANT[imm]))

    for f, items in sorted(by_func.items(), key=lambda kv: -len(kv[1])):
        names = sorted({n for _, n in items})
        print(f"\n函数 0x{f:08X}   常量 {names}")
        for site, n in items[:8]:
            print(f"    {site:08X}  {n}")
        # 打印序言
        for a, b, t in G.dis(f, 0x20, 8):
            print(f"      | {a:08X}  {t}")

    print()
    print("=" * 88)
    print("候选解读")
    print("=" * 88)
    for f, items in sorted(by_func.items(), key=lambda kv: -len(kv[1])):
        names = {n for _, n in items}
        guess = []
        if "EGL_OPENGL_ES_API" in names and "EGL_OPENVG_API" in names and "EGL_OPENGL_API" in names:
            guess.append("eglBindAPI 或 initialize（三种 client API 全出现）")
        if "EGL_WIDTH" in names and "EGL_HEIGHT" in names:
            guess.append("eglQuerySurface（宽高查询）")
        if "EGL_DRAW" in names or "EGL_READ" in names:
            guess.append("eglGetCurrentSurface（EGL_DRAW/EGL_READ 选择）")
        if "EGL_BAD_PARAMETER" in names and len(names) == 1:
            guess.append("参数校验分支（可能是 eglBindAPI 的 else 支路）")
        if guess:
            print(f"  0x{f:08X}: {'；'.join(guess)}")


if __name__ == "__main__":
    main()
