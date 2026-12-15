#!/usr/bin/env python3
"""test_navv4_quiet.py -- the navv9 trigger: QUIET=1 loads silently (no display takeover at
boot) and the menu is summoned by the same >=600 ms AF/AE hold as the post-close re-open.

Why this file exists
--------------------
The pre-navv9 contract was "the menu auto-pops at boot (after SETTLE) and only THEN can AF/AE
re-summon it".  QUIET reverses the first half: boot validates, loads the store and the image
side, arms the resident key hook and waits -- the display is never touched until the hold.
This suite pins both halves of that, driven by the same measured key masks and RAM reads.

    Q1 silent load   -> verdict=QUIET-READY, composed=0, the funnel is untouched and the
                         framebuffer is byte-identical to the firmware's own frame
    Q2 summon        -> nav_keyhook_event sees a >=AFLHOLD AF/AE hold -> nav_reopen() installs the
                         swap hook and the next exchange composes the menu
    Q3 needs PERSIST -> QUIET=1 without PERSIST is ignored: the menu auto-pops (quiet=2 in the log)
    Q4 settle pad    -> an absent SETTLE= sleeps DEF_SETTLE_MS (1000 ms) of virtual clock, not
                         the old 3000 (the WAIT poll + PIXGUARD are the real readiness gate)
    Q5 AFLHOLD knob  -> the threshold honours the CFG: 250 summons at 250 ms, 1000 ignores 250 ms,
                         and the default (500) summons at 550

usage: python port/gx9/navv4/test_navv4_quiet.py [-v]
       (needs out/navv4.bin + out/navanav.readelf.txt, i.e. one build)
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "novanav"))          # the proven skeleton (read-only import)
import test_novanav_keys as T
import test_navv4_reloc                             # noqa: E402

H = T.H
VERBOSE = "-v" in sys.argv
FAILED: list[str] = []
CHECKS = 0

_LOCAL = HERE / "out" / "navv4.bin"
PAYLOAD_PATH = _LOCAL if _LOCAL.exists() else ROOT / "out" / "GX9LDR_NAVV4.BIN"
PAYLOAD = PAYLOAD_PATH.read_bytes()

KH_HOLD_MS = 600                     # navv10: the threshold is AFLHOLD= (default 500); the tests
                                     # hold a little longer than the threshold they ask for

# keyhook.c / idgate.h: the key-scan site and its relay.  The harness's firmware window is
# zero-filled, and IDGATE refuses a PERSIST flight whose key site is not the known original
# (why=0x35) -- so the test plants the real words, exactly as the camera's ROM holds them.
KH_SITE = 0x041B5C12
KH_SITE_W0 = 0xFE48F7FF              # ff f7 48 fe = bl 0x041B58A6 (key scan)
KH_SITE_W2 = 0xF1013150              # 50 31 01 f1
KH_RELAY = 0x04758030


def plant_key_sites(m):
    m.uc.mem_write(KH_SITE, struct.pack("<II", KH_SITE_W0, KH_SITE_W2))
    m.uc.mem_write(KH_RELAY, b"\xff" * 12)          # fresh-install shape: three FF words


def ck(ok, what, detail=""):
    global CHECKS
    CHECKS += 1
    if not ok:
        print(f"  [FAIL] {what}  {detail}")
        FAILED.append(what)
    elif VERBOSE:
        print(f"  [PASS] {what}  {detail}")
    return ok


def run(cfg):
    m = T.machine(PAYLOAD, cfg)
    plant_key_sites(m)
    T.write_key(m, 0)
    m.entry()
    return m


def log(m):
    return m.log()


def summon(m, hold_ms=KH_HOLD_MS):
    """the resident key hook's view of an AF/AE hold: idle (arm), press, time, press."""
    ks = T.KEYBLK
    fn = T.SYMS["nav_keyhook_event"][0] | 1
    m._go(fn, ks)                                    # kw == 0: arm the next hold
    T.write_key(m, 0x400)                            # AF/AE (KEY_AFAE default 0x400) held
    m._go(fn, ks)                                    # hold starts, kh_t = now
    m.clock += hold_ms
    m._go(fn, ks)                                    # >= AFLHOLD -> nav_reopen()


def q1_silent_load():
    print("Q1: QUIET=1 + PERSIST=1 -> loaded silently, display untouched")
    m = run(T.keyed_cfg(PERSIST=1, QUIET=1, KEY_AFAE="0x400", FRAMES=300, HOLD=60000))
    lg = log(m)
    ck(b"verdict=QUIET-READY" in lg, "the entry log says QUIET-READY", lg[:120].decode("latin1", "replace"))
    ck(b"quiet=1" in lg, "quiet=1 is in the log", "")
    ck(b"composed=0" in lg, "nothing was composed at boot", "")
    ck(m.site() == H.FUNNEL_ORIG,
       "the swap funnel is untouched at boot (no display takeover)", hex(m.site()))
    ck(m.fb_after() == m.snap_fb, "the framebuffer is byte-identical to the firmware's frame")
    ck(m.error in (None, ""), "no fault during the silent load", str(m.error))


