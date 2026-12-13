/* ui.c -- the NOVA menu page, driven by the navv4 page model (6 pages), with a live accent colour.
 *
 * WHAT THIS IS (and what it is not)
 *   navv2's "one page" closure (menu.h's real `page`/`item` structures drawn by a ~230-line
 *   transcription of menu.c's draw_page()/prow()/preview_item() against the unchanged gfx.c API),
 *   plus two changes, both driven by data:
 *
 *   1. THE PAGE MODEL IS navv4/nav_pages_v4.c (navlib/nav_pages.c + pages 4 Video and 5 Overlays).
 *      navv6 (2026-12-13) puts the LUT page first (page 0, the page the menu opens on), so the
 *      Interface page is now page 1: it is the page that already runs on the GX9, and it still
 *      owns the four persistent settings.  Page 2 is Image Quality, page 3 Video, page 4 Overlays,
 *      then Looks / Tone tuner / Colour mixer / Hue per colour / Tools / About (pages 5..10).
 *      Every label, value list, value and help text is fetched through nav_page_*() at page-build
 *      time, so nav_pages_v4.c is the single source of the menu's content -- ui.c keeps no copy of
 *      it.  The Interface page's icons are the one field the data model does not carry:
 *      pages.c:227-233 defines them, so they are the four constants below, indexed by row.
 *
 *   2. THE ACCENT IS A SETTING (navv3 B).  Up to navv2 U_ACCENT was one written-down colour and the
 *      "Accent colour" row only changed the word it displayed.  Now the row picks one of the four
 *      accents pages.c:254-255 already defines (`theme_changed()`: acc[]/acct[]), so changing the
 *      row really recolours the page: the selected row's rail, its value and chevron, the card's
 *      icon and the card's highlighted list entry.  Nothing moves: same layout, same fonts, same
 *      glyphs.  acct[] is not linked because this page never prints on an accent fill -- see
 *      reports/navv3.md "what is not carried over".
 *
 * WHERE EVERY NUMBER COMES FROM (paths under repo/developer/src/)
 *   page model   menu.h:8-24 (`item`, `page`), used exactly as pages.c:69-78/269-277 does
 *   page data    port/gx9/navv4/nav_pages_v4.c (6 pages / 28 rows / 121 values = navlib/nav_pages.c
 *                + pages 4 Video and 5 Overlays), itself cited line by line to pages.c:185-204,
 *                pages.c:270,273 and natmenu_table.inc
 *   layout       menu.c:28-40 (P_X 12, P_W 468, LIST_Y TOP_HIT+2 = 86, ROW_H 86, PV_X 492,
 *                PV_Y LIST_Y, PV_W 216, PV_H list_bot 438 - LIST_Y = 352), menu.c:917-965 (rows),
 *                menu.c:921-948 (preview card), ui.c:99-110 (hint row)
 *   scrolling    menu.c:77-79/138-150 (`list_t`: a window of visible rows, `list_show()` keeps the
 *                selection inside it) and menu.c:958-968 (draw_list_rows clips to that window).
 *                The GX9 page shows 4 rows; page 1 has 5, so the model scrolls instead of shrinking
 *                a row or drawing one under the key hints.
 *   colours      menu.c:17-18 theme T = {bg, rail, row, row_sel, text, dim, accent, accent_text,
 *                warn, ok, line}; accent comes from pages.c:254-255, the other tokens are constants
 *                here because this page never restyles them.
 *   text         gfx.c:157-226 (4-bit RLE glyphs, kerning, baseline API), fonts from assets.c
 *
 * CONTENT: whatever nav_pages.c says.  Page 0's values are LIVE state (v_lang..v_accent), exactly as
 * before: navanav's SET/EDIT mode writes them and nav_store persists them.  Pages 1..3 keep their
 * own value slots, seeded from nav_page_row_current(), in .bss.
 */
#include "menu.h"
#include "i18n.h"           /* tr(): upstream ui_wrap() translates before wrapping (ui.c:165) */
#include "nav_pages_v4.h"   /* navv4: the page model (6 pages / 28 rows / 121 values)            */
#include "ui.h"             /* navv3: this file's own contract, so the compiler checks it       */

/* ---- Luminol-style theme (2026-12-13): pure black + amber focus, Panasonic-style rails ----
 * The page is the full 864x480 panel: gfx_wide.c compiles the upstream renderer at 864 and
 * navanav.c uses SCR_W = 864 for the band buffer, present and hash. */
#define U_BG       RGB(0, 0, 0)         /* pure black */
#define U_RAIL     RGB(20, 20, 20)      /* #141414 */
#define U_ROW      RGB(20, 20, 20)      /* #141414 */
#define U_ROW_SEL  RGB(31, 31, 31)      /* #1F1F1F */
#define U_TEXT     RGB(255, 255, 255)
#define U_DIM      RGB(160, 160, 160)   /* #A0A0A0 */
#define U_LINE     RGB(56, 56, 56)      /* #383838 */
#define U_LINE_STRONG RGB(98, 98, 98)   /* #626262 */
#define U_ZEBRA    RGB(22, 22, 22)      /* #161616 */
#define U_DARK     RGB(25, 25, 25)      /* #191919, text/bar on the amber row */
#define U_TRACK    RGB(32, 32, 32)      /* #202020 */
#define U_THUMB    RGB(138, 138, 138)   /* #8A8A8A */
#define U_OK       RGB(0, 216, 114)     /* #00D872, config LED */

/* ---- navv3 B: the accent is a TABLE, not a constant.  pages.c:254-255 theme_changed() ----
 *   static const u32 acc[]  = { RGB(255,196,0), RGB(226,36,44), RGB(40,200,190), RGB(236,236,240) };
 *   static const u32 acct[] = { RGB(20,16,0), RGB(255,255,255), RGB(0,24,22), RGB(16,16,18) };
 * acc[] is copied verbatim and indexed by the Accent colour row's value (4 values -> 4 colours, the
 * same four names the row lists: Lumix yellow / Leica red / Teal / Mono).  The Luminol layout uses
 * it for the focused row, the header slash and the L1 tab, so the Accent row still recolours the
 * page. */
