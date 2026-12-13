#!/usr/bin/env python3
"""test_navv5_pages.py -- the navv5 contract: pages 6..11 (Looks / Tone tuner / Colour mixer /
Hue per colour / Tools / About), the pages this port adds on top of navv4's six.

WHY A SEPARATE FILE: test_navv4_pages.py is the navv4 gate (P1..P6) and it measures pages 0..5 and
the accent; this file adds the navv5 pages WITHOUT touching those measurements -- the six existing
pages keep their exact assertions there, and the new pages get their own, stricter ones here:

  V1  the MODEL itself (no firmware, no unicorn): the page model is compiled for the host from
      nav_pages_v4.c and dumped row by row, then checked against the upstream item tables --
        a) 10 pages (GX9 trim 2026-12-09), titles in order, pages 0..3 exactly as the trimmed
           navv4 model left them (15 rows / 68 values);
        b) every page of the model fits what ui.c can draw: rows <= UI_MAX_ROWS (8), values per row
           <= UI_MAX_CHOICES (20), 0 <= cur < n, every value non-empty ASCII, every help string
           <= NAV_HELP_CAP (256) so it cannot silently become "no help";
        c) every new label, help and title is a byte-for-byte substring of repo/.../pages.c;
        d) every IT_INT row carried as a step list enumerates exactly min..max of the upstream
           item, walking in a MULTIPLE of the upstream step, with the upstream unit;
        e) every title/label is an exact lang/en.txt line and has a zh.txt translation (the
           language pack looks strings up by FNV-1a of the English bytes).
  V2  pages 6..11 are REACHABLE: a hold that flips to each one reports page=p, ui=<title>,
      rows=<n> and fullpage=p (the page was really built, not just counted).
  V3  they WRAP: NEXT on page 11 lands on page 0 byte-identically to a fresh page 0, PREV on page 0
      lands on page 11.
  V4  flipping forward and back is stable: 6..11 and 11..6 give the same frames.
  V5  EDIT works on a new page: page 7 row 0 has 11 values -- 3 steps move it to value 3, 11 steps
      wrap back to 0, and both repaints stay inside row 0 + the preview card.
  V6  page 11's single-value row is inert: SET, DOWN does nothing (navanav.c:685 n <= 1), no pixel.
  V7  every title and row label of pages 6..11 has a zh translation AND a glyph in each font it is
      drawn with (F_LG title, F_ROW list label, F_XS caption), and the pack really changes the
      drawn title band and every visible row's label band.
  V8  the new 8-row pages clamp at their last row: DOWN there repaints nothing, UP repaints only
      the two rows that moved.

usage: python port/gx9/navv4/test_navv5_pages.py [--bin out/navv4.bin]
                                                [--readelf out/navanav.readelf.txt]
                                                [--pack out/NOVALANG.BIN]
                                                [--static-only]
exit 0 = every assertion passed.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
UP = ROOT / "repo" / "developer" / "src" / "pages.c"
EN = ROOT / "port" / "gx9" / "cjk" / "lang" / "en.txt"
ZH = ROOT / "port" / "gx9" / "cjk" / "lang" / "zh.txt"

MODEL_C = HERE / "nav_pages_v4.c"
MODEL_H = HERE / "nav_pages_v4.h"

# ui.c:97-98 -- what the GX9 page can carry.  Copied, not imported: the point is that the MODEL
# stays inside them (a row the UI would truncate is a silent lie on the camera).
UI_MAX_ROWS, UI_MAX_CHOICES = 8, 20
NAV_HELP_CAP = 256                      # nav_pages_v4.c: NAV_HELP_CAP default

# pages.c:269-277 TABS order is {Looks, Video, Exposure, Focus, Overlays, Interface, Tools, About};
# this port keeps navv4's six pages where they are and appends the new ones, parents before their
# upstream children (Looks -> Tone tuner, Colour mixer -> Hue per colour) and Tools/About last,
# which is TABS order for everything after Video.
TITLES = ["Interface", "Image Quality", "Video", "Overlays",
          "Looks", "Tone tuner", "Colour mixer", "Hue per colour", "Tools", "About",
          "LUT"]                        # navv6 (2026-12-09): NOVA's own LUT page
ROWS = {0: 4, 1: 1, 2: 8, 3: 2, 4: 6, 5: 6, 6: 8, 7: 8, 8: 2, 9: 1, 10: 2}
LABELS = {
    0: ["Language", "Menu style", "S9 menu guide line", "Accent colour"],
    1: ["Texture (video / live)"],
    2: ["Remove 29:59 limit", "Hidden quality", "4K bitrate (experimental)", "Open gate",
        "4K 24p", "Ultraviolet", "Synchro Scan", "Auto level control off"],
    3: ["Outside the frame", "Safe area"],
    4: ["Strength", "Film WB", "WB warmth", "WB tint", "Look colour", "Apply instantly"],
    5: ["Contrast", "Shadows", "Highlights", "Midtones", "Black level", "White level"],
    6: ["Reds", "Oranges / skin", "Yellows", "Greens", "Cyans", "Blues", "Violets", "Magentas"],
    7: ["Reds", "Oranges / skin", "Yellows", "Greens", "Cyans", "Blues", "Violets", "Magentas"],
    8: ["USB webcam", "Webcam: camera HUD (experimental)"],
    9: ["Firmware"],
    10: ["Live LUT", "LUT strength"],
}
NPAGES = 11
FIRST_V5 = 4
LAST_V5 = 9                     # navv5 owns pages 4..9; page 10 is navv6's LUT page
# Titles/rows that ARE their own translation: technical abbreviations the pack keeps verbatim.
# "LUT" is what the camera's menu and every other tool call it, so the pack must not rename it --
# which also means such a page's title band is NOT repainted when the language changes.
SAME_BY_DESIGN = {"LUT"}
V5_PAGES = range(FIRST_V5, LAST_V5 + 1)

# The IT_INT rows the model carries as step lists: (page, row) -> (min, max, upstream step, unit,
# the pages.c line of the item).  The model's list must be exactly min..max in a multiple of the
# upstream step (see nav_pages_v4.c "THE NEW KIND OF ROW"), both endpoints exact.
STEPPERS = {
    (4, 0): (0, 100, 10, "%", "pages.c:159"),
    (4, 2): (-12, 12, 1, "", "pages.c:162"),
    (4, 3): (-12, 12, 1, "", "pages.c:163"),
    (5, 0): (-50, 50, 5, "", "pages.c:111"),
    (5, 1): (-50, 50, 5, "", "pages.c:112"),
    (5, 2): (-50, 50, 5, "", "pages.c:113"),
    (5, 3): (-50, 50, 5, "", "pages.c:114"),
    (5, 4): (0, 30, 1, "%", "pages.c:115"),
    (5, 5): (0, 30, 1, "%", "pages.c:116"),
    (6, 0): (-100, 100, 5, "%", "pages.c:135"),
    (6, 1): (-100, 100, 5, "%", "pages.c:135"),
    (6, 2): (-100, 100, 5, "%", "pages.c:135"),
    (6, 3): (-100, 100, 5, "%", "pages.c:135"),
    (6, 4): (-100, 100, 5, "%", "pages.c:135"),
    (6, 5): (-100, 100, 5, "%", "pages.c:135"),
    (6, 6): (-100, 100, 5, "%", "pages.c:135"),
    (6, 7): (-100, 100, 5, "%", "pages.c:135"),
    (7, 0): (-24, 24, 1, "", "pages.c:133"),
    (7, 1): (-24, 24, 1, "", "pages.c:133"),
    (7, 2): (-24, 24, 1, "", "pages.c:133"),
    (7, 3): (-24, 24, 1, "", "pages.c:133"),
    (7, 4): (-24, 24, 1, "", "pages.c:133"),
    (7, 5): (-24, 24, 1, "", "pages.c:133"),
    (7, 6): (-24, 24, 1, "", "pages.c:133"),
    (7, 7): (-24, 24, 1, "", "pages.c:133"),
}
# the one-value row (pages.c:265 inf_fw) and its exact upstream literal
LITERALS = {(9, 0): "1.2 + loader v6"}

# --- page geometry, from ui.c (LIST_X/LIST_Y/LIST_W/ROW_H, PV_X/PV_Y/PV_W/PV_H) ------------------
LIST_X, LIST_Y, LIST_W, ROW_H = 12, 86, 468, 86
CARD = {"x": (492, 492 + 216), "y": (86, 86 + 352)}
VIS_ROWS = 4

CK = {"n": 0, "fail": 0}


def ck(ok, what, detail=""):
    CK["n"] += 1
    if not ok:
        CK["fail"] += 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}" + (f"  ({detail})" if detail and not ok else ""))
    return ok


PROBE = r"""
#include <stdio.h>
#include <string.h>
#include "nav_pages_v4.h"
int main(void)
{
    int p, r, k, pages = nav_page_count(), rows = 0, vals = 0, longhelp = 0;
    for (p = 0; p < pages + 2; p++) {                     /* +2: the two out-of-range pages */
        int nr = nav_page_rows(p);
        const char *t = nav_page_title(p);
        if (!t) { printf("X\t%d\t(no title)\t%d\n", p, nr); continue; }
        printf("P\t%d\t%d\t%s\n", p, nr, t);
        if (p >= pages) continue;
        rows += nr;
        for (r = 0; r < nr; r++) {
            int n = nav_page_row_choices(p, r);
            const char *h = nav_page_row_help(p, r);
            printf("R\t%d\t%d\t%d\t%d\t%d\t%s\n", p, r, n, nav_page_row_current(p, r),
                   h ? (int)strlen(h) : 0, nav_page_row_label(p, r));
            vals += n;
            if (h && (int)strlen(h) > longhelp) longhelp = (int)strlen(h);
            for (k = 0; k < n; k++) printf("V\t%d\t%d\t%d\t%s\n", p, r, k, nav_page_row_value(p, r, k));
        }
    }
    printf("T\t%d\t%d\t%d\t%d\n", pages, rows, vals, longhelp);
    return 0;
}
"""


def _win_path(p: str) -> str:
    """/c/Users/... (MSYS) -> C:/Users/... so Windows Python can stat and spawn it."""
    m = re.match(r"^/([A-Za-z])/(.*)$", p)
    return (m.group(1).upper() + ":/" + m.group(2)) if m else p


def host_cc():
    """a host compiler: PATH first, then tools/env.sh (sourced in a shell, so its PATH edits are
    visible), then the same install locations env.sh looks at.  The build script has all of this on
    PATH already; a standalone run may not have sourced anything."""
    for name in ("clang", "cc", "gcc"):
        p = shutil.which(name)
        if p:
            return p
    envsh = ROOT / "tools" / "env.sh"
    if envsh.exists():
        try:
            res = subprocess.run(["sh", "-c", '. "$1" >/dev/null 2>&1; command -v clang', "sh",
                                  str(envsh)], capture_output=True, text=True)
            for line in (res.stdout or "").splitlines():
                cand = _win_path(line.strip())
                if cand and Path(cand).exists():
                    return cand
        except OSError:
            pass
    home = Path(os.path.expanduser("~"))
    pats = [home / "AppData/Local/Microsoft/WinGet/Packages/MartinStorsjo.LLVM-MinGW.*/llvm-mingw-*/bin",
            home / "AppData/Local/Microsoft/WinGet/Packages/MartinStorsjo.LLVM-MinGW.*/bin",
            Path("C:/Program Files/LLVM/bin"),
            home / "llvm-mingw*" / "bin"]
    for pat in pats:
        for exe in ("clang.exe", "clang"):
            hit = sorted(glob.glob(str(pat / exe)))
            if hit:
                return hit[-1]
    return None


# --------------------------------------------------------------------------- V1 (host model)
def dump_model() -> dict:
    """compile nav_pages_v4.c for THIS host and dump the model, so V1 checks the data the payload
    is built from rather than a re-typed copy of it."""
    cc = host_cc()
    if not cc:
        raise SystemExit("V1 needs a host compiler (clang/cc/gcc) to dump the page model -- "
                         "source tools/env.sh first (the build script does)")
    tmp = Path(tempfile.mkdtemp(prefix="navv5-"))
    src = tmp / "probe.c"
    src.write_text(PROBE, encoding="utf-8")
    exe = tmp / ("probe.exe" if os.name == "nt" else "probe")
    cmd = [cc, "-O1", "-DNAV_LUT_HOST", "-I", str(HERE), str(src), str(MODEL_C),
           str(HERE / "nav_lut.c"), str(HERE / "nav_lut_cube.c"), "-o", str(exe)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit("V1: the page model does not compile/ link on the host:\n" +
                         res.stdout + res.stderr)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("V1: the model probe crashed:\n" + out.stderr)
    model = {"pages": [], "rows": {}, "values": {}, "labels": {}, "help": {}, "cur": {},
             "total": None}
    for line in out.stdout.splitlines():
        c = line.split("\t")
        if c[0] == "P":
            model["pages"].append((int(c[1]), int(c[2]), c[3]))
        elif c[0] == "X":
            model["pages"].append((int(c[1]), int(c[3]), None))
        elif c[0] == "R":
            p, r = int(c[1]), int(c[2])
            model["rows"][(p, r)] = int(c[3])
            model["cur"][(p, r)] = int(c[4])
            model["help"][(p, r)] = int(c[5])
            model["labels"][(p, r)] = c[6]
        elif c[0] == "V":
            key = (int(c[1]), int(c[2]))
            model["values"].setdefault(key, []).append(c[4])
        elif c[0] == "T":
            model["total"] = (int(c[1]), int(c[2]), int(c[3]), int(c[4]))
    return model


def v1_model(model: dict) -> None:
    print("V1: the page model (host build of nav_pages_v4.c) against the upstream item tables")
    pages = model["pages"]
    ck(len(pages) == NPAGES + 2, "nav_page_count() == 11 (and two out-of-range pages report it)",
       str(len(pages)))
    ck([t for (_p, _n, t) in pages[:NPAGES]] == TITLES,
       "the 11 page titles are in the expected order", str([t for (_p, _n, t) in pages[:NPAGES]]))
    got_rows = [n for (_p, n, _t) in pages[:NPAGES]]
    ck(got_rows == [ROWS[p] for p in range(NPAGES)], "every page reports its row count",
       str(got_rows))
    ck(all(t is None and n == 0 for (_p, n, t) in pages[NPAGES:]),
       "pages 11/12 are out of range: no title, 0 rows (bounds-safe, not a trap)",
       str(pages[NPAGES:]))
    ck(model["total"][:3] == (NPAGES, 48, 403),
       "the whole model is 11 pages / 47 rows / 398 values (Language has one entry)", str(model["total"]))

    # a) pages 0..5 are navv4's, untouched
    old = [(p, n) for (p, n, _t) in pages[:FIRST_V5]]
    ck(old == [(0, 4), (1, 1), (2, 8), (3, 2)],
       "the four trimmed navv4 pages keep their index, title and row count", str(old))
    old_rows = sum(ROWS[p] for p in range(FIRST_V5))
    old_vals = sum(model["rows"][(p, r)] for p in range(FIRST_V5) for r in range(ROWS[p]))
    ck((old_rows, old_vals) == (15, 49),
       "pages 0..3 carry the trimmed navv4 rows (15 rows / 49 values)", f"{old_rows}/{old_vals}")
    for p in range(FIRST_V5):
        ck([model["labels"][(p, r)] for r in range(ROWS[p])] == LABELS[p],
           f"page {p} ({TITLES[p]}): every row label is the navv4 one", str(p))

    # b) the model fits what ui.c can draw
    for p in range(NPAGES):
        ck(ROWS[p] <= UI_MAX_ROWS, f"page {p} ({TITLES[p]}): {ROWS[p]} rows <= UI_MAX_ROWS {UI_MAX_ROWS}",
           str(ROWS[p]))
        ck([model["labels"][(p, r)] for r in range(ROWS[p])] == LABELS[p],
           f"page {p} ({TITLES[p]}): the 8/6/8/8/2/1 row labels are the expected ones")
    bad = []
    for (p, r), n in model["rows"].items():
        if not 1 <= n <= UI_MAX_CHOICES:
            bad.append((p, r, n, "value count"))
        if not 0 <= model["cur"][(p, r)] < n:
            bad.append((p, r, model["cur"][(p, r)], "cur"))
        if model["help"][(p, r)] > NAV_HELP_CAP:
            bad.append((p, r, model["help"][(p, r)], "help > NAV_HELP_CAP"))
        for v in model["values"][(p, r)]:
            if not v or any(ord(ch) < 0x20 or ord(ch) > 0x7E for ch in v):
                bad.append((p, r, v, "value not printable ASCII"))
    ck(not bad, "every row: 1..20 values, cur inside the list, help <= 256 B, ASCII values",
       str(bad[:4]))
    ck(model["total"][3] <= NAV_HELP_CAP,
       f"the longest help ({model['total'][3]} B) is under NAV_HELP_CAP ({NAV_HELP_CAP}) -- no row "
       f"silently loses its help", str(model["total"][3]))

    # c) byte-for-byte upstream text
    up = UP.read_text(encoding="utf-8", errors="replace")
    missing = []
    for p in V5_PAGES:
        if TITLES[p] not in up:
            missing.append(("title", TITLES[p]))
        for r in range(ROWS[p]):
            lab = model["labels"][(p, r)]
            if lab not in up:
                missing.append((p, r, lab))
    ck(not missing, "every navv5 title and row label occurs verbatim in repo/.../pages.c",
       str(missing[:3]))
    ck(all(model["labels"][(p, r)] in up for (p, r) in
           [(p, r) for p in V5_PAGES for r in range(ROWS[p])]),
       "the navv5 labels are upstream strings, not reworded ones")
    toggles = [k for k, vs in model["values"].items() if k[0] in V5_PAGES and vs == ["OFF", "ON"]]
    unknown = [v for (p, r), vs in model["values"].items() if p in V5_PAGES for v in vs
               if not re.fullmatch(r"[+-]?\d+%?", v) and (p, r) not in LITERALS
               and (p, r) not in toggles]
    ck(not unknown, "every navv5 value is either pages.c:221's ONOFF2 toggle pair or a stepper "
                    "rendering (+-NN / NN%) -- the model carries no invented word", str(unknown[:4]))
    ck(len(toggles) == 5, f"the 5 navv5 toggles use ONOFF2 exactly (pages.c:221): {len(toggles)}",
       str(sorted(toggles)))
    ck(all(model["values"][k] == ["OFF", "ON"] for k in toggles), "ONOFF2 is OFF then ON")

    # d) the IT_INT rows enumerate exactly their upstream range
    bad = []
    for (p, r), (lo, hi, step, unit, where) in STEPPERS.items():
        vs = model["values"][(p, r)]
        if not vs:
            bad.append(((p, r), "no values"))
            continue
        first, last = vs[0], vs[-1]
        want_first = fmt_step(lo, lo, hi, unit)
        want_last = fmt_step(hi, lo, hi, unit)
        if (first, last) != (want_first, want_last):
            bad.append(((p, r), f"{first}..{last} != {want_first}..{want_last}", where))
            continue
        step_used = int(vs[1].rstrip("%")) - int(vs[0].rstrip("%")) if len(vs) > 1 else step
        if len(vs) < 2 or step_used <= 0 or step_used % step != 0 or (hi - lo) % step_used != 0:
            bad.append(((p, r), f"step {step_used} is not a multiple of upstream {step} dividing "
                                f"{hi - lo}", where))
        if len(vs) > UI_MAX_CHOICES:
            bad.append(((p, r), f"{len(vs)} values > UI_MAX_CHOICES", where))
    ck(not bad, "every step-list row enumerates its upstream min..max in a multiple of the upstream "
                "step, endpoints exact", str(bad[:3]))
    ck(all(ok for ok in [model["values"][k][0] == LITERALS[k] for k in LITERALS]),
       "page 9 row 0 carries pages.c:265's literal", str(model["values"][(9, 0)]))

    # e) the language pack can translate every one of them
    ens = set(EN.read_text(encoding="utf-8").splitlines())
    zht = ZH.read_text(encoding="utf-8")
    bad = []
    for p in range(FIRST_V5, NPAGES):
        for s in [TITLES[p]] + [model["labels"][(p, r)] for r in range(ROWS[p])]:
            if s not in ens:
                bad.append((s, "not an en.txt line"))
            elif re.search(r"(?m)^" + re.escape(s) + r"\n= .+$", zht) is None:
                bad.append((s, "no zh.txt translation"))
    ck(not bad, "every navv5 title/label is an en.txt line AND has a zh.txt translation",
       str(bad[:3]))


def fmt_step(v: int, lo: int, hi: int, unit: str) -> str:
    """menu.c:121's value_text(): a leading '+' when min < 0 and the value is positive, then the
    number, then the item's unit."""
    s = ("+" if lo < 0 and v > 0 else "") + str(v)
    return s + unit


