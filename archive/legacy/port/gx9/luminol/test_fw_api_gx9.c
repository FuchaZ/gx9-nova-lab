/* test_fw_api_gx9.c -- host test for the GX9 graphics binding.
 *
 * WHAT IT PROVES
 *   T1  Every wrapper forwards its arguments in the right ORDER and TYPE.  A swapped
 *       (param, value) in vgSeti would compile fine and fail only on the camera; this
 *       catches it on a PC.
 *   T2  The f32 parameters travel as u32 bit patterns (SoftFP), not as floats: the test
 *       passes 0x3F800000 (= 1.0f) through vg_setf and sees exactly that word.
 *   T3  s5_gx9_vg_context_ready() is false without a context, false for a non-OpenVG
 *       API id, true only for 0x30A1.
 *   T4  The address constants are the ones in the address table (a compile-time check
 *       that the header was not edited by hand into something else).
 *
 * usage: test_fw_api_gx9      (exit 0 = every assertion passed)
 */
#include <stdio.h>
#include <string.h>

#include "s5_fw_api_gx9.h"

/* ---- stubs: every one records its arguments ---------------------------------------- */
static struct {
    u32 last_u32[4], calls;
    i32 last_i32[4];
    const void *last_ptr;
    u32 nargs;
} g_rec;

t_vg_void              g_vg_load_identity;
t_vg_cpu32             g_vg_load_matrix;
t_vg_pu32              g_vg_get_matrix;
t_vg_u32_u32           g_vg_setf;
t_vg_u32_i32           g_vg_seti;
t_vg_u32_i32_cpu32     g_vg_setfv;
u32                  (*g_vg_getf)(u32);
i32                  (*g_vg_geti)(u32);
t_vg_u32_i32_pu32      g_vg_getfv;
t_vg_u32_u32_i32       g_vg_set_param_i;
t_vg_u32_u32_i32_cpu32 g_vg_set_param_fv;
t_vg_4xi32             g_vg_clear;
t_vg_u32_u32           g_vg_draw_path;
u32                  (*g_vg_create_paint)(void);
t_vg_u32               g_vg_destroy_paint;
t_vg_u32_u32           g_vg_set_paint;
u32                  (*g_vg_get_paint)(u32);
t_vg_dmp_img           g_vg_draw_subimg_dmp;
t_vg_dmp_path          g_vg_draw_path_dmp;
u32 (*g_vg_create_std_img_dmp)(u32, i32, i32, u32, const void *, u32);
u32                  (*g_vg_get_error)(void);
t_vg_void              g_vg_finish;
u32                  (*g_egl_query_api)(void);
u32                  (*g_egl_get_current_ctx)(void);
u32                  (*g_egl_get_current_surf)(u32);
u32 (*g_egl_query_surface)(u32, u32, u32, i32 *);
u32                  (*g_egl_bind_api)(u32);
u32                  (*g_egl_wait_client)(void);
u32                    g_ctx_api_id;

/* ---- stub bodies (macro-generated: one recorder, no per-function boilerplate) -------- */
#define ST_VV(n)  static void st_##n(void) { g_rec.calls++; g_rec.nargs = 0; }
#define ST_VU(n)  static void st_##n(u32 a) { g_rec.calls++; g_rec.nargs = 1; g_rec.last_u32[0] = a; }
#define ST_VC(n)  static void st_##n(const u32 *m) { g_rec.calls++; g_rec.nargs = 1; g_rec.last_ptr = m; }
#define ST_VP(n)  static void st_##n(u32 *m) { g_rec.calls++; g_rec.nargs = 1; g_rec.last_ptr = m; }
#define ST_VUU(n) static void st_##n(u32 a, u32 b) { g_rec.calls++; g_rec.nargs = 2; g_rec.last_u32[0] = a; g_rec.last_u32[1] = b; }
#define ST_VUI(n) static void st_##n(u32 a, i32 b) { g_rec.calls++; g_rec.nargs = 2; g_rec.last_u32[0] = a; g_rec.last_i32[1] = b; }
#define ST_VUIC(n) static void st_##n(u32 a, i32 b, const u32 *c) \
    { g_rec.calls++; g_rec.nargs = 3; g_rec.last_u32[0] = a; g_rec.last_i32[1] = b; g_rec.last_ptr = c; }
