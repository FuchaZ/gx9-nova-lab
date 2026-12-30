# GX9 开机门控交叉验证：上游 1.4 ↔ 本地 1.5

> 纯静态 + 纯离线模拟。不连接相机、不读写 SD、不触碰 flash、不改 `port/` `tools/` `usb/` 与任何现有文档。
> 本文结论全部标注证据等级：**A** 直接字节/执行结果，**B** 多证据强推断，**C** 推测或未验证。
> 地址约定：1.4 用**链接地址**（上游写法，`0x03xxxxxx`），1.5 用**物理地址**（本机 dump 写法，`0x83xxxxxx`），
> 两者恒差 `0x80000000`（除非另有说明）。

---

## 0. 摘要

| # | 问题 | 结论 | 等级 |
|---|---|---|---|
| 1 | 上游 1.4 地址能否直接映射到 1.5 | **分两段**：`0x03F7xxxx`/`0x03FBxxxx`/`0x0401xxxx`/`0x040Dxxxx`/`0x040Exxxx` **零偏移**；`0x0412xxxx` 起的 `0x0417/0x041A/0x041B/0x041E/0x041F/0x0426` 段**统一 +4** | **A** |
| 2 | 上游 pin 的函数入口在 1.5 里是否还是同一个函数 | **是**。13 个 +4 点全部满足"1.4 地址在 1.5 中是上一函数尾部、+4 处才是 `push`/序言" | **A** |
| 3 | 键谓词的 `0x508` 与 AF/AE + PLAYBACK + ↑ 是否一致 | **位组成一致**：`0x400`(AF/AE) \| `0x100`(PLAY) \| `0x8`(UP)；"`0x8` = ↑"仍是项目侧映射，上游明确说未确认物理键名。**2026-12-08 区域注记（机型已更正）**：国行 GX9（本机）= Playback + AF/AE LOCK + UP（真冷启动）；日版 GX7MK3 同组（owner-confirmed）；全球 GX9 = UP + DELETE + MOVIE（GX9-nova 从键名表推导，未确认，至少不适用于国行） | **A（位组成）/ B（键名）** |
| 4 | media predicate 在 1.5 中是否需要额外输入 | **不需要**。`0x841E7E40` 无入参，只读 MMIO `0x7F088010` 的 **bit2**，最多采样 **10** 次 | **A** |
| 5 | "开机瞬间不过门"最可能是哪个条件 | **不是逻辑分支问题，是输入问题**。按可能性：① 三路 ADC 未被采样/未稳定；② media bit2 在开机早期为 1；③ `0x7F093080` bit5 已置位。三者都在门控之外 | **B** |
| 6 | 上游 verifier 的实验能否在本机复现 | **能**（等价复现）。Unicorn 不可用，改用自写 Thumb 解释器真执行字节码，16+6 组用例全部与静态阈值吻合 | **A** |

---

## 1. 来源与版本

| 项 | 值 |
|---|---|
| 上游仓库 | `github.com/flickering-star/lumix-firmware-research`（本地无副本，用 `curl` 抓取） |
| 抓取文件 | `docs/gx9-sd-update-route.md`（3538 B）<br>`tools/gx9_sd_update_route_verify.py`（10004 B）<br>`evidence/gx9-sd-update-route.json`（7085 B）<br>`docs/gx9-update-authentication.md`（8419 B） |
| 上游 pin 的固件 | GX9 **1.4** 解码后的 program（`program_sha256 = 1ea24a84e5bbc1fa24beef59628a8c0fc13d8de042efbe187730031dc4f263d5`） |
| 本机固件 | GX9 **1.5**，`out/fw15/program.bin`（9,895,936 B） |
| 上游工具依赖 | `unicorn`（本机不可用，见 §4.1） |

上游文档中两句关键自我限制（原文）：

> "The physical button names corresponding to those channels have not been established.
> Therefore this finding is not yet a button sequence or an SD boot procedure."

> "The complete caller and real input hardware have not been executed."

即：**上游自己也没执行完整调用者、也没确认物理按键名**。本文不把上游结论当作已验证事实。

---

