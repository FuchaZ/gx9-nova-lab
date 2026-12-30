/* gx9_cube.c — GX9 读卡版 LUT 载荷（A 站点 loader + B 站点 trampoline + ip_edit）
 *
 * 与「链路验证包」（out/packages/GX9_lut.bin，写死反相表）的分工：
 *   那边证明 hook → trampoline → image 这条链通不通；
 *   这边把载荷换成从 SD 卡读 .cube，使「拔卡即停用」成立。
 *
 * 运行模型（两个站点，职责严格分开）：
 *
 *   A 站点（两种构建模式，同一份 loader 代码）：
 *     cube 模式  0x83F7905E（开机一次，按 0x508 组合键才走到）
 *     auto 模式  0x83F79020（每次开机都走到，替换 bl 0x841B5DBC）
 *     gx9_loader_entry()
 *       ├ 清 .bss
 *       ├ 读卡 cube_convert()  → 2187 字节 9×9×9 表
 *       ├ lut3d_pack()         → 2916 字节硬件节点表，缓存进 g_packed
 *       ├ 算 serial（表内容的 FNV-1a）
 *       ├ 读卡/解析失败 → 什么都不做（g_ready 保持 0，hook 不装）
 *       └ 成功 → 装 B 站点 hook（0x841BAFC0 写成 bl gx9_ip_tramp）
 *       最后照原样调用原函数（cube: 0x83F7BF94；auto: 0x841B5DBC）
 *
 *   B 站点 0x841BAFC0（event 0x304 触发，不是每帧 —— 见地址表 §2.3）
 *     gx9_ip_tramp(struct)
 *       ├ image = 0x8405056C(1, [struct+0xd8+0x2e8])   ← 与 builder 取法相同
 *       ├ 调原 builder 0x841BA9EC(struct)              ← 保持原有行为
 *       └ gx9_ip_edit(image)                           ← 只拷缓存，绝不读卡
 *
 * ★ 为什么读卡必须放在 A 站点而不是 ip_edit：
 *   NOVA 的 cube.h 明确写着「读文件必须在能访问文件系统的任务里，不可重入」。
 *   图像管线里每帧（或每次 event 0x304）读卡既慢又危险。
 *   ip_edit 每次只做 2916 字节 memcpy + 5 个字写。
 *
 * ★ A 站点上下文能不能读文件系统：能，而且有直接证据。
 *   原指令 `bl 0x83F7BF94` 进去之后，0x83F7C03A / 0x83F7C048 就 `bl 0x840E5A38`
 *   （查文件存在），0x83F7C072 `bl 0x84014F80`（主处理，内部 0x84014FEE 是一条
 *   教科书式 `fs_open(f, path, 2, 0)`）。所以这个上下文本来就在做文件 IO。
 */
#include "plat.h"        /* NOVA 的 p_* 契约 */
#include "gx9_plat.h"
#include "cube.h"        /* cube_convert / CUBE_OK / CUBE_WORK_SIZE */
#include "lut3d.h"       /* lut3d_pack / lut3d_apply_packed */

/* 构建期注入（tools/gx9_cbuild.py 算出后经 -D 传入，并反解验证） */
#ifndef GX9_HOOK_NEW_WORD
#error "GX9_HOOK_NEW_WORD 必须由构建脚本注入（bl 0x841BAFC0 -> 0x84759000）"
#endif

#define LUT3D_PACKED_BYTES (LUT3D_PACKED_U16 * 2)     /* 2916 */

/* ---------------------------------------------------------------- 状态 */

/* 打包后的硬件节点表。ip_edit 的唯一数据来源。
 * 4 字节对齐：lut3d_apply_packed 把它当 const u32* 读。 */
static u16 g_packed[LUT3D_PACKED_U16] __attribute__((aligned(4)));

