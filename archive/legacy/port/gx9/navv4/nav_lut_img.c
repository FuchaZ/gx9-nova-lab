/* nav_lut_img.c -- the IMAGE side of the LUT feature: fill the IP 3D LUT section and hook the
 * builder that owns it.
 *
 * SPLIT: nav_lut.c (menu side) owns the card file, the names and the selection; this file owns the
 * section write and the hook.  Both sides see only nav_lut.h.
 *
 * WHERE THE LUT LIVES (evidence: out/analysis-lut-section.md, GX9-地址表-v0.md §2.1-2.2):
 *   image + 0x14E4  section start (5x movw #0x14E4)
 *   +0x000 u32 unit         builder-owned, never written here
 *   +0x004 u8  flags        mode 7: CFG LUTFLAGS (default 0x07; 0x05 selectable)
 *   +0x006 u16 value        0 for every ROM/custom mode
 *   +0x008 u32 mode         7 = custom, nodes come from this section
 *   +0x00C     729 nodes x {u16 a, u16 bc}
 *   +0xB70 u8[8] signature  8 bytes; the firmware reloads the nodes only when it changes
 *   section ends at 0x14E4 + 0xC20 = 0x2104 (one movw #0x2104 proves the size)
 *
 * The layout is field-for-field the GX80 one, so the packing below is lut3d.c's lut3d_pack():
 * node (iy,icb,icr) -> a = Y (6 bit), bc = (Cr << 6) | Cb, walked in the hardware lattice order
 * (core, a-face, c-face, b-face, ac-edge, ab-edge, bc-edge, corner).
 *
 * WHERE THE IMAGE COMES FROM (GX9-地址表-v0.md §2.1-2.2, disassembled line by line):
 *   hook site 0x841BAFC0 is `bl 0x841BA9EC` inside 0x841BAFA6 (bytes ff f7 14 fd):
 *       0x841BA9EC  push.w {...} ; add.w r4, r0, #0xd8 ; ... ; ldr.w r1, [r4, #0x2e8]
 *       0x841BAA02  movs r0, #1 ; bl 0x8405056c   <- image = lookup(1, *(u32*)(struct+0xd8+0x2e8))
 *   0x8405056C(kind=1, idx) = 0x0739D888 + idx * 0x210C (0x210C = one whole register image).
 *   The builder runs on event 0x304, not every frame, and it clears 0x14E4 first (0x8403EB42),
 *   so this hook is the right place: it runs after the clear.
 *
 * The patch target is the 0x04xxxxxx alias of 0x841BAFC0.  keyswallow proved that alias works
 * (patching 0x041B4EE4 changed code running at 0x841B4EE4), and the distance to the payload
 * (~3.2 MB) is inside the +/-16 MB BL range, so a plain BL reaches the trampoline.
 *
 * CONTRACT WITH nav_lut_tramp.S:
 *   nav_lut_push_hook() replaces the bl at 0x841BAFC0; it keeps the builder's r0 (the struct
 *   pointer), calls the real builder through a register branch, then calls
 *   nav_lut_after_build(struct) which does the image lookup and nav_lut_apply().
 */
#include "plat_gx9.h"
#include "nav_lut.h"
#include "smp_cache.h"

#define LUT_SEC        0x14E4u
#define LUT_MODE_OFF   0x08u
#define LUT_FLAGS_DEFAULT 0x07u
#define LUT_SIG        0xB70u
/* kind=0 slot 0: the normal template the AVIO dump showed (unit=0, section
 * mode=0, non-zero signature).  LUTWRITE writes its LUT section. */
#define LUT_IMG_KIND0  0x0738D028u
#define LUT_IMG_KIND1  0x0739D888u

#define IP_SITE        0x041BAFC0u          /* 0x04 alias of 0x841BAFC0 */
#define IP_SITE_ORIG   0xFD14F7FFu          /* ff f7 14 fd = "bl 0x841BA9EC" (little-endian u32) */
#define IP_STRUCT_IDX  0x3C0u               /* 0xd8 (builder's r4 base) + 0x2e8 */
#define IP_LOOKUP      0x8405056Cu          /* (kind, idx) -> register image */

/* The payload is linked at 0x00A13000 (port/gx9/nova_payload_gx9.ld) and the hook is at
 * 0x041BAFC0, i.e. 58 MB apart -- far outside the +/-16 MB a Thumb BL can reach.  So the hook
 * jumps to a 12-byte RELAY inside the image tail: 0x84758000..0x847F0000 is 608 KiB of FF (three
 * independent checks in GX9-地址表-v0.md §6.0, and the loader blob used to live there), 5.9 MB from
 * the hook, well inside BL range.  The relay branches to the payload through a register, which has
 * no range limit.
 *
 *   +0x00  df f8 04 c0   ldr.w r12, [pc, #4]      (pc = +4, +4 -> the word at +8)
 *   +0x04  60 47         bx    r12
 *   +0x06  00 bf         nop
 *   +0x08  <trampoline>  .word absolute address of nav_lut_push_hook
 */
/* The IP register-image slots, from 0x8405056C's kind=1 branch (GX9-地址表-v0.md §2.2):
 *   0x0739D888 + idx * 0x210C, 164 slots, idx >= 0xA4 folds to 0.
 * These are the images the builder writes; writing one directly is the fallback for when the
 * builder does not run (first LUT flights: lutcalls=0 in 37 s and in 12 s of hold). */
#define LUT_IMG_BASE   0x0739D888u
#define LUT_IMG_STRIDE 0x210Cu
#define LUT_IMG_SLOTS  0xA4u

/* The image LOOKUP -- GX80's "bl 0xf7024" equivalent (address map §2.2).  56.8 MB from the
 * payload, so it reaches the trampoline through the same relay as everything else. */
#define LUT_LOOKUP_SITE  0x0405056Cu        /* 0x04 alias of 0x8405056C */
#define LUT_LOOKUP_SIG16 0x2809u            /* cmp r0,#9 -- the one instruction we rely on */

/* The LUT apply itself (0x8403E990).  Entry bytes: 10 b5 88 b0 04 46 00 68 =
 * push {r4,lr}; sub sp,#0x20; mov r4,r0; ldr r0,[r0].  Fan-in is only 2:
 *   0x8403F31E bl  0x8403E990   (dispatcher path, avio+0x138 != 0xFF)
 *   0x8403F7B6 b.w 0x8403E990   (alternate fixed-image path, avio+0x138 == 0xFF)
 * One entry hook covers both; the b.w site has no return address of its own, so
 * hooking the callee is cleaner than patching the two call sites.
 * 0x8403E990 is 56.6 MB from the payload (linked 0x00A13000 -> service 0x80A13000),
 * so the 4-byte b.w goes to a second relay at 0x04758010 (same 0x04 alias trick). */
#define APPLY_SITE       0x0403E990u   /* 0x04 alias of 0x8403E990             */
#define APPLY_SITE_ORIG  0xB088B510u   /* 10 b5 88 b0 = push {r4,lr}; sub sp,#0x20 */
#define APPLY_RELAY_SITE 0x04758010u   /* second relay in the FF tail, 16-byte aligned */
#define APPLY_RESUME     0x8403E996u   /* after the replayed prologue            */
/* Flight 2B (issue #1): the shadow at 0x06359738 holds the LAST APPLIED signature (unit 0),
 * 0x06359740 unit 1.  0x423C628 compares bytes 0/1/2 + u16@4/u16@6 (byte 3 ignored), returns
 * 0 = same, 1 = different; on different the firmware copies the section signature INTO the
 * shadow, sets r6=1 and applies.  So the writer must make the section signature DIFFER from
 * this shadow on a compared byte.  Use the 0x86 service alias (mapped the same as 0x06). */
#define APPLY_SHADOW     0x86359738u
#define APPLY_LUT_FLAGS  LUT_FLAGS_DEFAULT  /* actual value is g_lut_flags (CFG LUTFLAGS) */
#define APPLY_NODES      729u

#define RELAY_SITE     0x04758000u          /* 0x04 alias of 0x84758000 */
#define RELAY_EXEC     0x84758000u          /* the address the BL names          */
#define RELAY_LEN      12u

