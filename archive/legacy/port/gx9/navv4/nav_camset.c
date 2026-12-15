/* nav_camset.c -- see nav_camset.h.
 *
 * Table from out-dispatch-camset.md (rounds 4-6, 2026-12-09):
 *   - block base/length: 7 default immediates of 0x0401DB86 match GX9U 7/7
 *   - 12 camera rows: 3 callable setters (all medium-high), 1 native (Bracketing),
 *     4 guesses, 4 unlocated.  The only remaining static gap is the working copy
 *     0x0612A410, which has not been scanned for those 4 rows.
 *   - Metering takes the value in r1, Focus/Quality in r0; all need value -> raw
 *     and a read-back check (case bodies do not return a meaningful value).
 * Nothing here is verified: nav_cs_write() refuses every row.
 */
#include "nav_camset.h"
#include "plat_gx9.h"

typedef struct {
    unsigned char page, row;
    unsigned int  off;          /* relative to NAV_CS_BLOCK */
    unsigned int  setter;       /* firmware writer (0 = none located) */
    unsigned char value_reg;    /* 0 = r0, 1 = r1 */
    unsigned char entry_body;   /* 1 = case body (callable, but no return value) */
    unsigned char width;        /* 1 = byte, 2 = halfword */
    unsigned short min, max;
    unsigned char verified;
} nav_cs_field;

static const nav_cs_field FIELDS[] = {
    /* page 2 Exposure, row 1 Metering Mode: 0x04016008, value in r1, strh */
    { 2, 1, 0x070u, 0x04016008u, 1, 0, 2, 0, 2, 0 },
    /* page 3 Focus, row 0 Focus Mode: value in r0; b-chain ends in bx lr */
    { 3, 0, 0x1D0u, 0x040265CCu, 0, 1, 1, 0, 3, 0 },
    /* page 1 Image Quality, row 1 Picture Quality: value in r0; tail-calls bx lr */
    { 1, 1, 0x067u, 0x04026C78u, 0, 1, 1, 0, 6, 0 },
};

#define NF ((int)(sizeof FIELDS / sizeof FIELDS[0]))
static int last;

static const nav_cs_field *find(int page, int row)
{
    int i;
    for (i = 0; i < NF; i++)
        if (FIELDS[i].page == page && FIELDS[i].row == row) return &FIELDS[i];
    return 0;
}

int nav_cs_supported(int page, int row) { return find(page, row) != 0; }

int nav_cs_read(int page, int row, int *idx)
{
    const nav_cs_field *f = find(page, row);
    if (!f || !idx) return last = NAV_CS_ERR_UNSUP;
    *idx = (f->width == 2) ? (int)p_peek16(NAV_CS_BLOCK + f->off)
                           : (int)p_peek8(NAV_CS_BLOCK + f->off);
    return last = NAV_CS_OK;
}

int nav_cs_write(int page, int row, int idx)
{
    const nav_cs_field *f = find(page, row);
    if (!f) return last = NAV_CS_ERR_UNSUP;
    if (!f->verified) return last = NAV_CS_ERR_UNVER;
    if (idx < f->min || idx > f->max) return last = NAV_CS_ERR_RANGE;
    if (nav_cs_read(page, row, &last) == NAV_CS_OK && last == idx) return NAV_CS_OK;
    if (f->width == 2) p_poke16(NAV_CS_BLOCK + f->off, (u16)idx);
    else p_poke8(NAV_CS_BLOCK + f->off, (u8)idx);
    plat_flush((void *)(NAV_CS_BLOCK + f->off), (u32)f->width);
    if (nav_cs_read(page, row, &last) != NAV_CS_OK || last != idx) return last = NAV_CS_ERR_IO;
    return last = NAV_CS_OK;
}

int nav_cs_last_status(void) { return last; }
