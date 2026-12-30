## 0. On the spec first

I went through `CAPTURE-LUT-SPEC.md` against our implementation. **Four items match byte for byte, one needs a hardware A/B**:

| spec | ours | result |
|---|---|---|
| `sec+0x00` unit: 0=live, 1=stills, leave alone | our apply never writes it | ✅ |
| `sec+0x04` flags: `0x07` = Y+Cb+Cr, `0x05` drops Y | CFG `LUTFLAGS` defaults to `0x07`; the older path hard-coded `0x05` | ⚠️ pure-luma A/B queued (§5) |
| `sec+0x08` mode = 7 | 7 | ✅ |
| `sec+0x0C` 729 nodes, `y \| cr<<16 \| cb<<22` | same packing | ✅ |
| `sec+0xB70`: bytes 0-2 serial, byte 3 `'L'` not compared, `u16@4 = 0x5800\|serial[31:24]`, `u16@6 = 0x4c33`, comparator `0x0423c628`, cache `0x06359738[unit]` | `sig_write()` is **identical** | ✅ |
| HOT: never `0x04230a02` (~1236/s), `0x041c7e80`; 20–30 Hz borderline | our `0x041B4F6C` is exactly that case | ✅ our per-key filter is blessed by your rule |

**3.2, one measurement from our side.** You say the second site is `0x0403F7B6` (`b.w`, `LR = 0x0403E07A`), playback / auto-review. We found the same thing from the opposite direction: after splitting the apply hook by `LR`, the call count for `LR = 0x0403E07A` went from 2 to 22 during playback (our `apbw` field), and that path uses a different image slot (`apsec`: slot 0 → slot 6). On that path we restore `flags/value/mode` to the firmware values (**never touching `sec+0x00`**); on hardware that gives `apfix=92`, review shows the original colour, live view still has the LUT. So spec §2 and our measurement are the same thing, confirmed from the LR side.

**3.5, we have a counter-example that supports your `dsb sy` conclusion.** We originally only called the firmware `dcache_clean` (ends in `dmb sy`). Power off and on again → corrupted frame. After adding an explicit `dsb sy`, the corruption disappeared — but **turned into a uniform green frame** (§2 below). So the DMB gap is not theoretical; it has a reproducible consequence on our side.

**3.6, your diagnosis matches our data.** Our menu is a "freeze the current frame" design and does not overlay per frame, so we never had the half-press stretch. You confirmed the pill goes through a separate display-layer hook (VD / vsync tail) and caches `stride/w/h` — that explains #5 exactly. Re-latching geometry is the right fix.

---

## 1. Give-back 1: the `0x062191A8` key struct bit table

Full chain, all byte-level, official 1.5 `program` dump:

```
GPIO / ADC raw values
  ├─ +0x1E → decoder 0x841B57A2 → PLAY (0x100)
  ├─ +0x20 → decoder 0x841B57E2 → Fn1(0x80000) / DISP(0x800) / AE(0x400) / 0x4000(unrecorded)
  ├─ +0x22 → decoder 0x841B5830 → UP(0x08) / DOWN(0x10) / RIGHT(0x20) / LEFT(0x40)
  └─ +0x1B / +0x1C → GPIO status bits (0x7F094040 / 0x7F091000, not through record)
reference table: flash 0x83F19000 + 0x1AE..0x1B4, hit window (adc - ref + 0x38) <= 0x70
```

Merged mask bits (`key+0x00`):

| key | bit | evidence |
|---|---|---|
| half-press shutter | `0x01` | upstream `plat.h` `K_HALF` |
| UP / DOWN / RIGHT / LEFT | `0x08` / `0x10` / `0x20` / `0x40` | `0x841B5830` decode |
| Fn2 | `0x80` | upstream `plat.h` |
| PLAY | `0x100` | `0x841B57A2` decode |
| AF/AE | `0x400` | `0x841B57E2` + range map `0x841B60F8` |
| DISP | `0x800` | `0x841B57E2` decode |
| MENU/SET | `0x1000` | `0x841B541A` (`r6` bit24 → `movw r0,#0x1000`) |
| MOVIE | `0x2000` | upstream `plat.h` |
| DIAL | `0x8000` | upstream `plat.h` (may be bit26 on GX9, unverified) |
| Fn1 | `0x80000` | `0x841B57E2` decode |

