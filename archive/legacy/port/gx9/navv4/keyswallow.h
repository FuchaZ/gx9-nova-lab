/* keyswallow.h -- navv4's camera-input isolation while the NOVA menu owns the screen.
 *
 * THE PROBLEM THIS SOLVES
 *   While our frozen frame is on the screen the firmware keeps consuming the same buttons we
 *   decode.  reports/keyswallow-2026-12-08.md proved (grade A) that 0x062191A8 is only the key
 *   task's internal debounce mask -- the camera never reads it -- and that the camera's key input is
 *   the published record key+0x50 (0x54 B) sent as an IPC message by 0x041B4EE4, plus a raw-ADC
 *   bypass (0x041B5DCE..) that is only used for COMBINATION predicates.  So "write 0 to the mask"
 *   cannot work, while "mute the producers" can.
 *
 * WHAT THIS MODULE DOES -- two 4-byte patches, in place, applied only while the hold is armed
 *   1  KEY PUBLISH  site 0x041B4EE4, entry word 0xB085B530 (30 b5 85 b0 = push {r4,r5,lr}; sub sp,#0x14)
 *      patched to 0x47702001 (01 20 70 47 = movs r0,#1; bx lr)
 *      -> the function returns "published OK" in two instructions and never allocates a message,
 *         never memcpy()s the 0x54-byte record and never calls msg_snd(0xC1, 8, 0xE, code 0xE8001).
 *      Why this is the whole camera key surface [A]:
 *        * 0x000E8001 is loaded by exactly ONE instruction in the whole 9,895,936 B program image
 *          (0x041B4F02, literal 0x041B51E8) and that instruction is inside 0x041B4EE4;
 *        * 0x041B4EE4 has exactly two callers: 0x041B5CA0 (the per-tick key task 0x041B5BF4) and
 *          0x041B60E8 (the command-key path 0x041B609E) -- both carry a key record;
 *        * inside the key module 0x041B0000..0x041BFFFF the only other msg_snd sites (0x041B0822,
 *          0x041B1944) post to queue 0x5A, not to the app queue 0xC1.
 *      The BUSY LATCH (the G9 lesson, reports/info-scout.md 3.4) is handled for free:
 *        0x041B4EE4's caller does `bl 0x041B4EE4; cbz r0,<rollback>; strb 0,[mgr]; str 0,[mgr+0x2c]`
 *        (0x041B5CA0..0x041B5CA8).  Returning 1 takes the success arm, which CLEARS the latch
 *        0x05ECAC60+0x2c = 0x05ECAC8C every time we swallow.  Returning 0 would take the rollback
 *        arm instead, so the fake return value must be 1, not 0.
 *   2  TOUCH EVENT  site 0x041F8A8A, entry word 0x4FF7E92D (2d e9 f7 4f = push.w {r0,r1,r2,r4-r11,lr})
 *      patched to 0x47702000 (00 20 70 47 = movs r0,#0; bx lr)
 *      -> the touch event constructor returns "no new event".  0x041F8A8A has exactly ONE caller
 *         (0x041F8E54, inside touch_scan 0x041F8DB4, class high in reports/touch-verify.md), and
 *         touch_scan's return value IS this constructor's return value, so the task body 0x03F793C6
 *         never sends the 0xE8410 message.  touch_scan's 4-state machine, the 13-byte device read
 *         and the 0x41BE292 ack still run -- only the event is dropped, which is the "leaf
 *         dispatcher" pattern the G9 author found safe.
 *
 * WHAT IS DELIBERATELY NOT DONE
 *   * no write to 0x062191A8 (the mask our own decoder reads) -- proven self-harm, grade A;
 *   * no write to the record key+0x50: selective per-key muting cannot be built from the measured
 *     data (record codes are 4 / 8 / 0x10 / 0x400 for UP / DOWN / MENU-SET / AE, i.e. neither
 *     mask>>1 nor mask; the writer of those codes is not located), so per-key muting would be a
 *     guess while mute-all is provable;
 *   * no hook on the raw-ADC predicate path 0x041B5DCE.. / 0x03F7901E: those predicates decode the
 *     same ladders again and compare `set AND NOT mask != 0` -> they fire only when EVERY bit of
 *     the set is held (measured sets: 0x00080080 Fn1|Fn2, 0x508 AE|PLAY|UP, 0x510 AE|PLAY|DOWN,
 *     0x520 AE|PLAY|RIGHT, 0x1010 SET|DOWN + a narrow ladder-A window).  A lone arrow key is not
 *     a subset of any of them, so a plain DOWN cannot come from that path;
 *   * no trampoline, no loader-slot borrow, no code near the firmware: both patches are a single
 *     aligned 32-bit store, so navanav's 104 B stub slot and osd_off's 28 B trampoline are
 *     untouched and navanav's next-install slot check keeps working.
 *
 * FAIL-CLOSED
 *   install() reads the site word and its neighbours BEFORE writing; any mismatch means not one byte
 *   is written for that site and a KSW_WHY_* code is returned.  Every write is read back (one
 *   retry) with dcache clean + icache invalidate, exactly like osd_off.c:233-234.  release()
 *   restores the original word only while the site still holds OUR patch word -- a site that was
 *   already restored (or was never patched) is left alone.
 *
 * RELEASE ORDER (why release() waits)
 *   Our fake success makes the firmware try to publish again on the next tick as long as the record
 *   still holds a key code (0x041B4F22(key+0x50, key+0xA4) is the "should publish" predicate: any
 *   nonzero code word, or a changed 0x14-byte status block).  If we restored the site while a key
 *   was still held, the camera would receive exactly ONE real record right after the menu closed.
 *   release() therefore waits (bounded: KSW_RELEASE_STEPS x 2 ms of dly_tsk) for `quiet` = "mask 0
 *   and no code word in the record" before restoring, and logs whether it gave up.  The wait never
 *   runs longer than 60 ms, and it runs while the patches are still in place, so nothing is
 *   published while it waits.
 *
 * UPSTREAM NOVA ALREADY SOLVES THIS PROBLEM -- THIS MODULE IS ITS GX9 TRANSPLANT, NOT A NEW DESIGN
 *   The author's payload does exactly this on the GX80 (repo/developer/src, read-only here):
 *     fw.c:25          #define KEY_SITE 0x1651da            <- the `bl key_scan` call site
 *     fw.c:197-243     key_after(u16 *ks): reads ks[0] (the mask) for its own queue, then
 *                      `ks[0] = 0; ks[1] = 0` -- "the camera sees no buttons while the menu is
 *                      open" -- plus the state machine this round does not need: press-edge queue,
 *                      direction repeat (rep_scans > 40, every 9th scan), the two dials at
 *                      ks+0x26 / ks+0x2a mapped to arrows and zeroed, wait_release, hold-to-open
 *                      combo, an 8-scan replay of a short combo press, inject_mask, S9 pass-through.
 *     fw.c:245-255     install_key_hook(): B.W the KEY_SITE bl to key_tramp (tramp.S) after
 *                      checking the site still is a bl -- the same 4-byte code patch used here.
 *     fw.c:302-313     touch_after(int r): the touch-ownership rule.  fw_down (the camera has seen
 *                      a press, so it must see the release) and touch_hold (keep hiding until the
 *                      finger lifts) keep a touch that began before the menu opened in the camera;
 *                      otherwise the event becomes queue item 0x40000000|st<<24|(x + x>>3)<<12|y
 *                      and the firmware gets 0.
 *     fw.c:314-324     p_touch_enable(): B.W 0x182408 (`bl touch_scan`) to touch_tramp, and back.
 *     fw.c:508         queue fan-out: k & 0x40000000 -> menu_touch(x,y,st), else menu_key(k,raw).
 *     menu.c:571       menu_key(u32 k, u32 held)   -- arrows, K_MENU (SET), K_FN2 (back), K_DISP
 *     menu.c:717       menu_touch(x,y,state)       -- tap = select+activate, drags scroll with a
 *                      short glide, sliders follow the finger, horizontal swipes flip the shelf.
 *     plat.h:45-46     K_* bit table -- the GX9 masks measured in reports/key-input-gx9.md are
 *                      bit-identical except K_DIAL, which the GX9 moved to bit 26.
 *     gx80_state.h:189-199  st_touch_t (22 B: x,y,xn,yn,st,x2,y2,x2n,y2n,st2,gest) and
 *                      st_touch_lcd_x(x) = x + (x >> 3): the GX9 record 0x061F7AD4 has the same
 *                      layout and the same 640->720 conversion (reports/touch-verify.md 6.1).
 *
 *   So the input-ownership DESIGN is upstream's; what is NEW here is only WHERE it is applied on
 *   the GX9, and that difference is forced by two measurements:
 *     1. upstream mutes the camera by zeroing ks[0]/ks[1] at the key_scan call site (0x1651da).
 *        The GX9 camera never reads that word -- it reads the 0x54-byte record published as msg
 *        0xE8001 (grade A, reports/keyswallow-2026-12-08.md) -- so zeroing the mask there would
 *        only blind our own decoder.  The key mute therefore sits at the publisher (0x041B4EE4).
 *        THIS IS THE NEW PART, and it is one 4-byte patch.
 *     2. upstream can B.W from 0x1651da into its own payload (0x800000: 7.7 MiB).  The GX9 payload
 *        is at 0x00A13000, ~58 MiB below program -- outside B.W range -- so an upstream-style
 *        trampoline would have to live in the 104-byte loader-slot padding that navanav's swap
 *        stub (48 B) and osd_off's visibility trampoline (28 B) already share (28 B left, and
 *        navanav.c:809 slot_is_our_stub() only recognises those two blobs).  The in-place 4-byte
 *        patch used here needs no trampoline, which is why this round uses it.
 *
 *   WHAT THIS ROUND THEREFORE DOES NOT DO (upstream does, and it needs the trampoline route):
 *     * no coordinate hand-off to our own menu (upstream touch_after -> menu_touch), so navv4
 *       still has no touch UI; touch is only kept away from the camera;
 *     * no short-combo replay / inject_mask / dial-to-arrow mapping (upstream key_after).
 *   The full transplant is laid out in out-subagent-A-keyswallow.md section 2 (route P).
 *
 * Evidence: out-subagent-A-keyswallow.md sections 1-3 (addresses, callers, xref counts, disassembly).
 * Offline test: port/gx9/navv4/test_keyswallow.py (unicorn patch semantics + header/firmware agree).
 */
