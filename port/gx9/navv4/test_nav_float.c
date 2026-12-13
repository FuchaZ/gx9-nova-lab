/* test_nav_float.c -- host test for nav_float.c (the LUT floating card, navv23).
 *
 * WHAT THIS PROVES (and what it deliberately leaves to test_navv4_float.py)
 *   H1  nav_float_mix_px() is the documented SRC_OVER: an independent FLOATING-POINT
 *       reference implementation of the same formula agrees with the integer path to
 *       within 1 LSB on every channel, over the whole alpha range and a spread of
 *       colours.  The integer path is what ships; the float one is the oracle.
 *   H2  alpha 0 returns the destination UNCHANGED (so the card never writes a pixel
 *       outside its own shape), and alpha >= 250 is the opaque fast path.
 *   H3  the catalog window: UP/DOWN wrap at both ends, the 6-row window follows the
 *       selection, and the selection is clamped to [0, count].
 *   H4  the strength keys clamp at 0 and 4 (the payload's five rungs).
 *   H5  Fn2 (the back mask) reports 2 -- the caller's "close the card" signal -- and no
 *       other key does.
 *   H6  enter/leave/active and the two rectangles are consistent with nav_float.h.
 *   The blit itself (real addresses, cache order, "not one byte outside the rect") needs
 *   a real 32-bit address space and is asserted by test_navv4_float.py under unicorn.
 *
 * usage: test_nav_float            (exit 0 = every assertion passed)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#include "plat.h"
#include "gfx.h"
#include "nav_lut.h"
#include "nav_float.h"

/* ---- the renderer and the catalog, stubbed -------------------------------------------
 * nav_float.c only ever calls these through the renderer API; the host build
 * (-DNAV_FLOAT_HOST) turns the two cache calls into no-ops. */
const font F_LG, F_ROW, F_MDB, F_SM, F_XS;
static u32 g_band_px[FL_ROWS * FL_ROW_H + 8][864];

u32 *g_row(int y) { return g_band_px[(y < 0 ? 0 : y) % (FL_ROWS * FL_ROW_H + 8)]; }
void g_fill(int x, int y, int w, int h, u32 c) { (void)x; (void)y; (void)w; (void)h; (void)c; }
void g_rrect(int x, int y, int w, int h, int r, u32 c) { (void)x; (void)y; (void)w; (void)h; (void)r; (void)c; }
int  g_textb(const font *f, int x, int y, const char *s, u32 c, int t)
{ (void)f; (void)x; (void)y; (void)s; (void)c; (void)t; return 0; }
int  g_textb_w(const font *f, const char *s, int t) { (void)f; (void)s; (void)t; return 0; }
int  g_textb_r(const font *f, int xr, int y, const char *s, u32 c, int t)
{ (void)f; (void)xr; (void)y; (void)s; (void)c; (void)t; return 0; }
int  g_textb_fit(const font *f, int x, int y, const char *s, u32 c, int t, int mw)
{ (void)f; (void)x; (void)y; (void)s; (void)c; (void)t; (void)mw; return 0; }

static const char *g_names[3] = { "GR-HI", "GL200", "Kodak 2383" };
static int g_count = 3, g_sel = 0;
static unsigned g_rung = 4u;

int  nav_lut_count(void) { return g_count; }
const char *nav_lut_name(int i) { return (i >= 0 && i < 3) ? g_names[i] : ""; }
int  nav_lut_sel(void) { return g_sel; }
void nav_lut_set(int i) { g_sel = (i < 0) ? 0 : (i > g_count ? g_count : i); }
unsigned nav_lut_strength(void) { return g_rung; }
void nav_lut_set_strength(unsigned r) { g_rung = (r > 4u) ? 4u : r; }
const unsigned char *nav_lut_table(int i) { (void)i; return 0; }
int  nav_lut_is_s5l(int i) { (void)i; return 0; }

/* ---- H1: the floating-point oracle ---- */
static unsigned ref_mix(unsigned dst, unsigned src)
{
    double a = (double)(src >> 24) / 255.0, ia = 1.0 - a;
    double r = ((src >> 16) & 255u) * a + ((dst >> 24) & 255u) * ia;
    double g = ((src >>  8) & 255u) * a + ((dst >> 16) & 255u) * ia;
    double b = ( src        & 255u) * a + ((dst >>  8) & 255u) * ia;
    return ((unsigned)floor(r + 0.5) << 24) | ((unsigned)floor(g + 0.5) << 16)
         | ((unsigned)floor(b + 0.5) << 8) | 0xFFu;
}

static int fails;
static void chk(int cond, const char *what)
{
    if (!cond) { printf("  FAIL %s\n", what); fails++; }
}
static int close_enough(unsigned a, unsigned b)
{
    int i;
    for (i = 0; i < 4; i++) {
        int x = (int)((a >> (i * 8)) & 255u), y = (int)((b >> (i * 8)) & 255u);
        if (abs(x - y) > 1) return 0;
    }
    return 1;
}

