/* nav_lut.c -- the LUT page's data model (menu side only; see nav_lut.h for the split of work).
 *
 * WHAT THIS FILE OWNS
 *   - reading a:\NOVALUTS.BIN once for the header + the 15 names (the tables are NOT kept: 15*2187
 *     B would be 32 KiB of .bss for a page that shows one table at a time);
 *   - nav_lut_table(i): re-open the file, seek to the record's table and read 2187 B into ONE
 *     static buffer.  The image side calls this when it needs the table; the menu side never does.
 *   - the selection (0 = off, 1..count) and its persistence through nav_store's LUT_IDX key.
 *
 * WHY p_fopen/p_fseek/p_fread AND NOT p_file_read
 *   p_file_read() reads from the START of the file into a buffer the caller owns, so using it for
 *   record i would mean reading 8 + i*2212 bytes every time (32 KiB at the last record) -- and the
 *   payload has no 32 KiB of stack.  The stream API (fw.c:129-133, plat_gx9.h:47-48) can seek,
 *   which is exactly what "表按需 seek 读" in the task asks for.
 *
 * PAYLOAD-RULES COMPLIANCE
 *   - no libc (no memcpy/memset/strlen): loops are bounded and index-driven.
 *   - no heap; the only .bss is 32 names + one 2187 B table buffer (~2.5 KiB).
 *   - fail-closed: a missing/short/malformed file yields count 0, and every accessor then returns
 *     0 / "" -- the page shows "No NOVALUTS.BIN" instead of a half-loaded list.
 *   - the stream is closed on EVERY path, including the error ones (one stream at a time, fw.c:129).
 */
#include "nav_lut.h"
#include "nav_lut_cube.h"
#include "nav_lut_s5l.h"
#if !defined(NAV_LUT_HOST)
#include "../navlib/nav_store.h"   /* NAV_STORE_LUT: the selection survives a power cycle */
#endif

#if defined(NAV_LUT_HOST)
/* Host build (the page-model probe in test_navv5_pages.py / test_navv4_pages.py): there is no card,
 * so the reader reports "no pack" and the page shows its single "No NOVALUTS.BIN" value.  The menu
 * side's real behaviour is exercised by the payload build and on the camera; what the host probe
 * checks is the page model, not the file format. */
#define NAV_STORE_LUT 4u          /* mirrors navlib/nav_store.h; the host probe links no store */
typedef unsigned u32;     /* plat.h defines it for the payload; the host probe does not include plat.h */
typedef unsigned short u16;   /* same reason: lut_rec[] is u16 on the payload (2026-12-12) */
typedef unsigned char u8;     /* 2026-12-13: lut_src[] is u8 on the payload */
#if defined(NAV_LUT_HOST_FS)
/* 2026-12-13: the parser test (test_nav_lut_pack.c) supplies a fake card + store, so the pack
 * reader, the table cache and the selection can be exercised without a camera.  The default
 * NAV_LUT_HOST build keeps the old "no card" stubs below, so test_navv4_pages.py and
 * test_navv5_pages.py are unaffected. */
extern int host_fopen(const char *p);
extern int host_fread(void *d, unsigned n);
extern void host_fclose(void);
extern int host_fseek(unsigned off);
extern int host_file_read(const char *p, void *d, unsigned n);
extern int host_file_write(const char *p, const void *s, unsigned n);
extern unsigned host_store_get(unsigned i);
extern void host_store_set(unsigned i, unsigned v);
#define p_fopen  host_fopen
#define p_fread  host_fread
#define p_fclose host_fclose
#define p_fseek  host_fseek
#define p_file_read host_file_read
#define p_file_write host_file_write
#define nav_store_get host_store_get
#define nav_store_set host_store_set
#else
static int h_fopen(const char *p) { (void)p; return -1; }
static int h_fread(void *d, unsigned n) { (void)d; (void)n; return -1; }
static void h_fclose(void) { }
static int h_fseek(unsigned off) { (void)off; return -1; }
static int h_file_read(const char *p, void *d, unsigned n) { (void)p; (void)d; (void)n; return -1; }
static int h_file_write(const char *p, const void *s, unsigned n) { (void)p; (void)s; (void)n; return -1; }
static unsigned h_store_get(unsigned i) { (void)i; return 0u; }
static void h_store_set(unsigned i, unsigned v) { (void)i; (void)v; }
#define p_fopen  h_fopen
#define p_fread  h_fread
#define p_fclose h_fclose
#define p_fseek  h_fseek
#define p_file_read h_file_read
#define p_file_write h_file_write
#define nav_store_get h_store_get
#define nav_store_set h_store_set
#endif
#elif defined(NAV_LUT_PLAT_GX9)
#include "plat_gx9.h"
#else
#include "plat.h"
#endif

