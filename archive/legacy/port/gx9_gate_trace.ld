/* gx9_gate_trace.ld — 五值 trace blob 的链接布局（RAM-only 原型）
 *
 * 0x84770000  .text.entry  gx9_trace_entry（blob 首字节）
 * 0x84771000  日志区       10 × u32（代码不能越过这里）
 *
 * 为什么不是 0x84758000：stage1 已在那里放了 `bx lr` 桩（70 47），不能覆盖。
 */
ENTRY(gx9_trace_entry)

SECTIONS
{
  . = 0x84770000;
  .text.entry : { KEEP(*(.text.entry)) }

  . = ALIGN(0x40);
  .text : { *(.text*) }
  .rodata : { *(.rodata*) }
  . = ALIGN(4);
  .data : { *(.data*) }
  _end = .;

  ASSERT((gx9_trace_entry & 0xFFFFFFFE) == 0x84770000,
         "gx9_trace_entry 必须在 0x84770000")
  ASSERT(_end <= 0x84771000, "trace blob 不能碰到 0x84771000 日志区")

  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment*) *(.note*) }
}