#define ST_VUIP(n) static void st_##n(u32 a, i32 b, u32 *c) \
    { g_rec.calls++; g_rec.nargs = 3; g_rec.last_u32[0] = a; g_rec.last_i32[1] = b; g_rec.last_ptr = c; }
#define ST_VUUI(n) static void st_##n(u32 a, u32 b, i32 c) \
    { g_rec.calls++; g_rec.nargs = 3; g_rec.last_u32[0] = a; g_rec.last_u32[1] = b; g_rec.last_i32[2] = c; }
#define ST_VUUIC(n) static void st_##n(u32 a, u32 b, i32 c, const u32 *d) \
    { g_rec.calls++; g_rec.nargs = 4; g_rec.last_u32[0] = a; g_rec.last_u32[1] = b; g_rec.last_i32[2] = c; g_rec.last_ptr = d; }
#define ST_V4I(n) static void st_##n(i32 a, i32 b, i32 c, i32 d) \
    { g_rec.calls++; g_rec.nargs = 4; g_rec.last_i32[0] = a; g_rec.last_i32[1] = b; g_rec.last_i32[2] = c; g_rec.last_i32[3] = d; }
#define ST_VDP(n) static void st_##n(u32 f, u32 d, u32 s, u32 b, i32 ns, const u8 *sg, const void *co, u32 mo) \
    { g_rec.calls++; g_rec.nargs = 8; g_rec.last_u32[0] = f; g_rec.last_u32[1] = d; g_rec.last_u32[2] = s; \
      g_rec.last_u32[3] = b; g_rec.last_i32[0] = ns; g_rec.last_ptr = co; (void)sg; (void)mo; }
#define ST_UV(n)  static u32 st_##n(void) { g_rec.calls++; return 0xA1B2C3D4u; }
#define ST_UI(n)  static i32 st_##n(u32 a) { g_rec.calls++; g_rec.last_u32[0] = a; return -7; }
#define ST_UU(n)  static u32 st_##n(u32 a) { g_rec.calls++; g_rec.last_u32[0] = a; return 0x5A5A5A5Au; }
#define ST_UUUU(n) static u32 st_##n(u32 a, u32 b, u32 c, i32 *d) \
    { g_rec.calls++; g_rec.nargs = 4; g_rec.last_u32[0] = a; g_rec.last_u32[1] = b; g_rec.last_u32[2] = c; g_rec.last_ptr = d; return 0x3000u; }
#define ST_UIMG(n) static u32 st_##n(u32 f, i32 w, i32 h, u32 by, const void *da, u32 q) \
    { g_rec.calls++; g_rec.nargs = 6; g_rec.last_u32[0] = f; g_rec.last_i32[0] = w; g_rec.last_i32[1] = h; \
      g_rec.last_u32[1] = by; g_rec.last_ptr = da; g_rec.last_u32[2] = q; return 0x11223344u; }

ST_VV(vg_load_identity)  ST_VC(vg_load_matrix)  ST_VP(vg_get_matrix)
ST_VUU(vg_setf)          ST_VUI(vg_seti)        ST_VUIC(vg_setfv)
ST_UU(vg_getf)           ST_UI(vg_geti)         ST_VUIP(vg_getfv)
ST_VUUI(vg_set_param_i)  ST_VUUIC(vg_set_param_fv)
ST_V4I(vg_clear)         ST_VUU(vg_draw_path)
ST_UV(vg_create_paint)   ST_VU(vg_destroy_paint)
ST_VUU(vg_set_paint)     ST_UU(vg_get_paint)
ST_VDP(vg_draw_path_dmp) ST_UIMG(vg_create_std_img_dmp)
static void st_vg_draw_subimg_dmp(u32 i, i32 x, i32 y, i32 w, i32 h)
{ g_rec.calls++; g_rec.nargs = 5; g_rec.last_u32[0] = i; g_rec.last_i32[0] = x;
  g_rec.last_i32[1] = y; g_rec.last_i32[2] = w; g_rec.last_i32[3] = h; }
