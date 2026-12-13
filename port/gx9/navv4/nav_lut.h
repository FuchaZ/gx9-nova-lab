/* nav_lut.h -- the LUT page's data model and the image-side applier (navv6, 2026-12-09).
 *
 * SPLIT OF WORK (agreed 2026-12-09):
 *   - this header + nav_lut.c (file reader, selection, store) = the MENU side;
 *   - nav_lut_apply() and the IP hook that calls it = the IMAGE side.
 * Both sides include this header; neither calls the other's internals.
 *
 * DATA SOURCE: a:\NOVALUTS.BIN, the pack format NOVA already uses (feat.c:605-614,692):
 *   8-byte header  'N' 'L' 'U' 'T', count u16 LE, LUT_REC u16 LE (= 2212)
 *   2212-byte record: +0..18 name (19 B, NUL padded), +20 group, +24 729*3 table bytes
 * The table is 9x9x9 YCbCr, 6 bit per channel (63 = full scale, chroma neutral = 32),
 * entry index (iy*9 + icb)*9 + icr -- exactly what lut3d.h / the GX9 IP section expects
 * (out/analysis-lut-section.md: the GX9 layout is field-for-field the GX80 one).
 *
 * The card file is generated offline from 33x33x33 .cube files by
 * tools/cube2novaluts.py (trilinear downsample + BT.601 round trip + floor(v/4+0.5)).
 */
#ifndef NAV_LUT_H
#define NAV_LUT_H

#define NAV_LUT_MAX      32
#define NAV_LUT_NAME     19
#define NAV_LUT_TABLE    2187        /* 729 nodes * 3 channels */

/* ---- data source (menu side) ------------------------------------------------ */
/* Reads a:\NOVALUTS.BIN once and keeps the names in RAM.  Returns the number of records,
 * 0 when the file is absent or malformed (the page then shows "No NOVALUTS.BIN"). */
int nav_lut_count(void);
/* 19-byte ASCII name of record i (0-based), "" when out of range. */
const char *nav_lut_name(int i);
/* 729*3-byte table of record i, 0 when out of range or not loaded. */
const unsigned char *nav_lut_table(int i);
/* 2026-12-12: why the LAST nav_lut_table() call failed (0 = ok, 1..6 = open/header/seek/short
 * read/no such record, 7 = a runtime .cube parse failed, 8 = an S5L header/CRC/read failed).
 * Log-only: one transient failure used to disable the LUT for a whole flight and the card log
 * could not say why. */
unsigned nav_lut_table_err(void);
/* 2026-12-12: why the last pack LOAD ended with zero records (0 ok, 1 open, 2 short header,
 * 3 magic, 4 header inconsistent, 5 record seek, 6 record read).  Log-only. */
unsigned nav_lut_load_err(void);
/* 2026-12-12: forget the cached pack and read it again.  The install path calls this once when
 * the selection came out 0, so one transient card error cannot disable the LUT for a flight. */
void nav_lut_reload(void);
/* 2026-12-13: monotonically increasing pack generation.  nav_pages_v4.c's LUT value list used to
 * rebuild only when the record COUNT changed, so swapping a card whose pack has the same number of
 * records but different names left the old names on the page.  Every nav_lut_load() bumps this. */
unsigned nav_lut_gen(void);

/* ---- selection (menu side; persisted through nav_store as LUT_IDX) ----------- */
int nav_lut_sel(void);              /* 0 = off, 1..nav_lut_count() = record sel-1 */
/* 2026-12-13: the last explicit request, even when the pack was unreadable at the instant it was
 * made (the store keeps it so the next boot can honour it). */
int nav_lut_want(void);
void nav_lut_set(int i);            /* clamped to 0..nav_lut_count() */
/* 2026-12-13: the boot-time loader of a:\NOVAUI.LUT sets the selection without touching the
 * store or the select hook (the file is authoritative when it carries LUTSEL=). */
