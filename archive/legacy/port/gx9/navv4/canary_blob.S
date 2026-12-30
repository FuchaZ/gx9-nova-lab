@ canary_blob.S -- embed canary_stub.S's bytes into the payload's read-only data.
@ The blob is produced by
@   llvm-objcopy -O binary --only-section=.canary_stub out/canary_stub.o out/canary_stub.bin
@ (no relocations: every address is a literal inside the blob, see canary_stub.S).

    .section .rodata.canary,"a",%progbits
    .balign 4
    .global canary_blob
canary_blob:
    .incbin "out/canary_stub.bin"
    .global canary_blob_end
canary_blob_end:

    .section .note.GNU-stack,"",%progbits
