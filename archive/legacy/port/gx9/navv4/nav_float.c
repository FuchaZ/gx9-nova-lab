/* nav_float.c -- the LUT floating card: Luminol's Live View picker on the CPU raster path.
 *
 * WHERE THE DESIGN COMES FROM (all of it, line by line)
 *   Luminol  _refs/Luminol/plugins/lut17.c
 *     :4976  PICKER_VIS_ROWS 6              -> FL_ROWS
 *     :5006  lut17_active_picker_row()      -> fl_row() (0 = off, n = catalog[n-1])
 *     :5083  lut17_sync_picker_scroll()     -> fl_sync_scroll()
 *     :5102  lut17_picker_select_row()      -> fl_select() (applies immediately)
 *     :5201  lut17_hud_render_picker()      -> nav_float_draw() (geometry + palette)
 *     :5384  lut17_hud_on_key()             -> nav_float_key() (UP/DOWN/LEFT/RIGHT/SET/close)
 *     :5238  the header count "3/6"         -> fl_counter()
 *   Luminol draws with s_api->gfx_fill_rrect / gfx_draw_text (kernel OpenVG, hardware
 *   SRC_OVER).  This payload has neither, so the same shapes go through the upstream
 *   renderer (repo/developer/src/gfx.c) and the alpha composite is done here, per pixel,
 *   with the SAME mul8() arithmetic gfx.c:27 uses.  See nav_float.h for why that matters.
 *
 * WHAT THIS FILE MUST NEVER DO
 *   - open a file            (the swap hook's contract: no card I/O)
 *   - touch *idxp            (the hook decides whether the exchange happens)
 *   - write outside the card (a pixel outside it must stay byte-identical)
 *   - divide                 (a runtime '/' pulls in __aeabi_uidiv; see fl_div)
 */
#include "plat_gx9.h"
#include "gfx.h"
#include "nav_lut.h"
#include "nav_float.h"

/* ---- palette (Luminol's card, lut17.c:5210-5211,5233,5262,5310-5333) ----
 * The renderer's word is 0xAARRGGBB, so every constant is RGBA() with the alpha first. */
#define FL_GLASS_A  148u                             /* 2026-12-14: 70 % of the old 0xD4 (212) */
#define FL_EDGE     RGBA(0xFF, 0xFF, 0xFF, 0x32)   /* frosted 1 px border,  20 % */
#define FL_AMBER    RGBA(0xF0, 0xAD, 0x14, 0xFF)   /* Lumix amber */
#define FL_AMBER_BG RGBA(0xF0, 0xAD, 0x14, 0xF0)   /* selected row fill, 94 % */
#define FL_DARK     RGB(0x14, 0x16, 0x1A)          /* text on the amber row */
#define FL_WHITE    RGB(0xFF, 0xFF, 0xFF)
#define FL_MUTED    RGB(0x8A, 0x91, 0x9C)          /* S5_UI_COL_MUTED's grey */
#define FL_HAIR     RGBA(0xFF, 0xFF, 0xFF, 0x24)   /* divider hairline, 14 % */
#define FL_TRACK    RGBA(0xFF, 0xFF, 0xFF, 0x28)   /* strength track, 16 % */
#define FL_TAG_BG   RGBA(0xFF, 0xFF, 0xFF, 0x18)   /* row tag pill, 9 % */
#define FL_TAG_BGS  RGBA(0x14, 0x16, 0x1A, 0x2E)   /* ... on the amber row */
#define FL_KNOB     RGBA(0xF4, 0xF6, 0xF9, 0xFF)
#define FL_OFF_DOT  RGBA(0xA2, 0xA8, 0xB2, 0xFF)

