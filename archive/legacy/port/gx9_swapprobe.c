/* gx9_swapprobe.c — 显示冻结范围探针（纯 RAM，不刷闪存，失败必返回）
 *
 * 目的：验证「面板 864×480 / surface 1280×720 / 1:1 无缩放」，为 NOVA UI 铺路。
 * 设计、风险与判读方法见 out/analysis-swap-probe-plan.md。本文件是最小实现。
 *
 *
 * ── 钩子点为什么是 0x847F4218，而不是漏斗本体 0x8480A442 ────────────────────
 *
 * 漏斗（0x8480A442）前两条指令是：
 *     404a    ldr   r2, [pc, #0x100]     ; 字面量 @0x8480A544 = 0x07DF5BFC
 *     70b5    push  {r4, r5, r6, lr}
 *
 * 在漏斗入口用 bl 打桩，lr 会被这条 bl 覆盖成「漏斗内部的下一条」；
 * 而「冻结 = return 1」要求返回到**漏斗的调用者** —— 原 lr 已丢，原理上做不到。
 * 入口唯一可行的是 b.w（不碰 lr），但那就必须手工模拟上面两条指令（含字面量地址），
 * 多两个静默失败点。
 *
 * 漏斗在 program + postboot1 全镜像内**只有 1 个调用者**（穷举 BL/BLX/B.W 三种编码
 * 得到 0x847F4218 一处，见 `python gx9_analyze.py callers 0x8480a442`），
 * 而调用者的代码是：
 *
 *     0x847f420a  38b5      push  {r3, r4, r5, lr}
 *     0x847f420c  0446      mov   r4, r0                  ; r4 = 调用者上下文
 *     0x847f420e  6946      mov   r1, sp                  ; arg1 = &out（栈槽）
 *     0x847f4210  0020      movs  r0, #0
 *     0x847f4212  0090      str   r0, [sp]                ; out 初值 0
 *     0x847f4214  e06a      ldr   r0, [r4, #0x2c]         ; record = [r4+0x2c]
 *     0x847f4216  4068      ldr   r0, [r0, #4]            ; arg0 = *(record+0x04)
 *     0x847f4218  16f013f9  bl    0x8480a442              ; ★ 我们的钩子点
 *     0x847f421c  e16a      ldr   r1, [r4, #0x2c]
 *     0x847f421e  0098      ldr   r0, [sp]                ; 读回 *out
 *     0x847f4220  c881      strh  r0, [r1, #0xe]          ; record+0x0E = *out 低 16 位
 *     0x847f4222  38bd      pop   {r3, r4, r5, pc}
 *
 * 于是钩在这条 bl 上有三个白送的好处：
 *   1) 放行 = 按函数指针调 0x8480A442，**零模拟**；
 *   2) return 1 天然成立（lr 已经是调用者内部的下一条，bx lr 即可）；
 *   3) record 直接来自 r4，而且有一条自校验锚点 arg0 == *(record+0x04)。
 *
 * ★ 最关键的一条实现结论：**「把 *idxp 原样写回」必须写到 *out（arg1）**。
 *   调用者在 bl 返回后会**无条件**用 *out 的低 16 位覆盖 record+0x0E（strh）。
 *   如果照字面直接写 record+0x0E，冻结会被紧接着的 strh **静默覆盖** ——
 *   因为清完之后 [sp] 仍是 0，等于把索引清零。
 *
 *
 * ── 三条纪律 ──────────────────────────────────────────────────────────────
 *
 *  A) 失败必返回：任何一步校验不过，都恢复/放行，绝不"赌一把"。见 sw_pass()。
 *  B) 读 record 之前 clean+invalidate，写画布之后 clean-only。方向反了会读到陈旧值 /
 *     或丢掉本核脏数据。0x84326778 = DCCIMVAC(clean+inv)，0x8432688C = DCCMVAC(clean)。
 *  C) 缓存函数全是 ARM 态。必须经**函数指针变量**调用让编译器生成 blx；
 *     直接调用常量地址会被折叠成 bl（Thumb），静默跑飞。
 */
#include "gx9_plat.h"

/* ════════════════════════════════════════════════════════════ 地址常量 */

#define SW_SITE          0x847F4218u   /* 钩子点：bl 0x8480A442（漏斗唯一调用者内） */
#define SW_SITE_ORIG     0xF913F016u   /* 原 u32：字节 16 f0 13 f9 = bl 0x8480a442 */
#define SW_FUNNEL        0x8480A442u   /* 交换漏斗 */
#define SW_EGL_WAIT      0x847F83AEu   /* eglWaitClient */

/* 缓存原语（ARM 态，签名 (u32 addr, u32 len)；icache 无参数） */
#define SW_DCACHE_CI     0x84326778u   /* mcr c7,c14,1 = DCCIMVAC: clean + invalidate */
#define SW_DCACHE_CLEAN  0x8432688Cu   /* mcr c7,c10,1 = DCCMVAC : clean only        */
#define SW_ICACHE_ALL    0x843269A0u   /* ICIALLU + BPIALL（★只本核）                 */

/* 表面记录（对方提供，我们离线未能独立验证） */
#define SW_REC_CONST     0x07F98198u   /* 记录常量地址（ctx 取不到时的回退） */
#define SW_SURF_CONST    0x0977A200u   /* 画布常量地址（front 取不到时的回退） */
#define SW_CTX_REC_OFF   0x2Cu         /* record = *(ctx + 0x2c) */
#define SW_REC_ARG0_OFF  0x04u         /* arg0   = *(record + 0x04)  ← 自校验锚点 */
#define SW_IDX_OFF       0x0Eu         /* 索引：**u16**（调用者用 strh 写） */
#define SW_FRONT_OFF     0x10u
#define SW_BACK_OFF      0x14u

/* 画布几何 */
#define SW_CANVAS_W      1280u
#define SW_CANVAS_H      720u
#define SW_STRIDE        5120u         /* = 1280 × 4B，自洽 */
#define SW_CANVAS_BYTES  (SW_CANVAS_H * SW_STRIDE)   /* 3,686,400 */

/* 探针几何 */
#define SW_BAND_Y        480u          /* 面板高度：y ≥ 480 全涂绿 */
#define SW_LINE_X1       864u          /* 品红：面板右边界外一列 */
#define SW_LINE_X2       720u          /* 黄：NOVA 旧 SCR_W */

/* 探针颜色（★假设 XRGB8888；格式不对只会颜色错，几何结论仍有效） */
#define SW_C_MAGENTA     0xFFFF00FFu
#define SW_C_YELLOW      0xFFFFFF00u
#define SW_C_GREEN       0xFF00FF00u

/* 按键轮询字 */
#define SW_KEYWP         0x062191A8u

/* 退出阈值（用**帧数**，不用 ms —— 见 §9.6：我们没有可靠的毫秒时基） */
#define SW_EXIT_MENU_FRM 8u
#define SW_EXIT_AFAE_FRM 30u
#define SW_EXIT_PAIR_FRM 4u
#define SW_MAX_FRAMES    1800u         /* ≈60 s @30fps */
#define SW_FRAME_MS      16u           /* 仅用于把帧数折算成近似 ms */

/* 日志区 / 状态区 / ctx 槽 / 初始化魔数槽（与 gx9_swapprobe.ld 严格对应） */
#define SW_LOG           0x84762000u
#define SW_CTX_SLOT      0x847621C0u   /* 入口把 r4 存这里 */
#define SW_INIT_SLOT     0x847621C4u   /* 「状态区已初始化」标记，必须在 .bss 之外 */
#define SW_INIT_MAGIC    0x4E495753u   /* 'SWIN' */

