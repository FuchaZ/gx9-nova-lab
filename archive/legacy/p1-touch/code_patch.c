/* code_patch.c -- navv4: the GX9 implementation of NOVA's `p_code_patch`.
 *
 * Line-by-line correspondence to repo/developer/src/fw.c:63-72:
 *
 *   fw.c:63  void p_code_patch(u32 addr, const u8 *b, u32 n)
 *   fw.c:65      nj_note(addr, b, n, 1);              journal first  -> NOT PORTED (no unhook.c), see NEW-1
 *   fw.c:66      u32 irq = irq_lock();                               -> irq_lock 0x04326468
 *   fw.c:67      if (n==4 && !(addr&3)) nv_store32(...)              -> one volatile u32 store (see NEW-2)
 *   fw.c:68      else if (n==4 && !(addr&1)) { two halfwords }       -> identical
 *   fw.c:69      else for (i) byte store                              -> identical
 *   fw.c:70      irq_restore(irq);                                   -> irq_restore 0x041B1C30
 *   fw.c:71      dcache_clean((void*)(addr & ~0x3fu), 0x80);
 *                nv_icache_all();                                   -> dcache_clean 0x0432688C +
 *                                                                      icache_invalidate_all 0x043269A0
 *   NEW-3        read back and report                                (upstream has no read-back)
 *
 * The three NEW items, stated rather than hidden:
 *
 *   NEW-1  JOURNAL NOT PORTED.  fw.c:65 calls nj_note() so a warm restart can replay the original
 *          bytes.  That lives in repo/developer/src/unhook.c, which navv4 has no port of, so there
 *          is nothing to call.  `p_code_patch` therefore applies the patch and relies on the
 *          caller to keep the original bytes (every navv4 site already does: navanav keeps
 *          st.orig / FUNNEL's 4 bytes, osd_off keeps ORIG[4]).  If unhook.c is ever ported, the
 *          hook goes exactly where the marker sits.
 *
 *   NEW-2  nv_store32 IS NOT NEEDED.  tramp.S `nv_store32` is literally
 *              str r1, [r0]
 *              bx  lr
 *          i.e. one unaligned-capable 32-bit store.  A `*(volatile u32 *)addr = w` compiles to the
 *          same single store, so the payload needs no assembler helper for it.  (tramp.S was
 *          listed as 4 REFUSE in plat_gx9.h for the *other* halves -- nv_icache_all is NEW-3.)
 *
 *   NEW-3  ICACHE IS PER-CORE ON GX9.  Upstream fw.c:60-62 says the firmware's own flush
 *          (GX80 0x434250 -> GX9 0x043269A0) only covers the calling core, which is exactly why
 *          upstream wrote its own all-core `nv_icache_all` (tramp.S: `mcr p15,0,r0,c7,c1,0` =
 *          ICIALLUIS).  GX9 has no such entry mapped, and the image contains ZERO c7,c1 ops
 *          (verified by scanning every 4-aligned word), while GX9's OWN loader stub at
 *          0x03E9F000 does its code load with dcache_clean + 0x043269A0, i.e. per-core only.
 *
 *          So this file offers both, with the per-core one as the default (matching what the
 *          firmware itself does) and the all-core one behind CODE_PATCH_ALL_CORE_ICACHE for a
 *          machine test.  See the report for why this is the one thing that needs hardware.
 *
 * The irq_lock finding (worth knowing when reading this): GX9's irq_lock is NOT just "disable
 * interrupts".  0x04326468 reads MPIDR (mrc p15,0,r2,c0,c0,5), takes (core & 3), and then spins
 * on a global word with ldrex/strex before returning the caller's APSR in r0.  So the critical
 * section is mutually exclusive ACROSS CORES, which is stronger than upstream's per-core
 * irq_lock -- but it says nothing about the other cores' instruction caches, hence NEW-3.
 */

#include "code_patch.h"

/* ---- the firmware environment (host build supplies these) --------------------- */
#ifdef CODE_PATCH_HOST
/* declared and defined by the test file */
extern void cp_dcache_clean(void *addr, cp_u32 len);
extern void cp_icache_all(void);
extern cp_u32 cp_irq_lock(void);
extern void cp_irq_restore(cp_u32 st);
#else
#define cp_dcache_clean dcache_clean
#define cp_icache_all   icache_invalidate_all
#define cp_irq_lock     irq_lock
#define cp_irq_restore  irq_restore
#endif

/* All-core ICIALLUIS / BPIALLIS.  NEW-3: no GX9 entry is mapped for this, so it is written
 * here.  Off by default: the firmware's own code-load path (0x03E9F000) does not use it, and
 * GX9's image contains no c7,c1 operation at all.  Enable only after a machine test shows the
 * per-core flush is insufficient. */
#ifndef CODE_PATCH_ALL_CORE_ICACHE
#define CODE_PATCH_ALL_CORE_ICACHE 0
#endif

static cp_u32 cp_applied, cp_failed;
static int cp_last;