AE has a separate range map (`0x841B60F8`, not an ADC ladder):

```
r1 = adc - 0x14B
if (r1 <= 0x70) return 0x400    // AE
return 0
```

**The power switch does not go through record**: `key+0x1B` (`0x7F094040` bit4) and `key+0x1C` (`0x7F091000+0x10` bit2). That is why muting the key publisher kills power on/off, while clearing bits in the mask does not.

---

## 2. Give-back 2: `record_writer 0x041B4F6C` call graph

The record lives at `0x062191F8` (= `key+0x50`, `0x54` B), 4 groups × 4 fields:

| offset | group | field |
|---|---|---|
| `+0x00` | A | current merged mask |
| `+0x04 / +0x08 / +0x0C` | A | new press / held / released |
| `+0x10 / +0x14 / +0x18 / +0x1C` | B | current / new / held / released (dial + `0x200` + `0x1000`) |
| `+0x20 / +0x24 / +0x28 / +0x2C` | C | current / new / held / released (`key+0x08` map) |
| `+0x30 / +0x34 / +0x3C` | — | status word 1 / status word 2 / command-key mask copy |
| `+0x44 / +0x48 / +0x4C / +0x50` | D | current / new / held / released (command keys) |

`should_publish 0x841B4F22` checks only the "new / held / released" fields of the 4 groups, 12 in total, **not `+0x00`**:

```
+0x04 +0x08 +0x0C   +0x14 +0x18 +0x1C
+0x24 +0x28 +0x2C   +0x48 +0x4C +0x50
```

**There are only two `strd` instructions that write the record** (`0x841B4FEC`):

```asm
841b4fec: strd r1, r7, [r0]       ; [rec+0x00]=mask  [rec+0x04]=new_press
841b4ff0: strd r4, ip, [r0, #8]   ; [rec+0x08]=held  [rec+0x0C]=released
841b4ff4: pop.w {r4,r5,r6,r7,r8,pc}
```

The 5 call sites (all in the same function body):

| call site | group | mask source | table |
|---|---|---|---|
| `0x841B5438` | A | `r6` raw mask | `mgr+0x140` (`0x05ECADA0`) |
| `0x841B544A` | A | `r6` | `mgr+0x50` (`0x05ECACB0`) |
| `0x841B5458` | C | `key+0x08` map | `mgr+0x280` (`0x05ECAEE0`) |
| `0x841B5468` | B | dial + `0x200` + `0x1000` | `mgr+0x230` (`0x05ECAE90`) |
| `0x841B5478` | D | `[key+0x3C]` | `mgr+0x3E0` (`0x05ECB040`) |

Table entries are 0x10 B: `[u32 mask][u32 suppress][u16 delay][u16 repeat][u16 count][u16 state]`, built at runtime inside `mgr 0x05ECAC60` (**we did not find the init data block either** — that is the one open link).

**One correction that may be useful to you**: if you clear only `record+0x00` the way navv19 does, `should_publish` never sees it — it looks at the 12 fields from `+0x04`. Worse, `+0x00` is the *input* to `record_writer` (`r4 = [r0]`, `new = r1 & ~r4`), so clearing it makes every held key look like a new press on the next frame. Filter at the mask level (`r1`) or clear `+0x04/+0x08/+0x0C` of the relevant group.

---

## 3. Give-back 3: `pix_guard` and `OSDOFF`

### 3.1 `pix_guard` (front-buffer readiness gate)

Our corruption root cause: the GX9 soft power-off **does not clear RAM**, so the payload and the swap hook survive; on the next boot the hook takes over before display init and composes with the previous flight's `front/back/stride`.

`pix_guard` samples the front buffer before painting:

```c
static u32 front_looks_like_pixels(u32 base, u32 stride)
{
    u32 extent = (SCR_H - 1) * stride + SCR_W * BYTES_PX;
    u32 step = (extent / SAMPLES) & ~3;
    u32 first = p_peek32(base);
    u32 alpha_ok = 0, zero = 0, ones = 0, uniform = 0;
    for (i = 0; i < SAMPLES; i++) {
        u32 v = p_peek32(base + i * step);
        u32 alpha = v & 0xFF;
        if (alpha == 0 || alpha == 0xFF) alpha_ok++;
        if (v == 0) zero++;
        if (v == 0xFFFFFFFF) ones++;
        if (v == first) uniform++;
    }
    if (zero == SAMPLES || ones == SAMPLES) return WHY_PIX;
    if (alpha_ok * 100 < SAMPLES * ALPHA_PCT) return WHY_PIX;
    if (uniform == SAMPLES) return WHY_PIX;
    return 0;
}
```