/* nav_lut_tramp.S: replaces the bl at IP_SITE, runs the builder, then calls nav_lut_after_build. */
extern void nav_lut_push_hook(void);
/* nav_lut_lookup_tramp.S: replaces the first 4 bytes of the image LOOKUP (0x8405056C). */
extern void nav_lut_lookup_hook(void);
/* nav_lut_apply_tramp.S: replaces the first 4 bytes of the LUT apply (0x8403E990). */
extern void nav_lut_apply_hook(void);
void nav_lut_lookup_note(u32 kind, u32 idx);      /* called from the Thumb hook: counts only */

static volatile u32 g_armed;
/* navv15: 0x07 default (bit1 = Y from LUT; F2B2 hardware used 0x07), 0x05 selectable. */
static u32 g_lut_flags = LUT_FLAGS_DEFAULT;
void nav_lut_set_flags(unsigned flags) { g_lut_flags = (u32)(flags & 0xFFu); }
unsigned nav_lut_flags(void) { return (unsigned)g_lut_flags; }

/* 2026-12-14 LUT strength (upstream navv21 lut_str.c / lutc.c:53-61).  rung 0..10 =
 * 0/10/.../100 %.  100 % returns the card table itself (a byte copy, not a 100 % blend), so the
 * default rung writes exactly the same section as before.  Other rungs mix per 6-bit component:
 *   out = identity + pct/100 * (card - identity), round half away from zero, clamp 0..63. */
static unsigned char g_lut_mix[NAV_LUT_TABLE];
static u32 g_lut_rung = 10u;

void nav_lut_set_strength_raw(unsigned rung)
{
    g_lut_rung = (rung > 10u) ? 10u : rung;
}

void nav_lut_set_strength(unsigned rung)
{
    unsigned old = g_lut_rung;
    nav_lut_set_strength_raw(rung);
    /* The LUTAPPLY=2 path packs the section ONCE in nav_lut_apply_prepare(); without this the
     * operator's strength change never reaches the 729 nodes (the section keeps the rung that
     * was in force at install).  Repack is file I/O, so it belongs here (menu task), not in the
     * apply hook. */
    if (g_lut_rung != old && nav_lut_select_hook) (void)nav_lut_select_hook();
}
unsigned nav_lut_strength(void) { return g_lut_rung; }

static const unsigned char *lut_effective(const unsigned char *t)
{
    u32 pct, iy, ib, ir, c, i = 0u;
    if (!t || g_lut_rung >= 10u) return t;
    pct = g_lut_rung * 10u;
    /* triple loop, no runtime division: lutc.c's node order is (iy, icb, icr), 3 bytes each */
    for (iy = 0u; iy < 9u; iy++)
        for (ib = 0u; ib < 9u; ib++)
            for (ir = 0u; ir < 9u; ir++) {
                int id[3];
                id[0] = (int)iy * 8; id[1] = (int)ib * 8; id[2] = (int)ir * 8;
                for (c = 0u; c < 3u; c++) {
                    int d = id[c] > 63 ? 63 : id[c];
                    /* 2026-12-12: mask like the packer does (lut_pack_nodes uses `& 63`).  A card
                     * byte above 63 is malformed; without the mask the same node read 8 at 100 %
                     * and 63 at 75 %, i.e. the rung changed MORE than the blend. */
                    int v = (int)(t[i + c] & 63u);
                    int m = d * 100 + (v - d) * (int)pct;
                    m = (m + (m >= 0 ? 50 : -50)) / 100;      /* constant divide -> mul */
                    if (m < 0) m = 0;
                    if (m > 63) m = 63;
                    g_lut_mix[i + c] = (unsigned char)m;
                }
                i += 3u;
            }
    return g_lut_mix;
}
/* 2026-12-12: content hash for the section signature.  The navv32 lesson: a signature derived from
 * the NAME + a counter can stay the same when two cards carry different nodes under the same name,
 * and the firmware then treats the table as "already applied".  Hash the effective table itself;
 * the repack counter is added on top so a soft power cycle still forces one fresh apply. */
static u32 lut_hash(const unsigned char *t)
{
    u32 h = 0x811C9DC5u, i;
    for (i = 0; i < NAV_LUT_TABLE; i++) {
        h ^= (u32)t[i];
        h *= 16777619u;
    }
    return h;
}

/* The firmware's 0x0403E87E compares bytes 0/1/2 and u16@4/u16@6 of the section signature with
 * its per-unit shadow (0x86359738 unit 0, +8 unit 1); byte 3 is ignored.  A soft power cycle keeps
 * both the shadow and the RAM-resident code patch, so a signature identical to the last flight is
 * treated as "already applied" and the LUT stays off until the operator touches the row (which
 * changes the serial).  Compare exactly what the firmware compares. */
static int sig_same_as_shadow(const unsigned char *sig, u32 s0, u32 s1)
{
    return sig[0] == (unsigned char)s0
        && sig[1] == (unsigned char)(s0 >> 8)
        && sig[2] == (unsigned char)(s0 >> 16)
        && sig[4] == (unsigned char)s1
        && sig[5] == (unsigned char)(s1 >> 8)
        && sig[6] == (unsigned char)(s1 >> 16)
        && sig[7] == (unsigned char)(s1 >> 24);
}

/* LUTWRITE test state; declared here because nav_lut_img_release() restores it. */
static u8  g_sec_backup[0xC20];
static u32 g_lw_done, g_lw_mode, g_lw_sig0, g_lw_sig1;
static u32 g_lw_avg[8], g_lw_avm1, g_lw_d1u;
/* LUTWRITE=2: copy the kind=0 template into the kind=1 slot 0, write the LUT
 * section, and run at release (menu already gone) so the operator can see the
 * live view.  No restore: a camera restart re-initialises the RAM image. */
static u8  g_img1_backup[0x210C];
static u32 g_lw2_done, g_lw2_mode, g_lw2_avg[8];
static volatile u32 g_installed;             /* 1 only after OUR bl is in place            */
static u32 g_calls;
static u32 g_writes;                         /* direct image writes (swap-hook path)       */
static u32 g_mode_rb;                        /* mode read back (probe: slot 0 / found slot) */
static u32 g_idx_found;                      /* probe: first slot with a plausible mode     */
static volatile u32 g_lk_armed;
/* g_lk_count is NOT static: nav_lut_lookup_tramp.S increments it in assembly, with no call into
 * C and no stack frame.  That is the isolation this build is about -- if a hook this small still
 * powers the camera off, the site is unusable; if it survives, the earlier crash came from the C
 * counter (interrupt context / re-entrancy), not from the hook. */
volatile u32 g_lk_count;
static u32 g_lk0, g_lk1, g_lk_other, g_lk_kind, g_lk_idx;
/* nav_lut_apply_hook (0x8403E990 entry) read-only counter state. */
static volatile u32 g_apply_armed;
static u32 g_apply_calls, g_apply_bl, g_apply_bw, g_apply_other;
static u32 g_apply_lr, g_apply_sec, g_apply_unit, g_apply_mode, g_apply_sig0, g_apply_sig1;
/* Flight 2B: the selected table is packed ONCE at install (file I/O is forbidden in the hook),
 * then the hook only copies these 2916 bytes and the 8-byte signature into the section. */
static u32 g_apply_nodes[APPLY_NODES];
static u8  g_apply_sig[8];
static u32 g_apply_sel;
static volatile u32 g_apply_prepared;
static u32 g_apply_serial;              /* bumped by repack; mixed into the signature */
static u32 g_apply_disable;             /* repack(0): write flags/mode 0 on the next apply */
static volatile u32 g_apply_write;
static u32 g_apply_writes, g_apply_wmode, g_apply_wflags;
static u32 g_apply_u0, g_apply_u1;
static u32 g_apply_fixed;                 /* 2026-12-11: fixed-image (playback) entries */
static u32 g_apply_wsig0, g_apply_wsig1, g_apply_sh0, g_apply_sh1;
static u32 g_reload_done;                 /* 2026-12-12: the one pack-load retry was spent */
/* 2026-12-13: result of the last nav_lut_apply_prepare() at install/repack.  The hook is armed
 * even when this is negative (a boot-time card read can fail); the value is logged as apprep= so a
 * flight that starts with no table is distinguishable from one whose site failed to install. */
static int g_apply_prep_err;

/* defined further down: the lookup installer sits above them */
static int relay_write_to(u32 tramp);
static int apply_relay_write(u32 tramp);
static int bl_encode(u32 site, u32 target, u32 *word);
static int bw_encode(u32 site, u32 target, u32 *word);
static u32 poke_code(u32 site, u32 word);                          /* diagnostic: how many times the hook fired */

/* ---- the section write ---------------------------------------------------- */

