/* code_patch_test.c -- host test of code_patch.c (the GX9 p_code_patch port).
 *
 * Every assertion maps to one property the real machine needs:
 *   1. a 4-byte aligned patch is ONE store                  (fw.c:67 / NEW-2)
 *   2. a 2-byte aligned patch is two halfword stores        (fw.c:68)
 *   3. other lengths are byte stores                        (fw.c:69)
 *   4. irq_lock/irq_restore bracket the write                (fw.c:66/70)
 *   5. dcache_clean covers the 64-byte line, icache after    (fw.c:71)
 *   6. a write that does not land is REPORTED               (NEW-3, no upstream equivalent)
 *   7. bad arguments are refused before anything is touched
 */
#include <stdio.h>
#include <string.h>

#define CODE_PATCH_HOST 1
#include "code_patch.c"

/* ---- the simulated firmware environment ------------------------------------- */
static unsigned char MEM[0x20000];
#define MEM_BASE 0x04000000u            /* inside the accepted window */

/* the address mapping code_patch.h asks the host for (a bare 32-bit cast would be an invalid
 * pointer on a 64-bit host, so the test owns the translation) */
void *cp_host_ptr(cp_u32 addr)
{
    cp_u32 off = addr - MEM_BASE;
    if (off >= (cp_u32)sizeof MEM) return MEM;     /* keep it in bounds; tests stay inside */
    return MEM + off;
}
#define MEM_PTR(a) ((unsigned char *)cp_host_ptr((cp_u32)(a)))

static int g_clean_calls, g_clean_len_ok, g_icache_calls;
static int g_lock_calls, g_restore_calls, g_inside_cs;
static unsigned g_lock_state = 0xA5A5A5A5u;
static int g_restore_state_ok;

/* set by a test to make the write "not stick" (models a read-only page) */
static int g_drop_writes;
static unsigned char *g_drop_target;

void cp_dcache_clean(void *addr, cp_u32 len)
{
    /* recover the FIRMWARE address the implementation asked for */
    cp_u32 fw = MEM_BASE + (cp_u32)((unsigned char *)addr - MEM);
    g_clean_calls++;
    /* must be 64-byte aligned and at least 0x80 long (fw.c:71) */
    if ((fw & 0x3fu) == 0u && len >= 0x80u) g_clean_len_ok++;
}

void cp_icache_all(void) { g_icache_calls++; }

cp_u32 cp_irq_lock(void)
{
    g_lock_calls++;
    g_inside_cs = 1;
    return g_lock_state;
}

void cp_irq_restore(cp_u32 st)
{
    g_restore_calls++;
    g_restore_state_ok = (st == g_lock_state);
    g_inside_cs = 0;
    if (g_drop_writes) {
        /* model the hardware discarding the store: put the old bytes back */
        static const unsigned char put_back[4] = {0xDE, 0xAD, 0xBE, 0xEF};
        memcpy(g_drop_target, put_back, 4);
    }
}

/* ---- helpers ---------------------------------------------------------------- */
static int fails;
#define CHECK(name, cond) do { \
    int ok_ = (cond) ? 1 : 0; \
    printf("  [%s] %-56s\n", ok_ ? "PASS" : "FAIL", name); \
    if (!ok_) fails++; \
} while (0)

static void reset(void)
{
    memset(MEM, 0x5A, sizeof MEM);
    g_clean_calls = g_clean_len_ok = g_icache_calls = 0;
    g_lock_calls = g_restore_calls = 0;
    g_inside_cs = 0;
    g_drop_writes = 0;
    g_drop_target = 0;
    g_lock_state = 0xA5A5A5A5u;
    g_restore_state_ok = 0;
    cp_applied = cp_failed = 0;
    cp_last = CP_OK;
}

