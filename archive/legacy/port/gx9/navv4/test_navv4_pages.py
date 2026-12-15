#!/usr/bin/env python3
"""test_navv4_pages.py -- the CURRENT page-model contract of out/GX9LDR_NAVV4.BIN under unicorn.

The model changed twice after the old navv4 gate was written, and this file is the rewrite that
matches what the payload actually ships (navv6/navv7/navv8, 2026-12-13):

  * 12 DATA pages, 48 rows, 409 values:
      0 LUT (2 rows, the entry page)      1 Interface (4)      2 Image Quality (1)
      3 Video (8)                          4 Overlays (2)       5 Looks (6)
      6 Tone tuner (6)                     7 Colour mixer (8)   8 Hue per colour (8)
      9 Tools (2)                         10 About (1)         11 Colour (group page, 0 rows)
  * the L1 rail has SEVEN entries and maps to data pages [0,1,2,3,11,9,10]:
      LUT / Interface / Image Quality / Video / Colour / Tools / About
  * every ordinary page has a real L2 level: row GROUPS whose rows are index lists and may skip
    data indices (Video's Recording is rows 0/4/7); the Colour group's L2 level is its five
    sub-pages (Overlays / Looks / Tone tuner / Colour mixer / Hue per colour)
  * the layout is the Luminol 864x480 three-column page (ui.c): 7 visible rows of 52 px, default
    focus on L1.  A row repaint is a full-page repaint (`ui_draw_row` -> `ui_draw_page`), so this
    test never asserts the retired "only two rows moved" rectangle.

What it proves
--------------
  P1  the model: PAGE=<L1 position> opens the expected DATA page, title and row count; the log
      says pages=7; the seven rail entries draw seven different pictures.
  P2  the L1 rail: six DOWNs walk LUT -> Interface -> Image Quality -> Video -> Colour -> Tools ->
      About; every landing frame equals that position's independent PAGE=n composition; the rail
      clamps at both ends (no wrap) and pagesw counts exactly the six real moves.
  P3  ordinary-page L2 row groups: the bucket rail switches groups without leaving the page, the
      list shows only that group, Video's Recording skips 0 -> 4 -> 7, and the ends clamp.
  P4  the Colour group: one rail entry, five sub-pages, each with its own rows and remembered
      selection; page= stays 11 while the sub-page changes; the group survives leaving/returning.
  P5  the accent: editing Interface row 3 (Display group) really recolours the page.  The oracle is
      an independent flight whose card carries ACCENT=v, not the payload's own VALn knob.
  P6  the language pack: every title / row label / group title / sub-page title is an en.txt line
      with a zh.txt translation and a glyph in every font it is drawn with; with the pack on the
      card the title band and the visible row-label bands really repaint.
  P7  the LUT page is the entry page with two rows, and an 8-row Colour child (Colour mixer)
      scrolls its 7-row window and clamps on the last row.

usage: python port/gx9/navv4/test_navv4_pages.py [--bin out/navv4.bin]
                                                 [--readelf out/navanav.readelf.txt]
                                                 [--pack out/NOVALANG.BIN]
exit 0 = every assertion passed.
"""
from __future__ import annotations

import argparse
import array
import struct
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "novanav"))          # the proven skeleton (read-only import)
sys.path.insert(0, str(HERE.parent / "nova_ui"))          # the independent oracles (read-only)
import test_novanav_keys as T
import test_navv4_reloc                             # noqa: E402

H = T.H
ck = T.ck
kv = T.kv

FB_A = H.FB_A
STRIDE = 5120                                             # bytes per scan line
UI_W, SCR_H = 864, 480
LIST_Y, ROW_H, VIS_ROWS = 70, 52, 7
LED = (818, 850, 12, 48)                                  # header save-status LED (dirty/clean)

PAYLOAD = b""
PACK_PATH = HERE / "out" / "NOVALANG.BIN"

# the two page-key masks: the GX9's own left/right bits are not measured, so the test names two
# bits no measured mask uses (UP 0x08, DOWN 0x10, SET 0x1000, BACK 0x80, AF/AE 0x400).
M_LEFT, M_RIGHT = 0x40, 0x20

# data page -> (title, rows).  The Colour group is data page 11 and has no rows of its own.
PAGES = {
    0: ("LUT", 2),
    1: ("Interface", 4),
    2: ("Image Quality", 1),
    3: ("Video", 8),
    4: ("Overlays", 2),
    5: ("Looks", 6),
    6: ("Tone tuner", 6),
    7: ("Colour mixer", 8),
    8: ("Hue per colour", 8),
    9: ("Tools", 2),
    10: ("About", 1),
    11: ("Colour", 0),
}
RAIL = [0, 1, 2, 3, 11, 9, 10]                            # L1 position -> data page
SUBS = [4, 5, 6, 7, 8]                                    # the Colour group's children

# the L2 row groups, straight out of nav_pages_v4.c (an index list, not a range)
GROUPS = {
    0: [("General", [0, 1])],
    1: [("Language & menu", [0, 1]), ("Display", [2, 3])],
    2: [("General", [0])],
    3: [("Recording", [0, 4, 7]), ("Quality", [1, 2]), ("Sensor", [3, 6]), ("Effects", [5])],
    9: [("Webcam", [0, 1])],
    10: [("Info", [0])],
}

LABELS = {
    0: ["Live LUT", "LUT strength"],
    1: ["Language", "Menu style", "S9 menu guide line", "Accent colour"],
    2: ["Texture (video / live)"],
    3: ["Remove 29:59 limit", "Hidden quality", "4K bitrate (experimental)", "Open gate",
        "4K 24p", "Ultraviolet", "Synchro Scan", "Auto level control off"],
    4: ["Outside the frame", "Safe area"],
    5: ["Strength", "Film WB", "WB warmth", "WB tint", "Look colour", "Apply instantly"],
    6: ["Contrast", "Shadows", "Highlights", "Midtones", "Black level", "White level"],
    7: ["Reds", "Oranges / skin", "Yellows", "Greens", "Cyans", "Blues", "Violets", "Magentas"],
    8: ["Reds", "Oranges / skin", "Yellows", "Greens", "Cyans", "Blues", "Violets", "Magentas"],
    9: ["USB webcam", "Webcam: camera HUD (experimental)"],
    10: ["Firmware"],
    11: [],
}

ORACLE: dict[tuple, bytes] = {}


# --------------------------------------------------------------------------- helpers
def machine(cfg: bytes):
    return T.machine(PAYLOAD, cfg)


def press(m, mask: int) -> None:
    """one physical press: release the word (no edge), then set the mask (the 0->1 edge).

    A third exchange flushes the repaint a focus move schedules: nav_focus_move() only sets
    st.repaint, and hook_swap composes it on the NEXT exchange.  Without this, a frame read right
    after SET is still the previous focus column's picture.
    """
    T.write_key(m, 0)
    m.wrapper()
    T.write_key(m, mask)
    m.wrapper()
    m.wrapper()


def frame(m) -> bytes:
    """the 864x480 page, one packed row after another (the scan-line stride is 1280 px)."""
    raw = m.rd(FB_A, STRIDE * SCR_H)
    return b"".join(raw[y * STRIDE:y * STRIDE + UI_W * 4] for y in range(SCR_H))