static const u8 lut_grp_order[8] = { 0, 4, 1, 2, 5, 6, 3, 7 };

static void lut_pack_nodes(const unsigned char *t, u32 *dst)
{
    u32 n = 0, d, g, i, j, k;

    for (d = 0; d < 8u; d++) {
        u32 pb = d & 1u, pc = (d >> 1) & 1u, pa = (d >> 2) & 1u;
        for (g = 0; g < 8u; g++) {
            u32 want = lut_grp_order[g];
            for (i = pa; i <= 8u; i += 2u)           /* a = Y  : outer  */
                for (k = pc; k <= 8u; k += 2u)       /* c = Cb : middle */
                    for (j = pb; j <= 8u; j += 2u) { /* b = Cr : inner  */
                        u32 m = ((i == 8u) << 2) | ((j == 8u) << 1) | (k == 8u);
                        const unsigned char *e;
                        if (m != want) continue;
                        /* table index (iy*9 + icb)*9 + icr, with iy = i, icb = k, icr = j */
                        e = t + ((i * 9u + k) * 9u + j) * 3u;
                        dst[n] = (u32)(e[0] & 63u)
                               | ((u32)((e[2] & 63u) | ((u32)(e[1] & 63u) << 6)) << 16);
                        n++;
                    }
        }
    }
}

/* signature: the firmware reloads the 729 nodes only when these 8 bytes change, so they must be
 * a function of the table.  The selection index plus an FNV-1a of the name does that (one
 * record = one table; two cards with the same index but different LUTs differ in the name). */
static void lut_make_sig(int sel, u32 serial, unsigned char *sig)
{
    const char *nm = nav_lut_name(sel - 1);
    u32 h = 0x811C9DC5u, q;

    for (q = 0; nm && nm[q] && q < NAV_LUT_NAME; q++) {
        h ^= (u8)nm[q];
        h *= 16777619u;
    }
    h ^= serial * 0x9E3779B9u;                           /* repack changes the compared bytes */
    sig[0] = (unsigned char)(0x4Eu ^ (u8)sel);           /* 'N' */
    sig[1] = (unsigned char)(h);
    sig[2] = (unsigned char)(h >> 8);
    sig[3] = 0u;
    sig[4] = (unsigned char)(h >> 16);
    sig[5] = (unsigned char)(h >> 24);
    sig[6] = (unsigned char)(0x4Cu ^ (u8)sel);           /* 'L' */
    sig[7] = (unsigned char)(0x54u + (u8)sel);           /* 'T' */
}

void nav_lut_apply(unsigned char *image)
{
    const unsigned char *t;
    int sel = nav_lut_sel();

    if (!image) return;
    /* sel == 0 turns the section off instead of leaving the last table in place: with LUTKEEP the
     * hook outlives the menu, so "Off" has to undo a previous selection on the camera side too. */
    if (sel <= 0) {
        image[LUT_SEC + 0x04u] = 0u;
        *(volatile u16 *)(image + LUT_SEC + 0x06u) = 0u;
        *(volatile u32 *)(image + LUT_SEC + LUT_MODE_OFF) = 0u;
        return;
    }
    t = nav_lut_table(sel - 1);
    if (!t) return;
    t = lut_effective(t);

    lut_pack_nodes(t, (u32 *)(image + LUT_SEC + 0x0Cu));
    image[LUT_SEC + 0x04u] = (unsigned char)g_lut_flags;  /* CFG LUTFLAGS (default 0x07) */
    *(volatile u16 *)(image + LUT_SEC + 0x06u) = 0u; /* value */
    *(volatile u32 *)(image + LUT_SEC + LUT_MODE_OFF) = 7u;  /* mode 7 = custom */
    lut_make_sig(sel, lut_hash(t), image + LUT_SEC + LUT_SIG);
}

int nav_lut_active(void)
{
    int sel = nav_lut_sel();
    return (sel > 0 && nav_lut_table(sel - 1)) ? 1 : 0;
}

/* ---- the hook ------------------------------------------------------------- */

/* called from nav_lut_push_hook (Thumb) right after the real builder returned, with the builder's
 * own r0 (the struct pointer) still in hand. */
void nav_lut_after_build(u32 s)
{
    u32 idx;
    unsigned char *image;

    if (!g_armed) return;
    g_calls++;
    if (!s) return;
    idx = p_peek32(s + IP_STRUCT_IDX);       /* the builder's own slot index */
    if (idx >= 0xA4u) return;                /* the lookup would fold it to 0; stay away */
    image = (unsigned char *)((u32 (*)(u32, u32))IP_LOOKUP)(1u, idx);
    if (!image) return;
    nav_lut_apply(image);
}

u32 nav_lut_img_calls(void) { return g_calls; }

/* ---- the swap-hook path: write the image directly ---------------------------
 *
 * The builder is not a dependable timing: two on-camera flights showed lutcalls=0 while the menu
 * held the screen (12 s and 37 s).  The swap hook, by contrast, runs every frame (frames= in the
 * log is its counter), so the table can be pushed there.
 *
 * Cost control: write when the selection changed or on the first call, then refresh once every
 * 60 exchanges (~1 s) in case something rebuilt the image behind us.  Nothing is written when
 * LUT=0, so an untouched card still behaves exactly as before.
 */
u32 nav_lut_push(u32 idx)
{
    unsigned char *image;

    if (!g_armed) return 0u;
    if (idx >= LUT_IMG_SLOTS) idx = 0u;
    /* PROBE ONLY on this build.  The previous flight never reached log_final(): the payload faulted
     * inside hook_swap, which is what "the menu does not come up" looks like from the outside.  The
     * only new thing that flight did was a blind 3 KB store to 0x0739D888+idx*0x210C, so this build
     * reads that address instead of writing it: the log then says whether the slot is reachable at
     * all (lutrb= is the section's mode word; -1 means the read itself faulted and the camera will
     * show the same hang).
     * No store, no pack, no cache maintenance -- one load, once. */
    if (g_writes) return 0u;
    /* slot 0 read 0xFF57ECE1 (not a mode: legal values are 0..0x4D), so the active image is not
     * necessarily idx 0.  Sweep the first 8 slots once and report the first plausible one. */
    {
        u32 i, m;
        g_idx_found = 0xFFFFFFFFu;
        for (i = 0; i < 8u; i++) {
            m = p_peek32(LUT_IMG_BASE + i * LUT_IMG_STRIDE + LUT_SEC + 0x08u);
            if (i == 0u) g_mode_rb = m;          /* keep slot 0's value for the log either way */
            if (m <= 0x4Du) { g_idx_found = i; g_mode_rb = m; break; }
        }
    }
    (void)image;
    (void)idx;
    g_writes = 1u;
    return 1u;
}

u32 nav_lut_img_writes(void)  { return g_writes; }
u32 nav_lut_img_mode_rb(void) { return g_mode_rb; }
u32 nav_lut_img_idx_found(void) { return g_idx_found; }

/* ---- the lookup hook's counter (read only; touches nothing) -----------------
 *
 * 0x8405056C(kind, idx) is the function GX80 hooks as "bl 0xf7024".  Counting its calls and the
 * kind/idx pairs answers the question the builder flights could not: does the image pipeline ask
 * the CPU for a register image at all while the menu is up?
 */
void nav_lut_lookup_note(u32 kind, u32 idx)
{
    g_lk_count++;
    g_lk_kind = kind;
    g_lk_idx = idx;
    if (kind == 0u) g_lk0++;
    else if (kind == 1u) g_lk1++;
    else g_lk_other++;
}

u32 nav_lut_lk_count(void) { return g_lk_count; }
u32 nav_lut_lk_kind0(void) { return g_lk0; }
u32 nav_lut_lk_kind1(void) { return g_lk1; }
u32 nav_lut_lk_other(void) { return g_lk_other; }
u32 nav_lut_lk_last_kind(void) { return g_lk_kind; }
u32 nav_lut_lk_last_idx(void) { return g_lk_idx; }

