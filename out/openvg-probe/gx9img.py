#!/usr/bin/env python3
"""统一的 GX9 运行时地址读取层。

覆盖范围（全部为本地官方明文，零上机）：
  program   0x83E80000 .. 0x847F0000   9,895,936 B
  postboot1 0x847F0000 .. 0x84C30000   4,456,448 B

program 取自 RAM dump out/mem/main_83e80000_00980000.bin 的前 0x970000 B，
postboot1 取自离线解密产物 postboot1.bin（SHA-256 已按 UPD 目录签名校验）。
两者在 0x847F0000 处拼接后与 dump 尾部 64 KiB 逐字节相同（已验证），
因此这条覆盖链是自洽的。
"""
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

PROGRAM_BASE = 0x83E80000
PROGRAM_LEN = 0x970000
POSTBOOT1_BASE = 0x847F0000
POSTBOOT1_LEN = 0x440000
END = POSTBOOT1_BASE + POSTBOOT1_LEN          # 0x84C30000


def _load_program():
    with open(os.path.join(ROOT, "out", "mem", "main_83e80000_00980000.bin"), "rb") as f:
        return f.read()[:PROGRAM_LEN]


def _load_postboot1():
    with open(os.path.join(HERE, "postboot1.bin"), "rb") as f:
        return f.read()


class Image:
    """两段式地址空间。"""

    def __init__(self):
        self.prog = _load_program()
        self.pb1 = _load_postboot1()
        assert len(self.prog) == PROGRAM_LEN, len(self.prog)
        assert len(self.pb1) == POSTBOOT1_LEN, len(self.pb1)

    def seg(self, addr):
        """返回 (bytes, base)，越界返回 (None, None)。"""
        if PROGRAM_BASE <= addr < PROGRAM_BASE + PROGRAM_LEN:
            return self.prog, PROGRAM_BASE
        if POSTBOOT1_BASE <= addr < END:
            return self.pb1, POSTBOOT1_BASE
        return None, None

    def read(self, addr, n):
        b, base = self.seg(addr)
        if b is None:
            return None
        o = addr - base
        if o + n > len(b):
            return None
        return b[o:o + n]

    def u32(self, addr):
        d = self.read(addr, 4)
        return struct.unpack("<I", d)[0] if d else None

    def u16(self, addr):
        d = self.read(addr, 2)
        return struct.unpack("<H", d)[0] if d else None

    def cstr(self, addr, maxlen=200):
        d = self.read(addr, maxlen)
        if d is None:
            return None
        z = d.find(b"\0")
        return d[:z if z >= 0 else maxlen].decode("latin-1")

    def contains(self, addr):
        return self.seg(addr)[0] is not None


_IMG = None


def image():
    global _IMG
    if _IMG is None:
        _IMG = Image()
    return _IMG


def dis(addr, nbytes=0xC0, maxins=60):
    """反汇编（Thumb-2）。返回 [(addr, hexbytes, text)]。"""
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
    img = image()
    data = img.read(addr, nbytes)
    if data is None:
        return []
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    out = []
    for ins in md.disasm(data, addr):
        out.append((ins.address, bytes(ins.bytes).hex(), f"{ins.mnemonic}\t{ins.op_str}"))
        if len(out) >= maxins:
            break
    return out


def show(addr, nbytes=0xC0, maxins=60):
    print(f"\n===== {addr:08X} =====")
    if not image().contains(addr):
        print("  (超出已解密覆盖范围)")
        return
    r = dis(addr, nbytes, maxins)
    if not r:
        raw = image().read(addr, 16)
        print(f"  (capstone 无法解码，首字节 {raw.hex(' ')})")
        return
    for a, b, t in r:
        print(f"{a:08X}  {b:<12} {t}")


def scan_branches_all():
    """全镜像（program + postboot1）BL/B.W 目标 -> 站点列表。"""
    import thumbscan_all
    return thumbscan_all.scan()


if __name__ == "__main__":
    img = image()
    print(f"program   {PROGRAM_BASE:08X}..{PROGRAM_BASE + PROGRAM_LEN:08X}  {len(img.prog):,} B")
    print(f"postboot1 {POSTBOOT1_BASE:08X}..{END:08X}  {len(img.pb1):,} B")
    print(f"覆盖终点  {END:08X}")
