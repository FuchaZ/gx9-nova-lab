/* ui.h -- the NOVA menu page, built out of upstream NOVA's page model and the unchanged upstream
 * renderer (repo/developer/src/gfx.c + assets.c).
 *
 * This is the "menu page" closure of NOVA's UI: the real `page`/`item` structs of
 * repo/developer/src/menu.h filled from the data model in port/gx9/navv4/nav_pages_v4.c (navv6:
 * page 0 = the LUT page and the page the menu opens on, page 1 = the Interface page the GX9 already
 * runs, then Image Quality / Video / Overlays / Looks / Tone tuner / Colour mixer / Hue per colour /
 * Tools / About), drawn with the public gfx.h API.  It does NOT include menu.c / disp.c / hud.c /
 * i18n.c.
 *
 * Where everything comes from (paths under repo/developer/src/):
 *   page model  menu.h:6-15
 *   content     port/gx9/navv4/nav_pages_v4.c (cites pages.c:226-242,274 and natmenu_table.inc)
 *   layout      menu.c:28-40,895-983; the Luminol three-column layout is navv4/ui.c's own
 *   colours     menu.c:17-18, accents pages.c:254-255
 *   fonts       assets.c (Barlow OFL + Material Symbols Apache-2.0, 4-bit RLE)
 *   text        gfx.c:157-226
 *
 * The page owns the whole 864x480 panel (the renderer is compiled at SCR_W=864 by gfx_wide.c, the
 * band buffer is 864x48 in navanav.c), so it is presented as one opaque surface over live view;
 * g_present() converts it to the camera's 0xRRGGBBAA word.
 */
#pragma once

#include "gfx.h"

/* Draw the page in absolute screen coordinates. Safe to call once per band: gfx.c clips every
 * primitive to the band (g_band), exactly like menu.c's menu_draw(). */
void ui_draw_page(void);

/* navv8 (Luminol confirm model): there is no modal EDIT any more.  SET on a list row cycles the
 * value and applies it immediately (navanav's nav_activate); the header LED shows whether the
 * persistent settings still have an unsaved change. */
void ui_set_dirty(int d);
int ui_dirty(void);

/* 2026-12-13 Luminol three-column focus: 0 = L1 page rail, 1 = L2 row rail, 2 = right list.
 * navanav.c moves it with KEY_PREV/KEY_NEXT (left/right) and SET; UP/DOWN acts inside the
 * focused column.  The renderer fills the focused column with the accent and collapses L1 to
 * 40 px bars when the list is focused. */
void ui_set_focus(int f);
int ui_focus(void);
/* navv9: LUT page two-step value editor.  navanav owns the state machine; ui.c draws the
 * EDIT header, the value block with < > and the SET/AF-AE hints when this is 1. */
void ui_set_edit(int e);
int ui_edit(void);

/* Sum of the advance widths of every string the page draws (gfx.c:g_text_w), used by the unicorn
 * test as a per-string / per-glyph measurement oracle. Independent of the band loop.
 * The Interface page sums the navv1 list unchanged (novahold's suites pin that number); every other
 * page sums its own model. */
unsigned ui_text_width_sum(void);

/* Which row is highlighted (0-based), the row count and the page title, for the log line. */
int ui_selected_row(void);
int ui_row_count(void);
const char *ui_title(void);

/* ---- navv3 A / navv4 / navv6 / navv7: the page model (navv4/nav_pages_v4.c) -------------------
 * Twelve DATA pages, 48 rows, 402 values, but the L1 rail shows SEVEN entries: navv6 puts LUT first
 * (index 0, the page the menu opens on), navv7 groups Overlays / Looks / Tone tuner / Colour mixer /
 * Hue per colour under "Colour" (data index 11).  ui_set_page() takes an L1 POSITION; the row/value
 * accessors address the live DATA page (ui_page_index()).
 * ui_init() builds the first page once (entry calls it before anything reads a value);
 * ui_set_page()/ui_page_next()/ui_page_prev() REPLACE title, rows and card at once, so the caller
 * must recompose the page (a page flip is not a row repaint).  The selection is kept per DATA page.
 * ui_page_index() returns the LIVE data page (0..11). */
/* navv4: forget every static (ui_ready/ui_page/SEL/PG) so the next ui_init() really rebuilds.
 * Required at entry(): the camera's soft power-off keeps RAM, and a stale PG composed as a
 * blank page (2026-12-11 white screen). */
void ui_reset(void);

void ui_init(void);
int ui_page_count(void);                    /* 7: the L1 rail (LUT, Interface, ..., About)       */
int ui_page_index(void);                    /* live DATA page, 0..11 (group children included)   */
int ui_set_page(int p);                     /* p = L1 position; 1 = the page changed (recompose) */
int ui_page_next(void);                     /* clamps at the last rail entry (no wrap)          */
int ui_page_prev(void);                     /* clamps at the first rail entry                   */

/* navv7/navv8: the L2 level -- one bucket of rows for every page.  On a group page (Colour) the
 * bucket is a sub-page and ui_sub picks one of the sub-page titles; on an ordinary page the bucket
 * is a row group and ui_sub picks one of the group titles.  The list always shows exactly the
 * selected bucket's rows.  ui_sub_step() clamps and returns 1 when the bucket changed (caller
 * recomposes); each bucket keeps its own row. */
int ui_sub_count(void);
int ui_sub_index(void);
int ui_sub_step(int delta);

/* The accent colour in force, as pages.c:254-255 defines the four of them.  On the Interface page it
 * is the value of the Accent colour row (ui_value_get(3)); on every other page that row is a content
 * row, so the setting stays pinned to the page that owns it and the menu keeps its colour across
 * pages. */
int ui_accent_index(void);                  /* 0..3, the value in force */

/* ---- novanav: row-level drawing (the interaction layer repaints two rows, never the page) ----
 * ui_nav_sel is novahold's frozen SEL made live: 0 = the first row, ui_row_count()-1 = last row.
 * ui_draw_row(i) fills the row's own rectangle with the page background first, so a row drawn on
 * its own is byte-identical to that row of a full ui_draw_page() -- that is what makes a two-row
 * repaint indistinguishable from a page repaint.  ui_row_box(i) is the exact pixel rect it writes
 * (w = h = 0 for a row outside the visible window; page 1 has 5 rows and the window shows 4). */
extern int ui_nav_sel;
int ui_set_selected_row(int i);             /* 1 = the list window scrolled (recompose instead) */
/* navv8: the data row `delta` steps to from `row` inside the current L2 bucket, or -1 at the
 * bucket's end.  Rows inside a group may skip indices (Video's Recording is rows 0/4/7), so
 * callers must not do their own old+delta arithmetic. */
int ui_row_neighbor(int row, int delta);
void ui_draw_row(int i);
void ui_row_box(int i, int *x, int *y, int *w, int *h);

/* ---- the value interface the activate model drives (navv8: SET cycles, applied immediately) ----
 * Upstream's page model keeps every value in *item->val (menu.h:8) and menu.c:123-131 change()
 * cycles it; these three calls are that arithmetic, addressed by DATA ROW OF THE CURRENT PAGE.
 * (The preview card of the old EDIT mode is gone with the Luminol layout -- the value is inline.) */
int ui_value_count(int i);                  /* 0 = the row has no value list */
int ui_value_get(int i);                    /* the index the row shows */
int ui_value_set(int i, int v);             /* store a valid index; -1 = refused (not clamped) */
