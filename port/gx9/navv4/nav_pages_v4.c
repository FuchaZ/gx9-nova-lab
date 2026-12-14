/* nav_pages_v4.c -- content of the NOVA-GX9 navigation menu, as data.
 *
 * navv4 provenance: this file is port/gx9/navlib/nav_pages.c (navv3's page model) plus pages 4 and
 * 5, recorded in port/gx9/navv4/v4-edits.patch and checked byte for byte at build time.  The base
 * four pages, their strings, comments and value lists are unchanged.
 *
 * navv5: pages 6..11 (Looks, Tone tuner, Colour mixer, Hue per colour, Tools, About) are APPENDED
 * after page 5 -- pages 0..5 keep their position, title, rows, values and help, byte for byte.
 *
 * navv6 (2026-12-13): the LUT page is moved to the FRONT.  It is the feature this payload exists
 * for, so it is the first entry of the L1 rail and the page the menu opens on.  Every older page
 * keeps its content and its relative order; the indices shift by +1 (the LUT page takes 0, the
 * Interface page moves to 1, Image Quality to 2, ... About to 10).  ui.c/navanav.c name the two
 * moved pages through NAV_IFACE_PAGE / NAV_LUT_PAGE_IDX, never through a bare 0.
 *
 * DATA ONLY: no firmware call, no camera setting, no payload.  Every string below is a copy of an
 * upstream English string; the comment on each table says where it is.  The strings must stay
 * byte-identical to upstream because the language pack translates them by FNV hash (i18n.c:30),
 * so a reworded string silently falls back to English.
 *
 * Sources, all under repo/developer/src/:
 *   pages.c              NOVA's own menu (the page/item tables; the Interface page already runs
 *                        on the GX9, see port/gx9/novanav/ui.c)
 *   menu.c               the renderer (only referenced: help is word-wrapped, menu.c:946)
 *   i18n.c:19-24         the Language row's English names (LANGS[].ename)
 *   natmenu_table.inc    generated model of the GX80 v1.2 camera menu: nm_s9_rows[] = English row
 *                        labels of the S9-style tabs, nm_values[] = English value labels
 * The file:line of every single string is listed in reports/nav-pages.md.
 */
#include "nav_pages_v4.h"
#include "nav_lut.h"      /* navv6 LUT page: the names come from a:\NOVALUTS.BIN */

/* A help string longer than NAV_HELP_CAP is treated as "no help".  Default 256 keeps the upstream
 * paragraphs (longest one here is 146 bytes, the Interface page's Language row).  Build with -DNAV_HELP_CAP=40 to hold every string of
 * the module inside the 40-byte row budget: the long helps then simply return 0. */
#ifndef NAV_HELP_CAP
#define NAV_HELP_CAP 256
#endif

#define NA(a) ((int)(sizeof (a) / sizeof (a)[0]))

/* ================================================================== value lists */
/* 0: the Interface page (pages.c:226-242).  Page 0 is the page the GX9 already draws. */

/* 2026-12-12: the shipped pack is Chinese (NOVALANG.BIN), so the row keeps ONLY the Chinese
 * entry.  Upstream i18n.c:19-24 offered 20 English names; they are no longer listed.
 * LANG_IDX stays 0; nav_store's 0..19 range is unchanged for old cards, and an out-of-range
 * value is ignored on load (ui_value_set checks the row's choice count). */
static const char *const V_LANG[] = { "Chinese" };

static const char *const V_MSTYLE[] = { "NOVA", "Lumix S9" };                        /* pages.c:219 */
static const char *const V_ONOFF2[] = { "OFF", "ON" };                               /* pages.c:221 */
static const char *const V_THEMES[] = { "Lumix yellow", "Leica red", "Teal", "Mono" }; /* pages.c:216 */

/* 1: Image Quality -- natmenu_table.inc, the "Image Quality" sub-tab of the camera's Photo tab
 * (natmenu_table.inc:738 = name, rows 0..15 at :578-593), plus one NOVA row from pages.c:169. */

/* natmenu_table.inc:71-74, the value list of item "Aspect Ratio" (M:0x00c, :435) */
static const char *const V_ASPECT[] = { "4:3", "3:2", "16:9", "1:1" };

/* natmenu_table.inc:29-33, the value list of item "Quality" (M:0x003, :429).  Upstream also has
 * "3D FINE" and "3D STD." at :34-35 for the GX80's 3D mode; they are left out because a row of
 * this menu holds at most 6 values (see reports/nav-pages.md). */
static const char *const V_QUALITY[] = { "FINE", "STD.", "RAW+FINE", "RAW+STD.", "RAW" };

/* natmenu_table.inc:87-91, item "i.Dynamic" (M:0x019, :442) */
static const char *const V_IDYN[] = { "AUTO", "HIGH", "STANDARD", "LOW", "OFF" };

/* natmenu_table.inc:83-84, item "Long Shtr NR" (M:0x017, :440) */
static const char *const V_LSNR[] = { "ON", "OFF" };

/* pages.c:151 TEXT4 = the values of the NOVA row "Texture (video / live)" (pages.c:169) */
static const char *const V_TEXTURE[] = { "Off", "Low", "Standard", "High" };

/* 2: Exposure -- pages.c:271 is NOVA's own "Exposure" tab; the rows are camera rows. */

/* natmenu_table.inc:115-118, item "Exposure Mode" (M:0x024, :449) */
static const char *const V_EXPMODE[] = { "P", "A", "S", "M" };

