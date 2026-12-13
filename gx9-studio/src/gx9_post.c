/* GX9 Still JPEG Post-Processing Engine v8.2 (Zero-FPU, Real-HW Verified Signed Venus YUV)
 *
 * Real DC-GX9 Hardware YUV Format (verified on P1100061..64.JPG to 1 LSB):
 *   - Y plane (ay/dy): unsigned u8 [0..255]
 *   - C plane (ac/dc): NV16 (fmt=0) or NV12 (fmt=1) interleaved [Cb, Cr] pairs,
 *     where Cb and Cr are SIGNED 8-bit 2's complement (i8: -128..+127, 0 = neutral grey/white!).
 *     Writing unsigned 0x80 (-128) previously caused neon green (69,255,21) and RGB fringing.
 */
#include "gx9_post.h"
#include "gx9_font.h"

static inline int clamp255(int v) { return (v < 0) ? 0 : ((v > 255) ? 255 : v); }
static inline i8  clamp_i8(int v) { return (i8)((v < -128) ? -128 : ((v > 127) ? 127 : v)); }

static const char * const g_wm_ap_lbl[WM_AP_COUNT] = {
    "关闭", "自动", "f/1.4", "f/1.7", "f/1.8", "f/2.0", "f/2.5", "f/2.8",
    "f/3.5", "f/4.0", "f/5.6", "f/8.0", "f/11", "f/16"
};
static const char * const g_wm_tv_lbl[WM_TV_COUNT] = {
    "关闭", "自动", "1/15s", "1/30s", "1/60s", "1/125s", "1/250s",
    "1/500s", "1/1000s", "1/2000s", "1/4000s"
};
static const char * const g_wm_iso_lbl[WM_ISO_COUNT] = {
    "关闭", "自动", "ISO 100", "ISO 200", "ISO 400", "ISO 800", "ISO 1600", "ISO 3200", "ISO 6400"
};

/* Zero-FPU Panasonic APEX exposure formatters (exact match to DC-GX9 TV_TAB @ 0x04370658) */
static inline u32 post_udiv10(u32 x)
{
    return (u32)(((unsigned long long)x * 0xcccccccdULL) >> 35);
}

static char *post_putu(char *p, u32 v)
{
    char b[12];
    int n = 0;
    do {
        u32 q = post_udiv10(v);
        b[n++] = (char)('0' + (v - q * 10u));
        v = q;
    } while (v);
    while (n > 0) *p++ = b[--n];
    return p;
}

static char *post_put_tenths(char *p, u32 t)
{
    u32 q = post_udiv10(t);
    u32 r = t - q * 10u;
    p = post_putu(p, q);
    if (r) { *p++ = '.'; *p++ = (char)('0' + r); }
    return p;
}

static inline int post_round256(int n)
{
    return (n >= 0) ? ((n + 128) >> 8) : -((-n + 128) >> 8);
}

static const u32 g_gx9_tv_tab[77] = {
    0xc0004650u, 0xc0003840u, 0xc0002ee0u, 0xc0002328u, 0xc0001c20u, 0xc0001770u, 0xc00012c0u, 0xc0000e10u,
    0xc0000bb8u, 0xc0000960u, 0x800007d0u, 0x800005dcu, 0x800004b0u, 0x80000384u, 0x800002eeu, 0x80000258u,
    0x800001f4u, 0x80000190u, 0x8000012cu, 0x800000fau, 0x800000c8u, 0x80000096u, 0x80000082u, 0x80000064u,
    0x80000050u, 0x8000003cu, 0x80000032u, 0x80000028u, 0x80000020u, 0x80000019u, 0x80000014u, 0x80000010u,
    0x8000000du, 0x8000000au, 0x0000000du, 0x00000010u, 0x00000014u, 0x00000019u, 0x00000020u, 0x00000028u,
    0x00000032u, 0x0000003cu, 0x00000050u, 0x00000064u, 0x00000082u, 0x00000096u, 0x000000c8u, 0x000000fau,
    0x0000012cu, 0x00000190u, 0x000001f4u, 0x00000258u, 0x00000320u, 0x000003e8u, 0x000004e2u, 0x00000640u,
    0x000007d0u, 0x000009c4u, 0x00000c80u, 0x00000fa0u, 0x00001388u, 0x00001900u, 0x00001f40u, 0x00002710u,
    0x000032c8u, 0x00003e80u, 0x00004e20u, 0x000061a8u, 0x00007d00u, 0x00009c40u, 0x0000c350u, 0x0000fa00u,
    0x00013880u, 0x000186a0u, 0x0001fbd0u, 0x00027100u, 0x00030d40u
};

static const u16 g_gx9_f_nom10[31] = {
    10, 11, 12, 14, 16, 18, 20, 22, 25, 28, 32, 35, 40, 45, 50, 56, 63, 71, 80, 90,
    100, 110, 130, 140, 160, 180, 200, 220, 250, 290, 320
};

static const u16 g_gx9_f_frac[25] = {
    10000, 10293, 10595, 10905, 11225, 11554, 11892, 12241, 12599, 12968, 13348, 13740,
    14142, 14557, 14983, 15422, 15874, 16339, 16818, 17311, 17818, 18340, 18877, 19431, 20000
};

int gx9_fmt_aperture(char *buf, int av_apex256)
{
    char *p = buf;
    u32 f10;
    int k = post_round256(av_apex256 * 3);
    int d = av_apex256 * 3 - k * 256;
    if (k >= 0 && k <= 30 && d >= -24 && d <= 24) {
        f10 = g_gx9_f_nom10[k];
    } else {
        int a = (av_apex256 < 0) ? 0 : av_apex256;
        u32 whole = (u32)a >> 9;
        u32 r     = (u32)a & 511u;
        u32 fi    = (r * 24u + 256u) >> 9;
        if (whole > 6u) whole = 6u;
        if (fi > 24u) fi = 24u;
        u32 x = (u32)g_gx9_f_frac[fi] << whole;
        f10 = post_udiv10(post_udiv10(post_udiv10(x + 500u)));
    }
    *p++ = 'f'; *p++ = '/';
    if (f10 >= 100u) {
        p = post_putu(p, post_udiv10(f10 + 5u));
    } else {
        u32 q = post_udiv10(f10);
        p = post_putu(p, q);
        *p++ = '.';
        *p++ = (char)('0' + (f10 - q * 10u));
    }
    *p = '\0';
    return (int)(p - buf);
}

int gx9_fmt_shutter(char *buf, int tv_apex256)
{
    char *p = buf;
    if (tv_apex256 == 0x4000) {
        *p++ = 'B'; *p++ = 'U'; *p++ = 'L'; *p++ = 'B'; *p = '\0';
        return 4;
    }
    int i = post_round256(tv_apex256 * 3) + 33;
    if (i < 0) i = 0;
    else if (i > 76) i = 76;
    u32 e = g_gx9_tv_tab[i];
    u32 v = e & 0x3fffffffu;
    if (e & 0x80000000u) {
        p = post_put_tenths(p, (v >= 100u) ? (post_udiv10(v) * 10u) : v);
        *p++ = '"';
    } else {
        *p++ = '1'; *p++ = '/';
        p = post_put_tenths(p, v);
        *p++ = 's';
    }
    *p = '\0';
    return (int)(p - buf);
}

