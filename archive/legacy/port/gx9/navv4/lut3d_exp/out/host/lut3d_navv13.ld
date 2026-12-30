
SECTIONS {
  . = 0x00010000;
  .text : { *(.text*) }
  . = 0x00020000;
  .rodata : { *(.rodata*) }
  . = 0x00030000;
  .data : { *(.data*) }
}
