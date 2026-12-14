/* NOVAX9-Port v8.3 — Chinese Touch Studio UI Renderer (864x480, Zero-FPU)
 *   - 13 Film-Matched Nano Banana 3 35mm Canisters (NOVAUI.BIN v3)
 *   - Silky-Smooth 4-Bit (16-Level) Anti-Aliased Larger Chinese & Barlow Fonts
 *   - 2-Pane Film Shelf Navigation (Left Category Focus <-> Right 4x3 Film Grid Focus)
 *   - Real Active 9x9x9 Film LUT Characteristic Tone Curve (Raw Film Baseline + Live White Curve)
 */
#pragma once
#include "../sdk/gx9.h"
#include "gx9_grade.h"
#include "gx9_post.h"

#define UI_SCR_W       864u
#define UI_SCR_H       480u
#define UI_BAND_H       16u
#define UI_BANDS       (UI_SCR_H / UI_BAND_H) /* 30 bands -> 54.0 KiB shared scratch (>= 53.75 KiB cube & peek!) */

#define SHELF_COLS      4u
#define SHELF_ROWS      3u
#define SHELF_PER_PAGE 12u

/* Live View Lumix LUT icon: empty black pillarbox under [A] (zero native icon overlap!) */
#define LV_BADGE_X      14u
#define LV_BADGE_Y      78u
#define LV_BADGE_W      84u
#define LV_BADGE_H      36u

/* Bottom 1-line Live Peek bar geometry */
#define PEEK_X         112u
#define PEEK_Y         428u
#define PEEK_W         640u
#define PEEK_H          42u

/* Hardware OSD Alpha=0x00 transparent Live View window inside UI_PAGE_ADJUST (bottom-left 1/4) */
#define ADJ_LV_X        18u
#define ADJ_LV_Y       250u
#define ADJ_LV_W       406u
#define ADJ_LV_H       184u

#define NOVAUI_MAGIC     0x4955564eu /* "NVUI" */
#define NOVAUI_VER       4u
#define NOVAUI_CAN_COUNT 13u
#define NOVAUI_MAX_SZ    323584u     /* 316 KiB RAM ceiling for A:\NOVAUI.BIN v4 (Futura WM font + M43 crest + 13 canisters!) */

enum {
    UI_PAGE_HOME      = 0u, /* 大主菜单 */
    UI_PAGE_SHELF     = 1u, /* 左侧分类 + 右侧 4x3 胶卷架 */
    UI_PAGE_FINETUNE  = 2u, /* 胶卷微调 */
    UI_PAGE_ADJUST    = 3u, /* 专业调整 */
    UI_PAGE_HSL       = 4u, /* 8色段 HSL 分色 */
    UI_PAGE_INTERFACE = 5u, /* 界面设置 */
    UI_PAGE_WATERMARK = 6u, /* 相机直出水印 */
    UI_PAGE_TOOLS     = 7u, /* 实用工具箱 */
};

enum {
    HOME_FOCUS_FILM      = 0u,
    HOME_FOCUS_FINETUNE  = 1u,
    HOME_FOCUS_STRENGTH  = 2u,
    HOME_FOCUS_INTERFACE = 3u,
    HOME_FOCUS_ADJUST    = 4u,
    HOME_FOCUS_TOOLS     = 5u,
    HOME_FOCUS_COUNT     = 6u,
};

enum {
    UI_THEME_GOLD   = 0u, /* 松下金 */
    UI_THEME_LEICA  = 1u, /* 徕卡红 */
    UI_THEME_CYAN   = 2u, /* 极光青 */
    UI_THEME_MONO   = 3u, /* 纯白极简 */
    UI_THEME_FUJI   = 4u, /* 富士绿 */
    UI_THEME_KODAK  = 5u, /* 柯达橙 */
    UI_THEME_HASSEL = 6u, /* 哈苏蓝 */
    UI_THEME_SAKURA = 7u, /* 樱花粉 */
    UI_THEME_COUNT  = 8u,
};

enum {
    UI_NAV_FULL  = 0u,
    UI_NAV_MINI  = 1u,
    UI_NAV_HIDE  = 2u,
    UI_NAV_COUNT = 3u,
};

