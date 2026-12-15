/* gx9_plat.h — GX9 固件 API 绑定（NOVA plat.h 的 GX9 子集）
 *
 * NOVA 的 plat.h 声明 p_* 契约（可移植层）；本文件把 GX9 的**真实地址**绑上去。
 * 实现体在 port/gx9_plat.c。纯静态导入，全部来自 GX9-地址表-v0.md，可信度 A，
 * 并在 2026-12-06 的复核里逐条重新反汇编确认（见 out/analysis-cube-loader.md）。
 *
 * ⚠️ 三条与文档/直觉不符、已实测纠正的事实（写在这里，避免后来人再踩）：
 *
 *  1) fs_seek 有两套。
 *     0x84209CE8  **忽略 whence**：`push {r2,r3,r4,lr}` 只把 s64 off 交给底层
 *                 0x8417988A，而后者开头就 `strd r0,r0,[r5]` 把输出清零 ——
 *                 它是 fs_tell（返回当前位置），不是 seek。
 *     0x84209C64  **才是带 whence 的 seek**（vtable+3，地址表 §6.7.1 已记为
 *                 `fs_seek`）。内部 `cmp r0,#1 / #2` 分派 0=SET 1=CUR 2=END，
 *                 然后调底层 0x84178B0A。p_fsize 必须用它（cube.c 靠它取文件大小，
 *                 取不到就会丢掉文件尾部不足一个 chunk 的数据）。
 *
 *  2) icache 全核失效。
 *     0x843269A0 是 `mcr p15,0,r0,c7,c5,0` = **ICIALLU**（本核）+ BPIALL（本核）。
 *     NOVA 的 nv_icache_all（tramp.S:43）用的是 ICIALLUIS/BPIALLIS（inner-shareable）。
 *     GX9 是四核，装 hook 的核不一定是跑 builder 的核 —— 所以两者都要做。
 *
 *  3) ARM 模式函数不能 |1。
 *     0x841B4D0C memcpy / 0x841B4CB8 memset / 0x84326778 dcache / 0x843269A0 icache
 *     全是 ARM 态（地址表 §6.8.2/§6.8.3）。为了让 C 编译器生成 `blx` 而不是
 *     `bl`，这里**故意不使用**这些固件函数，改为自己实现 memcpy/memset（见
 *     gx9_plat.c 的说明），只保留两个 ARM 态调用点并用函数指针显式 `blx` 过去。
 */
#ifndef GX9_PLAT_H
#define GX9_PLAT_H

#include "plat.h"          /* NOVA 的 p_* 契约与 u8/u16/u32 定义 */

typedef long long          s64;
typedef unsigned long long u64;

/* ---------------------------------------------------------------- fs_* （A 级）
 * fs_open 成功返回 0，失败 0x8000xxxx。读 (mode=2, access=0)，写 (1,1)。
 * 句柄结构 0x20 字节，字段：+0x00 vtable、+0x04 已打开、+0x05 可读、+0x06 可写、
 * +0x07 可 seek、+0x14 底层句柄。 */
typedef struct { u8 raw[0x20]; } gx9_fs_file;

#define GX9_FS_OPEN     0x84209A2Cu   /* int (fs_file*, const char *path, int mode, int access) */
#define GX9_FS_READ     0x84209BEAu   /* int (fs_file*, void *buf, u32 len) -> 字节数 / 0x8000xxxx */
#define GX9_FS_WRITE    0x84209C28u   /* int (fs_file*, const void *buf, u32 len) */
#define GX9_FS_CLOSE    0x84209BC0u   /* int (fs_file*) */
#define GX9_FS_SEEK     0x84209C64u   /* s64 (fs_file*, int unused, s64 off, int whence)  ← 带 whence */
#define GX9_FS_TELL     0x84209CE8u   /* s64 (fs_file*)  ← 忽略任何 offset，只是 tell */

