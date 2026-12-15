/* keyhook.h -- navv4 N12: the resident key hook (upstream NOVA's key_after model on the GX9).
 *
 * WHY IT EXISTS
 *   navv4's menu is opened by the card-mount callback and closed by unhook(): after that the
 *   swap path holds no NOVA code, so nothing reads the key word and Fn2/BACK cannot bring the
 *   menu back.  Upstream NOVA instead installs ONE key hook at bring-up and keeps it across
 *   menu open/close; menu_open()/menu_close() only change a state flag (fw.c:194-255,445-459,
 *   menu.c:211-218).
 *
 * THE GX9 SITE
 *   0x041B5C12  ff f7 48 fe   bl 0x041B58A6 (key_scan), the ONLY call site of the scan body
 *               (port/gx9/reports/key-input-gx9.md: unique caller, 7 RAM dumps, CERTAIN;
 *               out/fw15/program.bin offset 0x335C12 re-read for this build).
 *   +4 = 0x225449BB, +8 = 0xF1013150 (neighbour words; the install checks all three).
 *   r0 at the site is 0x062191A8, the key structure whose +0 is the held-key mask.
 *
 * THE RELAY
 *   The payload lives at 0x00A13000, ~55.6 MiB from the site; a Thumb-2 BL reaches only +-16 MB.
 *   0x04758030 is free FF padding in 0x04757800..0x047F0000 (the same hole the LUT relays use:
 *   0x04758000/10/20) and is 0x5A241A from the site -- in range.  The relay is the same 12-byte
 *   shape as native_gx9.c's: ldr.w r12,[pc,#4]; bx r12; nop; .word keyhook_wrap | 1.
 *
 * WHAT THE WRAPPER DOES
 *   Calls the firmware's own scan first (r0 = key struct), then nav_keyhook_event(ks), then
 *   returns the scan's r0 unchanged.  So key_scan behaves exactly as before; we only observe.
 *
 * SAFETY
 *   install() verifies the site word and its two neighbours before writing, writes the relay
 *   first and the site second, reads both back, and restores the site if the site write fails.
 *   release() only ever restores a site that still holds OUR BL.  A missing site or a foreign
 *   relay word refuses the install; the menu then simply has no re-summon (fail-open, like
 *   OSDOFF/SWALLOW/UIHOOK).
 *
 * LIFETIME
 *   The hook is installed only when the card asks for PERSIST=1 (default 0).  It deliberately
 *   outlives entry() so the menu can come back without a card re-insert; that is the same
 *   lifetime rule the LUT apply hook uses with LUTKEEP, and it carries the same warning: remove
 *   the battery (>=10 s) before changing cards, and keep PERSIST off for daily cards.  The
 *   wrapper checks st.magic (the payload's "NVNV" BSS magic) on every call and releases the site
 *   if the payload's memory no longer looks like ours.
 */
#ifndef NOVA_KEYHOOK_H
#define NOVA_KEYHOOK_H

#include "plat_gx9.h"

/* status codes (0 = armed).  0x41..0x44 sit above the navv15 gate codes (0x31..0x36). */
#define KH_OK          0u
#define KH_WHY_SITE    0x41u   /* site word / neighbour is not the analysed firmware       */
#define KH_WHY_RELAY   0x42u   /* 0x04758030 is neither FF nor our relay                   */
#define KH_WHY_ENC     0x43u   /* BL encode/decode did not round-trip                      */
#define KH_WHY_WRITE   0x44u   /* read-back mismatch; the site was restored if it was ours */

/* 0 = the site is armed (possibly already armed from this flight), else a KH_WHY_* code.
 * Idempotent: a second call sees our BL and verifies the relay again. */
/* the exact BL word install() writes at KH_SITE (0 when it cannot be encoded).  idgate uses
 * it to accept "the original OR this flight's own word" after an unclean shutdown. */
u32 keyhook_patch(void);

u32 keyhook_install(void);

/* Restore the site only when it still holds the BL this module wrote; wipe the relay only when
 * its three words are ours.  Safe to call when nothing was installed. */
void keyhook_release(void);

/* 1 = the site currently holds our BL (best effort read-back). */
u32 keyhook_armed(void);

/* times keyhook_wrap ran, for the card log (kh_n=). */
u32 keyhook_calls(void);

/* implemented in navanav.c: observe one firmware scan (ks = 0x062191A8) and re-open the menu
 * when the configured summon key has been held long enough.  Runs in the firmware key task. */
void nav_keyhook_event(u32 ks);

#endif /* NOVA_KEYHOOK_H */