enum {
    ASSIST_OFF         = 0u,
    ASSIST_FALSE_COLOR = 1u,
    ASSIST_CLIPPING    = 2u,
    ASSIST_NIGHT_RED   = 3u,
    ASSIST_COUNT       = 4u,
};

/* Full-screen touch hit action types (shared between gx9_ui.c hit-tester & gx9_ldr.c touch handler) */
enum {
    UI_HIT_NONE         = 0u,
    UI_HIT_BACK         = 1u,
    UI_HIT_TOGGLE_LUT   = 2u,
    UI_HIT_FILM_PREV    = 3u,
    UI_HIT_FILM_NEXT    = 4u,
    UI_HIT_OPEN_PAGE    = 5u,  /* param = UI_PAGE_* */
    UI_HIT_SLIDER       = 6u,  /* param = row/id, val_pct = 0..100 */
    UI_HIT_ROW          = 7u,  /* param = row index */
    UI_HIT_SHELF_TAB    = 8u,  /* param = tab index (0..tab_count-1) */
    UI_HIT_SHELF_TILE   = 9u,  /* param = tile index (0..11) */
    UI_HIT_SHELF_PAGE   = 10u, /* param = 0 (prev) / 1 (next) */
    UI_HIT_FT_BTN       = 11u, /* param = 0 (save) / 1 (reset) */
    UI_HIT_HSL_BAND     = 12u, /* param = 0..7 */
    UI_HIT_PEEK         = 13u, /* toggle live view peek */
    UI_HIT_FAV_TOGGLE   = 14u, /* toggle active film favorite star */
    UI_HIT_THEME_SWATCH = 15u, /* param = 0..7 direct theme swatch tap */
};

typedef struct {
    u32 kind;      /* UI_HIT_* */
    u32 param;     /* row / page / tile / tab / band */
    int val_pct;   /* 0..100 horizontal ratio for continuous slider drag */
} gx9_ui_hit_t;

typedef struct {
    const char *name;
    u16 slot;
    u8  can_id;
    u8  is_fav;
    u8  is_active;
    u8  pad[3];
} gx9_shelf_tile_t;

enum {
    UI_SCALE_STD   = 0u, /* 标准 */
    UI_SCALE_LARGE = 1u, /* 放大 */
    UI_SCALE_XL    = 2u, /* 超大 (比放大再大一号!) */
    UI_SCALE_COUNT = 3u,
};

enum {
    UI_LANG_CN    = 0u, /* 简体中文 */
    UI_LANG_EN    = 1u, /* English */
    UI_LANG_COUNT = 2u,
};

typedef struct {
    u8 theme;
    u8 ui_scale;   /* 0=标准, 1=放大, 2=超大 (default 1 = 放大!) */
    u8 nav_mode;
    u8 lv_badge_on;
    u8 anim_on;
    u8 touch_on;   /* 1 = enable touch interaction (when hardware touch hook ready) */
    u8 lang;       /* 0 = 简体中文, 1 = English (reuses old pad[0] -> 100% CFG binary compatible!) */
    u8 custom_hud_on; /* 0 = 原厂界面, 1 = 极简 3:2 哈苏风取景 HUD (reuses old pad -> 100% CFG binary compatible!) */
} gx9_ui_prefs_t;