int gx9_fmt_iso(char *buf, u32 iso)
{
    char *p = buf;
    *p++ = 'I'; *p++ = 'S'; *p++ = 'O'; *p++ = ' ';
    p = post_putu(p, iso);
    *p = '\0';
    return (int)(p - buf);
}

int gx9_fmt_focal(char *buf, u32 fl100)
{
    char *p = buf;
    u32 fl10 = post_udiv10(fl100 + 5u);
    p = post_put_tenths(p, fl10);
    *p++ = 'm'; *p++ = 'm';
    *p = '\0';
    return (int)(p - buf);
}

const char *gx9_wm_ap_label(u32 idx)  { return (idx < WM_AP_COUNT)  ? g_wm_ap_lbl[idx]  : "关闭"; }
const char *gx9_wm_tv_label(u32 idx)  { return (idx < WM_TV_COUNT)  ? g_wm_tv_lbl[idx]  : "关闭"; }
const char *gx9_wm_iso_label(u32 idx) { return (idx < WM_ISO_COUNT) ? g_wm_iso_lbl[idx] : "关闭"; }

static char *post_str_cat(char *dst, const char *src, char *end)
{
    if (!src) return dst;
    while (*src && dst < end) *dst++ = *src++;
    return dst;
}

static int post_str_len(const char *s)
{
    int n = 0;
    if (!s) return 0;
    while (s[n]) n++;
    return n;
}

int gx9_wm_format_exif(const gx9_wm_cfg_t *wm, const gx9_live_exif_t *live, char *out, u32 max_len)
{
    if (!out || max_len == 0u) return 0;
    out[0] = '\0';
    if (!wm) return 0;
    char *p = out, *end = out + (max_len - 1u);
    char tmp[16];
    int any = 0;

    if (wm->ap_idx == WM_EXIF_AUTO) {
        if (live && live->av_ok) {
            gx9_fmt_aperture(tmp, live->av_apex256);
            p = post_str_cat(p, tmp, end);
            any = 1;
        }
    } else if (wm->ap_idx >= 2u && wm->ap_idx < WM_AP_COUNT) {
        p = post_str_cat(p, g_wm_ap_lbl[wm->ap_idx], end);
        any = 1;
    }

    if (wm->tv_idx == WM_EXIF_AUTO) {
        if (live && live->tv_ok) {
            if (any) p = post_str_cat(p, "  ", end);
            gx9_fmt_shutter(tmp, live->tv_apex256);
            p = post_str_cat(p, tmp, end);
            any = 1;
        }
    } else if (wm->tv_idx >= 2u && wm->tv_idx < WM_TV_COUNT) {
        if (any) p = post_str_cat(p, "  ", end);
        p = post_str_cat(p, g_wm_tv_lbl[wm->tv_idx], end);
        any = 1;
    }

    if (wm->iso_idx == WM_EXIF_AUTO) {
        if (live && live->iso_ok && live->iso >= 50u && live->iso <= 51200u) {
            if (any) p = post_str_cat(p, "  ", end);
            gx9_fmt_iso(tmp, live->iso);
            p = post_str_cat(p, tmp, end);
            any = 1;
        }
    } else if (wm->iso_idx >= 2u && wm->iso_idx < WM_ISO_COUNT) {
        if (any) p = post_str_cat(p, "  ", end);
        p = post_str_cat(p, g_wm_iso_lbl[wm->iso_idx], end);
        any = 1;
    }

    if ((wm->ap_idx == WM_EXIF_AUTO || wm->tv_idx == WM_EXIF_AUTO || wm->iso_idx == WM_EXIF_AUTO) &&
        live && live->fl_ok && live->fl100 >= 400u && live->fl100 <= 80000u) {
        if (any) p = post_str_cat(p, "  ", end);
        gx9_fmt_focal(tmp, live->fl100);
        p = post_str_cat(p, tmp, end);
        any = 1;
    }

    *p = '\0';
    return any;
}

/* Optional resident NOVAUI v2 F24 anti-aliased Barlow font block for razor-sharp JPEG watermarks */
static const u8 *g_wm_font_v2;

typedef struct {
    u32 off;
    u16 cp;
    i8  bx;
    i8  by;
    u8  w;
    u8  h;
    u8  adv;
    u8  flags; /* bit 0: 1=4-bit AA, 0=2-bit AA */
} wm_glyph_v2_t;

void gx9_post_set_aa_font(const u8 *font_v2_block)
{
    g_wm_font_v2 = font_v2_block;
}

static inline u16 post_rd16(const u8 *p) { return (u16)p[0] | ((u16)p[1] << 8); }
static inline u32 post_rd32(const u8 *p)
{
    return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) | ((u32)p[3] << 24);
}

static int wm_find_glyph(const u8 *fb, u16 cp, wm_glyph_v2_t *out, const u8 **blob_out, u16 *line_h_out)
{
    if (!fb) return 0;
    u16 lh  = post_rd16(fb + 0u);
    u16 cnt = post_rd16(fb + 4u);
    if (cnt == 0u || lh == 0u) return 0;
    const u8 *tbl = fb + 8u;
    int lo = 0, hi = (int)cnt - 1;
    while (lo <= hi) {
        int mid = (lo + hi) >> 1;
        const u8 *e = tbl + (u32)mid * 12u;
        u16 mcp = post_rd16(e + 4u);
        if (mcp == cp) {
            out->off    = post_rd32(e + 0u);
            out->cp     = mcp;
            out->bx     = (i8)e[6];
            out->by     = (i8)e[7];
            out->w      = e[8];
            out->h      = e[9];
            out->adv    = e[10];
            out->flags  = e[11];
            *blob_out   = tbl + (u32)cnt * 12u;
            *line_h_out = lh;
            return 1;
        }
        if (mcp < cp) lo = mid + 1;
        else hi = mid - 1;
    }
    return 0;
}

static u32 wm_sample_glyph_a(const wm_glyph_v2_t *g, const u8 *blob, int gx, int gy)
{
    if (gx < 0 || gy < 0 || gx >= (int)g->w || gy >= (int)g->h) return 0u;
    const u8 *data = blob + g->off;
    if (g->flags & 1u) {
        u32 rb = ((u32)g->w + 1u) >> 1;
        u8 b = data[(u32)gy * rb + ((u32)gx >> 1)];
        u32 q = ((gx & 1) == 0) ? ((u32)b >> 4) : ((u32)b & 15u);
        return q * 17u;
    } else {
        static const u8 lut2[4] = { 0u, 96u, 184u, 255u };
        u32 rb = ((u32)g->w + 3u) >> 2;
        u8 b = data[(u32)gy * rb + ((u32)gx >> 2)];
        u32 sh = 6u - ((u32)(gx & 3) << 1);
        return lut2[(b >> sh) & 3u];
    }
}

