/* Host PC Simulator for NOVAX9-Port v8.2 Chinese Studio UI + Signed Venus Engine Direct-Out JPEG Watermark
 * Renders ALL 8 Chinese pages (放大 & 标准), 8 themes, Pure White Curve, 4x3 Split Shelf & Uncropped Gallery JPEG!
 */
#define GX9_HOST_TEST 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/gx9_ui.h"
#include "../src/gx9_grade.h"
#include "../src/gx9_isp.h"
#include "../src/gx9_cube.h"
#include "../src/gx9_ovl.h"
#include "../src/gx9_grain.h"
#include "../src/gx9_post.h"

void *fw_fopen(const char *p, const char *m) { return fopen(p, m); }
int   fw_fclose(void *fp) { return fclose((FILE *)fp); }
u32   fw_fread(void *b, u32 n, void *fp) { return (u32)fread(b, 1, n, (FILE *)fp); }
int   fw_fsize(void *fp) { long c = ftell((FILE *)fp); fseek((FILE *)fp, 0, SEEK_END); long s = ftell((FILE *)fp); fseek((FILE *)fp, c, SEEK_SET); return (int)s; }

#include "../src/gx9_isp.c"
#include "../src/gx9_cube.c"
#include "../src/gx9_ovl.c"
#include "../src/gx9_grain.c"
#include "../src/gx9_grade.c"
#include "../src/gx9_post.c"
#include "../src/gx9_ui.c"

static void save_ppm_rgba(const char *path, const u32 *fb, u32 w, u32 h, const u32 *bg_live)
{
    FILE *f = fopen(path, "wb");
    fprintf(f, "P6\n%u %u\n255\n", w, h);
    for (u32 i = 0; i < w * h; i++) {
        u32 p = fb[i];
        u32 a = p & 0xffu;
        u32 r = (p >> 24) & 0xffu, g = (p >> 16) & 0xffu, b = (p >> 8) & 0xffu;
        if (bg_live && a < 255u) {
            u32 bg = bg_live[i];
            u32 inv = 255u - a;
            r = (r * a + ((bg >> 24) & 0xffu) * inv + 127u) / 255u;
            g = (g * a + ((bg >> 16) & 0xffu) * inv + 127u) / 255u;
            b = (b * a + ((bg >>  8) & 0xffu) * inv + 127u) / 255u;
        }
        u8 rgb[3] = { (u8)r, (u8)g, (u8)b };
        fwrite(rgb, 1, 3, f);
    }
    fclose(f);
}

static void make_scenic_bg(u32 *bg, u32 w, u32 h)
{
    int horizon = (int)(h * 66 / 100);
    int sun_x   = (int)(w * 28 / 100);
    int sun_y   = (int)(h * 60 / 100);
    for (u32 y = 0; y < h; y++) {
        for (u32 x = 0; x < w; x++) {
            int ry = (int)y, rx = (int)x;
            int r, g, b;
            if (ry < horizon) {
                int t = (ry * 255) / horizon;
                r = 38 + (t * 204) / 255;
                g = 72 + (t * 114) / 255;
                b = 144 - (t * 62) / 255;
                int dx = rx - sun_x, dy = ry - sun_y;
                int d2 = dx * dx + dy * dy;
                int rad2 = (int)(w * w) / 48;
                if (d2 < rad2) {
                    int glow = ((rad2 - d2) * 140) / rad2;
                    r = clamp255(r + glow);
                    g = clamp255(g + glow * 78 / 100);
                    b = clamp255(b + glow * 28 / 100);
                }
                int p1 = rx - (int)(w * 15 / 100); if (p1 < 0) p1 = -p1;
                int m1 = (int)(h * 9 / 100) - (p1 * (int)(h * 9 / 100)) / (int)(w * 22 / 100);
                int p2 = rx - (int)(w * 42 / 100); if (p2 < 0) p2 = -p2;
                int m2 = (int)(h * 7 / 100) - (p2 * (int)(h * 7 / 100)) / (int)(w * 20 / 100);
                int p3 = rx - (int)(w * 78 / 100); if (p3 < 0) p3 = -p3;
                int m3 = (int)(h * 11 / 100) - (p3 * (int)(h * 11 / 100)) / (int)(w * 28 / 100);
                int mh = 4;
                if (m1 > mh) mh = m1;
                if (m2 > mh) mh = m2;
                if (m3 > mh) mh = m3;
                if (ry >= horizon - mh) { r = 42; g = 46; b = 64; }
            } else {
                int t = ((ry - horizon) * 255) / (int)(h - (u32)horizon);
                r = 88 - (t * 52) / 255;
                g = 76 - (t * 42) / 255;
                b = 88 - (t * 36) / 255;
                int dx = rx - sun_x; if (dx < 0) dx = -dx;
                int band = (int)(w / 32) + ((ry - horizon) / 3);
                if (dx < band && (((ry / 2) + (rx / 11)) % 5 < 2)) {
                    int boost = ((band - dx) * 160) / (band + 1);
                    r = clamp255(r + boost);
                    g = clamp255(g + boost * 72 / 100);
                    b = clamp255(b + boost * 22 / 100);
                }
            }
            bg[y * w + x] = RGBA(r, g, b, 255);
        }
    }
}

