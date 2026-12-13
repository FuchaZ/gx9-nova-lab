#!/usr/bin/env python3
"""Q3: 解析 FDL 块头字段（不依赖偏移表猜测）。"""
import struct

BUF = open("osdover.bin", "rb").read()


def hdr(at):
    print(f"\n=== 块 @0x{at:08X} ===")
    for r in range(0, 0x50, 16):
        print(f"  +{r:03X}  " + " ".join(f"{x:02x}" for x in BUF[at + r:at + r + 16]))
    print("  按 u32 视图：")
    for off in range(0x18, 0x50, 4):
        v = struct.unpack_from("<I", BUF, at + off)[0]
        note = ""
        if 0 < v < len(BUF):
            note = f"   (可能是指向文件内 0x{v:08X} 的偏移)"
        print(f"    +0x{off:02X}: 0x{v:08X} = {v:12d}{note}")


if __name__ == "__main__":
    for at in (0x19AC0, 0xDCE10, 0x12B4EC, 0x228FD0, 0x2A6110):
        hdr(at)
