/* test_nav_vg_state.c -- host test for the complete OpenVG state bracket.
 *
 * WHAT IT PROVES
 *   S1  nav_vg_state_save() reads the full Luminol set in the documented order:
 *       10 geti -> getf -> 2 get_paint -> getfv(CLEAR_COLOR) ->
 *       4 x (seti(MATRIX_MODE) -> get_matrix -> load_identity) -> 9 seti (known state).
 *   S2  nav_vg_state_restore() puts every value back in STRICT REVERSE order,
 *       s5_ui_render.c:2082-2104.
 *   S3  A nested save is a no-op (the outer restore owns the context); a restore
 *       without a live save is a no-op.
 *
 * usage: test_nav_vg_state      (exit 0 = every assertion passed)
 */
#include <stdio.h>
#include <string.h>

#include "s5_fw_api_gx9.h"
#include "nav_vg_state.h"

enum {
    OP_GETI, OP_GETF, OP_GETFV, OP_GET_PAINT, OP_GET_MATRIX,
    OP_SETI, OP_SETF, OP_SETFV, OP_SET_PAINT, OP_LOAD_IDENTITY, OP_LOAD_MATRIX,
    OP_OTHER
};
typedef struct { int op; u32 a; u32 b; } rec;
static rec seq[256];
static int nseq;

static void add(int op, u32 a, u32 b)
{
    if (nseq < (int)(sizeof seq / sizeof seq[0])) {
        seq[nseq].op = op; seq[nseq].a = a; seq[nseq].b = b;
    }
    nseq++;
}

/* ---- getters return values that can be traced back to the parameter ------------------ */
static i32 st_geti(u32 p) { add(OP_GETI, p, 0); return (i32)(0x1000u + p); }
static u32 st_getf(u32 p) { add(OP_GETF, p, 0); return 0x3F800000u; }
static u32 st_get_paint(u32 m)
{
    add(OP_GET_PAINT, m, 0);
    return (m == S5_VG_FILL_PATH) ? 0x1111u : 0x2222u;
}
static void st_getfv(u32 p, i32 c, u32 *v)
{
    i32 i;
    add(OP_GETFV, p, (u32)c);
    for (i = 0; i < c; i++) v[i] = 0xA0u + (u32)i;
}
static void st_get_matrix(u32 *m)
{
    int i;
    add(OP_GET_MATRIX, 0, 0);
    for (i = 0; i < 9; i++) m[i] = 0xB0u + (u32)i;
}

/* ---- setters ------------------------------------------------------------------------ */
static void st_seti(u32 p, i32 v) { add(OP_SETI, p, (u32)v); }
static void st_setf(u32 p, u32 v) { add(OP_SETF, p, v); }
static void st_setfv(u32 p, i32 c, const u32 *v) { add(OP_SETFV, p, (u32)c); (void)v; }
static void st_set_paint(u32 paint, u32 modes) { add(OP_SET_PAINT, paint, modes); }
static void st_load_identity(void) { add(OP_LOAD_IDENTITY, 0, 0); }
static void st_load_matrix(const u32 *m) { add(OP_LOAD_MATRIX, 0, 0); (void)m; }

/* ---- the rest of the 22 VG + 6 EGL stubs -------------------------------------------- */
static void st_other_vv(void) { add(OP_OTHER, 0, 0); }
static void st_other_vu(u32 a) { add(OP_OTHER, a, 0); }
static void st_other_img5(u32 i, i32 x, i32 y, i32 w, i32 h)
{ (void)i; (void)x; (void)y; (void)w; (void)h; add(OP_OTHER, 0, 0); }
static void st_other_u32_u32(u32 a, u32 b) { add(OP_OTHER, a, b); }
static void st_other_u32_i32(u32 a, i32 b) { add(OP_OTHER, a, (u32)b); }
static void st_other_u32_u32_i32(u32 a, u32 b, i32 c) { add(OP_OTHER, a, b ^ (u32)c); }
static void st_other_u32_u32_i32_cpu32(u32 a, u32 b, i32 c, const u32 *d)
{ add(OP_OTHER, a, b ^ (u32)c); (void)d; }
static void st_other_4i(i32 a, i32 b, i32 c, i32 d) { add(OP_OTHER, (u32)a, (u32)b ^ (u32)c ^ (u32)d); }
static void st_other_dmp(u32 f, u32 d, u32 s, u32 b, i32 ns,
                         const u8 *sg, const void *co, u32 mo)
{ (void)f; (void)d; (void)s; (void)b; (void)ns; (void)sg; (void)co; (void)mo; add(OP_OTHER, 0, 0); }
static u32 st_other_ret0(void) { add(OP_OTHER, 0, 0); return 0u; }
static i32 st_other_reti(u32 a) { add(OP_OTHER, a, 0); return 0; }
static u32 st_other_retu(u32 a) { add(OP_OTHER, a, 0); return 0u; }
static u32 st_other_retuu(u32 a, u32 b, u32 c, i32 *d)
{ (void)a; (void)b; (void)c; (void)d; add(OP_OTHER, 0, 0); return 0u; }
static u32 st_other_img(u32 f, i32 w, i32 h, u32 by, const void *da, u32 q)
{ (void)f; (void)w; (void)h; (void)by; (void)da; (void)q; add(OP_OTHER, 0, 0); return 0u; }