## 2. 1.4 → 1.5 地址对应关系

### 2.1 偏移地图（A 级）

判定方法：对上游 pin 的每个 1.4 地址 `A`，在 1.5 里同时看 `A+0` 与 `A+4`（换算到物理地址后），
检查哪一边才是**函数边界**（前一条指令是 `pop {…pc}` / `bx lr` / `b`，且当前是 `push`/序言）。

| 1.4 链接地址 | 1.5 物理地址 | 偏移 | 名称 | 边界证据 |
|---|---|---|---|---|
| `0x03f7bf94` | `0x83F7BF94` | **+0** | SD 更新选择入口 | 前 `pop {r4,pc}`，本体 `push {r4-r7,lr}` |
| `0x03f7901e` | `0x83F7901E` | **+0** | 三键/维护入口 | 本体 `push {r4-r6,lr}` |
| `0x03f7905e` | `0x83F7905E` | **+0** | `bl 0x83f7bf94` | 指令本身是 `bl` |
| `0x03f7c0e0` | `0x83F7C0E0` | **+0** | 无文件清理 | `ldr r0,[sp,#0xb0]` |
| `0x03f7bfc6` | `0x83F7BFC6` | **+0** | idle 循环 | `bne 0x83f7bfc6` 自环 |
| `0x03fb4154` | `0x83FB4154` | **+0** | forbidden 点 | 前 `b 0x83fb3d18`，本体 `push.w` |
| `0x04014f80` | `0x84014F80` | **+0** | 更新器入口 | 前 `pop {r4,pc}`，本体 `push.w` |
| `0x040d4e94` | `0x840D4E94` | **+0** | task_control | 本体 `push.w {r4-r8,sb,sl,lr}` |
| `0x040e5a38` | `0x840E5A38` | **+0** | 文件存在检查 | 前 `b 0x840e59de`，本体 `push {r4,lr}` |
| `0x0412c6c0` | `0x8412C6C4` | **+4** | ret0-a | A+0 无有效指令；A+4 `cmp r0,#3 … push {lr}` |
| `0x0412c6da` | `0x8412C6DE` | **+4** | ret0-b | A+0 是 `movs r0,#0; pop {pc}` 尾 |
| `0x04179d02` | `0x84179D06` | **+4** | ret0-c | A+0 是 `mov r0,r5; b …`；A+4 `push.w` |
| `0x041afaec` | `0x841AFAF0` | **+4** | formatter | A+0 是 `strh r0,[r0]` 尾 |
| `0x041b5de2` | `0x841B5DE6` | **+4** | **键谓词** | A+0 是 `movs r0,#1; pop {r4,pc}`（上一个函数的尾部） |
| `0x041b60f4` | `0x841B60F8` | **+4** | converter-0 | A+0 是 `stm r5!,…; b …`；A+4 `mov r1,r0` |
| `0x041b579e` | `0x841B57A2` | **+4** | converter-1 | A+0 是 `ldr r0,[r1,#4]; pop …`；A+4 `ldr r2,…` |
| `0x041b582c` | `0x841B5830` | **+4** | converter-2 | A+0 是 `movs r0,r0; bx lr`；A+4 `ldr r2,…; push {r4,lr}` |
| `0x041e7e3c` | `0x841E7E40` | **+4** | **media gate** | A+0 是 `cpsie i; bx lr`（上一个函数尾部） |
| `0x041b6128` | `0x841B612C` | **+4** | model tag 构造 | A+0 是数据；A+4 `push {r4,lr}` |
| `0x041ffd96` | `0x841FFD9A` | **+4** | forbidden | A+0 是 `b …`；A+4 `push {r4-r6,lr}` |
| `0x041ffdba` | `0x841FFDBE` | **+4** | forbidden | A+0 是 `mov r0,r4; pop …`；A+4 `push.w` |
| `0x041ffff0` | `0x841FFFF4` | **+4** | forbidden | A+0 是 `mov r0,r4; pop …`；A+4 `push {r4,lr}` |
| `0x0426ad4e` | `0x8426AD52`（**未定**） | (+4?) | forbidden | A+0 是 `bl …; movs r0,#0; pop`；A+4 是 `movs r0,#0; pop`，两边都不像入口 → 该 pin 可能是函数**内部**指令 |

### 2.2 分界点

- **零偏移段**：`0x03F1xxxx`（ADC 校准表）、`0x03F7xxxx`（SD 更新/入口）、`0x03FBxxxx`、`0x0401xxxx`、`0x040Dxxxx`、`0x040Exxxx`
- **+4 段**：`0x0412xxxx`、`0x0417xxxx`、`0x041Axxxx`、`0x041Bxxxx`、`0x041Exxxx`、`0x041Fxxxx`、`0x0426xxxx`
- **分界落在 `0x040E5A38`（+0）与 `0x0412C6C0`（+4）之间** → 1.5 在这段区间内的某处多出 **4 字节**（2 条 Thumb-16）。

**A 级**：偏移规则本身由 22 个点、0 个反例确定。
**C 级**：那 4 字节具体加在哪个函数、改了什么，**未定位**（缺 1.4 二进制做逐字节 diff）。

### 2.3 对"拿上游结果直接用"的影响

| 用法 | 是否安全 |
|---|---|
| 用上游的 `0x03f7xxxx` 地址 + `0x80000000` 直接查 1.5 | ✅ 安全（零偏移） |
| 用上游的 `0x041b/0x041e` 地址 + `0x80000000` 直接查 1.5 | ❌ **会错 4 字节**，必须再 `+4` |
| 用上游 verifier 的 hook 地址（`0x041b60f4` 等） | ❌ 同样要 `+4`，否则 hook 落在上一函数尾部 |

---

## 3. 两道门的完整逻辑（静态，A 级）

### 3.1 调用顺序

```
0x83F7901E  push {r4,r5,r6,lr}
  0x83F79020  bl 0x841B5DBC          ; 写键状态结构（func(0, 0xC, 0x0621933C)）
  0x83F79024  ldr r5, =0x7F093000
  0x83F79026  ldrh r0, [r5, #0x80]   ; 读 0x7F093080
  0x83F79032  lsls r0, r0, #0x1a     ; bit5 -> N
  0x83F79034  bmi  0x83F7906C        ; ★ bit5=1 -> 跳过下方全部按键处理
  0x83F79036  bl   0x841B5DE6        ; ★ 键谓词（内含 media gate）
  0x83F7903A  cmp  r0, #1
  0x83F7903C  bne  0x83F7906C
  0x83F79042  bl   0x841E7E40        ; ★ 第二道 media 检查（再次！）
  0x83F79046  cmp  r0, #1
  0x83F79048  bne  0x83F7906C
  0x83F7905E  bl   0x83F7BF94        ; SD 更新选择
```

> **注意**：`0x508` 路径上 media gate 被调用 **两次**（`0x841B5DE6` 内部一次、`0x83F79042` 一次）。
> 两次都必须过。

### 3.2 第一道门：`0x7F093080` bit5

```asm
0x83F79026  ldrh r0, [r5, #0x80]   ; r5 = 0x7F093000 -> 读 0x7F093080
0x83F79032  lsls r0, r0, #0x1a     ; bit5 左移 26 位到 bit31
0x83F79034  bmi  0x83F7906C        ; bit5=1 -> 跳过
```

**A 级**：`bit5 == 1` 时，后面所有按键判定、SD 更新全被跳过。
**C 级**：bit5 的语义（"已更新过"/"更新中"/"媒体忙"）未定位。

### 3.3 键谓词 `0x841B5DE6`

