/* nav_lut_s5l.h -- S5L1 container reader for the GX9 9x9x9 YCbCr table.
 *
 * The S5L1 layout (Little endian):
 *   0x000  64 B header : magic "S5L1", version 1, flags (bit0 BEEF9, bit1 YCBCR17, bit2 YCBCR33),
 *                        CRC32 of the body, title[24], reserved[23] + photo_style at +0x3F
 *   0x040  2,944 B     : 0xBEEF 9^3 RGB block (not used by GX9)
 *   0xBC0  19,652 B    : Direct-YCbCr 17^3  table  (Y | Cb<<8 | Cr<<16)
 *          or 143,748 B: Direct-YCbCr 33^3 table
 *
 * GX9's hardware table is 9^3 at Y/Cb/Cr = 0,32,64,...,224,255.  Those points are a subset
 * of the S5L grid (17^3 at 0,16,...,255; 33^3 at 0,8,...,255), so this reader takes the 729
 * entries directly (no interpolation) and quantises the 8-bit values to the 6-bit table.
 */
#ifndef NAV_LUT_S5L_H
#define NAV_LUT_S5L_H

#define NAV_S5L_TABLE 2187u

enum {
    NAV_S5L_OK        = 0,
    NAV_S5L_E_OPEN    = -1,
    NAV_S5L_E_READ    = -2,
    NAV_S5L_E_MAGIC   = -3,
    NAV_S5L_E_VERSION = -4,
    NAV_S5L_E_FLAGS   = -5,
    NAV_S5L_E_CRC     = -6,
    NAV_S5L_E_ARG     = -7
};

/* Parse the S5L at `path` into the 9^3 YCbCr table (NAV_S5L_TABLE bytes, index
 * (iy*9+icb)*9+icr).  Returns NAV_S5L_OK or a NAV_S5L_E_* code.  Not reentrant: one static
 * body buffer (the largest S5L is ~143 KiB). */
int nav_s5l_to_9x9x9(const char *path, unsigned char *out);

/* Copy the S5L title (header +0x10, up to 23 bytes) into `out` (NUL terminated, cap bytes).
 * Returns NAV_S5L_OK when the header is a valid S5L1; an empty title is not an error. */
int nav_s5l_title(const char *path, char *out, unsigned cap);

#endif /* NAV_LUT_S5L_H */