static const u32 ACC_RGB[4] = {
    RGB(255, 196, 0),       /* 0 Lumix yellow */
    RGB(226, 36, 44),       /* 1 Leica red    */
    RGB(40, 200, 190),      /* 2 Teal         */
    RGB(236, 236, 240),     /* 3 Mono         */
};
#define ACCENT_ROW 3            /* Interface page row 3 = "Accent colour" (pages.c:233) */
#define IFACE_PAGE 1            /* navv6: the Interface page is page 1; page 0 is LUT */

/* ---- Luminol-style layout: the full 864x480 panel (gfx_wide.c compiles the renderer at 864) ---- */
#define UI_W      864
#define HDR_H     60
#define L1_W      180          /* expanded page rail; the list focus collapses it to 40 px */
#define L1_COLLAPSED 40
#define L2_W      200          /* row rail: wide enough for the longest Chinese row label      */
#define LIST_PAD  10
#define LIST_Y    70
#define ROW_H     52
#define VIS_ROWS  7
#define HINTS_BASE 458

#define PAGE_CLOCK "21:07"              /* ui.c:69 would read p_state_text(5); not ported */

/* novanav: SEL is runtime state now (novahold froze the screenshot at 0).  Upstream keeps the same
 * field per page (menu.c:72 `frame.sel`) and its pages read it live; this is that field.
 * navv8: SEL is a DATA ROW of the current page (never a window index) -- rows inside an L2 group
 * may skip indices, so every step goes through ui_row_neighbor(). */
int ui_nav_sel;                          /* .bss: current row on the CURRENT page */
static int ui_dirty_flag;                /* navv8: 1 = persistent settings have an unsaved change */
static int ui_edit_flag;                 /* navv9: 1 = the LUT value is in edit (B) state */
#define SEL ui_nav_sel

/* ---- the page-model state (navv3 A, navv4: 6 pages) ---------------------------------------------
 * THE INTERFACE PAGE's four values are the same non-static ints navv2 exposed: navanav's EDIT mode
 * writes them, nav_store persists them, check_navv4.py reads their .data defaults.  The other pages
 * get their own slots, seeded from nav_page_row_current() so the model, not this file, owns the
 * start value.  ui_page is a word in .bss on purpose: the test reads the LIVE page straight out of
 * RAM. */
#define UI_MAX_ROWS    8                /* page 4 Video is the longest page: 8 rows (navv4)  */
#define UI_MAX_CHOICES 20               /* the Language row: 20 values (i18n.c:24-33)       */

int ui_page;                             /* .bss: live DATA page (0 = LUT, ... 11 = Colour group) */
int ui_sub;                              /* .bss: navv8: the L2 bucket (sub-page or row group)   */
static int ui_first;                     /* .bss: first bucket row of the visible window (scroll) */
static int ui_l1_first;                  /* .bss: first L1 position of the rail's 7-row window */
static int ui_sel_mem[NAV_MAX_PAGES];    /* .bss: each page remembers where the selection was */
static int ui_sub_mem[NAV_MAX_PAGES];    /* .bss: each page remembers its L2 bucket            */
static int ui_grp_sel[NAV_MAX_PAGES][NAV_MAX_GROUPS]; /* .bss: each row group remembers its row */
static int ui_val_other[NAV_MAX_PAGES][UI_MAX_ROWS];
static int ui_ready;                     /* .bss: page_build() has run for ui_page          */

int v_lang = 0, v_style = 0, v_guide = 1, v_accent = 0;   /* Interface page: Chinese, NOVA, ON */

static item ui_items[UI_MAX_ROWS];                       /* .bss: the current page, built      */
static const char *ui_choices[UI_MAX_ROWS][UI_MAX_CHOICES];
static page PG;                                          /* .bss: title/items/n of the page    */

/* the Interface page's row icons: pages.c:227-233.  nav_pages.c is data only, so the one page whose
 * icons upstream defines keeps them here; every other page (the LUT page included) has no upstream
 * icon and draws none. */
static const i16 IFACE_ICON[4] = { IC_APPS, IC_APPS, IC_INFO, IC_PALETTE };

/* ===========================================================================
 * the page model: nav_pages.c -> the `item` array the renderer already understands
 * ========================================================================= */
static int *value_slot(int p, int r)
{
    if (p == IFACE_PAGE) {                          /* the four navv2 values, unchanged */
        if (r == 0) return &v_lang;
        if (r == 1) return &v_style;
        if (r == 2) return &v_guide;
        if (r == 3) return &v_accent;
    }
    if (p < 0 || p >= NAV_MAX_PAGES || r < 0 || r >= UI_MAX_ROWS) return 0;
    return &ui_val_other[p][r];
}

static void model_init(void)
{
    int p, r;
    for (p = 0; p < NAV_MAX_PAGES; p++)
        for (r = 0; r < UI_MAX_ROWS; r++)
            ui_val_other[p][r] = nav_page_row_current(p, r);
}

/* navv7: the page whose rows are on screen.  For an ordinary page that is the page itself; for a
 * group it is the selected sub-page.  All row-level drawing and value access goes through this, so
 * the group is a rail-level grouping only -- the child pages keep their data indices and slots. */
static int disp_page(void)
{
    int subs = nav_page_subs(ui_page);
    return (subs > 0) ? nav_page_sub_page(ui_page, ui_sub) : ui_page;
}

