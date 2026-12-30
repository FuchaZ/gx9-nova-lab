/* nav_float.h -- the LUT floating card (navv23, 2026-12-13).
 *
 * WHAT THIS IS
 *   A feature-level port of Luminol's Live View LUT picker
 *   (_refs/Luminol/plugins/lut17.c:5201 lut17_hud_render_picker) onto this payload's CPU
 *   raster path.  Luminol draws it with the kernel's OpenVG HUD API; the GX9 payload has no
 *   plugin ABI and no OpenVG entry, so the same card is drawn with the upstream renderer
 *   (gfx.c) into the existing 864x48 band buffer and alpha-blended into the buffer the
 *   firmware is about to scan out.  The card keeps Luminol's geometry, palette and key model,
 *   not its drawing calls.
 *
 * WHY A SEPARATE FILE
 *   navanav.c owns the funnel, the freeze, the log and the fail-closed ladder; this file owns
 *   only the card: the 6-row catalog window, the strength bar, the key handling, and the
 *   blend.  It never touches the surface record, *idxp, eglWaitClient or the budget -- the
 *   swap hook returns 0 after this file drew, which is what makes the window "floating".
 *
 * GEOMETRY (864x480 panel, Luminol's 376x432 card scaled by 0.85)
 *   Luminol: cw=376 ch=432 cx=24 cy=76 row_h=48 list_y=cy+62 (surface 960x640).
 *   Here:    w=320  h=368  x=20  y=56  row_h=41 list_y=y+53   (panel 864x480).
 *
 * NO CARD I/O
 *   nav_float_enter() runs on the entry/key task and is allowed to read the card (it warms
 *   the per-slot table caches).  Everything below nav_float_draw()/nav_float_blit() runs
 *   inside the swap hook and must not open a file.
 */
#ifndef NAV_FLOAT_H
#define NAV_FLOAT_H

/* ---- geometry (Luminol: cw/ch/cx/cy/row_h/list_y at lut17.c:5203-5209,5224) ----
 * 2026-12-14: 6x41 -> 8x34 so one page shows more LUTs.  FL_H stays 368 (the card's own
 * rectangle is unchanged, so the "nothing outside the card" contract and its test still hold):
 *   list 109..381 (8 * 34), footer line 386, bar 412, knob 409..421, card bottom 424. */
#define FL_X        20
#define FL_Y        56
#define FL_W        320
#define FL_H        368
#define FL_ROW_H    34
#define FL_ROWS     8
#define FL_LIST_Y   (FL_Y + 53)          /* Luminol: cy + 62 */
#define FL_FOOT_Y   (FL_LIST_Y + FL_ROWS * FL_ROW_H + 5)
#define FL_BAR_Y    (FL_FOOT_Y + 26)     /* Luminol: cy + 402, scaled 0.85 */
#define FL_HEAD_Y   (FL_Y + 46)          /* header divider, Luminol: cy + 54 */

/* the rectangle the card occupies, INCLUDING the 1 px frosted border (Luminol: cx-1/cy-1/cw+2) */
#define FL_RECT_X   (FL_X - 1)
#define FL_RECT_Y   (FL_Y - 1)
#define FL_RECT_W   (FL_W + 2)
#define FL_RECT_H   (FL_H + 2)

/* how many catalog tables enter() may pre-load before the card is shown (S5L has 4 slots) */
#define FL_PRELOAD  8

/* ---- lifecycle ---- */
int  nav_float_enter(void);          /* warm the caches, take the selection; runs OUTSIDE the hook */
void nav_float_leave(void);
int  nav_float_active(void);

/* ---- keys (press = the same 0->1 edge mask navanav's nav_key() decodes) ---- */
/* 0 = not consumed, 1 = consumed, 2 = the caller must close the float (Fn2). */
int  nav_float_key(unsigned press);
/* 2026-12-14: auto-repeat while UP/DOWN is held.  Call once per exchange with the live key
 * word and p_ticks(); it moves the selection after FL_REP_DELAY_MS and every FL_REP_PERIOD_MS
 * after that.  Returns 1 when it moved.  A release (or a different key word) resets the timer. */
int  nav_float_hold(unsigned kw, unsigned now);
/* Masks, set once from cfg after cfg_load().  fprev/fnext are the strength keys and are
 * SEPARATE from KEY_PREV/KEY_NEXT on purpose: the GX9's left/right masks are not measured
 * (navanav.c:2297-2300), so a wrong guess must not reach the full-screen menu. */
void nav_float_set_keys(unsigned up, unsigned down, unsigned set,
                        unsigned prev, unsigned next, unsigned afae, unsigned back);
void nav_float_set_live(int on);
/* 2026-12-14: the smoked-glass alpha (0..255).  Default 148 = 70 % of the old 0xD4 (212). */
void nav_float_set_glass(unsigned a);
unsigned nav_float_glass(void);

/* ---- probe (FPROBE): a solid rectangle that uses the same blend path as the card ---- */
typedef struct { int x, y, w, h; } fl_rect;
void nav_float_set_probe(const fl_rect *r, unsigned alpha);

/* ---- drawing (inside the swap hook) ---- */
/* Clears the card rectangle inside this band and draws the card.
 * The caller must have called g_band(band_buf, y0, h) first.  Returns 0 when this band does
 * not intersect the card (nothing was touched). */
int  nav_float_draw(int y0, int h);
/* Same, for FPROBE: a solid rectangle instead of the card. */
int  nav_float_probe_draw(int y0, int h);

/* Blend one rectangle of the band buffer into the target scan-out buffer.
 *   base   = the target buffer's base address (as the record names it)
 *   stride = its byte stride
 * mode 0 = hardware alpha: write (c << 8) | alpha, let the display layer composite
 * mode 1 = software alpha: mul8() over the live pixel, result alpha 255
 * Only [x0,x1) x [ry0,ry1) is read and written; the cache is dropped before the read and
 * cleaned after the write.  Returns the number of pixels written. */
unsigned nav_float_blit(unsigned base, unsigned stride, int band_y0, int band_h,
                        int x0, int x1, int ry0, int ry1, int mode, unsigned alpha);

/* The card's / probe's rectangle (for the caller's blit call). */
void nav_float_rect(int *x0, int *x1, int *y0, int *y1);
void nav_float_probe_rect(int *x0, int *x1, int *y0, int *y1);

/* ---- the blend, exposed for the host test (pure, no state) ---- */
/* dst is the camera word 0xRRGGBBAA, src is the renderer word 0xAARRGGBB.
 * alpha 0 returns dst unchanged; alpha 255 is an opaque fast path. */
unsigned nav_float_mix_px(unsigned dst, unsigned src);

/* ---- counters (log) ---- */
unsigned nav_float_frames(void);
unsigned nav_float_pixels(void);
unsigned nav_float_last_ms(void);
unsigned nav_float_selection(void);
unsigned nav_float_scroll(void);

#endif /* NAV_FLOAT_H */