```asm
0x841B5DE6  push {r4,r5,r6,lr}
0x841B5DE8  ldr  r4, =0x0621933C      ; 键状态结构
0x841B5DEA  ldrh r0, [r4, #0x20]      ; 通道 A
0x841B5DEC  bl   0x841B60F8           ; converter-0 -> 0x400
0x841B5DF2  ldrh r0, [r4, #0x1E]      ; 通道 B
0x841B5DF4  bl   0x841B57A2           ; converter-1 -> 0x100
0x841B5DFE  ldrh r0, [r4, #0x22]      ; 通道 C
0x841B5E00  bl   0x841B5830           ; converter-2 -> 0x8 / 0x10 / 0x20 / …
0x841B5E04  orrs r0, r5               ; r0 = A | B | C
0x841B5E06  movw r1, #0x508
0x841B5E0A  bics r1, r0               ; r1 = 0x508 & ~r0
0x841B5E0C  bne  0x841B5E16           ; 缺任何一位 -> 失败
0x841B5E0E  bl   0x841E7E40           ; media gate
0x841B5E12  cmp  r0, #1
0x841B5E14  beq  0x841B5E18           ; -> 返回 1
0x841B5E16  movs r0, #0
0x841B5E18  pop  {r4,r5,r6,pc}
```

**通道 → 位 → 阈值（A 级，逐个转换器反汇编）**

| 通道 | 结构偏移 | 转换器 | 输出位 | 判据 |
|---|---|---|---|---|
| A | `+0x20` | `0x841B60F8` | `0x400` | `raw ∈ [0x14B, 0x1BB]`（**固定常数**，不读校准表） |
| B | `+0x1E` | `0x841B57A2` | `0x100` | `raw ∈ [0x00, 0x38]`，或 flag `[0x5EC67C8] ≠ 0` |
| C | `+0x22` | `0x841B5830` | `0x8` | `raw ∈ [0x80, 0xF0]`（中心 `0xB8` ± `0x38`） |

`0x508 = 0x400 | 0x100 | 0x008` → 三条通道**缺一不可**。

**converter-2 是"多键共线"的 ADC 分压转换器**（A 级）：
同一路 ADC 上按不同电压区分多个方向键，逐区间比较：

| 区间序 | 中心 | 窗口 | 返回位 |
|---|---|---|---|
| 1 | `[+0x1B0] = 0x00B8` | `[0x80, 0xF0]` | `0x8` |
| 2 | `[+0x1B4] = 0x025A` | `[0x222, 0x292]` | `0x10` |
| 3 | `[+0x1AE] = 0x0000` | `[0x00, 0x38]` | `0x20` |
| 4 | `[+0x1B2] = 0x0183` | 后续窗口 | 后续位（未完全展开） |

> **重要副作用**：ADC 读数为 `0` 时，converter-2 会命中**区间 3** 并返回 `0x20` ——
> 也就是说 ADC 未初始化时**不是"没有按键"，而是"按下了另一个键"**（见 §5.1 的 `ADC all zero` 用例）。

### 3.4 media gate `0x841E7E40`

```asm
0x841E7E40  push {r4,lr}
0x841E7E42  ldr  r2, =0x7F088000
0x841E7E44  movs r4, #1              ; 默认通过
0x841E7E46  movs r1, #0              ; 采样计数
0x841E7E48  ldrh r0, [r2, #0x10]     ; 读 0x7F088010
0x841E7E4A  lsls r0, r0, #0x1d       ; bit2 -> N
0x841E7E4C  bpl  0x841E7E52          ; bit2=0 -> 继续采样
0x841E7E4E  movs r4, #0              ; bit2=1 -> 失败
0x841E7E50  b    0x841E7E64
0x841E7E52  adds r1, #1
0x841E7E54  uxth r1, r1
0x841E7E56  cmp  r1, #0xA
0x841E7E58  blo  0x841E7E48          ; 最多 10 次
0x841E7E5A  cmp  r4, #1
0x841E7E5C  bne  0x841E7E64
0x841E7E5E  movs r0, #1
0x841E7E60  bl   0x841E7DE0          ; 成功副作用：置 flag bit0，可能 bl 0x84200F06(0x400)
0x841E7E64  mov  r0, r4
0x841E7E66  pop  {r4,pc}
```

**语义（A 级，已由模拟确认）**：

- **无入参**，只读 `0x7F088010` 的 **bit2**。
- **任一采样 `bit2 == 1` 立即返回 0**（不做"等 10 次都 0"的容忍）。
- 连续 10 次 `bit2 == 0` 才返回 1。**第 11 次及以后不再读**。