/* ---- navv8: the L2 bucket (which rows the list shows) ------------------------------------------
 * On a group page the bucket is the selected sub-page's rows (flat); on an ordinary page it is the
 * selected row group's rows.  bucket_row()/bucket_pos() map between window positions and DATA rows
 * -- the only place that knows a group's rows may skip indices. */
static int bucket_n(void)
{
    int subs = nav_page_subs(ui_page), g;
    if (subs > 0) return nav_page_rows(disp_page());
    g = nav_page_groups(ui_page);
    if (g > 0) return nav_page_group_rows(ui_page, ui_sub);
    return nav_page_rows(disp_page());
}

static int bucket_row(int i)
{
    int subs = nav_page_subs(ui_page), g;
    if (i < 0) return -1;
    if (subs > 0) return (i < nav_page_rows(disp_page())) ? i : -1;
    g = nav_page_groups(ui_page);
    if (g > 0) return nav_page_group_row(ui_page, ui_sub, i);
    return (i < nav_page_rows(disp_page())) ? i : -1;
}

static int bucket_pos(int row)
{
    int subs = nav_page_subs(ui_page), g, i, n;
    if (row < 0) return -1;
    if (subs > 0) return (row < nav_page_rows(disp_page())) ? row : -1;
    g = nav_page_groups(ui_page);
    if (g > 0) {
        n = nav_page_group_rows(ui_page, ui_sub);
        for (i = 0; i < n; i++) if (nav_page_group_row(ui_page, ui_sub, i) == row) return i;
        return -1;
    }
    return (row < nav_page_rows(disp_page())) ? row : -1;
}

/* build PG/ui_items/ui_choices for the displayed page.  Every string is a nav_pages.c pointer: tr()
 * then keys the language pack by FNV over the upstream English text, which is why ui.c must not
 * copy them. */
static void page_build(void)
{
    int p = disp_page();
    int r, k, n = nav_page_rows(p);
    if (n > UI_MAX_ROWS) n = UI_MAX_ROWS;
    PG.title = nav_page_title(ui_page);            /* header/rail title: the group's own title */
    PG.icon = 0;
    PG.items = ui_items;
    PG.n = n;
    PG.side = 0;
    PG.sub = 0;
    for (r = 0; r < n; r++) {
        int nch = nav_page_row_choices(p, r);
        if (nch > UI_MAX_CHOICES) nch = UI_MAX_CHOICES;
        if (nch < 0) nch = 0;
        for (k = 0; k < nch; k++) ui_choices[r][k] = nav_page_row_value(p, r, k);
        ui_items[r].label = nav_page_row_label(p, r);
        ui_items[r].type = IT_CHOICE;
        ui_items[r].flags = 0;
        ui_items[r].icon = (p == IFACE_PAGE && r < 4) ? IFACE_ICON[r] : (i16)-1;
        ui_items[r].val = value_slot(p, r);
        ui_items[r].choices = ui_choices[r];
        ui_items[r].nch = nch;
        ui_items[r].min = 0;
        ui_items[r].max = 0;
        ui_items[r].step = 0;
        ui_items[r].unit = 0;
        ui_items[r].changed = 0;
        ui_items[r].sub = 0;
        ui_items[r].help = nav_page_row_help(p, r);
        ui_items[r].info = 0;
    }
}

/* keep SEL's bucket position inside [ui_first, ui_first+VIS_ROWS): menu.c:146-149 list_show()
 * (without the glide).  navv8: the window is a window over the L2 BUCKET, not the page. */
static void window_sync(void)
{
    int n = bucket_n(), pos = bucket_pos(SEL), maxf = n - VIS_ROWS;
    if (maxf < 0) maxf = 0;
    if (ui_first > maxf) ui_first = maxf;
    if (ui_first < 0) ui_first = 0;
    if (pos < 0) return;
    if (pos < ui_first) ui_first = pos;
    if (pos >= ui_first + VIS_ROWS) ui_first = pos - VIS_ROWS + 1;
    if (ui_first > maxf) ui_first = maxf;
    if (ui_first < 0) ui_first = 0;
}

/* navv8: remember / restore the row across bucket and page changes.  A group page's buckets are
 * sub-pages (each keeps its row in ui_sel_mem, as navv7); an ordinary page's buckets are row
 * groups (each keeps its row in ui_grp_sel). */
static void sel_remember(void)
{
    if (nav_page_subs(ui_page) > 0) ui_sel_mem[disp_page()] = SEL;
    else if (nav_page_groups(ui_page) > 0) ui_grp_sel[ui_page][ui_sub] = SEL;
    else ui_sel_mem[disp_page()] = SEL;
}

static void sel_restore(void)
{
    if (nav_page_subs(ui_page) > 0) SEL = ui_sel_mem[disp_page()];
    else if (nav_page_groups(ui_page) > 0) {
        SEL = ui_grp_sel[ui_page][ui_sub];
        if (bucket_pos(SEL) < 0) SEL = bucket_row(0);      /* first visit: land on the group */
    } else SEL = ui_sel_mem[disp_page()];
    if (SEL < 0) SEL = 0;
    if (PG.n > 0 && SEL >= PG.n) SEL = PG.n - 1;
    if (bucket_pos(SEL) < 0) { int r = bucket_row(0); if (r >= 0) SEL = r; }
    ui_first = 0;
    window_sync();
}

/* 2026-12-11 white-screen: the GX9 soft power-off does NOT clear RAM, so ui_ready survives and
 * ui_init() returns immediately on the next flight.  ui_set_page(0) then also returns early
 * (its `p == ui_page` guard), leaving PG -- the BUILT page -- holding the previous flight's
 * contents; composing that painted a blank page.  This is the one call that forces a rebuild. */
