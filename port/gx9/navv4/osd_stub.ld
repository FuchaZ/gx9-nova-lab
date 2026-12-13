/* osd_stub.ld -- link stubv.S at its final address (0x03E9F0C8) and extract .stubv. */
ENTRY(op_stub)
SECTIONS {
  . = 0x03E9F0C8;
  .stubv : { *(.stubv) }
  /DISCARD/ : { *(.note.GNU-stack) *(.ARM.attributes) *(.comment) }
}
