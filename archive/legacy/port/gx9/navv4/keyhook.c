/* keyhook.c -- navv4 N12: resident key hook (see keyhook.h for the evidence and the lifetime
 * warning).  Shape copied from native_gx9.c's UI hook: verify the site, write a 12-byte relay in
 * the FF tail, patch the BL call site, read both back; release only our own words. */
#include "keyhook.h"
#include "smp_cache.h"

#define KH_SITE        0x041B5C12u   /* bl 0x041B58A6 (key_scan), only call site             */
#define KH_SITE_W0     0xFE48F7FFu   /* ff f7 48 fe                                          */
#define KH_SITE_W1     0x225449BBu   /* bb 49 54 22                                          */
#define KH_SITE_W2     0xF1013150u   /* 50 31 01 f1                                          */
#define KH_SCAN        0x041B58A6u   /* the firmware key scan (Thumb entry | 1)              */
#define KH_RELAY       0x04758030u   /* free FF padding after the three LUT/UI relays        */
#define KH_RELAY_W0    0xC004F8DFu   /* ldr.w r12,[pc,#4]                                    */
#define KH_RELAY_W1    0xBF004760u   /* bx r12 ; nop                                         */

static volatile u32 kh_calls;        /* keyhook_wrap invocations (log kh_n=)                 */

/* ---- the C side of the relay: run the firmware scan, then our observer ---- */
__attribute__((used, noinline)) int keyhook_wrap(u32 ks)
{
    int r = ((int (*)(u32))(KH_SCAN | 1u))(ks);
    kh_calls++;
    p_poke32(0x047580F0u, p_peek32(0x047580F0u) + 1u);   /* navv34 DIAG heartbeat: keyhook wraps */
    nav_keyhook_event(ks);
    return r;
}

/* ---- Thumb-2 BL encode/decode (same arithmetic as native_gx9.c ui_bl_encode) ---- */
static int kh_bl_encode(u32 site, u32 target, u32 *word)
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

/* target of the BL word at `site`; 0 when the word is not a BL */
static u32 kh_bl_decode(u32 site, u32 word)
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

/* The key-scan site 0x041B5C12 is HALFWORD aligned (0x...C12 & 3 == 2).  Every read/write here
 * is built from aligned halfwords in that case -- the same rule keyswallow.c uses for the
 * halfword-aligned touch site: no unaligned LDR/STR is ever issued, and the two halfword stores
 * keep every individual store naturally aligned. */
static u32 kh_peek32(u32 addr)
{
    if ((addr & 3u) == 0u) return p_peek32(addr);
    return (u32)p_peek16(addr) | ((u32)p_peek16(addr + 2u) << 16);
}

/* one 4-byte code store + IRQ lock + cross-core I-cache sync + read-back; one retry.  Word
 * aligned addresses use one u32 store; a halfword-aligned site uses two u16 stores (the BL is
 * briefly mixed, which is the documented residual window; the target is written first). */
static u32 kh_poke32(u32 addr, u32 word)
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
        if (kh_peek32(addr) == word) return 1u;
    }
    return 0u;
}

static u32 kh_lit(void)
{
    return ((u32)(void *)keyhook_wrap) | 1u;
}

static u32 kh_relay_is_ff(void)
{
    return p_peek32(KH_RELAY) == 0xFFFFFFFFu && p_peek32(KH_RELAY + 4u) == 0xFFFFFFFFu
        && p_peek32(KH_RELAY + 8u) == 0xFFFFFFFFu;
}

/* the first two words are the relay's identity; the literal is the build's keyhook_wrap and may
 * differ after a rebuild, which is exactly the stale case install() must repair and release()
 * must wipe. */
static u32 kh_relay_shape(void)
{
    return p_peek32(KH_RELAY) == KH_RELAY_W0 && p_peek32(KH_RELAY + 4u) == KH_RELAY_W1;
}

static void kh_wipe_relay(void)
{
    (void)kh_poke32(KH_RELAY, 0xFFFFFFFFu);
    (void)kh_poke32(KH_RELAY + 4u, 0xFFFFFFFFu);
    (void)kh_poke32(KH_RELAY + 8u, 0xFFFFFFFFu);
}

u32 keyhook_patch(void)
{
    u32 bl;
    if (!kh_bl_encode(KH_SITE, KH_RELAY, &bl)) return 0u;
    return bl;
}

u32 keyhook_install(void)
{
    u32 bl, lit = kh_lit();

    if (!kh_bl_encode(KH_SITE, KH_RELAY, &bl)) return KH_WHY_ENC;
    if (kh_bl_decode(KH_SITE, bl) != KH_RELAY) return KH_WHY_ENC;

    /* already ours (same card, power-off did not clear RAM): verify the relay and adopt; a
     * rebuild may have moved keyhook_wrap, so repair a stale literal before adopting. */
    if (kh_peek32(KH_SITE) == bl) {
        if (!kh_relay_shape()) return KH_WHY_RELAY;
        if (p_peek32(KH_RELAY + 8u) != lit && !kh_poke32(KH_RELAY + 8u, lit)) return KH_WHY_WRITE;
        return KH_OK;
    }

    /* the site must be the analysed call, with both neighbour words */
    if (kh_peek32(KH_SITE) != KH_SITE_W0 || kh_peek32(KH_SITE + 4u) != KH_SITE_W1
        || kh_peek32(KH_SITE + 8u) != KH_SITE_W2) return KH_WHY_SITE;

    /* the relay slot must be untouched, or the same relay shape from a previous flight (whose
     * literal may point at the old build's wrapper -- repair it). */
    if (!kh_relay_is_ff() && !kh_relay_shape()) return KH_WHY_RELAY;

    if (!kh_relay_shape()) {
        if (!kh_poke32(KH_RELAY, KH_RELAY_W0)
            || !kh_poke32(KH_RELAY + 4u, KH_RELAY_W1)
            || !kh_poke32(KH_RELAY + 8u, lit)) {
            kh_wipe_relay();
            return KH_WHY_WRITE;
        }
    } else if (p_peek32(KH_RELAY + 8u) != lit) {
        if (!kh_poke32(KH_RELAY + 8u, lit)) return KH_WHY_WRITE;
    }

    /* patch the call site last; on failure put the original BL back (one atomic store) */
    if (!kh_poke32(KH_SITE, bl)) {
        (void)kh_poke32(KH_SITE, KH_SITE_W0);
        return KH_WHY_WRITE;
    }
    return KH_OK;
}

void keyhook_release(void)
{
    u32 bl;
    if (!kh_bl_encode(KH_SITE, KH_RELAY, &bl)) return;
    /* Restore the site only.  Never wipe the relay on release: a key task that already branched
     * through it must still be able to execute the two instructions it is standing on -- the same
     * rule unhook() applies to the swap stub.  The inert relay is adopted/repaired by the next
     * install and costs 12 bytes of FF-tail padding. */
    if (kh_peek32(KH_SITE) == bl) (void)kh_poke32(KH_SITE, KH_SITE_W0);
}

u32 keyhook_armed(void)
{
    u32 bl;
    if (!kh_bl_encode(KH_SITE, KH_RELAY, &bl)) return 0u;
    return (kh_peek32(KH_SITE) == bl) ? 1u : 0u;
}

u32 keyhook_calls(void) { return kh_calls; }
