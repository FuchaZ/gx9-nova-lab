/* gx9_blob.ld — GX9 读卡载荷的链接布局
 *
 * 落点全部在 blob 区 0x84758000..0x847F0000（608 KiB，真机逐 KiB 读全 FF，
 * 地址表 §6.0），官方明文里这 622,592 字节也是全 FF（2026-12-06 复核）。
 *
 *  0x84758000  .text.entry   A 站点入口（gx9_loader_entry，必须是 blob 首字节）
 *  0x84759000  .text.tramp   B 站点 trampoline（gx9_ip_tramp，★钉在固定地址）
 *  0x84759400  .text/.rodata 其余代码（cube_convert / lut3d / plat）
 *              .data        已初始化可写数据（镜像内，随包刷入）
 *              .bss         NOLOAD —— 镜像里是 0xFF，入口处显式清零
 *              .work        NOLOAD —— cube_convert 的 53.7 KB 工作缓冲
 *
 * ★ 为什么 trampoline 要钉地址：
 *   loader 需要往 0x841BAFC0 写一条 `bl <tramp>`。如果 tramp 的地址要到链接后
 *   才知道，那条指令就得在运行时算（或两遍链接）。钉死 0x84759000 后，
 *   BL 字变成一个**构建期常量**，由 tools/gx9_cbuild.py 算出来经 -D 注入，
 *   并且可以在构建时反解验证 —— 没有「运行时算错也没人发现」的可能。
 *   顺带与既有链路包（tramp 也在 0x84759000）保持一致。
 *
 * ★ 为什么 .bss/.work 是 NOLOAD：
 *   它们在镜像里不存在 → 刷进相机后是 0xFF（不是 0）。C 的 .bss 语义要求零，
 *   所以 gx9_loader_entry 开头显式清零 [__bss_start, __bss_end)。.work 不需要
 *   清零（cube_convert 写满自己用的部分），所以单独一段，不清零。
 */
ENTRY(gx9_loader_entry)

SECTIONS
{
  . = 0x84758000;

  /* A 站点入口：gx9_patch.py 把 `bl 0x83F7BF94` 改成 `bl 0x84758000`，所以
     blob 的第一个字节必须就是入口函数。 */
  .text.entry : { KEEP(*(.text.entry)) }

  /* B 站点 trampoline：地址被写进 0x841BAFC0 的 BL 里，必须是常量。 */
  . = 0x84759000;
  .text.tramp : { KEEP(*(.text.tramp)) }

  . = ALIGN(0x40);
  .text : { *(.text*) }

  /* .rodata 单独成段：线性反汇编校验依赖「.text 里全是指令」。
     把字符串常量（"a:\\LUTS\\GX9.CUB" 等）并进 .text 会让反汇编撞上数据。 */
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

  ASSERT((gx9_loader_entry & 0xFFFFFFFE) == 0x84758000,
         "gx9_loader_entry 必须在 blob 首字节 0x84758000")
  ASSERT((gx9_get_image_hook & 0xFFFFFFFE) == 0x84759000,
         "gx9_get_image_hook 必须钉在 0x84759000")
  ASSERT(__bss_end > __bss_start || __bss_end == __bss_start, "bss 标记异常")
  ASSERT(__work_end - __work_start >= 0xD200,
         "工作缓冲不足 CUBE_WORK_SIZE (0xD200)")
  ASSERT(_end <= 0x847F0000, "blob 越过 0x847F0000（postboot1 起点）")

  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment*) *(.note*) }
}
