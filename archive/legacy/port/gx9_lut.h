/* gx9_lut.h — GX9 平台的 LUT / tone / Photo Style 层
 *
 * 替代 NOVA 的 lut3d.c + pstyle.c 中的**地址相关部分**。
 * 纯数学与数据格式（lut3d_pack / tone_install / 42 字节记录）与机型无关，此处照搬；
 * 所有固件地址改为 GX9 实测值。
 *
 * 依据（全部 2026-12-06 实测，见 out/analysis-lut-section.md 与 out/analysis-ps-request.md）：
 *
 *   register image 大小          0x210C
 *   LUT section                  0x14E4，大小 0xC20（固件自己用 movw #0x2104 = 0x14E4+0xC20 收尾）
 *     +0x004 flags (u8)          strb 写入，实测 1 字节
 *     +0x006 value (u16)         strh 写入
 *     +0x008 mode  (u32)         str  写入，且固件硬编码 cmp #7
 *     +0x00C nodes 729×4         0xC + 729*4 = 0xB70，与签名区重合 ← 布局自洽
 *     +0xB70 signature (8 B)     add #0xB70 + memcpy 8
 *
 *   tone enable section          0x5C
 *   tone data section            0x68
 *     +0x06C widths  28 × u16    记录前 14 字节的 nibble 展开
 *     +0x0A4 bank1   28 × u16    记录后 28 字节
 *     +0x0DC bank2   28 × u16    同上
 *     结束 0x114                 = 0x68+4+56+56+56 ← 固件处理表里确实有 0x114
 *
 *   Photo Style 描述表           0x844CB6B4，59 行 × 0x18 {index, A, B, C, D, ev}
 *   tone record 区               0x844CAEFE，每行 2 个 42 字节槽，行间隔 0x54
 *   settings 结构                0x0634FCB8
 *     +0xFB0  Photo Style 索引（**不要写**，写错会让固件切风格）
 *     +0xFBC  u16 位图；bit6 (0x40) = Photo Style 待重算 ← 固件自己的 PS 模块读它
 *
 * ⚠️ 与 GX80 的差异（必须注意）：
 *   - 行数 59（GX80 是 45），所以 NOVA 的 ROW_K0/FAMILY 映射表**不能照搬**。
 *     本文件只提供底层行操作；高层「style → row」映射需按 GX9 表重新推导（未完成）。
 *   - 触发是 **bit6**，不是 GX80 的「写 u32 = 1」。
 *   - image 指针要从结构里取，见 port/gx9_ip_trampoline.s。
 *
 * 依赖：NOVA 的 plat.h（p_peek8/16/32、p_poke8/16/32、p_memcpy）。
 * 未在真机验证。
 */
#pragma once
#include "plat.h"

/* ---------------------------------------------------------------- 常量 */
#define GX9_IMAGE_SIZE      0x210Cu

#define GX9_LUT3D_SEC       0x14E4u
#define GX9_LUT3D_SIZE      0x0C20u
#define GX9_LUT3D_NODES     729u
#define GX9_LUT3D_FLAGS     0x04u    /* u8  */
#define GX9_LUT3D_VALUE     0x06u    /* u16 */
#define GX9_LUT3D_MODE      0x08u    /* u32；7 = custom */
#define GX9_LUT3D_NODES_AT  0x0Cu
#define GX9_LUT3D_SIG       0xB70u

#define GX9_TONE_ENABLE_SEC 0x5Cu
#define GX9_TONE_DATA_SEC   0x68u
#define GX9_TONE_WIDTHS     0x06Cu    /* 28 × u16 */
#define GX9_TONE_BANK1      0x0A4u    /* 28 × u16 */
#define GX9_TONE_BANK2      0x0DCu    /* 28 × u16 */

#define GX9_PS_TABLE        0x844CB6B4u
#define GX9_PS_ROWS         59u
#define GX9_PS_ROW_STRIDE   0x18u

#define GX9_PS_REC_BASE     0x844CAEFEu   /* row 0 的第一个 42 字节槽 */
#define GX9_PS_REC_STRIDE   0x54u         /* 每行的记录区跨度 = 2 × 42 */