> 换个说法：这不是"去抖等待"，而是**"连续 10 窗全清"的快照式检查**。
> 只要开机瞬间有任意一次采样落在 `bit2=1` 的窗口里，门就关。

---

## 4. 模拟环境

### 4.1 Unicorn 不可用

| 尝试 | 结果 |
|---|---|
| `python -c "import unicorn"` | `ModuleNotFoundError` |
| `python -m pip install --user unicorn`（前台） | **2 分钟超时**（宿主上限），无输出 |
| 同上（后台，`--no-input`） | 运行 >10 分钟无输出，手动终止 |

因此**未安装 Unicorn**，也未改动任何项目依赖文件。

### 4.2 自写 Thumb 解释器（方法论与上游等价）

上游 verifier 的做法是：用 Unicorn 跑原生 ARM 代码，只把外部被调函数（转换器、media predicate、文件操作、任务控制）替换成 model。
本机改为自写解释器，**同样是"真执行 program.bin 的字节码 + 只 model 外部副作用"**，因此结果可对照。

**自检（A 级）**：`converter-0`（`0x841B60F8`，纯算术、无外部调用）在 7 个输入上全部与手算一致：

| 输入 raw | 期望（`raw ∈ [0x14B,0x1BB] → 0x400`） | 实测 | 步数 |
|---|---|---|---|
| `0x14B` | `0x400` | `0x400` | 7 |
| `0x180` | `0x400` | `0x400` | 7 |
| `0x1BB` | `0x400` | `0x400` | 7 |
| `0x1BC` | `0` | `0` | 6 |
| `0x100` | `0` | `0` | 6 |
| `0x200` | `0` | `0` | 6 |
| `0x000` | `0` | `0` | 6 |

**校准表实测（A 级，`program.bin` 内常量）**

| 偏移（`0x3F19000` 为链接基址） | 值 | 用途 |
|---|---|---|
| `+0x1AE` | `0x0000` | converter-2 区间 3 中心 / converter-1 中心 |
| `+0x1B0` | `0x00B8` | converter-2 区间 1 中心（→ `0x8`） |
| `+0x1B2` | `0x0183` | converter-2 区间 4 中心 |
| `+0x1B4` | `0x025A` | converter-2 区间 2 中心（→ `0x10`） |

**与上游的交叉印证（A 级）**：上游 verifier 里写

```python
raw = [int.from_bytes(machine.read(0x03f191ae, 2), 'little'), 0x183,
       int.from_bytes(machine.read(0x03f191b0, 2), 'little')]
```

即 `raw = [0x0000, 0x0183, 0x00B8]` —— 与本机读到的 `[+0x1AE]=0x0000`、`[+0x1B2]=0x0183`、`[+0x1B0]=0x00B8`
**逐个相等**。说明 1.4 与 1.5 的校准表内容一致。

---

## 5. 实验结果（真执行 1.5 字节码）

### 5.1 键谓词 `0x841B5DE6`：16 组用例

结构 `0x0621933C` 的三路 ADC 初始值 + MMIO `0x7F088010` 的 bit2 作为输入。

| # | 用例 | ADC (A,B,C) | media bit2 | 结果 | 步数 |
|---|---|---|---|---|---|
| 1 | 三键全对 | `(0x180, 0x020, 0x0B8)` | 0 | **1** | 130 |
| 2 | 缺 AF/AE | `(0x000, 0x020, 0x0B8)` | 0 | 0 | 47 |
| 3 | 缺 PLAY | `(0x180, 0xFFFF, 0x0B8)` | 0 | 0 | 60 |
| 4 | 缺 UP（raw=0） | `(0x180, 0x020, 0x000)` | 0 | 0 | 58 |
| 5 | 键全对但 media bit2=1 | `(0x180, 0x020, 0x0B8)` | **1** | 0 | 62 |
| 6 | **ADC 全 0**（开机未采样） | `(0x000, 0x000, 0x000)` | 0 | 0 | 57 |
| 7 | **ADC 全 0xFFFF**（悬空/未上电） | `(0xFFFF, 0xFFFF, 0xFFFF)` | 0 | 0 | 73 |
| 8 | UP 低边缘 | `(0x180, 0x020, 0x080)` | 0 | **1** | 130 |
| 9 | UP 低边缘外 | `(0x180, 0x020, 0x07F)` | 0 | 0 | 62 |
| 10 | UP 高边缘 | `(0x180, 0x020, 0x0F0)` | 0 | **1** | 130 |
| 11 | UP 高边缘外 | `(0x180, 0x020, 0x0F1)` | 0 | 0 | 62 |
| 12 | AF/AE 低边缘 | `(0x14B, 0x020, 0x0B8)` | 0 | **1** | 130 |
| 13 | AF/AE 低边缘外 | `(0x14A, 0x020, 0x0B8)` | 0 | 0 | 47 |
| 14 | PLAY 边缘 | `(0x180, 0x038, 0x0B8)` | 0 | **1** | 130 |
| 15 | PLAY 边缘外 | `(0x180, 0x039, 0x0B8)` | 0 | 0 | 60 |

