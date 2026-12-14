Hi,

I'm the maintainer of **FuchaZ/gx9-nova-lab**, an independent card-side payload for the GX9
(RAM-only, no flash writes).

This issue has three parts: **one thing we can help you confirm (#5's half-press stretch)**,
**where our own architecture is stuck**, and **a few questions**.

---

# 1. About #5 (AF half-press stretch): a counter-example from real hardware

**Our LUT pipeline does not have this bug, and we have only ever tested with autofocus lenses.**

This is not "we didn't look": we half-pressed with the menu open and with the menu closed (normal
live view), repeatedly. No stretch, and the colour stayed correct throughout.

**Why we don't hit it**: our LUT does **not** redraw every frame. We write the section
(`image + 0x14E4`) and let the camera's own `0x0403E990` apply it — the payload takes no part in
per-frame composition:

| Step | Value |
|---|---|
| `sec + 0x000` | **leave alone** (keeps the unit 0/1 the firmware put there) |
| `sec[0x004]` | `0x07` (not `0x05` — `0x05` drops the luma Y channel) |
| `sec[0x008]` | `7` (Mode 7) |
| `sec + 0x00C` | 729 × 4 B nodes |
| `sec + 0xB70` | 8-byte signature (monotonic serial; `0x0423c628` compares per unit and **ignores byte 3**) |

**Once that is written we are done**, and every frame after that is drawn by the camera itself.
When you half-press, the camera recomposes live view (AF frame, focus peaking, possibly a
resolution switch) — but because we are **not overlaying anything on each frame**, there is no
window where "our redraw hasn't caught up with the camera's recomposition".

**So my read is**: the stretch in #5 is probably not in the LUT funnel at all, but in the
**live-view overlay/HUD drawing** — if that path caches `w / h / stride`, it will paint with stale
geometry the moment half-press changes the resolution.

Two more things that may be useful:

1. **Muyky already gave a hardware-verified answer to this in #4** — it is the last line of their
   long comment, and #5's body doesn't quote it:
   > `0x047f9e0c` inside `eglSwapBuffers` + writing to uncached `OSD0/OSD1` (`0x19a2c800`/`0x19db0800`)
   > + `dsb sy` also eliminates half-press flicker/stretch on AF lenses.
2. **The firmware's `dcache_clean` at `0x0432688C` ends with `dmb sy` (`f57ff05f`), not `dsb sy`.**
   DMB only orders accesses; it does not guarantee completion. If your blit writes the cached alias,
   consider adding an explicit `dsb sy`.

---

# 2. Where our own architecture is stuck

This section is only about us, but the conclusion may be relevant to you.

Our payload is linked at **`0x00A13000`**, about 62 MiB away from postboot1 — **outside Thumb-2
B.W's ±16 MiB**. So we have to put a 48-byte stub at **`0x03E9F098`** (the padding inside the
official loader slot) and hop through it:

```
firmware (one-time: the bl at 0x8407D030 -> stub 0x03E9F098)
  └─ stub -> blob 0x84758000 -> payload 0x00A13000
```

For comparison:

| | Ours | The other GX9 line (angelevil-code's navv20) |
|---|---|---|
| payload link address | `0x00A13000` | `0x04758000` |
| B.W reachable from the hook | ❌ (~128 MB) | ✅ |
| stub needed | **yes** | no |
| reloaded on every boot | ✅, but the `FUNNEL` patch is a RAM leftover | ✅ |

**We suspect our own "green/blank screen after a soft power cycle" comes from that last row**:
the engine is reloaded, but the swap patch and display state left in RAM from the previous flight
have no "clear on restart" path.

**Question**: does a design that reloads its engine from the card on every boot also re-run on a
**soft-power-cycle wake** (not just a cold start)? If so, does that make this class of leftover
impossible by construction?

---

# 3. Questions

## 3.1 (Most urgent) Uniform green live view after a soft power cycle

**Symptom**: with the menu open, power the camera **off directly** (GX9 is a soft power-off, RAM
survives), then power it back on:

- the live view is a **uniform green**;
- the camera's own OSD (P / STD. / MP4 FHD60p / battery / ±0 / 9999) is **completely normal**;
- the camera's **native menus** (Photo Style etc.) also render fine;
- only the video/live-view plane is green.

**What we have ruled out** (hard data from our card log):

| Suspect | Evidence |
|---|---|
| LUT | `apcalls=0` — the apply was never called |
| OSDOFF | `osdarm=0` (never armed), `osd0=0x10001` (bit0=1, OSD in place) |
| pix_guard | `pix=0` (passed on the first try) |
| UI state | `page=0`, `mode=NAV` (the entry reset took effect) |

We only write OSD0 (`r.front = 0x09A2C800`, cached; the uncached alias is `0x19A2C800`) and
**never write the video plane**.

**Question**: have you seen this shape? Which `image`/`sec` field, or which plane, would need a
reset at entry?

## 3.2 Is `0x0403F31E` really the only one?

We have only confirmed one: `bl 0x0403E990`, original word `0xfb37f7ff`.
But the other line (navv20) reports a second one — **`0x0403F7B6`, a `b.w 0x0403E990`** (tail jump,
LR = `0x0403E07A`) used for playback / auto-review.

**Question**: is that second one present in your `program`? If it only appears on `0x0154`, do you
know which version introduced it?

## 3.3 The full byte layout of `request + 0xB70`

All we know is: monotonic serial, `sig_lo = (ser & 0xFFFFFF) | ('L' << 24)`, and `0x0423c628`
ignores byte 3.

**Question**: what do bytes 0–7 mean in full? And is there a way to **verify on hardware** that
"signature changed → the hardware table really got re-uploaded", other than switching films by eye?

## 3.4 What counts as HOT?

We hook **`0x041B4F6C`** (`record_writer`, the key path). It has 5 call sites and runs once per key
tick — roughly 20–30 times per second.

**Question**: does that frequency count as HOT by your rule? If so, how would you do "filter by key
code" without hooking it?

## 3.5 Cached or uncached?

We write the **cached** `0x09A2C800` and then call the firmware `dcache_clean` (which only reaches
DMB); Muyky writes the **uncached** `0x19A2C800` + `dsb sy`.

**Question**: which does your engine use? If you write uncached, is `dsb sy` mandatory, or is `dmb`
enough?

## 3.6 Long-press DISP and the little "pill" overlay

Our menu is a "freeze the frame" design. As I understand it, yours opens with a **long press of
DISP**, and in live view there is a **small pill-shaped overlay** previewing the active LUT.

**Questions**:
- Is that pill drawn on the `0x0403f31e` capture/live path, or via a separate display-layer hook?
- How does it avoid colliding with the camera's own recomposition (i.e. the other half of #5)?
- What is its draw cadence — every frame, or only when something changes?

## 3.7 Open-source timeline

The README says "NOVAX9 will be fully open-sourced; it opens up in stages for safety".

**Question**: roughly which stage does the film engine / menu layer land in, and is there a rough
timeline? If it stays closed for now, could the **interface/contract** (`request+0xB70` layout, the
`sec` fields, the overlay's drawing contract) be published as a spec on its own? For an independent
port like ours, a spec alone would be worth a lot — and it involves no key material.

---

# 4. What we can give back

1. **Our LR-split implementation at `0x0403F31E`** (`nav_lut_apply_tramp.S` + `nav_lut_img.c`,
   verified on hardware, `apfix=92`);
2. **The full call graph of `record_writer 0x041B4F6C`** (5 call sites writing 4 groups, the 12
   fields `should_publish` checks);
3. **The bit table of the `0x062191A8` key struct** (UP/DOWN/LEFT/RIGHT/MENU/FN2/PLAY/AFAE/DISP/
   MOVIE/DIAL/FN1);
4. **`pix_guard`** (a front-buffer sampling readiness gate) and our **`OSDOFF`** hardware data;
5. If you ever want to weigh "pure RAM patching vs a loader", we can share our whole trail of
   dents — including a real post-mortem of a "card inserted → crash loop" incident.

We will record your answers in our repo and link back here.

Thanks.