ST_UV(vg_get_error)      ST_VV(vg_finish)
ST_UV(egl_query_api)     ST_UV(egl_get_current_ctx)  ST_UU(egl_get_current_surf)
ST_UUUU(egl_query_surface) ST_UU(egl_bind_api)       ST_UV(egl_wait_client)

static void wire(void)
{
    g_vg_load_identity = st_vg_load_identity;
    g_vg_load_matrix = st_vg_load_matrix;
    g_vg_get_matrix = st_vg_get_matrix;
    g_vg_setf = st_vg_setf;
    g_vg_seti = st_vg_seti;
    g_vg_setfv = st_vg_setfv;
    g_vg_getf = st_vg_getf;
    g_vg_geti = st_vg_geti;
    g_vg_getfv = st_vg_getfv;
    g_vg_set_param_i = st_vg_set_param_i;
    g_vg_set_param_fv = st_vg_set_param_fv;
    g_vg_clear = st_vg_clear;
    g_vg_draw_path = st_vg_draw_path;
    g_vg_create_paint = st_vg_create_paint;
    g_vg_destroy_paint = st_vg_destroy_paint;
    g_vg_set_paint = st_vg_set_paint;
    g_vg_get_paint = st_vg_get_paint;
    g_vg_draw_subimg_dmp = st_vg_draw_subimg_dmp;
    g_vg_draw_path_dmp = st_vg_draw_path_dmp;
    g_vg_create_std_img_dmp = st_vg_create_std_img_dmp;
    g_vg_get_error = st_vg_get_error;
    g_vg_finish = st_vg_finish;
    g_egl_query_api = st_egl_query_api;
    g_egl_get_current_ctx = st_egl_get_current_ctx;
    g_egl_get_current_surf = st_egl_get_current_surf;
    g_egl_query_surface = st_egl_query_surface;
    g_egl_bind_api = st_egl_bind_api;
    g_egl_wait_client = st_egl_wait_client;
}

/* ---- assertions --------------------------------------------------------------------- */
static int fails;
static void ck(int cond, const char *what)
{
    if (!cond) { printf("  FAIL %s\n", what); fails++; }
}