static void render_full(const gx9_ui_state_t *st, const char *out_ppm, const u32 *bg_live)
{
    static u32 fb[UI_SCR_W * UI_SCR_H];
    static u32 band[UI_SCR_W * UI_BAND_H];
    for (u32 b = 0; b < UI_BANDS; b++) {
        gx9_ui_render_band(st, b * UI_BAND_H, band);
        memcpy(fb + b * UI_BAND_H * UI_SCR_W, band, sizeof(band));
    }
    save_ppm_rgba(out_ppm, fb, UI_SCR_W, UI_SCR_H, bg_live);
}

/* Simulate EXACT real DC-GX9 2-Band NV16 (fmt=0) SIGNED [Cb, Cr] pipeline (Band 0=top 50%, Band 1=bot 50%)! */
static void sim_jpeg_photo(const char *out_ppm, const gx9_wm_cfg_t *wm, int vig, const char *film)
{
    u32 w = 1200, h = 900, bh = 450; /* Exact 2-band split like GX9 5184x3888 (1944+1944)! */
    u32 *rgb_bg = malloc(w * h * 4);
    u8  *src_y  = malloc(w * h);
    u8  *src_c  = malloc(w * h);
    u8  *y_buf  = malloc(w * h);
    u8  *c_buf  = malloc(w * h);
    make_scenic_bg(rgb_bg, w, h);

    /* RGB -> Real Venus Engine SIGNED int8_t [Cb, Cr] NV16 (fmt=0, 0 = neutral!) */
    for (u32 y = 0; y < h; y++) {
        for (u32 x = 0; x < w; x++) {
            u32 p = rgb_bg[y * w + x];
            int r = (int)((p >> 24) & 0xffu), g = (int)((p >> 16) & 0xffu), b = (int)((p >> 8) & 0xffu);
            src_y[y * w + x] = (u8)clamp255((77 * r + 150 * g + 29 * b + 128) >> 8);
            if ((x & 1u) == 0u) {
                int cb_s = (-43 * r - 85 * g + 128 * b + 128) >> 8;
                int cr_s = (128 * r - 107 * g - 21 * b + 128) >> 8;
                src_c[y * w + x + 0] = (u8)clamp_i8(cb_s);
                src_c[y * w + x + 1] = (u8)clamp_i8(cr_s);
            }
        }
    }
    memcpy(y_buf, src_y, w * h);
    memcpy(c_buf, src_c, w * h);

    gx9_gallery_geom_t geom;
    gx9_post_calc_gallery(w, h, wm, 0, 1, &geom);

    for (u32 by = 0; by < h; by += bh) {
        u32 sh = (h - by < bh) ? (h - by) : bh;
        int did_g = 0;
        if (geom.active) {
            /* Band ONLY reads its own [by .. by+sh) slice — identical to real GX9 hardware! */
            did_g = gx9_post_render_gallery_band(src_y + by * w, src_c + by * w, w, by, sh,
                                                 y_buf + by * w, c_buf + by * w, 0,
                                                 w, sh, w, by, h, wm, &geom);
        }
        if (did_g) {
            u32 y0 = (by < geom.pad_t) ? geom.pad_t : by;
            u32 y1 = (by + sh > geom.pad_t + geom.inner_h) ? (geom.pad_t + geom.inner_h) : (by + sh);
            if (y0 < y1) {
                u8 *sub = y_buf + y0 * w + geom.pad_x;
                gx9_grain_apply_band(sub, sub, geom.inner_w, y1 - y0, w, GX9_GRAIN_S_LOW, 2, 0x20261213u ^ by);
                gx9_post_apply_vignette(sub, geom.inner_w, y1 - y0, w, y0 - geom.pad_t, geom.inner_h, vig);
            }
        } else {
            gx9_grain_apply_band(y_buf + by * w, y_buf + by * w, w, sh, w, GX9_GRAIN_S_LOW, 2, 0x20261213u ^ by);
            gx9_post_apply_vignette(y_buf + by * w, w, sh, w, by, h, vig);
        }
        gx9_live_exif_t sim_ex = { 597, 1366, 640u, 2000u, 1u, 1u, 1u, 1u }; /* Real DC-GX9 P1100089: f/2.2 1/40s ISO 640 20mm */
        gx9_post_apply_watermark(y_buf + by * w, c_buf + by * w, 0, w, sh, w, by, h,
                                 wm, did_g ? &geom : 0, film, "'26 12 13", &sim_ex);
    }

    FILE *f = fopen(out_ppm, "wb");
    fprintf(f, "P6\n%u %u\n255\n", w, h);
    for (u32 y = 0; y < h; y++) {
        for (u32 x = 0; x < w; x++) {
            int yv  = (int)y_buf[y * w + x];
            int cbv = (int)(i8)c_buf[y * w + (x & ~1u) + 0];
            int crv = (int)(i8)c_buf[y * w + (x & ~1u) + 1];
            u8 rgb[3] = {
                (u8)clamp255(yv + ((359 * crv + 128) >> 8)),
                (u8)clamp255(yv - ((88 * cbv + 183 * crv + 128) >> 8)),
                (u8)clamp255(yv + ((454 * cbv + 128) >> 8))
            };
            fwrite(rgb, 1, 3, f);
        }
    }
    fclose(f);
    free(rgb_bg); free(src_y); free(src_c); free(y_buf); free(c_buf);
}

