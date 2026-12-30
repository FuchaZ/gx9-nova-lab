/* gx9_swapprobe.ld — 显示冻结范围探针的链接布局（RAM-only）
 *
 * 0x84760000  .text.entry  gx9_swapprobe_entry（blob 首字节）
 * ..0x84762000             .text / .rodata / .data（代码与常量，随 blob 一起写）
 * 0x84762000  日志区       24 × u32（.data 不能越过这里）
 * 0x84762100  状态区       .bss（NOBITS，不在 blob 里；入口自己清零）
 * 0x847621C0  ctx 槽位     入口第一条 asm 把 r4 存这里（必须在 .bss 之外）
 *
 * 为什么基址是 0x84760000：
 *   0x84758000..0x847F0000 是实测逐 KiB 全 FF 的 608 KiB 洞，且 64 KiB 对齐。
 *   stage1 的 blob 在 0x84758000..0x8475AB51（11,089 B），本探针从 0x84760000 起，
 *   两者不重叠，中间还留了 0x8475AB52..0x8475FFFF 的余量。
 *
 * 为什么不用 0x84770000：那是固件 loader 的插件预留区（a:\GX9.PLG 读到这里，
 *   见 out/analysis-native-loader.md），会被插件加载覆盖。
 *
 * 为什么不用 0x83E81000：虽然也全 FF，但不是 64 KiB 对齐，按块擦除会连带抹掉
 *   0x83E80000..0x83E80FFF（program 的真实启动代码）。
 */
ENTRY(gx9_swapprobe_entry)

SECTIONS
{
  . = 0x84760000;
  .text.entry : { KEEP(*(.text.entry)) }

  . = ALIGN(0x40);
  .text   : { *(.text*) }
  .rodata : { *(.rodata*) }
  . = ALIGN(4);
  .data   : { *(.data*) }

  /* .data 之后、日志区之前 —— 这是 blob 真正的大小上界 */
  __data_end__ = .;

  /* 状态区：NOBITS，不进 blob。运行期内容未知，由入口的 sw_state_clear() 清零。 */
  . = 0x84762100;
  __bss_start__ = .;
  .bss : { *(.bss*) *(COMMON) }
  __bss_end__ = .;

  ASSERT((gx9_swapprobe_entry & 0xFFFFFFFE) == 0x84760000,
         "gx9_swapprobe_entry 必须在 0x84760000")
  ASSERT(__data_end__ <= 0x84762000,
         "blob（代码+常量）不能碰到 0x84762000 日志区")
  ASSERT(__bss_end__ <= 0x847621C0,
         "状态区不能碰到 0x847621C0 的 ctx 槽位")

  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment*) *(.note*) }
}