/* 日志索引（24 × u32）。顺序即契约，勿插队。 */
#define L_MAGIC   0u   /* 'SWP1' = 0x31505753 */
#define L_FRAMES  1u
#define L_SUPP    2u
#define L_IDXFLIP 3u
#define L_EGLW    4u
#define L_HELDMS  5u
#define L_INTACT  6u
#define L_RUNMS   7u
#define L_REC     8u
#define L_RECSRC  9u
#define L_IDX0    10u
#define L_IDXL    11u
#define L_FRONTL  12u
#define L_BACKL   13u
#define L_CANVAS  14u
#define L_CANVSRC 15u
#define L_EXIT    16u
#define L_PASS    17u
#define L_FAIL    18u
#define L_PAINT   19u
#define L_KEYL    20u
#define L_DWRITE  21u
#define L_CFG     22u
#define L_END     23u  /* 'SWP2' = 0x32505753 */

#define SW_MAGIC  0x31505753u
#define SW_END    0x32505753u

/* 卡上配置（编译期默认关闭：交换回调里做卡 IO 有阻塞风险，真机第二轮再开） */
#define SW_CFG_ENABLE 0
#define SW_CFG_PATH   "A:\\SWPROBE.CFG"

/* 每 N 帧画一次（1 = 每帧都画；拖慢帧率时调大） */
#define SW_PAINT_EVERY 1u

/* ════════════════════════════════════════════════════════════ 函数指针
 *
 * ★ 必须是**变量**而不是直接调用常量地址：clang 会把常量函数指针折叠成 bl，
 *   而 ARM 态目标需要 blx 才能切状态；Thumb 目标虽然 bl 也能跑，但统一用 blx 更稳。
 *   常量初值放在 .rodata / .data（随 blob 写入），不会进 .bss。 */
typedef void (*sw_cache_fn)(u32, u32);

static sw_cache_fn const fp_dc_ci    = (sw_cache_fn)SW_DCACHE_CI;
static sw_cache_fn const fp_dc_clean = (sw_cache_fn)SW_DCACHE_CLEAN;
static void (* const fp_icache)(void) = (void (*)(void))SW_ICACHE_ALL;
static void (* const fp_egl_wait)(void) = (void (*)(void))GX9_THUMB(SW_EGL_WAIT);
static int (* const fp_funnel)(u32, u32 *) =
    (int (*)(u32, u32 *))GX9_THUMB(SW_FUNNEL);

/* ════════════════════════════════════════════════════════════ 状态
 *
 * 全是零初值 → 落 .bss → 不在 blob 里 → 入口 sw_state_clear() 自己清零。
 * 所以「blob 里有什么」是完全确定的，没有隐式初值。 */
static u32 g_frames;
static u32 g_suppressed;
static u32 g_idxflips;
static u32 g_eglw;
static u32 g_held;          /* MENU/SET 连续按住帧数 */
static u32 g_held_af;       /* AF/AE LOCK 连续按住帧数 */
static u32 g_pair;          /* UP+DOWN 同时按住帧数（物理上不该发生） */
static u32 g_idx_last;
static u32 g_have_idx;
static u32 g_pass;
static u32 g_fail;
static u32 g_dwrite;
static u32 g_restored;
static u32 g_intact;
static u32 g_cfg;

extern u32 __bss_start__[];
extern u32 __bss_end__[];

/* ════════════════════════════════════════════════════════════ plat 绑定
 *
 * p_fopen / p_fread / p_fclose 由 port/gx9_plat.c 提供（不在这里重复实现）。
 * p_peek* / p_poke* / p_ticks / p_flush 在 plat.h 有契约但 gx9_plat.c 没实现，
 * 这里补上；**不修改 gx9_plat.h / gx9_plat.c**。 */

u32 p_peek32(u32 addr) { return *(volatile u32 *)addr; }
u16 p_peek16(u32 addr) { return *(volatile u16 *)addr; }
u8  p_peek8(u32 addr)  { return *(volatile u8  *)addr; }
void p_poke32(u32 addr, u32 v) { *(volatile u32 *)addr = v; }
void p_poke16(u32 addr, u16 v) { *(volatile u16 *)addr = v; }
void p_poke8(u32 addr, u8 v)   { *(volatile u8  *)addr = v; }

