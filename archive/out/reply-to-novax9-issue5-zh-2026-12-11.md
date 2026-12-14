# 给 novax9 issue #5 的回复草稿（中文版）

> 起草于 2026-12-11。来自 **FuchaZ/gx9-nova-lab**。
> 你看完确认后，我再翻成英文发到 `hoangphi01/novax9` issue #5。

---

## 正文

你好，我是 **FuchaZ/gx9-nova-lab** 的维护者——就是你们在 `DEVELOPER.md` 里致谢的那条独立 GX9 移植线。

先说我这边一个可能对你有用的实测结论：**我们的 LUT 管线下没有半按对焦拉伸/闪烁的 bug，而且我们一直是在自动对焦镜头下测的。**

这不是"我们运气好"，而是两条管线的形状不同，我把差异说清楚，也许能帮你把范围缩小。

### 1. 我们的 LUT 不靠每帧重绘

我们的做法是：**把 LUT 写进相机的 section（`image+0x14E4`），让相机自己的 apply 去消费它**，
payload 不参与每一帧的合成。

具体是 hook `0x0403F31E`（`bl 0x0403E990`，原字 `0xfb37f7ff`），在调用原函数前把 section 写好：

- 不覆盖 `sec+0x000`（保留 unit 0/1）
- `sec[0x004] = 0x07`（不是 0x05——0x05 会跳过 luma Y 通道）
- `sec[0x008] = 7`（Mode 7）
- 729×4 B 节点写 `sec+0x00C`
- `sec+0xB70` 写 8 字节签名（单调 serial；`0x0423c628` 比较 per-unit，**忽略 byte 3**）

**关键点：写完之后，每一帧的取景是相机自己画出来的，我们没有 overlay 参与。**

半按对焦时，相机会重合成 live view（AF 框、focus peaking、分辨率切换），
但因为我们**没有在每一帧往上叠东西**，所以没有"我们的重绘没跟上相机重合成"这个时序窗口。

### 2. 所以我的判断是：问题大概率不在 LUT 漏斗，而在 overlay 重绘路径

你们的症状是"颜色一直正确，只是画面短暂拉伸"，而且 AFS/AFC、focus peaking 开关都不影响——
这更像**几何/分辨率切换时，你们的绘制与相机的重合成错开了一帧**，而不是色彩数据本身出错。

如果 NOVAX9 在 live view 上还有自己的 overlay/HUD 绘制，建议先确认这条路径：
**它是不是在每次 `eglSwapBuffers` 之后、用相机的当前 geometry 重新画？**
如果它用的是缓存下来的 `w/h/stride`，半按切换分辨率时就会拿旧值去画，表现出来就是拉伸。

### 3. Muyky 已经在 issue #4 里给过这个问题的真机解法

你们 issue #4 里 Muyky 那条长回复的**最后一行**：

> *(Re: Issue #5 AF half-press flicker: moving the live-view chip blit to `0x047f9e0c` inside
> `eglSwapBuffers` and writing offscreen-rendered pixels to uncached `OSD0/OSD1` at
> `0x19a2c800`/`0x19db0800` + `dsb sy` also eliminates half-press flicker/stretch on AF lenses.)*

这条是**真机验证过的**，但 issue #5 的正文里没有引用它。建议先把它置顶/引用，避免有人重复推导。

### 4. 一个我们刚测出来的坑：固件的 `dcache_clean` 只到 `DMB`

我们在追自己的显示问题时反汇编了 `0x0432688C`（`plat_flush` 调的就是它）：

```
843268b4  mcr 15,0,r4,cr7,cr10,{1}   @ DCCMVAC，每个 64 B cache line
843268c4  f57ff05f  dmb sy           @ DMB——只保证顺序，不保证完成
```

**`DMB` 不保证写已经到达内存。** 而显示侧读的是同一块物理内存的 **uncached 别名**
（`0x19A2C800` vs 我们写的 cached `0x09A2C800`），所以一个 band 可能在写完成前就被 latch。

我们现在每个显示 flush 后面都补一句 `dsb sy`，现象立刻改变（从彩色竖条变成另一种失败形态），
说明这一步是真的有影响。如果你们的 live-view blit 写的是 cached 别名，建议也补上。

### 5. 一个可能更省事的思路：按 buffer 内容门控重绘

如果拉伸确实是"画进了正在被 resize 的 buffer"，可以不追帧计数，而是**按 buffer 内容判断能不能画**：
采样 8 个点，全 0 / 全 0xFF / 全同色 / 没有合法 alpha 就跳过这一帧，下一次再试，超时则放弃并 un-hook。

这把"画进了错误的 buffer"变成"等一个 exchange"，代价是几毫秒的延迟。
我们的实现很小，如果你需要我可以贴出来。

---

## 最后，我这边也有一个问题想请教

我们的 payload 有一个软关机后的残留问题，想问问你们或 Muyky 有没有见过：

- 菜单打开时**直接关机**（GX9 是软关机，RAM 不清），重新开机；
- 取景画面变成**均匀的绿色**，但相机的 OSD 和原生菜单都正常；
- 我们排除了 LUT（`apcalls=0`）、OSDOFF（`osdarm=0`，`osd0=0x10001`）、pix_guard（通过）；
- 我们的 payload 只写 OSD0（`r.front=0x09A2C800`），从不写 video 平面。

如果你们见过这个形状，知道是哪个 `image`/`sec` 字段、或者哪个平面需要在 `entry()` 重置，
对我们帮助会很大。我们会在自己的仓库里记录并回链到这里。

谢谢你们把 capture-path 的文档公开——那是目前所有 GX9 移植里最清楚的一份。

---