def q2_summon():
    print("Q2: a >=600 ms AF/AE hold summons the menu (the post-close summon path)")
    m = run(T.keyed_cfg(PERSIST=1, QUIET=1, KEY_AFAE="0x400", FRAMES=300, HOLD=60000))
    ck(m.site() == H.FUNNEL_ORIG, "boot left the funnel alone", hex(m.site()))
    summon(m)
    ck(m.site() != H.FUNNEL_ORIG,
       "the hold installed the swap hook (nav_reopen ran)", hex(m.site()))
    ck(m.error in (None, ""), "no fault during the summon", str(m.error))
    m.wrapper()
    ck(m.fb_after() != m.snap_fb, "the next exchange composed the menu")
    ck(m.error in (None, ""), "no fault while composing", str(m.error))


def q3_needs_persist():
    print("Q3: QUIET=1 without PERSIST is ignored -- the menu auto-pops (quiet=2)")
    m = run(T.keyed_cfg(PERSIST=0, QUIET=1, FRAMES=300, HOLD=60000))
    lg = log(m)
    ck(b"quiet=2" in lg, "quiet=2 is in the log (asked but unusable)", lg[:120].decode("latin1", "replace"))
    ck(b"verdict=HOOKED" in lg, "the ordinary auto-popup path ran", "")
    ck(m.fb_after() != m.snap_fb, "the menu was composed at boot, as shipped")


def q4_settle_pad():
    print("Q4: no SETTLE= in the CFG sleeps DEF_SETTLE_MS (1000 ms), not the old 3000")
    # cfgtxt() always spells SETTLE, so hand-write a CFG without it: the default must apply.
    cfg = b"HOOK=1\nFRAMES=40\nHOLD=0\nPROBE=0\nDRAW=1\nINTACT=1\nRERENDER=0\n"
    m = T.machine(PAYLOAD, cfg)
    T.write_key(m, 0)
    m.entry()
    ck(1000 <= m.clock < 3000,
       "the settle pad is 1000 ms of virtual clock (dly_tsk advances m.clock)", str(m.clock))
    ck(m.error in (None, ""), "no fault", str(m.error))


def q5_aflhold_knob():
    print("Q5: AFLHOLD= tunes the summon threshold (250 fires at 250 ms, 1000 ignores 250 ms)")
    m = run(T.keyed_cfg(PERSIST=1, QUIET=1, AFLHOLD=250, KEY_AFAE="0x400", FRAMES=300, HOLD=60000))
    summon(m, hold_ms=250)
    ck(m.site() != H.FUNNEL_ORIG, "AFLHOLD=250: a 250 ms hold summons", hex(m.site()))

    m2 = run(T.keyed_cfg(PERSIST=1, QUIET=1, AFLHOLD=1000, KEY_AFAE="0x400", FRAMES=300, HOLD=60000))
    summon(m2, hold_ms=250)
    ck(m2.site() == H.FUNNEL_ORIG, "AFLHOLD=1000: a 250 ms hold does NOT summon", hex(m2.site()))

    m3 = run(T.keyed_cfg(PERSIST=1, QUIET=1, KEY_AFAE="0x400", FRAMES=300, HOLD=60000))
    summon(m3, hold_ms=550)
    ck(m3.site() != H.FUNNEL_ORIG, "default 500: a 550 ms hold summons", hex(m3.site()))


def main() -> int:
    readelf = HERE / "out" / "navanav.readelf.txt"
    if not readelf.exists():
        raise SystemExit(f"missing {readelf} -- run sh port/gx9/navv4/build_navv4.sh first")
    T.SYMS = T.load_syms(readelf)
    for need in ("nav_keyhook_event", "ui_page"):
        if need not in T.SYMS:
            raise SystemExit(f"symbol {need} missing from {readelf}")
    print(f"payload {len(PAYLOAD):,} B  ({PAYLOAD_PATH})\n")
    q1_silent_load()
    q2_summon()
    q3_needs_persist()
    q4_settle_pad()
    q5_aflhold_knob()
    print()
    print(f"{CHECKS} checks, {len(FAILED)} failed")
    if FAILED:
        print(f"FAIL ({len(FAILED)} failure(s))")
        for f in FAILED:
            print(f"  - {f}")
        return 1
    print("PASS -- QUIET loads silently with the display untouched, the AF/AE hold summons the "
          "menu through the ordinary re-open path, QUIET without PERSIST is ignored, the settle "
          "pad is 1000 ms, and AFLHOLD tunes the hold threshold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
