/* canary.c -- O18 canary probe: install the tail stub and read its record back.
 *
 * Read canary.h for the question, the meaning of cnryc/cnryg/cnryst, and the safety rules.
 * The stub itself is canary_stub.S; this file only verifies, seeds, copies and read-backs,
 * following keyhook.c's install shape so both are audited the same way.
 */
#include "canary.h"
#include "smp_cache.h"

#define CN_SITE        0x041B5C12u   /* bl 0x041B58A6 (key_scan), the only call site        */
#define CN_SITE_W0     0xFE48F7FFu   /* ff f7 48 fe                                          */
#define CN_SITE_W1     0x225449BBu   /* bb 49 54 22                                          */
#define CN_SITE_W2     0xF1013150u   /* 50 31 01 f1                                          */
#define CN_STUB        0x04758040u   /* the stub slot: FF tail, 0x80 B before the record     */
#define CN_REC         0x047580C0u   /* the record canary_stub.S writes                      */
#define CN_MAGIC       0x59524E43u   /* "CNRY" little endian                                 */
#define CN_STUB_MAX    0x80u         /* 0x04758040..0x047580C0                               */
#define CN_CAN0        0x00A13000u   /* GXLD header word                                     */
#define CN_CAN1        0x00A13008u   /* entry() first word                                   */
#define CN_CAN2        0x00A20000u   /* .text middle                                         */
#define CN_CAN3        0x00A40000u   /* .text tail                                           */

extern const u8 canary_blob[], canary_blob_end[];

/* ---- read/write helpers: the site is halfword aligned, so every access is built from aligned
 * halfwords, exactly as keyhook.c does (no unaligned LDR/STR is ever issued). */
static u32 cn_peek32(u32 addr)
{
    if ((addr & 3u) == 0u) return p_peek32(addr);
    return (u32)p_peek16(addr) | ((u32)p_peek16(addr + 2u) << 16);
}

static u32 cn_poke32(u32 addr, u32 word)
{
    u32 i;
    for (i = 0; i < 2u; i++) {
        u32 irq = irq_lock();
        if ((addr & 3u) == 0u) {
            p_poke32(addr, word);
        } else {
            p_poke16(addr, (u16)word);
            p_poke16(addr + 2u, (u16)(word >> 16));
        }
        gx9_icache_sync_smp((void *)addr, 4u);
        irq_restore(irq);
        if (cn_peek32(addr) == word) return 1u;
    }
    return 0u;
}

/* ---- Thumb-2 BL encode/decode (same arithmetic as keyhook.c's kh_bl_encode) ---- */
static int cn_bl_encode(u32 site, u32 target, u32 *word)
{
    int off = (int)(target - (site + 4u));
    u32 s, i1, i2, j1, j2, imm10, imm11, h1, h2;
    if (off < -16777216 || off > 16777214) return 0;
    s = (u32)((off >> 24) & 1);
    i1 = (u32)((off >> 23) & 1);
    i2 = (u32)((off >> 22) & 1);
    imm10 = (u32)((off >> 12) & 0x3FFu);
    imm11 = (u32)((off >> 1) & 0x7FFu);
    j1 = (~(i1 ^ s)) & 1u;
    j2 = (~(i2 ^ s)) & 1u;
    h1 = 0xF000u | (s << 10) | imm10;
    h2 = 0xD000u | (j1 << 13) | (j2 << 11) | imm11;
    *word = h1 | (h2 << 16);
    return 1;
}

static u32 cn_bl_decode(u32 site, u32 word)
{
    u32 h1 = word & 0xFFFFu, h2 = word >> 16;
    u32 s, i1, i2, imm;
    if ((h1 & 0xF800u) != 0xF000u || (h2 & 0xD000u) != 0xD000u) return 0u;
    s = (h1 >> 10) & 1u;
    i1 = ~(((h2 >> 13) & 1u) ^ s) & 1u;
    i2 = ~(((h2 >> 11) & 1u) ^ s) & 1u;
    imm = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3FFu) << 12) | ((h2 & 0x7FFu) << 1);
    if (s) imm |= 0xFE000000u;
    return site + 4u + imm;
}

static u32 cn_stub_len(void)
{
    return (u32)(canary_blob_end - canary_blob);
}

/* blob word i (the blob is .balign 4 in canary_blob.S) */
static u32 cn_blob_word(u32 i)
{
    const u8 *p = canary_blob + i;
    return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) | ((u32)p[3] << 24);
}

/* the slot must be untouched FF, the same blob a previous flight left behind, or -- when the
 * site already BLs to this slot -- a previous diagnostic stub (KHSTUB16 also lives at 0x04758040
 * with the same BL target, so switching cards must be able to refresh it).  Only the first two
 * cases are accepted when the site is still stock. */