void ui_reset(void)
{
    int i, g;
    ui_ready = 0;
    ui_page = 0;
    ui_sub = 0;
    ui_nav_sel = 0;
    ui_first = 0;
    ui_dirty_flag = 0;
    ui_edit_flag = 0;
    for (i = 0; i < NAV_MAX_PAGES; i++) {
        ui_sel_mem[i] = 0;
        ui_sub_mem[i] = 0;
        for (g = 0; g < NAV_MAX_GROUPS; g++) ui_grp_sel[i][g] = 0;
    }
}

void ui_init(void)
{
    if (ui_ready) return;
    ui_ready = 1;
    model_init();
    page_build();
    window_sync();
}

static void ensure(void) { if (!ui_ready) ui_init(); }

int ui_selected_row(void) { return SEL; }
void ui_set_dirty(int d) { ui_dirty_flag = (d != 0); }
int ui_dirty(void) { return ui_dirty_flag; }
int ui_row_count(void) { ensure(); return PG.n; }
const char *ui_title(void) { ensure(); return PG.title; }

/* ---- the page interface the payload's NAV layer drives ---------------------------------------- */
int ui_page_count(void) { return nav_page_count(); }
int ui_page_index(void) { return ui_page; }

/* Switch to L1 position p (0 = LUT, ..., nav_page_count()-1 = About).  A page change replaces
 * title, rows, values and card at once, so the caller must recompose (the payload calls compose());
 * nothing here draws.  navv8: the L2 bucket is remembered per page (sub-page or row group) and the
 * row per bucket. */
int ui_set_page(int p)
{
    int page = nav_page_l1(p), l2n;
    if (page < 0 || page == ui_page) return 0;
    ensure();
    sel_remember();
    ui_sub_mem[ui_page] = ui_sub;
    ui_page = page;
    l2n = (nav_page_subs(page) > 0) ? nav_page_subs(page) : nav_page_groups(page);
    ui_sub = (l2n > 0) ? ui_sub_mem[page] : 0;
    if (ui_sub < 0 || ui_sub >= l2n) ui_sub = 0;
    page_build();
    sel_restore();
    return 1;
}

/* clamp at the rail's ends (navv6; 2026-12-13): no wrap from LUT to About.  A caller that wants the
 * old wrap can call ui_set_page(0)/(count-1) itself. */
int ui_page_next(void)
{
    int pos = nav_page_l1_pos(ui_page);
    if (pos < 0 || pos + 1 >= nav_page_count()) return 0;
    return ui_set_page(pos + 1);
}

int ui_page_prev(void)
{
    int pos = nav_page_l1_pos(ui_page);
    if (pos <= 0) return 0;
    return ui_set_page(pos - 1);
}

/* ---- navv7/navv8: the L2 level (one bucket of rows per page) ----------------------------------
 * ui_sub_count() is how many buckets the live page has: the sub-page count of a group page or the
 * row-group count of an ordinary page.  ui_sub_step() moves that selection inside the clamped
 * range; each bucket keeps its own row (sel_remember()/sel_restore()). */
int ui_sub_count(void)
{
    int n;
    ensure();
    n = nav_page_subs(ui_page);
    if (n > 0) return n;
    return nav_page_groups(ui_page);
}

int ui_sub_index(void) { return ui_sub; }

int ui_sub_step(int delta)
{
    int n, s;
    ensure();
    n = ui_sub_count();
    if (n <= 1) return 0;
    s = ui_sub + delta;
    if (s < 0) s = 0;
    if (s >= n) s = n - 1;
    if (s == ui_sub) return 0;
    sel_remember();
    ui_sub = s;
    ui_sub_mem[ui_page] = s;
    page_build();
    sel_restore();
    return 1;
}

/* The accent in force.  On the Interface page the row itself is read -- literally
 * ui_value_get(3), the call navv3 B asks for.  On every other page (the LUT page included) row 3
 * is a content row, so the lookup stays pinned to the page that owns the setting; otherwise JPEG
 * quality would recolour the menu. */
int ui_accent_index(void)
{
    int v;
    ensure();
    v = (ui_page == IFACE_PAGE) ? ui_value_get(ACCENT_ROW) : v_accent;
    if (v < 0 || v > 3) v = 0;
    return v;
}

static u32 accent(void) { return ACC_RGB[ui_accent_index()]; }

/* a 3-bar chevron: menu.c draws it with g_tri/g_line8 (menu.c:881); those pull in the whole
 * polygon filler, so here it is three opaque fills -- same 2 px stroke, no anti-aliasing. */
static void chev(int x, int cy, u32 c)
{
    g_fill(x, cy - 8, 2, 5, c);
    g_fill(x + 2, cy - 3, 2, 6, c);
    g_fill(x, cy + 3, 2, 5, c);
}

/* ui.c:161-179 ui_wrap(), transcribed (centre = 1): y = first baseline, returns lines used. */
static int wrap_c(const font *f, const char *s, int x, int y, int w, int lh, u32 c, int maxlines)
{
    char line[96]; int n = 0, lines = 0;
    s = tr(s);                          /* ui.c:165: wrap the translation, not the English */
    while (*s && lines < maxlines) {
        const char *e = s; while (*e && *e != ' ') e++;
        char t[96]; int k = 0;
        for (int i = 0; i < n; i++) t[k++] = line[i];
        if (n) t[k++] = ' ';
        for (int i = 0; i < (int)(e - s) && k < 94; i++) t[k++] = s[i];
        t[k] = 0;
        if (n && g_textb_w(f, t, 0) > w) {
            line[n] = 0;
            if (lines == maxlines - 1) {
                for (int i = 0; i < k && i < 94; i++) line[i] = t[i];
                line[k] = 0;
                g_textb_cfit(f, x + w / 2, y + lines * lh, line, c, 0, w);
                return lines + 1;
            }
            g_textb_c(f, x + w / 2, y + lines * lh, line, c, 0);
            lines++; n = 0; continue;
        }
        for (int i = 0; i < k; i++) line[i] = t[i];
        n = k; s = *e ? e + 1 : e;
    }
    if (n && lines < maxlines) { line[n] = 0; g_textb_cfit(f, x + w / 2, y + lines * lh, line, c, 0, w); lines++; }
    return lines;
}