/* ---- 1. Slim 3-Side Equal Border Gallery Rescaler (Fuji Ref 1 / Hassy Ref 2 / Dark, 2-Band Zero-Seam!) ---- */
static inline int wm_style_has_frame(u32 style)
{
    return (style == WM_STYLE_FUJI_WHITE || style == WM_STYLE_HASSY_WHITE || style == WM_STYLE_DARK_BAR);
}

void gx9_post_calc_gallery(u32 w, u32 full_h, const gx9_wm_cfg_t *wm, int in_place, int two_band_sym,
                           gx9_gallery_geom_t *out)
{
    out->active = 0;
    out->pad_x = 0u; out->pad_t = 0u;
    out->inner_w = w; out->inner_h = full_h; out->bar_h = 0u;
    out->sym_two_band = 0u; out->y_step_q16 = 65536u;
    if (!wm || !wm->enabled || w < 160u || full_h < 120u) return;
    if (!wm_style_has_frame(wm->style)) return;

    u32 pad_pm, bar_pm; /* per-mille of full_h */
    if (wm->style == WM_STYLE_HASSY_WHITE) {
        /* Ref Image 2 (Hasselblad Polaroid Gallery): narrow equal 3-side border + tall centered chin */
        pad_pm = (wm->size == WM_SIZE_LARGE) ? 38u  : ((wm->size == WM_SIZE_SMALL) ? 26u  : 32u);
        bar_pm = (wm->size == WM_SIZE_LARGE) ? 195u : ((wm->size == WM_SIZE_SMALL) ? 155u : 175u);
    } else {
        /* Ref Image 1 (Fujifilm Minimalist Clean Frame) & Dark Minimalist: ultra-slim equal 3-side + sleek footer */
        pad_pm = (wm->size == WM_SIZE_LARGE) ? 26u  : ((wm->size == WM_SIZE_SMALL) ? 16u  : 21u);
        bar_pm = (wm->size == WM_SIZE_LARGE) ? 118u : ((wm->size == WM_SIZE_SMALL) ? 92u  : 105u);
    }

    u32 pad = ((full_h * pad_pm) / 1000u) & ~1u;
    if (pad < 8u) pad = 8u;
    if (in_place) pad = 0u;

    u32 bar_h = ((full_h * bar_pm) / 1000u) & ~1u;
    if (bar_h < 28u) bar_h = 28u;
    if (pad + bar_h + 64u >= full_h || pad * 2u + 64u >= w) return;

    /* Exact equal 3-side slim border: left == top == right == pad! */
    u32 pad_x   = pad;
    u32 pad_t   = pad;
    u32 inner_w = (w - pad_x * 2u) & ~1u;
    u32 inner_h = (full_h - pad_t - bar_h) & ~1u;

    u32 half_h = full_h >> 1;
    u32 use_2b = (two_band_sym && ((full_h & 3u) == 0u) && pad_t + 32u < half_h) ? 1u : 0u;
    /* In 2-band mode, pin src_y=half_h onto out_y=half_h with uniform vertical scale across BOTH bands!
     * Zero cross-band reads, 0.00px seam discontinuity, 100% straight diagonals, 0% top/left/right crop! */
    u32 y_step_q16 = use_2b ? ((half_h << 16) / (half_h - pad_t)) : ((full_h << 16) / inner_h);

    out->active       = 1;
    out->pad_x        = pad_x;
    out->pad_t        = pad_t;
    out->inner_w      = inner_w;
    out->inner_h      = inner_h;
    out->bar_h        = full_h - pad_t - inner_h;
    out->sym_two_band = use_2b;
    out->y_step_q16   = y_step_q16;
}

static void fast_fill_u8(u8 *dst, u8 val, u32 n)
{
    while (n > 0u && (((unsigned long)dst) & 3u) != 0u) { *dst++ = val; n--; }
    u32 wv = (u32)val;
    wv |= (wv << 8);
    wv |= (wv << 16);
    u32 *p32 = (u32 *)dst;
    while (n >= 16u) {
        p32[0] = wv; p32[1] = wv; p32[2] = wv; p32[3] = wv;
        p32 += 4;
        n -= 16u;
    }
    while (n >= 4u) { *p32++ = wv; n -= 4u; }
    dst = (u8 *)p32;
    while (n > 0u) { *dst++ = val; n--; }
}

int gx9_post_render_gallery_band(const u8 *src_y_buf, const u8 *src_c_buf, u32 src_stride,
                                 u32 src_y_base, u32 src_h,
                                 u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                                 u32 band_y, u32 full_h, const gx9_wm_cfg_t *wm,
                                 const gx9_gallery_geom_t *g)
{
    if (!src_y_buf || !src_c_buf || !dy || !g || !g->active || !wm ||
        g->inner_w < 32u || g->inner_h < 32u || src_h == 0u) {
        return 0;
    }

    int is_dark  = (wm->style == WM_STYLE_DARK_BAR);
    int is_hassy = (wm->style == WM_STYLE_HASSY_WHITE);
    u8 bg_y   = is_dark ? 16u : (is_hassy ? 243u : 248u);
    u8 line_y = is_dark ? 44u : (is_hassy ? 226u : 232u);

    u32 pad_x = g->pad_x, pad_t = g->pad_t, iw = g->inner_w, ih = g->inner_h;
    u32 x_step_q16 = (w << 16) / iw;
    u32 y_step_q16 = g->y_step_q16 ? g->y_step_q16 : ((full_h << 16) / ih);
    u32 half_h  = full_h >> 1;
    u32 right_x = pad_x + iw;
    u32 right_w = (w > right_x) ? (w - right_x) : 0u;
    u32 bot_y   = pad_t + ih;
    u32 w_lim   = w - 1u;

    /* Precompute branchless safe interior width once (0 branches across 10M pixels!) */
    u32 safe_iw = iw;
    while (safe_iw > 0u && (((safe_iw - 1u) * x_step_q16) >> 16) >= w_lim) safe_iw--;

    u32 cstep = x_step_q16 << 1;
    u32 max_pair = (w & ~1u) - 2u;
    u32 safe_cw = iw & ~1u;
    while (safe_cw >= 2u && ((((safe_cw - 2u) >> 1) * cstep) >> 16) > max_pair) safe_cw -= 2u;

    for (u32 ly = 0u; ly < h; ly++) {
        u32 ay = band_y + ly;
        u8 *oy = dy + ly * stride;
        int do_c = (dc != 0 && (fmt == 0u || ((ly & 1u) == 0u)));
        u8 *oc = do_c ? (dc + ((fmt == 0u) ? ly : (ly >> 1)) * stride) : 0;

        if (ay < pad_t || ay >= bot_y) {
            fast_fill_u8(oy, bg_y, w);
            if (oc) fast_fill_u8(oc, 0u, w); /* Signed neutral Cb=0, Cr=0! */
            continue;
        }

        /* Left & right museum white/dark margins (32-bit word fill) */
        if (pad_x > 0u)   fast_fill_u8(oy, bg_y, pad_x);
        if (right_w > 0u) fast_fill_u8(oy + right_x, bg_y, right_w);
        if (oc) {
            if (pad_x > 0u)   fast_fill_u8(oc, 0u, pad_x);
            if (right_w > 0u) fast_fill_u8(oc + right_x, 0u, right_w);
        }

        /* Map global output row ay -> global source row sy -> band-local row local_sy */
        u32 sy;
        if (g->sym_two_band) {
            if (ay < half_h) {
                sy = ((ay - pad_t) * y_step_q16) >> 16;
                if (sy >= half_h) sy = half_h - 1u;
            } else {
                sy = half_h + (((ay - half_h) * y_step_q16) >> 16);
                if (sy >= full_h) sy = full_h - 1u;
            }
        } else {
            sy = ((ay - pad_t) * full_h) / ih;
            if (sy >= full_h) sy = full_h - 1u;
        }
        u32 local_sy = (sy >= src_y_base) ? (sy - src_y_base) : 0u;
        if (local_sy >= src_h) local_sy = src_h - 1u;
        const u8 *src_y = src_y_buf + local_sy * src_stride;

        u8 *oy_in = oy + pad_x;
        u32 sx_q16 = 0u;
        for (u32 i = 0u; i < safe_iw; i++) {
            u32 sx = sx_q16 >> 16;
            int fx = (int)((sx_q16 >> 8) & 255u);
            int y0 = (int)src_y[sx];
            int y1 = (int)src_y[sx + 1u];
            oy_in[i] = (u8)(y0 + (((y1 - y0) * fx + 128) >> 8));
            sx_q16 += x_step_q16;
        }
        for (u32 i = safe_iw; i < iw; i++) {
            u32 sx = sx_q16 >> 16;
            if (sx > w_lim) sx = w_lim;
            oy_in[i] = src_y[sx];
            sx_q16 += x_step_q16;
        }

        /* Crisp 1px museum inner hairline on photo edges */
        if (pad_x > 0u) oy[pad_x - 1u] = line_y;
        if (right_x < w) oy[right_x] = line_y;
        if (ay == pad_t || ay + 1u == bot_y) {
            fast_fill_u8(oy_in, line_y, iw);
        }

        /* Rescale signed interleaved [Cb, Cr] chroma pairs cleanly */
        if (oc) {
            u32 scy = (fmt == 0u) ? local_sy : (local_sy >> 1);
            const u8 *src_c = src_c_buf + scy * src_stride;
            u8 *oc_in = oc + pad_x;
            u32 cx_q16 = 0u;
            for (u32 i = 0u; i < safe_cw; i += 2u) {
                u32 sp = ((cx_q16 >> 16) & ~1u);
                oc_in[i]      = src_c[sp];
                oc_in[i + 1u] = src_c[sp + 1u];
                cx_q16 += cstep;
            }
            for (u32 i = safe_cw; i < iw; i += 2u) {
                oc_in[i]      = src_c[max_pair];
                oc_in[i + 1u] = src_c[max_pair + 1u];
            }
        }
    }
    return 1;
}