/* ---- the globals s5_fw_api_gx9.c's host build expects ------------------------------- */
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

static void wire(void)
{
    g_vg_load_identity = st_load_identity;
    g_vg_load_matrix = st_load_matrix;
    g_vg_get_matrix = st_get_matrix;
    g_vg_setf = st_setf;
    g_vg_seti = st_seti;
    g_vg_setfv = st_setfv;
    g_vg_getf = st_getf;
    g_vg_geti = st_geti;
    g_vg_getfv = st_getfv;
    g_vg_set_param_i = st_other_u32_u32_i32;
    g_vg_set_param_fv = st_other_u32_u32_i32_cpu32;
    g_vg_clear = st_other_4i;
    g_vg_draw_path = st_other_u32_u32;
    g_vg_create_paint = st_other_ret0;
    g_vg_destroy_paint = st_other_vu;
    g_vg_set_paint = st_set_paint;
    g_vg_get_paint = st_get_paint;
    g_vg_draw_subimg_dmp = st_other_img5;
    g_vg_draw_path_dmp = st_other_dmp;
    g_vg_create_std_img_dmp = st_other_img;
    g_vg_get_error = st_other_ret0;
    g_vg_finish = st_other_vv;
    g_egl_query_api = st_other_ret0;
    g_egl_get_current_ctx = st_other_ret0;
    g_egl_get_current_surf = st_other_retu;
    g_egl_query_surface = st_other_retuu;
    g_egl_bind_api = st_other_retu;
    g_egl_wait_client = st_other_ret0;
    g_ctx_api_id = S5_EGL_OPENVG_API;
}

static int fails;
static void ck(int cond, const char *what)
{
    if (!cond) { printf("  FAIL %s\n", what); fails++; }
}

static rec at(int i) { return (i >= 0 && i < nseq) ? seq[i] : (rec){ -1, 0, 0 }; }
static int is(int i, int op, u32 a, u32 b)
{
    rec r = at(i);
    return r.op == op && r.a == a && r.b == b;
}

