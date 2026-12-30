/* navanav.c -- novanav.c (novahold's frozen page made interactive) plus the activate model: SET in
 * the list cycles the selected row's value and applies it immediately (navv8, after LumiMod/Luminol's
 * s5_ui_mgr.c: no modal EDIT, no confirm press), while a selection move still repaints only the two
 * rows.  Provenance: this file is port/gx9/novanav/novanav.c plus the interaction section (search
 * "the activate model"), and everything else -- the freeze, the stub, the fail-closed
 * install ladder, the band renderer, the page, the log, the card contract, the key poll -- is that
 * payload's code, unchanged.  With KEYADDR absent (or 0) the interaction section is not entered at
 * all: no load, no branch into it, pixel-identical output (novahold's own three suites prove it).
 * check_navv4.py rebuilds this file from navv3/navanav.c by applying v4-edits.patch and compares
 * bytes, so "navv3 + the four navv4 changes, nothing else" is a hash, not a promise.
 *
 * navv3 added two things on top of navv2, both data-driven and both OFF or inert by default, so
 * navv2's behaviour -- and every test that pins it -- is the default:
 *   A. PAGES.  ui.c's page model now comes from the navlib page model (4 pages / 17 rows / 76
 *      values).  KEY_PREV / KEY_NEXT are CFG bit masks that flip the page; both default to 0
 *      because the GX9's LEFT/RIGHT masks have NOT been measured (only UP/DOWN/SET/MENU and Fn2
 *      have), and a mask guessed into the key word would fire on whichever key happened to share
 *      the bit.  With both 0 the payload never calls ui_page_next(): it is navv2, bit for bit.
 *      A flip is a WHOLE page (title, rows, card), so it recomposes -- never a two-row repaint.
 *   B. ACCENT.  The Accent colour row now selects one of pages.c:254-255's four accents (ui.c),
 *      so the row really recolours the page instead of only changing the word it shows.
 *
 * navv4 (this directory) = navv3 + four documented changes, recorded in v4-edits.patch and
 * verified by check_navv4.py (base + patch == this file, byte for byte):
 *   C. PAGE KEYS ARE FOCUS MOVES.  KEY_PREV/KEY_NEXT move the focus column (L1 -> L2 -> list);
 *      UP/DOWN act inside the focused column.  (v4's EDIT-mode page gate is gone with EDIT.)
 *   D. FIRST-LOAD STORE SEMANTICS.  On a card without a:\NOVAUI.CFG the page shows ui.c's defaults
 *      (Language=1) while the store's defaults are 0.  v3 wrote LANG_IDX=0 on the first save even
 *      though the operator saw 1.  navv4 adopts the page's values as the store baseline at load
 *      (no dirty bit) and a SET confirm commits them; an untouched card still writes no file, a
 *      SET->SET confirm writes the four values the page shows.  See nav_store_v4.h.
 *   E. MENU CONTENT.  ui.c's model is navv4/nav_pages_v4.c: navv3's 4 pages / 17 rows / 76 values
 *      plus pages 4 Video (8 rows) and 5 Overlays (3) from pages.c:185-204,270,273 -- 6 pages /
 *      28 rows / 121 values.  The base four pages are not forked: the build applies a stored patch
 *      to navlib/nav_pages.c.
 *   F. OSDOFF (CFG, default 0).  OSDOFF=1 patches the display visibility applier (0x0407F9AA) via a
 *      28-byte trampoline after the swap stub and clears v[8] for the LCD output only, which turns
 *      the camera's OSD plane (AF grid / four arrows) off while our frozen frame stays up.  v[7]
 *      (our UI plane), v[1..3] and v[9] are never touched.  Arming forces one real builder pass to
 *      capture the firmware's own 11-word record, then replays it through the patched entry; the
 *      release path replays it back and restores the applier.  OSDOFF=0 installs nothing.
 *      Evidence: reports/osd-deep-2026-12-08.md, navv4/osd_off.c, test_navv4_osdoff.py.
 *
 * WHY SET ACTIVATES (and not upstream's left/right change):
 *   menu.c:569 changes an item with LEFT/RIGHT while UP/DOWN move the list, i.e. upstream needs two
 *   axis pairs.  The GX9 payload has ONE measured direction pair (UP=0x08, DOWN=0x10) plus MENU/SET
 *   (0x1000), Fn2 (0x80) and AE-LOCK (0x400).  navv8 takes Luminol's answer: SET in the list
 *   cycles the value and applies it at once (TOGGLE/ENUM there is exactly our wrap cycle), AF/AE
 *   steps back one value (their DIAL_L), and <> only navigates the columns.  There is no edit
 *   latch, no confirm press and no cancel -- changing a value is one keypress, undoing it is one
 *   AF/AE press the other way.  BACK (Fn2) releases the hold from anywhere, as before.
 *
 * WHAT AN ACTIVATION COSTS (measured by the test, reported in the log):
 *   one value step recomposes the bands the row crosses and presents exactly one rectangle (row:
 *   the list column).  It never touches the other rows, the top bar, the hint row or the rails.
 *
 * navv9 (2026-12-13) -- the TRIGGER.  QUIET=1 loads silently: the payload validates, loads the
 * store and the image side, arms the resident key hook, and leaves the display alone (no settle
 * sleep, no scan-out wait, no swap hook, no compose, no fuse).  The menu is summoned by the same
 * >=600 ms AF/AE hold as the post-close re-open (nav_keyhook_event -> nav_reopen).  QUIET needs
 * PERSIST=1 and defaults to 0, so the shipped auto-popup stays the default behaviour.
 * DEF_SETTLE_MS also dropped 3000 -> 1000: the WAIT poll and PIXGUARD are the real readiness
 * gate, the sleep is only a pad (SETTLE= in the card CFG overrides it).
 *
 * navv10 (2026-12-13): the summon threshold is now AFLHOLD= ms (default 500, was a fixed 600
 * that most "half-second" presses missed), and the PROBE-2 key-hook counters are finally wired
 * (kh0/khkw/khaf/khhit/khrc/khmax) -- they had been declared and printed but never incremented.
 */
/* novanav.c -- NOVAHOLD's frozen page, made INTERACTIVE: one key word per suppressed exchange,
 * decoded through card-configurable bit masks, moves the selection and repaints exactly the two
 * rows a move touches.  Provenance: this file is port/gx9/novahold/novahold.c plus the interaction
 * section (search "INTERACTION"), and everything else -- the freeze, the stub, the fail-closed
 * install ladder, the band renderer, the page, the log, the card contract -- is that payload's code,
 * unchanged.  With KEYADDR absent (or 0) the interaction section is not even entered: no load, no
 * branch into it, pixel-identical output.  That is asserted by running novahold's own three test
 * suites against this binary (build_novanav.sh step 7).
 *
 * = WHAT THIS ADDS (and what it deliberately does not) =
 *   1  KEY POLL   CFG KEYADDR=0x....  Each suppressed exchange executes exactly ONE
 *                 p_peek32(KEYADDR) (hook_swap, the only call site) and compares it with the word
 *                 latched at install.  Unchanged => one compare and nothing else: no compose, no
 *                 present, no cache work.  The default KEYADDR is the MEASURED word 0x062191A8, so an
 *                 empty card is already interactive; KEYADDR=0 in the CFG is the off switch and does
 *                 not even execute that load.
 *   2  DECODE     CFG KEY_UP / KEY_DOWN / KEY_SET / KEY_BACK (/ KEY_AFAE) are bit masks.  Only 0->1
 *                 edges are events (a held key does not repeat; a release is not an event), and only
 *                 bits in the current masks count.  The defaults are the MEASURED GX9 values of
 *                 2026-12-07 (see the DEF_KEY* block below): the card works out of the box, and
 *                 every value can still be overridden key by key from the card.
 *   3  MOVE       UP/DOWN move `sel` (0..3, clamped at the ends) and repaint ONLY the old and the
 *                 new row: the rectangle ui_row_box() names, band by band, with a rectangular
 *                 present that copies gfx.c:362 g_present's OSD conversion but no pixel outside the
 *                 two rows.  The right-hand preview card is NOT repainted (it is outside the two
 *                 rows by construction) -- see reports/novanav.md 6 for why and what it costs.
 *   4  EXIT       KEY_BACK releases the hold through the SAME path the FRAMES/HOLD budget uses
 *                 (unhook() + log_final() + return 0 = this exchange runs for real), so the freeze
 *                 ends exactly as novahold's does.  HOLD= still releases on its own.
 *   5  LOG        keys= (decoded events), sel= (live selection), keyaddr=, plus keybad= / keyreads=
 *                 / redraws= / navbands= / fullsel= so a card log is evidence, not a claim.
 *
 * = FAIL-CLOSED (unchanged from novahold, plus one new check) =
 *   The key address is validated before the first load: 0x04000000 <= KEYADDR < 0x40000000 and
 *   word-aligned.  Anything else is switched off (keybad=1, keyaddr=0) instead of being read -- a
 *   fault inside the swap hook would kill the GUI task, which is worse than a dead key.  A key
 *   address that IS in the RAM window but unmapped cannot be checked here: the operator supplies it
 *   after locating it, and reports/novanav.md 5 says so.
 *
 * = (novahold, unchanged) THE ORDER (install -> render, never render -> install) =
 *   If we painted first, a real exchange between "paint" and "install" would move our frame to
 *   the back / put the firmware's frame on the screen, and the freeze would then preserve the
 *   FIRMWARE's frame. Arming first makes "front" stable, so the buffer we paint is the buffer
 *   being scanned (frame-hook.md 5.4 / hookdraw.c entry()).
 *
 *   One race the DISPHOLD entry has and this one does not: DISPHOLD reads the surface record,
 *   then runs a ~1 s PROBE, then arms, then paints the front pointer read BEFORE the probe. Any
 *   real exchange in that window leaves it painting the back buffer (the screen keeps showing
 *   the firmware's frame; the log would still say HOOKED). NOVAHOLD re-reads the record AFTER
 *   arming (step 5 below) and paints that front, so the paint target cannot be stale.
 *
 * = (novahold, unchanged) RELEASE (no buf_copy) =
 *   When FRAMES/HOLD runs out -- or KEY_BACK is pressed -- we restore the funnel's 4 bytes and
 *   return 0, so THIS exchange runs for real: eglSwapBuffers + the driver submit + `*idxp = new
 *   index`. The buffer that comes to the screen is the firmware's own back buffer, which the GUI
 *   task kept drawing into while we held (the front never changed, so "back" never changed
 *   either). That is exactly DISPHOLD's verified release (reports/frame-hook.md 5.4, 8.1) -- no
 *   copy, no sleep, no window in which we write a buffer the GPU is about to scan.
 *
 * = (novahold, unchanged) WRITES (RAM only) =
 *   4 bytes at the funnel 0x0480A442, 48 bytes at the loader slot's padding 0x03E9F098, 720x480
 *   pixels of ONE scan-out buffer (the record's front) -- plus, on a selection move, the two rows
 *   it repaints (a 468x86 px rectangle each, inside that same front buffer) -- our own .bss, and
 *   up to two card log writes (a:\\NOVAHOLD.LOG, truncate-write, one at install + one at release).
 *   No flash, no UPD, no 0x70, nothing at/above 0x40000000. Power cycle restores everything.
 *
 * = (novahold, unchanged) FAIL-CLOSED install ladder =
 *   Nothing is patched until the funnel's 4 bytes, its neighbour, its literal, its only caller,
 *   the loader slot word and the 104 B of stub padding all match, and the B.W decodes back to the
 *   stub; after writing, both the stub and the site are read back. The record must name exactly
 *   the measured buffer pair, and the buffer we are about to overwrite must still look like
 *   pixels (2048-sample guard, the same one NOVAUI used on the camera). Any mismatch => not one
 *   byte written (or the site restored) + REFUSE log.
 */
#include "plat_gx9.h"
#include "gfx.h"                 /* upstream renderer API (repo/developer/src/gfx.h)  */
#include "sites.h"               /* every firmware address + its evidence, copied      */
#include "ui.h"
#include "nav_store_v4.h"
#include "nav_lut.h"            /* navv6: LUT page selection (LUT_IDX) */       /* navv4: navlib/nav_store.c + adopt/commit (a:\NOVAUI.CFG)          */
#include "lut3d_exp/lut_hook.h"  /* navv15: LUT3D_HOOK call-site experiment (default off) */
#include "osd_off.h"            /* navv4: camera OSD plane switch (CFG OSDOFF=0/1)                    */
#include "smp_cache.h"          /* 2026-12-09: all-core I-cache sync for every code patch             */
#include "keyswallow.h"          /* navv4: mute the camera's own key/touch consumers (CFG SWALLOW=)   */
#include "native_gx9.h"         /* navv6 N1: run jobs in the firmware's UI task (CFG UIHOOK=)        */
#include "keyhook.h"            /* N12: resident key hook at 0x041B5C12 (CFG PERSIST=)        */
#include "canary.h"             /* navv31: O18 canary probe at the same site (CFG CANARY=)     */
#include "fuse.h"                /* navv15: crash fuse A:\GX9BOOT.RUN (CFG FUSE=)              */
#include "idgate.h"              /* navv15: pre-install identity gate (CFG IDGATE=)             */
#include "payload_verify.h"      /* navv6: GX9S trailer self-check (payload_seal.py)            */
#include "pix_guard.h"          /* navv4: first-compose pixel readiness gate (CFG PIXGUARD=)  */
#include "../luminol/s5_fw_api_gx9.h"   /* navv24: the read-only OpenVG API probe        */
#include "nav_float.h"          /* navv23: the LUT floating card (Luminol picker port)        */
#include "nav_vg_state.h"       /* navv25: the complete OpenVG state bracket (P2 fix)          */
#include "keyfilter.h"          /* navv4: selective key filter at the record_writer entry      */

/* 2026-12-13: the Luminol layout uses the full 864x480 panel.  gfx_wide.c compiles the upstream
 * renderer with the same width; the band buffer, present and hash below follow SCR_W. */
#undef SCR_W
#define SCR_W 864

/* clean+invalidate, ARM mode (even address): only to drop stale cache lines before READING a
 * buffer the GPU may have rewritten (the INTACT probe). Never in the paint path. */
static void (* const dc_clean_inv)(void *, u32) = (void (*)(void *, u32))FW_DCACHE_CLEAN_INV;

/* ---------------------------------------------------------------------------
 * geometry / card contract
 * ------------------------------------------------------------------------- */
#define BAND_H     16                               /* 2026-12-15: 48 -> 16 (self-relocation BSS cut; BANDS 10 -> 30) */
#define BANDS      (SCR_H / BAND_H)                 /* 480/16 = 30 */
#define MAX_STRIDE 8192u
#define BYTES_PX   4u

/* ONE backslash after "a:" is what the firmware file system expects: every payload that has run
 * on the camera uses `a:\NAME.EXT` (payload_ramdump.c:51, min.c, nvui.c...). The DISPHOLD source
 * has `a:\\HOOKDRAW.CFG` -- two backslashes in the image -- which is why this payload does not
 * reuse that constant verbatim. */
#define CFG_PATH   "a:\\NOVAHOLD.CFG"               /* the card contract of novahold, unchanged */
#define CFG_ALT    "a:\\HOOKDRAW.CFG"               /* fallback: the L1/L2 card still works */
#define LOG_PATH   "a:\\NOVAHOLD.LOG"               /* same name on purpose: novahold's own suites
                                                     * read it, and running them against THIS
                                                     * binary is the KEYADDR=0 regression gate. */

/* navv9: 3000 -> 1000 ms (user: speed the load up).  The sleep is only a pad before the REAL
 * readiness gate -- the WAIT loop polls the scan-out record and PIXGUARD re-checks the front
 * buffer -- so 1 s keeps the race cover and loses the dead time.  SETTLE= in the card CFG
 * overrides this (and the card pack spells SETTLE explicitly, so a card edit is what changes
 * an in-the-field camera). */
#define DEF_SETTLE_MS 1000u
#define DEF_FRAMES    300u                          /* suppressed exchanges before release */
#define DEF_HOLD_MS   15000u                        /* ... or this many ms, whichever first */
/* The panel's visible plane is 864x480 while NOVA's page is 720x480: measured on hardware
 * (PL0 w=864 h=480 in out/hwlogs/20261206/L3-zh-NOVAHOLD.LOG, and the operator saw the page cover
 * about 80% of the screen).  ui.h:17 records the earlier decision to leave those 144 px alone, which
 * left a fragment of the firmware UI on the right edge.  PANELW=864 fills that strip with the page's
 * own background so the page reads as one surface; PANELW=0 restores the old behaviour. */
