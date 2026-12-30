/* idgate.h -- navv15: the pre-install identity gate (reports/muyky-audit-2026-12-09.md P0-3).
 *
 * WHY IT EXISTS
 *   Everything up to navv14 decides "may I patch this camera?" from the FOUR SITE WORDS alone.
 *   That is necessary but not sufficient: the same four Thumb words can exist in a different
 *   Panasonic model's image at the same addresses by coincidence of layout, and our payload would
 *   happily patch it.  Muyky's gx9_fw_identity_ok() (v5.2 :1795) adds the two cheap, independent
 *   identity facts: the firmware version word and the model string.  This module does the same,
 *   plus the site words for the sites this flight is actually going to patch.
 *
 * THE CHECKS, IN ORDER (the first one that fails is the log's why=)
 *   1  FW VERSION WORD    u16 at 0x03F60002 in { 0x0151, 0x0152, 0x0153, 0x0154 }
 *      Evidence: reports/firmware-map-2026-12-09.md:100 and reports/firmware-delta-1.54.md:14.
 *      The byte is the one the 1.54 flash changes (0x51 -> 0x54), which is why the task spells the
 *      set as {0x51, 0x54}: read as the u16 it is 0x0151 / 0x0154.  Both are accepted on purpose --
 *      1.51 is the stock image (what out/gx9_dec/03_program.bin holds) and 1.54 is OUR flashed
 *      image (what a real flight runs).  Accepting only one of them would refuse either every
 *      offline test or every real camera.
 *
 *   2  MODEL STRING       "DC-GX9\0\0" at 0x03F1C020 (8 bytes, two u32s)
 *      WHERE IT IS (searched, not guessed -- reports/navv15-2026-12-09.md 2.3):
 *        segment  [03] program        file out/gx9_dec/03_program.bin
 *        offset   0x9C020             (file offset inside that segment)
 *        address  0x03F1C020          (segment base 0x03E80000 + offset)
 *        context  0x03F1C000 "Panasonic" / 0x03F1C020 "DC-GX9" / 0x03F1C030 "GX9__"
 *        count    exactly ONE occurrence in the whole 9,895,936 B program segment; zero in
 *                 postboot1..5 and zero in every other decoded segment except 14_eep_fix.bin,
 *                 which is an EEPROM data copy (not code, never executed).
 *      The gate reads the exact address instead of scanning 10 MB at boot: for THIS firmware
 *      "the string exists at its unique address" and "the string exists" are the same statement,
 *      and the exact form also rejects a copy planted elsewhere.
 *
 *   3  INSTALLER HOOK      u32 at 0x0407D030 in { 0xFC5DF7FF, 0xFFE6F621 }
 *      THIS ONE IS SPECIAL, AND THE REASON IS IN THE FIRMWARE ITSELF.  0x0407D030 is the card-mount
 *      hook the INSTALLER patches (bl 0x0407C8EE -> bl 0x03E9F000): stock 1.51 holds
 *      `ff f7 5d fc` = 0xFC5DF7FF, and our 1.54 holds `21 f6 e6 ff` = 0xFFE6F621 because THAT IS THE
 *      INSTRUCTION THAT CALLS THIS PAYLOAD (reports/firmware-delta-1.54.md:15-17,
 *      reports/firmware-map-2026-12-09.md:100).  Requiring the stock word -- the value the task
 *      lists -- would make every flight on our own camera refuse, so the gate accepts both known
 *      words and refuses anything else.  This site is not installed BY this payload; it is checked
 *      as an identity marker, not as a patch target.
 *
 *   4  PATCH SITE WORDS    each site this flight is going to patch must hold its known original,
 *      byte for byte, as a 32-bit little-endian word:
 *        0x0480A442  404a70b5  -> 0xB5704A40   swap funnel      (installed whenever HOOK=1)
 *        0x041B4EE4  b085b530  -> 0x30B585B0   key publisher    (only when SWALLOW!=0)
 *        0x03F6D5B4  adf22ffc  -> 0xFC2FF2AD   UI recv site     (only when UIHOOK=1)
 *        0x041B5C12  fff748fe  -> 0xFE48F7FF   key scan call    (only when PERSIST=1)
 *      "Only the ones this flight patches" is the task's rule, and it matters: a bank that is not
 *      going to be written must not be able to refuse the flight.  The key-scan site is the N12
 *      resident hook; a site already holding our BL from an earlier flight is REFUSED on purpose,
 *      so changing cards requires the documented battery removal (same rule as LUTKEEP).
 *
 * WHAT "REFUSE" MEANS HERE: the caller returns from entry() before install(), i.e. before the first
 * firmware write of the flight.  Nothing in this module writes anything.
 */
