#!/usr/bin/env python3
"""test_navv5_pages.py -- the CONTENT + Colour-group contract of the current page model.

This is the second page gate (the first is test_navv4_pages.py).  It has two halves:

  V1  THE MODEL, built for the host from nav_pages_v4.c and dumped row by row (no firmware):
        a) 12 DATA pages behind a 7-entry L1 rail [0,1,2,3,11,9,10]; data page 11 ("Colour") is
           a group with 0 rows and five sub-pages [4..8];
        b) the whole model is 48 rows / 409 values; every page fits ui.c (rows <= 8, choices
           <= 20, cur inside its list, help <= NAV_HELP_CAP, printable-ASCII values);
        c) every ordinary page's L2 groups partition its rows exactly (an index list, not a
           range: Video's Recording is 0/4/7);
        d) the upstream-authored titles/labels occur verbatim in repo/.../pages.c (pages 1 and
           3..10; page 2 is the camera's natmenu table, page 0 is this port's own LUT wording);
        e) every stepper row enumerates exactly its upstream min..max in a multiple of the
           upstream step; About's one-value row carries pages.c:265's literal;
        f) every title / row label / group title / Colour sub-page title is an en.txt line with
           a zh.txt translation (the language pack looks strings up by FNV-1a).
  V2  the Colour group is reachable by keys: PAGE=4 opens data page 11, L2 DOWN walks the five
      sub-pages without changing page=, and the ends clamp.
  V3  the five sub-pages are stable: forward 0..4 and back 4..0 draw the same frames.
  V4  a child's list clamps at its last row; the 8-row Colour mixer scrolls the 7-row window once.
  V5  SET activates a child row immediately (Luminol model): Looks / Strength 0% -> 10%, then
      AF/AE steps it back; nav_edits counts both.
  V6  About's one-value row is inert: SET on it changes no value and repaints nothing.

usage: python port/gx9/navv4/test_navv5_pages.py [--bin out/navv4.bin]
                                                [--readelf out/navanav.readelf.txt]
                                                [--static-only]
exit 0 = every assertion passed.
"""
from __future__ import annotations

import argparse
import array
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

UI_MAX_ROWS, UI_MAX_CHOICES = 8, 20
NAV_HELP_CAP = 256
NAV_MAX_PAGES = 12                      # nav_pages_v4.h
RAIL = [0, 1, 2, 3, 11, 9, 10]
NPAGES = 12
SUBS = [4, 5, 6, 7, 8]

TITLES = ["LUT", "Interface", "Image Quality", "Video", "Overlays", "Looks", "Tone tuner",
          "Colour mixer", "Hue per colour", "Tools", "About", "Colour"]
ROWS = {0: 2, 1: 4, 2: 1, 3: 8, 4: 2, 5: 6, 6: 6, 7: 8, 8: 8, 9: 2, 10: 1, 11: 0}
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
GROUPS = {
    0: [("General", [0, 1])],
    1: [("Language & menu", [0, 1]), ("Display", [2, 3])],
    2: [("General", [0])],
    3: [("Recording", [0, 4, 7]), ("Quality", [1, 2]), ("Sensor", [3, 6]), ("Effects", [5])],
    9: [("Webcam", [0, 1])],
    10: [("Info", [0])],
}
SAME_BY_DESIGN = {"LUT"}