#define DEF_PANELW    864u    /* ON: the probe flight (2026-12-06) proved the panel shows the
                              * 864x480 plane 1:1 with no scaling -- the magenta frame at buffer x=864
                              * sits exactly on the screen edge, and filling 0..863 did NOT shrink
                              * anything (flight 4's shrink was a camera state, not the fill). */
#define DEF_WAIT_MS   10000u   /* bounded wait for the scan-out record after the settle */
#define POLL_MS       250u
#define DEF_REPAIR     1u                       /* re-compose when the frozen frame is damaged */
/* navv19 transplant: every N suppressed exchanges rewrite the final section of the card log.
 * A menu-open shutdown used to lose every counter because log_final() only ran on Fn2. */
#define LOG_PERIOD_FRAMES 200u
#define DEF_RERENDER  0u                            /* 0 = paint once (see the header)     */
#define MAX_FRAMES    6000u
#define MAX_HOLD_MS   60000u
/* navv4 AWAY (feat/away-linger): HOLD's 60000 ms ceiling is why the page disappears for good after a
 * minute -- the release path calls unhook(), and from that moment no NOVA code runs on the swap path
 * at all, so nothing can watch for a key that would bring the page back.  AWAY=1 changes ONLY the
 * release path: instead of unhooking, the hook stays installed in a "hidden" state that draws
 * nothing, never touches the surface record and reads exactly one key word per exchange.  A press
 * matching AWAYKEY rebuilds the budget and the page returns.  AWAY=0 (the default) keeps the shipped
 * behaviour byte for byte: st.away stays 0, so hook_swap's new guard is one compare that never
 * branches.  AWAYMAX is the fail-closed ceiling -- when it expires the hook is removed even from
 * AWAY, so a wedged key word can never leave the funnel patched forever. */
#define DEF_AWAY_MS   600000u                       /* 10 min in AWAY, then unhook  */
#define MAX_AWAY_MS   3600000u                      /* 1 h hard ceiling            */
#define DEF_AWAY_KEY  0x00000408u                   /* AF/AE LOCK | KEY_BACK       */
#define MAX_RERENDER  6000u
#define PROBE_N       60u

/* ---- the interaction contract (novanav) ----
 * KEYADDR=0 (explicit) means "no key word exists": the poll is behind `if (cfg.keyaddr)`, so not one
 * load is executed and the payload is novahold.  A configured address must be a word in the RAM
 * window; anything else is switched off (KEYBAD) instead of read, because a fault inside the swap
 * hook takes the GUI task down.  SEL= picks the row the page is COMPOSED with (0 = Language, the
 * novahold screenshot); it also gives the tests a full-page oracle for a partially repainted row.
 * No address-shaped guard constants here on purpose: key_setup() tests the top six address bits, so
 * neither 0x04000000 nor 0x40000000 (a project red line) exists in the image as a constant. */
#define MAX_KEYADDR   0xFFFFFFFFu
#define MAX_SEL       15u

/* ---- the activate model (navv8, taken from LumiMod/Luminol's s5_ui_mgr.c) ----
 * There is no modal EDIT.  One key word, three focus columns: UP/DOWN acts inside the focused
 * column; LEFT/RIGHT moves L1 -> L2 -> list and back; SET enters the next column -- and in the
 * LIST it activates the row: the value cycles (+1, wrap) and is applied IMMEDIATELY (the store
 * commit / LUT write that the old SET-confirm used to run).  AF/AE is the fine step back (-1),
 * Luminol's DIAL_L analogue on this body.  Only BACK in L1 releases the hold; BACK deeper in the
 * menu releases it too (Fn2 is "exit", the columns are entered and left with <>/SET).
 * Mask 0 is still "this key does not exist", so a card can ship SET-less.
 * The state is file-scope (not inside hstate) on purpose: the test reads nav_edits straight out of
 * RAM, i.e. the live count, not the log snapshot taken at install/release. */
#define FOCUS_L1      0
#define FOCUS_L2      1
#define FOCUS_LIST    2
static int nav_focus;                        /* 0 = L1 page rail, 1 = L2 bucket rail, 2 = list     */
int nav_edits;                               /* activations that changed a value                  */
int nav_fullval;                             /* value index of the last FULL page composition      */
#define MAX_PAGE      6u                     /* navv7: the L1 rail has 7 entries, i.e. 0..6         */
/* navv6: the LUT page's index.  navanav.c deliberately does not include nav_pages_v4.h (it talks to
 * the model through ui.c only), so the index is named here; check_navv4.py asserts it matches.
 * 2026-12-13: the LUT page is FIRST, so the menu opens on it and the Interface page -- which owns
 * the four persistent settings (Language / Menu style / S9 guide / Accent) -- moved to page 1. */
#define NAV_LUT_PAGE_IDX 0
#define NAV_IFACE_PAGE   1
/* ui.c: seed a value on a page that is not necessarily current (the page model copies its values
 * once at ui_init(); the LUT rows come from the image side, not from the static seed). */
extern int ui_value_set_page(int page, int row, int v);

/* ---- the measured key word (2026-12-07, eight hardware dumps) ----
 * 0x062191A8 is the first word of the firmware's key-scan structure.  It read 0 in five idle dumps;
 * holding UP gave 0x08, DOWN 0x10, MENU/SET 0x1000 and AE-LOCK 0x400, and only +0x00/+0x01 of the
 * 0x50 bytes around it moved -> one clean "currently held" mask word, not a counter or a queue.
 *   [O] KEYADDR 0x062191A8, KEY_UP/DOWN/SET/AFAE measured.
 *   [D] KEY_BACK 0x80 = upstream GX80's K_FN2 (repo/developer/src/plat.h:45) -- NOT measured on the
 *       GX9; it is a default the card can override, and the log prints the value actually in force.
 * READ ONLY: this word is the firmware's key state.  Writing it would fake a key press; nothing in
 * this payload writes it, and test_novanav_keys.py K9 hooks memory WRITES for the whole session and
 * asserts zero.
 * Holding a key keeps the bit set, so "the word changed" fires on press and release only: no repeat.
 * If a later round wants press-and-hold scrolling it has to time it here with p_ticks() (reports/
 * novanav.md 6.5 names the exact insertion point) -- the firmware gives no key-repeat event. */
#define DEF_KEYADDR   0x062191A8u
#define DEF_KEY_UP    0x00000008u
#define DEF_KEY_DOWN  0x00000010u
#define DEF_KEY_SET   0x00001000u
#define DEF_KEY_BACK  0x00000080u
#define DEF_KEY_AFAE  0x00000400u

#define SAMPLES       2048u
/* 2026-12-09: the camera's OSD text/icons are anti-aliased, so alpha is not only 0/0xFF.  A
 * valid live OSD frame measured pixa=1393/2048 = 68% (v3 log); the old 90% threshold REFUSEd it.
 * 50% still rejects YUV/blank planes, which sit near 0%. */
#define ALPHA_PCT     50u

#define C_MAGENTA RGB(0xFF, 0x00, 0xFF)

#define V_REFUSE    0u
#define V_HOOKED    1u
#define V_PROBEONLY 2u
#define V_QUIET     3u                 /* navv9: loaded silently, waiting for the AF/AE summon */

/* why codes: 0x1x = the frame/record we were given, 0x2x = the mechanism we were going to install.
 * 0x11-0x15 and 0x21-0x28 are DISPHOLD's (same meaning); 0x16 is NOVAUI's pixel guard. */
#define WHY_SCR     0x11u     /* not one of the two screen entries                     */
#define WHY_REC     0x12u     /* S is not a plausible pointer                          */
#define WHY_GEOM    0x13u     /* w/h/stride/index/buffers inconsistent                 */
#define WHY_PAIR    0x14u     /* the pair is not the measured {0x09DB0800,0x09A2C800}   */
#define WHY_RANGE   0x15u     /* outside the RAM window / would touch 0x40000000       */
#define WHY_PIX     0x16u     /* the front buffer does not look like pixels (guard)     */
/* 2026-12-09: recent card inserts REFUSEd with 0x16 even in live view.  Retry the guard
 * for up to 5 s and log the sample counters; a single sample at t0+SETTLE can catch a
 * front buffer that has not been painted since the mount callback paused the display. */
#define PIX_RETRY_MAX 20u     /* 20 x 250 ms */
#define PIX_RETRY_MS  250u
#define WHY_FUNNEL  0x21u     /* the funnel, its literal or its neighbour changed      */
#define WHY_SLOT    0x22u     /* the loader slot or the 104 B stub padding is not ours */
#define WHY_SITE    0x23u     /* the hook site's own bytes changed                     */
#define WHY_BLOB    0x24u     /* the embedded stub blob is not the shape we expect     */
#define WHY_ENC     0x25u     /* the B.W could not be encoded / decoded back           */
#define WHY_READBK  0x26u     /* stub read-back mismatch                               */
#define WHY_VERIFY  0x27u     /* site read-back mismatch (original restored)           */
#define WHY_THUMB   0x28u     /* a firmware entry would be called even (ARM state)     */
#define WHY_PRESENT_A 0x29u   /* present site A's BL word changed                     */
#define WHY_PRESENT_B 0x2Au   /* present site B's BL word changed                     */

/* navv15: the pre-install safety gates.  The numeric codes intentionally sit above every
 * navv14 mechanism code (0x11..0x28) and are shared with navv15's log vocabulary. */
#define WHY_FUSE     0x31u    /* the crash counter refused (fail>=3 or corrupt file)   */
#define WHY_SAFEFILE 0x32u    /* A:\GX9SAFE.TXT is on the card                         */
static const char *refuse_name(u32 w);
#define WHY_CFGOVER  0x37u    /* the card's CFG is longer than cfgbuf: refuse, never half-read */

extern const u8 stub_h_blob[], stub_h_blob_end[];
extern const u8 stub_p_blob[], stub_p_blob_end[];
#define STUB_H_HOOK_OFF   0x24u
#define STUB_H_SITE_OFF   0x28u
#define STUB_H_CONT_OFF   0x2Cu
#define STUB_P_HOOK_OFF   0x18u

#define THUMB(fn) (((u32)(void *)(fn)) | 1u)

/* ---------------------------------------------------------------------------
 * state (one copy of what NOVAUI kept in its cfg_t and DISPHOLD in hstate)
 * ------------------------------------------------------------------------- */
typedef struct {
    u32 magic;
    u32 frames;                  /* exchanges routed through the hook            */
    u32 suppressed;              /* exchanges turned into a no-op                */
    u32 skipped;                 /* exchanges the hook let through (bad record)  */
    u32 eglw;                    /* eglWaitClient calls                          */
    u32 rerenders;               /* full page re-renders inside the hook         */
    u32 rr;                      /* suppressions left until the next re-render   */
    u32 intact_n, intact_ok;     /* frozen frame still ours on the sample grid   */
    u32 repairs;                 /* damaged samples re-composed instead of logged */
    u32 cleaned;                 /* previous flight's stub cleaned off the padding */
    u32 pix_tries;               /* navv4 PIXGUARD: swaps spent waiting for a pixel-looking front */
    u32 pixzero, pixones, pixalpha, pixuni;   /* the last sample counters (log pixz/pixo/pixa/pixu) */
    u32 kfst;                    /* navv4 KEYFILTER: install status (log kf=)                     */
    u32 kf_grace;                /* navv9: keyfilter kept for the exit Fn2 until key-up (log kfg=) */
    u32 kf_t, kf_zero_t;         /* grace start / first fully-released sample                      */
    u32 open_t;                  /* p_ticks() at the last successful reopen                        */
    u32 open_wd;                 /* invisible-session watchdog hits (log rwd=)                     */
    u32 logper;                  /* suppressed exchanges since the last periodic log (navv19)     */
    u32 reopening;               /* 1 = this install() is a re-summon from the key task: skip SETTLE */
    u32 waited;                  /* ms spent polling for the scan-out record */
    u32 idxflip;                 /* times the record's front index differed from the latched one */
    u32 hb[BANDS];               /* g_band_hash of each composed band (log)       */
    u32 hb_osd[BANDS];           /* hash of what we actually left in the framebuffer */
    u32 rep_bands;               /* bands re-composed (band-level repair)          */
    u32 keyword;                 /* last key word read (latched at install, then per exchange) */
    u32 keyev;                   /* decoded key events (press edges that hit a configured mask)  */
    u32 keyreads;                /* p_peek32(KEYADDR) calls made by the per-exchange poll        */
    u32 redraws;                 /* two-row repaints (a move that actually changed the selection)*/
    u32 navbands;                /* bands recomposed by those repaints                            */
    u32 fullsel;                 /* sel of the last FULL page composition (log: fullsel=)         */
    /* navv3: the page model.  A page flip and a list-window scroll both change EVERY row, so both
     * recompose and are counted apart from the two-row repaint -- the log has to be able to say
     * which of the three paths a key press took. */
    u32 pagesw;                  /* L1 page switches                                              */
    u32 subsw;                   /* group sub-page switches (navv7: UP/DOWN in L2)                */
    u32 scrolls;                 /* selection moves that scrolled the visible window              */
    u32 fullpage;                /* page of the last FULL page composition (log: fullpage=)       */
    /* navv4 OSDOFF: requested (CFG), actually armed at install, and the last install code.  The
     * "armed" bit is sticky for the log so osdoff=1 still names what the flight asked for after
     * the release path has already disarmed it; osdarm= is the live state. */
    u32 osdreq;                  /* CFG OSDOFF (0/1)                                            */
    u32 osdoff;                  /* 1 = osd_off_install() succeeded                            */
    u32 osdarm;                  /* 1 = the filter is armed right now                          */
    u32 osdst;                   /* last OSD_* status code (0 = ok)                            */
    /* navv4 SWALLOW: kswreq= what the card asked for, kswinst= the bits actually patched and
     * read back, kswst= the install/restore code (0 = ok), kswq= 1 when the release wait saw a
     * quiet firmware before restoring (keyswallow.h, "RELEASE ORDER"). */
    u32 kswreq, kswinst, kswst;
    u32 lutst;                   /* navv6 LUT: nav_lut_img_install() code (0 = armed)          */
    u32 apst;                    /* navv6 LUTAPPLY: nav_lut_apply_install() code (0 = armed)    */
    u32 l3d_why, l3d_rel;        /* navv15 LUT3D_HOOK: install / release code                  */
    u32 uist;                    /* navv6 N1 UIHOOK: ui_hook_enable() code (0 = armed)          */
    u32 uitk;                    /* navv6 N1 UITEST: ticket of the no-op job (0 = not queued)   */
    u32 lutw;                    /* navv6 LUTWRITE: nav_lut_apply_kind0() result (1 = wrote)   */
    u32 lw2;                     /* navv6 LUTWRITE=2: kind=1-from-template result             */
    u32 t0, done, logged_entry, logged_final;
    u32 lutstr_dirty;            /* 1 = the strength rung changed; write NOVAUI.LUT at release */
    /* 2026-12-12: left = the sites a PREVIOUS flight left patched and this boot restored
     * (LEFT_* bits, see leftover_recover()). */
    u32 left;
    /* 2026-12-13: stale = the previous flight's leftover hooks met THIS boot and gave the camera
     * back silently (bit0 the swap hook, bit1 the OSD filter); it is read before init_mem() and
     * lives in prev_stale.  prev_open = the previous flight was still open when the camera went
     * off -- the menu-open power-off that used to come up with a white live view. */
    u32 stale, prev_stale, prev_open;
    /* navv9: what the PREVIOUS flight's resident key hook saw (read before init_mem, logged on
     * the NEXT boot -- the only way to diagnose a first cold boot that never wrote a final log). */
    u32 prev_kh_n, prev_kh0, prev_kha, prev_khh, prev_kh_rc, prev_done;
    /* navv9: a summon that was requested before the display record was readable.  The key hook
     * retries the reopen when the record appears instead of swallowing the hold for the flight. */
    u32 summon_pending, summon_t, summon_last, summon_tries;
    /* navv9: 1 = this flight loaded silently (QUIET, waiting for the summon), 2 = QUIET was
     * asked but ignored (no PERSIST key hook to summon with).  Logged as quiet=. */
    u32 quiet;
    /* navv4 AWAY: away=1 while the hook is installed but hidden (see MAX_HOLD_MS's note).
     * t_away = when AWAY began (the AWAYMAX clock), awayf = exchanges spent in AWAY,
     * away_n = how many times we entered AWAY, awake = how many times a key brought us back,
     * dead = the funnel no longer holds our patch (give up, never touch it again),
     * repaint = the page must be composed again on the next visible exchange. */
    u32 away, t_away, awayf, away_n, awake, dead, repaint;
    /* N12 resident key hook: khreq= what the card asked for, keyhook= install code (0 = armed,
     * 0xFF = not asked), kh_n= keyhook_wrap calls, kh_armed= a full release was seen since the
     * menu closed (so a held summon key is a fresh press), kh_hold/kh_t= the current hold,
     * reopen_n/reopenf= successful/failed menu re-opens. */
    u32 khreq, keyhook, kh_n, kh_armed, kh_hold, kh_t, reopen_n, reopenf;
    /* 2026-12-12 key capture: the swap hook samples KEYADDR once per exchange, so a press that
     * starts and ends between two sampled exchanges is silently lost ("sometimes a key does
     * nothing").  The resident key hook runs on every firmware key scan (5x per tick); latch the
     * 0->1 edges it sees here and let the menu consume them on the next exchange.
     * kh_prev = the word the key hook last saw, kh_press = edges not yet consumed. */
    u32 kh_press, kh_prev;
    /* PROBE-2 (2026-12-12): why a re-summon did not happen.  Eight rounds of "it just
     * does not come back" with no number to look at, so count exactly where the chain
     * stops:  kh_seen0 = kw==0 observed (the arm condition), kh_kw = last non-zero word
     * seen while done, kh_af = KEY_AFAE was down, kh_hits = holds that reached
     * KH_HOLD_MS, kh_rc = last nav_reopen() result.
     * navv10: the counters are wired at last (they had been declared and printed but never
     * incremented -- which is why eight "it just does not come back" rounds stayed invisible),
     * and kh_holdmax records the longest hold attempt in ms: "the press was too short" vs
     * "the press was long enough but the chain broke" is now one number. */
    u32 kh_seen0, kh_kw, kh_af, kh_hits, kh_rc, kh_holdmax;
    u32 patched, orig, stub_len;
    u32 rec, scr, surf, idx, stride, w, h, front, back;
    /* PROBE-1 (2026-12-12): what the graphics plane (sel=6 -> table slot 0) points at
     * AFTER the first compose, whether that equals the buffer we painted, and how many
     * later exchanges saw it move away.  Read-only.  This is the question the restart
     * blank screen has been stuck on: the firmware re-points the plane from
     * 0x47F2032 / 0x47F328C on display-mode changes (reports/plane-present.md 2.6), and
     * a restart IS a display-mode change.  pl0m=1 right after paint but pl0n>0 later
     * would name the culprit outright. */
    u32 pl0_after, pl0_match, pl0_mis, pl0_x, pl0_first;
    u32 h_exp, composed, h_band;
    u32 why, verdict;
    /* navv23 (2026-12-13): the LUT floating card's counters.  fl_frames = exchanges the card
     * was drawn in, fl_px = pixels blended, fl_ms = the last frame's p_ticks() cost. */
    u32 fl_frames, fl_px, fl_ms;
    /* navv24: the GAPIPROBE answers (see cfg_t's note).  Latched on the first exchange. */
    u32 gap_ctx, gap_api, gap_ready, gap_done, gap_frames, gap_eglw;
    /* navv24: GAPIVG's answers -- vgGeti(VG_MATRIX_MODE) and vgGetError() after the probe. */
    u32 gap_vgmode, gap_vgerr;
    /* navv24: VGRECT's result.  vgstep: 0 not attempted, 1 called, 2 drew, 3 no paint.
     * vgret = vg_rect_try()'s return. */
    u32 vgstep, vgret;
    /* navv24: GAPISURF's answers.  gsdmatch = 1 when eglGetCurrentSurface(EGL_DRAW) equals the
     * record's surface -- i.e. the EGL state at this point belongs to the display we drew on. */
    u32 gs_gerr, gs_draw, gs_read, gs_es, gs_vs, gs_ve, gs_esapi, gs_match;
    u32 qw, qh;   /* eglQuerySurface(EGL_WIDTH/HEIGHT): the real surface size */
    /* navv24: GPXPROBE's sample points: b0/f240 b1/f600 b2/k240 b3/k600 before,
     * a0..a3 the same four after.  Equal pairs mean the draw changed nothing we can see. */
    u32 px_b[6], px_a[6], px_fb, px_fa;
    /* the NEXT frame: did our band survive the swap, or did the firmware repaint? */
    u32 px_nf[6], px_nb[6];
    u32 blit_rows, blit_ms, vg_ms;
    /* navv25 FHOOK: present-before hook.  fhst = install code (0 = armed), fhf = present calls
     * seen, fhr = rows painted, fhfront/fhstride = the record pair the hook writes. */
    u32 fhst, fhf, fhr, fhfront, fhstride;
    /* navv26 (2026-12-14): the loader's own counters, read BEFORE init_mem().  bprev = how many
     * times entry() ran in the PREVIOUS power-on (the same-power-on gate's count; 1 = normal,
     * 2+ = the media callback re-entered the payload); btries = loader_status.tries, which the
     * flashed loader increments on every 0x0407D030 hit (it survives a soft power-off).  Both are
     * evidence for the Wi-Fi reset: a photo/Wi-Fi/Samba card-writing event re-runs the loader. */
    u32 bg_prev, bg_tries;
    /* navv30 (2026-12-14): loader_disarm() result when LDRONCE=1: 0 = not tried, 1 = restored the
     * stock bl and read it back, 2 = read-back failed, 3 = already stock, 4 = word not ours. */
    u32 ldrdis;
    /* navv31 (2026-12-15): CANARY=1 -- the O18 canary probe.  canary= install code (0 = armed),
     * cn_calls/cn_chg/cn_state/cn_b0/cn_u0 = the PREVIOUS flight's record, read before
     * init_mem().  See canary.h for what each number means. */
    u32 canary, cn_calls, cn_chg, cn_state, cn_b0, cn_u0;
} hstate;

typedef struct {
    u32 hook, frames, hold_ms, settle_ms, wait_ms, panel_w, probe, draw, intact, pattern, inv, rerender, repair, keys, file;
    /* novanav: the key word, its five masks, and the row the page starts on */
    u32 keyaddr, key_up, key_down, key_set, key_back, key_afae, wakekey, sel0, keybad;
    /* navanav: the four start values (the analogue of SEL=, and the full-page oracle knob) */
    u32 val0, val1, val2, val3;
    /* navv3: the page keys (0 = off, because the GX9's left/right masks are not measured) and the
     * page the payload opens on (the full-page oracle knob PAGE=, like SEL= and VALn) */
    u32 key_prev, key_next, page0;
    /* navv4: OSDOFF=1 clears the camera OSD plane (AF grid/arrows) on the LCD output while our
     * frame stays up; 0 is the default and installs nothing, so the v3 display path is untouched. */
    u32 osdoff;
    /* navv4 SWALLOW=0 (default) installs nothing; 1 = mute the key-record publisher, 2 = mute
     * the touch event constructor, 3 = both.  keyswallow.h names the two sites and the
     * evidence, and lists exactly what this does NOT touch (the key mask, the record). */
    u32 kswallow;
    /* navv4 AWAY: 0 (default) = the release path unhooks exactly as shipped; 1 = it stays installed
     * in a hidden state and waits for AWAYKEY.  away_ms = the fail-closed ceiling, away_key = the
     * wake mask (0 means "use DEF_AWAY_KEY"). */
    u32 away, away_ms, away_key;
    /* navv6 LUT: 1 = hook the IP builder and apply the selected table (LUT=1); 0 installs
     * nothing, so the payload behaves exactly as before this feature. */
    u32 lut, lutkeep, lutidx;
    /* Flight 2B2: explicit LUT table selection (1..nav_lut_count) applied BEFORE the apply hook
     * packs its table.  0 = leave the store/page selection alone.  LUTSEL=3 writes GL200. */
    u32 lutsel;
    /* navv6 AVIO probe: 1 = read avio+0x13c/+0x140 and the image's mode/signature
     * once, then log it.  Installs no hook and writes no byte. */
    u32 avprobe;
    /* navv6 LUTWRITE: 1 = write the first card table into kind=0 slot 0 (0x0738D028)
     * once, then restore it on release.  Test only; default 0 writes nothing. */
    u32 lutwrite;
    /* navv6 LUTAPPLY: 0 = off, 1 = read-only entry hook at 0x8403E990 (Flight 2A),
     * 2 = same hook, but write the kind=0 section before the apply consumes it (Flight 2B).
     * Mode 2 packs the selected LUT once at install (file I/O is forbidden in the hook). */
    u32 lutapply;
    /* navv15: LUT section flags. 0x07 default; 0x05 is the older GX9 value for A/B. */
    u32 lutflags;
    /* navv15: LUTPROBE=1 reads the four image slots and logs them; writes nothing. */
    u32 lutprobe;
    /* navv15: LUT3D_HOOK=1 installs the call-site hook 0x0403F31E (default 0). */
    u32 l3dhook;
    /* navv6 N1 UIHOOK: 1 = replace the UI task's bl msg_recv(0xC1,sp,-1) at 0x03F6D5B4 with a bl
     * to nv_ui_recv, so jobs can run in the UI task (p_ui_call).  UITEST=1 queues one no-op job at
     * install and waits for it; the log's uirecv/uijobs/uiself prove the hook is live. */
    u32 uihook, uitest;
    /* N12: PERSIST=1 installs the resident key hook at 0x041B5C12 and keeps it after the menu
     * closes, so a long hold of KEY_AFAE re-opens the page.  Default 0: not one byte written. */
    u32 persist;
    /* navv9 QUIET=1: load silently -- no display takeover at boot, no auto-popup; the menu is
     * summoned by the same >=600 ms AF/AE hold as the post-close re-open (needs PERSIST=1;
     * without a resident key hook there would be nothing to summon with, so QUIET is ignored
     * then and logged quiet=2).  Default 0: the shipped auto-popup behaviour, unchanged. */
    u32 quiet;
    /* navv10: AFLHOLD= the AF/AE long-press threshold in ms (200..5000, default 500). */
    u32 aflhold;
    /* navv10 diagnostics: MAGENTA=1 composes a solid magenta page instead of the menu -- if the
     * summon (or the boot compose) cannot make MAGENTA appear, the pixels are not reaching the
     * panel at all and the bug is below the UI. */
    u32 magenta;
    /* navv15: pre-install safety gates, ALL DEFAULT 1.  FUSE=1 writes/reads the 64 B
     * a:\GX9BOOT.RUN counter and refuses after 3 armed-but-not-ready flights; SAFE=1
     * refuses when a:\GX9SAFE.TXT exists; IDGATE=1 asserts the firmware version word,
     * the "DC-GX9" model string, the loader hook word and the originals of the sites
     * this flight is about to patch.  FUSE=0 SAFE=0 IDGATE=0 is the old behaviour. */
    u32 fuse, safe, idgate;
    /* 2026-12-12: LOGPERIOD= rewrites the card log every N suppressed exchanges from the SWAP
     * HOOK.  That is card I/O inside the display task every few seconds, so it is OFF by
     * default; a card that wants the crash insurance back sets LOGPERIOD=200. */
    u32 logperiod;
    /* 2026-12-12: 1 = the card's CFG file is LONGER than cfgbuf, i.e. the last keys were cut.
     * The sibling working tree lost a whole flight to exactly this (616 B card, 511 B buffer,
     * AWAY=1 at byte 529 never parsed), so an oversize config is REFUSED instead of half-read. */
    u32 cfg_over;
    /* navv4 PIXGUARD=1 (default): before the first compose the front buffer must look like
     * pixels.  A soft power-off leaves the previous flight's pointers in RAM and the hook runs
     * before the display layer initialises; composing through them comes up garbled.
     * PIXRETRY= bounds the wait in suppressed exchanges before the payload un-hooks. */
    u32 pixguard, pixretry;
    /* navv4 KEYFILTER=1: selective key filtering at the record_writer entry.  Unlike
     * SWALLOW=1/3 (which mutes the publisher and takes the power/shutter path with it), this
     * clears only group A's mask bits, so the shutter and power paths still reach the
     * firmware.  MUTE_MASK= overrides KF_DEF_MASK (default: UP|DOWN|LEFT|RIGHT|MENU|FN2|AFAE). */
    u32 keyfilter, mutemask;
    /* navv23 (2026-12-13): the LUT floating card.  FLOAT=1 draws the 6-row Luminol picker
     * into the buffer the firmware is about to scan out and lets the exchange happen
     * (return 0), so live view keeps running.  FPROBE=1 draws a solid rectangle instead, to
     * answer the three P0 questions of the kickoff report (target buffer, alpha, residue).
     * Both default 0: the shipped payload behaves exactly as navv22. */
    u32 flt, fprobe, ftarget, fblend, falpha, fwait, flive, fglass;
    u32 fkey_prev, fkey_next;
    u32 frectx, frecty, frectw, frecth;
    /* navv24 (2026-12-13): the OpenVG probe -- READ ONLY, not one byte written.  The B route
     * (Luminol's kernel OpenVG HUD) needs 21 firmware entry points (4 EGL + 14 OpenVG + 3 FDL)
     * and 4 global contexts whose addresses the static analysis has not produced yet
     * (docs/analysis/OpenVG-移植差距表-2026-12-13.md).  This turns "is this candidate address
     * the VG state block / the FDL context?" into one on-camera answer:
     *   GADDR1..8  read these eight words and log them as ga1..ga8
     *   GSCAN/GSCANLEN  scan that RAM window for OpenVG 1.1 state enumerations and log the
     *                   number of hits, the first hit and how many 4-word runs were seen
     * Default 0: no load, no scan, the payload is navv23. */
    u32 gfxprobe;
    u32 fdlprobe;                 /* navv25: read the three FDL globals (read-only) */
    u32 gaddr[8];
    u32 gscan, gscanlen;
    /* navv24 (2026-12-13): GAPIPROBE=1 is the B-route go/no-go test -- READ ONLY.
     * On the FIRST exchange it asks the firmware two questions and then gets out of the way
     * (unhook + one log + return 0, never a freeze, never a pixel):
     *   gctx=  eglGetCurrentContext()   -- is there a context at this point in the swap path?
     *   gapi=  [ctx+8]                  -- 0x30A1 OpenVG / 0x30A0 GLES / 0x30A2 GL
     *   gready= s5_gx9_vg_context_ready() -- may we call vg_* here?
     * That is the whole premise of the OpenVG route (Luminol迁移计划 §5 风险 2), answered by
     * one flight instead of a week of guessing.  Default 0: not one call. */
    u32 gapiprobe;
    /* navv24: GAPIVG=1 adds a SECOND-level check to GAPIPROBE: after confirming the
     * context's API id is OpenVG, actually call vgGeti(VG_MATRIX_MODE) and vgGetError().
     * That is what proves the VG entry points really run, not just that the context
     * exists -- but it is the ONLY place in this file that calls into the firmware
     * graphics stack, so it stays a separate opt-in (default 0).  With GAPIVG=0 the
     * probe is pure memory reads. */
    u32 gapivg;
    /* navv24: VGRECT=1 draws ONE half-transparent rectangle with the firmware's own OpenVG.
     * It only runs after GAPIPROBE proved the context is OpenVG AND vgGeti returned, so a
     * wrong context can never reach it.  Opt-in, and the first step that fails stops the
     * chain (vgstep= says where).  Default 0. */
    u32 vgrect;
    /* navv24: GAPDRAW= how many frames the probe stays installed (default 120 = 2-4 s at
     * 30-60 fps).  Long enough for the operator to see the rectangle, short enough that a
     * forgotten card does not hold the hook forever. */
    u32 gapdraw;
    /* navv24: GAPISURF=1 -- the fourth level of the B-route probe, and the one that tells
     * three failure modes apart:
     *   a) eglGetCurrentSurface(EGL_DRAW) returns the record's surface -> the EGL state IS
     *      readable here and only the CONTEXT field is odd (a handle, not a pointer)
     *   b) it returns 0 or garbage -> this thread has no EGL state at all (wrong hook point)
     *   c) the call itself faults -> the address is wrong
     * It also reads the three runtime slots the static analysis could not produce
     * (OpenVG-可行性 §Q4).  Read-only, one exchange, opt-in. */
    u32 gapisurf;
    /* navv24: VGCLEAR=1 -- the decisive experiment.  vgClear needs four integers, no paint,
     * no path data, no matrix, so it isolates ONE question: are the pixels we draw reaching
     * the buffer the panel shows?  It paints a band across the bottom of the surface
     * (0,480,864,240 with y flipped against 720).  If this is invisible too, the OpenVG route
     * draws somewhere we cannot see and the hook point has to change.  Opt-in. */
    u32 vgclear;
    /* navv24: GPXPROBE=1 and VGSOLID=1 -- the two probes that cut the six hypotheses in
     * docs/analysis/OpenVG-像素不可见-问题描述-2026-12-14.md down to one or two.
     *   GPXPROBE  read four framebuffer sample points (front/back, two each) immediately
     *             before and after the draw.  "Did our pixels land on a buffer we know?"
     *   VGSOLID   draw the same band with alpha = 255 instead of 0.60, which separates
     *             "the compositor dropped it" from "it never got there". */
    u32 gpxprobe, vgsolid;
    /* navv24: VGMIX=1 -- VG draws into the EGL back buffer, then the band is COPIED to the
     * record's front buffer.  The 2026-12-14 flight showed why this is needed: idxflips=0
     * over 180 exchanges and pshown stays on front, so the back buffer is never scanned.
     * Copying one band is the smallest thing that can turn "drawn" into "visible" and it
     * answers whether the route has any value at all. */
    u32 vgmix;
    /* navv25 FHOOK=1 installs the present-before trampoline (two BL sites, one shared stub).
     * FHDRAW=N paints an amber band into the front buffer for the first N present calls;
     * 0 = count only.  Default 0: not one byte written. */
    u32 fhook, fhdraw;
    /* navv30 (2026-12-14): LDRONCE=1 -- after a successful entry, restore the flashed loader
     * hook at 0x0407D030 to the stock `bl 0x0407C8EE` (IDG_LOADER_STOCK).  One load per RAM
     * lifetime: the media callback (0x0407D030, every card-writing event) then takes the stock
     * path -- no 1 MiB fs_read, no entry() call -- while the payload stays resident (navv28).
     * A battery pull (>10 s) reloads the flashed program and the hook is back.  Default 0 =
     * exactly the old behaviour.  Experiment for the Wi-Fi reset (O18). */
    u32 ldronce;
    /* navv31 (2026-12-15): CANARY=1 -- install the O18 canary probe instead of the resident
     * key hook: the tail stub (0x04758040) reads four payload words on every key scan and
     * records whether they changed.  Coexists with PERSIST=1 + QUIET=1 (entry stays silent;
     * the probe owns the key-scan site and calls the stock key_scan itself).  Default 0 =
     * not one byte written. */
    u32 canary;
} cfg_t;

static hstate st;
static cfg_t cfg;
static u32 nav_seal_rc;   /* navv6: payload_verify() verdict (0=sealed, 1=old format) */
static u32 band_buf[SCR_W * BAND_H];     /* 138,240 B: NOVA's ONE band buffer (fw.c:353) */
/* N12: install()'s 104-byte stub scratch.  Static (BSS) because nav_reopen() runs install()
 * from the firmware key task, whose stack is not ours; entry() and the key task never run
 * install() at the same time (the key hook is installed only after entry's install succeeds). */
static u8 stub_tmp[STUB_SLOT_LEN];
/* navv6: 1024, not 512.  A commented card file longer than the buffer was silently
 * truncated mid-line, so a key near the end (LUTKEEP=1) never parsed and the flight
 * looked like "LUT did nothing" (cfg=19 of 20, first on-camera LUTKEEP run). */
static char cfgbuf[1024];

/* read-only probe of the resolved display sites (NOVAUI's list; all reads) */
typedef struct { const char *name; u32 addr; } site;
static const site SITES[] = {
    { "SWAP",   0x0480A442u },   /* swap funnel (disp.c:11)                                     */
    { "VISSITE",0x0406C368u },   /* bl -> visibility applier (disp.c:15)                        */
    { "VISFN",  0x0407F9AAu },   /* applier body (disp.c:14)                                    */
    { "LOCKA",  0x0406C278u },   /* lock13 acquire (disp.c:23)                                  */
    { "LOCKR",  0x0406C6D6u },   /* lock13 release (disp.c:24)                                  */
    { "EGLW",   0x047F83AEu },   /* egl_wait_client (disp.c:27)                                 */
    { "PLANE",  0x0405F850u },   /* plane_set_source (disp.c:22)                                */
    { "DCACHE", 0x0432688Cu },   /* dcache_clean (ARM mode)                                     */
    { "UITASK", 0x03F6D5B4u },   /* UI task recv site (native.c:40)                             */
};
#define NSITES ((int)(sizeof SITES / sizeof SITES[0]))

/* ===========================================================================
 * helpers (index loops only: PAYLOAD-RULES 2)
 * ========================================================================= */
static void mem_copy(u8 *d, const u8 *s, u32 n) { u32 i; for (i = 0; i < n; i++) d[i] = s[i]; }
static u32 ro_u32(const u8 *p) { return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) | ((u32)p[3] << 24); }
/* navv6 N1: ui_wait()'s sleep callback; dly_tsk is the firmware's os_sleep_ms (gx9.h). */
static void ui_sleep_ms(u32 ms) { (void)dly_tsk(ms); }

static int enc_bw(u32 at, u32 to, u8 out[4])
{
    /* Thumb-2 B.W T4; identical to hookdraw.c (the encoding the project decodes elsewhere). */
    int off = (int)((to & ~1u) - (at + 4u));
    u32 o;
    u16 h1, h2;
    if (off < -0x1000000 || off > 0xFFFFFE) return -1;
    o = (u32)off;
    h1 = (u16)(0xF000u | (((o >> 24) & 1u) << 10) | ((o >> 12) & 0x3FFu));
    h2 = (u16)(0x9000u
               | (((~(((o >> 23) & 1u) ^ ((o >> 24) & 1u))) & 1u) << 13)
               | (((~(((o >> 22) & 1u) ^ ((o >> 24) & 1u))) & 1u) << 11)
               | ((o >> 1) & 0x7FFu));
    out[0] = (u8)h1; out[1] = (u8)(h1 >> 8); out[2] = (u8)h2; out[3] = (u8)(h2 >> 8);
    return 0;
}

static u32 dec_bw(const u8 *p, u32 at)
{
    u16 h1 = (u16)((u16)p[0] | ((u16)p[1] << 8));
    u16 h2 = (u16)((u16)p[2] | ((u16)p[3] << 8));
    u32 s, i1, i2, j1, j2, imm;
    if ((h1 & 0xF800u) != 0xF000u) return 0xFFFFFFFFu;
    if ((h2 & 0xD000u) != 0x9000u) return 0xFFFFFFFFu;
    s = (h1 >> 10) & 1u;
    j1 = (h2 >> 13) & 1u;
    j2 = (h2 >> 11) & 1u;
    i1 = 1u - (j1 ^ s);
    i2 = 1u - (j2 ^ s);
    imm = (s << 24) | (i1 << 23) | (i2 << 22) | (((u32)(h1 & 0x3FFu)) << 12) | (((u32)(h2 & 0x7FFu)) << 1);
    if (imm & (1u << 24)) imm -= (1u << 25);
    return (at + 4u + imm) & 0xFFFFFFFFu;
}

/* ===========================================================================
 * surface record (reports/surface-hunt.md 2.1) -- READ ONLY
 * ========================================================================= */
typedef struct { u32 scr, rec, surf, w, h, stride, idx, front, back, why; } rec_t;

static u32 g_plane_fix, g_plane_shown;

static u32 rec_load(u32 scr, rec_t *r)
{
    u32 s, a, b, pa, pb, span;
    r->scr = scr; r->rec = 0; r->surf = 0; r->w = 0; r->h = 0; r->stride = 0; r->idx = 0;
    r->front = 0; r->back = 0; r->why = 0;
    if (scr != RO_SCR_LCD && scr != RO_SCR_TV) return (r->why = WHY_SCR);
    s = p_peek32(scr + SCR_REC_OFF);
    r->rec = s;
    if (s < 0x04000000u || s >= 0x40000000u || (s & 3u)) return (r->why = WHY_REC);
    r->surf = p_peek32(s + 0x04u);
    r->w = p_peek16(s + 0x08u);
    r->h = p_peek16(s + 0x0Au);
    r->stride = p_peek16(s + 0x0Cu);
    r->idx = p_peek16(s + 0x0Eu);
    a = p_peek32(s + 0x10u);
    b = p_peek32(s + 0x14u);
    if (r->w < SCR_W || r->w > 2048u) return (r->why = WHY_GEOM);
    if (r->h < SCR_H || r->h > 1200u) return (r->why = WHY_GEOM);
    if (r->stride < SCR_W * BYTES_PX || r->stride > MAX_STRIDE || (r->stride & 3u)) return (r->why = WHY_GEOM);
    if (r->stride != r->w * BYTES_PX) return (r->why = WHY_GEOM);
    if (r->idx > 1u) return (r->why = WHY_GEOM);
    if ((a & 3u) || (b & 3u) || a == b) return (r->why = WHY_GEOM);
    pa = a & ~BUS_BIT; pb = b & ~BUS_BIT;
    if ((pa == pb) || (pa & 3u) || (pb & 3u)) return (r->why = WHY_GEOM);
    if (!((pa == FB_A && pb == FB_B) || (pa == FB_B && pb == FB_A))) return (r->why = WHY_PAIR);
    span = (u32)(SCR_H - 1u) * r->stride + SCR_W * BYTES_PX;
    if (pa < 0x04000000u || pb < 0x04000000u) return (r->why = WHY_RANGE);
    if (pa + span >= 0x40000000u || pb + span >= 0x40000000u) return (r->why = WHY_RANGE);
    r->front = (r->idx == 1u) ? pa : pb;      /* disp.c:114 front_of()          */
    r->back  = (r->idx == 1u) ? pb : pa;
    /* 2026-12-09: at card-mount/display transitions the record's idx can be stale; the plane
     * table says which buffer is actually scanned out.  The v2 diagnostic caught exactly this:
     * front=FB_B but PL0=FB_A, so the guard sampled the unpainted buffer and REFUSEd.  If the
     * plane is the other buffer, swap front/back so the guard and compose use the shown one. */
    {
        u32 shown = p_peek32(RO_PLANE_TAB + 0x0Cu) & ~BUS_BIT;
        g_plane_shown = shown;
        if (shown == r->back && shown != r->front) {
            u32 t = r->front; r->front = r->back; r->back = t;
            g_plane_fix = 1u;                 /* swapped to the scanned-out buffer */
        } else if (shown == r->front) {
            g_plane_fix = 2u;                 /* record already agrees with PL0    */
        } else {
            g_plane_fix = 3u;                 /* plane matches neither: leave as-is */
        }
    }
    return 0;
}

/* which screen entry owns this EGLSurface? (the funnel's caller does exactly [rec+4]) */
static u32 rec_find(u32 surface, rec_t *r)
{
    u32 why = rec_load(RO_SCR_LCD, r);
    if (!why && r->surf == surface) return 0;
    why = rec_load(RO_SCR_TV, r);
    if (!why && r->surf == surface) return 0;
    return (why ? why : WHY_SCR);
}

/* 2048-sample guard on the buffer we are about to repaint: OSD word 0xRRGGBBAA, alpha in
 * {0,0xFF} for >= 90 %, not blank, not one constant. Same guard NOVAUI used on the camera. */
static u32 g_pix_first, g_pix_zero, g_pix_ones, g_pix_alpha, g_pix_uniform;
static u32 g_pix_retries, g_pix_result;

static u32 front_looks_like_pixels(u32 base, u32 stride)
{
    u32 extent = (u32)(SCR_H - 1u) * stride + SCR_W * BYTES_PX;
    u32 step = (extent / SAMPLES) & ~3u;
    u32 first, i, alpha_ok = 0, zero = 0, ones = 0, uniform = 0;
    if (step == 0u) step = 4u;
    /* The GPU/firmware may have written these lines: drop stale CPU lines before reading,
     * exactly as hash_fb_band() does.  The 2026-12-09 diagnostic saw 1211/2048 zeros and
     * alpha_ok=1366 while the live view was visibly fine; a stale cache line is the first
     * suspect. */
    plat_dcache_clean_inv((void *)base, extent);
    first = p_peek32(base);
    for (i = 0; i < SAMPLES; i++) {
        u32 v = p_peek32(base + i * step);
        u32 alpha = v & 0xFFu;
        if (alpha == 0u || alpha == 0xFFu) alpha_ok++;
        if (v == 0u) zero++;
        if (v == 0xFFFFFFFFu) ones++;
        if (v == first) uniform++;
    }
    g_pix_first = first;
    g_pix_zero = zero;
    g_pix_ones = ones;
    g_pix_alpha = alpha_ok;
    g_pix_uniform = uniform;
    if (zero == SAMPLES || ones == SAMPLES) { g_pix_result = WHY_PIX; return WHY_PIX; }
    if (alpha_ok * 100u < SAMPLES * ALPHA_PCT) { g_pix_result = WHY_PIX; return WHY_PIX; }
    if (uniform == SAMPLES) { g_pix_result = WHY_PIX; return WHY_PIX; }
    g_pix_result = 0u;
    return 0;
}

/* ===========================================================================
 * 8x8 fingerprint of the frozen frame (band 0), so "is it still ours?" is a
 * measurement, not a hope (DISPHOLD's INTACT).
 * ========================================================================= */
#define SURV_ROWS 8
#define SURV_COLS 8
static const u16 surv_row[SURV_ROWS] = { 0, 6, 12, 18, 24, 30, 36, 42 };
static const u16 surv_col[SURV_COLS] = { 0, 90, 180, 270, 360, 450, 540, 630 };


/* the old sparse sampler was replaced by hash_fb_band(): band-by-band hashing tells us WHICH band
 * the firmware touched, so repair only re-composes that band instead of the whole page. */

/* the same grid over the rendered band, converted exactly like gfx.c:368 g_present */
static u32 hash_band0(void)
{
    u32 h = 0x811C9DC5u, i, j;
    for (i = 0; i < SURV_ROWS; i++)
        for (j = 0; j < SURV_COLS; j++) {
            u32 c = band_buf[(u32)surv_row[i] * SCR_W + (u32)surv_col[j]];
            u32 a = c >> 24;
            u32 v = a ? ((c << 8) | a) : 0u;
            h = (h ^ v) * 0x01000193u + (h >> 15);
        }
    return h;
}

/* ===========================================================================
 * the frozen frame: NOVA's page, band by band, exactly how fw.c:render() drives gfx.c
 * ========================================================================= */
static void scene(void)
{
    if (cfg.pattern == 1u) {                       /* diagnostic: "is this buffer ours?" */
        g_fill(0, 0, SCR_W, SCR_H, C_MAGENTA);
        return;
    }
    ui_draw_page();                               /* the real Interface page (ui.c)      */
}

/* Hash of the band AS IT SITS IN THE FRAMEBUFFER (OSD words, plus our background fill past SCR_W).
 * Hashing the stored bytes instead of predicting g_present's conversion keeps repair exact: we compare
 * like with like, and any write by someone else -- OSD overlay or a different plane -- changes it. */
static u32 hash_fb_band(u32 base, u32 stride, u32 band)
{
    u32 y, x, h = 0x811C9DC5u;
    /* The firmware/GPU may have written these lines: drop stale CPU lines before reading, exactly as
     * upstream's buf_copy() does with DC_CLEAN_INV.  Without this the "is our frame intact?" answer can
     * be a stale-cache artefact instead of the truth. */
    plat_dcache_clean_inv((void *)(base + band * BAND_H * stride), BAND_H * stride);
    for (y = 0; y < BAND_H; y++) {
        const u32 *row = (const u32 *)(base + (band * BAND_H + y) * stride);
        for (x = 0; x < cfg.panel_w; x++) h = (h ^ row[x]) * 0x01000193u + (h >> 15);
    }
    return h;
}

/* Compose and present ONE band, then remember what its bytes look like.  Band-level repair exists
 * because the damage we measured on hardware (intact=28/29) is small: re-composing the whole page
 * costs ~10x more than re-composing the band that was touched, so we can afford to sample more often. */
/* 2026-12-11 run7: plat_flush is the firmware dcache_clean (0x0432688C), and disassembling it
 * shows it ends with `dmb sy` (f57ff05f), NOT `dsb sy`.  DMB only orders accesses; the panel
 * reads the SAME physical buffer through the uncached alias (0x19A2C800 vs our cached 0x09A2C800),
 * so our writes must be COMPLETE before the band is handed over.  Muyky's real-HW note says
 * `dsb sy` after the flush for exactly this reason.  Without it a band can latch half-updated --
 * the colour-bar "花屏" seen on run7.  The firmware header is a protected input (check_navv4 pins
 * plat_gx9.h to the nova_min copy), so the barrier lives here instead. */
static inline void nav_flush(void *a, u32 len)
{
    plat_flush(a, len);
    __asm__ volatile ("dsb sy" ::: "memory");
}

static u32 compose_band(u32 base, u32 stride, u32 band)
{
    u32 y0 = band * BAND_H, span;
    g_band(band_buf, (int)y0, BAND_H);
    if (cfg.magenta) g_fill(0, (int)y0, SCR_W, BAND_H, C_MAGENTA);   /* navv10 diagnostic */
    else scene();
    st.hb[band] = g_band_hash();              /* NOVA's own per-band FNV */
    if (band == 0) { st.h_band = st.hb[0]; hash_band0(); }
    g_present((u32 *)base, 0, (int)stride, 0);
    span = (u32)(BAND_H - 1) * stride + (cfg.panel_w > SCR_W ? cfg.panel_w : SCR_W) * BYTES_PX;
    span = (span + 31u) & ~31u;
    nav_flush((void *)(base + y0 * stride), span);
    st.hb_osd[band] = hash_fb_band(base, stride, band);
    return st.hb_osd[band];
}

static u32 compose(u32 base, u32 stride)
{
    u32 band, h0 = 0;
    st.fullsel = (u32)ui_selected_row();          /* which sel bands=/band0= belong to (log) */
    st.fullpage = (u32)ui_page_index();           /* ... and which page (navv3 A, log fullpage=) */
    nav_fullval = ui_value_get(ui_selected_row());/* ... and which value they belong to (log) */
    for (band = 0; band < BANDS; band++)
        if (compose_band(base, stride, band) && band == 0) h0 = st.hb[0];
    return h0;
}

/* ===========================================================================
 * INTERACTION (novanav): one key word, two rows, no full-page repaint
 *
 * The present below is gfx.c:362 g_present's OSD conversion (c<<8|a, alpha 0 -> 0) restricted to
 * one rectangle.  It exists because g_present always writes the full 720 columns of every band row
 * and the interaction layer must not rewrite a single pixel outside the rows it repaints -- that
 * "no other byte changed" property is asserted byte-for-byte in test_novanav_keys.py K3.
 * ========================================================================= */