Retry every 200 ms for up to 15 s; on timeout fail closed (`unhook()` + restore OSD), never paint a corrupted frame.

Hardware data: after porting, `pix=0` **passed on the first try** (runs 4/5/7) and the corruption stopped. Power-off/on still gives a green frame (§4). Log fields `pix_zero/pix_ones/pix_alpha/pix_uniform/pix_tries` follow the upstream names.

One **trap worth knowing**: our `pixz` field once logged `1214`, while `pix_guard_zero()` can only return 0..8 — that points at a `.bss` overrun. If you have a similar counter, add an assertion.

### 3.2 `OSDOFF` hardware data

| item | value |
|---|---|
| we write the OSD0 **cached** alias | `0x09A2C800` (uncached `0x19A2C800`) |
| status field | `osd0 = 0x10001` (bit0=1, OSD in place) |
| effect | level gauge / histogram disappear inside the menu; OSD outside the menu is normal |
| side effect | `nav_release()` restores OSD; `nav_reopen()` must **re-install** OSDOFF or it gets covered again (we hit this) |
| we never write the video plane | — |

---

## 4. Give-back 4: a full "insert card → crash loop" post-mortem, with three flash-route bugs

This is the part we most want to trade — **we went the flash route and hit three walls**.

### 4.1 Our architecture (different from yours)

```
flash 0x8407D030 = bl 0x03E9F000 (152 B stub)
  └─ stub → blob 0x84758000 → payload 0x00A13000
```

Our payload links at `0x00A13000`, `0x0407D030 - 0x00A13000 = 0x0366A030` ≈ **54 MiB** away —
outside Thumb-2 `B.W`'s ±16 MiB. Hence the stub. Your `0x04758000` is inside reach, one `bl` to `0x847E0000`.

`0x8407D030` sits in an event callback at `0x8407CF78`:

```asm
0x8407D02A  bl 0x84179D06        ; fetch event → r0 = event code
0x8407D02E  movs r1,#1
0x8407D030  bl 0x8407C8EE        ; ★ the instruction we replace
0x8407D034  mov sl,r0            ; return value feeds the state machine (0/0x4A/0xF/...)
```

**The return value is an event code the state machine depends on**, so the loader must tail-call the original, not `bx lr`. Your `0x8407D06A` is presumably the same shape (`bl`, return value used).

### 4.2 Bug 1: moving the hook to `0x8407CF9A` → crash on card insert, boot loop

`0x8407CF9A` is **before the first message fetch of the media task loop**, when the filesystem is not mounted yet:

```asm
0x8407cf9a  bl #0x841bd448     ; original
            ↓
0x8407cf9a  bl #0x84758000     ; fs_open("a:\GX9LDR.BIN") → crash
```

Symptom: fine without a card; insert a card in any mode → crash and reboot loop; swapping cards or wiping the card root changes nothing.
**The crash is "media task + card"**: PC storage mode (`04DA:2372`) inserts a card fine because the media task is not running.

Recovery: card root = official `MC282.upd` → pull the battery for 2 min → three-key **↑** (`AF/AE + PLAY + ↑`) cold start → the card is mounted *before* `program` starts, so "FS not ready" no longer exists → the playback updater then flashes a higher-version package. (`↓` never worked on our body.)

### 4.3 Bug 2: every RAM-level workaround fails

| attempt | result | why |
|---|---|---|
| patch the loader's literal to fake `status` | reverted | the loader reads `&status`, not the literal |
| write `status[0x14] = 1` directly | write succeeds, reads back 1, lost when the media task starts | `0x9c` writes D-cache only; media-task start flushes D-cache |
| gate patch (three-key gate literal) | works | the gate is read **early in boot**, before any cache flush |

Conclusion: RAM workarounds only work for data read early in boot; anything read after the media task starts needs the uncached alias (we did not verify) or a flash change.

### 4.4 Bug 3: moving the load from "event callback" to "task creation" (task model) — the event source does not change

We tried hooking at media-task creation. Behaviour identical: still only "take a photo" (media type 0/2) triggers the load. `0x8407D030`'s trigger is the **media type 0/2 branch**, not task start.

