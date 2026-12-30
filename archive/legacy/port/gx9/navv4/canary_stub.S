@ canary_stub.S -- O18 canary probe: the tail half of canary.c (read canary.h first).
@
@ WHERE IT RUNS
@   0x04758040, in the FF tail that the O18 flights proved stable after Wi-Fi starts.  entry()
@   copies this blob there while Wi-Fi is still down and redirects the firmware key-scan call
@   site 0x041B5C12 (bl 0x041B58A6) to it.  The scan itself is called first, so the camera's key
@   behaviour is unchanged -- we are an observer.
@
@ WHAT IT READS
@   Four words of the payload image: 0x00A13000 (GXLD header), 0x00A13008 (entry()'s first
@   word), 0x00A20000 and 0x00A40000 (.text).  They are recorded to 0x047580C0 and compared
@   with the base entry() took before Wi-Fi.  state=1 is stored BEFORE the loads and state=0
@   after them: a fault during the loads leaves state=1 behind, which the next boot reports.
@
@ POSITION INDEPENDENT
@   Every absolute value is a literal inside the blob (ldr rX, Lxx, PC-relative).  The blob is
@   copied verbatim; no relocation, no relocation table, no symbol.
@
@ CONTRACT
@   r0 = ks in, key_scan's return value out; r4-r6/lr preserved.  The record layout is the one
@   canary.h declares (magic/calls/base[4]/cur[4]/chg/state at +0x00/+0x04/+0x08/+0x18/+0x30/
@   +0x34).  SP stays 8-byte aligned: push {r4-r6,lr} is 16 B.

    .syntax unified
    .thumb

    .section .canary_stub,"ax",%progbits
    .balign 4
    .global canary_stub
canary_stub:
    push    {r4-r6, lr}             @ +0x00  16 B frame; SP stays 8-aligned
    ldr.w   r12, Lscan              @ +0x02  key_scan | 1 (stock firmware scan)
    blx     r12                     @ +0x06
    mov     r4, r0                  @ +0x08  save the stock result
    ldr     r5, Lrec                @ +0x0A  record area (0x047580C0)
    ldr     r0, [r5, #4]            @ +0x0C  calls++
    adds    r0, #1
    str     r0, [r5, #4]
    movs    r0, #1                  @ +0x12  state=1: the next four loads may fault
    str     r0, [r5, #0x34]
    ldr     r0, Lc0                 @ +0x16  read the four canary words
    ldr     r1, [r0]
    str     r1, [r5, #0x18]
    ldr     r0, Lc1
    ldr     r1, [r0]
    str     r1, [r5, #0x1C]
    ldr     r0, Lc2
    ldr     r1, [r0]
    str     r1, [r5, #0x20]
    ldr     r0, Lc3
    ldr     r1, [r0]
    str     r1, [r5, #0x24]
    movs    r0, #0                  @ state=0: all four loads returned
    str     r0, [r5, #0x34]
    ldr     r0, [r5, #0x18]         @ cur[0] ^ base[0]
    ldr     r1, [r5, #0x08]
    eors    r0, r0, r1
    ldr     r1, [r5, #0x1C]         @ | cur[1] ^ base[1]
    ldr     r2, [r5, #0x0C]
    eors    r1, r1, r2
    orrs    r0, r0, r1
    ldr     r1, [r5, #0x20]         @ | cur[2] ^ base[2]
    ldr     r2, [r5, #0x10]
    eors    r1, r1, r2
    orrs    r0, r0, r1
    ldr     r1, [r5, #0x24]         @ | cur[3] ^ base[3]
    ldr     r2, [r5, #0x14]
    eors    r1, r1, r2
    orrs    r0, r0, r1
    beq     Ldone                   @ 0 = every word still equals the base
    ldr     r0, [r5, #0x30]         @ chg++
    adds    r0, #1
    str     r0, [r5, #0x30]
Ldone:
    mov     r0, r4
    pop     {r4-r6, pc}
    .balign 4
Lscan:  .word   0x041B58A7          @ key_scan | 1
Lrec:   .word   0x047580C0          @ the record canary.h declares
Lc0:    .word   0x00A13000          @ GXLD header word
Lc1:    .word   0x00A13008          @ entry() first word
Lc2:    .word   0x00A20000          @ .text middle
Lc3:    .word   0x00A40000          @ .text tail
    .global canary_stub_end
canary_stub_end:
