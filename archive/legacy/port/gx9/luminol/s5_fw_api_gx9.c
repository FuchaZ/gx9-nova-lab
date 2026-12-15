/* s5_fw_api_gx9.c -- bind Luminol's firmware graphics API to GX9 addresses.
 *
 * Two builds of this file:
 *   device (default)  each call is a Thumb function-pointer call to the address in
 *                     s5_fw_api_gx9.h.  The addresses are firmware functions, so the
 *                     call goes through BLX and the firmware's own ABI applies.
 *   host (-DS5_FW_HOST)  each call forwards to a stub the test defines, so parameter
 *                     ORDER and TYPE can be asserted on a PC without an ARM core.
 *                     That is the only way to catch a swapped (param, value) before
 *                     it reaches the camera.
 *
 * WHY FUNCTION POINTERS AND NOT BL
 *   These live in postboot1 (0x847F0000..0x84C30000) while the payload links at
 *   0x00A13000: far outside a Thumb-2 BL's +-16 MiB.  A BLX through a register has no
 *   range limit, and the |1 keeps the Thumb bit (PAYLOAD-RULES 9).
 */
#include "s5_fw_api_gx9.h"

#define THUMB(a) ((a) | 1u)

/* ---- host stubs --------------------------------------------------------------------- */
#ifdef S5_FW_HOST

extern t_vg_void            g_vg_load_identity;
extern t_vg_cpu32           g_vg_load_matrix;
extern t_vg_pu32            g_vg_get_matrix;
extern t_vg_u32_u32         g_vg_setf;
extern t_vg_u32_i32         g_vg_seti;
extern t_vg_u32_i32_cpu32   g_vg_setfv;
extern u32                (*g_vg_getf)(u32);
extern i32                (*g_vg_geti)(u32);
extern t_vg_u32_i32_pu32    g_vg_getfv;
extern t_vg_u32_u32_i32     g_vg_set_param_i;
extern t_vg_u32_u32_i32_cpu32 g_vg_set_param_fv;
extern t_vg_4xi32           g_vg_clear;
extern t_vg_u32_u32         g_vg_draw_path;
extern u32                (*g_vg_create_paint)(void);
extern t_vg_u32             g_vg_destroy_paint;
extern t_vg_u32_u32         g_vg_set_paint;
extern u32                (*g_vg_get_paint)(u32);
extern t_vg_dmp_img         g_vg_draw_subimg_dmp;
extern t_vg_dmp_path        g_vg_draw_path_dmp;
extern u32 (*g_vg_create_std_img_dmp)(u32, i32, i32, u32, const void *, u32);
extern u32                (*g_vg_get_error)(void);
extern t_vg_void            g_vg_finish;
extern u32                (*g_egl_query_api)(void);
extern u32                (*g_egl_get_current_ctx)(void);
extern u32                (*g_egl_get_current_surf)(u32);
extern u32 (*g_egl_query_surface)(u32, u32, u32, i32 *);
extern u32                (*g_egl_bind_api)(u32);
extern u32                (*g_egl_wait_client)(void);
#endif /* S5_FW_HOST */

/* ---- the 22 bound functions, generated from one table -------------------------------
 * Each macro expands to the device call or the host forward, so the two builds cannot
 * drift apart: a signature change breaks both at once. */
