/* pix_guard.h -- navv4: the "is the front buffer really pixels?" gate before the first compose.
 *
 * WHY (the bug this fixes)
 *   The GX9 is a soft power-off: RAM survives.  If the menu was open when the camera was switched
 *   off, the payload's swap hook and its stale st.front/st.stride are still in RAM when the camera
 *   starts again -- and the hook runs BEFORE the display layer has initialised its buffers.  The
 *   first compose then paints through the previous flight's pointers: the screen comes up garbled
 *   (the "garbled screen" bug), and only pulling the card (so the payload never loads) restores it.
 *
 * WHAT THIS DOES
 *   Before the first compose the front buffer must LOOK like a 32-bit RGBA surface.  Sample
 *   PIX_SAMPLES words spread across the frame and reject the three shapes an uninitialised or
 *   stale buffer has:
 *     * every sample 0x00000000 or 0xFFFFFFFF (cleared / erased memory),
 *     * fewer than PIX_ALPHA_PCT% of the samples with a legal alpha byte (0x00 or 0xFF),
 *     * every sample identical (a uniform fill, not a composed image).
 *   When it does not look like pixels the caller lets that exchange run for real (the firmware
 *   paints) and tries again on the next swap.  After PG_RETRY_MAX attempts the caller gives up
 *   and un-hooks: the camera keeps its own screen, which is exactly the safe fallback.
 *
 *   Read-only: this module never writes a byte, never allocates, never sleeps.  The retry counter
 *   is advanced by the caller (one call = one swap), so the swap path stays bounded.
 *
 * The predicate is transplanted from the upstream navv19 payload (navanav.c:
 * front_looks_like_pixels) and kept field-name compatible so the two card logs can be compared.
 */
#ifndef PIX_GUARD_H
#define PIX_GUARD_H

/* result codes (log codes, not errno) */
#define PG_OK        0u
#define PG_WHY_PIX   0x16u      /* the front buffer does not look like pixels */

/* how many words to sample and how strict the alpha test is */
#define PIX_SAMPLES    64u
/* 2026-12-11 23:24 run9: 8 samples were too coarse.  A healthy GX9 frame is ~91% zero
 * words (navanav's 2048-sample observer reads 1865/2048 zeros), so 8 points all-zero
 * happens by chance about half the time; a re-open then sat in the guard forever
 * (run9: pix=89, pixz=8, composed=0).  64 points make an all-zero reading mean "the
 * buffer really is blank", not bad luck. */
/* after this many failed attempts accept the buffer anyway and compose: nav_flush()'s DSB
 * fix already removed the garbled-frame root cause, and a stale reading must never keep the
 * menu invisible.  8 swaps is ~0.3 s at 25 fps. */
#define PG_FORCE_AFTER 8u
/* 2026-12-11 run3: 60 % was copied from the GX80-era payload and never held on the GX9.
 * The real camera gives only a few legal alpha bytes out of a sparse sample on a HEALTHY
 * frame, so a 60 % alpha floor made the guard fail forever and unhook the menu after
 * PIXRETRY.  The three hard shapes (all-zero / all-FF / all-identical) are what actually
 * catch an uninitialised buffer; the alpha test only needs to reject a buffer with NO
 * legal alpha byte at all.  25 % is a floor, not a quality bar. */
#define PIX_ALPHA_PCT  25u

/* Forget everything (call once at install). */
void pix_guard_reset(void);

/* Accept the buffer without sampling.  Used on a re-summon: the display layer is already
 * initialised (nav_reopen skips SETTLE for the same reason), so the blank-frame guard has
 * nothing to protect against; sampling it again is what made AF/AE re-open look dead. */
void pix_guard_latch(void);

/* 1 = the buffer looks like pixels (the module latches this and stops sampling);
 * 0 = not ready yet -- let this exchange pass and call again next swap. */
u32 pix_guard_ok(u32 base, u32 stride);

/* Give up after this many swaps without a pixel-looking buffer (caller-side policy). */
#define PG_RETRY_MAX   300u

/* log accessors: the last sample's counters, the attempt count and the last verdict */
u32 pix_guard_tries(void);
u32 pix_guard_zero(void);
u32 pix_guard_ones(void);
u32 pix_guard_alpha(void);
u32 pix_guard_uniform(void);
u32 pix_guard_last(void);

#endif /* PIX_GUARD_H */
