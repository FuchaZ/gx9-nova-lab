/* boot.S -- self-relocation entry, runs at LMA 0x00A13008 before Wi-Fi starts.
 *
 * The flashed loader is untouched: it still reads the card image to 0x00A13000
 * and jumps to base+8 (GXLD + 8).  This small stub copies the body image from
 * its LMA (right after .boot) to its VMA (the runtime-safe region the linker
 * script chooses), zeroes .bss at the VMA, cleans the caches, and jumps to
 * entry at the VMA.
 *
 * It never touches a body symbol before the copy, and it only uses the LMA/VMA
 * constants the linker script provides (__body_* / __bss_* / __entry_vma), so
 * it is position-fixed: VMA == LMA == 0x00A13008 for .boot itself.
 *
 * Contracts:
 *   - loader calls base+9 (Thumb); lr = loader's return point.
 *   - the stub restores lr before the final bx, so entry() returns to the
 *     loader exactly as it did before the relocation.
 *   - SP stays 8-byte aligned (push.w {r4-r8,lr} = 24 B) for the two firmware
 *     cache calls (dcache_clean / icache_invalidate_all, ARM-mode entries).
 *
 * .bss is zeroed here AND again by entry()'s init_mem(): the second pass is
 * idempotent and keeps the entry self-check independent of this stub.
 */

    .syntax unified
    .thumb

    .section .boot,"ax",%progbits
    .balign 4
    .global _boot
    .type _boot, %function
    .thumb_func
_boot:
    push.w  {r4-r8, lr}
    mov     r7, r0                  @ save loader_status: entry(r0) must still receive it
    ldr     r0, Lsrc                @ body LMA
    ldr     r1, Ldst                @ body VMA
    ldr     r2, Llen                @ body image length (LMA bytes)
Lcopy:
    cmp     r2, #16
    blo     Lcopy4
    ldmia   r0!, {r3-r6}
    stmia   r1!, {r3-r6}
    subs    r2, #16
    b       Lcopy
Lcopy4:
    cmp     r2, #4
    blo     Lzero
    ldr     r3, [r0], #4
    str     r3, [r1], #4
    subs    r2, #4
    b       Lcopy4
Lzero:
    ldr     r0, Lbss                @ .bss VMA start
    ldr     r1, Lbsse               @ .bss VMA end
    movs    r2, #0
Lzloop:
    cmp     r0, r1
    bhs     Lcache
    str     r2, [r0], #4
    b       Lzloop
Lcache:
    ldr     r0, Ldst
    ldr     r1, Llen
    ldr     r3, Ldcache
    blx     r3                      @ dcache_clean(VMA, len)  (ARM mode, even)
    ldr     r3, Licache
    blx     r3                      @ icache_invalidate_all() (ARM mode, even)
    ldr     r3, Lentry
    orr     r3, r3, #1              @ force the Thumb bit (the linker symbol may be even)
    mov     r0, r7                  @ restore loader_status for entry(r0)
    pop.w   {r4-r8, lr}
    bx      r3                      @ entry at VMA
    .balign 4
Lsrc:   .word   __body_lma
Ldst:   .word   __body_vma
Llen:   .word   __body_len
Lbss:   .word   __bss_start
Lbsse:  .word   __bss_end
Ldcache:.word   0x0432688C          @ gx9.h dcache_clean
Licache:.word   0x043269A0          @ gx9.h icache_invalidate_all
Lentry: .word   __entry_vma
    .global _boot_end
_boot_end:
