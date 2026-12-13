/* keyfilter.c -- see keyfilter.h for why this exists, where it sits and what it never touches.
 *
 * Shape: the same fail-closed coder osd_off.c and keyswallow.c use -- verify the real bytes,
 * write, READ BACK, and restore only what is still ours.  No libc, no allocation, no division.
 */
#include "plat_gx9.h"
#include "smp_cache.h"
#include "keyfilter.h"

/* keyfilter.S: the thunk target.  Declared here because the C side takes its address. */
extern void kf_entry(void);

#define KF_MAGIC 0x4B464C54u        /* "KFLT" */

static struct {
    u32 magic;
    u32 status;
    u32 orig;           /* the ANALYSED original word: release always restores THIS      */
    u32 sitew;          /* the site word as READ (log kftst=; may be OUR B.W)            */
    u32 patch;          /* the B.W this module installs                                  */
    u32 mask;           /* the bits to swallow (log kfmask=)                             */
    u32 verified;       /* 1 = thunk AND site read back                                  */
    u32 released;       /* 1 = release put the original word back                        */
    u32 fired;          /* kf_entry entries                                              */
    u32 cleared;        /* entries where the mask actually changed                       */
    u32 nextw;          /* p_peek32(KF_NEXT) as READ (log kfnw=)                          */
    u8  installed;
    u8  adopt;
} g;

static u32 ro_u32(const u8 *p)
{
    return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) | ((u32)p[3] << 24);
}

/* Thumb-2 B.W T4, the same encoder navanav.c / osd_off.c use. */
static int enc_bw(u32 at, u32 to, u8 out[4])
{
    int off = (int)((to & ~1u) - (at + 4u));
    u32 o;
    u16 h1, h2;
    if (off < -0x1000000 || off > 0xFFFFFE) return -1;
    o = (u32)off;
    h1 = (u16)(0xF000u | (((o >> 24) & 1u) << 10) | ((o >> 12) & 0x3FFu));
    h2 = (u16)(0x9000u
               | (((~(((o >> 23) & 1u) ^ ((o >> 24) & 1u))) & 1u) << 13)
               | (((~(((o >> 22) & 1u) ^ ((o >> 24) & 1u))) & 1u) << 11)
               | ((o >> 1) & 0x7FFu));
    out[0] = (u8)h1; out[1] = (u8)(h1 >> 8); out[2] = (u8)h2; out[3] = (u8)(h2 >> 8);
    return 0;
}

/* Decode a Thumb-2 BL or B.W (T4) at `at` and return its target, or 0. */
static u32 dec_bl(u32 word, u32 at)
{
    u32 h1 = word & 0xFFFFu, h2 = (word >> 16) & 0xFFFFu;
    u32 s, i10, j1, j2, i11, i1, i2, off;
    if ((h1 >> 11) != 0x1Eu) return 0u;
    s = (h1 >> 10) & 1u; i10 = h1 & 0x3FFu;
    if ((h2 >> 14) != 3u && (h2 >> 14) != 2u) return 0u;
    if (((h2 >> 12) & 1u) != 1u) return 0u;
    j1 = (h2 >> 13) & 1u; j2 = (h2 >> 11) & 1u; i11 = h2 & 0x7FFu;
    i1 = (~(j1 ^ s)) & 1u;
    i2 = (~(j2 ^ s)) & 1u;
    off = (s << 24) | (i1 << 23) | (i2 << 22) | (i10 << 12) | (i11 << 1);
    if (s) off |= 0xFE000000u;
    return at + 4u + off;
}

static u32 thunk_is_ff(void)
{
    u32 i;
    for (i = 0; i < KF_THUNK_LEN; i++) if (p_peek8(KF_THUNK + i) != 0xFFu) return 0u;
    return 1u;
}

/* one aligned word write + SMP cache sync + read back; 1 = the word is what we asked for. */
static u32 poke_and_check(u32 at, u32 word)
{
    u32 i;
    for (i = 0; i < 2u; i++) {
        u32 irq = irq_lock();
        p_poke32(at, word);
        gx9_icache_sync_smp((void *)at, 4u);
        irq_restore(irq);
        if (p_peek32(at) == word) return 1u;
    }
    return 0u;
}

/* ---- the runtime filter ---------------------------------------------------
 * Called from kf_entry (keyfilter.S) for EVERY record_writer call, i.e. five times per key
 * tick while the menu is open.  Two compares and an AND in the common case. */
u32 kf_filter(u32 rec, u32 mask)
{
    u32 clear;

    if (g.magic != KF_MAGIC || !g.installed) return mask;
    g.fired++;
    /* 2026-12-11 run4: filtering group A alone was NOT enough -- the camera still acted on the
     * menu keys (kfcleared=84, yet the UI moved with every press).  The published record is
     * one 0x54-byte blob and the camera may read any of its four groups, so every menu bit has
     * to go from A, B and C.
     *
     * 2026-12-12 CORRECTION: the old note here claimed "group B's mask carries the dial
     * direction as 1/2/4/8 and a 0x200 marker -- none of those bits are in KF_DEF_MASK".  The
     * second half was FALSE: 0x8 is K_UP and IS in KF_DEF_MASK, so the blanket clear removed
     * dial 2's negative direction (decode(key+0x36, 4, 8)) from group B on every tick, and with
     * it r6 bit24's 0x1000 marker.  That is a key cross-talk: a menu key silently disables a
     * dial direction.  The dial nibble is now excluded for group B only; group A and C keep the
     * full mask, group D is still never touched. */
    if (rec == KF_GROUP_D) {
        /* Group D is the command-key group: clear ONLY Fn2.  Power/shutter bits (the reason this
         * group was previously untouched) stay exactly as the firmware built them. */
        u32 fclear = g.mask & KF_K_FN2;
        if ((mask & fclear) == 0u) return mask;
        g.cleared++;
        return mask & ~fclear;
    }
    clear = g.mask;
    if (rec == KF_GROUP_B) clear &= ~KF_DIAL_NIBBLE;
    if ((mask & clear) == 0u) return mask;
    g.cleared++;
    return mask & ~clear;
}

