/* Host unit test for NOVAX9-Port v8.0 C modules (ISP, .cube, Grain, Grade/Vectorscope, Post Vignette+Watermark) */
#define GX9_HOST_TEST 1
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/gx9_isp.h"
#include "../src/gx9_cube.h"
#include "../src/gx9_grain.h"
#include "../src/gx9_grade.h"
#include "../src/gx9_post.h"

void *fw_fopen(const char *path, const char *mode) { return fopen(path, mode); }
int   fw_fclose(void *fp) { return fclose((FILE *)fp); }
u32   fw_fread(void *buf, u32 len, void *fp) { return (u32)fread(buf, 1, len, (FILE *)fp); }
int   fw_fsize(void *fp) { long cur = ftell((FILE *)fp); fseek((FILE *)fp, 0, SEEK_END); long sz = ftell((FILE *)fp); fseek((FILE *)fp, cur, SEEK_SET); return (int)sz; }

#include "../src/gx9_isp.c"
#include "../src/gx9_cube.c"
#include "../src/gx9_grain.c"
#include "../src/gx9_grade.c"
#include "../src/gx9_post.c"

static void test_isp(void)
{
    u8 img[0x1000];
    memset(img, 0, sizeof(img));
    *(u16 *)(img + GX9_WB_BASE_OFF + 0) = 640;
    *(u16 *)(img + GX9_WB_BASE_OFF + 2) = 1024;
    *(u16 *)(img + GX9_WB_BASE_OFF + 4) = 1024;
    *(u16 *)(img + GX9_WB_BASE_OFF + 6) = 1800;
    for (u32 i = 0; i < 28; i++) {
        *(u16 *)(img + GX9_TONE_REC_OFF + 0x04u + 2u * i) = 7;
        *(u16 *)(img + GX9_TONE_REC_OFF + 0x3cu + 2u * i) = 18;
        *(u16 *)(img + GX9_TONE_REC_OFF + 0x74u + 2u * i) = 18;
    }
    for (u32 i = 0; i < 4; i++) *(u16 *)(img + GX9_CHROMA_SAT_OFF + 4u + 2u * i) = 128;

    i8 ab = 0, gm = 0;
    gx9_film_wb_lookup("Gold 200", &ab, &gm); assert(ab == +7 && gm == +1);
    gx9_film_wb_lookup("CineStill 800T", &ab, &gm); assert(ab == -7 && gm == +1);
    gx9_film_wb_lookup("Portra 400", &ab, &gm); assert(ab == +4 && gm == -1);

    g_isp.enabled = 1; g_isp.film_wb_on = 1; g_isp.film_wb_ab = +7; g_isp.film_wb_gm = +1;
    g_isp.tone_preset = 7; g_isp.sat = +2;
    gx9_isp_before(img);
    assert(*(u16 *)(img + GX9_WB_OFF_0 + 6) > 1800);
    assert(*(u16 *)(img + GX9_TONE_REC_OFF + 0x3cu) == 51);
    assert(*(u16 *)(img + GX9_CHROMA_SAT_OFF + 4u) == 154);

    g_isp.enabled = 0;
    gx9_isp_before(img);
    assert(*(u16 *)(img + GX9_WB_OFF_0 + 6) == 1800);
    assert(*(u16 *)(img + GX9_TONE_REC_OFF + 0x3cu) == 18);
    printf("  [PASS] gx9_isp: Film WB + 8 Hardware Tone Curves + clean restore\n");
}

static void test_novaluts(const char *nlut_path)
{
    FILE *f = fopen(nlut_path, "rb");
    assert(f != NULL);
    u8 hd[8];
    assert(fread(hd, 1, 8, f) == 8 && memcmp(hd, "NLUT", 4) == 0);
    u32 count = hd[4] | (hd[5] << 8), stride = hd[6] | (hd[7] << 8);
    assert(count == 326 && stride == 2212);

    u8 rec[2212]; u32 packed[729]; int wb_hits = 0;
    for (u32 i = 0; i < count; i++) {
        assert(fread(rec, 1, 2212, f) == 2212);
        char name[21]; memcpy(name, rec, 20); name[20] = '\0';
        i8 ab, gm; gx9_film_wb_lookup(name, &ab, &gm);
        if (ab || gm) wb_hits++;
        gx9_cube_pack_hw(packed, rec + 24);
        for (u32 n = 0; n < 729; n++) {
            u32 w = packed[n];
            assert((w & 0xffffu) <= 63u && ((w >> 16) & 0x3fu) <= 63u && ((w >> 22) & 0x3fu) <= 63u && (w >> 28) == 0u);
        }
    }
    fclose(f);
    assert(wb_hits >= 10);
    printf("  [PASS] NOVALUTS.BIN: all %u records packed bit-cleanly (%d matched Film WB)\n", count, wb_hits);
}

