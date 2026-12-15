/* native_gx9.h -- GX9 port of upstream NOVA's "run code in the UI task" layer (native.h section C).
 *
 * The contract is upstream native.h, unchanged:
 *   ui_call()   any task (short IRQ-locked enqueue); the job runs later in the firmware's UI task.
 *   ui_wait()   only from a task that is NOT the UI task (it would deadlock there).
 *   jobs        run IN the UI task: no dly_tsk, no file I/O, no ui_wait.
 *
 * GX9 specifics (see out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md):
 *   UI recv site  0x03F6D5B4  bl 0x0421AE16  = msg_recv(0xC1, sp, -1)  (bytes ad f2 2f fc)
 *   relay         0x04758020  (third 12-byte relay in the FF tail 0x84758000..0x847F0000)
 *   msg_recv      0x8421AE16  (Thumb entry, function-pointer form | 1)
 *   queue id      0xC1        message buffer 20 B on the UI task's stack
 *
 * The BL at the site sets LR to 0x03F6D5B8, so the relay does NOT need a trampoline that replays a
 * prologue: it branches to nv_ui_recv with LR untouched, and nv_ui_recv returns exactly where the
 * firmware's own msg_recv call would have returned.  That is why this hook is a single 4-byte write.
 */
#pragma once

#include "plat_gx9.h"

#define UI_QLEN         16       /* jobs in flight (power of two)                                  */
#define UI_WAKE_TMO_MS  10       /* ui_wake's msg_snd timeout; msg_snd rounds it to 20 ms          */

/* 0 = armed, -1 = the site is not the firmware's own bl, -2 = the bl does not reach the relay,
 * -3 = the relay did not read back, -4 = the bl write did not read back.  Idempotent.
 * On success it also posts the firmware's own idle tick to queue 0xC1: the UI task is blocked in
 * the original msg_recv at that moment, and without the wake the first job would wait for a real
 * message (the menu's key/touch messages are muted by SWALLOW). */
int  ui_hook_enable(void);
/* Put the original 4 bytes back, but only if the site still holds OUR bl.  Safe to call when the
 * hook was never installed.  The UI task may still be inside nv_ui_recv: it returns normally. */
void ui_hook_disable(void);
int  ui_hook_active(void);
/* 2026-12-12: read-only, 1 = the UI recv site holds the firmware's own bl again.  The release
 * audit (rbad=) uses it; ui_hook_disable() itself cannot report a failed restore. */
int  ui_site_ok(void);

/* Queue fn(a0..a3) for the UI task.  fn is a Thumb entry (C function | 1).  Returns a ticket (> 0),
 * -1 = hook not installed, -2 = queue full.  This only enqueues (IRQ-locked, safe from any task);
 * it does NOT wake the UI task, which blocks in recv(-1).  In task context call ui_wake() after it,
 * or use p_ui_call(), which does both. */
int  ui_call(u32 fn, u32 a0, u32 a1, u32 a2, u32 a3);
/* Poll until the job has run: 0 = done (*ret = its return value), -1 = timeout,
 * -2 = called on the UI task's own stack (would deadlock), -3 = ticket unknown/overwritten. */
int  ui_wait(int ticket, u32 timeout_ms, u32 *ret, void (*sleep_ms)(u32));

/* Diagnostics for the card log -- all read-only counters. */
u32  ui_jobs_done(void);         /* jobs the UI task has executed                                 */
u32  ui_recv_count(void);        /* times the UI task entered nv_ui_recv                          */
u32  ui_selftest_seen(void);     /* times ui_selftest_job ran (UITEST=1)                          */
u32  ui_queue_depth(void);       /* head - tail (should return to 0)                              */
u32  ui_wake_result(void);       /* last msg_snd return from ui_wake()                            */

/* Post the firmware's own idle tick {0xC1,0xE8,0xE8003,0,0} to queue 0xC1.  ui_hook_enable()
 * calls it once to break the UI task out of its original infinite msg_recv; p_ui_call() calls it
 * after each enqueue.  Task context only (msg_snd allocates a block). */
int  ui_wake(void);

/* The first-flight no-op job: increments ui_selftest_seen and returns 0x5A5A5A5A.  Queue it with
 * ui_call((u32)ui_selftest_job | 1, 0, 0, 0, 0); it proves the UI task ran our code. */
u32  ui_selftest_job(u32 a0, u32 a1, u32 a2, u32 a3);

/* plat.h's p_ui_call, now real on GX9: enable the hook if needed, then enqueue. */
int  p_ui_call(u32 fn, u32 a0, u32 a1, u32 a2, u32 a3);
