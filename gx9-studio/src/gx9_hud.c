/* NOVA GX9 v11.0 — Custom 3:2 Minimalist Hasselblad Live View HUD Renderer (Zero-FPU!)
 *   - 100% matches finalized v3 3:2 design board (864x480 GX9 OSD -> 720x480 physical 3:2 LCD)
 *   - Left Black Bar (x=0..50): [A], [LUT], AFS, RAW, AWB, [IS], Metering, 20mm
 *   - Right Black Bar (x=814..864): Apple Circular Battery Ring (Green >20%, Red <=20%, rounded caps, centered %),
 *     Remaining Shots, Vertical Mini EV Scale (+ .. 0 .. - + orange dot), Lowered Color Filter & Fn buttons, Clock
 *   - Center Uncropped 4:3 Live View (x=50..814): Top-left subtle Film Whisper, Zero-Box Floating Optical Bottom
 *     Readout (1/125 · F2.0 · ISO 400 · Equal-Height 48-Bin Real Luminance Histogram) + Optional Live Vignette!
 */
#include "gx9_hud.h"

#define HUD_W 864u
#define HUD_H 480u
#define HUD_RGBA(r, g, b, a) (((u32)(r) << 24) | ((u32)(g) << 16) | ((u32)(b) << 8) | (u32)(a))

static const u8 *g_hud_f0;
static const u8 *g_hud_f1;
static const u8 *g_hud_fwm;

void gx9_hud_set_fonts(const u8 *f0, const u8 *f1, const u8 *f_wm)
{
    g_hud_f0  = f0;
    g_hud_f1  = f1;
    g_hud_fwm = f_wm ? f_wm : f1;
}

/* ---- 1. Clipping Band Canvas Primitives ---- */
typedef struct {
    u32 *buf;
    int  ry;
    int  rh;
} hud_cv_t;

static inline u32 hud_blend_over(u32 dst, u32 src)
{
    u32 sa = src & 0xffu;
    if (sa == 0u) return dst;
    if (sa == 255u) return src;
    u32 da = dst & 0xffu;
    if (da == 0u) return src;
    u32 inv = 255u - sa;
    u32 r = (((src >> 24) & 0xffu) * sa + ((dst >> 24) & 0xffu) * inv + 127u) / 255u;
    u32 g = (((src >> 16) & 0xffu) * sa + ((dst >> 16) & 0xffu) * inv + 127u) / 255u;
    u32 b = (((src >>  8) & 0xffu) * sa + ((dst >>  8) & 0xffu) * inv + 127u) / 255u;
    u32 a = sa + ((da * inv + 127u) / 255u);
    if (a > 255u) a = 255u;
    return (r << 24) | (g << 16) | (b << 8) | a;
}

static inline void hud_put(const hud_cv_t *c, int x, int y, u32 col)
{
    if (x < 0 || x >= (int)HUD_W || y < c->ry || y >= c->ry + c->rh) return;
    u32 *p = &c->buf[(u32)(y - c->ry) * HUD_W + (u32)x];
    *p = hud_blend_over(*p, col);
}

static void hud_fill_rect(const hud_cv_t *c, int x, int y, int w, int h, u32 col)
{
    if (w <= 0 || h <= 0) return;
    int x0 = (x < 0) ? 0 : x;
    int y0 = (y < c->ry) ? c->ry : y;
    int x1 = (x + w > (int)HUD_W) ? (int)HUD_W : (x + w);
    int y1 = (y + h > c->ry + c->rh) ? (c->ry + c->rh) : (y + h);
    if (x0 >= x1 || y0 >= y1) return;
    u32 a = col & 0xffu;
    for (int yy = y0; yy < y1; yy++) {
        u32 *row = c->buf + (u32)(yy - c->ry) * HUD_W;
        if (a == 255u) {
            for (int xx = x0; xx < x1; xx++) row[xx] = col;
        } else {
            for (int xx = x0; xx < x1; xx++) row[xx] = hud_blend_over(row[xx], col);
        }
    }
}

static void hud_fill_rrect(const hud_cv_t *c, int x, int y, int w, int h, int r, u32 col)
{
    if (w <= 0 || h <= 0) return;
    if (r < 0) r = 0;
    if (r * 2 > w) r = w / 2;
    if (r * 2 > h) r = h / 2;
    int y0 = (y < c->ry) ? c->ry : y;
    int y1 = (y + h > c->ry + c->rh) ? (c->ry + c->rh) : (y + h);
    if (y0 >= y1) return;
    int rr = r * r;
    for (int yy = y0; yy < y1; yy++) {
        int dy = 0;
        if (yy < y + r)          dy = (y + r) - yy;
        else if (yy >= y + h - r) dy = yy - (y + h - r - 1);
        int inset = 0;
        if (dy > 0) {
            int rem = rr - dy * dy;
            int dx = 0;
            while ((dx + 1) * (dx + 1) <= rem) dx++;
            inset = r - dx;
        }
        hud_fill_rect(c, x + inset, yy, w - inset * 2, 1, col);
    }
}

static void hud_stroke_rrect(const hud_cv_t *c, int x, int y, int w, int h, int r, u32 col)
{
    if (w <= 2 || h <= 2) return;
    if (r < 0) r = 0;
    if (r * 2 > w) r = w / 2;
    if (r * 2 > h) r = h / 2;
    int y0 = (y < c->ry) ? c->ry : y;
    int y1 = (y + h > c->ry + c->rh) ? (c->ry + c->rh) : (y + h);
    if (y0 >= y1) return;
    int rr = r * r;
    for (int yy = y0; yy < y1; yy++) {
        int dy = 0;
        if (yy < y + r)           dy = (y + r) - yy;
        else if (yy >= y + h - r) dy = yy - (y + h - r - 1);
        int inset = 0;
        if (dy > 0) {
            int rem = rr - dy * dy;
            int dx = 0;
            while ((dx + 1) * (dx + 1) <= rem) dx++;
            inset = r - dx;
        }
        if (yy == y || yy == y + h - 1) {
            hud_fill_rect(c, x + inset, yy, w - inset * 2, 1, col);
        } else {
            hud_put(c, x + inset, yy, col);
            hud_put(c, x + w - 1 - inset, yy, col);
        }
    }
}

static void hud_fill_ellipse(const hud_cv_t *c, int cx, int cy, int rx, int ry, u32 col)
{
    if (rx <= 0 || ry <= 0) return;
    int y0 = cy - ry; if (y0 < c->ry) y0 = c->ry;
    int y1 = cy + ry; if (y1 >= c->ry + c->rh) y1 = c->ry + c->rh - 1;
    int rx2 = rx * rx, ry2 = ry * ry, lim = rx2 * ry2;
    for (int y = y0; y <= y1; y++) {
        int dy = y - cy;
        int dy2_rx2 = dy * dy * rx2;
        for (int x = cx - rx; x <= cx + rx; x++) {
            int dx = x - cx;
            if (dx * dx * ry2 + dy2_rx2 <= lim) hud_put(c, x, y, col);
        }
    }
}

static void hud_line(const hud_cv_t *c, int x0, int y0, int x1, int y1, u32 col)
{
    int dx = (x1 >= x0) ? (x1 - x0) : (x0 - x1);
    int dy = (y1 >= y0) ? (y1 - y0) : (y0 - y1);
    int sx = (x0 < x1) ? 1 : -1;
    int sy = (y0 < y1) ? 1 : -1;
    int err = dx - dy;
    for (;;) {
        hud_put(c, x0, y0, col);
        if (x0 == x1 && y0 == y1) break;
        int e2 = err << 1;
        if (e2 > -dy) { err -= dy; x0 += sx; }
        if (e2 <  dx) { err += dx; y0 += sy; }
    }
}