/* ---- state (one card, one process) ---- */
static struct {
    int      on;                 /* 1 = the card is live */
    int      live;               /* 1 = a selection move applies the LUT at once */
    int      row;                /* selection: 0 = off, n = catalog[n-1] */
    int      scroll;             /* first VISIBLE row of the 6-row window */
    int      cnt;                /* nav_lut_count() latched at enter() */
    unsigned up, down, set, prev, next, afae, back;   /* key masks */
    int      probe;              /* 1 = FPROBE draws a rectangle instead of the card */
    fl_rect  prect;
    unsigned palpha;
    unsigned glass;              /* smoked-glass alpha, 0..255 (default FL_GLASS_A) */
    unsigned frames, pixels, last_ms;
    u32      hold_kw, hold_next;    /* UP/DOWN auto-repeat: the word and the next step's tick */
} fl;

/* ---- integer division without __aeabi_uidiv (ui.c:481 lum_div does the same) ----
 * volatile keeps the compiler from recognising the loop as a division and lowering it to a
 * call; the operands here are small (row/scroll arithmetic, bar widths). */
static int fl_div(int n, int d)
{
    int q = 0;
    volatile int rn = n, rd = d;
    if (rd <= 0) return 0;
    while (rn >= rd) { rn -= rd; q++; }
    return q;
}

/* ---- the blend (gfx.c:27 mul8, gfx.c:28-41 blend's arithmetic, restricted to opaque output) ----
 * dst: the camera's scan-out word 0xRRGGBBAA.  src: the renderer's word 0xAARRGGBB.
 * The result's alpha is 255: the card is a finished opaque picture, so it does not depend on
 * the display layer honouring alpha at all (the open question in the kickoff report 3.2). */
static inline unsigned mul8(unsigned v, unsigned a) { return (v * a * 257u + 32768u) >> 16; }

unsigned nav_float_mix_px(unsigned dst, unsigned src)
{
    unsigned a = src >> 24;
    unsigned r, g, b, ia;
    if (a == 0u) return dst;                       /* fully transparent: not one byte written */
    if (a == 255u) return ((src & 0x00FFFFFFu) << 8) | 0xFFu;   /* opaque fast path */
    ia = 255u - a;
    r = mul8((src >> 16) & 255u, a) + mul8((dst >> 24) & 255u, ia);
    g = mul8((src >>  8) & 255u, a) + mul8((dst >> 16) & 255u, ia);
    b = mul8( src        & 255u, a) + mul8((dst >>  8) & 255u, ia);
    return (r << 24) | (g << 16) | (b << 8) | 0xFFu;
}

/* ---- the catalog window (Luminol lut17.c:5006-5115) --------------------------------
 * Row space is the CATALOG: row 0 is "off", row n is nav_lut_name(n-1).  The window is
 * expressed in the same space because this card has no Photo-Style filter -- the GX9
 * payload has no photo-style query (Luminol's lut17_picker_filter() reads
 * s5_photo_style_read(), which this side does not port), so every row is visible and
 * visible index == catalog row.  Keeping the two spaces distinct in the code anyway is
 * what makes adding the filter later a one-function change. */

static int fl_total(void) { return fl.cnt + 1; }          /* off + every record */

static int fl_row(void)
{
    if (fl.row < 0) return 0;
    if (fl.row > fl.cnt) return fl.cnt;
    return fl.row;
}

/* keep the selection inside the 6-row window (lut17.c:5083-5099, same clamp order) */
static void fl_sync_scroll(void)
{
    int sel = fl_row(), total = fl_total(), sc = fl.scroll;
    if (sel < sc) sc = sel;
    else if (sel >= sc + FL_ROWS) sc = sel - FL_ROWS + 1;
    if (total <= FL_ROWS) sc = 0;
    else if (sc > total - FL_ROWS) sc = total - FL_ROWS;
    if (sc < 0) sc = 0;
    fl.scroll = sc;
}

/* apply a row: 0 = off, n = catalog[n-1].  Luminol applies on every move
 * (lut17.c:5102-5115 -> set_mode), so the operator sees the look change while scrolling. */
