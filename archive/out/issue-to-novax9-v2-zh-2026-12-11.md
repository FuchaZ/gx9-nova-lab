# 给 novax9 的独立 issue（v2 · 按已知架构重写 · 中文稿）

> 起草于 2026-12-11。来自 **FuchaZ/gx9-nova-lab**。
> v2 相对 v1 的变化：读完了 `DEVELOPER.md` 的 "How NOVAX9 loads"，删掉已经能自答的问题，
> 只保留真正缺的；新增"软关机唤醒时 loader 是否重跑"和"小药丸浮窗的 overlay 路径"两问。
> 你确认后我翻成英文，作为一个独立 issue 发出。

---

## 建议标题（英文，发的时候用）

`From an independent GX9 port: a data point for the AF half-press stretch, plus what your loader map changed for us`

---

## 正文

你好，

我是 **FuchaZ/gx9-nova-lab** 的维护者——你们在 `DEVELOPER.md` 里致谢的那条独立 GX9 卡上 payload 线。

昨天我还在按"纯 RAM patch"的思路查我们自己的显示问题；读完你们的 **"How NOVAX9 loads"** 之后，
有几个问题一下子清楚了，也冒出了两个新的。这份 issue 分三块：**我们能帮你们确认的**、
**你们的文档改变了我们的哪几个判断**、以及**还剩下的几个问题**。

---

# 一、关于 #5（AF 半按拉伸）：一个反向的实测数据

**我们的 LUT 管线下没有这个 bug，而且我们一直是在自动对焦镜头下测的。**

不是"没测到"：菜单打开时半按、菜单关闭后取景半按，都反复试过，没有你们描述的拉伸，颜色也一直正确。

**为什么我们没踩到**：我们的 LUT **不靠每帧重绘**。写 section（`image + 0x14E4`）→ 相机自己的
`0x0403E990` 去 apply，payload 不参与每帧合成：

| 步 | 值 |
|---|---|
| `sec + 0x000` | **不动**（保留 unit 0/1） |
| `sec[0x004]` | `0x07`（不是 `0x05`——`0x05` 跳过 luma Y） |
| `sec[0x008]` | `7`（Mode 7） |
| `sec + 0x00C` | 729 × 4 B 节点 |
| `sec + 0xB70` | 8 字节签名（单调 serial；`0x0423c628` 比较 per-unit，**忽略 byte 3**） |

**写完就结束**，之后每一帧是相机自己画的。半按对焦时相机重合成 live view，但我们**没有 overlay
在往上叠**，所以不存在"重绘没跟上重合成"的时序窗口。

**所以我的判断**：你们 #5 的拉伸大概率不在 LUT 漏斗，而在 **live-view 上的 overlay/HUD 绘制**——
它如果用了缓存的 `w / h / stride`，半按切换分辨率时就会拿旧值去画。

另外：**Muyky 在 #4 那条长回复的最后一行**给过这个问题的真机解法，但 #5 正文没引用：

> `0x047f9e0c` inside `eglSwapBuffers` + 写 uncached `OSD0/OSD1`（`0x19a2c800`/`0x19db0800`）
> + `dsb sy`，在 AF 镜头上也消除了半按闪烁/拉伸。

还有一个我们刚测到的坑，可能对你们有影响：固件的 `dcache_clean`（`0x0432688C`）结尾是
**`dmb sy`（`f57ff05f`），不是 `dsb sy`**。DMB 只排序、不保证完成；如果你们的 blit 写 cached 别名，
建议补一句 `dsb sy`。

---

# 二、你们的 "How NOVAX9 loads" 改变了我们的三个判断

先说结论：**你们的 loader 架构（`0x0407d06a` → `0x047e0000`，每次启动从卡加载引擎到 `0x04758000`）
比我们的"纯 RAM patch"干净得多**，我们正在评估要不要跟。

对照一下三条线：

| 项 | NOVAX9 | 我们 |
|---|---|---|
| payload 链接地址 | `0x04758000` | `0x00A13000` |
| B.W 从 hook 可达 | ✅ | ❌（约 128 MB） |
| 需要 stub 中转 | 否 | **是**（`0x03E9F098`，官方 loader slot 的 padding） |
| 每次启动重载引擎 | ✅ | ✅（但 `FUNNEL` patch 是 RAM 残留） |

**我们怀疑自己那个"软关机后重启绿屏/花屏"就是这张表的最后一行造成的**：引擎重载了，但上一轮留在
RAM 里的 swap patch 和显示状态没有对应的"重启即清"路径。

---

# 三、还剩下的几个问题

## 3.1（最紧急）软关机重启后的均匀绿色取景

**现象**：菜单打开时**直接关机**（GX9 软关机，RAM 不清），重新开机后：

