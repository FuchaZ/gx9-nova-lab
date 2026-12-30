/* nav_lut_cube.c -- streaming Adobe/Resolve .cube -> 9x9x9 YCbCr table.
 *
 * Derived from upstream NOVA's developer/src/cube.c (MIT + Commons Clause; see NOTICE).
 * The node geometry, the trilinear evaluation and the 6-bit quantisation are the upstream ones;
 * this port removes the V-Log lift, the directory listing and the title plumbing, caps the grid at
 * 33^3 (the GX9 payload's static work budget) and uses the payload's p_fopen/p_fread stream.
 *
 * WHY 33^3 AND NOT 65^3: the work buffer is two B-planes of N*N*3 i16 values.  N=33 needs
 * 13,068 B + 3,036 B = 16,104 B, which fits the payload's 608 KiB hole with room to spare;
 * N=65 would need 53,736 B and buys nothing on a 9^3 hardware section.
 *
 * NOT REENTRANT: one static work buffer and the platform's single stream.  Call it from the
 * menu/install task, never from a display hook.
 */
#include "nav_lut_cube.h"
#ifdef NAV_CUBE_DEBUG
#include <stdio.h>
#endif

#if defined(NAV_LUT_HOST)
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef short i16;
typedef long long s64;
typedef unsigned long long u64;
#if defined(NAV_LUT_HOST_FS)
extern int host_fopen(const char *p);
extern int host_fread(void *d, unsigned n);
extern void host_fclose(void);
extern int host_fseek(unsigned off);
#define p_fopen  host_fopen
#define p_fread  host_fread
#define p_fclose host_fclose
#define p_fseek  host_fseek
#else
static int h_fopen(const char *p) { (void)p; return -1; }
static int h_fread(void *d, unsigned n) { (void)d; (void)n; return -1; }
static void h_fclose(void) { }
static int h_fseek(unsigned off) { (void)off; return -1; }
#define p_fopen  h_fopen
#define p_fread  h_fread
#define p_fclose h_fclose
#define p_fseek  h_fseek
#endif
#elif defined(NAV_LUT_PLAT_GX9)
#include "plat_gx9.h"
typedef long long s64;
typedef unsigned long long u64;
#else
#include "plat.h"
typedef long long s64;
typedef unsigned long long u64;
#endif

#define CUBE_LINE_MAX 256
#define CUBE_CHUNK    2048
#define CUBE_MAX_N    33
#define CUBE_NODES    729
#define CUBE_WORK_SIZE (CUBE_LINE_MAX + CUBE_CHUNK + 732 + 2 * CUBE_MAX_N * CUBE_MAX_N * 3 * 2)

/* 16,104 B, 4-byte aligned: the planes must be i16-aligned (the layout sums to 3,036 B before them). */
static u32 s_cube_work[(CUBE_WORK_SIZE + 3u) / 4u];

/* ---------------- small helpers (no libc) ---------------- */
static u32 udiv64_32(u64 n, u32 d)               /* floor(n/d), quotient must fit 32 bits */
{
    u64 r = 0;
    u32 q = 0;
    for (int i = 63; i >= 0; i--) {
        r = (r << 1) | ((n >> i) & 1);
        if (r >= d) { r -= d; if (i < 32) q |= 1u << i; }
    }
    return q;
}
static int upc(int c) { return (c >= 'a' && c <= 'z') ? c - 32 : c; }
static int is_sp(int c) { return c == ' ' || c == '\t' || c == '\r' || c == '\f' || c == '\v'; }
static int kw_is(const char *s, const char *kw)  /* case-insensitive keyword + space/end */
{
    while (*kw) { if (upc((u8)*s) != *kw) return 0; s++; kw++; }
    return *s == 0 || is_sp((u8)*s);
}

