#!/usr/bin/env python3
"""test_keyswallow.py -- the navv4 SWALLOW contract, checked against the REAL GX9 firmware bytes.

Why this file exists
--------------------
keyswallow.c's whole safety argument is two 4-byte patches built on firmware words that must be
exactly what the image contains.  None of that can be asserted by reading the C, so this suite does
two independent things:

  K1..K11  the HEADER agrees with the IMAGE: every address/data constant in keyswallow.h is read
           out of the header text and compared with 03_program.bin, and the caller sets are
           recomputed with an exact, disassembly-independent Thumb BL scan (hand-decoded, then
           verified with capstone -- kit/'s linear sweep desyncs on literal pools).
  U1..U10  the PATCH SEMANTICS under unicorn: with the patch word in place the function returns
           immediately (2 instructions, the documented value) and writes NOT ONE BYTE; with the
           original word it runs on into the firmware call that identifies it.  A fresh emulator is
           used for every case: unicorn keeps a translation cache, and re-using one instance after
           rewriting the bytes would silently test the old instructions.

usage: python port/gx9/navv4/test_keyswallow.py [--verbose]
exit 0 = every assertion passed.
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROG = ROOT / "out" / "gx9_dec" / "03_program.bin"
HDR = HERE / "keyswallow.h"

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB            # noqa: E402
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE, UC_HOOK_MEM_WRITE  # noqa: E402
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,  # noqa: E402
                               UC_ARM_REG_LR, UC_ARM_REG_SP)

VERBOSE = "--verbose" in sys.argv
BASE = 0x03E80000
IMG = PROG.read_bytes()
MD = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
FAILS = []
CHECKS = 0


def ck(cond, what):
    global CHECKS
    CHECKS += 1
    if cond:
        if VERBOSE:
            print("  ok   %s" % what)
    else:
        FAILS.append(what)
        print("  FAIL %s" % what)


def u32(a):
    return struct.unpack_from("<I", IMG, a - BASE)[0]


# --------------------------------------------------------------------------- K: header vs image
def header_consts():
    """read the numeric #defines out of keyswallow.h (the trailing comment is optional)."""
    txt = HDR.read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"^#define\s+(KSW_[A-Z0-9_]+)\s+(0x[0-9A-Fa-f]+)u?\s*(?:/\*|$)", txt, re.M):
        out[m.group(1)] = int(m.group(2), 16)
    return out


def bl_scan(target):
    """exact 32-bit Thumb BL/BLX scan: candidates from the encoding, verified with capstone."""
    import numpy as np
    a = np.frombuffer(IMG, dtype="<u2")
    hits = []
    cand = np.nonzero((a[:-1] & 0xF800) == 0xF000)[0]
    for k in cand:
        k = int(k)
        h2 = int(a[k + 1])
        if (h2 & 0xD000) != 0xD000:
            continue
        S = (int(a[k]) >> 10) & 1
        imm10 = int(a[k]) & 0x3FF
        J1 = (h2 >> 13) & 1
        J2 = (h2 >> 11) & 1
        imm11 = h2 & 0x7FF
        I1 = 1 ^ (J1 ^ S)
        I2 = 1 ^ (J2 ^ S)
        v = (S << 24) | (I1 << 23) | (I2 << 22) | (imm10 << 12) | (imm11 << 1)
        if v & (1 << 24):
            v -= 1 << 25
        addr = BASE + 2 * k
        if addr + 4 + v != target:
            continue
        ins = list(MD.disasm(IMG[2 * k:2 * k + 4], addr))
        if not ins or ins[0].mnemonic not in ("bl", "blx"):
            continue
        hits.append(addr)
    return sorted(hits)