- 取景画面变成**均匀绿色**；
- 相机 OSD（P / STD. / MP4 FHD60p / 电量 / ±0 / 9999）**完全正常**；
- 相机**原生菜单**（Photo Style）也正常；
- 只有 video/取景平面是绿的。

**我们排除掉的**（日志硬数据）：

| 嫌疑 | 证据 |
|---|---|
| LUT | `apcalls=0`，apply 从头到尾没调用 |
| OSDOFF | `osdarm=0`（未 arm），`osd0=0x10001`（bit0=1，OSD 在位） |
| pix_guard | `pix=0`（首次通过） |
| UI 状态 | `page=0`、`mode=NAV`（entry 重置生效） |

我们只写 OSD0（`r.front = 0x09A2C800`，cached；uncached 别名 `0x19A2C800`），**从不写 video 平面**。

**想问**：
- **你们的 loader 在软关机唤醒（不是冷启动）时也会重跑吗？** 如果会，引擎每次都是全新的，
  这个形状是不是根本不会出现？
- 如果你们也见过：是哪个 `image` / `sec` 字段、或者哪个平面需要在 entry 重置？

## 3.2 `0x0403F31E` 是不是只有一条？

你们的 loader **只 guard 了 `0x0403f31e` 的 `0xfb37f7ff`**。这暗示你们也只看到这一条。

但另一条线（angelevil-code 的 navv20）说还有 **`0x0403F7B6` 的 `b.w 0x0403E990`**（尾跳，
LR = `0x0403E07A`），用于回放/自动回看。**你们在自己的 `program` 里见过这条吗？** 还是 `0x0154`
才有？

## 3.3 `request + 0xB70` 的完整字节布局

Muyky 给的是：单调 serial，`sig_lo = (ser & 0xFFFFFF) | ('L' << 24)`，byte 3 被 `0x0423c628` 忽略。

**想问**：byte 0–7 的完整含义？你们 `code/` 骨架里的 `candidate_signature()` 是怎么实现的？
有没有办法在真机上**验证**"签名变化 → 硬件表真的重新上传"（除了肉眼切 film）？

## 3.4 HOT 的判定标准

你们把 `0x041c7e80` 标为 HOT（per-frame）。我们 hook 的是 **`0x041B4F6C`**（`record_writer`，
键路径），5 个调用点、每个键 tick 一次（约 20–30 次/秒）。

**想问**：这个频率在你们的判据里算 HOT 吗？如果算，你们会怎么在不 hook 它的情况下做"按码过滤"？

## 3.5 cached 还是 uncached？

我们写 **cached** `0x09A2C800` + 固件 `dcache_clean`（只到 DMB）；Muyky 写 **uncached** `0x19A2C800`
+ `dsb sy`。**想问**：你们的引擎最终用哪种？如果写 uncached，`dsb sy` 是必须的吗？

## 3.6 长按 DISP 与小药丸浮窗

我们测过你们的 build：**长按 DISP 唤起菜单**，取景时还有一个**小药丸状的浮窗**预览当前 LUT，
而且很稳定。我们猜长按 DISP 是在 `0x041b5c12` 的 key-scan hook 里做的（这个站点我们也在用），
但**浮窗**的绘制路径我们不确定。

**想问**：
- 浮窗是在 `0x0403f31e` 那条 capture/live 路径上画的，还是另一个显示层 hook？
- 它怎么避免与相机的重合成冲突（也就是 #5 那个问题的另一半）？
- 这个浮窗的绘制频率是多少（每帧 / 每次变化）？

## 3.7 开源时间表

README 说 "NOVAX9 will be fully open-sourced; it opens up in stages for safety"。

**想问**：film engine / 菜单层大概在哪个阶段？有没有粗略时间表？
如果短期不开源，能不能把**接口/契约**（`request+0xB70` 布局、`sec` 字段、浮窗的绘制契约）
单独公开成一份 spec？对我们这种独立移植线，一份 spec 的价值就已经很大，而且不涉及密钥。

---

# 四、我们能回报的

1. **`0x0403F31E` 的 LR 分流实现**（`nav_lut_apply_tramp.S` + `nav_lut_img.c`，真机 `apfix=92`）；
2. **`record_writer 0x041B4F6C` 的完整调用图**（5 个调用点写 4 组，`should_publish` 的 12 个字段）；
3. **`0x062191A8` 键结构的位表**（UP/DOWN/LEFT/RIGHT/MENU/FN2/PLAY/AFAE/DISP/MOVIE/DIAL/FN1）；
4. **`pix_guard`**（front buffer 采样就绪检测）与 **`OSDOFF`** 的真机数据；
5. 如果你们要评估"纯 RAM patch vs loader"的取舍，我们可以提供我们这条线的全部踩坑记录
   （包括一次真实的"读卡即崩"事故复盘）。

我们会在自己的仓库里记录你们的回复，并回链到这里。

谢谢你们把 loader map 公开——那张表让我们少走了至少一周的弯路。