static void fl_select(int row)
{
    if (row < 0) row = 0;
    if (row > fl.cnt) row = fl.cnt;
    if (row == fl.row) { fl_sync_scroll(); return; }
    fl.row = row;
    if (fl.live) nav_lut_set(row);
    fl_sync_scroll();
}

/* ---- lifecycle ---- */
int nav_float_enter(void)
{
    int i;
    fl.cnt = nav_lut_count();          /* may read the card: this runs OUTSIDE the hook */
    fl.row = nav_lut_sel();            /* nav_lut.h: 0 = off, 1..count = record sel-1 */
    if (fl.row < 0) fl.row = 0;
    if (fl.row > fl.cnt) fl.row = fl.cnt;
    fl.scroll = 0;
    fl_sync_scroll();
    /* Warm the per-slot table caches so a later SET does not read the card from the hook.
     * nav_lut_table() is the only reader (nav_lut.c:317-333: S5L slots cache on first use);
     * a failed read only costs that row a re-read later, never a wrong picture. */
    for (i = 0; i < fl.cnt && i < FL_PRELOAD; i++) (void)nav_lut_table(i);
    fl.frames = 0u;
    fl.pixels = 0u;
    fl.last_ms = 0u;
    fl.on = 1;
    return 0;
}

void nav_float_leave(void)
{
    fl.on = 0;
}

int nav_float_active(void) { return fl.on; }

void nav_float_set_keys(unsigned up, unsigned down, unsigned set,
                        unsigned prev, unsigned next, unsigned afae, unsigned back)
{
    fl.up = up; fl.down = down; fl.set = set;
    fl.prev = prev; fl.next = next; fl.afae = afae; fl.back = back;
}

void nav_float_set_live(int on) { fl.live = on ? 1 : 0; }

/* 2026-12-14: the smoked-glass alpha is a runtime knob (FGLASS=).  0 is refused (a fully
 * transparent card is invisible); 255 is opaque glass. */
void nav_float_set_glass(unsigned a)
{
    if (a == 0u) return;
    if (a > 255u) a = 255u;
    fl.glass = a;
}

unsigned nav_float_glass(void) { return fl.glass ? fl.glass : FL_GLASS_A; }

void nav_float_set_probe(const fl_rect *r, unsigned alpha)
{
    if (r) { fl.prect = *r; fl.probe = 1; } else { fl.probe = 0; }
    fl.palpha = alpha;
}

unsigned nav_float_frames(void)  { return fl.frames; }
unsigned nav_float_pixels(void)  { return fl.pixels; }
unsigned nav_float_last_ms(void) { return fl.last_ms; }
unsigned nav_float_selection(void) { return (unsigned)fl_row(); }
unsigned nav_float_scroll(void)    { return (unsigned)fl.scroll; }

/* ---- keys (Luminol lut17.c:5384-5445) ----
 * UP/DOWN move the selection and wrap at both ends; LEFT/RIGHT change the strength rung
 * (Luminol's set_strength(s_strength +- 5) over 0..100, here the payload's 5 rungs);
 * SET re-applies the current row; AF/AE toggles off <-> the remembered row; Fn2 closes.
 * Every branch acts on a 0->1 EDGE only (navanav's press mask), so a held key does not
 * repeat and a release is not an event. */
static int fl_remember;                /* the row AF/AE returns to when toggling back on */

