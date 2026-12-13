/* native_gx9.c -- GX9 implementation of upstream NOVA's UI-task job queue.
 *
 * Ported from .nova-src/developer/src/native.c:36-133 (the C section: nv_ui_recv / ui_call /
 * ui_wait / ui_hook_enable / ui_hook_disable).  The algorithm is upstream's, byte for byte where
 * it can be; only the platform facts are GX9's:
 *
 *   UI_SITE   0x03F6D5B4   bl 0x0421AE16 (msg_recv(0xC1, sp, -1)); bytes ad f2 2f fc
 *   UI_RELAY  0x04758020   third relay in 0x84758000..0x847F0000 (verified FF in program.bin and
 *                          in the 0x83E80000 runtime dump; the first two relays belong to LUT)
 *   FW_MSG_RECV 0x8421AE16 Thumb entry, called through (addr | 1)
 *
 * Why a relay: the payload runs at 0x80A13000, the site at 0x03F6D5B4; a BL reaches +-16 MB only.
 * The relay is within range (8.3 MB) and branches to the payload through a register.  The site is a
 * CALL site, not a function entry, so the relay needs no prologue replay: LR already points at
 * 0x03F6D5B8, and nv_ui_recv returns there like the original msg_recv did.
 *
 * Context rules (upstream native.h):
 *   - ui_hook_enable/disable and ui_call: any task; not from an interrupt.
 *   - ui_wait: only from a task that is NOT the UI task.
 *   - a queued job runs IN the UI task: it must not block, do file I/O, or call ui_wait.
 */
#include "native_gx9.h"
#include "smp_cache.h"

#define DMB() __asm volatile("dmb ish" ::: "memory")

#define UI_SITE       0x03F6D5B4u   /* linked address; the runtime alias is 0x83F6D5B4 */
#define UI_SITE_ORIG  0xFC2FF2ADu   /* ad f2 2f fc = bl 0x0421AE16                   */
#define UI_RELAY      0x04758020u   /* 0x04 alias of 0x84758020 (FF tail)            */
#define FW_MSG_RECV   0x8421AE16u   /* msg_recv(mbx, buf, tmo)                        */
#define FW_MSG_SEND   0x8421ACF4u   /* msg_snd(mbx, w0, w1, w4, code, buf, ignored, tmo) */

typedef struct { u32 fn, a[4]; volatile u32 seq, done, ret; } ui_job;

static ui_job ui_q[UI_QLEN];
static volatile u32 ui_head, ui_tail;        /* head: producers (IRQ-locked), tail: UI task only */
static volatile u32 ui_seq, ui_done_count, ui_active;
static volatile u32 ui_sp_hint;              /* UI task's SP seen in the hook (ui_wait guard)   */
static volatile u32 ui_recv_n;               /* times nv_ui_recv ran                             */
static volatile u32 ui_selftest_n;           /* times ui_selftest_job ran                        */
static volatile u32 ui_wake_ret;             /* last msg_snd() return from ui_wake()             */
static u32 ui_patch_word;                    /* the BL this flight wrote (disable checks it)     */

/* ---- Thumb-2 BL encoder (same one nav_lut_img.c uses; verified against firmware call sites) ---- */
static int ui_bl_encode(u32 site, u32 target, u32 *word)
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

/* one word store + cache maintenance + read back; one retry (identical to nav_lut_img.c's
 * poke_code, which is the pattern already proven on this body). */
static int ui_poke_code(u32 site, u32 word)
{
    u32 i;
    for (i = 0; i < 2u; i++) {
        u32 irq = irq_lock();
        p_poke32(site, word);
        gx9_icache_sync_smp((void *)site, 4u);
        irq_restore(irq);
        if (p_peek32(site) == word) return 1;
    }
    return 0;
}

/* 12-byte relay: ldr.w r12,[pc,#4] ; bx r12 ; nop ; .word nv_ui_recv | 1 */
static int ui_relay_write(u32 tramp)
{
    u32 i;
    u32 lit = tramp | 1u;

    if (!tramp) return 0;
    {
        u32 irq = irq_lock();
        p_poke32(UI_RELAY + 0x00u, 0xC004F8DFu);
        p_poke32(UI_RELAY + 0x04u, 0xBF004760u);
        p_poke32(UI_RELAY + 0x08u, lit);
        gx9_icache_sync_smp((void *)UI_RELAY, 12u);
        irq_restore(irq);
    }
    for (i = 0; i < 3u; i++) {
        u32 want = (i == 0) ? 0xC004F8DFu : (i == 1) ? 0xBF004760u : lit;
        if (p_peek32(UI_RELAY + 4u * i) != want) return 0;
    }
    return 1;
}