/* ---- 2. True Radial Vignette (Zero-FPU, ~4ms across a full 20MP JPEG) ---- */
void gx9_post_apply_vignette(u8 *dy, u32 w, u32 h, u32 stride,
                             u32 band_y, u32 full_h, int vig)
{
    if (!dy || vig == 0 || w < 16u || h == 0u || full_h < 16u) return;
    if (vig < -9) vig = -9;
    if (vig >  9) vig =  9;

    u16 gain_lut[256];
    for (u32 i = 0u; i < 256u; i++) {
        int t = (i > 16u) ? (int)(i - 16u) : 0;
        int falloff = (t * t) / 239;
        int delta   = (vig * falloff * 18) / 239;
        int g = 256 + delta;
        if (g < 48)  g = 48;
        if (g > 360) g = 360;
        gain_lut[i] = (u16)g;
    }

    int cx = (int)(w >> 1);
    int cy = (int)(full_h >> 1);
    u32 inv_x = (128u * 256u) / (w >> 1);
    u32 inv_y = (128u * 256u) / (full_h >> 1);

    for (u32 row = 0u; row < h; row++) {
        u32 ay = band_y + row;
        int dy_c = (int)ay - cy;
        if (dy_c < 0) dy_c = -dy_c;
        u32 ny = ((u32)dy_c * inv_y) >> 8;
        if (ny > 140u) ny = 140u;
        u32 ny2 = (ny * ny) >> 7;

        u8 *p = dy + row * stride;
        for (u32 x = 0u; x < w; x++) {
            int dx_c = (int)x - cx;
            if (dx_c < 0) dx_c = -dx_c;
            u32 nx = ((u32)dx_c * inv_x) >> 8;
            if (nx > 140u) nx = 140u;
            u32 r2 = ((nx * nx) >> 7) + ny2;
            if (r2 > 255u) r2 = 255u;
            u32 g = gain_lut[r2];
            if (g != 256u) {
                int v = ((int)p[x] * (int)g + 128) >> 8;
                p[x] = (u8)(v > 255 ? 255 : v);
            }
        }
    }
}

/* ---- 3. Real-Time Direct-Out Watermark (Signed Venus Engine [Cb, Cr], 0 = Neutral!) ---- */
static void yuv_set_px(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                       int lx, int ly, u8 yv, int cb_s, int cr_s, u32 alpha255)
{
    if (lx < 0 || ly < 0 || (u32)lx >= w || (u32)ly >= h || alpha255 == 0u) return;
    u8 *py = dy + (u32)ly * stride + (u32)lx;
    if (alpha255 >= 255u) {
        *py = yv;
    } else {
        u32 inv = 255u - alpha255;
        *py = (u8)(((u32)yv * alpha255 + (u32)(*py) * inv + 127u) / 255u);
    }
    if (dc) {
        u32 cy = (fmt == 0u) ? (u32)ly : ((u32)ly >> 1);
        u32 cx = ((u32)lx) & ~1u;
        u8 *pc = dc + cy * stride + cx;
        if (alpha255 >= 255u) {
            pc[0] = (u8)clamp_i8(cb_s);
            pc[1] = (u8)clamp_i8(cr_s);
        } else {
            /* Signed 2's complement blending — ZERO 0x7F/0x80 wrap, ZERO RGB separation! */
            int old_cb = (int)(i8)pc[0];
            int old_cr = (int)(i8)pc[1];
            int a = (int)alpha255, inv = 255 - a;
            int ncb = (cb_s * a + old_cb * inv) / 255;
            int ncr = (cr_s * a + old_cr * inv) / 255;
            pc[0] = (u8)clamp_i8(ncb);
            pc[1] = (u8)clamp_i8(ncr);
        }
    }
}