#define LUT_PATH      "a:\\NOVALUTS.BIN"
#define LUT_HDR       8u
#define LUT_NAME_OFF  0u
#define LUT_GRP_OFF   20u
#define LUT_TAB_OFF   24u
#define LUT_GROUP_CARD 11u          /* feat.c: LUT_GROUP_CARD */
/* 2026-12-13: up to four runtime slots on the card.  Each slot prefers a:\LUT00.S5L .. LUT03.S5L
 * (64 B header + 17^3 Direct-YCbCr table, 22,660 B) and falls back to the older a:\LUT00.cub.
 * The S5L 17^3 nodes contain the GX9 9^3 nodes exactly, so the reader takes a 729-entry subset;
 * 15 pack records + 4 slots + "Off" = the page's 20-value limit. */
#define NAV_LUT_CUBES  4

/* One 2187-byte buffer per runtime slot: an A -> B -> A switch must not re-read/re-parse A.
 * (The pack path keeps its own single-record cache in lut_tab below.) */
static unsigned char lut_tab[NAV_LUT_TABLE];
static unsigned char lut_slot_tab[NAV_LUT_CUBES][NAV_LUT_TABLE];
static unsigned char lut_slot_valid[NAV_LUT_CUBES];
static char  lut_name[NAV_LUT_MAX][NAV_LUT_NAME + 1u];   /* +1 for the NUL we add ourselves */
/* 2026-12-12: the FILE record index each visible name came from.  lut_load() skips records that
 * are not NAV_LUT_GROUP_CARD or carry an empty name, so the name list is COMPACTED while
 * nav_lut_table(i) used to seek `i` -- one skipped record and "the 2nd row" wrote the 1st
 * table.  That is a wrong look baked into the photo, so the mapping is kept explicitly. */
static u16   lut_rec[NAV_LUT_MAX];
/* 0 = pack record (lut_rec = record index), 1..NAV_LUT_CUBES = cube slot (lut_rec = slot). */
static u8    lut_src[NAV_LUT_MAX];
static int   lut_n;                                       /* records found, 0 = none             */
static int   lut_loaded;                                  /* 1 = the header + names were read    */
static int   lut_sel;                                     /* 0 = off, 1..lut_n                   */
int (*nav_lut_select_hook)(void);                        /* set by the image side when armed     */
static int   lut_sel_done;                                /* 1 = the store was consulted once    */
/* 2026-12-13: the 2187-byte table buffer is a cache, not just scratch.  The builder-side caller
 * (nav_lut_apply) used to re-open the card for every push; with this cache a repeated request for
 * the same record is a pointer return, so the image path does no card I/O after the first read.
 * nav_lut_reload() drops it because the card file may have been replaced. */
static u32   lut_tab_rec = 0xFFFFFFFFu;                   /* record currently in lut_tab         */
static int   lut_tab_valid;                               /* 1 = lut_tab holds lut_tab_rec       */
static int   lut_retry_done;                              /* one pack-load retry per failure     */
static int   lut_sel_retries;                             /* bounded retries for a pending pick  */
/* 2026-12-12: -1 = "nothing was requested explicitly", i.e. ask the store.  It MUST have an
 * initialiser: init_mem() copies .data but ZEROES .bss, so a bare static would start at 0 =
 * "the operator asked for Off" and the store would never be consulted. */
static int   lut_want = -1;                               /* 2026-12-12: explicit request, -1 none */

static int rd_le16(const unsigned char *p) { return (int)p[0] | ((int)p[1] << 8); }