/* natmenu_table.inc:68-70, item "Metering Mode" (M:0x00a, :434) */
static const char *const V_METERING[] = { "Multiple", "Center Weighted", "Spot" };

/* natmenu_table.inc:178-180, item "Shutter Type" (M:0x03b, :462) */
static const char *const V_SHUTTER[] = { "AUTO", "MSHTR", "ESHTR" };

/* natmenu_table.inc:208-212, item "Bracket" (M:0x084, :479) */
static const char *const V_BRACKET[] = { "+/-", "F", "FOCUS", "WB", "OFF" };

/* 3: Focus -- pages.c:272 is NOVA's own "Focus" tab.  The rows are the camera's
 * Custom > Focus/Shutter settings (s9place.inc:8 places NOVA items in that sub-tab). */

/* natmenu_table.inc:152-155, item "Focus Mode" (M:0x030, :456) */
static const char *const V_FOCUSMODE[] = { "AFS", "AFF", "AFC", "MF" };

/* natmenu_table.inc:311-314, item "AF/AE Lock" (M:0x0de, :514) */
static const char *const V_AFELOCK[] = { "AE LOCK", "AF LOCK", "AF/AE LOCK", "AF-ON" };

/* natmenu_table.inc:307-308, item "Focus/Release Priority" (M:0x0d7, :512) */
static const char *const V_FSPRIO[] = { "FOCUS", "RELEASE" };

/* natmenu_table.inc:363-365, item "Pinpoint AF Time" (M:0x107, :539) */
static const char *const V_PINPOINT[] = { "LONG", "MID", "SHORT" };

/* ================================================================== navv4 pages 4-5 */
/* Both pages are NOVA's own upstream tabs, not camera natmenu rows: the `page` table at
 * pages.c:269-277 defines them, and their item arrays are plain string literals, so every label and
 * every value below can be cited to the exact line of pages.c.  They are IT_CHOICE / IT_TOGGLE
 * rows upstream; a toggle is represented by pages.c:221's ONOFF2 list, exactly the list the base
 * file already uses for the S9 menu guide line row. */

/* 4: Video -- pages.c:270  static const page pg_video = {"Video", ...}; rows it_video[] at
 * pages.c:185-197.  Value lists are pages.c's own arrays, byte for byte. */

/* pages.c:178  static const char *const VQN[] -- the value list of "Hidden quality" (pages.c:187) */
static const char *const V_VQN[] = {
    "Camera menu", "FHD 60p 200M ALL-I", "FHD 30p 200M ALL-I", "FHD 24p 200M ALL-I",
    "FHD 60p 100M", "FHD 30p 100M", "FHD 24p 100M", "FHD 60p 50M", "FHD 30p 50M"
};

/* pages.c:174  static const char *const BR4K[] -- values of "4K bitrate (experimental)" (:188) */
static const char *const V_BR4K[] = { "Camera (100)", "125 Mbps", "150 Mbps", "200 Mbps" };

/* pages.c:175  static const char *const GATE[] -- values of "Open gate" (pages.c:189) */
static const char *const V_GATE[] = { "Off", "4:3 24p" };

/* pages.c:179  static const char *const C24[] -- values of "4K 24p" (pages.c:190) */
static const char *const V_C24[] = { "Off", "24.00p (crop)", "23.98p full width", "24.00p full width" };

/* 5: Overlays -- pages.c:273  static const page pg_over = {"Overlays", ...}; rows it_over[] at
 * pages.c:201-204.  Again the three value arrays are pages.c's own. */

/* pages.c:198  static const char *const GUIDES[] -- values of "Frame guide" (pages.c:202) */
static const char *const V_GUIDES[] = {
    "Off", "2.39:1", "2:1", "1.85:1", "16:9", "4:3", "1:1", "4:5", "9:16"
};

/* pages.c:199  static const char *const DIM[] -- values of "Outside the frame" (pages.c:203) */
static const char *const V_DIM[] = { "Off", "20%", "40%", "60%", "80%", "Black" };

/* pages.c:200  static const char *const SAFE[] -- values of "Safe area" (pages.c:204) */
static const char *const V_SAFE[] = { "Off", "90% (action)", "80% (title)" };

/* ================================================================== navv5 pages 6-11 */
/* Same two rules as above, plus one new kind of row.

 * 1. Every label and every help string is a byte-for-byte copy of an upstream pages.c item: the
 *    language pack looks a string up by the FNV-1a hash of its English bytes (i18n.c:30), so a
 *    reworded copy silently falls back to English.
 * 2. Upstream's IT_TOGGLE is carried as pages.c:221's ONOFF2 list, the convention the Interface
 *    page already uses for "S9 menu guide line".
 *
 * THE NEW KIND OF ROW: upstream's IT_INT is a STEPPER, not a list -- the item carries min/max/step
 * and menu.c:121/128 prints the number and clamps it.  This model has no stepper (a nav_row is a
 * fixed array of value strings), so a stepper is carried as its step list: every step from min to
 * max, spelled exactly as menu.c:121 spells it (a leading "+" when min < 0 and the value is
 * positive, then the item's unit).  A row holds at most UI_MAX_CHOICES = 20 values (ui.c:98, the
 * size the Language row needs), so where the upstream step would need more than 20 steps the SAME
 * range is walked in the smallest MULTIPLE of the upstream step that fits: both endpoints stay
 * exact and nothing outside the upstream range appears.  Every table below states the upstream
 * range/step and the step used here, so restoring upstream granularity is a one-line edit if
 * ui.c's cap is ever raised. */

