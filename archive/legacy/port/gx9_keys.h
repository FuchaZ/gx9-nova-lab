/* GX9 平台的按键层 —— 轮询实现（替代 NOVA 的 key_hook）
 *
 * 背景（详见 GX9-地址表-v0.md §6.8.4f）：
 *   GX9 的键状态由**硬件**写入内存，CPU 侧只读。
 *   实测 keys+0x1E/+0x20/+0x22 没有任何 CPU 侧写入者
 *   （三种途径穷举：literal 基址 / 真基址 0x062192AC / addw 合成绝对地址，全部 0 命中）。
 *   所以 NOVA 那种「替换按键扫描函数里一条 bl」的 key_hook 在 GX9 上**没有可挂的站点**。
 *
 * 本模块给出替代方案：**轮询读取 + 调用固件自带的三个纯映射函数**。
 *
 * 已知地址（运行时，全部经反汇编确认）：
 *   键状态结构真起点    0x062192AC   （注意：不是 0x0621933C，那是 base+0x90）
 *   键源 1              keys+0x1E = 0x0621935A   → 功能键 ADC
 *   键源 2              keys+0x20 = 0x0621935C   → 单窗口 ADC / 拨盘推算用
 *   键源 3              keys+0x22 = 0x0621935E   → 方向键 ADC
 *   转换函数 1          0x841B57A2   (keys+0x1E) → K_FN1/K_DISP/K_AFAE/K_DIAL
 *   转换函数 2          0x841B60F8   (keys+0x20) → K_AFAE（单窗口）
 *   转换函数 3          0x841B5830   (keys+0x22) → K_UP/K_DOWN/K_LEFT/K_RIGHT
 *
 * 与 NOVA key_after(u32 *ks) 的差异（必须接受）：
 *   ✔ 读键位（方向键/功能键）：完全可替代
 *   ✔ 拨盘按下：keys+0x1E 的 +0x1B4(602) 窗口 → K_DIAL，可替代
 *   △ 拨盘转动量：GX9 无原生累计字段，本模块用 ADC 差量自算（精度略差）
 *   ✘ 抑制相机收到按键（NOVA 写 ks[0]=ks[1]=0）：轮询是只读，做不到
 *
 * 注意：本文件目前**未经真机验证**。相机内存读通道 2026-12-05 曾被打挂，
 *       需要先恢复 service mode 才能验证。
 */
#pragma once

typedef unsigned int   u32;
typedef unsigned short u16;
typedef signed short   i16;

/* ---- 固件地址（运行时）---- */
#define GX9_KEYS_BASE      0x062192ACu   /* 键状态结构真起点 */
#define GX9_KEYSRC_FUNC    0x0621935Au   /* keys+0x1E：功能键 ADC */
#define GX9_KEYSRC_DIAL    0x0621935Cu   /* keys+0x20：单窗口 ADC / 拨盘 */
#define GX9_KEYSRC_DIR     0x0621935Eu   /* keys+0x22：方向键 ADC */

#define GX9_FN_KEYMAP      0x841B57A2u   /* u32 fn(u16 adc) */
#define GX9_FN_KEYWIN      0x841B60F8u   /* u32 fn(u16 adc) */
#define GX9_FN_KEYDIR      0x841B5830u   /* u32 fn(u16 adc, u32 sticky) */

/* ---- 键位常量（与 NOVA plat.h 一致）---- */
enum {
    K_HALF  = 0x01, K_UP    = 0x08, K_DOWN = 0x10, K_RIGHT = 0x20,
    K_LEFT  = 0x40, K_FN2   = 0x80, K_PLAY = 0x100,
    K_AFAE  = 0x400, K_DISP = 0x800, K_MENU = 0x1000, K_MOVIE = 0x2000,
    K_DIAL  = 0x4000, K_FN1 = 0x80000
};

/* 拨盘状态（本模块自维护） */
typedef struct {
    u16 last_adc;      /* 上次读到的 keys+0x20 ADC 值 */
    u16 acc;           /* 累计转动量（正=顺时针），等价于 NOVA 的 ks+0x26/+0x2a 之和 */
    u32 last_mask;     /* 上次合成出的键位掩码，用于边沿检测 */
} gx9_keys_t;

/* 由平台层提供（NOVA 的 plat.h 里已有） */
extern u16  p_peek16(u32 addr);
extern u32  p_call(u32 fn, u32 a0, u32 a1, u32 a2, u32 a3);

/* 初始化：清拨盘状态。返回 0。 */
static int gx9_keys_init(gx9_keys_t *s)
{
    s->last_adc = p_peek16(GX9_KEYSRC_DIAL);
    s->acc = 0;
    s->last_mask = 0;
    return 0;
}

/* 合成当前键位掩码 —— 与固件 0x841B5DE6 的 orr 语义一致。
 * 三个转换函数都是纯函数（只读输入 + 常量表，无副作用），可安全调用。
 */
static u32 gx9_keys_raw(void)
{
    u32 m;
    m  = p_call(GX9_FN_KEYMAP | 1, p_peek16(GX9_KEYSRC_FUNC), 0, 0, 0);
    m |= p_call(GX9_FN_KEYWIN | 1, p_peek16(GX9_KEYSRC_DIAL), 0, 0, 0);
    m |= p_call(GX9_FN_KEYDIR | 1, p_peek16(GX9_KEYSRC_DIR), 0, 0, 0);
    return m;
}

/* 轮询一次：更新拨盘累计，返回键位掩码，并通过 *dial 交出转动量增量。
 *
 * 用法：NOVA 自己的任务周期里（建议 16~30 ms 一次）调用本函数，
 *       拿返回值当 key_after() 的 ks[0] 用，拿 *dial 替代 ks+0x26/+0x2a。
 *
 * 拨盘推算说明：GX9 的拨盘无原生累计值，这里用 keys+0x20 的 ADC 差量估算。
 *   ADC 是模拟量，静置时会有小幅抖动 —— 小于死区的差值直接丢弃。
 */
static u32 gx9_keys_poll(gx9_keys_t *s, int *dial)
{
    u16 adc = p_peek16(GX9_KEYSRC_DIAL);
    int d = (int)adc - (int)s->last_adc;
    s->last_adc = adc;

    /* 死区：ADC 静置抖动。20 是经验值，真机需校准。 */
    if (d > 20 || d < -20) {
        s->acc += (u16)(d > 0 ? 1 : -1);
        if (dial) *dial = (d > 0 ? 1 : -1);
    } else {
        if (dial) *dial = 0;
    }

    u32 m = gx9_keys_raw();
    s->last_mask = m;
    return m;
}

/* 本模块做不到的事，留一个显式的空实现让调用方知道边界：
 * NOVA 在菜单打开时会 ks[0]=ks[1]=0 让相机收不到按键。
 * 轮询是只读的，无法抑制。若确实需要，得另找写入点（目前未知）。
 */
static void gx9_keys_suppress(int on) { (void)on; }
