/* nav_vg_state.c -- the complete OpenVG 1.1 state bracket, after Luminol's overlay pass.
 *
 * WHY THIS EXISTS (the P2 defect)
 *   The first rectangle probe saved 4 items (fill paint, matrix mode, blend, path matrix) and
 *   the vgClear probe 2 more.  While either probe ran, the camera stopped drawing its AF frame
 *   (touch focus too).  Luminol brackets every overlay with the full set -- 13 scalar/paint
 *   values + VG_CLEAR_COLOR + four matrices (s5_ui_render.c:1987-2010) -- and restores them in
 *   strict reverse order (:2082-2104).  The states we skipped (MASKING, SCISSORING,
 *   COLOR_TRANSFORM, IMAGE_MODE, RENDERING_QUALITY, IMAGE_QUALITY, FILL_RULE,
 *   STROKE_JOIN_STYLE, stroke width, STROKE paint, the other three matrices) are exactly the
 *   ones a firmware AF overlay can depend on.
 *
 * WHY THE STATE IS IN .bss, NOT ON THE STACK
 *   check_navv4.py:224 budgets 256 B per payload frame.  Ten ints + two paints + four clear
 *   floats + four 3x3 matrices is 208 B, so a local would blow the frame.  One live bracket
 *   at a time: the swap funnel is one display task and every caller is in hook_swap.
 *
 * TWO BUILDS (same reason as s5_fw_api_gx9.c)
 *   device (default)  the s5_fw_vg_* wrappers are the firmware calls.
 *   -DNAV_VG_STATE_HOST  the wrappers forward to the test's g_* stubs, so the order and the
 *                        arguments can be asserted on a PC.
 */
#include "../luminol/s5_fw_api_gx9.h"
#include "nav_vg_state.h"

typedef struct {
    i32 masking, scissor, ctrans, mmode, blend, imode, rqual, iqual, frule, join;
    u32 lw;
    u32 pfill, pstrk;
    u32 clear[4];
    u32 mat_path[9], mat_img[9], mat_fpaint[9], mat_spaint[9];
    u32 live;
} vg_state_t;

static vg_state_t vgs;

void nav_vg_state_save(void)
{
    if (vgs.live) return;
    vgs.masking = (i32)s5_fw_vg_geti(S5_VG_MASKING);
    vgs.scissor = (i32)s5_fw_vg_geti(S5_VG_SCISSORING);
    vgs.ctrans  = (i32)s5_fw_vg_geti(S5_VG_COLOR_TRANSFORM);
    vgs.mmode   = (i32)s5_fw_vg_geti(S5_VG_MATRIX_MODE);
    vgs.blend   = (i32)s5_fw_vg_geti(S5_VG_BLEND_MODE);
    vgs.imode   = (i32)s5_fw_vg_geti(S5_VG_IMAGE_MODE);
    vgs.rqual   = (i32)s5_fw_vg_geti(S5_VG_RENDERING_QUALITY);
    vgs.iqual   = (i32)s5_fw_vg_geti(S5_VG_IMAGE_QUALITY);
    vgs.frule   = (i32)s5_fw_vg_geti(S5_VG_FILL_RULE);
    vgs.join    = (i32)s5_fw_vg_geti(S5_VG_STROKE_JOIN_STYLE);
    vgs.lw      = s5_fw_vg_getf(S5_VG_STROKE_LINE_WIDTH);
    vgs.pfill   = s5_fw_vg_get_paint((u32)S5_VG_FILL_PATH);
    vgs.pstrk   = s5_fw_vg_get_paint((u32)S5_VG_STROKE_PATH);
    s5_fw_vg_getfv(S5_VG_CLEAR_COLOR, 4, vgs.clear);

    /* Luminol's matrix capture order: seti(MATRIX_MODE) -> get_matrix -> load_identity. */
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_PATH_U2S);
    s5_fw_vg_get_matrix(vgs.mat_path);
    s5_fw_vg_load_identity();
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_IMAGE_U2S);
    s5_fw_vg_get_matrix(vgs.mat_img);
    s5_fw_vg_load_identity();
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_FILL_P2U);
    s5_fw_vg_get_matrix(vgs.mat_fpaint);
    s5_fw_vg_load_identity();
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_STROKE_P2U);
    s5_fw_vg_get_matrix(vgs.mat_spaint);
    s5_fw_vg_load_identity();

    /* The drawing state is OURS from here to the restore; Luminol sets the same nine. */
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_PATH_U2S);
    s5_fw_vg_seti(S5_VG_MASKING, 0);
    s5_fw_vg_seti(S5_VG_SCISSORING, 0);
    s5_fw_vg_seti(S5_VG_COLOR_TRANSFORM, 0);
    s5_fw_vg_seti(S5_VG_BLEND_MODE, (i32)S5_VG_BLEND_SRC_OVER);
    s5_fw_vg_seti(S5_VG_IMAGE_MODE, (i32)S5_VG_DRAW_IMAGE_NORMAL);
    s5_fw_vg_seti(S5_VG_RENDERING_QUALITY, (i32)S5_VG_RENDERING_BETTER);
    s5_fw_vg_seti(S5_VG_IMAGE_QUALITY, (i32)S5_VG_IMAGE_QUAL_BETTER);
    s5_fw_vg_seti(S5_VG_FILL_RULE, (i32)S5_VG_NON_ZERO);
    vgs.live = 1u;
}

void nav_vg_state_restore(void)
{
    if (!vgs.live) return;
    vgs.live = 0u;

    s5_fw_vg_setfv(S5_VG_CLEAR_COLOR, 4, vgs.clear);
    if (vgs.pfill) s5_fw_vg_set_paint(vgs.pfill, (u32)S5_VG_FILL_PATH);
    if (vgs.pstrk) s5_fw_vg_set_paint(vgs.pstrk, (u32)S5_VG_STROKE_PATH);
    s5_fw_vg_setf(S5_VG_STROKE_LINE_WIDTH, vgs.lw);
    s5_fw_vg_seti(S5_VG_STROKE_JOIN_STYLE, vgs.join);
    s5_fw_vg_seti(S5_VG_FILL_RULE, vgs.frule);
    s5_fw_vg_seti(S5_VG_IMAGE_QUALITY, vgs.iqual);
    s5_fw_vg_seti(S5_VG_RENDERING_QUALITY, vgs.rqual);
    s5_fw_vg_seti(S5_VG_IMAGE_MODE, vgs.imode);
    s5_fw_vg_seti(S5_VG_BLEND_MODE, vgs.blend);
    s5_fw_vg_seti(S5_VG_COLOR_TRANSFORM, vgs.ctrans);
    s5_fw_vg_seti(S5_VG_SCISSORING, vgs.scissor);
    s5_fw_vg_seti(S5_VG_MASKING, vgs.masking);

    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_STROKE_P2U);
    s5_fw_vg_load_matrix(vgs.mat_spaint);
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_FILL_P2U);
    s5_fw_vg_load_matrix(vgs.mat_fpaint);
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_IMAGE_U2S);
    s5_fw_vg_load_matrix(vgs.mat_img);
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, (i32)S5_VG_MATRIX_PATH_U2S);
    s5_fw_vg_load_matrix(vgs.mat_path);
    s5_fw_vg_seti(S5_VG_MATRIX_MODE, vgs.mmode);
}