/* 6: Looks -- pages.c:269  static const page pg_looks = {"Looks", ...}; rows it_looks[] at
 * pages.c:152-172, in upstream order, minus the rows this menu cannot carry (see R_LOOKS). */

/* pages.c:159 "Strength": IT_INT min 0 max 100 step 10 unit "%" -- 11 steps, upstream granularity */
static const char *const V_PCT_100[] = {
    "0%", "10%", "20%", "30%", "40%", "50%", "60%", "70%", "80%", "90%", "100%"
};

/* pages.c:162-163 "WB warmth" / "WB tint": IT_INT -12..12 step 1 (25 steps) -> step 2: 13 values,
 * -12 and +12 exact, 0 kept */
static const char *const V_WB_12[] = {
    "-12", "-10", "-8", "-6", "-4", "-2", "0", "+2", "+4", "+6", "+8", "+10", "+12"
};

/* 7: Tone tuner -- pages.c:118 pg_tone, rows it_tone[] pages.c:110-116 */

/* pages.c:111-114 "Contrast" / "Shadows" / "Highlights" / "Midtones": IT_INT -50..50 step 5
 * (21 steps) -> step 10: 11 values, -50 and +50 exact */
static const char *const V_TUNE_50[] = {
    "-50", "-40", "-30", "-20", "-10", "0", "+10", "+20", "+30", "+40", "+50"
};

/* pages.c:115-116 "Black level" / "White level": IT_INT 0..30 step 1 unit "%" (31 steps) ->
 * step 2: 16 values, 0% and 30% exact */
static const char *const V_TUNE_LVL[] = {
    "0%", "2%", "4%", "6%", "8%", "10%", "12%", "14%",
    "16%", "18%", "20%", "22%", "24%", "26%", "28%", "30%"
};

/* 8: Colour mixer -- pages.c:137 pg_mix, rows it_mix[] pages.c:135 (the MIX() macro) */

/* pages.c:131 MIX(): IT_INT -100..100 step 5 unit "%" (41 steps) -> step 20: 11 values, exact ends */
static const char *const V_MIX_100[] = {
    "-100%", "-80%", "-60%", "-40%", "-20%", "0%", "+20%", "+40%", "+60%", "+80%", "+100%"
};

/* 11: About -- pages.c:276 pg_about.  pages.c:262  static const char *inf_fw(item *it) { return
 * "1.2 + loader v6"; } -- the one About value that is a literal in the source (the other two rows
 * print a version macro and a shutter counter at run time). */
static const char *const V_FIRMWARE[] = { "1.2 + loader v6" };

/* 9: Hue per colour -- pages.c:134 pg_mixh, rows it_mixh[] pages.c:133 (the HUE() macro) */

/* pages.c:132 HUE(): IT_INT -24..24 step 1 (49 steps) -> step 3: 17 values, exact ends */
static const char *const V_HUE_24[] = {
    "-24", "-21", "-18", "-15", "-12", "-9", "-6", "-3", "0",
    "+3", "+6", "+9", "+12", "+15", "+18", "+21", "+24"
};

/* ================================================================== rows */
/* label = nm_s9_rows[] English label (or the pages.c item label); help = the pages.c help field,
 * 0 where upstream has none -- the camera rows carry only a firmware string id (help_sid in
 * natmenu_table.inc), there is no English help text for them to copy. */
typedef struct {
    const char *label;
    const char *help;
    int n;              /* values */
    int cur;            /* index into v[] the row shows now */
    const char *const *v;
} nav_row;

/* page 1 (navv6): pages.c:226-242, one-for-one with port/gx9/novanav/ui.c:72-90.  The LUT page
 * took index 0 when it moved to the front; this page keeps its content, its order and its status as
 * the owner of the four persistent settings.
 * cur = the real defaults of ui.c:60 (v_lang = 1, v_style = 0, v_guide = 1, v_accent = 0). */
static const nav_row R_IFACE[] = {
    /* pages.c:227 */
    { "Language", "Auto follows the camera's language. Translations come from NOVALANG.BIN on the card; without it NOVA stays in English",
      NA(V_LANG), 0, V_LANG },
    /* pages.c:229 */
    { "Menu style", "Lumix S9: a short MENU press opens one S9-style menu for camera settings and NOVA; holding MENU still opens this NOVA menu",
      NA(V_MSTYLE), 0, V_MSTYLE },
    /* pages.c:230 */
    { "S9 menu guide line", "Soft keys at the bottom of the S9 menu (off = exact S9 row pitch)",
      NA(V_ONOFF2), 1, V_ONOFF2 },
    /* pages.c:233 (upstream help = 0) */
    { "Accent colour", 0, NA(V_THEMES), 0, V_THEMES },
};

/* page 1: NOVA's noise/texture row only.  GX9 trim (2026-12-09): the four camera rows that used
 * to be here -- Aspect Ratio, Picture Quality, i.Dynamic Range, Long Shtr NR -- are all in the
 * camera's own Photo > Image Quality menu, and this model only changes what a row shows (no
 * camera-state writer), so on a GX9 they were pure duplicate weight.  The rows and their value
 * tables stay in git history (and in patches/gx9-nova-menu/) if a GX80 build ever wants them. */