/* decimal number -> value * 2^q, saturated to +-2^31 (upstream cube.c: parse_num) */
static int parse_num(const char **pp, int q, int *ok)
{
    static const u32 p10[10] = { 1, 10, 100, 1000, 10000, 100000, 1000000, 10000000, 100000000, 1000000000 };
    const char *p = *pp;
    int neg = 0, exp10 = 0, nd = 0, sig = 0;
    u32 mant = 0;
    while (is_sp((u8)*p)) p++;
    if (*p == '+' || *p == '-') neg = *p++ == '-';
    while (*p >= '0' && *p <= '9') {
        nd++;
        if (sig < 9) { if (mant || *p != '0') { mant = mant * 10 + (u32)(*p - '0'); sig++; } }
        else exp10++;
        p++;
    }
    if (*p == '.') {
        p++;
        while (*p >= '0' && *p <= '9') {
            nd++;
            if (sig < 9) { if (mant || *p != '0') { mant = mant * 10 + (u32)(*p - '0'); sig++; } exp10--; }
            p++;
        }
    }
    *ok = nd > 0;
    if (nd && (*p == 'e' || *p == 'E')) {
        const char *s = p + 1;
        int en = 0, e = 0, ed = 0;
        if (*s == '+' || *s == '-') en = *s++ == '-';
        while (*s >= '0' && *s <= '9') { if (e < 1000) e = e * 10 + (*s - '0'); ed++; s++; }
        if (ed) { exp10 += en ? -e : e; p = s; }
    }
    while (*p && !is_sp((u8)*p)) p++;              /* rest of a malformed token */
    *pp = p;
    {
        u32 lim = 0x7fffffffu >> q, ip, v;
        if (!mant) return 0;
        if (exp10 >= 0) {
            while (exp10-- > 0) { if (mant > lim / 10) { mant = lim + 1; break; } mant *= 10; }
            v = mant > lim ? 0x7fffffffu : mant << q;
        } else {
            int k = -exp10;
            while (k > 9 && mant) { mant /= 10; k--; }
            if (!mant) return 0;
            {
                u32 d = p10[k], r, f = 0;
                /* No __aeabi_uidiv in the freestanding payload: the same shift-subtract divider
                 * node_pos() uses.  d is a power of ten from p10[], never 0. */
                ip = udiv64_32((u64)mant, d);
                r = mant - ip * d;
                if (ip > lim) v = 0x7fffffffu;
                else {
                    for (int i = 0; i <= q; i++) { r <<= 1; f <<= 1; if (r >= d) { r -= d; f |= 1; } }
                    f = (f + 1) >> 1;
                    v = (ip << q) + f;
                    if (v > 0x7fffffffu) v = 0x7fffffffu;
                }
            }
        }
        return neg ? -(int)v : (int)v;
    }
}

/* ---------------- node geometry (upstream cube.c) ---------------- */
typedef struct {
    int n;                                         /* LUT_3D_SIZE */
    int dmin[3], dmax[3];                          /* domain, Q16 */
    u32 den[3];                                    /* 255*(dmax-dmin) in Q16 */
} geo;

static void node_rgb(int i, int rgb[3])
{
    int icr = i % 9, icb = (i / 9) % 9, iy = i / 81;
    int y = iy * 32 > 255 ? 255 : iy * 32;
    int cb = (icb * 32 > 255 ? 255 : icb * 32) - 128;
    int cr = (icr * 32 > 255 ? 255 : icr * 32) - 128;
    int yq = y << 16, cbq = cb << 16, crq = cr << 16;
    rgb[0] = yq + (int)(((s64)crq * 91881) >> 16);                                  /* 1.402 */
    rgb[1] = yq - (int)(((s64)cbq * 22553) >> 16) - (int)(((s64)crq * 46802) >> 16); /* 0.344136, 0.714136 */
    rgb[2] = yq + (int)(((s64)cbq * 116130) >> 16);                                 /* 1.772 */
}
static u32 node_pos(const geo *g, int c, int ch)
{
    s64 num = (s64)c - (s64)g->dmin[ch] * 255;     /* (c/255 - dmin) scaled by 255 (Q16) */
    if (num <= 0) return 0;
    if ((u64)num >= g->den[ch]) return (u32)(g->n - 1) << 16;
    return udiv64_32(((u64)num * (u32)(g->n - 1)) << 16, g->den[ch]);
}
static int clip255(int v) { return v < 0 ? 0 : v > (255 << 16) ? 255 << 16 : v; }
static void node_cell(const geo *g, const int rgbc[3], int i0[3], u32 f[3])
{
    for (int c = 0; c < 3; c++) {
        u32 p = node_pos(g, rgbc[c], c);
        int k = (int)(p >> 16);
        if (k > g->n - 2) k = g->n - 2;
        i0[c] = k;
        f[c] = p - ((u32)k << 16);                 /* 0..65536 */
    }
}
static int lerp(int a, int b, u32 f) { return a + (int)(((s64)(b - a) * (s64)f) >> 16); }