#define GX9_SETTINGS        0x0634FCB8u
#define GX9_PS_INDEX_OFF    0x0FB0u       /* u8，**只读** */
#define GX9_PS_REQUEST_OFF  0x0FBCu       /* u16 位图 */
#define GX9_PS_REQ_BIT6     0x0040u       /* Photo Style 待重算 */

#define GX9_PS_RECALC       0x84003AB3u   /* void(u32 style_row, u32 param_block)，同步重算（可选） */

/* ---------------------------------------------------------------- 小工具 */
static inline u8 *gx9_sec(u8 *image) { return image + GX9_LUT3D_SEC; }

/* ---------------------------------------------------------------- 3D LUT 打包
 *
 * 与 NOVA lut3d.c 逐行相同：729 节点按 8 个子格的奇偶面分组写入，
 * 每个节点 4 字节：{u16 a=Y, u16 (c=Cb | b=Cr<<6)}。
 * 子格顺序是硬件固定的（NOVA 在 GX80 上实测），GX9 沿用（轴序仍是 C 级假设）。
 */
static const u8 gx9_grp_order[8] = { 0, 4, 1, 2, 5, 6, 3, 7 };

static void gx9_lut_pack(u16 *packed, const u8 *lut)
{
    u32 n = 0, d, g, i, j, k;
    for (d = 0; d < 8; d++) {
        u32 pb = d & 1, pc = (d >> 1) & 1, pa = (d >> 2) & 1;
        for (g = 0; g < 8; g++) {
            u32 want = gx9_grp_order[g];
            for (i = pa; i <= 8; i += 2)
                for (k = pc; k <= 8; k += 2)
                    for (j = pb; j <= 8; j += 2) {
                        u32 m = ((i == 8) << 2) | ((j == 8) << 1) | (k == 8);
                        const u8 *e;
                        if (m != want) continue;
                        e = lut + ((i * 9 + k) * 9 + j) * 3;
                        packed[2 * n]     = (u16)(e[0] & 63);
                        packed[2 * n + 1] = (u16)((e[2] & 63) | ((u32)(e[1] & 63) << 6));
                        n++;
                    }
        }
    }
}

static void gx9_sig_write(u8 *sec, u32 serial)
{
    sec[GX9_LUT3D_SIG + 0] = (u8)serial;
    sec[GX9_LUT3D_SIG + 1] = (u8)(serial >> 8);
    sec[GX9_LUT3D_SIG + 2] = (u8)(serial >> 16);
    sec[GX9_LUT3D_SIG + 3] = 'L';
    *(volatile u16 *)(sec + GX9_LUT3D_SIG + 4) = (u16)(0x5800u | (serial >> 24));
    *(volatile u16 *)(sec + GX9_LUT3D_SIG + 6) = 0x4C33u;   /* "3L" */
}

/* 把已打包的表写进 image。serial 必须随表内容变化（固件按签名判断是否重载节点）。 */
static void gx9_lut_apply_packed(u8 *image, const u16 *packed, u32 serial)
{
    u8 *sec = gx9_sec(image);
    u32 *dst = (u32 *)(sec + GX9_LUT3D_NODES_AT);
    const u32 *src = (const u32 *)packed;
    u32 i;
    for (i = 0; i < GX9_LUT3D_NODES; i++) dst[i] = src[i];
    sec[GX9_LUT3D_FLAGS] = 0x05;                              /* 与固件 mode 7 的 ROM 行一致 */
    *(volatile u16 *)(sec + GX9_LUT3D_VALUE) = 0;
    *(volatile u32 *)(sec + GX9_LUT3D_MODE) = 7;              /* 7 = custom */
    gx9_sig_write(sec, serial);
}

static void gx9_lut_install(u8 *image, const u8 *lut, u32 serial)
{
    u8 *sec = gx9_sec(image);
    gx9_lut_pack((u16 *)(sec + GX9_LUT3D_NODES_AT), lut);
    sec[GX9_LUT3D_FLAGS] = 0x05;
    *(volatile u16 *)(sec + GX9_LUT3D_VALUE) = 0;
    *(volatile u32 *)(sec + GX9_LUT3D_MODE) = 7;
    gx9_sig_write(sec, serial);
}

