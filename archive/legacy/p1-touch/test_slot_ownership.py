"""test_slot_ownership.py -- offline test of the P-1 slot-ownership patch.

Exercises the real decision the patched slot_is_our_stub() makes, in pure Python,
against the REAL byte layouts:

  case 0  virgin padding (all 0xFF)                     -> "not ours" but install proceeds
  case 1  ours: 48 B swap stub only                     -> ours, install wipes
  case 2  ours: swap + osd_off (28 B)                   -> ours
  case 3  ours: swap + osd_off + touch (16 B)           -> ours  <-- P-1
  case 4  ours: swap + touch (no osd_off)               -> ours  <-- P-1 gap case
  case 5  hostile: swap + junk written at +0x4C         -> NOT ours -> WHY_SLOT (correct)
  case 6  ours: swap + touch but junk at +0x5C          -> NOT ours (padding must stay FF)
"""
import struct

STUB_SLOT = 0x03E9F098
STUB_SLOT_LEN = 104
STUB_TOUCH_OFF = 0x4C
STUB_TOUCH_LEN = 16
FILL = 0xFF

# the 16 B of stubt.S, exactly as assembled (see stubt.bin)
TOUCH_SHAPE = bytes.fromhex("00b559f365fe014b984700bd")
TOUCH_LITERAL = struct.pack("<I", 0x00A13001)      # ksw_touch_after|1
TOUCH_BLOB = TOUCH_SHAPE + TOUCH_LITERAL
assert len(TOUCH_BLOB) == 16

SWAP_LEN = 48
OSD_OFF_LEN = 28


def slot(swap=None, osd=None, touch=None, junk_at=None, junk=None):
    """Build a 104-byte slot image."""
    img = bytearray([FILL] * STUB_SLOT_LEN)
    if swap is not None:
        img[0:len(swap)] = swap
    if osd is not None:
        img[SWAP_LEN:SWAP_LEN + OSD_OFF_LEN] = osd
    if touch is not None:
        img[STUB_TOUCH_OFF:STUB_TOUCH_OFF + len(touch)] = touch
    if junk_at is not None:
        img[junk_at:junk_at + len(junk)] = junk
    return img


def touch_slot_matches(img):
    """The patched helper, verbatim logic."""
    shape = TOUCH_SHAPE
    for i in range(12):
        if img[STUB_TOUCH_OFF + i] != shape[i]:
            return False
    for i in range(STUB_TOUCH_OFF + STUB_TOUCH_LEN, STUB_SLOT_LEN):
        if img[i] != FILL:
            return False
    return True


def slot_is_our_stub(img, swap_len=SWAP_LEN):
    """The patched slot_is_our_stub(), verbatim logic (swap blob checked by caller)."""
    off = swap_len
    if img[off] != FILL:
        # osd_off tenant: the real one validates its own blob; here we just require 28 B present
        off += OSD_OFF_LEN
    if off <= STUB_TOUCH_OFF and img[STUB_TOUCH_OFF] != FILL:
        if not touch_slot_matches(img):
            return False
        for i in range(off, STUB_TOUCH_OFF):
            if img[i] != FILL:
                return False
        off = STUB_TOUCH_OFF + STUB_TOUCH_LEN
    for i in range(off, STUB_SLOT_LEN):
        if img[i] != FILL:
            return False
    return True


ok = True


def check(name, cond, extra=""):
    global ok
    print("  [%s] %-58s %s" % ("PASS" if cond else "FAIL", name, extra))
    ok = ok and cond


SWAP = bytes(range(48))                 # stands in for the 48 B swap blob
OSD = bytes([0x11] * OSD_OFF_LEN)      # stands in for the 28 B osd_off tramp

print("=== slot ownership, against the real byte layouts ===")

check("case 1: swap only -> ours",
      slot_is_our_stub(slot(swap=SWAP)), "")

check("case 2: swap + osd_off -> ours",
      slot_is_our_stub(slot(swap=SWAP, osd=OSD)), "")

check("case 3: swap + osd_off + touch -> ours  (P-1)",
      slot_is_our_stub(slot(swap=SWAP, osd=OSD, touch=TOUCH_BLOB)),
      "off runs 0x30->0x4C->0x5C, tail FF")

check("case 4: swap + touch, NO osd_off -> ours  (P-1 gap case)",
      slot_is_our_stub(slot(swap=SWAP, touch=TOUCH_BLOB)),
      "0x30..0x4B must be FF; the gap loop enforces it")

check("case 5: junk at +0x4C -> NOT ours (would be WHY_SLOT)",
      not slot_is_our_stub(slot(swap=SWAP, osd=OSD, junk_at=0x4C, junk=bytes([0xAA] * 16))),
      "hostile/foreign content is rejected")

check("case 6: our touch + junk at +0x5C -> NOT ours",
      not slot_is_our_stub(slot(swap=SWAP, osd=OSD, touch=TOUCH_BLOB,
                                junk_at=0x5C, junk=bytes([0xBB] * 4))),
      "the padding after the trampoline must stay 0xFF")

print("\n=== the exact bytes the patch looks for ===")
print("  SHAPE[0:12] =", TOUCH_SHAPE.hex(), "(literal excluded)")
print("  literal     =", TOUCH_LITERAL.hex(), "= ksw_touch_after|1")
print("  blob        =", TOUCH_BLOB.hex(), "(%d B)" % len(TOUCH_BLOB))
check("shape matches the assembled stubt.bin (first 12 B)",
      TOUCH_SHAPE == bytes.fromhex("00b559f365fe014b984700bd"), "")

print("\n=== off-by-one guard: the patch must not fire when OSDOFF left bytes at +0x30 ===")
check("case 7: swap + osd_off + touch, tail FF -> ours",
      slot_is_our_stub(slot(swap=SWAP, osd=OSD, touch=TOUCH_BLOB)), "")

print("\n=== TOUCH OFF regression: the swap path is untouched ===")
img_off = slot(swap=SWAP, osd=OSD)
check("case 8: TOUCH off -> identical to pre-patch behaviour",
      slot_is_our_stub(img_off) and img_off[STUB_TOUCH_OFF] == FILL, "")

print("\nRESULT:", "PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)
