# Luminol（S5）实时 LUT 实现与 GX9 可借鉴点

> 2026-12-09 · 只读研究 · 对象：<https://github.com/LumiMod/Luminol>（DC-S5/S5D V2.90）
> 本地克隆在会话 scratch；本文只记录结论、地址与可复现的下一步，不包含上游代码。
>
> **文档状态：参考（2026-12-09）**。§5.4 的“下一步”已被
> [`analysis-route-review-2026-12-09.md`](../out/analysis-route-review-2026-12-09.md) 取代：
> 真正的门是 `avio+0x138`，apply 在 `0x8403F31E` / `0x8403F7B6`。
> 方法论部分（单点 BL、层/粒度/时机）仍然有效。

---

## 0. 一句话

S5 的实时 LUT **不是**“每帧 CPU 烘焙像素”，而是 **AVIO 输出/监看层的 9³ 硬件 LUT**：
CPU 只在**参数变更时**改一个 slot 指针 + 置 dirty，硬件每帧自己查表。
它 hook 的是 `lv_lut_update_all` 内的**三个单一 BL 调用点**，**从不替换函数入口**。
这两点正好对应 GX9 12-09 失败的两个根因：hook 错了层（builder/取 image），也 hook 错了粒度（函数入口）。

---

## 1. S5 的 Live View 硬件 LUT

### 1.1 数据结构

| 项 | 值 |
|---|---|
| LUT 格式 | 9³ = 729 节点 × 4 B，6-bit RGB，`{0xBEEF, 1}` 头 + 八分体乱序 |
| 单槽大小 | 2,944 B（1472 × u16；`+0x04` 起 1458 × u16 节点 + 24 B pad） |
| 槽位指针表 | `0x08A9D47C`，`uint32_t[8]`，自定义 LUT 用 **Slot 1..4** |
| 应用函数 | `0x066AE6BC` `lv_lut_apply(slot, lcd_en, hdmi_en)` |
| 更新入口 | `0x066AE6EC` `lv_lut_update_all`，内含 3 个 BL |
| 触发链 | 改 ISO/快门/光圈/WB/风格/模式拨盘 → `0x0645CED6 → 0x0645A9B2` 覆写 `0x08CC576A/B/C` → `0x064526BA → 0x066AE6EC` |
| 脏标志 | `0x08A9D471`（force dirty，LCD/HDMI）、`0x08AA0CB6/B9`（LCD/HDMI dirty） |
| 显示模式 | `0x08AA0CA7`（`2` = Playback/Auto Review） |
| 抑制态 | `0x08AA45B5`（`!=0` 时 `0x066B40B6` 跳过 AVIO View Assist 推送） |

### 1.2 三个 hook 点（都是 BL，不是函数入口）

| 调用点 | 原目标 | 作用 |
|---|---|---|
| `0x066AE702` | `BL 0x066A2034` | HLG 门控：启用自定义 LUT 时绕过 HLG |
| `0x066AE7C4` | `BL 0x066A07F4` | V-Log 门控：启用时走自定义入口 |
| `0x066AE7DC` | `BL 0x066AE6BC` | **唯一 `lv_lut_apply` 调用点**：改 Slot 1 指针 + 置 dirty + 调原 apply |

上游注释明确写着：**严禁 `hook_inline(0x066A07F4)`**，否则会污染 Playback/测光/ISO 路径。

### 1.3 状态机要点

- **Live View**（`disp_mode != 2`）：把 Slot 1 指向自己的 0xBEEF 表，置 force dirty，调 `lv_lut_apply(1,1,1)`。
- **Playback / Auto Review**（`disp_mode == 2`）：**恢复原厂 Slot 1**；若启用了直出烘焙，把 apply 参数压成 `(0,0,0)`，避免回放双层 LUT 和 AVIO 3D-LUT 抖动。
- **抑制态**（`suppress != 0`）：不立刻推送，记 `pending_dirty` / `pending_disable`，等抑制解除再推；绝不把 `0x08A9D471` 卡在 1。
- **关闭**：绝不预先清零 `LCD_VA_TYPE`/`HDMI_VA_TYPE`，否则 `avio_plane_log_change` 提前返回，LUT 关不掉。

---

## 2. S5 的 SOOC JPEG LUT（另一条路）

- 17³（4,913 节点）或 33³（35,937 节点）**Direct-YCbCr** 表，CPU/NEON 在 CDU 硬件 JPEG 编码器的像素缓冲上逐像素四面体插值。
- Hook 的是 CDU 编码器调用点 `0x06890D38` / `0x0677A6E6`，配合 Still DAG 串行化、Pass-2 去重、行指纹。
- 这条路的代价是“每张照片 CPU 烘焙”，不是实时取景；GX9 要做的是 **Live View 硬件 LUT**，不是这条路。