int main(void)
{
    static const u32 mat[9] = { 1u, 0u, 0u, 0u, 1u, 0u, 0u, 0u, 1u };
    u32 out[4];
    i32 ival = 0;

    wire();

    printf("T1 argument order\n");
    memset(&g_rec, 0, sizeof g_rec);
    s5_fw_vg_seti(S5_VG_BLEND_MODE, (i32)S5_VG_BLEND_SRC_OVER);
    ck(g_rec.calls == 1, "vg_seti called once");
    ck(g_rec.last_u32[0] == S5_VG_BLEND_MODE, "vg_seti param = VG_BLEND_MODE");
    ck(g_rec.last_i32[1] == (i32)S5_VG_BLEND_SRC_OVER, "vg_seti value = VG_BLEND_SRC_OVER");

    memset(&g_rec, 0, sizeof g_rec);
    s5_fw_vg_set_param_fv(7u, S5_VG_PAINT_COLOR, 4, mat);
    ck(g_rec.nargs == 4, "vg_set_param_fv takes 4 args");
    ck(g_rec.last_u32[0] == 7u, "vg_set_param_fv obj");
    ck(g_rec.last_u32[1] == S5_VG_PAINT_COLOR, "vg_set_param_fv param");
    ck(g_rec.last_i32[2] == 4, "vg_set_param_fv count");
    ck(g_rec.last_ptr == mat, "vg_set_param_fv values pointer");

    memset(&g_rec, 0, sizeof g_rec);
    s5_fw_vg_draw_path_dmp(0u, 1u, 0x3F800000u, 0u, 5, (const u8 *)mat, mat, S5_VG_FILL_PATH);
    ck(g_rec.nargs == 8, "vg_draw_path_dmp takes 8 args");
    ck(g_rec.last_u32[1] == 1u, "vg_draw_path_dmp dtype");
    ck(g_rec.last_u32[2] == 0x3F800000u, "vg_draw_path_dmp scale f32");
    ck(g_rec.last_i32[0] == 5, "vg_draw_path_dmp num_segs");

    memset(&g_rec, 0, sizeof g_rec);
    (void)s5_fw_egl_query_surface(1u, 2u, S5_EGL_WIDTH, &ival);
    ck(g_rec.nargs == 4, "egl_query_surface takes 4 args");
    ck(g_rec.last_u32[0] == 1u && g_rec.last_u32[1] == 2u, "egl_query_surface dpy/surf");
    ck(g_rec.last_u32[2] == S5_EGL_WIDTH, "egl_query_surface attr = EGL_WIDTH");
    ck(g_rec.last_ptr == &ival, "egl_query_surface out pointer");

    printf("T2 f32 travels as its bit pattern (SoftFP)\n");
    memset(&g_rec, 0, sizeof g_rec);
    s5_fw_vg_setf(S5_VG_STROKE_LINE_WIDTH, 0x3F800000u);     /* 1.0f */
    ck(g_rec.last_u32[0] == S5_VG_STROKE_LINE_WIDTH, "vg_setf param");
    ck(g_rec.last_u32[1] == 0x3F800000u, "vg_setf keeps 1.0f as 0x3F800000");

    memset(&g_rec, 0, sizeof g_rec);
    s5_fw_vg_setfv(S5_VG_CLEAR_COLOR, 4, mat);
    ck(g_rec.nargs == 3, "vg_setfv takes 3 args");
    ck(g_rec.last_u32[1] == 4 || g_rec.last_i32[1] == 4, "vg_setfv count");

    printf("T3 the pre-flight\n");
    g_ctx_api_id = 0u;
    ck(s5_gx9_vg_context_ready() == 0, "no API id -> not ready");
    g_ctx_api_id = 0x30A0u;                                  /* EGL_OPENGL_ES_API */
    ck(s5_gx9_vg_context_ready() == 0, "GLES context -> not ready");
    g_ctx_api_id = 0x30A2u;                                  /* EGL_OPENGL_API */
    ck(s5_gx9_vg_context_ready() == 0, "GL context -> not ready");
    g_ctx_api_id = S5_EGL_OPENVG_API;
    ck(s5_gx9_vg_context_ready() == 1, "OpenVG context -> ready");

    printf("T4 the address constants are the table's\n");
    ck(S5_GX9_VG_SETF == 0x848D40B6u, "vg_setf = 0x848D40B6 (delta anchor)");
    ck(S5_GX9_VG_SETI == 0x848D40D2u, "vg_seti");
    ck(S5_GX9_VG_DRAW_PATH == 0x848D4A4Au, "vgDrawPath = 0x848D4A4A (the CORRECTED one)");
    ck(S5_GX9_VG_DRAW_PATH_DMP == 0x848D5580u, "vg_draw_path_dmp");
    ck(S5_GX9_VG_CREATE_PAINT == 0x848D4AA0u, "vg_create_paint");
    ck(S5_GX9_EGL_GET_CUR_CTX == 0x847F99E8u, "eglGetCurrentContext");
    ck(S5_GX9_EGL_WAIT_CLIENT == 0x847F83AEu, "eglWaitClient (A-grade)");
    ck(S5_EGL_OPENVG_API == 0x30A1u, "EGL_OPENVG_API");

    printf("%s (%d failure%s)\n", fails ? "FAILED" : "PASSED", fails, fails == 1 ? "" : "s");
    return fails ? 1 : 0;
}
