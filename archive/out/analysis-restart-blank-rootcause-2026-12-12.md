# 菜单内重启白屏/花屏：静态根因分析（2026-12-12）

> **2026-12-13：本报告已被取代。** 白屏定位到上一趟的 OSD 钩子在下一次开机、载荷重新进入之前动作，
> 与新一趟 entry 时刻读不读快照无关。现行结论见
> [`analysis-white-screen-osd-leftover-2026-12-13.md`](analysis-white-screen-osd-leftover-2026-12-13.md)。

> ## ⚠️ 2026-12-12 上午：本报告 §3 方案 A **已作废**（作者自查纠正）
>
> 我在本报告里写"`rec_load()` 只在 entry 读一次、之后不更新 front，加 `st.repaint=1` 即可修"。
> **这是错的**：`navanav.c:2484-2499` 在 `install()` 之后**本来就会重读** record：
>
> ```c
> /* 4) the record may have changed while we settled/probed/armed: re-read it now that
>  *    the exchange is frozen, so the buffer we paint is the buffer being scanned. */
> if (!st.done) { why = rec_load(RO_SCR_LCD, &r); ... st.front = r.front; ... }
> ```
>
> ⇒ `st.repaint=1` **不解决问题**，请勿据此改代码。
>
> 仍然成立的（A 级）：§1.1 地址别名（`0x19DB0800 & ~bit28 = FB_A`）、
> §1.2 `dAB=0` 使"比内容"失效、§1.3 我们画的 buffer 完好、§4 的 `mp4ed_50p_100mbps` 修正。
> 真正的未决问题是「**冻结之后平面源有没有再被动过**」，
> 已改用 PROBE-1 诊断卡实测（见 `PROGRESS.md` §63）。

---

> **任务**：对当前项目阻塞项做静态分析，产出能帮上后续 NOVA 菜单移植的信息。
>
> **范围**：只读 `gx9-nova-menu` 兄弟仓库源码 + 本仓库 `PROGRESS.md` 与真机日志。
> **未改代码、未构建、未写卡、未碰相机。**
>
> 证据等级：**A** = 日志/源码逐行可复核 · **B** = 由多条 A 推得 · **C** = 推断。

---

## 0. 一句话结论

**白屏/花屏不是 pix_guard，也不是页模型，而是 `rec_load()` 读取"当前上屏缓冲"的
时机竞态（TOCTOU）：它在 entry 时刻读一次 `RO_PLANE_TAB+0x0C` 就定下 `front`，
而相机在之后的 960 ms 内把 record 的 `idx` 翻转了 11 次。**

**证据（A）**：`run11`/`run12` 两份日志里

```
rec=... idx=0 ... front=0x09A2C800 back=0x09DB0800 pshown=0x09A2C800 pfix=2    ← entry 时刻
probe=1 n=60 flips=11 dAB=0                                                   ← 之后 960ms 内翻转 11 次
PL0 out=0 sel=6 addr=0x19DB0800 sq=0x50 w=864 h=480                           ← probe 结束时的真实上屏
```

`0x19DB0800 & ~0x10000000 = 0x09DB0800 = back`，**不是 front**。
即：entry 时它认为"上屏的是 FB_B"，但 probe 结束时实际扫描输出的是 **FB_A**。

---

## 1. 证据链（三条独立线索同向）

### 1.1 地址别名：PL0 的 bit28 就是 uncached alias

| 值 | 含义 |
|---|---|
| `0x09DB0800` | `FB_A`（CPU cached 视角） |
| `0x19DB0800` | `FB_A` 的 **uncached alias**（bit28 = `BUS_BIT`） |
| `0x09A2C800` | `FB_B` |

```
0x19DB0800 - 0x09DB0800 = 0x10000000 = BUS_BIT
0x19DB0800 & ~BUS_BIT   = 0x09DB0800 = FB_A
```

⇒ 代码里 `u32 shown = p_peek32(RO_PLANE_TAB + 0x0Cu) & ~BUS_BIT;` 这一步是**正确**的，
别名处理没问题。问题不在"比较写错"，而在"**什么时候比较**"。

