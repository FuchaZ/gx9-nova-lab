/* nav_pages_v4.h -- the page model of the NOVA-GX9 navigation menu: one title, N rows, each row a
 * label, an ordered list of values, a current value and (where upstream has one) a help text.
 *
 * DATA ONLY.  Nothing here calls the firmware, touches a camera setting, writes a payload or
 * replaces novanav/novahold: this file is a pure description of menu content.  navv6 (2026-12-13)
 * puts the LUT page first (page 0, the page the menu opens on); page 1 is the Interface page that
 * already runs on the GX9 (port/gx9/novanav/ui.c); page 2 is Image Quality; pages 3..4 are navv4's
 * Video and Overlays; navv5 adds pages 5..10 Looks / Tone tuner / Colour mixer / Hue per colour /
 * Tools / About from repo/developer/src/pages.c (see nav_pages_v4.c for the file:line of every
 * string).
 *
 * Where the strings come from (all paths under repo/developer/src/, read-only copy of upstream):
 *   page model        pages.c:269-294   (the `page` table of NOVA's own tabs)
 *   Interface rows    pages.c:226-242,274;  values pages.c:216,219,221;  i18n.c:19-24
 *   camera rows       natmenu_table.inc  (generated from the GX80 v1.2 firmware: nm_s9_rows =
 *                     English row labels, nm_values = English value labels)
 *   page titles       natmenu_table.inc:738 ("Image Quality" sub-tab of the camera menu)
 *                     pages.c:271,272 ("Exposure", "Focus" tabs)
 * The exact file:line of every string is in reports/nav-pages.md and in the comments of
 * nav_pages.c.  Strings are ASCII and the language pack looks them up by FNV hash, so they are
 * byte-for-byte the upstream text -- do not "improve" the wording without changing the pack.
 *
 * Every function is bounds-safe: a page/row/value index outside the model returns 0 (NULL) for
 * a string, 0 for a count and -1 for the current-value index.  No function asserts or traps.
 */
#ifndef NAV_PAGES_H
#define NAV_PAGES_H

/* navv5 GX9-trimmed (2026-12-09): Interface / Image Quality / Video / Overlays /
 * Looks / Tone tuner / Colour mixer / Hue per colour / Tools / About = 10.  The GX9-native
 * Exposure and Focus pages were dropped, as were the camera rows the GX9 already has.
 * navv7 (2026-12-13) appends the "Colour" group (index 11) and turns the L1 rail into 7 entries:
 * LUT / Interface / Image Quality / Video / Colour / Tools / About.  ui.c sizes its per-page
 * selection and value tables with NAV_MAX_PAGES, so it must cover every data index (12). */
#define NAV_MAX_PAGES 12
/* the largest group in the rail (the Colour group has five sub-pages) */
#define NAV_MAX_SUBS  5
/* navv8: the most row groups one ordinary page has (Video: Recording / Quality / Sensor /
 * Effects).  ui.c sizes its per-group selection memory with this. */
#define NAV_MAX_GROUPS 4
/* navv6: the LUT page is page 0 (front of the rail; the menu opens on it).  Exported so navanav.c
 * can name it when it commits the row's value into nav_store's LUT_IDX without hard-coding the
 * index in two places. */
#define NAV_LUT_PAGE  0

typedef struct { const char *title; int rows; } nav_page_info;

int nav_page_count(void);                       /* 7: the L1 rail (LUT first), groups included     */
const char *nav_page_title(int page);
int nav_page_rows(int page);
const char *nav_page_row_label(int page, int row);
int nav_page_row_choices(int page, int row);    /* number of values the row cycles through         */
const char *nav_page_row_value(int page, int row, int idx);
const char *nav_page_row_help(int page, int row);   /* 0 when upstream has no English help text    */

/* ---- navv7: the rail and the groups ---------------------------------------------------------- */
/* L1 position -> data page index (-1 out of range).  nav_page_count() is the rail length, while the
 * pages keep their data indices (the accessors above still take a data index). */
int nav_page_l1(int pos);
/* data page index -> L1 position (-1 when the page is not on the rail, e.g. a group child). */
int nav_page_l1_pos(int page);
/* number of sub-pages of a group (0 for an ordinary page) and their data indices. */
int nav_page_subs(int page);
int nav_page_sub_page(int page, int sub);

/* ---- navv8: row groups -- the ordinary page's real second level -------------------------------
 * navv7 gave the Colour group sub-pages but left every other page's L2 rail drawing the same row
 * labels the list drew (a fake level).  navv8 partitions each ordinary page's rows into named
 * groups: the L2 rail shows the group titles and the list shows only that group's rows.  Rows
 * keep their data indices (ui_value_* and nav_store / nav_lut all address rows by data index), so
 * a group's rows are an INDEX LIST, not a range, and may skip around (Video's "Recording" holds
 * rows 0, 4 and 7).  A group page (Colour) has subs and no groups; a child of a group page is
 * displayed flat. */
int nav_page_groups(int page);                       /* 0: none (group page / group child)      */
const char *nav_page_group_title(int page, int g);
int nav_page_group_rows(int page, int g);            /* rows in the group                       */
int nav_page_group_row(int page, int g, int i);      /* data-row index of group row i, -1 OOR   */
int nav_page_group_of(int page, int row);            /* group holding a data row, -1 when none  */

/* ---- additive helpers: not part of the fixed 8-call contract above ------------------------- */
/* title/row count of a page in one call (0 when page is out of range); used to build the page
 * list without calling nav_page_title()/nav_page_rows() twice per page */
const nav_page_info *nav_page_get(int page);
/* index of the value the row currently shows, 0..nav_page_row_choices()-1, -1 when out of range.
 * The Interface page (page 1 since navv6) holds the real defaults (port/gx9/novanav/ui.c:60); the
 * other content pages hold 0 (first value) until the camera-state read is wired -- see
 * reports/nav-pages.md "integration". */
int nav_page_row_current(int page, int row);
const char *nav_page_row_current_value(int page, int row);      /* 0 when out of range */
int nav_page_value_index(int page, int row, const char *value); /* -1 when not in the list */

#endif /* NAV_PAGES_H */