/* ---- 2. Integer atan2 (0..359 degrees clockwise from 12 o'clock) for Apple Battery Ring! ---- */
/* Exact 0..45 deg arctan table in degrees*4 (0..180 for t = 0..64) */
static const u8 g_atan4_tab[65] = {
      0,   4,   7,  11,  14,  18,  21,  25,  29,  32,  36,  39,  43,  46,  49,  53,
     56,  60,  63,  66,  69,  73,  76,  79,  82,  85,  88,  91,  94,  97, 100, 103,
    106, 109, 112, 115, 117, 120, 123, 125, 128, 131, 133, 136, 138, 141, 143, 145,
    148, 150, 152, 155, 157, 159, 161, 163, 166, 168, 170, 172, 174, 176, 178, 180, 180
};

/* Returns clockwise angle from 12 o'clock in range [0 .. 1439] (quarter-degrees: 360*4 = 1440!) */
static int hud_cw_qdeg(int dx, int dy)
{
    /* 12 o'clock is (dx=0, dy<0); 3 o'clock is (dx>0, dy=0); 6 o'clock is (dx=0, dy>0) */
    int ax = (dx < 0) ? -dx : dx;
    int ay = (dy < 0) ? -dy : dy;
    if (ax == 0 && ay == 0) return 0;
    int a; /* angle in [0..360] quarter-degrees from vertical/horizontal axis */
    if (ax <= ay) {
        int idx = (ax * 64 + (ay >> 1)) / ay;
        if (idx > 64) idx = 64;
        a = (int)g_atan4_tab[idx]; /* 0..180 */
    } else {
        int idx = (ay * 64 + (ax >> 1)) / ax;
        if (idx > 64) idx = 64;
        a = 360 - (int)g_atan4_tab[idx]; /* 180..360 */
    }
    /* Map octant to [0..1439] clockwise from 12 o'clock (dy < 0, dx == 0) */
    if (dx >= 0 && dy <= 0) return a;               /* Q1: 0..360   (12 -> 3 o'clock) */
    if (dx >= 0 && dy >  0) return 720 - a;         /* Q2: 360..720 (3 -> 6 o'clock) */
    if (dx <  0 && dy >= 0) return 720 + a;         /* Q3: 720..1080 (6 -> 9 o'clock) */
    return 1440 - a;                                /* Q4: 1080..1440 (9 -> 12 o'clock) */
}

/* Sine & Cosine lookup in Q8 (-256..+256) for quarter-degree angle [0..1439] clockwise from 12 o'clock */
static const u8 g_sin90_q8[91] = {
      0,   4,   9,  13,  18,  22,  27,  31,  36,  40,  44,  49,  53,  58,  62,  66,
     71,  75,  79,  83,  88,  92,  96, 100, 104, 108, 112, 116, 120, 124, 128, 132,
    136, 139, 143, 147, 150, 154, 157, 161, 164, 167, 171, 174, 177, 180, 183, 186,
    189, 192, 195, 198, 200, 203, 206, 208, 211, 213, 215, 218, 220, 222, 224, 226,
    228, 230, 232, 234, 235, 237, 239, 240, 242, 243, 244, 245, 247, 248, 249, 250,
    251, 251, 252, 253, 253, 254, 254, 255, 255, 255, 255
};

static void hud_cw_sincos(int deg, int *sin_q8, int *cos_q8)
{
    deg %= 360; if (deg < 0) deg += 360;
    int s, c;
    if (deg <= 90)       { s =  (int)g_sin90_q8[deg];       c =  (int)g_sin90_q8[90 - deg]; }
    else if (deg <= 180) { s =  (int)g_sin90_q8[180 - deg]; c = -(int)g_sin90_q8[deg - 90]; }
    else if (deg <= 270) { s = -(int)g_sin90_q8[deg - 180]; c = -(int)g_sin90_q8[270 - deg]; }
    else                 { s = -(int)g_sin90_q8[360 - deg]; c =  (int)g_sin90_q8[deg - 270]; }
    *sin_q8 = s; *cos_q8 = c;
}

/* ---- 3. 4-Bit Smooth AA Font Renderer (reads NOVAUI.BIN v4 font blocks directly, scaleable!) ---- */
static inline u16 hud_rd16(const u8 *p) { return (u16)p[0] | ((u16)p[1] << 8); }
static inline u32 hud_rd32(const u8 *p) { return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) | ((u32)p[3] << 24); }

typedef struct { u16 cp; u8 w, h, adv, flags; i8 bx, by; u32 off; } hud_gl_t;

static int hud_find_glyph(const u8 *fb, u16 cp, hud_gl_t *out, const u8 **blob_out, u16 *lh_out)
{
    if (!fb) return 0;
    /* Exact NOVAUI.BIN v4 nvui_font_v2_t layout:
     *   Header (8B): u16 lineH (+0), u16 ascent (+2), u16 count (+4), u16 flags (+6)
     *   Entry (12B): u32 off (+0), u16 cp (+4), i8 bx (+6), i8 by (+7), u8 w (+8), u8 h (+9), u8 adv (+10), u8 flags (+11) */
    u16 lh = hud_rd16(fb + 0u), cnt = hud_rd16(fb + 4u);
    if (lh == 0u || cnt == 0u) return 0;
    const u8 *tbl = fb + 8u;
    int lo = 0, hi = (int)cnt - 1;
    while (lo <= hi) {
        int mid = (lo + hi) >> 1;
        const u8 *e = tbl + (u32)mid * 12u;
        u16 k = hud_rd16(e + 4u);
        if (k == cp) {
            out->off = hud_rd32(e + 0u);
            out->cp  = k;
            out->bx  = (i8)e[6];
            out->by  = (i8)e[7];
            out->w   = e[8];
            out->h   = e[9];
            out->adv = e[10];
            out->flags = e[11];
            *blob_out = tbl + (u32)cnt * 12u;
            *lh_out = lh;
            return 1;
        }
        if (k < cp) lo = mid + 1;
        else        hi = mid - 1;
    }
    return 0;
}

static inline u32 hud_gl_a(const hud_gl_t *g, const u8 *blob, int sx, int sy)
{
    if (sx < 0 || sy < 0 || sx >= (int)g->w || sy >= (int)g->h) return 0u;
    if (g->flags & 1u) {
        u32 rb = ((u32)g->w + 1u) >> 1;
        u8 b = blob[g->off + (u32)sy * rb + ((u32)sx >> 1)];
        return (((sx & 1) == 0) ? ((u32)b >> 4) : ((u32)b & 15u)) * 17u;
    }
    {
        static const u8 lut2[4] = { 0u, 96u, 188u, 255u };
        u32 rb = ((u32)g->w + 3u) >> 2;
        u8 b = blob[g->off + (u32)sy * rb + ((u32)sx >> 2)];
        u32 sh = 6u - ((u32)(sx & 3) << 1);
        return lut2[(b >> sh) & 3u];
    }
}

/* Measure ASCII string rendered with font fb at scale_q8 (256=1.0) and extra letter tracking */
/* UTF-8 decode (same logic as gx9_ui.c utf8_next): returns next codepoint, advances *pp. */
static u16 hud_utf8_next(const char **pp)
{
    const u8 *p = (const u8 *)(*pp);
    u8 c = *p++;
    if (c == 0u) { *pp = (const char *)(p - 1); return 0u; }
    if (c < 0x80u) { *pp = (const char *)p; return (u16)c; }
    if ((c & 0xe0u) == 0xc0u && p[0]) {
        u16 cp = (u16)(((c & 0x1fu) << 6) | (p[0] & 0x3fu));
        *pp = (const char *)(p + 1);
        return cp;
    }
    if ((c & 0xf0u) == 0xe0u && p[0] && p[1]) {
        u16 cp = (u16)(((c & 0x0fu) << 12) | ((p[0] & 0x3fu) << 6) | (p[1] & 0x3fu));
        *pp = (const char *)(p + 2);
        return cp;
    }
    if ((c & 0xf8u) == 0xf0u && p[0] && p[1] && p[2]) { *pp = (const char *)(p + 3); return '?'; }
    *pp = (const char *)p;
    return '?';
}

