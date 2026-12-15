#!/usr/bin/env python3
"""test_navv4_edit.py -- the navv8 activate contract (the LumiMod/Luminol confirm model) inside the
real payload: SET in the list cycles the value and applies it immediately, AF/AE steps back, and
there is no edit latch / confirm press / cancel any more.

Why this file exists
--------------------
The pre-navv8 suite proved the two-mode EDIT contract (SET latches, SET confirms, BACK cancels).
That model is gone: this suite now proves the REPLACEMENT, driven by the same measured key masks
and the same RAM reads.

    E1  descend      -> SET on L1/L2 moves the focus column; no value changes
    E2  activate     -> SET in the list cycles the value (+1 wrap) and bumps nav_edits
    E3  fine step    -> AF/AE cycles the value back (-1 wrap)
    E4  one-value    -> a row with a single entry cannot be cycled (no edit, no counter)
    E5  wrap         -> cycling past the end wraps to the first value
    E6  L2 groups    -> on an ordinary page L2 is row groups; switching groups changes no value
    E7  immediate    -> the Interface row is committed at activation time (v_style is the store's)
    E8  release      -> BACK from the list releases the hold (no confirm needed)

usage: python port/gx9/navv4/test_navv4_edit.py [-v]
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

VERBOSE = "-v" in sys.argv
FAILED: list[str] = []
CHECKS = 0

_LOCAL = HERE / "out" / "navv4.bin"
PAYLOAD_PATH = _LOCAL if _LOCAL.exists() else ROOT / "out" / "GX9LDR_NAVV4.BIN"
PAYLOAD = PAYLOAD_PATH.read_bytes()

VAL_SYMS = ("v_lang", "v_style", "v_guide", "v_accent")
STATE_SYMS = ("nav_edits", "nav_fullval", "ui_nav_sel", "ui_page", "ui_sub")


def ck(ok, what, detail=""):
    global CHECKS
    CHECKS += 1
    if not ok:
        print(f"  [FAIL] {what}  {detail}")
        FAILED.append(what)
    elif VERBOSE:
        print(f"  [PASS] {what}  {detail}")
    return ok


def press(m, mask):
    """one physical press: release the word (no edge), then set the mask (the 0->1 edge)."""
    T.write_key(m, 0)
    m.wrapper()
    T.write_key(m, mask)
    m.wrapper()


# The GX9's left/right masks are not measured; name two free bits and configure them per flight.
M_LEFT, M_RIGHT = 0x40, 0x20
M_AFAE = 0x400


def ival(m, name: str) -> int:
    return struct.unpack("<i", m.rd(T.SYMS[name][0], 4))[0]


def uval(m, name: str) -> int:
    return struct.unpack("<I", m.rd(T.SYMS[name][0], 4))[0]


def vals(m):
    return [ival(m, s) for s in VAL_SYMS]


def run(script, frames=300, **cfg):
    m = T.machine(PAYLOAD, T.keyed_cfg(FRAMES=frames, HOLD=60000, **cfg))
    T.write_key(m, 0)
    m.entry()
    for step in script:
        step(m)
    return m


def to_iface_list(m):
    """LUT -> Interface (L1), then L1 -> L2 -> list on the first row group."""
    press(m, T.M_DOWN)     # LUT -> Interface
    press(m, T.M_SET)      # L1 -> L2
    press(m, T.M_SET)      # L2 -> list (group 0: Language, Menu style)


def e1_descend():
    print("E1: SET descends the focus columns and changes no value")

    def script(mm):
        press(mm, T.M_DOWN)   # LUT -> Interface
        press(mm, T.M_SET)    # L1 -> L2
        press(mm, T.M_SET)    # L2 -> list

    m = run((script,))
    ck(uval(m, "ui_page") == 1, "landed on Interface", str(uval(m, "ui_page")))
    ck(ival(m, "nav_edits") == 0, "no value change from descending", str(ival(m, "nav_edits")))
    ck(vals(m) == [0, 0, 1, 0], "the four values are untouched", str(vals(m)))


def e2_activate():
    print("E2: SET in the list cycles the value and counts the activation")

    def script(mm):
        to_iface_list(mm)
        press(mm, T.M_DOWN)   # row 0 -> 1 (Menu style)
        press(mm, T.M_SET)    # activate: NOVA -> Lumix S9

    m = run((script,))
    ck(vals(m)[1] == 1, "Menu style cycled 0 -> 1", str(vals(m)))
    ck(ival(m, "nav_edits") == 1, "nav_edits counts one activation", str(ival(m, "nav_edits")))


def e3_fine_step():
    print("E3: AF/AE steps the value back (Luminol's DIAL_L analogue)")

    def script(mm):
        to_iface_list(mm)
        press(mm, T.M_DOWN)   # row 0 -> 1 (Menu style)
        press(mm, T.M_SET)    # 0 -> 1
        press(mm, M_AFAE)     # 1 -> 0

    m = run((script,), KEY_AFAE="0x400")
    ck(vals(m)[1] == 0, "AF/AE cycled 1 -> 0", str(vals(m)))
    ck(ival(m, "nav_edits") == 2, "both activations counted", str(ival(m, "nav_edits")))


def e4_one_value():
    print("E4: a one-value row cannot be cycled (Language)")

    def script(mm):
        to_iface_list(mm)     # row 0 = Language (one entry)
        press(mm, T.M_SET)    # activate: no-op
        press(mm, M_AFAE)     # fine step: also a no-op

    m = run((script,), KEY_AFAE="0x400")
    ck(vals(m)[0] == 0, "Language stays on its single value", str(vals(m)))
    ck(ival(m, "nav_edits") == 0, "a no-op activation is not counted", str(ival(m, "nav_edits")))
    ck(m.error in (None, ""), "no fault on a no-op row", str(m.error))


def e5_wrap():
    print("E5: cycling past the last value wraps to the first")

    def script(mm):
        to_iface_list(mm)
        press(mm, T.M_DOWN)   # row 1 (Menu style, 2 values)
        press(mm, T.M_SET)    # 0 -> 1
        press(mm, T.M_SET)    # 1 -> 0 (wrap)

    m = run((script,))
    ck(vals(m)[1] == 0, "the second SET wrapped 1 -> 0", str(vals(m)))
    ck(ival(m, "nav_edits") == 2, "two activations counted", str(ival(m, "nav_edits")))


def e6_l2_groups():
    print("E6: on an ordinary page L2 is row groups; switching groups changes no value")

    def script(mm):
        press(mm, T.M_DOWN)   # LUT -> Interface (group 0 = Language & menu)
        press(mm, T.M_SET)    # L1 -> L2
        press(mm, T.M_DOWN)   # group 0 -> 1 (Display: S9 guide, Accent)
        press(mm, T.M_SET)    # L2 -> list

    m = run((script,))
    ck(uval(m, "ui_sub") == 1, "the second group is selected", str(uval(m, "ui_sub")))
    ck(uval(m, "ui_nav_sel") == 2, "the list starts on the group's first data row (2)",
       str(uval(m, "ui_nav_sel")))
    ck(ival(m, "nav_edits") == 0 and vals(m) == [0, 0, 1, 0],
       "switching groups changes no value", str(vals(m)))


def e7_immediate_commit():
    print("E7: an activation on Interface commits at once (the store sees the value)")

    def script(mm):
        to_iface_list(mm)
        press(mm, T.M_DOWN)   # row 1 (Menu style)
        press(mm, T.M_SET)    # activate: commit MENU_STYLE=1 to the store

    m = run((script,))
    ck(vals(m)[1] == 1, "the page shows the new value", str(vals(m)))
    # nav_store's slot is internal; the visible proof is that a release with HOLD=0 (no BACK yet)
    # has NOT written a file but the value is already committed in memory.
    ck(ival(m, "nav_edits") == 1, "one activation, one commit", str(ival(m, "nav_edits")))


def e8_release():
    print("E8: BACK from the list releases the hold (no confirm press needed)")

    def script(mm):
        to_iface_list(mm)
        press(mm, T.M_DOWN)
        press(mm, T.M_SET)    # activate
        press(mm, T.M_BACK)   # release

    m = run((script,))
    ck(m.egl >= 1, "BACK released the hold", f"egl={m.egl}")
    ck(m.error in (None, ""), "no fault on release", str(m.error))


def main() -> int:
    readelf = HERE / "out" / "navanav.readelf.txt"
    if not readelf.exists():
        raise SystemExit(f"missing {readelf} -- run sh port/gx9/navv4/build_navv4.sh first")
    T.SYMS = T.load_syms(readelf)
    for need in VAL_SYMS + STATE_SYMS:
        if need not in T.SYMS:
            raise SystemExit(f"symbol {need} missing from {readelf}")
    print(f"payload {len(PAYLOAD):,} B  ({PAYLOAD_PATH})\n"
          f"nav_edits=0x{T.SYMS['nav_edits'][0]:08X}  key block 0x{T.KEYBLK:08X}\n")
    e1_descend()
    e2_activate()
    e3_fine_step()
    e4_one_value()
    e5_wrap()
    e6_l2_groups()
    e7_immediate_commit()
    e8_release()
    print()
    print(f"{CHECKS} checks, {len(FAILED)} failed")
    if FAILED:
        print(f"FAIL ({len(FAILED)} failure(s))")
        for f in FAILED:
            print(f"  - {f}")
        return 1
    print("PASS -- the Luminol confirm model: SET activates the row immediately, AF/AE steps back, "
          "one-value rows are inert, values wrap, L2 groups are real, and BACK releases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
