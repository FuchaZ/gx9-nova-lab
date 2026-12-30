/* test_fdl_gx9.c -- host test for the DRAFT GX9 FDL wrapper.
 *
 * It pins the parts that ARE established (addresses, argument order, the 50-byte cap, the RAM
 * window, read-only probing) and deliberately does not pretend to know the firmware's return
 * value.  The live FDLPROBE flight is what turns the shapes from [C] to [B].
 */
#include <stdio.h>
#include "s5_fw_fdl_gx9.h"

static int checks, fails;

static void ck(int ok, const char *what)
{
    checks++;
    if (!ok) { fails++; printf("FAIL  %s\n", what); }
}

static void equ(u32 got, u32 want, const char *what)
{
    checks++;
    if (got != want) {
        fails++;
        printf("FAIL  %s: got 0x%08X want 0x%08X\n", what, got, want);
    }
}
#define eqi equ

/* ---- layout stub */
static int  l_calls;
static u32  l_ctx, l_len, l_flags;
static const u8 *l_text;
static void *l_out;

static void layout_stub(u32 ctx, const u8 *utf8, u32 len, u32 flags, void *out)
{
    l_calls++;
    l_ctx = ctx;
    l_text = utf8;
    l_len = len;
    l_flags = flags;
    l_out = out;
    if (out) *(u32 *)out = 0x12345678u;
}

/* ---- draw stub */
static int d_calls;
static u32 d_ctx, d_a, d_t, d_b, d_c;

static void draw_stub(u32 ctx, u32 a, u32 t, u32 b, u32 c)
{
    d_calls++;
    d_ctx = ctx;
    d_a = a;
    d_t = t;
    d_b = b;
    d_c = c;
}

/* ---- read stub: only the FDL globals window is legal; 0x0F000000+ is a red line */
static int bad_read;

static u32 read_stub(u32 a)
{
    if (a >= 0x0F000000u) bad_read = 1;
    if (a >= 0x07DF2000u && a < 0x07DF3000u) return 0xA5A50000u | (a & 0xFFFFu);
    bad_read = 1;
    return 0u;
}