/* 2026-12-12: why lut_load() ended with lut_n == 0 (0 = ok, 1 open, 2 short header, 3 magic,
 * 4 header inconsistent, 5 record seek, 6 record read).  Log-only.  The first card read after the
 * mount is the one that reported apst=-5 with luterr=0: the table read was never reached because
 * the COUNT was already 0, and the log could not say which half of nav_lut_sel() failed. */
static u32 lut_ld_err;
/* 2026-12-13: pack generation for nav_pages_v4.c's value-list cache.  A same-count pack swap used
 * to keep the old names on the LUT page; every load attempt bumps this so the page rebuilds. */
static u32 lut_gen;

/* read the pack's header + names; the caller resets lut_n/lut_ld_err and scans cubes after it */
static void lut_load_pack(void)
{
    unsigned char hdr[LUT_HDR];
    int n, rec, i, got;

    if (p_fopen(LUT_PATH)) { lut_ld_err = 1u; return; }
    got = p_fread(hdr, LUT_HDR);
    if (got != (int)LUT_HDR) { p_fclose(); lut_ld_err = 2u; return; }
    if (hdr[0] != 'N' || hdr[1] != 'L' || hdr[2] != 'U' || hdr[3] != 'T') { p_fclose(); lut_ld_err = 3u; return; }
    n = rd_le16(hdr + 4);
    rec = rd_le16(hdr + 6);
    if (n <= 0 || rec < (int)(LUT_TAB_OFF + NAV_LUT_TABLE) || rec > 4096) { p_fclose(); lut_ld_err = 4u; return; }
    if (n > NAV_LUT_MAX) n = NAV_LUT_MAX;                 /* never index past our table */

    for (i = 0; i < n; i++) {
        unsigned char one[LUT_TAB_OFF];                   /* only the name + group are kept */
        int k;
        if (p_fseek(LUT_HDR + (u32)i * (u32)rec)) { lut_ld_err = 5u; break; }   /* short file */
        if (p_fread(one, LUT_TAB_OFF) != (int)LUT_TAB_OFF) { lut_ld_err = 6u; break; }
        if (one[LUT_GRP_OFF] != (unsigned char)LUT_GROUP_CARD) continue;   /* not a card LUT */
        for (k = 0; k < NAV_LUT_NAME; k++) {
            unsigned char c = one[LUT_NAME_OFF + k];
            if (!c) break;
            lut_name[lut_n][k] = (char)c;
        }
        lut_name[lut_n][k] = 0;
        if (k == 0) continue;                              /* an empty name is not a row */
        lut_rec[lut_n] = (u16)i;                           /* remember WHERE it came from */
        lut_n++;
    }
    p_fclose();
}

static void lut_slot_default_name(int slot)
{
    lut_name[lut_n][0] = 'L';
    lut_name[lut_n][1] = 'U';
    lut_name[lut_n][2] = 'T';
    lut_name[lut_n][3] = (char)('0' + slot / 10);
    lut_name[lut_n][4] = (char)('0' + slot % 10);
    lut_name[lut_n][5] = 0;
}

/* 2026-12-13: four runtime slots, a:\LUT00.S5L .. LUT03.S5L first, then the older .cub names.
 * Only presence and the S5L title are read here; the table is parsed on first use and cached per
 * slot.  A missing slot is simply not a row; the pack records stay first. */
static void lut_scan_cubes(void)
{
    char spath[] = "a:\\LUT00.S5L";
    char cpath[] = "a:\\LUT00.cub";
    int slot;

    for (slot = 0; slot < NAV_LUT_CUBES && lut_n < NAV_LUT_MAX; slot++) {
        spath[6] = (char)('0' + slot / 10);
        spath[7] = (char)('0' + slot % 10);
        cpath[6] = (char)('0' + slot / 10);
        cpath[7] = (char)('0' + slot % 10);
        if (!p_fopen(spath)) {
            p_fclose();
            lut_name[lut_n][0] = 0;
            if (nav_s5l_title(spath, lut_name[lut_n], NAV_LUT_NAME + 1u) != NAV_S5L_OK
                || lut_name[lut_n][0] == 0)
                lut_slot_default_name(slot);
            lut_src[lut_n] = (u8)(5 + slot);            /* 5..8 = S5L slot */
            lut_rec[lut_n] = (u16)slot;
            lut_n++;
            continue;
        }
        if (p_fopen(cpath)) continue;
        p_fclose();
        lut_slot_default_name(slot);
        lut_src[lut_n] = (u8)(1 + slot);                /* 1..4 = .cube slot */
        lut_rec[lut_n] = (u16)slot;
        lut_n++;
    }
}

