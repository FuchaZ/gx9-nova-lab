#!/usr/bin/env python3
"""check_navv4.py -- static red-line check for the GX9 navv4 payload (out/GX9LDR_NAVV4.BIN).

Checker provenance: this is port/gx9/navv3/check_navanav.py, group for group, because navv4 IS navv3
plus documented changes (page keys as focus moves; first-load store semantics; menu content: pages
4 Video and 5 Overlays; navv8: L2 row groups + the Luminol activate model).  The card ABI, the
loadability rules, the renderer, the fonts, the hook contract, the stub, the B.W, the address
policy, the Thumb bits, the red lines and the stack budget are the same facts and are re-derived
from the artefact.

What is different, and why (navv4):
  * group 6  also requires the pages' titles and row labels to be in the image,
             and it checks the CJK side: every one of them has an exact English key in
             port/gx9/cjk/lang/en.txt and a translation in zh.txt (appended, not stale).
  * group 15 the provenance is navv3 + v4-edits.patch:
                navv3/navanav.c    --v4-edits.patch--> navv4/navanav.c
                navv3/ui.c         --v4-edits.patch--> navv4/ui.c
                navv3/ui.h         --v4-edits.patch--> navv4/ui.h
                navlib/nav_pages.c --v4-edits.patch--> navv4/nav_pages_v4.c
                navlib/nav_pages.h --v4-edits.patch--> navv4/nav_pages_v4.h
             Each hop is "base + patch == target" byte for byte and the hunk count per file is
             pinned (regenerate with make_v4_patch.py and update the pins when they move).
             nav_store_v4.c is a wrapper that INCLUDES navlib/nav_store.c verbatim (its
             sha256 is pinned); it must not grow a second copy of the file writer.
  * group 17 also requires the activate-model log tokens (val=/edits=/dirty=), so the card log can
             show what SET did and whether an unsaved change is pending.

usage: python port/gx9/navv4/check_navv4.py --elf ... --bin ... --disasm ... [--su ...]
exit 0 = every check passed. Any FAIL is fatal: do not copy the BIN to a card.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "nova_min"))          # check_min: ELF reader + scans
sys.path.insert(0, str(HERE.parent / "nova_ui"))           # check_ui.scan_constants (function-aware)
import check_min                                            # noqa: E402
import check_ui                                             # noqa: E402

LMA_BASE = 0x00A13000          # loader read address (GXLD + .boot + body LMA image)
VMA_BASE = 0x04759000          # body VMA (navv35: 0x04758000..0x047F0000 window; 0x04758000..9000 kept for DIAG)
PAYLOAD_BASE = VMA_BASE        # legacy alias: the VMA-side checks below use this
SLOT_END = 0x047F0000          # plugin window end (= postboot1 base)
HOLE_END = 0x047F0000          # kept for the info line; same bound
MAX_FILE = 0x100000

# --- the hook contract (reports/swap-hook-constants.md 1.1/1.2/1.3, sites.h) ---
FUNNEL = 0x0480A442
FUNNEL_ORIG = 0xB5704A40
FUNNEL_LIT_ADDR = 0x0480A544
FUNNEL_LIT_VALUE = 0x07DF5BFC
FUNNEL_CONT = 0x0480A446
STUB_SLOT = 0x03E9F098
STUB_SLOT_LEN = 104
LOADER_SLOT_W0 = 0xB088B57F
FB_A = 0x09DB0800
FB_B = 0x09A2C800
EGL_WAIT = 0x047F83AE
EGL_WAIT_ODD = EGL_WAIT | 1
CHK_INDEXWRITE, CHK_INDEXWRITE2 = 0x047F420A, 0xB538

# --- ARM-mode cache routines stay EVEN (they are not Thumb functions) ---
DC_CLEAN, DC_CLEAN_INV, IC_INVAL = 0x0432688C, 0x04326778, 0x043269A0

# --- stub blob layout (stub.S) ---
STUB_OFF_HOOK, STUB_OFF_SITE, STUB_OFF_CONT, STUB_LEN = 0x24, 0x28, 0x2C, 48

# --- upstream hashes recorded before this task (must not change) ---
GFX_C_SHA = "2456996961ad2f01d7a3b9b9d5dfbc007cc7aa81be046be5a4bb26b73a86b180"
ASSETS_C_SHA = "71a41f48c6fea5d90ac613aa77deb4b2a6c7798bd7f462d27820eecf287b5de7"
ASSET_BLOB_BYTES = 134272

NEEDED_GFX = ["g_band", "g_fill", "g_rrect", "g_rframe", "g_textb", "g_textb_r",
              "g_textb_fit", "g_text_w", "g_present", "g_band_hash", "g_text_cut"]
NEEDED_FONTS = ["F_XS", "F_SM", "F_ROW", "F_MDB", "F_LG", "asset_blob"]
GLYPH_TABLES = ["F_ROW_g", "F_MDB_g", "F_LG_g", "F_XS_g", "F_SM_g"]

PAGE_STRINGS = [b"Interface", b"Language", b"Menu style", b"S9 menu guide line",
                b"Accent colour", b"English", b"Lumix S9", b"Lumix yellow", b"Leica red", b"Teal", b"Mono",
                b"Soft keys at the bottom of the S9 menu",
                b"NOVA", b"21:07", b"Select", b"Move", b"Enter", b"Change", b"Fn2", b"DISP"]

# --- GX80 v1.2 values that must never be baked in (check_ui.py / nova-display-port.md 2) ---
GX80_FORBIDDEN = [0x0564CD00, 0x059D0D00, 0x03DC3058, 0x03DC3090, 0x03C0543C, 0x01D93640,
                  0x01D6DBD4, 0x01D761DC, 0x00964408, 0x03C05BF0]
RED_ADDR = 0x40000000
FLASH_LO, FLASH_HI = 0x40000000, 0x47100000

PROBE_SITES = {
    0x0480A442: "swap funnel", 0x0406C368: "visibility applier call site",
    0x0407F9AA: "visibility applier body", 0x0406C278: "lock13 acquire",
    0x0406C6D6: "lock13 release", 0x047F83AE: "egl_wait_client",
    0x0405F850: "plane_set_source", 0x0432688C: "dcache_clean",
    0x03F6D5B4: "UI task recv site",
}
PLANE_TAB = 0x05F8D890
PLANE_FIELDS = [PLANE_TAB + o for o in (0x04, 0x08, 0x0C, 0x14, 0x18, 0x1C)]
SCR_LCD = 0x07F98248
SCR_REC = SCR_LCD + 0x2C
DATA_READS = [PLANE_TAB, SCR_LCD, SCR_REC] + PLANE_FIELDS
# navv24 GAPISURF: the three runtime slots the static analysis could not produce
# (OpenVG-可行性 §Q4: EGL thread state / VG global struct / VG error code).
# Evidence grade C -- they are ONLY read (never written), and every dereference is
# range-checked first, so their whole purpose is to find out whether they hold anything.
DATA_READS += [0x07E67774, 0x07E5BEE0, 0x07E5FB34]

CARD_STRINGS = [b"a:\\NOVAHOLD.CFG", b"a:\\NOVAHOLD.LOG", b"a:\\HOOKDRAW.CFG",
                b"a:\\GX9LDR.BIN"]   # navv29: the trailer re-read path
VERDICT_STRINGS = [b"NOVANAV", b"HOOKED-THEN-RELEASED", b"PROBEONLY", b"REFUSE", b"QUIET-READY"]

# --- the interaction layer (novanav): its CFG key names, its log tokens, its interface symbols ---
KEY_WORD = 0x062191A8          # the measured key-scan word (2026-12-07, eight hardware dumps)
KEY_CFG_STRINGS = [b"KEYADDR", b"KEY_UP", b"KEY_DOWN", b"KEY_SET", b"KEY_BACK", b"KEY_AFAE", b"SEL",
                   b"VAL0", b"VAL1", b"VAL2", b"VAL3",           # the last four: navanav EDIT
                   b"QUIET",                                    # navv9: silent load + AF/AE summon
                   b"AFLHOLD",                                  # navv10: the hold threshold (ms)
                   b"MAGENTA"]                                  # navv10: the compose diagnostic
# m_* are the MASKS: "back=" already means the back BUFFER on the rec= line, so the masks are
# prefixed -- a log reader must never confuse the two.
NAV_LOG_STRINGS = [b"keyaddr=0x", b"keybad=", b"keys=", b"sel=", b"fullsel=", b"keyreads=",
                   b"redraws=", b"navbands=", b"m_up=0x", b"m_down=0x", b"m_set=0x", b"m_back=0x",
                   b"m_afae=0x",
                   # navv8 activate: the value index, how many activations were applied, and the
                   # unsaved-change state the header LED shows
                   b"val=", b"edits=", b"dirty=", b"fullval=",
                   # navv9: the trigger -- 1 = silent load, 2 = QUIET asked but ignored
                   b"quiet=",
                   # navv10: which screen record matched (LCD vs TV), the longest AFL hold seen,
                   # and the boot breadcrumb
                   b"scr=0x", b"when=boot",
                   # navv26: the loader's re-entry evidence (previous power-on's entry count,
                   # cumulative 0x0407D030 hits)
                   b"bprev=", b"btries=",
                   # navv27 diagnosis: which status alias arrived
                   b"when=boot-lo", b"when=boot-hi", b"when=boot-other",
                   # navv28: a payload_verify refusal names its verdict / read length / size word
                   b"when=badseal",
                   # navv30: loader_disarm() result (0 not tried / 1 restored+read back / 2 read-back
                   # failed / 3 already stock / 4 word not ours)
                   b"ldrdis="]
NAV_SYMBOLS = ["ui_draw_row", "ui_row_box", "ui_set_selected_row", "ui_nav_sel", "ui_row_count",
               "ui_selected_row", "ui_row_neighbor"]
# navv8 (Luminol confirm model): the value interface, the live counters and the four values
EDIT_SYMBOLS = ["ui_value_count", "ui_value_get", "ui_value_set", "ui_set_dirty", "ui_dirty"]
EDIT_STATE = ["nav_edits", "nav_fullval"]
EDIT_VALUES = ["v_lang", "v_style", "v_guide", "v_accent"]
EDIT_DEFAULTS = [0, 0, 1, 0]           # ui.c:61 / pages.c:227-233: Chinese, NOVA, ON, Lumix yellow
VARIANTS = [b"NOVANAV-ACTIVATE"]

# --- navv3 A: the page model (port/gx9/navlib/nav_pages.c:151-165) ---------------------------
PAGE_SYMBOLS = ["ui_init", "ui_page_count", "ui_page_index", "ui_page_next", "ui_page_prev",
                "ui_set_page", "ui_accent_index"]
# the eight calls ui.c actually drives the model with (nav_page_get / nav_page_value_index are
# additive helpers that --gc-sections drops because nothing needs them -- requiring a symbol that is
# correctly unreferenced would be a check on the linker, not on the payload)
NAV_PAGE_SYMBOLS = ["nav_page_count", "nav_page_title", "nav_page_rows", "nav_page_row_label",
                    "nav_page_row_choices", "nav_page_row_value", "nav_page_row_help",
                    "nav_page_row_current"]
PAGE_CFG_STRINGS = [b"KEY_PREV", b"KEY_NEXT", b"PAGE"]
PAGE_LOG_STRINGS = [b"page=", b"pages=", b"pagesw=", b"subsw=", b"fullpage=",
                    b"scrolls=", b"m_prev=0x", b"m_next=0x"]
# pages 1..5: titles (nav_pages_v4.c) and row labels.  Every one of them lives in nav_pages_v4.c
# only, so finding them in the image proves the model is linked, not copied.
# GX9 trim (2026-12-09): the camera rows the GX9 already has (Aspect/Picture Quality/i.Dynamic/
# Long Shtr NR, the whole Exposure and Focus pages) are no longer in the model, so they cannot be
# in the image either.  Image Quality's Texture row and the page title remain.
PAGE_STRINGS_V3 = [b"Image Quality", b"Texture (video / live)"]
PAGE_STRINGS_V4 = [b"Video", b"Overlays",
                   b"Remove 29:59 limit", b"Hidden quality", b"4K bitrate (experimental)",
                   b"Open gate", b"4K 24p", b"Ultraviolet", b"Synchro Scan",
                   b"Auto level control off", b"Outside the frame", b"Safe area"]
# the CJK keys that must carry a translation for the new pages (the exact en.txt lines)
CJK_KEYS_V4 = [b"Video", b"Overlays", b"Remove 29:59 limit", b"Hidden quality",
               b"4K bitrate (experimental)", b"Open gate", b"4K 24p", b"Ultraviolet",
               b"Synchro Scan", b"Auto level control off", b"Frame guide", b"Outside the frame",
               b"Safe area"]
# navv5: pages 6..11 Looks / Tone tuner / Colour mixer / Hue per colour / Tools / About.  Again
# only nav_pages_v4.c can put these in the image (pages.c is never compiled into the payload).
# The last four entries are VALUE strings of the IT_INT rows carried as step lists, and the About
# row's literal -- they prove the steppers and the one About text are linked, not just documented.
PAGE_STRINGS_V5 = [b"Looks", b"Tone tuner", b"Colour mixer", b"Hue per colour", b"Tools", b"About",
                   b"Colour",
                   b"Strength", b"Film WB", b"WB warmth", b"WB tint", b"Look colour",
                   b"Apply instantly", b"Contrast", b"Shadows", b"Highlights", b"Midtones",
                   b"Black level", b"White level", b"Reds", b"Oranges / skin", b"Yellows",
                   b"Greens", b"Cyans", b"Blues", b"Violets", b"Magentas", b"USB webcam",
                   b"Webcam: camera HUD (experimental)", b"Firmware",
                   b"+100%", b"+24", b"1.2 + loader v6", b"0%"]
# navv6: the LUT page's own text.  Only the page title, the row label and its help are literals in
# nav_pages_v4.c -- the 15 record names come from a:\NOVALUTS.BIN at run time, so they must NOT be
# asserted here (a build without the card file would fail a test the payload is right to pass).
PAGE_STRINGS_V6 = [b"LUT", b"Live LUT",
                   b"3D LUT in the camera's own colour stage; SET applies it live"]
# navv8: the L2 row-group titles (the real second level of every ordinary page) and the dynamic
# hint words (the SET hint is "Enter" on the rails, "Change" in the list).
PAGE_STRINGS_V8 = [b"General", b"Language & menu", b"Display", b"Recording", b"Quality",
                   b"Sensor", b"Effects", b"Webcam", b"Info", b"Move", b"Enter"]
CJK_KEYS_V8 = PAGE_STRINGS_V8
CJK_KEYS_V5 = [b"Looks", b"Tone tuner", b"Colour mixer", b"Hue per colour", b"Tools", b"About",
               b"Colour",
               b"Cinelike D / V in Photo Style", b"L.Monochrome D in Photo Style", b"Strength",
               b"Film WB", b"WB warmth", b"WB tint", b"Look colour", b"Apply instantly",
               b"Contrast", b"Shadows", b"Highlights", b"Midtones", b"Black level", b"White level",
               b"Reds", b"Oranges / skin", b"Yellows", b"Greens", b"Cyans", b"Blues", b"Violets",
               b"Magentas", b"USB webcam", b"Webcam: camera HUD (experimental)", b"Firmware"]
# navv4's new store wrapper must include the base module, not fork it.  This is the sha256 of
# port/gx9/navlib/nav_store.c, i.e. the exact bytes nav_store_v4.c pulls in.
NAV_STORE_C_SHA = "2cbcd337c09d10ac869c9f2cac5efcaf505f21af7860e37ac3a7981336d56f4c"
# pages.c:254-255 acc[] = {RGB(255,196,0), RGB(226,36,44), RGB(40,200,190), RGB(236,236,240)};
# RGB() adds alpha 0xFF, i.e. 0xAARRGGBB: these four words must be in the .data image.
ACCENT_WORDS = [0xFFFFC400, 0xFFE2242C, 0xFF28C8BE, 0xFFECECF0]

# --- navv4 OSDOFF: the camera OSD-plane switch -----------------------------------------------
# 0x0407F9AA is the visibility applier, 0x0406C2B2 the firmware builder that hands it the 11-word
# record, 0x05EE5DE4+0x1CC the shadow word whose bit0 is the OSD plane enable.  The 28-byte
# trampoline lives at 0x03E9F0C8, right after NOVAHOLD's 48-byte swap stub.
OSD_APPLIER = 0x0407F9AA
OSD_APPLIER_ORIG = 0xB0CEB510
OSD_BUILDER = 0x0406C2B2
OSD_SHADOW = 0x05EE5DE4
OSD_STUBV = 0x03E9F0C8
OSD_STUBV_LEN = 28
OSD_STUBV_HOOK = 0x18
OSD_CFG_STRINGS = [b"OSDOFF"]
OSD_LOG_STRINGS = [b"osdreq=", b"osdoff=", b"osdarm=", b"osdst=", b"osd0=0x"]
OSD_SYMBOLS = ["osd_off_install", "osd_off_disarm", "osd_vis_filter", "osd_off_shadow",
               "osd_off_armed", "osd_off_slot_matches"]

# --- stack budget ---
STACK_MAX_FN = 256
STACK_MAX_CHAIN = 512
STACK_MAX_RERENDER = 1024
STACK_MAX_NAV = 1024
STACK_MAX_ACTIVATE = 1024
STACK_MAX_PAGE = 1024
CHAIN = ["hook_swap", "rec_find", "rec_load"]
CHAIN2 = ["hook_swap", "log_final", "log_emit", "p_file_write"]
CHAIN3 = ["hook_swap", "sample_buffer", "hash_buffer"]
CHAIN4 = ["hook_swap", "unhook"]
# RERENDER=N paints a full page INSIDE the hook: the renderer call chain is the price
RERENDER_CHAIN = ["hook_swap", "compose", "scene", "ui_draw_page", "preview", "wrap_c",
                  "g_textb_cfit", "glyph_draw", "g_fill"]
# a KEY press draws two rows inside the hook: the same renderer, one row at a time, no preview card
NAV_CHAIN = ["hook_swap", "nav_key", "nav_move", "nav_redraw_rows", "ui_draw_row", "row",
             "g_textb_r", "glyph_draw", "g_fill"]
# an activation (SET in the list) draws the row it changed inside the hook -- same renderer path
ACTIVATE_CHAIN = ["hook_swap", "nav_key", "nav_activate", "nav_redraw_rows", "ui_draw_row", "row",
                  "g_textb_r", "glyph_draw", "g_fill"]
# a page flip (KEY_PREV/KEY_NEXT) composes the WHOLE page inside the hook; the deepest renderer
# path is the same wrap_c chain the RERENDER path already budgets, plus ui_page_next
PAGE_CHAIN = ["hook_swap", "nav_key", "nav_page_step", "ui_page_next", "ui_set_page", "page_build"]
# OSDOFF's release path replays the saved record and restores the applier INSIDE the swap hook
OSD_CHAIN = ["hook_swap", "osd_off_disarm"]
# 2026-12-13: the first exchange of a LATER boot, when the previous flight was still installed.
# Bytes only -- but it still runs on the display task's stack, so its frame is budgeted too.
STALE_CHAIN = ["hook_swap", "leftover_recover", "osd_off_recover", "restore_site"]

PLATFORM_USED = ["p_peek32", "p_peek16", "p_peek8", "p_poke8", "p_ticks",
                 "p_file_read", "p_file_write"]

CHECKS = 0
FAILS = 0


def ck(ok, what, detail=""):
    global CHECKS, FAILS
    CHECKS += 1
    if not ok:
        FAILS += 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}" + (f"  ({detail})" if detail else ""))
    return ok


def group(title):
    print(f"\n{title}")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_su(path: Path) -> dict:
    out = {}
    if not path or not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        c = line.split("\t")
        if len(c) < 2:
            continue
        fn = c[0].split(":")[-1]
        try:
            out[fn] = int(c[1])
        except ValueError:
            continue
    return out


def patch_files(text: str):
    """{target_path: [(old_start_line, [(tag, line), ...]), ...]} out of a multi-file unified diff.

    The target path is the `+++` line (git-style prefixes allowed).  Hunks are consumed by the
    line counts the @@ header declares, so a removed source line that happens to start with "---"
    cannot be mistaken for the next file's header (and vice versa).  navv3's v3-edits.patch touches
    three files, so the v2 single-file `patch_hunks()` below is kept for the older hops."""
    files: dict[str, list] = {}
    cur = None
    target = None
    for line in text.split("\n"):
        if line.startswith("--- ") and cur is None:
            continue                                  # old-file header: the target comes on +++
        if line.startswith("+++ "):
            target = line[4:].strip().split("\t")[0].strip()
            files.setdefault(target, [])
            cur = None
            continue
        if line.startswith("@@"):
            if target is None:
                raise ValueError("hunk before any +++ header: " + line)
            m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            if not m:
                raise ValueError("bad hunk header: " + line)
            cur = [int(m.group(1)), [],
                   int(m.group(2)) if m.group(2) is not None else 1,
                   int(m.group(4)) if m.group(4) is not None else 1]
            files[target].append(cur)
            continue
        if cur is None:
            continue
        if line[:1] in (" ", "-", "+"):
            cur[1].append((line[0], line[1:]))
            if line[0] in (" ", "-"):
                cur[2] -= 1
            if line[0] in (" ", "+"):
                cur[3] -= 1
            if cur[2] <= 0 and cur[3] <= 0:
                cur = None
    return {k: [(h[0], h[1]) for h in v] for k, v in files.items()}


def patch_hunks(text: str):
    """[(old_start_line, [(tag, line), ...]), ...] out of a single-file unified diff."""
    hunks = []
    cur = None
    for line in text.split("\n"):
        if line.startswith("@@"):
            m = re.match(r"^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@", line)
            if not m:
                raise ValueError("bad hunk header: " + line)
            cur = (int(m.group(1)), [])
            hunks.append(cur)
        elif cur is not None and line[:1] in (" ", "-", "+"):
            cur[1].append((line[0], line[1:]))
    return hunks


def apply_hunks(base: str, hunks) -> str:
    """Apply the hunks to `base`; every context/removal line must match exactly (no fuzz).

    Hunks are applied back to front so the original 1-based line numbers stay valid."""
    out = base.split("\n")
    for start_line, lines in sorted(hunks, key=lambda h: -h[0]):
        start = start_line - 1
        i = start
        for tag, txt in lines:
            if tag in (" ", "-"):
                got = out[i] if i < len(out) else "<eof>"
                if got != txt:
                    raise ValueError(f"line {i + 1}: {got!r} != {txt!r}")
                i += 1
        new = [txt for tag, txt in lines if tag in (" ", "+")]
        out[start:i] = new
    return "\n".join(out)


def first_line_diff(a: str, b: str) -> str:
    if a == b:
        return "identical"
    al, bl = a.split("\n"), b.split("\n")
    for i in range(min(len(al), len(bl))):
        if al[i] != bl[i]:
            return f"first difference at line {i + 1}: {al[i][:70]!r} != {bl[i][:70]!r}"
    return f"line count differs: {len(al)} vs {len(bl)}"


def sym_bytes(elf, sym: dict, n: int):
    """the n initial bytes of a symbol (its section's file content at the symbol's address).

    A .bss object (SHT_NOBITS) has no file image: its initial value IS zero, which is what the
    loader writes, so those n bytes are reported as zeros."""
    for sec in elf.secs:
        if sec["addr"] and sec["addr"] <= sym["value"] < sec["addr"] + sec["size"]:
            if sec["type"] == 8:                     # SHT_NOBITS (.bss)
                return b"\0" * n
            off = sec["offset"] + (sym["value"] - sec["addr"])
            return elf.b[off:off + n]
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", required=True)
    ap.add_argument("--bin", required=True)
    ap.add_argument("--disasm", required=True)
    ap.add_argument("--su", default=str(HERE / "out" / "navanav.su"))
    ap.add_argument("--su-gfx", default=str(HERE / "out" / "gfx.su"))
    ap.add_argument("--su-ui", default=str(HERE / "out" / "ui.su"))
    ap.add_argument("--su-plat", default=str(HERE / "out" / "plat_gx9.su"))
    ap.add_argument("--su-pages", default=str(HERE / "out" / "nav_pages_v4.su"))
    ap.add_argument("--su-osd", default=str(HERE / "out" / "osd_off.su"))
    ap.add_argument("--sdk", default=str(ROOT / "port" / "gx9" / "sdk" / "gx9.h"))
    ap.add_argument("--addrmap", default=str(ROOT / "out" / "gx9_port" / "gx9_addrmap_final.tsv"))
    args = ap.parse_args()

    elf = check_min.Elf(Path(args.elf))
    raw = Path(args.bin).read_bytes()
    disasm = Path(args.disasm).read_text(encoding="utf-8", errors="replace")
    syms = elf.symbols
    words = {struct.unpack_from("<I", raw, o)[0] for o in range(0, len(raw) - 3, 4)}

    # ---- 1. card ABI ------------------------------------------------------
    group("1. card ABI (GXLD header, entry, slot bounds)")
    ck(raw[:4] == b"GXLD", "magic is GXLD", repr(raw[:4]))
    size_word = struct.unpack_from("<I", raw, 4)[0]
    ck(size_word == len(raw), "size word == file size", f"0x{size_word:X} vs 0x{len(raw):X}")
    ck(len(raw) <= MAX_FILE, "file <= 1 MiB (loader read limit)", f"{len(raw)} B")
    ck(elf.entry == VMA_BASE + 1, "ELF entry == body VMA with Thumb bit", f"0x{elf.entry:08X}")
    ck("entry" in syms and (syms["entry"]["value"] & ~1) == VMA_BASE,
       "symbol entry == body VMA", hex(syms.get("entry", {}).get("value", 0)))
    end = syms.get("_end", {}).get("value")
    ck(end is not None and end <= SLOT_END, "_end <= plugin window end 0x047F0000", hex(end or 0))
    ck(syms.get("__body_lma", {}).get("value", 0) > LMA_BASE + 8
       and syms.get("__body_lma", {}).get("value", 0) < LMA_BASE + 0x200,
       "__body_lma follows .boot (LMA_BASE + 8 + boot size)",
       hex(syms.get("__body_lma", {}).get("value", 0)))
    ck(syms.get("__body_vma", {}).get("value") == VMA_BASE,
       "__body_vma == body VMA (0x04759000)", hex(syms.get("__body_vma", {}).get("value", 0)))
    lma_end = max(p["paddr"] + p["filesz"] for p in check_ui.phdrs(elf) if p["filesz"])
    ck(size_word == lma_end - LMA_BASE, "size word == LMA extent of the loaded image",
       f"0x{size_word:X}")

    # ---- 2. loadability ---------------------------------------------------
    group("2. loadability (no relocations, .data image, .got self-contained)")
    ck(not [s for s in elf.secs if s["type"] in (4, 9)], "no relocation sections")
    undef = [n for n, v in syms.items() if v["shndx"] == 0 and v["type"] in (1, 2)]
    ck(not undef, "no undefined symbols in the image", ", ".join(undef[:6]))
    ds, de, dl = (syms.get("__data_start", {}).get("value"), syms.get("__data_end", {}).get("value"),
                  syms.get("__data_load", {}).get("value"))
    ck(None not in (ds, de, dl), "__data_start/__data_end/__data_load defined")
    if None not in (ds, de, dl):
        n = de - ds
        body = raw[dl - LMA_BASE:dl - LMA_BASE + n]
        sec = next((x for x in elf.secs if elf.sec_name(x) == ".data"), None)
        content = elf.b[sec["offset"]:sec["offset"] + sec["size"]][:n] if sec else None
        ck(n > 0 and body == content, ".data loaded bytes equal the section content", f"{n} B")
        ck(ds >= VMA_BASE + len(raw) or ds + n <= VMA_BASE + len(raw),
           ".data VMA does not overlap the loaded text image", f"VMA 0x{ds:X}")
        # LMA != VMA is visible in the program headers: text and .data both differ; .boot is
        # LMA == VMA (it runs at 0x00A13008 before the copy).
        ph = check_ui.phdrs(elf)
        diff = [p for p in ph if p.get("type") == 1 and p["filesz"] and p["paddr"] != p["vaddr"]]
        ck(len(diff) == 2 and diff[0]["vaddr"] == VMA_BASE and diff[1]["vaddr"] == ds,
           "text and .data are the LOAD segments with LMA != VMA (boot is LMA==VMA)",
           ",".join(f"0x{p['vaddr']:X}<-0x{p['paddr']:X}" for p in diff))
        got_ok, got_detail = True, "no .got"
        got = next((x for x in elf.secs if elf.sec_name(x) == ".got"), None)
        if got is not None:
            got_words = [struct.unpack_from("<I", elf.b, got["offset"] + o)[0]
                         for o in range(0, got["size"] - 3, 4)]
            outside = [w for w in got_words if w != 0 and not (PAYLOAD_BASE <= (w & ~1) < SLOT_END)]
            got_ok = not outside
            got_detail = f"{len(got_words)} words, off-image {len(outside)}"
        ck(got_ok, "every .got word points inside this payload (no firmware pointer via GOT)",
           got_detail)

    # ---- 3. the renderer --------------------------------------------------
    group("3. upstream NOVA renderer (repo/developer/src/gfx.c, unchanged)")
    for s in NEEDED_GFX:
        ck(s in syms, f"symbol {s} present")
    for s in ("g_textb", "g_text_w", "g_rrect", "g_present", "g_band", "g_band_hash"):
        ck(syms.get(s, {}).get("size", 0) > 0, f"{s} has a body", syms.get(s, {}).get("size"))
    ck(sha256(ROOT / "repo" / "developer" / "src" / "gfx.c") == GFX_C_SHA,
       "gfx.c sha256 == the recorded upstream hash")

    # ---- 4. the fonts -----------------------------------------------------
    group("4. upstream fonts and glyph blob (repo/developer/src/assets.c, unchanged)")
    for s in NEEDED_FONTS:
        ck(s in syms and syms[s]["size"] > 0, f"{s} present and non-empty", syms.get(s, {}).get("size"))
    ck(syms.get("asset_blob", {}).get("size") == ASSET_BLOB_BYTES,
       f"asset_blob is exactly {ASSET_BLOB_BYTES} B", str(syms.get("asset_blob", {}).get("size")))
    for s in GLYPH_TABLES:
        ck(s in syms, f"glyph table {s} present")
    ck(sha256(ROOT / "repo" / "developer" / "src" / "assets.c") == ASSETS_C_SHA,
       "assets.c sha256 == the recorded upstream hash")

    # ---- 5. the page layer ------------------------------------------------
    group("5. the page layer is linked and actually called")
    for s in ("ui_draw_page", "ui_text_width_sum", "ui_row_count", "ui_selected_row", "ui_title"):
        ck(s in syms and syms[s]["size"] > 0, f"{s} present")
    # scene() tail-calls ui_draw_page (`bne.w <ui_draw_page>`), it is not necessarily a `bl`
    ck(re.search(r"\bb[a-z]*(?:\.w)?\s+0x[0-9a-f]+\s+<ui_draw_page>", disasm) is not None,
       "scene() reaches ui_draw_page (branch target in the disassembly)")

    # the interaction layer: the row-level interface must be linked AND actually reached, otherwise
    # a key press would silently repaint nothing.
    for s in NAV_SYMBOLS:
        ck(s in syms, f"row interface {s} present")
    for s in ("ui_draw_row", "ui_row_box", "ui_set_selected_row"):
        ck(syms.get(s, {}).get("size", 0) > 0, f"{s} has a body", syms.get(s, {}).get("size"))
    ck(re.search(r"\bb[a-z]*(?:\.w)?\s+0x[0-9a-f]+\s+<ui_draw_row>", disasm) is not None,
       "the payload reaches ui_draw_row (a key can repaint a row)")

    # the activate layer: the value interface must be linked AND actually reached, otherwise SET
    # would be a key whose press changes nothing on screen.  (The preview card of the old EDIT
    # mode is gone with the Luminol layout -- ui_draw_preview/ui_preview_box no longer exist.)
    for s in EDIT_SYMBOLS:
        ck(s in syms, f"value interface {s} present")
    for s in ("ui_value_count", "ui_value_get", "ui_value_set"):
        ck(syms.get(s, {}).get("size", 0) > 0, f"{s} has a body", syms.get(s, {}).get("size"))
    ck(re.search(r"\bb[a-z]*(?:\.w)?\s+0x[0-9a-f]+\s+<ui_value_set>", disasm) is not None,
       "the payload reaches ui_value_set (a key can change a value)")
    ck(re.search(r"\bb[a-z]*(?:\.w)?\s+0x[0-9a-f]+\s+<ui_value_count>", disasm) is not None,
       "the payload reaches ui_value_count (the wrap uses the row's list length)")
    ck(re.search(r"\bb[a-z]*(?:\.w)?\s+0x[0-9a-f]+\s+<ui_set_dirty>", disasm) is not None,
       "the payload reaches ui_set_dirty (an activation updates the save LED)")
    ck(re.search(r"\bb[a-z]*(?:\.w)?\s+0x[0-9a-f]+\s+<ui_row_neighbor>", disasm) is not None,
       "the payload reaches ui_row_neighbor (row steps go through the L2 group)")

    # navv3 A: the page model.  ui.c must be DRIVEN by nav_pages.c, not merely link it: the page
    # code calls nav_page_title/rows/row_label/row_choices/row_value/row_help, and the payload calls
    # ui_page_next/ui_page_prev (otherwise a configured page key would flip nothing).
    for sname in PAGE_SYMBOLS:
        ck(sname in syms, f"page interface {sname} present")
    for sname in ("ui_page_count", "ui_page_index", "ui_page_next", "ui_page_prev", "ui_set_page",
                  "ui_accent_index", "ui_init"):
        ck(syms.get(sname, {}).get("size", 0) > 0, f"{sname} has a body",
           syms.get(sname, {}).get("size"))
    for sname in NAV_PAGE_SYMBOLS:
        ck(sname in syms and syms[sname]["size"] > 0, f"navlib page-model call {sname} linked")
    for target, what in (("ui_page_next", "the payload reaches ui_page_next (KEY_NEXT flips)"),
                         ("ui_page_prev", "the payload reaches ui_page_prev (KEY_PREV flips)"),
                         ("nav_page_title", "the page code reaches nav_page_title"),
                         ("nav_page_row_label", "the page code reaches nav_page_row_label"),
                         ("nav_page_row_help", "the page code reaches nav_page_row_help"),
                         ("nav_page_row_value", "the page code reaches nav_page_row_value")):
        ck(re.search(r"\bb[a-z]*(?:\.w)?\s+0x[0-9a-f]+\s+<%s>" % target, disasm) is not None, what)

    # navv4 OSDOFF: the filter, its install/disarm paths and the embedded visibility trampoline
    for sname in OSD_SYMBOLS:
        ck(sname in syms and syms[sname]["size"] > 0, f"OSDOFF symbol {sname} present")
    # the filter is not BRANCHED to: osd_off_install materialises (osd_vis_filter|1) into the
    # trampoline literal, which the stub loads with ldr/blx.  The constant check lives in group 7
    # where the materialised-constant scanner result is available.
    sv = syms.get("stubv_blob", {})
    sve = syms.get("stubv_blob_end", {})
    ck(sv.get("value") is not None and sve.get("value") is not None and
       sve["value"] - sv["value"] == OSD_STUBV_LEN,
       "stubv_blob is exactly 28 B", str((sve.get("value") or 0) - (sv.get("value") or 0)))
    for target in ("osd_off_install", "osd_off_disarm"):
        ck(re.search(r"\bb[a-z]*(?:\.w)?\s+0x[0-9a-f]+\s+<%s>" % target, disasm) is not None,
           f"the payload reaches {target}")

    # ---- 6. page text -----------------------------------------------------
    group("6. the page really draws the Interface text (not a colour test)")
    missing = [s for s in PAGE_STRINGS if s not in raw]
    ck(not missing, "every page string is in the image",
       "missing " + ", ".join(s.decode("latin-1") for s in missing) if missing else
       f"{len(PAGE_STRINGS)} strings")
    # navv3 A: the three new pages' titles and row labels.  ui.c no longer holds a copy of the menu
    # text -- it fetches it from nav_pages.c -- so these strings can only be here through the model.
    missing = [s for s in PAGE_STRINGS_V3 if s not in raw]
    ck(not missing, "the navv3 pages' titles and row labels are in the image (from the page model)",
       "missing " + ", ".join(s.decode("latin-1") for s in missing) if missing else
       f"{len(PAGE_STRINGS_V3)} strings")
    # navv4: pages 4 Video and 5 Overlays.  Only nav_pages_v4.c can put these in the image.
    missing = [s for s in PAGE_STRINGS_V4 if s not in raw]
    ck(not missing, "the navv4 pages' titles and row labels are in the image",
       "missing " + ", ".join(s.decode("latin-1") for s in missing) if missing else
       f"{len(PAGE_STRINGS_V4)} strings")
    # navv5: pages 6..11 (Looks / Tone tuner / Colour mixer / Hue per colour / Tools / About) plus
    # the step-list values and the About literal -- again nav_pages_v4.c is their only source.
    missing = [s for s in PAGE_STRINGS_V5 if s not in raw]
    ck(not missing, "the navv5 pages' titles, row labels and stepper values are in the image",
       "missing " + ", ".join(s.decode("latin-1") for s in missing) if missing else
       f"{len(PAGE_STRINGS_V5)} strings")
    # navv6: the LUT page's literals (its record names are read from the card, never compiled in).
    missing = [s for s in PAGE_STRINGS_V6 if s not in raw]
    ck(not missing, "the navv6 LUT page's title, label and help are in the image",
       "missing " + ", ".join(s.decode("latin-1") for s in missing) if missing else
       f"{len(PAGE_STRINGS_V6)} strings")
    # navv8: the L2 row-group titles and the hint words.
    missing = [s for s in PAGE_STRINGS_V8 if s not in raw]
    ck(not missing, "the navv8 group titles and hint words are in the image",
       "missing " + ", ".join(s.decode("latin-1") for s in missing) if missing else
       f"{len(PAGE_STRINGS_V8)} strings")
    # ... and the Chinese side: every new English key is an exact en.txt line and has a translation
    # appended to zh.txt (a translated string the pack cannot find by FNV is silently dropped).
    en = set((ROOT / "port" / "gx9" / "cjk" / "lang" / "en.txt").read_text(
        encoding="utf-8").splitlines())
    zht = (ROOT / "port" / "gx9" / "cjk" / "lang" / "zh.txt").read_text(encoding="utf-8")
    for raw_key in CJK_KEYS_V4 + CJK_KEYS_V5 + CJK_KEYS_V8:
        key = raw_key.decode("latin-1")
        ck(key in en, f"CJK: {key!r} is an exact en.txt line")
        ck(re.search(r"(?m)^" + re.escape(key) + r"\n= .+$", zht) is not None,
           f"CJK: {key!r} has a translation in zh.txt")

    # ---- 7. hook contract -------------------------------------------------
    group("7. hook contract in the image")
    blob_lo = syms.get("stub_h_blob", {}).get("value")
    blob_hi = syms.get("stub_h_blob_end", {}).get("value")
    body_off = syms.get("__body_lma", {}).get("value", LMA_BASE) - LMA_BASE   # VMA -> raw offset
    blob_words = set()
    if blob_lo and blob_hi:
        blob_words = {struct.unpack_from("<I", raw, o)[0]
                      for o in range(blob_lo - VMA_BASE + body_off, blob_hi - VMA_BASE + body_off - 3, 4)}
    entry_lo = syms.get("entry", {}).get("value", VMA_BASE) & ~1
    mat = check_ui.scan_constants(disasm, elf, check_ui.func_ranges(elf))
    imms, lits, addimms, pic = mat
    consts = set(imms) | set(lits)
    # navv4 OSDOFF: the filter is not branched to; install() materialises (osd_vis_filter|1) into
    # the trampoline literal.  That constant must be in the image.
    osd_hook = syms.get("osd_vis_filter", {}).get("value", 0) | 1
    ck(osd_hook > PAYLOAD_BASE and (osd_hook in consts or osd_hook in words),
       "osd_off_install materialises osd_vis_filter|1 for the trampoline literal", hex(osd_hook))
    for name, val in (("swap funnel", FUNNEL), ("funnel original bytes", FUNNEL_ORIG),
                      ("funnel literal ADDRESS", FUNNEL_LIT_ADDR),
                      ("funnel literal VALUE", FUNNEL_LIT_VALUE),
                      ("stub slot", STUB_SLOT), ("loader slot word", LOADER_SLOT_W0),
                      ("framebuffer A", FB_A), ("framebuffer B", FB_B),
                      ("eglWaitClient (odd)", EGL_WAIT_ODD)):
        ck(val in consts or val in words, f"{name} = 0x{val:08X} present in the image")
    # 0xB538 is not encodable as a Thumb modified immediate, so clang materialises it with a
    # lone `movw` (which the literal-pool scanner does not treat as a constant).
    ck(re.search(r"#0xb538\b", disasm, re.I) is not None,
       "index-write self-check value 0xB538 materialised (movw)")
    ck(EGL_WAIT_ODD & 1 == 1 and (EGL_WAIT - 1) not in consts and (EGL_WAIT - 1) not in words,
       "the only eglWaitClient form in the image is the ODD (Thumb) one",
       f"even 0x{EGL_WAIT - 1:08X} absent")

    # ---- 8. stub blob -----------------------------------------------------
    group("8. embedded near-stub blob")
    ck(blob_lo is not None and blob_hi is not None and blob_hi - blob_lo == STUB_LEN,
       "blob is 48 B", str(blob_hi and blob_lo and blob_hi - blob_lo))
    if blob_lo is not None:
        blob = raw[blob_lo - VMA_BASE + body_off: blob_hi - VMA_BASE + body_off]
        ck(struct.unpack_from("<HH", blob, 0) == (0xE92D, 0x500F),
           "starts with push.w {r0-r3,r12,lr}", blob[:4].hex())
        ck(struct.unpack_from("<I", blob, STUB_OFF_HOOK)[0] == 0,
           "hook literal is 0 (filled at run time)")
        ck(struct.unpack_from("<I", blob, STUB_OFF_SITE)[0] == FUNNEL_LIT_ADDR,
           "site literal == 0x0480A544 (hard-coded, no formula)")
        ck(struct.unpack_from("<I", blob, STUB_OFF_CONT)[0] == (FUNNEL_CONT | 1),
           "continuation literal == 0x0480A447")
        ck(blob.count(struct.pack("<H", 0x4798)) == 1, "exactly one blx r3")
        ck(blob[0x20:0x24] == struct.pack("<HH", 0x4770, 0xBF00),
           "code ends with bx lr (+ align nop) at 0x20", blob[0x20:0x24].hex())

    # navv4 OSDOFF: the visibility trampoline is assembled at its final address, so the replay tail
    # (B.W to 0x0407F9AE) is a FIXED byte pair.  The hook literal must still be 0.
    if sv.get("value") is not None and sve.get("value") is not None:
        vb = raw[sv["value"] - VMA_BASE + body_off: sve["value"] - VMA_BASE + body_off]
        ck(len(vb) == OSD_STUBV_LEN, "visibility trampoline is 28 B", str(len(vb)))
        ck(struct.unpack_from("<I", vb, OSD_STUBV_HOOK)[0] == 0,
           "visibility trampoline hook literal is 0 (filled at run time)")
        ck(vb[:4] == bytes.fromhex("2de90f50"),
           "visibility trampoline starts with push.w {r0-r3,r12,lr}", vb[:4].hex())
        ck(vb[0x12:0x16] == bytes.fromhex("e0f168bc"),
           "replay tail is b.w 0x0407F9AE at 0x03E9F0DA", vb[0x12:0x16].hex())
        # encode independently and require the same four bytes
        ck(check_ui_enc_bw(OSD_STUBV + 0x12, OSD_APPLIER + 4) == vb[0x12:0x16],
           "an independent B.W encoder agrees with the assembled replay tail")

    # ---- 9. B.W -----------------------------------------------------------
    group("9. site -> stub branch (Thumb-2 B.W T4)")
    bw = check_ui_enc_bw(FUNNEL, STUB_SLOT)
    ck(bw is not None, "B.W encoding is in range", f"{FUNNEL:#x} -> {STUB_SLOT:#x}")
    if bw:
        ck(check_ui_dec_bw(bw, FUNNEL) == STUB_SLOT, "B.W decodes back to the stub slot", bw.hex())
        d = STUB_SLOT - (FUNNEL + 4)
        ck(abs(d) < 0x1000000, "distance inside +-16 MiB", f"{d} ({abs(d)/1048576:.2f} MiB)")

    # ---- 10. address policy ----------------------------------------------
    group("10. address policy (SDK + probe/data reads + the two measured buffers only)")
    for v in GX80_FORBIDDEN:
        ck(v not in consts, f"GX80 value 0x{v:08X} is not materialised")
    allow_sdk = check_min.sdk_allow(Path(args.sdk))
    allowed = set(allow_sdk) | {v & ~1 for v in allow_sdk} | set(PROBE_SITES) | set(DATA_READS)
    # KEY_WORD is the one measured RAM word the interaction layer reads (and only reads: K9 in
    # test_novanav_keys.py hooks memory WRITES for a whole session and counts zero -- a static scan
    # cannot tell a load from a store once the compiler has the address in a register).
    allowed |= {FB_A, FB_B, DC_CLEAN, DC_CLEAN_INV, IC_INVAL, FUNNEL_LIT_VALUE, KEY_WORD}
    # 2026-12-13: the firmware's millisecond tick word -- the one sys_ticks (0x04079CE8) reads under
    # the IRQ lock (push; blx irq_lock; ldr r1,=0x05ED1BF4; ldr r4,[r1]; blx irq_unlock).  It
    # restarts from zero at every boot, which is how a leftover hook recognises a later boot.
    # osd_vis_filter reads it directly because it runs with IRQs off and lock 0x13 held.  Read only.
    allowed |= {0x05ED1BF4}
    # navv4 OSDOFF: the applier/builder are firmware code the hook must name, and 0x05EE5DE4 is the
    # display shadow block whose +0x1CC bit0 the install verifies.  All three are read modulo the
    # one v[8] write the applier's own leaf performs (we never store to the shadow directly).
    allowed |= {OSD_APPLIER, OSD_BUILDER, OSD_SHADOW}
    allowed |= {0x0406C278, 0x0406C6D6}          # lock 13, already PROBE_SITES names
    # SWALLOW touch probe: the 32 bytes around the site are read from the word-aligned base the
    # compiler folds out of (KSW_TOUCH_SITE - 16 + 3) & ~3.  Read only, failure path only.
    # 0x041F8A88/0x041F8A8C are the two word-aligned words that carry the halfword-aligned site
    # 0x041F8A8A..0x041F8A8D; the patch is a read-modify-write of exactly those two words.
    allowed |= {0x041F8A7C, 0x041F8A88, 0x041F8A8C}
    # navv6 LUT: the IP builder hook site (0x04 alias of 0x841BAFC0) and the 12-byte relay in the
    # image tail (0x04758000 = 0x84758000, 608 KiB of FF, GX9-地址表-v0.md §6.0).  Both are code
    # that the LUT feature patches; neither is a data read.
    # 0x04757FFC = RELAY_SITE-4: the compiler folds the relay's dcache-clean base (RELAY_SITE-4,
    # 32 bytes) out of the same expression.
    allowed |= {0x041BAFC0, 0x04758000, 0x04757FFC}
    # navv6 LUT direct path: kind=1 register-image slots (0x0739D888 + idx*0x210C, GX9-地址表 §2.2).
    allowed |= {0x0739D888}
    # the probe reads the section's mode word at base+0x14E4+8 (image+0x0739D888 -> 0x0739ED74)
    allowed |= {0x0739ED74}
    # AVPROBE also compares the kind=0 base and the kind=1 signature:
    # 0x0738E514 = 0x0738D028 + 0x14EC (mode), 0x0738F07C = 0x0738D028 + 0x2054,
    # 0x0739F8DC = 0x0739D888 + 0x2054.
    allowed |= {0x0738E514, 0x0738F07C, 0x0739F8DC}
    # AVPROBE dump: unit/mode at both bases, the second signature word and the section end.
    allowed |= {0x0738D028, 0x0738D030, 0x0738F080, 0x0738F12C,
                0x0739D890, 0x0739F8E0, 0x0739F98C}
    # LUTWRITE writes the kind=0 slot-0 section start (0x0738D028 + 0x14E4).
    allowed |= {0x0738E50C}
    # LUTAPPLY: the apply entry (0x04 alias of 0x8403E990) and its second relay
    # (0x04 alias of 0x84758010); both are code/relay sites, not data reads.
    allowed |= {0x0403E990, 0x04758010}
    # Flight 2B: the two caller return addresses are compared in both the 0x04 linked alias
    # (the CPU executes there; LR has the Thumb bit) and the 0x84 service alias.
    allowed |= {0x0403F322, 0x0403E07A}
    # navv6 N1 UIHOOK: the third relay (0x04 alias of 0x84758020) in the same FF tail.  The UI
    # recv site itself (0x03F6D5B4) is below 0x04000000, outside this scanner's window.
    allowed |= {0x04758020}
    # N12 resident key hook: the fourth relay 0x04758030 (0x04 alias of 0x84758030) and the
    # literal store's address 0x04758038 (relay+8).  Code, not a data read.
    allowed |= {0x04758030, 0x04758038}
    # navv4 SWALLOW: the two patched firmware entry words, the publisher tail signature, and the
    # record/mask/latch the module reads.  They are runtime RAM copies of program code, the same
    # class as OSD_APPLIER -- never flash writes.
    KSW_SITES = {0x041B4EE4, 0x041F8A8A, 0x041B4F16, 0x05ECAC60, 0x05ECAC8C, 0x062191F8,
                 0x46162500,  # touch signature word (instruction bytes, not an address)
                 # navv4 KEYFILTER: record_writer's prologue word (2d e9 f0 41).  It is an
                 # INSTRUCTION, not an address; the scanner sees it inside the flash window
                 # only because a Thumb push encodes as a large 32-bit word.
                 0x41F0E92D, 0x0621923C,   # KF_GROUP_D = record+0x44 (command-key group)
                 # 2026-12-12: KF_GROUP_B = record+0x10 (dial 1/2 + 0x200 + 0x1000).  Like
                 # KF_GROUP_D it is only COMPARED against the caller's record pointer; nothing
                 # dereferences it, and kf_filter never writes through it.
                 0x06219208}
    # navv15: the seal/fuse magics are data ("GXLD" / "GX9F"), not flash addresses; they sit
    # inside the 0x40000000..0x47100000 scanner window by coincidence of ASCII.
    SEAL_MAGIC = {0x444C5847, 0x46395847, 0x40E4F241,  # GXLD/GX9F + LUT call-site movw
                  0x40FFB8A0}  # -(0xBF004760): negated N12 relay word, not an address
    allowed |= KSW_SITES | SEAL_MAGIC
    # navv15 IDGATE: the loader hook word is read as an identity marker at 0x0407D030; it is
    # never a patch target (the installer owns that site).
    allowed |= {0x0407D030}
    # the compiler folds OSD_SHADOW+{0x120,0x190,0x1cc} into single addresses; they are the three
    # shadow words install() reads (UI source, UI mode, OSD enable)
    allowed |= {OSD_SHADOW + 0x120, OSD_SHADOW + 0x190, OSD_SHADOW + 0x1CC}
    # navv4 KEYFILTER: record_writer entry 0x041B4F6C and its continuation 0x041B4F70.
    # keyfilter.h pins both (the site word and the replay target); keyfilter.c writes only
    # the entry and restores it byte for byte, the same contract keyswallow.c has.
    allowed |= {0x041B4F6C, 0x041B4F70}
    # navv24 VGRECT: OpenVG takes its parameters as f32 BIT PATTERNS (SoftFP).  0x3F800000
    # is 1.0f (the path scale) -- it lands inside the 0x04000000..0x40000000 scanner window
    # by coincidence and is only ever passed BY VALUE to the firmware's draw call, never
    # dereferenced.  Keep this list to floats; a real address must earn its way in above.
    allowed |= {0x3F800000}
    # navv25 FHOOK: the two present sites are new code-patch targets (both are BL 0x047F420A;
    # the installer verifies their original words before writing).  The trampoline itself at
    # 0x03E9F0E4 is below this scanner window and needs no entry.
    allowed |= {0x047F3314, 0x047F3454}
    # navv31 O18 canary: the tail slot 0x04758040 (stub) and 0x047580C0 (its RAM record) are
    # the probe's own code/data in the same FF-tail window as the relays above; never flash.
    allowed |= {0x04758040, 0x047580C0}
    # navv34 diagnostics: heartbeat/stage words in the same tail record area (0x047580C0..)
    allowed |= {0x047580C4, 0x047580F0, 0x047580F4}
    # navv25 FDLPROBE: the five .data words the FDL reverse-engineering named.  The probe only
    # READS them (and dereferences a plausible pointer), never writes; entry task only.
    allowed |= {0x07DF2A74, 0x07DF29FC, 0x07DF2A64, 0x07DF2A58, 0x07DF2A00}
    in_win = [w for w in consts if 0x04000000 <= w < 0x40000000]
    stray = sorted(w for w in in_win if (w & 3) == 0 and w not in allowed)
    ck(not stray, "no materialised pointer constant outside SDK/probe/data-read/measured-buffer",
       ", ".join(f"0x{w:08X}" for w in stray[:8]))
    ck(SCR_LCD in consts and (SCR_REC in consts or 0x2C in addimms),
       "the screen-record read address 0x07F98274 is reachable (base 0x07F98248 + 0x2C)",
       f"SCR_LCD {SCR_LCD in consts}, +0x2c {0x2C in addimms}")
    missing_sites = [a for a in PROBE_SITES if a not in consts and a not in words]
    ck(not missing_sites, "all nine probe-site addresses appear in the image",
       ", ".join(f"0x{a:08X}" for a in missing_sites) if missing_sites else "9/9")
    # the compiler hoists one field address (base+0x14 = stride) and indexes the others from it
    plane_hit = [d for d in (0, 4, 8, 0x0C, 0x14, 0x18, 0x1C) if (PLANE_TAB + d) in consts]
    ck(bool(plane_hit), "the plane-table read address 0x05F8D890 is reachable",
       "base+" + ",".join(hex(d) for d in plane_hit) if plane_hit else "missing")
    bl = check_min.gx80_blacklist(Path(args.addrmap))
    hits = sorted(w for w in consts if w in bl)
    ck(not hits, "no materialised constant is a GX80 v1.2 address from the map",
       ", ".join(f"0x{w:X}" for w in hits[:8]))

    # ---- 11. Thumb bits ---------------------------------------------------
    group("11. every firmware call target carries the Thumb bit (PAYLOAD-RULES 9)")
    even_thumb = sorted(c for c in (consts & allow_sdk) if (c & 1) == 0 and (c | 1) in allow_sdk)
    ck(not even_thumb, "no firmware entry is materialised as an even address",
       ", ".join(f"0x{w:08X}" for w in even_thumb[:8]))
    fs_entries = [0x04209A2C, 0x04209BEA, 0x04209C28, 0x04209BDC, 0x041B2F34, 0x04079CE8]
    reachable = set(consts)
    for c in consts:
        if c & 1:
            for a in addimms:
                if 0 < a < 0x10000:
                    reachable.add(c + a)
    missing = [e for e in fs_entries if (e | 1) not in reachable and e not in reachable]
    ck(not missing, "fs_*/dly_tsk/sys_ticks reachable with the Thumb bit",
       "missing " + ", ".join(f"0x{e:08X}" for e in missing) if missing else "")
    ck(DC_CLEAN in consts and DC_CLEAN % 2 == 0, "dcache_clean stays EVEN (ARM mode)",
       hex(DC_CLEAN) if DC_CLEAN in consts else "missing")
    ck(DC_CLEAN_INV in consts and DC_CLEAN_INV % 2 == 0,
       "clean+invalidate 0x04326778 stays EVEN (ARM mode, INTACT read)",
       hex(DC_CLEAN_INV) if DC_CLEAN_INV in consts else "missing")
    # 2026-12-09: every code-patch helper now uses the SMP broadcast sync
    # (gx9_icache_sync_smp: DCCMVAC + ICIALLUIS + BPIALLIS).  The per-core
    # icache_invalidate_all entry is no longer required in the image; the old
    # reachability assertion is replaced by one on the linked SMP symbol.
    _smp = syms.get("gx9_icache_sync_smp", {})
    ck(bool(_smp) and (_smp.get("value", 0) & 1) == 1,
       "gx9_icache_sync_smp is linked (Thumb) for all-core code patches",
       "missing" if not _smp else hex(_smp.get("value", 0)))

    # ---- 12. red lines ----------------------------------------------------
    group("12. permanent red lines")
    ck(RED_ADDR not in words, "the word 0x40000000 never appears")
    ck(0x70 not in consts, "0x70 is never materialised as a constant")
    franges = check_ui.func_ranges(elf)
    hits70 = [o for o in range(0, len(raw) - 3, 4) if struct.unpack_from("<I", raw, o)[0] == 0x70]
    in_code = [o for o in hits70 if o >= body_off and check_ui.inside(franges, VMA_BASE + (o - body_off))]
    ck(not in_code, "no 0x70 word lies inside executable code (font/string data may hold one)",
       f"{len(hits70)} data hits, {len(in_code)} in code")
    ck(not any(FLASH_LO <= w < FLASH_HI for w in consts if w not in KSW_SITES and w not in SEAL_MAGIC),
       "no materialised flash-window constant",
       ", ".join(hex(w) for w in sorted(consts) if FLASH_LO <= w < FLASH_HI and w not in KSW_SITES and w not in SEAL_MAGIC))
    # navv3 B: pages.c:254-255's four accents, as the 0xAARRGGBB words the renderer blends with.
    # They live in ui.c's ACC_RGB[] .data table, so the word set -- not the constant scanner -- is
    # where they show up.
    miss_acc = [w for w in ACCENT_WORDS if w not in words]
    ck(not miss_acc, "the four pages.c:254 accents are materialised (Lumix yellow/Leica red/Teal/Mono)",
       ", ".join("0x%08X" % w for w in miss_acc) if miss_acc else
       ", ".join("0x%08X" % w for w in ACCENT_WORDS))

    # ---- 13. stack budget -------------------------------------------------
    group("13. stack budget (normal hook path and RERENDER=N path)")
    su = read_su(Path(args.su))
    su_all = dict(su)
    su_all.update(read_su(Path(args.su_gfx)))
    su_all.update(read_su(Path(args.su_ui)))
    su_all.update(read_su(Path(args.su_plat)))
    su_all.update(read_su(Path(args.su_pages)))
    su_all.update(read_su(Path(args.su_osd)))
    ck(bool(su), "payload stack-usage file parsed", f"{len(su)} functions")
    ck(bool(su_all) and "g_textb_cfit" in su_all, "renderer stack-usage file parsed",
       f"{len(su_all)} functions")
    if su:
        big = [(k, v) for k, v in su.items() if v > STACK_MAX_FN]
        ck(not big, f"every payload frame <= {STACK_MAX_FN} B", str(big[:3]))
        worst = max(sum(su_all.get(f, 0) for f in ch) for ch in (CHAIN, CHAIN2, CHAIN3, CHAIN4))
        ck(worst <= STACK_MAX_CHAIN, f"worst normal hook chain <= {STACK_MAX_CHAIN} B", f"{worst} B")
        rr = sum(su_all.get(f, 0) for f in RERENDER_CHAIN)
        ck(rr <= STACK_MAX_RERENDER, f"RERENDER=N page chain <= {STACK_MAX_RERENDER} B", f"{rr} B")
        nav = sum(su_all.get(f, 0) for f in NAV_CHAIN)
        ck(nav <= STACK_MAX_NAV, f"two-row key chain <= {STACK_MAX_NAV} B", f"{nav} B")
        ed = sum(su_all.get(f, 0) for f in ACTIVATE_CHAIN)
        ck(ed <= STACK_MAX_ACTIVATE, f"activate row chain <= {STACK_MAX_ACTIVATE} B", f"{ed} B")
        pg = sum(su_all.get(f, 0) for f in PAGE_CHAIN)
        ck(pg <= STACK_MAX_PAGE, f"page-flip chain <= {STACK_MAX_PAGE} B", f"{pg} B")
        osd = sum(su_all.get(f, 0) for f in OSD_CHAIN)
        ck(osd <= 1024, "OSDOFF release chain <= 1024 B", f"{osd} B")
        st_b = sum(su_all.get(f, 0) for f in STALE_CHAIN)
        ck(st_b <= 1024, "a-later-boot give-back chain <= 1024 B", f"{st_b} B")

    # ---- 14. card contract ------------------------------------------------
    group("14. card contract strings")
    for s in CARD_STRINGS:
        ck(s in raw, f"path string present: {s.decode()}")
    for s in VERDICT_STRINGS:
        ck(s in raw, f"verdict marker present: {s.decode()}")

    # ---- 15. merge provenance --------------------------------------------
    group("15. merge provenance (copies, not forks; upstream unchanged)")
    NM = HERE.parent / "nova_min"
    HD = HERE.parent / "hookdraw"
    UI = HERE.parent / "nova_ui"
    for f in ("plat_gx9.c", "plat_gx9.h"):
        ck((HERE / f).read_bytes() == (NM / f).read_bytes(),
           f"{f} identical to port/gx9/nova_min's", sha256(HERE / f)[:12])
    for f in ("sites.h", "stub.S", "blob.S"):
        ck((HERE / f).read_bytes() == (HD / f).read_bytes(),
           f"{f} identical to port/gx9/hookdraw's", sha256(HERE / f)[:12])
    ck((HERE / "ui_i18n.c").read_bytes() == (UI / "ui_i18n.c").read_bytes(),
       "ui_i18n.c identical to port/gx9/nova_ui's", sha256(HERE / "ui_i18n.c")[:12])

    # Every source that differs from its base is "base + a stored unified diff", applied here with a
    # strict context match (no fuzz) and compared BYTE FOR BYTE.  The hunk count per file is
    # asserted so an extra silent hunk cannot hide inside a patch.
    #
    # The chain (navv3 extends navv2's two hops with a third):
    #     nova_ui/ui.c    --ui-edits.patch(4)-->   navv2/ui.c
    #     nova_ui/ui.h    --ui-h-edits.patch(1)--> navv2/ui.h
    #     novanav/navanav.c --novanav-edits.patch(10)--> navanav/navanav.c
    #                       --v2-store-edits.patch(5)--> navv2/navanav.c
    #     navv2/{ui.c,ui.h,navanav.c} --v3-edits.patch--> navv3/{ui.c,ui.h,navanav.c}
    # The first four hops are what navv2 has always been (their targets are the READ-ONLY navv2
    # files); the last one is navv3.
    V2 = HERE.parent / "navv2"
    OLD = HERE.parent / "novanav"

    def provenance(what, base_path, patch_path, want_hunks, mine_path, target=None):
        base = base_path.read_text(encoding="utf-8")
        ptxt = patch_path.read_text(encoding="utf-8")
        if target is None:
            hs = patch_hunks(ptxt)
        else:
            files = patch_files(ptxt)
            hs = files.get(target)
            if hs is None:
                ck(False, f"{patch_path.name}: has a section for {target}", ",".join(sorted(files)))
                return
        ck(len(hs) == want_hunks,
           f"{patch_path.name}{'' if target is None else '[' + target + ']'}: exactly {want_hunks} hunks",
           str(len(hs)))
        try:
            got = apply_hunks(base, hs)
        except ValueError as exc:
            ck(False, f"{patch_path.name} applies to {base_path.name} cleanly", str(exc))
            return
        mine = mine_path.read_text(encoding="utf-8")

        def rel(p):
            try:
                return p.relative_to(ROOT).as_posix()
            except ValueError:
                return p.name

        ck(got == mine, f"{rel(mine_path)} == {rel(base_path)} + {patch_path.name}, byte for byte",
           first_line_diff(got, mine))

    provenance("ui.c", UI / "ui.c", V2 / "ui-edits.patch", 4, V2 / "ui.c")
    provenance("ui.h", UI / "ui.h", V2 / "ui-h-edits.patch", 1, V2 / "ui.h")
    provenance("navanav.c", OLD / "novanav.c", V2 / "novanav-edits.patch", 10,
               HERE.parent / "navanav" / "navanav.c")
    provenance("navanav.c", HERE.parent / "navanav" / "navanav.c", V2 / "v2-store-edits.patch", 5,
               V2 / "navanav.c")

    # navv3 = navv2 + v3-edits.patch.  navv4 derives from the READ-ONLY navv3 directory, so the
    # check validates that base first: a change there would silently change what v4 derives from.
    V3 = HERE.parent / "navv3"
    V3P = V3 / "v3-edits.patch"
    v3files = patch_files(V3P.read_text(encoding="utf-8"))
    want_files = ["port/gx9/navv3/ui.c", "port/gx9/navv3/ui.h", "port/gx9/navv3/navanav.c"]
    ck(sorted(v3files) == sorted(want_files),
       "v3-edits.patch touches exactly ui.c, ui.h and navanav.c", ",".join(sorted(v3files)))
    for name, base, nh in (("ui.c", V2 / "ui.c", 11),
                           ("ui.h", V2 / "ui.h", 3),
                           ("navanav.c", V2 / "navanav.c", 15)):
        provenance(name, base, V3P, nh, V3 / name, target="port/gx9/navv3/" + name)

    # navv4 = navv3 + navv4/v4-edits.patch (five files) + the two new store-wrapper files.  The
    # patch must touch exactly those five targets and each section's hunk count is pinned.
    V4P = HERE / "v4-edits.patch"
    v4files = patch_files(V4P.read_text(encoding="utf-8"))
    want4 = ["port/gx9/navv4/navanav.c", "port/gx9/navv4/ui.c", "port/gx9/navv4/ui.h",
             "port/gx9/navv4/nav_pages_v4.c", "port/gx9/navv4/nav_pages_v4.h"]
    ck(sorted(v4files) == sorted(want4),
       "v4-edits.patch touches exactly the five navv4 sources", ",".join(sorted(v4files)))
    # navv8 (2026-12-13): the activate model + L2 row groups replaced the modal EDIT.
    # navv9/navv10 (QUIET trigger, settle 1000, AFLHOLD, probe counters, MAGENTA, boot
    # breadcrumb + early key-hook neutralise): make_v4_patch.py recount: 44/18/4/8/3.
    # 2026-12-14: FGLASS (card glass alpha) folded the neighbouring hunks -> 43/18/4/8/3.
    for name, base, nh in (("navanav.c", V3 / "navanav.c", 44),
                           ("ui.c", V3 / "ui.c", 18),
                           ("ui.h", V3 / "ui.h", 4),
                           ("nav_pages_v4.c", HERE.parent / "navlib" / "nav_pages.c", 8),
                           ("nav_pages_v4.h", HERE.parent / "navlib" / "nav_pages.h", 3)):
        provenance(name, base, V4P, nh, HERE / name, target="port/gx9/navv4/" + name)

    # navv4's store wrapper must INCLUDE navlib's file writer, never fork it: one implementation of
    # the format, the ranges and the verified write.  The sha256 pins the bytes being included.
    stxt = (HERE / "nav_store_v4.c").read_text(encoding="utf-8")
    ck('#include "../navlib/nav_store.c"' in stxt,
       "nav_store_v4.c includes navlib/nav_store.c verbatim")
    ck("int nav_store_save(" not in stxt and "static int build(" not in stxt,
       "nav_store_v4.c does not define a second file writer")
    ck(sha256(HERE.parent / "navlib" / "nav_store.c") == NAV_STORE_C_SHA,
       "navlib/nav_store.c sha256 == the bytes navv4 wraps", NAV_STORE_C_SHA[:12])

    # ---- 16. merged symbols ----------------------------------------------
    group("16. merged symbols: ONE platform layer, ONE band buffer, one Thumb hook_swap")
    for s in PLATFORM_USED:
        ck(s in syms, f"platform symbol {s} defined")
    bb = syms.get("band_buf", {})
    ck(bb.get("size") == 864 * 16 * 4, "exactly one band_buf of 55,296 B (864x16)",
       str(bb.get("size")))
    ck(bb.get("shndx") is not None and elf.sec_name(elf.secs[bb["shndx"]]) == ".bss",
       "band_buf lives in .bss (not copied by init_mem)", str(bb.get("shndx")))
    hs = syms.get("hook_swap", {})
    ck(hs.get("value", 0) & 1 == 1, "hook_swap symbol is odd (Thumb entry for the stub literal)",
       hex(hs.get("value", 0)))
    ck(sum(1 for n, v in syms.items()
           if (v["value"] & ~1) == VMA_BASE and v.get("type") == 2
           and not n.startswith("__")) == 1,
       "exactly one entry function")

    ns = syms.get("ui_nav_sel", {})
    ck(ns.get("size") == 4, "ui_nav_sel is one word (the live selection)", str(ns.get("size")))
    ck(ns.get("shndx") is not None and elf.sec_name(elf.secs[ns["shndx"]]) == ".bss",
       "ui_nav_sel lives in .bss (init_mem zeroes it: a flight starts at row 0)", str(ns.get("shndx")))

    # navv3 A: the live page is one word in .bss too -- the test reads it straight out of RAM, so
    # "the key flipped the page" is a memory fact, not a log reading.
    pg = syms.get("ui_page", {})
    ck(pg.get("size") == 4, "ui_page is one word (the live page)", str(pg.get("size")))
    ck(pg.get("shndx") is not None and elf.sec_name(elf.secs[pg["shndx"]]) == ".bss",
       "ui_page lives in .bss (init_mem zeroes it: a flight starts on page 0)", str(pg.get("shndx")))

    # navv8 activate: the counters are live state in .bss too (the test reads them straight out of
    # RAM), and the four values start on the page's own defaults -- a hash, not a comment.
    for s in EDIT_STATE:
        v = syms.get(s, {})
        ck(v.get("size") == 4, f"{s} is one word (live activate state)", str(v.get("size")))
        ck(v.get("shndx") is not None and elf.sec_name(elf.secs[v["shndx"]]) == ".bss",
           f"{s} lives in .bss (init_mem zeroes it: a flight starts with 0 activations)",
           str(v.get("shndx")))
    vals = []
    for s in EDIT_VALUES:
        v = syms.get(s, {})
        ck(v.get("size") == 4, f"{s} is one int (a live value)", str(v.get("size")))
        rb = sym_bytes(elf, v, 4) if v and "value" in v else None
        vals.append(struct.unpack("<i", rb)[0] if rb and len(rb) == 4 else None)
    ck(vals == EDIT_DEFAULTS, "the four values start on 0/0/1/0 (Chinese only)", str(vals))

    # ---- 17. the key interface --------------------------------------------
    group("17. key interface (CFG names, MEASURED defaults, log tokens, read-only address)")
    for s in KEY_CFG_STRINGS:
        ck(s in raw, f"CFG key name present: {s.decode()}")
    for s in PAGE_CFG_STRINGS:
        ck(s in raw, f"page CFG key name present: {s.decode()}")
    for s in OSD_CFG_STRINGS:
        ck(s in raw, f"OSDOFF CFG key name present: {s.decode()}")
    for s in NAV_LOG_STRINGS:
        ck(s in raw, f"log token present: {s.decode()}")
    for s in PAGE_LOG_STRINGS:
        ck(s in raw, f"page log token present: {s.decode()}")
    for s in OSD_LOG_STRINGS:
        ck(s in raw, f"OSDOFF log token present: {s.decode()}")
    # The defaults are the measured values of 2026-12-07 (reports/novanav.md 1.2), not guesses:
    # if someone changes one in novanav.c this fails until the change is deliberate.
    ck(KEY_WORD in consts or KEY_WORD in words,
       f"the measured key word 0x{KEY_WORD:08X} is the compiled default")
    ck(b"KEYADDR=0x" not in raw,
       "the default is a word constant, not a 'KEYADDR=0x...' string in .rodata")
    ck(KEY_WORD % 4 == 0 and 0x04000000 <= KEY_WORD < 0x40000000,
       "the default key word passes the payload's own window/alignment rule")
    # navv3 A: KEY_PREV/KEY_NEXT default to 0 (unmeasured masks stay off).  Spelled as strings they
    # would be a card contract, not a compiled default, so the check is that NEITHER name is
    # written as "KEY_x=0x..." data -- the value comes from cfg_default()'s literal 0 and only the
    # log's m_prev=/m_next= materialise at run time.
    ck(b"KEY_PREV=0x" not in raw and b"KEY_NEXT=0x" not in raw,
       "KEY_PREV/KEY_NEXT are not baked in as 'KEY_x=0x...' strings (defaults are compiled 0)")
    for s in VARIANTS:
        ck(s in raw, f"variant marker present: {s.decode()}")
    # navv8: the modal EDIT is gone (Luminol confirm model) -- no mode token, no old banner.
    # (" apmode=" and friends are other log tokens and legitimately contain "mode=" as a tail.)
    ck(b" mode=" not in raw and b"NOVANAV-EDIT" not in raw,
       "no modal-EDIT state is left in the image (activate model)")

    # ---- 18. navv15 safety gates ------------------------------------------
    group("18. navv15 gates (FUSE / SAFE / IDGATE) and the GX9S self-check")
    gate_src = (HERE / "navanav.c").read_text(encoding="utf-8")
    for key in ("FUSE", "SAFE", "IDGATE"):
        ck(f'"{key}"' in gate_src, f"CFG key {key} is parsed")
    ck("static u32 gate_eval(void)" in gate_src, "gate_eval() is defined")
    ck("u32 gw = gate_eval();" in gate_src, "entry() calls gate_eval()")
    ck(gate_src.index("u32 gw = gate_eval();") < gate_src.index("iw = install();"),
       "the gates run BEFORE install()")
    ck(gate_src.index("if (cfg.fuse) {") < gate_src.index("iw = install();"),
       "fuse_arm() is before install()")
    ck(gate_src.index("fuse_arm()") < gate_src.index("iw = install();"),
       "fuse_arm() is the last write before install()")
    # 2026-12-12: READY stays in entry(), after the first composed frame.  Writing it from
    # hook_swap was tried, built, and hardware-tested: the camera restarted on the first
    # suppressed exchange (card I/O inside the display hook), so the pin below also asserts that
    # no READY state lives in the swap path.
    ck(gate_src.index("if (cfg.fuse) (void)fuse_ready();") > gate_src.index("st.h_exp = compose"),
       "fuse_ready() runs after the first composed frame")
    ck("st.ready" not in gate_src,
       "READY is never written from hook_swap (hardware: that restarted the camera)")
    # 2026-12-12: a previous flight's leftovers are restored before the gates look at the sites.
    ck("static u32 leftover_recover(void)" in gate_src,
       "a previous flight's leftovers are restored (funnel / publisher / keyfilter / OSD / lookup)")
    ck("st.left = leftover_recover();" in gate_src
       and gate_src.index("st.left = leftover_recover();") < gate_src.index("u32 gw = gate_eval();"),
       "leftover recovery runs BEFORE the gates")
    for sym in ("keyswallow_recover", "keyfilter_recover", "osd_off_recover",
                "nav_lut_lookup_recover", "ui_site_ok", "osd_off_stale"):
        ck(sym in syms, f"leftover-recovery symbol {sym} is linked")
    # 2026-12-13: the leftover hook of a menu-open power-off must give the camera back SILENTLY at
    # the first exchange of a later boot (sys_ticks has restarted).  Hardware: with the old release
    # path taken there -- a visibility replay and a card write from the display task, while the
    # firmware was bringing the display up -- the next boot came up with a white live view; with
    # OSDOFF=0 it did not (4 of 4 boots).  So the path is pinned to "bytes, nothing else".
    guard = "if (st.t0 && (int)(p_ticks() - st.t0) < 0) {"
    ck(guard in gate_src, "hook_swap recognises a later boot (the tick went backwards)")
    ck(gate_src.index("u32 hook_swap(") < gate_src.index(guard) < gate_src.index("if (st.away) return away_tick();"),
       "the later-boot guard is the first statement of hook_swap (before AWAY)")
    gblock = gate_src[gate_src.index(guard):]
    gblock = gblock[:gblock.index("return 0u;")] if "return 0u;" in gblock else gblock
    ck("leftover_recover();" in gblock, "the later-boot path restores the sites (leftover_recover)")
    ck(not any(s in gblock for s in ("log_final", "log_emit", "osd_off_disarm", "nav_persist",
                                    "nav_release_all", "compose")),
       "the later-boot path does no card I/O, no replay, no release, no compose")
    pin_prev = "prev_stale = (st.magic == 0x4E564E56u) ? (st.stale | (osd_off_stale() ? 2u : 0u)) : 0u;"
    ck(pin_prev in gate_src
       and gate_src.index(pin_prev) < gate_src.index("init_mem();")
       and gate_src.index("init_mem();") < gate_src.index("st.prev_stale = prev_stale;"),
       "entry() reads what the previous flight left BEFORE init_mem(), behind the magic, and logs it")
    osd_src = (HERE / "osd_off.c").read_text(encoding="utf-8")
    ck("now = p_peek32(OSD_TICK_WORD);" in osd_src
       and osd_src.index("now = p_peek32(OSD_TICK_WORD);") < osd_src.index("v[8] = 0u;"),
       "the OSD filter recognises a later boot before it touches v[8]")
    ck("#define OSD_TICK_WORD    0x05ED1BF4u" in osd_src,
       "the tick word is the one sys_ticks reads (0x05ED1BF4)")
    for tok in (b" stale=", b" prevopen="):
        ck(tok in raw, f"later-boot log token present: {tok.decode()}")
    for sym in ("fuse_probe", "fuse_arm", "fuse_ready", "fuse_stage_force",
                "idgate_check", "payload_verify"):
        ck(sym in syms, f"symbol {sym} is linked")
    for tok in (b"seal=", b"fuse=", b"boot=", b"fail=", b"stage=", b"refuse="):
        ck(tok in raw, f"gate log token present: {tok.decode()}")

    # navv15 LUT additions: flags knob, zero-write probe, and multi-table repack wiring.
    lut_src = (HERE / "nav_lut.c").read_text(encoding="utf-8")
    img_src = (HERE / "nav_lut_img.c").read_text(encoding="utf-8")
    ck('"LUTFLAGS"' in gate_src, "CFG key LUTFLAGS is parsed")
    ck('"LUTPROBE"' in gate_src, "CFG key LUTPROBE is parsed")
    for sym in ("nav_lut_probe", "nav_lut_apply_repack", "nav_lut_select_hook"):
        ck(sym in syms, f"symbol {sym} is linked")
    ck("if (nav_lut_select_hook) (void)nav_lut_select_hook();" in lut_src,
       "nav_lut_set() notifies the image side on a table change")
    ck("g_apply_serial++;" in img_src, "repack bumps the signature serial")
    ck("lut_make_sig(sel, h + g_apply_serial, g_apply_sig);" in img_src,
       "the repacked signature includes the content hash and the serial")
    ck("if (g_apply_disable)" in img_src, "repack(0) has an explicit disable path")
    ck(img_src.count("t = lut_effective(t);") == 2,
       "both the builder and the LUTAPPLY prepare path apply the strength rung")
    ck("if (g_lut_rung != old && nav_lut_select_hook) (void)nav_lut_select_hook();" in img_src,
       "a strength change repacks the section")
    ck("lut_hash(t)" in img_src, "the section signature includes the table content")
    ck("sig_same_as_shadow" in img_src and "APPLY_SHADOW + 8u" in img_src,
       "the installer forces a signature the firmware has not already applied")
    ck("nav_activate(+1)" in gate_src and "nav_activate(-1)" in gate_src,
       "SET activates the row (+1 cycle), AF/AE steps back (Luminol confirm model)")
    ck("nav_store_commit((unsigned)r, (unsigned)nw)" in gate_src,
       "an activation commits the persistent row immediately (no confirm press)")
    ck("if (cur == word)" in img_src and "apply_relay_write((u32)nav_lut_apply_hook)" in img_src,
       "the apply installer adopts its own b.w left by an unreleased flight")
    ck("nav_lut_set_strength_raw" in img_src and "nav_lut_set_strength_raw" in lut_src,
       "the boot load sets the rung without running a stale repack hook")
    ui_src = (HERE / "ui.c").read_text(encoding="utf-8")
    ck("ui_value_set_page" in ui_src, "ui.c exposes a page-indexed value setter")
    ck("nav_lut_ui_sync();" in gate_src and "nav_lut_ui_sync()" in gate_src,
       "the LUT page rows are synced from the live selection/rung")
    for sym in ("nav_lut_strength_load", "nav_lut_strength_save"):
        ck(sym in syms, f"symbol {sym} is linked")
    ck("NOVAUI.LUT" in lut_src, "the strength rung has its own card file")
    ck("nav_lut_strength_load();" in gate_src
       and gate_src.index("nav_lut_strength_load();")
       < gate_src.index("st.apst = (u32)nav_lut_apply_install("),
       "the rung is loaded before the LUT section is packed")
    ck("nav_lut_strength_save(nav_lut_strength())" in gate_src,
       "nav_persist() writes the rung at release")
    for tok in (b"lutflags=", b"lutprobe="):
        ck(tok in raw, f"LUT log token present: {tok!r}")
    ck(('sb_s(&s, "' + chr(92) + 'nlp");') in gate_src, "LUTPROBE log line is emitted")

    # ---- 19. N12 resident key hook ---------------------------------------
    group("19. N12 resident key hook (PERSIST)")
    kh_src = (HERE / "keyhook.c").read_text(encoding="utf-8")
    ck('"PERSIST"' in gate_src, "CFG key PERSIST is parsed")
    for sym in ("keyhook_install", "keyhook_release", "keyhook_armed", "keyhook_wrap",
                "nav_keyhook_event"):
        ck(sym in syms, f"symbol {sym} is linked")
    for tok in (b"persist=", b"keyhook=", b"kh_n=", b"reopen=", b"reopenf=", b"khmax="):
        ck(tok in raw, f"N12 log token present: {tok.decode()}")
    ck("0x041B5C12u" in kh_src and "0xFE48F7FFu" in kh_src,
       "keyhook.c pins the key-scan call site and its original word")
    ck("0x04758030u" in kh_src, "keyhook.c pins the fourth relay")
    ck("st.keyhook = cfg.persist ? keyhook_install() : 0xFFu;" in gate_src,
       "entry() installs the key hook only when PERSIST=1")
    ck(gate_src.index("keyhook_install()") > gate_src.index("iw = install();"),
       "the key hook is installed after the swap hook")
    ck("nav_release_all();" in gate_src and "keyhook_release();" in gate_src,
       "the REFUSE paths release the key hook through nav_release_all()")
    ck("if (!cfg.persist && keyhook_armed()) keyhook_release();" in gate_src,
       "PERSIST keeps the key hook across a release (AF/AE can re-summon)")
    ck("st.kh_press |= kw & ~st.kh_prev;" in gate_src and "press |= st.kh_press;" in gate_src,
       "the key scan latches 0->1 edges that the swap hook consumes")

    # ---- navv9: the trigger (QUIET silent load + AF/AE summon) --------------
    ck('"QUIET"' in gate_src, "CFG key QUIET is parsed")
    ck("#define DEF_SETTLE_MS 1000u" in gate_src,
       "SETTLE default is 1000 ms (the WAIT poll and PIXGUARD are the real readiness gate)")
    ck("quiet = (cfg.quiet && (cfg.persist || cfg.canary) && cfg.hook && !st.reopening) ? 1u : 0u;" in gate_src,
       "QUIET is opt-in, needs PERSIST (its summon path is the key hook) or CANARY (the probe), and never hijacks a re-summon")
    ck('"CANARY"' in gate_src, "CFG key CANARY is parsed")
    ck("st.canary = canary_arm();" in gate_src,
       "entry() installs the O18 canary probe when CANARY=1 (instead of the key hook)")
    ck(gate_src.index("if (!quiet) {") < gate_src.index("dly_tsk(cfg.settle_ms)"),
       "the display takeover (settle sleep included) sits inside the !quiet wrap")
    ck(gate_src.index("if (quiet) {") > gate_src.index("keyhook_install()"),
       "QUIET returns only after the resident key hook is armed")
    ck(gate_src.index("return (int)V_QUIET;") <
       gate_src.rindex("st.h_exp = compose(r.front, r.stride);"),
       "QUIET returns before the entry-tail compose (no display takeover at boot)")
    # navv10: the summon threshold is tunable and the PROBE-2 chain counters are wired (they were
    # declared and printed but never incremented for eight "cannot summon" rounds).
    ck('"AFLHOLD"' in gate_src and "cfg.aflhold" in gate_src,
       "CFG key AFLHOLD is parsed and the hold threshold is cfg-driven")
    ck("st.kh_seen0++" in gate_src and "st.kh_hits++" in gate_src and "st.kh_rc = nav_reopen();" in gate_src
       and "st.kh_holdmax" in gate_src,
       "the key-hook probe counters are wired (arm / hits / rc / holdmax)")
    # navv28b (2026-12-14): a RAM-resident quiet payload (navv28: no entry re-run after a soft
    # power cycle) must still be summonable: nav_reopen refreshes the tick-derived state BEFORE
    # install() patches the funnel (hook_swap's later-boot guard / watchdog read it), the hold
    # timer is re-based on a backwards tick, and the cold-boot record retry window is 10 s.
    rn = gate_src[gate_src.index("static u32 nav_reopen(void)"):]
    rn = rn[:rn.index("void nav_keyhook_event")]
    ck("st.t0 = tnow;" in rn and "st.open_t = tnow;" in rn and
       rn.index("st.t0 = tnow;") < rn.index("rc = install();"),
       "navv28b: nav_reopen refreshes st.t0/st.open_t BEFORE install() patches the funnel")
    ck("if ((int)held < 0) { st.kh_t = tnow; held = 0u; }" in gate_src,
       "navv28b: the long-press timer re-bases when the tick goes backwards")
    ck(">= 10000u" in gate_src and "st.summon_tries < 100u" in gate_src,
       "navv28b: the cold-boot record retry window is 10 s (100 tries)")
    ck('"MAGENTA"' in gate_src and "cfg.magenta" in gate_src and "C_MAGENTA" in gate_src,
       "the MAGENTA compose diagnostic is CFG-gated (solid fill instead of the menu)")
    ck("st.scr = r.scr" in gate_src,
       "the matched screen record (LCD vs TV) is latched for the log")
    ck('"NOVA-GX9 when=boot\\n"' in gate_src and "p_file_write(LOG_PATH" in gate_src,
       "entry writes a boot breadcrumb before any check (a silent boot is then diagnosable)")
    # navv26/navv27: the loader re-enters entry() from the media-volume callback (0x0407D030) on
    # every card-writing event.  The same-power-on gate must run BEFORE the breadcrumb, commit
    # only after payload_verify(), and keep its state out of the .bss that init_mem() zeroes --
    # the exact mistake the sibling project made with a task-created flag.  navv27 also names the
    # status alias in the breadcrumb.
    ck("bootgate_enter(status" in gate_src and
       gate_src.index("bootgate_enter(status") <
       gate_src.index('"NOVA-GX9 when=boot\\n"'),
       "navv26: the same-power-on gate runs before the boot breadcrumb")
    # navv28 (2026-12-14): the tick is an ordinary RAM word (0x03F6FDF4 zeroes it, 0x0428EAAC
    # sets it), so a tick that went backwards is NOT proof of a new power-on.  The repeat test
    # for the quiet payload is tick-free: same build id + live .bss (st.magic / st.quiet) + the
    # same card CFG (cfg_stamp).  A repeat writes NO card (the navv27 when=repeat line is gone).
    ck("image_build_id()" in gate_src and
       gate_src.count("image_build_id()") >= 2 and
       "0x53395847u" in gate_src,
       "navv28: the build identity folds the GXLD size word with the GX9S trailer CRC")
    ck("cfg_probe_stamp() == cfg_stamp" in gate_src and "cfg_stamp = cfg_hash(cfgbuf, n)" in gate_src,
       "navv28: a repeat compares the card CFG against the stamp the live flight parsed")
    ck("if (ls->user[3] == image_build_id()) {" in gate_src and
       "if (st.magic == 0x4E564E56u && st.quiet == 1u) {" in gate_src,
       "navv28: same build + live quiet .bss = the resident payload (tick-free repeat)")
    ck("} else if ((int)(now - ls->user[2]) >= 0) {" in gate_src,
       "navv28: the navv26/27 tick rule is kept only for the non-quiet flows")
    ck('p_file_write(LOG_PATH, "NOVA-GX9 when=repeat' not in gate_src,
       "navv28: a repeat writes NO card (the navv27 when=repeat diagnostic line is gone)")
    ck("bootgate_commit(status)" in gate_src and
       gate_src.index("bootgate_commit(status)") < gate_src.index("init_mem();"),
       "navv26: the gate commits only after payload_verify and before init_mem")
    ck("loader_status" in gate_src and "user[0]" in gate_src and "BG_MAGIC" in gate_src and
       "(status & 0x7FFFFFFFu) != 0x03E9F100u" in gate_src,
       "navv26/navv27: the gate lives in loader_status.user[] and accepts the 0x83 alias")
    # navv28: a payload_verify refusal must not be silent -- it used to leave exactly the same
    # `when=boot-lo` line as a crash right after the boot breadcrumb (a short loader read,
    # avail < gx[1], returns PV_ERR_LENGTH here).
    ck('"NOVA-GX9 when=badseal v="' in gate_src and
       gate_src.index('"NOVA-GX9 when=badseal v="') > gate_src.index("int vrc = payload_verify(gx, gx[1], avail);"),
       "navv28: a payload_verify refusal writes a when=badseal line (v=/av=/sz=/t=) instead of returning silently")
    # navv29 (2026-12-14): a cold boot's first read can leave the 40-byte trailer out of the RAM
    # image (av == size + 40, size word right, "GX9S" not there).  entry re-reads the card image
    # once through p_file_read() before refusing.
    ck('p_file_read("a:\\\\GX9LDR.BIN", (void *)gx, 0x00100000u)' in gate_src and
       gate_src.index('p_file_read("a:\\\\GX9LDR.BIN"') < gate_src.index('"NOVA-GX9 when=badseal v="'),
       "navv29: a trailer-less first read is retried with one p_file_read of the card image")
    ck("vrc == PV_NO_TRAILER && avail == gx[1] + 40u" in gate_src,
       "navv29: only the trailer-missing shape (avail == size + 40) takes the re-read")
    # navv30 (2026-12-14): LDRONCE=1 -- after ONE successful entry restore the flashed loader
    # hook at 0x0407D030 (bl 0x03E9F000) to the stock bl 0x0407C8EE (0xFC5DF7FF).  The media
    # callback (every card-writing event, incl. a Wi-Fi/Samba mount) then takes the stock path:
    # no 1 MiB fs_read, no loader, no entry() call while the quiet payload stays resident.
    # Fail-closed: only the exact hook word is replaced, and the word is read back.
    ck('"LDRONCE"' in gate_src and "cfg.ldronce = 0u;" in gate_src,
       "navv30: CFG key LDRONCE is parsed and defaults off (opt-in)")
    ck("static void loader_disarm(void)" in gate_src and
       "if (w == IDG_LOADER_STOCK) { st.ldrdis = 3u; return; }" in gate_src and
       "if (w != IDG_LOADER_HOOK)  { st.ldrdis = 4u; return; }" in gate_src,
       "navv30: loader_disarm only replaces the exact loader hook word (fail-closed)")
    ck("p_poke32(IDG_LOADER_ADDR, IDG_LOADER_STOCK);" in gate_src and
       "gx9_icache_sync_smp((void *)IDG_LOADER_ADDR, 4u);" in gate_src and
       "st.ldrdis = (p_peek32(IDG_LOADER_ADDR) == IDG_LOADER_STOCK) ? 1u : 2u;" in gate_src,
       "navv30: the disarm writes the stock word under irq_lock, syncs the I-cache and reads it back")
    ck(gate_src.count("if (cfg.ldronce) loader_disarm();") == 2 and
       gate_src.index("if (cfg.ldronce) loader_disarm();") > gate_src.index("keyhook_install()") and
       gate_src.index("if (cfg.ldronce) loader_disarm();") < gate_src.index("return (int)V_QUIET;"),
       "navv30: both entry exits (quiet / hooked) disarm the loader after the resident sites are in place")
    ck(gate_src.index("if (keyhook_armed()) keyhook_release();") < gate_src.index("init_mem();"),
       "the stale key hook is neutralised before init_mem (no garbage jumps from entry onward)")
    ck(gate_src.index("nav_lut_apply_retarget();") < gate_src.index("init_mem();"),
       "the resident LUT apply trampoline is retargeted before init_mem (same stale-literal hazard)")

    # ---- 20. rail + groups (2026-12-13) ----------------------------------
    # The rail, the group and the entry page are DATA plus one expression, so a source-level check is
    # the right oracle: it fails the moment somebody reorders PAGES[]/L1_ORDER, changes the group's
    # children, or renumbers the two pinned constants.
    group("20. rail + groups: LUT first, Colour owns its five children")
    pages_src = (HERE / "nav_pages_v4.c").read_text(encoding="utf-8")
    pm = re.search(r"static const nav_page_t PAGES\[\] = \{(.*?)\n\};", pages_src, re.S)
    ck(pm is not None, "PAGES[] is a literal table in nav_pages_v4.c")
    if pm:
        titles = re.findall(r'(?m)^\s*\{\s*"([^"]+)"', pm.group(1))
        ck(titles and titles[0] == "LUT", "PAGES[0] is LUT", titles[0] if titles else "?")
        ck(titles[:4] == ["LUT", "Interface", "Image Quality", "Video"],
           "the data pages still start LUT / Interface / Image Quality / Video", str(titles[:4]))
        ck(len(titles) == 12 and titles[11] == "Colour",
           "the Colour group is data page 11", str(titles[11:]))
    im = re.search(r"static const nav_page_info INFO\[\] = \{(.*?)\n\};", pages_src, re.S)
    ck(im is not None and im.group(1).lstrip().startswith('{ "LUT", 2 }'),
       "INFO[0] is LUT with its two rows")
    ck('{ "Colour", 0 }' in pages_src, "INFO describes the group as row-less")
    ck("static const int COLOUR_SUBS[] = { 4, 5, 6, 7, 8 };" in pages_src,
       "the group's children are Overlays/Looks/Tone/Mix/Hue (4..8)")
    ck('{ "Colour", 0, 0, COLOUR_SUBS, NA(COLOUR_SUBS) }' in pages_src,
       "the group page carries its children, not a copy of their rows")
    ck("static const int L1_ORDER[] = { 0, 1, 2, 3, 11, 9, 10 };" in pages_src,
       "the rail is 7 entries: LUT / Interface / IQ / Video / Colour / Tools / About")
    ck("int nav_page_count(void) { return NL1; }" in pages_src,
       "nav_page_count() is the rail length")
    for fn in ("nav_page_l1", "nav_page_l1_pos", "nav_page_subs", "nav_page_sub_page"):
        ck(fn + "(" in pages_src, f"group helper {fn} is implemented")
    nph_src = (HERE / "nav_pages_v4.h").read_text(encoding="utf-8")
    ck("#define NAV_MAX_PAGES 12" in nph_src, "nav_pages_v4.h: NAV_MAX_PAGES covers the group")
    ck("#define NAV_MAX_SUBS  5" in nph_src, "nav_pages_v4.h: NAV_MAX_SUBS is the largest group")
    ck("#define NAV_LUT_PAGE  0" in nph_src, "nav_pages_v4.h: NAV_LUT_PAGE is 0")
    ck("#define NAV_LUT_PAGE_IDX 0" in gate_src, "navanav.c: NAV_LUT_PAGE_IDX is 0")
    ck("#define NAV_IFACE_PAGE   1" in gate_src, "navanav.c: NAV_IFACE_PAGE is 1")
    ck("#define IFACE_PAGE 1" in ui_src, "ui.c: IFACE_PAGE is 1 (the store's four rows)")
    ck("#define MAX_PAGE      6u" in gate_src, "PAGE= spans the 7 rail entries")
    ck("ui_page_index() == NAV_IFACE_PAGE" in gate_src,
       "the store commit is pinned to the Interface page, not to a bare 0")
    ck("(cfg.page0 && cfg.page0 <= MAX_PAGE) ? (int)cfg.page0 : NAV_LUT_PAGE_IDX" in gate_src,
       "PAGE= absent means the menu opens on the LUT page")
    ck("if (pos < 0 || pos + 1 >= nav_page_count()) return 0;" in ui_src,
       "ui_page_next() clamps at the last rail entry (no wrap)")
    ck("nav_page_sub_page(ui_page, ui_sub)" in ui_src,
       "ui.c resolves the displayed page through the group's selected child")
    ck("int ui_sub_step(int delta)" in ui_src and "st.subsw++" in gate_src,
       "L2 UP/DOWN switches the group's sub-page and is counted (subsw=)")
    ck(b"subsw=" in raw, "subsw= log token is in the image")


    bss = syms.get("__bss_end", {}).get("value", 0) - syms.get("__bss_start", {}).get("value", 0)
    print(f"\n[info] size={len(raw)} B  _end=0x{end:X}  bss={bss} B  "
          f"margin_to_slot_end={SLOT_END - end} B")
    print(f"\n{CHECKS} checks, {FAILS} failed")
    return 0 if FAILS == 0 else 1


# independent Thumb-2 B.W T4 codec (NOT check_hookdraw's, so one bug cannot pass both)
def check_ui_enc_bw(at, to):
    off = (to & ~1) - (at + 4)
    if off < -0x1000000 or off > 0xFFFFFE:
        return None
    o = off & 0x1FFFFFF
    s = (o >> 24) & 1
    i1 = (o >> 23) & 1
    i2 = (o >> 22) & 1
    h1 = 0xF000 | (s << 10) | ((o >> 12) & 0x3FF)
    h2 = 0x9000 | ((~(i1 ^ s) & 1) << 13) | ((~(i2 ^ s) & 1) << 11) | ((o >> 1) & 0x7FF)
    return struct.pack("<HH", h1, h2)


def check_ui_dec_bw(b, at):
    h1, h2 = struct.unpack("<HH", b[:4])
    if (h1 & 0xF800) != 0xF000 or (h2 & 0xD000) != 0x9000:
        return None
    s = (h1 >> 10) & 1
    j1 = (h2 >> 13) & 1
    j2 = (h2 >> 11) & 1
    i1 = 1 - (j1 ^ s)
    i2 = 1 - (j2 ^ s)
    imm = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
    if imm & (1 << 24):
        imm -= 1 << 25
    return (at + 4 + imm) & 0xFFFFFFFF


if __name__ == "__main__":
    sys.exit(main())