/* ---- Luminol-style page (2026-12-13) ------------------------------------------------
 * The full 864x480 panel (gfx_wide.c).  Three columns:
 *   L1 page rail (180, collapses to 40 bars when the list is focused)
 *   L2 row rail (160)
 *   right list (rest), 7 rows of 52 px.
 * ui_focus_zone drives which column owns the amber fill; navanav.c moves it with
 * LEFT/RIGHT (KEY_PREV/KEY_NEXT) and SET, and UP/DOWN acts inside the focused column. */
static int ui_focus_zone;                 /* 0 = L1, 1 = L2, 2 = list */
void ui_set_focus(int f) { if (f < 0) f = 0; if (f > 2) f = 2; ui_focus_zone = f; }
int ui_focus(void) { return ui_focus_zone; }
void ui_set_edit(int e) { ui_edit_flag = (e != 0); }
int ui_edit(void) { return ui_edit_flag; }

static const char *value_of(const item *it)
{
    if (it->type == IT_CHOICE && it->val && it->choices) {
        int v = *it->val; if (v < 0 || v >= it->nch) v = 0;
        return it->choices[v];
    }
    return "";
}

/* ui.c:83-97 keycap width, reused by the Luminol footer. */
static int keycap_w(const char *k)
{
    int arrow = (k[0] == '<' || k[0] == '^' || k[0] == '>' || k[0] == 'v') && (!k[1] || k[1] == '>' || k[1] == 'v');
    if (arrow) return k[1] ? 34 : 22;
    return g_textb_w(&F_XS, k, 16) + 14;
}

/* no __aeabi_uidiv in the freestanding payload: small integer division by repeated subtraction.
 * The operands are volatile so the compiler cannot recognise the loop as a division and lower it
 * to a udiv call (it does exactly that once the divisors fold to plain locals). */
static int lum_div(int n, int d)
{
    int q = 0;
    volatile int rn = n, rd = d;
    while (rn >= rd) { rn -= rd; q++; }
    return q;
}

static int lum_l1w(void) { return (ui_focus_zone == 2) ? L1_COLLAPSED : L1_W; }
static int lum_l2x(void) { return lum_l1w() + 1; }
static int lum_listx(void) { return lum_l2x() + L2_W + 1 + LIST_PAD; }
static int lum_listw(void) { return UI_W - LIST_PAD - 4 - LIST_PAD - lum_listx(); }

static void lum_header(void)
{
    int cx = UI_W - 30, cy = HDR_H / 2, x;
    g_fill(0, 0, UI_W, HDR_H, U_BG);
    g_textb(&F_LG, 18, 42, "//", accent(), 0);
    x = 52 + g_textb(&F_LG, 52, 42, "nova", U_TEXT, 0);
    /* navv6: the live page title sits in the header, so orientation survives the list focus -- that
     * is when L1 collapses to 40 px bars and the rail can no longer show which page is open.
     * F_LG, like the rail: the title glyphs are packed for F_LG (drawing them in F_ROW left "??"). */
    g_fill(x + 18, 20, 1, 24, U_LINE);
    g_textb_fit(&F_LG, x + 34, 42, ui_title(), U_DIM, 0, UI_W - (x + 34) - 70);
    /* navv9: the LUT value editor is a real mode, so the header says so.  The selected (A)
     * state has no label; only B carries EDIT plus the value block in the row. */
    if (ui_edit_flag) g_textb_r(&F_SM, cx - 20, cy + 5, "EDIT", accent(), 0);
    /* navv8 (Luminol's save-status LED): amber = the persistent settings have an unsaved change,
     * green = everything the card should hold is committed (or nothing was touched). */
    g_rrect(cx - 8, cy - 8, 16, 16, 8, ui_dirty_flag ? accent() : U_LINE_STRONG);
    g_rrect(cx - 5, cy - 5, 10, 10, 5, ui_dirty_flag ? accent() : U_OK);
    g_fill(0, HDR_H - 1, UI_W, 1, U_LINE);
}

static void lum_l1(void)
{
    int n = nav_page_count(), l1w = lum_l1w(), k, cur = nav_page_l1_pos(ui_page);
    if (cur < 0) cur = 0;
    if (cur < ui_l1_first) ui_l1_first = cur;
    if (cur >= ui_l1_first + VIS_ROWS) ui_l1_first = cur - VIS_ROWS + 1;
    if (ui_l1_first < 0) ui_l1_first = 0;
    g_fill(l1w, HDR_H, 1, SCR_H - HDR_H, U_LINE);
    if (ui_focus_zone == 2) {                 /* list focus: bars only */
        for (k = 0; k < VIS_ROWS; k++) {
            int pos = ui_l1_first + k, y = LIST_Y + k * ROW_H;
            if (pos >= n) break;
            g_fill(l1w / 2 - 2, y + 13, 4, ROW_H - 26,
                   (nav_page_l1(pos) == ui_page) ? accent() : U_LINE_STRONG);
        }
        return;
    }
    for (k = 0; k < VIS_ROWS; k++) {
        int pos = ui_l1_first + k, page = nav_page_l1(pos), y = LIST_Y + k * ROW_H;
        const char *t;
        if (page < 0) break;
        t = nav_page_title(page);
        if (page == ui_page) {
            if (ui_focus_zone == 0) {
                g_fill(10, y, l1w - 20, ROW_H, accent());
                g_fill(20, y + 13, 4, ROW_H - 26, U_DARK);
                g_textb_fit(&F_LG, 34, y + ROW_H / 2 + 8, t, U_DARK, 0, l1w - 44);
            } else {
                g_fill(10, y, l1w - 20, ROW_H, U_ROW_SEL);
                g_fill(20, y + 13, 4, ROW_H - 26, accent());
                g_textb_fit(&F_LG, 34, y + ROW_H / 2 + 8, t, U_TEXT, 0, l1w - 44);
            }
        } else {
            g_textb_fit(&F_LG, 34, y + ROW_H / 2 + 8, t, U_DIM, 0, l1w - 44);
        }
    }
    /* navv6: the rail scrolls too (11 pages, 7 visible).  A thin track on its right edge tells the
     * operator there are pages above or below the window -- the list has had one since the Luminol
     * UI, and a page rail that silently clips looks like it ends at "Tone tuner". */
    if (ui_focus_zone != 2 && n > VIS_ROWS) {
        int inner = VIS_ROWS * ROW_H - 4;
        int th = lum_div(inner * VIS_ROWS, n);
        int ty;
        if (th < 28) th = 28;
        ty = LIST_Y + 2 + lum_div((inner - th) * ui_l1_first, n - VIS_ROWS);
        g_fill(l1w - 6, LIST_Y, 3, VIS_ROWS * ROW_H, U_TRACK);
        g_fill(l1w - 6, ty, 3, th, U_THUMB);
    }
}