#ifndef IDGATE_H
#define IDGATE_H

#include "plat_gx9.h"           /* u8/u16/u32 + p_peek8/16/32 */

/* ---- 1. the firmware version word ---------------------------------------- */
#define IDG_FWVER_ADDR   0x03F60002u
#define IDG_FWVER_151    0x0151u      /* stock 1.51: bytes 51 01 (out/gx9_dec/03_program.bin) */
#define IDG_FWVER_152    0x0152u      /* 1.52: GX9_minimal_v52 / v152_signed                   */
#define IDG_FWVER_153    0x0153u      /* 1.53: the package actually flashed on this GX9       */
                                      /* (out/card-flash-minimal/GX9__V15.bin, 2026-12-08);    */
                                      /* bytes at program+0xE0000 are 51 01 53 01             */
#define IDG_FWVER_154    0x0154u      /* our flashed 1.54: bytes 54 01                        */

/* ---- 2. the model string ------------------------------------------------- */
#define IDG_MODEL_ADDR   0x03F1C020u
#define IDG_MODEL_W0     0x472D4344u  /* "DC-G" (LE) */
#define IDG_MODEL_W1     0x00003958u  /* "X9\0\0"    */

/* ---- 3. the installer's card-mount hook (identity marker, never a patch target) ---- */
#define IDG_LOADER_ADDR  0x0407D030u
#define IDG_LOADER_STOCK 0xFC5DF7FFu  /* stock 1.51: ff f7 5d fc = bl 0x0407C8EE */
#define IDG_LOADER_HOOK  0xFFE6F621u  /* our 1.54:   21 f6 e6 ff = bl 0x03E9F000 */

/* ---- 4. the sites this payload patches ---------------------------------- */
#define IDG_SWAP_ADDR    0x0480A442u
#define IDG_SWAP_ORIG    0xB5704A40u  /* 40 4a 70 b5 */
#define IDG_MUTE2_ADDR   0x041B4EE4u
#define IDG_MUTE2_ORIG   0xB085B530u  /* 30 b5 85 b0 = push {r4,r5,lr}; sub sp,#0x14 */
#define IDG_UIRECV_ADDR  0x03F6D5B4u
#define IDG_UIRECV_ORIG  0xFC2FF2ADu  /* ad f2 2f fc */
#define IDG_KEY_ADDR     0x041B5C12u
#define IDG_KEY_ORIG     0xFE48F7FFu  /* ff f7 48 fe = bl 0x041B58A6 (key scan) */

/* why= codes.  These four values are the log's `why=` for a refused flight; `refuse=idgate` is the
 * single reason code among the navv15 fields (README 6).  0x33..0x36 are above every navv14 code
 * (0x11..0x28 mechanism, 0x31 fuse, 0x32 safefile). */
#define IDG_WHY_FW       0x33u        /* check 1: version word unknown                   */
#define IDG_WHY_STR      0x34u        /* check 2: "DC-GX9" is not where it must be       */
#define IDG_WHY_SITE     0x35u        /* check 4: a patch site is not its known original */
#define IDG_WHY_LOADER   0x36u        /* check 3: 0x0407D030 is neither known word       */

/* Returns 0 when the image is ours and every site this flight will patch still holds its known
 * original; otherwise one of IDG_WHY_*.
 *   want_swap   the swap funnel will be patched (CFG HOOK=1 and this flight is installing)
 *   want_mute2  the key publisher will be patched (CFG SWALLOW!=0; local site 0x041B4EE4)
 *   want_uirecv the UI recv site will be patched (CFG UIHOOK=1)
 *   want_key    the key-scan call will be patched (CFG PERSIST=1; local site 0x041B5C12)
 * A site whose flag is 0 is not even read. */
/* navv4: the last two arguments are the words THIS flight is about to write at the mute2 and
 * key sites.  A previous flight that did not exit cleanly leaves its own word there; passing
 * the same word lets the next card ADOPT it instead of refusing with why=0x35 (the real
 * camera then needs a battery pull to get back in).  0 keeps the original-only check. */
u32 idgate_check(u32 want_swap, u32 want_mute2, u32 want_uirecv, u32 want_key,
                 u32 mute2_patch, u32 key_patch);

/* the word each check read at the last idgate_check(), for the tests.  Not in the log: the log
 * already has sitew= for the funnel, and the others would be fields nobody asked for. */
u32 idgate_seen(u32 which);       /* 0 fw, 1 model w0, 2 model w1, 3 loader, 4 swap, 5 mute2, 6 uirecv, 7 key */

#endif /* IDGATE_H */