typedef struct {
    u32 page;
    u32 peek;
    u32 lut_enabled;
    u32 sd_busy;
    u32 cfg_saved_flash;
    u32 assist_mode;
    u32 cat_count;
    u32 active_cat;
    u32 fav_count;
    const char *cat_name_en;
    const char *cat_name_cn;
    u32 cat_color;
    u32 pos_in_cat;          /* 1-based */
    u32 total_in_cat;
    const char *film_name;
    u32 is_custom_cube;
    u32 cur_can_id;
    u32 is_fav;

    /* Left-Category + Right-4x3 Tiled Film Shelf page snapshot */
    gx9_shelf_tile_t shelf_tiles[SHELF_PER_PAGE];
    u32 shelf_tile_count;    /* 0..12 tiles on current page */
    u32 shelf_page;          /* 0-based page index */
    u32 shelf_pages;         /* total pages in active category */
    u32 shelf_sel_in_page;   /* 0..11 highlighted tile index */
    u32 shelf_focus_cat;     /* 0 = Right 4x3 film grid focused, 1 = Left category column focused! */

    /* Per-page cursors */
    u32 home_focus;
    u32 ft_row;
    u32 adj_row;
    u32 adj_scroll;
    u32 hsl_band;
    u32 hsl_row;
    u32 iface_row;
    u32 iface_scroll;
    u32 wm_row;
    u32 wm_scroll;
    u32 tools_row;
    u32 tools_bak_op;

    /* Active settings & diagnostics */
    u32 cube_count;
    u32 total_luts;
    u32 grain_shots;
    u32 wm_shots;
    u32 key_ok, hud_ok, isp_ok, grain_ok, assets_ok, touch_ok;
    u32 ram_free_kb;
    char clock_str[8];
    char date_str[16];
    char toast_msg[40];
    u32  toast_ticks;

    i8  film_wb_ab;
    i8  film_wb_gm;
    gx9_recipe_t    rec;
    gx9_ui_prefs_t  prefs;
    gx9_wm_cfg_t    wm;
    gx9_live_exif_t live_exif;
    gx9_vscope_pt_t vscope[GX9_VSCOPE_PTS];
    u32 cc24[24];
    u16 raw_curve_q14[GX9_CURVE_PTS]; /* Active film LUT's intrinsic neutral-gray tone curve */
    u16 lut_curve_q14[GX9_CURVE_PTS]; /* Live combined curve (film LUT + fine-tune/adjust) */
    u32 curve_valid;                  /* 1 = plot real 9x9x9 LUT curves above */

    const char *tab_names[12];
    u32 tab_ids[12];
    u16 tab_counts[12];
    u32 tab_count;
} gx9_ui_state_t;

int gx9_ui_init_assets(const u8 *blob, u32 len);
const u8 *gx9_ui_get_font_v2(u32 font_idx);
const u8 *gx9_ui_get_font_wm(void);
const u8 *gx9_ui_get_m43_mask(void);

u32 gx9_ui_pick_canister(const char *cat_name, const char *film_name, int is_custom_cube);
const char *gx9_ui_cat_cn(const char *raw_cat);
const char *gx9_ui_cat_name(const char *raw_cat, int is_en);
const char *gx9_ui_film_desc_cn(const char *cat_name, const char *film_name, int is_custom_cube);
const char *gx9_ui_film_desc(const char *cat_name, const char *film_name, int is_custom_cube, int is_en);

/* Full-screen touch hit test (coordinates in 864x480 LCD pixel space) */
int gx9_ui_hit_test(const gx9_ui_state_t *st, int tx, int ty, gx9_ui_hit_t *out);

void gx9_ui_render_rect(const gx9_ui_state_t *st, u32 rx, u32 ry, u32 rw, u32 rh, int y_slide_px, u32 *out_buf);
static inline void gx9_ui_render_band(const gx9_ui_state_t *st, u32 band_y, u32 *band_buf)
{
    gx9_ui_render_rect(st, 0u, band_y, UI_SCR_W, UI_BAND_H, 0, band_buf);
}

void gx9_ui_render_lv_badge(const gx9_ui_state_t *st, u32 *buf_84x36);
void gx9_ui_render_peek_slice(const gx9_ui_state_t *st, u32 ly, u32 lh, u32 *buf_640xlh);
void gx9_ui_render_peek_bar(const gx9_ui_state_t *st, u32 *buf_640x42);

void gx9_osd_blit_cached(u32 fb_cached, u32 bx, u32 by, u32 bw, u32 bh, const u32 *src, u32 src_stride_px);
void gx9_osd_blit_scaled_cached(u32 fb_cached, u32 disp_stride_b,
                                u32 dst_ox, u32 dst_oy, u32 dst_w, u32 dst_h,
                                u32 src_w, u32 src_h, u32 src_y0, u32 band_h,
                                const u32 *src_band, u32 src_stride_px);
void gx9_osd_clear_cached(u32 fb_cached, u32 bx, u32 by, u32 bw, u32 bh, u32 *zero_row);
void gx9_osd_clear_stride_cached(u32 fb_cached, u32 disp_stride_b, u32 bx, u32 by, u32 bw, u32 bh, u32 *zero_row);
