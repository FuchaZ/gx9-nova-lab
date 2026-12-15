/* test_nav_lut_s5l.c -- host test for the S5L1 -> GX9 9^3 reader.
 *
 * Build/run:
 *   clang -O1 -DNAV_LUT_HOST -DNAV_LUT_HOST_FS -I. test_nav_lut_s5l.c nav_lut_s5l.c -o test_nav_lut_s5l
 *   ./test_nav_lut_s5l
 *
 * The synthetic S5L carries the identity Direct-YCbCr grid: node (y,cb,cr) = the grid code, so
 * the expected GX9 table is min(k*32,255) per axis, quantised with (v+2)>>2 and clamped to 63.
 */
#include <stdio.h>
#include <string.h>
#include "nav_lut_s5l.h"

typedef unsigned char u8;
typedef unsigned int u32;

static u8  g_buf[147000];
static int g_len;
static int g_pos;
static int g_open;

int host_fopen(const char *p)
{
    if (strcmp(p, "a:\\LUT00.S5L") != 0) return -1;
    g_open = 1;
    g_pos = 0;
    return 0;
}
int host_fread(void *d, unsigned n)
{
    unsigned avail = (unsigned)(g_len - g_pos);
    unsigned k = (n < avail) ? n : avail;
    if (!g_open) return -1;
    memcpy(d, g_buf + g_pos, k);
    g_pos += (int)k;
    return (int)k;
}
void host_fclose(void) { g_open = 0; }

static int g_fail;
#define CHECK(cond, what) do { \
    if (cond) printf("  [PASS] %s\n", what); \
    else { printf("  [FAIL] %s (line %d)\n", what, __LINE__); g_fail = 1; } \
} while (0)

static u32 crc32_buf(const u8 *p, unsigned n)
{
    u32 c = 0xFFFFFFFFu;
    unsigned i, k;
    for (i = 0; i < n; i++) {
        c ^= p[i];
        for (k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}

static void put32(u8 *p, u32 v)
{
    p[0] = (u8)v; p[1] = (u8)(v >> 8); p[2] = (u8)(v >> 16); p[3] = (u8)(v >> 24);
}

static void make_s5l(int n, int bad_magic, int bad_crc)
{
    unsigned nodes = (unsigned)n * (unsigned)n * (unsigned)n;
    unsigned body = 2944u + nodes * 4u;
    unsigned total = 64u + body;
    unsigned cr, cb, y, i;
    u8 *tab;
    memset(g_buf, 0, sizeof g_buf);
    put32(g_buf + 0, bad_magic ? 0x314C3554u : 0x314C3553u);
    put32(g_buf + 4, 1u);
    put32(g_buf + 8, 1u | (n == 17 ? 2u : 4u));
    memcpy(g_buf + 0x10, "TEST LUT", 8);
    g_buf[0x40] = 0xEF; g_buf[0x41] = 0xBE; g_buf[0x42] = 1; g_buf[0x43] = 0;
    tab = g_buf + 64u + 2944u;
    i = 0;
    for (cr = 0; cr < (unsigned)n; cr++) {
        unsigned cv = cr * (n == 17 ? 16u : 8u);
        if (cv > 255u) cv = 255u;
        for (cb = 0; cb < (unsigned)n; cb++) {
            unsigned bv = cb * (n == 17 ? 16u : 8u);
            if (bv > 255u) bv = 255u;
            for (y = 0; y < (unsigned)n; y++) {
                unsigned yv = y * (n == 17 ? 16u : 8u);
                if (yv > 255u) yv = 255u;
                put32(tab + i * 4u, yv | (bv << 8) | (cv << 16));
                i++;
            }
        }
    }
    put32(g_buf + 12, bad_crc ? 0u : crc32_buf(g_buf + 64, body));
    g_len = (int)total;
    g_pos = 0;
    g_open = 0;
}

static int expected_q(int k)
{
    int v = k * 32;
    int q;
    if (v > 255) v = 255;
    q = (v + 2) >> 2;
    return q > 63 ? 63 : q;
}

static void check_table(const char *what)
{
    unsigned char out[NAV_S5L_TABLE];
    int iy, icb, icr, bad = 0;
    int rc = nav_s5l_to_9x9x9("a:\\LUT00.S5L", out);
    CHECK(rc == NAV_S5L_OK, what);
    for (iy = 0; iy < 9; iy++)
        for (icb = 0; icb < 9; icb++)
            for (icr = 0; icr < 9; icr++) {
                int i = (iy * 9 + icb) * 9 + icr;
                if (out[i * 3 + 0] != expected_q(iy) ||
                    out[i * 3 + 1] != expected_q(icb) ||
                    out[i * 3 + 2] != expected_q(icr)) bad++;
            }
    CHECK(bad == 0, "every GX9 node matches the 9^3 subset");
    if (bad) printf("    %d mismatching nodes\n", bad);
}

int main(void)
{
    unsigned char out[NAV_S5L_TABLE];
    char title[24];

    make_s5l(17, 0, 0);
    CHECK(nav_s5l_title("a:\\LUT00.S5L", title, sizeof title) == NAV_S5L_OK &&
          strcmp(title, "TEST LUT") == 0, "S5L title is read");
    check_table("17^3 S5L parses");

    make_s5l(33, 0, 0);
    check_table("33^3 S5L parses");

    make_s5l(17, 1, 0);
    CHECK(nav_s5l_to_9x9x9("a:\\LUT00.S5L", out) == NAV_S5L_E_MAGIC, "bad magic is refused");
    make_s5l(17, 0, 1);
    CHECK(nav_s5l_to_9x9x9("a:\\LUT00.S5L", out) == NAV_S5L_E_CRC, "bad CRC is refused");
    make_s5l(17, 0, 0);
    g_len = 100;
    CHECK(nav_s5l_to_9x9x9("a:\\LUT00.S5L", out) == NAV_S5L_E_READ, "a short file is refused");

    printf("%s\n", g_fail ? "FAILED" : "ALL PASS");
    return g_fail ? 1 : 0;
}
