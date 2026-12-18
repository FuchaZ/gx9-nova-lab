/* GX9 Hardware ISP Cascade Engine (Zero-FPU, freestanding ARMv7-A Thumb-2)
 * Tier 1 + Tier 2 upgraded build:
 *   1. 13-bit Linear RGB White Balance Gains (NOVA Film WB auto-shift + manual Warmth/Tint)
 *   2. 28-segment Hardware Tone Curve / Gamma (8 presets: STOCK, FILM S, DEEP, MATTE,
 *      L.Monochrome D, Cinelike D, Cinelike V, V-Log L + shadow toe modulation)
 *   3. 4-channel Hardware Chroma Saturation (with fingerprint anti-compounding)
 */
#pragma once
#include "../sdk/gx9.h"

typedef signed char i8;

/* 0=STOCK, 1=FILM S, 2=DEEP, 3=MATTE, 4=MNOD (L.Mono D), 5=CIND (Cinelike D), 6=CINV (Cinelike V), 7=VLOG (V-Log L) */
#define GX9_TONE_PRESET_COUNT 8u

typedef struct {
    u32 enabled;        /* 1 = ISP hardware cascade active */
    u32 tone_preset;    /* 0..GX9_TONE_PRESET_COUNT-1 */
    i8  shd;            /* -9..+9 (shadow toe modulation on 28-seg tone curve) */
    i8  sat;            /* -9..+9 (4-ch hardware chroma gain) */
    i8  warmth;         /* -9..+9 (manual 13-bit linear R/B WB gain) */
    i8  tint;           /* -9..+9 (manual 13-bit linear G WB gain) */
    u8  film_wb_on;     /* 1 = apply NOVA per-film characteristic WB shift */
    i8  film_wb_ab;     /* per-film characteristic Amber(+)/Blue(-) shift */
    i8  film_wb_gm;     /* per-film characteristic Green(+)/Magenta(-) shift */
    u8  pad0;
    u32 pushes;         /* total ISP frames processed */
    u32 wb_writes;      /* frames where 13-bit linear WB was applied */
    u32 tone_writes;    /* frames where 28-seg tone curve was applied */
    u32 chroma_writes;  /* frames where 4-ch chroma gain was applied */
} gx9_isp_cfg_t;

extern volatile gx9_isp_cfg_t g_isp;

/* Returns short 6-char preset name for HUD */
const char *gx9_tone_preset_name(u32 preset);

/* Evaluate relative display-referred tone curve of hardware 28-segment ISP preset (Q14: 0..16384).
 * Computes g_preset(g_stock^-1(y_q14)) so the top-left film curve accurately tracks 基础曲线 changes! */
int gx9_isp_eval_tone_q14(u32 preset, int y_q14);

/* Reset fingerprint caches (call when switching presets/disabling) */
void gx9_isp_reset_cache(void);

/* Lookup NOVA characteristic Film WB shift (ab, gm) by LUT name (case-insensitive substring) */
void gx9_film_wb_lookup(const char *name, i8 *ab_out, i8 *gm_out);

/* Pure integer 13-bit WB / 28-seg Tone Curve / 4-ch Chroma primitives */
int gx9_isp_apply_wb(u8 *image, int r_pct, int g_pct, int b_pct);
int gx9_isp_apply_tone(u8 *image, u32 preset, int shd);
int gx9_isp_apply_chroma(u8 *image, int sat_pct);

/* Called synchronously from gx9_isp_tramp (0x0403f042) with r0 = image struct base */
void gx9_isp_before(u8 *image);