def test_header_agrees_with_image():
    c = header_consts()
    need = ["KSW_KEY_SITE", "KSW_KEY_ORIG", "KSW_KEY_SIG2", "KSW_KEY_TAIL", "KSW_KEY_TAIL_W",
            "KSW_KEY_PATCH", "KSW_TOUCH_SITE", "KSW_TOUCH_ORIG", "KSW_TOUCH_SIG2",
            "KSW_TOUCH_SIG3", "KSW_TOUCH_PATCH", "KSW_KEY_WORD", "KSW_KEY_REC",
            "KSW_KEY_MGR", "KSW_KEY_LATCH"]
    missing = [n for n in need if n not in c]
    ck(not missing, "K1 keyswallow.h defines every site/word constant (missing: %s)" % missing)

    addrs = [n for n in c if n.endswith("_SITE") or n == "KSW_KEY_TAIL"]
    ck(all(0x03E80000 <= c[n] < 0x03E80000 + len(IMG) for n in addrs),
       "K2 every header ADDRESS points inside the 03_program.bin window (%s)" % ", ".join(sorted(addrs)))
    # ... and the reverse: nothing that is NOT an address may hide in that window
    data = [n for n in c if n in ("KSW_KEY_ORIG", "KSW_KEY_SIG2", "KSW_KEY_TAIL_W", "KSW_KEY_PATCH",
                                  "KSW_TOUCH_ORIG", "KSW_TOUCH_SIG2", "KSW_TOUCH_SIG3", "KSW_TOUCH_PATCH")]
    ck(all(not (0x03E80000 <= c[n] < 0x03E80000 + len(IMG)) for n in data),
       "K3 the DATA constants are not mistaken for addresses")
    ck(len(IMG) == 9895936, "K4 image size is the documented 9,895,936 B (got %d)" % len(IMG))

    ck(u32(c["KSW_KEY_SITE"]) == c["KSW_KEY_ORIG"],
       "K5 key site 0x%08X holds 0x%08X (30 b5 85 b0)" % (c["KSW_KEY_SITE"], c["KSW_KEY_ORIG"]))
    ck(u32(c["KSW_KEY_SITE"] + 4) == c["KSW_KEY_SIG2"], "K5b key site +4 holds 0x%08X" % c["KSW_KEY_SIG2"])
    ck(u32(c["KSW_KEY_TAIL"]) == c["KSW_KEY_TAIL_W"],
       "K5c key tail 0x%08X holds 0x%08X (bl msg_snd 0x0421ACF4)" % (c["KSW_KEY_TAIL"], c["KSW_KEY_TAIL_W"]))
    ck(u32(c["KSW_TOUCH_SITE"]) == c["KSW_TOUCH_ORIG"],
       "K6 touch site 0x%08X holds 0x%08X (2d e9 f7 4f)" % (c["KSW_TOUCH_SITE"], c["KSW_TOUCH_ORIG"]))
    ck(u32(c["KSW_TOUCH_SITE"] + 4) == c["KSW_TOUCH_SIG2"], "K6b touch site +4 holds 0x%08X" % c["KSW_TOUCH_SIG2"])
    ck(u32(c["KSW_TOUCH_SITE"] + 8) == c["KSW_TOUCH_SIG3"], "K6c touch site +8 holds 0x%08X" % c["KSW_TOUCH_SIG3"])

    for name, site, orig, sig2 in (("key", c["KSW_KEY_SITE"], c["KSW_KEY_ORIG"], c["KSW_KEY_SIG2"]),
                                   ("touch", c["KSW_TOUCH_SITE"], c["KSW_TOUCH_ORIG"], c["KSW_TOUCH_SIG2"])):
        n = IMG.count(struct.pack("<II", orig, sig2))
        ck(n == 1, "K7 the 8-byte %s-site signature is unique in the whole image (hits=%d)" % (name, n))

    key_callers = bl_scan(c["KSW_KEY_SITE"])
    touch_callers = bl_scan(c["KSW_TOUCH_SITE"])
    ck(key_callers == [0x041B5CA0, 0x041B60E8],
       "K8 key publisher callers are exactly the two key-record paths (%s)"
       % " ".join("0x%08X" % x for x in key_callers))
    ck(touch_callers == [0x041F8E54],
       "K9 touch constructor has exactly one caller, inside touch_scan (%s)"
       % " ".join("0x%08X" % x for x in touch_callers))
    for name, site in (("key", c["KSW_KEY_SITE"]), ("touch", c["KSW_TOUCH_SITE"])):
        ck(not bl_scan(site + 2), "K10 no BL targets 0x%08X+2: the patch covers the whole entry (%s)"
           % (site, name))

    for word, want in ((c["KSW_KEY_PATCH"], "r0, #1"), (c["KSW_TOUCH_PATCH"], "r0, #0")):
        ins = list(MD.disasm(struct.pack("<I", word), 0))
        ck([i.mnemonic for i in ins] == ["movs", "bx"] and ins[0].op_str == want,
           "K11 patch word 0x%08X decodes as movs %s; bx lr" % (word, want))


# --------------------------------------------------------------------------- U: unicorn semantics
RET = 0x00100000
STACK = 0x06100000
RECPAGE = 0x06219000
ALLOC = 0x041EB75C          # the message-buffer allocator the unpatched publisher calls first