/* ---- Flight 2B3: write the section UNCONDITIONALLY from the apply entry hook --------
 *
 * The hook runs in the IP/output task, so it must not touch the card.  The selected table is
 * packed once in nav_lut_apply_prepare() (entry task), then this only copies 2916 B + 8 B.
 *
 * Author's hardware-verified rule (2026-12-09):
 *   - flags: CFG LUTFLAGS; default 0x07 (bit1 = Y from LUT, F2B2 used it), 0x05 selectable;
 *   - do NOT write sec+0x000: the firmware's 0x0403EAAE has already put unit 0/1 there;
 *   - write sec[4]/value/mode/nodes/signature on EVERY entry, unconditionally.  0x0403E990
 *     turns sec[4] bit0 into the hardware CFG (0x040466C4) each call; a "already written" skip
 *     can leave the table loaded but the CFG switch closed, and JPEG stays original.
 *   - 0x0403E87E keeps per-unit signature/mode caches (shadow at 0x06359738 + unit*8), so the
 *     same write covers unit 0 (live) and unit 1 (photo) as long as no unit filter is applied.
 */
static int nav_lut_apply_prepare(void)
{
    int sel = nav_lut_sel();
    const unsigned char *t;
    u32 h;

    /* 2026-12-12: "Off" is a real choice.  The old line here was
     *     if (sel <= 0) { nav_lut_set(1); sel = nav_lut_sel(); }   ("test default")
     * which turned a persisted Off into table 1 on EVERY boot -- and because nav_lut_set()
     * through the store it also persisted that change, so Off could never survive a power cycle.
     * With no selection the caller (nav_lut_apply_install / nav_lut_apply_repack) takes the
     * explicit disable path instead; -5 here means "nothing to pack", not an error. */
    if (sel <= 0) {
        /* 2026-12-12: one retry of the pack load before giving up.  The hardware log of the
         * first flight of this build had apst=-5 with luterr=0 (the table read was never
         * reached) and nav_lut_sel()==1 later in the same flight: the COUNT (or the store read)
         * came out 0 at install and one transient card error disabled the LUT until the next
         * insert.  Reload once, then decide. */
        if (!g_reload_done) {
            g_reload_done = 1u;
            nav_lut_reload();
            sel = nav_lut_sel();
        }
        if (sel <= 0) return -5;                              /* no selection                    */
    }
    /* Stop the apply hook from consuming a half-rewritten node buffer: repack runs in the menu
     * task while the IP task may enter the hook. */
    g_apply_prepared = 0u;
    t = nav_lut_table(sel - 1);
    /* 2026-12-12: -7 is "the record could not be read", not "nothing selected" (-5).  The first
     * flight of the 2026-12-12 build showed apst=-5 with nav_lut_sel()==1 later on: one
     * intermittent card read at install time disabled the LUT for the whole flight, and the log
     * could not tell the two cases apart.  nav_lut_table() now retries; this code names the rest. */
    if (!t) return -7;
    t = lut_effective(t);                                    /* operator strength rung */
    lut_pack_nodes(t, g_apply_nodes);
    g_apply_serial++;
    g_apply_disable = 0u;
    h = lut_hash(t);
    lut_make_sig(sel, h + g_apply_serial, g_apply_sig);
    /* Force a signature the firmware has not already applied: on a soft power cycle the shadow
     * survives, and a first prepare with the same content+serial would be skipped. */
    {
        u32 sh0 = p_peek32(APPLY_SHADOW);
        u32 sh1 = p_peek32(APPLY_SHADOW + 4u);
        u32 sh2 = p_peek32(APPLY_SHADOW + 8u);
        u32 sh3 = p_peek32(APPLY_SHADOW + 12u);
        while ((sig_same_as_shadow(g_apply_sig, sh0, sh1)
                || sig_same_as_shadow(g_apply_sig, sh2, sh3))
               && g_apply_serial < 0xFFFFFFF0u) {
            g_apply_serial++;
            lut_make_sig(sel, h + g_apply_serial, g_apply_sig);
        }
    }
    g_apply_sel = (u32)sel;
    g_apply_prepared = 1u;
    return 0;
}

static void nav_lut_apply_write(unsigned char *sec)
{
    u32 unit, shadow, i;
    unsigned char *sig;
    volatile u32 *dst;

    if (!sec) return;
    if (g_apply_disable) {
        sec[0x04u] = 0u;                                  /* flags  */
        *(volatile u16 *)(sec + 0x06u) = 0u;              /* value  */
        *(volatile u32 *)(sec + LUT_MODE_OFF) = 0u;       /* mode 0 */
        g_apply_wmode = 0u; g_apply_wflags = 0u; g_apply_writes++;
        dcache_clean(sec, 0xC20u);
        return;
    }
    if (!g_apply_prepared) return;
    unit = p_peek32((u32)sec);
    shadow = APPLY_SHADOW + ((unit == 1u) ? 8u : 0u);
    sig = sec + LUT_SIG;

    dst = (volatile u32 *)(sec + 0x0Cu);
    for (i = 0; i < APPLY_NODES; i++) dst[i] = g_apply_nodes[i];
    sec[0x04u] = (unsigned char)(g_lut_flags & 0xFFu);
    *(volatile u16 *)(sec + 0x06u) = 0u;
    *(volatile u32 *)(sec + LUT_MODE_OFF) = 7u;
    for (i = 0; i < 8u; i++) sig[i] = g_apply_sig[i];

    g_apply_sh0 = p_peek32(shadow);
    g_apply_sh1 = p_peek32(shadow + 4u);
    g_apply_wmode = 7u;
    g_apply_wflags = (u32)sec[0x04u];
    g_apply_wsig0 = p_peek32((u32)sig);
    g_apply_wsig1 = p_peek32((u32)sig + 4u);
    g_apply_writes++;
    dcache_clean(sec, 0xC20u);
}

/* ---- the apply entry hook counter / writer ---------------------------------
 *
 * nav_lut_apply_hook (nav_lut_apply_tramp.S) replaces the first 4 bytes of
 * 0x8403E990 with a b.w to the relay, then the stub replays the prologue and
 * calls this function with r0 = section pointer and r1 = the caller's LR.
 * The LR tells which path called us (the CPU executes the 0x04 linked alias and sets the
 * Thumb bit, so compare lr & ~1):
 *   0x0403F322 / 0x8403F322  after `bl 0x8403E990` at 0x8403F31E   (dispatcher)
 *   0x0403E07A / 0x8403E07A  after `bl 0x8403F71E` at 0x8403E076   (alternate fixed image)
 * A section pointer of 0x0635AC2C / 0x0635CD38 is the LCD/HDMI fixed image;
 * 0x0738Exxx / 0x0739Exxx is a dispatcher image.
 */
void nav_lut_apply_probe(unsigned char *sec, u32 lr)
{
    u32 unit, mode, lrc;

    if (!g_apply_armed || !sec) return;
    g_apply_calls++;
    p_poke32(0x047580F4u, p_peek32(0x047580F4u) + 1u);   /* navv34 DIAG heartbeat: apply probes */
    lrc = lr & ~1u;
    if (lrc == 0x0403F322u || lrc == 0x8403F322u) g_apply_bl++;
    else if (lrc == 0x0403E07Au || lrc == 0x8403E07Au) g_apply_bw++;
    else g_apply_other++;
    unit = p_peek32((u32)sec);
    if (unit == 1u) g_apply_u1++; else g_apply_u0++;
    mode = p_peek32((u32)sec + 0x08u);
    g_apply_lr = lr;
    g_apply_sec = (u32)sec;
    g_apply_unit = unit;
    g_apply_mode = mode;
    g_apply_sig0 = p_peek32((u32)sec + LUT_SIG);
    g_apply_sig1 = p_peek32((u32)sec + LUT_SIG + 4u);
    if (g_apply_write) {
        /* 2026-12-11: LR 0x0403E07A / 0x8403E07A is the alternate FIXED-IMAGE path.  Flights A/B
         * showed the playback / auto-review preview uses it (apbw +20 while reviewing, +2 in
         * live view only).  Keep that image's LUT section original so reviewed JPEGs are not
         * shown through the live LUT.  No extra locals: this hook's stack is tight. */
        if (lrc == 0x0403E07Au || lrc == 0x8403E07Au) {
            sec[0x04u] = 0u;
            *(volatile u16 *)(sec + 0x06u) = 0u;
            *(volatile u32 *)(sec + LUT_MODE_OFF) = 0u;
            dcache_clean(sec, 0xC20u);
            g_apply_fixed++;
        } else {
            nav_lut_apply_write(sec);
        }
    }
}