static const nav_row R_IQ[] = {
    { "Texture (video / live)",                            /* pages.c:169 */
      "Not film grain: less noise reduction, more detail, so the sensor's own noise shows (stronger at high ISO). Subtle on the LCD: judge it on the file",
      NA(V_TEXTURE), 0, V_TEXTURE },
};

/* page 2 (was Exposure; GX9 trim 2026-12-09): Exposure Mode, Metering Mode, Shutter Type and
 * Bracketing are all native GX9 camera-menu items; the NOVA copies changed display only, so the
 * whole page is dropped on a GX9.  The row table is in git history / patches/gx9-nova-menu/. */

/* page 3 (was Focus; GX9 trim 2026-12-09): Focus Mode, AF/AE Lock, Focus/Shutter Priority and
 * Pinpoint AF Setting are native GX9 camera-menu items, same reasoning as page 2. */

/* page 4: NOVA's Video tab (pages.c:270), rows in upstream order.  Touches no camera state: this
 * model is the menu, not the feature -- selecting a value only changes what the row shows until a
 * camera-state writer is wired (same rule as pages 1..3). */
static const nav_row R_VIDEO[] = {
    { "Remove 29:59 limit", 0, NA(V_ONOFF2), 0, V_ONOFF2 },        /* pages.c:186 (toggle; values :221) */
    { "Hidden quality", 0, NA(V_VQN), 0, V_VQN },                  /* pages.c:187; values pages.c:178 */
    { "4K bitrate (experimental)", 0, NA(V_BR4K), 0, V_BR4K },     /* pages.c:188; values pages.c:174 */
    { "Open gate", 0, NA(V_GATE), 0, V_GATE },                     /* pages.c:189; values pages.c:175 */
    { "4K 24p", 0, NA(V_C24), 0, V_C24 },                          /* pages.c:190; values pages.c:179 */
    { "Ultraviolet", 0, NA(V_ONOFF2), 0, V_ONOFF2 },               /* pages.c:191 (toggle; values :221) */
    { "Synchro Scan", 0, NA(V_ONOFF2), 0, V_ONOFF2 },              /* pages.c:193 (toggle; values :221) */
    { "Auto level control off", 0, NA(V_ONOFF2), 0, V_ONOFF2 },    /* pages.c:196 (toggle; values :221) */
};

/* page 3: NOVA's Overlays tab (pages.c:273), rows in upstream order.  GX9 trim (2026-12-09):
 * Frame guide is dropped -- the GX9's own menu already has the guide-line item, so the NOVA copy
 * was duplicate weight.  The two video-monitoring aids that the GX9 does not have stay. */
static const nav_row R_OVER[] = {
    { "Outside the frame", 0, NA(V_DIM), 0, V_DIM },               /* pages.c:203; values pages.c:199 */
    { "Safe area", 0, NA(V_SAFE), 0, V_SAFE },                     /* pages.c:204; values pages.c:200 */
};

/* page 6: NOVA's Looks tab (pages.c:269), rows in upstream order.  it_looks[] has 21 entries
 * (pages.c:152-172); this page carries the 8 that a row of this menu can express:
 *   not rows       : "Photo Styles" (:153), "Looks" (:156), "Grain and texture" (:166),
 *                    "Options" (:170) are IT_HEADER grouping labels, not settings;
 *   not carriable  : "Look" (:157) and "Live LUT" (:158) are IT_SUB browsers over the card's
 *                    GXL / NOVALUTS libraries -- there is no library and no sub-page here;
 *   not carriable  : "Film variant" (:160) has no value list of its own -- its values are the
 *                    scan names of the film LUT collection at run time (inf_variant, pages.c:143),
 *                    so there is no upstream string to copy.  It is the ninth carriable row and
 *                    does not fit UI_MAX_ROWS = 8 (ui.c:97) either.
 * GX9 trim (2026-12-09): :154 and :155 are native GX9 Photo Style values, so they are not
 * carried at all.  The 6 rows that remain are upstream's order: :159, :161, :162, :163, :171, :172. */
static const nav_row R_LOOKS[] = {
    /* GX9 trim (2026-12-09): the two Photo Style toggles that used to open this page --
     * "Cinelike D / V in Photo Style" (pages.c:154) and "L.Monochrome D in Photo Style"
     * (pages.c:155) -- are native GX9 Photo Style values already (GX9 menu model 2.0 exports
     * menu_item_id_ph_sty_cinelike_d / _v / lm_d), so the NOVA unlocks were duplicate weight. */
    /* pages.c:159 (IT_INT 0..100 step 10 "%") */
    { "Strength",
      "Film: blends its 3D LUT toward neutral (0) / full film (100). Other looks: camera curve to look",
      NA(V_PCT_100), 0, V_PCT_100 },
    /* pages.c:161 (toggle) */
    { "Film WB",
      "Apply each film's characteristic white balance shift (warmth / tint) before the LUT so Auto WB does not cancel it",
      NA(V_ONOFF2), 0, V_ONOFF2 },
    /* pages.c:162 (IT_INT -12..12 step 1) */
    { "WB warmth",
      "Amber (+) or blue (-) white balance shift before the film LUT. Peek (DISP.) to tune live",
      NA(V_WB_12), 0, V_WB_12 },
    /* pages.c:163 (IT_INT -12..12 step 1) */
    { "WB tint",
      "Green (+) or magenta (-) white balance shift before the film LUT", NA(V_WB_12), 0, V_WB_12 },
    /* pages.c:171 (toggle) */
    { "Look colour", "Also apply the look's colour response, not only its tone",
      NA(V_ONOFF2), 0, V_ONOFF2 },
    /* pages.c:172 (toggle) */
    { "Apply instantly", "Write tone and saturation into every frame (image-engine hook)",
      NA(V_ONOFF2), 0, V_ONOFF2 },
};