/* flags 覆盖：0x05 = 正常，0x07 = 绝对输出（去饱和用），0x0F = 增量模式（LIKELY，未验） */
static void gx9_lut_set_flags(u8 *image, u8 flags) { image[GX9_LUT3D_SEC + GX9_LUT3D_FLAGS] = flags; }

static void gx9_lut_disable(u8 *image)
{
    u8 *sec = gx9_sec(image);
    sec[GX9_LUT3D_FLAGS] = 0;
    *(volatile u16 *)(sec + GX9_LUT3D_VALUE) = 0;
    *(volatile u32 *)(sec + GX9_LUT3D_MODE) = 0;
}

/* ---------------------------------------------------------------- tone record（V-Log L 等）
 *
 * 42 字节记录：前 14 字节 = 28 个宽度 nibble（低 nibble 先），后 28 字节 = 逐段增量。
 * 实测 GX9 的 row 0 槽 0 是 AA×14 + 21×28（Standard），格式与 GX80 完全一致。
 * 两个 bank 写同一份增量（固件在两条源记录相同时就是这么做的）。
 */
static void gx9_tone_install(u8 *image, const u8 *rec)
{
    u32 i;
    for (i = 0; i < 28; i++) {
        u32 nib = (rec[i >> 1] >> ((i & 1) * 4)) & 15;
        *(volatile u16 *)(image + GX9_TONE_WIDTHS + 2 * i) = (u16)nib;
        *(volatile u16 *)(image + GX9_TONE_BANK1  + 2 * i) = rec[14 + i];
        *(volatile u16 *)(image + GX9_TONE_BANK2  + 2 * i) = rec[14 + i];
    }
}

/* ---------------------------------------------------------------- Photo Style 表
 *
 * 行格式 {index, A, B, C, D, ev}，每项 u32（linked 指针）。
 * 固件读表时有填充规则：B/C/D 为空则回落到前一个非空项。
 */
static void gx9_ps_row_ptrs(u32 row, u32 out[4])
{
    u32 b;
    if (row >= GX9_PS_ROWS || p_peek32(GX9_PS_TABLE + GX9_PS_ROW_STRIDE * row) != row) row = 0;
    b = GX9_PS_TABLE + GX9_PS_ROW_STRIDE * row;
    {
        u32 A = p_peek32(b + 4), B = p_peek32(b + 8),
            C = p_peek32(b + 12), D = p_peek32(b + 16);
        out[0] = A;
        out[1] = B ? B : A;
        out[2] = C ? C : A;
        out[3] = D ? D : (C ? C : (B ? B : A));
    }
}

/* 每行两个 42 字节备份槽（与 NOVA 同样的做法：固件按「指针未变」跳过重算，
 * 所以每次安装都要给出与上次不同的指针）。59 行 × 2 × 44 ≈ 5.1 KiB。
 * ⚠️ 必须放在 NOVA 自己的 RAM，不能放 FAR（GX9 没有 GX80 那个 FAR 区）。 */
typedef struct {
    u8  buf[GX9_PS_ROWS][2][44];
    u8  flip[GX9_PS_ROWS];
} gx9_ps_ctx;

/* which: bit0=A bit1=B bit2=C bit3=D */
static int gx9_ps_install_curve(gx9_ps_ctx *ctx, u32 row, const u8 rec[42], int which)
{
    u32 b, i, k;
    int slot;
    if (row >= GX9_PS_ROWS || !(which & 15)) return -1;
    b = GX9_PS_TABLE + GX9_PS_ROW_STRIDE * row;
    if (p_peek32(b) != row) return -2;              /* 表被别的东西改过 → 拒绝 */
    slot = ctx->flip[row] ^= 1;
    for (i = 0; i < 42; i++) ctx->buf[row][slot][i] = rec[i];
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    for (k = 0; k < 4; k++)
        if (which & (1 << k)) p_poke32(b + 4 + 4 * k, (u32)ctx->buf[row][slot]);
    return 0;
}