static u32 cn_slot_ok(u32 site_is_ours)
{
    u32 i, n = cn_stub_len();
    if (n == 0u || n > CN_STUB_MAX || (n & 3u) != 0u) return 0u;
    if (cn_peek32(CN_STUB) == 0xFFFFFFFFu) return 1u;
    if (site_is_ours) return 1u;                /* the site already targets this slot: ours to refresh */
    for (i = 0; i < n; i += 4u) {
        if (cn_peek32(CN_STUB + i) != cn_blob_word(i)) return 0u;
    }
    return 1u;
}

u32 canary_patch(void)
{
    u32 bl;
    if (!cn_bl_encode(CN_SITE, CN_STUB, &bl)) return 0u;
    return bl;
}

u32 canary_arm(void)
{
    u32 bl, i, n = cn_stub_len();
    u32 cur;

    if (n == 0u || n > CN_STUB_MAX || (n & 3u) != 0u) return CN_WHY_SLOT;
    if (!cn_bl_encode(CN_SITE, CN_STUB, &bl)) return CN_WHY_ENC;
    if (cn_bl_decode(CN_SITE, bl) != CN_STUB) return CN_WHY_ENC;

    /* the site is the analysed call, or already our own BL from this flight */
    cur = cn_peek32(CN_SITE);
    if (cur != bl) {
        if (cur != CN_SITE_W0 || cn_peek32(CN_SITE + 4u) != CN_SITE_W1
            || cn_peek32(CN_SITE + 8u) != CN_SITE_W2) return CN_WHY_SITE;
    }
    if (!cn_slot_ok((cur == bl) ? 1u : 0u)) return CN_WHY_SLOT;

    /* seed the record with the region as it is NOW (Wi-Fi still down) */
    p_poke32(CN_REC + 0x00u, CN_MAGIC);
    p_poke32(CN_REC + 0x04u, 0u);
    p_poke32(CN_REC + 0x08u, p_peek32(CN_CAN0));
    p_poke32(CN_REC + 0x0Cu, p_peek32(CN_CAN1));
    p_poke32(CN_REC + 0x10u, p_peek32(CN_CAN2));
    p_poke32(CN_REC + 0x14u, p_peek32(CN_CAN3));
    p_poke32(CN_REC + 0x18u, 0u);
    p_poke32(CN_REC + 0x1Cu, 0u);
    p_poke32(CN_REC + 0x20u, 0u);
    p_poke32(CN_REC + 0x24u, 0u);
    p_poke32(CN_REC + 0x30u, 0u);
    p_poke32(CN_REC + 0x34u, 0u);

    /* copy the stub, flush, read the whole thing back */
    {
        u32 irq = irq_lock();
        for (i = 0; i < n; i += 4u) p_poke32(CN_STUB + i, cn_blob_word(i));
        gx9_icache_sync_smp((void *)CN_STUB, n);
        irq_restore(irq);
    }
    for (i = 0; i < n; i += 4u) {
        if (cn_peek32(CN_STUB + i) != cn_blob_word(i)) return CN_WHY_WRITE;
    }

    /* patch the call site last; on failure put the original BL back (one atomic store) */
    if (!cn_poke32(CN_SITE, bl)) {
        (void)cn_poke32(CN_SITE, CN_SITE_W0);
        return CN_WHY_WRITE;
    }
    return CN_OK;
}

void canary_release(void)
{
    u32 bl;
    if (!cn_bl_encode(CN_SITE, CN_STUB, &bl)) return;
    if (cn_peek32(CN_SITE) == bl) (void)cn_poke32(CN_SITE, CN_SITE_W0);
}

u32 canary_armed(void)
{
    u32 bl;
    if (!cn_bl_encode(CN_SITE, CN_STUB, &bl)) return 0u;
    return (cn_peek32(CN_SITE) == bl) ? 1u : 0u;
}

void canary_prev(u32 *calls, u32 *chg, u32 *state, u32 *b0, u32 *u0)
{
    *calls = 0u;
    *chg = 0u;
    *state = 0u;
    *b0 = 0u;
    *u0 = 0u;
    if (p_peek32(CN_REC + 0x00u) != CN_MAGIC) return;   /* dead record: after a battery pull */
    *calls = p_peek32(CN_REC + 0x04u);
    *chg = p_peek32(CN_REC + 0x30u);
    *state = p_peek32(CN_REC + 0x34u);
    *b0 = p_peek32(CN_REC + 0x08u);
    *u0 = p_peek32(CN_REC + 0x18u);
}