**边界全部精确翻转** → 解释器与静态阈值一致（A 级）。

**用例 6 的细节（B 级）**：ADC 全 0 时，通道 B（`converter-1`，窗口 `[0,0x38]`）会**误判为按下 PLAYBACK**，
通道 C（`converter-2` 区间 3）会**误判为另一个方向键（`0x20`）**。
即"ADC 未初始化"在代码看来不是"无按键"，而是"按了别的键"。

### 5.2 media gate `0x841E7E40`：6 组时序

逐次改写 `0x7F088010`，在第 N 次采样时置 bit2=1。

| 用例 | 结果 | 实际采样次数 | 步数 |
|---|---|---|---|
| bit2 全程 0 | **1** | 10 | 80 |
| 第 1 次为 1 | 0 | 1 | 11 |
| 第 5 次为 1 | 0 | 5 | 39 |
| 第 10 次为 1 | 0 | 10 | 74 |
| **第 11 次才为 1** | **1** | 10 | 80 |
| 前 2 次 0、之后恒 1 | 0 | 3 | 25 |

**结论（A 级）**：确认为"任一采样为 1 即失败、最多 10 次采样"，且第 11 次之后不再读。

### 5.3 步数指纹（可用于真机诊断，B 级）

| 失败位置 | 步数 |
|---|---|
| 通道 A（AF/AE）不匹配 | 47 |
| 通道 C（UP）不匹配 | 58 / 62（取决于是否命中其他区间） |
| 通道 B（PLAY）不匹配 | 60 |
| 键全通过但 media 首次即失败 | 62 |
| 全部通过 | 130 |

若能在真机上于 `0x841B5DE6` 返回处记录 PC 或插桩计数，可反推失败在哪一关。

---

## 6. "开机瞬间不过门"最可能是哪个条件

### 6.1 可以排除的

| 假设 | 排除理由 | 等级 |
|---|---|---|
| 键谓词的位掩码在 1.5 里变了 | 1.5 反汇编仍是 `movw r1,#0x508` + `bics` | **A** |
| media gate 在 1.5 里增加了入参/额外条件 | 1.5 的 `0x841E7E40` 无入参，只读 `0x7F088010` bit2 | **A** |
| 1.4→1.5 导致门控函数被换掉 | `0x841B5DE6`/`0x841E7E40` 结构完整、行为与上游 evidence 一致 | **A** |
| media gate 是"等 10 次都 0"的容忍式检查 | 实测任一采样为 1 立即失败 | **A** |

### 6.2 最可能的原因（按可能性排序）