/* read the pack, then the cube slots.  A pack error is fail-closed for the pack's own rows, but the
 * cubes are independent and still load. */
static void lut_load(void)
{
    int i;

    lut_gen++;
    lut_ld_err = 0u;
    lut_loaded = 1;
    lut_n = 0;
    lut_tab_valid = 0;                 /* the card may have been replaced: never serve a stale table */
    for (i = 0; i < NAV_LUT_CUBES; i++) lut_slot_valid[i] = 0;
    for (i = 0; i < NAV_LUT_MAX; i++) lut_src[i] = 0;
    lut_load_pack();
    if (lut_ld_err != 0u) lut_n = 0;   /* pack fail-closed; the cube scan below is independent */
    lut_scan_cubes();
}

unsigned nav_lut_load_err(void) { return lut_ld_err; }

/* 2026-12-12: re-read the pack from scratch.  The first card read after the mount can fail (that
 * is what apst=-5 with luterr=0 was), and caching "no records" for the whole flight turned one
 * transient error into "the LUT does nothing until you re-insert the card".  The install path
 * retries once through here. */
void nav_lut_reload(void)
{
    lut_loaded = 0;
    lut_sel_done = 0;
    lut_tab_valid = 0;
    lut_retry_done = 0;
    lut_sel_retries = 0;
    lut_load();                        /* lut_load() also clears every per-slot cache bit */
}

int nav_lut_count(void)
{
    if (!lut_loaded) lut_load();
    /* 2026-12-13: one retry after a failed load.  The first card read after the mount is the
     * one that fails intermittently (apst=-5 with luterr=0 in the 2026-12-12 log); without this
     * the menu shows "No NOVALUTS.BIN" for the whole flight even though a later read works.
     * Bounded by lut_retry_done so a genuinely absent card is not hammered. */
    if (lut_n == 0 && lut_ld_err != 0u && !lut_retry_done) {
        lut_retry_done = 1;
        lut_load();
    }
    return lut_n;
}

/* 2026-12-13 (LUT float): 1 when record i is a 17^3 S5L slot (lut_src 5..8), 0 for a pack
 * record or an out-of-range index.  The float card tags such a row 17 and a pack record 9.
 * Read-only: it never opens a file beyond the pack load the other accessors already do. */
int nav_lut_is_s5l(int i)
{
    if (!lut_loaded) lut_load();
    if (i < 0 || i >= lut_n) return 0;
    return (lut_src[i] >= 5u) ? 1 : 0;
}

unsigned nav_lut_gen(void)
{
    if (!lut_loaded) lut_load();
    return lut_gen;
}

const char *nav_lut_name(int i)
{
    if (!lut_loaded) lut_load();
    if (i < 0 || i >= lut_n) return "";
    return lut_name[i];
}

/* One open+seek+read of record `irec`.  0 = the 2187 B table is in lut_tab.
 *
 * 2026-12-12: split out of nav_lut_table() so a failure can be RETRIED.  Hardware log from the
 * first flight of that build: apst=-5 / apsel=0 at install, yet nav_lut_active()==1 (the same read)
 * sixty-five frames later -- i.e. this read is intermittent right after the mount, and one failure
 * used to disable the LUT for the whole flight.  The card fs has no fsync (fuse.c says the same),
 * so a repeated attempt a few ms later is the cheap fix. */
static u32 lut_last_err;                       /* log luterr=: why the last table read failed  */