/* ---- the queue (upstream native.c:60-71) ---------------------------------- */
static void ui_run_jobs(void)
{
    while (ui_tail != ui_head) {
        DMB();
        ui_job *j = &ui_q[ui_tail & (UI_QLEN - 1)];
        u32 r = p_call(j->fn, j->a[0], j->a[1], j->a[2], j->a[3]);
        j->ret = r;
        DMB();
        j->done = j->seq;
        ui_tail = ui_tail + 1u;
        ui_done_count = ui_done_count + 1u;
    }
}

/* Post the firmware's own idle tick to the UI queue.  This is the GX9 form of upstream native.c's
 * ui_wake(): the UI loop is normally blocked in msg_recv(0xC1, sp, -1) and patching the BL does not
 * wake it, so the first queued job would wait for a real message.  The processor below shows the
 * tick the loop synthesises on a receive timeout at 0x03F6D638:
 *
 *     0x03F6D638  movs r0,#0xC1; str r0,[sp]        ; word0 = mailbox
 *     0x03F6D63C  movs r0,#0xE8; str r0,[sp,#4]     ; word1 = 0xE8
 *     0x03F6D640  movs r1,#0;    str r1,[sp,#0x10]  ; word4 = 0
 *     0x03F6D642  ldr r0,=0xE8003; strd r0,r1,[sp,#8] ; word2 = code, word3 = 0
 *
 * msg_snd (0x0421ACF4) builds a 20-byte block from its arguments: +0=arg2, +4=arg3, +8=arg5,
 * +0xC=arg6, +0x10=arg4.  Passing (0xC1, 0xC1, 0xE8, 0, 0xE8003, 0, 0, 10) therefore puts exactly
 * that tick on queue 0xC1.  The UI task returns from its old msg_recv, processes the tick, loops,
 * and the next call goes through nv_ui_recv -- where ui_run_jobs() finally runs.  The tick is the
 * firmware's own idle event, not a synthetic key: it is the least invasive wake available.
 * Timeout 10 ms (msg_snd rounds it to 20 ms), so a full queue cannot block the caller. */
int ui_wake(void)
{
    int (*send)(u32, u32, u32, u32, u32, u32, u32, int) =
        (int (*)(u32, u32, u32, u32, u32, u32, u32, int))(FW_MSG_SEND | 1u);
    int r = send(0xC1u, 0xC1u, 0xE8u, 0u, 0xE8003u, 0u, 0u, UI_WAKE_TMO_MS);
    ui_wake_ret = (u32)r;
    return r;
}

/* Runs in the UI task instead of msg_recv(0xC1, sp, -1).  Same arguments, same return values:
 * 0 = message placed in buf, -1 = error, -2 = timeout.  This is a wrapper, not a slicer: it runs
 * queued jobs before and after the firmware's own receive, then hands the receive's return value
 * back unchanged.
 *
 * WHY NO SLICING.  The GX9 loop calls msg_recv with tmo = -1 (wait forever).  Slicing that to
 * UI_POLL_MS would make the loop synthesise its idle tick at 0x03F6D638 every slice, changing the
 * UI task's idle cadence for the whole flight.  Instead a producer wakes the task after queueing:
 * ui_call() only enqueues (IRQ-locked, safe from any task), ui_wake() posts the firmware's own idle
 * tick, and p_ui_call() does both.  A job therefore runs as soon as the wake message is delivered;
 * with no jobs the UI task blocks exactly as before.  The tick's pre-processing at 0x03F6D5CA is a
 * trace-log call (0x841F2DBA), so skipping it for the wake is harmless. */
__attribute__((used, noinline)) int nv_ui_recv(int mbx, void *buf, int tmo)
{
    int (*recv)(int, void *, int) = (int (*)(int, void *, int))(FW_MSG_RECV | 1u);
    int r;
    u32 sp;

    __asm volatile("mov %0, sp" : "=r"(sp));
    ui_sp_hint = sp;
    ui_recv_n = ui_recv_n + 1u;

    ui_run_jobs();
    r = recv(mbx, buf, tmo);
    ui_run_jobs();
    return r;
}

int ui_hook_active(void) { return (int)ui_active; }