static void render_level_preview(const char *out_ppm, const u32 *bg_live, u32 mode, int roll10, int pitch10)
{
    static u32 ovl_fb[UI_SCR_W * UI_SCR_H];
    memset(ovl_fb, 0, sizeof(ovl_fb));
    gx9_ovl_render_fb(ovl_fb, UI_SCR_W, mode, roll10, pitch10);
    save_ppm_rgba(out_ppm, ovl_fb, UI_SCR_W, UI_SCR_H, bg_live);
}

static int load_nlut_record(const char *nlut_path, u32 rec_idx, u32 out_nodes[729])
{
    FILE *f = fopen(nlut_path, "rb");
    if (!f) return 0;
    if (fseek(f, (long)(8u + rec_idx * 2212u + 24u), SEEK_SET) != 0) { fclose(f); return 0; }
    u8 raw[2187];
    if (fread(raw, 1, 2187, f) != 2187) { fclose(f); return 0; }
    fclose(f);
    gx9_cube_pack_hw(out_nodes, raw);
    return 1;
}

int main(int argc, char **argv)
{
    const char *ui_path   = (argc > 1) ? argv[1] : "out/NOVAUI.BIN";
    const char *nlut_path = (argc > 2) ? argv[2] : "/Volumes/LUMIX/NOVALUTS.BIN";
    FILE *f = fopen(ui_path, "rb");
    if (!f) { fprintf(stderr, "Cannot open %s\n", ui_path); return 1; }
    fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
    u8 *blob = malloc((size_t)sz);
    fread(blob, 1, (size_t)sz, f);
    fclose(f);
    if (!gx9_ui_init_assets(blob, (u32)sz)) { fprintf(stderr, "Invalid NOVAUI.BIN v3!\n"); return 1; }
    gx9_post_set_aa_font(gx9_ui_get_font_v2(2u));

    static const u8 grp_order[8] = { 0, 4, 1, 2, 5, 6, 3, 7 };
    u32 raw_nodes[729], graded[729];
    u8 id_y[729], id_cb[729], id_cr[729], dq[729];
    u32 idx = 0;
    for (u32 d = 0; d < 8; d++) {
        u32 pb = d & 1, pc = (d >> 1) & 1, pa = (d >> 2) & 1;
        for (u32 g = 0; g < 8; g++) {
            u32 want = grp_order[g];
            for (u32 i = pa; i < 9; i += 2)
                for (u32 k = pc; k < 9; k += 2)
                    for (u32 j = pb; j < 9; j += 2) {
                        u32 m = ((i == 8) << 2) | ((j == 8) << 1) | (k == 8);
                        if (m != want) continue;
                        id_y[idx]  = (u8)((i * 63 + 4) / 8);
                        id_cb[idx] = (u8)((k * 63 + 4) / 8);
                        id_cr[idx] = (u8)((j * 63 + 4) / 8);
                        dq[idx]    = (u8)((i + 2 * j + 3 * k) & 3);
                        raw_nodes[idx] = (u32)id_y[idx] | ((u32)id_cr[idx] << 16) | ((u32)id_cb[idx] << 22);
                        idx++;
                    }
        }
    }

    static u32 live_bg[UI_SCR_W * UI_SCR_H];
    make_scenic_bg(live_bg, UI_SCR_W, UI_SCR_H);

    gx9_ui_state_t st;
    memset(&st, 0, sizeof(st));
    gx9_recipe_reset(&st.rec);
    st.rec.strength    = 85;
    st.rec.exposure    = +2;
    st.rec.contrast    = +4;
    st.rec.shadows     = +3;
    st.rec.highlights  = -3;
    st.rec.blacks      = +2;
    st.rec.whites      = +1;
    st.rec.saturation  = +3;
    st.rec.warmth      = +3;
    st.rec.tint        = -1;
    st.rec.vignette    = -4;
    st.rec.tone_preset = 1;
    st.rec.grain_level = 2;
    st.rec.hsl_h[0]    = +3;
    st.rec.hsl_s[0]    = +4;
    st.rec.hsl_s[3]    = -3;
    st.rec.hsl_h[5]    = -2;

    st.prefs.theme       = UI_THEME_GOLD;
    st.prefs.ui_scale    = UI_SCALE_XL; /* Preview NEW 超大 (XL 30pt!) */
    st.prefs.nav_mode    = UI_NAV_FULL;
    st.prefs.lv_badge_on = 1;
    st.prefs.anim_on     = 1;

    st.wm.enabled = 1;
    st.wm.style   = WM_STYLE_WHITE_BAR;
    st.wm.pos     = WM_POS_BR;
    st.wm.content = WM_CONTENT_GX9_FILM;
    st.wm.size    = WM_SIZE_MEDIUM;
    st.wm.ap_idx  = WM_EXIF_AUTO;
    st.wm.tv_idx  = WM_EXIF_AUTO;
    st.wm.iso_idx = WM_EXIF_AUTO;
    st.live_exif.av_apex256 = 597;   /* f/2.2 */
    st.live_exif.tv_apex256 = 1366;  /* 1/40s */
    st.live_exif.iso        = 640u;  /* ISO 640 */
    st.live_exif.fl100      = 2000u; /* 20mm */
    st.live_exif.av_ok      = 1u;
    st.live_exif.tv_ok      = 1u;
    st.live_exif.iso_ok     = 1u;
    st.live_exif.fl_ok      = 1u;

    st.lut_enabled = 1;
    st.cat_name_en = "FUJI X-TRANS";
    st.cat_name_cn = "富士胶片";
    st.cat_color   = RGBA(56, 193, 114, 255);
    st.film_name   = "Classic Chrome";
    st.cur_can_id  = gx9_ui_pick_canister(st.cat_name_en, st.film_name, 0);
    st.pos_in_cat  = 1;
    st.total_in_cat = 10;
    st.is_fav      = 1;
    st.film_wb_ab  = +2;
    st.film_wb_gm  = 0;
    st.ovl_mode    = 3; /* NEW 奥之心风格 (OM SYSTEM)! */
    st.cube_count  = 4;
    st.total_luts  = 60;
    st.wm_shots    = 18;
    st.key_ok = 1; st.hud_ok = 1; st.isp_ok = 1; st.grain_ok = 12; st.assets_ok = 1; st.touch_ok = 0;
    st.ram_free_kb = 32;
    st.cfg_saved_flash = 30;
    strcpy(st.clock_str, "18:55");
    strcpy(st.date_str, "'26 12 13");

    const char *tabs[9] = { "★ 收藏", "富士胶片", "彩色负片", "电影胶片", "彩色反转", "黑白胶片", "拍立得", "创意风格", "我的 LUT" };
    const u32   tids[9] = { 0xffu, 0u, 1u, 2u, 3u, 4u, 5u, 6u, 0xfeu };
    const u16   tcnt[9] = { 4, 10, 12, 8, 8, 6, 6, 6, 0 };
    for (int i = 0; i < 9; i++) { st.tab_names[i] = tabs[i]; st.tab_ids[i] = tids[i]; st.tab_counts[i] = tcnt[i]; }
    st.tab_count = 9;
    st.active_cat = 0;

    static const struct { const char *name; u8 fav; } shelf10[10] = {
        { "Classic Chrome", 1 }, { "Classic Neg",   1 }, { "Eterna",        1 }, { "Velvia",       0 },
        { "Provia",         0 }, { "Astia",         0 }, { "ProNeg Hi",     0 }, { "ProNeg Std",   0 },
        { "Fuji Pro 400H",  1 }, { "Fuji Reala 100",0 },
    };
    for (u32 i = 0u; i < 10u; i++) {
        st.shelf_tiles[i].name      = shelf10[i].name;
        st.shelf_tiles[i].slot      = (u16)i;
        st.shelf_tiles[i].can_id    = (u8)gx9_ui_pick_canister("FUJI X-TRANS", shelf10[i].name, 0);
        st.shelf_tiles[i].is_fav    = shelf10[i].fav;
        st.shelf_tiles[i].is_active = (i == 0u) ? 1u : 0u;
    }
    st.shelf_tile_count  = 10u;
    st.shelf_page        = 0u;
    st.shelf_pages       = 1u;
    st.shelf_sel_in_page = 0u;
    st.shelf_focus_cat   = 0u;
    st.prefs.ui_scale    = UI_SCALE_LARGE;
    st.prefs.lang        = UI_LANG_CN;

    /* Load REAL Classic Chrome 9x9x9 3D LUT from NOVALUTS.BIN (rec 276) so tone curve is 100% authentic! */
    int loaded_real = load_nlut_record(nlut_path, 276u, raw_nodes);
    printf("  [INFO] Loaded real Classic Chrome LUT from %s: %s\n", nlut_path, loaded_real ? "YES" : "fallback identity");

    /* Strong HSL adjustments for v9.0 Broadcast Vectorscope + live 24-ColorChecker visual proof! */
    st.rec.hsl_h[0] = +7; st.rec.hsl_s[0] = +8; st.rec.hsl_l[0] = +3;
    st.rec.hsl_h[3] = -5; st.rec.hsl_s[3] = -6;
    st.rec.hsl_h[5] = +6; st.rec.hsl_s[5] = +7;

    gx9_grade_build_hw_lut(raw_nodes, id_y, id_cb, id_cr, dq, &st.rec, 1, graded);
    gx9_eval_vectorscope_live(raw_nodes, &st.rec, st.rec.warmth + st.film_wb_ab, st.rec.tint + st.film_wb_gm, st.vscope);
    gx9_eval_colorchecker_live(raw_nodes, &st.rec, st.cc24);
    gx9_eval_lut_curve(raw_nodes, st.raw_curve_q14);
    gx9_eval_lut_curve(graded,    st.lut_curve_q14);
    st.curve_valid = 1u;

    /* Verify touch hit-test on ALL v9.0 elements (including 8-row Display & empty My LUTs scan btn)! */
    gx9_ui_hit_t hit;
    st.page = UI_PAGE_SHELF;
    if (!gx9_ui_hit_test(&st, 80, 70, &hit) || hit.kind != UI_HIT_SHELF_TAB || hit.param != 0u) { fprintf(stderr, "Touch FAIL: left shelf fav tab 0\n"); return 2; }
    if (!gx9_ui_hit_test(&st, 300, 100, &hit) || hit.kind != UI_HIT_SHELF_TILE || hit.param != 0u) { fprintf(stderr, "Touch FAIL: 4x3 tile 0\n"); return 2; }
    st.page = UI_PAGE_INTERFACE;
    if (!gx9_ui_hit_test(&st, 450, 70, &hit) || hit.kind != UI_HIT_ROW || hit.param != 0u) { fprintf(stderr, "Touch FAIL: Display row 0 Language\n"); return 2; }
    if (!gx9_ui_hit_test(&st, 450, 54 + 7 * 48 + 20, &hit) || hit.kind != UI_HIT_ROW || hit.param != 7u) { fprintf(stderr, "Touch FAIL: Display row 7 WM Editor\n"); return 2; }
    if (!gx9_ui_hit_test(&st, 18 + 48 + 3 * 74, 54 + 222 + 44, &hit) || hit.kind != UI_HIT_THEME_SWATCH || hit.param != 7u) { fprintf(stderr, "Touch FAIL: theme swatch 7\n"); return 2; }
    printf("  [PASS] v9.0 Full-screen touch hit-test verified (8-row Display + Favorites/My LUTs Shelf)!\n");

    /* 1. v9.0 Home (CN) — renamed "显示" tile + calm matte-gold theme! */
    st.page = UI_PAGE_HOME; st.home_focus = HOME_FOCUS_INTERFACE; st.prefs.lang = UI_LANG_CN;
    render_full(&st, "out/v90_home_cn.ppm", NULL);

    /* 2. v9.0 Display (EN) — Row 0 Language: English + 8 muted matte theme swatches! */
    st.page = UI_PAGE_INTERFACE; st.iface_row = 0; st.prefs.lang = UI_LANG_EN;
    render_full(&st, "out/v90_display_en.ppm", NULL);

    /* 3. v9.0 HSL Adjust (CN) — Renamed "HSL 调整" + Broadcast Vectorscope + Live Shifted 24-ColorChecker! */
    st.page = UI_PAGE_HSL; st.hsl_band = 0; st.hsl_row = 1; st.prefs.lang = UI_LANG_CN;
    render_full(&st, "out/v90_hsl_adjust.ppm", NULL);

    /* 4. v9.0 Film Shelf (CN) — Left sidebar showing ★ 收藏 + Scrollbar + Fuji 4x3 grid! */
    st.page = UI_PAGE_SHELF; st.active_cat = 0u; st.shelf_focus_cat = 1u; st.prefs.lang = UI_LANG_CN;
    render_full(&st, "out/v90_shelf_cats.ppm", NULL);

    /* 5. v9.0 Film Shelf "我的 LUT" (CN) — Always-visible bottom category + Clean Empty Scan Card! */
    st.page = UI_PAGE_SHELF; st.active_cat = 0xfeu; st.cat_name_en = "CUSTOM .CUBE"; st.cat_name_cn = "我的 LUT";
    st.shelf_tile_count = 0u; st.pos_in_cat = 0u; st.total_in_cat = 0u; st.shelf_focus_cat = 1u;
    if (!gx9_ui_hit_test(&st, 540, 290, &hit) || hit.kind != UI_HIT_SHELF_TILE || hit.param != 0xffu) { fprintf(stderr, "Touch FAIL: empty My LUTs scan button\n"); return 2; }
    render_full(&st, "out/v90_shelf_mylut_empty.ppm", NULL);

    /* 6. Additional v9.0 Studio Showcase Screenshots for GitHub README */
    st.active_cat = 0u; st.cat_name_en = "FUJI X-TRANS"; st.cat_name_cn = "富士胶片"; st.shelf_tile_count = 10u;
    st.page = UI_PAGE_FINETUNE; st.ft_row = 0; st.prefs.lang = UI_LANG_CN;
    render_full(&st, "out/v90_finetune_cn.ppm", NULL);

    st.page = UI_PAGE_ADJUST; st.adj_row = 0; st.adj_scroll = 0; st.prefs.lang = UI_LANG_CN;
    render_full(&st, "out/v90_adjust_cn.ppm", live_bg);

    st.page = UI_PAGE_WATERMARK; st.wm_row = 1; st.wm_scroll = 0; st.prefs.lang = UI_LANG_CN;
    st.wm.style = WM_STYLE_FUJI_WHITE;
    render_full(&st, "out/v90_watermark_cn.ppm", NULL);

    st.page = UI_PAGE_TOOLS; st.tools_row = 1; st.prefs.lang = UI_LANG_CN; st.touch_ok = 1;
    render_full(&st, "out/v90_tools_cn.ppm", NULL);

    st.page = UI_PAGE_HOME; st.home_focus = HOME_FOCUS_STRENGTH; st.prefs.lang = UI_LANG_EN;
    render_full(&st, "out/v90_home_en.ppm", NULL);

    printf("Rendered all v9.0 simulator previews successfully!\n");
    return 0;
}