static void node_eval(const geo *g, int i, const i16 *lo, const i16 *hi, int clip, u8 *out)
{
    int rgb[3], rgbc[3], i0[3], o[3];
    u32 f[3];
    int n = g->n;
    node_rgb(i, rgb);
    for (int c = 0; c < 3; c++) rgbc[c] = clip255(rgb[c]);
    node_cell(g, rgbc, i0, f);
#ifdef NAV_CUBE_DEBUG
    if (i == 121) printf("node121: n=%d rgb=%d,%d,%d rgbc=%d,%d,%d i0=%d,%d,%d f=%u,%u,%u\\n", n, rgb[0], rgb[1], rgb[2], rgbc[0], rgbc[1], rgbc[2], i0[0], i0[1], i0[2], f[0], f[1], f[2]);
#endif
    {
        int e00 = (i0[1] * n + i0[0]) * 3, e01 = e00 + 3, e10 = e00 + n * 3, e11 = e10 + 3;  /* (g,r) corners */
        for (int c = 0; c < 3; c++) {
            int c00 = lerp(lo[e00 + c], lo[e01 + c], f[0]);
            int c01 = lerp(lo[e10 + c], lo[e11 + c], f[0]);
            int c10 = lerp(hi[e00 + c], hi[e01 + c], f[0]);
            int c11 = lerp(hi[e10 + c], hi[e11 + c], f[0]);
            int v = lerp(lerp(c00, c01, f[1]), lerp(c10, c11, f[1]), f[2]);   /* Q14, 0..1 nominal */
            int v8 = v * 1020;                                                 /* *255, Q14 -> Q16 */
            /* clip=0 is the upstream default ("delta"): an identity cube must return the input
             * even at out-of-gamut nodes, where rgb was clipped to rgbc before the sample. */
            o[c] = clip ? v8 : rgb[c] + (v8 - rgbc[c]);
        }
#ifdef NAV_CUBE_DEBUG
        if (i == 121) printf("node121 o=%d,%d,%d\\n", o[0], o[1], o[2]);
#endif
    }
    {
        int y  = (int)(((s64)o[0] * 19595 + (s64)o[1] * 38470 + (s64)o[2] * 7471) >> 16);
        int cb = (128 << 16) + (int)(((s64)(o[2] - y) * 36984) >> 16);         /* 1/1.772 */
        int cr = (128 << 16) + (int)(((s64)(o[0] - y) * 46745) >> 16);         /* 1/1.402 */
        int t[3] = { y, cb, cr };
        for (int c = 0; c < 3; c++) {
            int v = (t[c] + (2 << 16)) >> 18;
            out[c] = (u8)(v < 0 ? 0 : v > 63 ? 63 : v);
        }
    }
}