---

## 3. GX9 固件里的对应物（本轮反汇编）

| GX9 地址 | 作用 | 与 S5 的关系 |
|---|---|---|
| `0x8405056C(kind, idx)` | 取 image 指针；kind=0 → `0x0738D028`（8 槽），kind=1 → `0x0739D888`（164 槽），stride `0x210C` | 类似 S5 的“槽表”，但 GX9 一个槽是一整张 image，不是纯 LUT 表 |
| `0x841BA9EC` | IP builder：`memcpy(image, template, 0x210C)` → section init `0x8403EBBE` → 尾部 `0x840DAD78` | 类似 S5 的 `lv_lut_update_all`（构建/更新） |
| `0x841BAFC0` | builder 的唯一 BL 调用点（event 0x304） | 不是每帧；12-09 已证明菜单期间 `lutcalls=0` |
| `0x840DAD78(mode, buffer)` | 构造 `{mode, 0x40, 0x30, buffer}` → `0x840FE1BA` → `0x841D5538` | **读回** `0x7c022000` 的 IP 寄存器到 buffer，并置 `0x7c024600` 控制位；不是 apply |
| `0x841D5538` | `ldrh [0x7c022000] → strh [buffer]`，48×64 个 u16；写 `0x7c024600` 的 `0x200/0x400/0x800` 通道位 | 证明 GX9 的 IP 寄存器有 `0x7c02xxxx` MMIO 映射 |
| `0x841C7E80` | 按 style/字段设置 LUT section 的 unit/flags/mode（含 `mode=7`） | 配置 section，不是硬件 apply |
| `0x8403F7C2` | tone 曲线百分比调整（`sdiv`/`strh`） | 与 LUT apply 无关 |
| `0x8403E882` | 检查 unit/mode==7，比较并拷贝 8 字节签名 | 签名管理，可能是“是否重载”的判定 |
| `0x7c022000` / `0x7c024600` | IP/AVIO 寄存器区 | 全镜像有 499 处 `0x7c02xxxx` 字面量引用；`0x840411xx`、`0x8403D9C0` 等是 AVIO 路径候选 |

**结论**：GX9 有与 S5 同构的 9³ 729 节点硬件 LUT，也有 AVIO 寄存器层。`0x840DAD78` 是读回，不是 apply。
**2026-12-09 复查已定位 apply**：`0x8403E990`，全段只有两个调用者 `0x8403F31E bl` / `0x8403F7B6 b.w`；
详见 [`analysis-route-review-2026-12-09.md`](../out/analysis-route-review-2026-12-09.md)。

---

## 4. 可借鉴的六条

### 4.1 只 hook 单一 BL 调用点，不 hook 函数入口

S5 的三个 hook 点全是 `BL`，保留原函数、链式调用。
GX9 的 v6 和 12-09 lookup 尝试都 hook 了 `0x8405056C` 的**函数入口**（全段 28 个 `bl` 命中 / 24 个宿主函数），这是 3a/3b 死机的主要嫌疑；“中断上下文”未证实，但共享入口本身已足够危险。
**不要** hook builder 内的 `bl`（`lutcalls=0`，菜单期间那条路不执行）。正确的落点是 AVIO apply 的单一调用点：
`0x8403F31E bl` / `0x8403F7B6 b.w`（2026-12-09 复查，见 [`analysis-route-review-2026-12-09.md`](../out/analysis-route-review-2026-12-09.md)）。

### 4.2 找 AVIO/监看层的 apply，不要找 IP builder

S5 的实时 LUT 在 AVIO 输出层（`0x066AE6BC`），不在 ISP 主路径。
GX9 的 builder 只负责“构建 image”；真正让硬件使用 LUT 的是 AVIO 的 `0x8403E990(image+0x14E4)`。
**已定位（2026-12-09）**：它只有两个调用者 `0x8403F31E bl` / `0x8403F7B6 b.w`；
不是 `0x7c02xxxx` MMIO 小函数。见 [`analysis-route-review-2026-12-09.md`](../out/analysis-route-review-2026-12-09.md)。

### 4.3 slot 指针表 + dirty 标志

