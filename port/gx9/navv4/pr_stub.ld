/* pr_stub.ld -- link stubp.S at its final address (0x03E9F0E4) and extract .stubp. */
ENTRY(pr_stub)
SECTIONS {
  . = 0x03E9F0E4;
  .stubp : { *(.stubp) }
  /DISCARD/ : { *(.note.GNU-stack) *(.ARM.attributes) *(.comment) }
}