/* one L2 rail entry: the same four focus looks for a row and for a group's sub-page title */
static void lum_l2_entry(int l2x, int y, const char *t, int sel)
{
    if (sel) {
        if (ui_focus_zone == 1) {
            g_fill(l2x + 10, y, L2_W - 20, ROW_H, accent());
            g_fill(l2x + 20, y + 13, 4, ROW_H - 26, U_DARK);
            g_textb_fit(&F_ROW, l2x + 34, y + ROW_H / 2 + 8, t, U_DARK, 0, L2_W - 44);
        } else if (ui_focus_zone == 2) {
            g_fill(l2x + 10, y, L2_W - 20, ROW_H, U_ROW_SEL);
            g_fill(l2x + 20, y + 13, 4, ROW_H - 26, accent());
            g_textb_fit(&F_ROW, l2x + 34, y + ROW_H / 2 + 8, t, U_TEXT, 0, L2_W - 44);
        } else {
            g_fill(l2x + 10, y, L2_W - 20, ROW_H, U_ROW_SEL);
            g_fill(l2x + 20, y + 13, 4, ROW_H - 26, U_LINE_STRONG);
            g_textb_fit(&F_ROW, l2x + 34, y + ROW_H / 2 + 8, t, U_TEXT, 0, L2_W - 44);
        }
    } else {
        g_textb_fit(&F_ROW, l2x + 34, y + ROW_H / 2 + 8, t, U_DIM, 0, L2_W - 44);
    }
}

/* navv8: L2 is the bucket rail -- a group page's sub-page titles or an ordinary page's row-group
 * titles.  It never repeats the list's row labels (the fake level this redesign removes). */
static void lum_l2(void)
{
    int l2x = lum_l2x(), k, n = ui_sub_count(), subs = nav_page_subs(ui_page);
    g_fill(l2x + L2_W, HDR_H, 1, SCR_H - HDR_H, U_LINE);
    for (k = 0; k < n && k < VIS_ROWS; k++) {
        const char *t;
        if (subs > 0) {
            int page = nav_page_sub_page(ui_page, k);
            if (page < 0) break;
            t = nav_page_title(page);
        } else {
            t = nav_page_group_title(ui_page, k);
        }
        if (!t) break;
        lum_l2_entry(l2x, LIST_Y + k * ROW_H, t, k == ui_sub);
    }
}

static void lum_list(void)
{
    int lx = lum_listx(), lw = lum_listw(), k, nb = bucket_n();
    for (k = 0; k < VIS_ROWS; k++) {
        int vi = ui_first + k, i, y = LIST_Y + k * ROW_H;
        const item *it;
        int sel, chevron, full;
        u32 lcol, vcol, acc;
        if (vi >= nb) break;
        i = bucket_row(vi);
        if (i < 0 || i >= PG.n) break;
        it = &PG.items[i];
        sel = (i == SEL);
        full = (sel && ui_focus_zone == 2);
        acc = accent();
        if ((k & 1) != 0) g_fill(lx, y, lw, ROW_H, U_ZEBRA);
        if (full) {
            g_fill(lx, y, lw, ROW_H, acc);
            g_fill(lx + 10, y + 13, 4, ROW_H - 26, U_DARK);
        } else if (sel) {
            g_fill(lx + 10, y + 13, 4, ROW_H - 26, acc);
        }
        lcol = full ? U_DARK : (sel ? acc : U_TEXT);
        vcol = (full && ui_edit_flag) ? acc : (full ? U_DARK : (sel ? acc : (it->val ? U_TEXT : U_DIM)));
        chevron = (it->type == IT_CHOICE && it->choices && it->nch > 1);
        g_textb_fit(&F_ROW, lx + 24, y + ROW_H / 2 + 8, it->label, lcol, 0,
                    lw - 48 - (chevron ? 18 : 0));
        if (it->type == IT_CHOICE && it->choices) {
            int vx = lx + lw - 24 - (chevron ? 18 : 0);
            if (full && ui_edit_flag) {
                /* B state: the value sits in its own dark block with < > either side.  The row
                 * is still amber, so A and B are distinguishable at a glance (header EDIT and
                 * the SET/AF-AE footer hints repeat it). */
                int vw = g_textb_w(&F_MDB, value_of(it), 0);
                int bx = vx - vw - 10;
                g_rrect(bx, y + 10, vw + 20, ROW_H - 20, 8, U_DARK);
                g_textb(&F_SM, bx - 14, y + ROW_H / 2 + 6, "<", acc, 0);
                g_textb(&F_SM, bx + vw + 20 + 4, y + ROW_H / 2 + 6, ">", acc, 0);
            }
            g_textb_r(&F_MDB, vx, y + ROW_H / 2 + 8, value_of(it), vcol, 0);
        }
        if (chevron) chev(lx + lw - 16, y + ROW_H / 2, sel ? acc : U_DIM);
    }
    g_fill(UI_W - 14, LIST_Y, 4, VIS_ROWS * ROW_H, U_TRACK);
    if (nb > VIS_ROWS) {
        int inner = VIS_ROWS * ROW_H - 4;
        int th = lum_div(inner * VIS_ROWS, nb);
        int ty, pos = bucket_pos(SEL);
        if (th < 28) th = 28;
        if (pos < 0) pos = 0;
        if (pos > nb - 1) pos = nb - 1;
        ty = LIST_Y + 2 + lum_div((inner - th) * pos, nb - 1);
        g_fill(UI_W - 14, ty, 4, th, U_THUMB);
    } else {
        g_fill(UI_W - 14, LIST_Y, 4, VIS_ROWS * ROW_H, U_LINE);
    }
}