void nav_lut_set_raw(int i);

/* ---- image side ------------------------------------------------------------- */
/* navv15: the section flags are a card knob, not a hard-coded constant.  0x07 is the default
 * (F2B2 hardware evidence + navv13's bit1 = Y-from-LUT analysis); 0x05 remains selectable for
 * the older card behaviour and an on-camera A/B.  The setter is called from entry() after
 * cfg_load() and before any install/write. */
void nav_lut_set_flags(unsigned flags);
unsigned nav_lut_flags(void);
/* 2026-12-12: LUT strength -- rung 0..4 = 0 / 25 / 50 / 75 / 100 %.  100 % is the card table
 * itself; the other rungs blend it toward the identity table (upstream lutc.c arithmetic). */
void nav_lut_set_strength(unsigned rung);
/* Same, without triggering a repack: used by the boot-time persistence load, where the apply
 * hook is not armed yet and a stale hook from a previous flight must not run. */
void nav_lut_set_strength_raw(unsigned rung);
unsigned nav_lut_strength(void);
/* 2026-12-12: persist the rung in a:\NOVAUI.LUT (navlib's store table is a read-only input and
 * has no spare key).  load() runs at entry before the LUT section is packed; save() runs from
 * nav_persist() at release.  Both fail open. */
void nav_lut_strength_load(void);
int nav_lut_strength_save(unsigned rung);
/* navv15: read-only probe of the four image slots (kind 0/1, slot 0/1).
 * field: 0 unit, 1 flags, 2 value, 3 mode, 4 sig0, 5 sig1.  Writes nothing. */
unsigned nav_lut_probe(int kind, int slot, int field);
/* navv15: re-pack the current selection and bump the signature serial.  Called by
 * nav_lut_set() when the operator changes the LUT row, so a table switch really reaches
 * the section (the firmware skips an unchanged signature).  Never writes the section by
 * itself; the apply hook does that. */
int nav_lut_apply_repack(void);
/* 2026-12-13: prepare result of install/repack (0 = packed; -5/-7 = nothing to pack / table
 * read failed).  The apply site is armed even when this is negative. */
int nav_lut_apply_prep_err(void);
/* 2026-12-13: entry's delayed retry; prepares the stored/requested selection, never patches. */
int nav_lut_apply_retry(void);
/* image side registers this while the apply hook is armed; menu side calls it on select. */
extern int (*nav_lut_select_hook)(void);
/* Fill the 3D LUT section of one IP register image (image + 0x14E4, mode 7, flags LUTFLAGS).
 * Safe to call on every builder push: it writes 2916 bytes + 5 and nothing else.
 * No-op when the selection is 0 or the table is not loaded, so an untouched card is
 * byte-identical to the payload without this feature. */
void nav_lut_apply(unsigned char *image);
/* 1 when the applier would write something (selection valid and table loaded). */
int nav_lut_active(void);

/* ---- image side: hook (nav_lut_img.c + nav_lut_tramp.S) --------------------- */
/* Install / remove the hook on the IP builder.  install() returns 0 when armed, and the
 * negative codes the .c documents (-1 bad site, -2 bl range, -3 relay, -4 write-back). */
int nav_lut_img_install(void);
void nav_lut_img_release(void);
/* diagnostics for the card log: how many times the hook ran, and whether the site is intact. */
unsigned nav_lut_img_calls(void);
int nav_lut_img_site_ok(void);
/* the swap-hook path: push the table straight into image slot `idx` (0..163).  Returns 1 when it
 * wrote, 0 when the selection has not changed and the refresh interval has not elapsed. */
unsigned nav_lut_push(unsigned idx);
unsigned nav_lut_img_writes(void);
unsigned nav_lut_img_mode_rb(void);
/* probe: index of the first slot whose mode word looks legal (0..0x4D), 0xFFFFFFFF when none. */
unsigned nav_lut_img_idx_found(void);