static int lut_read_record(u32 irec)
{
    unsigned char hdr[LUT_HDR];
    int rec, got;

    lut_last_err = 0u;
    if (p_fopen(LUT_PATH)) { lut_last_err = 1u; return -1; }          /* open failed        */
    if (p_fread(hdr, LUT_HDR) != (int)LUT_HDR) {                      /* header short       */
        p_fclose(); lut_last_err = 2u; return -2;
    }
    rec = rd_le16(hdr + 6);
    if (rec < (int)(LUT_TAB_OFF + NAV_LUT_TABLE) || rec > 4096) {     /* header inconsistent */
        p_fclose(); lut_last_err = 3u; return -3;
    }
    if (p_fseek(LUT_HDR + irec * (u32)rec + LUT_TAB_OFF)) {            /* seek failed        */
        p_fclose(); lut_last_err = 4u; return -4;
    }
    got = p_fread(lut_tab, NAV_LUT_TABLE);
    p_fclose();
    if (got != (int)NAV_LUT_TABLE) { lut_last_err = 5u; return -5; }   /* short read         */
    return 0;
}

const unsigned char *nav_lut_table(int i)
{
    u32 irec;
    int tries;

    if (!lut_loaded) lut_load();
    if (i < 0 || i >= lut_n) { lut_last_err = 6u; return 0; }
    /* 2026-12-13: a runtime slot (S5L preferred, .cube fallback).  Parse on first use, then
     * serve that slot's own cache: A -> B -> A is a pointer return, not another 20 KB read
     * (or 1 MB cube parse). */
    if (lut_src[i]) {
        char cpath[] = "a:\\LUT00.cub";
        int slot = (int)lut_rec[i];
        int rc;
        if (slot < 0 || slot >= NAV_LUT_CUBES) { lut_last_err = 6u; return 0; }
        if (lut_slot_valid[slot]) return lut_slot_tab[slot];
        cpath[6] = (char)('0' + slot / 10);
        cpath[7] = (char)('0' + slot % 10);
        if (lut_src[i] >= 5u) {
            char spath[] = "a:\\LUT00.S5L";
            spath[6] = (char)('0' + slot / 10);
            spath[7] = (char)('0' + slot % 10);
            rc = nav_s5l_to_9x9x9(spath, lut_slot_tab[slot]);
            if (rc == NAV_S5L_OK) {
                lut_slot_valid[slot] = 1;
                lut_last_err = 0u;
                return lut_slot_tab[slot];
            }
            lut_last_err = 8u;             /* S5L header/CRC/read failed */
            return 0;
        }
        rc = nav_cube_to_9x9x9(cpath, lut_slot_tab[slot]);
        if (rc == NAV_CUBE_OK) {
            lut_slot_valid[slot] = 1;
            lut_last_err = 0u;
            return lut_slot_tab[slot];
        }
        lut_last_err = 7u;                 /* .cube parse failed */
        return 0;
    }
    /* seek the record this NAME came from, not record i: lut_load() compacts the list (skips a
     * foreign group or an empty name), so the two indices differ on any mixed pack. */
    irec = (u32)lut_rec[i];
    /* 2026-12-13: serve the cached record.  nav_lut_apply() runs on builder pushes; re-opening
     * the card on every push was both slow and a needless failure point in the image path. */
    if (lut_tab_valid && lut_tab_rec == irec) return lut_tab;
    for (tries = 0; tries < 3; tries++) {
        if (!lut_read_record(irec)) {
            lut_tab_rec = irec;
            lut_tab_valid = 1;
            return lut_tab;
        }
#if !defined(NAV_LUT_HOST)
        /* 2 ms busy-wait on the firmware tick (plat.h's p_ticks; there is no sleep entry in this
         * file's include chain, and this runs in the entry/menu context, never in the swap hook).
         * The card fs has no fsync, so the same read a moment later is the cheap retry. */
        {
            u32 t0 = p_ticks();
            while ((p_ticks() - t0) < 2u) { }
        }
#endif
    }
    lut_tab_valid = 0;                 /* a failed read may have half-filled the buffer */
    return 0;
}

unsigned nav_lut_table_err(void) { return lut_last_err; }

int nav_lut_want(void) { return lut_want; }

void nav_lut_set_raw(int i)
{
    if (i < 0) i = 0;
    lut_want = i;
    lut_sel = i;
    lut_sel_done = 0;
}