/* navv8 (Luminol's key model): the SET key means "enter the next level" on the rails and "change
 * the value now" in the list, so the third hint follows the focus column. */
static void lum_hints(void)
{
    static const char *const K_NORM[4] = { "<>", "^v", "SET", "Fn2" };
    static const char *const K_EDIT[4] = { "SET", "AF/AE", "<>", "Fn2" };
    const char *L_NORM[4] = { "Select", "Move",
                              (ui_focus_zone == 2)
                                  ? ((ui_page == 0) ? "Edit" : "Change")
                                  : "Enter",
                              "Back" };
    const char *L_EDIT[4] = { "Next", "Prev", "Leave", "Done" };
    const char *const *K = ui_edit_flag ? K_EDIT : K_NORM;
    const char **L = ui_edit_flag ? L_EDIT : L_NORM;
    int need = 0, gap = 18, x = lum_listx(), i;
    for (i = 0; i < 4; i++) need += keycap_w(K[i]) + 8 + g_textb_w(&F_SM, L[i], 0);
    if (x + need + gap * 3 > UI_W - 10) gap = 8;
    g_fill(x, 440, UI_W - x, 1, U_LINE);
    for (i = 0; i < 4; i++) {
        int w = keycap_w(K[i]);
        g_rframe(x, HINTS_BASE - 15, w, 20, 6, 1, U_LINE);
        g_textb(&F_XS, x + 7, HINTS_BASE - 1, K[i], U_DIM, 16);
        x += w + 8;
        x += g_textb(&F_SM, x, HINTS_BASE - 1, L[i], U_DIM, 0);
        x += gap;
    }
}

void ui_draw_page(void)
{
    ensure();
    g_fill(0, 0, UI_W, SCR_H, U_BG);
    lum_header();
    lum_l1();
    lum_l2();
    lum_list();
    lum_hints();
}

/* Every string of the page, once, for the width oracle (gfx.c g_text_w: glyph advances + kerning).
 * The unicorn test recomputes this sum from the decoded upstream font tables: an independent
 * per-glyph measurement of the same five fonts the frame is drawn with.
 *
 * PAGE 0 used to keep the navv1 list byte for byte, because novahold's acceptance suites compare
 * this sum against an independent oracle (tw=).  2026-12-12: the Language row has ONE entry
 * ("Chinese"), so the two language items below follow that list; the oracle carries the same
 * change.  navv6 puts the LUT page at index 0, so the Interface page (IFACE_PAGE) is the one that
 * keeps the pinned navv1 sum; every other page computes it from the model. */
typedef struct { const font *f; const char *s; } twitem;
static const twitem TW[] = {
    { &F_LG,  "Interface" },
    { &F_XS,  "NOVA" },
    { &F_MDB, PAGE_CLOCK },
    { &F_ROW, "Language" },
    { &F_ROW, "Menu style" },
    { &F_ROW, "S9 menu guide line" },
    { &F_ROW, "Accent colour" },
    { &F_MDB, "Chinese" },
    { &F_MDB, "NOVA" },
    { &F_MDB, "ON" },
    { &F_MDB, "Lumix yellow" },
    { &F_LG,  "English" },
    { &F_SM,  "Chinese" },
    { &F_SM,  "Auto follows the camera's language. Translations come from NOVALANG.BIN on the card; without it NOVA stays in English" },
    { &F_XS,  "LANGUAGE" },
    { &F_XS,  "<>" },
    { &F_XS,  "^v" },
    { &F_XS,  "SET" },
    { &F_XS,  "Fn2" },
    { &F_XS,  "DISP" },
    { &F_SM,  "Select" },
    { &F_SM,  "Move" },
    { &F_SM,  "Enter" },
    { &F_SM,  "Change" },
    { &F_SM,  "Back" },
};
#define NTW ((int)(sizeof TW / sizeof TW[0]))

/* pages 1..5: title + every row's label/value/help + the card's list window + the hint row */
static unsigned page_width_sum(void)
{
    static const char *const K[4] = { "<>", "^v", "SET", "Fn2" };
    static const char *const L[5] = { "Select", "Move", "Enter", "Change", "Back" };
    unsigned n = 0;
    int i, k;
    n += (unsigned)g_text_w(&F_LG, PG.title);      /* the header draws the live title in F_LG */
    n += (unsigned)g_text_w(&F_XS, "NOVA");
    n += (unsigned)g_text_w(&F_MDB, PAGE_CLOCK);
    for (i = 0; i < PG.n; i++) {
        const item *it = &PG.items[i];
        n += (unsigned)g_text_w(&F_ROW, it->label);
        n += (unsigned)g_text_w(&F_MDB, value_of(it));
        if (it->help) n += (unsigned)g_text_w(&F_SM, it->help);
        if (it->type == IT_CHOICE && it->val && it->choices) {
            int cur = *it->val, first;
            if (cur < 0 || cur >= it->nch) cur = 0;
            first = cur - 2;
            if (it->nch > 5 && first > it->nch - 5) first = it->nch - 5;
            if (first < 0) first = 0;
            for (k = 0; k < 5 && first + k < it->nch; k++)
                n += (unsigned)g_text_w(&F_SM, it->choices[first + k]);
        }
    }
    for (i = 0; i < 4; i++)
        n += (unsigned)g_textb_w(&F_XS, K[i], 16);
    for (i = 0; i < 5; i++)
        n += (unsigned)g_textb_w(&F_SM, L[i], 0);
    n += (unsigned)g_textb_w(&F_SM, "Edit", 0);
    return n;
}