#ifndef KEYSWALLOW_H
#define KEYSWALLOW_H

/* ---------------------------------------------------------------------------
 * what to mute (CFG SWALLOW=, default 0 = install nothing, byte-identical to navv4)
 * ------------------------------------------------------------------------- */
#define KSW_KEYS   1u
#define KSW_TOUCH  2u

/* install()/status codes.  0 = armed.  The others are log codes, not errno. */
#define KSW_OK              0x00u
#define KSW_WHY_KEY_SIG     0x41u   /* 0x041B4EE4 entry/neighbour/tail bytes are not ours       */
#define KSW_WHY_KEY_PATCH   0x42u   /* the key-site write did not read back as our patch word   */
#define KSW_WHY_TOUCH_SIG   0x43u   /* 0x041F8A8A entry/neighbour/next-word bytes are not ours  */
#define KSW_WHY_TOUCH_PATCH 0x44u   /* the touch-site write did not read back                   */
#define KSW_WHY_KEY_BACK    0x45u   /* the key site did not read back as the original word      */
#define KSW_WHY_TOUCH_BACK  0x46u   /* the touch site did not read back as the original word    */

/* the firmware words this module is built on (all verified in the image; see the header text) */
#define KSW_KEY_SITE      0x041B4EE4u   /* key-record publisher (memcpy 0x54 + msg_snd 0xE8001) */
#define KSW_KEY_ORIG      0xB085B530u   /* 30 b5 85 b0                                          */
#define KSW_KEY_SIG2      0x24004605u   /* 05 46 00 24 (mov r5,r0; movs r4,#0)                   */
#define KSW_KEY_TAIL      0x041B4F16u   /* the msg_snd call inside the same function            */
#define KSW_KEY_TAIL_W    0xFEEDF065u   /* 65 f0 ed fe -> bl 0x0421ACF4                         */
#define KSW_KEY_PATCH     0x47702001u   /* 01 20 70 47 = movs r0,#1; bx lr  ("published OK")    */

