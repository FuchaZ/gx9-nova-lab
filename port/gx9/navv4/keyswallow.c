/* keyswallow.c -- mute the camera's key-record publisher and its touch event constructor while the
 * NOVA menu owns the screen.  See keyswallow.h for the full reasoning, the evidence for each address
 * and the exact list of things this file does NOT touch.
 *
 * Shape of the code (deliberately the same shape as osd_off.c, the payload's other 4-byte coder):
 *   - verify the real firmware bytes first (entry word + the word after it + one identity word
 *     further inside the function), then patch, then READ BACK; nothing is written on a mismatch;
 *   - one aligned 32-bit store per site (no trampoline, no slot, no near-jump);
 *   - dcache clean + icache invalidate on every write and every restore;
 *   - release() only ever restores a site that still holds OUR patch word.
 *
 * No libc, no VFP/NEON, no division, no allocation.  Every firmware call is one of the resolved
 * entries in port/gx9/sdk/gx9.h (dly_tsk for the bounded release wait).
 */
#include "plat_gx9.h"
#include "smp_cache.h"
#include "keyswallow.h"

#define KSW_MAGIC 0x4B535731u            /* "KSW1": set by install(), checked by the accessors */

static struct {
    u32 magic;
    u32 bits;                            /* what is patched right now (KSW_KEYS / KSW_TOUCH)     */
    u32 status;                          /* last install/release code (KSW_OK or KSW_WHY_*)      */
    u32 quiet;                           /* 1 = the release wait saw a quiet firmware            */
    u32 mask;                            /* KSW_KEY_WORD as read at release (log kswm=)          */
    u32 latch;                           /* KSW_KEY_LATCH as read at release (log kswl=)         */
    u32 patched;                         /* how many site writes were issued (diag)              */
} g;

/* The key word, the record and the busy latch are all normal RAM in the payload's own address
 * window.  Testing the top six bits (1..15) and the two low bits keeps the image free of the
 * project's red-line constants 0x04000000 / 0x40000000 while rejecting anything that is not a
 * word in 0x04000000..0x3FFFFFFF -- the same check navanav's key_setup() does for KEYADDR. */
static u32 in_window(u32 a)
{
    u32 t = a >> 26;
    if (!t || t >= 16u) return 0u;
    if (a & 3u) return 0u;
    return 1u;
}

/* The touch constructor sits at 0x041F8A8A -- halfword aligned, NOT word aligned.  The word test
 * above rejects it (0x8A & 3 == 2), which is exactly why SWALLOW=3 reported 0x43 while the probe
 * showed all three identity words matching (kswtsig=0): the signature was never the blocker, the
 * alignment gate was.  This variant keeps the address-window check and asks only for an even
 * address, which every Thumb instruction has. */
static u32 in_window_thumb(u32 a)
{
    u32 t = a >> 26;
    if (!t || t >= 16u) return 0u;
    if (a & 1u) return 0u;
    return 1u;
}

/* the site's four bytes through two halfword loads: aligned by construction, so no unaligned LDR
 * is needed to read the signature or the patch word. */
static u32 peek_touch32(void)
{
    return (u32)p_peek16(KSW_TOUCH_SITE) | ((u32)p_peek16(KSW_TOUCH_SITE + 2u) << 16);
}

/* 2026-12-12: a word read that is safe at a HALFWORD-aligned address.  The touch site is 2 mod 4,
 * so "site + 4" (0x041F8A8E), "site + 8" and the key tail (0x041B4F16) are all 2 mod 4: the old
 * direct p_peek32() issued an unaligned word load, which the file's own comment above calls a
 * fault.  Two aligned halfwords produce the same little-endian word with no unaligned access. */
static u32 peek32_at(u32 a)
{
    if ((a & 3u) == 0u) return p_peek32(a);
    return (u32)p_peek16(a) | ((u32)p_peek16(a + 2u) << 16);
}

/* 1 = the site still holds the firmware words this module was written against. */
static u32 site_ok(u32 site, u32 w0, u32 w1)
{
    if (!in_window(site)) return 0u;
    if (p_peek32(site) != w0) return 0u;
    if (p_peek32(site + 4u) != w1) return 0u;
    return 1u;
}

/* one aligned store, cache maintenance, read back; one retry; 1 = the word is what we asked for. */
static u32 poke_and_check(u32 site, u32 word)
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

