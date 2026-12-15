/* gx9_min.ld — 最小原生插件加载器的链接布局（原型）
 *
 * 0x84758000  .text.entry  gx9_min_entry（blob 首字节）
 * 0x84759000  .text        crc32 / cache_sync
 * 0x84770000  （插件区）    loader 运行期把 a:\GX9.PLG 读到这里
 *
 * loader 自己的代码不引用 0x84770000 之后的任何东西；插件是运行期数据。
 */
ENTRY(gx9_min_entry)

SECTIONS
{
  . = 0x84758000;
  .text.entry : { KEEP(*(.text.entry)) }

  . = ALIGN(0x40);
  .text : { *(.text*) }

  .rodata : { *(.rodata*) }

  . = ALIGN(4);
  .data : { *(.data*) }

  _end = .;

  ASSERT((gx9_min_entry & 0xFFFFFFFE) == 0x84758000,
         "gx9_min_entry 必须在 0x84758000")
  ASSERT(_end <= 0x847F0000, "loader 越过 0x847F0000")

  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment*) *(.note*) }
}