/* 没有可靠的毫秒时基（dly_tsk 是睡眠不是读时钟），退回帧计数折算。
 * 真机首轮请用 frames 与实测秒数反推真实帧率，再回填 SW_FRAME_MS。 */
u32 p_ticks(void) { return g_frames * SW_FRAME_MS; }

/* 把一段内存刷出到内存侧（clean-only）。方向：我们写、DMA 读。 */
void p_flush(u32 addr, u32 len) { if (len) fp_dc_clean(addr, len); }

/* ════════════════════════════════════════════════════════════ 小工具 */

static void lg(u32 idx, u32 v) { p_poke32(SW_LOG + idx * 4u, v); }

static void sw_state_clear(void)
{
    u32 *p = __bss_start__;
    while (p < __bss_end__) *p++ = 0u;
}

/* 指针合法性：只接受 4 字节对齐、落在这两个已知窗口内的地址。
 * 运行期别名 0x0xxxxxxx（固件自身用的）与服务别名 0x8xxxxxxx（我们打补丁用的）。 */
static int sw_plausible(u32 p)
{
    if (p & 3u) return 0;
    if (p >= 0x00100000u && p < 0x40000000u) return 1;
    if (p >= 0x84000000u && p < 0xC0000000u) return 1;
    return 0;
}

/* 画布必须能容纳 720 × 5120 B，且不跨越 0x40000000 上界（防 u32 回绕）。 */
static int sw_canvas_ok(u32 base)
{
    if (base & 3u) return 0;
    if (base < 0x00100000u) return 0;
    if (base > 0x40000000u - SW_CANVAS_BYTES) return 0;
    return 1;
}

/* 放行：按函数指针调原生漏斗，行为与没打过补丁时一致。
 * 「失败必返回」全靠这一条 —— 它不做任何额外判断，也不改任何状态。 */
static int sw_pass(u32 arg0, u32 *out)
{
    g_pass++;
    lg(L_PASS, g_pass);
    return fp_funnel(arg0, out);
}

/* 恢复原字节并自证。
 *
 * ★ 顺序不能换：写 → dcache clean-only（把写刷到内存）→ icache 失效（丢弃旧指令）。
 *   只做 icache 失效而不先 clean，另一侧可能仍从 dcache 的脏行取到**旧指令**。 */
static void sw_restore(void)
{
    if (g_restored) return;
    g_restored = 1u;

    p_poke32(SW_SITE, SW_SITE_ORIG);
    fp_dc_clean(SW_SITE, 4u);
    fp_icache();

    g_intact = (p_peek32(SW_SITE) == SW_SITE_ORIG) ? 1u : 0u;

    lg(L_INTACT, g_intact);
    /* 退出前补齐累计量：否则外部只看到"最后一次成功帧"的快照 */
    lg(L_SUPP, g_suppressed);
    lg(L_IDXFLIP, g_idxflips);
    lg(L_EGLW, g_eglw);
    lg(L_DWRITE, g_dwrite);
    lg(L_FAIL, g_fail);
    p_flush(SW_LOG, 24u * 4u);       /* 日志刷出去，外部才读得到 */
}

/* ════════════════════════════════════════════════════════════ 探针像素 */

static void sw_paint(u32 base)
{
    u32 y, x;

    /* 两条竖线：只在面板高度内（y < 480） */
    for (y = 0; y < SW_BAND_Y; y++) {
        volatile u32 *row = (volatile u32 *)(base + y * SW_STRIDE);
        row[SW_LINE_X2] = SW_C_YELLOW;
        row[SW_LINE_X1] = SW_C_MAGENTA;
    }

    /* 绿带：面板高度之外（y ≥ 480），全宽 */
    for (y = SW_BAND_Y; y < SW_CANVAS_H; y++) {
        volatile u32 *row = (volatile u32 *)(base + y * SW_STRIDE);
        for (x = 0; x < SW_CANVAS_W; x++) row[x] = SW_C_GREEN;
    }
}