/* ---------------------------------------------------------------- 原厂表（59 行，linked 指针）
 *
 * 逐字节从 out/fw15/program.bin 的 0x844CB6B4 导出（2026-12-06）。
 * 注意指针是 **linked 值**（0x044Cxxxx），与固件表内一致；不要加 0x80000000。
 *
 * ⚠️ 不能假设「每行槽 0 就是本行原厂值」：实测有 19 行（0、6、7、26、30-34、45-54）
 * 的 A 指针指向同一份记录 0x044CAEFE，还有多行共享 0x044CB4BC / 0x044CB564 / 0x044CB60C。
 * 所以恢复必须用这张原表，不能就地猜。
 */
static const u32 gx9_ps_rom_desc[GX9_PS_ROWS][6] = {
    0x00000000, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /*  0 */
    0x00000001, 0x044caf52, 0x044caf7c, 0x00000000, 0x00000000, 0x00000000,   /*  1 */
    0x00000002, 0x044cafa6, 0x044cafd0, 0x00000000, 0x00000000, 0x00000000,   /*  2 */
    0x00000003, 0x044caffa, 0x044cb024, 0x00000000, 0x00000000, 0x00000000,   /*  3 */
    0x00000004, 0x044cb04e, 0x044cb078, 0x00000000, 0x00000000, 0x00000000,   /*  4 */
    0x00000005, 0x044cb0a2, 0x044cb0cc, 0x00000000, 0x00000000, 0x00000000,   /*  5 */
    0x00000006, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /*  6 */
    0x00000007, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /*  7 */
    0x00000008, 0x044cb4bc, 0x044cb4bc, 0x00000000, 0x00000000, 0x00000000,   /*  8 */
    0x00000009, 0x044caf52, 0x044caf7c, 0x044cb14a, 0x044caf7c, 0x00550000,   /*  9 */
    0x0000000a, 0x044cafa6, 0x044cafd0, 0x044cb174, 0x044cafd0, 0x00550000,   /* 10 */
    0x0000000b, 0x044caffa, 0x044cb024, 0x044cb19e, 0x044cb024, 0x00550000,   /* 11 */
    0x0000000c, 0x044cb04e, 0x044cb078, 0x044cb1c8, 0x044cb078, 0x00550000,   /* 12 */
    0x0000000d, 0x044cb0a2, 0x044cb0cc, 0x044cb1f2, 0x044cb0cc, 0x00550000,   /* 13 */
    0x0000000e, 0x044caf52, 0x044caf7c, 0x044cb270, 0x044caf7c, 0x00ab0000,   /* 14 */
    0x0000000f, 0x044cafa6, 0x044cafd0, 0x044cb29a, 0x044cafd0, 0x00ab0000,   /* 15 */
    0x00000010, 0x044caffa, 0x044cb024, 0x044cb2c4, 0x044cb024, 0x00ab0000,   /* 16 */
    0x00000011, 0x044cb04e, 0x044cb078, 0x044cb2ee, 0x044cb078, 0x00ab0000,   /* 17 */
    0x00000012, 0x044cb0a2, 0x044cb0cc, 0x044cb318, 0x044cb0cc, 0x00ab0000,   /* 18 */
    0x00000013, 0x044caf52, 0x044caf7c, 0x044cb396, 0x044caf7c, 0x01000000,   /* 19 */
    0x00000014, 0x044cafa6, 0x044cafd0, 0x044cb3c0, 0x044cafd0, 0x01000000,   /* 20 */
    0x00000015, 0x044caffa, 0x044cb024, 0x044cb3ea, 0x044cb024, 0x01000000,   /* 21 */
    0x00000016, 0x044cb04e, 0x044cb078, 0x044cb414, 0x044cb078, 0x01000000,   /* 22 */
    0x00000017, 0x044cb0a2, 0x044cb0cc, 0x044cb43e, 0x044cb0cc, 0x01000000,   /* 23 */
    0x00000018, 0x044cb564, 0x044cb564, 0x00000000, 0x00000000, 0x00000000,   /* 24 */
    0x00000019, 0x044cb60c, 0x044cb60c, 0x00000000, 0x00000000, 0x00000000,   /* 25 */
    0x0000001a, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 26 */
    0x0000001b, 0x044cb4bc, 0x044cb4bc, 0x044cb4e6, 0x044cb4bc, 0x00550000,   /* 27 */
    0x0000001c, 0x044cb4bc, 0x044cb4bc, 0x044cb510, 0x044cb4bc, 0x00ab0000,   /* 28 */
    0x0000001d, 0x044cb4bc, 0x044cb4bc, 0x044cb53a, 0x044cb4bc, 0x01000000,   /* 29 */
    0x0000001e, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 30 */
    0x0000001f, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 31 */
    0x00000020, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 32 */
    0x00000021, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 33 */
    0x00000022, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 34 */
    0x00000023, 0x044cb0f6, 0x044cb0f6, 0x00000000, 0x00000000, 0x00000000,   /* 35 */
    0x00000024, 0x044cb0f6, 0x044cb0f6, 0x044cb21c, 0x044cb0f6, 0x00550000,   /* 36 */
    0x00000025, 0x044cb0f6, 0x044cb0f6, 0x044cb342, 0x044cb0f6, 0x00ab0000,   /* 37 */
    0x00000026, 0x044cb0f6, 0x044cb0f6, 0x044cb468, 0x044cb0f6, 0x01000000,   /* 38 */
    0x00000027, 0x044cb564, 0x044cb564, 0x044cb58e, 0x044cb564, 0x00550000,   /* 39 */
    0x00000028, 0x044cb564, 0x044cb564, 0x044cb5b8, 0x044cb564, 0x00ab0000,   /* 40 */
    0x00000029, 0x044cb564, 0x044cb564, 0x044cb5e2, 0x044cb564, 0x01000000,   /* 41 */
    0x0000002a, 0x044cb60c, 0x044cb60c, 0x044cb636, 0x044cb60c, 0x00550000,   /* 42 */
    0x0000002b, 0x044cb60c, 0x044cb60c, 0x044cb660, 0x044cb60c, 0x00ab0000,   /* 43 */
    0x0000002c, 0x044cb60c, 0x044cb60c, 0x044cb68a, 0x044cb60c, 0x01000000,   /* 44 */
    0x0000002d, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 45 */
    0x0000002e, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 46 */
    0x0000002f, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 47 */
    0x00000030, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 48 */
    0x00000031, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 49 */
    0x00000032, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 50 */
    0x00000033, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 51 */
    0x00000034, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 52 */
    0x00000035, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 53 */
    0x00000036, 0x044caefe, 0x00000000, 0x00000000, 0x00000000, 0x00000000,   /* 54 */
    0x00000037, 0x044cb120, 0x044cb120, 0x00000000, 0x00000000, 0x00000000,   /* 55 */
    0x00000038, 0x044cb120, 0x044cb120, 0x044cb246, 0x044cb120, 0x00550000,   /* 56 */
    0x00000039, 0x044cb120, 0x044cb120, 0x044cb36c, 0x044cb120, 0x00ab0000,   /* 57 */
    0x0000003a, 0x044cb120, 0x044cb120, 0x044cb492, 0x044cb120, 0x01000000,   /* 58 */
};

