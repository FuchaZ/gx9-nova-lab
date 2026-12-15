/* gx9_min_plugin.ld — 最小插件占位链接布局（原型）
 *
 * 插件文件 = 24 字节 GX9P 头 + 这里链接的代码。
 * loader 把整个文件读到 0x84770000；插件代码从 0x84770020 开始。
 */
ENTRY(gx9_min_plugin_entry)

SECTIONS
{
  . = 0x84770020;
  .text : { KEEP(*(.text.plugin)) *(.text*) }
  .rodata : { *(.rodata*) }
  . = ALIGN(4);
  .data : { *(.data*) }
  _end = .;

  ASSERT((gx9_min_plugin_entry & 0xFFFFFFFE) == 0x84770020,
         "gx9_min_plugin_entry 必须在 0x84770020")
  ASSERT(_end <= 0x847F0000, "插件越过 0x847F0000")

  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment*) *(.note*) }
}
