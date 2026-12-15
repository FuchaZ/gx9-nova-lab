/* gx9_auto.ld — GX9 自动触发载荷的链接布局
 *
 * 与 gx9_blob.ld 的唯一区别是入口符号：auto 模式把 0x83F79020 的
 * `bl 0x841B5DBC` 改成 `bl 0x84758000`，所以入口叫 gx9_auto_entry。
 * 其余布局、地址、段顺序完全一致。
 *
 *  0x84758000  .text.entry   auto 入口（gx9_auto_entry，必须是 blob 首字节）
 *  0x84759000  .text.tramp   B 站点 trampoline（gx9_ip_tramp，★钉在固定地址）
 *  0x84759400  .text/.rodata 其余代码（cube_convert / lut3d / plat）
 *              .data        已初始化可写数据（镜像内，随包刷入）
 *              .bss         NOLOAD —— 镜像里是 0xFF，入口处显式清零
 *              .work        NOLOAD —— cube_convert 的 53.7 KB 工作缓冲
 */
ENTRY(gx9_auto_entry)

SECTIONS
{
  . = 0x84758000;

  /* auto 模式：gx9_patch.py 把 `bl 0x841B5DBC` 改成 `bl 0x84758000`，
     blob 的第一个字节必须就是入口函数。 */
  .text.entry : { KEEP(*(.text.entry)) }

  /* B 站点 trampoline：地址被写进 0x841BAFC0 的 BL 里，必须是常量。 */
  . = 0x84759000;
  .text.tramp : { KEEP(*(.text.tramp)) }

  . = ALIGN(0x40);
  .text : { *(.text*) }

  /* .rodata 单独成段：线性反汇编校验依赖「.text 里全是指令」。 */
  .rodata : { *(.rodata*) }

  . = ALIGN(4);
  .data : { *(.data*) }

  . = ALIGN(4);
  __bss_start = .;
  .bss (NOLOAD) : { *(.bss*) *(COMMON) . = ALIGN(4); }
  __bss_end = .;

  . = ALIGN(4);
  .work (NOLOAD) : {
    __work_start = .;
    KEEP(*(.work))
    . = ALIGN(4);
    __work_end = .;
  }

  _end = .;

  ASSERT((gx9_auto_entry & 0xFFFFFFFE) == 0x84758000,
         "gx9_auto_entry 必须在 blob 首字节 0x84758000")
  ASSERT((gx9_get_image_hook & 0xFFFFFFFE) == 0x84759000,
         "gx9_get_image_hook 必须钉在 0x84759000")
  ASSERT(__bss_end > __bss_start || __bss_end == __bss_start, "bss 标记异常")
  ASSERT(__work_end - __work_start >= 0xD200,
         "工作缓冲不足 CUBE_WORK_SIZE (0xD200)")
  ASSERT(_end <= 0x847F0000, "blob 越过 0x847F0000（postboot1 起点）")

  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment*) *(.note*) }
}
