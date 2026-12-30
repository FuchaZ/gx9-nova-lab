#!/usr/bin/env python3
"""test_navv4_order.py -- the navv6 rail contract (2026-12-13): LUT opens the menu, the rail clamps
at both ends, and each page keeps its own row.

Why this file exists
--------------------
The store suite navigates to the Interface page and the static checks pin the source order, but
neither runs the payload: a `ui_set_page()` that skipped the LUT page on entry, or a page step that
wrapped from LUT to About, would pass both.  This suite drives the real image in the unicorn with
the measured key masks and reads `ui_page` straight out of RAM.

    O1 entry       -> ui_page = 0 (LUT), row 0
    O2 top clamp   -> UP on page 0 writes nothing (does NOT wrap to About)
    O3 step        -> DOWN goes 0 -> 1 (Interface), UP comes back to 0
    O4 bottom clamp-> six DOWNs reach the last rail entry (About, page 10), a seventh writes nothing
    O5 page memory -> Interface keeps its selected row across LUT <-> Interface
    O6 LUT rows    -> the LUT page really has two rows; SET arms the editor, the next SET changes
                      the value, BACK leaves the editor (navv9 two-step)
    O7 group       -> Colour (rail 4, page 11): L2 DOWN switches sub-page (ui_sub), each sub keeps
                      its own row, and the list follows the sub-page
    O8 row groups  -> Video's L2 rail is row groups (navv8): the list shows one group, steps its
                      rows (which may SKIP data indices), and a group switch lands on its own row

usage: python port/gx9/navv4/test_navv4_order.py [-v]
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


# The GX9's left/right masks are not measured, so the payload leaves KEY_PREV/KEY_NEXT at 0.  This
# suite names two FREE bits (0x20/0x40; the measured masks use 0x08/0x10/0x80/0x400/0x1000) and
# configures them per flight, which is exactly how a card would.
M_LEFT, M_RIGHT = 0x40, 0x20


def page_of(m):
    return struct.unpack("<I", m.rd(T.SYMS["ui_page"][0], 4))[0]


def sel_of(m):
    return struct.unpack("<I", m.rd(T.SYMS["ui_nav_sel"][0], 4))[0]


def sub_of(m):
    return struct.unpack("<I", m.rd(T.SYMS["ui_sub"][0], 4))[0]


def edits_of(m):
    return struct.unpack("<i", m.rd(T.SYMS["nav_edits"][0], 4))[0]


def run(script, frames=400, **cfg):
    m = T.machine(PAYLOAD, T.keyed_cfg(FRAMES=frames, HOLD=60000, **cfg))
    T.write_key(m, 0)
    m.entry()
    for step in script:
        step(m)
    return m


def o1_entry():
    print("O1: the menu opens on the LUT page, first row")
    m = run(())
    ck(page_of(m) == 0, "entry page is 0 (LUT)", str(page_of(m)))
    ck(sel_of(m) == 0, "entry row is 0", str(sel_of(m)))


def o2_top_clamp():
    print("O2: UP on the first page is a no-op (the rail does not wrap)")

    def up2(mm):
        press(mm, T.M_UP)
        press(mm, T.M_UP)

    m = run((up2,))
    ck(page_of(m) == 0, "two UPs from LUT stay on LUT (no wrap to About)", str(page_of(m)))


def o3_step():
    print("O3: DOWN steps LUT -> Interface; UP comes back")
    m = run((lambda mm: press(mm, T.M_DOWN),))
    ck(page_of(m) == 1, "DOWN from LUT lands on page 1 (Interface)", str(page_of(m)))

    def down_up(mm):
        press(mm, T.M_DOWN)
        press(mm, T.M_UP)

    m2 = run((down_up,))
    ck(page_of(m2) == 0, "DOWN then UP returns to LUT", str(page_of(m2)))


def o4_bottom_clamp():
    print("O4: six DOWNs reach the last rail entry; a seventh writes nothing")

    def down6(mm):
        for _ in range(6):
            press(mm, T.M_DOWN)

    def down7(mm):
        for _ in range(7):
            press(mm, T.M_DOWN)

    m = run((down6,))
    ck(page_of(m) == 10, "six DOWNs land on About (data page 10)", str(page_of(m)))
    m2 = run((down7,), frames=500)
    ck(page_of(m2) == 10, "a seventh DOWN stays on About (clamp)", str(page_of(m2)))


def o5_page_memory():
    print("O5: each page keeps its own selected row")

    def script(mm):
        press(mm, T.M_DOWN)   # LUT -> Interface
        press(mm, T.M_SET)    # L1 -> L2 (group rail)
        press(mm, T.M_SET)    # L2 -> list
        press(mm, T.M_DOWN)   # row 0 -> 1 (Menu style)
        press(mm, M_LEFT)     # list -> L2
        press(mm, M_LEFT)     # L2 -> L1
        press(mm, T.M_UP)     # Interface -> LUT
        press(mm, T.M_DOWN)   # LUT -> Interface

    m = run((script,), KEY_PREV="0x40", KEY_NEXT="0x20")
    ck(page_of(m) == 1 and sel_of(m) == 1,
       "Interface comes back with row 1 still selected", f"page={page_of(m)} sel={sel_of(m)}")


def o7_group():
    print("O7: Colour groups its five children; L2 switches the sub-page, the list follows")

    def to_colour(mm):
        for _ in range(4):
            press(mm, T.M_DOWN)   # LUT -> Interface -> IQ -> Video -> Colour

    m = run((to_colour,))
    ck(page_of(m) == 11, "four DOWNs land on the Colour group (data page 11)", str(page_of(m)))

    def sub_then_row(mm):
        to_colour(mm)
        press(mm, T.M_SET)        # L1 -> L2 (the five sub-pages)
        press(mm, T.M_DOWN)       # sub 0 (Overlays) -> sub 1 (Looks)
        press(mm, T.M_SET)        # L2 -> the list (Looks rows)
        press(mm, T.M_DOWN)       # Looks row 0 -> 1

    m2 = run((sub_then_row,), frames=500)
    ck(page_of(m2) == 11, "the group page stays selected while its child is shown", str(page_of(m2)))
    ck(sub_of(m2) == 1, "L2 DOWN moved the sub-page to 1 (Looks)", str(sub_of(m2)))
    ck(sel_of(m2) == 1, "the list row belongs to the selected sub-page", str(sel_of(m2)))

    def back_to_other_sub(mm):
        sub_then_row(mm)
        press(mm, M_LEFT)         # list -> L2
        press(mm, T.M_UP)         # sub 1 -> 0 (Overlays)

    m3 = run((back_to_other_sub,), frames=600, KEY_PREV="0x40")
    ck(page_of(m3) == 11 and sub_of(m3) == 0,
       "UP in L2 returns to Overlays without leaving the group",
       f"page={page_of(m3)} sub={sub_of(m3)}")
    ck(sel_of(m3) == 0, "Overlays kept its own row (0), not Looks' row 1", str(sel_of(m3)))


def edit_of(m):
    return struct.unpack("<I", m.rd(T.SYMS["nav_edit"][0], 4))[0]


def o6_lut_rows():
    print("O6: the LUT page's two-step editor: SET arms, SET changes, BACK leaves")

    def arm_strength(mm):
        press(mm, T.M_SET)    # L1 -> L2
        press(mm, T.M_SET)    # L2 -> list
        press(mm, T.M_DOWN)   # row 0 -> 1 (LUT strength)
        press(mm, T.M_SET)    # A -> B: arm the editor, no value change

    m = run((arm_strength,))
    ck(page_of(m) == 0 and sel_of(m) == 1,
       "the LUT page selects row 1 without leaving page 0", f"page={page_of(m)} sel={sel_of(m)}")
    ck(edits_of(m) == 0, "the first SET arms the editor without changing the value", str(edits_of(m)))
    ck(edit_of(m) == 1, "nav_edit marks the value-editing state", str(edit_of(m)))

    def change_strength(mm):
        arm_strength(mm)
        press(mm, T.M_SET)    # B: strength cycles 100% -> 0%

    m2 = run((change_strength,))
    ck(edits_of(m2) == 1, "the second SET applies exactly one value change", str(edits_of(m2)))
    ck(edit_of(m2) == 1, "the editor stays armed after a value step", str(edit_of(m2)))

    def leave_strength(mm):
        change_strength(mm)
        press(mm, T.M_BACK)   # leave the editor, not the menu

    m3 = run((leave_strength,))
    ck(edit_of(m3) == 0, "BACK leaves the editor", str(edit_of(m3)))
    ck(page_of(m3) == 0, "leaving the editor keeps the LUT page open", str(page_of(m3)))
    ck(m3.error in (None, ""), "no fault while editing/leaving the LUT page", str(m3.error))


def o8_group_rows():
    print("O8: Video's L2 rail is row groups; the list shows one group and steps its own rows")

    def to_video(mm):
        for _ in range(3):
            press(mm, T.M_DOWN)   # LUT -> Interface -> IQ -> Video

    def video_list(mm):
        to_video(mm)
        press(mm, T.M_SET)        # L1 -> L2 (Recording / Quality / Sensor / Effects)
        press(mm, T.M_SET)        # L2 -> list (group 0 = Recording: rows 0, 4, 7)

    m = run((video_list,))
    ck(page_of(m) == 3, "three DOWNs land on Video (data page 3)", str(page_of(m)))
    ck(sub_of(m) == 0, "the first group (Recording) is selected", str(sub_of(m)))
    ck(sel_of(m) == 0, "the list starts on the group's first data row", str(sel_of(m)))

    def step_skips(mm):
        video_list(mm)
        press(mm, T.M_DOWN)       # row 0 -> 4 (the group's rows SKIP: 0, 4, 7)

    m2 = run((step_skips,))
    ck(sel_of(m2) == 4,
       "DOWN inside the group lands on data row 4, not row 1 (groups may skip indices)",
       f"sel={sel_of(m2)}")

    def switch_group(mm):
        video_list(mm)
        press(mm, M_LEFT)         # list -> L2
        press(mm, T.M_DOWN)       # Recording -> Quality (rows 1, 2)
        press(mm, T.M_SET)        # L2 -> list

    m3 = run((switch_group,), KEY_PREV="0x40")
    ck(sub_of(m3) == 1, "L2 DOWN switched the group to Quality", str(sub_of(m3)))
    ck(sel_of(m3) == 1, "the Quality group starts on its own first row (data row 1)", str(sel_of(m3)))


def main() -> int:
    readelf = HERE / "out" / "navanav.readelf.txt"
    if not readelf.exists():
        raise SystemExit(f"missing {readelf} -- run sh port/gx9/navv4/build_navv4.sh first")
    T.SYMS = T.load_syms(readelf)
    for need in ("ui_page", "ui_nav_sel", "ui_sub", "nav_edits"):
        if need not in T.SYMS:
            raise SystemExit(f"symbol {need} missing from {readelf}")
    print(f"payload {len(PAYLOAD):,} B  ({PAYLOAD_PATH})\n")
    o1_entry()
    o2_top_clamp()
    o3_step()
    o4_bottom_clamp()
    o5_page_memory()
    o6_lut_rows()
    o7_group()
    o8_group_rows()
    print()
    print(f"{CHECKS} checks, {len(FAILED)} failed")
    if FAILED:
        print(f"FAIL ({len(FAILED)} failure(s))")
        for f in FAILED:
            print(f"  - {f}")
        return 1
    print("PASS -- LUT is first and the entry page, the rail clamps at both ends, every page keeps "
          "its own selected row, a group switches sub-pages without leaving the page, and an "
          "ordinary page's L2 rail is row groups whose rows may skip indices")
    return 0


if __name__ == "__main__":
    sys.exit(main())