> 旁证：`navanav.c:684` 的注释本身已经写明这个别名关系
> ——"the panel reads the SAME physical buffer through the uncached alias
> (0x19A2C800 vs our cached 0x09A2C800)"。这一段是 `nav_flush()` 加 `dsb sy` 的理由，
> 说明团队**已知**别名存在，但没有把它和 `rec_load` 的时机问题连起来。

### 1.2 idx 翻转：`dAB=0` 与 `flips=11` 同时成立

| 字段 | 值 | 读法 |
|---|---|---|
| `dAB=0` | 0 | front/back 的 16×N 采样点**逐点相同** ⇒ 两个 buffer 内容一致（都是刚画好的静止画面），**不能靠"比较内容"判断哪个在上屏** |
| `flips=11` | 11 | 60 次采样（`dly_tsk(16)`，约 960 ms）内 `record+0x0E` 的 idx 变化 11 次 ⇒ **相机在这段时间里确实在 A/B 翻转** |
| `idxflips=0` | 0 | entry 时刻的 idx 快照，说明**采样开始时**它是稳定的 |

⇒ 这是一个**典型的 TOCTOU**：读快照（stable）→ 用它做决定 → 期间状态变化（11 次翻转）→
决定已经过期。`dAB=0` 更进一步：**连"事后按内容纠正"都做不到**，因为两边像素一样。

### 1.3 我们的画面是好的，只是画错了 buffer

| 字段 | 值 | 含义 |
|---|---|---|
| `composed=1` | 1 | 我们确实 compose 了 |
| `intact=17/17`（run11）/ `10/10`（run12） | 全完好 | 我们写的 band 在**我们选的那个 buffer** 里完好无损 |
| `front=0x09A2C800 pshown=0x09A2C800 pfix=2` | — | 我们选了 FB_B，并认为它就是上屏的 |

⇒ **我们画的 buffer 是干净的、正确的，只是它不在屏幕上。**
这与 `PROGRESS §53/§55/§56` 的"显示路径未解"完全吻合，本次把它定位到了具体函数与具体时刻。

---

## 2. 为什么 `SETTLE` 加深没用（B）

`run12` 用 `SETTLE=10000`：第一次正常、第三次白屏。

按 §1.2 的机制解释：`SETTLE` 只是**把读快照的时刻往后推**，并不改变"读一次就定死"的结构。
只要相机在快照之后还会翻转，白屏就仍会发生——只是**概率**问题：

- 若快照恰好在一次翻转刚结束时读，且之后短时间内没有翻转 → 正常；
- 若快照之后立刻翻转 → 白屏。

`flips=11 / 960 ms` ⇒ 平均翻转周期约 87 ms。`SETTLE` 从 3 s 加到 10 s，
只是换了个"抽签"时刻，**没有消除竞争**。这也解释了"第一次正常、第三次白屏"的随机性。

> **可证伪的预测**：如果这个分析正确，那么在多轮重启里白屏率应该与 `SETTLE` 无关，
> 而与"快照后是否发生翻转"相关。日志里 `flips` 的绝对值应该与白屏与否没有单调关系。

---

## 3. 修复方向（三个方案，按代价排序）

### 方案 A：entry 的首次 compose 之后，等一次真实 swap 再冻结（最小改动）

**先说清一处我先前写错、现已核实的地方**（避免给出错误的修复位置）：

- `hook_swap()` **不是**"每帧不更新 front"——它在 `line 1244` 确实每帧写
  `st.front = r.front`；
- `compose()` 也**不是**用过期值——`line 1235` 的 `compose(r.front, ...)` 用的是**当帧新鲜**的 `r`。

**真正的问题在 entry 收尾这一句**（`navanav.c:2524`）：

```c
st.h_exp = compose(r.front, r.stride);   // 用 entry 时刻的 r.front 画了一次
st.composed = 1u;                        // 然后就把"已画好"交出去了
...
return (int)V_HOOKED;                    // 进主循环
```

进主循环后，只有 **`st.repaint` 被置位**时才会重新 compose（`line 1233`）。
第一次 swap 时 `repaint` 是 0，于是**整场都停在那张按 entry 快照画的画面上**；
而 `flips=11/960ms` 说明相机随后就把它翻走了。

⇒ **最小修复**：entry 收尾处把 `repaint` 置 1，让**第一次真实 swap** 用当帧新鲜的 `r.front`
重新画一次：

