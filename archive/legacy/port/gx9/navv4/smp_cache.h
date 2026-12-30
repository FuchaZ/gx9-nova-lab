/* smp_cache.h -- GX9 (Cortex-A7 SMP) code-patch cache maintenance.
 *
 * 0x043269A0 only invalidates the calling core's I-cache.  Every code hook in this payload
 * (the LUT apply entry, the UI recv site) can be executed by another core, so after writing
 * 4 bytes of firmware code we must clean the D-cache line and broadcast the I-cache/branch
 * predictor invalidate to all cores.  The sequence is the one verified on hardware by the
 * DC-GX9 v1.5 community report (issue #1): DCCMVAC per line, then
 * ICIALLUIS + ICIALLU + BPIALLIS + BPIALL.
 *
 * Call it with the address and byte length of the code just written.  The function itself
 * does not return a status.
 */
#ifndef NOVA_SMP_CACHE_H
#define NOVA_SMP_CACHE_H

void gx9_icache_sync_smp(void *addr, unsigned bytes);

#endif
