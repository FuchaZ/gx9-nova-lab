# 给 novax9 的独立 issue 草稿（中文版）

> 起草于 2026-12-11。来自 **FuchaZ/gx9-nova-lab**。
> 你看完确认后，我翻成英文发成一个新 issue。

---

## 建议标题（英文，发的时候用）

`Questions from an independent GX9 port: power-cycle green screen, the two LUT funnels, and the uncached OSD path`

---

## 正文

你好，

我是 **FuchaZ/gx9-nova-lab** 的维护者，一条独立的 GX9 卡上 payload 移植线（只改 RAM，不写 flash）。
你们在 `DEVELOPER.md` 里致谢过我们的 issue #1，我们也在 #4 里看到了 Muyky 的回复。

我们的方案和 NOVAX9 不一样：**冻结画面 + 菜单**，不是实时重绘。所以我们遇到的问题也不完全一样。
下面六个问题，都是我们**自己卡住**的地方；如果你们或 Muyky 有数据，能省我们几轮真机。

---

### 问题 1（最紧急）：软关机重启后的均匀绿色取景

**现象**：菜单打开时**直接关机**（GX9 软关机，RAM 不清），重新开机后：

- 取景画面变成**均匀的绿色**；
- 相机的 OSD（P / STD. / MP4 FHD60p / 电量 / ±0 / 9999）**完全正常**；
- 相机的**原生菜单**（Photo Style 等）也能正常显示；
- 只有 video/取景平面是绿的。

**我们排除掉的**（都是日志里的硬数据）：

| 嫌疑 | 证据 |
|---|---|
| LUT | `apcalls=0`，apply 从头到尾没调用 |
| OSDOFF | `osdarm=0`（未 arm），`osd0=0x10001`（bit0=1，OSD 在位） |
| pix_guard | `pix=0`（首次通过） |
| UI 状态 | `page=0`、`mode=NAV`（entry 重置生效） |

**我们的 payload 只写 OSD0**（`r.front=0x09A2C800`，cached；uncached 别名是 `0x19A2C800`），
**从不写 video 平面**。

**问题**：你们有没有见过这个形状？是哪个 `image`/`sec` 字段、或者哪个平面需要在 `entry()` 重置？
（我们不要求你们复现，只要"见过/没见过 + 方向"就够。）

---

### 问题 2：`0x0403f31e` 到底几条入口？

- Muyky 说：全固件**只有一个** LUT3D 漏斗 `0x0403F31E`（`bl 0x0403E990`，`0xfb37f7ff`）。
- 但另一条线（angelevil-code 的 navv20）说：还有一条 **`0x0403F7B6` 的 `b.w 0x0403E990`**
  （尾跳，LR = `0x0403E07A`），用于回放/自动回看。

**问题**：你们的 `MC282.upd`（`0x0151`）里有几条？如果只有一条，第二条是 `0x0154` 才有的吗？
这决定我们的回放门控（我们按 LR 分流）是否要保留。

---

### 问题 3：`request+0xb70` 的完整字节布局

Muyky 给的是：单调 serial，`sig_lo = (ser & 0xFFFFFF) | ('L' << 24)`，byte 3 被 `0x0423c628` 忽略。

**问题**：
- byte 0–7 的完整含义是什么？（我们想照抄，但不想踩 byte 3 的坑）
- 你们 `code/` 骨架里的 `candidate_signature()` 是怎么实现的？
- 有没有办法在真机上**验证**"签名变化 → 硬件表真的重新上传"（除了肉眼切 film）？

---

### 问题 4：HOT 的判定标准

你们把 stills builder `0x041c7e80` 标为 HOT（per-frame），明确说不要 trampoline。
我们 hook 的是 **`0x041B4F6C`**（`record_writer`，键路径），被 5 个调用点、每个键 tick 调用一次。

**问题**：
- 你们判断 HOT 的依据是"调用点数量"、"每帧调用"还是"实测频率"？
- 一个每键 tick 调用一次（约 20–30 次/秒）的函数，在你们的判据里算 HOT 吗？
- 如果算，你们会怎么在不 hook 它的情况下做到"按码过滤"？

---

### 问题 5：cached 还是 uncached？

- 我们写 **cached** `0x09A2C800`，然后用固件的 `dcache_clean`（`0x0432688C`）。
- Muyky 写 **uncached** `0x19A2C800` + `dsb sy`。

我们反汇编了 `0x0432688C`，发现它结尾是 **`dmb sy`（`f57ff05f`）**，不是 `dsb sy`。
我们现在在每个显示 flush 后面补了 `dsb sy`，现象立刻改变（从彩色竖条变成另一种失败形态）。

**问题**：
- 你们最终用的是 cached+DSB，还是 uncached？为什么？
- 如果写 uncached，`dsb sy` 是必须的吗？还是 `dmb` 就够？
- 有没有遇到过"写 cached + clean 后，显示读到半更新的 band"？

---

### 问题 6：NOVAX9 的开源计划

我们注意到你们的 `code/` 只放了 capture-path 的骨架（`hook_skeleton.c`、`preimage.h`、`sim_check.py`），
`DEVELOPER.md` 和 `SAFE_RULE.md` 也说"密钥、flash/boot 内部、完整源码保持私有"。

**问题**（纯好奇，不催）：
- 你们有没有计划把 film engine / 菜单层也开源？还是长期保持"骨架公开、核心私有"？
- 如果有时间表，大概是什么时候？
- 如果不开源，有没有可能把**接口/契约**（比如 `request+0xb70` 的布局、`sec` 的字段）
  单独公开成一份 spec？对我们这种独立移植线会很有用。

我们理解安全上的顾虑（密钥、刷机路径确实不该公开），所以这个问题没有压力。

---

## 我们能回报的

如果你们愿意继续合作，我们可以提供：

1. **`0x0403F31E` 的 LR 分流实现**（我们的 `nav_lut_apply_tramp.S` + `nav_lut_img.c`，
   真机 `apfix=92` 验证过）；
2. **`record_writer 0x041B4F6C` 的完整调用图**（5 个调用点写 4 组，`should_publish` 的 12 个字段）；
3. **`0x062191A8` 键结构的位表**（UP/DOWN/LEFT/RIGHT/MENU/FN2/PLAY/AFAE/DISP/MOVIE/DIAL/FN1）；
4. **`pix_guard`**（front buffer 采样就绪检测）和 **`OSDOFF`** 的真机数据。

我们会在自己的仓库里记录你们的回复，并回链到这里。

谢谢。
