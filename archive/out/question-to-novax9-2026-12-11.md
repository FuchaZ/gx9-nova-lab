# 致 novax9 作者：几个关于 GX9 payload 残留与显示平面写入的问题

> 起草于 2026-12-11。来自 **FuchaZ/gx9-nova-lab**（独立 GX9 移植，卡上 payload，不写 flash）。
> 可直接发到 novax9 issue #4 或新开一个 issue。

---

## 0. 先说明我们是谁、做了什么

我们是 `FuchaZ/gx9-nova-lab`，一条与 novax9 / gx9-nova-menu 平行的 GX9 移植路线：

- 卡上 payload（`GX9LDR.BIN`，只改 RAM），不写 flash、不写 EEPROM；
- 自己实现了 NOVA 菜单（11 页）、LUT 页 + apply、常驻键钩子、安全闸门、CJK 字体；
- **LUT 回放门控**：在 `0x0403F31E` 的 apply 入口按 LR 分流——
  `lr & ~1 == 0x0403E07A`（回放/固定图像）时把 section 恢复原厂，
  `0x0403F322`（dispatcher）时正常写 `flags=0x07`。真机日志 `apfix=92` 验证过。

我们在 Muyky 的评论里看到你们已经把 `0x0403f31e` 作为唯一漏斗，并且引用了我们的 issue #1。
非常感谢——你们的 `DEVELOPER.md` "Where to start" 和 `SAFE_RULE` §5 写得比我们自己的文档还清楚。

下面是五个具体问题，都是我们**已经踩过或正在踩**的坑。如果你们有数据，能省我们几轮真机。

---

## 1. `0x0403f31e` 到底有几个 apply 入口？

- Muyky 说：全固件**只有一个** LUT3D 漏斗 `0x0403f31e`（`bl 0x0403e990`，`0xfb37f7ff`）。
- 但另一条线（angelevil-code 的 navv20）说：除了 `0x0403F31E` 的 `bl`，还有一条
  **`0x0403F7B6` 的 `b.w 0x0403E990`**（尾跳，LR = `0x0403E07A`），用于"回放/自动回看"。

**问题**：你们的 `program`（`MC282.upd` / `MC282e.upd`）里是几条？如果两条，第二条在你们的
`GX9__V15.bin`（`0x0151`）里也存在吗？还是只在 `0x0154` 才有？

这直接决定我们的回放门控是否要保留 LR 判断。

---

## 2. `SAFE_RULE` §5 的"OSD plane-enable"具体指什么？

你们写：

> Never write display-compositor / OSD plane-enable or IBIS-related registers. These can trigger a
> boot/restart loop.

我们有一个 `OSDOFF=1` 的功能：通过 hook 改 display record 的 `v[8]`（LCD 输出），把相机自己的
OSD 平面关掉。它工作正常，但我们**无法判断这算不算你们说的"plane-enable"**。

**问题**：
- 你们判断"plane-enable"的依据是什么？（寄存器地址？结构体字段？写 0 vs 写 1 的方向？）
- 通过 hook 修改记录字段（而不是直接写 MMIO 寄存器），算不算踩线？
- 有没有一个"安全写入白名单/黑名单"可以分享？

---

## 3. 软关机不清 RAM：你们怎么处理 payload 残留？

GX9 是软关机（RAM 不清）。我们的场景：

1. 菜单打开时**直接关机**（不按 Fn2），载荷的 swap hook、keyfilter、OSDOFF 都留在 RAM；
2. 重新开机，payload 重新加载，`entry()` 运行；
3. 我们把 `ui_ready`/`ui_page`/`PG` 重置了（否则白屏），但**仍会花屏**（彩色竖条纹）。

日志里有一个硬证据：`pixz=1214`，但我们的采样函数只可能返回 0..8——说明 `.bss` 有越界写，
把 `pix_guard.c` 的 static 覆盖了。

**问题**：
- 你们的 payload 有没有一张"`entry()` 必须重置的 static 清单"？（`ui_*`、`gfx` 的 band buffer、
  显示记录、LUT section、签名……）
- 你们有没有遇到过"关机 → 重启 → 花屏/白屏"？如果有，根因是什么？

---

## 4. `request+0xb70` 签名：byte 3 的坑怎么处理？

Muyky 给出的是：单调 serial，`sig_lo = (ser & 0xFFFFFF) | ('L' << 24)`，byte 3 被 `0x0423c628` 忽略。

**问题**：
- 你们的 `code/` 骨架里已经实现了吗？还是仍在用常数？
- 你们怎么验证"签名变化 → 硬件表真的重新上传"？（除了 live view 切 film 的肉眼判断）
- 有没有 `0xb70` 的完整字节布局（byte 0-7）可以分享？

---

## 5. `0x041c7e80` 是 HOT，我们的 `0x041B4F6C` 算不算？

你们把 stills builder `0x041c7e80` 标为 HOT（per-frame），明确说不要 trampoline。
我们 hook 的是 `0x041B4F6C`（record_writer，键路径），它被 5 个调用点、每个键 tick 调用一次。

**问题**：
- 你们判断 HOT 的方法是"调用点数量"、"每帧调用"还是"实测频率"？
- 一个每键 tick 调用一次的函数（约 20–30 次/秒），在你们的判据里算 HOT 吗？
- 如果算，你们会怎么在不 hook 它的情况下做到"按码过滤"？

---

## 6. 我们能回报什么

如果你们愿意继续合作，我们可以提供：

1. **`0x0403F31E` 的 LR 分流实现**（我们的 `nav_lut_apply_tramp.S` + `nav_lut_img.c`，真机 `apfix=92`）；
2. **`record_writer 0x041B4F6C` 的完整调用图**（5 个调用点写 4 组，`should_publish` 的 12 个字段）；
3. **`0x062191A8` 键结构的位表**（UP/DOWN/LEFT/RIGHT/MENU/FN2/PLAY/AFAE/DISP/MOVIE/DIAL/FN1）；
4. 我们的 `pix_guard`（front buffer 采样）和 `OSDOFF` 的真机数据。

---

## 附：我们当前的待解问题（供参考）

| 项 | 状态 |
|---|---|
| 关机重启白屏 | `ui_reset` 后变成花屏，`pixz=1214` 指向 `.bss` 越界 |
| 花屏（彩色竖条纹） | cached `0x09A2C800` + `dcache_clean` vs Muyky 的 uncached `0x19A2C800` + `dsb sy` |
| LUT 回放 | 我们按 LR 分流；Muyky 说不需要 |
| 加载速度 | 已从 10 s 降到 ~5 s（`SETTLE=3000`） |

如果你们在 `0x19A2C800`（uncached）上有更多细节，我们会优先验证——这可能是花屏的直接原因。

谢谢。