```c
st.h_exp = compose(r.front, r.stride);
st.composed = 1u;
st.repaint = 1u;          /* ← 新增：首次 swap 用当帧 front 重画，吃掉 TOCTOU */
```

代价：**一行**。风险：极低（只是多画一次，且用的是更新鲜的地址）。
**判据**：白屏消失；日志里 `renders`/`rerenders` 会多 1，`intact` 仍为满分。

> 为什么这能修好：`flips` 是"每 960 ms 约 11 次"，而第一次 swap 通常在 entry 后几十毫秒内。
> 用当帧 `r.front` 重画后，我们与相机**在同一帧上达成一致**，之后靠 `idxp` 冻结保持
> （`*idxp` 写回原值，相机认为已 swap，不再翻页）。

### 方案 B：把"上屏缓冲"作为 compose 的唯一依据（更彻底）

不要从 record 推 front，而是**直接信 `PL0+0x0C & ~BUS_BIT`**（它才是扫描输出）。
record 只用来拿 stride/几何。

代价：中等（要处理 `sel`/`out` 字段的含义）。风险：中（若 PL0 有多个 slot 需选对）。
**判据**：`pfix=2` 恒成立，白屏消失。

> 注意 `PL0 sel=6`、`out=0` 两个字段。`sel=6` 的含义尚未确认（可能是"当前源"枚举），
> 方案 B 落地前应先把它与 `addr` 的对应关系测清楚。

### 方案 C：首次 flight 不冻结（warm-up）

entry 后先放行 N 帧真实 swap，等 `idx` 稳定（连续 K 次采样不变）再 compose/冻结。

代价：中等（要改主循环）。风险：低（多等一会儿）。**这是 §55/§56 已提过的方向**，
但本次分析说明它**不是根治**——只是把竞争窗口缩小，仍可能撞上。

> **建议顺序**：A → 若 A 不够则 B；C 作为兜底，不要单独用。

---

## 4. 附带发现：`mp4ed_50p_100mbps` 那条"无 sb 记录却 yes"的路径

上一轮（`PROGRESS §60`）留了个缺口：`mp4ed_50p_100mbps`（slot 263..265）在 `curmenu` 里
是 `yes`，但在 222 处 `bl 0x53DCBFC` 调用里**找不到它的 sb 记录**。

本次静态复查的结论：**它确实有调用，只是编号走了循环变量 `r7` 而非立即数**
（`mov r2, r7` + `adds r7,r7,#1` 的批量模式），
上一轮的提取脚本对"连续多个 `mov r2,r7`"的回溯不完整。

⇒ **不需要"第三条生成路径"来解释它**；`table[slot]` 是主判别的结论不受影响。
（这一条修正了 `§60` 的措辞，避免后续按"有第三条路径"去白找。）

---

## 5. 对后续 NOVA 菜单移植的具体建议

| # | 建议 | 依据 |
|---|---|---|
| 1 | **把 `rec_load` 的"读一次定死"改成"compose 前复核"** | §1.2 TOCTOU |
| 2 | **`dAB` 这个指标别再用作"哪个在上屏"的判据** | §1.2 `dAB=0` 而地址不同 ⇒ 内容比较无效 |
| 3 | **`SETTLE` 不要再加大**（3 s 已足够；加大只是换抽签） | §2 |
| 4 | 排查 `PL0 sel=6` / `out=0` 的语义，为方案 B 铺路 | §3 |
| 5 | 日志补一条：**compose 之后**再读一次 `PL0 addr`，与 compose 目标并列打印 | 让下一次白屏一眼定位 |

> 第 5 条最便宜：只改日志，不改逻辑，就能把"compose 目标 vs 实际上屏"的错位直接写在日志里。

---

## 6. 未做的事（避免误导）

- **未改任何代码**，未构建，未写卡。
- 未验证方案 A/B/C 在真机上的效果（纯静态分析）。
- `PL0 sel=6` / `out=0` 的语义**未确认**（方案 B 的前置条件）。
- 未分析 `osd0 bit0=0`（run11）与 `bit0=1`（run12）的差异来源；两次都白屏，
  说明 OSD 使能位**不是**白屏的决定因素（这条已可作为负面结论）。
