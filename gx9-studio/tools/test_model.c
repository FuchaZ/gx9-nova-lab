/* Host unit test: MC282 model-string whitelist (DC-GX9 / DC-GX7MK3, exact complete names).
 * Adapted from upstream nova-gx9-v15.3 tools/test_model.c; adds explicit null-pointer case. */
#define GX9_HOST_TEST 1
#include <assert.h>
#include <stdio.h>
#include "../src/gx9_model.h"

#define M(s) gx9_supported_model((const volatile u8 *)(s))

int main(void)
{
    assert(M("DC-GX9") && M("DC-GX7MK3"));
    assert(!M("") && !M("DC-GX9A") && !M("DC-GX7MK3A") && !M("DC-GX85") &&
           !M("DC-GX80") && !M("DC-GX7MK2") && !M("DC-GX7"));
    assert(!M("DC-GX9X") && !M("xDC-GX9") && !M("DC-GX7MK30") && !M("DC-GX7MK3 "));
    assert(!gx9_supported_model(0)); /* null pointer must be rejected, never dereferenced */
    puts("PASS model whitelist (DC-GX9 + DC-GX7MK3, negatives, null)");
    return 0;
}