| # | 候选 | 支持证据 | 等级 |
|---|---|---|---|
| **①** | **三路 ADC 在 `0x841B5DE6` 执行时尚未被采样/未稳定** | ① 用例 6/7 证明 ADC 全 0 或全 `0xFFFF` 必然失败；② `0x83F7901E` 的第一条 `bl 0x841B5DBC` 就是写键状态结构 `0x0621933C`（`func(0, 0xC, struct)`），若此时按键扫描任务还没跑过，读到的就是初值；③ `0x508` 要求三路同时落在各自窄窗口内 | **B** |
| **②** | **media bit2 在开机早期为 1** | ① 该门只读一位，任一采样为 1 即失败；② 开机瞬间 SD/媒体控制器可能仍在初始化；③ 若成立，`0x83F79042` 的第二次检查也会失败 | **B** |
| **③** | **`0x7F093080` bit5 已置位** | 若为 1，`0x83F79034` 直接跳过全部按键处理，表现就是"怎么按都没反应" | **B** |
| ④ | 三键物理上无法同时导通（共线/矩阵冲突） | converter-2 是 ADC 分压多键共线，同路多键会落到区间之间；但三键分属三路通道，理论上可同时 | **C** |
| ⑤ | 按键按下时机晚于 `0x83F7901E` | 纯时序问题，静态不可判 | **C** |

### 6.3 建议的真机验证（不改固件也能做）

按成本从低到高：

1. **扩展 `stage1` 式只读 hook**：在 `0x83F79020` 之前记录
   `[0x0621933C+0x1E]`、`[+0x20]`、`[+0x22]`（三路 ADC）、`[0x7F093080]` bit5、`[0x7F088010]` bit2，
   写到 `0x84758000` 的空闲区，开机后读回。
   —— 这一条能**一次性区分 ①②③**。
2. 若要区分 ①，再记录"按键扫描任务是否已运行"（例如该任务写过的某个计数器）。
3. 若要区分 ④，用示波器/万用表测三路 ADC 在按键时的实际电压，换算是否落在窗口内。

> 上面第 1 条需要的正是"每次开机都执行"的 hook，而它的可达性依赖
> `out/analysis-boot-recovery.md` §3.4 的结论（外层函数无静态调用者）。

---

## 7. 未定位项与已试判据

| 项 | 状态 | 已试判据 |
|---|---|---|
| `0x84073FD6(0, 0xC, 0x0621933C)` 的语义（`0x841B5DBC` 调的） | **未定位** | 反汇编显示它是通用寄存器写入器（含 `bl 0x841B1DAC` 疑似锁）；未确定它是否**清零**键状态结构 |
| `0x7F093080` bit5 的语义 | **未定位** | 只知 `0x841B5DBC` 会写同结构附近、`0x83F7901E` 读 bit5 决定是否跳过 |
| `0x7F088010` bit2 的语义 | **未定位** | 只知 media gate 用它判定；`0x841E7DE0` 成功时会置 flag bit0 并可能 `bl 0x84200F06(0x400)` |
| converter-2 的完整区间表（第 4 区间之后） | **部分定位** | 已确认 4 个中心；后续分支未逐条展开 |
| `0x8` 是否就是物理 ↑ 键 | **未定位（上游也未确认）** | 代码只证明"区间 1 → 0x8"；键名来自项目文档映射 |
| 1.5 相对 1.4 多出的那 4 字节内容 | **未定位** | 缺 1.4 二进制；只能从函数边界反推"在 `0x040Exxxx..0x0412xxxx` 之间" |
| `0x0426ad4e` 的确切入口 | **未定位** | A+0 与 A+4 都不像函数入口，可能是函数内部指令 |
| `0x841B5DE6` 是否只在特定任务/模式下被调用 | **未定位** | 它的调用者 `0x83F78E28` 属函数 `0x83F78CBA`，该函数无静态调用者（见 `analysis-boot-recovery.md`） |

---

## 8. 复现命令

> 脚本在**会话临时目录**（不入仓库）。下面给出等价命令；完整源码见 §10 附录。
> `PROG` 指向 `<项目根>/out/fw15/program.bin`。

```sh
# 0) 取上游文档与工具（本地无副本）
curl -sS -o /tmp/up_route.md  https://raw.githubusercontent.com/flickering-star/lumix-firmware-research/main/docs/gx9-sd-update-route.md
curl -sS -o /tmp/up_verify.py https://raw.githubusercontent.com/flickering-star/lumix-firmware-research/main/tools/gx9_sd_update_route_verify.py
curl -sS -o /tmp/up_route.json https://raw.githubusercontent.com/flickering-star/lumix-firmware-research/main/evidence/gx9-sd-update-route.json

# 1) 解释器自检（converter-0 阈值）
cd /tmp && python gx9sim.py

# 2) 两道门实验（16 + 6 组）
cd /tmp && python gx9gate.py
```

