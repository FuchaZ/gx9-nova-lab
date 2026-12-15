/* keyfilter.h -- navv4: SELECTIVE key filtering, the successor to keyswallow's whole-publisher mute.
 *
 * WHY THIS EXISTS
 *   SWALLOW=1/3 mutes 0x041B4EE4 (the key-record publisher): the camera stops acting on EVERY key,
 *   including the shutter half-press and the power path -- that is the measured "cannot power off"
 *   side effect.  This module instead filters the MASK before the record is built, so only the
 *   keys the operator asked for disappear from the published record.
 *
 * WHERE (one site, one thunk)
 *   0x041B4F6C  record_writer entry:  push.w {r4-r8, lr}  (0x41F0E92D, not 0x5FF0E92D)
 *               -> B.W to the 8-byte thunk at 0x03E9F0E4 (STUB_SLOT + 48 + 28, the remaining
 *                  padding of the loader slot this payload already owns)
 *   0x03E9F0E4  00 4b 18 47   ldr r3,[pc,#0] ; bx r3
 *               <kf_entry|1>  this image's handler literal (rewritten on every install)
 *   kf_entry (keyfilter.S) calls kf_filter(rec, mask) and then replays the displaced push and
 *   continues at 0x041B4F70.  Every one of the five record_writer call sites goes through it.
 *
 * WHY THE MASK LAYER (and not the record's code words)
 *   record_writer is the ONE function that writes the record's 4 groups:
 *     [rec+0x00] = mask  [rec+0x04] = new press  [rec+0x08] = held  [rec+0x0C] = released
 *   and the same four words at +0x10 (group B), +0x20 (group C) and +0x44 (group D, command keys).
 *   The mask passed in is the firmware's own K_* bit set (up 0x08, down 0x10, right 0x20,
 *   left 0x40, Fn2 0x80, PLAY 0x100, AF/AE 0x400, DISP 0x800, MENU/SET 0x1000, ...), so clearing
 *   the menu bits here removes exactly those keys from every group WITHOUT needing the
 *   mask->record-code table (which lives in RAM and is built at boot).
 *
 * WHY GROUP D IS ONLY EVER TRIMMED OF Fn2
 *   Group D (rec+0x44) carries the command-key mask ([key+0x3C], from the input-device state at
 *   [r6+0x40]) -- the path the power switch and the shutter are expected to share.  It is never
 *   blanket-filtered: the only bit removed there is KF_K_FN2 (0x80), because Fn2 is the NOVA exit
 *   key and the camera's Q.MENU shortcut can appear in this group too.  Power/shutter bits are
 *   never touched.
 *
 * FAIL-CLOSED
 *   install() reads the site word, its neighbours and the callee before writing; a mismatch means
 *   not one byte is written.  After each write the bytes are read back.  release() restores the
 *   original word only while the site still holds OUR B.W, and never wipes the thunk (another core
 *   may still have the old B.W in its I-cache).
 */
#ifndef KEYFILTER_H
#define KEYFILTER_H

/* the one site (addresses as the payload sees them, same space as FUNNEL 0x0480A442) */
#define KF_SITE        0x041B4F6Cu   /* record_writer entry                                */
#define KF_ORIG        0x41F0E92Du   /* push.w {r4,r5,r6,r7,r8,lr}  (2d e9 f0 41)          */
#define KF_CONT        0x041B4F70u   /* the instruction after the displaced push           */
#define KF_SITE_LEN    4u

/* the neighbours that make the site unique (a bare push.w is common) */
#define KF_NEXT        0x041B4F70u   /* ldr r4,[r0]                                        */
#define KF_NEXT_W      0xF04F6804u   /* 04 68 4f f0 = ldr r4,[r0] ; mov.w r8,#2            */
#define KF_NEXT2       0x041B4F72u   /* mov.w r8,#2                                        */
#define KF_NEXT2_W     0x0802F04Fu

/* the record (key + 0x50) and the command-key group that is never filtered */
#define KF_RECORD      0x062191F8u
#define KF_GROUP_B     (KF_RECORD + 0x10u)   /* dial 1/2 + 0x200 + 0x1000, NOT the K_* set     */
#define KF_GROUP_D     (KF_RECORD + 0x44u)
/* 2026-12-12: the four low bits of group B are the two dials' DIRECTIONS
 * (decode(key+0x32,1,2) and decode(key+0x36,4,8)), not K_UP/K_DOWN/... .  KF_DEF_MASK contains
 * 0x8 (K_UP) and the old blanket clear therefore removed one dial direction; this nibble is
 * excluded for group B.  Evidence: out/analysis-keycode-filter-2026-12-11.md 2.3 (grade A). */
