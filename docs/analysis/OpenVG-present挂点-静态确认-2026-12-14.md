# OpenVG / present 挂点 · 静态确认（2026-12-14）

> 承接 `OpenVG-GX9地址表-2026-12-13.md` §8（挂点选择）与
> `Luminol上游精读与GX9对照-2026-12-14.md` M1（menu_bg 的合成器挂点）。
> 本文只做**静态确认**：`postboot1` dump 的字节、可链式判据、跳板槽余量与距离。
> **未上机**；所有结论都可由 `out/openvg-probe/postboot1.bin` 复核。

---

## 0. 一句话

present 前的两个调用点（`0x047F3314` / `0x047F3454`）都是**干净的 4 字节 BL**，
前后没有 IT 块或 PC 相对依赖；用一个 **20 B 的共用链式跳板**即可同时接管两处，
现有跳板槽在 `0x03E9F0E4` 起还有 **28 B**——**够用，但只剩 8 B 余量**，建议另开一个 104 B 槽。

---

## 1. 字节证据（低 VA；高 VA = +0x80000000）

`postboot1.bin` 基址 `0x047F0000`，偏移 = 地址 − 基址。以下按 16-bit 半字手工解码。

### 1.1 路径 A：`0x047F3314`

```
047f3308  09 f8 04 70      ldrb / strb（与本挂点无关）
047f330c  f0 00 da fe      bl 0x047F40C4        ; commit
047f3310  65 48            ldr r0,[pc,#0x194]   ; present 的参数准备
047f3312  80 30            adds r0,#0x80
047f3314  f0 00 79 ff      bl 0x047F420A        ; ★ present
047f3318  d8 f8 20 00      ldr.w r0,[r8,#0x20]  ; present 的返回值立即被覆盖
047f331c  40 1c            adds r0,r0,#1
047f3320  05 d0            beq +0xA
```

### 1.2 路径 B：`0x047F3454`

```
047f3440  00 20            movs r0,#0
047f3442  f0 00 3f fe      bl 0x047F40C4        ; commit
047f3446  9a f8 00 00      ldrb.w r0,[r10]
047f344a  08 b1            cbz r0,+2
047f344c  ff f7 77 fd      bl 0x047F2F3E        ; ★ 固件自己的 VG 绘图层
047f3450  15 48            ldr r0,[pc,#0x54]
047f3452  80 30            adds r0,#0x80
047f3454  f0 00 d9 fe      bl 0x047F420A        ; ★ present
047f3458  13 4b            ldr r3,[pc,#0x4C]
047f345a  b8 f9 0c 10      ldr.w r3,[r7,#?]
```

**BL 解码复核**（Thumb-2 BL，S=0、J1=J2=1）：

| 站点 | hw1 / hw2 | imm11 | 目标 |
|---|---|---|---|
| `0x047F3314` | `0xF000` / `0xFF79` | `0x779` | `0x047F3314+4+0xEF2 = 0x047F420A` ✅ |
| `0x047F3454` | `0xF000` / `0xFED9` | `0x6D9` | `0x047F3454+4+0xDB2 = 0x047F420A` ✅ |
| `0x047F330C` | `0xF000` / `0xFEDA` | `0x6DA` | `0x047F330C+4+0xDB4 = 0x047F40C4` ✅ |
| `0x047F344C` | `0xF7FF` / `0xFD77` | — | `0x047F2F3E` ✅ |

---

## 2. 可链式判据（逐条）

| 判据 | 路径 A | 路径 B | 结论 |
|---|---|---|---|
| 目标是 4 字节对齐的 `BL`（`hw1 & 0xF800 == 0xF000`） | `f0 00 79 ff` | `f0 00 d9 fe` | ✅ |
| 前后没有 IT 块（`0xBFxx`） | 前后 16 B 无 | 前后 16 B 无 | ✅ |
| 前一条不是 PC 相对寻址的分支目标/可供指令 | `0x047F3310` `ldr r0,[pc,#0x194]` 独立 | `0x047F3450` `ldr r0,[pc,#0x54]` 独立 | ✅ |
| 替换后原 BL 的返回值被使用？ | `0x047F3318` 立即 `ldr.w r0` 覆盖 | `0x047F3458` 立即 `ldr r3` 覆盖 | ✅（可丢返回值） |
| 两个站点的原目标相同？ | `0x047F420A` | `0x047F420A` | ✅（可共用一个跳板） |
| 站点在可写的 postboot1 RAM？ | 与 funnel 同一段 | 同一段 | ✅（funnel 已实测可写） |

