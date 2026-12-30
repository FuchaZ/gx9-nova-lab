/* nav_float_geom.c -- pure integer geometry of the LUT floating card (A3).
 *
 * The formulas are transcribed from nav_float.c's verified A-route drawing code:
 *   fl_header()     accent bar / divider / title / counter
 *   fl_rows()       sel rrect, label, tag rrect and tag text
 *   fl_scrollbar()  track, thumb height and thumb position
 *   fl_footer()     divider, strength bar, fill and knob
 * No renderer, no firmware, no card I/O, no libc.  nfg_div() is the same repeated-subtraction
 * division as fl_div(), so the module can also be compiled for the freestanding ARM target.
 */
#include "nav_float_geom.h"

static int nfg_div(int n, int d)
{
    int q = 0;
    volatile int rn = n, rd = d;
    while (rn >= rd) { rn -= rd; q++; }
    return q;
}

static nfg_rect zero_rect(void)
{
    nfg_rect r;
    r.x = r.y = r.w = r.h = r.r = 0;
    return r;
}

static void clamp_pct(int *pct)
{
    if (*pct < 0) *pct = 0;
    if (*pct > 100) *pct = 100;
}

nfg_rect nfg_card_frame(void)
{
    nfg_rect r = { FL_RECT_X, FL_RECT_Y, FL_RECT_W, FL_RECT_H, 13 };
    return r;
}

nfg_rect nfg_card_glass(void)
{
    nfg_rect r = { FL_X, FL_Y, FL_W, FL_H, 12 };
    return r;
}

nfg_rect nfg_header_bar(void)
{
    nfg_rect r = { FL_X + 18, FL_Y + 15, 4, 20, 0 };
    return r;
}

int nfg_header_divider_y(void) { return FL_HEAD_Y; }
int nfg_header_title_x(void) { return FL_X + 32; }
int nfg_header_title_baseline(void) { return FL_Y + 34; }
int nfg_header_counter_baseline(void) { return FL_Y + 30; }

nfg_rect nfg_row_sel(int slot)
{
    nfg_rect r;
    if (slot < 0 || slot >= FL_ROWS) return zero_rect();
    r.x = FL_X + 14;
    r.y = FL_LIST_Y + slot * FL_ROW_H + 3;
    r.w = FL_W - 34;
    r.h = FL_ROW_H - 6;
    r.r = 7;
    return r;
}

nfg_rect nfg_row_tag(int slot)
{
    nfg_rect r;
    if (slot < 0 || slot >= FL_ROWS) return zero_rect();
    r.x = FL_X + FL_W - 86;
    r.y = FL_LIST_Y + slot * FL_ROW_H + 5;
    r.w = 52;
    r.h = 21;
    r.r = 5;
    return r;
}

int nfg_row_label_x(void) { return FL_X + 26; }
int nfg_row_label_baseline(int slot) { return FL_LIST_Y + slot * FL_ROW_H + 23; }
int nfg_row_label_max_w(void) { return FL_W - 122; }
int nfg_row_tag_baseline(int slot) { return FL_LIST_Y + slot * FL_ROW_H + 20; }

int nfg_row_tag_text_x(int tag_w)
{
    return FL_X + FL_W - 86 + nfg_div(52 - tag_w, 2);
}

static int nfg_track_h(void) { return FL_ROWS * FL_ROW_H - 8; }

nfg_rect nfg_scroll_track(int total)
{
    nfg_rect r;
    if (total <= FL_ROWS) return zero_rect();
    r.x = FL_X + FL_W - 8;
    r.y = FL_LIST_Y + 4;
    r.w = 3;
    r.h = nfg_track_h();
    r.r = 1;
    return r;
}

static int nfg_thumb_h(int total)
{
    int th;
    if (total <= FL_ROWS) return 0;
    th = nfg_div(nfg_track_h() * FL_ROWS, total);
    if (th < 28) th = 28;
    if (th > nfg_track_h()) th = nfg_track_h();
    return th;
}

int nfg_scroll_max(int total)
{
    return (total > FL_ROWS) ? total - FL_ROWS : 0;
}

int nfg_scroll_clamp(int total, int scroll)
{
    int max = nfg_scroll_max(total);
    if (scroll < 0) scroll = 0;
    if (scroll > max) scroll = max;
    return scroll;
}

nfg_rect nfg_scroll_thumb(int total, int scroll)
{
    nfg_rect r;
    int th, max, ty;
    if (total <= FL_ROWS) return zero_rect();
    th = nfg_thumb_h(total);
    max = nfg_scroll_max(total);
    scroll = nfg_scroll_clamp(total, scroll);
    ty = FL_LIST_Y + 4 + ((max > 0) ? nfg_div((nfg_track_h() - th) * scroll, max) : 0);
    r.x = FL_X + FL_W - 8;
    r.y = ty;
    r.w = 3;
    r.h = th;
    r.r = 1;
    return r;
}

int nfg_footer_divider_y(void) { return FL_FOOT_Y; }

nfg_rect nfg_footer_bar(void)
{
    nfg_rect r = { FL_X + 20, FL_BAR_Y, FL_W - 40, 6, 3 };
    return r;
}

int nfg_footer_fill_w(int pct)
{
    int w;
    clamp_pct(&pct);
    w = nfg_div((FL_W - 40) * pct, 100);
    if (w > 0 && w < 6) w = 6;
    return w;
}

nfg_rect nfg_footer_knob(int pct)
{
    nfg_rect r;
    int fill, x;
    clamp_pct(&pct);
    fill = nfg_footer_fill_w(pct);
    x = FL_X + 20 + fill - 6;
    if (x < FL_X + 18) x = FL_X + 18;
    if (x > FL_X + FL_W - 30) x = FL_X + FL_W - 30;
    r.x = x;
    r.y = FL_BAR_Y - 3;
    r.w = 12;
    r.h = 12;
    r.r = 6;
    return r;
}

int nfg_footer_label_baseline(void) { return FL_FOOT_Y + 13; }
int nfg_footer_pct_baseline(void) { return FL_FOOT_Y + 16; }

int nfg_intersects_card(int y0, int h)
{
    return !(y0 >= FL_RECT_Y + FL_RECT_H || y0 + h <= FL_RECT_Y);
}