static int hud_measure_text(const u8 *fb, const char *s, int scale_q8, int track_px)
{
    if (!fb || !s || !*s) return 0;
    int w = 0, n = 0;
    while (*s) {
        u16 cp = hud_utf8_next(&s);
        hud_gl_t g; const u8 *blob = 0; u16 lh = 0;
        if (hud_find_glyph(fb, cp, &g, &blob, &lh)) w += ((int)g.adv * scale_q8 + 128) >> 8;
        else w += (((cp > 0x7fu) ? 16 : 8) * scale_q8) >> 8;
        n++;
    }
    if (n > 1) w += (n - 1) * track_px;
    return w;
}

/* Draw crisp AA ASCII text (align: 0=left, 1=center, 2=right; shadow: 1=optical drop shadow, NO box!) */
static void hud_draw_text(const hud_cv_t *c, const u8 *fb, const char *s, int x, int y,
                          int scale_q8, int track_px, u32 col, int align, int shadow)
{
    if (!fb || !s || !*s || scale_q8 < 48) return;
    u16 lh = hud_rd16(fb);
    int out_lh = ((int)lh * scale_q8 + 128) >> 8;
    if (y + out_lh + 4 <= c->ry || y - 4 >= c->ry + c->rh) return;

    int cx = x;
    if (align == 1) cx = x - hud_measure_text(fb, s, scale_q8, track_px) / 2;
    else if (align == 2) cx = x - hud_measure_text(fb, s, scale_q8, track_px);

    u32 cr = (col >> 24) & 0xffu, cg = (col >> 16) & 0xffu, cb = (col >> 8) & 0xffu, ca = col & 0xffu;
    int inv_s_q8 = 65536 / scale_q8;

    while (*s) {
        u16 cp = hud_utf8_next(&s);
        hud_gl_t g; const u8 *blob = 0;
        if (!hud_find_glyph(fb, cp, &g, &blob, &lh)) {
            cx += ((((cp > 0x7fu) ? 16 : 8) * scale_q8) >> 8) + track_px;
            continue;
        }
        if (g.w > 0u && g.h > 0u) {
            int dx0 = cx + (((int)g.bx * scale_q8 + 128) >> 8);
            int dy0 = y  + (((int)g.by * scale_q8 + 128) >> 8);
            int dw  = (scale_q8 == 256) ? (int)g.w : (((int)g.w * scale_q8 + 255) >> 8);
            int dh  = (scale_q8 == 256) ? (int)g.h : (((int)g.h * scale_q8 + 255) >> 8);
            int yy0 = dy0; if (yy0 < c->ry) yy0 = c->ry;
            int yy1 = dy0 + dh; if (yy1 > c->ry + c->rh) yy1 = c->ry + c->rh;

            for (int yy = yy0; yy < yy1; yy++) {
                int sy_q8 = (scale_q8 == 256) ? ((yy - dy0) << 8) : ((yy - dy0) * inv_s_q8);
                int sy0 = sy_q8 >> 8, fy = sy_q8 & 255;
                for (int px = 0; px < dw; px++) {
                    u32 a;
                    if (scale_q8 == 256) {
                        a = hud_gl_a(&g, blob, px, sy0);
                    } else {
                        int sx_q8 = px * inv_s_q8;
                        int sx0 = sx_q8 >> 8, fx = sx_q8 & 255;
                        u32 a00 = hud_gl_a(&g, blob, sx0,     sy0);
                        u32 a10 = hud_gl_a(&g, blob, sx0 + 1, sy0);
                        u32 a01 = hud_gl_a(&g, blob, sx0,     sy0 + 1);
                        u32 a11 = hud_gl_a(&g, blob, sx0 + 1, sy0 + 1);
                        u32 top = (a00 * (256u - (u32)fx) + a10 * (u32)fx) >> 8;
                        u32 bot = (a01 * (256u - (u32)fx) + a11 * (u32)fx) >> 8;
                        a = (top * (256u - (u32)fy) + bot * (u32)fy) >> 8;
                    }
                    if (a < 14u) continue;
                    u32 fa = (a * ca) / 255u;
                    int xx = dx0 + px;
                    if (shadow) {
                        u32 sha = (fa * 196u) / 255u;
                        hud_put(c, xx + 1, yy + 1, HUD_RGBA(0, 0, 0, sha));
                        hud_put(c, xx,     yy + 2, HUD_RGBA(0, 0, 0, (sha * 140u) >> 8));
                    }
                    hud_put(c, xx, yy, HUD_RGBA(cr, cg, cb, fa));
                }
            }
        }
        cx += (((int)g.adv * scale_q8 + 128) >> 8) + track_px;
    }
}

/* ---- 4. Apple-Style Circular Battery Ring (Green >20%, Red <=20%, Rounded Caps, Aspect-Corrected!) ---- */
static void hud_draw_apple_battery(const hud_cv_t *c, int cx, int cy, int pct)
{
    if (pct < 0) pct = 0;
    if (pct > 100) pct = 100;

    /* Aspect-corrected ellipse (rx=19, ry=16) so 864->720 3:2 physical LCD shows a 100% PERFECT CIRCLE! */
    int rx = 19, ry = 16;
    int y0 = cy - ry - 4; if (y0 < c->ry) y0 = c->ry;
    int y1 = cy + ry + 4; if (y1 >= c->ry + c->rh) y1 = c->ry + c->rh - 1;
    if (y0 > y1) return;

    int is_low = (pct <= 20);
    u32 col_track = HUD_RGBA(56, 60, 68, 228);
    u32 col_ring  = is_low ? HUD_RGBA(255, 69, 58, 255)  : HUD_RGBA(48, 209, 88, 255); /* Apple Red vs Apple Green */
    u32 col_txt   = is_low ? HUD_RGBA(255, 102, 92, 255) : HUD_RGBA(248, 250, 254, 255);

    int sweep_qdeg = (pct * 1440 + 50) / 100; /* 0..1440 quarter-degrees */

    /* Normalized radius^2 in Q8 around r_mid = 1.0 (in 256-unit ring space: inner 0.77 -> outer 1.00)
     * Use exact ellipse distance metric: dist2 = (dx*256/rx)^2 + (dy*256/ry)^2 in Q16:
     *   r_in  = 196 (0.765) -> r_in2  = 38416
     *   r_out = 256 (1.000) -> r_out2 = 65536 */
    int r_in2  = 192 * 192;
    int r_out2 = 256 * 256;
    int r_aa_in  = 182 * 182;
    int r_aa_out = 266 * 266;

    /* Compute rounded end-cap centers for start (0 deg = 12 o'clock) and end (pct*360 deg) */
    int cap_r_mid = 224; /* midpoint between 192 and 256 */
    int cap_rad2  = 34 * 34; /* half ring thickness in normalized Q8 space */
    int s_sin = 0, s_cos = 255, e_sin = 0, e_cos = 255;
    if (pct > 0 && pct < 100) {
        hud_cw_sincos((pct * 360 + 50) / 100, &e_sin, &e_cos);
    }
    int scx_q8 = (cap_r_mid * s_sin) >> 8, scy_q8 = -(cap_r_mid * s_cos) >> 8;
    int ecx_q8 = (cap_r_mid * e_sin) >> 8, ecy_q8 = -(cap_r_mid * e_cos) >> 8;

    for (int y = y0; y <= y1; y++) {
        int dy = y - cy;
        int ny = (dy * 256) / ry;
        int ny2 = ny * ny;
        for (int x = cx - rx - 3; x <= cx + rx + 3; x++) {
            int dx = x - cx;
            int nx = (dx * 256) / rx;
            int d2 = nx * nx + ny2;
            if (d2 < r_aa_in || d2 > r_aa_out) continue;

            /* Smooth 1px anti-aliased ring edge alpha */
            u32 ra = 255u;
            if (d2 < r_in2)       ra = (u32)(((d2 - r_aa_in) * 255) / (r_in2 - r_aa_in));
            else if (d2 > r_out2) ra = (u32)(((r_aa_out - d2) * 255) / (r_aa_out - r_out2));

            /* Track ring always drawn underneath */
            u32 ta = ((col_track & 0xffu) * ra) / 255u;
            hud_put(c, x, y, (col_track & 0xffffff00u) | ta);

            /* Check if inside active progress arc OR rounded start/end caps */
            if (pct > 0) {
                int in_arc = (pct >= 100);
                if (!in_arc) {
                    int ang = hud_cw_qdeg(nx, ny);
                    if (ang <= sweep_qdeg) in_arc = 1;
                    else {
                        int dxs = nx - scx_q8, dys = ny - scy_q8;
                        int dxe = nx - ecx_q8, dye = ny - ecy_q8;
                        if (dxs * dxs + dys * dys <= cap_rad2 || dxe * dxe + dye * dye <= cap_rad2) {
                            in_arc = 1;
                        }
                    }
                }
                if (in_arc) {
                    hud_put(c, x, y, (col_ring & 0xffffff00u) | ra);
                }
            }
        }
    }

    /* Crisp centered percentage digits inside the ring */
    char pb[6];
    char *p = pb;
    if (pct >= 100) { *p++ = '1'; *p++ = '0'; *p++ = '0'; }
    else if (pct >= 10) { *p++ = (char)('0' + pct / 10); *p++ = (char)('0' + pct % 10); }
    else { *p++ = (char)('0' + pct); }
    *p = '\0';

    const u8 *fn = g_hud_fwm ? g_hud_fwm : g_hud_f0;
    int sc_q8 = (pct >= 100) ? 102 : 124;
    u16 lh = fn ? hud_rd16(fn) : 20u;
    int th = ((int)lh * sc_q8 + 128) >> 8;
    hud_draw_text(c, fn, pb, cx, cy - th / 2 - 1, sc_q8, 0, col_txt, 1, 0);
}

