/* Host unit test: SD capacity math, live-view edge gestures, RC3 finger-follow drag/snap,
 * Panasonic native Fn exclusion, and Control Center 3x3 hit testing.
 * Adapted from upstream nova-gx9-v15.3 tools/test_rc.c for the local headers (PEEK_X=48). */
#define GX9_HOST_TEST 1
#include <assert.h>
#include <stdio.h>
#include "../src/gx9_ui.h"
#include "../src/gx9_ctrl.h"
#include "../src/gx9_space.h"

/* Controllable stubs for the 5 firmware functions declared by gx9_space.h. */
static u32 g_stub_bps = 512u;
static int g_stub_cache_ok = 1;

int gx9_spc_mounted(u16 d) { (void)d; return 1; }
int gx9_spc_volume(int d, void **p) { (void)d; if (p) *p = (void *)1; return 0; }
int gx9_spc_cache_get(void *v, u32 *out)
{
    (void)v;
    if (!g_stub_cache_ok) return -1;
    out[0] = 2048u * 120000u;
    out[1] = 2048u * 90000u;
    out[4] = g_stub_bps;
    return 0;
}
int gx9_spc_vol_info(void *v, u32 *out, u32 op) { (void)v; (void)out; (void)op; return -1; }
int gx9_spc_drive_geom(int d, u32 *out) { (void)d; (void)out; return -1; }

static void test_capacity(void)
{
    u32 a = 1u, b = 2u;

    /* Normal 512 B sectors: 2048 sectors per MiB. */
    g_stub_bps = 512u;
    g_stub_cache_ok = 1;
    assert(gx9_sd_space(&a, &b) && a == 90000u && b == 120000u);

    /* Outputs are optional; both null is rejected; failed calls zero requested outputs. */
    assert(gx9_sd_space((u32 *)0, &b) && b == 120000u);
    assert(gx9_sd_space(&a, (u32 *)0) && a == 90000u);
    assert(!gx9_sd_space((u32 *)0, (u32 *)0));

    /* Invalid sector size must fail safely and leave outputs zeroed. */
    g_stub_bps = 1000u;
    a = 7u; b = 8u;
    assert(!gx9_sd_space(&a, &b) && a == 0u && b == 0u);

    /* Cache miss falls back to query+retry, which also fails with these stubs. */
    g_stub_bps = 512u;
    g_stub_cache_ok = 0;
    assert(!gx9_sd_space(&a, &b) && a == 0u && b == 0u);
    g_stub_cache_ok = 1;
}

static void test_gestures(void)
{
    gx9_lv_gest_t g = { 0 };
    int block = 0;
    gx9_lv_gest_feed(&g, 1, 835, 130, &block); assert(block);
    assert(gx9_lv_gest_feed(&g, 3, 720, 120, &block) == GX9_GEST_TRIG_CTRL);
    gx9_lv_gest_feed(&g, 1, 300, 8, &block);
    assert(gx9_lv_gest_feed(&g, 3, 302, 120, &block) == GX9_GEST_TRIG_NOVA);
    gx9_lv_gest_feed(&g, 1, 820, 300, &block); assert(!block);
    gx9_lv_gest_feed(&g, 1, 16, 220, &block); assert(block);
    assert(gx9_lv_gest_feed(&g, 3, 110, 224, &block) == GX9_GEST_TRIG_PEEK);
}

