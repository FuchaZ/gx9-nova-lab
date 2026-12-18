/* GX9 Electronic Spirit Level v8.4 (Minimalist + OM SYSTEM OM-1 Mk II / OM-3 Style, Zero-FPU)
 * Geometry: DC-GX9 LCD panel = 864x480 1:1 in 1280x720 OSD; live 4:3 center = (432, 240).
 */
#pragma once
#include "../sdk/gx9.h"

#define GX9_OVL_COUNT 4u /* 0=关闭, 1=简约水平, 2=双轴极简, 3=奥之心风格 (OM SYSTEM) */

const char *gx9_ovl_name(u32 mode);

/* Draw spirit level directly into an RGBA framebuffer (used by both camera OSD and host simulator!) */
void gx9_ovl_render_fb(u32 *fb, u32 stride_px, u32 mode, int roll_deg10, int pitch_deg10);

/* Draw spirit level directly into UNCACHED OSD0/OSD1 (roll_deg10 / pitch_deg10 in tenths of degree) */
void gx9_ovl_draw_both_tilt(u32 mode, int roll_deg10, int pitch_deg10);

/* Convenience wrapper (0 deg level reference when live sensor is awaiting calibration) */
void gx9_ovl_draw_both(u32 mode);

/* Fast 2-pixel UNCACHED DDR3 check: returns 1 if overlay is still intact on both OSD0 & OSD1 */
int gx9_ovl_intact_uncached(u32 mode);

/* Cleanly erase the spirit level region(s) from both UNCACHED OSD0/OSD1 */
void gx9_ovl_clear_both(u32 mode);