/* page 7: NOVA's "Tone tuner" sub-page (pages.c:118 pg_tone), rows it_tone[] pages.c:110-116, in
 * upstream order.  Upstream opens it from Looks > "Tone tuner" (pages.c:164); this menu is flat, so
 * it is a tab of its own right after Looks.  Every row is an upstream IT_INT stepper -- the value
 * tables above say which range/step each one carries. */
static const nav_row R_TONE[] = {
    { "Contrast", "S-curve around middle grey", NA(V_TUNE_50), 0, V_TUNE_50 },            /* :111 */
    { "Shadows", "Open or deepen the dark tones", NA(V_TUNE_50), 0, V_TUNE_50 },          /* :112 */
    { "Highlights", "Brighten or hold back the bright tones",                            /* :113 */
      NA(V_TUNE_50), 0, V_TUNE_50 },
    { "Midtones", "Overall brightness without moving black or white",                    /* :114 */
      NA(V_TUNE_50), 0, V_TUNE_50 },
    { "Black level", "Raise the darkest output (matte look, video pedestal)",            /* :115 */
      NA(V_TUNE_LVL), 0, V_TUNE_LVL },
    { "White level", "Lower the brightest output", NA(V_TUNE_LVL), 0, V_TUNE_LVL },      /* :116 */
};

/* page 8: NOVA's "Colour mixer" sub-page (pages.c:137 pg_mix), rows it_mix[] pages.c:135, in
 * upstream order.  it_mix[] has a ninth entry, the IT_SUB row "Hue per colour" (pages.c:136) that
 * opens pg_mixh; a sub-page is not a row here and that page is page 9.  Upstream gives four of the
 * eight bands no help text (Yellows, Cyans, Violets, Magentas = 0 in the MIX() calls), so those
 * rows carry none -- nav_page_row_help() returns 0 and the card draws no paragraph, as upstream. */
static const nav_row R_MIX[] = {
    { "Reds", "Saturation of this colour band only", NA(V_MIX_100), 0, V_MIX_100 },
    { "Oranges / skin", "Skin tones live here", NA(V_MIX_100), 0, V_MIX_100 },
    { "Yellows", 0, NA(V_MIX_100), 0, V_MIX_100 },
    { "Greens", "Foliage", NA(V_MIX_100), 0, V_MIX_100 },
    { "Cyans", 0, NA(V_MIX_100), 0, V_MIX_100 },
    { "Blues", "Skies", NA(V_MIX_100), 0, V_MIX_100 },
    { "Violets", 0, NA(V_MIX_100), 0, V_MIX_100 },
    { "Magentas", 0, NA(V_MIX_100), 0, V_MIX_100 },
};

/* page 9: NOVA's "Hue per colour" sub-page (pages.c:134 pg_mixh), rows it_mixh[] pages.c:133, in
 * upstream order.  All eight rows are the same HUE() row shape (pages.c:132): the same help string,
 * the same range, so they share one value table -- the row index, not the table, names the band. */
static const nav_row R_HUE[] = {
    { "Reds", "Rotates this colour band (units to be calibrated)", NA(V_HUE_24), 0, V_HUE_24 },
    { "Oranges / skin", "Rotates this colour band (units to be calibrated)", NA(V_HUE_24), 0, V_HUE_24 },
    { "Yellows", "Rotates this colour band (units to be calibrated)", NA(V_HUE_24), 0, V_HUE_24 },
    { "Greens", "Rotates this colour band (units to be calibrated)", NA(V_HUE_24), 0, V_HUE_24 },
    { "Cyans", "Rotates this colour band (units to be calibrated)", NA(V_HUE_24), 0, V_HUE_24 },
    { "Blues", "Rotates this colour band (units to be calibrated)", NA(V_HUE_24), 0, V_HUE_24 },
    { "Violets", "Rotates this colour band (units to be calibrated)", NA(V_HUE_24), 0, V_HUE_24 },
    { "Magentas", "Rotates this colour band (units to be calibrated)", NA(V_HUE_24), 0, V_HUE_24 },
};

/* page 10: NOVA's Tools tab (pages.c:275 pg_tools), rows it_tools[] pages.c:251-260.  Only the two
 * IT_TOGGLE rows have a value list; the other four are not carriable in this model:
 *   :253 "Screenshot"        -- IT_ACTION, and only in a NOVA_TEST build (#ifdef NOVA_TEST);
 *   :255 "NOVA settings"     -- IT_INFO, its text is feat_cfg_state() at run time;
 *   :256 "Reset NOVA settings"-- IT_ACTION (a command, no value);
 *   :259 "Save / restore camera settings" -- IT_SUB (g9menu.c's camera-settings sub-page).
 * They are listed with their upstream lines in the navv5 page report (workspace
 * out-subagent-B-pages.md), so nothing is lost. */
static const nav_row R_TOOLS[] = {
    /* pages.c:257 */
    { "USB webcam", "Streams the camera picture over USB to the GX80 Webcam app on the PC",
      NA(V_ONOFF2), 0, V_ONOFF2 },
    /* pages.c:258 */
    { "Webcam: camera HUD (experimental)",
      "Adds the camera's HDMI on-screen info to the webcam picture. Experimental: may stop the stream after some seconds. Without HUD is the stable mode",
      NA(V_ONOFF2), 0, V_ONOFF2 },
};