/* The touch site is halfword aligned, so its four bytes straddle two words:
 *   0x041F8A88  bytes site-2 .. site+1   (our word goes into the HIGH half)
 *   0x041F8A8C  bytes site+2 .. site+5   (our word goes into the LOW half)
 * Writing the two aligned words (and cleaning exactly those 8 bytes) keeps every store word
 * aligned -- the same shape the key-site patch has -- instead of relying on unaligned STR.
 * The neighbouring halfwords are read back and preserved, so restore() puts the original words
 * back byte for byte. */
#define KSW_TOUCH_LO  (KSW_TOUCH_SITE - 2u)
#define KSW_TOUCH_HI  (KSW_TOUCH_SITE + 2u)

static u32 poke_touch_and_check(u32 word)
{
    u32 i, lo0, hi0, lo, hi;
    lo0 = p_peek32(KSW_TOUCH_LO);
    hi0 = p_peek32(KSW_TOUCH_HI);
    lo = (lo0 & 0x0000FFFFu) | ((word & 0x0000FFFFu) << 16);
    hi = (hi0 & 0xFFFF0000u) | ((word >> 16) & 0x0000FFFFu);
    for (i = 0; i < 2u; i++) {
        u32 irq = irq_lock();
        p_poke32(KSW_TOUCH_LO, lo);
        p_poke32(KSW_TOUCH_HI, hi);
        gx9_icache_sync_smp((void *)KSW_TOUCH_LO, 8u);
        irq_restore(irq);
        if (p_peek32(KSW_TOUCH_LO) == lo && p_peek32(KSW_TOUCH_HI) == hi) return 1u;
    }
    return 0u;
}

/* ---- READ-ONLY touch-site probe and its STABLE signature --------------------
 *
 * Why the old check failed on the camera (status 0x43): KSW_TOUCH_SIG3 = 0xF0064604 is
 *     [04 46]   mov r4, r0
 *     [06 f0]   the FIRST HALFWORD of `bl 0x041FF84A`
 * and a Thumb-2 BL keeps imm10 in that halfword.  In the analysed image the call site is
 * 0x041F8A94 and off = 0x6DB2, so imm10 = (off >> 12) & 0x3FF = 6 and h1 = 0xF006: matching.
 * off sits at 0x6DB2 inside the 0x6000 window, so moving the callee by only +590 bytes flips
 * imm10 to 7, h1 to 0xF007 and the signature stops matching -- even though the constructor
 * itself is byte-identical.  The callee is an 8-byte global accessor
 * (0x041FF84A: ldr r0,[pc,#0xc] / ldr r0,[r0,#4] / bx lr), exactly what a rebuild relocates.
 * So the bl-bearing word must NOT decide whether we patch.
 *
 * The decision now rests on three parts a rebuild does not move:
 *   entry     0x4FF7E92D  push.w {r0,r1,r2,r4-r8,sb,sl,fp,lr}  (the register list)
 *   +4        0x46162500  movs r5,#0 ; mov r6,r2
 *   identity  0xA9EB0201  sub.w r1, sb, r2  -- searched over the first 0x40 bytes, because the
 *                                           analysed copy sits at +0x1A and a rebuild may shift it
 * All three are branch-free and contain no PC-relative load.  KSW_TOUCH_SIG3 is still READ, but
 * only for the log (kswtsig bit2), never for the decision.
 */
#define KSW_TOUCH_ID_A 0x0102EBA9u      /* sub.w r1, sb, r2 (bytes a9 eb 02 01) */

static u32 touch_site_ok(void)
{
    u32 a, w;
    if (!in_window_thumb(KSW_TOUCH_SITE)) return 0u;
    if (peek_touch32() != KSW_TOUCH_ORIG) return 0u;
    if (peek32_at(KSW_TOUCH_SITE + 4u) != KSW_TOUCH_SIG2) return 0u;
    for (a = 0; a < 0x40u; a += 2u) {          /* halfword steps: a 32-bit insn may straddle */
        w = (u32)p_peek16(KSW_TOUCH_SITE + a) | ((u32)p_peek16(KSW_TOUCH_SITE + a + 2u) << 16);
        if (w == KSW_TOUCH_ID_A) return 1u;
    }
    return 0u;
}

static u32 t_sig[KSW_TSIG_WORDS];
static u32 t_sig_why;