static void present_rect(u32 base, u32 stride, int x0, int x1, int y0, int y1, int band_y0)
{
    int y, x;
    u32 span;
    for (y = y0; y < y1; y++) {
        const u32 *s = band_buf + (u32)(y - band_y0) * SCR_W;
        u32 *d = (u32 *)(base + (u32)y * stride);
        for (x = x0; x < x1; x++) {
            u32 c = s[x], a = c >> 24;
            d[x] = a ? ((c << 8) | a) : 0u;
        }
    }
    /* one clean over the rows we touched: the same "flush everything I wrote" contract as
     * compose_band(), starting at a row boundary so the span stays 32 B aligned. */
    span = (u32)(y1 - y0 - 1) * stride + (u32)x1 * BYTES_PX;
    nav_flush((void *)(base + (u32)y0 * stride), (span + 31u) & ~31u);
}

/* Repaint rows `ra` and `rb` and nothing else.  Each band that the two rows cross is composed
 * again from the SAME page code (ui_draw_row -> row(), which now fills its own rectangle first),
 * and only the row rectangle is presented.  A row drawn alone is therefore byte-identical to that
 * row in a full ui_draw_page(): the test compares the result with a full composition, pixel for
 * pixel.  Cost: the 5 of the page's 10 bands that the two rows cross, 2 rows each, no preview card,
 * no top bar, no hint row. */
static void nav_redraw_rows(int ra, int rb)
{
    int ax, ay, aw, ah, bx, by, bw2, bh2, y0, y1, b;
    ui_row_box(ra, &ax, &ay, &aw, &ah);
    ui_row_box(rb, &bx, &by, &bw2, &bh2);
    (void)bw2;                                              /* every row has the same x/w */
    y0 = ay < by ? ay : by;
    y1 = (ay + ah) > (by + bh2) ? (ay + ah) : (by + bh2);
    st.redraws++;
    for (b = 0; b < BANDS; b++) {
        int dy = (int)b * BAND_H;
        int lo = y0 > dy ? y0 : dy;
        int hi = y1 < dy + BAND_H ? y1 : dy + BAND_H;
        if (hi <= lo) continue;
        g_band(band_buf, dy, BAND_H);
        ui_draw_row(ra);
        ui_draw_row(rb);
        present_rect(st.front, st.stride, ax, ax + aw, lo, hi, dy);
        /* the INTACT probe hashes whole bands: without this, our own repaint would read as
         * third-party damage on the next sample tick and trigger a needless band repair. */
        if (cfg.intact) st.hb_osd[b] = hash_fb_band(st.front, st.stride, (u32)b);
        st.navbands++;
    }
}

/* one UP/DOWN step: clamp at the ends of the current L2 bucket (menu.c's list_move() wraps; a
 * short group reads better clamped, and a clamped move writes nothing at all -- no redraw for a
 * no-op key).  navv8: rows inside a group may skip indices (Video's Recording is rows 0/4/7), so
 * the neighbour comes from ui.c, never from old+delta.  A move that leaves the visible window
 * shifts EVERY row's screen position, so ui_set_selected_row() reports the scroll and the
 * page is recomposed instead of two rows being repainted. */
static void nav_move(int delta)
{
    int old = ui_selected_row(), nw = ui_row_neighbor(old, delta), scrolled;
    if (nw < 0 || nw == old) return;
    scrolled = ui_set_selected_row(nw);
    if (!st.composed) return;
    if (scrolled) {
        st.scrolls++;
        st.h_exp = compose(st.front, st.stride);
    } else {
        nav_redraw_rows(old, nw);
    }
}

/* ---- navv9: the LUT page's two-step value editor ---------------------------------------------
 * A = the row is selected (list focus, amber row).  B = its value is being edited (header EDIT,
 * value block with < >, SET/AF-AE footer hints).  Only the LUT page uses the two-step; every other
 * page keeps Luminol's one-press activate so its already-verified interaction does not change.
 * navanav owns the state; ui.c owns the look (ui_set_edit). */
static int nav_edit;                 /* 1 = LUT page value edit (B) state */
static void nav_edit_clear(void)
{
    if (!nav_edit) return;
    nav_edit = 0;
    ui_set_edit(0);
    st.repaint = 1u;                 /* header/footer changed: full compose, not two rows */
}
static void nav_edit_enter(void)
{
    if (nav_edit) return;
    nav_edit = 1;
    ui_set_edit(1);
    st.repaint = 1u;
}

/* one page step (KEY_PREV / KEY_NEXT, navv3 A).  A flip replaces title, rows and card at once, so
 * it is a full recompose -- the two-row path cannot express it.  ui_page_next()/prev() CLAMP at
 * the rail's two ends (navv6/navv7): UP on the first entry and DOWN on the last write nothing, so
 * a press never wraps to the far end of the rail. */
static void nav_page_step(int delta)
{
    int changed;
    nav_edit_clear();                /* leaving the page ends a LUT edit, even if the page clamps */
    changed = (delta < 0) ? ui_page_prev() : ui_page_next();
    if (!changed) return;
    st.pagesw++;
    if (st.composed) st.h_exp = compose(st.front, st.stride);
}

/* ---- the activate model (navanav, navv8) -------------------------------------------------------
 * One value step: menu.c:127's `(*val + d + nch) % nch`, written as a wrap so no runtime division
 * (and therefore no __aeabi_uidivmod) is linked in, applied IMMEDIATELY -- Luminol's set_val.  A
 * row with no value list, or a step that lands on the same index, writes nothing and repaints
 * nothing -- same rule as a clamped nav_move(). */
static void nav_lut_ui_sync(void);             /* defined below with the LUT refresh */
static void nav_activate(int dir)
{
    int r, n, old, nw;
    if (nav_focus != FOCUS_LIST) return;
    r = ui_selected_row();
    n = ui_value_count(r);
    if (n <= 1) return;
    /* LUT page only: the first SET/AF-AE ARMS the row (state B); the next one changes the value.
     * The visual difference is ui.c's EDIT header + value block + SET/AF-AE hints. */
    if (ui_page_index() == NAV_LUT_PAGE_IDX && !nav_edit) {
        nav_edit_enter();
        return;
    }
    old = ui_value_get(r);
    nw = old + dir;
    if (nw < 0) nw = n - 1; else if (nw >= n) nw = 0;
    if (nw == old) return;
    (void)ui_value_set(r, nw);
    nav_edits++;
    /* "SET confirms what the page shows" (navv4 defect B) is now "SET writes what the page shows":
     * the same commits the old confirm ran, one press earlier.  Interface rows persist through the
     * store, the LUT rows through the LUT module -- every other page's value is memory-only. */
    if (ui_page_index() == NAV_IFACE_PAGE && r >= 0 && (u32)r < NAV_STORE_N)
        nav_store_commit((unsigned)r, (unsigned)nw);
    if (ui_page_index() == NAV_LUT_PAGE_IDX && r == 0) {
        nav_lut_set(nw);
        st.lutstr_dirty = 1u;            /* the selection rides in NOVAUI.LUT too (LUTSEL=) */
        nav_lut_ui_sync();               /* clamp (no pack / shorter list) must be visible too */
    }
    if (ui_page_index() == NAV_LUT_PAGE_IDX && r == 1) {
        nav_lut_set_strength((unsigned)nw);
        st.lutstr_dirty = 1u;            /* written at release, outside the display hook */
        nav_lut_ui_sync();
    }
    ui_set_dirty(nav_store_pending() || st.lutstr_dirty ? 1 : 0);
    if (st.composed) nav_redraw_rows(r, r);
}

/* v2: write the four settings back to a:\NOVAUI.CFG before the hold ends.  One call, no retry:
 * nav_store_save_v4() is fail-closed (it writes nothing on any error) so a card trouble must not
 * keep the display frozen -- the values stay dirty in memory and the next open tries again.
 * navv4 defect B: "pending" is dirty OR the one forced save a SET confirm arms on a card that had
 * no NOVAUI.CFG, so an untouched empty card still writes nothing while SET->SET still does. */
static void nav_persist(void)
{
    if (nav_store_pending()) {
        /* 2026-12-13: one retry.  The card has no fsync; a short/stale read-back can fail the
         * first save while the next one succeeds.  nsave=/nfail= in the final log tell the two
         * apart on the next flight. */
        if (nav_store_save_v4() != 0) (void)nav_store_save_v4();
    }
    /* 2026-12-12: the rung lives in its own file because navlib's store table is a read-only
     * input with no spare key.  Release time only; a failed write leaves the old file. */
    if (st.lutstr_dirty) {
        if (nav_lut_strength_save(nav_lut_strength()) == 0) st.lutstr_dirty = 0u;
    }
    /* navv10: the save-status LED must not stay amber after a successful save (it was only
     * refreshed on the next activation, so a re-summon showed a stale "unsaved"). */
    ui_set_dirty(nav_store_pending() || st.lutstr_dirty ? 1 : 0);
}

/* 2026-12-12: the LUT page's two rows describe the image side, not the static page seed.  The page
 * model copies nav_page_row_current() once at ui_init(), and that table cannot change (it is a
 * read-only navv3 input), so refresh the two value slots from the live selection/rung after the
 * LUT install and after a confirm.  Without this, a persisted 50% still reads "100%" in the menu,
 * and row 0 can read "Off" while the section is flags=0x07/mode=7. */
static void nav_lut_ui_sync(void)
{
    (void)ui_value_set_page(NAV_LUT_PAGE_IDX, 0, nav_lut_sel());
    (void)ui_value_set_page(NAV_LUT_PAGE_IDX, 1, (int)nav_lut_strength());
}

static void nav_focus_move(int delta)
{
    int f;
    nav_edit_clear();
    f = nav_focus + delta;
    if (f < FOCUS_L1) f = FOCUS_L1;
    if (f > FOCUS_LIST) f = FOCUS_LIST;
    if (f == nav_focus) return;
    nav_focus = f;
    ui_set_focus(f);
    st.repaint = 1u;
}

/* one direction step: the focus column decides what the same physical key does.  navv8: the L2
 * rail is one bucket of rows per page -- a group page's sub-page or an ordinary page's row group --
 * so UP/DOWN there switches the bucket instead of moving a row. */
static void nav_step(int delta)
{
    nav_edit_clear();
    if (nav_focus == FOCUS_L1) nav_page_step(delta);
    else if (nav_focus == FOCUS_L2) {
        if (ui_sub_step(delta)) { st.subsw++; st.repaint = 1u; }
    }
    else nav_move(delta);
}

/* Decode the press edges that hit a configured mask.  Returns 1 when the hold must be released
 * (KEY_BACK) -- the caller then runs novahold's own release path.  A mask of 0 is never an
 * event, so a card can switch one key off without touching the others.  Order is novanav's: BACK
 * first (the only release), then the focus columns, then UP/DOWN, then SET, then AF/AE.
 * navv8 (Luminol): SET enters the next column and, in the list, activates the row (cycle the value
 * and apply it); AF/AE is the fine step back.  <> only navigates. */
static u32 nav_key(u32 press)
{
    if (cfg.key_back && (press & cfg.key_back)) {
        st.keyev++;
        if (nav_edit) { nav_edit_clear(); return 0u; }   /* BACK leaves edit, not the menu */
        return 1u;
    }
    if (cfg.key_prev && (press & cfg.key_prev)) { st.keyev++; nav_focus_move(-1); }
    if (cfg.key_next && (press & cfg.key_next)) { st.keyev++; nav_focus_move(1); }
    if (cfg.key_up && (press & cfg.key_up)) { st.keyev++; nav_step(-1); }
    if (cfg.key_down && (press & cfg.key_down)) { st.keyev++; nav_step(1); }
    if (cfg.key_set && (press & cfg.key_set)) {
        st.keyev++;
        if (nav_focus < FOCUS_LIST) nav_focus_move(1);
        else nav_activate(+1);
    }
    if (cfg.key_afae && (press & cfg.key_afae)) {
        st.keyev++;
        if (nav_focus == FOCUS_LIST) nav_activate(-1);   /* Luminol's DIAL_L: fine step back */
    }
    return 0u;
}

/* 2026-12-14: UP/DOWN auto-repeat in the LIST focus.  A held key has no new 0->1 edge, so the
 * edge decoder above steps once; this runs every suppressed exchange and steps again after a
 * short delay.  L1/L2 keep single steps: a page flip or a group switch is a full recompose and
 * repeating it would thrash.  The LUT page's two-step editor is left alone (nav_edit). */
#define NAV_REP_DELAY  450u
#define NAV_REP_PERIOD 120u
static u32 nav_rep_kw, nav_rep_next;

static void nav_hold_repeat(u32 kw)
{
    u32 now = p_ticks();
    if (nav_focus != FOCUS_LIST || nav_edit) { nav_rep_kw = 0u; return; }
    if (!(kw & (cfg.key_up | cfg.key_down))) { nav_rep_kw = 0u; return; }
    if (kw != nav_rep_kw) { nav_rep_kw = kw; nav_rep_next = now + NAV_REP_DELAY; return; }
    if ((int)(now - nav_rep_next) < 0) return;
    nav_rep_next = now + NAV_REP_PERIOD;
    nav_step((kw & cfg.key_up) ? -1 : +1);
}

/* validate KEYADDR once, before the first load, and latch the idle word so a key that was already
 * held when the payload installed is not decoded as a press. */
static void key_setup(void)
{
    u32 t6;
    if (!cfg.keyaddr) return;
    /* The key word must be a word in 0x04000000..0x3FFFFFFF: the top six address bits are 1..15
     * and bits 1:0 are clear.  Expressed on the top bits so that neither 0x04000000 nor
     * 0x40000000 (a project red line that must never appear in the image) is a constant here. */
    t6 = cfg.keyaddr >> 26;
    if (!t6 || t6 >= 16u || (cfg.keyaddr & 3u)) {
        cfg.keybad = 1u;                                     /* fail closed: read nothing at all */
        cfg.keyaddr = 0u;
        return;
    }
    st.keyword = p_peek32(cfg.keyaddr);
    st.kh_prev = st.keyword;
    st.kh_press = 0u;
}

/* ===========================================================================
 * the hook: suppress the exchange, or let it happen
 * ========================================================================= */
static void log_entry(void);
static void log_final(void);
static void log_emit(u32 final);
static u32 leftover_recover(void);       /* 2026-12-13: also the "a later boot" path of hook_swap */

/* give the borrowed padding back exactly as we found it: after a failure that happened AFTER the
 * stub was copied in, a second run without a power cycle must see 0xFF again (install asserts it). */
/* Does the padding still hold OUR stub from a previous flight?
 * Never wipe on release: the hook executes THROUGH those bytes.  Clean the leftover on the NEXT
 * install instead, and only when the padding is verifiably our own blob -- the same fix that
 * reports/hw-flight-2.md records for DISPHOLD, where the camera's power-off was measured to leave
 * this RAM in place and the following flight was refused with WHY_SLOT. */
static int slot_is_our_stub(void)
{
    const u8 *blob = stub_h_blob;
    u32 blen = (u32)(stub_h_blob_end - stub_h_blob);
    u32 i, off;
    for (i = 0; i < blen; i++) {
        if (i >= (u32)STUB_H_HOOK_OFF && i < (u32)STUB_H_HOOK_OFF + 4u) continue;
        if (p_peek8(STUB_SLOT + i) != blob[i]) return 0;
    }
    off = blen;
    /* navv4: a previous OSDOFF=1 flight may have left the 28-byte visibility trampoline right
     * after the swap stub.  Recognise it (hook literal excluded) so this install can wipe the
     * padding and start from 0xFF again; anything else after the swap stub is not ours. */
    if (p_peek8(STUB_SLOT + off) != STUB_SLOT_FILL) {
        if (!osd_off_slot_matches()) return 0;
        off += 28u;
    }
    /* navv4 KEYFILTER: the 8-byte thunk sits at STUB_SLOT+76 (after the 48 B swap stub and
     * the 28 B OSDOFF trampoline) whether or not OSDOFF was installed this flight.
     * Recognise it so a re-install after a KEYFILTER flight does not read our own thunk as
     * foreign code. */
    for (; off < STUB_SLOT_LEN; off++) {
        if (off == 76u && p_peek32(STUB_SLOT + 76u) == KF_THUNK_INSN) { off += 7u; continue; }
        if (p_peek8(STUB_SLOT + off) != STUB_SLOT_FILL) return 0;
    }
    return 1;
}

static void wipe_stub(void)
{
    u32 i, irq;
    irq = irq_lock();
    for (i = 0; i < STUB_SLOT_LEN; i++) p_poke8(STUB_SLOT + i, STUB_SLOT_FILL);
    gx9_icache_sync_smp((void *)STUB_SLOT, STUB_SLOT_LEN);
    irq_restore(irq);
}

static void unhook(void)
{
    u8 orig[4];
    orig[0] = (u8)(st.orig); orig[1] = (u8)(st.orig >> 8);
    orig[2] = (u8)(st.orig >> 16); orig[3] = (u8)(st.orig >> 24);
    if (st.patched && p_peek32(FUNNEL) == st.patched) {     /* only undo our own patch */
        u32 irq = irq_lock();
        mem_copy((u8 *)FUNNEL, orig, 4);
        gx9_icache_sync_smp((void *)FUNNEL, 4u);
        irq_restore(irq);
    }
    st.done = 1u;
    /* N12: after a close the summon must first see a full release, so the same press that
     * closed the menu (or a key held across the close) can never start a re-open. */
    st.kh_armed = 0u;
    st.kh_hold = 0u;
    st.kh_t = 0u;
    st.summon_pending = 0u;
    st.summon_tries = 0u;
}

/* ===========================================================================
 * navv4 AWAY: the hook stays installed but hidden (feat/away-linger)
 *
 * Entered from the release path when AWAY=1 (see MAX_HOLD_MS's note).  AWAY does the least possible
 * work per exchange: one fail-closed deadline check, one periodic "is the funnel still ours" check,
 * and one key-word read.  It never touches the surface record and never writes *idxp, so the
 * firmware swaps exactly as if we were not there -- the camera stays fully usable.
 *
 * Leaving AWAY has two paths: the wake mask matches (rebuild the budget, compose again) or AWAYMAX
 * expires (remove the hook for good).  Both are reachable without a power cycle, which is the whole
 * point: the shipped release path unhooks and then nothing is left to watch a key.
 * ========================================================================= */
/* navv6 LUT: every release path that un-mutes the keys must also drop the LUT hook, so one
 * helper keeps the two in step.  nav_lut_img_release() is a no-op unless the hook was armed. */
static void lut_release_all(void)
{
    nav_edit = 0;                /* the next summon starts in the selected (A) state */
    ui_set_edit(0);
    nav_lut_lookup_release();
    /* Flight 2B2: the firmware resets the section mode to 0 between applies, so the apply hook
     * must keep rewriting it after the menu is gone for the live view to show the LUT.  LUTKEEP=1
     * now keeps the apply hook installed too (the payload stays resident; power cycle removes it).
     * Without LUTKEEP the 2A/2B behaviour is unchanged: release the site on every release path. */
    if (!cfg.lutkeep) nav_lut_apply_release();
    if (!cfg.lutkeep) nav_lut_img_release();
    if (cfg.l3dhook) st.l3d_rel = (u32)lut3d_hook_release();
    keyswallow_release();
    if (cfg.keyfilter && cfg.persist && st.keyhook == 0u && keyfilter_installed()) {
        /* navv9: do NOT restore record_writer on the exit press.  The key task may build the
         * record after this display-hook release, and the camera's Q.MENU shortcut on Fn2 would
         * then see the same press.  Keep the filter installed but narrow it to Fn2; the resident
         * key hook releases it after the key is fully up (plus a short grace). */
        keyfilter_set_mask(KF_K_FN2);
        st.kf_grace = 1u;
        st.kf_t = p_ticks();
        st.kf_zero_t = 0u;
    } else {
        keyfilter_release();
    }
    ui_hook_disable();          /* navv6 N1: put the UI task's own msg_recv bl back */
}

/* 2026-12-12 navv22-style release: ONE function, every patch released, then each site read
 * back.  The funnel is restored last (unhook()) because it IS the takeover.  g_rbad counts the
 * sites that still hold a patch, so "did the menu really give the camera back" is a number. */
static u32 g_rbad;

static u32 kh_site_word(void)
{
    /* 0x041B5C12 is halfword aligned: two aligned u16 reads, never an unaligned u32 */
    return (u32)p_peek16(0x041B5C12u) | ((u32)p_peek16(0x041B5C12u + 2u) << 16);
}

static void fhook_remove(void);
static u32 fhook_install(void);

static u32 nav_release_all(void)
{
    /* navv23: the floating card has no site of its own -- it rides the same funnel -- but
     * its state must not survive the release, or the next summon would draw a stale card. */
    nav_float_leave();
    fhook_remove();
    u32 bad = 0;
    lut_release_all();                     /* keyswallow + keyfilter + ui hook */
    osd_off_disarm(1);
    /* 2026-12-12: PERSIST=1 means "the resident key hook outlives the menu" -- releasing it
     * here is exactly what broke AF/AE re-summon in f6efe704 (kh_armed stays 0 for ever).
     * Only a card that does NOT ask for PERSIST gives the site back. */
    if (!cfg.persist && keyhook_armed()) keyhook_release();
    /* 2026-12-12: audit ONLY the sites this flight actually patched.  The first version checked
     * every site unconditionally and the first successful flight logged rbad=1 with
     * kswreq=0/kswinst=0/uihook=0 -- i.e. it complained about a site we never touched (the
     * firmware's own bytes there are not the constant we pinned).  A number that cannot tell
     * "we failed to restore" from "we were never there" is worse than no number. */
    if (st.osdoff) {
        if (p_peek32(0x0407F9AAu) != 0xB0CEB510u) bad++;   /* OSD applier body     */
        if (!(osd_off_shadow() & 1u)) bad++;               /* OSD plane enable     */
    }
    if (cfg.keyfilter) {
        /* navv9: during the Fn2 grace the site is INTENTIONALLY still ours; the resident key
         * hook restores it on key-up.  Auditing it now used to log a false rbad=1. */
        if (!st.kf_grace && p_peek32(KF_SITE) != KF_ORIG) bad++;
        if (p_peek32(KF_THUNK) != KF_THUNK_INSN) bad++;    /* thunk is never wiped */
    }
    if (cfg.kswallow) {
        /* 2026-12-12: these two were missing entirely, so a FAILED restore of the publisher
         * mute still logged rbad=0. */
        if (p_peek32(KSW_KEY_SITE) != KSW_KEY_ORIG) bad++; /* key publisher mute   */
        {   /* the touch site is halfword aligned: two u16 reads, never an unaligned u32 */
            u32 tw = (u32)p_peek16(KSW_TOUCH_SITE) | ((u32)p_peek16(KSW_TOUCH_SITE + 2u) << 16);
            if (tw != KSW_TOUCH_ORIG) bad++;
        }
    }
    if (cfg.uihook && !ui_site_ok()) bad++;                /* UI task recv site    */
    {
        /* PERSIST: the site is supposed to hold this build's BL after the release; anything
         * else (foreign word, stale payload) is still a read-back failure.
         * navv31: with CANARY=1 the same site holds the canary stub's BL instead. */
        u32 kh_want = cfg.canary ? (canary_armed() ? canary_patch() : 0xFE48F7FFu)
                                 : ((cfg.persist && keyhook_armed()) ? keyhook_patch() : 0xFE48F7FFu);
        if (kh_site_word() != kh_want) bad++;              /* keyhook site         */
    }
    unhook();                              /* the funnel LAST */
    if (p_peek32(FUNNEL) != FUNNEL_ORIG) bad++;
    g_rbad = bad;
    return bad;
}

static void away_leave(void)
{
    lut_release_all();          /* un-mute first, same order as the release path */
    osd_off_disarm(1);
    nav_persist();
    st.away = 0u;
    unhook();
    log_final();
}

/* 2026-12-09 AWAY: when the menu hides, the OSD plane still holds our composed page.  Passing
 * the swap through is not enough; clear the page so the camera's own live-view plane shows.
 * Transparent black (0x00000000) is the OSD word's alpha=0. */
static void blank_osd(u32 base, u32 stride)
{
    u32 y, x, w = cfg.panel_w ? cfg.panel_w : SCR_W;
    for (y = 0; y < SCR_H; y++) {
        u32 *row = (u32 *)(base + y * stride);
        for (x = 0; x < w; x++) row[x] = 0u;
    }
    nav_flush((void *)base, (u32)(SCR_H - 1u) * stride + w * 4u);
}

static u32 away_tick(void)
{
    u32 kw, mask, press;
    st.awayf++;
    /* fail closed: AWAY must not outlive AWAYMAX, so a wedged key word cannot leave the funnel
     * patched forever.  away_ms == 0 is "no ceiling" only in the sense that the card asked for it. */
    if (!cfg.away_ms || (p_ticks() - st.t_away) >= cfg.away_ms) { away_leave(); return 0u; }
    /* The funnel must still hold OUR patch.  A firmware write over it would make the page
     * unreachable; continuing to "suppress" nothing is worse than giving up cleanly.  Sampled, not
     * every exchange: one load per 64 frames is invisible, 60 per second is not worth it. */
    if (!st.dead && (st.awayf & 63u) == 0u && p_peek32(FUNNEL) != st.patched) {
        st.dead = 1u;
        away_leave();
        return 0u;
    }
    if (!cfg.keyaddr) return 0u;
    kw = p_peek32(cfg.keyaddr);
    press = (kw != st.keyword) ? (kw & ~st.keyword) : 0u;
    press |= st.kh_press;          /* edges latched by the key scan between exchanges */
    st.kh_press = 0u;
    st.keyword = kw;
    st.kh_prev = kw;
    if (!press) return 0u;
    mask = cfg.away_key ? cfg.away_key : DEF_AWAY_KEY;
    /* 2026-12-09: hidden Fn2 (KEY_BACK & ~AWAYKEY) fully exits the menu; AWAYKEY wakes it.
     * With KEY_BACK=0x480 and AWAYKEY=0x400, Fn2=0x80 is the exit edge. */
    {
        u32 exit_mask = cfg.key_back & ~mask;
        if (exit_mask && (press & exit_mask)) { away_leave(); return 0u; }
    }
    if (press & mask) {
        st.away = 0u;
        st.frames = 0u;            /* rebuild the budget from scratch */
        st.t0 = p_ticks();
        st.awake++;
        st.repaint = 1u;           /* the page must be composed again on the next visible exchange */
        /* AWAY released SWALLOW/OSDOFF on the way in; put them back before the page returns,
         * otherwise the camera's keys/touch and OSD would fight the menu. */
        if (cfg.kswallow) st.kswst = keyswallow_install(cfg.kswallow);
        if (cfg.osdoff) st.osdst = osd_off_install();
    }
    return 0u;                     /* AWAY: never touch the surface record */
}

/* returns 1 = suppress the exchange, 0 = let the funnel run.
 * Bounded work: record reads + *idxp write + one eglWaitClient + optional fingerprint sample.
 * No file I/O except the single final log, no sleeping, no allocation, and (unless the operator
 * asked for RERENDER=N) no pixel writes. */
/* ===========================================================================
 * navv23: THE FLOAT BRANCH -- draw the card, then let the exchange happen
 *
 * This is the whole difference from the freeze path: hook_swap returns 0 here, so the stub
 * replays the two displaced instructions and the firmware's own swap runs.  Live view keeps
 * updating; the card rides on the frame that is about to be shown.
 *
 * What it does NOT do: write *idxp, call eglWaitClient (unless FWAIT asks), compose a page,
 * change the budget, or touch a pixel outside the card rectangle.  The rect is the card's
 * own 322x370 (or FPROBE's FRECT), and nav_float_blit() skips every source pixel whose
 * alpha is 0, so the untouched area stays byte-identical.
 * ========================================================================= */
static u32 float_draw_bands(rec_t *r, int x0, int x1, int y0, int y1, int mode)
{
    int b;
    unsigned px = 0u;

    for (b = 0; b < BANDS; b++) {
        int by = b * BAND_H;
        if (by >= y1 || by + BAND_H <= y0) continue;
        g_band(band_buf, by, BAND_H);
        if (cfg.fprobe) { if (!nav_float_probe_draw(by, BAND_H)) continue; }
        else            { if (!nav_float_draw(by, BAND_H)) continue; }
        if (cfg.ftarget == 2u) {
            /* report 6.6 branch 2: the record's front/back pair may alternate, so paint both */
            px += nav_float_blit(r->front, r->stride, by, BAND_H, x0, x1, y0, y1, mode, cfg.falpha);
            px += nav_float_blit(r->back,  r->stride, by, BAND_H, x0, x1, y0, y1, mode, cfg.falpha);
        } else {
            u32 base = (cfg.ftarget == 1u) ? r->front : r->back;
            px += nav_float_blit(base, r->stride, by, BAND_H, x0, x1, y0, y1, mode, cfg.falpha);
        }
    }
    return px;
}

/* ===========================================================================
 * navv24 (2026-12-13): THE OpenVG PROBE -- read only, not one byte written
 *
 * WHY THIS EXISTS
 *   The B route (Luminol's kernel OpenVG HUD, _refs/Luminol/sdk/src/s5_ui_render.c:1923)
 *   needs 21 firmware entry points and 4 global contexts that GX9 has not been made to
 *   name yet (docs/analysis/OpenVG-移植差距表-2026-12-13.md).  The static analysis can
 *   only propose candidates; whether a candidate IS the VG state block is a fact about
 *   the running camera.  This probe reads the candidates the card names and logs them, so
 *   one flight turns "is this it?" into a number.
 *
 * WHAT IT DOES
 *   GADDR1..8   one p_peek32 each, logged as ga1..ga8
 *   GSCAN/GSCANLEN
 *               walk that window in 4-byte steps (64 KiB ceiling: bounded work, run from
 *               entry() not from the swap hook) and count words that are OpenVG 1.1 state
 *               enumerations.  A real state block shows as a RUN of consecutive such words,
 *               so gruns= counts 4-word runs -- a stray 0x1100 elsewhere does not.
 *
 * WHAT IT CANNOT DO
 *   It cannot tell whether a VG FUNCTION exists: that needs a call, and calling a wrong
 *   address kills the GUI task.  Function addresses stay a static-analysis question.
 * ========================================================================= */
static u32 gfx_hits, gfx_first, gfx_runs;

/* OpenVG 1.1 state enumerations (s5_ui_render.c:29-46).  A state block is a struct of these. */
static int vg_state_word(u32 w)
{
    if (w >= 0x1100u && w <= 0x1105u) return 1;          /* MATRIX_MODE..IMAGE_MODE      */
    if (w == 0x1110u || w == 0x1121u) return 1;          /* STROKE_LINE_WIDTH / CLEAR_COLOR */
    if (w == 0x1130u || w == 0x1131u) return 1;          /* MASKING / SCISSORING         */
    if (w == 0x1170u) return 1;                          /* COLOR_TRANSFORM              */
    if (w >= 0x1400u && w <= 0x1403u) return 1;          /* the four matrices            */
    return 0;
}

/* the same window the key word is held to: a fault inside entry() would kill the flight */
static int gfx_addr_ok(u32 a)
{
    u32 t6 = a >> 26;
    return (t6 && t6 < 16u && (a & 3u) == 0u) ? 1 : 0;
}

static void gfx_probe_run(void)
{
    u32 i;
    gfx_hits = 0u; gfx_first = 0u; gfx_runs = 0u;
    if (!cfg.gfxprobe) return;

    /* the eight named candidates: one load each */
    for (i = 0; i < 8u; i++) {
        if (!cfg.gaddr[i] || !gfx_addr_ok(cfg.gaddr[i])) continue;
        (void)p_peek32(cfg.gaddr[i]);                    /* the log reads it again; this warms it */
    }

    if (!cfg.gscan || !gfx_addr_ok(cfg.gscan) || !cfg.gscanlen) return;
    {
        u32 n = cfg.gscanlen >> 2;
        if (n > 0x4000u) n = 0x4000u;                    /* 64 KiB: ~1 ms of loads, entry only */
        for (i = 0; i < n; i++) {
            u32 a = cfg.gscan + i * 4u;
            u32 w;
            if (!gfx_addr_ok(a)) break;                  /* never walk out of the RAM window */
            w = p_peek32(a);
            if (!vg_state_word(w)) continue;
            if (!gfx_hits) gfx_first = a;
            gfx_hits++;
            if (i + 4u <= n) {
                u32 j, run = 1u;
                for (j = 1u; j < 4u; j++)
                    if (vg_state_word(p_peek32(a + j * 4u))) run++;
                if (run == 4u) gfx_runs++;
            }
        }
    }
}

/* navv25: FDLPROBE -- read-only FDL context probe (one entry-time pass).
 *
 * The FDL reverse-engineering (docs/analysis/FDL-GX9接口逆向-2026-12-14.md) narrowed the
 * missing "FDL context" to three .data globals and their neighbours:
 *   0x07DF2A74  slot table / engine context   (read by 0x048018FA)
 *   0x07DF29FC  font/glyph buffer pool state  (+0 base, +4 flag, +8 size, +0xC cur)
 *   0x07DF2A64  font metrics / slot size      (12 readers across layout/draw/cache)
 *   0x07DF2A58  neighbour (loaded next to G3)
 *   0x07DF2A00  neighbour (loaded by the draw path)
 * This probe reads the five words and, when a word is a RAM pointer, its first few fields.
 * READ ONLY: not one byte written, one pass from entry(), never from the swap hook.
 */
static u32 fdl_g1, fdl_g2, fdl_g3, fdl_a58, fdl_a00;
static u32 fdl_d1[2], fdl_d2[3], fdl_d3[2];

