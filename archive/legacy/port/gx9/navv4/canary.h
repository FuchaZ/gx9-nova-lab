/* canary.h -- O18 canary probe: does the payload region survive a Wi-Fi start?
 *
 * WHY
 *   The 2026-12-15 controlled flights (docs/analysis/o18-payload-region.md) narrowed O18 to one
 *   variable: C code executing in the payload region 0x00A13000 breaks once Wi-Fi/APU is up,
 *   while the same call chain in the FF tail 0x04758040 is stable.  The mechanism is still B-level
 *   ("program BSS/heap or the Wi-Fi/APU runtime owns that hole"), never measured.
 *
 * WHAT THIS DOES
 *   One diagnostic flight, card-only (no loader/firmware change):
 *     1. entry(), while Wi-Fi is still down, records the current value of four payload words
 *        (0x00A13000 GXLD, 0x00A13008 entry, 0x00A20000 and 0x00A40000 .text) into a RAM record
 *        at 0x047580C0 and copies canary_stub.S to 0x04758040.
 *     2. The flashed key-scan site 0x041B5C12 is redirected to the stub, which calls the stock
 *        key_scan, then, on EVERY scan, reads the same four words, stores them as `cur`, and bumps
 *        `chg` when any of them differs from `base`.  state=1 while the loads are in flight, so a
 *        fault (camera restart) is distinguishable from "read returned a changed value".
 *     3. The NEXT entry() reads the record before init_mem() and writes it to NOVAHOLD.LOG:
 *        cnryc= calls, cnryg= changed, cnryb0= base[0], cnryu0= cur[0], cnryst= state.
 *
 * WHAT THE NUMBERS MEAN
 *   cnryg>0            -> the region was REWRITTEN (record the values; the mechanism is A now)
 *   cnryc>0, cnryg=0   -> the region survived every scan (the break is not a data overwrite)
 *   cnryst=1           -> the last scan faulted while reading: the region is not merely stale,
 *                         it is not safely readable after Wi-Fi (stronger than a rewrite)
 *   cnryc=0            -> the stub never ran (Wi-Fi was never reached, or the site was released)
 *
 * SAFETY
 *   Same fail-closed rules as keyhook.c: verify the site word and both neighbours, verify the
 *   slot is FF or our own previous blob, write the stub first and the site last, read both back,
 *   restore the site on a failed write.  CANARY=1 owns the key-scan site, so entry() does NOT
 *   install the resident key hook in that flight; CANARY=0 installs nothing and changes no byte.
 *
 * LIFETIME
 *   The stub is resident like the key hook: CANARY=1 + PERSIST=1 keeps the site patched after
 *   entry() returns.  Remove the battery (>=10 s) before changing cards.  The record survives a
 *   soft power-off (it is plain RAM, outside the payload's .bss), which is what makes a crash
 *   in the Wi-Fi handshake readable on the next boot.
 */
#ifndef NOVA_CANARY_H
#define NOVA_CANARY_H

#include "plat_gx9.h"

#define CN_OK          0u
#define CN_WHY_SITE    0x51u   /* site word / neighbour is not the analysed firmware       */
#define CN_WHY_SLOT    0x52u   /* 0x04758040 is neither FF nor our previous stub           */
#define CN_WHY_ENC     0x53u   /* BL encode/decode did not round-trip                      */
#define CN_WHY_WRITE   0x54u   /* read-back mismatch; the site was restored if it was ours */

/* the record the tail stub maintains at 0x047580C0 (layout also in canary_stub.S):
 *   +0x00 magic +0x04 calls +0x08 base[4] +0x18 cur[4] +0x30 chg +0x34 state
 * Read it in entry() BEFORE init_mem() (init_mem zeroes .bss, not this tail word). */

/* 0 = the site is armed.  Copies the stub, seeds the record, patches the site, reads back. */
u32 canary_arm(void);

/* restore the site only while it still holds our BL; safe when nothing was installed */
void canary_release(void);

/* 1 = the site currently holds our BL (best effort read-back). */
u32 canary_armed(void);

/* the PREVIOUS flight's record, as five scalars (the entry frame has no room for the whole
 * record).  A dead record (magic mismatch) comes back all zero.  Call BEFORE init_mem(). */
void canary_prev(u32 *calls, u32 *chg, u32 *state, u32 *b0, u32 *u0);

/* the exact BL word canary_arm() writes at CN_SITE (0 when it cannot be encoded); entry()
 * uses it to audit the site on the release path. */
u32 canary_patch(void);

#endif /* NOVA_CANARY_H */