# The IT_INT rows the model carries as step lists: (page, row) -> (min, max, upstream step, unit,
# the pages.c line of the item).  The model must enumerate exactly min..max in a multiple of the
# upstream step, endpoints exact.
STEPPERS = {
    (5, 0): (0, 100, 10, "%", "pages.c:159"),
    (5, 2): (-12, 12, 1, "", "pages.c:162"),
    (5, 3): (-12, 12, 1, "", "pages.c:163"),
    (6, 0): (-50, 50, 5, "", "pages.c:111"),
    (6, 1): (-50, 50, 5, "", "pages.c:112"),
    (6, 2): (-50, 50, 5, "", "pages.c:113"),
    (6, 3): (-50, 50, 5, "", "pages.c:114"),
    (6, 4): (0, 30, 1, "%", "pages.c:115"),
    (6, 5): (0, 30, 1, "%", "pages.c:116"),
    (7, 0): (-100, 100, 5, "%", "pages.c:135"),
    (7, 1): (-100, 100, 5, "%", "pages.c:135"),
    (7, 2): (-100, 100, 5, "%", "pages.c:135"),
    (7, 3): (-100, 100, 5, "%", "pages.c:135"),
    (7, 4): (-100, 100, 5, "%", "pages.c:135"),
    (7, 5): (-100, 100, 5, "%", "pages.c:135"),
    (7, 6): (-100, 100, 5, "%", "pages.c:135"),
    (7, 7): (-100, 100, 5, "%", "pages.c:135"),
    (8, 0): (-24, 24, 1, "", "pages.c:133"),
    (8, 1): (-24, 24, 1, "", "pages.c:133"),
    (8, 2): (-24, 24, 1, "", "pages.c:133"),
    (8, 3): (-24, 24, 1, "", "pages.c:133"),
    (8, 4): (-24, 24, 1, "", "pages.c:133"),
    (8, 5): (-24, 24, 1, "", "pages.c:133"),
    (8, 6): (-24, 24, 1, "", "pages.c:133"),
    (8, 7): (-24, 24, 1, "", "pages.c:133"),
}
LITERALS = {(10, 0): "1.2 + loader v6"}
CONTENT_PAGES = range(5, 11)            # Looks / Tone / Mix / Hue / Tools / About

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
    int p, r, k, g, s, rows = 0, vals = 0, longhelp = 0;
    int rail = nav_page_count();
    for (p = 0; p < rail; p++) printf("A\t%d\t%d\n", p, nav_page_l1(p));
    for (p = 0; p < NAV_MAX_PAGES + 2; p++) {
        int nr = nav_page_rows(p);
        const char *t = nav_page_title(p);
        if (!t) { printf("X\t%d\t(no title)\t%d\n", p, nr); continue; }
        printf("P\t%d\t%d\t%s\n", p, nr, t);
        if (p >= NAV_MAX_PAGES) continue;
        rows += nr;
        for (g = 0; g < nav_page_groups(p); g++) {
            printf("G\t%d\t%d\t%d\t%s\n", p, g, nav_page_group_rows(p, g),
                   nav_page_group_title(p, g));
            for (k = 0; k < nav_page_group_rows(p, g); k++)
                printf("H\t%d\t%d\t%d\t%d\n", p, g, k, nav_page_group_row(p, g, k));
        }
        for (s = 0; s < nav_page_subs(p); s++)
            printf("S\t%d\t%d\t%d\n", p, s, nav_page_sub_page(p, s));
        for (r = 0; r < nr; r++) {
            int n = nav_page_row_choices(p, r);
            const char *h = nav_page_row_help(p, r);
            printf("R\t%d\t%d\t%d\t%d\t%d\t%s\n", p, r, n, nav_page_row_current(p, r),
                   h ? (int)strlen(h) : 0, nav_page_row_label(p, r));
            vals += n;
            if (h && (int)strlen(h) > longhelp) longhelp = (int)strlen(h);
            for (k = 0; k < n; k++)
                printf("V\t%d\t%d\t%d\t%s\n", p, r, k, nav_page_row_value(p, r, k));
        }
    }
    printf("T\t%d\t%d\t%d\t%d\t%d\n", rail, NAV_MAX_PAGES, rows, vals, longhelp);
    return 0;
}
"""


def _win_path(p: str) -> str:
    m = re.match(r"^/([A-Za-z])/(.*)$", p)
    return (m.group(1).upper() + ":/" + m.group(2)) if m else p


def host_cc():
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
    cc = host_cc()
    if not cc:
        raise SystemExit("V1 needs a host compiler (clang/cc/gcc) to dump the page model")
    tmp = Path(tempfile.mkdtemp(prefix="navv5-"))
    src = tmp / "probe.c"
    src.write_text(PROBE, encoding="utf-8")
    exe = tmp / ("probe.exe" if os.name == "nt" else "probe")
    cmd = [cc, "-O1", "-DNAV_LUT_HOST", "-I", str(HERE), str(src), str(MODEL_C),
           str(HERE / "nav_lut.c"), str(HERE / "nav_lut_cube.c"), "-o", str(exe)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit("V1: the page model does not compile/link on the host:\n" +
                         res.stdout + res.stderr)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("V1: the model probe crashed:\n" + out.stderr)
    model = {"rail": [], "pages": [], "rows": {}, "values": {}, "labels": {}, "cur": {},
             "help": {}, "groups": {}, "group_rows": {}, "subs": {}, "total": None}
    for line in out.stdout.splitlines():
        c = line.split("\t")
        if c[0] == "A":
            model["rail"].append((int(c[1]), int(c[2])))
        elif c[0] == "P":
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
        elif c[0] == "G":
            p, g = int(c[1]), int(c[2])
            model["groups"][(p, g)] = (int(c[3]), c[4])
        elif c[0] == "H":
            p, g = int(c[1]), int(c[2])
            model["group_rows"].setdefault((p, g), []).append(int(c[4]))
        elif c[0] == "S":
            model["subs"].setdefault(int(c[1]), []).append(int(c[3]))
        elif c[0] == "T":
            model["total"] = (int(c[1]), int(c[2]), int(c[3]), int(c[4]), int(c[5]))
    return model


def v1_model(model: dict) -> None:
    print("V1: the page model (host build of nav_pages_v4.c) against the upstream item tables")
    ck([p for (_pos, p) in model["rail"]] == RAIL,
       "the L1 rail maps to data pages [0,1,2,3,11,9,10]", str(model["rail"]))
    pages = model["pages"]
    ck(len(pages) == NPAGES + 2, "12 data pages + two out-of-range probes", str(len(pages)))
    ck([t for (_p, _n, t) in pages[:NPAGES]] == TITLES, "the 12 page titles are in order",
       str([t for (_p, _n, t) in pages[:NPAGES]]))
    ck([n for (_p, n, _t) in pages[:NPAGES]] == [ROWS[p] for p in range(NPAGES)],
       "every page reports its row count", str([n for (_p, n, _t) in pages[:NPAGES]]))
    ck(all(t is None and n == 0 for (_p, n, t) in pages[NPAGES:]),
       "the two pages past the model are out of range (no title, 0 rows)", str(pages[NPAGES:]))
    ck(model["total"][:4] == (7, NPAGES, 48, 409),
       "the whole model: 7 rail entries / 12 data pages / 48 rows / 409 values",
       str(model["total"]))
    ck(model["subs"].get(11) == SUBS, "Colour (11) groups exactly [4..8]",
       str(model["subs"].get(11)))
    ck(all(not model["subs"].get(p) for p in range(11)), "no ordinary page has sub-pages")

    for p, glist in GROUPS.items():
        got = [model["groups"].get((p, g)) for g in range(len(glist))]
        want = [(len(rows), title) for (title, rows) in glist]
        ck(got == want, f"page {p} ({TITLES[p]}) groups: {want}", str(got))
        seen = []
        for g in range(len(glist)):
            got_rows = model["group_rows"].get((p, g))
            ck(got_rows == glist[g][1],
               f"page {p} group {g} ({glist[g][0]}) rows {glist[g][1]}", str(got_rows))
            seen += got_rows or []
        ck(sorted(seen) == list(range(ROWS[p])),
           f"page {p}: the groups partition its {ROWS[p]} rows", str(sorted(seen)))
    for p in (4, 5, 6, 7, 8, 11):
        ck(not model["groups"].get((p, 0)), f"page {p} ({TITLES[p]}): no row groups")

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
    ck(model["total"][4] <= NAV_HELP_CAP,
       f"the longest help ({model['total'][4]} B) fits NAV_HELP_CAP ({NAV_HELP_CAP})",
       str(model["total"][4]))
    for p in range(NPAGES):
        ck(ROWS[p] <= UI_MAX_ROWS, f"page {p} ({TITLES[p]}): {ROWS[p]} rows <= {UI_MAX_ROWS}",
           str(ROWS[p]))
        ck([model["labels"][(p, r)] for r in range(ROWS[p])] == LABELS[p],
           f"page {p} ({TITLES[p]}): the row labels are the expected ones")

    # --- byte-for-byte upstream text (page 2 is natmenu; page 0 is this port's own wording)
    up = UP.read_text(encoding="utf-8", errors="replace")
    upstream_pages = [1, 3, 4, 5, 6, 7, 8, 9, 10]
    missing = []
    for p in upstream_pages:
        if TITLES[p] not in up:
            missing.append(("title", p, TITLES[p]))
        for r in range(ROWS[p]):
            lab = model["labels"][(p, r)]
            if lab not in up:
                missing.append((p, r, lab))
    ck(not missing, "every upstream title/label occurs verbatim in repo/.../pages.c",
       str(missing[:3]))

    # --- values: ONOFF2 toggles, stepper renderings, or the one upstream literal
    toggles = [k for k, vs in model["values"].items() if k[0] in CONTENT_PAGES and vs == ["OFF", "ON"]]
    unknown = [v for (p, r), vs in model["values"].items() if p in CONTENT_PAGES for v in vs
               if not re.fullmatch(r"[+-]?\d+%?", v) and (p, r) not in LITERALS
               and (p, r) not in toggles]
    ck(not unknown, "every content value is an ONOFF2 toggle, a stepper rendering, or the literal",
       str(unknown[:4]))
    ck(all(model["values"][k] == ["OFF", "ON"] for k in toggles), "ONOFF2 is OFF then ON")

    bad = []
    for (p, r), (lo, hi, step, unit, where) in STEPPERS.items():
        vs = model["values"].get((p, r))
        if not vs:
            bad.append(((p, r), "no values", where))
            continue
        want_first, want_last = fmt_step(lo, lo, hi, unit), fmt_step(hi, lo, hi, unit)
        if (vs[0], vs[-1]) != (want_first, want_last):
            bad.append(((p, r), f"{vs[0]}..{vs[-1]} != {want_first}..{want_last}", where))
            continue
        step_used = int(vs[1].rstrip("%")) - int(vs[0].rstrip("%")) if len(vs) > 1 else step
        if len(vs) < 2 or step_used <= 0 or step_used % step != 0 or (hi - lo) % step_used != 0:
            bad.append(((p, r), f"step {step_used} is not a multiple of upstream {step}", where))
        if len(vs) > UI_MAX_CHOICES:
            bad.append(((p, r), f"{len(vs)} values > UI_MAX_CHOICES", where))
    ck(not bad, "every stepper enumerates its upstream min..max in a multiple of the step",
       str(bad[:3]))
    ck(model["values"].get((10, 0)) == [LITERALS[(10, 0)]],
       "About's one-value row carries pages.c:265's literal", str(model["values"].get((10, 0))))

    # --- the language pack can translate every string, including group and sub-page titles
    ens = set(EN.read_text(encoding="utf-8").splitlines())
    zht = ZH.read_text(encoding="utf-8")
    strings = set()
    for p in range(NPAGES):
        strings.add(TITLES[p])
        strings.update(LABELS[p])
    for glist in GROUPS.values():
        strings.update(title for (title, _rows) in glist)
    bad = []
    for s in sorted(strings):
        if s not in ens:
            bad.append((s, "not an en.txt line"))
        elif re.search(r"(?m)^" + re.escape(s) + r"\n= .+$", zht) is None:
            bad.append((s, "no zh.txt translation"))
    ck(not bad, "every title / label / group / sub-page title is en.txt + has a zh.txt entry",
       str(bad[:4]))


def fmt_step(v: int, lo: int, hi: int, unit: str) -> str:
    s = ("+" if lo < 0 and v > 0 else "") + str(v)
    return s + unit


# --------------------------------------------------------------------------- V2..V6 (payload)
def dyn(args) -> None:
    sys.path.insert(0, str(HERE.parent / "novanav"))
    sys.path.insert(0, str(HERE.parent / "nova_ui"))
    import test_novanav_keys as T
    import test_navv4_reloc

    payload = Path(args.bin).read_bytes()
    if payload[:4] != b"GXLD":
        raise SystemExit("not a GXLD payload: " + args.bin)
    T.SYMS = T.load_syms(Path(args.readelf))
    for need in ("ui_page", "ui_sub", "ui_nav_sel", "nav_edits"):
        if need not in T.SYMS:
            raise SystemExit(f"symbol {need} missing from {args.readelf}")

    STRIDE, UI_W, SCR_H = 5120, 864, 480
    FRAME = UI_W * SCR_H * 4
    M_LEFT, M_RIGHT = 0x40, 0x20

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
        m.wrapper()                    # flush the repaint a focus move schedules

    def frame(m):
        raw = m.rd(T.H.FB_A, STRIDE * SCR_H)
        return b"".join(raw[y * STRIDE:y * STRIDE + UI_W * 4] for y in range(SCR_H))

    def page_of(m):
        return struct.unpack("<I", m.rd(T.SYMS["ui_page"][0], 4))[0]

    def sub_of(m):
        return struct.unpack("<I", m.rd(T.SYMS["ui_sub"][0], 4))[0]

    def sel_of(m):
        return struct.unpack("<I", m.rd(T.SYMS["ui_nav_sel"][0], 4))[0]

    def edits_of(m):
        return struct.unpack("<i", m.rd(T.SYMS["nav_edits"][0], 4))[0]

    def val_of(m, page: int, row: int) -> int:
        base = T.SYMS["ui_val_other"][0]
        return struct.unpack("<i", m.rd(base + (page * UI_MAX_ROWS + row) * 4, 4))[0]

    def diff_count(a: bytes, b: bytes) -> int:
        wa, wb = array.array("I"), array.array("I")
        wa.frombytes(a)
        wb.frombytes(b)
        return sum(1 for i in range(min(len(wa), len(wb))) if wa[i] != wb[i])

    def cfg(held=400, l1=4):
        return T.keyed_cfg(FRAMES=held, HOLD=60000, PAGE=l1,
                           KEY_PREV="0x%X" % M_LEFT, KEY_NEXT="0x%X" % M_RIGHT)

    def to_sub(m, k):
        press(m, T.M_SET)              # L1 -> L2 (the five sub-page titles)
        for _ in range(k):
            press(m, T.M_DOWN)

    # ---------------------------------------------------------------- V2 reachable
    print("V2: the Colour group is reachable by keys; L2 walks its five sub-pages and clamps")
    m = machine(cfg())
    ck(page_of(m) == 11 and sub_of(m) == 0, "PAGE=4 opens Colour (11), sub 0",
       f"{page_of(m)}/{sub_of(m)}")
    press(m, T.M_SET)                  # L2: the frame below belongs to the same focus column
    got = [frame(m)]
    for k in range(1, len(SUBS)):
        press(m, T.M_DOWN)
        ck(page_of(m) == 11, "page= stays 11 while the sub-page changes", str(page_of(m)))
        ck(sub_of(m) == k, f"L2 DOWN selects sub {k} ({TITLES[SUBS[k]]})", str(sub_of(m)))
        got.append(frame(m))
    ck(len(set(got)) == len(got), "all five sub-pages draw different pictures")
    press(m, T.M_DOWN)
    ck(sub_of(m) == 4, "L2 DOWN clamps at sub 4 (Hue per colour)", str(sub_of(m)))
    for _ in range(4):
        press(m, T.M_UP)
    ck(sub_of(m) == 0, "four UPs return to sub 0 (Overlays)", str(sub_of(m)))

    # ---------------------------------------------------------------- V3 stable
    print("V3: forward 0..4 and back 4..0 draw the same pictures")
    m = machine(cfg(held=800))
    press(m, T.M_SET)
    fwd = [frame(m)]
    for _ in range(4):
        press(m, T.M_DOWN)
        fwd.append(frame(m))
    for p in range(4, 0, -1):
        press(m, T.M_UP)
        ck(sub_of(m) == p - 1, f"back on sub {p - 1}", str(sub_of(m)))
        ck(frame(m) == fwd[p - 1], f"sub {p - 1} == its forward frame")
    ck(frame(m) == fwd[0], "the round trip returns byte-identically to Overlays")

    # ---------------------------------------------------------------- V4 lists clamp/scroll
    print("V4: a child's list clamps at its last row; the 8-row Mix scrolls once")
    m = machine(cfg(held=1200))
    to_sub(m, 1)                       # Looks
    press(m, T.M_SET)                  # list
    ck(sub_of(m) == 1 and sel_of(m) == 0, "Looks: sub 1, row 0", f"{sub_of(m)}/{sel_of(m)}")
    for want in range(1, 6):
        press(m, T.M_DOWN)
        ck(sel_of(m) == want, f"Looks DOWN reaches row {want}", str(sel_of(m)))
    before = frame(m)
    press(m, T.M_DOWN)
    ck(sel_of(m) == 5 and frame(m) == before, "Looks row 5 clamps and repaints nothing")

    m = machine(cfg(held=1600))
    to_sub(m, 3)                       # Mix, 8 rows
    press(m, T.M_SET)                  # list
    for want in range(1, 8):
        press(m, T.M_DOWN)
        ck(sel_of(m) == want, f"Mix DOWN reaches row {want}", str(sel_of(m)))
    press(m, T.M_BACK)                 # release
    ck(T.kv(m.log(), "scrolls") == "1", "the 7-row window scrolled exactly once",
       T.kv(m.log(), "scrolls"))
    ck(T.kv(m.log(), "page") == "11" and T.kv(m.log(), "rows") == "8",
       "the log still names the group page and the child's 8 rows",
       f"{T.kv(m.log(), 'page')}/{T.kv(m.log(), 'rows')}")

    # ---------------------------------------------------------------- V5 activate
    print("V5: SET activates a child row at once; AF/AE steps it back")
    m = machine(cfg(held=800))
    to_sub(m, 1)                       # Looks / Strength: 0%, 10%, ... 100%
    press(m, T.M_SET)                  # list
    before = frame(m)
    press(m, T.M_SET)                  # activate +1: 0% -> 10%
    ck(edits_of(m) == 1, "one activation counted", str(edits_of(m)))
    after = frame(m)
    ck(after != before, "the value change repainted the page")
    press(m, T.M_AFAE)                # AF/AE: step back
    ck(edits_of(m) == 2, "AF/AE counts a second step", str(edits_of(m)))
    ck(val_of(m, 5, 0) == 0, "Looks / Strength is back to value 0", str(val_of(m, 5, 0)))
    n = diff_count(before, frame(m))
    ck(n <= 64, "the repaint differs only in the value text's antialiasing (<= 64 px)", str(n))

    # ---------------------------------------------------------------- V6 one-value row
    print("V6: About's one-value row is inert")
    m = machine(cfg(held=400, l1=6))   # About is rail position 6
    ck(page_of(m) == 10, "PAGE=6 opens About (data page 10)", str(page_of(m)))
    press(m, T.M_SET)                  # L1 -> L2 (Info)
    press(m, T.M_SET)                  # L2 -> list
    f = frame(m)
    press(m, T.M_SET)                  # activate: n <= 1 -> nothing
    ck(edits_of(m) == 0, "no activation counted", str(edits_of(m)))
    ck(frame(m) == f, "and nothing repainted")
    press(m, T.M_BACK)
    ck(T.kv(m.log(), "page") == "10", "the release log is page 10 (About)",
       T.kv(m.log(), "page"))


# --------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=str(HERE / "out" / "navv4.bin"))
    ap.add_argument("--readelf", default=str(HERE / "out" / "navanav.readelf.txt"))
    ap.add_argument("--pack", default=str(HERE / "out" / "NOVALANG.BIN"),
                    help="accepted for build-script compatibility; the pack's translations are "
                         "checked statically in V1 and its pixels in test_navv4_pages.py P6")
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