/* 精确还原一行到原厂（用上表的常量，不依赖「槽 0 是本行原值」这个错误假设）。 */
static void gx9_ps_restore_row(u32 row)
{
    u32 b, k;
    if (row >= GX9_PS_ROWS) return;
    b = GX9_PS_TABLE + GX9_PS_ROW_STRIDE * row;
    if (p_peek32(b) != gx9_ps_rom_desc[row][0]) return;   /* 行号被改过 → 不碰 */
    for (k = 1; k < 6; k++)
        if (p_peek32(b + 4 * k) != gx9_ps_rom_desc[row][k])
            p_poke32(b + 4 * k, gx9_ps_rom_desc[row][k]);
}

static void gx9_ps_restore_all_rows(void)
{
    u32 r;
    for (r = 0; r < GX9_PS_ROWS; r++) gx9_ps_restore_row(r);
}

/* 1 = 该行仍是原厂值 */
static int gx9_ps_row_is_rom(u32 row)
{
    u32 b, k;
    if (row >= GX9_PS_ROWS) return 0;
    b = GX9_PS_TABLE + GX9_PS_ROW_STRIDE * row;
    for (k = 0; k < 6; k++)
        if (p_peek32(b + 4 * k) != gx9_ps_rom_desc[row][k]) return 0;
    return 1;
}

