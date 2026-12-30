@ stubt.S -- P-1 near trampoline for the GX9 TOUCH site.
@
@ Upstream counterpart: repo/developer/src/tramp.S:51-58 `touch_tramp` and
@ fw.c:314-324 `p_touch_enable()`.  The SHAPE is upstream's; what is NEW is the
@ placement (a near slot, because the GX9 payload is ~55 MiB away -> B.W out of
@ range) and the byte layout (measured, not assumed).
@
@ Site  0x03F79462  "bl 0x041F8DB4"   original bytes 7f f2 a7 fc (= 0xFCA7F27F)
@       r0 = 0x061F7AD4 (22-byte touch record), r1 = 1
@       after the site only r0 is consumed (`cbz r0` at 0x03F79466); r3 is
@       reloaded at 0x03F7946E; r4 (set at 0x03F79402) must survive.
@
@ Slot  STUB_SLOT = 0x03E9F098, 104 B, verified all-0xFF in 03_program.bin:
@       +0x00..+0x2F  (48 B)  NOVAHOLD swap trampoline       (navanav install)
@       +0x30..+0x4B  (28 B)  OSDOFF visibility trampoline   (osd_off install)
@       +0x4C..+0x63  (28 B)  0xFF                           <-- THIS FILE
@       => free address 0x03E9F0E4, and 0x03E9F0E4 + 28 = 0x03E9F100.
@
@ Measured bytes (llvm-mingw 23.1.6, linked at 0x03E9F0E4, then unicorn-tested):
@   +0x00  B500        push {lr}
@   +0x02  F359 FE65   bl 0x041F8DB4        offset -893826 (872 KiB) << 16 MiB
@   +0x06  4B01        ldr r3,[pc,#4]       base Align(0x03E9F0EA+4,4)=0x03E9F0EC, +4 = 0x03E9F0F0
@   +0x08  4798        blx r3
@   +0x0A  BD00        pop {pc}
@   +0x0C  <literal>   ksw_touch_after | 1  (filled at install; upstream fills its own literal too)
@ Total 16 B of the 28 B free (12 B stay 0xFF).
@
@ ASSEMBLER TRAP (cost me one wrong draft -- documented so nobody repeats it):
@ with `.syntax unified` GNU as treats `.align n` as 2^n, and `ldr r3,[pc,#0]`
@ resolved to the `blx` halfword itself.  The literal must be addressed with an
@ explicit `#4` offset (or a named label), never `#0`.

    .syntax unified
    .thumb
    .section .stubt,"ax",%progbits
    .balign 4
    .global ksw_touch_stub
    .type ksw_touch_stub, %function
    .thumb_func
ksw_touch_stub:
    push    {lr}                       @ +0x00  2 B
    bl      touch_scan_fw              @ +0x02  4 B  (B.W; in range)
    ldr     r3, [pc, #4]               @ +0x06  2 B  -> +0x0C
    blx     r3                         @ +0x08  2 B
    pop     {pc}                       @ +0x0A  2 B
    .balign 4
Ltouch_after:
    .word   0                          @ +0x0C  4 B  <- ksw_touch_after|1 at install
    .size ksw_touch_stub, . - ksw_touch_stub

@ The real touch_scan, supplied by the link script in the payload build:
@   touch_scan_fw = 0x041F8DB5   (|1: Thumb)
@ For the offline byte test this symbol is passed with --defsym.

    .section .note.GNU-stack,"",%progbits
