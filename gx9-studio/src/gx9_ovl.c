/* GX9 Electronic Spirit Level v8.4 (Minimalist Leica/Lumix + OM SYSTEM OM-1 Mk II / OM-3 Style!)
 *   - Mode 1 ("简约水平"): Minimalist center floating horizon bar with open subject center
 *   - Mode 2 ("双轴极简"): Minimalist dual-axis horizon + center pitch ticks
 *   - Mode 3 ("奥之心风格"): Authentic OM SYSTEM OM-1 Mk II / OM-3 peripheral dual-axis gauge:
 *       * Bottom-center horizontal roll bar (emerald green when level, amber-orange segmented tilt!)
 *       * Right-side vertical pitch ladder (emerald green when plumb, amber-orange segmented tilt!)
 *       * Leaves the ENTIRE center 4:3 frame 100% unobstructed for composition!
 */
#include "gx9_ovl.h"

#define OVL_RGBA(r, g, b, a) (((u32)(r) << 24) | ((u32)(g) << 16) | ((u32)(b) << 8) | (u32)(a))

static const char * const g_ovl_names[GX9_OVL_COUNT] = {
    "关闭", "简约水平", "双轴极简", "奥之心风格"
};

const char *gx9_ovl_name(u32 mode)
{
    return (mode < GX9_OVL_COUNT) ? g_ovl_names[mode] : "关闭";
}

/* Center minimalist bounding box (Modes 1 & 2) */
#define LVL_CX   432
#define LVL_CY   240
#define LVL_BX0  256u
#define LVL_BY0  184u
#define LVL_BW   352u
#define LVL_BH   112u

/* OM SYSTEM peripheral dual-axis bounding boxes (Mode 3 — unobstructed center composition!) */
/* Bottom horizontal roll gauge: centered x=432, y=384..414 (stays clear of bottom exposure strip y>422) */
#define OM_H_X0  264u
#define OM_H_Y0  378u
#define OM_H_W   336u
#define OM_H_H    34u

/* Right vertical pitch gauge: inside right edge of 4:3 live view (x=686..718, y=132..348) */
#define OM_V_X0  686u
#define OM_V_Y0  132u
#define OM_V_W    32u
#define OM_V_H   216u

static inline void ovl_put(u32 *fb, u32 stride_px, int x, int y, u32 col)
{
    if (x < 0 || y < 0 || x >= 864 || y >= 480) return;
    ((volatile u32 *)fb)[(u32)y * stride_px + (u32)x] = col;
}

static void ovl_rect(u32 *fb, u32 stride_px, int x0, int y0, int w, int h, u32 col)
{
    if (w <= 0 || h <= 0) return;
    int x1 = x0 + w, y1 = y0 + h;
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 > 864) x1 = 864;
    if (y1 > 480) y1 = 480;
    for (int y = y0; y < y1; y++) {
        volatile u32 *row = (volatile u32 *)fb + (u32)y * stride_px;
        for (int x = x0; x < x1; x++) row[x] = col;
    }
}

static void ovl_hline(u32 *fb, u32 stride_px, int x0, int x1, int y, u32 col)
{
    if (y < 0 || y >= 480) return;
    if (x0 < 0) x0 = 0;
    if (x1 >= 864) x1 = 863;
    volatile u32 *row = (volatile u32 *)fb + (u32)y * stride_px;
    for (int x = x0; x <= x1; x++) row[x] = col;
}

static void ovl_vline(u32 *fb, u32 stride_px, int x, int y0, int y1, u32 col)
{
    if (x < 0 || x >= 864) return;
    if (y0 < 0) y0 = 0;
    if (y1 >= 480) y1 = 479;
    volatile u32 *vfb = (volatile u32 *)fb;
    for (int y = y0; y <= y1; y++) vfb[(u32)y * stride_px + (u32)x] = col;
}