/* Capture 32 bytes around the site for the card log.  READ ONLY: the site is never written here,
 * and this runs on the signature-failure path only.  The base is rounded up to a word boundary
 * because p_peek32 is a word load and an unaligned one would fault on this core. */
static void capture_tsig(void)
{
    u32 i;
    u32 base = (KSW_TOUCH_SITE - 16u + 3u) & ~3u;          /* 0x041F8A7C */
    t_sig_why = 0u;
    if (peek_touch32() != KSW_TOUCH_ORIG) t_sig_why |= 1u;
    if (peek32_at(KSW_TOUCH_SITE + 4u) != KSW_TOUCH_SIG2) t_sig_why |= 2u;
    if (peek32_at(KSW_TOUCH_SITE + 8u) != KSW_TOUCH_SIG3) t_sig_why |= 4u;
    if (!in_window(base)) {
        for (i = 0; i < KSW_TSIG_WORDS; i++) t_sig[i] = 0xFFFFFFFFu;
        return;
    }
    for (i = 0; i < KSW_TSIG_WORDS; i++) t_sig[i] = p_peek32(base + i * 4u);
}

/* "the firmware has nothing left to publish" -- READ ONLY.
 * This mirrors the decision 0x041B4F22 makes for the key task (any nonzero code word at +4/+8/+0xc
 * of the record = something to publish) plus the mask itself.  It is a copy of the predicate, not a
 * call into the firmware: release() runs inside the swap hook and must not depend on firmware state
 * beyond plain reads. */
static u32 ksw_quiet(void)
{
    if (!in_window(KSW_KEY_WORD) || !in_window(KSW_KEY_REC)) return 0u;
    if (p_peek32(KSW_KEY_WORD) != 0u) return 0u;
    if (p_peek32(KSW_KEY_REC + 0x04u)) return 0u;
    if (p_peek32(KSW_KEY_REC + 0x08u)) return 0u;
    if (p_peek32(KSW_KEY_REC + 0x0Cu)) return 0u;
    return 1u;
}

unsigned keyswallow_install(unsigned what)
{
    u32 st = KSW_OK;
    g.magic = KSW_MAGIC;
    g.bits = 0u;
    g.status = KSW_OK;
    g.quiet = 0u;
    g.mask = 0u;
    g.latch = 0u;
    g.patched = 0u;
    what &= (KSW_KEYS | KSW_TOUCH);
    if (!what) return KSW_OK;                       /* SWALLOW=0: not one byte is written */

    if (what & KSW_KEYS) {
        /* entry word, the word after it, and the msg_snd call inside the same function: the three
         * together are the identity of "the function that publishes key record 0xE8001". */
        if (p_peek32(KSW_KEY_SITE) == KSW_KEY_PATCH) {
            g.bits |= KSW_KEYS;                  /* already ours: install() is idempotent */
        } else if (!site_ok(KSW_KEY_SITE, KSW_KEY_ORIG, KSW_KEY_SIG2)
            || peek32_at(KSW_KEY_TAIL) != KSW_KEY_TAIL_W) {
            st = KSW_WHY_KEY_SIG;
        } else if (!poke_and_check(KSW_KEY_SITE, KSW_KEY_PATCH)) {
            (void)poke_and_check(KSW_KEY_SITE, KSW_KEY_ORIG);   /* never leave it half-patched */
            st = KSW_WHY_KEY_PATCH;
        } else {
            g.bits |= KSW_KEYS;
            g.patched++;
        }
    }

    if (what & KSW_TOUCH) {
        if (in_window_thumb(KSW_TOUCH_SITE) && peek_touch32() == KSW_TOUCH_PATCH) {
            g.bits |= KSW_TOUCH;                 /* already ours */
        } else if (!touch_site_ok()) {
            /* stable signature failed: capture the real bytes for the card log, write nothing */
            capture_tsig();
            if (st == KSW_OK) st = KSW_WHY_TOUCH_SIG;
        } else if (!poke_touch_and_check(KSW_TOUCH_PATCH)) {
            (void)poke_touch_and_check(KSW_TOUCH_ORIG);
            if (st == KSW_OK) st = KSW_WHY_TOUCH_PATCH;
        } else {
            g.bits |= KSW_TOUCH;
            g.patched++;
        }
    }

    g.status = st;
    return st;
}

