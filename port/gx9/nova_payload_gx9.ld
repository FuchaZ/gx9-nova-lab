/* nova_payload_gx9.ld -- reconstructed GX9 payload layout (the public repo never shipped it).
 * Base 0x00A13000 = PAYLOAD_BASE in port/gx9/navv4/check_navv4.py; the GXLD header's second word
 * is the LMA extent of the loaded image ("size word == LMA extent of the loaded image").
 * .data's VMA sits after the file image while its LMA (AT) stays inside it, so entry() can copy
 * __data_load -> __data_start (navanav.c entry).
 */
ENTRY(entry)
SECTIONS {
  . = 0x00A13000;
  .hdr : { LONG(0x444c5847) LONG(__data_load + (__data_end - __data_start) - 0x00A13000) }
  .text : { *(.text.entry) . = ALIGN(0x800); *(.text*) *(.rodata*) }
  .loadmark : { KEEP(*(.loadmark)) }
  . = ALIGN(4); __data_load = .;
  .data ALIGN(__data_load + SIZEOF(.data), 64) : AT(__data_load) { __data_start = .; *(.data*) . = ALIGN(4); __data_end = .; }
  . = ALIGN(4); __bss_start = .; .bss : { *(.bss*) *(COMMON) } . = ALIGN(4); __bss_end = .; _end = .;
  ASSERT(_end <= 0x00B33000, "payload exceeds the memplan slot end 0xB33000")
  ASSERT(_end < 0x00C40000, "payload overlaps the hole end 0xC40000")
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) *(.note*) }
}
