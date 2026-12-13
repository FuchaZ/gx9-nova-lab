#!/usr/bin/env python3
"""q1b: 判断 0x84B4xxxx 一带的符号名是否被"名字->地址"表引用。

若存在 struct { const char *name; void *fn; } 数组，则 name 字段值会等于
该字符串的运行时地址。扫全镜像 u32 == str_addr 即可定位这类表项。
"""
import struct
import gx9img as G

img = G.image()

NAMES = {
    "eglSwapBuffers": 0x84B4C559,
    "eglSwapInterval": 0x84B4C50E,
    "eglGetError": 0x84B4C52D,
    "vgCreateImageDataDMP": 0x84B4CC3F,
    "vgDrawPathDataDMP": 0x84B4CC54,
    "vgDrawSubImageDMP": 0x84B4CC66,
    "vgMultiDrawImageDMP": 0x84B4CC78,
    "vgCreateImageStandardDataDMP": 0x84B4CC22,
    "PhotoOpenVGerr": 0x8495E070,
}

SEGS = ((0x83E80000, 0x970000), (0x847F0000, 0x440000))


def find_u32(val):
    """全镜像查找 u32 == val，返回站点地址列表。"""
    out = []
    pat = struct.pack("<I", val)
    for base, size in SEGS:
        buf = img.read(base, size)
        i = buf.find(pat)
        while i >= 0:
            if i % 4 == 0:
                out.append(base + i)
            i = buf.find(pat, i + 1)
    return out


if __name__ == "__main__":
    for name, addr in NAMES.items():
        hits = find_u32(addr)
        print(f"\n{name:32} @{addr:08X}  被 u32 引用 {len(hits)} 处")
        for h in hits[:6]:
            # 打印前后 4 个 u32，看是否是 {name, fn} 对
            vals = [img.u32(h + 4 * k) for k in range(-2, 4)]
            fmt = "  ".join(f"{v:08X}" if v is not None else "--------" for v in vals)
            print(f"    {h:08X}: [{fmt}]")