/* ════════════════════════════════════════════════════════════ 卡上配置（可选）
 *
 * 默认编译关闭（SW_CFG_ENABLE=0）：在每帧交换回调里做卡 IO 有阻塞/死锁风险，
 * 真机第二轮再开。代码保留，开启后 p_fopen/p_fread/p_fclose 的真实签名
 * 会参与编译期检查（这三个由 port/gx9_plat.c 提供）。 */

#if SW_CFG_ENABLE
static void sw_load_cfg(void)
{
    u32 v = 0;
    g_cfg = 0;
    if (p_fopen(SW_CFG_PATH) != 0) return;
    if (p_fread(&v, 4u) == 4) g_cfg = v;
    p_fclose();
}
#endif

/* ════════════════════════════════════════════════════════════ 入口 */

__attribute__((section(".text.entry"), noinline))
int gx9_swapprobe_entry(u32 arg0, u32 *out)
{
    u32 ctx, rec, front, back, idx, canvas;
    u32 rec_src = 1u;           /* 0=ctx 1=常量 2=ctx 被锚点否掉 */
    int tried_ctx = 0;

    /* 第一条：把入参 r4 原样存到固定槽位。
     * 不依赖编译器分配寄存器（`mov %0, r4` 在 -O2 下不可靠），也不碰 .bss。
     * 这一步只是 best-effort：ctx 读错了会被下面的锚点校验抓出来。 */
    __asm__ volatile(
        "movw r3, #0x21C0\n\t"
        "movt r3, #0x8476\n\t"
        "str  r4, [r3]\n\t"
        ::: "r3", "memory");

    /* .bss 不在 blob 里，运行时内容未知 → 必须清零，但**只能清一次**。
     * 用 .bss 之外的魔数槽判断"是否已初始化"：不能用 g_frames==0 判断
     * （第一帧 g_frames 本身就是未知值），更不能每帧清（会把计数全抹成 1）。 */
    if (p_peek32(SW_INIT_SLOT) != SW_INIT_MAGIC) {
        sw_state_clear();
        p_poke32(SW_INIT_SLOT, SW_INIT_MAGIC);
    }
    ctx = p_peek32(SW_CTX_SLOT);

    if (g_frames == 0u) {
        lg(L_MAGIC, SW_MAGIC);
        lg(L_END, 0u);
#if SW_CFG_ENABLE
        sw_load_cfg();
#endif
        lg(L_CFG, g_cfg);
    }

    g_frames++;
    lg(L_FRAMES, g_frames);
    lg(L_RUNMS, p_ticks());

    /* ── 1) 读键 + 退出判定（放在最前，退出路径最省事） ───────────────── */
    {
        u32 key = p_peek32(SW_KEYWP);
        lg(L_KEYL, key);

        g_held    = (key & (u32)K_MENU) ? (g_held + 1u)    : 0u;
        g_held_af = (key & (u32)K_AFAE) ? (g_held_af + 1u) : 0u;
        g_pair    = ((key & (u32)K_UP) && (key & (u32)K_DOWN)) ? (g_pair + 1u) : 0u;

        lg(L_HELDMS, g_held * SW_FRAME_MS);

        if (g_held >= SW_EXIT_MENU_FRM || g_held_af >= SW_EXIT_AFAE_FRM) {
            lg(L_EXIT, 1u);
            sw_restore();
            return sw_pass(arg0, out);
        }
        if (g_pair >= SW_EXIT_PAIR_FRM) {
            lg(L_EXIT, 3u);
            sw_restore();
            return sw_pass(arg0, out);
        }
        if (g_frames >= SW_MAX_FRAMES) {
            lg(L_EXIT, 2u);
            sw_restore();
            return sw_pass(arg0, out);
        }
    }

    /* ── 2) 每次交换重读 record（不缓存），并用锚点校验 ────────────────── */
    if (sw_plausible(ctx)) {
        u32 cand = p_peek32(ctx + SW_CTX_REC_OFF);
        tried_ctx = 1;
        if (sw_plausible(cand) && p_peek32(cand + SW_REC_ARG0_OFF) == arg0) {
            rec = cand;
            rec_src = 0u;
        }
    }
    if (rec_src != 0u) {
        u32 cand = SW_REC_CONST;
        if (sw_plausible(cand) && p_peek32(cand + SW_REC_ARG0_OFF) == arg0) {
            rec = cand;
            rec_src = tried_ctx ? 2u : 1u;
        } else {
            /* 两条路都不成立：不猜，放行本次交换。 */
            g_fail++;
            lg(L_FAIL, g_fail);
            lg(L_RECSRC, rec_src);
            lg(L_EXIT, 4u);
            return sw_pass(arg0, out);
        }
    }

    lg(L_REC, rec);
    lg(L_RECSRC, rec_src);

    /* 读 record 前：clean + invalidate（可能被别核/DMA 写过，本地副本可能是旧的） */
    fp_dc_ci(rec, 0x20u);

    idx   = (u32)p_peek16(rec + SW_IDX_OFF);     /* ★ u16 */
    front = p_peek32(rec + SW_FRONT_OFF);
    back  = p_peek32(rec + SW_BACK_OFF);

    lg(L_IDXL, idx);
    lg(L_FRONTL, front);
    lg(L_BACKL, back);

    if (front == 0xFFFFFFFFu || back == 0xFFFFFFFFu) {
        /* 该地址没有真结构（断电清空 / 地址不对）—— 不猜，放行。 */
        g_fail++;
        lg(L_FAIL, g_fail);
        lg(L_EXIT, 4u);
        return sw_pass(arg0, out);
    }

    canvas = sw_canvas_ok(front) ? front
           : (sw_canvas_ok(SW_SURF_CONST) ? SW_SURF_CONST : 0u);
    if (canvas == 0u || out == (u32 *)0) {
        g_fail++;
        lg(L_FAIL, g_fail);
        lg(L_EXIT, 4u);
        return sw_pass(arg0, out);
    }

    if (g_frames == 1u) lg(L_IDX0, idx);
    lg(L_CANVAS, canvas);
    lg(L_CANVSRC, (canvas == front) ? 0u : 1u);

    /* ── 3) 冻结四步 ────────────────────────────────────────────────── */
    if (g_have_idx && idx != g_idx_last) g_idxflips++;
    g_idx_last = idx;
    g_have_idx = 1u;
    /* ① 已做：record 是本次重读的，未缓存 */

    /* ② 把 *idxp 原样写回 —— **必须写 *out**，调用者的 strh 会把它搬回 record+0x0E。
     *    再对 record 做一次幂等写，字面满足"原样写回"，且顺序在 *out 之后不会影响结果。 */
    *out = idx;
    p_poke16(rec + SW_IDX_OFF, (u16)idx);

    /* ③ 排空 */
    fp_egl_wait();
    g_eglw++;

    /* ④ 画探针（每 SW_PAINT_EVERY 帧；第 1 帧必画） */
    if (g_frames == 1u || (SW_PAINT_EVERY != 0u && (g_frames % SW_PAINT_EVERY) == 0u)) {
        sw_paint(canvas);
        p_flush(canvas, SW_CANVAS_BYTES);        /* clean-only：我们写、DMA 读 */
        lg(L_PAINT, SW_BAND_Y * 2u + (SW_CANVAS_H - SW_BAND_Y) * SW_CANVAS_W);

        /* 只有观察到索引变化（两片都在用）才需要双写 */
        if (g_idxflips > 0u && sw_canvas_ok(back) && back != canvas) {
            sw_paint(back);
            p_flush(back, SW_CANVAS_BYTES);
            g_dwrite++;
        }
    }

    g_suppressed++;
    lg(L_SUPP, g_suppressed);
    lg(L_IDXFLIP, g_idxflips);
    lg(L_EGLW, g_eglw);
    lg(L_DWRITE, g_dwrite);

    /* ⑤ return 1（= 告诉调用者"交换成功"，但不做任何真正的交换） */
    return 1;
}
