/* nav_lut_cube.h -- streaming Adobe/Resolve .cube -> the GX9's 9x9x9 YCbCr table.
 *
 * The output is the exact 2187-byte layout nav_lut_table() returns: 729 nodes x {Y, Cb, Cr},
 * 6 bit per component (63 = full scale, chroma neutral = 32), index (iy*9 + icb)*9 + icr.
 * The conversion is the one upstream NOVA uses (developer/src/cube.c: node geometry in 8-bit
 * YCbCr, trilinear sample of the cube, back to YCbCr, floor(v/4+0.5)).
 *
 * This is the first S5-alignment step: the GX9 can read a card .cube directly instead of
 * requiring an offline cube2novaluts.py bake.  The 9x9x9 hardware section is unchanged; a 33^3
 * source is downsampled to the 9^3 table the camera's IP stage actually holds.
 *
 * Freestanding: no libc, no floating point, no heap.  The streaming work buffer is one static
 * 16,104-byte array (2 B-planes of 33x33 RGB + a 2 KiB read chunk); the caller owns the 2187-byte
 * output table.
 */
#ifndef NAV_LUT_CUBE_H
#define NAV_LUT_CUBE_H

#define NAV_CUBE_TABLE 2187u

enum {
    NAV_CUBE_OK       = 0,
    NAV_CUBE_E_OPEN   = -1,   /* p_fopen failed                                    */
    NAV_CUBE_E_READ   = -2,   /* the first read failed before any data             */
    NAV_CUBE_E_NOSIZE = -3,   /* data before / without LUT_3D_SIZE                 */
    NAV_CUBE_E_SIZE   = -4,   /* LUT_3D_SIZE outside 2..33                         */
    NAV_CUBE_E_1D     = -5,   /* LUT_1D_SIZE present (1D / shaper LUTs unsupported) */
    NAV_CUBE_E_COUNT  = -6,   /* number of data lines != N^3                       */
    NAV_CUBE_E_DOMAIN = -7,   /* DOMAIN_MAX <= DOMAIN_MIN on some channel          */
    NAV_CUBE_E_ARG    = -8    /* null output                                       */
};

/* Convert the .cube at `path` into `out` (NAV_CUBE_TABLE bytes).  Returns NAV_CUBE_OK or a
 * NAV_CUBE_E_* code; `out` is only valid on NAV_CUBE_OK.  Not reentrant (one static work buffer,
 * one open stream) -- call it from the menu/install task, never from a display hook. */
int nav_cube_to_9x9x9(const char *path, unsigned char *out);

#endif /* NAV_LUT_CUBE_H */
