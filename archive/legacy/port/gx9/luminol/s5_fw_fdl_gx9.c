/* s5_fw_fdl_gx9.c -- the GX9 FDL wrapper (DRAFT, [C]).  See s5_fw_fdl_gx9.h for the status.
 *
 * This file is compile-tested on the host and for the ARM target, but it is NOT linked into
 * GX9LDR_NAVV4.BIN: the argument shapes must be confirmed by the FDLPROBE flight first.
 */
#include "s5_fw_fdl_gx9.h"

#define FDL_RAM_LO 0x04000000u
/* 0x0F000000+ is the firmware's OSD/font NAND mapping (red line): never dereference it.  The
 * payload's own .bss sits far below 0x04000000, so this window is only for firmware RAM pointers
 * such as the EGL context and the three FDL globals. */
#define FDL_RAM_HI 0x0F000000u

static int ptr_ok(u32 p)
{
    return p >= FDL_RAM_LO && p < FDL_RAM_HI && (p & 3u) == 0u;
}

int s5_fdl_ctx_ok(u32 ctx)
{
    return ptr_ok(ctx);
}

#ifdef S5_FW_HOST
static t_fdl_layout g_layout;
static t_fdl_draw   g_draw;
static t_fdl_read32 g_read32;

void s5_fdl_host_bind(t_fdl_layout layout, t_fdl_draw draw, t_fdl_read32 rd)
{
    g_layout = layout;
    g_draw = draw;
    g_read32 = rd;
}

static u32 rd32(u32 a)
{
    return g_read32 ? g_read32(a) : 0u;
}
#else
typedef void (*t_fdl_layout)(u32, const u8 *, u32, u32, void *);
typedef void (*t_fdl_draw)(u32, u32, u32, u32, u32);

#define FDL_LAYOUT ((t_fdl_layout)(S5_GX9_FDL_TEXT_LAYOUT | 1u))
#define FDL_DRAW   ((t_fdl_draw)(S5_GX9_FDL_TEXT_DRAW | 1u))

static u32 rd32(u32 a)
{
    return *(volatile u32 *)a;
}
#endif

int s5_fdl_text_layout(u32 ctx, const u8 *utf8, u32 len, u32 flags, void *out)
{
    if (!ptr_ok(ctx) || !utf8 || !out || len == 0u || len > S5_GX9_FDL_MAX_TEXT) return -1;
#ifdef S5_FW_HOST
    if (!g_layout) return -2;
    g_layout(ctx, utf8, len, flags, out);
#else
    FDL_LAYOUT(ctx, utf8, len, flags, out);
#endif
    return 0;
}

int s5_fdl_text_draw(u32 ctx, const s5_fdl_style *style)
{
    if (!ptr_ok(ctx) || !style) return -1;
#ifdef S5_FW_HOST
    if (!g_draw) return -2;
    g_draw(ctx, style->font_a, style->type, style->font_b, style->font_c);
#else
    FDL_DRAW(ctx, style->font_a, style->type, style->font_b, style->font_c);
#endif
    return 0;
}

static const u32 g_fdl_global[S5_FDL_G_N] = {
    S5_GX9_FDL_G_SLOT_TABLE,
    S5_GX9_FDL_G_FONT_POOL,
    S5_GX9_FDL_G_METRICS,
    S5_GX9_FDL_G_ADJ58,
    S5_GX9_FDL_G_ADJ00
};

u32 s5_fdl_global(int which)
{
    return (which >= 0 && which < (int)S5_FDL_G_N) ? g_fdl_global[which] : 0u;
}

void s5_fdl_probe_run(s5_fdl_probe *out)
{
    int i;
    if (!out) return;
    for (i = 0; i < (int)S5_FDL_G_N; i++) {
        u32 a = g_fdl_global[i];
        out->g[i] = a;
        out->deref[i] = 0;
        out->w0[i] = 0;
        if (ptr_ok(a)) {
            out->w0[i] = rd32(a);
            out->deref[i] = 1;
        }
    }
}
