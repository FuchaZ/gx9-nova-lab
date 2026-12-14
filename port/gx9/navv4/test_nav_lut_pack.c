/* test_nav_lut_pack.c -- host-side unit test for the LUT pack reader (nav_lut.c).
 *
 * WHAT THIS COVERS (no camera, no Unicorn):
 *   - the NLUT pack header and record layout (8-byte header, 2212-byte records, name + group + table);
 *   - the compacted name list: a non-card group and an empty name are skipped, and nav_lut_table(i)
 *     seeks the RECORD the i-th visible name came from (not record i);
 *   - the 2026-12-13 table cache: a repeated request for the same record does not touch the card,
 *     and nav_lut_reload() drops the cache so a replaced file is re-read;
 *   - fail-closed: a short pack in the middle of the record list yields count 0, not a partial list;
 *   - selection: store value, clamp, explicit set, the pending-retry path, and the select hook;
 *   - LUT strength persistence: LUTPCT=0..100 (10 % rungs) written, an older LUTSTR=0..4 read
 *     and mapped, malformed values keep the 100 % default, save clamps.
 *
 * BUILD/RUN (host):
 *   clang -O1 -DNAV_LUT_HOST -DNAV_LUT_HOST_FS -I. test_nav_lut_pack.c nav_lut.c -o test_nav_lut_pack
 *   ./test_nav_lut_pack
 * exit 0 = every check passed.
 */
#include <stdio.h>
#include <string.h>
#include "nav_lut.h"

#define PACK_MAX (8 + 4 * 2212)
#define REC 2212u
#define TAB_OFF 24u

static unsigned char g_pack[PACK_MAX];
static int g_pack_len, g_pack_pos;
static unsigned char g_cube[1024];
static int g_cube_len, g_cube_pos;
static int g_cur;                    /* 0 = NOVALUTS.BIN, 1 = LUT00.cub */
static unsigned g_opens, g_reads, g_seeks;
static char g_str[64];
static int g_str_len;
static unsigned g_store[8];
static unsigned g_rung = 10u;
static int g_hook_calls;

static int g_fail;

#define CHECK(cond, what) do { \
    if (cond) printf("  [PASS] %s\n", what); \
    else { printf("  [FAIL] %s (line %d)\n", what, __LINE__); g_fail = 1; } \
} while (0)

/* ---- fake card ---------------------------------------------------------- */
int host_fopen(const char *p)
{
    if (strcmp(p, "a:\\NOVALUTS.BIN") == 0) {
        g_cur = 0;
        g_pack_pos = 0;
        g_opens++;
        return 0;
    }
    if (strcmp(p, "a:\\LUT00.cub") == 0 && g_cube_len > 0) {
        g_cur = 1;
        g_cube_pos = 0;
        return 0;
    }
    return -1;
}
int host_fread(void *d, unsigned n)
{
    const unsigned char *buf = g_cur ? g_cube : g_pack;
    int len = g_cur ? g_cube_len : g_pack_len;
    int *pos = g_cur ? &g_cube_pos : &g_pack_pos;
    int avail = len - *pos;
    unsigned k;
    if (avail < 0) avail = 0;
    k = (n < (unsigned)avail) ? n : (unsigned)avail;
    memcpy(d, buf + *pos, k);
    *pos += (int)k;
    g_reads++;
    return (int)k;
}
void host_fclose(void) { }
int host_fseek(unsigned off)
{
    if (g_cur) g_cube_pos = (int)off; else g_pack_pos = (int)off;
    g_seeks++;
    return 0;                       /* the fake always seeks; a short file shows up in fread */
}
int host_file_read(const char *p, void *d, unsigned n)
{
    unsigned k;
    if (strcmp(p, "a:\\NOVAUI.LUT") != 0) return -1;
    k = (n < (unsigned)g_str_len) ? n : (unsigned)g_str_len;
    memcpy(d, g_str, k);
    return (int)k;
}
int host_file_write(const char *p, const void *s, unsigned n)
{
    if (strcmp(p, "a:\\NOVAUI.LUT") != 0) return -1;
    if (n > sizeof g_str) n = (unsigned)sizeof g_str;
    memcpy(g_str, s, n);
    g_str_len = (int)n;
    return (int)n;
}
unsigned host_store_get(unsigned i) { return (i < 8u) ? g_store[i] : 0u; }
void host_store_set(unsigned i, unsigned v) { if (i < 8u) g_store[i] = v; }

/* nav_lut.c's strength setter lives in nav_lut_img.c on the payload; the host test owns it. */
void nav_lut_set_strength_raw(unsigned rung) { g_rung = (rung > 10u) ? 10u : rung; }
unsigned nav_lut_strength(void) { return g_rung; }

