/* s5_fw_fdl_gx9.h -- GX9 binding of Luminol's FDL vector-font engine (DRAFT, 2026-12-14).
 *
 * STATUS: [C] -- the entry points and the three globals are located by static reverse engineering
 * (docs/analysis/FDL-GX9接口逆向-2026-12-14.md), but their ARGUMENT SHAPES are inferred, not yet
 * proven on the camera.  The FDLPROBE flight reads the three globals once; only after that may the
 * layout/draw signatures below be treated as [B].  DO NOT LINK THIS FILE INTO THE PAYLOAD until the
 * probe has flown: the probe's job is to confirm the shapes this wrapper encodes.
 *
 * WHY IT IS NOT A THIN ADDRESS TABLE
 *   S5's FDL has text_create_path(desc, utf8) -> path and text_draw_path(desc, path, rgba).
 *   GX9 does not: 0x847FD316 is a LAYOUT call (ctx, utf8, len<=50, flags, out) and 0x847FD962 is a
 *   DRAW call (ctx, fontA, type, fontB, fontC).  There is no path object and no rgba argument, so
 *   the wrapper has to encode a different shape rather than rename S5 symbols.
 *
 * SAFETY
 *   - ctx and every dereferenced global must be a 4-byte-aligned pointer in 0x04000000..0x3FFFFFFF.
 *   - the probe only READS; it never touches 0x0F000000+ (the firmware's OSD/font NAND mapping).
 *   - text length is capped at 50 bytes, the bound observed around the layout entry.
 *
 * ABI
 *   The firmware is Thumb: entries are called through (addr | 1).  SoftFP applies only to float
 *   parameters; FDL takes integers and pointers, so no f32 bit-pattern trick is needed here.
 */
#ifndef S5_FW_FDL_GX9_H
#define S5_FW_FDL_GX9_H

#include "s5_fw_api_gx9.h"          /* u32 / u8 / i32 */

/* ---- entry points (postboot1) ------------------------------------------------------------ */
#define S5_GX9_FDL_TEXT_LAYOUT   0x847FD316u   /* (ctx, utf8, len<=50, flags, out) -> ?       */
#define S5_GX9_FDL_TEXT_DRAW     0x847FD962u   /* (ctx, fontA, type, fontB, fontC) -> ?       */
#define S5_GX9_FDL_EXT_JUDGE     0x848016F8u   /* .FDL/.BDF/.DIF extension test               */
#define S5_GX9_FDL_MAGIC_JUDGE   0x848017B6u   /* font magic test                             */
#define S5_GX9_FDL_SLOT_INDEX    0x848018EEu   /* ctx->[0] + id*0x44                          */
#define S5_GX9_FDL_SLOT_FIND     0x848018FAu   /* slot lookup / load, matches +0x34/+0x38     */
#define S5_GX9_FDL_TABLE_WALK    0x848019EAu   /* table walk, cap 0x20                        */

/* ---- globals the probe reads (all in RAM) ------------------------------------------------ */
#define S5_GX9_FDL_G_SLOT_TABLE  0x07DF2A74u   /* slot table / engine context                 */
#define S5_GX9_FDL_G_FONT_POOL   0x07DF29FCu   /* font buffer pool: +0/+4/+8/+0xC             */
#define S5_GX9_FDL_G_METRICS     0x07DF2A64u   /* metrics / slot size factor                  */
#define S5_GX9_FDL_G_ADJ58       0x07DF2A58u   /* inferred neighbour of the same struct       */
#define S5_GX9_FDL_G_ADJ00       0x07DF2A00u   /* inferred neighbour                          */

#define S5_GX9_FDL_MAX_TEXT      50u

typedef struct {
    u32 font_a;                 /* first font slot id / pointer the draw call resolves          */
    u32 type;                   /* draw type                                                   */
    u32 font_b;                 /* second / fallback font slot                                  */
    u32 font_c;                 /* third font slot                                              */
} s5_fdl_style;

/* 1 when ctx is a plausible, aligned RAM pointer the firmware could own. */
int  s5_fdl_ctx_ok(u32 ctx);

/* Layout `len` UTF-8 bytes into caller-provided `out`.  Returns 0 when the call was made,
 * -1 on a rejected argument, -2 when the host stub is not bound.  The firmware return value is
 * deliberately NOT interpreted: the static study did not establish it (FDL doc §7). */
int  s5_fdl_text_layout(u32 ctx, const u8 *utf8, u32 len, u32 flags, void *out);

/* Draw a laid-out string with the three font slots.  Same return convention as layout. */
int  s5_fdl_text_draw(u32 ctx, const s5_fdl_style *style);

/* The five global addresses, by index. */
enum {
    S5_FDL_G_SLOT_TABLE = 0,
    S5_FDL_G_FONT_POOL  = 1,
    S5_FDL_G_METRICS    = 2,
    S5_FDL_G_ADJ58      = 3,
    S5_FDL_G_ADJ00      = 4,
    S5_FDL_G_N          = 5
};
u32  s5_fdl_global(int which);

/* Read-only probe result: for each global, its address, the first word when it is a plausible
 * RAM pointer (0 otherwise), and whether the word was dereferenced. */
typedef struct {
    u32 g[S5_FDL_G_N];
    u32 w0[S5_FDL_G_N];
    u8  deref[S5_FDL_G_N];
} s5_fdl_probe;

void s5_fdl_probe_run(s5_fdl_probe *out);

/* ---- host-build hooks (never compiled into the payload) ---------------------------------- */
#ifdef S5_FW_HOST
typedef void (*t_fdl_layout)(u32, const u8 *, u32, u32, void *);
typedef void (*t_fdl_draw)(u32, u32, u32, u32, u32);
typedef u32  (*t_fdl_read32)(u32);
void s5_fdl_host_bind(t_fdl_layout layout, t_fdl_draw draw, t_fdl_read32 rd);
#endif

#endif /* S5_FW_FDL_GX9_H */
