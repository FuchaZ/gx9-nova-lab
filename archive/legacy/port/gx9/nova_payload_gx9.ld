/* nova_payload_gx9.ld -- self-relocating GX9 payload layout (2026-12-15)
 *
 * LMA 0x00A13000 : where the flashed loader reads the card image and jumps (+8).
 * .boot          : VMA == LMA == 0x00A13008; copies the body to its VMA, zeroes .bss,
 *                  cleans caches and jumps to entry.  Runs before Wi-Fi starts.
 * body VMA       : 0x04759000 (navv35 O19 experiment: 0x04758000..0x047F0000 window,
 *                  96 KiB FF tail + 512 KiB plugin window; 0x04758000..0x04759000 is left
 *                  for the DIAG record/stub at 0x04758040..0x047580F8).  All hook sites
 *                  are < 16 MiB away, so relays can go; see
 *                  docs/analysis/self-relocation.md and firmware-hooks.md.
 *
 * The GXLD size word is the LMA extent (loader's dcache_clean length).  __entry_vma is
 * what boot.S jumps to; the ELF ENTRY stays `entry` for the linker/tests.
 */
ENTRY(entry)
SECTIONS {
  . = 0x00A13000;
  .hdr : { LONG(0x444c5847) LONG(__data_load + (__data_end - __data_start) - 0x00A13000) }
  .boot : { KEEP(*(.boot)) KEEP(*(.boot.*)) }
  . = ALIGN(4);
  __body_lma = .;
  . = 0x04759000;
  __body_vma = .;
  .text : AT(__body_lma) { *(.text.entry) . = ALIGN(0x800); *(.text*) *(.rodata*) *(.got) *(.got.plt) }
  .loadmark : { KEEP(*(.loadmark)) }
  . = ALIGN(4);
  __data_load = ALIGN(LOADADDR(.text) + SIZEOF(.text) + SIZEOF(.loadmark), 4);
  .data ALIGN(ADDR(.text) + SIZEOF(.text) + SIZEOF(.loadmark), 64) : AT(__data_load) { __data_start = .; *(.data*) . = ALIGN(4); __data_end = .; }
  __body_len = __data_load + (__data_end - __data_start) - __body_lma;
  . = ALIGN(4); __bss_start = .; .bss : { *(.bss*) *(COMMON) } . = ALIGN(4); __bss_end = .; _end = .;
  __entry_vma = entry;
  ASSERT(_end <= 0x047F0000, "payload exceeds the plugin window end 0x047F0000")
  ASSERT(__body_vma >= 0x04759000, "body VMA below the 0x04758000 window")
  ASSERT(__body_len > 0, "empty body")
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) *(.note*) }
}
