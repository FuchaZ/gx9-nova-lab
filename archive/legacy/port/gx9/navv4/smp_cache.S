    @ smp_cache.S -- Cortex-A7 SMP code-patch cache maintenance (GX9).
    @
    @ 0x043269A0 (icache_invalidate_all) only affects the calling core.  A code hook can be
    @ executed by another core, so after writing firmware code we clean each D-cache line by
    @ MVA and broadcast the I-cache/branch-predictor invalidate:
    @
    @   DCCMVAC, DSB, ICIALLUIS, ICIALLU, BPIALLIS, BPIALL, DSB, ISB
    @
    @ Sequence from the DC-GX9 v1.5 hardware report (issue #1); the MCR encodings are the
    @ ARMv7-A CP15 operations of the same names.
    @
    @ void gx9_icache_sync_smp(void *addr, unsigned bytes)
    .syntax unified
    .thumb
    .text

    .global gx9_icache_sync_smp
    .thumb_func
gx9_icache_sync_smp:
    bic     r2, r0, #31             @ first line
    add     r1, r0, r1
    add     r1, r1, #31
    bic     r1, r1, #31             @ end (exclusive, line-aligned)
    dsb     sy
1:  cmp     r2, r1
    bhs     2f
    mcr     p15, 0, r2, c7, c10, 1  @ DCCMVAC
    add     r2, r2, #32
    b       1b
2:  dsb     sy
    movs    r0, #0
    mcr     p15, 0, r0, c7, c1, 0   @ ICIALLUIS (broadcast)
    mcr     p15, 0, r0, c7, c5, 0   @ ICIALLU
    mcr     p15, 0, r0, c7, c1, 6   @ BPIALLIS (broadcast)
    mcr     p15, 0, r0, c7, c5, 6   @ BPIALL
    dsb     sy
    isb
    bx      lr