/* Fixed-point sin(deg) * 256 for 0..30 deg (zero-FPU) */
static int lvl_sin_q8(int deg10)
{
    static const u8 stab[31] = {
          0,  4,  9, 13, 18, 22, 27, 31, 36, 40,
         44, 49, 53, 57, 62, 66, 71, 75, 79, 83,
         88, 92, 96,100,104,108,112,116,120,124,128
    };
    int neg = (deg10 < 0);
    int a = neg ? -deg10 : deg10;
    if (a > 300) a = 300;
    int i = a / 10;
    int r = a % 10;
    int s = (int)stab[i];
    if (i < 30) s += (((int)stab[i + 1] - s) * r) / 10;
    return neg ? -s : s;
}

static void lvl_draw_line_aa(u32 *fb, u32 stride_px, int x0, int y0, int x1, int y1, u32 col, u32 sh_col)
{
    int dx = (x1 >= x0) ? (x1 - x0) : (x0 - x1);
    int dy = (y1 >= y0) ? (y1 - y0) : (y0 - y1);
    int sx = (x0 < x1) ? 1 : -1;
    int sy = (y0 < y1) ? 1 : -1;
    int err = dx - dy;
    for (;;) {
        ovl_put(fb, stride_px, x0, y0 + 2, sh_col);
        ovl_put(fb, stride_px, x0, y0,     col);
        ovl_put(fb, stride_px, x0, y0 + 1, col);
        if (x0 == x1 && y0 == y1) break;
        int e2 = err << 1;
        if (e2 > -dy) { err -= dy; x0 += sx; }
        if (e2 <  dx) { err += dx; y0 += sy; }
    }
}

/* OM SYSTEM OM-1 Mark II / OM-3 Style Dual-Axis Segmented Electronic Level Gauge:
 *   - Bottom Horizontal Roll Gauge: 13 crisp segmented cells (-6..0..+6) + center chevron markers
 *   - Right Vertical Pitch Gauge:   11 crisp segmented cells (+5..0..-5) + center chevron markers
 *   - Emerald Green when level (<= 0.8 deg), OM Signature Amber-Orange when tilted! */