#define KF_DIAL_NIBBLE 0x0000000Fu

/* the 8-byte thunk in the loader-slot padding (right after the swap stub and the OSDOFF tramp) */
#define KF_THUNK       0x03E9F0E4u
#define KF_THUNK_INSN  0x47184B00u   /* 00 4b 18 47 = ldr r3,[pc,#0] ; bx r3               */
#define KF_THUNK_HOOK  4u            /* the handler literal sits at thunk+4                */
#define KF_THUNK_LEN   8u

/* status codes (log codes, not errno) */
#define KF_OK          0x00u
#define KF_WHY_SIG     0x51u         /* site/neighbour bytes are not the analysed ones     */
#define KF_WHY_ENC     0x52u         /* the B.W did not decode back to the thunk           */
#define KF_WHY_SLOT    0x53u         /* the thunk area is neither 0xFF nor our own word    */
#define KF_WHY_READBK  0x54u         /* a write did not read back                          */
#define KF_WHY_MASK    0x55u         /* MUTE_MASK is zero (an empty filter installs nothing) */

/* the mask bits the payload's own K_* table uses (subset; see keyswallow.h for the evidence) */
#define KF_K_HALF      0x00000001u
#define KF_K_UP        0x00000008u
#define KF_K_DOWN      0x00000010u
#define KF_K_RIGHT     0x00000020u
#define KF_K_LEFT      0x00000040u
#define KF_K_FN2       0x00000080u
#define KF_K_PLAY      0x00000100u
#define KF_K_AFAE      0x00000400u
#define KF_K_DISP      0x00000800u
#define KF_K_MENU      0x00001000u
#define KF_K_MOVIE     0x00002000u
#define KF_K_DIAL      0x00008000u
#define KF_K_FN1       0x00080000u

/* default MUTE_MASK: the six menu keys plus AF/AE, per the operator's request
 * ("swallow UP/DOWN/SET/BACK/AE, let power and shutter through"). */
#define KF_DEF_MASK    (KF_K_UP | KF_K_DOWN | KF_K_LEFT | KF_K_RIGHT | \
                        KF_K_MENU | KF_K_FN2 | KF_K_AFAE)

/* Install with the given mask.  Returns KF_OK only when the site was verified, patched and read
 * back.  Idempotent: a site that already holds our B.W is adopted. */
unsigned keyfilter_install(u32 mask);

/* navv9: narrow the runtime mask without uninstalling (e.g. KF_K_FN2 while the exit Fn2 is still
 * held).  Used by navanav's graceful close so the camera never sees the exit key. */
void keyfilter_set_mask(u32 mask);

/* Restore the original word while the site still holds our B.W.  Safe when not installed. */
void keyfilter_release(void);

/* 2026-12-12: restore a site left patched by a PREVIOUS flight (a power-off keeps the RAM code
 * page; init_mem() zeroes this module's state, so release() cannot see it).  Matches only the
 * exact B.W this build writes; 1 = restored.  Call it before install() on every boot. */
int keyfilter_recover(void);

/* 1 while the site holds our B.W. */
unsigned keyfilter_installed(void);

/* the runtime filter: called from kf_entry (keyfilter.S) with r0 = record pointer, r1 = mask.
 * Returns the mask record_writer should see.  Never writes memory. */
u32 kf_filter(u32 rec, u32 mask);

/* log accessors */
unsigned keyfilter_status(void);
unsigned keyfilter_mask(void);
unsigned keyfilter_fired(void);      /* kf_entry calls                                    */
unsigned keyfilter_cleared(void);    /* calls where the mask actually changed             */
unsigned keyfilter_adopt(void);      /* 1 = the site already held our B.W at install      */
unsigned keyfilter_sitew(void);      /* p_peek32(KF_SITE) as read (log kfsw=)             */
unsigned keyfilter_nextw(void);      /* p_peek32(KF_NEXT) as read (log kfnw=)             */

#endif /* KEYFILTER_H */
