"""test_touch_p1.py -- offline unicorn test of the P-1 touch trampoline at its real slot.

Hand-assembled, byte-exact, and validated against the ARM ARM rules:
  push {lr}          B500
  bl 0x041F8DB4      F359 FE65   (computed by ld.lld for the real address, see t22_feas.py)
  ldr r3,[pc,#4]     4B01        base = Align(0x03E9F0EA+4, 4) = 0x03E9F0EC, +4 = 0x03E9F0F0
  blx r3             4798
  pop {pc}           BD00
  .word touch_after  (4 B at 0x03E9F0F0)
Total 16 B of the 28 B free.
"""
import struct
import sys

import unicorn
import unicorn.arm_const as ac

STUB = 0x03E9F0E4
TOUCH_SCAN = 0x041F8DB4
TOUCH_AFTER = 0x00A13001

PROG = bytes.fromhex("00b5" "59f365fe" "014b" "9847" "00bd")
assert len(PROG) == 12, len(PROG)


def build(literal):
    return PROG + struct.pack("<I", literal)


def run(literal, scan_ret=1, after_ret=0):
    code = build(literal)

    mu = unicorn.Uc(unicorn.UC_ARCH_ARM, unicorn.UC_MODE_THUMB | unicorn.UC_MODE_MCLASS)
    mu.mem_map(0x03E9F000, 0x1000)     # slot page
    mu.mem_map(0x041F8000, 0x1000)     # fake touch_scan
    mu.mem_map(0x00A13000, 0x1000)     # fake touch_after
    mu.mem_map(0x06000000, 0x20000)    # record + stack + sentinel
    mu.mem_write(STUB, code)

    # fake touch_scan: movs r0,#scan_ret ; bx lr
    mu.mem_write(TOUCH_SCAN & ~1, bytes([0x01 if scan_ret == 1 else 0x00, 0x20, 0x70, 0x47]))
    # fake touch_after: movs r0,#after_ret ; bx lr
    mu.mem_write(TOUCH_AFTER & ~1, bytes([0x01 if after_ret == 1 else 0x00, 0x20, 0x70, 0x47]))

    log = []

    def on_scan(mu_, addr, size, ud):
        log.append(("scan", mu_.reg_read(ac.UC_ARM_REG_R0), mu_.reg_read(ac.UC_ARM_REG_R1)))

    def on_after(mu_, addr, size, ud):
        log.append(("after", mu_.reg_read(ac.UC_ARM_REG_R0)))

    mu.hook_add(unicorn.UC_HOOK_CODE, on_scan, begin=TOUCH_SCAN & ~1, end=(TOUCH_SCAN & ~1) + 4)
    mu.hook_add(unicorn.UC_HOOK_CODE, on_after, begin=TOUCH_AFTER & ~1, end=(TOUCH_AFTER & ~1) + 4)

    reached = []
    SP = 0x0601F000
    RET = 0x0600E000

    def on_ret(mu_, addr, size, ud):
        reached.append(addr)

    mu.hook_add(unicorn.UC_HOOK_CODE, on_ret, begin=RET, end=RET + 4)

    mu.reg_write(ac.UC_ARM_REG_SP, SP)
    mu.reg_write(ac.UC_ARM_REG_LR, RET)
    mu.reg_write(ac.UC_ARM_REG_R0, 0x061F7AD4)
    mu.reg_write(ac.UC_ARM_REG_R1, 1)
    mu.reg_write(ac.UC_ARM_REG_R4, 0xDEADBEEF)

    mu.emu_start(STUB | 1, RET, count=64)

    return {
        "log": log,
        "ret": mu.reg_read(ac.UC_ARM_REG_PC) == RET,
        "r0": mu.reg_read(ac.UC_ARM_REG_R0),
        "r4": mu.reg_read(ac.UC_ARM_REG_R4),
        "sp": mu.reg_read(ac.UC_ARM_REG_SP),
    }


ok = True


def check(name, cond, got):
    global ok
    print("  [%s] %-46s got %s" % ("PASS" if cond else "FAIL", name, got))
    ok = ok and cond


print("=== P-1 touch trampoline, unicorn at the real slot 0x03E9F0E4 ===")
print("  bytes: %s  (%d B)" % (build(TOUCH_AFTER).hex(), len(build(TOUCH_AFTER))))

r = run(TOUCH_AFTER)
check("control returned to the site's caller", r["ret"], r["ret"])
check("touch_scan got r0=record, r1=1", ("scan", 0x061F7AD4, 1) in r["log"], r["log"])
check("touch_after got touch_scan's return (1)", ("after", 1) in r["log"], r["log"])
check("caller sees touch_after's return in r0", r["r0"] == 0, hex(r["r0"]))
check("r4 preserved", r["r4"] == 0xDEADBEEF, hex(r["r4"]))
check("sp balanced", r["sp"] == 0x0601F000, hex(r["sp"]))

print("\n=== pass-through case: touch_after returns the original value ===")
r2 = run(TOUCH_AFTER, scan_ret=1, after_ret=1)
check("r0==1 reaches the caller (camera sees the touch)", r2["r0"] == 1, hex(r2["r0"]))

print("\n=== negative control: the off-by-one literal (the bug that .balign hid) ===")
neg_ok = False
try:
    r3 = run(0x03E9F0EC)                    # points at `blx r3` bytes -> would jump to garbage
    neg_ok = ("after", 1) not in r3["log"] or r3["r0"] != 0
    print("  literal=0x03E9F0EC -> log=%s r0=%s  (did NOT behave like the correct one: %s)"
          % (r3["log"], hex(r3["r0"]), neg_ok))
except unicorn.UcError as e:
    neg_ok = True
    print("  literal=0x03E9F0EC -> faulted as expected: %s" % e)
check("wrong literal is detectably wrong", neg_ok, neg_ok)

print("\nRESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