static void render_om_system_level(u32 *fb, u32 stride_px, int roll_deg10, int pitch_deg10)
{
    u32 col_bg    = OVL_RGBA( 10,  12,  16, 152);
    u32 col_frm   = OVL_RGBA(224, 230, 240, 170);
    u32 col_tick  = OVL_RGBA(232, 238, 246, 210);
    u32 col_empty = OVL_RGBA( 46,  52,  64, 150);
    u32 col_green = OVL_RGBA( 48, 228, 122, 245); /* OM SYSTEM signature Emerald Level Lock */
    u32 col_amber = OVL_RGBA(255, 146,  28, 245); /* OM SYSTEM signature Amber-Orange Tilt */
    u32 col_sh    = OVL_RGBA(  8,  10,  14, 180);

    int abs_r = (roll_deg10  < 0) ? -roll_deg10  : roll_deg10;
    int abs_p = (pitch_deg10 < 0) ? -pitch_deg10 : pitch_deg10;
    int r_ok  = (abs_r <= 8);
    int p_ok  = (abs_p <= 8);

    /* === 1. Bottom Horizontal Roll Scale (centered at x=432, y=395) === */
    int hx = (int)OM_H_X0, hy = (int)OM_H_Y0, hw = (int)OM_H_W, hh = (int)OM_H_H;
    int hcx = hx + hw / 2; /* 432 */
    int hcy = hy + hh / 2; /* 395 */

    /* Subtle dark frosted backing capsule */
    ovl_rect(fb, stride_px, hx + 6, hy + 8, hw - 12, hh - 16, col_bg);
    ovl_hline(fb, stride_px, hx + 8, hx + hw - 9, hy + 8,      col_frm);
    ovl_hline(fb, stride_px, hx + 8, hx + hw - 9, hy + hh - 9, col_frm);
    ovl_vline(fb, stride_px, hx + 6, hy + 9, hy + hh - 10,     col_frm);
    ovl_vline(fb, stride_px, hx + hw - 7, hy + 9, hy + hh - 10, col_frm);

    /* Center top/bottom alignment chevron ticks (OM-1 Mk II signature zero-mark) */
    for (int d = 0; d < 5; d++) {
        ovl_hline(fb, stride_px, hcx - (4 - d), hcx + (4 - d), hy + 2 + d, r_ok ? col_green : col_tick);
        ovl_hline(fb, stride_px, hcx - (4 - d), hcx + (4 - d), hy + hh - 3 - d, r_ok ? col_green : col_tick);
    }

    /* 15 fine horizontal segments: index -7..+7 (each 18px + 2px gap = 20px pitch; center segment = 0) */
    int r_segs = (roll_deg10 + (roll_deg10 >= 0 ? 12 : -12)) / 25; /* 2.5 deg per segment */
    if (r_segs < -7) r_segs = -7;
    if (r_segs >  7) r_segs =  7;

    for (int s = -7; s <= 7; s++) {
        int sx = hcx + s * 20 - 8;
        int sw = 16;
        int sy = hcy - 4;
        int sh = 8;
        int lit = 0;
        u32 sc  = col_empty;
        if (r_ok) {
            if (s >= -1 && s <= 1) { lit = 1; sc = col_green; }
        } else {
            if (r_segs > 0 && s >= 0 && s <= r_segs) { lit = 1; sc = col_amber; }
            if (r_segs < 0 && s <= 0 && s >= r_segs) { lit = 1; sc = col_amber; }
        }
        ovl_rect(fb, stride_px, sx, sy, sw, sh, lit ? sc : col_empty);
        /* Fine scale tick markers at +-2, +-4, +-6 */
        if (s != 0 && ((s & 1) == 0)) {
            int tx = hcx + s * 20;
            ovl_vline(fb, stride_px, tx, hy + 4, hy + 7, col_tick);
            ovl_vline(fb, stride_px, tx, hy + hh - 8, hy + hh - 5, col_tick);
        }
    }

    /* === 2. Right Vertical Pitch Ladder (centered at x=702, y=240) === */
    int vx = (int)OM_V_X0, vy = (int)OM_V_Y0, vw = (int)OM_V_W, vh = (int)OM_V_H;
    int vcx = vx + vw / 2; /* 702 */
    int vcy = vy + vh / 2; /* 240 */

    ovl_rect(fb, stride_px, vx + 8, vy + 6, vw - 16, vh - 12, col_bg);
    ovl_vline(fb, stride_px, vx + 8,      vy + 8, vy + vh - 9, col_frm);
    ovl_vline(fb, stride_px, vx + vw - 9, vy + 8, vy + vh - 9, col_frm);
    ovl_hline(fb, stride_px, vx + 9, vx + vw - 10, vy + 6,      col_frm);
    ovl_hline(fb, stride_px, vx + 9, vx + vw - 10, vy + vh - 7, col_frm);

    /* Left/right center pitch alignment chevrons */
    for (int d = 0; d < 5; d++) {
        ovl_vline(fb, stride_px, vx + 2 + d,      vcy - (4 - d), vcy + (4 - d), p_ok ? col_green : col_tick);
        ovl_vline(fb, stride_px, vx + vw - 3 - d, vcy - (4 - d), vcy + (4 - d), p_ok ? col_green : col_tick);
    }

    /* 11 vertical pitch segments: index -5..+5 (16px pitch) */
    int p_segs = (pitch_deg10 + (pitch_deg10 >= 0 ? 12 : -12)) / 25;
    if (p_segs < -5) p_segs = -5;
    if (p_segs >  5) p_segs =  5;

    for (int s = -5; s <= 5; s++) {
        int sy = vcy + s * 17 - 6;
        int sh = 12;
        int sx = vcx - 4;
        int sw = 8;
        int lit = 0;
        u32 sc  = col_empty;
        if (p_ok) {
            if (s >= -1 && s <= 1) { lit = 1; sc = col_green; }
        } else {
            if (p_segs > 0 && s >= 0 && s <= p_segs) { lit = 1; sc = col_amber; }
            if (p_segs < 0 && s <= 0 && s >= p_segs) { lit = 1; sc = col_amber; }
        }
        ovl_rect(fb, stride_px, sx, sy, sw, sh, lit ? sc : col_empty);
        if (s != 0 && ((s & 1) == 0)) {
            int ty = vcy + s * 17;
            ovl_hline(fb, stride_px, vx + 4, vx + 7, ty, col_tick);
            ovl_hline(fb, stride_px, vx + vw - 8, vx + vw - 5, ty, col_tick);
        }
    }
    (void)col_sh;
}

