# Reply draft for novax9 issue #5 (AF half-press stretch/flicker)

> 起草于 2026-12-11。来自 **FuchaZ/gx9-nova-lab**。
> 可直接发到 `hoangphi01/novax9` issue #5。英文版在下，中文说明在上。

---

## 中文说明（给你看的）

我们能提供的帮助有三层：

1. **Muyky 已经在 issue #4 的附注里给了这个问题的解法**，但那条附注埋在 #4 的长回复末尾，
   issue #5 的正文里没有引用。这是最有价值的一条。
2. **我们刚踩过同一个坑并定位了根因**：固件的 `dcache_clean`（`0x0432688C`）结尾是 `DMB`
   不是 `DSB`，写 cached 别名后显示侧（uncached）可能读到未完成的写。这与 Muyky 说的
   `dsb sy` 是同一件事。
3. **我们的 `pix_guard`**（front buffer 采样就绪检测）和 **`swap hook`**（每帧抑制 + 重绘）
   可以提供另一种思路：不去追相机的重合成，而是**在每次 exchange 前确认 buffer 真的可画**。

注意：我们的方案是**冻结画面**（抑制 swap），不是 novax9 的实时 LUT，所以不能直接照搬，
但 `DSB`/`pix_guard` 这两条是通用的。

---

## English reply (ready to post)

Hi — I'm from **FuchaZ/gx9-nova-lab**, the independent GX9 RAM-only port you credited in
`DEVELOPER.md`. Our approach is different from NOVAX9's (we *freeze* the frame instead of
re-grading every exchange), so I can't hand you a drop-in fix. But there are three things that
may save you a hardware round-trip.

### 1. Muyky already answered this in issue #4 — it just isn't linked here

At the very end of their long comment in #4 (2026-12-11 12:33Z), after the LUT funnel write-up:

> *(Re: Issue #5 AF half-press flicker: moving the live-view chip blit to `0x047f9e0c` inside
> `eglSwapBuffers` and writing offscreen-rendered pixels to uncached `OSD0/OSD1` at
> `0x19a2c800`/`0x19db0800` + `dsb sy` also eliminates half-press flicker/stretch on AF lenses.)*

That is a hardware-verified answer to exactly the symptom you describe, and it is not mentioned
anywhere in #5's body. Worth pinning/quoting before anyone re-derives it.

### 2. The `DMB` vs `DSB` trap — we just hit it and measured it

While chasing a colour-bar corruption on our own port we disassembled the firmware's
`dcache_clean` at **`0x0432688C`** (the function `plat_flush` calls). It ends with:

```
843268b4  mcr 15,0,r4,cr7,cr10,{1}   @ DCCMVAC per 64 B line
843268c4  f57ff05f  dmb sy           @ DMB -- ordering only, NOT completion
```

**`DMB` does not guarantee the write has reached memory.** The panel reads the same physical
buffer through the **uncached alias** (`0x19A2C800` vs the cached `0x09A2C800`), so a band can be
latched half-updated. If your live-view blit writes the cached alias and relies on the firmware
clean, you need an explicit `dsb sy` after it — exactly what Muyky's note says.

We now wrap every display flush as `plat_flush(...); __asm__ volatile("dsb sy" ::: "memory");`
and the corruption changed character immediately (colour bars → a different, more stable failure),
which is what pointed us at the pipeline underneath.

### 3. A cheap "is this buffer actually paintable?" gate

If the stretch is a *geometry* change on half-press rather than a colour problem, it may help to
gate the redraw on the buffer's content instead of on a frame counter. Ours samples 8 words spread
across the frame and refuses to compose when the buffer is all-zero / all-0xFF / all-identical /
has no legal alpha byte — then retries next exchange and un-hooks after a bounded number of tries.
That turns "we painted into a buffer the camera was resizing" into "we waited one exchange".

The predicate is small and platform-neutral; happy to paste it if useful.

### What we cannot answer

We don't have an AF lens either, and our payload never re-grades per exchange — so we can't
confirm whether the stretch is the resolution switch, the AF-frame recomposition, or a
double-buffer index change. Muyky's `0x047f9e0c` / `eglSwapBuffers` answer is the only
hardware-verified data point I'm aware of.

### One thing we would like to ask back

Our port currently has a post-power-cycle failure we haven't licked: after shutting the camera down
**with the menu open** (soft power-off, RAM survives), the next boot sometimes shows a uniform
green live-view while the camera's own OSD and native menus render fine. LUT is provably not
involved (`apcalls=0`), `OSDOFF` never armed (`osdarm=0`, `osd0=0x10001`), `pix_guard` passed.
If you (or @Muyky) have seen this shape and know which `image`/`sec` field or which plane needs a
reset at `entry()`, that would help us a lot — we'd document it in our repo and link it here.

Thanks for keeping the capture-path write-up public; it's the clearest GX9 document any of us has.
