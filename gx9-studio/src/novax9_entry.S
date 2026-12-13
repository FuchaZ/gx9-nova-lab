/* NOVAX9-Port 12-byte GXLD header + Thumb-2 entry trampoline at +0x0C (0x0475800c)
 * Matches hoangphi01/novax9 flashed loader contract byte-for-byte:
 *   +0x00: "GXLD" (0x444c5847)
 *   +0x04: u32 file_size (__image_end - __image_start)
 *   +0x08: u32 entry_offset (0x0000000d = +0x0C | Thumb)
 *   +0x0C: gx9_novax9_entry -> branches to C gx9_sd_entry()
 */
    .syntax unified
    .thumb

    .section .gxld_hdr, "a"
    .align 2
    .global gx9_gxld_header
gx9_gxld_header:
    .word 0x444c5847                        @ "GXLD" magic
    .word __image_size                      @ exact .bin file size
    .word 0x0000000d                        @ entry offset = +0x0C | 1 (Thumb)

    .section .text.sd_entry, "ax"
    .align 2
    .global gx9_novax9_entry
    .thumb_func
gx9_novax9_entry:
    b.w gx9_sd_entry
