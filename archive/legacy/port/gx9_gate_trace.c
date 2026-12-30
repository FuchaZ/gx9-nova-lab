/* gx9_gate_trace.c — 三键门 trace（RAM-only 原型）
 *
 * hook：0x83F79020（原 3cf2ccfe = bl 0x841B5DBC）→ bl 0x84770000
 * 日志：0x84771000，22 个 u32
 *   [0] magic 'GXT1' = 0x31545847
 *   [1..3] pre ADC A/B/C
 *   [4] pre bit5 raw @ 0x7F093080
 *   [5] pre bit2 raw @ 0x7F088010
 *   [6] pre scan ctx[0] @ 0x062191A8
 *   [7] 原函数 0x841B5DBC 返回值（预期 0x200）
 *   [8] pre media success @ 0x05ECA8D0
 *   [9] pre converter-2 @ 0x05ECAC60
 *   [10..12] post ADC A/B/C（循环后）
 *   [13] post bit5 raw
 *   [14] post bit2 raw
 *   [15] post scan ctx[0]
 *   [16] post media success
 *   [17] post converter-2
 *   [18] end magic 'GXT2' = 0x32545847
 *   [19] rc2
 *   [20] 实际等了几个 100 ms
 *   [21] valid（1 = 循环内 ADC 进入三键区间）
 *
 * 2026-12-06 修正：不再用 `volatile u32 *log` 局部指针。之前编译器在调用原函数后
 * 把日志基址换成了 r5（media 指针），post 块写到了错误地址。现在每条写都用
 * LOGW() 展开成“绝对常量地址 + 偏移”，不依赖寄存器保持。
 */
typedef unsigned char  u8;
typedef unsigned short u16;
typedef unsigned int   u32;

#define TRACE_LOG    0x84771000u
#define TRACE_MAGIC  0x31545847u     /* 'GXT1' */
#define TRACE_END    0x32545847u     /* 'GXT2' */
#define TRACE_ORIG   0x841B5DBCu
#define TRACE_STEP_MS 100u
#define TRACE_ITERS   20u

#define LOGW(i, v) do { \
    u32 _lv = (u32)(v); \
    __asm__ volatile( \
        "movw r3, #0x1000\n\t" \
        "movt r3, #0x8477\n\t" \
        "str %0, [r3, #%c1]" \
        :: "r"(_lv), "i"((u32)(i) * 4u) : "r3", "memory"); \
} while (0)

__attribute__((section(".text.entry"), noinline))
int gx9_trace_entry(void)
{
    LOGW(0, TRACE_MAGIC);
    LOGW(1, *(volatile u16 *)0x0621935Au);
    LOGW(2, *(volatile u16 *)0x0621935Cu);
    LOGW(3, *(volatile u16 *)0x0621935Eu);
    LOGW(4, *(volatile u16 *)0x7F093080u);
    LOGW(5, *(volatile u16 *)0x7F088010u);
    LOGW(6, *(volatile u32 *)0x062191A8u);
    LOGW(8, *(volatile u32 *)0x05ECA8D0u);
    LOGW(9, *(volatile u8  *)0x05ECAC60u);

    int rc = ((int (*)(void))(TRACE_ORIG | 1u))();
    LOGW(7, rc);

    /* 原函数返回后，每 100 ms 读一次 ADC，最多 2 s */
    u32 a = 0, b = 0, c = 0, it = 0;
    for (it = 0; it < TRACE_ITERS; it++) {
        ((void (*)(u32))(0x841B2F34u | 1u))(TRACE_STEP_MS);
        a = *(volatile u16 *)0x0621935Au;
        b = *(volatile u16 *)0x0621935Cu;
        c = *(volatile u16 *)0x0621935Eu;
        if (a >= 0x14Bu && a <= 0x1BBu &&
            b <= 0x038u &&
            c >= 0x080u && c <= 0x0F0u)
            break;
    }
    int ok = (a >= 0x14Bu && a <= 0x1BBu &&
              b <= 0x038u &&
              c >= 0x080u && c <= 0x0F0u);

    LOGW(10, a);
    LOGW(11, b);
    LOGW(12, c);
    LOGW(13, *(volatile u16 *)0x7F093080u);
    LOGW(14, *(volatile u16 *)0x7F088010u);
    LOGW(15, *(volatile u32 *)0x062191A8u);
    LOGW(16, *(volatile u32 *)0x05ECA8D0u);
    LOGW(17, *(volatile u8  *)0x05ECAC60u);
    LOGW(18, TRACE_END);
    LOGW(19, rc);
    LOGW(20, it + 1u);
    LOGW(21, ok);
    return rc;
}