static void fdl_probe_run(void)
{
    u32 i;

    fdl_g1 = fdl_g2 = fdl_g3 = fdl_a58 = fdl_a00 = 0u;
    for (i = 0; i < 2u; i++) fdl_d1[i] = 0u;
    for (i = 0; i < 3u; i++) fdl_d2[i] = 0u;
    for (i = 0; i < 2u; i++) fdl_d3[i] = 0u;
    if (!cfg.fdlprobe) return;

    fdl_g1 = p_peek32(0x07DF2A74u);
    fdl_g2 = p_peek32(0x07DF29FCu);
    fdl_g3 = p_peek32(0x07DF2A64u);
    fdl_a58 = p_peek32(0x07DF2A58u);
    fdl_a00 = p_peek32(0x07DF2A00u);

    if (gfx_addr_ok(fdl_g1)) {
        fdl_d1[0] = p_peek32(fdl_g1);
        fdl_d1[1] = p_peek32(fdl_g1 + 4u);
    }
    if (gfx_addr_ok(fdl_g2)) {
        fdl_d2[0] = p_peek32(fdl_g2);
        fdl_d2[1] = p_peek32(fdl_g2 + 4u);
        fdl_d2[2] = p_peek32(fdl_g2 + 8u);
    }
    if (gfx_addr_ok(fdl_g3)) {
        fdl_d3[0] = p_peek32(fdl_g3);
        fdl_d3[1] = p_peek32(fdl_g3 + 4u);
    }
}

/* navv24: draw ONE half-transparent rectangle with the firmware's own OpenVG.
 *
 * WHY THIS EXISTS
 *   The OpenVG route's whole premise is "we can call vg_* here".  GAPIPROBE proves the
 *   context exists and is OpenVG; this proves the DRAWING path works -- a visible rectangle
 *   on the live view is the last piece of evidence before rewriting the card.
 *
 * WHY THESE CALLS (Luminol s5_ui_render.c:291-318, 1298-1312)
 *   A rectangle is a VG path: MOVE_TO + three LINE_TO + CLOSE, integer S16 coordinates,
 *   filled with a solid paint.  vg_draw_path_dmp is the DMP variant Luminol actually uses
 *   (the plain vg_draw_path is the Khronos one).
 *
 * COORDINATES
 *   OpenVG's origin is bottom-left, so y is flipped against the panel height.  This uses
 *   480 (the panel height measured on hardware) rather than querying the surface: if the
 *   flip is wrong the rectangle still lands on screen, just at a different height, and
 *   that is a visible answer either way.
 *
 * COLOUR
 *   VG_PAINT_COLOR takes four FLOATS (0..1), not bytes.  The payload is built with
 *   -mfloat-abi=soft and does not link libgcc, so (float)v/255 would pull in
 *   __aeabi_ui2f/__aeabi_fdiv -- the four bit patterns below are those values computed
 *   once (amber 240/173/20 at 60 % alpha) instead.
 *
 * FAILURE
 *   Returns 3 when vgCreatePaint gives no handle, 0 when the path was drawn.  Any earlier
 *   failure (no context, wrong API, vgGeti did not return) never reaches here -- the
 *   caller's chain stops first, so this can only run on a context that already answered. */
/* navv24: copy one band of rows from src to dst (both scan-out buffers, stride in bytes).
 * Used by VGMIX: VG can only draw into the EGL back buffer, and on this body that buffer is
 * never scanned (idxflips=0 over 180 exchanges), so the pixels have to be moved to front.
 * Same cache discipline as nav_float_blit: drop stale lines before reading, clean after
 * writing -- the panel reads the uncached alias, so the writes must be complete. */
static u32 vg_blit_band(u32 dst, u32 src, u32 stride, u32 y0, u32 h, u32 w)
{
    u32 y, x, rows = 0u;
    u32 span = (w * 4u + 63u) & ~63u;
    for (y = y0; y < y0 + h; y++) {
        u32 so = src + y * stride;
        u32 dof = dst + y * stride;
        plat_dcache_clean_inv((void *)(so & ~63u), span);
        for (x = 0u; x < w; x++) p_poke32(dof + x * 4u, p_peek32(so + x * 4u));
        plat_flush((void *)(dof & ~63u), span);
        rows++;
    }
    return rows;
}

/* navv24: one framebuffer word, cache dropped first.
 *
 * D-cache clean/invalidate is NOT a GPU completion barrier -- it only makes the CPU see what
 * the GPU has already written (docs/analysis/OpenVG-像素不可见-问题描述-2026-12-14.md).  A
 * caller that needs "the draw has landed" must eglWaitClient() first.
 *
 * WHY SIX ROWS: the first version sampled y=240 and y=600 only.  If the panel maps
 * y_mem = 719 - y_VG, a vgClear band at VG y 480..720 lands on memory rows 0..239 and BOTH
 * points miss it -- the comparison would report "no change" no matter what the draw did.
 * Sampling every 120 rows across the full height makes the result independent of the mapping. */
#define PX_ROWS 6
static const int px_row[PX_ROWS] = { 60, 180, 300, 420, 540, 660 };

static u32 px_sample(u32 base, u32 stride, int x, int y)
{
    u32 a = base + (u32)y * stride + (u32)x * 4u;
    plat_dcache_clean_inv((void *)(a & ~63u), 64u);
    return p_peek32(a);
}

static void px_group(u32 base, u32 stride, u32 *out)
{
    int i;
    for (i = 0; i < PX_ROWS; i++) out[i] = px_sample(base, stride, 432, px_row[i]);
}

/* navv25 (2026-12-14): the COMPLETE OpenVG state bracket, after Luminol's overlay pass.
 *
 * WHY THIS REPLACES THE PER-PROBE SAVES
 *   The first rectangle probe saved 4 items (fill paint, matrix mode, blend, path matrix) and
 *   the clear probe 2 more.  Luminol saves 13 scalar/paint values + VG_CLEAR_COLOR + four
 *   matrices before every overlay (s5_ui_render.c:1987-2010) and restores them in strict
 *   reverse order (:2082-2104).  The gap is the P2 defect: the camera's AF frame stopped
 *   drawing while the probe ran (touch focus too), which says a state the firmware relies on
 *   -- masking / fill rule / image matrix -- was left changed.
 *
 * STACK
 *   The payload budget is 256 B per frame (check_navv4.py:224); the bracket is 208 B, so it
 *   lives in .bss instead.  One live bracket at a time: a nested save is a no-op and the
 *   outer restore owns the state.  Every caller is in hook_swap (one display task).
 */
/* navv25: the implementation lives in nav_vg_state.c so the host test can assert the order;
 * the calls below are nav_vg_state_save() / nav_vg_state_restore(). */

/* navv24: THE DECISIVE EXPERIMENT -- can vgClear put pixels where we can see them?
 *
 * The path drawing returned success for 180 frames (vgstep=2, gvge=0) and showed nothing,
 * and it also left the camera unable to draw its AF frame.  Both point at the same unknown:
 * is the surface OpenVG draws into the one the panel shows?
 *
 * vgClear answers that with four integers: no paint object, no path data, no matrix, no
 * paint-state churn.  Only CLEAR_COLOR and SCISSORING are touched, and both are restored.
 * A band across the bottom is used rather than the whole screen so the live view stays
 * visible: if this band appears, drawing reaches the panel and the earlier failure was
 * geometry; if it does not, the target buffer is wrong and the hook point must move.
 *
 * vgClear is bottom-up: y=480..720 of a 720-tall surface is the BOTTOM of the panel. */
static u32 vg_clear_try(void)
{
    u32 cc[4];

    cc[0] = 0x3F70F0F1u;    /* 240/255  amber R */
    cc[1] = 0x3F2DADAEu;    /* 173/255        G */
    cc[2] = 0x3DA0A0A1u;    /*  20/255        B */
    cc[3] = cfg.vgsolid ? 0x3F800000u : 0x3F19999Au;   /* VGSOLID: opaque vs 60% */

    /* SCISSORING is already 0 from nav_vg_state_save(), and CLEAR_COLOR is restored by
     * nav_vg_state_restore(): this function only writes the colour it draws with. */
    s5_fw_vg_setfv(S5_VG_CLEAR_COLOR, 4, cc);
    s5_fw_vg_clear(0, 480, 864, 240);
    return 0u;
}

static u32 vg_rect_try(void)
{
    static const u8 segs[5] = { 0x02u, 0x04u, 0x04u, 0x04u, 0x00u };  /* MOVE, LINE x3, CLOSE */
    short coords[8];
    u32 col[4];
    u32 paint;
    int x0 = 100, y0 = 100, w = 400, h = 200, sh = 480;

    /* nav_vg_state_save() already loaded identity on all four matrices and set MASKING /
     * SCISSORING 0, BLEND=SRC_OVER and FILL_RULE=NON_ZERO.  All this function owns is the
     * paint object and the path; nav_vg_state_restore() puts the firmware's paint back. */
    coords[0] = (short)x0;            coords[1] = (short)(sh - y0 - h);
    coords[2] = (short)(x0 + w);      coords[3] = (short)(sh - y0 - h);
    coords[4] = (short)(x0 + w);      coords[5] = (short)(sh - y0);
    coords[6] = (short)x0;            coords[7] = (short)(sh - y0);

    col[0] = 0x3F70F0F1u;    /* 240/255  amber R */
    col[1] = 0x3F2DADAEu;    /* 173/255        G */
    col[2] = 0x3DA0A0A1u;    /*  20/255        B */
    col[3] = 0x3F19999Au;    /* 153/255 = 0.60 alpha */

    paint = s5_fw_vg_create_paint();
    if (!paint) return 3u;
    s5_fw_vg_set_param_i(paint, S5_VG_PAINT_TYPE, (i32)S5_VG_PAINT_TYPE_COLOR);
    s5_fw_vg_set_param_fv(paint, S5_VG_PAINT_COLOR, 4, col);
    s5_fw_vg_set_paint(paint, (u32)S5_VG_FILL_PATH);
    s5_fw_vg_draw_path_dmp(0u, 1u /* VG_PATH_DATATYPE_S_16 */, 0x3F800000u /* 1.0f */,
                           0u /* 0.0f */, 5, segs, coords, (u32)S5_VG_FILL_PATH);
    s5_fw_vg_destroy_paint(paint);
    return 0u;
}

static u32 float_frame(rec_t *r)
{
    int x0, x1, y0, y1, mode;
    u32 t0, px;

    /* 1. one key word per exchange, the same contract as the freeze path's poll: only a
     *    0->1 edge acts, and the resident key hook's latched edges are OR'd in so a tap
     *    that starts and ends between two exchanges is not lost. */
    if (cfg.keyaddr) {
        u32 kw = p_peek32(cfg.keyaddr);
        u32 press = (kw != st.keyword) ? (kw & ~st.keyword) : 0u;
        press |= st.kh_press;
        st.kh_press = 0u;
        st.keyword = kw;
        st.kh_prev = kw;
        if (press) {
            st.keyev++;
            if (nav_float_key(press) == 2) {
                /* Fn2: close the card and give the camera its display back.  This is the
                 * same release path the full-screen menu's BACK takes (navanav.c:1467). */
                nav_float_leave();
                nav_release_all();
                nav_persist();
                log_final();
                return 0u;                     /* this exchange runs for real */
            }
        }
        /* 2026-12-14: a held UP/DOWN has no new edge -- repeat it here. */
        (void)nav_float_hold(kw, p_ticks());
    }

    /* 2. the rectangle: the card's own, or FPROBE's.  mode 1 (software alpha) is the card's
     *    only mode; the probe can ask for mode 0 to test whether the display layer honours
     *    the alpha byte by itself (report 6.3 test D). */
    if (cfg.fprobe) {
        nav_float_probe_rect(&x0, &x1, &y0, &y1);
        mode = cfg.fblend ? 1 : 0;
    } else {
        nav_float_rect(&x0, &x1, &y0, &y1);
        mode = 1;
    }
    if (x0 < 0) x0 = 0;
    if (x1 > (int)SCR_W) x1 = (int)SCR_W;
    if (y0 < 0) y0 = 0;
    if (y1 > SCR_H) y1 = SCR_H;
    if (x1 <= x0 || y1 <= y0) return 0u;

    /* 3. drain the GPU queue once, before the first read of a buffer the GPU just wrote
     *    (report 3.3).  Counted in st.eglw so the log can say whether it was asked for. */
    if (cfg.fwait && st.frames == 1u) {
        ((u32 (*)(void))(EGL_WAIT_CLIENT | 1u))();
        st.eglw++;
    }

    /* 4. draw + composite, band by band, only where the rectangle is */
    t0 = p_ticks();
    px = float_draw_bands(r, x0, x1, y0, y1, mode);
    st.fl_ms = p_ticks() - t0;
    st.fl_px += px;
    st.fl_frames++;

    /* 5. THE POINT: the exchange happens.  The stub replays the two displaced instructions
     *    and continues at the funnel, so the firmware swaps the frame we just drew on. */
    return 0u;
}

u32 hook_swap(u32 surface, u32 *idxp)
{
    rec_t r;
    u32 why;
    /* 2026-12-13: A LATER BOOT.  The soft power-off keeps RAM, so a flight that was still open when
     * the camera went off is still installed here -- with its t0, its composed page and every
     * other site it patched -- while sys_ticks has restarted from zero.  Until now that leftover
     * state fell into the release path on the first good exchange of the NEXT boot: it replayed
     * the previous flight's 11-word visibility record through the applier and wrote the card,
     * from the display task, while the firmware was still bringing the display up.  That is the
     * "white live view after a menu-open restart": the live view came up with no picture while
     * OSD, keys and capture were fine, and OSDOFF=0 removed it on hardware.
     *
     * So give the camera back and do NOTHING else: the sites go back byte for byte, no card I/O,
     * no builder, no replay, no log.  The next flight's leftover_recover() then finds the sites
     * already original, and its log says stale=/prevopen= instead.  This must stay the first
     * statement of the hook: AWAY, LOGPERIOD, the LUT push and the record read all follow it. */
    if (st.t0 && (int)(p_ticks() - st.t0) < 0) {
        st.stale++;
        (void)leftover_recover();
        unhook();                 /* nothing left to restore: done=1 and the summon latch reset */
        return 0u;                /* this exchange runs for real */
    }
    /* navv4 AWAY: while hidden the hook must behave as if it were not installed -- no record read,
     * no *idxp write, no pixel work.  AWAY=0 leaves st.away at 0 forever, so this is one compare on
     * the shipped path. */
    /* navv9: a cold-boot re-summon can install the funnel while the display layer is not ready.
     * If no page ever composes, st.done stays 0 and the resident key hook swallows every later
     * AF/AE (the "second cold boot cannot summon until a hot restart" report).  Give the camera
     * back after 3 s so the next hold is a fresh summon; log rwd=1 for the flight.
     * 2026-12-14: FLOAT/FPROBE never compose a page by design (they draw the card and let the
     * exchange happen), so this watchdog must not apply to them -- otherwise the card closed
     * itself three seconds after the summon.  Their own failure path is install()/float_enter(). */
    if (st.open_t && !st.composed && !cfg.flt && !cfg.fprobe &&
        (p_ticks() - st.open_t) >= 3000u) {
        st.open_wd++;
        st.open_t = 0u;
        nav_release_all();
        unhook();
        log_final();
        return 0u;
    }
    if (st.away) return away_tick();
    st.frames++;
    /* navv19 transplant: periodic summary every LOG_PERIOD_FRAMES suppressed exchanges.
     * A frame counter, not `frames % N`: a runtime modulo pulls in __aeabi_uidivmod. */
    st.logper++;
    /* 2026-12-12: LOGPERIOD is opt-in (default 0 = off).  A full card-log write from the swap
     * funnel every few seconds is card I/O inside the display task; it stays available for a
     * flight that wants the crash insurance, but it is no longer the default. */
    if (cfg.logperiod && st.logper >= cfg.logperiod) { st.logper = 0u; log_emit(2u); }
    /* navv6 LUT: the swap hook runs every frame (frames= is its counter) while the IP builder does
     * not, so the table is pushed here.  LUT=0 makes this one compare that never branches. */
    if (cfg.lut) (void)nav_lut_push(cfg.lutidx);
    why = rec_find(surface, &r);
    if (why || !idxp) {
        st.skipped++;
        st.why = why ? why : WHY_SCR;
        return 0u;                                          /* let the firmware swap normally */
    }
    /* navv25: the present hook paints the front buffer; latch the pair the record names. */
    st.fhfront = r.front;
    st.fhstride = r.stride;
    /* navv24: the B-route go/no-go probe.  Three levels, each gated by the one before it:
     *
     * Level 1 (GAPIPROBE=1): pure memory reads -- the only firmware call is
     *   eglGetCurrentContext, which the graphics stack itself calls every frame.
     *     gctx=   the context pointer at this point in the swap path
     *     gapi=   [ctx+8]: 0x30A1 OpenVG / 0x30A0 GLES / 0x30A2 GL / 0 none
     *     gready= 1 when the payload may call vg_* here
     * Level 2 (GAPIPROBE=1 GAPIVG=1): also calls vgGeti(VG_MATRIX_MODE) + vgGetError(),
     *   which proves the VG entry points actually RUN, not merely that a context exists.
     * Level 3 (GAPIPROBE=1 GAPIVG=1 VGRECT=1): draws one half-transparent rectangle, once
     *   per frame for GAPIDRAW frames, so the operator can SEE the answer on the live view.
     *
     * Every frame passes through (return 0): the camera keeps its own screen and its own
     * frame rate; nothing is frozen and no budget is consumed.  After GAPIDRAW frames the
     * payload unhooks and writes the final log. */
    if (cfg.gapiprobe) {
        if (!st.gap_done) {
            u32 ctx;
            st.gap_done = 1u;
            st.gap_frames = 0u;
            ctx = s5_fw_egl_get_current_ctx();
            st.gap_ctx = ctx;
            st.gap_api = 0u;
            if (ctx >= 0x04000000u && ctx < 0x40000000u && (ctx & 3u) == 0u)
                st.gap_api = p_peek32(ctx + 8u);
            /* Level 4 (GAPISURF=1): is the EGL state here the one for OUR surface?
             * eglGetCurrentSurface takes EGL_DRAW/EGL_READ (0x3059/0x305A).  A match with the
             * record's surface means this task owns the EGL state we are reading, and only
             * the CONTEXT field is odd (a handle, not a pointer).  A zero means no state at
             * all -- i.e. the hook point is wrong, not the VG.
             *
             * The three slot reads are the ones the static analysis could not produce
             * (OpenVG-可行性 §Q4).  They use the LOW alias (high VA - 0x80000000), the same
             * convention as every other read in this payload (RO_SCR_LCD 0x07F98248).  They
             * are range-checked before any dereference: a bogus slot must not become an
             * unmapped load inside the display task. */
            if (cfg.gapisurf) {
                st.gs_gerr = s5_fw_egl_query_api();   /* 0x30A1 = OpenVG (see s5_fw_api_gx9.h) */
                st.gs_draw = s5_fw_egl_get_current_surf(S5_EGL_DRAW);
                st.gs_read = s5_fw_egl_get_current_surf(S5_EGL_READ);
                st.gs_match = (st.gs_draw && st.gs_draw == r.surf) ? 1u : 0u;
                st.gs_es = p_peek32(0x07E67774u);
                st.gs_vs = p_peek32(0x07E5BEE0u);
                st.gs_ve = p_peek32(0x07E5FB34u);
                st.gs_esapi = 0u;
                if (st.gs_es >= 0x04000000u && st.gs_es < 0x40000000u && (st.gs_es & 3u) == 0u)
                    st.gs_esapi = p_peek32(st.gs_es + 8u);
                /* the surface's REAL size: the document's first prerequisite.  Without it the
                 * band's y range is a guess, and so is every sample point. */
                {
                    i32 qw = -1, qh = -1;
                    (void)s5_fw_egl_query_surface(0u, r.surf, S5_EGL_WIDTH, &qw);
                    (void)s5_fw_egl_query_surface(0u, r.surf, S5_EGL_HEIGHT, &qh);
                    st.qw = (qw > 0) ? (u32)qw : 0u;
                    st.qh = (qh > 0) ? (u32)qh : 0u;
                }
            }
            st.gap_ready = (u32)s5_gx9_vg_context_ready();   /* query_api, not a context pointer */
            if (cfg.gapivg && st.gap_ready) {
                st.gap_vgmode = (u32)s5_fw_vg_geti(S5_VG_MATRIX_MODE);
                st.gap_vgerr  = s5_fw_vg_get_error();
            }
        }
        /* Level 3, repeated: one frame of rectangle is invisible, a few seconds is not.
         * gap_ready was decided ONCE, above, on a context that already answered. */
        if ((cfg.vgrect || cfg.vgclear) && st.gap_ready && st.gap_frames < cfg.gapdraw) {
            int first = (st.gap_frames == 0u);
            int second = (st.gap_frames == 1u);
            if (cfg.gpxprobe && (first || second)) {
                /* drain the GPU first: a read racing an unfinished draw reports the old word
                 * and looks exactly like "the draw never happened". */
                if (cfg.fwait) ((u32 (*)(void))(EGL_WAIT_CLIENT | 1u))();
                if (first) {
                    px_group(r.back, r.stride, st.px_b);
                    st.px_fb = px_sample(r.front, r.stride, 432, px_row[2]);
                } else {
                    /* second entry = the frame AFTER the draw.  This is the one that tells
                     * "our band reached the panel" from "the firmware repainted over it":
                     * if the band is in FRONT now, the swap worked and the band is on screen. */
                    px_group(r.front, r.stride, st.px_nf);
                    px_group(r.back,  r.stride, st.px_nb);
                }
            }
            nav_vg_state_save();
            st.vgstep = 1u;
            st.vgret = cfg.vgclear ? vg_clear_try() : vg_rect_try();
            nav_vg_state_restore();
            if (st.vgret == 0u) st.vgstep = 2u;
            if (cfg.vgmix && st.vgret == 0u) {
                /* the band sits in back at memory rows 0..239 (vgClear flips y against 720);
                 * put it where the panel actually looks.
                 *
                 * blit_ms matters: the copy competes with the firmware's own repaint of front,
                 * and if it takes a large share of the frame period the band flickers -- that
                 * is the difference between "slow copy" and "no scan-out of back at all". */
                u32 bt = p_ticks();
                st.blit_rows = vg_blit_band(r.front, r.back, r.stride, 0u, 240u, 864u);
                st.blit_ms = p_ticks() - bt;
            }
            if (cfg.gpxprobe && first) {
                if (cfg.fwait) ((u32 (*)(void))(EGL_WAIT_CLIENT | 1u))();
                px_group(r.back, r.stride, st.px_a);
                st.px_fa = px_sample(r.front, r.stride, 432, px_row[2]);
            }
            st.gap_frames++;
        }
        if (st.frames >= cfg.gapdraw) {
            nav_release_all();
            log_final();
        }
        return 0u;                     /* every frame runs for real: live view stays live */
    }
    /* navv23: the LUT floating card.  FLOAT or FPROBE turns this exchange into
     * "draw the card, then let it happen": no *idxp write, no freeze, no budget.
     * Live view keeps updating and the card rides the frame the firmware shows. */
    if (cfg.flt || cfg.fprobe) return float_frame(&r);
    if (st.frames == 1u) {                                  /* first call: latch identity */
        st.rec = r.rec; st.scr = r.scr; st.surf = r.surf; st.w = r.w; st.h = r.h;
    }
    /* navv4 AWAY: coming back from the hidden state, the front buffer holds whatever the firmware
     * drew while we were away, so the page has to be composed again before the freeze resumes. */
    /* navv4 PIXGUARD: before the FIRST compose the front buffer must look like pixels.
     * Not ready -> let this exchange run for real and try again next swap; after PIXRETRY
     * swaps, un-hook and leave the camera its own screen (the safe fallback). */
    if (cfg.pixguard && !st.composed && !pix_guard_ok(r.front, r.stride)) {
        st.pix_tries = pix_guard_tries();
        st.pixzero = pix_guard_zero(); st.pixones = pix_guard_ones();
        st.pixalpha = pix_guard_alpha(); st.pixuni = pix_guard_uniform();
        /* 2026-12-11 run9: never let a stale blank reading hide the menu for long.  After
         * PG_FORCE_AFTER attempts accept the buffer and compose; nav_flush()'s DSB fix
         * removed the garbled-frame root cause.  The card's PIXRETRY stays the fail-closed
         * path for the remaining attempts. */
        if (st.pix_tries >= PG_FORCE_AFTER) {
            pix_guard_latch();
        } else if (st.pix_tries >= cfg.pixretry) {
            st.why = PG_WHY_PIX;
            /* Release EVERY patch before un-hooking.  The menu never came up, so nothing we
             * installed may stay behind: without this the keyfilter kept swallowing the menu
             * keys and OSDOFF kept the OSD off after the payload had already given up -- the
             * 2026-12-11 run3 "keys dead + OSD gone" report. */
            nav_release_all();
            log_final();
            return 0u;
        } else {
            return 0u;
        }
    }
    if (st.repaint) {
        st.repaint = 0u;
        st.h_exp = compose(r.front, r.stride);
        st.composed = 1u;
    }
    /* The whole point of freezing is that this index never moves: the firmware believes it swapped,
     * but *idxp is written back with the same value.  Count any deviation instead of silently
     * overwriting it -- that makes "did the freeze hold?" a number in the card log rather than an
     * inference from the last frame's value.  (st.frames == 1 latches it, so the first call is not a
     * flip.) */
    if (st.frames > 1u && r.idx != st.idx) st.idxflip++;
    st.idx = r.idx; st.stride = r.stride; st.front = r.front; st.back = r.back;
    st.scr = r.scr;                         /* navv10: which screen record matched (LCD vs TV) */
    /* PROBE-1: once we have painted, watch the plane source on every exchange.  A move
     * away from our buffer is exactly what would blank the screen while intact= stays
     * perfect.  Read-only (one p_peek32), counted, and the first offender is kept. */
    if (st.composed) {
        u32 pw = p_peek32(RO_PLANE_TAB + 0x0Cu) & ~BUS_BIT;
        if (pw != r.front) {
            if (st.pl0_mis == 0u) { st.pl0_x = pw; st.pl0_first = st.frames; }
            st.pl0_mis++;
        }
    }

    /* release: budget exhausted -> restore the funnel and let THIS exchange happen for real.
     * navv4: disarm the OSD filter BEFORE the log so the log's osd0= is the restored shadow word. */
    if (st.frames > cfg.frames || (cfg.hold_ms && (p_ticks() - st.t0) >= cfg.hold_ms)) {
        nav_release_all();          /* navv22: one release path, with read-back */
        nav_persist();
        /* navv4 AWAY: instead of removing the hook -- after which nothing is left on the swap path
         * to watch for a key -- go hidden and keep watching.  AWAY=0 keeps the shipped path, and
         * the log stays byte-identical because log_final() is not reached here in that case. */
        if (cfg.away) {
            blank_osd(r.front, r.stride);   /* remove our page before letting the camera swap */
            st.away = 1u;
            st.t_away = p_ticks();
            st.away_n++;
            return 0u;                 /* this exchange runs for real, like the release path */
        }
        log_final();
        return 0u;
    }

    /* ---- INTERACTION: exactly ONE p_peek32(KEYADDR) per suppressed exchange -----------------
     * Not reached at all when KEYADDR=0: no load, no compare, no pixel -- novahold, bit for bit.
     * Only a CHANGE of the word is decoded, and only a 0->1 edge acts, so a held key does not repeat
     * and releasing a key is not an event.  A change with no masked bit costs one compare. */
    if (cfg.keyaddr) {
        u32 kw = p_peek32(cfg.keyaddr);
        u32 press;
        st.keyreads++;
        /* 2026-12-12: OR in the edges the resident key hook latched between two exchanges.
         * The old code only looked at this one sample, so a tap that began and ended inside the
         * same frame interval was lost ("sometimes a key does nothing"). */
        press = (kw != st.keyword) ? (kw & ~st.keyword) : 0u;
        press |= st.kh_press;
        st.kh_press = 0u;
        st.keyword = kw;
        st.kh_prev = kw;
        if (press) {
                if (nav_key(press)) {                        /* KEY_BACK: novahold's release path */
                    nav_release_all();          /* navv22: one release path, with read-back */
                    nav_persist();
                    /* 2026-12-09: with AWAY=1, a manual Fn2/BACK exit hides the page instead of
                     * unhooking, so AWAYKEY can summon it again.  blank_osd removes the page from
                     * the OSD plane before the camera resumes; hidden Fn2 fully exits (away_tick). */
                    if (cfg.away) {
                        blank_osd(r.front, r.stride);
                        st.away = 1u;
                        st.t_away = p_ticks();
                        st.away_n++;
                        return 0u;             /* this exchange runs for real */
                    }
                    log_final();
                    return 0u;                               /* this exchange runs for real */
                }
        }
        /* 2026-12-14: a held UP/DOWN repeats in the list. */
        nav_hold_repeat(kw);
    }

    /* is the frozen frame still ours? (8 cache-line drops + 64 reads, every 8th exchange) */
    if (cfg.intact && st.composed && (st.frames & 7u) == 0u) {
        u32 b, bad = 0;
        st.intact_n++;
        for (b = 0; b < BANDS; b++) {
            if (hash_fb_band(r.front, r.stride, b) == st.hb_osd[b]) continue;
            bad++;
            if (cfg.repair) compose_band(r.front, r.stride, b);   /* only the band that was touched */
        }
        st.rep_bands += bad;
        /* Someone else wrote into the frame we froze (the firmware's OSD/UI task, or a plane that is
         * not ours).  REPAIR=1 re-composes ONLY the bands that changed, on the sample tick -- cheaper
         * than the whole page, so the corruption is on screen for less time.
         * intact_ok still counts only the samples found wholly intact, so the log keeps telling the
         * truth about how often the frame is violated; rep_bands says how wide the damage was. */
        if (!bad) st.intact_ok++;
        else if (cfg.repair) st.repairs++;
    }

    /* optional repair (RERENDER=N): re-paint the same page every Nth suppressed exchange.
     * A countdown instead of `suppressed % N`: a runtime modulo pulls in __aeabi_uidivmod. */
    if (cfg.rerender && st.composed) {
        st.rr--;
        if (st.rr == 0u) {
            st.h_exp = compose(r.front, r.stride);
            st.rerenders++;
            st.rr = cfg.rerender;
        }
    }

    *idxp = (u32)r.idx;                                     /* "the exchange happened": same index */
    ((u32 (*)(void))(EGL_WAIT_CLIENT | 1u))();                /* drain the GPU queue (Thumb bit, rule 9) */
    st.eglw++;
    st.suppressed++;
    /* 2026-12-12 REVERTED: writing the FUSE READY record from HERE restarted the camera on the
     * first suppressed exchange (hardware: two boots reached READY then died, the third never
     * swapped at all and the next power-on came up white).  hook_swap's contract is "no file
     * I/O except the single final log"; READY is written in entry() again.  Consequence, and it
     * is the old one: a hook that dies on its very first frame is not charged by the fuse.  The
     * right fix is a non-display context (the release path), not this one. */
    return 1u;
}

/* ===========================================================================
 * read-only mechanism probe (before anything is patched)
 * ========================================================================= */
typedef struct {
    u32 n, flips, dAB, pl_ok, init_idx;
    u32 pl_out[4], pl_sel[4], pl_addr[4], pl_sq[4], pl_w[4], pl_h[4];
    u32 site_w[NSITES * 2];
} probe_t;
static probe_t pr;

static void plane_read(void)
{
    u32 i;
    for (i = 0; i < 4u; i++) {
        u32 slot = RO_PLANE_TAB + i * PLANE_SLOT;
        pr.pl_out[i]  = p_peek32(slot + 0x04u);
        pr.pl_sel[i]  = p_peek32(slot + 0x08u);
        pr.pl_addr[i] = p_peek32(slot + 0x0Cu);
        pr.pl_sq[i]   = p_peek32(slot + 0x14u);
        pr.pl_w[i]    = p_peek32(slot + 0x18u);
        pr.pl_h[i]    = p_peek32(slot + 0x1Cu);
    }
}

static void probe_run(const rec_t *r)
{
    u32 i, j, k, a, b;
    pr.n = 0; pr.flips = 0; pr.dAB = 0; pr.init_idx = r->idx;
    for (i = 0; i < SURV_ROWS; i++) {
        if (cfg.inv) {
            dc_clean_inv((void *)(r->front + (u32)surv_row[i] * r->stride), SCR_W * BYTES_PX);
            dc_clean_inv((void *)(r->back + (u32)surv_row[i] * r->stride), SCR_W * BYTES_PX);
        }
        for (j = 0; j < SURV_COLS; j++) {
            a = p_peek32(r->front + (u32)surv_row[i] * r->stride + (u32)surv_col[j] * 4u);
            b = p_peek32(r->back + (u32)surv_row[i] * r->stride + (u32)surv_col[j] * 4u);
            if (a != b) pr.dAB++;
        }
    }
    plane_read();
    for (i = 0; i < NSITES; i++) {
        pr.site_w[2 * i] = p_peek32(SITES[i].addr);
        pr.site_w[2 * i + 1] = p_peek32(SITES[i].addr + 4u);
    }
    pr.pl_ok = 1u;
    for (k = 0; k < PROBE_N; k++) {                          /* present rate, index only */
        u32 idx = p_peek16(r->rec + 0x0Eu);
        if (idx != pr.init_idx) { pr.flips++; pr.init_idx = idx; }
        pr.n++;
        dly_tsk(16);
    }
}

/* ===========================================================================
 * install (fail-closed, in the order the checks have to happen) -- DISPHOLD's ladder
 * ========================================================================= */