int nav_lut_sel(void)
{
    if (!lut_sel_done) {
        int want;
        unsigned n;
        /* 2026-12-12: the selection has TWO inputs and BOTH are card reads that can fail in the
         * first milliseconds after the mount: the store's LUT_IDX and the pack's record count.
         * The hardware log of the first flight of this build showed lutsel=1 / luton=1 at
         * release but apst=-5 (sel<=0) at install: whichever half came out 0 was then cached for
         * the whole flight.  lut_want remembers an EXPLICIT request (CFG LUTSEL or a menu
         * selection) so a re-clamp can never lose it, and a failed pack read is retried here. */
        want = (lut_want >= 0) ? lut_want : (int)nav_store_get(NAV_STORE_LUT);
        n = (unsigned)nav_lut_count();
        if (n == 0u && lut_ld_err != 0u) {                 /* the pack read failed: retry once */
            nav_lut_reload();
            n = (unsigned)nav_lut_count();
        }
        /* 2026-12-13: an explicit/store selection with an unreadable pack is PENDING, not Off.
         * Keep lut_sel_done == 0 for a bounded number of calls so a later successful read can
         * still honour it; after the bound, fall through to 0 exactly as before.  This is the
         * difference between "the LUT is off because the card was not ready at boot" and "the
         * operator chose Off". */
        if (want > 0 && n == 0u && lut_sel_retries < 3) {
            lut_sel_retries++;
            lut_sel_done = 0;
            return 0;
        }
        lut_sel = (want >= 0 && (unsigned)want <= n) ? want : 0;   /* stale value -> off */
        lut_sel_done = 1;
    }
    return lut_sel;
}

void nav_lut_set(int i)
{
    int n;
    if (i < 0) i = 0;
    lut_want = i;                       /* remembered even when the clamp below drops it */
    lut_sel_retries = 0;                /* an explicit request starts a fresh retry budget */
    lut_retry_done = 0;
    n = nav_lut_count();
    if (i > n) i = n;
    lut_sel = i;
    /* 2026-12-12: resolve again on the next nav_lut_sel() instead of freezing this value -- with
     * the pack unreadable at this instant the clamp yields 0, and lut_want must still win once
     * the pack reads. */
    lut_sel_done = 0;
    /* 2026-12-13: persist the REQUEST even while the pack is unreadable (n == 0).  The old
     * "only if i == lut_want" skipped the store write exactly in the failure case, so a
     * transient card read lost the operator's choice at the next boot (hardware log: lutsel=2
     * in RAM but NOVAUI.CFG still LUT_IDX=1).  With n > 0 a real clamp still writes the
     * clamped value, never an index the pack cannot honour. */
    if (n == 0) nav_store_set(NAV_STORE_LUT, (unsigned)lut_want);
    else nav_store_set(NAV_STORE_LUT, (unsigned)i);
    /* navv15: a menu selection must re-pack and change the signature, or the firmware
     * skips the table as "already applied".  Null when the apply hook is not armed. */
    if (nav_lut_select_hook) (void)nav_lut_select_hook();
}

/* 2026-12-12 LUT strength persistence.  navlib/nav_store.c is a read-only input with a fixed
 * five-key table (LANG_IDX/MENU_STYLE/S9_GUIDE/ACCENT/LUT_IDX), so the rung gets its own tiny
 * 8.3-safe file instead of forking the store.  Fail-open: no file / short / bad value leaves the
 * 100 % default.  Written only from nav_persist() (release time), never from the display hook. */
#define LUTSTR_PATH "a:\\NOVAUI.LUT"