/* page 11: NOVA's About tab (pages.c:276 pg_about), rows it_about[] pages.c:264-267.  All three are
 * IT_INFO with a run-time string (inf_shots / inf_fw / inf_ver, pages.c:261-263): the only one
 * whose text exists in the source is "Firmware" -> "1.2 + loader v6" (pages.c:262 inf_fw, the row
 * itself at pages.c:266), so that is the only row carried.  A one-value row is legal here: ui.c
 * builds it, nav_edit_step() ignores a row with n <= 1 (navanav.c:685) and the card lists its
 * single entry. */
static const nav_row R_ABOUT[] = {
    { "Firmware", 0, 1, 0, V_FIRMWARE },     /* pages.c:266; value = pages.c:262 inf_fw() */
};


/* ================================================================== navv6 page 0: LUT */
/* The row's value list cannot be a static array: the names live in a:\NOVALUTS.BIN and the card
 * is read at run time.  lut_values() therefore fills a pointer table once (Off first, then the
 * records in file order) and returns it; nav_page_row_choices()/nav_page_row_value() below hand
 * those pointers to ui.c, which copies them into its own ui_choices[][] like any other row.
 *
 * The list is rebuilt when the record count changes, so inserting a card with a different pack does
 * not leave a stale tail behind.  NAV_LUT_MAX (32) is above UI_MAX_CHOICES (20): a pack with more
 * than 19 records shows "Off" + the first 19, which is the same clamp ui.c applies anyway. */
#define LUT_CHOICES_MAX (NAV_LUT_MAX + 1)

static const char *lut_v[LUT_CHOICES_MAX];
static int lut_v_n = -1;                     /* -1 = not built yet, else the count it was built for */
static unsigned lut_v_gen = 0xFFFFFFFFu;     /* 2026-12-13: pack generation the list was built for */

static const char *const *lut_values(int *n)
{
    int cnt = nav_lut_count();
    unsigned gen = nav_lut_gen();
    int i;
    /* Rebuild on a same-count pack swap too: the names, not just the count, come from the card. */
    if (lut_v_n != cnt || lut_v_gen != gen) {
        if (cnt == 0) {
            /* No pack: keep the row selectable with one explicit value so the page explains itself
             * instead of showing an empty list. */
            lut_v[0] = "No NOVALUTS.BIN";
            lut_v_n = 0;
            lut_v_gen = gen;
            *n = 1;
            return lut_v;
        }
        lut_v[0] = "Off";
        for (i = 0; i < cnt && i < NAV_LUT_MAX; i++) lut_v[1 + i] = nav_lut_name(i);
        lut_v_n = cnt;
        lut_v_gen = gen;
    }
    *n = (cnt == 0) ? 1 : (cnt + 1);
    return lut_v;
}

/* page 0: NOVA's own LUT row.  The label and the help are this menu's own wording -- there is no
 * upstream string to copy, because the applier (nav_lut_apply) is a NOVA feature, not a camera one.
 * Moved to the front by navv6 (2026-12-13): it is the first page of the rail and the page the menu
 * opens on; the Interface page is page 1 (NAV_IFACE_PAGE in ui.c / navanav.c). */
static const char *const V_STRENGTH[] = {
    "0%", "10%", "20%", "30%", "40%", "50%", "60%", "70%", "80%", "90%", "100%"
};
static const nav_row R_LUT[] = {
    { "Live LUT",
      "3D LUT in the camera's own colour stage; SET applies it live",
      0, 0, 0 },                             /* n / v are filled by lut_values() */
    { "LUT strength",
      "Blend the card LUT toward neutral: 0% = no look, 100% = the card table",
      NA(V_STRENGTH), 10, V_STRENGTH },
};

/* ================================================================== pages */
typedef struct {
    const char *title;
    int n;
    const nav_row *rows;
    const int *subs;        /* non-0: this page is a GROUP of sub-pages (index 12 only) */
    int nsub;
} nav_page_t;

/* navv7 (2026-12-13): the "Colour" group.  The five colour/monitoring pages keep their indices and
 * their data exactly as they were; the group only changes where the L1 rail shows them.  A group
 * page has no rows of its own: ui.c draws the sub-page titles in L2 and the selected sub-page's
 * rows in the list (third level). */
static const int COLOUR_SUBS[] = { 4, 5, 6, 7, 8 };   /* Overlays, Looks, Tone, Mix, Hue */