/* 转换用工作缓冲。CUBE_WORK_SIZE = 0xD200（53.7 KB），支持 N=2..65。
 * 放在 .work 段（NOLOAD）：不进镜像，运行期是 0xFF，cube_convert 自己写满要用
 * 的部分，不需要清零。 */
static u8 g_work[CUBE_WORK_SIZE] __attribute__((section(".work"), aligned(4)));

/* 中间表（2187 字节），只在 loader 里用一次。 */
static u8 g_table[CUBE_TABLE_BYTES] __attribute__((aligned(4)));

static volatile u32 g_ready;    /* 1 = g_packed 有效 */
static volatile u32 g_ip_tried; /* 1 = 已经在 B 站点尝试过读卡（auto 模式用） */
static u32 g_serial;            /* 表内容指纹，固件靠它决定是否重载节点 */

/* ★ 引导状态放在 .data（镜像内有初值），**不能放 .bss**。
 *   原因：.bss 在镜像里是 0xFF（NOLOAD），要靠入口清零；如果每次进 A 站点都清，
 *   而 ip_edit 正在另一个核上用 g_packed，第二次清零会把正在用的节点表抹掉。
 *   放在 .data 里，第一次执行读到镜像初值 0，之后保持 1 —— 清零只做一次。
 *   （.data 段在镜像内，初值确定；.bss 段在镜像外，内容是 0xFF。这是两者关键区别。） */
static u32 g_boot_state __attribute__((section(".data"))) = 0;

/* cube.c 的诊断全局（非 static，可直接读）：p_fsize 结果 / 首次 fs_read 错误码。 */
extern volatile int cube_rd_size, cube_rd_err;

/* 诊断块：真机可以用 USB 定点读它（地址见 out/analysis-cube-loader.md）。
 * 全部落 .bss，loader 入口清零。 */
volatile int gx9_status[8];

#define ST_TRIED   0    /* loader 跑了多少次（幂等性检查） */
#define ST_PATH    1    /* 命中的候选路径序号，-1 = 都没读到 */
#define ST_CONV    2    /* cube_convert 返回码（0 = CUBE_OK） */
#define ST_SIZE    3    /* p_fsize 结果 */
#define ST_RDERR   4    /* cube.c 的 cube_rd_err（fs_read 的原始错误码） */
#define ST_HOOK    5    /* 0 = 未装/不需要，1 = 新装，2 = 早已是新的 */
#define ST_SERIAL  6    /* 表指纹 */
#define ST_IMG     7    /* ip_edit 被调用次数 */

/* ---------------------------------------------------------------- 候选路径
 * 按顺序试，第一个成功的算数。都是 8.3 形状的名字（固件目录 API 只认这个，
 * 见 NOVA cube.h 的 FS 说明），所以 "x.cube" 这种长扩展名不行。 */
static const char *const g_paths[] = {
    "a:\\LUTS\\GX9.CUB",
    "a:\\LUTS\\LUT.CUB",
    "a:\\GX9.CUB",
};
#define NPATHS ((int)(sizeof g_paths / sizeof g_paths[0]))

/* 文件大小上限。cube_convert 是流式解析（内存与 N 无关，只看 work 缓冲），
 * 所以这里限的是**耗时**不是内存：A 站点在开机路径上，读一个几 MB 的 .cube
 * 要几百毫秒到几秒，过长会拖慢启动（最坏情况触发看门狗 → 重启循环）。
 * 65³（cube.c 支持的最大 N）约 274,625 行 × 约 30 B ≈ 8 MB，留够。
 * 超过 16 MB 说明放错文件了（比如整个 RAW 拷进卡里），直接放弃。 */
#define GX9_MAX_CUBE_BYTES (16u * 1024u * 1024u)

/* ---------------------------------------------------------------- 小工具 */

static u32 fnv1a(const u8 *p, u32 n)
{
    u32 h = 2166136261u;
    while (n--) { h ^= *p++; h *= 16777619u; }
    return h;
}

/* ---------------------------------------------------------------- 读卡转换
 * 返回 0 成功（g_packed / g_serial / g_ready 就绪），否则失败码。 */