static void yuv_fill_rect(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                          u32 band_y, int x0, int y0, int rw, int rh,
                          u8 yv, int cb_s, int cr_s, u32 alpha255)
{
    int ay0 = (y0 < (int)band_y) ? (int)band_y : y0;
    int ay1 = (y0 + rh > (int)(band_y + h)) ? (int)(band_y + h) : (y0 + rh);
    int ax0 = (x0 < 0) ? 0 : x0;
    int ax1 = (x0 + rw > (int)w) ? (int)w : (x0 + rw);
    if (ay0 >= ay1 || ax0 >= ax1) return;

    u8 cb_b = (u8)clamp_i8(cb_s);
    u8 cr_b = (u8)clamp_i8(cr_s);

    for (int ay = ay0; ay < ay1; ay++) {
        int ly = ay - (int)band_y;
        if (alpha255 >= 255u) {
            u8 *py = dy + (u32)ly * stride;
            for (int x = ax0; x < ax1; x++) py[x] = yv;
            if (dc && (fmt == 0u || ((ly & 1) == 0))) {
                u32 cy = (fmt == 0u) ? (u32)ly : ((u32)ly >> 1);
                u8 *pc = dc + cy * stride;
                for (int x = (ax0 & ~1); x < ax1; x += 2) { pc[x] = cb_b; pc[x + 1] = cr_b; }
            }
        } else {
            for (int x = ax0; x < ax1; x++) {
                yuv_set_px(dy, dc, fmt, w, h, stride, x, ly, yv, cb_s, cr_s, alpha255);
            }
        }
    }
}

static int yuv_measure_aa_text(const char *s, int scale_q8)
{
    if (!g_wm_font_v2 || !s) return 0;
    int tw = 0;
    wm_glyph_v2_t g;
    const u8 *blob = 0;
    u16 lh = 0;
    while (*s) {
        u16 cp = (u8)*s++;
        if (wm_find_glyph(g_wm_font_v2, cp, &g, &blob, &lh)) {
            tw += ((int)g.adv * scale_q8 + 128) >> 8;
        } else {
            tw += (10 * scale_q8) >> 8;
        }
    }
    return tw;
}

static void yuv_draw_aa_text(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                             u32 band_y, int x0, int y0, int scale_q8, const char *s,
                             u8 yv, int cb_s, int cr_s, u32 alpha255, int shadow)
{
    if (!g_wm_font_v2 || !s || !*s || scale_q8 < 64) return;
    u16 lh = post_rd16(g_wm_font_v2);
    int out_lh = ((int)lh * scale_q8 + 128) >> 8;
    if (y0 + out_lh + 8 <= (int)band_y || y0 - 8 >= (int)(band_y + h)) return;

    int inv_s_q8 = 65536 / scale_q8;
    int cx = x0;
    int sh_off = (scale_q8 >= 512) ? (scale_q8 >> 8) : 1;

    while (*s) {
        u16 cp = (u8)*s++;
        wm_glyph_v2_t g;
        const u8 *blob = 0;
        if (!wm_find_glyph(g_wm_font_v2, cp, &g, &blob, &lh)) {
            cx += (10 * scale_q8) >> 8;
            continue;
        }
        if (g.w > 0u && g.h > 0u) {
            int dx0 = cx + (((int)g.bx * scale_q8 + 128) >> 8);
            int dy0 = y0 + (((int)g.by * scale_q8 + 128) >> 8);
            int dw  = ((int)g.w * scale_q8 + 255) >> 8;
            int dh  = ((int)g.h * scale_q8 + 255) >> 8;
            int ay0 = (dy0 < (int)band_y) ? (int)band_y : dy0;
            int ay1 = (dy0 + dh > (int)(band_y + h)) ? (int)(band_y + h) : (dy0 + dh);
            for (int ay = ay0; ay < ay1; ay++) {
                int sy_q8 = (ay - dy0) * inv_s_q8;
                int sy0 = sy_q8 >> 8, fy = sy_q8 & 255;
                int ly = ay - (int)band_y;
                for (int px = 0; px < dw; px++) {
                    int ax = dx0 + px;
                    if (ax < 0 || (u32)ax >= w) continue;
                    int sx_q8 = px * inv_s_q8;
                    int sx0 = sx_q8 >> 8, fx = sx_q8 & 255;
                    u32 a00 = wm_sample_glyph_a(&g, blob, sx0,     sy0);
                    u32 a10 = wm_sample_glyph_a(&g, blob, sx0 + 1, sy0);
                    u32 a01 = wm_sample_glyph_a(&g, blob, sx0,     sy0 + 1);
                    u32 a11 = wm_sample_glyph_a(&g, blob, sx0 + 1, sy0 + 1);
                    u32 top = (a00 * (256u - (u32)fx) + a10 * (u32)fx) >> 8;
                    u32 bot = (a01 * (256u - (u32)fx) + a11 * (u32)fx) >> 8;
                    u32 a   = (top * (256u - (u32)fy) + bot * (u32)fy) >> 8;
                    if (a < 18u) continue;
                    if (scale_q8 > 320) {
                        int sh_a = ((int)a - 48) * 255 / 160;
                        a = (u32)clamp255(sh_a);
                        if (a < 12u) continue;
                    }
                    u32 fa = (a * alpha255) / 255u;
                    if (shadow) {
                        yuv_set_px(dy, dc, fmt, w, h, stride, ax + sh_off, ly + sh_off,
                                   16u, 0, 0, (fa * 150u) / 255u);
                    }
                    yuv_set_px(dy, dc, fmt, w, h, stride, ax, ly, yv, cb_s, cr_s, fa);
                }
            }
        }
        cx += ((int)g.adv * scale_q8 + 128) >> 8;
    }
}

static void yuv_draw_text_5x7(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                              u32 band_y, int x0, int y0, int scale, const char *s,
                              u8 yv, int cb_s, int cr_s, u32 alpha255, int shadow)
{
    if (!s || !*s || scale < 1) return;
    int gh = 7 * scale;
    if (y0 + gh + scale <= (int)band_y || y0 - scale >= (int)(band_y + h)) return;

    int cx = x0;
    while (*s) {
        unsigned char ch = (unsigned char)*s++;
        if (ch >= 'a' && ch <= 'z') ch = (unsigned char)(ch - 32u);
        if (ch < 0x20u || ch > 0x5fu) ch = ' ';
        const unsigned char *glyph = gx9_font5x7[ch - 0x20u];
        for (int gc = 0; gc < 5; gc++) {
            unsigned char bits = glyph[gc];
            for (int gr = 0; gr < 7; gr++) {
                if (!(bits & (1u << gr))) continue;
                int px = cx + gc * scale;
                int py = y0 + gr * scale;
                if (shadow) {
                    int sh_off = (scale > 2) ? (scale / 2) : 1;
                    yuv_fill_rect(dy, dc, fmt, w, h, stride, band_y,
                                  px + sh_off, py + sh_off, scale, scale,
                                  16u, 0, 0, (alpha255 * 160u) / 255u);
                }
                yuv_fill_rect(dy, dc, fmt, w, h, stride, band_y,
                              px, py, scale, scale, yv, cb_s, cr_s, alpha255);
            }
        }
        cx += 6 * scale;
    }
}