int ui_hook_enable(void)
{
    u32 word;

    if (ui_active) return 0;
    if (p_peek32(UI_SITE) != UI_SITE_ORIG) return -1;
    if (!ui_relay_write((u32)nv_ui_recv)) return -3;
    if (!ui_bl_encode(UI_SITE, UI_RELAY, &word)) return -2;
    if (!ui_poke_code(UI_SITE, word)) return -4;
    ui_patch_word = word;
    ui_head = ui_tail = 0u;
    ui_seq = 0u;
    ui_done_count = 0u;
    ui_recv_n = 0u;
    ui_selftest_n = 0u;
    ui_active = 1u;
    DMB();
    /* The UI task is blocked in the ORIGINAL msg_recv right now; patching the call site does not
     * wake it.  Post the firmware's own idle tick so it returns, loops, and enters nv_ui_recv. */
    (void)ui_wake();
    return 0;
}

void ui_hook_disable(void)
{
    if (!ui_active) return;
    /* Restore only if the site still holds OUR bl -- never overwrite a site someone else changed. */
    if (p_peek32(UI_SITE) == ui_patch_word) (void)ui_poke_code(UI_SITE, UI_SITE_ORIG);
    ui_active = 0u;
}

/* 2026-12-12: read-only "is the UI recv site the firmware's own bl again?".  nav_release_all()
 * used to audit every other patched site except this one and ui_hook_disable() throws its result
 * away, so a failed restore here was invisible in rbad=. */
int ui_site_ok(void)
{
    return (p_peek32(UI_SITE) == UI_SITE_ORIG) ? 1 : 0;
}

int ui_call(u32 fn, u32 a0, u32 a1, u32 a2, u32 a3)
{
    u32 irq;
    u32 s;
    ui_job *j;

    if (!ui_active) return -1;
    irq = irq_lock();
    if (ui_head - ui_tail >= UI_QLEN) { irq_restore(irq); return -2; }
    s = ui_seq + 1u;                                 /* tickets 1..0xffffffff, 0 is invalid */
    if (s == 0u) s = 1u;
    ui_seq = s;
    j = &ui_q[ui_head & (UI_QLEN - 1)];
    j->fn = fn;
    j->a[0] = a0; j->a[1] = a1; j->a[2] = a2; j->a[3] = a3;
    j->seq = s;
    j->done = 0u;
    DMB();
    ui_head = ui_head + 1u;
    irq_restore(irq);
    return (int)s;
}

int ui_wait(int ticket, u32 timeout_ms, u32 *ret, void (*sleep_ms)(u32))
{
    u32 sp, d, t0;

    __asm volatile("mov %0, sp" : "=r"(sp));
    d = sp > ui_sp_hint ? sp - ui_sp_hint : ui_sp_hint - sp;
    if (ui_sp_hint && d < 0x4000u) return -2;        /* we are on the UI task's stack */
    t0 = p_ticks();
    for (;;) {
        int found = 0;
        int i;
        for (i = 0; i < UI_QLEN; i++) {
            ui_job *j = &ui_q[i];
            if (j->seq != (u32)ticket) continue;
            found = 1;
            if (j->done == j->seq) {
                DMB();
                if (ret) *ret = j->ret;
                return 0;
            }
        }
        if (!found) return -3;
        if (p_ticks() - t0 >= timeout_ms) return -1;
        if (sleep_ms) sleep_ms(5u);
    }
}

u32 ui_jobs_done(void)     { return ui_done_count; }
u32 ui_recv_count(void)    { return ui_recv_n; }
u32 ui_selftest_seen(void) { return ui_selftest_n; }
u32 ui_queue_depth(void)   { return ui_head - ui_tail; }
u32 ui_wake_result(void)   { return ui_wake_ret; }

u32 ui_selftest_job(u32 a0, u32 a1, u32 a2, u32 a3)
{
    (void)a0; (void)a1; (void)a2; (void)a3;
    ui_selftest_n = ui_selftest_n + 1u;
    return 0x5A5A5A5Au;
}

#ifndef PLAT_GX9_ALLOW_UNPORTED
/* The real p_ui_call.  Upstream fw.c:289 enables the hook on first use; so do we.  The address of
 * this symbol is what plat_gx9.h used to leave undefined; keeping it here means a caller can use
 * the platform contract without knowing where the UI hook lives.  `used` keeps it in the image
 * even while this prototype's only job goes through ui_call() directly (N2 will call this). */
__attribute__((used))
int p_ui_call(u32 fn, u32 a0, u32 a1, u32 a2, u32 a3)
{
    int r = ui_hook_enable();
    if (r < 0) return r;
    r = ui_call(fn, a0, a1, a2, a3);
    if (r > 0) (void)ui_wake();          /* the UI task is blocked in recv(-1); wake it */
    return r;
}
#endif