/* ★ 文件过大的返回码必须避开 cube.h 的 CUBE_E_*（-1..-9），
 *   否则诊断块里 ST_CONV=-2 会被误读成 CUBE_E_READ。 */
#define GX9_E_TOOBIG (-10)

/* 转换前先探一次：能打开 + 大小合理才真的解析。
 * 这样 GX9_MAX_CUBE_BYTES 是**真的护栏**（放在转换之后检查等于没检查）。 */
static int gx9_try_path(const char *path)
{
    int sz;
    if (p_fopen(path) != 0) return -1;          /* 打不开 → 试下一个候选 */
    sz = p_fsize();
    p_fclose();
    if (sz > 0 && (u32)sz > GX9_MAX_CUBE_BYTES) return GX9_E_TOOBIG;
    return cube_convert(path, g_table, 0, g_work, (u32)sizeof g_work, 0);
}

static int gx9_cube_prepare(void)
{
    int i, rc = -1;
    gx9_status[ST_PATH] = -1;
    gx9_status[ST_CONV] = 0x7FFF;
    for (i = 0; i < NPATHS; i++) {
        /* clip = 0：cube2gx3.py 默认模式（超域节点取 LUT 的增量）。
           不设 CUBE_VLOG_LIFT —— 那是给 V-Log 基准用的，这里要的是原样套用。 */
        rc = gx9_try_path(g_paths[i]);
        gx9_status[ST_CONV] = rc;
        if (rc == CUBE_OK) { gx9_status[ST_PATH] = i; break; }
    }
    if (gx9_status[ST_PATH] < 0) return -1;

    /* 2187 字节表 → 2916 字节硬件节点表（8 个子格顺序固定，见 lut3d.c 注释） */
    lut3d_pack((u16 *)(void *)g_packed, g_table);
    g_serial = fnv1a((const u8 *)(const void *)g_packed, LUT3D_PACKED_BYTES);
    gx9_status[ST_SERIAL] = (int)g_serial;
    g_ready = 1;
    return 0;
}

/* ---------------------------------------------------------------- 装 B 站点 hook
 * 三态，幂等：
 *   已经是新值      → 什么都不做（重复触发无害）
 *   还是原值        → 写新值 + 刷 cache
 *   其它（别的 mod）→ 不碰
 *
 * cache 序列（ARM ARM 对自修改代码的要求，严格按序）：
 *   store → dmb → dcache clean 到 PoU → **dsb** → ICIALLUIS + BPIALLIS → dsb → isb
 *   ★ dcache clean 与 icache 失效之间必须有 dsb：否则 icache 失效可能先于
 *     clean 完成，取指又读到旧数据。
 *
 * ★ 为什么用 ICIALLUIS/BPIALLIS 而不是固件的 0x843269A0：
 *   反汇编 0x843269A0（ARM 态）看到的是
 *       mcr p15,0,r0,c7,c5,0   ; ICIALLU   —— 只本核
 *       mcr p15,0,r0,c7,c5,6   ; BPIALL    —— 只本核
 *   而 NOVA 在 GX80 的 nv_icache_all（tramp.S:43）用的是 c7,c1,0 / c7,c1,6
 *   （ICIALLUIS / BPIALLIS，inner-shareable 广播）。
 *   GX9 是四核：装 hook 的核是启动流程里的那个，跑 builder 的很可能是别的核。
 *   只失效本核的 icache，另一个核仍会用旧指令 —— hook 看起来"装上了但不生效"。
 *   所以这里发广播版。
 */
