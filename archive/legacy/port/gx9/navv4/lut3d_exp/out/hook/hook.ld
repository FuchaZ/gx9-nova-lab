
SECTIONS {
  . = 0x00A13000;
  .text : { *(.text*) }
  . = 0x00B00000;
  .rodata : { *(.rodata*) }
  . = 0x00B10000;
  .data : { *(.data*) }
  . = 0x00B20000;
  .bss : { *(.bss*) *(COMMON) }
}
