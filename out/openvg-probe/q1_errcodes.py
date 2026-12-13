#!/usr/bin/env python3
"""A 级判据：OpenVG 错误码族在 VG 实现簇内部的出现。

之前用 movw 扫 0x1000-0x1008 得到 393 处"命中"，被判为误报 ——
因为 0x1000 作为立即数在固件里到处都有（缓冲区大小等）。

正确判据：只在 VG 实现簇（0x848D3000..0x848D6000 及其底层 0x84840xxx/0x8482Bxxx）
内部统计这些立即数，并与该函数的语义（返回错误码）对齐。

已知 OpenVG 1.1 错误码：
  0x1000 VG_NO_ERROR                     0x1004 VG_PATH_CAPABILITY_ERROR
  0x1001 VG_BAD_HANDLE_ERROR             0x1005 VG_UNSUPPORTED_IMAGE_FORMAT_ERROR
  0x1002 VG_ILLEGAL_ARGUMENT_ERROR       0x1006 VG_UNSUPPORTED_PATH_FORMAT_ERROR
  0x1003 VG_OUT_OF_MEMORY_ERROR          0x1007 VG_IMAGE_IN_USE_ERROR
                                         0x1008 VG_NO_CONTEXT_ERROR
"""
from collections import Counter, defaultdict
import gx9img as G
import thumbscan_all as T

MV = T.scan_movw()

ZONES = {
    "VG API 簇": (0x848D3000, 0x848D6000),
    "VG 底层(42xx)": (0x84842000, 0x84844000),
    "VG 底层(51xx)": (0x8484E000, 0x84853000),
    "VG 底层(23xx)": (0x84823000, 0x84824000),
    "VG 底层(5Fxx)": (0x8485F000, 0x84860000),
    "EGL 层": (0x847F6D00, 0x847FA500),
}

CODES = {
    0x1000: "VG_NO_ERROR", 0x1001: "VG_BAD_HANDLE_ERROR",
    0x1002: "VG_ILLEGAL_ARGUMENT_ERROR", 0x1003: "VG_OUT_OF_MEMORY_ERROR",
    0x1004: "VG_PATH_CAPABILITY_ERROR", 0x1005: "VG_UNSUPPORTED_IMAGE_FORMAT_ERROR",
    0x1006: "VG_UNSUPPORTED_PATH_FORMAT_ERROR", 0x1007: "VG_IMAGE_IN_USE_ERROR",
    0x1008: "VG_NO_CONTEXT_ERROR",
}

if __name__ == "__main__":
    print("=" * 76)
    print("各区域内的 VG 错误码立即数（movw）")
    print("=" * 76)
    for name, (lo, hi) in ZONES.items():
        hits = defaultdict(list)
        for site, imm, is_movt, rd in MV:
            if not is_movt and lo <= site < hi and imm in CODES:
                hits[imm].append(site)
        total = sum(len(v) for v in hits.values())
        print(f"\n{name}  0x{lo:08X}..0x{hi:08X}   共 {total} 处")
        for imm in sorted(hits):
            print(f"    0x{imm:04X} {CODES[imm]:34} x{len(hits[imm]):3d}  "
                  f"{[hex(s) for s in hits[imm][:4]]}")

    print()
    print("=" * 76)
    print("全镜像：0x1001..0x1008（去掉最易混淆的 0x1000）按区段聚类")
    print("=" * 76)
    blk = Counter()
    for site, imm, is_movt, rd in MV:
        if not is_movt and 0x1001 <= imm <= 0x1008:
            blk[site >> 12] += 1
    for b, n in blk.most_common(12):
        print(f"  0x{b << 12:08X}..0x{(b << 12) + 0xFFF:08X}  x{n}")
