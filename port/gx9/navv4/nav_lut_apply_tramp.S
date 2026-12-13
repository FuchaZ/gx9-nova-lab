    @ nav_lut_apply_tramp.S -- replaces the first 4 bytes of 0x8403E990.
    @
    @ Original entry:
    @   0x8403E990  10 b5   push {r4, lr}
    @   0x8403E992  88 b0   sub  sp, #0x20
    @   0x8403E994  04 46   mov  r4, r0
    @   0x8403E996  00 68   ldr  r0, [r0]
    @
    @ The entry hook is a b.w to a relay (0x84758010), which branches here.
    @ We replay the prologue, pass (section, original LR) to the C counter, restore
    @ r0 from r4, and resume at 0x8403E996.  The original epilogue (add sp,#0x20;
    @ pop {r4, pc}) then returns to the caller using the LR we saved.
    @
    @ The resume address must have bit0 set: bx to an even address switches to ARM.
    @ The stub is ~56 MB from the firmware, so it cannot b.w back directly; use a
    @ literal + bx, like nav_lut_lookup_tramp.S does.
    .syntax unified
    .thumb
    .text

    .global nav_lut_apply_hook
    .thumb_func
nav_lut_apply_hook:
    push    {r4, lr}
    sub     sp, #0x20
    mov     r4, r0
    mov     r1, lr
    bl      nav_lut_apply_probe
    mov     r0, r4
    ldr     r12, apply_resume
    bx      r12

    .align  2
apply_resume:
    .word   0x8403E997