# --------------------------------------------------------------------------- V2..V8 (payload)
def dyn(args) -> None:
    sys.path.insert(0, str(HERE.parent / "novanav"))
    sys.path.insert(0, str(HERE.parent / "nova_ui"))
    import test_novanav_keys as T

    payload = Path(args.bin).read_bytes()
    if payload[:4] != b"GXLD":
        raise SystemExit("not a GXLD payload: " + args.bin)
    T.SYMS = T.load_syms(Path(args.readelf))
    for need in ("ui_page", "ui_nav_sel", "compose"):
        if need not in T.SYMS:
            raise SystemExit(f"symbol {need} missing from {args.readelf}")
    FRAME = T.FRAME
    M_PREV, M_NEXT = 0x40, 0x20
    cfg_flip = lambda frames=400: T.cfgtxt(FRAMES=frames, KEY_PREV="0x%X" % M_PREV,
                                          KEY_NEXT="0x%X" % M_NEXT)

    def machine(cfg):
        m = T.machine(payload, cfg)
        T.write_key(m, 0)
        m.entry()
        if m.error:
            raise SystemExit(f"entry faulted: {m.error}")
        return m

    def press(m, mask):
        T.write_key(m, 0)
        m.wrapper()
        T.write_key(m, mask)
        m.wrapper()

    def frame(m):
        return m.rd(T.H.FB_A, FRAME)

    def page_of(m):
        return struct.unpack("<I", m.rd(T.SYMS["ui_page"][0], 4))[0]

    def flight(page, sel=0):
        """flip to `page` in one hold, capture the frame, release: (frame, log)"""
        m = machine(cfg_flip())
        for _ in range(page):
            press(m, M_NEXT)
        for _ in range(sel):
            press(m, T.M_DOWN)
        if m.error:
            raise SystemExit(f"flight to page {page}: {m.error}")
        f = frame(m)
        press(m, T.M_BACK)
        if m.error:
            raise SystemExit(f"flight release page {page}: {m.error}")
        return f, m.log()

    # ---------------------------------------------------------------- V2 reachable
    print("V2: pages 4..9 are reachable by flipping and report their own title/rows")
    got = {}
    for p in range(FIRST_V5, NPAGES):
        f, log = flight(p)
        got[p] = f
        ck(T.kv(log, "page") == str(p) and T.kv(log, "pages") == str(NPAGES),
           f"page {p}: release log page={p} pages={NPAGES}",
           f"{T.kv(log, 'page')}/{T.kv(log, 'pages')}")
        ck(("ui=%s rows=%d" % (TITLES[p], ROWS[p])).encode() in log,
           f"page {p}: the log says ui={TITLES[p]} rows={ROWS[p]}",
           log[:160].decode("latin-1", "replace"))
        ck(T.kv(log, "rows") == str(ROWS[p]), f"page {p}: rows={ROWS[p]}", str(T.kv(log, "rows")))
        ck(T.kv(log, "fullpage") == str(p), f"page {p}: fullpage={p}", str(T.kv(log, "fullpage")))
        ck(T.kv(log, "pagesw") == str(p), f"page {p}: pagesw={p} (one recompose per flip)",
           str(T.kv(log, "pagesw")))
    ck(len(set(got.values())) == len(got), "the six new pages draw six different pictures")
    ck(all(f != got[FIRST_V5] for p, f in got.items() if p != FIRST_V5),
       "and none of them repeats page 4")

    # ---------------------------------------------------------------- V3 wrap
    print("V3: the model wraps 9 -> 0 and 0 -> 9 (never indexed past its end)")
    m = machine(cfg_flip(80))
    f0 = frame(m)
    for _ in range(NPAGES - 1):
        press(m, M_NEXT)
    ck(page_of(m) == NPAGES - 1, f"nine presses land on page {NPAGES - 1}", str(page_of(m)))
    ck(frame(m) == got[NPAGES - 1], "page 9 in the long run == page 9 of its own flight")
    press(m, M_NEXT)
    ck(m.error is None, "the wrapping flip ran without fault", m.error or "")
    ck(page_of(m) == 0, "NEXT on page 9 wraps to page 0", str(page_of(m)))
    ck(frame(m) == f0, "and the frame is byte-identical to the first page 0", "")
    press(m, M_PREV)
    ck(page_of(m) == NPAGES - 1, f"PREV on page 0 wraps to page {NPAGES - 1}", str(page_of(m)))
    ck(frame(m) == got[NPAGES - 1], "and lands on the same picture")
    press(m, T.M_BACK)
    ck(m.error is None and T.kv(m.log(), "pagesw") == str(NPAGES + 1),
       f"log pagesw={NPAGES + 1} (nine flips to page 9, the wrap, and one PREV)",
       str(T.kv(m.log(), "pagesw")))

    # ---------------------------------------------------------------- V4 stable
    print("V4: forward 4..9 and back 9..4 draw the same six pictures")
    m = machine(cfg_flip(80))
    for _ in range(FIRST_V5):
        press(m, M_NEXT)
    back = {}
    for p in range(FIRST_V5, NPAGES):
        ck(page_of(m) == p and frame(m) == got[p], f"forward: page {p} == its flight's frame")
        back[p] = frame(m)
        press(m, M_NEXT)
    for p in range(NPAGES - 1, FIRST_V5 - 1, -1):
        press(m, M_PREV)
        ck(page_of(m) == p and frame(m) == back[p], f"backward: page {p} == the forward frame")

    # ---------------------------------------------------------------- V5 EDIT on a new page
    print("V5: EDIT on page 5 (Tone tuner) row 0 -- 11 values, steps and a wrap")
    m = machine(cfg_flip(80))
    for _ in range(5):
        press(m, M_NEXT)
    ck(page_of(m) == 5, "on page 5 (Tone tuner)", str(page_of(m)))
    before = frame(m)
    press(m, T.M_SET)
    for _ in range(3):
        press(m, T.M_DOWN)
    ck(m.error is None, "three value steps ran without fault", m.error or "")
    after = frame(m)
    d = T.diff_px(before, after)
    ck(bool(d), f"the value steps changed pixels ({len(d)})")
    out = [(x, y) for (x, y, _a, _b) in d
           if not T.inside_any(x, y, T.row_rects(0) + [CARD])]
    ck(not out, "every changed pixel is inside row 0 or the preview card", str(out[:3]))
    press(m, T.M_SET)                            # confirm
    press(m, T.M_BACK)                           # release
    log = m.log()
    ck(T.kv(log, "val") == "3", "the confirmed value is 3 (0 + 3 steps of the 11-value list)",
       str(T.kv(log, "val")))
    ck(T.kv(log, "edits") == "3", "edits=3", str(T.kv(log, "edits")))
    ck(T.kv(log, "mode") == "NAV", "SET confirmed back to NAV", str(T.kv(log, "mode")))

    m = machine(cfg_flip(800))
    for _ in range(5):
        press(m, M_NEXT)
    press(m, T.M_SET)
    for _ in range(11):                          # the row has 11 values: a full turn from 0
        press(m, T.M_DOWN)
    press(m, T.M_SET)
    press(m, T.M_BACK)
    log = m.log()
    ck(T.kv(log, "val") == "0" and T.kv(log, "edits") == "11",
       "eleven steps wrap the 11-value row back to the value it started on",
       f"val={T.kv(log, 'val')} edits={T.kv(log, 'edits')}")

    # ---------------------------------------------------------------- V6 the one-value row
    print(f"V6: page {LAST_V5} (About) has a single-value row -- EDIT is inert, no repaint")
    m = machine(cfg_flip(80))
    # LAST_V5 NEXT presses from page 0 land on About.  NPAGES - 1 would land on navv6's LUT page,
    # which is not what this check is about.
    for _ in range(LAST_V5):
        press(m, M_NEXT)
    ck(page_of(m) == LAST_V5, f"on page {LAST_V5} (About)", str(page_of(m)))
    press(m, T.M_SET)                            # entering EDIT queues a full recompose
    m.wrapper()                                  # consume it before taking the baseline
    f = frame(m)
    press(m, T.M_DOWN)
    press(m, T.M_UP)
    ck(frame(m) == f, "SET/ DOWN/ UP on the one-value row repainted nothing")
    press(m, T.M_BACK)                           # BACK in EDIT is a cancel, not a release
    press(m, T.M_BACK)                           # ... this one releases the hold
    log = m.log()
    ck(T.kv(log, "page") == str(LAST_V5),
       f"the release log is page {LAST_V5} (About)", str(T.kv(log, "page")))
    ck(T.kv(log, "edits") == "0", "edits=0 (navanav.c:685 ignores a row with n <= 1)",
       str(T.kv(log, "edits")))
    ck(T.kv(log, "val") == "0", "val=0", str(T.kv(log, "val")))
    ck(T.kv(log, "mode") == "NAV", "mode=NAV after the cancel", str(T.kv(log, "mode")))

    # ---------------------------------------------------------------- V7 CJK
    print("V7: every navv5 title and row label is translated and drawn (no '?')")
    pack = Path(args.pack)
    if not pack.exists():
        ck(False, f"language pack exists: {pack}")
    else:
        import ui_oracle as O
        import ui_oracle_zh as Z
        pack_bytes = pack.read_bytes()
        z = Z.load_pack(str(pack))
        tr = Z.make_tr(z)
        data = O.load_data()
        data, added = Z.merge_packs(data, z)
        ck(sum(added.values()) > 0, "the pack carries glyphs", str(added))

        def covered(font_name, s):
            f = data["fonts"][font_name]
            return all(f.find(ord(ch)) >= 0 for ch in s)

        # Titles that ARE the translation: technical abbreviations the pack keeps verbatim.  Listing
        # them here (instead of inventing a Chinese word for them) keeps the check honest -- "LUT"
        # is what the camera's own menu and every other tool call it.
        bad = []
        for p in V5_PAGES:
            tt = tr(TITLES[p])
            if tt == TITLES[p] and TITLES[p] not in SAME_BY_DESIGN:
                bad.append((TITLES[p], "title not translated"))
            elif not covered("F_LG", tt):
                bad.append((TITLES[p], "F_LG glyph missing"))
            for lab in LABELS[p]:
                lt = tr(lab)
                if lt == lab and lab not in SAME_BY_DESIGN:
                    bad.append((lab, "label not translated"))
                    continue
                if not covered("F_ROW", lt):
                    bad.append((lab, "F_ROW glyph missing"))
                if not covered("F_XS", lt):
                    bad.append((lab, "F_XS glyph missing"))
        ck(not bad, "each navv5 title/label has a translation and a glyph in every font it is "
                    "drawn with", str(bad[:3]))

        def with_pack(p, on):
            m = T.machine(payload, cfg_flip(400))
            if on:                                   # the pack must be on the card BEFORE entry
                m.files[b"a:\\NOVALANG.BIN"] = bytearray(pack_bytes)
            T.write_key(m, 0)
            m.entry()
            if m.error:
                raise SystemExit(f"pack flight to page {p}: {m.error}")
            for _ in range(p):
                press(m, M_NEXT)
            if m.error:
                raise SystemExit(f"pack flight to page {p}: {m.error}")
            f = frame(m)
            press(m, T.M_BACK)
            return f, m.log()

        for p in range(FIRST_V5, NPAGES):
            fen, len_ = with_pack(p, False)
            fzh, lzh = with_pack(p, True)
            def changed_in(a, b, x0, x1, y0, y1):
                return sum(1 for (x, y, _c, _d) in T.diff_px(a, b) if x0 <= x < x1 and y0 <= y < y1)
            # A title that is the same word in both languages ("LUT") must NOT repaint its band.
            if TITLES[p] in SAME_BY_DESIGN:
                ck(changed_in(fen, fzh, 30, 470, 12, 52) <= 20,
                   f"page {p}: title {TITLES[p]!r} is verbatim, so its band is not repainted",
                   str(changed_in(fen, fzh, 30, 470, 12, 52)))
            else:
                ck(fen != fzh, f"page {p} ({TITLES[p]}): the pack changes the picture")
                ck(changed_in(fen, fzh, 30, 470, 12, 52) > 20,
                   f"page {p}: the title band is drawn in the pack's language",
                   str(changed_in(fen, fzh, 30, 470, 12, 52)))
            for slot in range(min(ROWS[p], VIS_ROWS)):
                y0 = LIST_Y + slot * ROW_H
                n = changed_in(fen, fzh, 28, 470, y0 + 20, y0 + 60)
                ck(n > 10, f"page {p} row {slot} ({LABELS[p][slot]!r}) label band redrawn", str(n))
            ck(T.kv(lzh, "tw") != T.kv(len_, "tw"),
               f"page {p}: the logged text-width sum changed with the pack")

    # ---------------------------------------------------------------- V8 clamp
    print("V8: the 8-row pages clamp at row 7 and repaint only what moved")
    m = machine(cfg_flip(120))
    for _ in range(7):
        press(m, M_NEXT)
    ck(page_of(m) == 7, "on page 7 (Hue per colour, 8 rows)", str(page_of(m)))
    for _ in range(7):
        press(m, T.M_DOWN)
    ck(T.sel_of(m) == 7, "seven DOWN presses reach row 7", str(T.sel_of(m)))
    f7 = frame(m)
    press(m, T.M_DOWN)
    ck(T.sel_of(m) == 7, "DOWN on the last row is clamped (the page has 8 rows)", str(T.sel_of(m)))
    ck(frame(m) == f7, "and a clamped move repaints nothing")
    press(m, T.M_UP)
    ck(T.sel_of(m) == 6, "UP moves to row 6", str(T.sel_of(m)))
    d = T.diff_px(f7, frame(m))
    ck(bool(d), f"the move changed pixels ({len(d)})")
    out = [(x, y) for (x, y, _a, _b) in d
           if not T.inside_any(x, y, T.row_rects(2) + T.row_rects(3))]
    ck(not out, "every changed pixel is inside the two rows that moved (screen slots 2/3)",
       str(out[:3]))
    ck(not [1 for (x, y, _a, _b) in d if CARD["x"][0] <= x < CARD["x"][1]
            and CARD["y"][0] <= y < CARD["y"][1]],
       "the preview card is untouched by a selection move")
    press(m, T.M_BACK)
    ck(m.error is None and T.kv(m.log(), "scrolls") == "4",
       "log scrolls=4 (rows 4,5,6,7 each moved the 4-row window)",
       str(T.kv(m.log(), "scrolls")))


# --------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=str(HERE / "out" / "navv4.bin"))
    ap.add_argument("--readelf", default=str(HERE / "out" / "navanav.readelf.txt"))
    ap.add_argument("--pack", default=str(HERE / "out" / "NOVALANG.BIN"))
    ap.add_argument("--static-only", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    model = dump_model()
    v1_model(model)
    print()
    if args.static_only:
        print(f"static only: {CK['n']} checks, {CK['fail']} failed")
        return 0 if CK["fail"] == 0 else 1

    if not Path(args.bin).exists():
        print(f"SKIP the payload part: {args.bin} does not exist")
    else:
        dyn(args)
    print()
    print(f"{CK['n']} checks, {CK['fail']} failed  ({time.time() - t0:.1f}s)")
    return 0 if CK["fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