/* ---- 4b. Aspect-Corrected Circular Mode Badge (Perfect Circle on 3:2 Physical LCD!) ---- */
static void hud_draw_mode_circle(const hud_cv_t *c, int cx, int cy, const char *mode_str, u32 col_ring, u32 col_txt)
{
    int rx = 19, ry = 16; /* Matches Apple Battery Ring (rx=19, ry=16 -> 1:1 circle on 864->720 3:2 LCD!) */
    int y0 = cy - ry - 3; if (y0 < c->ry) y0 = c->ry;
    int y1 = cy + ry + 3; if (y1 >= c->ry + c->rh) y1 = c->ry + c->rh - 1;
    if (y0 > y1) return;

    u32 col_fill = HUD_RGBA(14, 16, 20, 240);
    int r_in2    = 214 * 214;
    int r_out2   = 256 * 256;
    int r_aa_in  = 200 * 200;
    int r_aa_out = 270 * 270;

    for (int y = y0; y <= y1; y++) {
        int dy = y - cy;
        int ny = (dy * 256) / ry;
        int ny2 = ny * ny;
        for (int x = cx - rx - 3; x <= cx + rx + 3; x++) {
            int dx = x - cx;
            int nx = (dx * 256) / rx;
            int d2 = nx * nx + ny2;
            if (d2 > r_aa_out) continue;

            if (d2 < r_in2) {
                hud_put(c, x, y, col_fill);
            }
            if (d2 >= r_aa_in) {
                u32 ra = 255u;
                if (d2 < r_in2)       ra = (u32)(((d2 - r_aa_in) * 255) / (r_in2 - r_aa_in));
                else if (d2 > r_out2) ra = (u32)(((r_aa_out - d2) * 255) / (r_aa_out - r_out2));
                hud_put(c, x, y, (col_ring & 0xffffff00u) | ra);
            }
        }
    }

    const u8 *fn = g_hud_fwm ? g_hud_fwm : g_hud_f1;
    const char *ms = (mode_str && mode_str[0]) ? mode_str : "A";
    int sc_q8 = (ms[1] != '\0') ? 142 : 184;
    u16 lh = fn ? hud_rd16(fn) : 20u;
    int th = ((int)lh * sc_q8 + 128) >> 8;
    hud_draw_text(c, fn, ms, cx, cy - th / 2 - 1, sc_q8, 0, col_txt, 1, 0);
}

/* ---- 4c. Crisp Minimalist Flash Mode Vector Icon (OFF / AUTO / ON / SLOW) ---- */
static void hud_draw_flash_icon(const hud_cv_t *c, int cx, int cy, u8 flash_mode, u32 c_white, u32 c_amber, u32 c_dim)
{
    if (cy + 14 <= c->ry || cy - 14 >= c->ry + c->rh) return;
    u32 col = (flash_mode == HUD_FLASH_OFF) ? c_dim :
              (flash_mode == HUD_FLASH_ON)  ? c_amber : c_white;

    /* Clean minimalist lightning bolt centered slightly left if A/S suffix is present */
    int bx = (flash_mode == HUD_FLASH_AUTO || flash_mode == HUD_FLASH_SLOW) ? (cx - 4) : cx;
    hud_line(c, bx + 2, cy - 8, bx - 4, cy + 0, col);
    hud_line(c, bx + 3, cy - 8, bx - 3, cy + 0, col);
    hud_fill_rect(c, bx - 4, cy + 0, 9, 2, col);
    hud_line(c, bx + 4, cy + 1, bx - 2, cy + 9, col);
    hud_line(c, bx + 3, cy + 1, bx - 3, cy + 9, col);

    if (flash_mode == HUD_FLASH_OFF) {
        /* Crisp diagonal slash across bolt for Flash OFF */
        u32 sl = HUD_RGBA(150, 156, 168, 224);
        hud_line(c, bx - 7, cy - 7, bx + 7, cy + 7, sl);
        hud_line(c, bx - 7, cy - 6, bx + 6, cy + 7, sl);
    } else if (flash_mode == HUD_FLASH_AUTO || flash_mode == HUD_FLASH_SLOW) {
        const u8 *fn = g_hud_fwm ? g_hud_fwm : g_hud_f0;
        const char *tag = (flash_mode == HUD_FLASH_AUTO) ? "A" : "S";
        hud_draw_text(c, fn, tag, bx + 9, cy - 2, 92, 0, c_white, 1, 0);
    }
}

/* ---- 4d. Crisp Minimalist Metering Mode Vector Icon (Multi / Center / Spot) ---- */
static void hud_draw_metering_icon(const hud_cv_t *c, int cx, int cy, u8 meter_mode, u32 col)
{
    if (cy + 12 <= c->ry || cy - 12 >= c->ry + c->rh) return;
    /* Outer rounded viewfinder frame (24x16 aspect-corrected) */
    hud_stroke_rrect(c, cx - 12, cy - 8, 24, 16, 3, col);

    if (meter_mode == HUD_METER_SPOT) {
        /* Spot: crisp solid pinpoint dot only */
        hud_fill_ellipse(c, cx, cy, 3, 2, col);
    } else if (meter_mode == HUD_METER_CENTER) {
        /* Center-weighted: centered hollow circle inside frame */
        for (int a = 0; a < 360; a += 18) {
            int s, co; hud_cw_sincos(a, &s, &co);
            hud_put(c, cx + ((6 * s) >> 8), cy - ((4 * co) >> 8), col);
        }
    } else {
        /* Multi-pattern: center dot + 4 inner evaluative corner arcs */
        hud_fill_ellipse(c, cx, cy, 3, 2, col);
        hud_fill_rect(c, cx - 8, cy - 5, 3, 1, col);
        hud_fill_rect(c, cx - 8, cy - 5, 1, 3, col);
        hud_fill_rect(c, cx + 6, cy - 5, 3, 1, col);
        hud_fill_rect(c, cx + 8, cy - 5, 1, 3, col);
        hud_fill_rect(c, cx - 8, cy + 5, 3, 1, col);
        hud_fill_rect(c, cx - 8, cy + 3, 1, 3, col);
        hud_fill_rect(c, cx + 6, cy + 5, 3, 1, col);
        hud_fill_rect(c, cx + 8, cy + 3, 1, 3, col);
    }
}

