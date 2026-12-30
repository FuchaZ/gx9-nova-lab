@ stubp.S -- the present-before trampoline, copied to 0x03E9F0E4 at run time.
@
@ Why this exists
@   Luminol draws its HUD inside eglSwapBuffers (before the native present).  On the GX9 the
@   swap funnel (0x0480A442) is too late: the firmware repaints the front buffer after it, which
@   is the flicker (index-flips=0, gpxnf0=0).  The two present call sites -- 0x047F3314 and
@   0x047F3454, both `bl 0x047F420A` -- are the window the firmware itself uses for VG
@   (0x047F344C draws VG immediately before the second one).  This stub redirects both to a C
@   hook and then tail-jumps the original present.
@
@ Layout (20 B, 8 B left in the 28 B free tail of the loader slot):
@   +0x00  2  push {r0-r3,lr}       save the present arguments and the return address
@   +0x02  2  ldr  r12, Lhook       -> +0x10 (hook | 1, written by fhook_install)
@   +0x04  2  blx  r12
@   +0x06  2  pop  {r0-r3,lr}       restore lr = site+4 (the original BL's return address)
@   +0x08  4  b.w  0x047F420A       tail-jump the original present (lr untouched)
@   +0x0C  2  pad
@   +0x0E  2  pad
@   +0x10  4  .word 0
@
@ The B.W at +0x08 is written as bytes for the FINAL address (0x03E9F0EC -> 0x047F420A);
@ the assembler cannot know the link address.  check_navv4.py re-decodes it.
@
@ SP stays 8-byte aligned: push {r0-r3,lr} is one 16-bit instruction (16 B frame).

    .syntax unified
    .thumb

    .section .stubp,"ax",%progbits
    .balign 4
    .global pr_stub
    .type pr_stub, %function
    .thumb_func
pr_stub:
    @ 28 B exactly (the whole free tail of the loader slot).  push.w/pop.w are 32-bit because
    @ the 16-bit POP cannot restore lr (its bit8 selects pc, not lr).
    push.w  {r0-r3,lr}              @ +0x00
    ldr.w   r12, Lhook              @ +0x04 -> +0x18
    blx     r12                     @ +0x08
    pop.w   {r0-r3,lr}              @ +0x0A
    @ +0x0E: b.w 0x047F420A (final address 0x03E9F0F2)
    .hword  0xF155
    .hword  0x988A
    .hword  0x0000                  @ +0x12 pad
    .hword  0x0000                  @ +0x14 pad
    .hword  0x0000                  @ +0x16 pad
    .balign 4
Lhook:
    .word   0                       @ +0x18  <- fhook_install writes present_hook|1
    .size pr_stub, . - pr_stub

    .section .note.GNU-stack,"",%progbits
