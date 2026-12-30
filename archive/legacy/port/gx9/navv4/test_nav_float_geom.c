/* test_nav_float_geom.c -- host test for nav_float_geom.c (A3).
 *
 * Every expected number is transcribed from the A-route drawing code in nav_float.c:
 *   fl_header()     FL_X+18/FL_Y+15/4/20, FL_HEAD_Y, FL_X+32/FL_Y+34, FL_Y+30
 *   fl_rows()       FL_X+14, ry+3, FL_W-34, FL_ROW_H-6, r=7; FL_X+26, ry+23, FL_W-122;
 *                   FL_X+FL_W-86, ry+5, 52x21 r=5; tag text centred in 52
 *   fl_scrollbar()  FL_X+FL_W-8, FL_LIST_Y+4, 3 x (FL_ROWS*FL_ROW_H-8), r=1; th = h*8/total,
 *                   min 28; ty = y + (h-th)*scroll/(total-8)
 *   fl_footer()     FL_FOOT_Y, FL_X+20/FL_BAR_Y/FL_W-40/6 r=3; fill = 280*pct/100, min 6 when
 *                   positive; knob x = FL_X+20+fill-6 clamped to [FL_X+18, FL_X+FL_W-28]
 *
 * They are deliberately hard-coded here: if nav_float.c's layout changes, this test must be
 * updated with the camera-verified numbers, not silently follow the new code.
 *
 * 2026-12-14: 6x41 -> 8x34 (one page shows more LUTs), tag 25->21, label baseline 30->23,
 * glass alpha became runtime (FGLASS, default 148 = 70 % of the old 0xD4).
 */
#include <stdio.h>
#include "nav_float_geom.h"

static int checks, fails;

static void ck(int ok, const char *what)
{
    checks++;
    if (!ok) { fails++; printf("FAIL  %s\n", what); }
}

static void eq(int got, int want, const char *what)
{
    checks++;
    if (got != want) {
        fails++;
        printf("FAIL  %s: got %d want %d\n", what, got, want);
    }
}

static void rect(nfg_rect r, int x, int y, int w, int h, int rr, const char *what)
{
    checks++;
    if (r.x != x || r.y != y || r.w != w || r.h != h || r.r != rr) {
        fails++;
        printf("FAIL  %s: got (%d,%d,%d,%d,r=%d) want (%d,%d,%d,%d,r=%d)\n",
               what, r.x, r.y, r.w, r.h, r.r, x, y, w, h, rr);
    }
}

static void inside(nfg_rect r, int x0, int y0, int x1, int y1, const char *what)
{
    checks++;
    if (r.w <= 0 || r.h <= 0 || r.x < x0 || r.y < y0 || r.x + r.w > x1 || r.y + r.h > y1) {
        fails++;
        printf("FAIL  %s: (%d,%d,%d,%d) not inside (%d,%d)-(%d,%d)\n",
               what, r.x, r.y, r.w, r.h, x0, y0, x1, y1);
    }
}

