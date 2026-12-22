#!/usr/bin/env python3
"""Generate (and optionally build/run) the v11 config migration host test.

Extracts the local config/texture code from src/gx9_ldr.c and emits out/config.c.
Covers:
  - old v11 two-block (gx9_cfg_t + fx_io) -> GXTX migration from active slot -> save -> reload
  - global Texture independent of per-roll Recipe / 3-way grading wheels
  - local Film Halation preserved per-roll (never cleared by Texture or slot switch)
  - missing/corrupt GXTX block falls back safely; corrupt fx_io still returns -3
  - prefs.ui_scale stays 2 (low bits) with no grid high-bit assumptions
Usage:
  python tools/rc_config.py            # generate out/config.c
  python tools/rc_config.py --run      # generate, compile and run out/test_cfg
"""
from pathlib import Path as P
import os, shutil, subprocess, sys

root = P(__file__).resolve().parent.parent
s = (root / 'src' / 'gx9_ldr.c').read_text(encoding='utf-8')

def block(a, b):
    i = s.index(a)
    return s[i:s.index(b, i)]

def func(a):
    i = s.index(a)
    return s[i:s.index('\n}', i) + 3]

ui_h = (root / 'src' / 'gx9_ui.h').read_text(encoding='utf-8')
assert 'u32 ft_scroll;' in ui_h, "gx9_ui.h missing ft_scroll"
assert 'u8 cool_edge;' in ui_h, "gx9_ui.h missing cool_edge"