int nav_float_key(unsigned press)
{
    int total = fl_total(), sel;

    if (!press) return 0;
    if (fl.back && (press & fl.back)) return 2;          /* Fn2: the caller closes the card */

    if (fl.up && (press & fl.up)) {
        sel = fl_row();
        fl_select(sel == 0 ? total - 1 : sel - 1);
        return 1;
    }
    if (fl.down && (press & fl.down)) {
        sel = fl_row();
        fl_select(sel + 1 >= total ? 0 : sel + 1);
        return 1;
    }
    if (fl.prev && (press & fl.prev)) {
        unsigned r = nav_lut_strength();
        if (r > 0u) nav_lut_set_strength(r - 1u);
        return 1;
    }
    if (fl.next && (press & fl.next)) {
        unsigned r = nav_lut_strength();
        if (r < 10u) nav_lut_set_strength(r + 1u);
        return 1;
    }
    if (fl.set && (press & fl.set)) {
        if (fl.live) nav_lut_set(fl_row());              /* re-apply (a no-op selection still repacks) */
        else { fl.live = 1; nav_lut_set(fl_row()); }
        return 1;
    }
    if (fl.afae && (press & fl.afae)) {
        if (fl_row() > 0) {
            fl_remember = fl_row();
            nav_lut_set(0);
        } else {
            nav_lut_set(fl_remember > 0 && fl_remember <= fl.cnt ? fl_remember : 1);
        }
        fl.row = nav_lut_sel();
        if (fl.row > fl.cnt) fl.row = fl.cnt;
        fl_sync_scroll();
        return 1;
    }
    return 0;
}

/* 2026-12-14: UP/DOWN auto-repeat.  A held key produces no new 0->1 edge, so the decoder above
 * sees it once; this runs every exchange and steps after a short delay, then periodically.
 * The period is longer than the edge path because every LUT step repacks the table. */
#define FL_REP_DELAY  450u
#define FL_REP_PERIOD 250u

int nav_float_hold(unsigned kw, unsigned now)
{
    u32 one;
    if (!fl.on) { fl.hold_kw = 0u; return 0; }
    if (!(kw & (fl.up | fl.down | fl.prev | fl.next))) { fl.hold_kw = 0u; return 0; }
    if (kw != fl.hold_kw) {                     /* fresh press: the edge path already stepped */
        fl.hold_kw = kw;
        fl.hold_next = now + FL_REP_DELAY;
        return 0;
    }
    if ((int)(now - fl.hold_next) < 0) return 0;
    fl.hold_next = now + FL_REP_PERIOD;
    /* 2026-12-14: the strength keys repeat too (each step repacks, hence the same 250 ms). */
    one = (kw & fl.up) ? fl.up : ((kw & fl.down) ? fl.down
          : ((kw & fl.prev) ? fl.prev : fl.next));
    return nav_float_key(one);
}

/* ---- small helpers (freestanding: no printf, no libc) ---- */

/* append a decimal number, returns the new length (cap is the buffer size) */
static int fl_num(char *d, int pos, int cap, int v)
{
    char t[8];
    int n = 0;
    if (v < 0) v = 0;
    if (v == 0) t[n++] = '0';
    while (v > 0 && n < 8) { t[n++] = (char)('0' + (v % 10)); v = fl_div(v, 10); }
    while (n > 0 && pos + 1 < cap) d[pos++] = t[--n];
    if (pos < cap) d[pos] = 0;
    return pos;
}

/* wipe the card rectangle inside this band to alpha 0.  g_fill(x,y,w,h,0) would write
 * nothing at all (gfx.c:49 skips a zero alpha), and the band buffer still holds the previous
 * frame's pixels, so the clear is a direct store through the renderer's own row pointer. */
static void fl_clear(int y0, int h, int x0, int x1, int ry0, int ry1)
{
    int y, lo = ry0 > y0 ? ry0 : y0, hi = ry1 < y0 + h ? ry1 : y0 + h;
    for (y = lo; y < hi; y++) {
        u32 *p = g_row(y);
        int x;
        for (x = x0; x < x1; x++) p[x] = 0u;
    }
}

/* one catalog row's label: "OFF" for row 0, the pack's own name otherwise (nav_lut.h: the
 * 19-byte ASCII name, "" when the record is out of range). */
static const char *fl_label(int row)
{
    const char *n;
    if (row <= 0) return "OFF";
    n = nav_lut_name(row - 1);
    return (n && n[0]) ? n : "-";
}

/* the right-hand tag: the S5L slots are 17^3, the pack records are the 9^3 GX9 grid
 * (nav_lut_s5l.h:17-23 / nav_lut.h: the pack is 9x9x9).  Luminol shows "17"/"33" the same way
 * (lut17.c:5271). */