/* Smooth anti-aliased filled circle in signed Venus YUV (for Fuji orange dot / Lumix gold dot!) */
static void yuv_fill_circle_aa(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                               u32 band_y, int cx, int cy, int r,
                               u8 yv, int cb_s, int cr_s)
{
    if (r < 2) r = 2;
    int ay0 = (cy - r - 1 < (int)band_y) ? (int)band_y : (cy - r - 1);
    int ay1 = (cy + r + 2 > (int)(band_y + h)) ? (int)(band_y + h) : (cy + r + 2);
    if (ay0 >= ay1) return;
    int r_in2  = (r - 1) * (r - 1);
    int r_out2 = (r + 1) * (r + 1);
    int span   = r_out2 - r_in2;
    if (span < 1) span = 1;
    for (int ay = ay0; ay < ay1; ay++) {
        int dy0 = ay - cy;
        int ly  = ay - (int)band_y;
        for (int ax = cx - r - 1; ax <= cx + r + 1; ax++) {
            if (ax < 0 || (u32)ax >= w) continue;
            int dx0 = ax - cx;
            int d2 = dx0 * dx0 + dy0 * dy0;
            if (d2 >= r_out2) continue;
            u32 a = (d2 <= r_in2) ? 255u : (u32)(((r_out2 - d2) * 255) / span);
            if (a >= 10u) yuv_set_px(dy, dc, fmt, w, h, stride, ax, ly, yv, cb_s, cr_s, a);
        }
    }
}

/* Measure & draw anti-aliased text with optional architectural letter-tracking (extra_px per glyph) */
static int yuv_measure_aa_tracked(const char *s, int scale_q8, int track_px)
{
    if (!g_wm_font_v2 || !s || !*s) return 0;
    int tw = 0, cnt = 0;
    wm_glyph_v2_t g;
    const u8 *blob = 0;
    u16 lh = 0;
    while (*s) {
        u16 cp = (u8)*s++;
        if (wm_find_glyph(g_wm_font_v2, cp, &g, &blob, &lh)) {
            tw += ((int)g.adv * scale_q8 + 128) >> 8;
        } else {
            tw += (10 * scale_q8) >> 8;
        }
        cnt++;
    }
    if (cnt > 1) tw += (cnt - 1) * track_px;
    return tw;
}

static void yuv_draw_aa_tracked(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                                u32 band_y, int x0, int y0, int scale_q8, int track_px,
                                const char *s, u8 yv, int cb_s, int cr_s, u32 alpha255)
{
    if (!g_wm_font_v2 || !s || !*s || scale_q8 < 64) return;
    if (track_px == 0) {
        yuv_draw_aa_text(dy, dc, fmt, w, h, stride, band_y, x0, y0, scale_q8, s, yv, cb_s, cr_s, alpha255, 0);
        return;
    }
    int cx = x0;
    char ch_s[2]; ch_s[1] = '\0';
    wm_glyph_v2_t g;
    const u8 *blob = 0;
    u16 lh = 0;
    while (*s) {
        ch_s[0] = *s++;
        yuv_draw_aa_text(dy, dc, fmt, w, h, stride, band_y, cx, y0, scale_q8, ch_s, yv, cb_s, cr_s, alpha255, 0);
        if (wm_find_glyph(g_wm_font_v2, (u16)(u8)ch_s[0], &g, &blob, &lh)) {
            cx += (((int)g.adv * scale_q8 + 128) >> 8) + track_px;
        } else {
            cx += ((10 * scale_q8) >> 8) + track_px;
        }
    }
}

/* Iconic bold italic geometric 'L' emblem with horizontal crossbar (homage to Hasselblad italic H in Ref 2!) */
static void yuv_draw_hassy_emblem(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                                  u32 band_y, int cx, int y0, int eh, u8 yv)
{
    if (eh < 12) eh = 12;
    int ew = (eh * 86) / 100;
    int st = (eh * 19) / 100; /* crisp bold stem thickness */
    if (st < 2) st = 2;
    int bar_h = (st * 62) / 100;
    if (bar_h < 2) bar_h = 2;
    int ay0 = (y0 < (int)band_y) ? (int)band_y : y0;
    int ay1 = (y0 + eh > (int)(band_y + h)) ? (int)(band_y + h) : (y0 + eh);
    if (ay0 >= ay1) return;

    int x_left  = cx - ew / 2;
    int x_right = cx + ew / 2;
    int mid_y0  = y0 + (eh * 44) / 100;
    int mid_y1  = mid_y0 + bar_h;
    int bot_y0  = y0 + eh - st;

    for (int ay = ay0; ay < ay1; ay++) {
        int ly = ay - (int)band_y;
        /* 14-degree italic slant: top shifts right, bottom shifts left */
        int slant = ((eh / 2 - (ay - y0)) * 26) / 100;
        int sx0 = x_left + (ew * 18) / 100 + slant;
        int sx1 = sx0 + st;
        /* Vertical bold stem */
        for (int ax = sx0; ax < sx1; ax++) {
            if (ax >= 0 && (u32)ax < w) yuv_set_px(dy, dc, fmt, w, h, stride, ax, ly, yv, 0, 0, 255u);
        }
        /* Signature horizontal crossbar cutting cleanly across the stem (exact Hasselblad Ref 2 touch!) */
        if (ay >= mid_y0 && ay < mid_y1) {
            int bx0 = x_left + slant;
            int bx1 = x_left + (ew * 74) / 100 + slant;
            for (int ax = bx0; ax < bx1; ax++) {
                if (ax >= 0 && (u32)ax < w) yuv_set_px(dy, dc, fmt, w, h, stride, ax, ly, yv, 0, 0, 255u);
            }
        }
        /* Crisp horizontal base foot of 'L' */
        if (ay >= bot_y0) {
            int fx0 = sx0;
            int fx1 = x_right + slant;
            for (int ax = fx0; ax < fx1; ax++) {
                if (ax >= 0 && (u32)ax < w) yuv_set_px(dy, dc, fmt, w, h, stride, ax, ly, yv, 0, 0, 255u);
            }
        }
    }
}