code = '''
#define main legacy_main
#include "../tools/test_host.c"
#undef main
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define MAX_LUTS 64
#define MAX_FAVS 32
#define CFG_MAX_LUTS 96
#define CAT_FAV_ID 255
#define CAT_MYLUT_ID 254
#define CFG_MAGIC 0x43395847u
#define CFG_VER 11u
#define fw_memcpy memcpy
#define gx9_nova_fs_ok() 1
#define gx9_st_card_protected() 0
static gx9_ui_state_t g_ui;
static gx9_ui_prefs_t g_prefs;
static gx9_wm_cfg_t g_wm;
static gx9_recipe_t g_cur_rec, g_recipes[MAX_LUTS];
static u16 g_favs[MAX_FAVS];
static u32 g_cfg_dirty;
static struct { u32 active_slot, active_cat, lut_count, fav_count, cfg_saves, heartbeat, lut_enabled; } g_ldr;
static int gx9_stream_lut_blob(u32 id) { (void)id; return 0; }
u32 fw_fwrite(const void *buf, u32 len, void *fp) { return (u32)fwrite(buf, 1, len, (FILE *)fp); }
''' + block('typedef struct {\n    u32 magic;\n    u32 version;\n    u16 active_slot', '} gx9_cfg_t;') + '} gx9_cfg_t;\n' \
 + block('static gx9_cfg_t      g_cfg_io;', '/* Shared 54.0 KiB') \
 + block('static void tex_apply_to_active(void)\n{', 'static void fav_toggle') \
 + func('static u32 cfg_checksum(const gx9_cfg_t *c)\n{') \
 + func('static int gx9_save_cfg_path(const char *path)\n{') \
 + func('static int gx9_load_cfg_path(const char *path)\n{') + '''

static u32 fnv_buf(const void *p, u32 n)
{
    const u8 *q = (const u8 *)p;
    u32 h = 2166136261u;
    for (u32 i = 0u; i < n; i++) { h ^= q[i]; h *= 16777619u; }
    return h;
}

static void reset_runtime(void)
{
    memset(&g_tex, 0, sizeof(g_tex));
    memset(&g_tex_io, 0, sizeof(g_tex_io));
    memset(&g_cur_rec, 0, sizeof(g_cur_rec));
    memset(g_recipes, 0, sizeof(g_recipes));
    memset(film_fx, 0, sizeof(film_fx));
    memset(&fx_io, 0, sizeof(fx_io));
    memset(&g_prefs, 0, sizeof(g_prefs));
    memset(&g_wm, 0, sizeof(g_wm));
    memset(&g_ui, 0, sizeof(g_ui));
    memset(g_favs, 0, sizeof(g_favs));
    memset(&g_ldr, 0, sizeof(g_ldr));
    g_ldr.lut_count = 8u;
    gx9_fx = film_fx[0];
    g_cfg_dirty = 0u;
}

static void make_old_v11(gx9_cfg_t *c, fx_file_t *fx)
{
    memset(c, 0, sizeof(*c));
    memset(fx, 0, sizeof(*fx));
    gx9_recipe_t r;

    c->magic = CFG_MAGIC;
    c->version = 11u;
    c->active_slot = 2u;
    c->active_cat  = CAT_MYLUT_ID;
    c->lut_enabled = 1u;
    c->reserved_ovl = 0x4cu; /* logo ON, hud_level_on bit0=0 */
    c->fav_count = 2u;
    c->favs[0] = 2u; c->favs[1] = 3u;
    c->prefs.theme = UI_THEME_GOLD;
    c->prefs.ui_scale = 2u; /* only low bits / ui_scale=2; no grid high bits in v11 */
    c->prefs.nav_mode = UI_NAV_FULL;
    c->prefs.lv_badge_on = 1u;
    c->prefs.anim_on = 1u;
    c->prefs.touch_on = 1u;
    c->prefs.lang = UI_LANG_CN;
    c->prefs.custom_hud_on = 0u;
    c->wm.enabled = 1u; c->wm.style = WM_STYLE_WHITE_BAR; c->wm.pos = WM_POS_BR;
    c->wm.content = WM_CONTENT_GX9_FILM; c->wm.size = WM_SIZE_MEDIUM;
    c->wm.ap_idx = WM_EXIF_AUTO; c->wm.tv_idx = WM_EXIF_AUTO; c->wm.iso_idx = WM_EXIF_AUTO;

    /* slot 0: only local Halation + legacy global fields (inactive slot must not drive migration) */
    gx9_recipe_reset(&r);
    r.halation = 8u; r.grain_level = 1u; r.film_wb_off = 1u; r.vignette = 1; r.used = 1u;
    c->recipes[0] = r;
    fx->slots[0].value[FX_ROLL] = 1; fx->slots[0].value[FX_DENSITY] = 1;
    fx->slots[0].value[FX_HDF] = 1; fx->slots[0].value[FX_DYNAMIC] = 1;
    fx->slots[0].value[FX_CNR] = 1;

    /* active slot 2: per-roll recipe/wheels + legacy Texture fields to migrate */
    gx9_recipe_reset(&r);
    r.strength = 75u; r.contrast = -3; r.hsl_h[3] = 5; r.halation = 6u;
    r.grain_level = 4u; r.film_wb_off = 0u; r.vignette = -5; r.used = 1u;
    c->recipes[2] = r;
    fx->slots[2].value[FX_ROLL] = 4;
    fx->slots[2].value[FX_DENSITY] = 3;
    fx->slots[2].value[FX_HDF] = 5;
    fx->slots[2].value[FX_DYNAMIC] = 0;
    fx->slots[2].value[FX_CNR] = 1;
    static const i8 w2[6] = { 1, -2, 3, -4, 5, -6 };
    for (int i = 0; i < 6; i++) fx->slots[2].value[FX_WHEEL + i] = w2[i];

    /* slot 3: different per-roll recipe/wheels + different legacy global fields (must be ignored) */
    gx9_recipe_reset(&r);
    r.strength = 90u; r.contrast = 7; r.hsl_s[2] = -4; r.halation = 2u;
    r.grain_level = 2u; r.film_wb_off = 1u; r.vignette = 4; r.used = 1u;
    c->recipes[3] = r;
    fx->slots[3].value[FX_ROLL] = 6;
    fx->slots[3].value[FX_DENSITY] = -2;
    fx->slots[3].value[FX_HDF] = 7;
    fx->slots[3].value[FX_DYNAMIC] = 1;
    fx->slots[3].value[FX_CNR] = 0;
    static const i8 w3[6] = { -1, 2, -3, 4, -5, 6 };
    for (int i = 0; i < 6; i++) fx->slots[3].value[FX_WHEEL + i] = w3[i];

    c->checksum = cfg_checksum(c);
    fx->checksum = fnv_buf(fx->slots, sizeof(fx->slots));
}

static int write_blocks(const char *path, const gx9_cfg_t *c, const fx_file_t *fx, const gx9_tex_cfg_t *t)
{
    FILE *f = fopen(path, "wb");
    if (!f) return 0;
    size_t a = fwrite(c, 1, sizeof(*c), f);
    size_t b = fwrite(fx, 1, sizeof(*fx), f);
    size_t d = t ? fwrite(t, 1, sizeof(*t), f) : 0u;
    fclose(f);
    return a == sizeof(*c) && b == sizeof(*fx) && (!t || d == sizeof(*t));
}

int main(void)
{
    gx9_cfg_t oldc; fx_file_t oldfx;
    make_old_v11(&oldc, &oldfx);
    reset_runtime();
    assert(write_blocks("out/cfg_v11_2block.bin", &oldc, &oldfx, NULL));
    assert(gx9_load_cfg_path("out/cfg_v11_2block.bin") == 0);

    /* 1) Old v11 two-block migration from ACTIVE slot */
    assert(g_ldr.active_slot == 2u && g_ldr.active_cat == CAT_MYLUT_ID && g_ldr.lut_enabled == 1u);
    assert(g_ldr.fav_count == 2u && g_favs[0] == 2u && g_favs[1] == 3u);
    assert(g_ui.logo == 1u && g_ui.hud_level_on == 1u);
    assert(g_prefs.ui_scale == 2u && (g_prefs.ui_scale & 0xf0u) == 0u);
    assert(g_tex.roll == 4 && g_tex.density == 3 && g_tex.hdf == 5);
    assert(g_tex.dynamic == 0u && g_tex.cnr == 1u && g_tex.grain_level == 4u);
    assert(g_tex.film_wb_off == 0u && g_tex.vignette == -5 && g_tex.cool_edge == 0u);
    assert(gx9_fx.value[FX_ROLL] == 4 && gx9_fx.value[FX_DENSITY] == 3 && gx9_fx.value[FX_HDF] == 5);
    assert(gx9_fx.value[FX_DYNAMIC] == 0 && gx9_fx.value[FX_CNR] == 1);
    static const i8 w2[6] = { 1, -2, 3, -4, 5, -6 };
    for (int i = 0; i < 6; i++) assert(gx9_fx.value[FX_WHEEL + i] == w2[i]);
    assert(g_cur_rec.strength == 75u && g_cur_rec.contrast == -3 && g_cur_rec.hsl_h[3] == 5);
    assert(g_cur_rec.halation == 6u);
    assert(g_cur_rec.grain_level == 4u && g_cur_rec.film_wb_off == 0u && g_cur_rec.vignette == -5);

    /* 2) Switching rolls keeps global Texture; restores per-roll recipe/wheels/Halation */
    recipe_load_slot(3u);
    assert(g_cur_rec.strength == 90u && g_cur_rec.contrast == 7 && g_cur_rec.hsl_s[2] == -4);
    assert(g_cur_rec.halation == 2u);
    assert(gx9_fx.value[FX_WHEEL + 0] == -1 && gx9_fx.value[FX_WHEEL + 5] == 6);
    assert(gx9_fx.value[FX_ROLL] == 4 && gx9_fx.value[FX_DENSITY] == 3 && gx9_fx.value[FX_HDF] == 5);
    assert(g_tex.grain_level == 4u && g_tex.film_wb_off == 0u && g_tex.vignette == -5);
    recipe_load_slot(0u);
    assert(g_cur_rec.halation == 8u && g_cur_rec.strength == 100u);
    assert(gx9_fx.value[FX_HDF] == 5 && gx9_fx.value[FX_CNR] == 1 && g_tex.vignette == -5);
    recipe_load_slot(2u);
    assert(g_cur_rec.halation == 6u && g_cur_rec.strength == 75u && gx9_fx.value[FX_WHEEL] == 1);

    /* 3) Edit globals + per-roll, save (3 blocks), cold reload */
    g_cur_rec.strength = 65u; g_cur_rec.contrast = -4; g_cur_rec.hsl_h[3] = 6;
    g_cur_rec.halation = 7u;
    gx9_fx.value[FX_WHEEL + 0] = 7; gx9_fx.value[FX_WHEEL + 1] = -8;
    g_cur_rec.vignette = -7; g_cur_rec.grain_level = 6u; g_cur_rec.film_wb_off = 1u;
    gx9_fx.value[FX_ROLL] = 9; gx9_fx.value[FX_DENSITY] = -1; gx9_fx.value[FX_HDF] = 8;
    gx9_fx.value[FX_DYNAMIC] = 0; gx9_fx.value[FX_CNR] = 0;
    g_tex.cool_edge = 7u;
    assert(gx9_save_cfg_path("out/cfg_v11_resaved.bin") == 0);

    reset_runtime();
    assert(gx9_load_cfg_path("out/cfg_v11_resaved.bin") == 0);
    assert(g_ldr.active_slot == 2u && g_prefs.ui_scale == 2u && (g_prefs.ui_scale & 0xf0u) == 0u);
    assert(g_tex.roll == 9 && g_tex.density == -1 && g_tex.hdf == 8);
    assert(g_tex.dynamic == 0u && g_tex.cnr == 0u && g_tex.grain_level == 6u);
    assert(g_tex.film_wb_off == 1u && g_tex.vignette == -7 && g_tex.cool_edge == 7u);
    assert(gx9_fx.value[FX_ROLL] == 9 && gx9_fx.value[FX_DENSITY] == -1 && gx9_fx.value[FX_HDF] == 8);
    assert(gx9_fx.value[FX_DYNAMIC] == 0 && gx9_fx.value[FX_CNR] == 0);
    assert(gx9_fx.value[FX_WHEEL + 0] == 7 && gx9_fx.value[FX_WHEEL + 1] == -8);
    assert(g_cur_rec.strength == 65u && g_cur_rec.contrast == -4 && g_cur_rec.hsl_h[3] == 6);
    assert(g_cur_rec.halation == 7u);
    assert(g_cur_rec.vignette == -7 && g_cur_rec.grain_level == 6u && g_cur_rec.film_wb_off == 1u);

    /* 4) Switching rolls after reload never overwrites global Texture */
    recipe_load_slot(3u);
    assert(g_cur_rec.strength == 90u && g_cur_rec.contrast == 7 && g_cur_rec.hsl_s[2] == -4);
    assert(g_cur_rec.halation == 2u);
    assert(gx9_fx.value[FX_WHEEL + 0] == -1 && gx9_fx.value[FX_WHEEL + 5] == 6);
    assert(gx9_fx.value[FX_ROLL] == 9 && gx9_fx.value[FX_DENSITY] == -1 && gx9_fx.value[FX_HDF] == 8);
    assert(g_cur_rec.grain_level == 6u && g_cur_rec.film_wb_off == 1u && g_cur_rec.vignette == -7);
    assert(g_tex.cool_edge == 7u);
    recipe_load_slot(0u);
    assert(g_cur_rec.halation == 8u && gx9_fx.value[FX_HDF] == 8 && g_tex.cool_edge == 7u);

    /* 5) Corrupt third (GXTX) block -> safe fallback (not -3) from active slot; Halation survives */
    gx9_cfg_t rc; fx_file_t rfx; gx9_tex_cfg_t rt;
    FILE *f = fopen("out/cfg_v11_resaved.bin", "rb");
    assert(f);
    assert(fread(&rc, 1, sizeof(rc), f) == sizeof(rc));
    assert(fread(&rfx, 1, sizeof(rfx), f) == sizeof(rfx));
    assert(fread(&rt, 1, sizeof(rt), f) == sizeof(rt));
    fclose(f);
    assert(sizeof(rt) == 24u && rt.magic == TEX_CFG_MAGIC && rt.version == TEX_CFG_VER);
    rt.checksum ^= 1u;
    assert(write_blocks("out/cfg_v11_badgtx.bin", &rc, &rfx, &rt));
    reset_runtime();
    assert(gx9_load_cfg_path("out/cfg_v11_badgtx.bin") == 0);
    assert(g_tex.roll == 0 && g_tex.density == 0 && g_tex.hdf == 0 && g_tex.vignette == 0);
    assert(g_tex.grain_level == 0u && g_tex.cool_edge == 0u);
    assert(g_cur_rec.strength == 65u && g_cur_rec.halation == 7u);
    assert(gx9_fx.value[FX_WHEEL + 0] == 7 && gx9_fx.value[FX_WHEEL + 1] == -8);
    assert(g_prefs.ui_scale == 2u);

    /* 6) Corrupt block 2 (fx_io) still strictly rejected with -3 */
    rfx.checksum ^= 1u;
    assert(write_blocks("out/cfg_v11_badfx.bin", &rc, &rfx, &rt));
    reset_runtime();
    assert(gx9_load_cfg_path("out/cfg_v11_badfx.bin") == -3);

    puts("PASS: v11 two-block migration, global Texture vs per-roll (incl. Halation), GXTX save/reload, bad-GXTX fallback, strict fx_io -3");
    return 0;
}
'''

out_dir = root / 'out'
out_dir.mkdir(exist_ok=True)
(out_dir / 'config.c').write_text(code, encoding='utf-8')
print(f"generated {out_dir / 'config.c'}")

if '--run' in sys.argv:
    cc = os.environ.get('CC') or (shutil.which('clang') or shutil.which('gcc') or 'clang')
    exe = str(out_dir / ('test_cfg.exe' if os.name == 'nt' else 'test_cfg'))
    cmd = [cc, '-O2', '-DGX9_HOST_TEST', '-DGX9_EXPERIMENT', f'-I{root / "sdk"}', f'-I{root / "src"}',
           str(out_dir / 'config.c'), '-o', exe]
    subprocess.run(cmd, check=True, cwd=root)
    subprocess.run([exe], check=True, cwd=root)