int main(void)
{
    /* ---- card: Luminol's 376x432 at (24,76) scaled by 0.85, plus the 1 px frosted border */
    eq(FL_X, 20, "FL_X");
    eq(FL_Y, 56, "FL_Y");
    eq(FL_W, 320, "FL_W");
    eq(FL_H, 368, "FL_H");
    eq(FL_ROW_H, 34, "FL_ROW_H");
    eq(FL_ROWS, 8, "FL_ROWS");
    eq(FL_LIST_Y, 109, "FL_LIST_Y");
    eq(FL_FOOT_Y, 386, "FL_FOOT_Y");
    eq(FL_BAR_Y, 412, "FL_BAR_Y");
    eq(FL_HEAD_Y, 102, "FL_HEAD_Y");
    rect(nfg_card_frame(), 19, 55, 322, 370, 13, "card frame");
    rect(nfg_card_glass(), 20, 56, 320, 368, 12, "card glass");
    inside(nfg_card_frame(), 0, 0, 864, 480, "card frame inside the 864x480 panel");

    /* ---- header */
    rect(nfg_header_bar(), 38, 71, 4, 20, 0, "header accent bar");
    eq(nfg_header_divider_y(), 102, "header divider");
    eq(nfg_header_title_x(), 52, "title x");
    eq(nfg_header_title_baseline(), 90, "title baseline");
    eq(nfg_header_counter_baseline(), 86, "counter baseline");

    /* ---- eight catalog rows; slot 0 and slot 7 are the visible ends */
    rect(nfg_row_sel(0), 34, 112, 286, 28, 7, "row 0 selected background");
    rect(nfg_row_sel(7), 34, 350, 286, 28, 7, "row 7 selected background");
    rect(nfg_row_sel(-1), 0, 0, 0, 0, 0, "row -1 is empty");
    rect(nfg_row_sel(8), 0, 0, 0, 0, 0, "row 8 is empty");
    rect(nfg_row_tag(0), 254, 114, 52, 21, 5, "row 0 tag");
    rect(nfg_row_tag(7), 254, 352, 52, 21, 5, "row 7 tag");
    eq(nfg_row_label_x(), 46, "label x");
    eq(nfg_row_label_baseline(0), 132, "row 0 label baseline");
    eq(nfg_row_label_baseline(7), 370, "row 7 label baseline");
    eq(nfg_row_label_max_w(), 198, "label max width");
    eq(nfg_row_tag_baseline(0), 129, "row 0 tag baseline");
    eq(nfg_row_tag_baseline(7), 367, "row 7 tag baseline");
    eq(nfg_row_tag_text_x(10), 275, "a 10 px tag is centred in 52 px");
    eq(nfg_row_tag_text_x(52), 254, "a full-width tag starts at the background x");
    inside(nfg_row_sel(0), FL_X, FL_Y, FL_X + FL_W, FL_Y + FL_H, "row 0 inside the glass");
    inside(nfg_row_sel(7), FL_X, FL_Y, FL_X + FL_W, FL_Y + FL_H, "row 7 inside the glass");
    inside(nfg_row_tag(7), FL_X, FL_Y, FL_X + FL_W, FL_Y + FL_H, "row 7 tag inside the glass");

    /* ---- scrollbar: the window is 8 rows; 9 and 42 records are the two real cases */
    eq(nfg_scroll_max(8), 0, "8 records need no scroll");
    eq(nfg_scroll_max(9), 1, "9 records scroll by 1");
    eq(nfg_scroll_max(42), 34, "42 records scroll by 34");
    eq(nfg_scroll_clamp(42, -3), 0, "negative scroll clamps to 0");
    eq(nfg_scroll_clamp(42, 99), 34, "large scroll clamps to max");
    rect(nfg_scroll_track(8), 0, 0, 0, 0, 0, "no track for 8 records");
    rect(nfg_scroll_track(9), 332, 113, 3, 264, 1, "track for 9 records");
    rect(nfg_scroll_thumb(8, 0), 0, 0, 0, 0, 0, "no thumb for 8 records");
    rect(nfg_scroll_thumb(9, 0), 332, 113, 3, 234, 1, "9-record thumb at the top");
    rect(nfg_scroll_thumb(9, 1), 332, 143, 3, 234, 1, "9-record thumb at the bottom");
    rect(nfg_scroll_thumb(42, 0), 332, 113, 3, 50, 1, "42-record thumb at the top");
    rect(nfg_scroll_thumb(42, 17), 332, 220, 3, 50, 1, "42-record thumb at the middle");
    rect(nfg_scroll_thumb(42, 34), 332, 327, 3, 50, 1, "42-record thumb at the bottom");
    rect(nfg_scroll_thumb(42, 99), 332, 327, 3, 50, 1, "out-of-range scroll clamps");
    inside(nfg_scroll_track(42), FL_X, FL_Y, FL_X + FL_W, FL_Y + FL_H, "track inside the glass");

    /* ---- footer / strength: five rungs 0/25/50/75/100 % */
    eq(nfg_footer_divider_y(), 386, "footer divider");
    rect(nfg_footer_bar(), 40, 412, 280, 6, 3, "strength bar");
    eq(nfg_footer_fill_w(0), 0, "0 % fills nothing");
    eq(nfg_footer_fill_w(1), 6, "a tiny fill is widened to the 6 px knob radius");
    eq(nfg_footer_fill_w(25), 70, "25 % fill");
    eq(nfg_footer_fill_w(50), 140, "50 % fill");
    eq(nfg_footer_fill_w(100), 280, "100 % fill");
    eq(nfg_footer_fill_w(99), 277, "99 % fill");
    rect(nfg_footer_knob(0), 38, 409, 12, 12, 6, "knob at 0 %");
    rect(nfg_footer_knob(25), 104, 409, 12, 12, 6, "knob at 25 %");
    rect(nfg_footer_knob(50), 174, 409, 12, 12, 6, "knob at 50 %");
    rect(nfg_footer_knob(100), 310, 409, 12, 12, 6, "knob at 100 %");
    eq(nfg_footer_label_baseline(), 399, "footer label baseline");
    eq(nfg_footer_pct_baseline(), 402, "footer percentage baseline");
    inside(nfg_footer_bar(), FL_X, FL_Y, FL_X + FL_W, FL_Y + FL_H, "bar inside the glass");
    inside(nfg_footer_knob(0), FL_X, FL_Y, FL_X + FL_W, FL_Y + FL_H, "knob inside the glass");

    /* ---- the band clip nav_float_draw() uses (card y 55..425) */
    eq(nfg_intersects_card(0, 48), 0, "band 0..48 misses the card");
    eq(nfg_intersects_card(48, 48), 1, "band 48..96 touches the card");
    eq(nfg_intersects_card(424, 1), 1, "the last card row intersects");
    eq(nfg_intersects_card(425, 48), 0, "band starting at the bottom edge misses");
    eq(nfg_intersects_card(0, 480), 1, "the full panel intersects");

    printf("%d checks, %d failed\n", checks, fails);
    if (fails) {
        printf("FAIL\n");
        return 1;
    }
    printf("PASS -- the A-route card geometry (8 rows of 34 px) is pinned\n");
    return 0;
}
