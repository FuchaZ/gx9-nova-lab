/* s5_fw_api_gx9.h -- the GX9 binding of Luminol's firmware graphics API (2026-12-13).
 *
 * WHAT THIS IS
 *   Luminol draws its UI (panel / HUD / dialog / the LUT picker) with the firmware's own
 *   OpenVG 1.1 and FDL vector-font engines.  Its SDK calls 60 `s5_fw_*` entry points; this
 *   header binds the graphics subset to GX9 addresses so Luminol's renderer can run here.
 *
 * WHERE THE ADDRESSES COME FROM
 *   docs/analysis/OpenVG-GX9地址表-2026-12-13.md, which records for every row:
 *     - the S5 address it was mapped from (registry/s5_v29.json)
 *     - the GX9 address and the byte-level evidence it is what it claims
 *   The VG block was mapped by the constant delta 0x7E2FACFC and 26/26 land on valid Thumb
 *   prologues; EGL does NOT share that delta and was located separately.
 *   Every row below was re-verified by hand-decoding the Thumb bytes (see the table's 判据 column).
 *
 * ABI NOTES (these bite)
 *   1. Thumb: every entry is called through (addr | 1).
 *   2. SoftFP: a float parameter arrives in an INTEGER register (the f32 bits), which is why
 *      vg_setf takes u32 val_f32 and not float.  Never let the compiler pass a float directly.
 *   3. These are firmware functions: they clobber caller-saved registers and may take locks.
 *      Do not call them from an interrupt.
 *   4. vg_draw_path_dmp's segs/coords are S16 path data; the DMP variant is what Luminol uses
 *      for rounded rectangles (vg_draw_path is the plain Khronos one).
 */
#ifndef S5_FW_API_GX9_H
#define S5_FW_API_GX9_H

typedef unsigned int   u32;
typedef int            i32;
typedef unsigned char  u8;
typedef unsigned short u16;

/* ---- OpenVG 1.1 (postboot1, 0x848D3000..0x848D6000) ---------------------------------- */
#define S5_GX9_VG_GET_ERROR        0x848D3F7Cu   /* u32  (void)                                  */
#define S5_GX9_VG_FINISH           0x848D3FC6u   /* void (void)                                  */
#define S5_GX9_VG_LOAD_IDENTITY    0x848D3FEEu   /* void (void)                                  */
#define S5_GX9_VG_LOAD_MATRIX      0x848D4002u   /* void (const u32 *m)                          */
#define S5_GX9_VG_GET_MATRIX       0x848D401Au   /* void (u32 *m)                                */
#define S5_GX9_VG_SETF             0x848D40B6u   /* void (u32 param, u32 val_f32)                */
#define S5_GX9_VG_SETI             0x848D40D2u   /* void (u32 param, i32 val)                    */
#define S5_GX9_VG_SETFV            0x848D40EEu   /* void (u32 param, i32 count, const u32 *vals)  */
#define S5_GX9_VG_GETF             0x848D412Eu   /* u32  (u32 param)                             */
#define S5_GX9_VG_GETI             0x848D414Cu   /* i32  (u32 param)                             */
#define S5_GX9_VG_GETFV            0x848D4188u   /* void (u32 param, i32 count, u32 *vals)       */
#define S5_GX9_VG_SET_PARAM_I      0x848D426Eu   /* void (u32 obj, u32 param, i32 val)           */
#define S5_GX9_VG_SET_PARAM_FV     0x848D4318u   /* void (u32 obj, u32 param, i32 count, const u32 *vals) */
#define S5_GX9_VG_CLEAR            0x848D4808u   /* void (i32 x, i32 y, i32 w, i32 h)            */
#define S5_GX9_VG_DRAW_PATH        0x848D4A4Au   /* void (u32 path, u32 modes)                   */
#define S5_GX9_VG_CREATE_PAINT     0x848D4AA0u   /* u32  (void)                                  */
#define S5_GX9_VG_DESTROY_PAINT    0x848D4ABAu   /* void (u32 paint)                             */
#define S5_GX9_VG_SET_PAINT        0x848D4AE4u   /* void (u32 paint, u32 modes)                  */
#define S5_GX9_VG_GET_PAINT        0x848D4B00u   /* u32  (u32 mode)                              */
#define S5_GX9_VG_DRAW_SUBIMG_DMP  0x848D546Au   /* void (u32 img, i32 x, i32 y, i32 w, i32 h)   */
#define S5_GX9_VG_DRAW_PATH_DMP    0x848D5580u   /* void (u32 fmt, u32 dtype, u32 scale_f32, u32 bias_f32,
                                                  *       i32 num_segs, const u8 *segs,
                                                  *       const void *coords, u32 modes)            */
