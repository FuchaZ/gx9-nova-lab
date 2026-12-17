#pragma once
#include "../sdk/gx9.h"

/* Supported regional MC282 model strings at GX9_MODEL_STR (NUL-terminated).
 * DC-GX9 and DC-GX7MK3 (Japan) are the same MC282 board on the same v1.5
 * firmware. Match complete names only -- never accept prefixes or other GX models. */
static inline int gx9_supported_model(const volatile u8 *m)
{
    if (!m) return 0;
    if (m[0] != 'D' || m[1] != 'C' || m[2] != '-' ||
        m[3] != 'G' || m[4] != 'X') return 0;
    if (m[5] == '9') return m[6] == '\0';
    return m[5] == '7' && m[6] == 'M' && m[7] == 'K' &&
           m[8] == '3' && m[9] == '\0';
}
