/* test_nav_lut_cube.c -- host-side unit test for the .cube -> 9x9x9 converter.
 *
 * Build/run:
 *   clang -O1 -DNAV_LUT_HOST -DNAV_LUT_HOST_FS -I. test_nav_lut_cube.c nav_lut_cube.c -o test_nav_lut_cube
 *   ./test_nav_lut_cube
 *
 * WHAT IS ASSERTED (and what is deliberately not):
 *   - an identity 2^3 cube converts to the exact 9^3 identity table (all 729 nodes, tol 2);
 *   - a constant 0.5 cube returns the neutral (32,32,32) at the in-gamut central nodes;
 *   - the neutral axis of an identity N^3 cube is exact for every N in 2..33 (Y = iy*8 clipped,
 *     Cb = Cr = 32).  This is the streaming-ring test: every B plane must be paired with its
 *     neighbour before it is overwritten.
 *   - the error codes: no size, 1D, size 1/34, short data, bad domain, missing file.
 *
 * The out-of-gamut 9^3 edge nodes are NOT asserted against the identity: the converter clips the
 * input RGB before the cube sample (upstream cube.c behaviour), so an identity cube is not an exact
 * identity there.  That is a property of the upstream algorithm, not of this port.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nav_lut_cube.h"

static char *g_file;
static int g_len, g_pos, g_open;

int host_fopen(const char *p)
{
    if (strcmp(p, "a:\\LUT00.CUB") != 0) return -1;
    g_open = 1;
    g_pos = 0;
    return 0;
}
int host_fread(void *d, unsigned n)
{
    int avail = g_len - g_pos;
    unsigned k;
    if (avail < 0) avail = 0;
    k = (n < (unsigned)avail) ? n : (unsigned)avail;
    memcpy(d, g_file + g_pos, k);
    g_pos += (int)k;
    return (int)k;
}
void host_fclose(void) { g_open = 0; }
int host_fseek(unsigned off) { g_pos = (int)off; return 0; }

static int g_fail;
#define CHECK(cond, what) do { \
    if (cond) printf("  [PASS] %s\n", what); \
    else { printf("  [FAIL] %s (line %d)\n", what, __LINE__); g_fail = 1; } \
} while (0)

static int near(int a, int b, int tol) { int d = a - b; return d >= -tol && d <= tol; }

/* write a cube text file into g_file; identity = r,g,b = r/(n-1),...; constant = 0.5 */
static int make_cube(int n, int identity, int constant)
{
    unsigned total = (unsigned)n * (unsigned)n * (unsigned)n;
    unsigned cap = 128u + total * 40u;
    unsigned pos = 0;
    g_file = (char *)malloc(cap);
    if (!g_file) return -1;
    pos += (unsigned)sprintf(g_file + pos, "LUT_3D_SIZE %d\n", n);
    pos += (unsigned)sprintf(g_file + pos, "DOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n");
    for (unsigned b = 0; b < (unsigned)n; b++)
        for (unsigned g = 0; g < (unsigned)n; g++)
            for (unsigned r = 0; r < (unsigned)n; r++) {
                double rr, gg, bb;
                if (constant) { rr = gg = bb = 0.5; }
                else if (identity) {
                    rr = (double)r / (double)(n - 1);
                    gg = (double)g / (double)(n - 1);
                    bb = (double)b / (double)(n - 1);
                } else { rr = gg = bb = 0.0; }
                pos += (unsigned)sprintf(g_file + pos, "%.6f %.6f %.6f\n", rr, gg, bb);
            }
    g_len = (int)pos;
    g_pos = 0;
    return 0;
}

static int check_identity_2(const unsigned char *t)
{
    for (int i = 0; i < 729; i++) {
        int iy = i / 81, ib = (i / 9) % 9, ir = i % 9;
        int e0 = iy * 8 > 63 ? 63 : iy * 8;
        int e1 = ib * 8 > 63 ? 63 : ib * 8;
        int e2 = ir * 8 > 63 ? 63 : ir * 8;
        if (!near(t[i * 3 + 0], e0, 2) || !near(t[i * 3 + 1], e1, 2) || !near(t[i * 3 + 2], e2, 2)) {
            printf("    identity 2^3 mismatch at %d: got %d,%d,%d want %d,%d,%d\n",
                   i, t[i * 3], t[i * 3 + 1], t[i * 3 + 2], e0, e1, e2);
            return 0;
        }
    }
    return 1;
}

/* neutral axis: ib = ir = 4 (chroma 0); Y = iy*8 clipped; Cb = Cr = 32 */
static int check_neutral_axis(const unsigned char *t, int n, int tol)
{
    for (int iy = 0; iy < 9; iy++) {
        int i = (iy * 9 + 4) * 9 + 4;
        int e0 = iy * 8 > 63 ? 63 : iy * 8;
        if (!near(t[i * 3 + 0], e0, tol) || !near(t[i * 3 + 1], 32, tol) || !near(t[i * 3 + 2], 32, tol)) {
            printf("    neutral axis N=%d iy=%d: got %d,%d,%d want %d,32,32\n",
                   n, iy, t[i * 3], t[i * 3 + 1], t[i * 3 + 2], e0);
            return 0;
        }
    }
    return 1;
}