static u32 install(void)
{
    u32 blen = (u32)(stub_h_blob_end - stub_h_blob);
    u32 hook_val = THUMB(hook_swap);
    u8 bw[4];
    u8 *tmp = stub_tmp;
    u32 i;
    st.stub_len = blen;
    if (!(hook_val & 1u)) return WHY_THUMB;                     /* PAYLOAD-RULES 9 */

    /* (a) the funnel we are riding on must be the one we analysed */
    if (p_peek32(FUNNEL) != FUNNEL_ORIG) return WHY_FUNNEL;
    if (p_peek16(FUNNEL_PREV) != 0xE8BDu) return WHY_FUNNEL;
    if (p_peek32(FUNNEL_LIT_ADDR) != FUNNEL_LIT_VALUE) return WHY_FUNNEL;   /* hard-coded address */
    if (p_peek16(CHK_INDEXWRITE) != CHK_INDEXWRITE2) return WHY_FUNNEL;     /* its only caller  */

    /* (b) the loader-hook slot must still be our 1.53 stub (first 8 bytes of out/loader_gx9.bin) */
    if (p_peek32(LOADER_SLOT) != LOADER_SLOT_W0) return WHY_SLOT;

    /* (c0) a previous flight may have left OUR stub here (the camera's power-off does not clear this
     *      RAM).  Clean it up, but only when it is verifiably our own bytes. */
    if (p_peek8(STUB_SLOT) != (u8)STUB_SLOT_FILL && slot_is_our_stub()) { wipe_stub(); st.cleaned = 1u; }

    /* (c) the 104 B of padding we borrow must still be untouched */
    for (i = 0; i < STUB_SLOT_LEN; i++) if (p_peek8(STUB_SLOT + i) != STUB_SLOT_FILL) return WHY_SLOT;

    /* (d) the stub blob is the shape the offsets above claim */
    if (blen > STUB_SLOT_LEN || STUB_H_HOOK_OFF + 4u > blen || STUB_H_SITE_OFF + 4u > blen
        || STUB_H_CONT_OFF + 4u > blen) return WHY_BLOB;
    if (ro_u32(stub_h_blob + STUB_H_HOOK_OFF) != 0u) return WHY_BLOB;
    if (ro_u32(stub_h_blob + STUB_H_SITE_OFF) != FUNNEL_LIT_ADDR) return WHY_BLOB;
    if (ro_u32(stub_h_blob + STUB_H_CONT_OFF) != ((FUNNEL_CONT) | 1u)) return WHY_BLOB;

    /* (e) encode the B.W and prove it decodes back to the stub before it is written */
    if (enc_bw(FUNNEL, STUB_SLOT, bw)) return WHY_ENC;
    if (dec_bw(bw, FUNNEL) != STUB_SLOT) return WHY_ENC;

    /* (f) write the stub with its hook literal filled in, then read the whole thing back */
    for (i = 0; i < blen; i++) tmp[i] = stub_h_blob[i];
    tmp[STUB_H_HOOK_OFF + 0u] = (u8)(hook_val);
    tmp[STUB_H_HOOK_OFF + 1u] = (u8)(hook_val >> 8);
    tmp[STUB_H_HOOK_OFF + 2u] = (u8)(hook_val >> 16);
    tmp[STUB_H_HOOK_OFF + 3u] = (u8)(hook_val >> 24);
    {
        u32 irq = irq_lock();
        for (i = 0; i < blen; i++) p_poke8(STUB_SLOT + i, tmp[i]);
        gx9_icache_sync_smp((void *)STUB_SLOT, blen);
        irq_restore(irq);
    }
    for (i = 0; i < blen; i++) if (p_peek8(STUB_SLOT + i) != tmp[i]) {
        u32 irq = irq_lock();
        for (i = 0; i < STUB_SLOT_LEN; i++) p_poke8(STUB_SLOT + i, STUB_SLOT_FILL);
        gx9_icache_sync_smp((void *)STUB_SLOT, STUB_SLOT_LEN);
        irq_restore(irq);
        return WHY_READBK;
    }
    if (p_peek32(STUB_SLOT + STUB_H_HOOK_OFF) != hook_val) return WHY_READBK;

    /* (g) patch the funnel, flush, read back */
    st.orig = FUNNEL_ORIG;
    st.patched = (u32)bw[0] | ((u32)bw[1] << 8) | ((u32)bw[2] << 16) | ((u32)bw[3] << 24);
    {
        u32 irq = irq_lock();
        for (i = 0; i < 4u; i++) p_poke8(FUNNEL + i, bw[i]);
        gx9_icache_sync_smp((void *)FUNNEL, 4u);
        irq_restore(irq);
    }
    if (p_peek32(FUNNEL) != st.patched) {
        u8 o[4];
        u32 irq;
        o[0] = (u8)(FUNNEL_ORIG); o[1] = (u8)(FUNNEL_ORIG >> 8);
        o[2] = (u8)(FUNNEL_ORIG >> 16); o[3] = (u8)(FUNNEL_ORIG >> 24);
        irq = irq_lock();
        mem_copy((u8 *)FUNNEL, o, 4);
        gx9_icache_sync_smp((void *)FUNNEL, 4u);
        irq_restore(irq);
        wipe_stub();                       /* the site is back; the inert stub must not block a retry */
        return WHY_VERIFY;
    }
    return 0;
}

/* ===========================================================================
 * navv25: present-before hook (FHOOK) -- install / remove
 *
 * WHY: the swap funnel is too late.  The firmware repaints the front buffer after it, which is
 * the flicker (idxflips=0, gpxnf0=0).  The two present sites (0x047F3314 / 0x047F3454) are the
 * window the firmware itself uses for VG: 0x047F344C draws VG immediately before site B.
 *
 * One 28-byte trampoline at 0x03E9F0E4 serves both sites (same original target, return values
 * overwritten, B.W range 9.33 MiB).  Install is fail-closed: both sites must hold their exact
 * original BL words, the slot tail must be 0xFF (or our own bytes from a previous flight), the
 * B.W is encoded AND decoded back before a byte is written, and every write is read back.
 * ========================================================================= */
/* the C hook the trampoline calls, on every present of a frame the firmware shows.
 *
 * FHOOK=1 alone only counts (a number that says the trampoline is live).  FHDRAW=N also paints
 * an amber 48-row band into the record's front buffer for the first N present calls -- the
 * smallest experiment that answers "does a write here survive to the panel?", which is the
 * flicker question.  No file I/O, no allocation, no sleeping (it runs inside the display task).
 *
 * Cache discipline is vg_blit_band's: drop stale lines before writing, clean after, so the
 * panel's uncached read sees the words.  The band is small (48 x 864) on purpose: ~41k stores
 * is affordable even when this fires every frame. */
static void present_hook(void)
{
    u32 y, x, base, stride, span;

    if (!cfg.fhook) return;
    st.fhf++;
    if (!cfg.fhdraw || st.fhf > cfg.fhdraw) return;
    base = st.fhfront;
    stride = st.fhstride;
    if (!base || !stride) return;
    span = (864u * 4u + 63u) & ~63u;
    for (y = 0; y < 48u; y++) {
        u32 a = base + y * stride;
        plat_dcache_clean_inv((void *)(a & ~63u), span);
        for (x = 0; x < 864u; x++) p_poke32(a + x * 4u, 0xF0AD14FFu);
        plat_flush((void *)(a & ~63u), span);
    }
    st.fhr += 48u;
}

static u32 fhook_install(void)
{
    const u8 *blob = stub_p_blob;
    u32 blen = (u32)(stub_p_blob_end - stub_p_blob);
    u32 hookv = THUMB(present_hook);
    u8 tmp[PRESENT_STUB_LEN];
    u8 bw[4];
    u32 i;
    int ours = 1;

    if (blen != PRESENT_STUB_LEN || STUB_P_HOOK_OFF + 4u > blen) return WHY_BLOB;
    if (!(hookv & 1u)) return WHY_THUMB;
    if (p_peek32(PRESENT_A) != PRESENT_A_ORIG) return WHY_PRESENT_A;
    if (p_peek32(PRESENT_B) != PRESENT_B_ORIG) return WHY_PRESENT_B;

    for (i = 0; i < PRESENT_STUB_LEN; i++)
        if (p_peek8(PRESENT_STUB + i) != STUB_SLOT_FILL) { ours = 0; break; }
    if (!ours) {
        for (i = 0; i < PRESENT_STUB_LEN; i++) {
            if (i >= STUB_P_HOOK_OFF && i < STUB_P_HOOK_OFF + 4u) continue;
            if (p_peek8(PRESENT_STUB + i) != blob[i]) return WHY_SLOT;
        }
    }

    if (enc_bw(PRESENT_A, PRESENT_STUB, bw)) return WHY_ENC;
    if (((u32)bw[0] | ((u32)bw[1] << 8) | ((u32)bw[2] << 16) | ((u32)bw[3] << 24)) != PRESENT_A_BW)
        return WHY_ENC;
    if (dec_bw(bw, PRESENT_A) != PRESENT_STUB) return WHY_ENC;
    if (enc_bw(PRESENT_B, PRESENT_STUB, bw)) return WHY_ENC;
    if (((u32)bw[0] | ((u32)bw[1] << 8) | ((u32)bw[2] << 16) | ((u32)bw[3] << 24)) != PRESENT_B_BW)
        return WHY_ENC;
    if (dec_bw(bw, PRESENT_B) != PRESENT_STUB) return WHY_ENC;

    for (i = 0; i < blen; i++) tmp[i] = blob[i];
    tmp[STUB_P_HOOK_OFF + 0u] = (u8)(hookv);
    tmp[STUB_P_HOOK_OFF + 1u] = (u8)(hookv >> 8);
    tmp[STUB_P_HOOK_OFF + 2u] = (u8)(hookv >> 16);
    tmp[STUB_P_HOOK_OFF + 3u] = (u8)(hookv >> 24);

    {
        u32 irq = irq_lock();
        for (i = 0; i < blen; i++) p_poke8(PRESENT_STUB + i, tmp[i]);
        gx9_icache_sync_smp((void *)PRESENT_STUB, blen);
        irq_restore(irq);
    }
    for (i = 0; i < blen; i++) if (p_peek8(PRESENT_STUB + i) != tmp[i]) {
        u32 irq = irq_lock();
        for (i = 0; i < PRESENT_STUB_LEN; i++) p_poke8(PRESENT_STUB + i, STUB_SLOT_FILL);
        gx9_icache_sync_smp((void *)PRESENT_STUB, PRESENT_STUB_LEN);
        irq_restore(irq);
        return WHY_READBK;
    }
    if (p_peek32(PRESENT_STUB + STUB_P_HOOK_OFF) != hookv) return WHY_READBK;

    {
        u32 irq = irq_lock();
        p_poke32(PRESENT_A, PRESENT_A_BW);
        p_poke32(PRESENT_B, PRESENT_B_BW);
        gx9_icache_sync_smp((void *)PRESENT_A, 4u);
        gx9_icache_sync_smp((void *)PRESENT_B, 4u);
        irq_restore(irq);
    }
    if (p_peek32(PRESENT_A) != PRESENT_A_BW || p_peek32(PRESENT_B) != PRESENT_B_BW) {
        fhook_remove();
        return WHY_VERIFY;
    }
    return 0;
}

/* Restore only the sites that actually hold our B.W; a foreign word is never overwritten.
 * The trampoline bytes stay in the slot (the hook executes through them); the next install
 * recognises them and rewrites the literal, exactly like the swap stub's leftover rule. */
static void fhook_remove(void)
{
    u32 irq;
    if (p_peek32(PRESENT_A) != PRESENT_A_BW && p_peek32(PRESENT_B) != PRESENT_B_BW) return;
    irq = irq_lock();
    if (p_peek32(PRESENT_A) == PRESENT_A_BW) p_poke32(PRESENT_A, PRESENT_A_ORIG);
    if (p_peek32(PRESENT_B) == PRESENT_B_BW) p_poke32(PRESENT_B, PRESENT_B_ORIG);
    gx9_icache_sync_smp((void *)PRESENT_A, 4u);
    gx9_icache_sync_smp((void *)PRESENT_B, 4u);
    irq_restore(irq);
}

/* ===========================================================================
 * N12: resident key hook -- re-open after a normal close
 *
 * The wrapper keyhook.c installs at 0x041B5C12 runs the firmware's key_scan and then calls
 * nav_keyhook_event() in the key task.  While the menu is open it does nothing (the swap hook
 * owns the keys).  After unhook() closed the menu it waits for a full release, then a long hold
 * of KEY_AFAE (default 0x400) calls nav_reopen(): the same install() ladder as the first open,
 * SWALLOW re-armed, and a repaint requested.  No file I/O, no OSD builder, no UI-task patch:
 * those are the three things that are NOT safe from the key task, so PERSIST v1 supports
 * SWALLOW only and the N12 card keeps OSDOFF/UIHOOK/LUT off.
 * ========================================================================= */
/* navv10: the hold threshold is CFG-tunable (AFLHOLD= ms, 200..5000).  600 was one notch too
 * long for a "half-second" press -- most attempts fell short and the summon looked dead. */
#define DEF_AFLHOLD_MS 500u

static u32 nav_reopen(void)
{
    u32 rc, tnow;

    if (!cfg.persist || !st.done) return 0u;
    /* navv28b (2026-12-14): the tick-derived state is refreshed BEFORE install() patches the
     * funnel.  The quiet payload is RAM-resident now -- a soft power cycle no longer re-runs
     * entry(), so st.t0 / st.open_t still carry the PREVIOUS power-on's ticks.  hook_swap's
     * later-boot guard (p_ticks() < st.t0) and its 3 s watchdog (p_ticks() - st.open_t) read
     * those the moment the funnel is patched; a swap that slips in between would silently
     * unhook this summon.  Store the new epoch first, then install. */
    tnow = p_ticks();
    st.t0 = tnow;
    st.open_t = tnow;
    st.frames = 0u;
    st.composed = 0u;
    st.repaint = 1u;
    st.away = 0u;
    st.dead = 0u;
    st.reopening = 1u;                      /* skip SETTLE: the display is already initialised */
    rc = install();                         /* the full fail-closed ladder again */
    st.reopening = 0u;
    if (rc) {
        st.open_t = 0u;                     /* nothing installed: no watchdog, no half state */
        st.reopenf++;
        st.why = rc;
        return rc;
    }
    st.done = 0u;
    st.rr = cfg.rerender;
    st.verdict = V_HOOKED;
    pix_guard_reset();            /* re-summon: the display layer is already initialised */
    pix_guard_latch();
    nav_edit = 0;                /* every summon starts in the selected (A) state */
    ui_set_edit(0);
    st.why = 0u;
    st.keyword = cfg.keyaddr ? p_peek32(cfg.keyaddr) : 0u;
    st.kh_prev = st.keyword;
    st.kh_press = 0u;                       /* do not replay a press from before the reopen */
    st.kswreq = cfg.kswallow;
    if (cfg.kswallow) {
        st.kswst = keyswallow_install(cfg.kswallow);
        st.kswinst = keyswallow_bits();
    }
    /* navv4 KEYFILTER: selective filtering at the record_writer entry.  Installed after the
     * SWALLOW site so a card that asks for both gets the whole-publisher mute first (the
     * stronger one) and the filter is inert behind it.  Idempotent: a second call adopts. */
    if (cfg.keyfilter) st.kfst = keyfilter_install(cfg.mutemask);
    st.kf_grace = 0u;
    st.kf_zero_t = 0u;
    st.summon_pending = 0u;
    st.summon_tries = 0u;
    /* navv28b: st.open_t (the navv9 watchdog's 3 s ceiling) was set together with st.t0 above,
     * BEFORE install() -- the watchdog must never see the previous power-on's open_t. */
    /* 2026-12-11 tried to re-arm OSDOFF here so a re-summon kept the camera OSD off.  2026-12-12:
     * that is exactly what this function's own note above forbids -- osd_off_install() takes
     * spinlock 0x13 and calls the firmware's visibility builder, and nav_reopen() runs in the KEY
     * TASK.  A deadlock there is unrecoverable, so the re-arm is dropped: after a re-summon the
     * camera's own OSD overlay (level gauge / histogram) stays visible until the next card
     * insert.  osdst=0xFF records "not armed on reopen" for the log. */
    if (cfg.osdoff) { st.osdoff = 0u; st.osdarm = 0u; st.osdst = 0xFFu; }
    /* a new final log will be written at the next close, with reopen= updated */
    st.logged_final = 0u;
    /* navv23: a re-summon starts a fresh card.  This runs in the KEY task, which is allowed
     * to read the card -- the swap hook still never does (nav_float.h: "NO CARD I/O"). */
    if (cfg.flt || cfg.fprobe) (void)nav_float_enter();
    st.reopen_n++;
    return 0u;
}

void nav_keyhook_event(u32 ks)
{
    u32 kw;

    if (!cfg.persist) return;
    /* stale payload: the BSS magic is gone/replaced.  Give the site back and stop. */
    if (st.magic != 0x4E564E56u) {
        keyhook_release();
        return;
    }
    st.kh_n++;
    /* 2026-12-12: the key scan runs several times per tick, the swap hook once per exchange.
     * Latch every 0->1 edge here so a short tap cannot fall between two sampled exchanges;
     * hook_swap()/away_tick() OR this into the press mask they decode. */
    kw = p_peek32(ks);
    /* navv9: release the exit Fn2 filter only after the key is fully up.  The key scan runs
     * several times per tick, so this is prompt; 150 ms after the first released sample covers a
     * camera consumer that runs late.  A 2 s ceiling keeps a wedged key from leaving it installed. */
    if (st.kf_grace) {
        u32 now = p_ticks();
        if (kw == 0u) {
            if (!st.kf_zero_t) st.kf_zero_t = now;
            if ((now - st.kf_zero_t) >= 150u || (now - st.kf_t) >= 2000u) {
                keyfilter_release();
                st.kf_grace = 0u;
                st.kf_zero_t = 0u;
            }
        } else {
            st.kf_zero_t = 0u;
            if ((now - st.kf_t) >= 2000u) {
                keyfilter_release();
                st.kf_grace = 0u;
            }
        }
    }
    if (kw != st.kh_prev) {
        st.kh_press |= kw & ~st.kh_prev;
        st.kh_prev = kw;
    }
    if (!st.done) return;                   /* menu open: the swap hook consumes kh_press */

    /* navv9: the first cold-boot hold can arrive before the scan-out record is readable.  Rather
     * than dropping it, retry the reopen when the record appears.  navv28b: the window was 10
     * tries / 2.5 s -- the first cold-boot summon can come while the camera is still bringing
     * the display up, and a record that appears later than 2.5 s used to leave the hold lost;
     * it is 100 tries / 10 s now (read-only sampling; the display task owns the record). */
    if (st.summon_pending && st.done) {
        u32 now = p_ticks();
        if ((int)(now - st.summon_t) < 0) {
            st.summon_pending = 0u;             /* a later boot: the old hold is gone */
        } else if ((now - st.summon_t) >= 10000u) {
            st.summon_pending = 0u;
        } else if (st.summon_tries < 100u && (now - st.summon_last) >= 100u) {
            rec_t wr;
            st.summon_last = now;
            st.summon_tries++;
            if (rec_load(RO_SCR_LCD, &wr) == 0u) {
                st.kh_armed = 0u;
                st.kh_hold = 0u;
                st.kh_rc = nav_reopen();
                if (st.kh_rc == 0u) st.summon_pending = 0u;
            }
        }
    }

    if (kw == 0u) {                         /* full release: the next hold is a fresh press */
        if (!st.kh_armed) st.kh_seen0++;    /* PROBE-2: the arm condition happened */
        st.kh_armed = 1u;
        st.kh_hold = 0u;
        return;
    }
    st.kh_kw = kw;                          /* PROBE-2: last non-zero word seen while done */
    if (!st.kh_armed) return;
    if (cfg.wakekey && (kw & cfg.wakekey)) {
        u32 held, tnow;
        if (!st.kh_hold) { st.kh_t = p_ticks(); st.kh_af++; }   /* PROBE-2: a hold attempt */
        st.kh_hold++;
        tnow = p_ticks();
        held = tnow - st.kh_t;
        /* navv28b: a hold in progress across a soft power cycle keeps a kh_t from the PREVIOUS
         * power-on; p_ticks() restarts from zero, so the unsigned difference is huge and the
         * hold would "reach" the threshold on its first sample.  Re-base instead. */
        if ((int)held < 0) { st.kh_t = tnow; held = 0u; }
        if (held > st.kh_holdmax) st.kh_holdmax = held;   /* PROBE-2: the longest attempt seen */
        if (held >= cfg.aflhold) {                        /* navv10: AFLHOLD= (default 500 ms) */
            rec_t wr;
            st.kh_hold = 0u;
            st.kh_armed = 0u;
            st.kh_hits++;                                 /* PROBE-2: the threshold was reached */
            st.summon_t = p_ticks();
            st.summon_last = st.summon_t;
            st.summon_tries = 0u;
            if (rec_load(RO_SCR_LCD, &wr) != 0u) {
                /* first cold boot: the display record is not readable yet.  Remember the hold
                 * and let the key hook retry when the record appears. */
                st.summon_pending = 1u;
                return;
            }
            st.summon_pending = 0u;
            st.kh_rc = nav_reopen();                      /* PROBE-2: and what it returned */
            if (st.kh_rc != 0u) st.summon_pending = 1u;   /* install failed: retry when ready */
        }
    } else {
        st.kh_hold = 0u;
    }
}

/* ===========================================================================
 * logging (three truncate-writes max: the boot breadcrumb, one from entry, one from the release;
 * PAYLOAD-RULES 8 -- each write replaces the old content)
 * ========================================================================= */
typedef struct { char *p; u32 n; } sbuf;
static void sb_s(sbuf *s, const char *z) { u32 i = 0; while (z[i] && s->n) { s->p[0] = z[i]; s->p++; s->n--; i++; } }
static void sb_d(sbuf *s, u32 v)
{
    char t[12]; u32 k = 0, i;
    if (!v) t[k++] = '0';
    while (v) { t[k++] = (char)('0' + v % 10u); v /= 10u; }
    for (i = k; i > 0 && s->n; i--) { s->p[0] = t[i - 1]; s->p++; s->n--; }
}
static void sb_x8(sbuf *s, u32 v)
{
    static const char hx[] = "0123456789ABCDEF";
    int sh;
    for (sh = 28; sh >= 0; sh -= 4) { if (!s->n) return; s->p[0] = hx[(v >> sh) & 15u]; s->p++; s->n--; }
}

/* navv34c (2026-12-15): card-side breadcrumb for O19.  The tail RAM record (0x047580C0..)
 * reads back as a dead record on the next boot on every flight, so the stage is ALSO written
 * into a one-byte file on the card: this runs at entry's own stage points with p_file_write,
 * the same call the when=boot-* lines already use (no hook context, no new I/O site).  The
 * card keeps the last stage across a reset.  A 0-byte NOVAHOLD.LOG (FLOAT=0 flight) means a
 * LOG write was cut short, so this file says which stage had been reached before it died. */
static void dbg_stage(u32 n)
{
    char c = (char)('0' + n);
    (void)p_file_write("a:\\NOVADBG.TXT", &c, 1u);
}