static void gx9_install_hook(void)
{
    volatile u32 *site = (volatile u32 *)GX9_HOOK_SITE;
    u32 cur = *site;
    u32 line;

    if (cur == GX9_HOOK_NEW_WORD) { gx9_status[ST_HOOK] = 2; return; }
    if (cur != GX9_HOOK_ORIG)     { gx9_status[ST_HOOK] = 0; return; }

    *site = GX9_HOOK_NEW_WORD;
    gx9_status[ST_HOOK] = 1;

    line = (u32)GX9_HOOK_SITE & ~63u;              /* 64 字节行，保守 */
    __asm__ volatile("dmb sy" ::: "memory");
    __asm__ volatile("mcr p15, 0, %0, c7, c14, 1" :: "r"(line) : "memory");
    __asm__ volatile("dsb sy" ::: "memory");
    __asm__ volatile("mcr p15, 0, %0, c7, c1, 0"  :: "r"(0)    : "memory");
    __asm__ volatile("mcr p15, 0, %0, c7, c1, 6"  :: "r"(0)    : "memory");
    __asm__ volatile("dsb sy" ::: "memory");
    __asm__ volatile("isb sy" ::: "memory");
}

/* ---------------------------------------------------------------- 读卡（只尝试一次）
 * auto 模式的 A 站点（0x83F79020）跑在 SD 卡挂载之前 —— 实测 2026-12-06：
 * ST_PATH=-1、ST_SIZE=0，fs_open 在「取驱动器」那一步就返回 0x8000A401 类错误，
 * 不是文件不存在（路径写法已核实：盘符常量是 "a"/"b"，且转小写后比较）。
 * 所以 auto 模式把读卡延后到 B 站点第一次被调用时，那时卡早已挂载。
 * cube 模式仍在 A 站点调用它（三键路径在开机后期，卡已就绪）。
 */
static void gx9_cube_try(void)
{
    if (g_ready || g_ip_tried) return;      /* 已成功，或已试过（失败不重试） */
    g_ip_tried = 1;
    gx9_status[ST_HOOK] = 0;
    if (gx9_cube_prepare() == 0) {
        gx9_status[ST_SIZE] = cube_rd_size;
        gx9_status[ST_RDERR] = cube_rd_err;
    }
}

/* ---------------------------------------------------------------- B 站点：ip_edit
 * 只在 event 0x304 触发时跑。任务：把缓存的节点表 + flags/mode/sig 写进 image。
 * 绝不读卡、绝不做算术 —— lut3d_apply_packed 就是 2916 字节拷贝 + 4 个字写。
 * 全部用 NOVA 已经与 GX80 硬件对齐的代码（lut3d.c），GX9 的 section 布局与它
 * 逐字段一致（0x14E4 / +4 flags / +6 value / +8 mode / +0xC nodes / +0xB70 sig，
 * 见 port/gx9_lut.h 的实测依据）。 */
static void gx9_ip_edit(u8 *image)
{
    if (!g_ready) return;
    gx9_status[ST_IMG] = gx9_status[ST_IMG] + 1;
    lut3d_apply_packed(image, (const u16 *)(const void *)g_packed, g_serial);
}

/* ---------------------------------------------------------------- B 站点入口
 * 钉在 0x84759000（链接脚本 ASSERT）。
 *
 * 契约（地址表 §2.1，2026-12-06 逐条反汇编确认）：
 *   进入时 r0 = r4 = 结构指针（调用点 0x841BAFBE 是 `mov r0, r4`）
 *   返回后调用者还要用 r4 / r5 / r6 → AAPCS 规定 r4-r11 callee-saved，
 *   C 函数会自动保存恢复，所以这层不需要手写汇编。
 */
/* B 站点（v6）：直接挂 0x8405056C 的函数入口（取 image）。
 *
 * 为什么换到函数入口：v4（0x841BAFC0）与 v5（0x8405A094）两个点真机都不执行
 * （ST_IMG=0，见 GX9-刷机路径与更正.md §8.7）；而 image 基址 0x0739D888 在整个
 * 固件里只出现在 program 一处（0x84050630 的字面量池，就在 0x8405056C 内），
 * 所以 12 处调用者任何一处执行都必经这里。
 *
 * 入口原 4 字节 = `cmp r0,#9` / `bhs 0x840505A2`：kind>=9 走另一套索引（用 r1）。
 * tramp 复现该分派后跳 0x84050570（kind<9 的 tbb，用 r0）/ 0x840505A2。
 */
