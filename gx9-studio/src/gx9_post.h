/* GX9 Still JPEG Post-Processing Engine v8.2 (Zero-FPU, JPEG-only, RAW untouched!)
 * Runs cleanly inside worker 0x0403b572 -> gx9_grain_blend_hook(rq) band-by-band:
 *   1. True Uncropped Gallery Frame Rescaler (preserves 100% of original photo, zero crop, zero squish!)
 *   2. G9 Organic Film Grain (6 levels, applied only to photo area, never noisy on white gallery frame!)
 *   3. True Radial Vignette (baked into 20MP JPEG luma plane)
 *   4. Hardware-Verified Signed-Chroma Venus Engine Direct-Out Watermark (Leica White Frame,
 *      Dark Gold Frame, Minimal Corner Stamp, Classic Film Date Stamp + Aperture/Shutter/ISO EXIF!)
 */
#pragma once
#include "../sdk/gx9.h"

typedef signed char  i8;
typedef signed short i16;

enum {
    WM_STYLE_FUJI_WHITE  = 0u, /* 极简白框 (窄三边等宽 + 橙点极简底栏) */
    WM_STYLE_HASSY_WHITE = 1u, /* 居中白框 (窄三边等宽 + 拍立得居中排版) */
    WM_STYLE_DARK_BAR    = 2u, /* 暗黑极简 (窄三边黑框 + 松下金点) */
    WM_STYLE_CORNER      = 3u, /* 极简透明角标 */
    WM_STYLE_DATE        = 4u, /* 复古胶片日期印 */
    WM_STYLE_COUNT       = 5u,
    /* Legacy alias for host tests / callers */
    WM_STYLE_WHITE_BAR   = WM_STYLE_FUJI_WHITE,
};

enum {
    WM_POS_BR     = 0u, /* 右下角 */
    WM_POS_BL     = 1u, /* 左下角 */
    WM_POS_CENTER = 2u, /* 底部居中 */
    WM_POS_COUNT  = 3u,
};

enum {
    WM_CONTENT_GX9_FILM  = 0u, /* LUMIX DC-GX9 | <FILM> */
    WM_CONTENT_GX9_ONLY  = 1u, /* LUMIX DC-GX9 */
    WM_CONTENT_NOVA_FILM = 2u, /* NOVA FILM | <FILM> */
    WM_CONTENT_FILM_ONLY = 3u, /* <FILM> */
    WM_CONTENT_COUNT     = 4u,
};

enum {
    WM_SIZE_SMALL  = 0u,
    WM_SIZE_MEDIUM = 1u,
    WM_SIZE_LARGE  = 2u,
    WM_SIZE_COUNT  = 3u,
};

#define WM_EXIF_OFF    0u
#define WM_EXIF_AUTO   1u
#define WM_AP_COUNT   14u /* 0=关闭, 1=自动, 2=f/1.4 .. 13=f/16 */
#define WM_TV_COUNT   11u /* 0=关闭, 1=自动, 2=1/15s .. 10=1/4000s */
#define WM_ISO_COUNT   9u /* 0=关闭, 1=自动, 2=ISO 100 .. 8=ISO 6400 */

typedef struct {
    u8 enabled;     /* 0=关, 1=开 */
    u8 style;       /* WM_STYLE_* */
    u8 pos;         /* WM_POS_* */
    u8 content;     /* WM_CONTENT_* */
    u8 size;        /* WM_SIZE_* */
    u8 ap_idx;      /* 0=关, 1=自动, 2..WM_AP_COUNT-1 */
    u8 tv_idx;      /* 0=关, 1=自动, 2..WM_TV_COUNT-1 */
    u8 iso_idx;     /* 0=关, 1=自动, 2..WM_ISO_COUNT-1 */
} gx9_wm_cfg_t;

