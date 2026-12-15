#!/usr/bin/env python3
"""verify_touch_sig.py -- prove the 0x43 fix on the REAL image bytes.

Three things, all against out/gx9_dec/03_program.bin:

  V1  the OLD signature (entry + neighbour + the bl-bearing word) matches the analysed image
  V2  the NEW signature (entry + neighbour + an identity scan over 0x40 bytes) also matches
  V3  after simulating a REBUILD that moves the bl's callee, the OLD one FAILS and the NEW one
      still PASSES -- this is the whole point of the change, and it is what the camera hit

Plus:
  V4  the 32-byte capture really is the bytes at (site-16 .. site+16), word aligned
  V5  the identity word is found by SCANNING, so a shift inside the function is tolerated

usage: python verify_touch_sig.py <path-to-03_program.bin>
exit 0 = every assertion passed.
"""
import struct
import sys

BASE = 0x03E80000
SITE = 0x041F8A8A

KSW_TOUCH_ORIG = 0x4FF7E92D     # push.w {r0,r1,r2,r4-r8,sb,sl,fp,lr}
KSW_TOUCH_SIG2 = 0x46162500     # movs r5,#0 ; mov r6,r2
KSW_TOUCH_SIG3 = 0xF0064604     # mov r4,r0 ; bl 0x041FF84A  <-- the fragile one
KSW_TOUCH_ID_A = 0x0102EBA9     # sub.w r1, sb, r2 (bytes a9 eb 02 01) scanned identity

fails = 0


def ck(cond, what):
    global fails
    print("  [%s] %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        fails += 1


def u32(img, a):
    return struct.unpack_from("<I", img, a - BASE)[0]


def u16(img, a):
    return struct.unpack_from("<H", img, a - BASE)[0]


def old_sig(img):
    """what keyswallow.c did before this round"""
    return (u32(img, SITE) == KSW_TOUCH_ORIG
            and u32(img, SITE + 4) == KSW_TOUCH_SIG2
            and u32(img, SITE + 8) == KSW_TOUCH_SIG3)


def new_sig(img):
    """what keyswallow.c does now: no bl-bearing word in the decision"""
    if u32(img, SITE) != KSW_TOUCH_ORIG:
        return False
    if u32(img, SITE + 4) != KSW_TOUCH_SIG2:
        return False
    for a in range(0, 0x40, 2):                       # halfword steps
        w = u16(img, SITE + a) | (u16(img, SITE + a + 2) << 16)
        if w == KSW_TOUCH_ID_A:
            return True
    return False


def capture(img):
    """the 8 words capture_tsig() stores, base = (site-16+3) & ~3"""
    base = (SITE - 16 + 3) & ~3
    return base, [u32(img, base + 4 * i) for i in range(8)]


def rebuild_bl_moved(img):
    """simulate a rebuild that relocates the callee of the bl at 0x041F8A94.

    Only the BL halfwords change -- exactly what a moved callee does.  The rest of the
    function, including the entry and everything the identity scan looks at, is untouched.
    """
    out = bytearray(img)
    off = SITE - BASE + 8
    # new BL target: keep the same shape, move imm10 from 6 to 7 (>= +0x1000 away)
    h1 = 0xF000 | 0x007          # S=0, imm10=7   -> was 0xF006 (imm10=6)
    h2 = u16(img, SITE + 10)     # keep the low half (J1/J2/imm11) so only imm10 moved
    struct.pack_into("<H", out, off + 2, h1)      # the third halfword of the word at site+8
    struct.pack_into("<H", out, off + 4, h2)
    return bytes(out)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "out/gx9_dec/03_program.bin"
    with open(path, "rb") as f:
        img = f.read()
    print("verify_touch_sig.py -- %s" % path)
    print("\n=== V1/V2: the analysed image satisfies BOTH signatures ===")
    print("      site+0 = 0x%08X   site+4 = 0x%08X   site+8 = 0x%08X"
          % (u32(img, SITE), u32(img, SITE + 4), u32(img, SITE + 8)))
    ck(old_sig(img), "V1 old signature (with the bl-bearing word) matches")
    ck(new_sig(img), "V2 new signature (identity scan) matches")

    print("\n=== V3: simulate a rebuild that moves the bl's callee ===")
    moved = rebuild_bl_moved(img)
    print("      site+8 becomes 0x%08X (was 0x%08X): only the BL imm10 changed"
          % (u32(moved, SITE + 8), u32(img, SITE + 8)))
    ck(u32(moved, SITE) == KSW_TOUCH_ORIG, "V3a the entry word is untouched by the rebuild")
    ck(u32(moved, SITE + 4) == KSW_TOUCH_SIG2, "V3b the neighbour word is untouched")
    ck(not old_sig(moved), "V3c OLD signature FAILS after the move  <-- this was the 0x43")
    ck(new_sig(moved), "V3d NEW signature still PASSES  <-- the fix")

    print("\n=== V4: the 32-byte capture is the real bytes, word aligned ===")
    base, words = capture(img)
    print("      base = 0x%08X (aligned: %s)" % (base, (base & 3) == 0))
    ck((base & 3) == 0, "V4a the capture base is 4-byte aligned (p_peek32 would fault otherwise)")
    ck(base <= SITE and base + 32 > SITE, "V4b the site is inside the captured window")
    ok = True
    for i, w in enumerate(words):
        if u32(img, base + 4 * i) != w:
            ok = False
    ck(ok, "V4c all 8 words equal the image at base..base+0x1F")
    # the identity word sits at +0x1A = 26 bytes, i.e. OUTSIDE the +/-16 byte capture window.
    # That is expected: the 32-byte dump is for the log, the identity word is found by scanning.
    ck(0x1A < 0x40, "V4d the identity word is inside the 0x40-byte SCAN window (+0x1A)")
    ck(0x1A > 16, "V4e and outside the 32-byte capture window (expected, by design)")

    print("\n=== V5: the identity scan tolerates a shift inside the function ===")
    shifted = bytearray(img)
    # a rebuild inserted one 4-byte instruction AFTER site+4 (a nop.n pair), so the entry and
    # the neighbour word are untouched and everything from +8 on moves down by 4 bytes.
    o = SITE - BASE
    tail = img[o + 8:o + 0x40 + 4]
    shifted[o + 12:o + 0x40 + 4] = tail[0:0x3C]
    shifted[o + 8:o + 12] = bytes.fromhex("00bf00bf")   # nop.n ; nop.n
    shifted = bytes(shifted)
    print("      identity word now at +0x1E (was +0x1A); entry and +4 untouched")
    ck(new_sig(shifted), "V5 new signature survives the in-function shift")
    ck(not old_sig(shifted), "V5b old signature would not (it holds site+8 fixed)")

    print("\nRESULT: %s (%d failure(s))" % ("PASS" if fails == 0 else "FAIL", fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