#ifdef S5_FW_HOST
#define FW_VV(n, a)   void s5_fw_##n(void) { g_##n(); }
#define FW_VU(n, a)   void s5_fw_##n(u32 x) { g_##n(x); }
#define FW_VC(n, a)   void s5_fw_##n(const u32 *m) { g_##n(m); }
#define FW_VP(n, a)   void s5_fw_##n(u32 *m) { g_##n(m); }
#define FW_VUU(n, a)  void s5_fw_##n(u32 p, u32 v) { g_##n(p, v); }
#define FW_VUI(n, a)  void s5_fw_##n(u32 p, i32 v) { g_##n(p, v); }
#define FW_VUIC(n, a) void s5_fw_##n(u32 p, i32 c, const u32 *v) { g_##n(p, c, v); }
#define FW_VUIP(n, a) void s5_fw_##n(u32 p, i32 c, u32 *v) { g_##n(p, c, v); }
#define FW_VUUI(n, a) void s5_fw_##n(u32 o, u32 p, i32 v) { g_##n(o, p, v); }
#define FW_VUUIC(n,a) void s5_fw_##n(u32 o, u32 p, i32 c, const u32 *v) { g_##n(o, p, c, v); }
#define FW_V4I(n, a)  void s5_fw_##n(i32 x, i32 y, i32 w, i32 h) { g_##n(x, y, w, h); }
#define FW_VU4I(n, a) void s5_fw_##n(u32 i, i32 x, i32 y, i32 w, i32 h) { g_##n(i, x, y, w, h); }
#define FW_VDP(n, a)  void s5_fw_##n(u32 f, u32 d, u32 s, u32 b, i32 ns, const u8 *sg, const void *co, u32 mo) \
                          { g_##n(f, d, s, b, ns, sg, co, mo); }
#define FW_UV(n, a)   u32 s5_fw_##n(void) { return g_##n(); }
#define FW_UI(n, a)   i32 s5_fw_##n(u32 p) { return g_##n(p); }
#define FW_UU(n, a)   u32 s5_fw_##n(u32 p) { return g_##n(p); }
#define FW_UUUU(n, a) u32 s5_fw_##n(u32 d, u32 s, u32 at, i32 *v) { return g_##n(d, s, at, v); }
#define FW_UIMG(n, a) u32 s5_fw_##n(u32 f, i32 w, i32 h, u32 by, const void *da, u32 q) { return g_##n(f, w, h, by, da, q); }
#else
#define FW_VV(n, a)   void s5_fw_##n(void) { ((void (*)(void))THUMB(a))(); }
#define FW_VU(n, a)   void s5_fw_##n(u32 x) { ((void (*)(u32))THUMB(a))(x); }
#define FW_VC(n, a)   void s5_fw_##n(const u32 *m) { ((void (*)(const u32 *))THUMB(a))(m); }
#define FW_VP(n, a)   void s5_fw_##n(u32 *m) { ((void (*)(u32 *))THUMB(a))(m); }
#define FW_VUU(n, a)  void s5_fw_##n(u32 p, u32 v) { ((void (*)(u32, u32))THUMB(a))(p, v); }
#define FW_VUI(n, a)  void s5_fw_##n(u32 p, i32 v) { ((void (*)(u32, i32))THUMB(a))(p, v); }
#define FW_VUIC(n, a) void s5_fw_##n(u32 p, i32 c, const u32 *v) { ((void (*)(u32, i32, const u32 *))THUMB(a))(p, c, v); }
#define FW_VUIP(n, a) void s5_fw_##n(u32 p, i32 c, u32 *v) { ((void (*)(u32, i32, u32 *))THUMB(a))(p, c, v); }
#define FW_VUUI(n, a) void s5_fw_##n(u32 o, u32 p, i32 v) { ((void (*)(u32, u32, i32))THUMB(a))(o, p, v); }
#define FW_VUUIC(n,a) void s5_fw_##n(u32 o, u32 p, i32 c, const u32 *v) \
                          { ((void (*)(u32, u32, i32, const u32 *))THUMB(a))(o, p, c, v); }
#define FW_V4I(n, a)  void s5_fw_##n(i32 x, i32 y, i32 w, i32 h) \
                          { ((void (*)(i32, i32, i32, i32))THUMB(a))(x, y, w, h); }
#define FW_VU4I(n, a) void s5_fw_##n(u32 i, i32 x, i32 y, i32 w, i32 h) \
                          { ((void (*)(u32, i32, i32, i32, i32))THUMB(a))(i, x, y, w, h); }
#define FW_VDP(n, a)  void s5_fw_##n(u32 f, u32 d, u32 s, u32 b, i32 ns, const u8 *sg, const void *co, u32 mo) \
                          { ((void (*)(u32, u32, u32, u32, i32, const u8 *, const void *, u32))THUMB(a))(f, d, s, b, ns, sg, co, mo); }
#define FW_UV(n, a)   u32 s5_fw_##n(void) { return ((u32 (*)(void))THUMB(a))(); }
#define FW_UI(n, a)   i32 s5_fw_##n(u32 p) { return ((i32 (*)(u32))THUMB(a))(p); }
#define FW_UU(n, a)   u32 s5_fw_##n(u32 p) { return ((u32 (*)(u32))THUMB(a))(p); }
#define FW_UUUU(n, a) u32 s5_fw_##n(u32 d, u32 s, u32 at, i32 *v) { return ((u32 (*)(u32, u32, u32, i32 *))THUMB(a))(d, s, at, v); }
#define FW_UIMG(n, a) u32 s5_fw_##n(u32 f, i32 w, i32 h, u32 by, const void *da, u32 q) \
                          { return ((u32 (*)(u32, i32, i32, u32, const void *, u32))THUMB(a))(f, w, h, by, da, q); }
#endif

/* ---- OpenVG -------------------------------------------------------------------------- */
FW_VV  (vg_load_identity,    S5_GX9_VG_LOAD_IDENTITY)
FW_VC  (vg_load_matrix,      S5_GX9_VG_LOAD_MATRIX)
FW_VP  (vg_get_matrix,       S5_GX9_VG_GET_MATRIX)
FW_VUU (vg_setf,             S5_GX9_VG_SETF)
FW_VUI (vg_seti,             S5_GX9_VG_SETI)
FW_VUIC(vg_setfv,            S5_GX9_VG_SETFV)
FW_UU  (vg_getf,             S5_GX9_VG_GETF)
FW_UI  (vg_geti,             S5_GX9_VG_GETI)
FW_VUIP(vg_getfv,            S5_GX9_VG_GETFV)
FW_VUUI(vg_set_param_i,      S5_GX9_VG_SET_PARAM_I)
FW_VUUIC(vg_set_param_fv,    S5_GX9_VG_SET_PARAM_FV)
FW_V4I (vg_clear,            S5_GX9_VG_CLEAR)
FW_VUU (vg_draw_path,        S5_GX9_VG_DRAW_PATH)
FW_UV  (vg_create_paint,     S5_GX9_VG_CREATE_PAINT)
FW_VU  (vg_destroy_paint,    S5_GX9_VG_DESTROY_PAINT)
FW_VUU (vg_set_paint,        S5_GX9_VG_SET_PAINT)
FW_UU  (vg_get_paint,        S5_GX9_VG_GET_PAINT)
FW_VU4I(vg_draw_subimg_dmp, S5_GX9_VG_DRAW_SUBIMG_DMP)
FW_VDP (vg_draw_path_dmp,    S5_GX9_VG_DRAW_PATH_DMP)
FW_UIMG(vg_create_std_img_dmp, S5_GX9_VG_CREATE_STD_IMG)
FW_UV  (vg_get_error,        S5_GX9_VG_GET_ERROR)
FW_VV  (vg_finish,           S5_GX9_VG_FINISH)

/* ---- EGL ---------------------------------------------------------------------------- */
FW_UV  (egl_query_api,       S5_GX9_EGL_QUERY_API)
FW_UV  (egl_get_current_ctx, S5_GX9_EGL_GET_CUR_CTX)
FW_UU  (egl_get_current_surf, S5_GX9_EGL_GET_CUR_SURF)
FW_UUUU(egl_query_surface,   S5_GX9_EGL_QUERY_SURFACE)
FW_UU  (egl_bind_api,        S5_GX9_EGL_BIND_API)
FW_UV  (egl_wait_client,     S5_GX9_EGL_WAIT_CLIENT)

/* ---- the pre-flight ------------------------------------------------------------------
 * Luminol checks three things before it draws (s5_ui_render.c:1958-1976):
 * a live context, the OpenVG API id, and a matching draw surface.  The first two are
 * enough to decide "may I call vg_*": a wrong context would make every vg call fail or
 * corrupt another client's state.
 *
 * The API id lives at [ctx + 8] (eglBindAPI writes it, eglGetCurrentContext reads it,
 * both verified in OpenVG-GX9地址表 §1).  The pointer is range-checked first: a stale or
 * bogus context must not turn into a load from an unmapped page inside the render hook. */
#ifdef S5_FW_HOST
extern u32 g_ctx_api_id;               /* the test defines it */
u32 s5_gx9_egl_api_id(void) { return g_ctx_api_id; }
#else
/* ON-CAMERA CORRECTION 2026-12-14: this used to read [eglGetCurrentContext()+8] and the
 * camera returned 1 for that pointer, which made every check fail while the API really was
 * OpenVG.  The 0x847F8392 entry returns 0x30A1 directly, so this is eglQueryAPI -- ask it,
 * do not derive the id from a pointer that may be a handle.  (Luminol does the same:
 * s5_fw_egl_query_api(), s5_ui_render.c:1950.) */
u32 s5_gx9_egl_api_id(void) { return s5_fw_egl_query_api(); }
#endif

int s5_gx9_vg_context_ready(void)
{
    return (s5_gx9_egl_api_id() == S5_EGL_OPENVG_API) ? 1 : 0;
}