int main(void)
{
    u8 text[] = "LUT";
    u8 big[51] = { 0 };
    u32 out = 0;
    s5_fdl_style st;
    s5_fdl_probe p;
    int i;

    /* ---- the addresses (FDL doc, byte-level static study) */
    eqi(S5_GX9_FDL_TEXT_LAYOUT, 0x847FD316u, "layout entry");
    eqi(S5_GX9_FDL_TEXT_DRAW, 0x847FD962u, "draw entry");
    eqi(S5_GX9_FDL_SLOT_INDEX, 0x848018EEu, "slot index");
    eqi(S5_GX9_FDL_SLOT_FIND, 0x848018FAu, "slot find");
    eqi(S5_GX9_FDL_TABLE_WALK, 0x848019EAu, "table walk");
    eqi(S5_GX9_FDL_G_SLOT_TABLE, 0x07DF2A74u, "global slot table");
    eqi(S5_GX9_FDL_G_FONT_POOL, 0x07DF29FCu, "global font pool");
    eqi(S5_GX9_FDL_G_METRICS, 0x07DF2A64u, "global metrics");
    eqi(S5_GX9_FDL_G_ADJ58, 0x07DF2A58u, "global adjacent 58");
    eqi(S5_GX9_FDL_G_ADJ00, 0x07DF2A00u, "global adjacent 00");
    eqi(S5_GX9_FDL_MAX_TEXT, 50u, "text cap");

    /* ---- ctx range check */
    ck(s5_fdl_ctx_ok(0x04000000u) == 1, "0x04000000 is a valid ctx");
    ck(s5_fdl_ctx_ok(0x0EFFFFFCu) == 1, "the top aligned RAM word is valid");
    ck(s5_fdl_ctx_ok(0x03FFFFFCu) == 0, "below the RAM window is rejected");
    ck(s5_fdl_ctx_ok(0x0F000000u) == 0, "the OSD/font NAND window is rejected");
    ck(s5_fdl_ctx_ok(0x3FFFFFFCu) == 0, "above the RAM window is rejected");
    ck(s5_fdl_ctx_ok(0x40000000u) == 0, "the exclusive top is rejected");
    ck(s5_fdl_ctx_ok(0x04000002u) == 0, "an unaligned pointer is rejected");
    ck(s5_fdl_ctx_ok(0u) == 0, "null is rejected");

    s5_fdl_host_bind(layout_stub, draw_stub, read_stub);

    /* ---- layout: argument order and the 50-byte cap */
    l_calls = 0;
    ck(s5_fdl_text_layout(0x04000000u, text, 3u, 7u, &out) == 0, "layout call accepted");
    ck(l_calls == 1 && l_ctx == 0x04000000u && l_text == text && l_len == 3u
       && l_flags == 7u && l_out == &out, "layout forwarded (ctx, text, len, flags, out)");
    equ(out, 0x12345678u, "the stub wrote the caller's out buffer");

    l_calls = 0;
    ck(s5_fdl_text_layout(0x04000000u, big, 50u, 0u, &out) == 0, "50 bytes is accepted");
    ck(l_calls == 1 && l_len == 50u, "the 50-byte call reached the firmware stub");
    ck(s5_fdl_text_layout(0x04000000u, big, 51u, 0u, &out) == -1, "51 bytes is rejected");
    ck(s5_fdl_text_layout(0x04000000u, big, 0u, 0u, &out) == -1, "zero length is rejected");
    ck(s5_fdl_text_layout(0x04000000u, 0, 3u, 0u, &out) == -1, "null text is rejected");
    ck(s5_fdl_text_layout(0x04000000u, text, 3u, 0u, 0) == -1, "null out is rejected");
    ck(s5_fdl_text_layout(0x03FFFFFCu, text, 3u, 0u, &out) == -1, "bad ctx is rejected");
    ck(l_calls == 1, "rejected layout calls never reach the firmware stub");

    s5_fdl_host_bind(0, draw_stub, read_stub);
    ck(s5_fdl_text_layout(0x04000000u, text, 3u, 0u, &out) == -2, "unbound layout is a host error");
    s5_fdl_host_bind(layout_stub, draw_stub, read_stub);

    /* ---- draw: the four style fields in order */
    st.font_a = 11u; st.type = 22u; st.font_b = 33u; st.font_c = 44u;
    d_calls = 0;
    ck(s5_fdl_text_draw(0x04000000u, &st) == 0, "draw call accepted");
    ck(d_calls == 1 && d_ctx == 0x04000000u && d_a == 11u && d_t == 22u
       && d_b == 33u && d_c == 44u, "draw forwarded (ctx, fontA, type, fontB, fontC)");
    ck(s5_fdl_text_draw(0x03FFFFFCu, &st) == -1, "bad ctx draw is rejected");
    ck(s5_fdl_text_draw(0x04000000u, 0) == -1, "null style is rejected");
    ck(d_calls == 1, "rejected draw calls never reach the firmware stub");

    s5_fdl_host_bind(layout_stub, 0, read_stub);
    ck(s5_fdl_text_draw(0x04000000u, &st) == -2, "unbound draw is a host error");
    s5_fdl_host_bind(layout_stub, draw_stub, read_stub);

    /* ---- read-only probe */
    ck(s5_fdl_global(-1) == 0u && s5_fdl_global(S5_FDL_G_N) == 0u, "global index is bounds-safe");
    s5_fdl_probe_run(&p);
    for (i = 0; i < S5_FDL_G_N; i++) {
        eqi(p.g[i], s5_fdl_global(i), "probe reports the global address");
        ck(p.deref[i] == 1, "probe dereferenced the RAM global");
        eqi(p.w0[i], 0xA5A50000u | (p.g[i] & 0xFFFFu), "probe read the first word");
    }
    ck(bad_read == 0, "the probe never read outside the FDL globals window");
    ck(p.g[S5_FDL_G_SLOT_TABLE] == 0x07DF2A74u, "slot-table global address");

    printf("%d checks, %d failed\n", checks, fails);
    if (fails) {
        printf("FAIL\n");
        return 1;
    }
    printf("PASS -- FDL draft wrapper: addresses, args, 50-byte cap, RAM-only probe\n");
    return 0;
}