void gx9_post_apply_watermark(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                              u32 band_y, u32 full_h,
                              const gx9_wm_cfg_t *wm,
                              const gx9_gallery_geom_t *geom,
                              const char *film_name,
                              const char *date_str,
                              const gx9_live_exif_t *live_exif)
{
    if (!dy || !wm || !wm->enabled || w < 160u || full_h < 120u) return;

    u32 size_mul = (wm->size == WM_SIZE_LARGE) ? 116u : ((wm->size == WM_SIZE_SMALL) ? 84u : 100u);
    int scale = (int)((w * size_mul) / 44000u);
    if (scale < 1) scale = 1;
    int text_h = 7 * scale;
    int use_aa = (g_wm_font_v2 != 0 && wm->style != WM_STYLE_DATE) ? 1 : 0;
    u16 aa_lh = use_aa ? post_rd16(g_wm_font_v2) : 24u;
    if (aa_lh == 0u) { use_aa = 0; aa_lh = 24u; }
    int aa_scale_q8 = (int)((w * size_mul * 256u) / (4100u * (u32)aa_lh));
    if (aa_scale_q8 < 96) aa_scale_q8 = 96;
    int aa_text_h = ((int)aa_lh * aa_scale_q8 + 128) >> 8;

    const char *fname = (film_name && *film_name) ? film_name : "STANDARD";
    char exif_s[40];
    int has_exif = gx9_wm_format_exif(wm, live_exif, exif_s, sizeof(exif_s));

    /* === STYLE 1: HASSELBLAD POLAROID CENTERED FRAME (哈苏白框 — Ref Image 2!) === */
    if (wm->style == WM_STYLE_HASSY_WHITE) {
        int gallery_on = (geom && geom->active);
        int bar_h = gallery_on ? (int)geom->bar_h : (int)((full_h * 175u) / 1000u);
        int bar_y = gallery_on ? (int)(geom->pad_t + geom->inner_h) : ((int)full_h - bar_h);
        if ((int)(band_y + h) <= bar_y) return;

        if (!gallery_on) {
            yuv_fill_rect(dy, dc, fmt, w, h, stride, band_y, 0, bar_y, (int)w, bar_h, 243u, 0, 0, 255u);
            yuv_fill_rect(dy, dc, fmt, w, h, stride, band_y, 0, bar_y, (int)w, 1, 224u, 0, 0, 255u);
        }

        char mid_s[52], sub_s[48];
        mid_s[0] = '\0'; sub_s[0] = '\0';
        char *mp = mid_s, *me = mid_s + 50;
        if (wm->content == WM_CONTENT_GX9_ONLY) {
            mp = post_str_cat(mp, "LUMIX DC-GX9", me);
        } else if (wm->content == WM_CONTENT_NOVA_FILM) {
            mp = post_str_cat(mp, "NOVA FILM , ", me); mp = post_str_cat(mp, fname, me);
        } else if (wm->content == WM_CONTENT_FILM_ONLY) {
            mp = post_str_cat(mp, fname, me);
        } else {
            mp = post_str_cat(mp, "DC-GX9 , ", me); mp = post_str_cat(mp, fname, me);
        }
        *mp = '\0';

        if (has_exif) {
            post_str_cat(sub_s, exif_s, sub_s + 46)[0] = '\0';
        } else {
            post_str_cat(sub_s, (wm->content == WM_CONTENT_NOVA_FILM) ? "@NOVA FILM" : "@LUMIX DC-GX9", sub_s + 46)[0] = '\0';
        }

        int eh = (bar_h * 25) / 100;
        int m_sq8 = (aa_scale_q8 * 72) / 100;
        int s_sq8 = (aa_scale_q8 * 54) / 100;
        int m_h = use_aa ? (((int)aa_lh * m_sq8 + 128) >> 8) : (7 * scale);
        int s_h = use_aa ? (((int)aa_lh * s_sq8 + 128) >> 8) : (7 * ((scale > 1) ? (scale - 1) : 1));
        int gap1 = (bar_h * 11) / 100;
        int gap2 = (bar_h * 6) / 100;
        int total_h = eh + gap1 + m_h + gap2 + s_h;
        int y_emb = bar_y + (bar_h - total_h) / 2;
        int y_mid = y_emb + eh + gap1;
        int y_sub = y_mid + m_h + gap2;
        int cx = (int)(w >> 1);

        /* Tier 1: Iconic italic 'L' monogram with crossbar */
        yuv_draw_hassy_emblem(dy, dc, fmt, w, h, stride, band_y, cx, y_emb, eh, 18u);

        /* Tier 2 & Tier 3: Tracked centered architectural typography */
        if (use_aa) {
            int trk_m = (m_h / 10) > 1 ? (m_h / 10) : 1;
            int trk_s = (s_h / 9)  > 1 ? (s_h / 9)  : 1;
            int mw = yuv_measure_aa_tracked(mid_s, m_sq8, trk_m);
            int sw = yuv_measure_aa_tracked(sub_s, s_sq8, trk_s);
            yuv_draw_aa_tracked(dy, dc, fmt, w, h, stride, band_y, cx - mw / 2, y_mid, m_sq8, trk_m,
                                mid_s, 34u, 0, 0, 255u);
            yuv_draw_aa_tracked(dy, dc, fmt, w, h, stride, band_y, cx - sw / 2, y_sub, s_sq8, trk_s,
                                sub_s, 62u, 0, 0, 255u);
        } else {
            int mw = post_str_len(mid_s) * 6 * scale;
            int s_sc = (scale > 1) ? (scale - 1) : 1;
            int sw = post_str_len(sub_s) * 6 * s_sc;
            yuv_draw_text_5x7(dy, dc, fmt, w, h, stride, band_y, cx - mw / 2, y_mid, scale, mid_s, 34u, 0, 0, 255u, 0);
            yuv_draw_text_5x7(dy, dc, fmt, w, h, stride, band_y, cx - sw / 2, y_sub, s_sc,  sub_s, 62u, 0, 0, 255u, 0);
        }
        return;
    }

    /* === STYLE 0 (富士白框 — Ref Image 1!) & STYLE 2 (暗黑极简) === */
    if (wm->style == WM_STYLE_FUJI_WHITE || wm->style == WM_STYLE_DARK_BAR) {
        int eff_th = use_aa ? aa_text_h : text_h;
        int gallery_on = (geom && geom->active);
        int bar_h, bar_y, margin_x;
        if (gallery_on) {
            bar_h    = (int)geom->bar_h;
            bar_y    = (int)(geom->pad_t + geom->inner_h);
            margin_x = (int)geom->pad_x; /* Flush-aligned to photo's left & right edges like Ref Image 1! */
        } else {
            bar_h    = (int)((full_h * 105u) / 1000u);
            if (bar_h < eff_th + 12) bar_h = eff_th + 12;
            bar_y    = (int)full_h - bar_h;
            margin_x = (int)(w / 32u);
        }
        if ((int)(band_y + h) <= bar_y) return;

        int is_white = (wm->style == WM_STYLE_FUJI_WHITE);
        u8 bg_y   = is_white ? 248u : 16u;
        u8 txt_y  = is_white ?  22u : 244u;
        u8 sub_y  = is_white ?  54u : 204u;
        /* Signature Fuji-Leica Crimson accent bar on left + Warm Orange Dot (Y=158, Cb=-68, Cr=+74) on right! */
        u8 red_y  = is_white ?  97u : 185u;
        int red_cb = is_white ? -32 : -91;
        int red_cr = is_white ?  90 :  49;
        u8 dot_y_col  = is_white ? 158u : 185u;
        int dot_cb    = is_white ? -68  : -91;
        int dot_cr    = is_white ?  74  :  49;

        if (!gallery_on) {
            yuv_fill_rect(dy, dc, fmt, w, h, stride, band_y, 0, bar_y, (int)w, bar_h, bg_y, 0, 0, 255u);
            yuv_fill_rect(dy, dc, fmt, w, h, stride, band_y, 0, bar_y, (int)w, 1, is_white ? 228u : 44u, 0, 0, 255u);
        }

        char brand_s[24], model_s[24], right_s[64];
        brand_s[0] = '\0'; model_s[0] = '\0'; right_s[0] = '\0';
        if (wm->content == WM_CONTENT_NOVA_FILM) {
            post_str_cat(brand_s, "NOVA", brand_s + 22)[0] = '\0';
            post_str_cat(model_s, "FILM", model_s + 22)[0] = '\0';
        } else if (wm->content == WM_CONTENT_FILM_ONLY) {
            post_str_cat(brand_s, fname, brand_s + 22)[0] = '\0';
        } else {
            post_str_cat(brand_s, "LUMIX", brand_s + 22)[0] = '\0';
            post_str_cat(model_s, "DC-GX9", model_s + 22)[0] = '\0';
        }

        char *rp = right_s, *re = right_s + 62;
        if (has_exif) {
            rp = post_str_cat(rp, exif_s, re);
            if (wm->content != WM_CONTENT_GX9_ONLY && wm->content != WM_CONTENT_FILM_ONLY) {
                rp = post_str_cat(rp, "  ", re);
                rp = post_str_cat(rp, fname, re);
            }
        } else if (wm->content == WM_CONTENT_GX9_ONLY) {
            rp = post_str_cat(rp, (date_str && *date_str) ? date_str : "MICRO FOUR THIRDS", re);
        } else if (wm->content == WM_CONTENT_FILM_ONLY) {
            rp = post_str_cat(rp, "LUMIX DC-GX9", re);
        } else {
            rp = post_str_cat(rp, fname, re);
        }
        *rp = '\0';

        int right_edge = (int)w - margin_x;
        int cy_bar = bar_y + bar_h / 2;

        if (use_aa) {
            /* Left: Bold LUMIX + signature subtle crimson vertical bar + clean DC-GX9 (Ref Image 1 feel!) */
            int l_sq8 = (aa_scale_q8 * 104) / 100;
            int l_h   = ((int)aa_lh * l_sq8 + 128) >> 8;
            int l_ty  = cy_bar - l_h / 2;
            int bw    = yuv_measure_aa_text(brand_s, l_sq8);
            yuv_draw_aa_text(dy, dc, fmt, w, h, stride, band_y, margin_x, l_ty, l_sq8, brand_s,
                             txt_y, 0, 0, 255u, 0);
            if (model_s[0]) {
                int bar_x = margin_x + bw + (l_h * 26) / 100;
                int acc_h = (l_h * 56) / 100;
                int acc_w = (acc_h > 14) ? (acc_h / 6) : 2;
                yuv_fill_rect(dy, dc, fmt, w, h, stride, band_y, bar_x, cy_bar - acc_h / 2, acc_w, acc_h,
                              red_y, red_cb, red_cr, 255u);
                int m_sq8 = (aa_scale_q8 * 74) / 100;
                int m_h   = ((int)aa_lh * m_sq8 + 128) >> 8;
                yuv_draw_aa_text(dy, dc, fmt, w, h, stride, band_y, bar_x + acc_w + (l_h * 22) / 100,
                                 cy_bar - m_h / 2, m_sq8, model_s, sub_y, 0, 0, 255u, 0);
            }

            /* Right: Warm Orange Filled Dot ● + Crisp Single-Line EXIF/Film (Exact Ref Image 1!) */
            int r_sq8 = (aa_scale_q8 * 70) / 100;
            int r_h   = ((int)aa_lh * r_sq8 + 128) >> 8;
            int r_w   = yuv_measure_aa_text(right_s, r_sq8);
            int rx    = right_edge - r_w;
            yuv_draw_aa_text(dy, dc, fmt, w, h, stride, band_y, rx, cy_bar - r_h / 2, r_sq8,
                             right_s, txt_y, 0, 0, 255u, 0);
            int dot_r = (r_h * 27) / 100;
            if (dot_r < 3) dot_r = 3;
            int dot_cx = rx - dot_r - (r_h * 45) / 100;
            yuv_fill_circle_aa(dy, dc, fmt, w, h, stride, band_y, dot_cx, cy_bar, dot_r,
                               dot_y_col, dot_cb, dot_cr);
        } else {
            int ty = cy_bar - text_h / 2;
            yuv_draw_text_5x7(dy, dc, fmt, w, h, stride, band_y, margin_x, ty, scale, brand_s,
                              txt_y, 0, 0, 255u, 0);
            int r_sc = (scale > 2) ? ((scale * 4) / 5) : scale;
            int rw = post_str_len(right_s) * 6 * r_sc;
            int rx = right_edge - rw;
            yuv_draw_text_5x7(dy, dc, fmt, w, h, stride, band_y, rx, cy_bar - (7 * r_sc) / 2, r_sc, right_s,
                              txt_y, 0, 0, 255u, 0);
            int dot_r = (r_sc * 2) > 3 ? (r_sc * 2) : 3;
            yuv_fill_circle_aa(dy, dc, fmt, w, h, stride, band_y, rx - dot_r * 3, cy_bar, dot_r,
                               dot_y_col, dot_cb, dot_cr);
        }
        return;
    }

    int eff_th = use_aa ? aa_text_h : text_h;
    int margin_x = (int)(w / 26u);
    int margin_y = (int)(full_h / 22u);
    int ty = (int)full_h - margin_y - eff_th;
    if ((int)(band_y + h) <= ty - 8) return;

    char line[76];
    char *p = line, *end = line + 74;
    if (wm->style == WM_STYLE_DATE) {
        p = post_str_cat(p, (date_str && *date_str) ? date_str : "'26 12 13", end);
    } else {
        if (wm->content == WM_CONTENT_GX9_ONLY)      p = post_str_cat(p, "LUMIX DC-GX9", end);
        else if (wm->content == WM_CONTENT_FILM_ONLY) p = post_str_cat(p, fname, end);
        else if (wm->content == WM_CONTENT_NOVA_FILM) { p = post_str_cat(p, "NOVA  |  ", end); p = post_str_cat(p, fname, end); }
        else { p = post_str_cat(p, "LUMIX GX9  |  ", end); p = post_str_cat(p, fname, end); }
        if (has_exif) {
            p = post_str_cat(p, "  |  ", end);
            p = post_str_cat(p, exif_s, end);
        }
    }
    *p = '\0';

    int tw = use_aa ? yuv_measure_aa_text(line, aa_scale_q8) : (post_str_len(line) * 6 * scale);
    int tx;
    if (wm->pos == WM_POS_BL)          tx = margin_x;
    else if (wm->pos == WM_POS_CENTER) tx = ((int)w - tw) / 2;
    else                               tx = (int)w - margin_x - tw;

    if (wm->style == WM_STYLE_DATE) {
        /* Authentic 90s retro amber/orange quartz stamp (Y=150, Cb=-69, Cr=+75) */
        yuv_draw_text_5x7(dy, dc, fmt, w, h, stride, band_y, tx, ty, scale, line, 150u, -69, 75, 238u, 1);
    } else if (use_aa) {
        /* Pure neutral white anti-aliased text (Cb=0, Cr=0 -> ZERO RGB separation!) */
        yuv_draw_aa_text(dy, dc, fmt, w, h, stride, band_y, tx, ty, aa_scale_q8, line, 246u, 0, 0, 230u, 1);
    } else {
        yuv_draw_text_5x7(dy, dc, fmt, w, h, stride, band_y, tx, ty, scale, line, 246u, 0, 0, 220u, 1);
    }
}
