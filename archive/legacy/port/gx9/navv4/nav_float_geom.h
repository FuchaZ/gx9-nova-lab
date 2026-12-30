/* nav_float_geom.h -- pure integer geometry of the LUT floating card (A3).
 *
 * WHY THIS EXISTS
 *   The A-route card in nav_float.c (2026-12-13) is drawn with the CPU raster path and is already
 *   verified on the camera.  The B route replaces the drawing calls with OpenVG primitives (M2),
 *   but the GEOMETRY must stay identical: Luminol's 376x432 picker at (24,76), scaled by 0.85 to
 *   this panel's 320x368 card at (20,56).  This module is that geometry as pure integer functions,
 *   so a host test can pin every rectangle, the six-row window, the scrollbar and the strength bar
 *   without a camera, a framebuffer or a renderer.
 *
 * IT DOES NOT DRAW, CALL FIRMWARE, OR TOUCH THE CARD.  nav_float.c keeps its own drawing code
 * (byte-for-byte the verified A route); this module is the single source the future VG port can
 * call, and test_nav_float_geom.c compares its answers with the constants and formulas in
 * nav_float.c / nav_float.h.
 *
 * SCALE PROVENANCE (nav_float.h:18-40)
 *   Luminol lut17.c:5203-5209,5224: cw=376 ch=432 cx=24 cy=76 row_h=48 list_y=cy+62.
 *   Here:                            w=320  h=368  x=20 y=56 row_h=41 list_y=y+53.
 */
#ifndef NAV_FLOAT_GEOM_H
#define NAV_FLOAT_GEOM_H

#include "nav_float.h"

typedef struct {
    int x, y, w, h, r;          /* r = corner radius; 0 for a plain fill */
} nfg_rect;

/* the card itself.  frame = the 1 px frosted border (FL_RECT_*), glass = the inner panel. */
nfg_rect nfg_card_frame(void);
nfg_rect nfg_card_glass(void);

/* header: the 4x20 amber bar, the header divider, and the two text baselines. */
nfg_rect nfg_header_bar(void);
int      nfg_header_divider_y(void);
int      nfg_header_title_x(void);
int      nfg_header_title_baseline(void);
int      nfg_header_counter_baseline(void);

/* the six visible catalog rows (slot 0..FL_ROWS-1).  Out-of-range slots return a zero rect. */
nfg_rect nfg_row_sel(int slot);          /* the amber background of the selected row          */
nfg_rect nfg_row_tag(int slot);          /* the 52x25 slot tag background                     */
int      nfg_row_label_x(void);
int      nfg_row_label_baseline(int slot);
int      nfg_row_label_max_w(void);
int      nfg_row_tag_baseline(int slot);
int      nfg_row_tag_text_x(int tag_w);   /* centred in the 52 px tag background */

/* the right-edge scrollbar.  A catalog with total <= FL_ROWS has no track/thumb (0 rects). */
nfg_rect nfg_scroll_track(int total);
nfg_rect nfg_scroll_thumb(int total, int scroll);
int      nfg_scroll_max(int total);      /* total - FL_ROWS, clamped to >= 0                  */
int      nfg_scroll_clamp(int total, int scroll);

/* the strength footer: divider, bar, fill and knob.  pct is 0..100 in 25 % rungs. */
int      nfg_footer_divider_y(void);
nfg_rect nfg_footer_bar(void);
int      nfg_footer_fill_w(int pct);
nfg_rect nfg_footer_knob(int pct);
int      nfg_footer_label_baseline(void);
int      nfg_footer_pct_baseline(void);

/* the band clip test nav_float_draw() uses: does [y0, y0+h) meet the card's outer rectangle? */
int      nfg_intersects_card(int y0, int h);

#endif /* NAV_FLOAT_GEOM_H */
