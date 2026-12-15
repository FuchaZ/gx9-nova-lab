#pragma once
#include "../sdk/gx9.h"

/* DC-GX9 1.5, postboot1. Work only on the live Thumb code, never the OSD.
 * Pitch 0x048a4fd4 draws the two E6 backgrounds, then EC ticks and 6/7
 * moving markers. Keep its coordinate setup, skip only the two rectangle
 * calls for each orientation. Roll 0x048a535c draws a centered E6 glyph
 * and its companion before the EC ticks. Bypass those two blocks only.
 * Every change is one aligned halfword; a branch over a BL leaves its
 * lower halfword unreachable. No changes to shared drawing primitives. */
#define GX9_LEVEL_START 0x048a4fd4u
#define GX9_LEVEL_END   0x048a58d2u
#define GX9_LEVEL_SIGNATURE 0x5ee91756u

typedef struct { u16 offset, original, branch; } gx9_level_site_t;
#define LEVEL_SKIP(site, original, dst) \
    { ((site)-GX9_LEVEL_START)/2u, (original), 0xe000u | (((dst)-(site)-4u)/2u) }
static const gx9_level_site_t level_sites[] = {
    LEVEL_SKIP(0x048a5120, 0xf02a, 0x048a5124),
    LEVEL_SKIP(0x048a513c, 0xf02a, 0x048a5140),
    LEVEL_SKIP(0x048a51c2, 0xf02a, 0x048a51c6),
    LEVEL_SKIP(0x048a51e0, 0xf02a, 0x048a51e4),
    LEVEL_SKIP(0x048a558a, 0x9803, 0x048a55e0),
    LEVEL_SKIP(0x048a562e, 0x9802, 0x048a5696),
};
#undef LEVEL_SKIP
#define LEVEL_COUNT (sizeof level_sites / sizeof level_sites[0])

/* Check all 1151 halfwords, including BL tails, literals and branch targets.
 * Accept a previous install across warm wake. Reject any unknown instruction. */
static int gx9_level_apply(volatile u16 *code, int hide)
{
    u32 sig=2166136261u, k=0;
    for (u32 i=0; i<(GX9_LEVEL_END-GX9_LEVEL_START)/2u; ++i) {
        u16 word=code[i];
        if (k<LEVEL_COUNT && i==level_sites[k].offset) {
            const gx9_level_site_t *s=&level_sites[k++];
            if (word!=s->original && word!=s->branch) return -1;
            word=s->original;
        }
        sig=(sig ^ word)*16777619u;
    }
    if (k!=LEVEL_COUNT || sig!=GX9_LEVEL_SIGNATURE) return -1;
    int changed=0;
    for (k=0;k<LEVEL_COUNT;k++) {
        const gx9_level_site_t *s=&level_sites[k];
        u16 wanted=hide ? s->branch : s->original;
        if (code[s->offset]!=wanted) {
            code[s->offset]=wanted;
            changed++;
        }
    }
    return changed;
}
