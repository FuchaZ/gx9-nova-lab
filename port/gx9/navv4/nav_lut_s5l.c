/* nav_lut_s5l.c -- read an S5L1 container and produce the GX9 9x9x9 YCbCr table.
 *
 * See nav_lut_s5l.h for the layout.  No libc, no heap: one static body buffer (the largest
 * S5L is 146,756 B) and the caller's 2,187-byte output.  Fail-closed on magic/version/flags/
 * CRC/short read.  The 17^3 table is the normal input; 33^3 is accepted because its nodes
 * (0,8,16,...,255) also contain the GX9 nodes (0,32,...,224,255).
 */
#include "nav_lut_s5l.h"

#if defined(NAV_LUT_HOST)
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
#if defined(NAV_LUT_HOST_FS)
extern int host_fopen(const char *p);
extern int host_fread(void *d, unsigned n);
extern void host_fclose(void);
#define p_fopen  host_fopen
#define p_fread  host_fread
#define p_fclose host_fclose
#else
static int h_fopen(const char *p) { (void)p; return -1; }
static int h_fread(void *d, unsigned n) { (void)d; (void)n; return -1; }
static void h_fclose(void) { }
#define p_fopen  h_fopen
#define p_fread  h_fread
#define p_fclose h_fclose
#endif
#elif defined(NAV_LUT_PLAT_GX9)
#include "plat_gx9.h"
#else
#include "plat.h"
#endif

#define S5L_MAGIC        0x314C3553u   /* "S5L1" */
#define S5L_VERSION      1u
#define S5L_FLAG_BEEF9   0x01u
#define S5L_FLAG_YCBCR17 0x02u
#define S5L_FLAG_YCBCR33 0x04u
#define S5L_HDR          64u
#define S5L_BEEF         2944u
#define S5L17_TOTAL      22660u
#define S5L33_TOTAL      146756u
#define S5L33_BODY       (S5L33_TOTAL - S5L_HDR)

static u8 s_s5l_body[S5L33_BODY];

static u32 rd32(const u8 *p)
{
    return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) | ((u32)p[3] << 24);
}

/* IEEE 802.3 CRC32 (zlib-compatible), 16-entry nibble table: the card body is up to 143 KiB
 * and a bitwise loop would spend visible time in the menu task. */
static const u32 s_crc_nib[16] = {
    0x00000000u, 0x1DB71064u, 0x3B6E20C8u, 0x26D930ACu,
    0x76DC4190u, 0x6B6B51F4u, 0x4DB26158u, 0x5005713Cu,
    0xEDB88320u, 0xF00F9344u, 0xD6D6A3E8u, 0xCB61B38Cu,
    0x9B64C2B0u, 0x86D3D2D4u, 0xA00AE278u, 0xBDBDF21Cu
};

static u32 crc32_body(const u8 *p, u32 n)
{
    u32 c = 0xFFFFFFFFu, i;
    for (i = 0; i < n; i++) {
        c ^= (u32)p[i];
        c = (c >> 4) ^ s_crc_nib[c & 0x0Fu];
        c = (c >> 4) ^ s_crc_nib[c & 0x0Fu];
    }
    return ~c;
}

static int read_header(const char *path, u8 *h)
{
    int got;
    if (p_fopen(path)) return NAV_S5L_E_OPEN;
    got = p_fread(h, S5L_HDR);
    p_fclose();
    if (got != (int)S5L_HDR) return NAV_S5L_E_READ;
    if (rd32(h) != S5L_MAGIC) return NAV_S5L_E_MAGIC;
    if (rd32(h + 4u) != S5L_VERSION) return NAV_S5L_E_VERSION;
    return NAV_S5L_OK;
}

int nav_s5l_title(const char *path, char *out, unsigned cap)
{
    u8 h[S5L_HDR];
    unsigned i;
    int rc;

    if (!out || cap == 0u) return NAV_S5L_E_ARG;
    out[0] = 0;
    rc = read_header(path, h);
    if (rc) return rc;
    for (i = 0; i < 24u && i + 1u < cap; i++) {
        char c = (char)h[0x10u + i];
        if (!c) break;
        out[i] = c;
    }
    out[i] = 0;
    return NAV_S5L_OK;
}

int nav_s5l_to_9x9x9(const char *path, unsigned char *out)
{
    u8 h[S5L_HDR];
    u32 flags, crc;
    unsigned total, body, n, step, iy, icb, icr, o;
    int got, rc;

    if (!out) return NAV_S5L_E_ARG;
    rc = read_header(path, h);
    if (rc) return rc;
    flags = rd32(h + 8u);
    crc   = rd32(h + 12u);
    if (!(flags & S5L_FLAG_BEEF9)) return NAV_S5L_E_FLAGS;
    if (flags & S5L_FLAG_YCBCR17) {
        total = S5L17_TOTAL; n = 17u; step = 2u;
    } else if (flags & S5L_FLAG_YCBCR33) {
        total = S5L33_TOTAL; n = 33u; step = 4u;
    } else {
        return NAV_S5L_E_FLAGS;
    }
    body = total - S5L_HDR;

    if (p_fopen(path)) return NAV_S5L_E_OPEN;
    got = p_fread(h, S5L_HDR);                 /* re-position after read_header closed */
    if (got != (int)S5L_HDR) { p_fclose(); return NAV_S5L_E_READ; }
    {
        unsigned got_total = 0u;
        while (got_total < body) {
            int k = p_fread(s_s5l_body + got_total, body - got_total);
            if (k <= 0) { p_fclose(); return NAV_S5L_E_READ; }
            got_total += (unsigned)k;
        }
    }
    p_fclose();
    if (crc32_body(s_s5l_body, body) != crc) return NAV_S5L_E_CRC;

    {
        const u8 *tab = s_s5l_body + S5L_BEEF;
        o = 0u;
        for (iy = 0; iy < 9u; iy++) {
            unsigned yi = (iy == 8u) ? (n - 1u) : iy * step;
            for (icb = 0; icb < 9u; icb++) {
                unsigned cbi = (icb == 8u) ? (n - 1u) : icb * step;
                for (icr = 0; icr < 9u; icr++) {
                    unsigned cri = (icr == 8u) ? (n - 1u) : icr * step;
                    u32 e = rd32(tab + (((cri * n) + cbi) * n + yi) * 4u);
                    unsigned c;
                    for (c = 0u; c < 3u; c++) {
                        unsigned v = (e >> (8u * c)) & 0xFFu;
                        unsigned q = (v + 2u) >> 2;
                        out[o++] = (unsigned char)(q > 63u ? 63u : q);
                    }
                }
            }
        }
    }
    return NAV_S5L_OK;
}