/* ---------------- streaming parser (upstream cube.c, no lift/list) ---------------- */
int nav_cube_to_9x9x9(const char *path, unsigned char *table)
{
    u8 *w = (u8 *)s_cube_work;
    char *line = (char *)w;
    u8 *chunk = w + CUBE_LINE_MAX;
    u8 *b0 = chunk + CUBE_CHUNK;
    i16 *planes = (i16 *)(void *)(b0 + 732);
    geo g;
    int ll = 0, rc = NAV_CUBE_OK, ri = 0, gi = 0, bi = 0, started = 0, ok;
    u32 count = 0, total = 0, plane_vals = 0;

    if (!table) return NAV_CUBE_E_ARG;
    g.n = 0;
    for (int c = 0; c < 3; c++) { g.dmin[c] = 0; g.dmax[c] = 1 << 16; }
    if (p_fopen(path)) return NAV_CUBE_E_OPEN;

    for (int eof = 0; !eof && rc == NAV_CUBE_OK; ) {
        int got = p_fread(chunk, CUBE_CHUNK);
        if (got < 0) {                                   /* error / overrun at EOF */
            if (count > 0u) { eof = 1; chunk[0] = '\n'; got = 1; }
            else { p_fclose(); return NAV_CUBE_E_READ; }
        }
        if (got == 0) { eof = 1; chunk[0] = '\n'; got = 1; }   /* flush a last line without newline */
        for (int k = 0; k < got && rc == NAV_CUBE_OK; k++) {
            int ch = chunk[k];
            if (ch != '\n' && ch != '\r') { if (ll < CUBE_LINE_MAX - 1) line[ll++] = (char)ch; continue; }
            line[ll] = 0;
            ll = 0;
            {
                const char *s = line;
                while (is_sp((u8)*s)) s++;
                if (!*s || *s == '#') continue;
                if ((*s >= '0' && *s <= '9') || *s == '-' || *s == '+' || *s == '.') {
                    int v[3];
                    for (int c = 0; c < 3; c++) { v[c] = parse_num(&s, 14, &ok); if (!ok) break; }
                    if (!ok) continue;                         /* cube2gx3.py skips unparsable lines */
                    if (!started) {
                        if (!g.n) { rc = NAV_CUBE_E_NOSIZE; break; }
                        for (int c = 0; c < 3; c++) {
                            if (g.dmax[c] <= g.dmin[c]) rc = NAV_CUBE_E_DOMAIN;
                            g.den[c] = (u32)(g.dmax[c] - g.dmin[c]) * 255u;
                        }
                        if (rc) break;
                        for (int i = 0; i < CUBE_NODES; i++) {
                            int rgb[3], rgbc[3], i0[3];
                            u32 f[3];
                            node_rgb(i, rgb);
                            for (int c = 0; c < 3; c++) rgbc[c] = clip255(rgb[c]);
                            node_cell(&g, rgbc, i0, f);
                            b0[i] = (u8)i0[2];
                        }
                        plane_vals = (u32)g.n * (u32)g.n * 3u;
                        total = (u32)g.n * (u32)g.n * (u32)g.n;
                        started = 1;
                    }
                    if (count >= total) { rc = NAV_CUBE_E_COUNT; break; }
                    {
                        i16 *pl = planes + (bi & 1) * plane_vals + ((u32)gi * (u32)g.n + (u32)ri) * 3u;
                        for (int c = 0; c < 3; c++)
                            pl[c] = (i16)(v[c] > 32767 ? 32767 : v[c] < -32768 ? -32768 : v[c]);
                    }
                    count++;
                    if (++ri == g.n) {
                        ri = 0;
                        if (++gi == g.n) {
                            gi = 0;
                            if (bi >= 1) {                 /* planes bi-1 and bi complete */
                                const i16 *lo = planes + ((bi - 1) & 1) * plane_vals;
                                const i16 *hi = planes + (bi & 1) * plane_vals;
                                for (int i = 0; i < CUBE_NODES; i++)
                                    if (b0[i] == bi - 1) node_eval(&g, i, lo, hi, 0, table + i * 3);
                            }
                            bi++;
                        }
                    }
                    continue;
                }
                if (started) continue;                     /* keywords after the data: ignore */
                if (kw_is(s, "LUT_3D_SIZE")) {
                    s += 11;
                    {
                        int n = parse_num(&s, 0, &ok);
                        if (!ok || n < 2 || n > CUBE_MAX_N) rc = NAV_CUBE_E_SIZE;
                        else g.n = n;
                    }
                } else if (kw_is(s, "LUT_1D_SIZE")) {
                    rc = NAV_CUBE_E_1D;
                } else if (kw_is(s, "DOMAIN_MIN") || kw_is(s, "DOMAIN_MAX")) {
                    int *d = (s[8] == 'I' || s[8] == 'i') ? g.dmin : g.dmax;
                    int t[3];
                    s += 10;
                    for (int c = 0; c < 3; c++) { t[c] = parse_num(&s, 16, &ok); if (!ok) break; }
                    if (ok) for (int c = 0; c < 3; c++) d[c] = t[c];
                } else if (kw_is(s, "LUT_3D_INPUT_RANGE")) {
                    int lo, hi;
                    s += 18;
                    lo = parse_num(&s, 16, &ok);
                    hi = ok ? parse_num(&s, 16, &ok) : 0;
                    if (ok) for (int c = 0; c < 3; c++) { g.dmin[c] = lo; g.dmax[c] = hi; }
                }
                /* TITLE and anything else: ignored */
            }
        }
    }
    p_fclose();
    if (rc == NAV_CUBE_OK && (!started || count != total)) rc = started ? NAV_CUBE_E_COUNT : NAV_CUBE_E_NOSIZE;
    return rc;
}