static void log_emit(u32 final)
{
    /* navv24: 4096 -> 8192.  GPXPROBE writes 24 sample words (6 back before/after, 6 front
     * next-frame, 6 back next-frame) at ~20 B each; at 4096 the tail fields were dropped
     * silently, which is exactly the kind of missing-evidence bug this probe exists to avoid. */
    static char log[8192];
    sbuf s;
    u32 len, i;
    if (final == 1u) { if (st.logged_final) return; st.logged_final = 1u; }
    else if (final == 0u) { if (st.logged_entry) return; st.logged_entry = 1u; }
    /* final == 2: the periodic summary.  No de-dupe, and logged_final stays 0 so the real
     * exit path still writes a newer "when=final" line afterwards. */
    /* Flight 0: refresh the read-only AVIO snapshot right before the log, so the final
     * line shows the live-view state (not the state at payload entry). */
    if (cfg.avprobe) nav_lut_avio_probe();

    s.p = log; s.n = (u32)sizeof log - 1u;
    sb_s(&s, "NOVA-GX9 NOVANAV-ACTIVATE v2 gxld=0x"); sb_x8(&s, p_peek32(0x00A13000u + 4u));
    sb_s(&s, " seal="); sb_d(&s, nav_seal_rc);
    sb_s(&s, " when="); sb_s(&s, final ? "final" : "install");
    sb_s(&s, " verdict=");
    if (st.verdict == V_HOOKED) { sb_s(&s, st.done ? "HOOKED-THEN-RELEASED" : "HOOKED"); }
    else if (st.verdict == V_PROBEONLY) { sb_s(&s, "PROBEONLY"); }
    else if (st.verdict == V_QUIET) { sb_s(&s, "QUIET-READY"); }   /* navv9: waiting for the hold */
    else { sb_s(&s, "REFUSE"); }
    sb_s(&s, " why=0x"); sb_x8(&s, st.why);
    sb_s(&s, " pix="); sb_d(&s, st.pix_tries);
    sb_s(&s, " pixz="); sb_d(&s, st.pixzero);
    sb_s(&s, " pixo="); sb_d(&s, st.pixones);
    sb_s(&s, " pixa="); sb_d(&s, st.pixalpha);
    sb_s(&s, " pixu="); sb_d(&s, st.pixuni);
    sb_s(&s, " kf="); sb_d(&s, st.kfst);
    sb_s(&s, " kfg="); sb_d(&s, st.kf_grace);
    sb_s(&s, " kfmask=0x"); sb_x8(&s, cfg.mutemask);
    sb_s(&s, " kffired="); sb_d(&s, keyfilter_fired());
    sb_s(&s, " kfcleared="); sb_d(&s, keyfilter_cleared());
    sb_s(&s, " kfsw=0x"); sb_x8(&s, keyfilter_sitew());
    sb_s(&s, " kfnw=0x"); sb_x8(&s, keyfilter_nextw());
    sb_s(&s, " fuse="); sb_d(&s, cfg.fuse);
    sb_s(&s, " boot="); sb_d(&s, cfg.fuse ? fuse_boot() : 0u);
    /* navv26: what the loader saw.  bprev>=2 means entry() ran more than once in the PREVIOUS
     * power-on (the media callback re-entered it); btries is the loader's cumulative 0x0407D030
     * hit counter (it survives a soft power-off).  Both are read before init_mem(). */
    sb_s(&s, " bprev="); sb_d(&s, st.bg_prev);
    sb_s(&s, " btries="); sb_d(&s, st.bg_tries);
    sb_s(&s, " fail="); sb_d(&s, cfg.fuse ? fuse_fail() : 0u);
    sb_s(&s, " stage="); sb_d(&s, fuse_stage());
    sb_s(&s, " refuse="); sb_s(&s, refuse_name(st.why));
    sb_s(&s, " cfg="); sb_d(&s, cfg.keys);
    sb_s(&s, " cfgfile="); sb_d(&s, cfg.file);
    sb_s(&s, " cfgover="); sb_d(&s, cfg.cfg_over);     /* 2026-12-12: CFG longer than cfgbuf    */
    sb_s(&s, " site=0x"); sb_x8(&s, FUNNEL);
    sb_s(&s, " slot=0x"); sb_x8(&s, STUB_SLOT);
    sb_s(&s, " stub="); sb_d(&s, st.stub_len);
    sb_s(&s, " cleaned="); sb_d(&s, st.cleaned);
    sb_s(&s, " left="); sb_d(&s, st.left);
    sb_s(&s, " stale="); sb_d(&s, st.prev_stale);       /* 2026-12-13: leftover hooks that met this boot */
    sb_s(&s, " prevopen="); sb_d(&s, st.prev_open);     /* ... and the previous flight was open at power-off */
    sb_s(&s, " pkh_n="); sb_d(&s, st.prev_kh_n);
    sb_s(&s, " pkh0="); sb_d(&s, st.prev_kh0);
    sb_s(&s, " pkha="); sb_d(&s, st.prev_kha);
    sb_s(&s, " pkhh="); sb_d(&s, st.prev_khh);
    sb_s(&s, " pkh_rc="); sb_d(&s, st.prev_kh_rc);
    sb_s(&s, " pdone="); sb_d(&s, st.prev_done);

    sb_s(&s, "\nrec=0x"); sb_x8(&s, st.rec);
    sb_s(&s, " scr=0x"); sb_x8(&s, st.scr);   /* navv10: RO_SCR_LCD or RO_SCR_TV (the EVF path) */
    sb_s(&s, " surf=0x"); sb_x8(&s, st.surf);
    sb_s(&s, " idx="); sb_d(&s, st.idx);
    sb_s(&s, " idxflips="); sb_d(&s, st.idxflip);
    sb_s(&s, " w="); sb_d(&s, st.w);
    sb_s(&s, " h="); sb_d(&s, st.h);
    sb_s(&s, " stride="); sb_d(&s, st.stride);
    sb_s(&s, " front=0x"); sb_x8(&s, st.front);
    sb_s(&s, " back=0x"); sb_x8(&s, st.back);
    sb_s(&s, " pshown=0x"); sb_x8(&s, g_plane_shown);
    sb_s(&s, " pfix="); sb_d(&s, g_plane_fix);
    sb_s(&s, " mfb=0x"); sb_x8(&s, MEASURED_FB[0]); sb_s(&s, "/0x"); sb_x8(&s, MEASURED_FB[1]);
    sb_s(&s, " pl0a=0x"); sb_x8(&s, st.pl0_after);
    sb_s(&s, " pl0m="); sb_d(&s, st.pl0_match);
    sb_s(&s, " pl0n="); sb_d(&s, st.pl0_mis);
    sb_s(&s, " pl0x=0x"); sb_x8(&s, st.pl0_x);
    sb_s(&s, " pl0f="); sb_d(&s, st.pl0_first);

    sb_s(&s, "\nframes="); sb_d(&s, st.frames);
    sb_s(&s, " suppressed="); sb_d(&s, st.suppressed);
    sb_s(&s, " passed="); sb_d(&s, st.frames - st.suppressed);
    sb_s(&s, " skip="); sb_d(&s, st.skipped);
    sb_s(&s, " eglw="); sb_d(&s, st.eglw);
    sb_s(&s, " rerenders="); sb_d(&s, st.rerenders);
    sb_s(&s, " intact="); sb_d(&s, st.intact_ok); sb_s(&s, "/"); sb_d(&s, st.intact_n);
    sb_s(&s, " repairs="); sb_d(&s, st.repairs);
    sb_s(&s, " rep_bands="); sb_d(&s, st.rep_bands);
    sb_s(&s, " composed="); sb_d(&s, st.composed);
    sb_s(&s, " panelw="); sb_d(&s, cfg.panel_w);
    sb_s(&s, " waited="); sb_d(&s, st.waited);
    sb_s(&s, " held_ms="); sb_d(&s, (st.t0 ? (p_ticks() - st.t0) : 0u));
    /* 2026-12-09 guard diagnostics: the last 2048-sample check and how many retries it took. */
    sb_s(&s, " pixz="); sb_d(&s, g_pix_zero);
    sb_s(&s, " pixo="); sb_d(&s, g_pix_ones);
    sb_s(&s, " pixa="); sb_d(&s, g_pix_alpha);
    sb_s(&s, " pixu="); sb_d(&s, g_pix_uniform);
    sb_s(&s, " pixf=0x"); sb_x8(&s, g_pix_first);
    sb_s(&s, " pixt="); sb_d(&s, g_pix_retries);
    sb_s(&s, " pixres=0x"); sb_x8(&s, g_pix_result);
    sb_s(&s, " band0=0x"); sb_x8(&s, st.h_band);

    sb_s(&s, "\nui="); sb_s(&s, ui_title());
    sb_s(&s, " rows="); sb_d(&s, (u32)ui_row_count());
    sb_s(&s, " sel="); sb_d(&s, (u32)ui_selected_row());
    sb_s(&s, " tw="); sb_d(&s, ui_text_width_sum());

    /* novanav: the key interface, as numbers.  keys= = decoded events, keyreads= = the one load per
     * suppressed exchange (the install latch is not counted), redraws=/navbands= = how much of the
     * page a move actually rewrote (0 = nothing changed, or the two-row path was not taken).
     * fullsel= = the sel the bands= hashes below belong to; sel= is live and may have moved since. */
    sb_s(&s, "\nnav keyaddr=0x"); sb_x8(&s, cfg.keyaddr);
    sb_s(&s, " keybad="); sb_d(&s, cfg.keybad);
    sb_s(&s, " keys="); sb_d(&s, st.keyev);
    sb_s(&s, " sel="); sb_d(&s, (u32)ui_selected_row());
    sb_s(&s, " fullsel="); sb_d(&s, st.fullsel);
    sb_s(&s, " fullval="); sb_d(&s, (u32)nav_fullval);
    /* navv3 A: the page model.  page= is LIVE (a flip inside the hold changes it, the install log
     * keeps the page the payload opened on), pages= is the model's size, fullpage= names the page
     * the bands= hashes below belong to, pagesw=/scrolls= say how many keys took the recompose path
     * instead of the two-row one. */
    sb_s(&s, " page="); sb_d(&s, (u32)ui_page_index());
    sb_s(&s, " pages="); sb_d(&s, (u32)ui_page_count());
    sb_s(&s, " fullpage="); sb_d(&s, st.fullpage);
    sb_s(&s, " pagesw="); sb_d(&s, st.pagesw);
    sb_s(&s, " subsw="); sb_d(&s, st.subsw);
    sb_s(&s, " scrolls="); sb_d(&s, st.scrolls);
    /* navv4 OSDOFF: osdreq= what the card asked for, osdoff= 1 when install+replay verified the
     * plane off, osdarm= the LIVE filter state (0 after the release path disarmed), osdst= the
     * install/verify code (0 = ok), osd0= the 0x05EE5DE4+0x1CC shadow word as read at log time
     * (after disarm it is the restored value, which is the point of the field). */
    sb_s(&s, " osdreq="); sb_d(&s, cfg.osdoff);
    sb_s(&s, " osdoff="); sb_d(&s, st.osdoff);
    sb_s(&s, " osdarm="); sb_d(&s, osd_off_armed());
    sb_s(&s, " osdst="); sb_d(&s, st.osdst);
    sb_s(&s, " osd0=0x");
    if (st.osdoff) sb_x8(&s, osd_off_shadow());
    else sb_s(&s, "00000000");
    /* 2026-12-12 navv22-style: number of sites still holding a patch after the release. */
    sb_s(&s, " rbad="); sb_d(&s, g_rbad);
    /* navv4 SWALLOW: kswreq= what the card asked for, kswinst= the bits that were patched and
     * read back, kswst= the code (0 = ok), kswq= 1 when the release wait saw a quiet firmware,
     * kswm= the key mask (0x062191A8) at release, kswl= the key task's busy latch
     * (0x05ECAC8C) at release.  With the publisher muted the firmware's own success arm clears
     * that latch, so 0 is the expected value; a non-zero one is the pending event release()
     * waits for before it restores the sites. */
    sb_s(&s, " kswreq="); sb_d(&s, cfg.kswallow);
    sb_s(&s, " kswinst="); sb_d(&s, st.kswinst);
    sb_s(&s, " kswst="); sb_d(&s, st.kswst);
    /* navv4 AWAY: awayreq= what the card asked for, awayn= times we went hidden,
     * awake= times a key brought the page back, awayf= exchanges spent hidden, dead= funnel lost. */
    sb_s(&s, " awayreq="); sb_d(&s, cfg.away);
    sb_s(&s, " awayn="); sb_d(&s, st.away_n);
    sb_s(&s, " awake="); sb_d(&s, st.awake);
    sb_s(&s, " awayf="); sb_d(&s, st.awayf);
    sb_s(&s, " awaydead="); sb_d(&s, st.dead);
    /* N12 resident key hook: persist= what the card asked for, keyhook= install code (0 = armed,
     * 0xFF = not asked), kh_n= keyhook_wrap calls, reopen/reopenf= re-opens after a close. */
    sb_s(&s, " persist="); sb_d(&s, cfg.persist);
    sb_s(&s, " quiet="); sb_d(&s, st.quiet);           /* navv9: 1 = silent load, 2 = ignored */
    sb_s(&s, " keyhook="); sb_d(&s, st.keyhook);
    sb_s(&s, " kh_n="); sb_d(&s, keyhook_calls());
    sb_s(&s, " kh0="); sb_d(&s, st.kh_seen0);
    sb_s(&s, " khkw=0x"); sb_x8(&s, st.kh_kw);
    sb_s(&s, " khaf="); sb_d(&s, st.kh_af);
    sb_s(&s, " khhit="); sb_d(&s, st.kh_hits);
    sb_s(&s, " khrc="); sb_d(&s, st.kh_rc);
    sb_s(&s, " khmax="); sb_d(&s, st.kh_holdmax);   /* navv10: longest hold attempt, ms */
    /* navv31 O18 canary: cnry= this flight's install code (0 = armed), cnryc/cnryg/cnryst=
     * the PREVIOUS flight's record (scans, changed scans, state=1 means a read faulted), and
     * cnryb0/cnryu0= the first base/current word pair.  All zero on a flight that never
     * asked for CANARY=1. */
    sb_s(&s, " cnry="); sb_d(&s, st.canary);
    sb_s(&s, " cnryc="); sb_d(&s, st.cn_calls);
    sb_s(&s, " cnryg="); sb_d(&s, st.cn_chg);
    sb_s(&s, " cnryst="); sb_d(&s, st.cn_state);
    sb_s(&s, " cnryb0=0x"); sb_x8(&s, st.cn_b0);
    sb_s(&s, " cnryu0=0x"); sb_x8(&s, st.cn_u0);
    sb_s(&s, " reopen="); sb_d(&s, st.reopen_n);
    sb_s(&s, " reopenf="); sb_d(&s, st.reopenf);
    sb_s(&s, " rwd="); sb_d(&s, st.open_wd);
    sb_s(&s, " sump="); sb_d(&s, st.summon_pending);
    sb_s(&s, " sumt="); sb_d(&s, st.summon_tries);
    sb_s(&s, " kswq="); sb_d(&s, keyswallow_quiet());
    sb_s(&s, " kswm=0x"); sb_x8(&s, keyswallow_mask());
    sb_s(&s, " kswl=0x"); sb_x8(&s, keyswallow_latch());
    /* navv6 LUT: lutreq= what the card asked for, lutst= the install code (0 = armed),
     * luton= 1 when a table is loaded and selected, lutsel= the selection, lutcalls= how many
     * times the IP builder hook actually ran (0 means the builder never fired). */
    sb_s(&s, " lutreq="); sb_d(&s, cfg.lut);
    sb_s(&s, " lutst="); sb_d(&s, st.lutst);
    sb_s(&s, " luton="); sb_d(&s, (u32)nav_lut_active());
    sb_s(&s, " lutsel="); sb_d(&s, (u32)nav_lut_sel());
    sb_s(&s, " lutn="); sb_d(&s, (u32)nav_lut_count());      /* 2026-12-12: pack record count      */
    sb_s(&s, " lutld="); sb_d(&s, nav_lut_load_err());       /* 2026-12-12: why a pack load failed  */
    sb_s(&s, " luterr="); sb_d(&s, nav_lut_table_err());   /* 2026-12-12: why a table read failed */
    sb_s(&s, " lutcalls="); sb_d(&s, nav_lut_img_calls());
    sb_s(&s, " lutkeep="); sb_d(&s, cfg.lutkeep);
    /* navv23 (2026-12-13): the LUT floating card.  fl= FLOAT, fp= FPROBE, ftgt= the buffer
     * the probe writes (0 back / 1 front / 2 both), fblend/falpha= the probe's composite,
     * fframes/fpx/fcost= what the card actually did (frames drawn, pixels blended, the last
     * frame's ms), fsel/fscr= the card's own selection and window, frect= the probe rectangle.
     * A flight that never asked for the card logs zeros, so the field is harmless. */
    sb_s(&s, " fl="); sb_d(&s, cfg.flt);
    sb_s(&s, " fp="); sb_d(&s, cfg.fprobe);
    sb_s(&s, " ftgt="); sb_d(&s, cfg.ftarget);
    sb_s(&s, " fblend="); sb_d(&s, cfg.fblend);
    sb_s(&s, " falpha="); sb_d(&s, cfg.falpha);
    sb_s(&s, " fglass="); sb_d(&s, nav_float_glass());
    sb_s(&s, " fwait="); sb_d(&s, cfg.fwait);
    sb_s(&s, " fframes="); sb_d(&s, st.fl_frames);
    sb_s(&s, " fpx="); sb_d(&s, st.fl_px);
    sb_s(&s, " fcost="); sb_d(&s, st.fl_ms);
    sb_s(&s, " fsel="); sb_d(&s, nav_float_selection());
    sb_s(&s, " fscr="); sb_d(&s, nav_float_scroll());
    sb_s(&s, " frect="); sb_d(&s, cfg.frectx); sb_s(&s, ","); sb_d(&s, cfg.frecty);
    sb_s(&s, ","); sb_d(&s, cfg.frectw); sb_s(&s, ","); sb_d(&s, cfg.frecth);
    /* navv24: the OpenVG probe's answers.  gfxp= asked, ga1..ga8= the eight named candidates,
     * ghits/gruns/gfirst= the scan (see gfx_probe_run).  A flight that never asked logs zeros. */
    sb_s(&s, " gfxp="); sb_d(&s, cfg.gfxprobe);
    /* navv25 FDLPROBE: the three FDL globals and their neighbours; the f1/f2/f3 fields are
     * the first words of the pointed-to structures (only when the value is a RAM pointer). */
    sb_s(&s, " fdlp="); sb_d(&s, cfg.fdlprobe);
    sb_s(&s, " fg1=0x"); sb_x8(&s, fdl_g1);
    sb_s(&s, " fg2=0x"); sb_x8(&s, fdl_g2);
    sb_s(&s, " fg3=0x"); sb_x8(&s, fdl_g3);
    sb_s(&s, " fa58=0x"); sb_x8(&s, fdl_a58);
    sb_s(&s, " fa00=0x"); sb_x8(&s, fdl_a00);
    sb_s(&s, " f1a=0x"); sb_x8(&s, fdl_d1[0]);
    sb_s(&s, " f1b=0x"); sb_x8(&s, fdl_d1[1]);
    sb_s(&s, " f2a=0x"); sb_x8(&s, fdl_d2[0]);
    sb_s(&s, " f2b=0x"); sb_x8(&s, fdl_d2[1]);
    sb_s(&s, " f2c=0x"); sb_x8(&s, fdl_d2[2]);
    sb_s(&s, " f3a=0x"); sb_x8(&s, fdl_d3[0]);
    sb_s(&s, " f3b=0x"); sb_x8(&s, fdl_d3[1]);
    {
        u32 gi;
        for (gi = 0; gi < 8u; gi++) {
            if (!cfg.gaddr[gi] || !gfx_addr_ok(cfg.gaddr[gi])) continue;
            sb_s(&s, " ga"); sb_d(&s, gi + 1u); sb_s(&s, "=0x"); sb_x8(&s, p_peek32(cfg.gaddr[gi]));
        }
    }
    sb_s(&s, " ghits="); sb_d(&s, gfx_hits);
    sb_s(&s, " gruns="); sb_d(&s, gfx_runs);
    sb_s(&s, " gfirst=0x"); sb_x8(&s, gfx_first);
    sb_s(&s, " gscan=0x"); sb_x8(&s, cfg.gscan);
    sb_s(&s, " gscanlen="); sb_d(&s, cfg.gscanlen);
    /* navv24: the B-route probes' answers.
     *   gapi=   0x30A1 means the context at the swap point IS OpenVG and vg_* may be called
     *   gctx=   the context pointer itself; gready= the same decision as one number
     *   gvgm/gvge  vgGeti(VG_MATRIX_MODE) / vgGetError -- only meaningful with GAPIVG=1
     *   vgstep=  2 means the rectangle was actually drawn (VGRECT=1) */
    sb_s(&s, " gapi=0x"); sb_x8(&s, st.gap_api);
    sb_s(&s, " gctx=0x"); sb_x8(&s, st.gap_ctx);
    sb_s(&s, " gready="); sb_d(&s, st.gap_ready);
    sb_s(&s, " gapid="); sb_d(&s, cfg.gapiprobe);
    sb_s(&s, " gapivg="); sb_d(&s, cfg.gapivg);
    sb_s(&s, " gvgm=0x"); sb_x8(&s, st.gap_vgmode);
    sb_s(&s, " gvge=0x"); sb_x8(&s, st.gap_vgerr);
    sb_s(&s, " gdframe="); sb_d(&s, st.gap_frames);
    sb_s(&s, " vgrect="); sb_d(&s, cfg.vgrect);
    sb_s(&s, " vgstep="); sb_d(&s, st.vgstep);
    sb_s(&s, " vgret="); sb_d(&s, st.vgret);
    /* navv24: GAPISURF's answers -- does the EGL state belong to OUR surface, and what do the
     * three runtime slots hold?  gsdmatch=1 is the decisive one. */
    sb_s(&s, " gsurf="); sb_d(&s, cfg.gapisurf);
    sb_s(&s, " gsgerr=0x"); sb_x8(&s, st.gs_gerr);
    sb_s(&s, " gsdraw=0x"); sb_x8(&s, st.gs_draw);
    sb_s(&s, " gsread=0x"); sb_x8(&s, st.gs_read);
    sb_s(&s, " gsdmatch="); sb_d(&s, st.gs_match);
    sb_s(&s, " gses=0x"); sb_x8(&s, st.gs_es);
    sb_s(&s, " gsvs=0x"); sb_x8(&s, st.gs_vs);
    sb_s(&s, " gsve=0x"); sb_x8(&s, st.gs_ve);
    sb_s(&s, " gsesapi=0x"); sb_x8(&s, st.gs_esapi);
    sb_s(&s, " qw="); sb_d(&s, st.qw);
    sb_s(&s, " qh="); sb_d(&s, st.qh);
    /* navv24: GPXPROBE -- six BACK rows (y = 60,180,300,420,540,660) read before (b) and
     * after (a) the draw, plus one FRONT control word (fb/fa).  Six rows, not two: the band
     * can land anywhere in memory depending on how the panel maps y (see
     * docs/analysis/OpenVG-像素不可见-问题描述-2026-12-14.md "色带是否覆盖采样点").
     * Same-index comparison only: pxb? vs pxa?. */
    sb_s(&s, " gpxp="); sb_d(&s, cfg.gpxprobe);
    sb_s(&s, " gvsolid="); sb_d(&s, cfg.vgsolid);
    sb_s(&s, " vgmix="); sb_d(&s, cfg.vgmix);
    /* navv25 FHOOK: request, install code, present calls seen, rows painted, front latched */
    sb_s(&s, " fhook="); sb_d(&s, cfg.fhook);
    sb_s(&s, " fhst="); sb_d(&s, st.fhst);
    sb_s(&s, " fhf="); sb_d(&s, st.fhf);
    sb_s(&s, " fhr="); sb_d(&s, st.fhr);
    sb_s(&s, " fhp="); sb_d(&s, (st.fhfront && st.fhstride) ? 1u : 0u);
    sb_s(&s, " blitms="); sb_d(&s, st.blit_ms);
    sb_s(&s, " blitrows="); sb_d(&s, st.blit_rows);
    sb_s(&s, " gpxfb=0x"); sb_x8(&s, st.px_fb);
    sb_s(&s, " gpxfa=0x"); sb_x8(&s, st.px_fa);
    /* next-frame readings: nf = front (did the band survive the swap?), nb = back */
    {
        u32 gi;
        for (gi = 0; gi < 6u; gi++) {
            sb_s(&s, " gpxnf"); sb_d(&s, gi); sb_s(&s, "=0x"); sb_x8(&s, st.px_nf[gi]);
        }
        for (gi = 0; gi < 6u; gi++) {
            sb_s(&s, " gpxnb"); sb_d(&s, gi); sb_s(&s, "=0x"); sb_x8(&s, st.px_nb[gi]);
        }
    }
    {
        u32 gi;
        for (gi = 0; gi < 6u; gi++) {
            sb_s(&s, " gpxb"); sb_d(&s, gi); sb_s(&s, "=0x"); sb_x8(&s, st.px_b[gi]);
        }
        for (gi = 0; gi < 6u; gi++) {
            sb_s(&s, " gpxa"); sb_d(&s, gi); sb_s(&s, "=0x"); sb_x8(&s, st.px_a[gi]);
        }
    }
    sb_s(&s, " lutidx="); sb_d(&s, cfg.lutidx);
    sb_s(&s, " lutwr="); sb_d(&s, nav_lut_img_writes());
    sb_s(&s, " lutrb=0x"); sb_x8(&s, nav_lut_img_mode_rb());
    sb_s(&s, " lutfind="); sb_d(&s, nav_lut_img_idx_found());
    /* navv6 LUTAPPLY: entry hook at 0x8403E990.  apbl/apbw split by LR & ~1:
     * 0x0403F322/0x8403F322 = dispatcher path, 0x0403E07A/0x8403E07A = alternate fixed image. */
    sb_s(&s, " lutapply="); sb_d(&s, cfg.lutapply);
    sb_s(&s, " lutflags="); sb_d(&s, cfg.lutflags);
    sb_s(&s, " lutstr="); sb_d(&s, nav_lut_strength());
    sb_s(&s, " lutprobe="); sb_d(&s, cfg.lutprobe);
    sb_s(&s, " l3dhook="); sb_d(&s, cfg.l3dhook);
    sb_s(&s, " l3dst="); sb_d(&s, st.l3d_why);
    sb_s(&s, " l3drel="); sb_d(&s, st.l3d_rel);
    sb_s(&s, " ldrdis="); sb_d(&s, st.ldrdis);
    sb_s(&s, " apst="); sb_d(&s, st.apst);
    sb_s(&s, " apprep="); sb_d(&s, (u32)nav_lut_apply_prep_err());
    /* 2026-12-13: store diagnostics.  nsave/nfail are nav_store_stats[2]/[3]; npend/nofile say
     * whether a save was due and whether the card carried a usable NOVAUI.CFG this flight. */
    sb_s(&s, " nsave="); sb_d(&s, (u32)nav_store_stats[2]);
    sb_s(&s, " nfail="); sb_d(&s, (u32)nav_store_stats[3]);
    sb_s(&s, " npend="); sb_d(&s, (u32)nav_store_pending());
    sb_s(&s, " nofile="); sb_d(&s, (u32)nav_store_no_file());
    sb_s(&s, " apcalls="); sb_d(&s, nav_lut_apply_calls());
    sb_s(&s, " apbl="); sb_d(&s, nav_lut_apply_bl());
    sb_s(&s, " apbw="); sb_d(&s, nav_lut_apply_bw());
    sb_s(&s, " apoth="); sb_d(&s, nav_lut_apply_other());
    sb_s(&s, " aplr=0x"); sb_x8(&s, nav_lut_apply_lr());
    sb_s(&s, " apsec=0x"); sb_x8(&s, nav_lut_apply_sec());
    sb_s(&s, " apunit="); sb_d(&s, nav_lut_apply_unit());
    sb_s(&s, " apmode=0x"); sb_x8(&s, nav_lut_apply_mode());
    sb_s(&s, " apsig=0x"); sb_x8(&s, nav_lut_apply_sig0());
    sb_s(&s, "/0x"); sb_x8(&s, nav_lut_apply_sig1());
    /* navv6 LUTAPPLY=2 (Flight 2B): the pre-write mode/signature above prove the section was
     * mode 0/original; these are the post-write values and the shadow (last applied) we compared
     * against.  apwrite=0 means the hook never wrote. */
    sb_s(&s, " apwrite="); sb_d(&s, nav_lut_apply_writes());
    sb_s(&s, " apwmode="); sb_d(&s, nav_lut_apply_wmode());
    sb_s(&s, " apwflags="); sb_d(&s, nav_lut_apply_wflags());
    sb_s(&s, " apwsig=0x"); sb_x8(&s, nav_lut_apply_wsig0());
    sb_s(&s, "/0x"); sb_x8(&s, nav_lut_apply_wsig1());
    sb_s(&s, " apsh0=0x"); sb_x8(&s, nav_lut_apply_sh0());
    sb_s(&s, " apsh1=0x"); sb_x8(&s, nav_lut_apply_sh1());
    sb_s(&s, " apsel="); sb_d(&s, nav_lut_apply_sel());
    sb_s(&s, " apu0="); sb_d(&s, nav_lut_apply_u0());
    sb_s(&s, " apu1="); sb_d(&s, nav_lut_apply_u1());
    sb_s(&s, " apfix="); sb_d(&s, nav_lut_apply_fixed());
    if (cfg.lutprobe) {
        int kk, ss;
        sb_s(&s, "\nlp");
        for (kk = 0; kk < 2; kk++)
            for (ss = 0; ss < 2; ss++) {
                sb_s(&s, " k"); sb_d(&s, (u32)kk); sb_s(&s, "s"); sb_d(&s, (u32)ss);
                sb_s(&s, "=u"); sb_d(&s, nav_lut_probe(kk, ss, 0));
                sb_s(&s, ",f"); sb_d(&s, nav_lut_probe(kk, ss, 1));
                sb_s(&s, ",v"); sb_d(&s, nav_lut_probe(kk, ss, 2));
                sb_s(&s, ",m"); sb_d(&s, nav_lut_probe(kk, ss, 3));
                sb_s(&s, ",s0=0x"); sb_x8(&s, nav_lut_probe(kk, ss, 4));
                sb_s(&s, ",s1=0x"); sb_x8(&s, nav_lut_probe(kk, ss, 5));
            }
    }
    /* navv6 N1 UIHOOK: live counters from the UI-task hook.  uirecv=0 with uihook=1 means the UI
     * task never entered nv_ui_recv (site not patched, or the loop is stuck elsewhere); uiself=1
     * proves the no-op job ran in the UI task, not in the payload's own task. */
    sb_s(&s, " uihook="); sb_d(&s, cfg.uihook);
    sb_s(&s, " uist="); sb_d(&s, st.uist);
    sb_s(&s, " uirecv="); sb_d(&s, ui_recv_count());
    sb_s(&s, " uijobs="); sb_d(&s, ui_jobs_done());
    sb_s(&s, " uitest="); sb_d(&s, cfg.uitest);
    sb_s(&s, " uitk="); sb_d(&s, st.uitk);
    sb_s(&s, " uiself="); sb_d(&s, ui_selftest_seen());
    sb_s(&s, " uiq="); sb_d(&s, ui_queue_depth());
    sb_s(&s, " uiwk="); sb_d(&s, ui_wake_result());
    /* navv6 AVIO probe: what AVIO actually uses (kind/idx), and the image's mode/signature. */
    sb_s(&s, " avprobe="); sb_d(&s, cfg.avprobe);
    sb_s(&s, " lwreq="); sb_d(&s, cfg.lutwrite);
    sb_s(&s, " lw="); sb_d(&s, st.lutw);
    sb_s(&s, " lwmode=0x"); sb_x8(&s, nav_lut_lw_mode());
    sb_s(&s, " lwsig=0x"); sb_x8(&s, nav_lut_lw_sig0());
    sb_s(&s, "/0x"); sb_x8(&s, nav_lut_lw_sig1());
    sb_s(&s, " lwavg=");
    for (i = 0; i < 8u; i++) { if (i) sb_s(&s, "/"); sb_x8(&s, nav_lut_lw_avg((int)i)); }
    sb_s(&s, " lwavm1=0x"); sb_x8(&s, nav_lut_lw_avm1());
    sb_s(&s, " lwd1u=0x"); sb_x8(&s, nav_lut_lw_d1u());
    if (cfg.lutwrite == 2u && final) {
        st.lw2 = (u32)nav_lut_apply_kind1_from_template();
        sb_s(&s, " lw2="); sb_d(&s, st.lw2);
        sb_s(&s, " lw2mode=0x"); sb_x8(&s, nav_lut_lw2_mode());
        sb_s(&s, " lw2avg=");
        for (i = 0; i < 8u; i++) { if (i) sb_s(&s, "/"); sb_x8(&s, nav_lut_lw2_avg((int)i)); }
    }
    sb_s(&s, " avid="); sb_d(&s, nav_lut_av_idx());
    sb_s(&s, " avaux="); sb_d(&s, nav_lut_av_aux());
    sb_s(&s, " avtab=");
    for (i = 0; i < 8u; i++) { if (i) sb_s(&s, "/"); sb_x8(&s, nav_lut_av_tab((int)i)); }
    sb_s(&s, " avtab2=");
    for (i = 0; i < 8u; i++) { if (i) sb_s(&s, "/"); sb_x8(&s, nav_lut_av_tab2((int)i)); }
    sb_s(&s, " avm0=0x"); sb_x8(&s, nav_lut_av_mode0());
    sb_s(&s, " avs0=0x"); sb_x8(&s, nav_lut_av_sig00());
    sb_s(&s, "/0x"); sb_x8(&s, nav_lut_av_sig01());
    sb_s(&s, " avm1=0x"); sb_x8(&s, nav_lut_av_mode1());
    sb_s(&s, " avs1=0x"); sb_x8(&s, nav_lut_av_sig10());
    sb_s(&s, "/0x"); sb_x8(&s, nav_lut_av_sig11());
    sb_s(&s, " avg=");
    for (i = 0; i < 8u; i++) { if (i) sb_s(&s, "/"); sb_x8(&s, nav_lut_av_gtab((int)i)); }
    sb_s(&s, " d0="); sb_x8(&s, nav_lut_av_d0u()); sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d0m());
    sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d0sm()); sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d0s0());
    sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d0s1()); sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d0e());
    sb_s(&s, " d1="); sb_x8(&s, nav_lut_av_d1u()); sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d1m());
    sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d1sm()); sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d1s0());
    sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d1s1()); sb_s(&s, "/"); sb_x8(&s, nav_lut_av_d1e());
    sb_s(&s, " avimg=0x"); sb_x8(&s, nav_lut_av_img());
    sb_s(&s, " avmode=0x"); sb_x8(&s, nav_lut_av_mode());
    sb_s(&s, " avsig=0x"); sb_x8(&s, nav_lut_av_sig0());
    sb_s(&s, "/0x"); sb_x8(&s, nav_lut_av_sig1());
    /* Flight 0: +0x138 selects the dispatcher vs the alternate fixed-image path. */
    sb_s(&s, " av138=0x"); sb_x8(&s, nav_lut_av_138());
    sb_s(&s, " av120=0x"); sb_x8(&s, nav_lut_av_120());
    sb_s(&s, " av130=0x"); sb_x8(&s, nav_lut_av_130());
    sb_s(&s, " av134=0x"); sb_x8(&s, nav_lut_av_134());
    sb_s(&s, " av146=0x"); sb_x8(&s, nav_lut_av_146());
    sb_s(&s, " avsrc=0x"); sb_x8(&s, nav_lut_av_src());
    sb_s(&s, " avsrc138=0x"); sb_x8(&s, nav_lut_av_src138());
    sb_s(&s, " avalt0m=0x"); sb_x8(&s, nav_lut_av_alt0_mode());
    sb_s(&s, " avalt0s=0x"); sb_x8(&s, nav_lut_av_alt0_sig0());
    sb_s(&s, "/0x"); sb_x8(&s, nav_lut_av_alt0_sig1());
    sb_s(&s, " avalt1m=0x"); sb_x8(&s, nav_lut_av_alt1_mode());
    sb_s(&s, " avalt1s=0x"); sb_x8(&s, nav_lut_av_alt1_sig0());
    sb_s(&s, "/0x"); sb_x8(&s, nav_lut_av_alt1_sig1());
    sb_s(&s, " avshadow=");
    for (i = 0; i < 4u; i++) { if (i) sb_s(&s, "/"); sb_x8(&s, nav_lut_av_shadow((int)i)); }
    /* navv6: the image lookup's own counters -- the real answer to "does IP ask the CPU at all" */
    sb_s(&s, " lutlk="); sb_d(&s, nav_lut_lk_count());
    sb_s(&s, " lutlk0="); sb_d(&s, nav_lut_lk_kind0());
    sb_s(&s, " lutlk1="); sb_d(&s, nav_lut_lk_kind1());
    sb_s(&s, " lutlko="); sb_d(&s, nav_lut_lk_other());
    sb_s(&s, " lutlkk="); sb_d(&s, nav_lut_lk_last_kind());
    sb_s(&s, " lutlki="); sb_d(&s, nav_lut_lk_last_idx());
    /* SWALLOW touch probe (read only): kswtsig= which of the three identity words failed
     * (bit0 = entry, bit1 = +4, bit2 = +8), kswtst= 1 when the decision uses the stable parts,
     * kswt0..7 = the 32 bytes around 0x041F8A8A as captured on the failure path.  On a matching
     * site nothing is captured and every kswtN reads 0. */
    sb_s(&s, " kswtsig="); sb_d(&s, keyswallow_tsig_why());
    sb_s(&s, " kswtst="); sb_d(&s, keyswallow_tsig_stable());
    for (i = 0; i < KSW_TSIG_WORDS; i++) {
        sb_s(&s, " kswt"); sb_d(&s, i); sb_s(&s, "=0x"); sb_x8(&s, keyswallow_tsig(i));
    }
    sb_s(&s, " keyreads="); sb_d(&s, st.keyreads);
    sb_s(&s, " redraws="); sb_d(&s, st.redraws);
    sb_s(&s, " navbands="); sb_d(&s, st.navbands);
    /* navv8 activate: the value index of the selected row and what activating cost.  edits= counts
     * value steps that were applied and persisted/committed; dirty= is the unsaved-change LED. */
    sb_s(&s, " val="); sb_d(&s, (u32)ui_value_get(ui_selected_row()));
    sb_s(&s, " edits="); sb_d(&s, (u32)nav_edits);
    sb_s(&s, " dirty="); sb_d(&s, (u32)ui_dirty());
    sb_s(&s, " m_up=0x"); sb_x8(&s, cfg.key_up);
    sb_s(&s, " m_down=0x"); sb_x8(&s, cfg.key_down);
    sb_s(&s, " m_set=0x"); sb_x8(&s, cfg.key_set);
    sb_s(&s, " m_back=0x"); sb_x8(&s, cfg.key_back);
    sb_s(&s, " m_afae=0x"); sb_x8(&s, cfg.key_afae);
    sb_s(&s, " wake=0x"); sb_x8(&s, cfg.wakekey);
    sb_s(&s, " m_prev=0x"); sb_x8(&s, cfg.key_prev);
    sb_s(&s, " m_next=0x"); sb_x8(&s, cfg.key_next);

    sb_s(&s, "\nbands="); sb_d(&s, BANDS);
    for (i = 0; i < BANDS; i++) { sb_s(&s, " h"); sb_d(&s, i); sb_s(&s, "="); sb_x8(&s, st.hb[i]); }

    sb_s(&s, "\nprobe="); sb_d(&s, pr.pl_ok);
    if (pr.pl_ok) {
        sb_s(&s, " n="); sb_d(&s, pr.n);
        sb_s(&s, " flips="); sb_d(&s, pr.flips);
        sb_s(&s, " dAB="); sb_d(&s, pr.dAB);
        for (i = 0; i < 4u; i++) {
            sb_s(&s, "\nPL"); sb_d(&s, i);
            sb_s(&s, " out="); sb_d(&s, pr.pl_out[i]);
            sb_s(&s, " sel="); sb_d(&s, pr.pl_sel[i]);
            sb_s(&s, " addr=0x"); sb_x8(&s, pr.pl_addr[i]);
            sb_s(&s, " sq=0x"); sb_x8(&s, pr.pl_sq[i]);
            sb_s(&s, " w="); sb_d(&s, pr.pl_w[i]);
            sb_s(&s, " h="); sb_d(&s, pr.pl_h[i]);
        }
        for (i = 0; i < (u32)NSITES; i++) {
            sb_s(&s, "\nP "); sb_s(&s, SITES[i].name);
            sb_s(&s, "=0x"); sb_x8(&s, pr.site_w[2 * i]);
            sb_s(&s, ",0x"); sb_x8(&s, pr.site_w[2 * i + 1]);
        }
    }
    sb_s(&s, "\n");
    len = (u32)((sizeof log - 1u) - s.n);
    if (p_file_write(LOG_PATH, log, len) < 0) return;         /* swallow: PAYLOAD-RULES 5 */
}
static void log_entry(void) { log_emit(0u); }
static void log_final(void) { log_emit(1u); }

/* ===========================================================================
 * card config (8.3 name; '#' starts a comment; keys are case-insensitive)
 * ========================================================================= */
static int c_upper(int c) { return (c >= 'a' && c <= 'z') ? c - 'a' + 'A' : c; }

static u32 key_match(const char *s, u32 i, const char *k)
{
    u32 n = 0;
    for (;;) {
        if (!k[n]) return n;
        if (c_upper((unsigned char)s[i + n]) != k[n]) return 0;
        n++;
    }
}

static u32 parse_u32(const char *s, u32 i, int *ok)
{
    u32 v = 0, any = 0, hex = 0;
    int d;
    while (s[i] == ' ' || s[i] == '\t') i++;
    if (s[i] == '0' && (s[i + 1] == 'x' || s[i + 1] == 'X')) { hex = 1; i += 2; }
    for (;;) {
        int c = (unsigned char)s[i];
        d = -1;
        if (c >= '0' && c <= '9') d = c - '0';
        else if (hex && c >= 'a' && c <= 'f') d = c - 'a' + 10;
        else if (hex && c >= 'A' && c <= 'F') d = c - 'A' + 10;
        if (d < 0) break;
        {
            /* 2026-12-12: explicit overflow test, WITHOUT a runtime division (PAYLOAD-RULES 2: no
             * __aeabi_uidiv in the image).  Base 16 is a shift; base 10 uses the constant
             * 429496729 == 0xFFFFFFFF / 10 plus the remainder.  `FRAMES=4294967297` used to wrap
             * to 1 and pass the range check, so a typo in a card file silently became legal. */
            if (hex) {
                if (v > ((0xFFFFFFFFu - (u32)d) >> 4)) { any = 0; break; }
            } else if (v > 429496729u || (v == 429496729u && (u32)d > 5u)) {
                any = 0; break;
            }
            v = v * (hex ? 16u : 10u) + (u32)d;
        }
        any = 1; i++;
    }
    *ok = (int)any;
    return v;
}

