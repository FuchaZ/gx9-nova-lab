/* nav_camset.h -- camera-setting write layer for the NOVA-GX9 menu (navv4/navv5).
 *
 * STATUS: SKELETON, not wired into navanav.c.  GX9 has no GX80-style central level-2
 * handler / G_BLOCK / page_table: the setting block is 0x03EAF000 (0x664 B) and the
 * writers are scattered setters (25 call sites / 30 records), most in the 0x2xx
 * image/record area.  Of navv4's 12 camera rows, three have a callable setter:
 *   Metering Mode   0x04016008  (new value in r1, halfword)
 *   Focus Mode      0x040265CC  (new value in r0; the b-chain ends in bx lr)
 *   Picture Quality 0x04026C78  (new value in r0; tail-calls 0x41AFE5E -> bx lr)
 * Bracketing needs the native editor (NM_C_NATIVE), the other rows are guesses or
 * unlocated.  Every field below is verified = 0: nav_cs_write() refuses to write until a
 * real-hardware single-field diff confirms offset + raw encoding.
 *
 * Contract: read the block word, range-check, (once verified) write it back and re-read.
 * The setter calls are documented in nav_camset.c, not performed here yet.
 */
#ifndef NAV_CAMSET_H
#define NAV_CAMSET_H

#define NAV_CS_OK         0
#define NAV_CS_ERR_UNSUP -1
#define NAV_CS_ERR_UNVER -2
#define NAV_CS_ERR_RANGE -3
#define NAV_CS_ERR_IO    -4

/* the live setting block (eep_ow_a + 0x0F000; out-dispatch-camset.md sections 12-30) */
#define NAV_CS_BLOCK     0x03EAF000u
#define NAV_CS_BLOCK_LEN 0x664u

int nav_cs_supported(int page, int row);
int nav_cs_read(int page, int row, int *idx);
int nav_cs_write(int page, int row, int idx);
int nav_cs_last_status(void);

#endif