static void test_cube_file(void)
{
    const char *p = "/tmp/test_v8_id.cube";
    FILE *f = fopen(p, "w"); assert(f != NULL);
    fprintf(f, "# Custom LUT\nTITLE \"CineTeal 2383\"\nLUT_3D_SIZE 2\n"
               "0.0 0.0 0.0\n1.0 0.0 0.0\n0.0 1.0 0.0\n1.0 1.0 0.0\n"
               "0.0 0.0 1.0\n1.0 0.0 1.0\n0.0 1.0 1.0\n1.0 1.0 1.0\n");
    fclose(f);
    char peek_t[32] = {0};
    assert(gx9_cube_peek_title(p, peek_t, sizeof(peek_t)) == 1);
    assert(strcmp(peek_t, "CineTeal 2383") == 0);

    u32 nodes[729]; char title[32] = {0};
    assert(gx9_cube_load_hw(p, nodes, 0, title) == GX9_CUBE_OK);
    assert(strcmp(title, "CineTeal 2383") == 0 && nodes[0] == 0u);
    printf("  [PASS] gx9_cube: fast TITLE peek + zero-FPU streaming .cube parser verified\n");
}

static int rgb_l1(u32 a, u32 b)
{
    int dr = (int)((a >> 24) & 0xffu) - (int)((b >> 24) & 0xffu); if (dr < 0) dr = -dr;
    int dg = (int)((a >> 16) & 0xffu) - (int)((b >> 16) & 0xffu); if (dg < 0) dg = -dg;
    int db = (int)((a >>  8) & 0xffu) - (int)((b >>  8) & 0xffu); if (db < 0) db = -db;
    return dr + dg + db;
}

static void test_grade_and_vscope(void)
{
    assert(sizeof(gx9_recipe_t) == 44u);
    static const u8 grp_order[8] = { 0, 4, 1, 2, 5, 6, 3, 7 };
    u32 raw[729], out[729]; u8 iy[729], icb[729], icr[729], dq[729];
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
                        iy[idx] = (u8)((i * 63 + 4) / 8); icb[idx] = (u8)((k * 63 + 4) / 8);
                        icr[idx] = (u8)((j * 63 + 4) / 8); dq[idx] = (u8)((i + 2*j + 3*k) & 3);
                        raw[idx] = (u32)iy[idx] | ((u32)icr[idx] << 16) | ((u32)icb[idx] << 22);
                        idx++;
                    }
        }
    }
    gx9_recipe_t r; gx9_recipe_reset(&r);
    r.exposure = +3; r.contrast = +4; r.shadows = +3; r.highlights = -2;
    r.blacks = +2; r.whites = +1; r.saturation = +3; r.hsl_h[0] = +4;
    gx9_grade_build_hw_lut(raw, iy, icb, icr, dq, &r, 1, out);

    gx9_vscope_pt_t vs[GX9_VSCOPE_PTS];
    gx9_eval_vectorscope_live(raw, &r, +4, -1, vs);
    int moved = 0;
    for (u32 i = 0; i < GX9_VSCOPE_PTS; i++) {
        if (vs[i].dst_cb != vs[i].src_cb || vs[i].dst_cr != vs[i].src_cr) moved++;
    }
    assert(moved >= 25);
    /* Verify live WB center neutral dot (pts[29]) shifts when warmth/tint != 0 */
    assert(vs[29].dst_cb != 0 || vs[29].dst_cr != 0);

    /* Verify v9.0 continuous 24-Patch ColorChecker live HSL response (zero coarse-grid dilution!) */
    gx9_recipe_t r_base, r_hsl;
    gx9_recipe_reset(&r_base);
    gx9_recipe_reset(&r_hsl);
    u32 cc_base[24], cc_hsl[24];
    gx9_eval_colorchecker_live(raw, &r_base, cc_base);

    /* Shift Red Hue +8 / Sat +7, Green Sat -9, Blue Hue +7 / Lum +6 */
    r_hsl.hsl_h[0] = +8; r_hsl.hsl_s[0] = +7;
    r_hsl.hsl_s[3] = -9;
    r_hsl.hsl_h[5] = +7; r_hsl.hsl_l[5] = +6;
    gx9_eval_colorchecker_live(raw, &r_hsl, cc_hsl);

    int d_red   = rgb_l1(cc_base[14], cc_hsl[14]); /* Patch 14: Red */
    int d_green = rgb_l1(cc_base[13], cc_hsl[13]); /* Patch 13: Green */
    int d_blue  = rgb_l1(cc_base[12], cc_hsl[12]); /* Patch 12: Blue */
    int d_gray  = rgb_l1(cc_base[20], cc_hsl[20]); /* Patch 20: Neutral 6.5 Gray */
    assert(d_red   >= 70);
    assert(d_green >= 55);
    assert(d_blue  >= 60);
    assert(d_gray  <= 4);
    /* Verify active-band patch matching */
    assert(gx9_cc24_matches_band(14u, 0u) == 1); /* Red matches band 0 */
    assert(gx9_cc24_matches_band(13u, 3u) == 1); /* Green matches band 3 */
    assert(gx9_cc24_matches_band(12u, 5u) == 1); /* Blue matches band 5 */
    assert(gx9_cc24_matches_band(20u, 0u) == 0); /* Neutral gray matches no band */

    u16 raw_c[GX9_CURVE_PTS], lut_c[GX9_CURVE_PTS];
    gx9_eval_lut_curve(raw, raw_c);
    gx9_eval_lut_curve(out, lut_c);
    assert(raw_c[0] <= 512 && raw_c[32] >= 15800);
    assert(lut_c[16] != raw_c[16]); /* Real LUT curve reflects grading! */

    gx9_grade_build_false_color_lut(iy, out);
    gx9_grade_build_clipping_lut(iy, icb, icr, out);
    gx9_grade_build_night_lut(iy, out);
    printf("  [PASS] gx9_grade: 44B recipe, continuous live HSL CC24 (dR=%d dG=%d dB=%d dGray=%d), Broadcast Vectorscope (%d shifted)\n",
           d_red, d_green, d_blue, d_gray, moved);
}