static const nav_page_t PAGES[] = {
    /* navv6 (2026-12-13): NOVA's LUT page, moved to the front -- it is the feature this build
     * exists for, so the menu opens on it and it is the first entry of the L1 rail. */
    { "LUT", NA(R_LUT), R_LUT, 0, 0 },
    /* pages.c:274  pg_disp = {"Interface", ...} */
    { "Interface", NA(R_IFACE), R_IFACE, 0, 0 },
    /* natmenu_table.inc:738 {"Image Quality", 0, 16}: the camera's Photo > Image Quality sub-tab */
    { "Image Quality", NA(R_IQ), R_IQ, 0, 0 },
    /* navv4: pages.c:270  pg_video = {"Video", ...} */
    { "Video", NA(R_VIDEO), R_VIDEO, 0, 0 },
    /* navv4: pages.c:273  pg_over = {"Overlays", ...} */
    { "Overlays", NA(R_OVER), R_OVER, 0, 0 },
    /* navv5: pages.c:269  pg_looks = {"Looks", ...} */
    { "Looks", NA(R_LOOKS), R_LOOKS, 0, 0 },
    /* navv5: pages.c:118  pg_tone = {"Tone tuner", ...} (upstream: Looks > "Tone tuner") */
    { "Tone tuner", NA(R_TONE), R_TONE, 0, 0 },
    /* navv5: pages.c:137  pg_mix = {"Colour mixer", ...} (upstream: Looks > "Colour mixer") */
    { "Colour mixer", NA(R_MIX), R_MIX, 0, 0 },
    /* navv5: pages.c:134  pg_mixh = {"Hue per colour", ...} (upstream: Colour mixer > that row) */
    { "Hue per colour", NA(R_HUE), R_HUE, 0, 0 },
    /* navv5: pages.c:275  pg_tools = {"Tools", ...} */
    { "Tools", NA(R_TOOLS), R_TOOLS, 0, 0 },
    /* navv5: pages.c:276  pg_about = {"About", ...} */
    { "About", NA(R_ABOUT), R_ABOUT, 0, 0 },
    /* navv7: the Colour group (12th entry, index 11).  "Colour" is an exact en.txt line (line
     * 1410); zh.txt carries 色彩调节 for it.  The rail shows this one entry instead of 4..8. */
    { "Colour", 0, 0, COLOUR_SUBS, NA(COLOUR_SUBS) },
};

/* navv7: the L1 rail.  A group is one entry at its group page's index; its children are reachable
 * only through it.  Order: LUT / Interface / Image Quality / Video / Colour / Tools / About. */
static const int L1_ORDER[] = { 0, 1, 2, 3, 11, 9, 10 };

/* same order as PAGES[]; test_nav_pages.c checks that rows match */
static const nav_page_info INFO[] = {
    { "LUT", 2 }, { "Interface", 4 }, { "Image Quality", 1 }, { "Video", 8 }, { "Overlays", 2 },
    /* navv5 pages, GX9-trimmed: Looks 8->6 (the two Photo Style toggles are native GX9) */
    { "Looks", 6 }, { "Tone tuner", 6 }, { "Colour mixer", 8 }, { "Hue per colour", 8 },
    { "Tools", 2 }, { "About", 1 },
    /* navv7: the group has no rows of its own */
    { "Colour", 0 },
};

#define NPAGES ((int)(sizeof PAGES / sizeof PAGES[0]))
#define NL1    ((int)(sizeof L1_ORDER / sizeof L1_ORDER[0]))

/* ================================================================== navv8 row groups
 * The ordinary page's real second level (see nav_pages_v4.h).  A group is a named index list over
 * the page's rows -- contiguous where the upstream order allows, skipping where it does not
 * (Video's "Recording" is rows 0/4/7).  Group titles are translated through the language pack
 * like every other string, so they are English keys with zh.txt entries.
 *
 * Only the pages an L1 entry actually shows need groups: the Colour group's children (pages 4..8)
 * get their second level from the group's own L2 rail (the sub-page titles) and draw their rows
 * flat, so their group tables are empty. */
typedef struct {
    const char *title;
    const unsigned char *rows;
    int n;
} nav_group_t;

/* LUT (2): one group -- two rows and two L2 labels that mirror the row labels would rebuild the
 * fake level this removes. */
static const unsigned char GRP_LUT[]   = { 0, 1 };
/* Interface (4): the language/style pair and the display pair. */
static const unsigned char GRP_IF0[]   = { 0, 1 };
static const unsigned char GRP_IF1[]   = { 2, 3 };
/* Image Quality (1): one row, one group. */
static const unsigned char GRP_IQ[]    = { 0 };
/* Video (8): recording limits & format, quality/bitrate, sensor scan, one effect. */
static const unsigned char GRP_REC[]   = { 0, 4, 7 };
static const unsigned char GRP_QUAL[]  = { 1, 2 };
static const unsigned char GRP_SENS[]  = { 3, 6 };
static const unsigned char GRP_FX[]    = { 5 };
/* Tools (2) and About (1): one group each. */
static const unsigned char GRP_TOOLS[] = { 0, 1 };
static const unsigned char GRP_ABOUT[] = { 0 };

static const nav_group_t GROUPS[][NAV_MAX_GROUPS] = {
    /* 0 LUT         */ { { "General",         GRP_LUT,   2 } },
    /* 1 Interface   */ { { "Language & menu", GRP_IF0,   2 }, { "Display", GRP_IF1, 2 } },
    /* 2 Image Quality */ { { "General",       GRP_IQ,    1 } },
    /* 3 Video       */ { { "Recording",       GRP_REC,   3 }, { "Quality", GRP_QUAL, 2 },
                          { "Sensor",         GRP_SENS,  2 }, { "Effects", GRP_FX,   1 } },
    /* 4 Overlays    */ { { 0, 0, 0 } },   /* Colour child: rows draw flat */
    /* 5 Looks       */ { { 0, 0, 0 } },
    /* 6 Tone tuner  */ { { 0, 0, 0 } },
    /* 7 Colour mixer */ { { 0, 0, 0 } },
    /* 8 Hue per colour */ { { 0, 0, 0 } },
    /* 9 Tools       */ { { "Webcam",         GRP_TOOLS, 2 } },
    /* 10 About      */ { { "Info",           GRP_ABOUT, 1 } },
    /* 11 Colour     */ { { 0, 0, 0 } },   /* group page: L2 is the sub-page rail */
};

