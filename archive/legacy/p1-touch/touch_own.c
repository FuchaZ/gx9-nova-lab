/* touch_own.c -- P-1: payload-side port of upstream `touch_after()` (fw.c:302-313).
 *
 * Line-by-line correspondence to repo/developer/src/fw.c:302-313:
 *
 *   fw.c:302  int touch_after(int r)                           -> ksw_touch_after(int r)
 *   fw.c:303  {                                                (static state moved to file scope)
 *   fw.c:304  volatile const st_touch_t *t = ST_TOUCH_REC;     -> ksw_touch_rec (0x061F7AD4)
 *   fw.c:305  static int fw_down;                              -> ksw_fw_down
 *   fw.c:306  int mine = S.open;                               -> ksw_menu_is_up()
 *   fw.c:307  if (fw_down || (!mine && !touch_hold)) {         -> identical
 *                 if (r) fw_down = (t->st == 1 || t->st == 3);
 *                 return r; }
 *   fw.c:308  if (r) { u32 st = t->st,                         -> identical
 *                      x = t->x + (t->x >> 3), y = t->y;
 *   fw.c:309      if (mine) q_push(0x40000000u | (st&3)<<24 |  -> ksw_queue_touch(identical value)
 *                                 (x&0xfff)<<12 | (y&0xfff));
 *   fw.c:310      touch_hold = (st == 1 || st == 3); }
 *   fw.c:312  return 0;                                        -> identical
 *
 * WHAT IS NEW here (upstream has no counterpart; stated, not hidden):
 *   * KSW_TOUCH_REC = 0x061F7AD4 is the GX9 record address (upstream: 0x01fc3bcc).
 *   * `st` sits at record+8 on GX9 -- same offset as upstream (reports/touch-verify.md 6.1).
 *   * ksw_menu_is_up() and ksw_queue_touch() are INJECTED instead of read from globals,
 *     because navv4 has no `S.open` and no event queue: upstream's `q_push` and
 *     `menu.c:717 menu_touch()` were never ported to navv4.  With the default (NULL)
 *     hooks this file implements ONLY the ownership/suppression half -- which is exactly
 *     the half the "swallow touches while the menu is up" goal needs.
 *
 * Freestanding: no libc, no firmware call.
 */

#ifndef KSW_TOUCH_REC
#define KSW_TOUCH_REC 0x061F7AD4u
#endif

/* 22-byte panel record, 640x480 space (upstream gx80_state.h:189-199 `st_touch_t`, same layout). */
typedef struct {
    unsigned short x;      /* +0x00 */
    unsigned short y;      /* +0x02 */
    unsigned short xn;     /* +0x04 */
    unsigned short yn;     /* +0x06 */
    unsigned short st;     /* +0x08  1 = down, 3 = move/hold, 2 = up */
    unsigned short x2;     /* +0x0a */
    unsigned short y2;     /* +0x0c */
    unsigned short xn2;    /* +0x0e */
    unsigned short yn2;    /* +0x10 */
    unsigned short st2;    /* +0x12 */
    unsigned short gest;   /* +0x14 */
} ksw_touch_t;

/* ---- injected environment (the two things navv4 does not have) ---------------- */
static int (*ksw_menu_is_up)(void);                    /* 1 when NOVA's menu owns the screen */
static void (*ksw_queue_touch)(unsigned int item);     /* upstream q_push(0x40000000|...)     */

void ksw_touch_bind(int (*menu_is_up)(void), void (*queue_touch)(unsigned int))
{
    ksw_menu_is_up = menu_is_up;
    ksw_queue_touch = queue_touch;
}

/* the record the port reads; the host test points this at its own array */
static const volatile ksw_touch_t *ksw_touch_rec = (const volatile ksw_touch_t *)KSW_TOUCH_REC;

/* ---- the port itself ---------------------------------------------------------- */
static int ksw_fw_down;        /* fw.c:305 -- camera saw a press, not yet its release */
static int ksw_touch_hold;     /* fw.c -- keep hiding until the finger lifts        */
static unsigned int ksw_seen, ksw_swallowed, ksw_passed;

int ksw_touch_after(int r)
{
    const volatile ksw_touch_t *t = ksw_touch_rec;
    int mine = ksw_menu_is_up ? ksw_menu_is_up() : 0;

    /* fw.c:307 -- a touch that began before the menu opened must end in the camera */
    if (ksw_fw_down || (!mine && !ksw_touch_hold)) {
        if (r) ksw_fw_down = (t->st == 1 || t->st == 3);
        if (r) ksw_seen++;
        ksw_passed++;
        return r;
    }

    if (r) {                                                       /* fw.c:308 */
        unsigned int st = t->st;
        unsigned int x = (unsigned int)t->x + ((unsigned int)t->x >> 3);   /* 640 -> 720 */
        unsigned int y = (unsigned int)t->y;

        if (mine && ksw_queue_touch)                               /* fw.c:309 */
            ksw_queue_touch(0x40000000u | ((st & 3u) << 24)
                            | ((x & 0xfffu) << 12) | (y & 0xfffu));
        ksw_touch_hold = (st == 1 || st == 3);                     /* fw.c:310 */
        ksw_seen++;
    }

    ksw_swallowed++;
    return 0;                                                      /* fw.c:312 */
}

/* ---- diagnostics (same shape as the project's other diag counters) ------------- */
unsigned int ksw_touch_stat(int which)
{
    switch (which) {
    case 0: return ksw_seen;
    case 1: return ksw_swallowed;
    case 2: return ksw_passed;
    case 3: return (unsigned int)ksw_fw_down;
    case 4: return (unsigned int)ksw_touch_hold;
    default: return 0u;
    }
}

void ksw_touch_reset(void) { ksw_fw_down = 0; ksw_touch_hold = 0; }

/* Host-only: redirect the record pointer at the test's own array. */
#ifdef KSW_TOUCH_HOST
void ksw_touch_set_record(const void *p) { ksw_touch_rec = (const volatile ksw_touch_t *)p; }
#endif