static void test_drag_snap(void)
{
    gx9_drag_gest_t d = { 0 };
    int block = 0;

    /* 1. Left edge: deadzone -> finger follow -> distance snap open. */
    assert(!gx9_drag_gest_feed(&d, 1, 12, 220, &block) && block && d.zone == GX9_GEST_LEFT_EDGE);
    assert(d.max_span == (u16)(PEEK_X + PEEK_W));
    assert(!gx9_drag_gest_feed(&d, 3, 18, 220, &block) && !d.started);
    assert(gx9_drag_gest_feed(&d, 3, 80, 222, &block) && d.started && d.prog == 68 && d.dirty);
    assert(gx9_drag_alpha_q8(0, 264) == 48u && gx9_drag_alpha_q8(264, 264) == 256u);
    assert(gx9_drag_alpha_q8(132, 264) > 140u && gx9_drag_alpha_q8(132, 264) < 170u);
    assert(gx9_drag_gest_feed(&d, 3, 130, 222, &block) && d.prog == 118);
    assert(gx9_drag_gest_feed(&d, 2, 130, 222, &block) && d.active == 2 && d.snap_open == 1);

    /* 2. Left edge: short pull + slow release -> snap retract. */
    d = (gx9_drag_gest_t){ 0 };
    gx9_drag_gest_feed(&d, 1, 10, 200, &block);
    gx9_drag_gest_feed(&d, 3, 45, 200, &block);
    gx9_drag_gest_feed(&d, 3, 48, 200, &block); /* vx=+3 (<12), prog=38 (<92) */
    assert(gx9_drag_gest_feed(&d, 2, 48, 200, &block) && d.active == 2 && d.snap_open == 0);

    /* 3. Left edge: short pull + fast flick right -> velocity snap open. */
    d = (gx9_drag_gest_t){ 0 };
    gx9_drag_gest_feed(&d, 1, 10, 200, &block);
    gx9_drag_gest_feed(&d, 3, 26, 200, &block);
    gx9_drag_gest_feed(&d, 3, 50, 200, &block); /* vx=+24 (>=12), prog=40 (>=20) */
    assert(gx9_drag_gest_feed(&d, 2, 50, 200, &block) && d.active == 2 && d.snap_open == 1);

    /* 4. Left edge: vertical drag cancels without false trigger. */
    d = (gx9_drag_gest_t){ 0 };
    gx9_drag_gest_feed(&d, 1, 14, 200, &block);
    assert(!gx9_drag_gest_feed(&d, 3, 18, 280, &block) && d.active == 0 && d.zone == GX9_GEST_NONE);

    /* 5. Right Battery/EV strip: finger follow + flick back retract + single-sample fast flick. */
    d = (gx9_drag_gest_t){ 0 };
    gx9_drag_gest_feed(&d, 1, 835, 130, &block); assert(block && d.zone == GX9_GEST_RIGHT_EDGE);
    assert(d.max_span == (u16)(UI_SCR_W - CC_X));
    gx9_drag_gest_feed(&d, 3, 700, 132, &block); assert(d.started && d.prog == 135);
    gx9_drag_gest_feed(&d, 3, 720, 132, &block); /* flick back right vx=+20 while prog=115<240 -> retract */
    assert(gx9_drag_gest_feed(&d, 2, 720, 132, &block) && d.active == 2 && d.snap_open == 0);
    d = (gx9_drag_gest_t){ 0 };
    gx9_drag_gest_feed(&d, 1, 840, 120, &block);
    assert(gx9_drag_gest_feed(&d, 2, 760, 124, &block) && d.active == 2 && d.snap_open == 1); /* 1-sample flick */

    /* 6. Right Panasonic native Fn zone (y>=200): NEVER grabbed. */
    d = (gx9_drag_gest_t){ 0 };
    assert(!gx9_drag_gest_feed(&d, 1, 835, 280, &block) && !block && d.active == 0);

    /* 7. Top edge: downward shade finger follow + distance/velocity snap + snap step convergence. */
    d = (gx9_drag_gest_t){ 0 };
    gx9_drag_gest_feed(&d, 1, 420, 16, &block); assert(block && d.zone == GX9_GEST_TOP_EDGE && d.max_span == 480);
    gx9_drag_gest_feed(&d, 3, 422, 190, &block); assert(d.started && d.prog == 174);
    assert(gx9_drag_gest_feed(&d, 2, 422, 190, &block) && d.active == 2 && d.snap_open == 1);
    u32 cur = 0u; for (int s = 0; s < 14 && cur != 480u; s++) cur = gx9_drag_snap_step(cur, 480u); assert(cur == 480u);
    cur = 480u; for (int s = 0; s < 14 && cur != 0u; s++) cur = gx9_drag_snap_step(cur, 0u); assert(cur == 0u);
}

static void test_ctrl_hit(void)
{
    /* Flush 48px pillarbox alignment: left peek x=48..295, right CC x=472..815. */
    assert(PEEK_X == 48u && PEEK_Y == 24u);
    assert(PEEK_X + PEEK_W == 296u && PEEK_X + PEEK_W < CC_X);
    assert(CC_X + CC_W == 816u);

    /* 9 tiles. */
    for (int i = 0; i < 9; i++) {
        gx9_ctrl_hit_t t;
        assert(gx9_ctrl_hit_test((int)CC_X + 55 + (i % 3) * 109, (int)CC_Y + 90 + (i / 3) * 114, &t) &&
               t.kind == CC_HIT_TILE && t.param == i);
    }

    /* Close via left of panel, footer X, and bottom bar controls. */
    gx9_ctrl_hit_t t;
    assert(gx9_ctrl_hit_test((int)CC_X - 9, 100, &t) && t.kind == CC_HIT_CLOSE);
    assert(gx9_ctrl_hit_test((int)CC_X + 240, (int)CC_Y + 440, &t) && t.kind == CC_HIT_CLOSE);
    assert(gx9_ctrl_hit_test((int)CC_X + (int)CC_BAR_X + 10, (int)CC_Y + (int)CC_BAR_Y + 10, &t) &&
           t.kind == CC_HIT_STEP_DEC);
    assert(gx9_ctrl_hit_test((int)CC_X + (int)CC_BAR_X + (int)CC_BAR_W - 10,
                             (int)CC_Y + (int)CC_BAR_Y + 10, &t) && t.kind == CC_HIT_STEP_INC);
    int mid_x = (int)CC_X + (int)CC_BAR_X + 46 + ((int)CC_BAR_W - 92) / 2;
    assert(gx9_ctrl_hit_test(mid_x, (int)CC_Y + (int)CC_BAR_Y + 10, &t) &&
           t.kind == CC_HIT_SLIDER && t.pct == 50);
}

int main(void)
{
    test_capacity();
    test_gestures();
    test_drag_snap();
    test_ctrl_hit();
    puts("PASS capacity, edge gestures, RC3 finger-drag/snap, native Fn and nine tiles");
    return 0;
}