S5 用 `0x08A9D47C[1..4]` 指向 LUT 表，用 `0x08A9D471` + `0x08AA0CB6/B9` 强制推送。
GX9 的 kind=0 8 槽可能就是 AVIO 的 8 个 slot（每槽一整张 image，含 `0x14E4` section）；kind=1 164 槽是 IP 工作池。
**下一步（只读）**：扫 kind=0 的 8 个槽的 `+0x14E4+8` mode 字段，看是否有合法 mode（0..0x4D）；再扫 kind=1 的 164 槽（12-09 只扫了前 8 槽）。

### 4.4 更新时机是“参数变更”，不是每帧

S5 的 `lv_lut_update_all` 由 ISO/快门/光圈/WB/风格/模式拨盘触发；硬件 LUT 持续生效。
GX9 的 event 0x304 可能是类似事件，但用户试过的常规参数都不触发；需要找真正的触发条件（可能是分辨率/输出模式/AVIO 配置）。
**下一步**：追 `msg 0x5B` 的发送方（地址表已定位 4 处 `msg_snd`），看 event 0x304 到底由什么驱动。

### 4.5 Playback / HLG / V-Log guard

S5 在回放时恢复原厂 slot、抑制 AVIO V-Log View Assist；在 HLG/V-Log 风格下走门控。
GX9 如果找到 apply 路径，也必须做同样的 guard，否则回放/自动回看会出现双层 LUT。

### 4.6 hook_bl 的链式/安全实现

Luminol 的 `s5_hook_bl()` 只替换 BL 调用点，保留原函数，支持多插件链式 hook、原子写与回读。
GX9 的 `cp_patch` 应采用同样原则：**只改单一 BL，不替换函数入口；写后回读；失败关闭**。

---

## 5. 2026-12-09 新发现：GX9 的 AVIO apply 路径（优先阅读）

在写本文的下一步时，继续反汇编 GX9 固件，找到了 `lv_lut_apply` 的真正对应物。**GX9 的 LUT 不是“等 builder 每帧跑”，而是 AVIO 输出路径每帧/每次输出时应用。**

### 5.1 完整调用链

```
0x83F6FA42 / 0x83F6FB14        AVIO 输出任务（通道 0x23 / 0x22）
  -> 0x8403D77A(chan, ?, avio)  avio_apply
     -> 0x8403D2A6
        -> 0x8403D600           读 avio+0x13c / +0x140（kind / idx）
           -> 0x8403E0B4 / 0x8403E042
              -> 0x8403EE68(kind, idx, ...)   取 image 并应用
                 -> 0x8405056C(kind, idx)      image 指针
                 -> 0x8403E990(image+0x14E4)   ★ LUT apply
                    -> 0x84040D00 / 0x84040D0C  写 AVIO 控制寄存器
                    -> 0x8403E87E               检查 unit/mode/signature
                       -> 0x84040D18
                          -> 0x84046828        写全局 LUT 表 0x85EEE9FC
```

### 5.2 AVIO 结构

| 项 | 值 |
|---|---|
| AVIO 结构指针 | **`0x86357328`**（运行时；linked `0x06357328`） |
| `+0x13c` | **kind**（`0x8403E042` 的 `ldrd r1,r2,[r4,#0x13c]`） |
| `+0x140` | **idx** |
| 通道 | `0x22` = LCD，`0x23` = HDMI（`0x83F6FB0E` / `0x83F6FA3C`） |
| 应用函数 | `0x8403D77A` -> `0x8403EE68` -> `0x8403E990` |
| LUT 全局表 | `0x85EEE9FC`（`0x84046828` 的目标） |

### 5.3 这意味着什么

- **不需要 hook builder，也不需要 hook `0x8405056C` 函数入口。** AVIO 每帧从 image 读 LUT section 并应用。
- builder 只在 event 0x304 更新 image；但 AVIO 一直使用 image。**只要写对 image 槽，LUT 就会在下一帧生效。**
- 12-09 的 direct write 失败，最可能的原因是**写错了槽**：`nav_lut_img.c` 用固定 `LUTIDX=0`（或扫前 8 槽），而 AVIO 实际使用的是 `[0x86357328+0x13c/0x140]` 指向的 kind/idx。
- 写槽导致菜单起不来，可能是写到了 AVIO 正在使用的 image 之外的结构，或者写入时破坏了其他字段；需要先只读确认 kind/idx 和 mode，再写。

### 5.4 下一步（真机只读，低风险）