int main(void)
{
    wire();
    nseq = 0;

    printf("S1 save reads the full set in Luminol's order\n");
    nav_vg_state_save();
    ck(nseq == 35, "save made 35 calls");
    ck(is(0, OP_GETI, S5_VG_MASKING, 0), "first read = VG_MASKING");
    ck(is(1, OP_GETI, S5_VG_SCISSORING, 0), "second = VG_SCISSORING");
    ck(is(9, OP_GETI, S5_VG_STROKE_JOIN_STYLE, 0), "tenth = VG_STROKE_JOIN_STYLE");
    ck(is(10, OP_GETF, S5_VG_STROKE_LINE_WIDTH, 0), "then getf(STROKE_LINE_WIDTH)");
    ck(is(11, OP_GET_PAINT, S5_VG_FILL_PATH, 0), "then get_paint(FILL_PATH)");
    ck(is(12, OP_GET_PAINT, S5_VG_STROKE_PATH, 0), "then get_paint(STROKE_PATH)");
    ck(is(13, OP_GETFV, S5_VG_CLEAR_COLOR, 4), "then getfv(CLEAR_COLOR, 4)");
    ck(is(14, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_PATH_U2S), "matrix 1 mode");
    ck(is(15, OP_GET_MATRIX, 0, 0), "matrix 1 captured");
    ck(is(16, OP_LOAD_IDENTITY, 0, 0), "matrix 1 identity");
    ck(is(17, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_IMAGE_U2S), "matrix 2 mode");
    ck(is(20, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_FILL_P2U), "matrix 3 mode");
    ck(is(23, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_STROKE_P2U), "matrix 4 mode");
    ck(is(25, OP_LOAD_IDENTITY, 0, 0), "matrix 4 identity");
    ck(is(26, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_PATH_U2S), "known state: matrix mode");
    ck(is(27, OP_SETI, S5_VG_MASKING, 0), "known state: masking 0");
    ck(is(28, OP_SETI, S5_VG_SCISSORING, 0), "known state: scissoring 0");
    ck(is(29, OP_SETI, S5_VG_COLOR_TRANSFORM, 0), "known state: color transform 0");
    ck(is(30, OP_SETI, S5_VG_BLEND_MODE, S5_VG_BLEND_SRC_OVER), "known state: SRC_OVER");
    ck(is(31, OP_SETI, S5_VG_IMAGE_MODE, S5_VG_DRAW_IMAGE_NORMAL), "known state: image normal");
    ck(is(32, OP_SETI, S5_VG_RENDERING_QUALITY, S5_VG_RENDERING_BETTER), "known state: better");
    ck(is(33, OP_SETI, S5_VG_IMAGE_QUALITY, S5_VG_IMAGE_QUAL_BETTER), "known state: image better");
    ck(is(34, OP_SETI, S5_VG_FILL_RULE, S5_VG_NON_ZERO), "known state: non-zero fill");

    printf("S3 a nested save is a no-op\n");
    nav_vg_state_save();
    ck(nseq == 35, "nested save made no calls");

    printf("S2 restore is the exact reverse\n");
    nav_vg_state_restore();
    ck(nseq == 57, "restore made 22 calls");
    ck(is(35, OP_SETFV, S5_VG_CLEAR_COLOR, 4), "clear color first");
    ck(is(36, OP_SET_PAINT, 0x1111u, S5_VG_FILL_PATH), "fill paint");
    ck(is(37, OP_SET_PAINT, 0x2222u, S5_VG_STROKE_PATH), "stroke paint");
    ck(is(38, OP_SETF, S5_VG_STROKE_LINE_WIDTH, 0x3F800000u), "line width");
    ck(is(39, OP_SETI, S5_VG_STROKE_JOIN_STYLE, 0x1000u + S5_VG_STROKE_JOIN_STYLE), "join style saved value");
    ck(is(40, OP_SETI, S5_VG_FILL_RULE, 0x1000u + S5_VG_FILL_RULE), "fill rule saved value");
    ck(is(41, OP_SETI, S5_VG_IMAGE_QUALITY, 0x1000u + S5_VG_IMAGE_QUALITY), "image quality saved value");
    ck(is(42, OP_SETI, S5_VG_RENDERING_QUALITY, 0x1000u + S5_VG_RENDERING_QUALITY), "render quality saved value");
    ck(is(43, OP_SETI, S5_VG_IMAGE_MODE, 0x1000u + S5_VG_IMAGE_MODE), "image mode saved value");
    ck(is(44, OP_SETI, S5_VG_BLEND_MODE, 0x1000u + S5_VG_BLEND_MODE), "blend saved value");
    ck(is(45, OP_SETI, S5_VG_COLOR_TRANSFORM, 0x1000u + S5_VG_COLOR_TRANSFORM), "color transform saved value");
    ck(is(46, OP_SETI, S5_VG_SCISSORING, 0x1000u + S5_VG_SCISSORING), "scissoring saved value");
    ck(is(47, OP_SETI, S5_VG_MASKING, 0x1000u + S5_VG_MASKING), "masking saved value");
    ck(is(48, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_STROKE_P2U), "matrix restore 1 mode");
    ck(is(49, OP_LOAD_MATRIX, 0, 0), "matrix restore 1 data");
    ck(is(50, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_FILL_P2U), "matrix restore 2 mode");
    ck(is(52, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_IMAGE_U2S), "matrix restore 3 mode");
    ck(is(54, OP_SETI, S5_VG_MATRIX_MODE, S5_VG_MATRIX_PATH_U2S), "matrix restore 4 mode");
    ck(is(55, OP_LOAD_MATRIX, 0, 0), "matrix restore 4 data");
    ck(is(56, OP_SETI, S5_VG_MATRIX_MODE, 0x1000u + S5_VG_MATRIX_MODE), "original matrix mode last");

    printf("S3 a restore without a live save is a no-op\n");
    nav_vg_state_restore();
    ck(nseq == 57, "second restore made no calls");

    printf("%s (%d failure%s)\n", fails ? "FAILED" : "PASSED", fails, fails == 1 ? "" : "s");
    return fails ? 1 : 0;
}