void nav_lut_strength_load(void)
{
    char b[32];
    int n, i;
    unsigned v = 10u;
    int found = 0;

    n = p_file_read(LUTSTR_PATH, b, (unsigned)sizeof(b) - 1u);
    if (n <= 0) return;
    b[n] = 0;
    /* 2026-12-14: 10 % rungs.  New files carry LUTPCT=<0..100>; an older card's LUTSTR=0..4
     * (25 % rungs) is mapped to the nearest 10 % so a card updated in place keeps its look.
     * LUTPCT is authoritative when present. */
    for (i = 0; i + 7 <= n && !found; i++) {
        if (b[i] == 'L' && b[i + 1] == 'U' && b[i + 2] == 'T' && b[i + 3] == 'P'
            && b[i + 4] == 'C' && b[i + 5] == 'T' && b[i + 6] == '=') {
            int j = i + 7;
            v = 0u;
            while (j < n && b[j] >= '0' && b[j] <= '9' && v <= 100u) {
                v = v * 10u + (unsigned)(b[j] - '0');
                j++;
            }
            found = (j > i + 7);
            if (found) {
                if (v > 100u) v = 100u;
                nav_lut_set_strength_raw(v / 10u);
            }
        }
    }
    if (!found) {
        for (i = 0; i + 7 <= n && !found; i++) {
            if (b[i] == 'L' && b[i + 1] == 'U' && b[i + 2] == 'T' && b[i + 3] == 'S'
                && b[i + 4] == 'T' && b[i + 5] == 'R' && b[i + 6] == '=') {
                int j = i + 7;
                v = 0u;
                while (j < n && b[j] >= '0' && b[j] <= '9' && v <= 4u) {
                    v = v * 10u + (unsigned)(b[j] - '0');
                    j++;
                }
                found = (j > i + 7);
            }
        }
        /* only a key that actually carried a digit is applied (the 2026-12-12 fail-open note). */
        if (found && v <= 4u) nav_lut_set_strength_raw(v * 25u / 10u);
    }
    /* 2026-12-13: LUTSEL= in the same file is the robust selection persistence.  The store's
     * NOVAUI.CFG path can fail on the card (the 2026-12-13 flight showed lutsel=2 in RAM while
     * the file still said LUT_IDX=1), while this small file is written and read back reliably.
     * When the key is present it is authoritative for this flight; an old file without it leaves
     * the store's LUT_IDX in charge. */
    {
        int found_sel = 0;
        unsigned s = 0u;
        for (i = 0; i + 7 <= n && !found_sel; i++) {
            if (b[i] == 'L' && b[i + 1] == 'U' && b[i + 2] == 'T' && b[i + 3] == 'S'
                && b[i + 4] == 'E' && b[i + 5] == 'L' && b[i + 6] == '=') {
                int j = i + 7;
                s = 0u;
                while (j < n && b[j] >= '0' && b[j] <= '9' && s <= 32u) {
                    s = s * 10u + (unsigned)(b[j] - '0');
                    j++;
                }
                found_sel = (j > i + 7);
            }
        }
        if (found_sel && s <= 32u) nav_lut_set_raw((int)s);
    }
}

int nav_lut_strength_save(unsigned rung)
{
    char b[32];
    char rb[32];
    int i = 0, n, sel, pct;

    if (rung > 10u) rung = 10u;
    pct = (int)rung * 10;
    /* The explicit request wins over a pending resolution: saving 0 while the operator asked
     * for LUT02 would lose the selection exactly when the pack was slow. */
    sel = (lut_want >= 0) ? lut_want : (int)nav_lut_sel();
    if (sel < 0) sel = 0;
    if (sel > 32) sel = 32;
    /* 2026-12-14: LUTPCT= is the 10 % rung as a percentage (0..100).  The old LUTSTR= key is not
     * written any more; nav_lut_strength_load() still reads it on an older card. */
    b[i++] = 'L'; b[i++] = 'U'; b[i++] = 'T'; b[i++] = 'P'; b[i++] = 'C';
    b[i++] = 'T'; b[i++] = '=';
    if (pct >= 100) { b[i++] = '1'; b[i++] = '0'; b[i++] = '0'; }
    else { if (pct >= 10) b[i++] = (char)('0' + pct / 10); b[i++] = (char)('0' + pct % 10); }
    b[i++] = '\n';
    b[i++] = 'L'; b[i++] = 'U'; b[i++] = 'T'; b[i++] = 'S'; b[i++] = 'E';
    b[i++] = 'L'; b[i++] = '=';
    if (sel >= 10) b[i++] = (char)('0' + (sel / 10));
    b[i++] = (char)('0' + (sel % 10));
    b[i++] = '\n';
    n = p_file_write(LUTSTR_PATH, b, (u32)i);
    if (n != i) return -1;
    /* 2026-12-12: verify like nav_store_save() does.  This card filesystem has no fsync, so a
     * short write can still report success; the rung/selection would then be lost. */
    if (p_file_read(LUTSTR_PATH, rb, (unsigned)sizeof rb) != i) return -1;
    for (n = 0; n < i; n++) if (rb[n] != b[n]) return -1;
    return 0;
}