unsigned ui_text_width_sum(void)
{
    unsigned n = 0;
    ensure();
    if (ui_page != IFACE_PAGE) return page_width_sum();
    for (int i = 0; i < NTW; i++) n += (unsigned)g_text_w(TW[i].f, TW[i].s);
    return n;
}

/* ---- novanav: the row-level interface the interaction layer uses ------------------------------
 * The framework must never repaint the page for a selection move.  row(i) is the same function the
 * page uses, so a row redrawn on its own is pixel-identical to that row in a full composition --
 * ui_nav_redraw() relies on exactly that.  navv3 adds ONE return value: 1 when the move scrolled
 * the visible window (page 1 has 5 rows), because then every row changed screen position and the
 * caller must recompose the page instead of repainting two rectangles. */
int ui_set_selected_row(int i)
{
    int was, g;
    ensure();
    if (i < 0 || i >= PG.n) return 0;
    was = ui_first;
    SEL = i;
    /* navv8: a row outside the current bucket (SEL= seeding, a group's remembered row gone stale)
     * moves the L2 rail to the group that holds it, so the list can show what is selected. */
    if (nav_page_subs(ui_page) <= 0) {
        g = nav_page_group_of(ui_page, i);
        if (g >= 0 && g != ui_sub && g < ui_sub_count()) {
            ui_sub = g;
            page_build();
        }
    }
    window_sync();
    return ui_first != was;
}

/* navv8: the data row `delta` steps to inside the current bucket, or -1 at its end.  Clamped
 * (no wrap), matching nav_move's "a move that lands outside writes nothing" rule. */
int ui_row_neighbor(int row, int delta)
{
    int pos, n;
    ensure();
    pos = bucket_pos(row);
    n = bucket_n();
    if (pos < 0 || n <= 0) return -1;
    pos += delta;
    if (pos < 0 || pos >= n) return -1;
    return bucket_row(pos);
}

void ui_draw_row(int i)
{
    (void)i;
    ensure();
    /* The L2 rail and the scrollbar change with the selection, so a "row" repaint is the page. */
    ui_draw_page();
}

/* the exact pixel rectangle ui_draw_row(i) writes: the whole page (the L2 rail/scrollbar move) */
void ui_row_box(int i, int *x, int *y, int *w, int *h)
{
    (void)i;
    if (x) *x = 0;
    if (y) *y = 0;
    if (w) *w = UI_W;
    if (h) *h = SCR_H;
}

/* ---- navanav EDIT: the value and preview interface the SET/EDIT mode drives --------------------
 * Upstream's page model keeps every value in *item->val (menu.h:8) and menu.c:123-131 change()
 * cycles it with `(*val + d + nch) % nch` -- a wrap, not a clamp.  These are that arithmetic,
 * addressed by ROW OF THE CURRENT PAGE, plus the one drawing call a value change needs: a value
 * change also repaints the preview card, because the card shows the item's value list.
 */
int ui_value_count(int i)
{
    ensure();
    if (i < 0 || i >= PG.n) return 0;
    const item *it = &PG.items[i];
    return (it->type == IT_CHOICE && it->choices) ? it->nch : 0;
}

int ui_value_get(int i)
{
    int n, v;
    ensure();
    n = ui_value_count(i);
    if (n <= 0 || !PG.items[i].val) return 0;
    v = *PG.items[i].val;
    if (v < 0 || v >= n) v = 0;                         /* menu.c:119 clampi(*val, 0, nch-1) */
    return v;
}

int ui_value_set(int i, int v)
{
    int n;
    ensure();
    n = ui_value_count(i);
    if (n <= 0 || !PG.items[i].val) return -1;
    /* The wrap itself is the caller's (navanav's nav_edit_step does menu.c:127's (v + d + nch) with
     * a two-branch wrap, so no runtime division -- and no __aeabi_uidivmod -- enters the image).
     * Here an out-of-range index is REFUSED rather than clamped: a caller bug must not fake a value
     * a row would then show. */
    if (v < 0 || v >= n) return -1;
    *PG.items[i].val = v;
    return v;
}

/* 2026-12-12: seed/refresh a value on a page that is not necessarily current.  The navv4 page
 * model copies its four own values and every other page's value ONCE at ui_init(); a LUT page row
 * whose real state comes from the image side (nav_lut_sel / nav_lut_strength) would otherwise keep
 * the static seed (0 = Off, 4 = 100%) while the section is armed or persisted at another rung.
 * Bounds mirror ui_value_set(): a non-existent row is refused, an out-of-range index is clamped
 * (the caller is syncing from live state, and nav_lut_sel can be 0 when no pack exists). */
int ui_value_set_page(int page, int row, int v)
{
    int *slot, n;
    ensure();
    if (page < 0 || page >= NAV_MAX_PAGES || row < 0) return -1;
    slot = value_slot(page, row);
    if (!slot) return -1;
    n = nav_page_row_choices(page, row);
    if (n <= 0) return -1;
    if (v < 0) v = 0;
    if (v >= n) v = n - 1;
    *slot = v;
    return v;
}