1. 在菜单里读 `0x86357464`（kind）、`0x86357468`（idx），日志输出 `avkind=` / `avidx=`。
2. 读 `0x8405056C(kind, idx)` 返回的 image 的 `+0x14E4+8`（mode），日志输出 `avmode=`。
3. 如果 mode 是合法值（0..0x4D），说明 AVIO 正在使用这个 image；再读 `+0xB70` 的 8 字节签名，确认是不是原厂/自定义。
4. 写 LUT 时，只写这个 image 的 `0x14E4..0x2104`，写前备份原 section，写后 `dcache_clean` + 读回验证；失败则恢复。
5. 如果 `avmode` 非法或 `kind/idx` 越界，说明 AVIO 结构偏移不对，需要继续反汇编 `0x8403D600` 的 `r4` 来源。

### 5.5 实现建议

- 在 `nav_lut_img.c` 增加 `nav_lut_apply_avio()`：
  - 读 `0x86357464` / `0x86357468`；
  - 校验 `kind < 9`、`idx` 在槽数内；
  - `image = 0x8405056C(kind, idx)`；
  - 校验 `image + 0x14E4 + 8` 的 mode 合法；
  - `nav_lut_apply(image)`；
  - `dcache_clean(image + 0x14E4, 0xC20)`；
  - 读回 mode/签名验证。
- 在 LUT 选择变化时调用一次，不需要每帧写（AVIO 每帧自己读）。
- 写入前保存原 section（0xC20 字节）到 `.bss`，失败或关闭时恢复。

### 5.6 2026-12-09 晚真机结果

最新探针（`GX9LDR.BIN` 217,800 B `086a1c62…`，`AVPROBE=1`、`LUT=0`、`SWALLOW=3`）：

```
avid=0  avaux=0  avimg=0x0739D888  avmode=0xFF5FFCE1  avsig=0x96964D0F/0xD2ECF33B
kswreq=3  kswinst=3  kswst=0
```

- `avid=0`：AVIO 当前选的 idx 是 0；`avaux=0` 是第二个字段。
- `avimg=0x0739D888`：`0x8405056C(1, 0)` 的返回值，kind=1 基址。
- `avmode=0xFF5FFCE1`：**非法 mode**（合法 0..0x4D）。AVIO 全局表 `0x85EEE9FC` 全 0；
  kind=1 槽 0 的 unit/mode 都是垃圾（见 `d1`）。
- `kswinst=3 kswst=0`：按键 + 触摸两个 patch 都成功，屏蔽已恢复。

**2026-12-09 晚后续：`LUTWRITE=1` 写 kind=0 槽 0**

```
lw=1  lwmode=0x00000007  lwsig=0x00CD204F/0x554D63A9
lwavg=00000000/...       # 写入后全局表仍全 0
lwavm1=0xFF5FFCE1        # kind=1 槽 0 mode 未变
lwd1u=0x3776FB70         # kind=1 槽 0 unit 未变
```

写入 kind=0 成功，但 AVIO 的全局表没有变化；手动白平衡下退出菜单看取景，没有 LUT。
`LUTWRITE=2`（退出后复制 kind=0 模板到 kind=1 + 写 LUT section）已构建到卡上，尚未上机。

---

## 6. 下一步实验（旧清单，部分已被第 5 节取代）

1. **只读扫槽**：在现有菜单探针里加 kind=0 的 8 槽 + kind=1 的 164 槽 mode 扫描，日志输出 `lut0..7` / `lutfind`。不改任何相机状态。
2. **只读反汇编**：`0x8403E882` 的调用者、`0x8403EFC0` 的完整函数、`0x840411xx` / `0x8403D9C0` 的 AVIO 路径，找 `lv_lut_apply` 对应物。
3. **单点计数 hook**：如果必须 hook，先 hook `0x841BA9F8` / `0x841BAA04`（builder 内单一 BL），只做纯汇编计数，不调 C、不读卡；确认频率/上下文。
4. **找 event 0x304 的触发条件**：从 `msg 0x5B` 的 4 个发送方反推，或真机只读观察 `msg_recv` 频率。
5. **验证 `0x7c02xxxx` 可读性**：真机只读探针读 `0x7c022000` / `0x7c024600`，确认 MMIO 区可访问、值稳定；不可写之前不要写。

---

## 7. 边界与风险

- S5 的地址、结构、slot 表**不能直接搬到 GX9**；只能借鉴“层/粒度/时机”的方法。
- GX9 的 `0x7c02xxxx` 区可能是 AVIO 硬件寄存器，读错/写错可能冻结相机；先只读。
- 12-09 已证明 `0x8405056C` 函数入口 hook 会死机；**不要再对函数入口做任何写入/挂钩**。
- 本文的 GX9 反汇编结论均来自 `out/fw15/program.bin`（官方 1.5 明文），未接触相机。
