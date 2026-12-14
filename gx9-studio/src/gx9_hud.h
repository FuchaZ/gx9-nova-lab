/* NOVA GX9 v12.0 — Authentic Hardware-Bound 3:2 Minimalist Hasselblad Live View HUD (Zero-FPU!)
 *   - Exact 3:2 GX9 LCD layout (48px left bar + uncropped 4:3 center + 48px right bar)
 *   - Circular Mode Badge (aspect-corrected perfect circle on 3:2 LCD) + Mode-aware active underline (A/S/M)
 *   - Preserves Panasonic's 3 native right-edge touch tabs (Color Filter / < / Fn at x=800..863, y=200..439)
 *   - Apple-style Circular Battery Ring (Green >20%, Red <=20%, rounded caps, centered %) + Vertical Mini EV above native tabs
 *   - Live vector Flash & Metering icons + Live AF/Quality/WB/ISO/Shutter/Aperture/Focal + Equal-Height Live Histogram
 */
#pragma once
#include "../sdk/gx9.h"
#include "gx9_post.h"

#define HUD_HIST_BINS 48u

/* Protected rectangle on rear 864x480 LCD where Panasonic's 3 native right-edge Fn touch tabs live */
#define HUD_NATIVE_FN_X0 800u
#define HUD_NATIVE_FN_Y0 200u
#define HUD_NATIVE_FN_Y1 440u
/* Full-height expanded native Fn4..Fn8 / Touch-Menu drawer yield boundary (x=708..863 untouched!) */
#define HUD_FN_OPEN_X0   708u

enum {
    HUD_MODE_P     = 0,
    HUD_MODE_A     = 1,
    HUD_MODE_S     = 2,
    HUD_MODE_M     = 3,
    HUD_MODE_IA    = 4,
    HUD_MODE_C     = 5,
    HUD_MODE_MOVIE = 6
};

enum {
    HUD_QUAL_JPG   = 0,
    HUD_QUAL_RAW   = 1,
    HUD_QUAL_RAWJ  = 2
};

enum {
    HUD_FLASH_OFF  = 0,
    HUD_FLASH_AUTO = 1,
    HUD_FLASH_ON   = 2,
    HUD_FLASH_SLOW = 3
};

enum {
    HUD_METER_MULTI  = 0,
    HUD_METER_CENTER = 1,
    HUD_METER_SPOT   = 2
};

typedef struct {
    u8  lut_enabled;
    u8  wm_enabled;
    u8  bat_pct;        /* 0..100 (<=20 renders Apple Red ring, >20 renders Apple Green ring) */
    u8  ev_valid;
    i8  ev_thirds;      /* -15..+15 in 1/3 EV steps (0 = 0.0, +1 = +0.3, -2 = -0.7) */
    i8  vignette;       /* -9..+9 (renders subtle real-time radial optical vignette on Live View OSD!) */
    u8  hist_valid;     /* 1 = live YUV luminance histogram sampled from camera Live View buffer */
    u8  mode_kind;      /* HUD_MODE_* (drives bottom active underline: A=Av, S=Tv, M=Both, P/iA=None) */
    u8  is_mf;          /* 0 = AF, 1 = MF (highlights MF badge) */
    u8  qual_mode;      /* HUD_QUAL_JPG / HUD_QUAL_RAW / HUD_QUAL_RAWJ */
    u8  flash_mode;     /* HUD_FLASH_OFF / AUTO / ON / SLOW */
    u8  meter_mode;     /* HUD_METER_MULTI / CENTER / SPOT */
    u8  is_stabilized;  /* 1 = IS active */
    u8  iso_auto;       /* 1 = Auto ISO active */
    u8  preserve_fn;    /* 1 = keep x=800..863, y=200..439 transparent for Panasonic's 3 native Fn tabs */
    u8  fn_drawer_open; /* 1 = native Fn4..Fn8 / right touch drawer expanded -> yield x=708..863 across y=0..479! */
    u32 shots_left;     /* remaining shots (9999 = "9999+") */
    char mode_str[4];   /* "A", "M", "S", "P", "C", "iA" */
    char af_str[6];     /* "AFS", "AFF", "AFC", "MF" */
    char wb_str[6];     /* "AWB", "AWBc", "DAY", "CLD", "SHD", "INC", "5200K" */
    char film_name[28]; /* active film name (e.g., "Classic Chrome") */
    char clock_str[8];  /* "20:16" */
    gx9_live_exif_t exif;
    u8  hist[HUD_HIST_BINS]; /* 0..255 normalized 48-bin live luminance histogram */
} gx9_hud_state_t;

/* Bind 4-bit AA fonts from NOVAUI.BIN v4 (f0=16pt, f1=20pt, f_wm=Futura-Medium 26pt) */
void gx9_hud_set_fonts(const u8 *f0, const u8 *f1, const u8 *f_wm);

/* Render one horizontal band [ry .. ry+rh) of the v3 Custom 3:2 Minimalist HUD (864x480 RGBA8888) */
void gx9_hud_render_band(const gx9_hud_state_t *st, u32 ry, u32 rh, u32 *out_buf);

/* Full-frame render convenience wrapper (used by host simulator & tests) */
void gx9_hud_render_full(const gx9_hud_state_t *st, u32 *out_864x480);

/* Auto-discover Venus Engine Live View PIC1 Y-plane descriptor near 0x05f8d8a0 and compute
 * a real-time 48-bin luminance histogram in <0.08ms! Returns 1 on valid live sample, 0 otherwise. */
int gx9_hud_sample_live_hist(u8 out_bins[HUD_HIST_BINS], u32 *out_pic1_addr, u32 *out_pic1_desc);

/* Fast (<0.4ms) cleaner for stock Live View (when Custom HUD is OFF):
 * Removes ONLY the ugly neutral dark-grey semi-transparent brackets in the center of Panasonic's
 * native spirit level while preserving the thin yellow/green horizon line and green AF frame! */
void gx9_hud_clean_native_level_box(u32 fb_cached, u32 disp_w, u32 disp_h, u32 stride_b);

/* Paint subtle radial optical vignette preview onto Live View buffer when Custom HUD is OFF & vig < 0 */
void gx9_hud_overlay_vignette_fb(u32 fb_cached, u32 disp_w, u32 disp_h, u32 stride_b, int vig);