u32 nav_lut_apply_calls(void) { return g_apply_calls; }
u32 nav_lut_apply_bl(void) { return g_apply_bl; }
u32 nav_lut_apply_bw(void) { return g_apply_bw; }
u32 nav_lut_apply_other(void) { return g_apply_other; }
u32 nav_lut_apply_lr(void) { return g_apply_lr; }
u32 nav_lut_apply_sec(void) { return g_apply_sec; }
u32 nav_lut_apply_unit(void) { return g_apply_unit; }
u32 nav_lut_apply_mode(void) { return g_apply_mode; }
u32 nav_lut_apply_sig0(void) { return g_apply_sig0; }
u32 nav_lut_apply_sig1(void) { return g_apply_sig1; }
u32 nav_lut_apply_writes(void) { return g_apply_writes; }
u32 nav_lut_apply_wmode(void)  { return g_apply_wmode; }
u32 nav_lut_apply_wflags(void) { return g_apply_wflags; }
u32 nav_lut_apply_wsig0(void)  { return g_apply_wsig0; }
u32 nav_lut_apply_wsig1(void)  { return g_apply_wsig1; }
u32 nav_lut_apply_sh0(void)    { return g_apply_sh0; }
u32 nav_lut_apply_sh1(void)    { return g_apply_sh1; }
u32 nav_lut_apply_sel(void)    { return g_apply_sel; }
u32 nav_lut_apply_u0(void)     { return g_apply_u0; }
u32 nav_lut_apply_u1(void)     { return g_apply_u1; }
u32 nav_lut_apply_fixed(void)  { return g_apply_fixed; }

/* ============================================================================
 * DO NOT CALL THIS ON A CAMERA.  2026-12-09, first and only flight:
 *   plugging the card in made the camera read the card and then POWER ITSELF OFF.
 * 0x8405056C is not a per-frame IP entry -- it is a general buffer lookup used by many tasks and
 * probably by interrupt context too.  Replacing its entry puts a trampoline (and a C function that
 * touches static state) on EVERY caller, including ones that cannot tolerate it.  The relay at
 * 0x84758000 was only ever proven writable in service mode, not in normal boot either.
 * Keep this function compiled (it documents the attempt) but never reach it from the payload.
 * ========================================================================= */
/* 0 = armed, -1 = the site does not start with "cmp r0,#9", -2/-3/-4 as install().
 *
 * 2026-12-12 POLICY: this installer REFUSES EVERY CALL (-6).  It is the one hook that powered the
 * camera off on hardware (the block above), and its release word was wrong for two months (see
 * nav_lut_lookup_release), so arming it was never safe.  navanav.c still calls it from the CFG
 * LUT=1 path; the card log then shows lutst=-6 ("disabled by policy") instead of a live hook.
 * The body stays compiled on purpose: it documents the attempt and the counter is still readable. */
int nav_lut_lookup_install(void)
{
    (void)LUT_LOOKUP_SIG16;
    return -6;
}

void nav_lut_lookup_release(void)
{
    /* The two displaced instructions, byte for byte:
     *   0x8405056C  cmp r0,#9      -> halfword 0x2809 -> bytes 09 28
     *   0x8405056E  bhs 0x840505A2 -> Thumb T1 conditional (1101 cond imm8):
     *              cond = 0010 (cs/hs), imm8 = (0x840505A2 - (0x8405056E+4)) >> 1 = 0x30 >> 1 = 0x18
     *              -> halfword 0xD218 -> bytes 18 d2
     * The old table said 30 d2, i.e. bhs 0x840505D2: releasing the hook rewrote a firmware branch
     * 0x30 bytes too far.  It could not be caught by the install check because that only reads the
     * first halfword.  0x840505A2 | 1 = 0x840505A3 is exactly the address
     * nav_lut_lookup_tramp.S:39 jumps to for kind >= 9, so the trampoline always agreed with the
     * comment and only this table was wrong. */
    static const u8 orig[4] = { 0x09, 0x28, 0x18, 0xd2 };   /* cmp r0,#9 ; bhs 0x840505A2 */
    u32 w;
    if (!g_lk_armed) return;
    g_lk_armed = 0u;
    w = (u32)orig[0] | ((u32)orig[1] << 8) | ((u32)orig[2] << 16) | ((u32)orig[3] << 24);
    (void)poke_code(LUT_LOOKUP_SITE, w);
}

/* 2026-12-12: a build BEFORE this one could leave the lookup BL in RAM across a power-off (that is
 * the flight that switched the camera off).  init_mem() zeroes g_lk_armed, so nav_lut_lookup_release()
 * can never see it -- the leftovers need their own read-only shape test.  Restores the two
 * instructions above when, and only when, the site holds THIS build's BL to OUR relay.
 * Returns 1 when a leftover was found and restored. */
int nav_lut_lookup_recover(void)
{
    u32 word;
    if (!bl_encode(LUT_LOOKUP_SITE, RELAY_SITE, &word)) return 0;
    if (p_peek32(LUT_LOOKUP_SITE) != word) return 0;
    return (int)poke_code(LUT_LOOKUP_SITE, 0xD2182809u);   /* 09 28 18 d2 */
}

/* Thumb-2 BL encoder (verified against two firmware call sites):
 *   0x841BAFC0 -> 0x841BA9EC gives 0xFD14F7FF, 0x041B4F16 -> 0x0421ACF4 gives 0xFEEDF065. */
static int bl_encode(u32 site, u32 target, u32 *word)
{
    int off = (int)(target - (site + 4u));
    u32 s, i1, i2, j1, j2, imm10, imm11, h1, h2;
    if (off < -16777216 || off > 16777214) return 0;
    s = (u32)((off >> 24) & 1);
    i1 = (u32)((off >> 23) & 1);
    i2 = (u32)((off >> 22) & 1);
    imm10 = (u32)((off >> 12) & 0x3FFu);
    imm11 = (u32)((off >> 1) & 0x7FFu);
    j1 = (~(i1 ^ s)) & 1u;
    j2 = (~(i2 ^ s)) & 1u;
    h1 = 0xF000u | (s << 10) | imm10;
    h2 = 0xD000u | (j1 << 13) | (j2 << 11) | imm11;
    *word = h1 | (h2 << 16);
    return 1;
}

/* Thumb-2 B.W encoder.  Verified against the firmware's own tail branch:
 *   0x8403F7B6 -> 0x8403E990 gives 0xB8EBF7FF (bytes ff f7 eb b8). */
static int bw_encode(u32 site, u32 target, u32 *word)
{
    int off = (int)(target - (site + 4u));
    u32 s, i1, i2, j1, j2, imm10, imm11, h1, h2;
    if (off < -16777216 || off > 16777214) return 0;
    s = (u32)((off >> 24) & 1);
    i1 = (u32)((off >> 23) & 1);
    i2 = (u32)((off >> 22) & 1);
    imm10 = (u32)((off >> 12) & 0x3FFu);
    imm11 = (u32)((off >> 1) & 0x7FFu);
    j1 = (~(i1 ^ s)) & 1u;
    j2 = (~(i2 ^ s)) & 1u;
    h1 = 0xF000u | (s << 10) | imm10;
    h2 = 0x9000u | (j1 << 13) | (j2 << 11) | imm11;
    *word = h1 | (h2 << 16);
    return 1;
}

/* one word store + cache maintenance + read back; one retry. */
static u32 poke_code(u32 site, u32 word)
{
    u32 i;
    for (i = 0; i < 2u; i++) {
        u32 irq = irq_lock();
        p_poke32(site, word);
        gx9_icache_sync_smp((void *)site, 4u);
        irq_restore(irq);
        if (p_peek32(site) == word) return 1u;
    }
    return 0u;
}

/* build the relay: read the trampoline address out of this build, not out of a constant */
static int relay_write_to(u32 tramp)
{
    u32 i;

    if (!tramp) return 0;
    {
        u32 irq = irq_lock();
        p_poke32(RELAY_SITE + 0x00u, 0xC004F8DFu);      /* ldr.w r12, [pc, #4] */
        p_poke32(RELAY_SITE + 0x04u, 0xBF004760u);      /* bx r12 ; nop        */
        p_poke32(RELAY_SITE + 0x08u, tramp);            /* .word trampoline    */
        gx9_icache_sync_smp((void *)RELAY_SITE, 12u);
        irq_restore(irq);
    }
    for (i = 0; i < 3u; i++) {
        if (p_peek32(RELAY_SITE + 4u * i) != ((i == 0) ? 0xC004F8DFu
                                          : (i == 1) ? 0xBF004760u : tramp)) return 0;
    }
    return 1;
}