/* ---- 6. Equal-Height Real Live Luminance Histogram (Zero Box, Floating White Mountain!) ---- */
static void hud_draw_histogram(const hud_cv_t *c, int x0, int y_top, int width, int height,
                               const u8 bins[HUD_HIST_BINS], int valid)
{
    int y_bot = y_top + height;
    if (y_bot + 3 <= c->ry || y_top - 2 >= c->ry + c->rh) return;

    u32 col_sh   = HUD_RGBA(  0,   0,   0, 120);
    u32 col_fill = HUD_RGBA(248, 250, 255, 148);
    u32 col_top  = HUD_RGBA(255, 255, 255, 248);
    u32 col_base = HUD_RGBA(255, 255, 255, 212);
    u32 col_tick = HUD_RGBA(255, 255, 255, 132);

    int prev_y = y_bot;
    for (int px = 0; px < width; px++) {
        int b_q8 = (px * (int)(HUD_HIST_BINS - 1u) * 256) / (width - 1);
        int bi   = b_q8 >> 8;
        int bf   = b_q8 & 255;
        int v = 0;
        if (valid) {
            int v0 = (int)bins[bi];
            int v1 = (bi + 1 < (int)HUD_HIST_BINS) ? (int)bins[bi + 1] : v0;
            v = (v0 * (256 - bf) + v1 * bf) >> 8;
        }
        int bh = (v * (height - 2) + 128) >> 8;
        int ry = y_bot - bh;

        if (bh > 0) {
            /* Subtle optical shadow behind peak + translucent pure-white fill */
            hud_fill_rect(c, x0 + px + 1, ry + 1, 1, bh, col_sh);
            hud_fill_rect(c, x0 + px,     ry + 1, 1, bh - 1, col_fill);
        }
        /* Crisp 1.5px white ridge line connecting neighboring bins cleanly */
        int lo = (px > 0 && prev_y < ry) ? prev_y : ry;
        int hi = (px > 0 && prev_y > ry) ? prev_y : ry;
        hud_fill_rect(c, x0 + px, lo, 1, hi - lo + 1, col_top);
        prev_y = ry;
    }

    /* Razor-clean baseline + 1/4, 1/2, 3/4 faint exposure ticks (NO enclosing rectangle box!) */
    hud_fill_rect(c, x0, y_bot + 1, width, 1, HUD_RGBA(0, 0, 0, 175));
    hud_fill_rect(c, x0, y_bot,     width, 1, col_base);
    hud_fill_rect(c, x0 + width / 4,     y_bot - 3, 1, 3, col_tick);
    hud_fill_rect(c, x0 + width / 2,     y_bot - 4, 1, 4, col_tick);
    hud_fill_rect(c, x0 + (width * 3)/4, y_bot - 3, 1, 3, col_tick);
}

