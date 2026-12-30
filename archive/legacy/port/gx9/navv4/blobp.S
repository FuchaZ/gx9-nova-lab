@ blobp.S -- embed the present trampoline (stubp.bin) into navv4's read-only data.
@
@ Why this file exists instead of a second section in blob.S: check_navv4.py requires
@ navv4/blob.S to be byte-identical to port/gx9/hookdraw/blob.S (that tree owns the swap
@ stub), and hookdraw has no out/stubp.bin.  A navv4-only blob file keeps the shared
@ blob.S untouched while the FHOOK trampoline still travels inside the payload.

    .section .rodata.stubp,"a",%progbits
    .balign 4
    .global stub_p_blob
stub_p_blob:
    .incbin "out/stubp.bin"
    .global stub_p_blob_end
stub_p_blob_end:

    .section .note.GNU-stack,"",%progbits