static const unsigned char GROUP_COUNT[NPAGES] = { 1, 2, 1, 4, 0, 0, 0, 0, 0, 1, 1, 0 };

/* ================================================================== accessors */
/* navv7: the L1 rail has its own index space.  nav_page_count() is the rail's length; the pages
 * themselves are still addressed by their data index (0..11), so every row accessor is unchanged. */
int nav_page_count(void) { return NL1; }

int nav_page_l1(int pos)
{
    return (pos >= 0 && pos < NL1) ? L1_ORDER[pos] : -1;
}

int nav_page_l1_pos(int page)
{
    int i;
    for (i = 0; i < NL1; i++) if (L1_ORDER[i] == page) return i;
    return -1;
}

int nav_page_subs(int page)
{
    const nav_page_t *pg = (page >= 0 && page < NPAGES) ? &PAGES[page] : 0;
    return pg ? pg->nsub : 0;
}

int nav_page_sub_page(int page, int sub)
{
    const nav_page_t *pg = (page >= 0 && page < NPAGES) ? &PAGES[page] : 0;
    return (pg && pg->subs && sub >= 0 && sub < pg->nsub) ? pg->subs[sub] : -1;
}

static const nav_page_t *page_at(int p) { return (p >= 0 && p < NPAGES) ? &PAGES[p] : 0; }
static const nav_row *row_at(int p, int r)
{
    const nav_page_t *pg = page_at(p);
    return (pg && r >= 0 && r < pg->n) ? &pg->rows[r] : 0;
}

const char *nav_page_title(int page)
{
    const nav_page_t *pg = page_at(page);
    return pg ? pg->title : 0;
}

int nav_page_rows(int page)
{
    const nav_page_t *pg = page_at(page);
    return pg ? pg->n : 0;
}

const char *nav_page_row_label(int page, int row)
{
    const nav_row *rw = row_at(page, row);
    return rw ? rw->label : 0;
}

int nav_page_row_choices(int page, int row)
{
    const nav_row *rw = row_at(page, row);
    if (rw && rw == &R_LUT[0]) { int n = 0; (void)lut_values(&n); return n; }   /* navv6: run time */
    return rw ? rw->n : 0;
}

const char *nav_page_row_value(int page, int row, int idx)
{
    const nav_row *rw = row_at(page, row);
    if (rw && rw == &R_LUT[0]) {                        /* navv6: the list is built at run time */
        int n = 0;
        const char *const *v = lut_values(&n);
        return (idx >= 0 && idx < n) ? v[idx] : 0;
    }
    return (rw && idx >= 0 && idx < rw->n) ? rw->v[idx] : 0;
}

static int slen(const char *s)                  /* local: this file also has to compile freestanding */
{
    int n = 0;
    if (!s) return 0;
    while (s[n]) n++;
    return n;
}

const char *nav_page_row_help(int page, int row)
{
    const nav_row *rw = row_at(page, row);
    if (!rw || !rw->help) return 0;
    return (slen(rw->help) <= NAV_HELP_CAP) ? rw->help : 0;
}

/* ---- additive helpers ---- */
const nav_page_info *nav_page_get(int page)
{
    return (page >= 0 && page < NPAGES) ? &INFO[page] : 0;
}

int nav_page_row_current(int page, int row)
{
    const nav_row *rw = row_at(page, row);
    return rw ? rw->cur : -1;
}

const char *nav_page_row_current_value(int page, int row)
{
    const nav_row *rw = row_at(page, row);
    return (rw && rw->cur >= 0 && rw->cur < rw->n) ? rw->v[rw->cur] : 0;
}

int nav_page_value_index(int page, int row, const char *value)
{
    const nav_row *rw = row_at(page, row);
    int i;
    if (!rw || !value) return -1;
    for (i = 0; i < rw->n; i++) {
        const char *a = rw->v[i], *b = value;
        while (*a && *a == *b) { a++; b++; }
        if (*a == 0 && *b == 0) return i;
    }
    return -1;
}

/* ---- navv8 row groups ---- */
int nav_page_groups(int page)
{
    return (page >= 0 && page < NPAGES) ? (int)GROUP_COUNT[page] : 0;
}

const char *nav_page_group_title(int page, int g)
{
    if (page < 0 || page >= NPAGES || g < 0 || g >= (int)GROUP_COUNT[page]) return 0;
    return GROUPS[page][g].title;
}

int nav_page_group_rows(int page, int g)
{
    if (page < 0 || page >= NPAGES || g < 0 || g >= (int)GROUP_COUNT[page]) return 0;
    return GROUPS[page][g].n;
}

int nav_page_group_row(int page, int g, int i)
{
    if (page < 0 || page >= NPAGES || g < 0 || g >= (int)GROUP_COUNT[page]) return -1;
    if (i < 0 || i >= GROUPS[page][g].n) return -1;
    return (int)GROUPS[page][g].rows[i];
}

int nav_page_group_of(int page, int row)
{
    int g, i, n;
    if (page < 0 || page >= NPAGES) return -1;
    n = (int)GROUP_COUNT[page];
    for (g = 0; g < n; g++) {
        for (i = 0; i < GROUPS[page][g].n; i++)
            if ((int)GROUPS[page][g].rows[i] == row) return g;
    }
    return -1;
}