### 4.5 Five lessons (maybe useful for your docs)

1. **A hook site must guarantee "filesystem ready"** — and that condition belongs in the site checklist.
2. **Crash analysis runs both ways**: not just "how do I stop it crashing", but "how do I make FS ready before the hook".
3. **Do not put experimental code in irreversible media**: flash holds one-time infrastructure only; anything iterated lives on the card.
4. **Change one variable at a time**: version byte, card root, public key, policy — separately.
5. **Process state is not a verdict**: 25%, dialogs, the AF lamp are all process; a read-only check in service mode after reboot is the verdict.

---

## 5. The A/B we are running now (0x07 vs 0x05)

Following your spec §3: a **pure-luma negative** table (Y' = 1 − Y, Cb/Cr identity), `LUTFLAGS=0x07` and `0x05`, one JPEG each, inspected on a computer.

- `0x07` gives a negative, `0x05` gives nothing → your bit1 = luma rule holds on our body;
- both give a negative → the flag semantics differ on the GX9, and we will send the data back.

Results in a follow-up comment.

---

## 6. What we would like to ask you (flash / loader route)

In order of importance. **No source needed — behaviour descriptions or war stories are enough**:

1. **Why `0x8407D06A` instead of `0x8407D030`?** What is its trigger condition (also the media type 0/2 branch)? Does your card payload also need "insert card, take one photo" before it loads? If not, where is the trigger?

2. **What is the filesystem state when `0x8407D06A` runs?** Does your 352 B loader detect or retry "FS not ready"? Have you ever hit our insert-card crash?

3. **The loader's return path**: is the original instruction at `0x8407D06A` a `bl`? Is its return value used by the state machine? Do you tail-call the original, or jump and never return? On failure (read error / bad header / checksum) how do you fall back? Is there a "hold a key to skip the loader" safe mode?

4. **`GXLD` header fields**: magic, size, entry (+0x0C), checksum/version? Is the `0x80000` cap a RAM constraint? What happens if a payload exceeds 512 KiB?

5. **How do you handle a payload that is too far away (> ±16 MiB)?** Any recommended low-address landing zone? Is there another hole near `0x04758000`?

6. **Delta packages**: your `MC282.upd` is a full 102 MB image. Have you ever shipped a few-hundred-byte diff package? Any traps with the version word, CRC, or the signing chain? (We built a 225 B diff package at `0x0154`.)

7. **policy `0x03F1801A` semantics**: besides "accept unsigned packages", what else does it affect (version gate / region / rollback)? Do you require `policy=1` because your signing chain differs, or for another reason?

8. **Soft wake**: does your loader re-run on a soft power cycle (power-off that does not clear RAM)? If it does, do you reset display / LUT state before re-running? **Our green frame lives on exactly this path**: the engine reloads, but the swap patch and display state in RAM are leftovers from the previous flight.

9. **Site safety checklist**: before hooking a function, what do you check (FS ready / stack headroom / IRQ context / cache / return-value contract)? Is there a written checklist?

---

## 7. More on the green frame (3.1)

You suggested looking at plane-enable, or at a `sec`/image field left half-set across the wake, and resetting it at entry. Our exclusion data (hardware log):

| suspect | evidence |
|---|---|
| LUT | `apcalls=0` (apply never called) |
| OSDOFF | `osdarm=0` (never armed), `osd0=0x10001` (bit0=1, OSD in place) |
| pix_guard | `pix=0` (passed first try) |
| UI state | `page=0`, `mode=NAV` (entry reset applied) |

Symptom: **only the video / live-view plane is uniformly green**; the camera's own OSD and native menus are perfect. We only write OSD0 and never the video plane.

If your entry reset includes a "re-enable the video plane" or "clear unit/plane bits in the image struct" step, could you describe the order? This is our only P0 with no direction at all.

---

## 8. Other

- We agree with staged open-sourcing. A contract-first document like `CAPTURE-LUT-SPEC.md` helps us more than source would — it is directly usable.
- No changes to suggest for your page/doc layout yet; if you ever reorganise `contrib`, we are happy to turn the four items above into citable sections.
- Every claim on our side has a hardware log or byte-level evidence; the repo is `FuchaZ/gx9-nova-lab`, with an evidence level on each address.