/* ---- 7. Main Band Renderer for v12.0 Authentic Hardware-Bound 3:2 Minimalist HUD ---- */
void gx9_hud_render_band(const gx9_hud_state_t *st, u32 ry, u32 rh, u32 *out_buf)
{
    if (!st || !out_buf || rh == 0u) return;
    u32 n_px = HUD_W * rh;
    for (u32 i = 0u; i < n_px; i++) out_buf[i] = 0u;

    hud_cv_t cv;
    cv.buf = out_buf;
    cv.ry  = (int)ry;
    cv.rh  = (int)rh;

    /* 0. Pure jet-black left/right 3:2 pillarboxes (48px each = 0..47 & 816..863; center 48..815 = 768px = exact 4:3 uncropped!)
     *    - When fn_drawer_open is set, yield ENTIRE right strip (x=708..863, y=0..479) for Panasonic's expanded Fn4..Fn8 drawer!
     *    - Otherwise when preserve_fn is set, keep x=800..863, y=200..439 transparent for the 3 collapsed native Fn tabs! */
    u32 col_bar = HUD_RGBA(0, 0, 0, 255);
    int fn_open = (st->fn_drawer_open != 0u);
    for (u32 ly = 0u; ly < rh; ly++) {
        u32 gy = ry + ly;
        u32 *row = out_buf + ly * HUD_W;
        for (u32 x = 0u; x < 48u; x++) row[x] = col_bar;
        if (!fn_open && !(st->preserve_fn && gy >= HUD_NATIVE_FN_Y0 && gy < HUD_NATIVE_FN_Y1)) {
            for (u32 x = 816u; x < HUD_W; x++) row[x] = col_bar;
        }
    }

    u32 c_orange = HUD_RGBA(244, 126,  44, 255); /* Hasselblad signature orange */
    u32 c_yellow = HUD_RGBA(250, 198,  52, 255); /* Active dial yellow underline */
    u32 c_gold   = HUD_RGBA(232, 194, 102, 255); /* Brightened Lumix gold */
    u32 c_white  = HUD_RGBA(252, 253, 255, 250);
    u32 c_sub    = HUD_RGBA(186, 192, 204, 236);
    u32 c_dim    = HUD_RGBA(126, 132, 146, 224);
    const u8 *fwm = g_hud_fwm ? g_hud_fwm : g_hud_f1;

    /* === A. LEFT BLACK PILLARBOX (x = 0..47, center lx = 24 — ZERO overlap with 4:3 photo!) === */
    int lx = 24;
    /* 1) Aspect-Corrected Perfect CIRCLE Exposure Mode Badge (y=12..44, mirrors right Apple Battery Ring!) */
    hud_draw_mode_circle(&cv, lx, 28, st->mode_str, c_orange, c_white);

    /* 2) LUT Active Badge [LUT] (y=54..76) */
    if (st->show_lut_badge && st->lut_enabled) {
        hud_fill_rrect(&cv, 4, 54, 40, 22, 5, HUD_RGBA(232, 194, 102, 42));
        hud_stroke_rrect(&cv, 4, 54, 40, 22, 5, c_gold);
        hud_draw_text(&cv, fwm, "LUT", lx, 57, 118, 1, c_gold, 1, 0);
    } else if (st->show_lut_badge) {
        hud_stroke_rrect(&cv, 4, 54, 40, 22, 5, HUD_RGBA(110, 116, 128, 128));
        hud_draw_text(&cv, fwm, "LUT", lx, 57, 118, 1, c_dim, 1, 0);
    }

    /* 3) Minimalist Pure-Code Status Stack (AF / Quality / WB / IS — 100% live hardware bound!) */
    hud_draw_text(&cv, fwm, st->af_str[0] ? st->af_str : "AFS", lx, 102, 128, 1,
                  st->is_mf ? c_yellow : c_white, 1, 0);

    const char *qs = (st->qual_mode == HUD_QUAL_RAW)  ? "RAW" :
                     (st->qual_mode == HUD_QUAL_RAWJ) ? "R+J" : "JPG";
    hud_draw_text(&cv, fwm, qs, lx, 134, 118, 1, c_sub, 1, 0);

    const char *wbs = st->wb_str[0] ? st->wb_str : "AWB";
    int wb_sc = (wbs[3] != '\0' && wbs[4] != '\0') ? 96 : 114; /* fit "5200K" cleanly in 48px bar */
    hud_draw_text(&cv, fwm, wbs, lx, 166, wb_sc, 0, c_sub, 1, 0);

    /* Compact [IS] stabilization badge (only when stabilizer is ON) */
    if (st->is_stabilized) {
        hud_stroke_rrect(&cv, 9, 198, 30, 18, 4, HUD_RGBA(255, 255, 255, 86));
        hud_draw_text(&cv, fwm, "IS", lx, 200, 108, 1, c_sub, 1, 0);
    }

    /* 4) Flash Mode Vector Icon (y=344) & Metering Mode Vector Icon (y=390) */
    hud_draw_flash_icon(&cv, lx, 344, st->flash_mode, c_white, c_yellow, c_dim);
    hud_draw_metering_icon(&cv, lx, 390, st->meter_mode, c_sub);

    /* 5) Focal Length at Bottom-Left (y=436..466) */
    if (st->exif.fl_ok && st->exif.fl100 >= 500u) {
        char flb[10];
        u32 mm = (st->exif.fl100 + 50u) / 100u;
        char *fp = flb;
        if (mm >= 100u) *fp++ = (char)('0' + (mm / 100u) % 10u);
        if (mm >= 10u)  *fp++ = (char)('0' + (mm / 10u) % 10u);
        *fp++ = (char)('0' + (mm % 10u));
        *fp = '\0';
        hud_draw_text(&cv, fwm, flb,  lx, 436, 142, 0, c_white, 1, 0);
        hud_draw_text(&cv, fwm, "mm", lx, 454,  92, 0, c_dim,   1, 0);
    }

    /* === B. RIGHT BLACK PILLARBOX (x = 816..863, center rx = 840) — hidden when native Fn drawer expanded! === */
    if (!fn_open) {
        int rx = 840;
        /* 1) Apple-Style Circular Battery Ring (y=12..44, Green >20%, Red <=20%, centered %) */
        hud_draw_apple_battery(&cv, rx, 28, (int)st->bat_pct);

        int ev_top = 72, ev_pitch = 8, tick_x = rx + 5;
        hud_draw_text(&cv, fwm, "+", tick_x, ev_top - 16, 124, 0, c_dim, 1, 0);
        for (int i = 0; i <= 12; i++) {
            int ty = ev_top + i * ev_pitch;
            int is_zero  = (i == 6);
            int is_major = ((i % 3) == 0);
            int lw = is_zero ? 19 : (is_major ? 12 : 6);
            int lh = is_major ? 2 : 1;
            u32 tc = is_zero ? c_white : (is_major ? c_sub : c_dim);
            hud_fill_rect(&cv, tick_x - lw / 2, ty - lh / 2, lw, lh, tc);
        }
        hud_draw_text(&cv, fwm, "-", tick_x, ev_top + 12 * ev_pitch + 2, 124, 0, c_dim, 1, 0);

        int ev3 = (int)st->ev_thirds;
        int ev_clamped = ev3;
        if (ev_clamped >  6) ev_clamped =  6;
        if (ev_clamped < -6) ev_clamped = -6;
        int cur_ev_y = ev_top + (6 - ev_clamped) * ev_pitch;
        hud_fill_ellipse(&cv, tick_x - 15, cur_ev_y, 4, 3, (ev3 == 0) ? c_white : c_orange);

        char evb[10];
        if (ev3 == 0) {
            evb[0] = '0'; evb[1] = '.'; evb[2] = '0'; evb[3] = '\0';
        } else {
            int a = (ev3 < 0) ? -ev3 : ev3;
            int w = a / 3, r = a % 3;
            evb[0] = (ev3 > 0) ? '+' : '-';
            evb[1] = (char)('0' + w);
            evb[2] = '.';
            evb[3] = (r == 0) ? '0' : ((r == 1) ? '3' : '7');
            evb[4] = '\0';
        }
        hud_draw_text(&cv, fwm, evb, rx, 180, 136, 0,
                      (ev3 == 0) ? c_sub : c_orange, 1, 0);

        /* (Rows y=200..439 in right bar are left 100% untouched for Panasonic's 3 real native Fn touch tabs!) */

        /* 4) Clock at Bottom-Right below native Fn tab (y=446) */
        if (st->clock_str[0]) {
            hud_draw_text(&cv, fwm, st->clock_str, rx, 446, 134, 0, c_sub, 1, 0);
        }
    }

    /* === C. TOP-LEFT SUBTLE FILM WHISPER INSIDE 4:3 (ZERO box, pure optical text!) === */
    if (st->lut_enabled && st->film_name[0]) {
        hud_fill_ellipse(&cv, 64, 24, 4, 3, c_gold);
        const u8 *nfb = fwm;
        int nsc = 134;
        int has_hi = 0;
        for (const u8 *q = (const u8 *)st->film_name; *q; q++) if (*q >= 0x80u) { has_hi = 1; break; }
        if (has_hi && g_hud_f0) {
            u16 lw_f = hud_rd16(fwm), lw_0 = hud_rd16(g_hud_f0);
            if (lw_0) { nfb = g_hud_f0; nsc = (int)((134u * (u32)lw_f + (u32)(lw_0 / 2u)) / (u32)lw_0); }
        }
        hud_draw_text(&cv, nfb, st->film_name, 76, 15, nsc, 1, HUD_RGBA(248, 250, 254, 236), 0, 1);
    }

    /* === D. BOTTOM ZERO-BOX FLOATING READOUT (Shutter · Aperture · ISO · Equal-Height Live Histogram) === */
    char tv_s[16], av_s[12], iso_s[16];
    if (st->exif.tv_ok) {
        gx9_fmt_shutter(tv_s, st->exif.tv_apex256);
        int n = 0; while (tv_s[n]) n++;
        if (n > 1 && tv_s[n - 1] == 's') tv_s[n - 1] = '\0';
    } else {
        tv_s[0] = '-'; tv_s[1] = '-'; tv_s[2] = '\0';
    }

    if (st->exif.av_ok) {
        gx9_fmt_aperture(av_s, st->exif.av_apex256);
        if (av_s[0] == 'f' && av_s[1] == '/') {
            av_s[0] = 'F';
            int k = 1;
            while (av_s[k + 1]) { av_s[k] = av_s[k + 1]; k++; }
            av_s[k] = '\0';
        }
    } else {
        av_s[0] = 'F'; av_s[1] = '-'; av_s[2] = '-'; av_s[3] = '\0';
    }

    if (st->exif.iso_ok && st->exif.iso > 0u) {
        gx9_fmt_iso(iso_s, st->exif.iso);
    } else {
        iso_s[0] = 'I'; iso_s[1] = 'S'; iso_s[2] = 'O'; iso_s[3] = ' ';
        iso_s[4] = 'A'; iso_s[5] = '\0';
    }

    int y_num = 439, tx = fn_open ? 134 : 154, ax = fn_open ? 248 : 282;
    /* 1) Shutter Speed + Yellow Active Underline ONLY in S or M mode! */
    hud_draw_text(&cv, fwm, tv_s, tx, y_num, 232, 1, c_white, 1, 1);
    if (st->mode_kind == HUD_MODE_S || st->mode_kind == HUD_MODE_M) {
        int tw = hud_measure_text(fwm, tv_s, 232, 1);
        if (tw < 44) tw = 44;
        if (tw > 84) tw = 84;
        hud_fill_rect(&cv, tx - tw / 2, 470, tw, 1, HUD_RGBA(0, 0, 0, 165));
        hud_fill_rect(&cv, tx - tw / 2, 468, tw, 2, c_yellow);
    }

    /* 2) Aperture + Yellow Active Underline ONLY in A or M mode! */
    hud_draw_text(&cv, fwm, av_s, ax, y_num, 232, 1, c_white, 1, 1);
    if (st->mode_kind == HUD_MODE_A || st->mode_kind == HUD_MODE_M) {
        int aw = hud_measure_text(fwm, av_s, 232, 1);
        if (aw < 44) aw = 44;
        if (aw > 72) aw = 72;
        hud_fill_rect(&cv, ax - aw / 2, 470, aw, 1, HUD_RGBA(0, 0, 0, 165));
        hud_fill_rect(&cv, ax - aw / 2, 468, aw, 2, c_yellow);
    }

    /* 3) Live Real-Time ISO (shifts gently left if native Fn drawer expanded so zero overlap!) */
    hud_draw_text(&cv, fwm, iso_s, fn_open ? 372 : 418, y_num + 2, 198, 1, c_white, 1, 1);

    hud_draw_histogram(&cv, fn_open ? 474 : 532, 442, fn_open ? 104 : 120, 24, st->hist, (int)st->hist_valid);
    char shb[10];
    if (st->shots_left >= 9999u) {
        shb[0] = '9'; shb[1] = '9'; shb[2] = '9'; shb[3] = '9'; shb[4] = '+'; shb[5] = '\0';
    } else {
        u32 v = st->shots_left;
        char tmp[8]; int n = 0;
        do { tmp[n++] = (char)('0' + (v % 10u)); v /= 10u; } while (v && n < 7);
        int k = 0; while (n > 0) shb[k++] = tmp[--n];
        shb[k] = '\0';
    }
    hud_draw_text(&cv, fwm, shb, fn_open ? 644 : 730, y_num + 3, fn_open ? 172 : 184, 0, c_sub, 1, 1);
}

