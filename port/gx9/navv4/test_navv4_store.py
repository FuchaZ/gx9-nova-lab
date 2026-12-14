#!/usr/bin/env python3
"""test_navv4_store.py -- the four persistent settings (navlib/nav_store.c through navv4's wrapper)
inside the real payload, including the two navv4 defect-B regressions.

navv4 provenance: this is navv3's test_navv3_store.py plus S6/S7/S8.  S1..S5 still run unchanged, so
"v3 persistence still holds" is measured, not promised.

Why this file exists
--------------------
test_navv4_edit.py proves EDIT changes a value IN MEMORY.  It says nothing about the card, so the
three ways a persistence layer fails silently go untested: a confirmed value that is never written,
a written value that is never read back, and a card WITHOUT a:\\NOVAUI.CFG whose absence wipes the
page's own defaults.  That is what this suite is for.

    S1  no file, no edit      -> nothing written; the PAGE defaults (Language=0, guide=1) survive
    S2  no file, edit+release -> a:\\NOVAUI.CFG written with all four keys; the next open reloads it
    S3  file with values      -> applied at open, and opening alone does not rewrite the file
    S4  damaged / huge file   -> page defaults, payload still runs, no fault
    S5  foreign keys survive  -> LANG=zh, a comment, THEME=2 still byte-identical after a save
    S6  DEFECT B (the real one): empty card -> edit ONLY the accent row -> release.  The
        file must carry LANG_IDX=0 (the page's value), not the store's old default; a
        reopen must show Language=0.  v3 failed exactly here.
    S7  DEFECT B (activate): empty card -> cycle a row and cycle it back -> release.  The touch
        armed one forced save; the file must exist and every written value must equal the value
        the page displayed.
    S8  no write without an activation: empty card -> move the selection only, and separately
        activate a ONE-VALUE row (a no-op) -> release.  Neither writes a file.

usage: python port/gx9/navv4/test_navv4_store.py [-v]
       (needs out/GX9LDR_NAVV4.BIN and port/gx9/navv4/out/navanav.readelf.txt, i.e. one build)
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

# the build runs this suite BEFORE it copies the artefact to out/, so prefer the build's own image
_LOCAL = HERE / "out" / "navv4.bin"
PAYLOAD_PATH = _LOCAL if _LOCAL.exists() else ROOT / "out" / "GX9LDR_NAVV4.BIN"
PAYLOAD = PAYLOAD_PATH.read_bytes()
PATH = b"a:" + b"\\" + b"NOVAUI.CFG"        # one backslash: NAV_STORE_PATH's own spelling
VAL_SYMS = ("v_lang", "v_style", "v_guide", "v_accent")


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


def ival(m, name):
    return struct.unpack("<i", m.rd(T.SYMS[name][0], 4))[0]


def vals(m):
    return [ival(m, s) for s in VAL_SYMS]


def card(m):
    b = m.files.get(PATH)
    return bytes(b) if b else b""


def run(cfg, plant=None, script=(), idle=0):
    m = T.machine(PAYLOAD, cfg)
    if plant is not None:
        m.files[PATH] = bytearray(plant)
    T.write_key(m, 0)
    m.entry()
    for _ in range(idle):
        m.wrapper()
    for step in script:
        step(m)
    return m


def page_interface(m):
    """navv6 (2026-12-13): the menu opens on the LUT page (0); the four persistent rows are the
    Interface page, which is page 1 now.  One DOWN in L1 steps LUT -> Interface."""
    press(m, T.M_DOWN)


def focus_list(m):
    """navv8 (Luminol focus): L1 -> L2 -> list, on the Interface page's first row group
    ("Language & menu": Language, Menu style)."""
    page_interface(m)      # L1 page step: LUT -> Interface
    press(m, T.M_SET)      # L1 page rail -> L2 group rail
    press(m, T.M_SET)      # L2 -> the right list (rows of the selected group)


def edit_row0(m):
    """navv8 activate: move to Menu style and cycle it (0 -> 1).  No edit latch, no confirm press:
    SET applies and commits the value immediately."""
    focus_list(m)          # L1 -> L2 -> list on Interface group 0
    press(m, T.M_DOWN)     # row 0 -> 1 (Menu style; Language has one entry now)
    press(m, T.M_SET)      # activate: NOVA -> Lumix S9, committed on the spot
    press(m, T.M_BACK)     # NAV BACK: release (which must save first)


def s1_no_file_no_edit():
    print("S1: no a:\\NOVAUI.CFG and no edit -> nothing written, PAGE defaults stay")
    m = run(T.cfgtxt(FRAMES=5, HOLD=0), idle=6)
    ck(card(m) == b"", "no file written when nothing changed", repr(card(m))[:40])
    ck(vals(m) == [0, 0, 1, 0], "page defaults survive (Language=1, guide=1)", str(vals(m)))


def s2_round_trip():
    print("S2: no file -> SET/DOWN/SET/BACK -> the card carries it and the next open reloads it")
    # 2026-12-11: entering EDIT now repaints row+card through nav_redraw_edit (band + present),
    # which costs frames; the hold budget must not expire before the BACK save.
    m = run(T.cfgtxt(FRAMES=300, HOLD=60000), script=(edit_row0,))
    txt = card(m)
    ck(len(txt) > 0, "a:\\NOVAUI.CFG was written on release", f"{len(txt)} B")
    for key in (b"LANG_IDX=", b"MENU_STYLE=", b"S9_GUIDE=", b"ACCENT="):
        ck(key in txt, f"the file carries {key.decode().rstrip('=')}")
    ck(m.egl >= 1, "BACK released the hold", f"egl={m.egl}")
    ck(b"MENU_STYLE=1" in txt, "row 1 was 0, DOWN made it 1, and 1 is what was saved",
       txt.replace(b"\r", b" ")[:70].decode("latin1", "replace"))

    m2 = T.machine(PAYLOAD, T.cfgtxt(FRAMES=5, HOLD=0))
    m2.files[PATH] = bytearray(txt)
    T.write_key(m2, 0)
    m2.entry()
    for _ in range(3):
        m2.wrapper()
    ck(vals(m2)[1] == 1, "the next open loads MENU_STYLE=1", str(vals(m2)))


def s3_file_applied():
    print("S3: a file with values is applied at open")
    plant = b"# ours\nLANG_IDX=3\nMENU_STYLE=1\nS9_GUIDE=0\nACCENT=3\n"
    m = run(T.cfgtxt(FRAMES=5, HOLD=0), plant=plant, idle=3)
    ck(vals(m) == [0, 1, 0, 3], "all four values come from the card (LANG_IDX=3 clamps to the one entry)", str(vals(m)))
    ck(card(m) == plant, "opening alone does not rewrite the file", repr(card(m))[:40])


def s4_damaged():
    print("S4: damaged / out-of-range / huge file -> page defaults, no fault")
    cases = (("out of range", b"LANG_IDX=99\nMENU_STYLE=7\nACCENT=9\nS9_GUIDE=5\n"),
             ("garbage", b"\x00\x01\x02 not a cfg\n=\n"),
             ("huge", b"LANG_IDX=2\n" + b"# pad\n" * 400))
    for name, plant in cases:
        m = run(T.cfgtxt(FRAMES=5, HOLD=0), plant=plant, idle=3)
        ck(m.error in (None, ""), f"[{name}] no fault", str(m.error))
        v = vals(m)
        top = (19, 1, 1, 3)
        ck(all(0 <= v[i] <= top[i] for i in range(4)), f"[{name}] values inside their ranges", str(v))


def s5_foreign_keys():
    print("S5: LANG=zh / a comment / THEME=2 survive a save (i18n reads LANG from this file)")
    plant = b"# keep me\nLANG=zh\nTHEME=2\nLANG_IDX=0\n"
    m = run(T.cfgtxt(FRAMES=100, HOLD=60000), plant=plant, script=(edit_row0,))
    txt = card(m)
    for line in (b"# keep me", b"LANG=zh", b"THEME=2"):
        ck(line in txt, f"{line.decode()!r} is still there", txt[:70].decode("latin1", "replace"))
    ck(b"LANG_IDX=0" in txt, "and our own key was updated in place",
       txt[:70].decode("latin1", "replace"))


def s6_defect_b_accent_only():
    print("S6: DEFECT B -- empty card, edit ONLY the accent row -> LANG_IDX written is the page's 0, not a stale default")

    def edit_accent(m):
        page_interface(m)  # LUT -> Interface (group 0 = Language & menu)
        press(m, T.M_SET)  # L1 -> L2
        press(m, T.M_DOWN)  # group 0 -> 1 (Display: S9 guide, Accent colour)
        press(m, T.M_SET)  # L2 -> list (first visit: row 2, S9 guide)
        press(m, T.M_DOWN)  # row 2 -> 3 (Accent colour)
        press(m, T.M_SET)  # activate: accent 0 -> 1, committed immediately
        press(m, T.M_BACK)  # release

    m = run(T.cfgtxt(FRAMES=200, HOLD=60000), script=(edit_accent,))
    txt = card(m)
    ck(len(txt) > 0, "a file was written by the accent confirm", f"{len(txt)} B")
    # the page showed Language=1 and S9 guide=1 before the edit; those are the values that must land
    ck(b"LANG_IDX=0" in txt,
       "LANG_IDX is the PAGE's 0 (Chinese is the only entry)", txt[:80].decode("latin1"))
    ck(b"S9_GUIDE=1" in txt, "S9_GUIDE is the PAGE's 1", txt[:80].decode("latin1"))
    ck(b"ACCENT=1" in txt, "ACCENT carries the edited value", txt[:80].decode("latin1"))
    ck(b"LANG_IDX=0" in txt, "LANG_IDX=0 is the page value now (Chinese only)")

    m2 = T.machine(PAYLOAD, T.cfgtxt(FRAMES=5, HOLD=0))
    m2.files[PATH] = bytearray(txt)
    T.write_key(m2, 0)
    m2.entry()
    for _ in range(3):
        m2.wrapper()
    ck(vals(m2) == [0, 0, 1, 1],
       "the next open shows exactly the values the operator saw (Language=0, accent=1)",
       str(vals(m2)))


def s7_defect_b_set_set():
    print("S7: DEFECT B -- empty card, activate row 1 twice (0 -> 1 -> 0) -> a touch materialises the file")

    def toggle_twice(m):
        focus_list(m)                   # L1 -> L2 -> list on group 0
        press(m, T.M_DOWN)              # row 0 -> 1 (Menu style)
        press(m, T.M_SET)               # activate: 0 -> 1 (committed)
        press(m, T.M_SET)               # activate: 1 -> 0 (committed again)
        press(m, T.M_BACK)              # release

    m = run(T.cfgtxt(FRAMES=200, HOLD=60000), script=(toggle_twice,))
    txt = card(m)
    ck(len(txt) > 0, "a file was written by the activations (empty card: any commit arms one save)",
       f"{len(txt)} B")
    for key in (b"LANG_IDX=0", b"MENU_STYLE=0", b"S9_GUIDE=1", b"ACCENT=0"):
        ck(key in txt, f"the file carries {key.decode()} (the page's displayed value)")

    m2 = T.machine(PAYLOAD, T.cfgtxt(FRAMES=5, HOLD=0))
    m2.files[PATH] = bytearray(txt)
    T.write_key(m2, 0)
    m2.entry()
    for _ in range(3):
        m2.wrapper()
    ck(vals(m2) == [0, 0, 1, 0],
       "the next open shows the same four values the page showed", str(vals(m2)))


def s8_no_confirm_no_write():
    print("S8: empty card -- moving the selection, or activating a one-value row, writes nothing")

    m = run(T.cfgtxt(FRAMES=20, HOLD=0), script=(lambda mm: (focus_list(mm), press(mm, T.M_DOWN)),))
    ck(card(m) == b"", "a selection move alone writes no file", repr(card(m))[:40])

    def noop_activate(mm):
        focus_list(mm)                  # L1 -> L2 -> list on group 0, row 0 (Language)
        press(mm, T.M_SET)              # Language has ONE value: the activation is a no-op
        press(mm, T.M_BACK)             # release

    m2 = run(T.cfgtxt(FRAMES=100, HOLD=60000), script=(noop_activate,))
    ck(card(m2) == b"", "a no-op activation (one-value row) writes no file", repr(card(m2))[:40])
    ck(vals(m2) == [0, 0, 1, 0], "and the page kept its defaults", str(vals(m2)))


# --------------------------------------------------------------------------- main
def main() -> int:
    readelf = HERE / "out" / "navanav.readelf.txt"
    if not readelf.exists():
        raise SystemExit(f"missing {readelf} -- run sh port/gx9/navv4/build_navv4.sh first")
    T.SYMS = T.load_syms(readelf)
    for need in VAL_SYMS:
        if need not in T.SYMS:
            raise SystemExit(f"symbol {need} missing from {readelf}")
    print(f"payload {len(PAYLOAD):,} B  ({PAYLOAD_PATH})\nstore path {PATH.decode()}\n")
    s1_no_file_no_edit()
    s2_round_trip()
    s3_file_applied()
    s4_damaged()
    s5_foreign_keys()
    s6_defect_b_accent_only()
    s7_defect_b_set_set()
    s8_no_confirm_no_write()
    print()
    print(f"{CHECKS} checks, {len(FAILED)} failed")
    if FAILED:
        print(f"FAIL ({len(FAILED)} failure(s))")
        for f in FAILED:
            print(f"  - {f}")
        return 1
    print("PASS -- written on release, reloaded on the next open, page defaults kept when the card "
          "has no file, foreign keys preserved; defect B: an activation writes the displayed values "
          "and an accent-only edit never rewrites LANG_IDX to a stale default")
    return 0


if __name__ == "__main__":
    sys.exit(main())
