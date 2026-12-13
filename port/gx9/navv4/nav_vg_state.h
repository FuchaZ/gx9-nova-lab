/* nav_vg_state.h -- the complete OpenVG 1.1 state bracket (save / restore).
 *
 * Split out of navanav.c so the host test can call it against the s5_fw_api_gx9 host stubs
 * and assert the exact save/restore order, without a camera and without the payload's other
 * dependencies.  The device build is the same code, linked into every navv4 image.
 *
 * WHO USES IT
 *   the GAPIPROBE rectangle / vgClear probes in navanav.c, around every VG draw.  The bracket
 *   is what keeps the firmware's own AF frame alive (P2): the old probes saved 4-6 items,
 *   Luminol saves 13 scalar/paint values + CLEAR_COLOR + four matrices (s5_ui_render.c:1987).
 */
#ifndef NAV_VG_STATE_H
#define NAV_VG_STATE_H

/* Save every state the firmware may rely on and put the context into a known drawing state
 * (identity matrices, MASKING/SCISSORING off, SRC_OVER, NON_ZERO fill).  A nested save while
 * one is live is a no-op; the outermost restore owns the context. */
void nav_vg_state_save(void);

/* Restore in strict reverse order, exactly Luminol s5_ui_render.c:2082-2104.  A restore
 * without a live save is a no-op. */
void nav_vg_state_restore(void);

#endif /* NAV_VG_STATE_H */