/* second relay for the apply entry; the first relay belongs to the builder/lookup. */
static int apply_relay_write(u32 tramp)
{
    u32 i;

    if (!tramp) return 0;
    {
        u32 irq = irq_lock();
        p_poke32(APPLY_RELAY_SITE + 0x00u, 0xC004F8DFu);      /* ldr.w r12, [pc, #4] */
        p_poke32(APPLY_RELAY_SITE + 0x04u, 0xBF004760u);      /* bx r12 ; nop        */
        p_poke32(APPLY_RELAY_SITE + 0x08u, tramp);            /* .word trampoline    */
        gx9_icache_sync_smp((void *)APPLY_RELAY_SITE, 12u);
        irq_restore(irq);
    }
    for (i = 0; i < 3u; i++) {
        if (p_peek32(APPLY_RELAY_SITE + 4u * i) != ((i == 0) ? 0xC004F8DFu
                                                 : (i == 1) ? 0xBF004760u : tramp)) return 0;
    }
    return 1;
}

/* 0 = armed, -1 = the site does not hold the firmware's own bl, -2 = the bl does not reach,
 * -3 = the relay did not read back, -4 = the bl write did not read back. */
int nav_lut_img_install(void)
{
    u32 word;
    /* armed even without the builder hook: nav_lut_push() only needs the flag */
    g_armed = 1u;
    if (p_peek32(IP_SITE) != IP_SITE_ORIG) return -1;
    if (!relay_write_to((u32)nav_lut_push_hook)) return -3;
    /* the relay is reachable only through the SAME alias the hook lives in: 0x041BAFC0 ->
     * 0x84758000 is 2.15 GB (BL range is +/-16 MB) and that is exactly the -2 the probe flight
     * logged; 0x041BAFC0 -> 0x04758000 is 5.9 MB and the two alias the same bytes. */
    if (!bl_encode(IP_SITE, RELAY_SITE, &word)) return -2;
    if (!poke_code(IP_SITE, word)) return -4;
    g_installed = 1u;
    g_armed = 1u;
    return 0;
}

void nav_lut_img_release(void)
{
    g_armed = 0u;
    if (g_lw_done) {
        u8 *sec = (u8 *)LUT_IMG_KIND0 + LUT_SEC;
        u32 i;
        for (i = 0; i < 0xC20u; i++) sec[i] = g_sec_backup[i];
        dcache_clean(sec, 0xC20u);
        g_lw_done = 0u;
    }
    /* Never touch the site unless THIS flight put the bl there: on a card with LUT=0 the site
     * must stay byte-identical, and a firmware whose bytes differ from our expected original
     * must not be rewritten by a release that never installed anything (the novahold suites
     * check exactly that "no firmware byte changed"). */
    if (!g_installed) return;
    g_installed = 0u;
    if (p_peek32(IP_SITE) != IP_SITE_ORIG) (void)poke_code(IP_SITE, IP_SITE_ORIG);
    /* the relay is left in place: 0x84758000 is FF space nobody else claims, and leaving it costs
     * nothing while removing it would need a second ff-fill pass. */
}

/* read-only: 1 when the site still holds the firmware's own bl. */
int nav_lut_img_site_ok(void)
{
    return (p_peek32(IP_SITE) == IP_SITE_ORIG) ? 1 : 0;
}

/* 0 = armed, -1 = the entry does not hold 10 b5 88 b0, -2 = the b.w does not reach,
 * -3 = the relay did not read back, -4 = the b.w write did not read back,
 * -5 = LUTAPPLY=2 but no usable NOVALUTS.BIN / no selected table.
 * write == 0: read-only counter (Flight 2A).  write != 0: prepare the selected table and
 * let the hook write the kind=0 section (Flight 2B). */
int nav_lut_apply_repack(void)
{
    int sel = nav_lut_sel();
    if (sel <= 0 && nav_lut_want() > 0) {
        /* An explicit positive selection whose pack read failed is PENDING, not "Off".
         * Reload once before taking the disable path (2026-12-13: a transient read used to
         * turn a menu choice into "no table" for the rest of the flight). */
        nav_lut_reload();
        sel = nav_lut_sel();
    }
    if (sel <= 0) {
        g_apply_prepared = 0u;
        g_apply_disable = 1u;
        g_apply_prep_err = -5;
        g_apply_serial++;
        return 0;
    }
    g_apply_prep_err = nav_lut_apply_prepare();
    return g_apply_prep_err;
}

unsigned nav_lut_probe(int kind, int slot, int field)
{
    u32 base = (kind == 1) ? LUT_IMG_KIND1 : LUT_IMG_KIND0;
    u32 sec = base + (u32)slot * LUT_IMG_STRIDE + LUT_SEC;
    if (kind < 0 || kind > 1 || slot < 0 || slot > 1) return 0u;
    switch (field) {
    case 0: return p_peek32(sec);
    case 1: return (u32)p_peek8(sec + 0x04u);
    case 2: return (u32)p_peek16(sec + 0x06u);
    case 3: return p_peek32(sec + LUT_MODE_OFF);
    case 4: return p_peek32(sec + LUT_SIG);
    case 5: return p_peek32(sec + LUT_SIG + 4u);
    default: return 0u;
    }
}

int nav_lut_apply_install(int write)
{
    u32 word, cur;
    int pr = 0;

    g_apply_write = 0u;
    g_apply_prep_err = 0;
    if (write) {
        /* 2026-12-13: the site is armed even when the table is not ready yet.  The old
         * "if (pr) return pr;" left the camera with NO apply hook for the whole flight when the
         * first card read after the mount failed (log: apst=-5 apcalls=0 apwrite=0 while the
         * operator moved lutsel 1 -> 2 nine times).  The hook is table-independent; a later
         * nav_lut_apply_repack() (menu selection) or nav_lut_apply_retry() (entry) prepares
         * the nodes, and the next apply writes them.  apprep= carries the prepare result. */
        pr = nav_lut_apply_prepare();
        g_apply_prep_err = pr;
        g_apply_write = 1u;
    }
    if (!bw_encode(APPLY_SITE, APPLY_RELAY_SITE, &word)) return -2;
    cur = p_peek32(APPLY_SITE);
    /* 2026-12-12: a previous flight that was powered off (not released) leaves OUR b.w in this
     * RAM-resident program page.  The old code only accepted the official word and returned -1,
     * so the next boot had a working menu/persistence but NO LUT engine (hardware log:
     * apst=0xFFFFFFFF apcalls=0 apwrite=0).  Adopt our own word: refresh the relay literal
     * (it may point at another build) and arm; the site itself is not written. */
    if (cur == word) {
        if (!apply_relay_write((u32)nav_lut_apply_hook)) return -3;
        g_apply_armed = 1u;
        nav_lut_select_hook = nav_lut_apply_repack;
        return 0;
    }
    if (cur != APPLY_SITE_ORIG) return -1;
    if (!apply_relay_write((u32)nav_lut_apply_hook)) return -3;
    if (!poke_code(APPLY_SITE, word)) return -4;
    g_apply_armed = 1u;
    nav_lut_select_hook = nav_lut_apply_repack;
    return 0;
}

int nav_lut_apply_prep_err(void) { return g_apply_prep_err; }

/* 2026-12-13: entry's one delayed retry.  The card can answer late at boot; this runs in the
 * payload task (not a display hook) and only prepares, never patches the site.  Returns the last
 * prepare code (0 = a table is now packed). */
int nav_lut_apply_retry(void)
{
    if (!g_apply_write) return -5;
    if (g_apply_prepared) return 0;
    nav_lut_reload();
    g_reload_done = 0u;
    g_apply_prep_err = nav_lut_apply_prepare();
    return g_apply_prep_err;
}

/* navv10: retarget a RESIDENT apply trampoline to THIS build's hook and nothing else.  A build
 * change moves nav_lut_apply_hook inside the image while the previous flight's relay literal
 * (RAM survives power-off) still points at the old offset -- every image apply then jumps into
 * the middle of the new image.  entry() calls this first thing, before any file I/O widens the
 * window; nav_lut_apply_install()'s adopt path still does the full arm later. */
void nav_lut_apply_retarget(void)
{
    u32 word;
    if (!bw_encode(APPLY_SITE, APPLY_RELAY_SITE, &word)) return;
    if (p_peek32(APPLY_SITE) != word) return;      /* not armed with our b.w: leave it alone */
    (void)apply_relay_write((u32)nav_lut_apply_hook);
}

