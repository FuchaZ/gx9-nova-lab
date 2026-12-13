@ keyfilter.S -- navv4: the selective key filter's ABI glue.
@
@ WHAT THIS IS
@   keyfilter.h patches the four bytes at 0x041B4F6C -- record_writer's `push.w {r4-r11,lr}` --
@   with a B.W to an 8-byte thunk in the loader slot's padding (0x03E9F0E4).  The thunk is
@       00 4b 18 47   ldr r3,[pc,#0] ; bx r3
@       <entry | 1>   kf_entry
@   so THIS file is the code that runs instead of the displaced push.
@
@ CONTRACT (it must look exactly like the displaced instruction)
@   entry:  r0 = the record pointer, r1 = the firmware's key mask, LR = record_writer's caller,
@           SP 8-byte aligned.
@   exit:   r1 = the mask record_writer should see (kf_filter's answer), the displaced
@           `push.w {r4-r11,lr}` has been replayed, and the PC continues at 0x041B4F70.
@           r0-r3/r12 are caller-saved; r4 is re-loaded by record_writer itself.
@
@ WHY THE FRAME IS 24 B: push {r0-r3,r4,lr} keeps SP 8-byte aligned across the C call
@ (AAPCS).  The frame is discarded with `add sp,#24` instead of a pop so the filtered mask can
@ be carried in r4 (callee-saved) while r0 is restored to the record pointer.
@
@ THUMB, NOT ARM: kf_filter is ordinary Thumb-2 C.

    .syntax unified
    .thumb

    .section .text.keyfilter,"ax",%progbits
    .balign 4
    .global kf_entry
    .type   kf_entry, %function
    .thumb_func
kf_entry:
    push    {r0-r3, r4, lr}         @ 24 B: [sp]=rec, [sp+4]=mask
    bl      kf_filter               @ r0=rec, r1=mask -> r0 = filtered mask
    mov     r12, r0                 @ keep the filtered mask in r12 (caller-saved, not pushed)
    ldr     r0, [sp]                @ r0 = rec again (record_writer needs it)
    mov     r1, r12                 @ r1 = the mask record_writer should see
    ldr     r4, [sp, #16]           @ RESTORE THE CALLER'S r4.  The replayed push below saves
                                    @ r4-r8, and record_writer's `pop.w {r4-r8,pc}` hands them
                                    @ back to its caller -- which is 0x041B5150, whose r4 IS the
                                    @ record pointer.  Leaving our filtered mask in r4 made it
                                    @ strd through the wrong address: crash + reboot on the
                                    @ first key tick (2026-12-11 run2).
    ldr     lr, [sp, #20]           @ RESTORE the caller's return address: `bl kf_filter`
                                    @ overwrote lr, and the replayed push would otherwise hand
                                    @ record_writer a return address inside kf_entry
    add     sp, sp, #24             @ discard the frame
    push.w  {r4-r8, lr}             @ the displaced instruction, with the CALLER's registers
    ldr     r12, Lcont
    bx      r12                     @ continue at 0x041B4F70
    .balign 4
Lcont:
    .word   0x041B4F71              @ KF_CONT | 1 (Thumb)
    .global kf_end
kf_end:

    .section .note.GNU-stack,"",%progbits