void gx9_ovl_render_fb(u32 *fb, u32 stride_px, u32 mode, int roll_deg10, int pitch_deg10)
{
    if (!fb || mode == 0u || mode >= GX9_OVL_COUNT) return;

    if (mode == 3u) {
        render_om_system_level(fb, stride_px, roll_deg10, pitch_deg10);
        return;
    }

    int abs_r = (roll_deg10 < 0) ? -roll_deg10 : roll_deg10;
    int abs_p = (pitch_deg10 < 0) ? -pitch_deg10 : pitch_deg10;
    int is_level = (abs_r <= 8 && (mode == 1u || abs_p <= 8));

    u32 col_main = is_level ? OVL_RGBA(72, 224, 138, 232) : OVL_RGBA(246, 248, 252, 224);
    u32 col_ref  = OVL_RGBA(232, 236, 244, 150);
    u32 col_sh   = OVL_RGBA(12, 14, 18, 150);

    /* Minimalist outer fixed reference wings (left & right delicate hairline ticks) */
    ovl_hline(fb, stride_px, LVL_CX - 148, LVL_CX - 116, LVL_CY + 2, col_sh);
    ovl_hline(fb, stride_px, LVL_CX - 148, LVL_CX - 116, LVL_CY,     col_ref);
    ovl_hline(fb, stride_px, LVL_CX - 148, LVL_CX - 116, LVL_CY + 1, col_ref);

    ovl_hline(fb, stride_px, LVL_CX + 116, LVL_CX + 148, LVL_CY + 2, col_sh);
    ovl_hline(fb, stride_px, LVL_CX + 116, LVL_CX + 148, LVL_CY,     col_ref);
    ovl_hline(fb, stride_px, LVL_CX + 116, LVL_CX + 148, LVL_CY + 1, col_ref);

    ovl_vline(fb, stride_px, LVL_CX - 116, LVL_CY - 4, LVL_CY + 5, col_ref);
    ovl_vline(fb, stride_px, LVL_CX + 116, LVL_CY - 4, LVL_CY + 5, col_ref);

    int sin_q8 = lvl_sin_q8(roll_deg10);
    int py_off = (mode == 2u) ? ((pitch_deg10 * 3) / 10) : 0;
    if (py_off < -38) py_off = -38;
    if (py_off >  38) py_off =  38;

    int half_len = 96;
    int gap_in   = 18;
    int dy_outer = (half_len * sin_q8) >> 8;
    int dy_inner = (gap_in   * sin_q8) >> 8;

    lvl_draw_line_aa(fb, stride_px,
                     LVL_CX - half_len, LVL_CY + py_off - dy_outer,
                     LVL_CX - gap_in,   LVL_CY + py_off - dy_inner,
                     col_main, col_sh);
    lvl_draw_line_aa(fb, stride_px,
                     LVL_CX + gap_in,   LVL_CY + py_off + dy_inner,
                     LVL_CX + half_len, LVL_CY + py_off + dy_outer,
                     col_main, col_sh);

    ovl_hline(fb, stride_px, LVL_CX - 2, LVL_CX + 2, LVL_CY,     col_main);
    ovl_hline(fb, stride_px, LVL_CX - 2, LVL_CX + 2, LVL_CY + 1, col_main);

    if (mode == 2u) {
        ovl_hline(fb, stride_px, LVL_CX - 6, LVL_CX + 6, LVL_CY - 28, col_ref);
        ovl_hline(fb, stride_px, LVL_CX - 6, LVL_CX + 6, LVL_CY + 28, col_ref);
    }
}

#ifndef GX9_HOST_TEST
static void clear_rect_uc(u32 fb_uc, u32 bx, u32 by, u32 bw, u32 bh)
{
    for (u32 r = 0u; r < bh; r++) {
        volatile u32 *p = (volatile u32 *)(fb_uc + (by + r) * GX9_OSD_STRIDE + bx * 4u);
        for (u32 c = 0u; c < bw; c++) p[c] = 0u;
    }
}