/* ---------------------------------------------------------------- 内存 / 缓存（ARM 态） */
#define GX9_MEMCPY_ARM  0x841B4D0Cu   /* ARM！不要 |1 */
#define GX9_MEMSET_ARM  0x841B4CB8u   /* ARM！不要 |1 */
#define GX9_DCACHE_CLEAN 0x84326778u  /* ARM：DCCIMVAC 循环，步长 0x40，末尾 dmb sy */
#define GX9_ICACHE_INVAL 0x843269A0u  /* ARM：ICIALLU + BPIALL（★只本核） */

/* ---------------------------------------------------------------- 图像管线（B 站点）
 * v6（2026-12-06 深夜）：直接挂 `0x8405056C` 的函数入口（取 image）。
 * v4（0x841BAFC0）与 v5（0x8405A094）两个点真机都不执行（ST_IMG=0）；而 image 基址
 * 0x0739D888 在整个固件里只出现在 program 一处（0x84050630 的字面量池，就在本函数内），
 * 所以 12 处调用者任何一处执行都必经这里 —— 这是覆盖最广、也最不可能再漏的点。
 *
 * 入口原 4 字节 = `cmp r0,#9` / `bhs 0x840505A2`（kind>=9 走另一套索引）。
 * tramp 复现该分派后跳 0x84050570（kind<9 的 tbb，用 r0）/ 0x840505A2（kind>=9，用 r1）。
 *
 * ⚠️ GX9_HOOK_ORIG 必须是**小端 u32**：字节 09 28 18 d2 → 0xD2182809。
 *    （2026-12-06 曾在旧点上两次算错字节序，务必用 int.from_bytes 推导。） */
#define GX9_HOOK_SITE   0x8405056Cu   /* 入口：cmp r0,#9 / bhs 0x840505A2 */
#define GX9_HOOK_ORIG   0xD2182809u
#define GX9_GET_IMAGE_TAIL 0x84050570u   /* kind<9：tbb 分派（索引 r0） */
#define GX9_GET_IMAGE_ALT  0x840505A2u   /* kind>=9：另一套索引（用 r1） */
#define GX9_BUILDER     0x841BA9ECu   /* void (void *struct)；r0 = 结构指针 */
#define GX9_GET_IMAGE   0x8405056Cu   /* void *(int kind, u32 idx)；kind=1 → image */

#define GX9_STRUCT_FIELDS 0x0D8u      /* 结构 + 0xd8 = 字段基址 */
#define GX9_IMAGE_IDX_OFF 0x2E8u      /* [字段基址 + 0x2e8] = image 索引 */

/* ---------------------------------------------------------------- register image 布局
 * image 大小 0x210C；LUT section 0x14E4，大小 0xC20。两者在 port/gx9_lut.h 里
 * 有逐字段实测依据，此处只声明 cube 载荷需要的最小集合。 */
#define GX9_IMAGE_SIZE  0x210Cu
#define GX9_LUT3D_SEC   0x14E4u
#define GX9_LUT3D_FLAGS 0x04u         /* u8，0x05 = 固件 mode 7 的 ROM 行 */
#define GX9_LUT3D_VALUE 0x06u         /* u16，ROM 行都是 0 */
#define GX9_LUT3D_MODE  0x08u         /* u32，7 = custom（节点取自本节） */
#define GX9_LUT3D_NODES_AT 0x0Cu      /* 729 × {u16 a, u16 bc} = 0xB70，与签名区相接 */
#define GX9_LUT3D_SIG   0xB70u        /* 8 字节签名；固件按它决定是否重载节点 */

/* ---------------------------------------------------------------- 上游入口 */
#define GX9_ORIG_UPDATER 0x83F7BF94u  /* cube 模式：A 站点原本调的函数（a:\MС282.upd 检查外壳） */
#define GX9_ORIG_BOOT    0x841B5DBCu  /* auto 模式：0x83F79020 原本调的函数（开机初始化包装） */

/* ---------------------------------------------------------------- 调用辅助
 * 固件函数全是 Thumb（+1 表示 Thumb 位），**唯一例外**是 ARM 态的
 * memcpy/memset/dcache/icache。所有调用的目标地址都必须在构建时白名单里
 * （tools/gx9_cbuild.py 会逐条核对 bl 目标）。 */
#define GX9_THUMB(addr)  ((void *)((addr) | 1u))

#endif /* GX9_PLAT_H */
