/* touch_own_test.c -- host-side test of the P-1 C port (touch_own.c).
 *
 * Asserts the upstream contract (fw.c:302-313), not our hopes:
 *   fw.c:307  a touch that BEGAN before the menu opened must END in the camera
 *   fw.c:309  hand-off value is 0x40000000|st<<24|(x+(x>>3))<<12|y
 *   fw.c:312  while NOVA owns the screen the camera sees NOTHING (return 0)
 */
#include <stdio.h>
#include <string.h>

#define KSW_TOUCH_HOST 1
#include "touch_own.c"

static unsigned short rec[11];
static int g_open;
static unsigned g_queue[8];
static int g_qn;

static int menu_up(void) { return g_open; }
static void queue_touch(unsigned v) { if (g_qn < 8) g_queue[g_qn++] = v; }

static void rec_set(unsigned st, unsigned x, unsigned y)
{
    memset(rec, 0, sizeof rec);
    rec[0] = (unsigned short)x;
    rec[1] = (unsigned short)y;
    rec[4] = (unsigned short)st;
    ksw_touch_set_record(rec);
}

static int fails;
/* NB: evaluate `cond` ONCE.  A version that tested it twice silently called
 * ksw_touch_after() twice per assertion (seen=13 for 7 logical calls). */
#define CHECK(name, cond) do { \
    int ok_ = (cond) ? 1 : 0; \
    printf("  [%s] %s\n", ok_ ? "PASS" : "FAIL", name); \
    if (!ok_) fails++; \
} while (0)

int main(void)
{
    ksw_touch_bind(menu_up, queue_touch);

    printf("=== 1. menu CLOSED, fresh touch -> camera keeps everything (fw.c:307) ===\n");
    ksw_touch_reset();
    g_open = 0; g_qn = 0;
    rec_set(1, 100, 50);
    CHECK("menu closed -> returned unchanged (1)", ksw_touch_after(1) == 1);
    CHECK("nothing queued for NOVA", g_qn == 0);

    printf("\n=== 2. menu OPEN -> swallow + hand off with x+(x>>3) (fw.c:308-310) ===\n");
    ksw_touch_reset();
    g_open = 1; g_qn = 0;
    rec_set(1, 100, 50);
    CHECK("menu open, down -> camera sees 0", ksw_touch_after(1) == 0);
    CHECK("one event queued for NOVA", g_qn == 1);
    {
        unsigned expect = 0x40000000u | (1u << 24)
                          | (((100u + (100u >> 3)) & 0xfffu) << 12) | 50u;
        printf("      queued 0x%08X   expect 0x%08X\n", g_queue[0], expect);
        CHECK("item = 0x40000000|st<<24|(x+x>>3)<<12|y", g_queue[0] == expect);
        CHECK("x scaled 100 -> 112", ((g_queue[0] >> 12) & 0xfffu) == 112u);
    }

    printf("\n=== 3. finger still down -> keep hiding, next event still delivered ===\n");
    rec_set(3, 120, 60);
    CHECK("move (st=3) swallowed", ksw_touch_after(1) == 0);
    CHECK("second item queued", g_qn == 2);

    printf("\n=== 4. release while menu open -> swallowed, latch drops ===\n");
    rec_set(2, 120, 60);
    CHECK("up (st=2) swallowed", ksw_touch_after(1) == 0);
    CHECK("touch_hold cleared after release", ksw_touch_stat(4) == 0);

    printf("\n=== 5. menu closed again, nothing in flight -> camera sees it ===\n");
    g_open = 0; g_qn = 0;
    rec_set(1, 10, 20);
    CHECK("menu closed, no hold -> unchanged", ksw_touch_after(1) == 1);

    printf("\n=== 6. THE HARD CASE: touch began BEFORE the menu opened (fw.c:307) ===\n");
    ksw_touch_reset();
    g_open = 0; g_qn = 0;
    rec_set(1, 10, 20);
    ksw_touch_after(1);                 /* camera saw the press */
    g_open = 1;                         /* menu opens mid-gesture */
    rec_set(2, 10, 20);
    CHECK("release of a pre-menu touch still reaches the camera",
          ksw_touch_after(1) == 1);
    CHECK("nothing handed to NOVA for a stale gesture", g_qn == 0);

    printf("\n=== 7. diagnostics ===\n");
    printf("      seen=%u swallowed=%u passed=%u\n",
           ksw_touch_stat(0), ksw_touch_stat(1), ksw_touch_stat(2));
    CHECK("all three counters moved",
          ksw_touch_stat(0) > 0 && ksw_touch_stat(1) > 0 && ksw_touch_stat(2) > 0);

    printf("\nRESULT: %s (%d failures)\n", fails ? "FAIL" : "PASS", fails);
    return fails ? 1 : 0;
}