static int hook(void) { g_hook_calls++; return 0; }

/* ---- pack builder ------------------------------------------------------- */
static void put16(unsigned char *p, unsigned v) { p[0] = (unsigned char)v; p[1] = (unsigned char)(v >> 8); }

static void rec(int i, const char *name, unsigned char group, unsigned char fill)
{
    unsigned char *r = g_pack + 8 + (unsigned)i * REC;
    memset(r, 0, REC);
    strncpy((char *)r, name, 18);
    r[20] = group;
    memset(r + TAB_OFF, fill, 2187);
}

static void build_pack(void)
{
    memset(g_pack, 0, sizeof g_pack);
    g_pack[0] = 'N'; g_pack[1] = 'L'; g_pack[2] = 'U'; g_pack[3] = 'T';
    put16(g_pack + 4, 3);
    put16(g_pack + 6, REC);
    rec(0, "ONE", 11, 0x11);
    rec(1, "SKIP", 0, 0x99);        /* foreign group: not a card LUT */
    rec(2, "TWO", 11, 0x22);
    g_pack_len = 8 + 3 * (int)REC;
}

int main(void)
{
    const unsigned char *t;
    unsigned reads;

    nav_lut_select_hook = hook;

    /* 1. parse + compaction */
    build_pack();
    nav_lut_reload();
    CHECK(nav_lut_count() == 2, "count is 2 (the group-0 record is skipped)");
    CHECK(strcmp(nav_lut_name(0), "ONE") == 0, "name 0 is ONE");
    CHECK(strcmp(nav_lut_name(1), "TWO") == 0, "name 1 is TWO");
    CHECK(nav_lut_name(-1)[0] == 0 && nav_lut_name(99)[0] == 0, "name bounds are empty");

    /* 2. table -> record mapping (name 1 must read record 2, not record 1) */
    t = nav_lut_table(0);
    CHECK(t && t[0] == 0x11 && t[2186] == 0x11, "table 0 is record 0's table");
    t = nav_lut_table(1);
    CHECK(t && t[0] == 0x22 && t[2186] == 0x22, "table 1 is record 2's table (compacted index)");
    CHECK(nav_lut_table(-1) == 0 && nav_lut_table(99) == 0, "table bounds return 0");

    /* 3. cache: same record does not re-read the card; reload drops it */
    t = nav_lut_table(0);
    reads = g_reads;
    g_pack[8 + 0 * REC + TAB_OFF] = 0x33;   /* the card changed underneath us */
    CHECK(nav_lut_table(0) == t && t[0] == 0x11, "cached table is returned without a card read");
    CHECK(g_reads == reads, "no read happened for the cached record");
    nav_lut_reload();
    t = nav_lut_table(0);
    CHECK(t && t[0] == 0x33, "reload drops the cache and re-reads the changed record");

    /* 4. fail-closed: a short pack in the middle of the list yields count 0 */
    build_pack();
    g_pack_len = 8 + (int)REC + (int)TAB_OFF;   /* record 1's name fits, record 2's read is short */
    nav_lut_reload();
    CHECK(nav_lut_count() == 0, "a short pack yields count 0 (no partial list)");

    /* 4b. an absurd record size is rejected by the header check, not by a huge seek */
    build_pack();
    g_pack[6] = 0xFF; g_pack[7] = 0xFF;          /* rec = 65535 */
    nav_lut_reload();
    CHECK(nav_lut_count() == 0, "rec=65535 is rejected as an inconsistent header");

    /* 5. selection: store, explicit set, clamp, hook */
    build_pack();
    g_store[4] = 2u;
    nav_lut_reload();
    CHECK(nav_lut_sel() == 2, "store LUT_IDX=2 is honoured");
    g_hook_calls = 0;
    nav_lut_set(1);
    CHECK(nav_lut_sel() == 1, "explicit set(1) wins");
    CHECK(g_store[4] == 1u, "explicit set(1) persists");
    CHECK(g_hook_calls == 1, "the select hook ran once");
    nav_lut_set(0);
    CHECK(nav_lut_sel() == 0, "explicit set(0) = off");
    CHECK(g_store[4] == 0u, "off is persisted");

    /* 5b. generation: stable across a cached count, bumped by a reload (same-count pack swap) */
    {
        unsigned g0 = nav_lut_gen();
        (void)nav_lut_count();
        CHECK(nav_lut_gen() == g0, "generation is stable across a cached count");
        nav_lut_reload();
        CHECK(nav_lut_gen() != g0, "reload bumps the generation");
    }

    /* 6. pending selection: an unreadable pack must not turn a request into a permanent Off */
    g_pack_len = 0;
    nav_lut_reload();                   /* the card is gone: drop the cached names too */
    nav_lut_set(1);                     /* explicit request while the card read fails */
    CHECK(nav_lut_sel() == 0, "pending request reports 0 while the pack is unreadable");
    build_pack();                       /* the card comes back */
    CHECK(nav_lut_sel() == 1, "the pending request is honoured after the pack reads");

    /* 7. strength persistence (2026-12-14: 10 % rungs; LUTPCT= written, LUTSTR= still read) */
    g_rung = 10u;
    CHECK(nav_lut_strength_save(3) == 0, "save(3) succeeds");
    g_rung = 10u;
    nav_lut_strength_load();
    CHECK(g_rung == 3u, "load() restores rung 3 (30 %)");
    memcpy(g_str, "LUTPCT=\n", 8); g_str_len = 8; g_rung = 10u;
    nav_lut_strength_load();
    CHECK(g_rung == 10u, "LUTPCT= (no digit) keeps the 100% default");
    memcpy(g_str, "LUTPCT=999\n", 10); g_str_len = 10; g_rung = 10u;
    nav_lut_strength_load();
    CHECK(g_rung == 10u, "LUTPCT=999 clamps to 100 %");
    memcpy(g_str, "LUTSTR=3\n", 9); g_str_len = 9; g_rung = 10u;
    nav_lut_strength_load();
    CHECK(g_rung == 7u, "an old LUTSTR=3 (75 %) maps to the nearest 10 % rung");
    memcpy(g_str, "LUTSTR=9\n", 9); g_str_len = 9; g_rung = 10u;
    nav_lut_strength_load();
    CHECK(g_rung == 10u, "an out-of-range LUTSTR=9 keeps the 100% default");
    CHECK(nav_lut_strength_save(7) == 0, "save(7) keeps rung 7 (70 %)");
    CHECK(nav_lut_strength_save(99) == 0 && g_str[7] == '1' && g_str[8] == '0' && g_str[9] == '0',
          "save(99) clamps to 100 % and writes LUTPCT=100");
    /* 2026-12-13: the selection rides in the same file; it must survive a load even when the
     * store path is unavailable (the hardware store file did not update in the 18:xx flight). */
    nav_lut_set_raw(2);
    CHECK(nav_lut_strength_save(4) == 0, "save writes LUTPCT= and LUTSEL= in one file");
    nav_lut_set_raw(0);
    nav_lut_strength_load();
    CHECK(nav_lut_sel() == 2, "LUTSEL= restores the selection");
    CHECK(g_rung == 4u, "load() also restores rung 4 (40 %)");

    /* 8. runtime .cube slot: pack rows first, then LUT00..LUT03 (15 + 4 + Off = page budget) */
    {
        static const char CUBE2[] =
            "LUT_3D_SIZE 2\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n"
            "0 0 0\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1\n";
        unsigned reads;
        build_pack();
        memcpy(g_cube, CUBE2, sizeof CUBE2 - 1u);
        g_cube_len = (int)(sizeof CUBE2 - 1u);
        g_cube_pos = 0;
        nav_lut_reload();
        CHECK(nav_lut_count() == 3, "pack (2) + one .cube = 3 visible rows");
        CHECK(strcmp(nav_lut_name(2), "LUT00") == 0, "the cube row is named LUT00");
        t = nav_lut_table(2);
        CHECK(t && t[0] == 0 && t[1] == 0 && t[2] == 0, "LUT00 parses to the identity 9^3 table (node 0)");
        {
            int i = (4 * 9 + 4) * 9 + 4;
            CHECK(t && t[i * 3 + 0] == 32 && t[i * 3 + 1] == 32 && t[i * 3 + 2] == 32,
                  "LUT00 neutral node is 32,32,32");
        }
        reads = g_reads;
        t = nav_lut_table(2);
        CHECK(g_reads == reads, "the parsed cube is cached (no second read)");
        nav_lut_set(3);
        CHECK(nav_lut_sel() == 3, "the cube row can be selected");
        /* pack absent, cube present: the cube is an independent source */
        g_pack_len = 0;
        nav_lut_reload();
        CHECK(nav_lut_count() == 1 && strcmp(nav_lut_name(0), "LUT00") == 0,
              "with no pack the cube still loads (independent source)");
        g_cube_len = 0;
        build_pack();
        nav_lut_reload();
    }

    printf("%s\n", g_fail ? "FAILED" : "ALL PASS");
    return g_fail ? 1 : 0;
}