/* Real-time hardware camera exposure snapshot (DC-GX9 v1.5 verified: 0x05f7db14, req+0x8c, req+0x11c) */
typedef struct {
    i16 av_apex256; /* Live Aperture APEX*256 (e.g. 392 = f/1.7, 597 = f/2.2) */
    i16 tv_apex256; /* Live Shutter  APEX*256 (e.g. 1409 = 1/50s, 1366 = 1/40s) */
    u32 iso;        /* Live Integer ISO (e.g. 400, 500, 640, 1250) */
    u32 fl100;      /* Live Focal Length x 100 (e.g. 2000 = 20mm, 4250 = 42.5mm) */
    u8  av_ok;
    u8  tv_ok;
    u8  iso_ok;
    u8  fl_ok;
} gx9_live_exif_t;

typedef struct {
    int active;       /* 1 = slim 3-side framed gallery layout active */
    u32 pad_x;        /* even left/right slim border width (px, == pad_t!) */
    u32 pad_t;        /* even top slim border height (px, == pad_x!) */
    u32 inner_w;      /* even scaled photo width (px) */
    u32 inner_h;      /* even scaled photo height (px) */
    u32 bar_h;        /* bottom footer chin height (px) */
    u32 sym_two_band; /* 1 = GX9 2-band zero-seam uniform-scale mode (src_y=half_h pinned at out_y=half_h) */
    u32 y_step_q16;   /* uniform Q16 vertical source step per output row */
} gx9_gallery_geom_t;

/* Optional: bind NOVAUI.BIN v2 F24 font block for crisp anti-aliased Leica/Lumix watermark text */
void gx9_post_set_aa_font(const u8 *font_v2_block);

/* Zero-FPU Panasonic APEX, ISO & Focal-Length formatters + option label helpers */
int         gx9_fmt_aperture(char *buf, int av_apex256);
int         gx9_fmt_shutter(char *buf, int tv_apex256);
int         gx9_fmt_iso(char *buf, u32 iso);
int         gx9_fmt_focal(char *buf, u32 fl100);
const char *gx9_wm_ap_label(u32 idx);
const char *gx9_wm_tv_label(u32 idx);
const char *gx9_wm_iso_label(u32 idx);
int         gx9_wm_format_exif(const gx9_wm_cfg_t *wm, const gx9_live_exif_t *live, char *out, u32 max_len);

/* Compute exact aspect-preserving uncropped gallery border geometry for (W x H).
 *   - two_band_sym=1: GX9 20MP 2-band mode (full_h == 2*h): sets pad_t == bar_h so Band 0 reads ONLY Band 0
 *     and Band 1 reads ONLY Band 1, with 0% crop, exact aspect ratio, and zero seam discontinuity!
 *   - in_place=1: full_src==full_dst (pad_t=0 guarantees src_y >= dst_y on every row). */
void gx9_post_calc_gallery(u32 w, u32 full_h, const gx9_wm_cfg_t *wm, int in_place, int two_band_sym,
                           gx9_gallery_geom_t *out);

/* Render one horizontal band [band_y .. band_y+h) of an uncropped gallery frame by scaling
 * src_y / src_c (covering rows [src_y_base .. src_y_base + src_h), stride src_stride) into dy / dc. */
int gx9_post_render_gallery_band(const u8 *src_y, const u8 *src_c, u32 src_stride,
                                 u32 src_y_base, u32 src_h,
                                 u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                                 u32 band_y, u32 full_h, const gx9_wm_cfg_t *wm,
                                 const gx9_gallery_geom_t *geom);

/* Apply radial vignette to a horizontal luma strip [band_y .. band_y + h) of a (w x full_h) photo.
 * vig: -9..+9 (negative darkens corners, positive brightens corners). Zero-FPU integer math. */
void gx9_post_apply_vignette(u8 *dy, u32 w, u32 h, u32 stride,
                             u32 band_y, u32 full_h, int vig);

/* Render real-time direct-out watermark into YUV band (dy + dc, signed Venus Engine NV12/NV16).
 * If geom != NULL && geom->active, draws typography cleanly in the uncropped bottom footer! */
void gx9_post_apply_watermark(u8 *dy, u8 *dc, u32 fmt, u32 w, u32 h, u32 stride,
                              u32 band_y, u32 full_h,
                              const gx9_wm_cfg_t *wm,
                              const gx9_gallery_geom_t *geom,
                              const char *film_name,
                              const char *date_str,
                              const gx9_live_exif_t *live_exif);