#define S5_GX9_VG_CREATE_STD_IMG   0x848D568Eu   /* u32  (u32 fmt, i32 w, i32 h, u32 bytes,
                                                  *       const void *data, u32 qual)                */

/* ---- EGL 1.4 (postboot1, 0x847F7000..0x847FA000) ------------------------------------- */
#define S5_GX9_EGL_QUERY_API       0x847F8392u   /* u32  (void) -> 0x30A1 OpenVG / 0x30A0 GLES
                                                  *   / 0x30A2 GL.  ON-CAMERA PROOF 2026-12-14:
                                                  *   it returned 0x30A1 on the swap path, so this
                                                  *   address is eglQueryAPI, NOT eglGetError. */
#define S5_GX9_EGL_GET_CUR_CTX     0x847F99E8u   /* u32  (void)                                  */
#define S5_GX9_EGL_GET_CUR_SURF    0x847F995Eu   /* u32  (u32 readdraw)                          */
#define S5_GX9_EGL_QUERY_SURFACE   0x847F8104u   /* u32  (u32 dpy, u32 surf, u32 attr, i32 *val)  */
#define S5_GX9_EGL_BIND_API        0x847F7128u   /* u32  (u32 api)                               */
#define S5_GX9_EGL_WAIT_CLIENT     0x847F83AEu   /* u32  (void)  -- A-grade, == GX80 bytes       */

/* ---- FDL vector font (postboot1, engine located; interface NOT identical to S5) ------ */
#define S5_GX9_FDL_EXT_JUDGE       0x848016F8u   /* file-extension test (.FDL/.BDF/.DIF)         */
#define S5_GX9_FDL_MAGIC_JUDGE     0x848017B6u   /* font magic test                              */
#define S5_GX9_FDL_SLOT_INDEX      0x848018EEu   /* slot index (stride 0x44)                     */
#define S5_GX9_FDL_SLOT_FIND       0x848018FAu   /* slot lookup / load                           */
#define S5_GX9_FDL_TABLE_WALK      0x848019EAu   /* table walk (cap 0x20)                        */
#define S5_GX9_FDL_TEXT_LAYOUT     0x847FD316u   /* text layout                                  */
#define S5_GX9_FDL_TEXT_DRAW       0x847FD962u   /* text draw                                    */

/* ---- OpenVG constants Luminol uses (s5_ui_render.c:29-58) ---------------------------- */
#define S5_VG_MATRIX_MODE          0x1100u
#define S5_VG_FILL_RULE            0x1101u
#define S5_VG_IMAGE_QUALITY        0x1102u
#define S5_VG_RENDERING_QUALITY    0x1103u
#define S5_VG_BLEND_MODE           0x1104u
#define S5_VG_IMAGE_MODE           0x1105u
#define S5_VG_STROKE_LINE_WIDTH    0x1110u
#define S5_VG_STROKE_JOIN_STYLE    0x1112u
#define S5_VG_CLEAR_COLOR          0x1121u
#define S5_VG_MASKING              0x1130u
#define S5_VG_SCISSORING           0x1131u
#define S5_VG_COLOR_TRANSFORM      0x1170u
#define S5_VG_MATRIX_PATH_U2S      0x1400u
#define S5_VG_MATRIX_IMAGE_U2S     0x1401u
#define S5_VG_MATRIX_FILL_P2U      0x1402u
#define S5_VG_MATRIX_STROKE_P2U    0x1403u
#define S5_VG_NON_ZERO             0x1901u
#define S5_VG_RENDERING_BETTER     0x1202u
#define S5_VG_BLEND_SRC_OVER       0x2001u
#define S5_VG_DRAW_IMAGE_NORMAL    0x1F00u
#define S5_VG_IMAGE_QUAL_BETTER    0x0004u
#define S5_VG_STROKE_PATH          1u
#define S5_VG_FILL_PATH            2u
#define S5_VG_PAINT_TYPE           0x1A00u
#define S5_VG_PAINT_COLOR          0x1A01u
#define S5_VG_PAINT_TYPE_COLOR     0x1B00u