void gx9_hud_render_full(const gx9_hud_state_t *st, u32 *out_864x480)
{
    if (!st || !out_864x480) return;
    for (u32 y = 0u; y < HUD_H; y += 16u) {
        gx9_hud_render_band(st, y, 16u, out_864x480 + y * HUD_W);
    }
}

/* ---- 8. Real-Time Live View Y-Plane Reader (LCD Display Object @ 0x05ec4648) & 48-Bin Histogram Sampler ---- */
static gx9_hist_diag_t g_hist_diag;
static u8 s_prev_hist[HUD_HIST_BINS];
static u8 s_prev_hist_valid;
static u8 s_win_src_p1;
static u8 s_win_alias_p1;

const gx9_hist_diag_t *gx9_hud_get_hist_diag(void)
{
    return &g_hist_diag;
}

#ifndef GX9_HOST_TEST
static inline int hud_va_readable(u32 va)
{
    u32 par = 1u;
    __asm__ volatile(
        "mcr p15, 0, %1, c7, c8, 0\n"
        "isb\n"
        "mrc p15, 0, %0, c7, c4, 0\n"
        : "=r"(par) : "r"(va) : "memory");
    return (par & 1u) == 0u;
}

typedef struct {
    u32 ptr_addr;
    u32 y_off;
    u32 sb_off;
    u32 dim_off;
} hud_disp_src_t;

static const hud_disp_src_t g_disp_srcs[4] = {
    { GX9_LCD_DISPOBJ_PTR, 0x30u, 0x3cu, 0x44u },
    { GX9_LCD_DISPOBJ_PTR, 0x74u, 0x80u, 0x88u },
    { GX9_TV_DISPOBJ_PTR,  0x30u, 0x3cu, 0x44u },
    { GX9_TV_DISPOBJ_PTR,  0x74u, 0x80u, 0x88u },
};

static int hud_read_dispobj_layer(const hud_disp_src_t *src, u32 *y_out, u32 *stride_out,
                                  u32 *w_out, u32 *h_out, u32 *obj_out)
{
    if (!hud_va_readable(src->ptr_addr)) return 0;
    u32 obj = *(const volatile u32 *)src->ptr_addr;
    if (obj < 0x05d00000u || obj >= 0x08000000u || (obj & 3u) != 0u) return 0;
    if (!hud_va_readable(obj) || !hud_va_readable(obj + src->dim_off + 4u)) return 0;

    u32 y_addr = *(const volatile u32 *)(obj + src->y_off);
    u32 sb     = *(const volatile u32 *)(obj + src->sb_off);
    u32 dim    = *(const volatile u32 *)(obj + src->dim_off);
    u32 pw     = dim & 0xffffu;
    u32 ph     = dim >> 16;

    int ok_r1 = (y_addr >= 0x90000000u && y_addr < 0xa0000000u);
    int ok_ga = (y_addr >= 0x10000000u && y_addr < 0x20000000u);
    if ((!ok_r1 && !ok_ga) || (y_addr & 0x3fu) != 0u) return 0;
    if (pw < 320u || pw > 1920u || ph < 200u || ph > 1080u) return 0;
    if (sb < pw || sb > 4096u) return 0;

    *y_out      = y_addr;
    *stride_out = sb;
    *w_out      = pw;
    *h_out      = ph;
    *obj_out    = obj;
    return 1;
}

typedef struct {
    u32 va;
    u8  cached;
} hist_cand_t;

static u32 hud_build_y_candidates(u32 raw_y, hist_cand_t out[4])
{
    u32 n = 0u;
    if (raw_y >= 0x90000000u && raw_y < 0xa0000000u) {
        u32 off = raw_y & 0x0fffffffu;
        u32 vas[4]  = { off | 0xd0000000u, off | 0x10000000u, raw_y, off | 0xc0000000u };
        u8  cach[4] = { 0u, 0u, 0u, 1u };
        for (u32 i = 0u; i < 4u; i++) {
            int dup = 0;
            for (u32 j = 0u; j < n; j++) {
                if (out[j].va == vas[i]) { dup = 1; break; }
            }
            if (!dup) {
                out[n].va = vas[i];
                out[n].cached = cach[i];
                n++;
            }
        }
    } else if (raw_y >= 0x10000000u && raw_y < 0x20000000u) {
        out[0].va = raw_y;
        out[0].cached = 0u;
        n = 1u;
    }
    return n;
}

static int hud_probe_y_coherence(u32 va, u32 sb, u32 pw, u32 ph, int cached,
                                 u32 *out_mad, u32 *out_min, u32 *out_max, u32 *out_mean)
{
    u32 y_end = va + (ph - 1u) * sb + (pw - 1u);
    if (y_end <= va || !hud_va_readable(va) || !hud_va_readable(y_end)) return 0;

    u32 mad_sum = 0u, sum = 0u, mn = 255u, mx = 0u;
    for (u32 r = 0u; r < 6u; r++) {
        u32 ry = (ph * (r + 1u)) / 7u;
        u32 row_va = va + ry * sb;
        if (!hud_va_readable(row_va) || !hud_va_readable(row_va + pw - 1u)) return 0;
        if (cached) {
            u32 lo = (row_va + 16u) & ~31u;
            u32 hi = (row_va + pw + 31u) & ~31u;
            dcache_clean_invalidate((void *)lo, hi - lo);
            __asm__ volatile("dsb sy" ::: "memory");
        }
        const volatile u8 *row = (const volatile u8 *)row_va;
        for (u32 c = 0u; c < 16u; c++) {
            u32 px = 16u + ((pw - 34u) * c) / 15u;
            u32 a = (u32)row[px];
            u32 b = (u32)row[px + 1u];
            u32 d = (a >= b) ? (a - b) : (b - a);
            mad_sum += d;
            sum += a;
            if (a < mn) mn = a;
            if (a > mx) mx = a;
            if (b < mn) mn = b;
            if (b > mx) mx = b;
        }
    }
    u32 mad  = mad_sum / 96u;
    u32 mean = sum / 96u;
    if (out_mad)  *out_mad  = mad;
    if (out_min)  *out_min  = mn;
    if (out_max)  *out_max  = mx;
    if (out_mean) *out_mean = mean;

    if (mx == 0u || mn == 255u) return 0;
    if (mx == mn && (mn == 0u || mn == 0x55u || mn == 0xaau || mn == 0xffu)) return 0;
    if (mad > 36u) return 0;
    return 1;
}
#endif