#define KSW_TOUCH_SITE    0x041F8A8Au   /* touch event constructor (22 B record -> msg 0xE8410) */
#define KSW_TOUCH_ORIG    0x4FF7E92Du   /* 2d e9 f7 4f                                          */
#define KSW_TOUCH_SIG2    0x46162500u   /* 00 25 16 46 (movs r5,#0; mov r6,r2)                   */
#define KSW_TOUCH_SIG3    0xF0064604u   /* 04 46 06 f0 (mov r4,r0; bl ...)                       */
#define KSW_TOUCH_PATCH   0x47702000u   /* 00 20 70 47 = movs r0,#0; bx lr  ("no new event")    */

/* the two firmware addresses release() reads to decide whether it is safe to restore */
#define KSW_KEY_WORD      0x062191A8u   /* key_scan's debounce mask (read only, never written)  */
#define KSW_KEY_REC       0x062191F8u   /* key+0x50: the published record (read only)           */

/* the key task's busy latch: 0x05ECAC60 + 0x2c.  Read only (log kswl=); the firmware clears it
 * itself on the publish-success arm we take (0x041B5CA8). */
#define KSW_KEY_MGR       0x05ECAC60u
#define KSW_KEY_LATCH     0x05ECAC8Cu

#define KSW_RELEASE_STEPS 30u           /* 30 x 2 ms = 60 ms of bounded waiting before restore  */