/* ---- the lookup hook (nav_lut_lookup_tramp.S): counts calls, touches nothing ---- */
int nav_lut_lookup_install(void);      /* 0 = armed, -1 = site signature differs, -6 = policy   */
void nav_lut_lookup_release(void);
/* 2026-12-12: restore a lookup BL left in RAM by an EARLIER build (init_mem() zeroes the state
 * that nav_lut_lookup_release() needs).  1 = a leftover was found and the two original
 * instructions are back.  Read-only shape test: only a BL to OUR relay is touched. */
int nav_lut_lookup_recover(void);
unsigned nav_lut_lk_count(void);       /* how often 0x8405056C was called          */
unsigned nav_lut_lk_kind0(void);       /* ... with kind 0 (live view, per lut3d.h) */
unsigned nav_lut_lk_kind1(void);       /* ... with kind 1 (stills)                 */
unsigned nav_lut_lk_other(void);       /* ... with any other kind                  */
unsigned nav_lut_lk_last_kind(void);
unsigned nav_lut_lk_last_idx(void);

/* ---- AVIO apply probe (read only): kind/idx/mode/signature ---------------- */
void nav_lut_avio_probe(void);
unsigned nav_lut_av_idx(void);     /* [avio+0x13c] */
unsigned nav_lut_av_aux(void);     /* [avio+0x140] */
unsigned nav_lut_av_img(void);
unsigned nav_lut_av_mode(void);
unsigned nav_lut_av_sig0(void);
unsigned nav_lut_av_sig1(void);
unsigned nav_lut_av_tab(int i);    /* [0x86357f08 + i*4] */
unsigned nav_lut_av_tab2(int i);   /* [0x86357f28 + i*2] */
unsigned nav_lut_av_mode0(void);   /* kind=0 base 0x0738D028 + 0x14EC */
unsigned nav_lut_av_mode1(void);   /* kind=1 base 0x0739D888 + 0x14EC */
unsigned nav_lut_av_sig00(void);
unsigned nav_lut_av_sig01(void);
unsigned nav_lut_av_sig10(void);
unsigned nav_lut_av_sig11(void);
unsigned nav_lut_av_gtab(int i);   /* [0x85EEE9FC + i*4] */
unsigned nav_lut_av_d0u(void);     /* kind=0 base +0x00 unit */
unsigned nav_lut_av_d0m(void);     /* kind=0 base +0x08 mode */
unsigned nav_lut_av_d0sm(void);    /* kind=0 +0x14EC */
unsigned nav_lut_av_d0s0(void);
unsigned nav_lut_av_d0s1(void);
unsigned nav_lut_av_d0e(void);     /* kind=0 +0x2104 */
unsigned nav_lut_av_d1u(void);     /* kind=1 base +0x00 unit */
unsigned nav_lut_av_d1m(void);     /* kind=1 base +0x08 mode */
unsigned nav_lut_av_d1sm(void);    /* kind=1 +0x14EC */
unsigned nav_lut_av_d1s0(void);
unsigned nav_lut_av_d1s1(void);
unsigned nav_lut_av_d1e(void);     /* kind=1 +0x2104 */
/* Flight 0 (2026-12-09): the alternate path and its fixed images. */
unsigned nav_lut_av_138(void);     /* [avio+0x138] byte: 0xFF = alternate path          */
unsigned nav_lut_av_120(void);
unsigned nav_lut_av_130(void);
unsigned nav_lut_av_134(void);
unsigned nav_lut_av_146(void);
unsigned nav_lut_av_src(void);     /* [[0x863575C4]+0xC] 0x29C source pointer            */
unsigned nav_lut_av_src138(void);  /* [src+0x138] when the pointer is in range           */
unsigned nav_lut_av_alt0_mode(void); /* 0x86359748 + 0x14EC (LCD fixed image)             */
unsigned nav_lut_av_alt0_sig0(void);
unsigned nav_lut_av_alt0_sig1(void);
unsigned nav_lut_av_alt1_mode(void); /* 0x8635B854 + 0x14EC (HDMI fixed image)            */
unsigned nav_lut_av_alt1_sig0(void);
unsigned nav_lut_av_alt1_sig1(void);
unsigned nav_lut_av_shadow(int i); /* 0x86359738 + i*4 (unit 0/1 signature shadows)       */
/* ---- the LUT apply entry hook (0x8403E990) ------------------------------- */
/* write=0: read-only counter (Flight 2A).  write!=0: prepare the selected table and write the
 * kind=0 section from the hook (Flight 2B).  0 = armed; -1..-4 = site/relay/patch failure;
 * -5 = write mode but no usable NOVALUTS.BIN / table. */