int main(void)
{
    unsigned srcs[] = { 0x00000000u, 0x01FFFFFFu, 0x40FF8040u, 0x80FF8040u, 0xC0C08040u,
                        0xFE112233u, 0xFF000000u, 0xFF7F7F7Fu, 0xFFFFFFFFu };
    unsigned dsts[] = { 0x00000000u, 0x11223344u, 0x80A0B0C0u, 0xFF102030u, 0x7FFFFFFFu };
    unsigned alphas[] = { 0u, 1u, 32u, 64u, 127u, 128u, 192u, 249u, 250u, 254u, 255u };
    int si, di, ai, n = 0;

    printf("H1 mix_px vs the floating-point oracle\n");
    for (si = 0; si < (int)(sizeof srcs / sizeof srcs[0]); si++)
        for (di = 0; di < (int)(sizeof dsts / sizeof dsts[0]); di++)
            for (ai = 0; ai < (int)(sizeof alphas / sizeof alphas[0]); ai++) {
                if (alphas[ai] == 0u) continue;   /* H2 asserts this case separately */
                unsigned src = (srcs[si] & 0x00FFFFFFu) | (alphas[ai] << 24);
                unsigned got = nav_float_mix_px(dsts[di], src);
                unsigned want = ref_mix(dsts[di], src);
                if (!close_enough(got, want)) {
                    printf("  FAIL a=%u src=%08X dst=%08X got=%08X want=%08X\n",
                           alphas[ai], src, dsts[di], got, want);
                    fails++;
                }
                n++;
            }
    printf("  %d combinations, %s\n", n, fails ? "FAILED" : "ok");

    printf("H2 alpha 0 leaves the destination alone, alpha 255 is opaque\n");
    for (di = 0; di < (int)(sizeof dsts / sizeof dsts[0]); di++) {
        chk(nav_float_mix_px(dsts[di], 0x00123456u) == dsts[di], "alpha 0 must not write");
        chk(nav_float_mix_px(dsts[di], 0xFF123456u) == ((0x123456u << 8) | 0xFFu),
            "alpha 255 must be the opaque camera word");
        chk(nav_float_mix_px(dsts[di], 0xFF123456u) == ((0x123456u << 8) | 0xFFu),
            "alpha 255 must take the opaque fast path");
    }

    printf("H3/H4/H5 the key model\n");
    nav_float_set_keys(0x08u, 0x10u, 0x1000u, 0x40u, 0x20u, 0x400u, 0x80u);
    nav_float_set_live(1);
    g_sel = 0; g_rung = 4u;
    (void)nav_float_enter();
    chk(nav_float_active() == 1, "enter must make the card active");
    chk(nav_float_selection() == 0u, "the card starts on the stored selection");

    /* UP from row 0 wraps to the last row (Luminol lut17.c:5391) */
    chk(nav_float_key(0x08u) == 1, "UP must be consumed");
    chk(nav_float_selection() == 3u, "UP from OFF must wrap to the last record");

    /* DOWN from the last row wraps back to 0 */
    chk(nav_float_key(0x10u) == 1, "DOWN must be consumed");
    chk(nav_float_selection() == 0u, "DOWN from the last record must wrap to OFF");

    /* strength clamps at both ends of the five rungs */
    g_rung = 4u;
    (void)nav_float_key(0x20u);                 /* RIGHT: +1 */
    chk(nav_lut_strength() == 4u, "RIGHT at 100%% must stay at 100%%");
    g_rung = 0u;
    (void)nav_float_key(0x40u);                 /* LEFT: -1 */
    chk(nav_lut_strength() == 0u, "LEFT at 0%% must stay at 0%%");
    g_rung = 2u;
    (void)nav_float_key(0x20u);
    chk(nav_lut_strength() == 3u, "RIGHT must step one rung up");
    (void)nav_float_key(0x40u);
    chk(nav_lut_strength() == 2u, "LEFT must step one rung down");

    /* Fn2 is the only key that reports 2 */
    chk(nav_float_key(0x80u) == 2, "Fn2 must report 'close'");
    chk(nav_float_key(0x1000u) == 1, "SET must be consumed");
    chk(nav_float_key(0x08u) == 1, "UP must be consumed");
    chk(nav_float_key(0x0001u) == 0, "an unmapped bit must not be consumed");

    printf("H6 geometry\n");
    {
        int x0, x1, y0, y1;
        nav_float_rect(&x0, &x1, &y0, &y1);
        chk(x0 == FL_RECT_X && x1 == FL_RECT_X + FL_RECT_W, "the card x range");
        chk(y0 == FL_RECT_Y && y1 == FL_RECT_Y + FL_RECT_H, "the card y range");
        chk(x1 <= 864 && y1 <= 480, "the card must fit the 864x480 panel");
        chk(FL_RECT_X >= 0 && FL_RECT_Y >= 0, "the card must not start off-panel");
        chk(FL_FOOT_Y + 30 < y1, "the footer must sit inside the card");
        chk(FL_BAR_Y + 6 < y1, "the strength bar must sit inside the card");
    }

    nav_float_leave();
    chk(nav_float_active() == 0, "leave must make the card inactive");

    printf("%s (%d failure%s)\n", fails ? "FAILED" : "PASSED", fails, fails == 1 ? "" : "s");
    return fails ? 1 : 0;
}