/* Install the requested bits.  Returns KSW_OK only when every requested site was verified, patched
 * and read back.  A partial install is possible (one site checks out, the other does not): the
 * installed bits are then what keyswallow_bits() reports, and the status names the failure. */
unsigned keyswallow_install(unsigned what);

/* Restore every site that still holds our patch word (bounded quiet wait first).  Safe to call when
 * nothing is installed.  Never leaves a site half-restored: the store is one aligned word. */
void keyswallow_release(void);

/* 2026-12-12: restore the two sites when a PREVIOUS flight left them patched.  A soft power-off
 * keeps the RAM code bytes while init_mem() zeroes this module's state, so release() cannot see
 * them -- the camera stayed deaf to every key until the battery came out.  Matches only the exact
 * PATCH words; returns the bits it restored (KSW_KEYS / KSW_TOUCH).  Call it before install(). */
int keyswallow_recover(void);

/* 1 while at least one site is patched. */
unsigned keyswallow_installed(void);
/* the bits that are currently patched (KSW_KEYS / KSW_TOUCH). */
unsigned keyswallow_bits(void);
/* last install/release status: KSW_OK or one of the KSW_WHY_* codes. */
unsigned keyswallow_status(void);
/* 1 = the release wait found the firmware quiet (mask 0 and no pending code word).  Log-only. */
unsigned keyswallow_quiet(void);
/* the mask word read at release (log kswm=).  0 when nothing was read. */
unsigned keyswallow_mask(void);

/* the key/touch busy latch word (0x05ECAC8C) as read at release.  Log-only evidence that the
 * success arm ran: with the publisher muted this must read 0, never a stuck "event pending". */
unsigned keyswallow_latch(void);

/* ---------------------------------------------------------------------------
 * READ-ONLY probe of the touch site (added for the 0x43 diagnosis)
 * ---------------------------------------------------------------------------
 * When SWALLOW asks for the touch bit and the stable signature does not match, install() captures
 * the 32 bytes around 0x041F8A8A so the card log can carry the REAL firmware bytes back
 * (kswtsig=/kswt0..7).  This is a plain read of ordinary RAM: not one byte is written to the site,
 * and the capture happens on the failure path only (a successful match captures nothing).
 *
 * Why it is worth the log space: KSW_TOUCH_SIG3 embeds the first halfword of a `bl`
 * (0x041F8A94 -> 0x041FF84A).  A Thumb-2 BL keeps imm10 in that halfword, so the callee moving by
 * more than ~590 bytes makes the signature stop matching even though the constructor itself is
 * byte-identical -- which is exactly what a rebuilt firmware does.  The dump tells us, on the next
 * flight, whether the entry bytes still agree (=> only the bl moved) or the function changed.
 */
#define KSW_TSIG_WORDS  8u              /* 8 words = 32 bytes, 4-byte aligned, around the site */
unsigned keyswallow_tsig_why(void);     /* bit0 = entry word bad, bit1 = +4 bad, bit2 = +8 bad  */
unsigned keyswallow_tsig(unsigned i);   /* i = 0..7 -> the captured words (0 when never captured) */
/* 1: the touch decision uses the STABLE parts (entry + neighbour + an in-window identity scan)
 * instead of the bl-bearing word.  0 is never returned by this build (kept so the log can show a
 * future build that reverts to the fragile check). */
unsigned keyswallow_tsig_stable(void);

#endif /* KEYSWALLOW_H */