class Emu:
    """one fresh emulator per scenario: unicorn caches translated blocks, so rewriting the site's
    bytes in a live instance can still execute the old instructions."""

    def __init__(self):
        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(BASE, 0x970000)
        uc.mem_write(BASE, IMG)
        uc.mem_map(STACK, 0x20000)
        uc.mem_map(RECPAGE, 0x1000)
        uc.mem_map(RET & ~0xFFF, 0x1000)                # the fake return address lands here
        uc.reg_write(UC_ARM_REG_SP, STACK + 0x1F000)
        self.seen = []
        self.writes = []
        self.stop_at = set()
        uc.hook_add(UC_HOOK_CODE, self._code)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._wr)

    def _code(self, uc, address, size, user):
        self.seen.append(address)
        if address in self.stop_at:
            uc.emu_stop()

    def _wr(self, uc, access, address, size, value, user):
        self.writes.append((address, size, value))

    def call(self, addr, regs, stop_at=(), limit=400):
        self.seen = []
        self.writes = []
        self.stop_at = set(stop_at) | {RET, RET | 1}
        self.uc.reg_write(UC_ARM_REG_LR, RET | 1)
        for reg, val in regs:
            self.uc.reg_write(reg, val)
        self.uc.emu_start(addr | 1, 0, count=limit)
        return self.uc.reg_read(UC_ARM_REG_R0)

    def body(self):
        """the instructions executed inside the firmware image (the fake return pad excluded)."""
        return [a for a in self.seen if (BASE <= a < BASE + len(IMG))]


def test_patch_semantics():
    c = header_consts()
    rec = c["KSW_KEY_REC"]

    # --- U1-U3: with the patch word the key publisher returns 1 in exactly two instructions
    e = Emu()
    e.uc.mem_write(c["KSW_KEY_SITE"], struct.pack("<I", c["KSW_KEY_PATCH"]))
    r0 = e.call(c["KSW_KEY_SITE"], [(UC_ARM_REG_R0, rec)])
    ck(r0 == 1, "U1 patched key publisher returns 1 ('published OK') -- got %d" % r0)
    ck(len(e.body()) == 2, "U2 patched key publisher executes exactly 2 instructions -- got %d"
       % len(e.body()))
    ck(not e.writes, "U3 patched key publisher writes nothing (got %d write(s))" % len(e.writes))

    # --- U4-U5: the original really is the publisher (it runs on into the message allocator)
    e = Emu()
    e.call(c["KSW_KEY_SITE"], [(UC_ARM_REG_R0, rec)], stop_at=(ALLOC,))
    ck(ALLOC in e.seen, "U4 unpatched key publisher reaches msg-buffer alloc 0x%08X (%d steps)"
       % (ALLOC, len(e.body())))
    ck(len(e.body()) > 2, "U5 unpatched key publisher is not a two-instruction function")

    # --- U6-U8: the touch constructor with the patch returns 0 and writes nothing
    e = Emu()
    e.uc.mem_write(c["KSW_TOUCH_SITE"], struct.pack("<I", c["KSW_TOUCH_PATCH"]))
    r0 = e.call(c["KSW_TOUCH_SITE"],
                [(UC_ARM_REG_R0, 0x061F7AD4), (UC_ARM_REG_R1, 1), (UC_ARM_REG_R2, 0x0635685C)])
    ck(r0 == 0, "U6 patched touch constructor returns 0 ('no new event') -- got %d" % r0)
    ck(len(e.body()) == 2, "U7 patched touch constructor executes exactly 2 instructions -- got %d"
       % len(e.body()))
    ck(not e.writes, "U8 patched touch constructor writes nothing (got %d write(s))" % len(e.writes))

    # --- U9-U10: restoring is exact (fresh emulator: the probe is the firmware's own bytes)
    e = Emu()
    site = c["KSW_TOUCH_SITE"]
    e.uc.mem_write(site, struct.pack("<I", c["KSW_TOUCH_PATCH"]))
    ck(struct.unpack("<I", e.uc.mem_read(site, 4))[0] == c["KSW_TOUCH_PATCH"], "U9a patch word is in place")
    e.uc.mem_write(site, struct.pack("<I", c["KSW_TOUCH_ORIG"]))
    got = struct.unpack("<I", e.uc.mem_read(site, 4))[0]
    ck(got == c["KSW_TOUCH_ORIG"], "U9b restoring the original word restores 0x%08X" % got)
    ins = list(MD.disasm(e.uc.mem_read(site, 4), site))
    ck(ins and ins[0].mnemonic in ("push", "push.w") and ins[0].op_str.startswith("{"),
       "U10 the restored first instruction is the firmware's push (%s)"
       % (ins[0].mnemonic + " " + ins[0].op_str if ins else "none"))


def main():
    print("test_keyswallow.py -- SWALLOW contract against out/gx9_dec/03_program.bin")
    test_header_agrees_with_image()
    test_patch_semantics()
    print("\n%d checks, %d failure(s)" % (CHECKS, len(FAILS)))
    for f in FAILS:
        print("  FAILED: %s" % f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