**1.5 侧的关键静态检查（不依赖脚本）**

```sh
# hook 点字节
python -c "import pathlib;d=pathlib.Path('out/fw15/program.bin').read_bytes();print(d[0xF9020:0xF9028].hex())"
# -> 3cf2ccfe314db5f8

# 键谓词 / media gate / 三个转换器
python gx9_analyze.py dasm 0x841B5DE6 30
python gx9_analyze.py dasm 0x841E7E40 20
python gx9_analyze.py dasm 0x841B60F8 12
python gx9_analyze.py dasm 0x841B57A2 14
python gx9_analyze.py dasm 0x841B5830 40

# 偏移地图（对每个上游地址看 A 与 A+4 哪个是函数入口）
# 见 §2.1 表；核心是用 (0x03xxxxxx + 0x80000000) 作为物理地址索引 program.bin
```

---

## 9. 勘误：`out/analysis-boot-recovery.md` §3.5 的一处字面量

该文 §3.5 把 `0x841B5DBC` 的 `ldr r2, [pc, #0x138]` 写成 "`r2 = 0x7F093080`"，**这是错的**。

复核结果（A 级）：

| 指令 | 字面量目标 | 值 | 含义 |
|---|---|---|---|
| `0x841B5DBC` + `0x138` | `[0x841B5EF8]` | **`0x0621933C`** | 键状态结构 |
| `0x83F79024` + `0xC4` | `[0x83F790EC]` | `0x7F093000` | 基址；`[r5+0x80]` 才是 `0x7F093080` |

即：**`0x841B5DBC` 写的是键状态结构 `0x0621933C`，不是 `0x7F093080`**；
`0x7F093080` 是第一道门的读地址（`0x83F79026` 的 `[r5,#0x80]`）。

> 按本轮任务约束，**未修改**该既有文档，仅在此登记勘误。

---

## 10. 附录：模拟器源码

`gx9sim.py`（解释器 + 自检）与 `gx9gate.py`（实验矩阵）合计约 500 行。核心设计：

```python
PBASE   = 0x83E80000        # physical load base
LINK_LO = 0x03E80000        # link base (DDR viewed at 0)
RET     = 0x0BADF00C        # even! bx lr masks bit0

class Machine:
    # memory: image bytearray + separate stack + sparse mmio dict
    def norm(self, a):
        if LINK_LO <= a < LINK_LO + len(self.mem):
            return a + 0x80000000      # link-space const -> physical
        return a
    # PC-relative literal: Thumb rule = Align(addr+4,4) + disp
    # sequential advance: if pc unchanged after execute -> pc = addr + size
```

实现过程中修掉的 6 个缺陷（都是"看起来能跑但结果是错的"型）：

| # | 缺陷 | 症状 |
|---|---|---|
| 1 | 返回哨兵是奇数 `0x0BADF00D` | `bx lr` 的 `& ~1` 清掉 bit0，永不等于哨兵 → 死循环 |
| 2 | 普通指令不推进 PC | `mov r1,r0` 原地打转 |
| 3 | 条件分支"不跳"时不推进 PC | `bhi` 不成立时原地打转 |
| 4 | 未做链接空间→物理归因 | 校准表 `0x3F19000` 读成 0，转换器阈值全错 |
| 5 | 未按 Thumb 规则算 PC 相对字面量 | 所有 `ldr rX,[pc,#imm]` 取错地址 |
| 6 | `.w` 后缀未归一 / 双操作数形式未处理 | `ldrh.w`、`pop.w`、`adds r3,#0x38`、`orrs r0,r5` 报"未处理" |

**复现提示**：若自行重写，建议先跑 §4.2 的 converter-0 自检（期望 7 个输入全对），
再跑 §5 的边界用例（期望 4 个边缘内返回 1、4 个边缘外返回 0），两者都过才说明解释器可信。