static const char *fl_tag(int row)
{
    if (row <= 0) return "OFF";
    return nav_lut_is_s5l(row - 1) ? "17" : "9";
}

/* ---- the card itself (Luminol lut17.c:5201-5336; every constant scaled by 0.85) ----
 * The renderer clips every primitive to the band, so these are absolute panel coordinates
 * exactly as Luminol's are absolute surface coordinates. */
static void fl_header(void)
{
    char cnt[16];
    int pos = 0, sel = fl_row(), total = fl_total();
    unsigned ccol;

    /* Lumix amber accent bar + title (lut17.c:5243-5244) */
    g_fill(FL_X + 18, FL_Y + 15, 4, 20, FL_AMBER);
    g_textb(&F_LG, FL_X + 32, FL_Y + 34, "LUT", FL_WHITE, 0);

    /* right-hand counter: "3/6" while a row is active, "OFF" when the LUT is off
     * (lut17.c:5229-5242 builds the same two strings) */
    if (sel == 0) {
        cnt[pos++] = 'O'; cnt[pos++] = 'F'; cnt[pos++] = 'F'; cnt[pos] = 0;
        ccol = FL_MUTED;
    } else {
        pos = fl_num(cnt, 0, (int)sizeof cnt, sel);
        if (pos + 1 < (int)sizeof cnt) { cnt[pos++] = '/'; cnt[pos] = 0; }
        (void)fl_num(cnt, pos, (int)sizeof cnt, total - 1);
        ccol = FL_AMBER;
    }
    g_textb_r(&F_SM, FL_X + FL_W - 18, FL_Y + 30, cnt, ccol, 0);

    /* header divider (lut17.c:5253) */
    g_fill(FL_X + 16, FL_HEAD_Y, FL_W - 32, 1, FL_HAIR);
}

/* the visible catalog rows (lut17.c:5256-5298); 8 rows of 34 px since 2026-12-14 */
static void fl_rows(void)
{
    int v, total = fl_total(), sel = fl_row();
    for (v = 0; v < FL_ROWS; v++) {
        int vi = fl.scroll + v, ry, is_sel, tw;
        const char *label, *tag;
        unsigned lcol, tbg, tcol;
        if (vi >= total) break;
        ry = FL_LIST_Y + v * FL_ROW_H;
        is_sel = (vi == sel);
        label = fl_label(vi);
        tag = fl_tag(vi);
        if (is_sel) g_rrect(FL_X + 14, ry + 3, FL_W - 34, FL_ROW_H - 6, 7, FL_AMBER_BG);
        lcol = is_sel ? FL_DARK : (vi == 0 ? FL_MUTED : FL_WHITE);
        g_textb_fit(&F_SM, FL_X + 26, ry + 23, label, lcol, 0, FL_W - 122);
        tbg = is_sel ? FL_TAG_BGS : FL_TAG_BG;
        tcol = is_sel ? FL_DARK : FL_MUTED;
        g_rrect(FL_X + FL_W - 86, ry + 5, 52, 21, 5, tbg);
        tw = g_textb_w(&F_XS, tag, 0);
        g_textb(&F_XS, FL_X + FL_W - 86 + fl_div(52 - tw, 2), ry + 20, tag, tcol, 0);
    }
}

/* the thin scrollbar on the card's right edge (lut17.c:5300-5309) */
static void fl_scrollbar(void)
{
    int total = fl_total(), trk_x, trk_y, trk_h, th, max_sc, ty;
    if (total <= FL_ROWS) return;
    trk_x = FL_X + FL_W - 8;
    trk_y = FL_LIST_Y + 4;
    trk_h = FL_ROWS * FL_ROW_H - 8;
    g_rrect(trk_x, trk_y, 3, trk_h, 1, FL_TRACK);
    th = fl_div(trk_h * FL_ROWS, total);
    if (th < 28) th = 28;
    if (th > trk_h) th = trk_h;
    max_sc = total - FL_ROWS;
    ty = trk_y + fl_div((trk_h - th) * fl.scroll, max_sc);
    g_rrect(trk_x, ty, 3, th, 1, FL_AMBER_BG);
}