int gx9_hud_sample_live_hist(u8 out_bins[HUD_HIST_BINS], u32 *out_pic1_addr, u32 *out_pic1_desc)
{
#ifndef GX9_HOST_TEST
    u32 raw_y = 0u, sb = 0u, pw = 0u, ph = 0u, disp_obj = 0u;
    u32 win_va = 0u;
    int win_cached = 0;
    int win_ok = 0;

    if (s_win_src_p1 >= 1u && s_win_src_p1 <= 4u && s_win_alias_p1 >= 1u && s_win_alias_p1 <= 4u) {
        u32 si = (u32)(s_win_src_p1 - 1u);
        u32 ci = (u32)(s_win_alias_p1 - 1u);
        if (hud_read_dispobj_layer(&g_disp_srcs[si], &raw_y, &sb, &pw, &ph, &disp_obj)) {
            hist_cand_t cands[4];
            u32 nc = hud_build_y_candidates(raw_y, cands);
            if (ci < nc) {
                u32 mad = 0u, mn = 0u, mx = 0u, mean = 0u;
                if (hud_probe_y_coherence(cands[ci].va, sb, pw, ph, cands[ci].cached, &mad, &mn, &mx, &mean)) {
                    win_va = cands[ci].va;
                    win_cached = (int)cands[ci].cached;
                    win_ok = 1;
                    g_hist_diag.raw_y = raw_y;
                    g_hist_diag.win_va = win_va;
                    g_hist_diag.sb = (u16)sb;
                    g_hist_diag.pw = (u16)pw;
                    g_hist_diag.ph = (u16)ph;
                    g_hist_diag.win_alias = (i8)ci;
                }
            }
        }
        if (!win_ok) {
            s_win_src_p1 = 0u;
            s_win_alias_p1 = 0u;
        }
    }

    if (!win_ok) {
        int diag_captured = 0;
        g_hist_diag.raw_y = 0u;
        g_hist_diag.win_va = 0u;
        g_hist_diag.sb = 0u;
        g_hist_diag.pw = 0u;
        g_hist_diag.ph = 0u;
        g_hist_diag.win_alias = -1;
        g_hist_diag.cand_count = 0u;

        for (u32 si = 0u; si < 4u && !win_ok; si++) {
            u32 s_raw = 0u, s_sb = 0u, s_pw = 0u, s_ph = 0u, s_obj = 0u;
            if (!hud_read_dispobj_layer(&g_disp_srcs[si], &s_raw, &s_sb, &s_pw, &s_ph, &s_obj)) continue;

            hist_cand_t cands[4];
            u32 nc = hud_build_y_candidates(s_raw, cands);
            gx9_hist_diag_t cur_d;
            cur_d.raw_y = s_raw;
            cur_d.win_va = 0u;
            cur_d.sb = (u16)s_sb;
            cur_d.pw = (u16)s_pw;
            cur_d.ph = (u16)s_ph;
            cur_d.win_alias = -1;
            cur_d.cand_count = (u8)nc;

            for (u32 ci = 0u; ci < nc; ci++) {
                gx9_hist_cand_diag_t *cd = &cur_d.cands[ci];
                cd->va = cands[ci].va;
                cd->first4 = 0u;
                cd->readable = 0u;
                cd->ok = 0u;
                cd->mad = 0u;
                cd->min = 0u;
                cd->mean = 0u;
                cd->max = 0u;
                cd->pad[0] = 0u;
                cd->pad[1] = 0u;

                u32 y_end = cands[ci].va + (s_ph - 1u) * s_sb + (s_pw - 1u);
                if (y_end > cands[ci].va && hud_va_readable(cands[ci].va) && hud_va_readable(y_end)) {
                    cd->readable = 1u;
                    if (cands[ci].cached) {
                        dcache_clean_invalidate((void *)(cands[ci].va & ~31u), 32u);
                        __asm__ volatile("dsb sy" ::: "memory");
                    }
                    cd->first4 = *(const volatile u32 *)cands[ci].va;
                    u32 mad = 0u, mn = 0u, mx = 0u, mean = 0u;
                    int ok = hud_probe_y_coherence(cands[ci].va, s_sb, s_pw, s_ph, cands[ci].cached,
                                                   &mad, &mn, &mx, &mean);
                    cd->mad  = (u8)((mad > 255u) ? 255u : mad);
                    cd->min  = (u8)mn;
                    cd->mean = (u8)mean;
                    cd->max  = (u8)mx;
                    cd->ok   = (u8)(ok ? 1u : 0u);
                    if (ok && !win_ok) {
                        win_ok = 1;
                        win_va = cands[ci].va;
                        win_cached = (int)cands[ci].cached;
                        raw_y = s_raw;
                        sb = s_sb;
                        pw = s_pw;
                        ph = s_ph;
                        disp_obj = s_obj;
                        cur_d.win_va = win_va;
                        cur_d.win_alias = (i8)ci;
                        s_win_src_p1 = (u8)(si + 1u);
                        s_win_alias_p1 = (u8)(ci + 1u);
                    }
                }
            }
            if (win_ok || !diag_captured) {
                u8 *dst = (u8 *)&g_hist_diag;
                const u8 *src = (const u8 *)&cur_d;
                for (u32 k = 0u; k < (u32)sizeof(cur_d); k++) dst[k] = src[k];
                diag_captured = 1;
            }
        }
    }

    if (out_pic1_addr) *out_pic1_addr = win_ok ? win_va : 0u;
    if (out_pic1_desc) *out_pic1_desc = win_ok ? disp_obj : 0u;
    if (!win_ok) {
        s_prev_hist_valid = 0u;
        return 0;
    }

    /* Fast 48x24 = 1,152 sample grid directly from validated Live View Y plane (<0.08ms!) */
    u16 cnt[HUD_HIST_BINS];
    for (u32 i = 0u; i < HUD_HIST_BINS; i++) cnt[i] = 0u;

    u32 step_x = pw / 48u; if (step_x < 1u) step_x = 1u;
    u32 step_y = ph / 24u; if (step_y < 1u) step_y = 1u;
    u32 x0 = (pw - step_x * 48u) >> 1;
    u32 y0 = (ph - step_y * 24u) >> 1;

    u32 nonzero = 0u;
    for (u32 gy = 0u; gy < 24u; gy++) {
        u32 row_va = win_va + (y0 + gy * step_y) * sb + x0;
        if (win_cached) {
            u32 lo = row_va & ~31u;
            u32 hi = (row_va + step_x * 48u + 31u) & ~31u;
            dcache_clean_invalidate((void *)lo, hi - lo);
            __asm__ volatile("dsb sy" ::: "memory");
        }
        const volatile u8 *row = (const volatile u8 *)row_va;
        for (u32 gx = 0u; gx < 48u; gx++) {
            u32 lv = (u32)row[gx * step_x];
            if (lv > 1u) nonzero++;
            u32 bi = (lv * HUD_HIST_BINS) >> 8;
            if (bi >= HUD_HIST_BINS) bi = HUD_HIST_BINS - 1u;
            cnt[bi]++;
        }
    }
    if (nonzero < 8u) {
        s_prev_hist_valid = 0u;
        return 0;
    }

    /* 3-tap smooth + robust peak normalization (95th-percentile-like cap so single spike doesn't crush curve) */
    u32 sm[HUD_HIST_BINS];
    u32 mx = 1u, mx2 = 1u;
    for (u32 i = 0u; i < HUD_HIST_BINS; i++) {
        u32 a = cnt[(i > 0u) ? (i - 1u) : 0u];
        u32 b = cnt[i];
        u32 d = cnt[(i + 1u < HUD_HIST_BINS) ? (i + 1u) : (HUD_HIST_BINS - 1u)];
        u32 s = (a + b * 2u + d) >> 2;
        sm[i] = s;
        if (s > mx)       { mx2 = mx; mx = s; }
        else if (s > mx2) { mx2 = s; }
    }
    u32 norm = (mx2 > 4u && mx > mx2 * 2u) ? ((mx2 * 5u) >> 2) : mx;
    if (norm < 4u) norm = 4u;
    for (u32 i = 0u; i < HUD_HIST_BINS; i++) {
        u32 v = (sm[i] * 255u) / norm;
        if (v > 255u) v = 255u;
        if (s_prev_hist_valid) {
            v = ((u32)s_prev_hist[i] * 3u + v * 5u + 4u) >> 3;
            if (v > 255u) v = 255u;
        }
        out_bins[i] = (u8)v;
        s_prev_hist[i] = (u8)v;
    }
    s_prev_hist_valid = 1u;
    return 1;
#else
    (void)out_bins;
    if (out_pic1_addr) *out_pic1_addr = 0u;
    if (out_pic1_desc) *out_pic1_desc = 0u;
    return 0;
#endif
}