int main(void)
{
    unsigned char t[NAV_CUBE_TABLE];
    int rc;

    /* 1. identity 2^3: exact 9^3 identity */
    CHECK(make_cube(2, 1, 0) == 0, "built an identity 2^3 cube");
    rc = nav_cube_to_9x9x9("a:\\LUT00.CUB", t);
    CHECK(rc == NAV_CUBE_OK, "identity 2^3 converts");
    CHECK(check_identity_2(t), "identity 2^3 -> exact identity 9^3 (tol 2)");
    free(g_file);

    /* 2. constant 0.5: the in-gamut central 3x3x3 nodes are neutral */
    CHECK(make_cube(12, 0, 1) == 0, "built a constant 12^3 cube");
    rc = nav_cube_to_9x9x9("a:\\LUT00.CUB", t);
    CHECK(rc == NAV_CUBE_OK, "constant 12^3 converts");
    {
        int ok = 1;
        for (int iy = 3; iy <= 5; iy++)
            for (int ib = 3; ib <= 5; ib++)
                for (int ir = 3; ir <= 5; ir++) {
                    int i = (iy * 9 + ib) * 9 + ir;
                    if (!near(t[i * 3 + 0], 32, 1) || !near(t[i * 3 + 1], 32, 1) || !near(t[i * 3 + 2], 32, 1)) ok = 0;
                }
        CHECK(ok, "constant 0.5 -> neutral 32,32,32 at the central 3x3x3 nodes (tol 1)");
    }
    free(g_file);

    /* 3. neutral axis for every N in 2..33: the streaming ring pairs B planes correctly */
    {
        int loop_fail = 0;
        for (int n = 2; n <= 33; n++) {
            if (make_cube(n, 1, 0) != 0) { printf("    N=%d alloc failed\n", n); loop_fail = 1; break; }
            rc = nav_cube_to_9x9x9("a:\\LUT00.CUB", t);
            if (rc != NAV_CUBE_OK) { printf("    N=%d convert rc=%d\n", n, rc); loop_fail = 1; }
            else if (!check_neutral_axis(t, n, 2)) { printf("    N=%d neutral-axis mismatch\n", n); loop_fail = 1; }
            free(g_file);
            if (loop_fail) break;
        }
        CHECK(!loop_fail, "identity N^3 neutral axis exact for every N in 2..33 (tol 2)");
    }

    /* 4. error codes */
    g_file = (char *)"LUT_3D_SIZE 2\n0 0 0\n";
    g_len = (int)strlen(g_file); g_pos = 0;
    CHECK(nav_cube_to_9x9x9("a:\\LUT00.CUB", t) == NAV_CUBE_E_COUNT, "too few data lines -> E_COUNT");

    g_file = (char *)"LUT_1D_SIZE 16\nLUT_3D_SIZE 2\n";
    g_len = (int)strlen(g_file); g_pos = 0;
    CHECK(nav_cube_to_9x9x9("a:\\LUT00.CUB", t) == NAV_CUBE_E_1D, "LUT_1D_SIZE -> E_1D");

    g_file = (char *)"LUT_3D_SIZE 1\n";
    g_len = (int)strlen(g_file); g_pos = 0;
    CHECK(nav_cube_to_9x9x9("a:\\LUT00.CUB", t) == NAV_CUBE_E_SIZE, "LUT_3D_SIZE 1 -> E_SIZE");

    g_file = (char *)"LUT_3D_SIZE 34\n";
    g_len = (int)strlen(g_file); g_pos = 0;
    CHECK(nav_cube_to_9x9x9("a:\\LUT00.CUB", t) == NAV_CUBE_E_SIZE, "LUT_3D_SIZE 34 -> E_SIZE");

    g_file = (char *)"0 0 0\n";
    g_len = (int)strlen(g_file); g_pos = 0;
    CHECK(nav_cube_to_9x9x9("a:\\LUT00.CUB", t) == NAV_CUBE_E_NOSIZE, "data before LUT_3D_SIZE -> E_NOSIZE");

    g_file = (char *)"LUT_3D_SIZE 2\nDOMAIN_MIN 1 0 0\nDOMAIN_MAX 1 1 1\n0 0 0\n";
    g_len = (int)strlen(g_file); g_pos = 0;
    CHECK(nav_cube_to_9x9x9("a:\\LUT00.CUB", t) == NAV_CUBE_E_DOMAIN, "DOMAIN_MAX <= DOMAIN_MIN -> E_DOMAIN");

    g_len = 0; g_pos = 0;
    CHECK(nav_cube_to_9x9x9("a:\\NOPE.CUB", t) == NAV_CUBE_E_OPEN, "missing file -> E_OPEN");

    printf("%s\n", g_fail ? "FAILED" : "ALL PASS");
    return g_fail ? 1 : 0;
}