/* strength: label, percentage, 11-rung bar and knob (lut17.c:5311-5336).
 * Luminol's picker has a 0..100 slider; the payload's image side has rungs every 10 %
 * (nav_lut.h: rung 0..10 = 0/10/.../100 %), so the bar shows pct = rung * 10. */
static void fl_footer(void)
{
    unsigned rung = nav_lut_strength(), pct;
    char val[8];
    int pos, fill_w, knob_x, on;
    if (rung > 10u) rung = 10u;
    pct = rung * 10u;
    on = (fl_row() > 0);

    g_fill(FL_X + 16, FL_FOOT_Y, FL_W - 32, 1, FL_HAIR);
    g_textb(&F_XS, FL_X + 20, FL_FOOT_Y + 13, "LUT", FL_MUTED, 0);
    pos = fl_num(val, 0, (int)sizeof val, (int)pct);
    if (pos + 1 < (int)sizeof val) { val[pos++] = '%'; val[pos] = 0; }
    g_textb_r(&F_MDB, FL_X + FL_W - 20, FL_FOOT_Y + 16, val, on ? FL_AMBER : FL_MUTED, 0);

    g_rrect(FL_X + 20, FL_BAR_Y, FL_W - 40, 6, 3, FL_TRACK);
    fill_w = fl_div((FL_W - 40) * (int)pct, 100);
    if (fill_w > 0) {
        if (fill_w < 6) fill_w = 6;
        g_rrect(FL_X + 20, FL_BAR_Y, fill_w, 6, 3, on ? FL_AMBER : FL_OFF_DOT);
    }
    knob_x = FL_X + 20 + fill_w - 6;
    if (knob_x < FL_X + 18) knob_x = FL_X + 18;
    if (knob_x > FL_X + FL_W - 30) knob_x = FL_X + FL_W - 30;
    g_rrect(knob_x, FL_BAR_Y - 3, 12, 12, 6, FL_KNOB);
}

int nav_float_draw(int y0, int h)
{
    if (!fl.on) return 0;
    if (y0 >= FL_RECT_Y + FL_RECT_H || y0 + h <= FL_RECT_Y) return 0;
    fl_clear(y0, h, FL_RECT_X, FL_RECT_X + FL_RECT_W, FL_RECT_Y, FL_RECT_Y + FL_RECT_H);
    g_rrect(FL_RECT_X, FL_RECT_Y, FL_RECT_W, FL_RECT_H, 13, FL_EDGE);
    g_rrect(FL_X, FL_Y, FL_W, FL_H, 12, RGBA(0x0B, 0x0D, 0x12, nav_float_glass()));
    fl_header();
    fl_rows();
    fl_scrollbar();
    fl_footer();
    return 1;
}

int nav_float_probe_draw(int y0, int h)
{
    fl_rect r = fl.prect;
    if (!fl.probe) return 0;
    if (y0 >= r.y + r.h || y0 + h <= r.y) return 0;
    fl_clear(y0, h, r.x, r.x + r.w, r.y, r.y + r.h);
    g_fill(r.x, r.y, r.w, r.h, RGBA(0xF0, 0xAD, 0x14, fl.palpha));
    return 1;
}

void nav_float_rect(int *x0, int *x1, int *y0, int *y1)
{
    *x0 = FL_RECT_X; *x1 = FL_RECT_X + FL_RECT_W;
    *y0 = FL_RECT_Y; *y1 = FL_RECT_Y + FL_RECT_H;
}

void nav_float_probe_rect(int *x0, int *x1, int *y0, int *y1)
{
    *x0 = fl.prect.x; *x1 = fl.prect.x + fl.prect.w;
    *y0 = fl.prect.y; *y1 = fl.prect.y + fl.prect.h;
}