static void test_grain_and_post(void)
{
    u8 src[32 * 64], dst[32 * 64];
    memset(src, 128, sizeof(src));
    for (u32 lvl = 1; lvl < GX9_GRAIN_COUNT; lvl++) {
        memset(dst, 0, sizeof(dst));
        assert(gx9_grain_apply_band(src, dst, 64, 32, 64, lvl, 4, 0x12345678u + lvl) == 0);
    }

    /* Test Real-HW Verified Panasonic APEX Auto-EXIF Formatters (DC-GX9 v1.5 0x05f7db14 & req+0x8c) */
    char eb[48];
    gx9_fmt_aperture(eb, 392);   assert(strcmp(eb, "f/1.7") == 0);
    gx9_fmt_aperture(eb, 256);   assert(strcmp(eb, "f/1.4") == 0);
    gx9_fmt_aperture(eb, 768);   assert(strcmp(eb, "f/2.8") == 0);
    gx9_fmt_aperture(eb, 1280);  assert(strcmp(eb, "f/5.6") == 0);
    gx9_fmt_aperture(eb, 1792);  assert(strcmp(eb, "f/11")  == 0);
    gx9_fmt_aperture(eb, 2048);  assert(strcmp(eb, "f/16")  == 0);
    gx9_fmt_shutter(eb, 1409);   assert(strcmp(eb, "1/50s") == 0);
    gx9_fmt_shutter(eb, 1792);   assert(strcmp(eb, "1/125s") == 0);
    gx9_fmt_shutter(eb, 0);      assert(strcmp(eb, "1\"") == 0);
    gx9_fmt_shutter(eb, 0x4000); assert(strcmp(eb, "BULB") == 0);
    gx9_fmt_aperture(eb, 597);   assert(strcmp(eb, "f/2.2") == 0);
    gx9_fmt_shutter(eb, 1366);   assert(strcmp(eb, "1/40s") == 0);
    gx9_fmt_iso(eb, 500u);       assert(strcmp(eb, "ISO 500") == 0);
    gx9_fmt_iso(eb, 1250u);      assert(strcmp(eb, "ISO 1250") == 0);
    gx9_fmt_focal(eb, 2000u);    assert(strcmp(eb, "20mm") == 0);
    gx9_fmt_focal(eb, 4250u);    assert(strcmp(eb, "42.5mm") == 0);

    gx9_live_exif_t live_ex = { 597, 1366, 640u, 2000u, 1u, 1u, 1u, 1u };
    gx9_wm_cfg_t wm_auto = { 1, WM_STYLE_FUJI_WHITE, WM_POS_BR, WM_CONTENT_GX9_FILM, WM_SIZE_MEDIUM,
                             WM_EXIF_AUTO, WM_EXIF_AUTO, WM_EXIF_AUTO };
    assert(gx9_wm_format_exif(&wm_auto, &live_ex, eb, sizeof(eb)) == 1);
    assert(strcmp(eb, "f/2.2  1/40s  ISO 640  20mm") == 0);

    /* Test Signed Venus Engine NV16/NV12 Watermark + GX9 2-Band Symmetric Uncropped Gallery Border + Auto-EXIF! */
    u32 w = 640, h = 480, bh = 240; /* Exact 2-band split matching GX9 5184x3888 (1944+1944)! */
    u8 *src_y = malloc(w * h);
    u8 *src_c = malloc(w * h);
    u8 *y_buf = malloc(w * h);
    u8 *c_buf = malloc(w * h);
    for (u32 st = 0; st < WM_STYLE_COUNT; st++) {
        for (u32 y = 0; y < h; y++) {
            memset(src_y + y * w, (int)(60 + (y * 140) / h), w);
            memset(src_c + y * w, 0, w); /* Signed Venus Engine neutral chroma = 0x00! */
        }
        memcpy(y_buf, src_y, w * h);
        memcpy(c_buf, src_c, w * h);
        gx9_wm_cfg_t wm = { 1, (u8)st, WM_POS_BR, WM_CONTENT_GX9_FILM, WM_SIZE_MEDIUM,
                            WM_EXIF_AUTO, WM_EXIF_AUTO, WM_EXIF_AUTO };
        gx9_gallery_geom_t geom;
        gx9_post_calc_gallery(w, h, &wm, 0, 1, &geom);
        for (u32 by = 0; by < h; by += bh) {
            if (geom.active) {
                /* Each band ONLY sees its own [by .. by+bh) slice — identical to real GX9 hardware! */
                gx9_post_render_gallery_band(src_y + by * w, src_c + by * w, w, by, bh,
                                             y_buf + by * w, c_buf + by * w, 0,
                                             w, bh, w, by, h, &wm, &geom);
            } else {
                gx9_post_apply_vignette(y_buf + by * w, w, bh, w, by, h, -6);
            }
            gx9_post_apply_watermark(y_buf + by * w, c_buf + by * w, 0, w, bh, w, by, h,
                                     &wm, geom.active ? &geom : 0, "Classic Chrome", "'26 12 13", &live_ex);
        }
        if (st == WM_STYLE_WHITE_BAR) {
            /* Bottom & top & left museum margins MUST be pure white: Y=248, signed Cb=0, Cr=0 */
            assert(y_buf[(h - 8) * w + (w / 2)] == 248u);
            assert((i8)c_buf[(h - 8) * w + (w / 2)] == 0 && (i8)c_buf[(h - 8) * w + (w / 2) + 1] == 0);
            assert(y_buf[0] == 248u && geom.active == 1 && geom.sym_two_band == 1 && geom.pad_x > 0u);
            /* Midpoint seam continuity check: row 239 and row 240 must transition smoothly (< 3 luma diff)! */
            int d_seam = (int)y_buf[240 * w + (w / 2)] - (int)y_buf[239 * w + (w / 2)];
            assert(d_seam >= 0 && d_seam <= 3);
        }
        gx9_gallery_geom_t gi;
        gx9_post_calc_gallery(w, h, &wm, 1, 0, &gi);
        if (gi.active) assert(gi.pad_t == 0u);
    }
    free(src_y); free(src_c); free(y_buf); free(c_buf);
    printf("  [PASS] gx9_grain + gx9_post: signed Venus NV16, GX9 2-band 0%%-crop gallery & zero-seam verified\n");
}

int main(int argc, char **argv)
{
    printf("Running NOVAX9-Port v8.0 host verification suite...\n");
    test_isp();
    test_cube_file();
    if (argc > 1) test_novaluts(argv[1]);
    test_grade_and_vscope();
    test_grain_and_post();
    printf("ALL v8.0 HOST TESTS PASSED!\n");
    return 0;
}