void nav_lut_apply_release(void)
{
    /* Never write the site unless THIS build put the b.w there.  The guard must not be
     * "p_peek32(site) != original": in a payload that never installed the hook (LUTAPPLY=0)
     * the site can be an unmapped/zero page in a test harness, and restoring would create a
     * firmware-byte diff outside the allowed sites (the novahold regression caught exactly
     * this at 0x403E990). */
    g_apply_write = 0u;
    if (!g_apply_armed) return;
    g_apply_armed = 0u;
    nav_lut_select_hook = 0;
    (void)poke_code(APPLY_SITE, APPLY_SITE_ORIG);
}

/* ---- AVIO apply probe (2026-12-09): READ ONLY, installs nothing -------------
 *
 * The AVIO output task (0x83F6FA42 / 0x83F6FB14, channels 0x23 / 0x22) calls
 * 0x8403D77A(chan, ?, avio) with avio = 0x86357328.  That path reads
 * avio+0x13c (kind) and avio+0x140 (idx), then calls
 * 0x8403EE68(kind, idx, ...) -> 0x8405056C(kind, idx) -> 0x8403E990(image+0x14E4),
 * which is the LUT apply.  So the LUT is applied on every AVIO output; the
 * builder only refreshes the image on event 0x304.
 *
 * This probe answers the one question the 12-09 flights could not: which
 * (kind, idx) does AVIO actually use, and what is that image's mode/signature?
 * It installs no hook, writes no byte, and runs at entry and again before the
 * final log (the log shows the last snapshot, i.e. the live-view state).
 */
#define AVIO_STRUCT 0x86357328u
/* 0x8403E042 does `ldrd r1,r2,[avio+0x13c]` and calls
 * 0x8403EE68(r0=channel, r1=[avio+0x13c], r2=[avio+0x140], r3=1).
 * 0x8403EE68 passes r1 to 0x8405056C as its idx; r0 is the AVIO channel
 * (0x22/0x23), which falls into the lookup's kind>=9 branch and therefore
 * uses the kind=1 image base.  So the active image is
 * 0x8405056C(1, [avio+0x13c]); [avio+0x140] is a second field (aux).
 *
 * Before applying anything, 0x8403EE68 checks table[idx] at 0x86357f08
 * (8 x u32) -- but only when channel == 0: 0x8403EE6C `movs r5,r0` sets Z
 * and 0x8403EE78 `bne` jumps over the check for channel 0x22/0x23.  table2
 * at 0x86357f28 (8 x u16) is the companion state table.  Read both for the
 * record; the real selector for the live path is [avio+0x138] below.
 */
#define AVIO_IDX  (AVIO_STRUCT + 0x13Cu)
#define AVIO_AUX  (AVIO_STRUCT + 0x140u)
/* Flight 0 (2026-12-09): 0x8403E042 reads [avio+0x138] before it calls 0x8403EE68.
 * == 0xFF takes the alternate path 0x8403F71E, which applies the LUT to fixed images
 * (0x06359748 for LCD/channel 0x22, 0x0635B854 for HDMI/0x23) and clears flags/value/mode
 * through 0x8403F5BC on every call.  Reading this byte is the point of the probe. */
#define AVIO_138   (AVIO_STRUCT + 0x138u)
#define AVIO_120   (AVIO_STRUCT + 0x120u)
#define AVIO_130   (AVIO_STRUCT + 0x130u)
#define AVIO_134   (AVIO_STRUCT + 0x134u)
#define AVIO_146   (AVIO_STRUCT + 0x146u)
/* The AVIO task memcpy's 0x29C bytes from [[0x863575C4]+0xC] into 0x86357328.  Read the
 * source pointer too: the working copy is refreshed every loop, the source is the stable one. */
#define AVIO_HDR   0x863575C4u
#define AVIO_SRC   (AVIO_HDR + 0x0Cu)
#define AVIO_SHADOW 0x86359738u   /* unit 0/1 signature shadows, 8 B each             */
#define AVIO_ALT0  0x86359748u    /* fixed image for channel 0x22 (LCD)              */
#define AVIO_ALT1  0x8635B854u    /* fixed image for channel 0x23 (HDMI)             */
#define AVIO_ALT_MODE 0x14ECu     /* section + 8                                      */
#define AVIO_ALT_SIG  0x2054u     /* section + 0xB70                                  */
#define AVIO_TAB  0x86357f08u
#define AVIO_TAB2 0x86357f28u
#define AVIO_SLOTS 8u
/* The AVIO path calls the lookup with the channel as kind, so it lands on the
 * kind=1 base (0x0739D888).  The 8-slot table looks like the kind=0 base
 * (0x0738D028, 8 slots).  Read both bases' mode/signature so the log says
 * which one is really the active image.  GLOBAL_LUT is the table 0x84046828
 * writes; its first words say whether it is initialized. */
#define LUT_IMG_KIND1 0x0739D888u
#define GLOBAL_LUT    0x85EEE9FCu

static u32 g_av_idx, g_av_aux, g_av_img, g_av_mode, g_av_sig0, g_av_sig1;
static u32 g_av_tab[AVIO_SLOTS], g_av_tab2[AVIO_SLOTS];
static u32 g_av_mode0, g_av_mode1;
static u32 g_av_sig00, g_av_sig01, g_av_sig10, g_av_sig11;
static u32 g_av_gtab[AVIO_SLOTS];
static u32 g_av_d0u, g_av_d0m, g_av_d0sm, g_av_d0s0, g_av_d0s1, g_av_d0e;
static u32 g_av_d1u, g_av_d1m, g_av_d1sm, g_av_d1s0, g_av_d1s1, g_av_d1e;
/* Flight 0 fields (2026-12-09). */
static u32 g_av_138, g_av_120, g_av_130, g_av_134, g_av_146;
static u32 g_av_src, g_av_src138;
static u32 g_av_alt0m, g_av_alt0s0, g_av_alt0s1;
static u32 g_av_alt1m, g_av_alt1s0, g_av_alt1s1;
static u32 g_av_shadow[4];

/* LUTWRITE test: write the first card table into the kind=0 slot 0 template
 * (0x0738D028), which the dump showed is a normal image (unit=0, section
 * mode=0, non-zero signature).  The kind=1 slot 0 (0x0739D888) was garbage.
 * The section is backed up and restored on release. */
int nav_lut_apply_kind0(void)
{
    u8 *img = (u8 *)LUT_IMG_KIND0;
    u8 *sec = img + LUT_SEC;
    u32 i;
    int old;

    if (g_lw_done) return 0;
    old = nav_lut_sel();
    if (old <= 0) nav_lut_set(1);          /* force the first card table for this test */
    if (nav_lut_sel() <= 0) return -1;     /* no NOVALUTS.BIN / no table */
    g_lw_done = 1u;
    for (i = 0; i < 0xC20u; i++) g_sec_backup[i] = sec[i];
    nav_lut_apply(img);
    dcache_clean(sec, 0xC20u);
    g_lw_mode = p_peek32((u32)sec + 0x08u);
    g_lw_sig0 = p_peek32((u32)sec + LUT_SIG);
    g_lw_sig1 = p_peek32((u32)sec + LUT_SIG + 4u);
    /* read back AFTER the write: does AVIO consume kind=0?  avg = global LUT
     * table 0x85EEE9FC; avm1/d1u = kind=1 slot 0, which the builder would
     * initialise from the kind=0 template. */
    for (i = 0; i < 8u; i++) g_lw_avg[i] = p_peek32(0x85EEE9FCu + i * 4u);
    g_lw_avm1 = p_peek32(0x0739D888u + LUT_SEC + 0x08u);
    g_lw_d1u  = p_peek32(0x0739D888u + 0x00u);
    if (old <= 0) nav_lut_set(0);          /* leave the user's selection as it was */
    return 1;
}

u32 nav_lut_lw_mode(void) { return g_lw_mode; }
u32 nav_lut_lw_sig0(void) { return g_lw_sig0; }
u32 nav_lut_lw_sig1(void) { return g_lw_sig1; }
u32 nav_lut_lw_avg(int i) { return (i >= 0 && i < 8) ? g_lw_avg[i] : 0u; }
u32 nav_lut_lw_avm1(void) { return g_lw_avm1; }
u32 nav_lut_lw_d1u(void)  { return g_lw_d1u; }

