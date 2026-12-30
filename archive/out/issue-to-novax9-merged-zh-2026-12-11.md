# 给 novax9 的独立 issue（合并版 · 中文草稿）

> 起草于 2026-12-11。来自 **FuchaZ/gx9-nova-lab**。
> 你确认后我翻成英文，作为**一个独立 issue** 发出去（不拆成多条）。

---

## 建议标题（英文，发的时候用）

`From an independent GX9 port: a hardware data point for the AF half-press stretch, plus six questions back`

---

## 正文

你好，

我是 **FuchaZ/gx9-nova-lab** 的维护者——就是你们在 `DEVELOPER.md` 里致谢的那条独立 GX9 卡上 payload 线
（只改 RAM，不写 flash、不写 EEPROM）。

这份 issue 分三部分：**我们能帮你们确认的一件事（#5 的半按拉伸）**、**我们想请教的六件事**、
以及**我们能回报的东西**。

---

# 一、关于 #5（AF 半按拉伸）：我们有一个反向的实测数据

## 1.1 我们的管线没有这个 bug

先说结论：**我们的 LUT 管线下没有半按对焦拉伸/闪烁，而且我们一直是在自动对焦镜头下测的。**

我们不是"没测到"，是反复测过：菜单打开时半按、菜单关闭后取景半按，都没有出现你们描述的拉伸。
颜色也一直是正确的。

## 1.2 为什么我们没踩到

我们的 LUT **不靠每帧重绘**。做法是：把 LUT 写进相机的 section（`image + 0x14E4`），
让相机自己的 apply 去消费它，payload 不参与每一帧的合成。

具体是 hook `0x0403F31E`（`bl 0x0403E990`，原字 `0xfb37f7ff`），在调用原函数前写 section：

| 步 | 值 |
|---|---|
| `sec + 0x000` | **不动**（保留 unit 0/1） |
| `sec[0x004]` | `0x07`（不是 `0x05`——`0x05` 会跳过 luma Y 通道） |
| `sec[0x008]` | `7`（Mode 7） |
| `sec + 0x00C` | 729 × 4 B 节点 |
| `sec + 0xB70` | 8 字节签名（单调 serial；`0x0423c628` 比较 per-unit，**忽略 byte 3**） |

**写完就结束。** 之后每一帧的取景是相机自己画出来的，我们没有任何 overlay 参与。

半按对焦时，相机会重合成 live view（AF 框、focus peaking、可能还有分辨率切换），
但因为**我们不在每一帧往上叠东西**，所以不存在"我们的重绘没跟上相机重合成"这个时序窗口。

## 1.3 所以我的判断：问题大概率不在 LUT 漏斗，而在 overlay 重绘路径

你们的症状是"**颜色一直正确，只是画面短暂拉伸**"，而且 AFS/AFC、focus peaking 开关都不影响。
这更像**几何/分辨率切换时，绘制与相机的重合成错开了一帧**，而不是色彩数据本身出错。

如果 NOVAX9 在 live view 上还有自己的 overlay/HUD 绘制，建议先确认：

- 它是不是在每次 `eglSwapBuffers` 之后、用**相机的当前 geometry** 重新画？
- 还是用了缓存的 `w / h / stride`？如果是后者，半按切换分辨率时就会拿旧值去画，表现出来正好是拉伸。

## 1.4 Muyky 已经在 #4 里给过这个问题的真机解法

你们 #4 里 Muyky 那条长回复的**最后一行**（很容易被忽略）：

> *(Re: Issue #5 AF half-press flicker: moving the live-view chip blit to `0x047f9e0c` inside
> `eglSwapBuffers` and writing offscreen-rendered pixels to uncached `OSD0/OSD1` at
> `0x19a2c800`/`0x19db0800` + `dsb sy` also eliminates half-press flicker/stretch on AF lenses.)*

这条是**真机验证过的**，但 #5 的正文里没有引用它。建议先置顶/引用，避免有人重复推导。

## 1.5 一个我们刚测出来的坑：固件的 `dcache_clean` 只到 `DMB`

我们在追自己的显示问题时反汇编了 `0x0432688C`（`plat_flush` 调的就是它）：

```
843268b4  mcr 15,0,r4,cr7,cr10,{1}   @ DCCMVAC，每个 64 B cache line
843268c4  f57ff05f  dmb sy           @ DMB——只保证顺序，不保证完成
```

**`DMB` 不保证写已经到达内存。** 而显示侧读的是同一块物理内存的 **uncached 别名**
（`0x19A2C800` vs 我们写的 cached `0x09A2C800`），所以一个 band 可能在写完成前就被 latch。

我们现在每个显示 flush 后面都补一句 `dsb sy`，现象立刻改变（从彩色竖条变成另一种失败形态），
说明这一步是真的有影响。如果你们的 live-view blit 写的是 cached 别名，建议也补上。

## 1.6 一个可能更省事的思路：按 buffer 内容门控重绘