**结论：两处都可以用「4 字节 B.W → 跳板 → 原目标」的链式钩子，且两处可共用跳板**
（原目标相同、返回值不被使用）。

---

## 3. 距离与跳板槽

### 3.1 距离（必须在 ±16 MiB 内）

| 从 | 到 | 距离 | 是否在射程 |
|---|---|---|---|
| `0x047F3314` | `0x03E9F0E4` | `0x954230` ≈ 9.78 MB（9.33 MiB） | ✅ |
| `0x047F3454` | `0x03E9F0E4` | `0x954370` ≈ 9.78 MB（9.33 MiB） | ✅ |
| `0x03E9F0E4` | `0x047F420A`（B.W 回原目标） | `0x955126` ≈ 9.78 MB（9.33 MiB） | ✅ |
| `0x03E9F0E4` | payload `0x00A1xxxx` | ≈ 55 MB | ❌ BL 不可达 → 必须 `ldr + blx` |

### 3.2 现有槽的占用

`0x03E9F098..0x03E9F0FF` = 104 B（loader 槽的 padding，`0x03E9F100` 起是 loader_status）：

| 区间 | 大小 | 用途 |
|---|---:|---|
| `0x03E9F098..0x03E9F0C7` | 48 B | swap funnel 跳板（`stub.S`） |
| `0x03E9F0C8..0x03E9F0E3` | 28 B | OSDOFF visibility 跳板（`stubv.S`） |
| `0x03E9F0E4..0x03E9F0FF` | **28 B** | **空闲** ← 本文建议的新跳板 |

### 3.3 共用跳板的尺寸（20 B）

```
03e9f0e4  push {r0-r3, lr}        ; 2 B  保存参数与返回地址（lr = 站点+4）
03e9f0e6  ldr  r12, [pc, #imm]    ; 2 B  payload 钩子地址（|1，Thumb）
03e9f0e8  blx  r12                ; 2 B  调用 C 钩子
03e9f0ea  pop  {r0-r3, lr}        ; 2 B  恢复 lr（原 BL 的返回地址）
03e9f0ec  b.w  0x047F420A         ; 4 B  尾跳原 present（不改变 lr 语义）
          .literal hook           ; 4 B
```

合计 **20 B**，占用 `0x03E9F0E4..0x03E9F0F7`，余 **8 B** 到 `0x03E9F0FF`。

**风险**：8 B 余量没有任何容错空间（例如再加一个计数器/调试分支就不够）。
**建议**：为 present 钩子另开一个 104 B 的槽（postboot1 内找一段 `0xFF` padding，
或复用 `0x03E9F000` 之前的 loader 页面），把现有槽留给 swap + OSD。

---

## 4. `sites.h` 增量草案（未落地）

> `port/gx9/navv4/sites.h` 与 `port/gx9/hookdraw/sites.h` 必须字节一致
> （`check_navv4.py` group 15）；落地时两处同时改。

```c
/* ---------------------------------------------------------------------------
 * 3. present 前的 VG/HUD 挂点（navv25，静态确认 2026-12-14）
 * ------------------------------------------------------------------------- */
/*   047f3310  65 48          ldr  r0,[pc,#0x194]     \
 *   047f3312  80 30          adds r0,#0x80            > present 的参数准备
 *   047f3314  f0 00 79 ff    bl   0x047F420A         <- ★ 站点 A
 *   047f3318  d8 f8 20 00    ldr.w r0,[r8,#0x20]      (返回值被覆盖)
 *
 *   047f344a  08 b1          cbz  r0,+2
 *   047f344c  ff f7 77 fd    bl   0x047F2F3E         固件自己的 VG 绘图层
 *   047f3450  15 48          ldr  r0,[pc,#0x54]
 *   047f3452  80 30          adds r0,#0x80
 *   047f3454  f0 00 d9 fe    bl   0x047F420A         <- ★ 站点 B
 *   047f3458  13 4b          ldr  r3,[pc,#0x4C]       (返回值被覆盖)
 *
 * 两处原目标相同、返回值都不被使用 => 可以共用一个链式跳板。 */
#define PRESENT_A        0x047F3314u   /* [O] f0 00 79 ff = bl 0x047F420A */
#define PRESENT_B        0x047F3454u   /* [O] f0 00 d9 fe = bl 0x047F420A */
#define PRESENT_ORIG     0x047F420Au   /* [O] swap caller (sites.h §1 已记录) */
#define PRESENT_STUB     0x03E9F0E4u   /* 28 B free after swap (48) + OSD (28) */
```