static void paint_hw_uc(u32 fb_uc, u32 mode, int roll_deg10, int pitch_deg10)
{
    /* Direct UNCACHED DDR3 writes (identical to verified gx9-film-test gx9_ovl.c):
     * atomic per 32-bit pixel, zero L1/L2 cache aliasing with DMP OpenVG GPU! */
    gx9_ovl_render_fb((u32 *)fb_uc, GX9_OSD_WIDTH, mode, roll_deg10, pitch_deg10);
}
#endif

void gx9_ovl_draw_both_tilt(u32 mode, int roll_deg10, int pitch_deg10)
{
#ifndef GX9_HOST_TEST
    if (mode == 0u || mode >= GX9_OVL_COUNT) return;
    paint_hw_uc(GX9_OSD0 | GX9_OSD_UNCACHED_BIT, mode, roll_deg10, pitch_deg10);
    paint_hw_uc(GX9_OSD1 | GX9_OSD_UNCACHED_BIT, mode, roll_deg10, pitch_deg10);
    __asm__ volatile("dsb sy" ::: "memory");
#else
    (void)mode; (void)roll_deg10; (void)pitch_deg10;
#endif
}

void gx9_ovl_draw_both(u32 mode)
{
    gx9_ovl_draw_both_tilt(mode, 0, 0);
}

int gx9_ovl_intact_uncached(u32 mode)
{
#ifndef GX9_HOST_TEST
    if (mode == 0u || mode >= GX9_OVL_COUNT) return 1;
    u32 uc0 = GX9_OSD0 | GX9_OSD_UNCACHED_BIT;
    u32 uc1 = GX9_OSD1 | GX9_OSD_UNCACHED_BIT;
    u32 x0, y0, x1, y1;
    if (mode == 3u) {
        x0 = OM_H_X0 + (OM_H_W >> 1); y0 = OM_H_Y0 + (OM_H_H >> 1);
        x1 = OM_V_X0 + (OM_V_W >> 1); y1 = OM_V_Y0 + (OM_V_H >> 1);
    } else {
        x0 = (u32)(LVL_CX - 130); y0 = (u32)LVL_CY;
        x1 = (u32)(LVL_CX + 130); y1 = (u32)LVL_CY;
    }
    u32 o0 = y0 * GX9_OSD_STRIDE + x0 * 4u;
    u32 o1 = y1 * GX9_OSD_STRIDE + x1 * 4u;
    if (*(volatile u32 *)(uc0 + o0) == 0u || *(volatile u32 *)(uc1 + o0) == 0u) return 0;
    if (*(volatile u32 *)(uc0 + o1) == 0u || *(volatile u32 *)(uc1 + o1) == 0u) return 0;
    return 1;
#else
    (void)mode;
    return 1;
#endif
}

void gx9_ovl_clear_both(u32 mode)
{
#ifndef GX9_HOST_TEST
    u32 uc0 = GX9_OSD0 | GX9_OSD_UNCACHED_BIT;
    u32 uc1 = GX9_OSD1 | GX9_OSD_UNCACHED_BIT;
    if (mode == 3u) {
        clear_rect_uc(uc0, OM_H_X0, OM_H_Y0, OM_H_W, OM_H_H);
        clear_rect_uc(uc0, OM_V_X0, OM_V_Y0, OM_V_W, OM_V_H);
        clear_rect_uc(uc1, OM_H_X0, OM_H_Y0, OM_H_W, OM_H_H);
        clear_rect_uc(uc1, OM_V_X0, OM_V_Y0, OM_V_W, OM_V_H);
    } else {
        clear_rect_uc(uc0, LVL_BX0, LVL_BY0, LVL_BW, LVL_BH);
        clear_rect_uc(uc1, LVL_BX0, LVL_BY0, LVL_BW, LVL_BH);
    }
    __asm__ volatile("dsb sy" ::: "memory");
#else
    (void)mode;
#endif
}