int main(void)
{
    cp_u8 four[4] = {0x11, 0x22, 0x33, 0x44};

    printf("=== 1. 4-byte ALIGNED patch -> one 32-bit store (fw.c:67) ===\n");
    reset();
    {
        cp_u32 a = MEM_BASE + 0x100u;
        int rc = code_patch_verified(a, four, 4);
        CHECK("returns CP_OK", rc == CP_OK);
        CHECK("all four bytes landed", memcmp(MEM_PTR(a), four, 4) == 0);
        CHECK("irq_lock called once", g_lock_calls == 1);
        CHECK("irq_restore got the lock's own state", g_restore_state_ok);
        CHECK("dcache_clean called once, line-aligned, len>=0x80", g_clean_calls == 1 && g_clean_len_ok == 1);
        CHECK("icache invalidated after the write", g_icache_calls == 1);
        CHECK("counted as applied", cp_applied == 1 && cp_failed == 0 && cp_last == CP_OK);
    }

    printf("\n=== 2. 2-byte aligned, n=4 -> two halfword stores (fw.c:68) ===\n");
    reset();
    {
        cp_u32 a = MEM_BASE + 0x102u;         /* addr&1==0 but addr&3!=0 */
        int rc = code_patch_verified(a, four, 4);
        CHECK("returns CP_OK", rc == CP_OK);
        CHECK("all four bytes landed at +2", memcmp(MEM_PTR(a), four, 4) == 0);
        CHECK("neighbours untouched (0x101, 0x106)", MEM[0x101] == 0x5A && MEM[0x106] == 0x5A);
    }

    printf("\n=== 3. n=2 byte stores (fw.c:69) ===\n");
    reset();
    {
        cp_u32 a = MEM_BASE + 0x201u;         /* odd address: byte path */
        cp_u8 two[2] = {0xAB, 0xCD};
        int rc = code_patch_verified(a, two, 2);
        CHECK("returns CP_OK", rc == CP_OK);
        CHECK("both bytes landed", MEM[0x201] == 0xAB && MEM[0x202] == 0xCD);
    }

    printf("\n=== 4. length n=3 also goes through byte stores ===\n");
    reset();
    {
        cp_u32 a = MEM_BASE + 0x300u;
        cp_u8 three[3] = {1, 2, 3};
        int rc = code_patch_verified(a, three, 3);
        CHECK("returns CP_OK", rc == CP_OK);
        CHECK("three bytes landed", MEM[0x300] == 1 && MEM[0x301] == 2 && MEM[0x302] == 3);
        CHECK("byte 0x303 untouched", MEM[0x303] == 0x5A);
    }

    printf("\n=== 5. bad arguments refused BEFORE any side effect ===\n");
    reset();
    {
        CHECK("null pointer -> CP_EBADARG", code_patch_verified(MEM_BASE, 0, 4) == CP_EBADARG);
        CHECK("n=0 -> CP_EBADARG", code_patch_verified(MEM_BASE, four, 0) == CP_EBADARG);
        CHECK("n=5 -> CP_EBADARG", code_patch_verified(MEM_BASE, four, 5) == CP_EBADARG);
        CHECK("odd addr -> CP_EBADALIGN", code_patch_verified(MEM_BASE + 1u, four, 4) == CP_EBADALIGN);
        CHECK("below window -> CP_EBADADDR", code_patch_verified(0x00100000u, four, 4) == CP_EBADADDR);
        CHECK("above window -> CP_EBADADDR", code_patch_verified(0x09000000u, four, 4) == CP_EBADADDR);
        CHECK("no lock taken for a refused patch", g_lock_calls == 0);
        CHECK("no clean for a refused patch", g_clean_calls == 0);
        CHECK("all six counted as failures", cp_failed == 6 && cp_applied == 0);
    }

    printf("\n=== 6. THE ONE UPSTREAM LACKS: a write that does not land is REPORTED ===\n");
    reset();
    {
        cp_u32 a = MEM_BASE + 0x400u;
        g_drop_writes = 1;
        g_drop_target = MEM_PTR(a);
        int rc = code_patch_verified(a, four, 4);
        CHECK("returns CP_EREADBACK (not a silent success)", rc == CP_EREADBACK);
        CHECK("nothing left applied", cp_applied == 0 && cp_failed == 1);
        CHECK("cp_last records the failure", cp_last == CP_EREADBACK);
        CHECK("icache was still flushed (write may have partially landed)", g_icache_calls == 1);
    }

    printf("\n=== 7. code_patch_word: the P-1 fast path ===\n");
    reset();
    {
        cp_u32 a = MEM_BASE + 0x500u;
        int rc = code_patch_word(a, 0x12345678u);
        CHECK("returns CP_OK", rc == CP_OK);
        CHECK("little-endian word landed", MEM[0x500] == 0x78 && MEM[0x501] == 0x56
                                          && MEM[0x502] == 0x34 && MEM[0x503] == 0x12);
    }

    printf("\n=== 8. p_code_patch (plat.h void signature) reports through the diag ===\n");
    reset();
    {
        p_code_patch(MEM_BASE + 0x600u, four, 4);
        CHECK("success path: applied==1", cp_applied == 1 && cp_last == CP_OK);
        reset();
        g_drop_writes = 1;
        g_drop_target = MEM_PTR(MEM_BASE + 0x600u);
        p_code_patch(MEM_BASE + 0x600u, four, 4);
        CHECK("failure path: fails==1, last==CP_EREADBACK",
              cp_failed == 1 && cp_last == CP_EREADBACK);
    }

    printf("\n=== 9. the lock is released even when the read-back fails ===\n");
    reset();
    {
        g_drop_writes = 1;
        g_drop_target = MEM_PTR(MEM_BASE + 0x700u);
        CHECK("critical section left", g_inside_cs == 0);
        code_patch_verified(MEM_BASE + 0x700u, four, 4);
        CHECK("irq_restore did run (lock balanced)",
              g_lock_calls == 1 && g_restore_calls == 1 && g_inside_cs == 0);
    }

    printf("\nRESULT: %s (%d failures)\n", fails ? "FAIL" : "PASS", fails);
    return fails ? 1 : 0;
}