> 注意：`PRESENT_ORIG 0x047F420A` 已在上游 `sites.h` 的 `CHK_INDEXWRITE`
> 注释里出现（作为 funnel 的唯一调用者）；这里是同一个函数。

---

## 5. 两种接法的对比

| 接法 | 做法 | 优点 | 风险 |
|---|---|---|---|
| **A. 共用跳板（本文推荐先验证）** | 两个 BL 都改 `B.W 0x03E9F0E4`；跳板 `push/blx/pop/b.w` | 只需 20 B、一个 C 钩子；两处时序一致 | 现有槽余 8 B；present 内部若还有 front 写，仍可能闪烁 |
| B. 只钩路径 B（`0x047F3454`） | 只改一处，紧跟在固件自己的 VG 绘制之后 | 最接近 menu_bg 的「合成后」时序 | 只覆盖带 `cbz` 的那条路径；另一条路径的 HUD 会缺 |
| C. 新开 104 B 槽 | 在 postboot1 找新 padding，放两个独立跳板 | 余量充足、可加计数/调试 | 需要先找到并验证一段可写 `0xFF` |

**推荐顺序**：先在现有 28 B 里做 A（一次飞行验证「present 前画卡片是否无闪烁」），
若成立再迁到 C 做产品化；B 只作为 A 失败时的对照。

---

## 6. 仍需上机确认的三件事

1. **present 内部是否还有一次 front 写**（决定「present 前画」是否会被覆盖）。
   静态上 `0x047F420A` 只做 `funnel → *idxp = new index`（sites.h §1），
   但 EGL 驱动提交（`0x04809F10`）可能写 front；**待验证**。
2. **两处站点的实际调用频率**（UI 路径 A/B 是否每帧都走；可能只有一条路径在 LCD 上）。
   用钩子里的计数器记录即可。
3. **跳板槽 `0x03E9F0E4` 在运行期是否真为 `0xFF`**（静态是 loader padding，运行期可能被
   loader 写 status）。上机前先只读采样一次。

---

## 7. 与 M1（menu_bg）的对应

| menu_bg（S5） | 本文（GX9） |
|---|---|
| 页面合成器 `0x072895F8/0x0728962E` 的 BL 钩子 | present `0x047F3314/0x047F3454` 的 BL 钩子 |
| `next_fn` 先跑，钩子在其后混合帧缓冲 | 钩子在 present **之前**画 VG（present 尚未执行） |
| `vgFinish` 排空 GPU 再 CPU 混合 | 由 present 自身的 EGL 提交排空；或钩子内 `eglWaitClient` |
| 960×640 全屏 NEON 混合 | 卡片区域 VG 绘制（无需 CPU 混合） |
| 透明帧（LiveView）永不混合 | 用 `record` 的 surface/front 判断是否为取景帧 |

**关键差异**：S5 的 menu_bg 在 `next_fn` **之后**写（合成完成后），GX9 的 present 钩子在
present **之前**写（提交前）。两者都在「本帧最后一次写 front 之后、扫描之前」，
但 GX9 需要先确认 present 内部不再写 front（§6.1）。

---

## 8. 结论

- 两个 present 站点**都是合法、可链式、可共用的 4 字节 BL**。
- 现有槽余 **28 B**，20 B 的共用跳板**刚好够**；建议 A 先验证、C 再产品化。
- `sites.h` 增量草案已给出；落地时同步 `hookdraw/sites.h`。
- **未上机**，下一步是一次只读采样 + 一次 A 接法的飞行（需要用户点头写卡）。
