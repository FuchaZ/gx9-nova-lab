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

/* 2026-12-15 (self-relocation): the 33^3 reader no longer keeps a 146,692 B static body
 * buffer (BSS must fit the runtime-safe VMA).  It streams: one (cri,cbi) row is n u32
 * (at most 33*4 = 132 B), CRC runs in a 256 B block pass, then the 81 grid rows are read
 * on a second pass.  The 17^3 path takes the same two passes (22,596 B body). */
static u8 s_s5l_row[33u * 4u];
static u8 s_s5l_blk[256u];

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

static u32 crc32_update(u32 c, const u8 *p, u32 n)
{
    u32 i;
    for (i = 0; i < n; i++) {
        c ^= (u32)p[i];
        c = (c >> 4) ^ s_crc_nib[c & 0x0Fu];
        c = (c >> 4) ^ s_crc_nib[c & 0x0Fu];
    }
    return c;
}

static u32 crc32_body(const u8 *p, u32 n)
{
    return ~crc32_update(0xFFFFFFFFu, p, n);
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
    u32 flags, crc, c;
    unsigned total, body, n, step, iy, icb, icr, cri, cbi;
    unsigned rowbytes;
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
    rowbytes = n * 4u;

    /* pass 1: CRC over the whole body (header + 0xBEEF block + table), in blocks */
    if (p_fopen(path)) return NAV_S5L_E_OPEN;
    if (p_fread(h, S5L_HDR) != (int)S5L_HDR) { p_fclose(); return NAV_S5L_E_READ; }
    {
        unsigned left = body;
        c = 0xFFFFFFFFu;
        while (left) {
            unsigned want = left < (unsigned)sizeof s_s5l_blk ? left : (unsigned)sizeof s_s5l_blk;
            got = p_fread(s_s5l_blk, want);
            if (got <= 0) { p_fclose(); return NAV_S5L_E_READ; }
            c = crc32_update(c, s_s5l_blk, (u32)got);
            left -= (unsigned)got;
        }
        if (~c != crc) { p_fclose(); return NAV_S5L_E_CRC; }
    }
    p_fclose();

    /* pass 2: stream the Direct-YCbCr table row by row.  Row (cri,cbi) holds n u32 at
     * table offset ((cri*n)+cbi)*n*4; the table starts after the header + 0xBEEF block.
     * Only the 9 grid indices per axis are extracted (0,step,...,8*step,n-1); the other
     * rows are read and dropped.  n is 17 (step 2) or 33 (step 4): shift, never divide. */
    if (p_fopen(path)) return NAV_S5L_E_OPEN;
    {
        unsigned skip = S5L_HDR + S5L_BEEF;
        while (skip) {
            unsigned want = skip < (unsigned)sizeof s_s5l_blk ? skip : (unsigned)sizeof s_s5l_blk;
            got = p_fread(s_s5l_blk, want);
            if (got <= 0) { p_fclose(); return NAV_S5L_E_READ; }
            skip -= (unsigned)got;
        }
    }
    {
        unsigned sh = (n == 17u) ? 1u : 2u;
        unsigned mask = (1u << sh) - 1u;
        for (cri = 0; cri < n; cri++) {
            unsigned icr_n = (cri == n - 1u) ? 8u
                           : (((cri & mask) == 0u && (cri >> sh) < 8u) ? (cri >> sh) : 0xFFu);
            for (cbi = 0; cbi < n; cbi++) {
                unsigned icb_n = (cbi == n - 1u) ? 8u
                               : (((cbi & mask) == 0u && (cbi >> sh) < 8u) ? (cbi >> sh) : 0xFFu);
                unsigned done = 0u;
                while (done < rowbytes) {
                    got = p_fread(s_s5l_row + done, rowbytes - done);
                    if (got <= 0) { p_fclose(); return NAV_S5L_E_READ; }
                    done += (unsigned)got;
                }
                if (icr_n == 0xFFu || icb_n == 0xFFu) continue;
                for (iy = 0; iy < 9u; iy++) {
                    unsigned yi = (iy == 8u) ? (n - 1u) : iy * step;
                    u32 e = rd32(s_s5l_row + yi * 4u);
                    u32 o = ((iy * 9u + icb_n) * 9u + icr_n) * 3u;
                    unsigned cc;
                    for (cc = 0u; cc < 3u; cc++) {
                        unsigned v = (e >> (8u * cc)) & 0xFFu;
                        unsigned q = (v + 2u) >> 2;
                        out[o + cc] = (unsigned char)(q > 63u ? 63u : q);
                    }
                }
            }
        }
    }
    p_fclose();
    return NAV_S5L_OK;
}