/* ===========================================================================
 * THE COMPOSITE: band buffer -> the buffer the firmware is about to scan out
 *
 * Why not g_present()?  g_present (gfx.c:362) converts a whole band and writes every one of
 * the 864 columns, including the transparent ones (it stores 0 there).  This card must not
 * touch a single pixel outside its own rectangle -- that property is asserted byte for byte
 * by test_nav_float.py -- so the conversion and the blend are done per pixel here, over the
 * card rectangle only.
 *
 * CACHE ORDER (navanav.c:782-800 does the same for the freeze path)
 *   before READING a row the GPU may have just written: clean+invalidate (plat_gx9.h:129)
 *   after  WRITING it:                                 clean only, then dsb sy
 * The span is rounded out to the 64 B cache line so no neighbour line is left stale.
 * ========================================================================= */
/* the panel is 864 wide; plat.h still says 720 because that is NOVA's design raster and
 * gfx_wide.c re-defines it for the renderer only.  This file needs the panel width. */
#define FL_SCR_W 864

/* NAV_FLOAT_HOST: the host test (test_nav_float.c) links this file against stub renderer
 * symbols.  The two cache calls are the only firmware entry points in it, so they become
 * no-ops there; the shipped build always takes the other branch.  Same convention as
 * nav_lut.c's NAV_LUT_HOST. */
#ifdef NAV_FLOAT_HOST
static inline void fl_flush(void *a, unsigned len) { (void)a; (void)len; }
static inline void fl_inv(void *a, unsigned len) { (void)a; (void)len; }
#else
static inline void fl_flush(void *a, unsigned len)
{
    plat_flush(a, len);
    __asm__ volatile ("dsb sy" ::: "memory");
}
/* clean+invalidate before READING a row the GPU may have just written (plat_gx9.h:129) */
static inline void fl_inv(void *a, unsigned len) { plat_dcache_clean_inv(a, len); }
#endif

unsigned nav_float_blit(unsigned base, unsigned stride, int band_y0, int band_h,
                        int x0, int x1, int ry0, int ry1, int mode, unsigned alpha)
{
    int y, lo, hi;
    unsigned n = 0;

    if (!base || !stride) return 0u;
    if (x0 < 0) x0 = 0;
    if (x1 > FL_SCR_W) x1 = FL_SCR_W;
    if (x1 <= x0) return 0u;
    lo = ry0 > band_y0 ? ry0 : band_y0;
    hi = ry1 < band_y0 + band_h ? ry1 : band_y0 + band_h;
    if (hi <= lo) return 0u;

    for (y = lo; y < hi; y++) {
        unsigned a0 = base + (unsigned)y * stride + (unsigned)x0 * 4u;
        unsigned a1 = base + (unsigned)y * stride + (unsigned)x1 * 4u;
        unsigned cl = a0 & ~63u, ch = (a1 + 63u) & ~63u;
        const u32 *s = g_row(y);
        u32 *d = (u32 *)a0;
        int i, cnt = x1 - x0;

        fl_inv((void *)cl, ch - cl);
        for (i = 0; i < cnt; i++) {
            u32 c = s[x0 + i];
            u32 sa = c >> 24;
            if (!sa) continue;                     /* transparent: the live pixel stays as it is */
            if (mode == 0) {
                /* hardware-alpha mode (FPROBE D): write the camera word with the probe alpha
                 * and let the display layer composite.  This is the experiment, not the
                 * shipping path -- the card uses mode 1. */
                u32 want = alpha ? alpha : sa;
                d[i] = ((c & 0x00FFFFFFu) << 8) | want;
            } else {
                d[i] = nav_float_mix_px(d[i], c);  /* software alpha, result alpha 255 */
            }
            n++;
        }
        fl_flush((void *)cl, ch - cl);
    }
    return n;
}
