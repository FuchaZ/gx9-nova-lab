/* pix_guard.c -- see pix_guard.h for why this exists and what it refuses.
 *
 * Cost: PIX_SAMPLES (8) word loads on the first swap only.  Once the buffer looks like pixels the
 * module latches and every later call is one compare, so the steady-state swap path is unchanged.
 */
#include "plat_gx9.h"
#include "pix_guard.h"

#define BYTES_PX 4u

static struct {
    u32 ok;         /* 1 = the buffer has been accepted; stop sampling            */
    u32 tries;      /* swaps spent waiting (log pix_tries=)                       */
    u32 zero;       /* samples equal to 0x00000000                               */
    u32 ones;       /* samples equal to 0xFFFFFFFF                               */
    u32 alpha;      /* samples with a legal alpha byte                           */
    u32 uniform;    /* samples equal to the first one                            */
    u32 last;       /* PG_OK or PG_WHY_PIX of the last call                      */
} g;

/* The payload only ever runs with the program segment mapped; the front buffer is ordinary RAM.
 * Same window test the payload's other readers use: reject 0 and the top-six-bits-zero space,
 * which keeps the image free of the project's red-line constants. */
static u32 in_ram(u32 a)
{
    u32 t = a >> 26;
    if (!t || t >= 16u) return 0u;
    return 1u;
}

void pix_guard_reset(void)
{
    g.ok = 0u;
    g.tries = 0u;
    g.zero = 0u;
    g.ones = 0u;
    g.alpha = 0u;
    g.uniform = 0u;
    g.last = PG_OK;
}

void pix_guard_latch(void)
{
    g.ok = 1u;
    g.last = PG_OK;
}

u32 pix_guard_ok(u32 base, u32 stride)
{
    u32 extent, step, first, i, zero = 0u, ones = 0u, alpha_ok = 0u, uniform = 0u;

    if (g.ok) return 1u;
    g.tries++;
    g.last = PG_OK;

    if (!in_ram(base) || !stride || (stride & 3u)) {
        g.last = PG_WHY_PIX;
        return 0u;
    }

    extent = (u32)(SCR_H - 1u) * stride + SCR_W * BYTES_PX;
    step = (extent / PIX_SAMPLES) & ~3u;
    if (!step) step = 4u;

    first = p_peek32(base);
    for (i = 0u; i < PIX_SAMPLES; i++) {
        u32 v = p_peek32(base + i * step);
        u32 al = v & 0xFFu;
        /* 2026-12-12 REVERTED: a clean+invalidate per sample was added here and then taken out
         * again.  It changed WHEN the guard accepts: in the shipped build the CPU's stale lines
         * made it wait ~3 s for a painted frame, with the clean it accepted a blank 0x010101FF
         * buffer ~50 ms after mount and composed the menu over a frame the display layer was
         * still initialising.  The coherence question is real (see navanav's hash_fb_band) but
         * it needs a guard that also refuses a "too uniform" frame, tested on hardware first. */
        if (al == 0u || al == 0xFFu) alpha_ok++;
        if (v == 0u) zero++;
        if (v == 0xFFFFFFFFu) ones++;
        if (v == first) uniform++;
    }
    g.zero = zero;
    g.ones = ones;
    g.alpha = alpha_ok;
    g.uniform = uniform;

    /* all-zero / all-erased: the buffer has never been painted */
    if (zero == PIX_SAMPLES || ones == PIX_SAMPLES) {
        g.last = PG_WHY_PIX;
        return 0u;
    }
    /* the alpha byte is 0x00 or 0xFF in every pixel the firmware writes; a buffer full of
     * arbitrary words (code, pointers, a stale shadow block) fails this */
    if (alpha_ok * 100u < PIX_SAMPLES * PIX_ALPHA_PCT) {
        g.last = PG_WHY_PIX;
        return 0u;
    }
    /* one value everywhere: a uniform fill is not a composed page */
    if (uniform == PIX_SAMPLES) {
        g.last = PG_WHY_PIX;
        return 0u;
    }

    g.ok = 1u;
    return 1u;
}

u32 pix_guard_tries(void)   { return g.tries; }
u32 pix_guard_zero(void)    { return g.zero; }
u32 pix_guard_ones(void)    { return g.ones; }
u32 pix_guard_alpha(void)   { return g.alpha; }
u32 pix_guard_uniform(void) { return g.uniform; }
u32 pix_guard_last(void)    { return g.last; }