def diff_px(a: bytes, b: bytes):
    """[(x, y, wa, wb)] for packed 864-wide frames (no stride padding)."""
    wa, wb = array.array("I"), array.array("I")
    wa.frombytes(a)
    wb.frombytes(b)
    n = min(len(wa), len(wb))
    return [(i % UI_W, i // UI_W, wa[i], wb[i]) for i in range(n) if wa[i] != wb[i]]


def page_of(m) -> int:
    return struct.unpack("<I", m.rd(T.SYMS["ui_page"][0], 4))[0]


def sub_of(m) -> int:
    return struct.unpack("<I", m.rd(T.SYMS["ui_sub"][0], 4))[0]


def sel_of(m) -> int:
    return struct.unpack("<I", m.rd(T.SYMS["ui_nav_sel"][0], 4))[0]


def accent_of(m) -> int:
    return struct.unpack("<i", m.rd(T.SYMS["v_accent"][0], 4))[0]


def nav_cfg(**kw) -> bytes:
    kw.setdefault("FRAMES", 1600)
    kw.setdefault("HOLD", 60000)
    return T.keyed_cfg(KEY_PREV="0x%X" % M_LEFT, KEY_NEXT="0x%X" % M_RIGHT, **kw)


def oracle_cfg(l1: int, sel: int = 0, **kw) -> bytes:
    """PAGE= takes an L1 POSITION (ui_set_page), not a data page."""
    kw.setdefault("FRAMES", 6)
    kw.setdefault("HOLD", 60000)
    return T.cfgtxt(PAGE=l1, SEL=sel, **kw)


def oracle(l1: int, sel: int = 0) -> bytes:
    key = (l1, sel)
    if key not in ORACLE:
        m = machine(oracle_cfg(l1, sel))
        T.write_key(m, 0)
        m.entry()
        if m.error:
            raise SystemExit(f"oracle PAGE={l1} SEL={sel} faulted: {m.error}")
        ORACLE[key] = frame(m)
    return ORACLE[key]


def run_script(script, cfg: bytes | None = None, files=None, release: bool = False):
    m = machine(nav_cfg() if cfg is None else cfg)
    if files:
        for path, data in files.items():
            m.files[path] = bytearray(data)
    T.write_key(m, 0)
    m.entry()
    steps = script if isinstance(script, (list, tuple)) else (script,)
    for step in steps:
        step(m)
    if release:
        press(m, T.M_BACK)
    return m


def log_after(script, cfg: bytes | None = None) -> bytes:
    m = run_script(script, cfg, release=True)
    if m.error:
        raise SystemExit(f"release faulted: {m.error}")
    return m.log()


def changed_in(before: bytes, after: bytes, x0, x1, y0, y1) -> int:
    n = 0
    for (x, y, _a, _b) in diff_px(before, after):
        if x0 <= x < x1 and y0 <= y < y1:
            n += 1
    return n


def outside_rect(before: bytes, after: bytes, rect):
    x0, x1, y0, y1 = rect
    return [(x, y) for (x, y, _a, _b) in diff_px(before, after)
            if not (x0 <= x < x1 and y0 <= y < y1)]


def same_except_led(a: bytes, b: bytes) -> bool:
    return not outside_rect(a, b, LED)


def to_colour(m):
    """LUT -> Interface -> Image Quality -> Video -> Colour (four DOWNs on the L1 rail)."""
    for _ in range(4):
        press(m, T.M_DOWN)


def to_sub(m, k: int):
    """from the Colour group with L1 focus: enter L2 and step to sub-page k."""
    press(m, T.M_SET)             # L1 -> L2 (the five sub-page titles)
    for _ in range(k):
        press(m, T.M_DOWN)


def to_accent_row(m):
    """PAGE=1, L1 focus -> Interface / Display group / the Accent colour row (data row 3)."""
    press(m, T.M_SET)             # L1 -> L2 (group 0 = Language & menu)
    press(m, T.M_DOWN)            # group 1 = Display (rows 2, 3)
    press(m, T.M_SET)             # L2 -> list, first row of the group (data row 2)
    press(m, T.M_DOWN)            # data row 2 -> 3 (Accent colour)


# --------------------------------------------------------------------------- P1
def p1_model() -> None:
    print("P1: the 12-page model behind the 7-entry rail -- titles, row counts, distinct pictures")
    frames = []
    for pos, dp in enumerate(RAIL):
        m = machine(oracle_cfg(pos))
        T.write_key(m, 0)
        m.entry()
        ck(m.error is None, f"PAGE={pos}: entry finished without fault", m.error or "")
        ck(page_of(m) == dp, f"PAGE={pos} opens data page {dp} ({PAGES[dp][0]})", str(page_of(m)))
        ck(kv(m.log(), "pages") == "7", f"PAGE={pos}: pages=7 (the L1 rail)", kv(m.log(), "pages"))
        title, rows = PAGES[dp]
        if dp == 11:                                   # the group shows its first child's rows
            title, rows = "Colour", PAGES[SUBS[0]][1]
        ck(("ui=%s rows=%d" % (title, rows)).encode() in m.log(),
           f"PAGE={pos}: ui={title} rows={rows}", m.log()[:160].decode("latin-1", "replace"))
        ck(kv(m.log(), "rows") == str(rows), f"PAGE={pos}: rows={rows}", kv(m.log(), "rows"))
        ck(frame(m) == oracle(pos), f"PAGE={pos}: frame == its own PAGE={pos} composition")
        frames.append(frame(m))
    ck(len(set(frames)) == len(frames), f"all {len(frames)} rail entries draw different pictures")


# --------------------------------------------------------------------------- P2
def p2_rail() -> None:
    print("P2: the L1 rail walks LUT -> ... -> About, every frame equal to an independent oracle")
    m = machine(nav_cfg(PAGE=0))
    T.write_key(m, 0)
    m.entry()
    ck(m.error is None, "rail run: entry finished without fault", m.error or "")
    f0 = frame(m)
    ck(page_of(m) == 0 and f0 == oracle(0), "starts on LUT == the PAGE=0 oracle")
    for pos in range(1, len(RAIL)):
        press(m, T.M_DOWN)
        ck(m.error is None, f"DOWN to rail {pos}: no fault", m.error or "")
        ck(page_of(m) == RAIL[pos], f"DOWN {pos}: data page {RAIL[pos]} ({PAGES[RAIL[pos]][0]})",
           str(page_of(m)))
        ck(frame(m) == oracle(pos), f"rail {pos}: frame == the independent PAGE={pos} composition")
    ck(page_of(m) == 10, "six DOWNs land on About (data page 10)", str(page_of(m)))
    before = frame(m)
    press(m, T.M_DOWN)
    ck(page_of(m) == 10 and frame(m) == before, "a seventh DOWN clamps: About stays, no repaint")

    # the top clamp, from a fresh hold
    m2 = machine(nav_cfg(PAGE=0))
    T.write_key(m2, 0)
    m2.entry()
    top = frame(m2)
    press(m2, T.M_UP)
    ck(page_of(m2) == 0 and frame(m2) == top, "UP on LUT clamps (does NOT wrap to About)")

    # and the way back
    for pos in range(len(RAIL) - 2, -1, -1):
        press(m, T.M_UP)
        ck(page_of(m) == RAIL[pos], f"UP -> rail {pos} (data page {RAIL[pos]})", str(page_of(m)))
        ck(frame(m) == oracle(pos), f"rail {pos}: frame == the oracle")
    ck(frame(m) == f0, "after six UPs the frame is byte-identical to the first LUT frame")
    press(m, T.M_BACK)
    log = m.log()
    ck(kv(log, "pagesw") == "12",
       "pagesw counts the six DOWNs and the six UPs (12 real rail moves)", kv(log, "pagesw"))
    ck(kv(log, "page") == "0" and kv(log, "pages") == "7",
       "the release log names page=0 pages=7", f"{kv(log, 'page')}/{kv(log, 'pages')}")


# --------------------------------------------------------------------------- P3
def p3_row_groups() -> None:
    print("P3: ordinary pages' L2 row groups -- switch group without leaving the page, rows may skip")
    # --- Interface: two groups, each with two rows
    m = run_script(lambda mm: (press(mm, T.M_SET), press(mm, T.M_DOWN)),
                   oracle_cfg(1, FRAMES=200))
    ck(page_of(m) == 1, "Interface stays page 1 while its L2 group changes", str(page_of(m)))
    ck(sub_of(m) == 1, "L2 DOWN moved the group to 1 (Display)", str(sub_of(m)))
    ck(sel_of(m) == 2, "the new group lands on its own first DATA row (2)", str(sel_of(m)))
    press(m, T.M_DOWN)
    ck(sub_of(m) == 1, "DOWN in L2 clamps at the last group")
    log = log_after(lambda mm: (press(mm, T.M_SET), press(mm, T.M_DOWN)),
                    oracle_cfg(1, FRAMES=200))
    ck(kv(log, "subsw") == "1", "subsw counts the one group switch", kv(log, "subsw"))
    ck(kv(log, "rows") == "4", "Interface keeps its four model rows (the group only selects a subset)",
       kv(log, "rows"))

    # --- Video: four groups of 3 / 2 / 2 / 1 rows; the list holds only the selected group.
    # --- The log's rows= is the PAGE's row count (ui_row_count() is PG.n); the group's own size is
    # --- proven by ui_sub plus the row arithmetic below (Recording skips 0/4/7, Effects clamps).
    for want_sub in range(4):
        def script(mm, want_sub=want_sub):
            press(mm, T.M_SET)             # L1 -> L2 (Recording)
            for _ in range(want_sub):
                press(mm, T.M_DOWN)        # Recording -> Quality -> Sensor -> Effects

        m = run_script(script, oracle_cfg(3, FRAMES=300))
        ck(page_of(m) == 3, f"Video group {want_sub}: page stays 3", str(page_of(m)))
        ck(sub_of(m) == want_sub, f"Video group {want_sub} selected", str(sub_of(m)))
        log = log_after(script, oracle_cfg(3, FRAMES=300))
        ck(kv(log, "rows") == "8", f"Video group {want_sub}: the page still reports its 8 rows",
           kv(log, "rows"))

    # --- Recording's index list is 0 / 4 / 7: DOWN skips straight from 0 to 4
    def recording_list(mm):
        press(mm, T.M_SET)        # L1 -> L2 (Recording)
        press(mm, T.M_SET)        # L2 -> list

    m = run_script(recording_list, oracle_cfg(3, FRAMES=300))
    ck(sel_of(m) == 0, "Recording starts on data row 0", str(sel_of(m)))
    press(m, T.M_DOWN)
    ck(sel_of(m) == 4, "DOWN inside Recording lands on data row 4, not 1", str(sel_of(m)))
    press(m, T.M_DOWN)
    ck(sel_of(m) == 7, "the next DOWN lands on data row 7", str(sel_of(m)))
    press(m, T.M_DOWN)
    ck(sel_of(m) == 7, "DOWN at the group's end clamps (no row 8)", str(sel_of(m)))

    # --- Effects is a one-row group: the list cannot move at all
    def effects_list(mm):
        press(mm, T.M_SET)
        for _ in range(3):
            press(mm, T.M_DOWN)
        press(mm, T.M_SET)

    m = run_script(effects_list, oracle_cfg(3, FRAMES=400))
    ck(sel_of(m) == 5, "Effects' one row is data row 5", str(sel_of(m)))
    before = frame(m)
    press(m, T.M_DOWN)
    ck(sel_of(m) == 5 and frame(m) == before, "a clamped move in a one-row group repaints nothing")


# --------------------------------------------------------------------------- P4
def p4_colour_group() -> None:
    print("P4: the Colour group -- five sub-pages behind one L1 entry, own rows, own selections")
    m = machine(oracle_cfg(4, FRAMES=400))
    T.write_key(m, 0)
    m.entry()
    ck(m.error is None, "Colour entry finished without fault", m.error or "")
    ck(page_of(m) == 11, "the Colour rail entry is data page 11", str(page_of(m)))
    ck(sub_of(m) == 0, "it opens on sub-page 0 (Overlays)", str(sub_of(m)))
    ck(b"ui=Colour rows=2" in m.log(), "ui=Colour rows=2 (Overlays' two rows)",
       m.log()[:160].decode("latin-1", "replace"))

    press(m, T.M_SET)             # L1 -> L2 (the sub-page rail)
    frames = [frame(m)]
    for k in range(1, len(SUBS)):
        press(m, T.M_DOWN)
        ck(sub_of(m) == k, f"L2 DOWN selects sub-page {k} ({PAGES[SUBS[k]][0]})", str(sub_of(m)))
        ck(page_of(m) == 11, "page= stays 11 while the sub-page changes", str(page_of(m)))
        frames.append(frame(m))
    ck(len(set(frames)) == len(frames), "all five sub-pages draw different pictures")
    press(m, T.M_DOWN)
    ck(sub_of(m) == len(SUBS) - 1, "L2 DOWN clamps at Hue per colour (sub 4)", str(sub_of(m)))
    for _ in range(4):
        press(m, T.M_UP)
    ck(sub_of(m) == 0, "four UPs return to Overlays (sub 0)", str(sub_of(m)))

    # --- per-sub-page row memory: Hue keeps its own row, Mix keeps its own
    def hue_row(mm):
        to_colour(mm)
        to_sub(mm, 4)
        press(mm, T.M_SET)        # L2 -> the list (Hue's rows)
        press(mm, T.M_DOWN)       # Hue row 0 -> 1

    m = run_script(hue_row)
    ck(sub_of(m) == 4 and sel_of(m) == 1, "Hue: sub 4, row 1", f"{sub_of(m)}/{sel_of(m)}")
    press(m, M_LEFT)              # list -> L2
    press(m, T.M_UP)              # Hue -> Mix
    press(m, T.M_SET)             # L2 -> the list
    ck(sub_of(m) == 3, "UP in L2 selects Mix (sub 3)", str(sub_of(m)))
    ck(sel_of(m) == 0, "Mix has its OWN first row (0), not Hue's row 1", str(sel_of(m)))
    press(m, M_LEFT)              # list -> L2
    press(m, M_LEFT)              # L2 -> L1
    press(m, T.M_DOWN)            # Colour -> Tools
    ck(page_of(m) == 9, "leaving the group with L1 DOWN lands on Tools (page 9)", str(page_of(m)))
    press(m, T.M_UP)              # Tools -> Colour
    ck(page_of(m) == 11 and sub_of(m) == 3,
       "returning to Colour remembers sub-page 3 (Mix)", f"{page_of(m)}/{sub_of(m)}")
    press(m, T.M_BACK)
    log = m.log()
    ck(kv(log, "subsw") == "5", "subsw counts the four DOWNs and the one UP", kv(log, "subsw"))


# --------------------------------------------------------------------------- P5
def accent_frame(v: int) -> bytes:
    """an independent oracle: a card whose NOVAUI.CFG carries ACCENT=v, same navigation."""
    m = machine(oracle_cfg(1, FRAMES=600))
    m.files[b"a:\\NOVAUI.CFG"] = bytearray(("ACCENT=%d\n" % v).encode())
    T.write_key(m, 0)
    m.entry()
    if m.error:
        raise SystemExit(f"accent oracle {v} faulted: {m.error}")
    to_accent_row(m)
    if m.error:
        raise SystemExit(f"accent oracle {v} navigation faulted: {m.error}")
    return frame(m)


def p5_accent() -> None:
    print("P5: Interface row 3 recolours the page; the oracle is a card with ACCENT=v")
    frames = [accent_frame(v) for v in range(4)]
    ck(len(set(frames)) == 4, "the four ACCENT values draw four different pages")

    m = run_script(to_accent_row, oracle_cfg(1, FRAMES=600))
    ck(accent_of(m) == 0, "the default card starts at accent 0", str(accent_of(m)))
    ck(frame(m) == frames[0], "the unedited page == the ACCENT=0 oracle, byte for byte")
    for v in (1, 2, 3, 0):
        press(m, T.M_SET)         # Luminol activate: +1, applied at once
        ck(accent_of(m) == v, f"SET cycles the accent to {v}", str(accent_of(m)))
        ck(same_except_led(frame(m), frames[v]),
           f"accent {v}: the frame == the ACCENT={v} oracle (the dirty LED aside)",
           f"{len(outside_rect(frame(m), frames[v], LED))} px outside the LED")
    press(m, T.M_BACK)
    ck(m.egl >= 1, "BACK released the hold", f"egl={m.egl}")


# --------------------------------------------------------------------------- P6
def p6_language_pack() -> None:
    print("P6: the card language pack translates every title, label, group and sub-page title")
    if not PACK_PATH.exists():
        ck(False, f"language pack exists: {PACK_PATH}")
        return
    import ui_oracle as O
    import ui_oracle_zh as Z

    pack = Z.load_pack(str(PACK_PATH))
    tr = Z.make_tr(pack)
    data = O.load_data()
    data, added = Z.merge_packs(data, pack)
    ck(sum(added.values()) > 0, "the pack carries glyphs", str(added))

    def covered(font_name: str, s: str) -> bool:
        f = data["fonts"][font_name]
        return all(f.find(ord(ch)) >= 0 for ch in s)

    SAME_BY_DESIGN = {"LUT"}
    strings = []
    for p, (title, _rows) in PAGES.items():
        strings.append(("title", title, "F_LG"))
        for lab in LABELS[p]:
            strings.append(("row", lab, "F_ROW"))
        for (group, _rows2) in GROUPS.get(p, []):
            strings.append(("group", group, "F_ROW"))
    bad = []
    for kind, s, font in strings:
        tt = tr(s)
        if s in SAME_BY_DESIGN:
            if tt != s:
                bad.append((kind, s, tt, "should stay verbatim"))
        elif tt == s:
            bad.append((kind, s, tt, "not translated"))
        if not covered(font, tt):
            bad.append((kind, s, tt, f"no glyph in {font}"))
    ck(not bad, "every model string has a translation and every glyph it is drawn with",
       str(bad[:4]))

    pack_bytes = PACK_PATH.read_bytes()

    def grab_l1(pos: int, with_pack: bool):
        m = machine(oracle_cfg(pos, FRAMES=6))
        if with_pack:
            m.files[b"a:\\NOVALANG.BIN"] = bytearray(pack_bytes)
        T.write_key(m, 0)
        m.entry()
        if m.error:
            raise SystemExit(f"pack grab PAGE={pos} pack={with_pack} faulted: {m.error}")
        return frame(m), m.log()

    for pos, dp in enumerate(RAIL):
        fen, len_ = grab_l1(pos, False)
        fzh, lzh = grab_l1(pos, True)
        ck(fen != fzh, f"rail {pos} ({PAGES[dp][0]}): the pack changes the picture")
        ck(kv(lzh, "tw") != kv(len_, "tw"), f"rail {pos}: the logged text-width sum changed",
           f"{kv(lzh, 'tw')} vs {kv(len_, 'tw')}")
        title = PAGES[dp][0]
        if title in SAME_BY_DESIGN:
            ck(changed_in(fen, fzh, 34, 794, 12, 52) <= 20,
               f"rail {pos}: title {title!r} stays verbatim (its band is not repainted)")
        else:
            ck(changed_in(fen, fzh, 34, 794, 12, 52) > 20,
               f"rail {pos}: the title band is redrawn in Chinese")
        rows = PAGES[SUBS[0]][1] if dp == 11 else PAGES[dp][1]
        if dp != 11 and GROUPS.get(dp):
            rows = len(GROUPS[dp][0][1])      # the list shows the selected bucket, not the page
        for slot in range(min(rows, VIS_ROWS)):
            y0 = LIST_Y + slot * ROW_H
            n = changed_in(fen, fzh, 416, 816, y0 + 8, y0 + 44)
            ck(n > 10, f"rail {pos} row slot {slot} label band redrawn", str(n))

    # --- the five Colour children: navigate to each sub-page with/without the pack
    def grab_sub(k: int, with_pack: bool):
        m = machine(oracle_cfg(4, FRAMES=400))
        if with_pack:
            m.files[b"a:\\NOVALANG.BIN"] = bytearray(pack_bytes)
        T.write_key(m, 0)
        m.entry()
        to_sub(m, k)
        if m.error:
            raise SystemExit(f"pack grab sub={k} pack={with_pack} faulted: {m.error}")
        f = frame(m)
        press(m, T.M_BACK)                # the final log's tw= describes THIS sub-page
        if m.error:
            raise SystemExit(f"pack grab release sub={k}: {m.error}")
        return f, m.log()

    for k, dp in enumerate(SUBS):
        fen, len_ = grab_sub(k, False)
        fzh, lzh = grab_sub(k, True)
        ck(fen != fzh, f"sub {k} ({PAGES[dp][0]}): the pack changes the picture")
        ck(kv(lzh, "tw") != kv(len_, "tw"), f"sub {k}: the text-width sum changed",
           f"{kv(lzh, 'tw')} vs {kv(len_, 'tw')}")


# --------------------------------------------------------------------------- P7
def p7_lut_and_scroll() -> None:
    print("P7: the LUT page is the two-row entry page; an 8-row child scrolls and clamps")
    m = machine(oracle_cfg(0))
    T.write_key(m, 0)
    m.entry()
    ck(page_of(m) == 0 and b"ui=LUT rows=2" in m.log(),
       "the menu opens on ui=LUT rows=2", m.log()[:120].decode("latin-1", "replace"))
    ck(kv(m.log(), "lutn") == "0", "no NOVALUTS.BIN: lutn=0", kv(m.log(), "lutn"))
    ck(kv(m.log(), "lutsel") == "0", "no pack: lutsel=0", kv(m.log(), "lutsel"))

    def mix_list(mm):
        to_sub(mm, 3)             # Mix: 8 rows
        press(mm, T.M_SET)        # L2 -> the list

    m = run_script(mix_list, oracle_cfg(4, FRAMES=800))
    ck(sub_of(m) == 3 and sel_of(m) == 0, "Colour mixer: sub 3, row 0", f"{sub_of(m)}/{sel_of(m)}")
    for want in range(1, 8):
        press(m, T.M_DOWN)
        ck(sel_of(m) == want, f"DOWN reaches row {want}", str(sel_of(m)))
    before = frame(m)
    press(m, T.M_DOWN)
    ck(sel_of(m) == 7 and frame(m) == before, "DOWN on the last row clamps and repaints nothing")
    press(m, T.M_BACK)
    log = m.log()
    ck(kv(log, "scrolls") == "1", "the 7-row window scrolled exactly once", kv(log, "scrolls"))
    ck(kv(log, "page") == "11" and kv(log, "rows") == "8",
       "the release log still names the group page and the child's 8 rows",
       f"{kv(log, 'page')}/{kv(log, 'rows')}")


# --------------------------------------------------------------------------- main
def main() -> int:
    global PAYLOAD, PACK_PATH
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=str(HERE / "out" / "navv4.bin"))
    ap.add_argument("--readelf", default=str(HERE / "out" / "navanav.readelf.txt"))
    ap.add_argument("--pack", default=str(HERE / "out" / "NOVALANG.BIN"))
    args = ap.parse_args()

    PACK_PATH = Path(args.pack)
    PAYLOAD = Path(args.bin).read_bytes()
    if PAYLOAD[:4] != b"GXLD":
        raise SystemExit("not a GXLD payload: " + args.bin)

    T.SYMS = T.load_syms(Path(args.readelf))
    for need in ("ui_page", "ui_sub", "ui_nav_sel", "v_accent", "compose"):
        if need not in T.SYMS:
            raise SystemExit(f"symbol {need} missing from {args.readelf}")

    print(f"payload  {args.bin} ({len(PAYLOAD):,} B)")
    print(f"pack     {PACK_PATH}")
    print(f"ui_page=0x{T.SYMS['ui_page'][0]:08X}  ui_sub=0x{T.SYMS['ui_sub'][0]:08X}"
          f"  key block 0x{T.KEYBLK:08X}\n")

    t0 = time.time()
    p1_model()
    print()
    p2_rail()
    print()
    p3_row_groups()
    print()
    p4_colour_group()
    print()
    p5_accent()
    print()
    p6_language_pack()
    print()
    p7_lut_and_scroll()
    print()
    print(f"{H.CHECKS} checks, {H.FAILS} failed  ({time.time() - t0:.1f}s)")
    return 0 if H.FAILS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