/* ---------------------------------------------------------------- 触发重算
 *
 * bit6 = Photo Style 待重算。固件自己的 PS 模块（0x84003CA8）读它。
 * 不要碰 bit0（主状态机门控）、bit1/bit2（处理阶段）。
 */
static void gx9_ps_request_recalc(void)
{
    u16 v = *(volatile u16 *)(GX9_SETTINGS + GX9_PS_REQUEST_OFF);
    *(volatile u16 *)(GX9_SETTINGS + GX9_PS_REQUEST_OFF) = (u16)(v | GX9_PS_REQ_BIT6);
}

/* 可选：同步重算（在调用者上下文里立刻跑完整重算）。
 * ⚠️ 优先用上面那个 bit；只有在验证「bit 没生效」时才用它。
 * 签名与固件一致：0x84003AB2(r0 = style_row, r1 = out_block)，Thumb 入口 +1。
 *
 * ⚠️⚠️ 第二个参数不是标量，是**输出块指针**（独立反汇编，上游作者 2026-12-11 核对）：
 *   0x04003AB2  push {r4,r5,lr} / mov r4,r1 / ... / mov r2,r4 / bl 0x04003120
 *   0x04003120  mov r4,r2 / str r6,[r4] / str.w r6,[r4,#0x100] / strh r0,[r4,#4] / strh.w r0,[r4,#0x106]
 * 即被调用者会往 [r1]、[r1+0x100]、[r1+0x106] 写几百字节。传 0 = 写地址 0 = data abort。
 * 所以必须给一块 >= 0x108 字节的可写缓冲。用 static（.bss）而不是栈：payload 的栈很紧。 */
#define GX9_PS_OUT_BYTES  0x108u
static void gx9_ps_recalc_now(u32 style_row)
{
    static u32 out_block[GX9_PS_OUT_BYTES / 4u];
    ((void (*)(u32, void *))GX9_PS_RECALC)(style_row, (void *)out_block);
}

/* ---------------------------------------------------------------- 自检
 *
 * 在改动任何东西之前跑一次：确认表、记录区、settings 三处都与预期一致。
 * 返回 0 = 全部通过；<0 = 有检查失败（此时应放弃启用任何功能）。
 */
static int gx9_lut_selftest(void)
{
    u32 r;
    for (r = 0; r < GX9_PS_ROWS; r++) {
        if (p_peek32(GX9_PS_TABLE + GX9_PS_ROW_STRIDE * r) != r) return -1;   /* 行号不符 */
    }
    /* row 0 的 A 指针必须落在记录区内 */
    {
        u32 a = p_peek32(GX9_PS_TABLE + 4);
        if (a < GX9_PS_REC_BASE || a >= GX9_PS_REC_BASE + GX9_PS_REC_STRIDE * GX9_PS_ROWS) return -2;
    }
    /* Standard 记录：前 14 字节全 AA、后 28 字节全 21（实测） */
    if (p_peek8(GX9_PS_REC_BASE + 0) != 0xAA || p_peek8(GX9_PS_REC_BASE + 13) != 0xAA) return -3;
    if (p_peek8(GX9_PS_REC_BASE + 14) != 0x21 || p_peek8(GX9_PS_REC_BASE + 41) != 0x21) return -4;
    /* settings 结构可读（service mode 下为 0，正常模式非 0） */
    if (p_peek32(GX9_SETTINGS) == 0xFFFFFFFFu) return -5;
    return 0;
}