unsigned keyfilter_install(u32 mask)
{
    u32 patch, thunk[2], i;
    u8 bw[4];

    g.magic = KF_MAGIC;
    g.status = KF_OK;
    g.nextw = p_peek32(KF_NEXT);
    g.installed = 0u;
    g.adopt = 0u;
    g.verified = 0u;
    g.released = 0u;
    g.orig = KF_ORIG;
    g.sitew = 0u;
    g.patch = 0u;
    g.mask = mask;
    g.fired = g.cleared = 0u;

    if (!mask) { g.status = KF_WHY_MASK; return g.status; }

    /* (a) the context that makes the site unique.  Nothing written yet. */
    if (p_peek32(KF_NEXT) != KF_NEXT_W || p_peek32(KF_NEXT2) != KF_NEXT2_W) {
        g.status = KF_WHY_SIG;
        return g.status;
    }

    /* (b) encode the B.W and prove it decodes back to the thunk BEFORE it is written */
    if (enc_bw(KF_SITE, KF_THUNK, bw) != 0) { g.status = KF_WHY_ENC; return g.status; }
    if (dec_bl(ro_u32(bw), KF_SITE) != KF_THUNK) { g.status = KF_WHY_ENC; return g.status; }
    patch = ro_u32(bw);
    g.patch = patch;

    /* (c) the site three ways: ORIG / OUR B.W (adopt) / OTHER (refuse) */
    g.sitew = p_peek32(KF_SITE);
    if (g.sitew == KF_ORIG) {
        /* normal install */
    } else if (g.sitew == patch) {
        g.adopt = 1u;
    } else {
        g.status = KF_WHY_SIG;
        return g.status;
    }

    /* (d) the thunk area: 0xFF (first flight) or our own instruction word */
    if (!thunk_is_ff() && p_peek32(KF_THUNK) != KF_THUNK_INSN) {
        g.status = KF_WHY_SLOT;
        return g.status;
    }

    /* (e) write the thunk with THIS image's handler literal, read it back */
    thunk[0] = KF_THUNK_INSN;
    thunk[1] = ((u32)(void *)kf_entry) | 1u;
    {
        u32 irq = irq_lock();
        p_poke32(KF_THUNK, thunk[0]);
        p_poke32(KF_THUNK + KF_THUNK_HOOK, thunk[1]);
        gx9_icache_sync_smp((void *)KF_THUNK, KF_THUNK_LEN);
        irq_restore(irq);
    }
    if (p_peek32(KF_THUNK) != thunk[0] || p_peek32(KF_THUNK + KF_THUNK_HOOK) != thunk[1]) {
        g.status = KF_WHY_READBK;
        return g.status;
    }

    /* (f) patch the site, read it back; a mismatch puts the original back unconditionally */
    if (!poke_and_check(KF_SITE, patch)) {
        (void)poke_and_check(KF_SITE, KF_ORIG);
        g.status = KF_WHY_READBK;
        return g.status;
    }

    g.verified = 1u;
    g.installed = 1u;
    for (i = 0; i < 1u; i++) { }        /* keep the compiler from folding the counters */
    return g.status;
}

void keyfilter_release(void)
{
    if (g.magic != KF_MAGIC || !g.installed) return;
    if (p_peek32(KF_SITE) == g.patch) {
        if (poke_and_check(KF_SITE, g.orig)) g.released = 1u;
        else g.status = KF_WHY_READBK;
    }
    g.installed = 0u;
    /* the thunk is NOT wiped: another core may still have the old B.W in its I-cache */
}

int keyfilter_recover(void)
{
    u8 bw[4];
    u32 patch;

    /* A soft power-off keeps the RAM program page AND the loader-slot thunk, while init_mem()
     * zeroes this module's state -- so release() returns early and the camera keeps branching
     * into our thunk for ever (the "keys are dead until the battery comes out" report).  Only
     * the exact B.W this build would write is restored; anything else is left alone. */
    if (enc_bw(KF_SITE, KF_THUNK, bw) != 0) return 0;
    patch = ro_u32(bw);
    if (p_peek32(KF_SITE) != patch) return 0;
    return (int)poke_and_check(KF_SITE, KF_ORIG);
}

unsigned keyfilter_installed(void) { return (g.magic == KF_MAGIC && g.installed) ? 1u : 0u; }
unsigned keyfilter_status(void)    { return (g.magic == KF_MAGIC) ? g.status : KF_OK; }
unsigned keyfilter_mask(void)      { return (g.magic == KF_MAGIC) ? g.mask : 0u; }

void keyfilter_set_mask(u32 mask)
{
    if (g.magic == KF_MAGIC && g.installed) g.mask = mask;
}
unsigned keyfilter_fired(void)     { return (g.magic == KF_MAGIC) ? g.fired : 0u; }
unsigned keyfilter_cleared(void)   { return (g.magic == KF_MAGIC) ? g.cleared : 0u; }
unsigned keyfilter_adopt(void)     { return (g.magic == KF_MAGIC) ? g.adopt : 0u; }
unsigned keyfilter_sitew(void)     { return (g.magic == KF_MAGIC) ? g.sitew : 0u; }
unsigned keyfilter_nextw(void)     { return (g.magic == KF_MAGIC) ? g.nextw : 0u; }
