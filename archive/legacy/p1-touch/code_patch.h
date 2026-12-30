/* code_patch.h -- navv4: the GX9 implementation of the NOVA `p_code_patch` primitive.
 *
 * Why this file exists
 * --------------------
 * plat_gx9.h lists `p_code_patch` under "NOT PORTED (left undefined on purpose)" because
 * upstream NOVA's version (repo/developer/src/fw.c:63-72) needs two assembler helpers
 * (tramp.S `nv_store32` / `nv_icache_all`) that have no GX9 counterpart yet.  Every code hook
 * in this project therefore had to inline its own copy: navanav.c does it with
 * mem_copy + p_poke8 + dcache_clean + icache_invalidate_all, osd_off.c with p_poke8 +
 * dcache_clean + icache_invalidate_all.  Those work, but they are three copies of the same
 * idea and none of them reads the site back.
 *
 * This file is that one copy, ported line by line from fw.c:63-72, with the read-back the
 * upstream version does not have (see the NEW markers below).
 *
 * ABI
 * ---
 *   void p_code_patch(u32 addr, const u8 *bytes, u32 n)
 *       exactly the plat.h signature, so any existing fw.c-style caller links unchanged.
 *   int  code_patch_verified(u32 addr, const u8 *bytes, u32 n)
 *       the same work plus a read-back; returns 0 on success, CP_E* (negative) on failure.
 *   int  code_patch_word(u32 addr, u32 word)
 *       the 4-byte aligned special case the P-1 work actually needs.
 *
 * Environment
 * -----------
 * Compiled against the real GX9 firmware entries when built for the payload
 * (port/gx9/sdk/gx9.h via plat_gx9.h):
 *   dcache_clean            0x0432688C   (ARM mode, even address)
 *   icache_invalidate_all   0x043269A0   (ARM mode, even address)
 *   irq_lock / irq_restore  0x04326468 / 0x041B1C30
 * Define CODE_PATCH_HOST to build it on the host (the tests do) -- the four environment
 * functions then come from the test file instead of the firmware.
 */

#ifndef NOVA_CODE_PATCH_H
#define NOVA_CODE_PATCH_H

#ifndef CODE_PATCH_HOST
#include "plat_gx9.h"
#endif

typedef unsigned int   cp_u32;
typedef unsigned short cp_u16;
typedef unsigned char  cp_u8;

/* How a firmware address becomes a real pointer.  On the target they are the same thing; on a
 * 64-bit host build the test supplies a mapping into its own buffer (a bare cast would truncate
 * to an invalid pointer).  Kept in the header so both the implementation and the test agree. */
#ifdef CODE_PATCH_HOST
extern void *cp_host_ptr(cp_u32 addr);
#define CP_PTR(a) cp_host_ptr((cp_u32)(a))
#else
#define CP_PTR(a) ((void *)(a))
#endif

/* status codes: 0 = ok, everything else is a distinct failure */
#define CP_OK            0
#define CP_EBADARG     (-1)   /* null pointer / n not in 1..4                            */
#define CP_EBADALIGN   (-2)   /* addr not at least halfword aligned (Thumb code is)     */
#define CP_EBADADDR    (-3)   /* addr outside the firmware RAM window                   */
#define CP_EREADBACK   (-4)   /* the bytes did not read back == what we wrote           */
#define CP_EIRQ        (-5)   /* irq_lock did not report a sane previous state          */

/* the plat.h signature (void, no read-back) */
void p_code_patch(cp_u32 addr, const cp_u8 *bytes, cp_u32 n);

/* the same work, with a read-back and a status */
int code_patch_verified(cp_u32 addr, const cp_u8 *bytes, cp_u32 n);

/* the 4-byte aligned fast path (what P-1 installs) */
int code_patch_word(cp_u32 addr, cp_u32 word);

/* diagnostics: how many patches were applied / failed, and the last status */
cp_u32 code_patch_count(void);
cp_u32 code_patch_fails(void);
int    code_patch_last(void);

#endif /* NOVA_CODE_PATCH_H */