static void cfg_default(void)
{
    cfg.hook = 1u; cfg.frames = DEF_FRAMES; cfg.hold_ms = DEF_HOLD_MS;
    cfg.settle_ms = DEF_SETTLE_MS; cfg.panel_w = DEF_PANELW; cfg.wait_ms = DEF_WAIT_MS; cfg.probe = 1u; cfg.draw = 1u; cfg.intact = 1u;
    cfg.pattern = 0u; cfg.inv = 1u; cfg.rerender = DEF_RERENDER; cfg.repair = DEF_REPAIR; cfg.keys = 0u; cfg.file = 0u;
    /* novanav: the measured key word and its masks are ON by default (reports/novanav.md 1.2), so a
     * card with no CFG at all is already interactive.  KEYADDR=0 in the CFG still turns the whole
     * interaction layer off -- that is the "behave like novahold" switch and the regression gate. */
    cfg.keyaddr = DEF_KEYADDR;
    cfg.key_up = DEF_KEY_UP; cfg.key_down = DEF_KEY_DOWN; cfg.key_set = DEF_KEY_SET;
    cfg.key_back = DEF_KEY_BACK; cfg.key_afae = DEF_KEY_AFAE;
    cfg.wakekey = DEF_KEY_AFAE;      /* 2026-12-14: WAKEKEY= overrides the long-press summon key */
    cfg.sel0 = 0u; cfg.keybad = 0u;
    /* navanav: the values the page starts on are pages.c's defaults (ui.c:61), so an empty card
     * shows exactly the novahold screenshot; VAL0..VAL3 are the CFG knobs, VALn unchanged from
     * here is a no-op because ui.c already starts on these indices. */
    cfg.val0 = 1u; cfg.val1 = 0u; cfg.val2 = 1u; cfg.val3 = 0u;
    /* navv3 A: a page flip costs one mask bit each, and the GX9's LEFT/RIGHT bits are not measured,
     * so both are OFF (0) by default -- with the default card the payload never leaves the page it
     * opened on.  PAGE= is the start page (the full-page oracle knob for the tests; 0 = LUT, which
     * is also the default, 1 = Interface, the navv2 picture). */
    cfg.key_prev = 0u; cfg.key_next = 0u; cfg.page0 = 0u;
    /* navv4: the camera OSD plane is only switched off when the operator asks for it.  OSDOFF=0
     * installs no visibility hook and writes not one byte of the OSD path -- v3's picture, bit for
     * bit.  OSDOFF=1 is the AF grid/arrow killer (reports/osd-deep-2026-12-08.md). */
    cfg.osdoff = 0u;
    /* navv4: muting the camera's own key/touch consumers is opt-in.  SWALLOW=0 patches not one
     * byte of the firmware, so v4 with an untouched card is v4, bit for bit. */
    cfg.kswallow = 0u;
    /* navv4 AWAY: OFF by default, so a card without AWAY= behaves exactly as the released build. */
    cfg.away = 0u; cfg.away_ms = DEF_AWAY_MS; cfg.away_key = DEF_AWAY_KEY;
    cfg.lut = 0u;                    /* navv6: the IP builder hook is opt-in */
    /* navv6 LUTKEEP=1 keeps the hook installed after the menu releases.  The IP builder only runs
     * on event 0x304 (not every frame), and the very first on-camera flight showed lutcalls=0:
     * the builder does not fire while the menu holds the screen, so a hook that dies with the menu
	 * never gets to write the table.  KEEP lets the camera's own next rebuild pick it up. */
    /* navv6: NEVER default this to 1.  With the hook kept past the payload's lifetime, the swap
     * funnel branches into code/data that the next loaded payload (or nothing at all) has already
     * replaced: the camera then shows garbage instead of the menu.  The direct write path does not
     * need it -- the swap hook runs while the menu is up. */
    cfg.lutkeep = 0u;
    /* navv6: which kind=1 register-image slot the table goes into (0x0739D888 + idx*0x210C),
     * swept from the card so one flight can try several slots without a rebuild. */
    cfg.lutidx = 0u;
    cfg.lutsel = 0u;                 /* Flight 2B2: explicit table selection is opt-in */
    cfg.avprobe = 0u;                /* navv6: read-only AVIO probe is opt-in */
    cfg.lutwrite = 0u;               /* navv6: kind=0 slot-0 write test is opt-in */
    cfg.lutapply = 0u;               /* navv6: 0x8403E990 entry hook is opt-in */
    cfg.lutflags = 0x07u;            /* navv15: full 3D LUT (bit1 = Y from LUT) */
    cfg.lutprobe = 0u;               /* navv15: read-only slot probe is opt-in */
    cfg.l3dhook = 0u;                /* navv15: call-site hook is opt-in; LUTAPPLY path untouched */
    cfg.ldronce = 0u;                /* navv30: disarm the loader hook after one entry: opt-in */
    cfg.uihook = 0u;                 /* navv6 N1: the UI-task hook is opt-in */
    cfg.uitest = 0u;                 /* navv6 N1: the no-op job probe is opt-in, too */
    cfg.persist = 0u;                /* N12: the resident key hook is opt-in (battery-cleared) */
    cfg.quiet = 0u;                  /* navv9: the auto-popup behaviour is the default */
    cfg.aflhold = DEF_AFLHOLD_MS;    /* navv10: the AF/AE summon threshold */
    cfg.magenta = 0u;                /* navv10: the solid-magenta diagnostic is opt-in */
    cfg.fuse = 1u;                   /* navv15: crash fuse on by default (card write) */
    cfg.logperiod = 0u;              /* 2026-12-12: no card write from the swap hook by default */
    cfg.pixguard = 1u; cfg.pixretry = PG_RETRY_MAX;    /* navv4: first-compose readiness gate */
    cfg.keyfilter = 0u; cfg.mutemask = KF_DEF_MASK;    /* navv4: selective filter, opt-in      */
    /* navv23: the LUT floating card.  FLOAT and FPROBE default 0 (the payload is navv22
     * until a card asks for the card); FTARGET picks the buffer the P0 probe writes
     * (0 = back, 1 = front, 2 = both); FBLEND 1 = software alpha, 0 = write the alpha byte
     * and let the display layer composite; FRECT is the probe rectangle (the kickoff
     * report 6.2 suggests 40,40,280,160).  FKEY_PREV/NEXT are the strength keys and are
     * deliberately separate from KEY_PREV/KEY_NEXT: the GX9 left/right masks are not
     * measured, so a wrong guess must not reach the full-screen menu. */
    cfg.flt = 0u; cfg.fprobe = 0u; cfg.ftarget = 0u; cfg.fblend = 1u;
    cfg.falpha = 128u; cfg.fwait = 1u; cfg.flive = 1u;
    cfg.fglass = 148u;                /* 2026-12-14: smoked glass, 70 % of the old 0xD4 (212) */
    cfg.fkey_prev = 0x40u; cfg.fkey_next = 0x20u;      /* LEFT / RIGHT, keyfilter.h:22-23 */
    cfg.frectx = 40u; cfg.frecty = 40u; cfg.frectw = 280u; cfg.frecth = 160u;
    /* navv24: the OpenVG probe is opt-in and read-only (see cfg_t's note). */
    cfg.gfxprobe = 0u;
    cfg.fdlprobe = 0u;
    cfg.gaddr[0] = 0u; cfg.gaddr[1] = 0u; cfg.gaddr[2] = 0u; cfg.gaddr[3] = 0u;
    cfg.gaddr[4] = 0u; cfg.gaddr[5] = 0u; cfg.gaddr[6] = 0u; cfg.gaddr[7] = 0u;
    cfg.gscan = 0u; cfg.gscanlen = 0u;
    /* navv24: the read-only OpenVG API probe (see cfg_t's note). */
    cfg.gapiprobe = 0u;
    cfg.gapivg = 0u;
    cfg.vgrect = 0u;
    cfg.gapdraw = 120u;
    cfg.gapisurf = 0u;
    cfg.vgclear = 0u;
    cfg.gpxprobe = 0u; cfg.vgsolid = 0u; cfg.vgmix = 0u;
    cfg.fhook = 0u; cfg.fhdraw = 0u;
    cfg.safe = 1u;                   /* navv15: A:\GX9SAFE.TXT = zero hooks            */
    cfg.idgate = 1u;                 /* navv15: version/model/site identity gate       */
}

static u32 cfg_num(const char *buf, u32 i, u32 k, u32 lo, u32 hi, u32 *out)
{
    u32 j = i + k;
    int ok = 0;
    u32 v;
    while (buf[j] == ' ') j++;
    if (buf[j] == '=') j++;
    while (buf[j] == ' ') j++;
    v = parse_u32(buf, j, &ok);
    if (!ok || v < lo || v > hi) return 0;
    *out = v;
    return 1;
}

static int cfg_parse(int n)
{
    u32 i, k;
    int got = 0;
    cfgbuf[n] = 0;
    i = 0;
    while (cfgbuf[i]) {
        while (cfgbuf[i] == ' ' || cfgbuf[i] == '\t') i++;
        if (cfgbuf[i] == '#' || cfgbuf[i] == '\r' || cfgbuf[i] == '\n' || cfgbuf[i] == 0) {
            while (cfgbuf[i] && cfgbuf[i] != '\n') i++;
            if (cfgbuf[i]) i++;
            continue;
        }
        if ((k = key_match(cfgbuf, i, "HOOK")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.hook)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FRAMES")) != 0) {
            if (cfg_num(cfgbuf, i, k, 1u, MAX_FRAMES, &cfg.frames)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "HOLD")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_HOLD_MS, &cfg.hold_ms)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "SETTLE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_HOLD_MS, &cfg.settle_ms)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "WAIT")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_HOLD_MS, &cfg.wait_ms)) cfg.keys++;
        } else if ((k = key_match(cfgbuf, i, "PANELW")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 2048u, &cfg.panel_w)) cfg.keys++;
        } else if ((k = key_match(cfgbuf, i, "PROBE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.probe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "DRAW")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.draw)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "INTACT")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.intact)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "PATTERN")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.pattern)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "INV")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.inv)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "REPAIR")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.repair)) cfg.keys++;
        } else if ((k = key_match(cfgbuf, i, "RERENDER")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_RERENDER, &cfg.rerender)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEYADDR")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.keyaddr)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEY_UP")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.key_up)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEY_DOWN")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.key_down)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEY_SET")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.key_set)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEY_BACK")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.key_back)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEY_AFAE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.key_afae)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "WAKEKEY")) != 0) {
            /* 2026-12-14: the long-press summon key (default = KEY_AFAE).  Separating it lets the
             * card trigger the float/menu with DISP=0x800 while AF/AE keeps its menu function. */
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.wakekey)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEY_PREV")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.key_prev)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEY_NEXT")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.key_next)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "PAGE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_PAGE, &cfg.page0)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "OSDOFF")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.osdoff)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUTIDX")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xA3u, &cfg.lutidx)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUTSEL")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0x20u, &cfg.lutsel)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUTKEEP")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.lutkeep)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUTWRITE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 2u, &cfg.lutwrite)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUTAPPLY")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 2u, &cfg.lutapply)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUTFLAGS")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFu, &cfg.lutflags)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUTPROBE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.lutprobe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "UIHOOK")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.uihook)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "UITEST")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.uitest)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "PERSIST")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.persist)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "QUIET")) != 0) {
            /* navv9: silent load + AF/AE summon.  Parsed after PERSIST (prefix match: no other
             * key starts with QUIET). */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.quiet)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "AFLHOLD")) != 0) {
            /* navv10: the AF/AE long-press threshold in ms.  Prefix-safe (no key starts AFL). */
            if (cfg_num(cfgbuf, i, k, 200u, 5000u, &cfg.aflhold)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "MAGENTA")) != 0) {
            /* navv10: the solid-magenta compose diagnostic. */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.magenta)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FUSE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.fuse)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LOGPERIOD")) != 0) {
            /* 2026-12-12: card write from the swap hook, opt-in.  Longer than "LOG" on purpose
             * if a LOG key is ever added: key_match is a prefix match. */
            if (cfg_num(cfgbuf, i, k, 0u, MAX_FRAMES, &cfg.logperiod)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "SAFE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.safe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "IDGATE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.idgate)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "PIXGUARD")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.pixguard)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "PIXRETRY")) != 0) {
            if (cfg_num(cfgbuf, i, k, 1u, 6000u, &cfg.pixretry)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "KEYFILTER")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.keyfilter)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "MUTE_MASK")) != 0) {
            if (cfg_num(cfgbuf, i, k, 1u, 0xFFFFFFFFu, &cfg.mutemask)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUT3D_HOOK")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.l3dhook)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LUT")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.lut)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "AVPROBE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.avprobe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "SWALLOW")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 3u, &cfg.kswallow)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "AWAYMAX")) != 0) {
            /* navv4 AWAY: longer names first -- key_match is a pure prefix match, so "AWAY" would
             * swallow "AWAYMAX=" and the whole line would be dropped by cfg_num's '=' test. */
            if (cfg_num(cfgbuf, i, k, 0u, MAX_AWAY_MS, &cfg.away_ms)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "AWAYKEY")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.away_key)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "AWAY")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.away)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "SEL")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_SEL, &cfg.sel0)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "VAL0")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 19u, &cfg.val0)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "VAL1")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.val1)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "VAL2")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.val2)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "VAL3")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 3u, &cfg.val3)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FLOAT")) != 0) {
            /* navv23: the LUT floating card -- Luminol's Live View picker drawn by this
             * payload's CPU raster and blended into the buffer the firmware is about to
             * show, so live view keeps running (the swap still happens: return 0). */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.flt)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FPROBE")) != 0) {
            /* the P0 probe: a solid rectangle through the same blend path (kickoff report 6) */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.fprobe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FTARGET")) != 0) {
            /* 0 = the record's back buffer, 1 = front, 2 = both (report 6.3 A/B/F) */
            if (cfg_num(cfgbuf, i, k, 0u, 2u, &cfg.ftarget)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FBLEND")) != 0) {
            /* 1 = software alpha (the shipping path), 0 = write the alpha byte only (test D) */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.fblend)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FALPHA")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 255u, &cfg.falpha)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FGLASS")) != 0) {
            /* 2026-12-14: the card's smoked-glass alpha (1..255); 148 = 70 % of 0xD4 */
            if (cfg_num(cfgbuf, i, k, 1u, 255u, &cfg.fglass)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FWAIT")) != 0) {
            /* 1 = drain the GPU queue before reading the target rows (report 3.3) */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.fwait)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FLIVE")) != 0) {
            /* 1 = a selection move applies the LUT at once (Luminol lut17.c:5102) */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.flive)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FKEY_PREV")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.fkey_prev)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FKEY_NEXT")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 0xFFFFFFFFu, &cfg.fkey_next)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FRECTX")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 864u, &cfg.frectx)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FRECTY")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 480u, &cfg.frecty)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FRECTW")) != 0) {
            if (cfg_num(cfgbuf, i, k, 1u, 864u, &cfg.frectw)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FRECTH")) != 0) {
            if (cfg_num(cfgbuf, i, k, 1u, 480u, &cfg.frecth)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GFXPROBE")) != 0) {
            /* navv24: the read-only OpenVG probe (see cfg_t's note). */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.gfxprobe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FDLPROBE")) != 0) {
            /* navv25: read the three FDL globals and their neighbours (read-only). */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.fdlprobe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GADDR1")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gaddr[0])) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GADDR2")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gaddr[1])) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GADDR3")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gaddr[2])) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GADDR4")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gaddr[3])) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GADDR5")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gaddr[4])) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GADDR6")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gaddr[5])) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GADDR7")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gaddr[6])) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GADDR8")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gaddr[7])) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GSCANLEN")) != 0) {
            /* longer name FIRST: key_match is a pure prefix match, so "GSCAN" would swallow
             * "GSCANLEN=" and cfg_num's '=' test would drop the whole line (the AWAYMAX lesson). */
            if (cfg_num(cfgbuf, i, k, 0u, 0x10000u, &cfg.gscanlen)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GSCAN")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, MAX_KEYADDR, &cfg.gscan)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GAPIPROBE")) != 0) {
            /* navv24: the B-route go/no-go probe (see cfg_t's note).  Read only. */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.gapiprobe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GAPIVG")) != 0) {
            /* navv24: second-level probe -- actually calls vgGeti.  Opt-in on purpose. */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.gapivg)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "VGRECT")) != 0) {
            /* navv24: draw one OpenVG rectangle (needs GAPIPROBE=1 GAPIVG=1). */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.vgrect)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GAPDRAW")) != 0) {
            if (cfg_num(cfgbuf, i, k, 10u, 1800u, &cfg.gapdraw)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GAPISURF")) != 0) {
            /* navv24: read eglGetCurrentSurface + the three runtime slots (read-only). */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.gapisurf)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "VGCLEAR")) != 0) {
            /* navv24: the vgClear experiment -- see cfg_t's note. */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.vgclear)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "GPXPROBE")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.gpxprobe)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "VGSOLID")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.vgsolid)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "VGMIX")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.vgmix)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FHOOK")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.fhook)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "FHDRAW")) != 0) {
            if (cfg_num(cfgbuf, i, k, 0u, 60000u, &cfg.fhdraw)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "LDRONCE")) != 0) {
            /* navv30: after ONE successful entry restore 0x0407D030 to the stock bl -- the
             * media callback stops re-reading the card / re-entering entry() for the rest of
             * this RAM lifetime (the quiet payload stays resident).  Battery pull resets it. */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.ldronce)) { cfg.keys++; got = 1; }
        } else if ((k = key_match(cfgbuf, i, "CANARY")) != 0) {
            /* navv31: O18 canary probe -- install instead of the resident key hook. */
            if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.canary)) { cfg.keys++; got = 1; }
        }
        while (cfgbuf[i] && cfgbuf[i] != '\n') i++;
        if (cfgbuf[i]) i++;
    }
    return got;
}

/* 2026-12-12: was the CFG file longer than the buffer we read it into?  Only asked when the read
 * came back FULL, so a card that fits pays no extra fs call.  The sibling working tree's navv41 P0
 * was exactly this: 616 B file, 511 B buffer, the keys past the cut (AWAY=1) simply did not exist
 * and nothing said so. */
static void cfg_size_check(const char *path, int n)
{
    if ((u32)n != (u32)sizeof cfgbuf - 1u) return;
    if (p_fopen(path)) return;
    {
        int sz = p_fsize();
        p_fclose();
        if (sz > n) cfg.cfg_over = 1u;
    }
}

/* navv28 (2026-12-14): fingerprint of the CFG bytes the live flight was built from.
 * bootgate_enter() re-reads the card CFG on a repeat and compares it with this stamp: the
 * operator edits NOVAHOLD.CFG between flights, and a changed card must still get a FULL entry
 * (which re-reads cfg/store/LUT) even though the resident quiet payload would otherwise just
 * carry on.  FNV-1a folded with the length; 0 = "nothing readable on the card". */
static u32 cfg_stamp;

static u32 cfg_hash(const char *p, int n)
{
    u32 h = 0x811C9DC5u;
    int i;
    for (i = 0; i < n; i++) { h ^= (u8)p[i]; h *= 0x01000193u; }
    return h ^ ((u32)n * 0x9E3779B1u);
}

/* 0 when the card holds no readable CFG (same meaning as "cfg_load read nothing"). */
static int cfg_probe_n;        /* navv31: bytes cfg_probe_stamp() last read into cfgbuf */
static u32 cfg_probe_stamp(void)
{
    int n = p_file_read(CFG_PATH, cfgbuf, (u32)sizeof cfgbuf - 1u);
    if (n <= 0) n = p_file_read(CFG_ALT, cfgbuf, (u32)sizeof cfgbuf - 1u);
    cfg_probe_n = (n > 0) ? n : 0;
    return (n > 0) ? cfg_hash(cfgbuf, n) : 0u;
}

/* navv31 (2026-12-15): does the CFG cfg_probe_stamp() just read request CANARY=1?
 *
 * WHY BOOTGATE ASKS: a repeat is defined as "same build + live quiet .bss + unchanged CFG" and
 * it deliberately writes NO card.  That is right for a daily card (every photo would otherwise
 * replace the entry log), but it hides the canary record: the probe's cnryc/cnryg live in RAM
 * and only entry() can write them out.  With CANARY=1 the gate must let the full entry run so
 * canary_prev() reads the record and log_emit() writes it; entry then re-arms the probe.
 * Comments are skipped (the shipped canary CFG carries "CANARY=1" in its header text). */
static u32 cfg_buf_has_canary(void)
{
    int n = cfg_probe_n, i = 0;
    while (i < n) {
        int s = i, m, j;
        while (s < n && (cfgbuf[s] == ' ' || cfgbuf[s] == '\t' || cfgbuf[s] == '\r')) s++;
        if (s < n && cfgbuf[s] != '#' && cfgbuf[s] != '\n') {
            m = s; j = 0;
            while (j < 6 && m < n && c_upper((unsigned char)cfgbuf[m]) == "CANARY"[j]) { m++; j++; }
            if (j == 6) {
                while (m < n && (cfgbuf[m] == ' ' || cfgbuf[m] == '\t')) m++;
                if (m < n && cfgbuf[m] == '=') {
                    m++;
                    while (m < n && (cfgbuf[m] == ' ' || cfgbuf[m] == '\t')) m++;
                    if (m < n && cfgbuf[m] == '1') return 1u;
                }
            }
        }
        while (i < n && cfgbuf[i] != '\n') i++;
        i++;
    }
    return 0u;
}

static void cfg_load(void)
{
    int n;
    cfg_default();
    cfg.cfg_over = 0u;
    cfg_stamp = 0u;
    n = p_file_read(CFG_PATH, cfgbuf, (u32)sizeof cfgbuf - 1u);
    if (n > 0) { cfg.file = 1u; cfg_stamp = cfg_hash(cfgbuf, n); cfg_size_check(CFG_PATH, n); cfg_parse(n); return; }
    n = p_file_read(CFG_ALT, cfgbuf, (u32)sizeof cfgbuf - 1u);
    if (n > 0) { cfg.file = 2u; cfg_stamp = cfg_hash(cfgbuf, n); cfg_size_check(CFG_ALT, n); cfg_parse(n); }
}

/* ===========================================================================
 * 2026-12-12: LEFTOVERS OF A PREVIOUS FLIGHT
 *
 * A soft power-off (and any crash) keeps RAM.  The funnel's B.W, the loader slot, the key
 * publisher mute, the keyfilter B.W, the OSD applier and the LUT lookup BL can all still hold
 * the words an earlier flight wrote -- while init_mem() has just zeroed every static that the
 * release paths test before they touch a site.  The old code only handled the resident key hook,
 * so a flight the gates REFUSED could still have a LIVE swap hook behind it: live view frozen for
 * up to HOLD, the card log rewritten from the funnel, SET composing a page the gates had just
 * refused, and -- worst -- the camera deaf to every key because the publisher mute could never
 * be undone.  "Pull the battery" was the only way out; this pass removes that.
 *
 * Every restore below is a SHAPE TEST FIRST: the exact word THIS build writes, or a constant the
 * owning module publishes.  Nothing is restored from a guess.  Returns the LEFT_* bits restored.
 * ========================================================================= */
#define LEFT_FUNNEL 1u
#define LEFT_KEYSW  2u
#define LEFT_KFILT  4u
#define LEFT_OSD    8u
#define LEFT_LUTLK  0x10u

static u32 leftover_recover(void)
{
    u32 n = 0u;
    u8 bw[4];

    /* (1) the swap funnel: only the B.W this build would write.  The stub it branches to is left
     * alone (the hook executes THROUGH those bytes); the next install's slot cleanup owns them. */
    if (enc_bw(FUNNEL, STUB_SLOT, bw) == 0) {
        u32 w = (u32)bw[0] | ((u32)bw[1] << 8) | ((u32)bw[2] << 16) | ((u32)bw[3] << 24);
        if (p_peek32(FUNNEL) == w) {
            u8 o[4];
            u32 irq;
            o[0] = (u8)(FUNNEL_ORIG); o[1] = (u8)(FUNNEL_ORIG >> 8);
            o[2] = (u8)(FUNNEL_ORIG >> 16); o[3] = (u8)(FUNNEL_ORIG >> 24);
            irq = irq_lock();
            mem_copy((u8 *)FUNNEL, o, 4);
            gx9_icache_sync_smp((void *)FUNNEL, 4u);
            irq_restore(irq);
            if (p_peek32(FUNNEL) == FUNNEL_ORIG) n |= LEFT_FUNNEL;
        }
    }
    /* (2) the modules that own a patched site restore it themselves, each behind the same
     * "only our exact word" test. */
    if (keyswallow_recover()) n |= LEFT_KEYSW;
    if (keyfilter_recover()) n |= LEFT_KFILT;
    if (osd_off_recover()) n |= LEFT_OSD;
    if (nav_lut_lookup_recover()) n |= LEFT_LUTLK;
    return n;
}

/* ===========================================================================
 * navv15: the three pre-install gates
 *
 * ORDER (and why): SAFE > FUSE > IDGATE, but the counter file is READ first so a SAFE
 * refusal still accounts for the previous flight and PRESERVES its count.  A probe-only
 * flight (HOOK=0) cannot brick anything, so it is never refused; it still READS the
 * counter so a doctor card can report a fused camera without writing anything.
 *
 * The gates run right after cfg_load() and before key_setup()/install()/compose().
 * Every refusal returns straight out of entry(); nothing has been patched yet.
 * ========================================================================= */
static u32 gate_eval(void)
{
    u32 rc = FUSE_RC_FRESH;
    u32 fuse_read = 0u;

    /* 2026-12-12: an oversize config is refused BEFORE anything in it is believed -- a truncated
     * file may have lost HOOK/SAFE/AWAY exactly the way the sibling's 616 B card did. */
    if (cfg.cfg_over) return WHY_CFGOVER;

    if (!cfg.hook) {
        if (cfg.fuse) (void)fuse_probe();
        return 0u;
    }

    if (cfg.fuse) {
        rc = fuse_probe();
        fuse_read = 1u;
    }

    /* 1 SAFE: the operator's card file beats every counter. */
    if (cfg.safe && fuse_card_file_present(FUSE_SAFE_PATH)) {
        fuse_stage_set(FUSE_STAGE_SAFE);
        if (fuse_read) (void)fuse_stage_force(FUSE_STAGE_SAFE);   /* best effort */
        return WHY_SAFEFILE;
    }

    /* 2 FUSE: corrupt/unreadable counts as three failures (fail closed). */
    if (fuse_read) {
        if (rc == FUSE_RC_CORRUPT || fuse_fail_limit_hit()) {
            (void)fuse_stage_force(FUSE_STAGE_REFUSED);
            return WHY_FUSE;
        }
    }

    /* 3 IDGATE: version word, model string, loader word, and the originals of the sites
     * this flight will patch (swap funnel, key publisher when SWALLOW!=0, UI recv when
     * UIHOOK=1).  The LUT/OSD sites keep their own fail-closed install checks. */
    if (cfg.idgate) {
        rc = idgate_check(cfg.hook ? 1u : 0u,
                          (cfg.kswallow != 0u) ? 1u : 0u,
                          cfg.uihook ? 1u : 0u,
                          cfg.persist ? 1u : 0u,
                          KSW_KEY_PATCH,        /* adopt our own publisher mute word */
                          keyhook_patch());     /* adopt our own resident key hook word */
        if (rc) return rc;
    }
    return 0u;
}

static const char *refuse_name(u32 w)
{
    if (w == WHY_FUSE) return "fuse";
    if (w == WHY_SAFEFILE) return "safefile";
    if (w == WHY_CFGOVER) return "cfgover";
    if (w == IDG_WHY_FW || w == IDG_WHY_STR || w == IDG_WHY_SITE || w == IDG_WHY_LOADER)
        return "idgate";
    return "-";
}

/* ===========================================================================
 * navv26 (2026-12-14): the same-power-on entry gate
 * navv28 (2026-12-14): the gate no longer trusts p_ticks() alone
 *
 * WHY IT EXISTS
 *   The flashed loader hangs on the firmware's media-volume callback (0x0407D030) and every time
 *   that callback runs (media type 0/2: the camera writes the card -- a photo, a Wi-Fi/Samba
 *   mount, the Wi-Fi connection handshake) it re-reads a:\GX9LDR.BIN and calls entry()
 *   SYNCHRONOUSLY.  Neither half was idempotent: init_mem() zeroes .data/.bss (including every
 *   "already ran" flag a naive gate would use), leftover_recover() restores the sites this build
 *   just patched, and the second install() patches + composes again while the first flight's
 *   hook_swap is still live in the GUI task.
 *
 * WHAT WAS WRONG WITH THE FIRST GATE (navv26/27)
 *   It called an entry a repeat only when p_ticks() had NOT gone backwards -- tick monotonicity
 *   was taken as proof of "same power-on".  The tick (0x05ED1BF4) is an ordinary RAM word: the
 *   firmware zeroes it in its timer init (0x03F6FDF4) and has a setter for it (0x0428EAAC), so a
 *   tick that went backwards is not proof of anything.  When the Wi-Fi handshake produced a
 *   media event with the tick below the commit's, the gate failed OPEN and ran a FULL entry in
 *   the middle of the handshake -- the one thing it existed to prevent.  That is the navv27
 *   card: `when=boot-lo` (a first-entry breadcrumb) and no `when=repeat`.
 *
 * THE RULE NOW (tick-free for the quiet payload)
 *   A call is a REPEAT when the image that just arrived is the SAME BUILD that owns this RAM
 *   (loader_status.user[3] == image_build_id(): the GXLD size word folded with the GX9S trailer
 *   CRC), the previous quiet flight's .bss state is still alive (st.magic, st.quiet == 1) and
 *   the card's NOVAHOLD.CFG is exactly what that flight parsed (cfg_stamp).  Then the resident
 *   payload simply carries on: no init_mem, no leftover_recover, no patch, no card write.
 *   A changed CFG (same build, quiet and alive) or a different image id (any mode) falls through
 *   to a full entry; a dead .bss (battery pull) is cold and gets one too.  The remaining
 *   non-quiet repeat case (same build, no live quiet state, tick not backwards) keeps the old
 *   navv26/27 tick-based rule.
 *
 * WHERE THE STATE LIVES
 *   loader_status.user[0..3] (port/gx9/sdk/gx9.h:19: {open_rc, bytes_read, ret, tries, user[4]}),
 *   NOT in .bss: init_mem() is exactly what a .bss gate would lose.  The loader writes only
 *   +0x00..+0x0C, so +0x10..+0x1F is free; the camera's soft power-off does NOT clear RAM.
 *   user[0] = magic, user[1] = entry/repeat count, user[2] = tick of the last decision (for the
 *   log and the old rule), user[3] = image_build_id() of the build that committed.
 *
 * CONTRACT
 *   bootgate_enter() 1 = run the full entry; 0 = repeat, the caller returns 0 (the stub's .Ldone
 *   -> the stock firmware path) without touching one byte of .bss, writing the card, or touching
 *   a patch site.  It also returns the loader's tries counter and the previous count for the log.
 *   bootgate_commit() runs only AFTER payload_verify() accepted the image: a refused image must
 *   stay retryable without a power cycle.
 *   A repeat NEVER writes the card: card I/O on this path is one of the things being ruled out.
 *   (navv27 wrote a 21-byte when=repeat there for one flight; that line is gone -- on a real
 *   card every photo would have replaced the entry log with it.)
 * ========================================================================= */
#define BG_MAGIC 0x31304742u   /* "BG01" (bytes 42 47 30 31); below the pointer scanner's window */

static loader_status *bootgate_ls(u32 status)
{
    /* The flashed loader passes r0 = 0x03E9F100 (loader_gx9.S:59 / LOADER_STATUS).  Accept the
     * 0x83E9F100 high alias too: the program runs at 0x83E80000 and a caller may hand us the
     * high view of the same 32-byte status block.  A wrong status is worse than no gate (it
     * silently disables the whole check), so the breadcrumb logs which alias arrived.
     * An offline test passes 0 or a fake pointer; neither may be dereferenced. */
    if ((status & 0x7FFFFFFFu) != 0x03E9F100u) return 0;
    return (loader_status *)status;
}

/* navv28: the build identity of the image the loader just re-read off the card.  The GXLD size
 * word alone could repeat between two builds; folded with the GX9S trailer's CRC it names the
 * same image payload_verify() hashes.  Junk in the size word stays bounded (no read outside the
 * payload window). */
static u32 image_build_id(void)
{
    u32 sz = p_peek32(0x00A13000u + 4u);
    u32 id = sz;
    if (sz >= 12u && sz <= 0x000FFFF0u && p_peek32(0x00A13000u + sz) == 0x53395847u)  /* "GX9S" */
        id ^= p_peek32(0x00A13000u + sz + 0x10u);                                    /* trailer crc */
    return id;
}

static u32 bootgate_enter(u32 status, u32 *prev_count, u32 *tries)
{
    loader_status *ls = bootgate_ls(status);
    u32 now;

    *prev_count = 0u;
    *tries = 0u;
    if (!ls) return 1u;                    /* not the loader's status: keep the old behaviour */
    *tries = ls->tries;
    now = p_ticks();
    if (ls->user[0] == BG_MAGIC) {
        if (ls->user[3] == image_build_id()) {
            /* the same build owns this RAM (see the block comment). */
            if (st.magic == 0x4E564E56u && st.quiet == 1u) {
                /* quiet payload, .bss alive: repeat while the card CFG is unchanged.  No tick
                 * in this test -- that is the navv28 fix.  navv31: CANARY=1 never repeats, or
                 * the probe's record would never reach the log. */
                if (cfg_probe_stamp() == cfg_stamp && !cfg_buf_has_canary()) {
                    if (ls->user[1] != 0xFFFFFFFFu) ls->user[1]++;
                    ls->user[2] = now;
                    return 0u;             /* repeat: stock path, no card write, no .bss */
                }
            } else if ((int)(now - ls->user[2]) >= 0) {
                /* the navv26/27 rule, kept for the non-quiet flows: a same-boot repeat while
                 * the tick has not gone backwards. */
                if (ls->user[1] != 0xFFFFFFFFu) ls->user[1]++;
                ls->user[2] = now;
                return 0u;
            }
        }
        *prev_count = ls->user[1];         /* a new flight: report how many entries it made */
    }
    return 1u;
}

static void bootgate_commit(u32 status)
{
    loader_status *ls = bootgate_ls(status);
    u32 now;

    if (!ls) return;
    now = p_ticks();
    ls->user[0] = BG_MAGIC;
    ls->user[1] = 1u;
    ls->user[2] = now;
    ls->user[3] = image_build_id();        /* navv28: build identity, was "last seen tick" */
}

/* navv30 (2026-12-14): LDRONCE=1 -- restore the flashed loader hook at 0x0407D030 to the stock
 * `bl 0x0407C8EE` after ONE successful entry.  The media callback (0x0407D030, every card-writing
 * event -- a photo, a Wi-Fi/Samba mount, the Wi-Fi handshake) then takes the stock path again:
 * no 1 MiB fs_read, no loader, no entry() call for the rest of this RAM lifetime.  The payload is
 * RAM-resident (navv28) so nothing else needs the loader; a battery pull reloads the flashed
 * program and the hook is back.  Fail-closed: only the exact hook word is replaced, and the
 * write is read back.  gx9_icache_sync_smp cleans the D line and broadcasts the I-cache
 * invalidate (the media task may run on either core). */
static void loader_disarm(void)
{
    u32 w = p_peek32(IDG_LOADER_ADDR);
    u32 irq;

    if (w == IDG_LOADER_STOCK) { st.ldrdis = 3u; return; }      /* already stock   */
    if (w != IDG_LOADER_HOOK)  { st.ldrdis = 4u; return; }      /* not our word    */
    irq = irq_lock();
    p_poke32(IDG_LOADER_ADDR, IDG_LOADER_STOCK);
    gx9_icache_sync_smp((void *)IDG_LOADER_ADDR, 4u);
    irq_restore(irq);
    st.ldrdis = (p_peek32(IDG_LOADER_ADDR) == IDG_LOADER_STOCK) ? 1u : 2u;
}

/* ===========================================================================
 * entry: the card loader calls 0x00A13008 (Thumb) with r0 = loader_status
 * ========================================================================= */
extern u8 __bss_start[], __bss_end[], __data_start[], __data_end[], __data_load[];