int nav_lut_apply_install(int write);
/* navv10: retarget a resident apply trampoline to this build's hook (entry's first call). */
void nav_lut_apply_retarget(void);
void nav_lut_apply_release(void);
void nav_lut_apply_probe(unsigned char *sec, unsigned lr); /* called from nav_lut_apply_tramp.S */
unsigned nav_lut_apply_calls(void);
unsigned nav_lut_apply_bl(void);      /* LR & ~1 = 0x0403F322 / 0x8403F322 (dispatcher)   */
unsigned nav_lut_apply_bw(void);      /* LR & ~1 = 0x0403E07A / 0x8403E07A (alternate)     */
unsigned nav_lut_apply_other(void);
unsigned nav_lut_apply_lr(void);
unsigned nav_lut_apply_sec(void);
unsigned nav_lut_apply_unit(void);
unsigned nav_lut_apply_mode(void);    /* pre-write mode (Flight 2B: normally 0)            */
unsigned nav_lut_apply_sig0(void);
unsigned nav_lut_apply_sig1(void);
unsigned nav_lut_apply_writes(void);  /* Flight 2B: section writes performed                */
unsigned nav_lut_apply_wmode(void);   /* post-write mode (7)                               */
unsigned nav_lut_apply_wflags(void);  /* post-write flags (0x07)                           */
unsigned nav_lut_apply_wsig0(void);   /* post-write signature                              */
unsigned nav_lut_apply_wsig1(void);
unsigned nav_lut_apply_sh0(void);     /* shadow (last applied) before the write            */
unsigned nav_lut_apply_sh1(void);
unsigned nav_lut_apply_sel(void);     /* prepared table selection (0 = none)               */
unsigned nav_lut_apply_u0(void);      /* Flight 2B3: apply entries with section unit 0     */
unsigned nav_lut_apply_u1(void);      /* ... unit 1 (photo/still path)                     */
unsigned nav_lut_apply_fixed(void);   /* 2026-12-11: fixed-image (playback) entries        */
/* LUTWRITE test: write the first card table into kind=0 slot 0 (0x0738D028). */
int nav_lut_apply_kind0(void);
unsigned nav_lut_lw_mode(void);
unsigned nav_lut_lw_sig0(void);
unsigned nav_lut_lw_sig1(void);
unsigned nav_lut_lw_avg(int i);    /* [0x85EEE9FC + i*4] after the write */
unsigned nav_lut_lw_avm1(void);    /* kind=1 slot 0 mode after the write */
unsigned nav_lut_lw_d1u(void);     /* kind=1 slot 0 unit after the write */
/* LUTWRITE=2: copy kind=0 template into kind=1 slot 0 and write the LUT section. */
int nav_lut_apply_kind1_from_template(void);
unsigned nav_lut_lw2_mode(void);
unsigned nav_lut_lw2_avg(int i);


/* 2026-12-13 (LUT float): 1 when catalog record i is a 17^3 S5L slot rather than a pack
 * record.  The float card tags such a row 17 and a pack record 9, the way Luminol
 * lut17.c:5271 tags a row from the S5L header grid.  Read-only, reads nothing. */
int nav_lut_is_s5l(int i);

#endif /* NAV_LUT_H */