__attribute__((section(".text.tramp"), noinline))
u8 *gx9_get_image_hook(u32 kind, u32 idx)
{
#ifdef GX9_AUTO_ENTRY
    /* auto：A 站点跑在 SD 卡挂载之前，读卡在这里补做（g_ip_tried 保证只试一次） */
    gx9_cube_try();
#endif
    u8 *image = (kind >= 9u)
        ? ((u8 *(*)(u32, u32))GX9_THUMB(GX9_GET_IMAGE_ALT))(kind, idx)
        : ((u8 *(*)(u32, u32))GX9_THUMB(GX9_GET_IMAGE_TAIL))(kind, idx);
    gx9_ip_edit(image);          /* 内部有 if (!g_ready) return; */
    return image;
}

/* ---------------------------------------------------------------- A 站点入口
 * blob 第一个字节（链接脚本 ASSERT）。
 *
 * 两种构建模式共用同一份 loader：
 *   cube 模式（默认）：hook 在 0x83F7905E，进入时 lr = 0x83F79062|1，
 *     最后调 0x83F7BF94（更新检查外壳）。
 *   auto 模式（-DGX9_AUTO_ENTRY=1）：hook 在 0x83F79020，进入时 lr =
 *     0x83F79024|1，最后调 0x841B5DBC（开机初始化包装；它经 0x841B5886
 *     尾调用后仍会 bx lr 回到 0x83F79024）。
 *
 * 两种模式都不需要透传返回值：cube 模式的调用者随后由 0x841FE82A 自己
 * `movs r0,#1` 重设 r0；auto 模式的调用者 0x83F7901E 紧接着 `ldr r5`，
 * 不读 r0。loader 仍会保留原函数返回的 r0，以保持 ABI 一致。
 */
#ifdef GX9_AUTO_ENTRY
#define GX9_ENTRY_FN   gx9_auto_entry
#define GX9_ORIG_CALL  GX9_ORIG_BOOT
#else
#define GX9_ENTRY_FN   gx9_loader_entry
#define GX9_ORIG_CALL  GX9_ORIG_UPDATER
#endif

__attribute__((section(".text.entry"), noinline))
void GX9_ENTRY_FN(void)
{
    /* C 的 .bss 语义要求零，但这块在镜像里是 0xFF（NOLOAD），必须自己清。
     * ★ 只清一次：g_boot_state 在 .data（镜像内有初值 0），第二次进这里时它是 1，
     *   不再清零 —— 否则会把另一个核上 ip_edit 正在用的 g_packed 抹掉。 */
    if (g_boot_state == 0) {
        extern u8 __bss_start[], __bss_end[];
        volatile u8 *p = __bss_start;
        while (p < __bss_end) *p++ = 0;
        g_boot_state = 1;
    }

    gx9_status[ST_TRIED] = gx9_status[ST_TRIED] + 1;

#ifdef GX9_AUTO_ENTRY
    /* auto：这个点（0x83F79020）跑在 SD 卡挂载之前，读卡交给 gx9_ip_tramp
     * 首次调用时做（见 gx9_cube_try 的注释）。这里只装 B 站点 hook ——
     * 写的是 RAM 指令，不依赖文件系统。 */
    gx9_install_hook();
#else
    /* cube：三键路径在开机后期，卡已挂载，这里直接读卡；读不到就什么都不做。
     * 第二次进这里时 g_ready 已为 1，gx9_cube_try 直接返回，只走幂等装 hook。 */
    gx9_cube_try();
    if (g_ready) gx9_install_hook();   /* 幂等：已是新值就直接返回 */
#endif

    ((void (*)(void))GX9_THUMB(GX9_ORIG_CALL))();
}