如果拉伸确实是"画进了正在被 resize 的 buffer"，可以不追帧计数，而是**按 buffer 内容判断能不能画**：
采样 8 个点，全 0 / 全 0xFF / 全同色 / 没有合法 alpha 就跳过这一帧，下一次再试，超时则放弃并 un-hook。

这把"画进了错误的 buffer"变成"等一个 exchange"，代价是几毫秒延迟。实现很小，需要的话我可以贴出来。

---

# 二、我们想请教的六件事

## 2.1（最紧急）软关机重启后的均匀绿色取景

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

**我们的 payload 只写 OSD0**（`r.front = 0x09A2C800`，cached；uncached 别名 `0x19A2C800`），
**从不写 video 平面**。

**想请教**：你们有没有见过这个形状？是哪个 `image` / `sec` 字段、或者哪个平面需要在 `entry()` 重置？
（不需要你们复现，只要"见过/没见过 + 方向"就够。）

## 2.2 `0x0403F31E` 到底几条入口？

- Muyky 说：全固件**只有一个** LUT3D 漏斗 `0x0403F31E`（`bl 0x0403E990`，`0xfb37f7ff`）。
- 但另一条线（angelevil-code 的 navv20）说：还有一条 **`0x0403F7B6` 的 `b.w 0x0403E990`**
  （尾跳，LR = `0x0403E07A`），用于回放/自动回看。

**想请教**：你们的 `MC282.upd`（`0x0151`）里有几条？如果只有一条，第二条是 `0x0154` 才有的吗？
这决定我们的回放门控（我们按 LR 分流）是否要保留。

## 2.3 `request + 0xB70` 的完整字节布局

Muyky 给的是：单调 serial，`sig_lo = (ser & 0xFFFFFF) | ('L' << 24)`，byte 3 被 `0x0423c628` 忽略。

**想请教**：
- byte 0–7 的完整含义是什么？（我们想照抄，但不想踩 byte 3 的坑）
- 你们 `code/` 骨架里的 `candidate_signature()` 是怎么实现的？
- 有没有办法在真机上**验证**"签名变化 → 硬件表真的重新上传"（除了肉眼切 film）？

## 2.4 HOT 的判定标准

你们把 stills builder `0x041c7e80` 标为 HOT（per-frame），明确说不要 trampoline。
我们 hook 的是 **`0x041B4F6C`**（`record_writer`，键路径），被 5 个调用点、每个键 tick 调用一次。

**想请教**：
- 你们判断 HOT 的依据是"调用点数量"、"每帧调用"还是"实测频率"？
- 一个每键 tick 调用一次（约 20–30 次/秒）的函数，在你们的判据里算 HOT 吗？
- 如果算，你们会怎么在不 hook 它的情况下做到"按码过滤"？

## 2.5 cached 还是 uncached？

- 我们写 **cached** `0x09A2C800`，然后用固件的 `dcache_clean`（`0x0432688C`）。
- Muyky 写 **uncached** `0x19A2C800` + `dsb sy`。

**想请教**：
- 你们最终用的是 cached + DSB，还是 uncached？为什么？
- 如果写 uncached，`dsb sy` 是必须的吗？还是 `dmb` 就够？
- 有没有遇到过"写 cached + clean 后，显示读到半更新的 band"？

## 2.6 NOVAX9 的开源计划

我们注意到 `code/` 只放了 capture-path 的骨架（`hook_skeleton.c`、`preimage.h`、`sim_check.py`），
`SAFE_RULE.md` 也说"密钥、flash/boot 内部、完整源码保持私有"。

**想请教**（纯好奇，不催）：
- film engine / 菜单层有没有开源计划？还是长期保持"骨架公开、核心私有"？
- 如果有时间表，大概是什么时候？
- **如果不开源**，有没有可能把**接口/契约**（比如 `request+0xB70` 的布局、`sec` 的字段）
  单独公开成一份 spec？对我们这种独立移植线会很有用。

我们理解安全上的顾虑（密钥、刷机路径确实不该公开），所以这个问题没有压力。

---

# 三、我们能回报的

如果你们愿意继续交流，我们可以提供：

1. **`0x0403F31E` 的 LR 分流实现**（`nav_lut_apply_tramp.S` + `nav_lut_img.c`，真机 `apfix=92` 验证过）；
2. **`record_writer 0x041B4F6C` 的完整调用图**（5 个调用点写 4 组，`should_publish` 的 12 个字段）；
3. **`0x062191A8` 键结构的位表**（UP/DOWN/LEFT/RIGHT/MENU/FN2/PLAY/AFAE/DISP/MOVIE/DIAL/FN1）；
4. **`pix_guard`**（front buffer 采样就绪检测）与 **`OSDOFF`** 的真机数据。

我们会在自己的仓库里记录你们的回复，并回链到这里。

谢谢你们把 capture-path 的文档公开——那是目前所有 GX9 移植里最清楚的一份。