cp_u32 code_patch_count(void) { return cp_applied; }
cp_u32 code_patch_fails(void) { return cp_failed; }
int    code_patch_last(void)  { return cp_last; }

#if CODE_PATCH_ALL_CORE_ICACHE && !defined(CODE_PATCH_HOST)
/* ICIALLUIS + BPIALLIS: inner-shareable, all cores.  Guarded by the switch above so the default
 * build has no inline asm at all. */
static void cp_icache_every_core(void)
{
    cp_u32 z = 0;
    __asm__ volatile(
        "mcr p15, 0, %0, c7, c1, 0\n\t"   /* ICIALLUIS */
        "mcr p15, 0, %0, c7, c1, 6\n\t"   /* BPIALLIS  */
        "dsb\n\t"
        "isb\n\t"
        : : "r"(z) : "memory");
}
#define cp_icache_all_effective cp_icache_every_core
#else
#define cp_icache_all_effective cp_icache_all
#endif

/* ---- the primitive ---------------------------------------------------------- */
/* Reasons a write is refused before anything is touched.  Kept narrow on purpose: the caller
 * owns the "is this site still the firmware I analysed" question (navanav / osd_off both check
 * their own 4 bytes first). */
static int cp_precheck(cp_u32 addr, const cp_u8 *b, cp_u32 n)
{
    if (!b || n == 0u || n > 4u) return CP_EBADARG;
    /* fw.c:67/68 only take the aligned paths when n==4; fw.c:69's byte loop accepts ANY address.
     * So alignment is only required for the 4-byte forms -- demanding it for n<4 would refuse
     * patches upstream happily performs. */
    if (n == 4u && (addr & 1u) != 0u) return CP_EBADALIGN;
    /* the window every GX9 code site lives in: program (0x03E80000..0x047F0000) and postboot1
     * (0x047F0000..).  Same idea as fw.c:57's 0x01000000..0x08000000 guard. */
    if (addr < 0x01000000u || addr >= 0x08000000u) return CP_EBADADDR;
    return CP_OK;
}

int code_patch_verified(cp_u32 addr, const cp_u8 *bytes, cp_u32 n)
{
    cp_u32 irq;
    cp_u32 i;
    int rc = cp_precheck(addr, bytes, n);
    if (rc != CP_OK) { cp_last = rc; cp_failed++; return rc; }

    /* fw.c:65 nj_note(addr, b, n, 1)  <-- NEW-1: no unhook.c in navv4, caller keeps the original */

    irq = cp_irq_lock();                           /* fw.c:66 */
    if (n == 4u && (addr & 3u) == 0u) {
        /* fw.c:67 -- one 32-bit store (the nv_store32 equivalent, NEW-2) */
        *(volatile cp_u32 *)CP_PTR(addr) = (cp_u32)bytes[0] | ((cp_u32)bytes[1] << 8)
                                 | ((cp_u32)bytes[2] << 16) | ((cp_u32)bytes[3] << 24);
    } else if (n == 4u && (addr & 1u) == 0u) {
        /* fw.c:68 -- two halfword stores, high first; no unaligned access is ever emitted */
        ((volatile cp_u16 *)CP_PTR(addr))[1] = (cp_u16)((cp_u16)bytes[2] | ((cp_u16)bytes[3] << 8));
        ((volatile cp_u16 *)CP_PTR(addr))[0] = (cp_u16)((cp_u16)bytes[0] | ((cp_u16)bytes[1] << 8));
    } else {
        /* fw.c:69 -- byte stores */
        for (i = 0; i < n; i++) ((volatile cp_u8 *)CP_PTR(addr))[i] = bytes[i];
    }
    cp_irq_restore(irq);                           /* fw.c:70 */

    /* fw.c:71 -- clean the 64-byte line(s) covering the patch, then drop the instruction cache.
     * 0x80 from a 64-byte-aligned base covers any 4-byte patch inside one or two lines. */
    cp_dcache_clean(CP_PTR(addr & ~0x3fu), 0x80u);
    cp_icache_all_effective();

    /* NEW-3: read back.  Upstream does not do this; without it a patch into a read-only or
     * wrong page reports success and the hook silently never fires. */
    for (i = 0; i < n; i++) {
        if (*(volatile cp_u8 *)CP_PTR(addr + i) != bytes[i]) {
            cp_last = CP_EREADBACK;
            cp_failed++;
            return CP_EREADBACK;
        }
    }

    cp_applied++;
    cp_last = CP_OK;
    return CP_OK;
}

int code_patch_word(cp_u32 addr, cp_u32 word)
{
    cp_u8 b[4];
    b[0] = (cp_u8)word;
    b[1] = (cp_u8)(word >> 8);
    b[2] = (cp_u8)(word >> 16);
    b[3] = (cp_u8)(word >> 24);
    return code_patch_verified(addr, b, 4u);
}

void p_code_patch(cp_u32 addr, const cp_u8 *bytes, cp_u32 n)
{
    (void)code_patch_verified(addr, bytes, n);     /* plat.h signature: void, status via diag */
}