int nav_lut_apply_kind1_from_template(void)
{
    u8 *src = (u8 *)LUT_IMG_KIND0;
    u8 *dst = (u8 *)LUT_IMG_KIND1;
    u32 i;
    int old;

    if (g_lw2_done) return 0;
    old = nav_lut_sel();
    if (old <= 0) nav_lut_set(1);
    if (nav_lut_sel() <= 0) return -1;
    g_lw2_done = 1u;
    for (i = 0; i < 0x210Cu; i++) g_img1_backup[i] = dst[i];
    for (i = 0; i < LUT_SEC; i++) dst[i] = src[i];   /* unit/params, not the LUT section */
    nav_lut_apply(dst);
    dcache_clean(dst, 0x210Cu);
    g_lw2_mode = p_peek32((u32)dst + LUT_SEC + 0x08u);
    for (i = 0; i < 8u; i++) g_lw2_avg[i] = p_peek32(0x85EEE9FCu + i * 4u);
    if (old <= 0) nav_lut_set(0);
    return 1;
}

u32 nav_lut_lw2_mode(void) { return g_lw2_mode; }
u32 nav_lut_lw2_avg(int i) { return (i >= 0 && i < 8) ? g_lw2_avg[i] : 0u; }
void nav_lut_avio_probe(void)
{
    u32 idx, img, i;

    if (AVIO_IDX < 0x80000000u || AVIO_IDX >= 0x88000000u) return;

    idx = p_peek32(AVIO_IDX);
    g_av_idx = idx;
    g_av_aux = p_peek32(AVIO_AUX);
    g_av_138 = p_peek8(AVIO_138);
    g_av_120 = p_peek32(AVIO_120);
    g_av_130 = p_peek32(AVIO_130);
    g_av_134 = p_peek32(AVIO_134);
    g_av_146 = p_peek16(AVIO_146);
    g_av_src = p_peek32(AVIO_SRC);
    g_av_src138 = 0u;
    if (g_av_src >= 0x80000000u && g_av_src < 0x88000000u) g_av_src138 = p_peek8(g_av_src + 0x138u);
    g_av_alt0m  = p_peek32(AVIO_ALT0 + AVIO_ALT_MODE);
    g_av_alt0s0 = p_peek32(AVIO_ALT0 + AVIO_ALT_SIG);
    g_av_alt0s1 = p_peek32(AVIO_ALT0 + AVIO_ALT_SIG + 4u);
    g_av_alt1m  = p_peek32(AVIO_ALT1 + AVIO_ALT_MODE);
    g_av_alt1s0 = p_peek32(AVIO_ALT1 + AVIO_ALT_SIG);
    g_av_alt1s1 = p_peek32(AVIO_ALT1 + AVIO_ALT_SIG + 4u);
    for (i = 0; i < 4u; i++) g_av_shadow[i] = p_peek32(AVIO_SHADOW + i * 4u);
    for (i = 0; i < AVIO_SLOTS; i++) {
        g_av_tab[i]  = p_peek32(AVIO_TAB + i * 4u);
        g_av_tab2[i] = p_peek32(AVIO_TAB2 + i * 2u) & 0xFFFFu;
        g_av_gtab[i] = p_peek32(GLOBAL_LUT + i * 4u);
    }
    g_av_mode0 = p_peek32(LUT_IMG_KIND0 + LUT_SEC + 0x08u);
    g_av_sig00 = p_peek32(LUT_IMG_KIND0 + LUT_SEC + LUT_SIG);
    g_av_sig01 = p_peek32(LUT_IMG_KIND0 + LUT_SEC + LUT_SIG + 4u);
    g_av_mode1 = p_peek32(LUT_IMG_KIND1 + LUT_SEC + 0x08u);
    g_av_sig10 = p_peek32(LUT_IMG_KIND1 + LUT_SEC + LUT_SIG);
    g_av_sig11 = p_peek32(LUT_IMG_KIND1 + LUT_SEC + LUT_SIG + 4u);
    g_av_d0u  = p_peek32(LUT_IMG_KIND0 + 0x00u);
    g_av_d0m  = p_peek32(LUT_IMG_KIND0 + 0x08u);
    g_av_d0sm = g_av_mode0;
    g_av_d0s0 = g_av_sig00;
    g_av_d0s1 = g_av_sig01;
    g_av_d0e  = p_peek32(LUT_IMG_KIND0 + LUT_SEC + 0xC20u);
    g_av_d1u  = p_peek32(LUT_IMG_KIND1 + 0x00u);
    g_av_d1m  = p_peek32(LUT_IMG_KIND1 + 0x08u);
    g_av_d1sm = g_av_mode1;
    g_av_d1s0 = g_av_sig10;
    g_av_d1s1 = g_av_sig11;
    g_av_d1e  = p_peek32(LUT_IMG_KIND1 + LUT_SEC + 0xC20u);
    if (idx >= LUT_IMG_SLOTS) return;

    img = ((u32 (*)(u32, u32))(IP_LOOKUP | 1u))(1u, idx);
    g_av_img = img;
    if (!img) return;
    g_av_mode = p_peek32(img + LUT_SEC + 0x08u);
    g_av_sig0 = p_peek32(img + LUT_SEC + LUT_SIG);
    g_av_sig1 = p_peek32(img + LUT_SEC + LUT_SIG + 4u);
}

u32 nav_lut_av_idx(void)  { return g_av_idx; }
u32 nav_lut_av_aux(void)  { return g_av_aux; }
u32 nav_lut_av_img(void)  { return g_av_img; }
u32 nav_lut_av_mode(void) { return g_av_mode; }
u32 nav_lut_av_sig0(void) { return g_av_sig0; }
u32 nav_lut_av_sig1(void) { return g_av_sig1; }
u32 nav_lut_av_tab(int i)  { return (i >= 0 && i < (int)AVIO_SLOTS) ? g_av_tab[i] : 0u; }
u32 nav_lut_av_tab2(int i) { return (i >= 0 && i < (int)AVIO_SLOTS) ? g_av_tab2[i] : 0u; }
u32 nav_lut_av_mode0(void) { return g_av_mode0; }
u32 nav_lut_av_mode1(void) { return g_av_mode1; }
u32 nav_lut_av_sig00(void) { return g_av_sig00; }
u32 nav_lut_av_sig01(void) { return g_av_sig01; }
u32 nav_lut_av_sig10(void) { return g_av_sig10; }
u32 nav_lut_av_sig11(void) { return g_av_sig11; }
u32 nav_lut_av_gtab(int i) { return (i >= 0 && i < (int)AVIO_SLOTS) ? g_av_gtab[i] : 0u; }
u32 nav_lut_av_d0u(void)  { return g_av_d0u; }
u32 nav_lut_av_d0m(void)  { return g_av_d0m; }
u32 nav_lut_av_d0sm(void) { return g_av_d0sm; }
u32 nav_lut_av_d0s0(void) { return g_av_d0s0; }
u32 nav_lut_av_d0s1(void) { return g_av_d0s1; }
u32 nav_lut_av_d0e(void)  { return g_av_d0e; }
u32 nav_lut_av_d1u(void)  { return g_av_d1u; }
u32 nav_lut_av_d1m(void)  { return g_av_d1m; }
u32 nav_lut_av_d1sm(void) { return g_av_d1sm; }
u32 nav_lut_av_d1s0(void) { return g_av_d1s0; }
u32 nav_lut_av_d1s1(void) { return g_av_d1s1; }
u32 nav_lut_av_d1e(void)  { return g_av_d1e; }
u32 nav_lut_av_138(void)  { return g_av_138; }
u32 nav_lut_av_120(void)  { return g_av_120; }
u32 nav_lut_av_130(void)  { return g_av_130; }
u32 nav_lut_av_134(void)  { return g_av_134; }
u32 nav_lut_av_146(void)  { return g_av_146; }
u32 nav_lut_av_src(void)  { return g_av_src; }
u32 nav_lut_av_src138(void) { return g_av_src138; }
u32 nav_lut_av_alt0_mode(void) { return g_av_alt0m; }
u32 nav_lut_av_alt0_sig0(void) { return g_av_alt0s0; }
u32 nav_lut_av_alt0_sig1(void) { return g_av_alt0s1; }
u32 nav_lut_av_alt1_mode(void) { return g_av_alt1m; }
u32 nav_lut_av_alt1_sig0(void) { return g_av_alt1s0; }
u32 nav_lut_av_alt1_sig1(void) { return g_av_alt1s1; }
u32 nav_lut_av_shadow(int i) { return (i >= 0 && i < 4) ? g_av_shadow[i] : 0u; }