#define S5_EGL_OPENVG_API          0x30A1u
#define S5_EGL_WIDTH               0x3057u
#define S5_EGL_HEIGHT              0x3056u
#define S5_EGL_DRAW                0x3059u
#define S5_EGL_READ                0x305Au

/* ---- the bound entry points ---------------------------------------------------------- */
void s5_fw_vg_load_identity(void);
void s5_fw_vg_load_matrix(const u32 *m);
void s5_fw_vg_get_matrix(u32 *m);
void s5_fw_vg_setf(u32 param, u32 val_f32);
void s5_fw_vg_seti(u32 param, i32 val);
void s5_fw_vg_setfv(u32 param, i32 count, const u32 *vals);
u32  s5_fw_vg_getf(u32 param);
i32  s5_fw_vg_geti(u32 param);
void s5_fw_vg_getfv(u32 param, i32 count, u32 *vals);
void s5_fw_vg_set_param_i(u32 obj, u32 param, i32 val);
void s5_fw_vg_set_param_fv(u32 obj, u32 param, i32 count, const u32 *vals);
void s5_fw_vg_clear(i32 x, i32 y, i32 w, i32 h);
void s5_fw_vg_draw_path(u32 path, u32 modes);
u32  s5_fw_vg_create_paint(void);
void s5_fw_vg_destroy_paint(u32 paint);
void s5_fw_vg_set_paint(u32 paint, u32 modes);
u32  s5_fw_vg_get_paint(u32 mode);
void s5_fw_vg_draw_subimg_dmp(u32 img, i32 x, i32 y, i32 w, i32 h);
void s5_fw_vg_draw_path_dmp(u32 fmt, u32 dtype, u32 scale_f32, u32 bias_f32,
                            i32 num_segs, const u8 *segs, const void *coords, u32 modes);
u32  s5_fw_vg_create_std_img_dmp(u32 fmt, i32 w, i32 h, u32 bytes, const void *data, u32 qual);
u32  s5_fw_vg_get_error(void);
void s5_fw_vg_finish(void);

u32  s5_fw_egl_query_api(void);
u32  s5_fw_egl_get_current_ctx(void);
u32  s5_fw_egl_get_current_surf(u32 readdraw);
u32  s5_fw_egl_query_surface(u32 dpy, u32 surf, u32 attr, i32 *val);
u32  s5_fw_egl_bind_api(u32 api);
u32  s5_fw_egl_wait_client(void);

/* 1 when the current EGL context exists AND its API is OpenVG.
 * Luminol's three-gate pre-flight (s5_ui_render.c:1958-1976) in one call: the payload must
 * not draw unless all three hold.  Reads [ctx+8] for the API id because eglQueryAPI has no
 * strict form on GX9 (OpenVG-GX9地址表 §1). */
int  s5_gx9_vg_context_ready(void);

/* The API id of the current context (0 when there is none). */
u32  s5_gx9_egl_api_id(void);

#ifdef S5_FW_HOST
/* Host-build function types.  The stub table and the test both need them, so they live
 * here rather than in the .c: one definition, no drift. */
typedef void (*t_vg_void)(void);
typedef void (*t_vg_u32)(u32);
typedef void (*t_vg_pu32)(u32 *);
typedef void (*t_vg_cpu32)(const u32 *);
typedef void (*t_vg_u32_u32)(u32, u32);
typedef void (*t_vg_u32_i32)(u32, i32);
typedef void (*t_vg_u32_i32_cpu32)(u32, i32, const u32 *);
typedef void (*t_vg_u32_i32_pu32)(u32, i32, u32 *);
typedef void (*t_vg_u32_u32_i32)(u32, u32, i32);
typedef void (*t_vg_u32_u32_i32_cpu32)(u32, u32, i32, const u32 *);
typedef void (*t_vg_4xi32)(i32, i32, i32, i32);
typedef void (*t_vg_dmp_path)(u32, u32, u32, u32, i32, const u8 *, const void *, u32);
typedef void (*t_vg_dmp_img)(u32, i32, i32, i32, i32);
#endif

#endif /* S5_FW_API_GX9_H */