static void init_mem(void)
{
    u32 dbytes = (u32)(__data_end - __data_start);
    u32 bbytes = (u32)(__bss_end - __bss_start);
    u32 *d = (u32 *)__data_start;
    const u32 *src = (const u32 *)__data_load;
    u32 *b = (u32 *)__bss_start;
    u32 i;
    for (i = 0; i < dbytes / 4u; i++) d[i] = src[i];
    for (i = 0; i < dbytes % 4u; i++) ((u8 *)__data_start)[dbytes / 4u * 4u + i] = ((const u8 *)__data_load)[dbytes / 4u * 4u + i];
    for (i = 0; i < bbytes / 4u; i++) b[i] = 0u;
    for (i = bbytes / 4u * 4u; i < bbytes; i++) ((u8 *)__bss_start)[i] = 0u;
}

__attribute__((section(".text.entry"), used))
int entry(u32 status)
{
    u32 why, iw, pix, quiet;
    u32 prev_stale, prev_open;     /* 2026-12-13: what the PREVIOUS flight left in RAM (read before init_mem) */
    u32 pkh_n = 0, pkh0 = 0, pkha = 0, pkhh = 0, pkh_rc = 0, pdone = 0;
    u32 bg_prev = 0u, bg_tries = 0u;   /* navv26: loader counters, read before init_mem() */
    rec_t r;
    /* navv26 (2026-12-14): the same-power-on gate, FIRST.  The loader runs from the media-volume
     * callback (0x0407D030) and calls entry() synchronously on every card-writing media event --
     * a photo, a Wi-Fi/Samba mount, the Wi-Fi connection handshake.  A repeat must not reach
     * init_mem()/install()/compose() while the first flight's hook is live in the GUI task.
     * Return 0 -> the stub's .Ldone -> the stock firmware path.  This path writes NO card and
     * touches NO .bss: card I/O on the media callback is one of the things being ruled out. */
    if (!bootgate_enter(status, &bg_prev, &bg_tries)) return 0;
    /* navv10 BOOT BREADCRUMB -- the very first thing entry does, before any check.
     * A boot that shows no menu and no log is otherwise undiagnosable ("did the loader even
     * jump here?"), so this one truncate-write makes the three outcomes readable from the card:
     *   only "when=boot"   -> entry ran and died before the entry log;
     *   the older content  -> the loader never jumped to us;
     *   a full entry log   -> entry completed and the failure is elsewhere.
     * PAYLOAD-RULES 8's budget grows to three truncate-writes: boot / entry / final. */
    /* navv27 DIAGNOSIS (2026-12-14): name the status alias in the breadcrumb.  A gate that
     * silently receives the wrong pointer disables itself; the card then still says which
     * address the flashed loader really passed (low 0x03E9F100 / high 0x83E9F100 / other). */
    {
        const char *bc = "NOVA-GX9 when=boot\n";
        u32 bcl = 19u;
        if (status == 0x03E9F100u) { bc = "NOVA-GX9 when=boot-lo\n"; bcl = 22u; }
        else if (status == 0x83E9F100u) { bc = "NOVA-GX9 when=boot-hi\n"; bcl = 22u; }
        else if (status) { bc = "NOVA-GX9 when=boot-other\n"; bcl = 25u; }
        (void)p_file_write(LOG_PATH, bc, bcl);
    }
    /* navv10: neutralise the stale resident key hook IMMEDIATELY.  A build change moves
     * keyhook_wrap inside the image, and the previous flight's relay literal (RAM survives
     * power-off) then makes every key scan jump into the middle of this image -- garbage
     * execution until someone repairs it.  Restore the site first, before init_mem() and before
     * any file I/O widens the window; the shared tail reinstalls a fresh hook (PERSIST) later.
     * The LUTKEEP apply trampoline has the same stale-literal hazard and gets the same treatment
     * (retarget only -- the hook itself stays armed). */
    if (keyhook_armed()) keyhook_release();
    nav_lut_apply_retarget();
    /* navv6 PAYLOAD SELF-CHECK -- before init_mem() touches one byte of .data/.bss.
     *
     * kit/payload_seal.py appends a 40-byte GX9S trailer after the GXLD image.  The
     * flashed stub only checks ">=12 bytes and GXLD", so the payload judges itself.
     * `bytes_read` is what the loader really read off the card; gx[1] is the GXLD size
     * word, i.e. where the trailer must start.
     *
     * POLICY: rc==0 runs (sealed and intact); rc==1 runs only when the file really ENDS
     * at the size word (a genuine pre-trailer image); anything else returns to the stub's
     * .Ldone = stock firmware, with no RAM patch.  A fake/zero loader_status in an offline test
     * falls back to the exact-length rule.
     *
     * navv28 (2026-12-14): this refusal is NOT silent any more.  Reaching here writes the same
     * `when=boot-lo` line as a crash right after the boot breadcrumb, so the navv27 card
     * (`when=boot-lo`, nothing after it) had two readings and only one had been considered: a
     * short loader read leaves `avail < gx[1]` and payload_verify() returns PV_ERR_LENGTH -- an
     * ordinary early return, not a crash in entry's middle.  One 75-byte line names the verdict,
     * the bytes the loader really read and the image's own size word. */
    {
        const unsigned *gx = (const unsigned *)0x00A13000u;
        const loader_status *ls = (const loader_status *)status;
        u32 avail = (status && ls && ls->bytes_read) ? ls->bytes_read : gx[1];
        int vrc = payload_verify(gx, gx[1], avail);
        /* navv29 (2026-12-14): THE COLD-BOOT FIRST READ.  The evening card wrote
         * `when=badseal v=1 av=258996 sz=258956 t=1`: the loader had read the whole file
         * (avail == size word + the 40-byte trailer) and the size word was right, yet the bytes
         * at base+sz were not "GX9S" -- on a cold boot's FIRST read the trailer is not in the
         * RAM image (the card file is intact: sha256 3f280ed2...).  payload_verify() then says
         * PV_NO_TRAILER and entry returns silently -- that is the old "first cold boot cannot
         * summon, a hot restart works".  Re-read the file once through the same p_file_read()
         * path the loader used and verify again; the CRC still has to accept the whole image, so
         * this can only rescue a genuinely intact file. */
        if (vrc == PV_NO_TRAILER && avail == gx[1] + 40u) {
            int rn = p_file_read("a:\\GX9LDR.BIN", (void *)gx, 0x00100000u);
            if (rn > 0) {
                avail = (u32)rn;
                vrc = payload_verify(gx, gx[1], avail);
            }
        }
        if (vrc != PV_OK && !(vrc == PV_NO_TRAILER && avail == gx[1])) {
            char b[80];
            sbuf s;
            s.p = b; s.n = (u32)sizeof b;
            sb_s(&s, "NOVA-GX9 when=badseal v="); sb_d(&s, (u32)vrc);
            sb_s(&s, " av="); sb_d(&s, avail);
            sb_s(&s, " sz="); sb_d(&s, gx[1]);
            sb_s(&s, " t="); sb_d(&s, bg_tries);
            sb_s(&s, "\n");
            (void)p_file_write(LOG_PATH, b, (u32)sizeof b - s.n);
            return 0;
        }
        /* navv26: the image is ours and intact -- commit the same-power-on gate.  A refused image
         * never commits, so fixing the card and letting the media callback retry still works. */
        bootgate_commit(status);
        /* 2026-12-13: RAM still holds the PREVIOUS flight here; init_mem() zeroes it on the next
         * line.  Note whether that flight was still open when the camera went off, and whether
         * its leftover hooks have already given the camera back during this boot (bit0 = the
         * swap hook at its first exchange, bit1 = the OSD filter at its first visibility
         * record).  Read-only, and only behind the magic: after a battery pull RAM is random.
         * The layout is ours only when the card's build did not change, so both numbers are
         * evidence for the log, never a decision. */
        prev_stale = (st.magic == 0x4E564E56u) ? (st.stale | (osd_off_stale() ? 2u : 0u)) : 0u;
        prev_open = ((st.magic == 0x4E564E56u
                      && (prev_stale != 0u || (st.verdict == V_HOOKED && !st.done))) ? 1u : 0u);
        if (st.magic == 0x4E564E56u) {
            pkh_n = st.kh_n; pkh0 = st.kh_seen0; pkha = st.kh_armed;
            pkhh = st.kh_hits; pkh_rc = st.kh_rc; pdone = st.done;
        }
        init_mem();
        /* navv33 (2026-12-15): the O18 canary record lives in the tail (0x047580C0), outside
         * .bss, so init_mem() does not clear it -- read it straight into st instead of five
         * entry locals (entry frame 176 -> 160 B, back to the navv29 size). */
        /* navv34 DIAG (2026-12-15): O19 heartbeat record in the tail (0x047580C0.., RAM
         * survives the reset).  canary_prev() just read the previous flight's numbers;
         * arm a fresh record for THIS flight: +0x04 stage, +0x30 keyhook wraps,
         * +0x34 apply probes.  Read back at the next entry (cnryc/cnryg/cnryst). */
        canary_prev(&st.cn_calls, &st.cn_chg, &st.cn_state, &st.cn_b0, &st.cn_u0);
        p_poke32(0x047580C0u, 0x59524E43u);   /* "CNRY" magic */
        p_poke32(0x047580C4u, 1u);            /* stage 1: after init_mem */
        p_poke32(0x047580F0u, 0u);
        p_poke32(0x047580F4u, 0u);
        dbg_stage(1u);                         /* navv34c: card breadcrumb (stage 1) */
        nav_seal_rc = (u32)vrc;
        /* navv26: the loader counters were read before init_mem() (which just zeroed st). */
        st.bg_prev = bg_prev;
        st.bg_tries = bg_tries;
    }
    fuse_reset();
    ui_reset();      /* drop every ui.c static first: RAM survives the soft power-off, and a stale
                      * PG/ui_page composed as a blank page (2026-12-11 white screen) */
    ui_init();                                               /* navv3 A: build the page model        */
    /* 2026-12-11 white-screen bug: the GX9 soft power-off does NOT clear RAM, so every static in
     * this image -- and in ui.c -- survives into the next flight.  ui_init() returns immediately
     * once ui_ready is set, so ui_page still held the last flight's page and composing that painted
     * a blank page over the LCD while the camera's own OSD stayed on top ("white screen, OSD fine").
     * Reset the lot here. */
    nav_focus = FOCUS_L1;                                    /* Luminol: open on the page rail */
    ui_set_focus(FOCUS_L1);
    nav_edit = 0;                                            /* RAM survives soft power-off */
    ui_set_edit(0);
    st.kf_grace = 0u; st.kf_zero_t = 0u; st.open_t = 0u; st.open_wd = 0u;
    st.summon_pending = 0u; st.summon_t = 0u; st.summon_last = 0u; st.summon_tries = 0u;
    /* navv6: the four persistent rows live on the Interface page, which is page 1 since the LUT
     * page (0) moved to the front.  Land there first so VALn / the store speak about those rows;
     * the entry page is chosen further down, after PAGE= is known. */
    (void)ui_set_page(NAV_IFACE_PAGE);
    pix_guard_reset();          /* g.ok is static too: without this the guard skipped its check */
    st.magic = 0x4E564E56u;                                  /* "NVNV" (novahold: "NVHD") */
    st.prev_stale = prev_stale; st.prev_open = prev_open;   /* 2026-12-13: what the previous flight left */
    st.prev_kh_n = pkh_n; st.prev_kh0 = pkh0; st.prev_kha = pkha;
    st.prev_khh = pkhh; st.prev_kh_rc = pkh_rc; st.prev_done = pdone;
    cfg_load();
    p_poke32(0x047580C4u, 2u);                 /* stage 2: cfg_load done */
    dbg_stage(2u);                             /* navv34c: card breadcrumb (stage 2) */
    st.khreq = cfg.persist;
    st.keyhook = 0xFFu;                 /* not asked until the install block runs */
    /* N12: a previous PERSIST flight may have left the resident key hook in RAM (power-off does
     * not clear it).  A card that does not ask for PERSIST must not inherit it; restore our own
     * BL before any other patch.  With PERSIST=1 the IDGATE check below owns the decision (a
     * non-original key site is refused 0x35), and the refusal path releases it so a retry can
     * start from the original. */
    /* navv31: CANARY takes the same site, so a CANARY flight must also clear a resident key
     * hook first; a non-CANARY flight clears a previous canary stub the same way. */
    if ((!cfg.persist || cfg.canary) && keyhook_armed()) keyhook_release();
    if (!cfg.canary && canary_armed()) canary_release();
    /* 2026-12-12: every OTHER site a previous flight may have left patched is restored before
     * the gates run, so a REFUSED flight leaves the camera exactly as stock (the gates then see
     * the original words, not our leftovers).  st.left is logged as left=. */
    st.left = leftover_recover();
    /* navv15: all three gates run BEFORE any patch/compose.  A refusal has no "install then
     * undo" path because nothing has been installed yet. */
    {
        u32 gw = gate_eval();
        if (gw) {
            if (cfg.persist && keyhook_armed()) keyhook_release();
            st.why = gw;
            st.verdict = V_REFUSE;
            log_entry();
            return (int)V_REFUSE;
        }
    }
    key_setup();                                             /* validate + latch; 0 = no load ever */
    /* navv23 (2026-12-13): the LUT floating card.  enter() warms the per-slot table caches
     * HERE, on the entry task, so the swap hook never opens a file (nav_float.h: "NO CARD
     * I/O").  The strength keys default to LEFT/RIGHT and are deliberately independent of
     * KEY_PREV/KEY_NEXT: the GX9's left/right masks are not measured, so a wrong guess must
     * not reach the full-screen menu.  FPROBE takes over the same branch with a rectangle. */
    if (cfg.flt || cfg.fprobe) {
        fl_rect fr;
        nav_float_set_keys(cfg.key_up, cfg.key_down, cfg.key_set,
                           cfg.fkey_prev, cfg.fkey_next, cfg.key_afae, cfg.key_back);
        nav_float_set_live((int)cfg.flive);
        nav_float_set_glass(cfg.fglass);
        fr.x = (int)cfg.frectx; fr.y = (int)cfg.frecty;
        fr.w = (int)cfg.frectw; fr.h = (int)cfg.frecth;
        nav_float_set_probe(cfg.fprobe ? &fr : 0, cfg.falpha);
        (void)nav_float_enter();
    /* navv24: the read-only OpenVG probe.  Runs here (entry task), never in the swap hook:
     * the scan is up to 16 K loads, which has no business in a display callback. */
    if (cfg.gfxprobe) gfx_probe_run();
    }
    /* navv25 FDLPROBE: independent of FLOAT/GFXPROBE -- read the FDL globals once, entry task. */
    if (cfg.fdlprobe) fdl_probe_run();
    p_poke32(0x047580C4u, 3u);                 /* stage 3: float/FDL preload done */
    dbg_stage(3u);                             /* navv34c: card breadcrumb (stage 3) */
    /* navanav: the start values (VAL0..VAL3).  Range-checked against each row's list, so a CFG that
     * says VAL0=99 leaves the default in place instead of faking an index.  navv3: these are the
     * Interface page's rows by definition (nav_store owns them), so they are applied before PAGE=
     * can switch away. */
    if (cfg.val0 < (u32)ui_value_count(0)) ui_value_set(0, (int)cfg.val0);
    if (cfg.val1 < (u32)ui_value_count(1)) ui_value_set(1, (int)cfg.val1);
    if (cfg.val2 < (u32)ui_value_count(2)) ui_value_set(2, (int)cfg.val2);
    if (cfg.val3 < (u32)ui_value_count(3)) ui_value_set(3, (int)cfg.val3);
    /* v2: the four PERSISTENT settings.  nav_store_load_v4() never fails; nav_store_stats[1] counts the
     * loads that got nothing usable, so "the card carried a file" is stats[1]==0.  When the card has no
     * a:\NOVAUI.CFG (or it is damaged) the page keeps ITS OWN defaults (Language=1, guide=1) instead of
     * the store's (0,0,1,0) -- otherwise the very first open would silently switch the language row.
     * navv4 defect B: the page's values are then ADOPTED into the store as its baseline (not dirty),
     * so a later confirm writes what the page shows, while exiting without a confirm writes nothing. */
    nav_store_load_v4();
    if (nav_store_no_file()) {
        /* 2026-12-13: the first card read after the mount can fail; one delayed retry keeps a
         * transient failure from discarding LUT_IDX (and every other stored setting) for the
         * whole flight.  This is the same class of error the LUT pack retry below covers. */
        dly_tsk(20);
        nav_store_load_v4();
    }
    if (!nav_store_no_file()) {
        for (iw = 0; iw < NAV_STORE_N && iw < (u32)ui_row_count(); iw++) {
            u32 v = nav_store_get(iw);
            if (v < (u32)ui_value_count((int)iw)) ui_value_set((int)iw, (int)v);
        }
    } else {
        for (iw = 0; iw < NAV_STORE_N && iw < (u32)ui_row_count(); iw++)
            nav_store_adopt(iw, (unsigned)ui_value_get((int)iw));
    }
    /* navv3 A: PAGE= opens on another page.  It is the full-page oracle knob of the tests (like SEL=
     * and VALn) and it runs AFTER the Interface page's values, because those four rows are the
     * persistent settings no matter which page the operator lands on.  navv6: the default entry
     * page is the LUT page (0, the front of the rail); PAGE=0 is that same default, PAGE=1 opens
     * on Interface.  SEL= then names a row of the page the payload opens on. */
    (void)ui_set_page((cfg.page0 && cfg.page0 <= MAX_PAGE) ? (int)cfg.page0 : NAV_LUT_PAGE_IDX);
    if (cfg.sel0 && cfg.sel0 < (u32)ui_row_count()) (void)ui_set_selected_row((int)cfg.sel0);
    /* navv9 QUIET: silent load -- the payload validates, loads the store, arms the image side and
     * the resident key hook, then waits.  No display takeover at boot: no settle sleep, no
     * scan-out wait, no probe, no fuse, no swap hook, no compose.  The menu comes up through the
     * SAME summon as after a normal close: a >=600 ms AF/AE hold (nav_keyhook_event ->
     * nav_reopen).  QUIET needs PERSIST=1 -- without the resident key hook there would be nothing
     * left to summon with, so a QUIET card without PERSIST is ignored (logged quiet=2).
     * The FUSE is not armed on this path: its "success is the first menu frame" contract cannot
     * be written from the key-task summon path (no card I/O there), and the summon's install() is
     * the same fuse-less path as today's re-summon. */
    quiet = (cfg.quiet && (cfg.persist || cfg.canary) && cfg.hook && !st.reopening) ? 1u : 0u;
    if (cfg.quiet && !quiet) st.quiet = 2u;             /* asked but unusable -- logged quiet=2 */
    if (!quiet) {
    /* SETTLE is for the FIRST flight, where the display layer may still be initialising.  A
     * re-summon (nav_reopen from the key task) must not sleep here: the display is already up,
     * and an 8 s dly_tsk inside the key task is what made the camera look dead after Fn2. */
    if (!st.reopening) dly_tsk(cfg.settle_ms);               /* let the firmware bring UI/scan-out up */

    /* The payload runs from the card-mount callback, which is not ordered against display init, so
     * the scan-out record may not exist yet when the settle expires.  Poll for it instead of
     * refusing on the first look: a wasted flight costs minutes, this costs a few hundred ms.
     * Bounded by WAIT (default 10 s); the total is logged as waited=. */
    { u32 w = 0;
      while ((why = rec_load(RO_SCR_LCD, &r)) != 0 && w < cfg.wait_ms) { dly_tsk(POLL_MS); w += POLL_MS; }
      st.waited = w; }

    /* 1) the frame we are going to freeze (read-only) */
    if (why) {
        st.why = why; st.rec = r.rec;
        st.verdict = V_REFUSE;
        log_entry();
        return (int)V_REFUSE;
    }
    st.rec = r.rec; st.surf = r.surf; st.idx = r.idx; st.stride = r.stride;
    st.w = r.w; st.h = r.h; st.front = r.front; st.back = r.back;

    /* 2) read-only probe: present rate, A/B difference, plane slots, the nine sites */
    if (cfg.probe) probe_run(&r);

    if (!cfg.hook) {                                          /* read-only flight (no patch, no paint) */
        st.verdict = V_PROBEONLY;
        log_entry();
        return (int)V_PROBEONLY;
    }

    /* 3) arm the suppression BEFORE painting (see the header: order matters).
     *    t0 is taken BEFORE the patch: between the funnel's last store and the next line,
     *    another task may already be in hook_swap; with t0 == 0 that call would read
     *    `ticks - 0 >= HOLD` and release immediately. */
    /* navv15 FUSE ARM: the LAST statement before the first firmware write.  A card that
     * cannot prove the ARMED bytes is refused HERE, with zero firmware writes. */
    if (cfg.fuse) {
        if (fuse_arm() != FUSE_WR_OK) {
            st.why = WHY_FUSE;
            st.verdict = V_REFUSE;
            log_entry();
            return (int)V_REFUSE;
        }
    }
    st.t0 = p_ticks();
    iw = install();
    if (iw) {
        st.why = iw;
        st.verdict = V_REFUSE;
        log_entry();
        return (int)V_REFUSE;
    }
    st.rr = cfg.rerender;
    st.verdict = V_HOOKED;                                    /* any concurrent release log is right */

    /* navv4 OSDOFF: patch the visibility applier only after the swap hook is safely armed.  A
     * failure here is not fatal -- the menu still works, the camera grid simply stays on -- so it
     * is logged (osdreq=1 osdoff=0 osdst=<code>) instead of refusing the flight.  osd_off_install()
     * leaves nothing patched on any failure. */
    st.osdreq = cfg.osdoff;
    if (cfg.osdoff) {
        st.osdst = osd_off_install();
        st.osdoff = (st.osdst == OSD_OK) ? 1u : 0u;
        st.osdarm = (st.osdoff && osd_off_armed()) ? 1u : 0u;
    }
    /* navv25 FHOOK: the present-before trampoline.  Same contract as OSDOFF -- a failure is
     * logged (fhook=1 fhst=<code>) and never refuses the flight; the funnel path still works. */
    if (cfg.fhook) st.fhst = fhook_install();

    /* navv4 SWALLOW: mute the camera's own consumers of the keys and of the touch panel for
     * exactly as long as this hold lasts.  Same contract as OSDOFF: a failure here is logged
     * (kswreq=<n> kswinst=<bits> kswst=<code>) and never refuses the flight -- a dead menu is
     * worse than a camera that still hears the arrow keys.  keyswallow_install() leaves both
     * sites untouched on any byte mismatch, so a firmware we do not know costs nothing. */
    st.kswreq = cfg.kswallow;
    if (cfg.kswallow) {
        st.kswst = keyswallow_install(cfg.kswallow);
        st.kswinst = keyswallow_bits();
    }
    /* navv4 KEYFILTER: selective filtering at the record_writer entry.  Installed after the
     * SWALLOW site so a card that asks for both gets the whole-publisher mute first (the
     * stronger one) and the filter is inert behind it.  Idempotent: a second call adopts. */
    if (cfg.keyfilter) st.kfst = keyfilter_install(cfg.mutemask);
    }   /* navv9: end of the display takeover -- a QUIET flight skipped all of it */

    /* navv6 N1 UIHOOK: replace the UI task's bl msg_recv(0xC1,sp,-1) at 0x03F6D5B4 with a bl to
     * nv_ui_recv, so queued jobs run in the firmware's UI task (p_ui_call).  Same fail-open
     * contract as OSDOFF/SWALLOW: a failure is logged (uihook=1 uist=<code>), never a REFUSE.
     * UITEST=1 queues one no-op job and waits for the UI task to execute it; the log's
     * uirecv/uijobs/uiself say whether the hook is live. */
    if (cfg.uihook) {
        st.uist = (u32)ui_hook_enable();
        if (st.uist == 0u && cfg.uitest) {
            /* Use the real platform entry, not ui_call(): p_ui_call() enables the hook (idempotent),
             * enqueues, and wakes the UI task, so the self-test exercises exactly what N2 will use. */
            int tk = p_ui_call((u32)ui_selftest_job | 1u, 0u, 0u, 0u, 0u);
            if (tk > 0) {
                u32 r = 0u;
                st.uitk = (u32)tk;
                (void)ui_wait(tk, 300u, &r, ui_sleep_ms);
            }
        }
    }

    /* navv6 LUT: arm the feature and, best effort, hook the IP builder.  arming is what
     * nav_lut_push() (the swap-hook path) needs; the builder hook is a bonus that only pays off
     * if the builder ever runs.  A failure is logged, never a REFUSE. */
    if (cfg.lut) {
        /* navv6 LUT: hook the image LOOKUP, which is what GX80's ip_tramp replaces ("bl 0xf7024").
         * The builder hook is deliberately NOT installed: one relay serves one target, and the
         * flights proved the builder never runs while the menu is up.  This build counts the
         * lookup's calls and (kind, idx) pairs; it touches no image. */
        st.lutst = (u32)nav_lut_lookup_install();
    }
    /* navv6 LUTAPPLY: entry hook at 0x8403E990.  Mode 1 is the read-only counter (Flight 2A);
     * mode 2 packs the selected LUT at install and lets the hook write the kind=0 section
     * (Flight 2B).  A failure (-5 = no NOVALUTS.BIN/table) is logged, never a REFUSE.
     * Flight 2B2: LUTSEL=1..32 forces the table before prepare, independent of the NOVAUI.CFG
     * store load timing (2B's apsel=1 despite LUT_IDX=3). */
    nav_lut_set_flags(cfg.lutflags);
    nav_lut_strength_load();          /* a:\NOVAUI.LUT -> rung, before the section is packed */
    if (cfg.lutapply == 2u && cfg.lutsel) nav_lut_set((int)cfg.lutsel);
    if (cfg.lutapply) st.apst = (u32)nav_lut_apply_install(cfg.lutapply == 2u);
    /* 2026-12-13: the site is armed even when prepare failed; retry the prepare now that the
     * rest of entry has run.  Three 20 ms attempts are enough for the card to answer, and this
     * path is the payload task, not a display hook.  apprep= shows the final result. */
    if (cfg.lutapply == 2u && nav_lut_apply_prep_err() != 0) {
        int t;
        for (t = 0; t < 3 && nav_lut_apply_prep_err() != 0; t++) {
            dly_tsk(20);
            (void)nav_lut_apply_retry();
        }
    }
    p_poke32(0x047580C4u, 4u);                 /* stage 4: LUT load/install done */
    dbg_stage(4u);                             /* navv34c: card breadcrumb (stage 4) */
    (void)p_file_write(LOG_PATH, "NOVA-GX9 when=boot-lut\n", 23u);
    nav_lut_ui_sync();                 /* the page's two rows follow sel/strength, not the seed */
    /* navv15 LUT3D_HOOK: the call-site experiment.  Refuse the combination with LUTAPPLY:
     * both own image+0x14E4 and their coexistence is unverified (report §5). */
    if (cfg.l3dhook) {
        st.l3d_why = (cfg.lutapply != 0u) ? 0xFEu : (u32)lut3d_hook_install();
    } else {
        st.l3d_why = 0xFFu;                 /* not asked */
    }
    /* navv6 AVIO probe: read-only, no hook, no write.  Runs once, after the LUT
     * install block, so AVPROBE=1 with LUT=0 installs nothing at all. */
    if (cfg.avprobe) nav_lut_avio_probe();
    if (cfg.lutwrite == 1u) st.lutw = (u32)nav_lut_apply_kind0();
    /* LUTWRITE=2 runs at release (log_emit final), after the menu is gone. */

    /* N12: the resident key hook, after every other site is already in place.  Fail-open like
     * OSDOFF/SWALLOW/UIHOOK: a failure is logged (keyhook=<code>) and the menu still works, it
     * just cannot be re-summoned after a close.  PERSIST=0 writes not one byte. */
    st.khreq = cfg.persist;
    if (cfg.canary) {
        /* navv31: CANARY owns the key-scan site -- install the tail probe instead of the key
         * hook.  The probe calls the stock key_scan itself, so the camera's keys are unchanged;
         * the menu simply has no re-summon in this flight (that is the point of a probe card). */
        st.canary = canary_arm();
        st.keyhook = 0xFFu;
    } else {
        st.keyhook = cfg.persist ? keyhook_install() : 0xFFu;
    }
    st.kh_armed = 0u;
    /* navv9: on a CLEAN entry (no key held right now) arm immediately.  Waiting for a later
     * kw==0 sample lost the very first AF/AE hold on a first cold boot when the key scan had not
     * produced one yet.  A key held across the boot still waits for its release. */
    if (st.keyhook == 0u && cfg.keyaddr && p_peek32(cfg.keyaddr) == 0u) st.kh_armed = 1u;
    p_poke32(0x047580C4u, 5u);                 /* stage 5: keyhook install done */
    dbg_stage(5u);                             /* navv34c: card breadcrumb (stage 5) */
    (void)p_file_write(LOG_PATH, "NOVA-GX9 when=boot-key\n", 23u);

    /* navv9 QUIET: the silent load is done -- image side and key hook armed, the display never
     * touched.  Wait for the AF/AE hold; nav_keyhook_event() drives nav_reopen() from here. */
    if (quiet) {
        st.osdreq = cfg.osdoff;        /* asked, never armed on this path (osdst=0xFF below) */
        st.kswreq = cfg.kswallow;
        st.osdst = 0xFFu;              /* the same "not armed here" record as a re-summon */
        st.t0 = p_ticks();
        st.done = 1u;                  /* "menu closed": the key hook listens for the hold */
        st.quiet = 1u;
        st.verdict = V_QUIET;
        if (cfg.ldronce) loader_disarm();      /* navv30: one load per RAM lifetime */
        log_entry();
        p_poke32(0x047580C4u, 6u);             /* stage 6: quiet entry returning (navv34b) */
        dbg_stage(6u);                         /* navv34c: card breadcrumb (stage 6) */
        return (int)V_QUIET;
    }

    /* 4) the record may have changed while we settled/probed/armed: re-read it now that the
     *    exchange is frozen, so the buffer we paint is the buffer being scanned. */
    if (!st.done) {
        why = rec_load(RO_SCR_LCD, &r);
        if (why) {
            nav_release_all();                                /* navv22: release + read back */
            /* 2026-12-12: wipe ONLY when the hook was never entered (st.frames == 0).  That is
             * the one case where nothing can be standing inside the 48 stub bytes; the old code
             * wiped unconditionally, which the file's own rule above forbids ("the hook executes
             * THROUGH those bytes").  Whenever the GUI task did swap, the slot stays and the next
             * install's slot_is_our_stub() cleanup owns it. */
            if (st.frames == 0u) wipe_stub();
            st.why = why;
            st.verdict = V_REFUSE;
            log_entry();
            return (int)V_REFUSE;
        }
        st.rec = r.rec; st.surf = r.surf; st.idx = r.idx; st.stride = r.stride;
        st.w = r.w; st.h = r.h; st.front = r.front; st.back = r.back;

        /* 5) paint the frozen frame once (unless the operator asked for DRAW=0).
         * 2026-12-09 guard diagnostics: a single sample at t0+SETTLE can catch an unpainted
         * front buffer (recent inserts REFUSEd with 0x16 even in live view).  Retry for up to
         * 5 s and log the sample counters so the next run says why it failed. */
        if (cfg.draw && !cfg.flt && !cfg.fprobe && !cfg.gapiprobe) {   /* navv23/24: none of these compose */
            u32 tries = 0;
            for (;;) {
                pix = front_looks_like_pixels(r.front, r.stride);
                if (!pix || tries >= PIX_RETRY_MAX) break;
                tries++;
                dly_tsk(PIX_RETRY_MS);
                why = rec_load(RO_SCR_LCD, &r);
                if (why) break;
                st.rec = r.rec; st.surf = r.surf; st.idx = r.idx; st.stride = r.stride;
                st.w = r.w; st.h = r.h; st.front = r.front; st.back = r.back;
            }
            g_pix_retries = tries;
            if (pix || why) {
                nav_release_all();                            /* navv22: release + read back */
                /* 2026-12-12: same rule -- the retry loop can span 5 s, so the slot is wiped
                 * only when no exchange ever reached the hook. */
                if (st.frames == 0u) wipe_stub();
                st.why = why ? why : pix;
                st.verdict = V_REFUSE;
                log_entry();
                return (int)V_REFUSE;
            }
            st.h_exp = compose(r.front, r.stride);
            st.composed = 1u;
            /* PROBE-1: one more read of the plane table, right after the paint. */
            st.pl0_after = p_peek32(RO_PLANE_TAB + 0x0Cu) & ~BUS_BIT;
            st.pl0_match = (st.pl0_after == r.front) ? 1u : 0u;
            /* navv15 FUSE READY: success is the first menu frame on screen, not merely
             * "install() returned 0".  A failed READY write does not refuse the running
             * flight (the screen is already ours); it leaves ARMED, so the next boot
             * charges one failure.  DRAW=0 never paints, so it never writes READY.
             * 2026-12-12: writing it from hook_swap instead was hardware-tested and restarted
             * the camera -- card I/O inside the display hook is what this build must not do. */
            if (cfg.fuse) (void)fuse_ready();
        }
        /* navv24: FLOAT / FPROBE / GAPIPROBE never compose a page, so they skipped the
         * fuse_ready() above and EVERY probe flight counted as a crash.  Three of them and
         * the payload refused to load at all (measured 2026-12-14: why=0x31, fail=3 in
         * A:\GX9BOOT.RUN).  These modes are successful boots too -- they install, run their
         * frames and release -- so they must write READY as well. */
        if ((cfg.flt || cfg.fprobe || cfg.gapiprobe) && cfg.fuse) (void)fuse_ready();
    }

    if (cfg.ldronce) loader_disarm();         /* navv30: one load per RAM lifetime */
        p_poke32(0x047580C4u, 6u);             /* stage 6: quiet entry done */
        dbg_stage(6u);                         /* navv34c: card breadcrumb (stage 6) */
    if (!st.done) log_entry();                                /* keep a release log if we lost the race */
    return (int)V_HOOKED;
}