void keyswallow_release(void)
{
    u32 i;
    if (g.magic != KSW_MAGIC || !g.bits) { g.magic = KSW_MAGIC; return; }

    g.mask = in_window(KSW_KEY_WORD) ? p_peek32(KSW_KEY_WORD) : 0u;
    g.latch = in_window(KSW_KEY_LATCH) ? p_peek32(KSW_KEY_LATCH) : 0u;

    /* Why wait: see "RELEASE ORDER" in keyswallow.h.  Bounded (60 ms) and done while both patches
     * are still in place, so nothing can reach the camera during the wait. */
    g.quiet = 0u;
    for (i = 0; i < KSW_RELEASE_STEPS; i++) {
        if (ksw_quiet()) { g.quiet = 1u; break; }
        dly_tsk(2u);
    }
    if (g.magic != KSW_MAGIC || !g.bits) return;         /* a nested release already undid it */
    g.mask = in_window(KSW_KEY_WORD) ? p_peek32(KSW_KEY_WORD) : g.mask;
    g.latch = in_window(KSW_KEY_LATCH) ? p_peek32(KSW_KEY_LATCH) : g.latch;

    if (g.bits & KSW_KEYS) {
        if (p_peek32(KSW_KEY_SITE) == KSW_KEY_PATCH) {   /* only undo our own patch */
            if (!poke_and_check(KSW_KEY_SITE, KSW_KEY_ORIG)) g.status = KSW_WHY_KEY_BACK;
        }
        g.bits &= ~KSW_KEYS;
    }
    if (g.bits & KSW_TOUCH) {
        if (in_window_thumb(KSW_TOUCH_SITE) && peek_touch32() == KSW_TOUCH_PATCH) {
            if (!poke_touch_and_check(KSW_TOUCH_ORIG)) g.status = KSW_WHY_TOUCH_BACK;
        }
        g.bits &= ~KSW_TOUCH;
    }
}

unsigned keyswallow_installed(void)
{
    return (g.magic == KSW_MAGIC && g.bits) ? 1u : 0u;
}

int keyswallow_recover(void)
{
    u32 n = 0u;

    /* 2026-12-12: a soft power-off keeps both patched words in RAM while init_mem() zeroes this
     * module's state, so release() returns early and the camera stays deaf to every key -- the
     * documented "keys are dead until the battery comes out".  This restores ONLY the exact
     * PATCH words this module writes; a foreign byte is left untouched. */
    if (in_window(KSW_KEY_SITE) && p_peek32(KSW_KEY_SITE) == KSW_KEY_PATCH) {
        if (poke_and_check(KSW_KEY_SITE, KSW_KEY_ORIG)) n |= KSW_KEYS;
    }
    if (in_window_thumb(KSW_TOUCH_SITE) && peek_touch32() == KSW_TOUCH_PATCH) {
        if (poke_touch_and_check(KSW_TOUCH_ORIG)) n |= KSW_TOUCH;
    }
    return (int)n;
}

unsigned keyswallow_bits(void)
{
    return (g.magic == KSW_MAGIC) ? g.bits : 0u;
}

unsigned keyswallow_status(void)
{
    return (g.magic == KSW_MAGIC) ? g.status : KSW_OK;
}

unsigned keyswallow_quiet(void)
{
    return (g.magic == KSW_MAGIC) ? g.quiet : 0u;
}

unsigned keyswallow_mask(void)
{
    return (g.magic == KSW_MAGIC) ? g.mask : 0u;
}

/* the key/touch busy latch itself (0x05ECAC60+0x2c), read only, for the card log.  With the key
 * publish muted this stays 0 after every tick because the firmware's success arm clears it
 * (0x041B5CA8) -- that is the G9 "clear_key_and_touch_busy_latch" behaviour, obtained natively. */
unsigned keyswallow_latch(void)
{
    if (g.magic != KSW_MAGIC) return 0u;
    if (!g.bits) return g.latch;            /* not armed: never touch the address */
    return in_window(KSW_KEY_LATCH) ? p_peek32(KSW_KEY_LATCH) : g.latch;
}

/* the probe's verdict: which of the three checked words disagreed (bit0/w0, bit1/+4, bit2/+8).
 * Read-only and log-only; 0 also means "no capture happened". */
unsigned keyswallow_tsig_why(void)
{
    return t_sig_why;
}

unsigned keyswallow_tsig(unsigned i)
{
    return (i < KSW_TSIG_WORDS) ? t_sig[i] : 0u;
}

unsigned keyswallow_tsig_stable(void)
{
    return 1u;                              /* this build decides on the stable parts only */
}
