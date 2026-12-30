# GX9 三键门五值 trace（RAM-only）

> **2026-12-06 实测后更新**：工具已迁到 `0x84770000`（blob）/ `0x84771000`（日志），
> 当前 466 B 版本；真机结果见 `out/analysis-gate-trace-result.md`。
> 本文下面的 108 B / 0x84758000 段落保留作第一版设计记录，地址以结果文档为准。

> 2026-12-06 · **未连接相机、未发送**；blob **108 B**，USB 工具 dry-run 通过
>
> 依赖：`out/analysis-gate-crosscheck.md`（门控逻辑）、`out/analysis-trace-crosscheck.md`（源地址交叉验证）
>
> 产物：`out/GX9TRACE.bin`、`port/gx9_gate_trace.c`、`tools/gx9_gate_trace_build.py`、
> `usb/gx9_gate_trace.py`

---

## 0. 一句话

在 `0x83F79020` 处临时挂一个 **108 B** 的 RAM blob，记录 **ADC A/B/C、bit5 raw、bit2 raw、
scan ctx[0]、媒体门成功标志、converter-2 flag** 到 `0x84759000`，然后调原函数返回。
它**只写 RAM（`0x9c`）**，不写 flash/EEPROM，拔电池即恢复。

> **2026-12-06 修正**：第一版选了 `0x062191B5` / `0x05ECA8D0` / `0x05ECAC63` 等 RAM 地址，
> 并行会话的字节级扫描发现它们不是当前位值（0 引用或“门曾成功”标志）。现已改为直接读
> MMIO `0x7F093080` / `0x7F088010`，`log[7]` 也改标为原函数返回（预期 `0x200`）。

---

## 1. blob 与日志

| 项 | 值 |
|---|---|
| blob 入口 | `0x84758000`（108 B） |
| hook | `0x83F79020`：`3cf2ccfe`（`bl 0x841B5DBC`）→ `def3eef7`（`bl 0x84758000`） |
| 日志 | `0x84759000`，10 × u32 |
| 原函数 | `0x841B5DBC`（返回后 `bx lr` 回 `0x83F79024`） |

| log | 内容 | 地址 |
|---|---|---|
| `[0]` | magic `0x31545847`（`GXT1`） | — |
| `[1]` | ADC A raw（u16） | `0x0621935A` |
| `[2]` | ADC B raw（u16） | `0x0621935C` |
| `[3]` | ADC C raw（u16） | `0x0621935E` |
| `[4]` | **bit5 raw（u16）** | **`0x7F093080`** |
| `[5]` | **bit2 raw（u16）** | **`0x7F088010`** |
| `[6]` | scan ctx[0]（u32，结构首字，不是已确认的 key mask） | `0x062191A8` |
| `[7]` | 原函数 `0x841B5DBC` 返回值（**预期 `0x200`，不是 0/1**） | — |
| `[8]` | media gate 成功标志（u32） | `0x05ECA8D0` |
| `[9]` | converter-2 flag（u8） | `0x05ECAC60` |

顺序：先写快照，再调原函数，最后写 `log[7]`。如果 `log[7]` 还是 `0xFFFFFFFF`，
说明 blob 跑了、但原函数没返回；如果 `log[0]` 不是 magic，说明 hook 根本没执行。

> **它不直接记录“门过没过”**：`0x841B5DBC` 是键状态初始化包装，返回值是 `0x200` 或外设值。
> 要严格记录 `0x841B5DE6` 的 0/1 返回值，需要第二个 hook（`0x83F7903A` 之后）；第一版先看输入。

---

## 2. 用法

```bash
# 1. 构建 108 B blob（只写 out/）
python tools/gx9_gate_trace_build.py emit

# 2. dry-run：打印 hook/地址，不连相机
python usb/gx9_gate_trace.py

# 3. 相机进 service mode（04DA:2370），写入 blob + hook
python usb/gx9_gate_trace.py --send

# 4. 电源开关 OFF（待机，不拔电池）→ 再开机进 service mode
python usb/gx9_gate_trace.py --read

# 5. 写回原 hook（或拔电池）
python usb/gx9_gate_trace.py --restore
```

> `--send` 会先检查 `0x84758000..` 是否全 FF、hook 是否原值；任何不符就拒绝。
> 写后逐字回读；异常时自动尝试恢复原 hook。
> service mode 约 4 分钟自动关机，每 1–2 分钟点一下触摸屏。

---

## 3. 判读表

| 现象 | 含义 | 下一步 |
|---|---|---|
| `log[0] != GXT1` | hook 没执行：I-cache 旧指令 / 待机唤醒没重新走 `0x83F79020` / RAM patch 被清 | `--restore`；考虑可刷诊断包 |
| `log[1..3]` 全 `0x0000` 或全 `0xFFFF` | 三路 ADC 未采样/悬空 | 查 ADC/键扫描任务初始化时机 |
| `log[1]` 不在 `[0x14B,0x1BB]` | AF/AE 通道未命中 | 检查按键/校准 |
| `log[2]` 不在 `[0x00,0x38]` | PLAYBACK 通道未命中 | 同上 |
| `log[3]` 不在 `[0x80,0xF0]` | ↑ 通道未命中（项目侧映射，B 级） | 同上 |
| `log[4]` bit5 = 1 | 第一道门可能拦 | 查 `0x7F093080` bit5 |
| `log[5]` bit2 = 1 | media bit2 门可能拦 | 查 `0x7F088010` bit2 / 媒体初始化 |
| `log[6]` | scan ctx[0] 原始值，不是已确认的 key mask | 结合 ADC 判断 |
| `log[7] = 0x200` | 原函数正常返回 | 输入是否满足看 ADC/bit5/bit2 |
| `log[7] = 0xFFFFFFFF` | 原函数没返回 | 先查 trace 是否真的执行 |
| `log[8]` bit0 = 1 | media gate 曾成功 | 说明 bit2 在某个时刻为 0 |
| `log[9]` | converter-2 flag 原始值 | 辅助判断 |

> `0x508` 的**位组成**（`0x400|0x100|0x008`）是 A 级；`0x008 = ↑` 是项目侧映射（B 级）。
> 上游明确说物理键名未建立（`out/analysis-gate-crosscheck.md` §0/§3.3）。

---

## 4. 离线验证

```bash
python tools/gx9_gate_trace_build.py check   # 108 B，入口/大小/未定义符号
python tools/gx9_gate_trace_build.py dasm    # 反汇编确认读值/写日志/blx 原函数
python usb/gx9_gate_trace.py                 # dry-run
```

已确认：

- blob **108 B**，入口 `0x84758000`，`_end <= 0x84759000`，不碰日志区。
- 反汇编：`ldrh 0x7F093080` / `ldrh 0x7F088010`；ADC 从 `0x062191A8+0x1B2/0x1B4/0x1B6`
  （即 `0x0621935A/5C/5E`）；`0x05ECA8D0`、`0x05ECAC60`；`blx 0x841B5DBC`；
  `str r0,[r4,#0x1c]` 写 log[7]；`pop {r4,r6,r7,pc}` 返回 `0x83F79024`。
- 并行会话的独立 Thumb 解释器（`out/analysis-trace-crosscheck.md`）确认：
  - 10 个槽位写满、magic 正确、原函数返回值正确落盘、最终 `pc=0x83F79024`；
  - `r4-r11` 完好、`sp` 平衡、`bl` 上下文安全；
  - **机器码/ABI 合格**，第一版的问题全在源地址（已按它的第 1–5 条修正）。

`out/GX9TRACE.bin` sha256：
`8be55009f0d30b8faa8625c6f10771c6c9e4e151ec118a0fe422ef97be4680b0`

---

## 5. 风险

| # | 风险 | 级别 | 说明 |
|---|---|---|---|
| 1 | `0x9c` 写指令，I-cache 可能仍是旧指令 | **B** | 如果 `log[0]` 不是 magic，先 `--restore` |
| 2 | 待机唤醒不重新执行 `0x83F79020` | **B** | 日志不更新不代表门逻辑错；可能需要可刷诊断包 |
| 3 | 读 MMIO `0x7F...` | **B** | blob 在 CPU 上读，与门控代码同一地址（`0x83F79026`/`0x841E7E48`）；不是 USB 读外设 |
| 4 | `0x84758000` 在正常 P 模式是否空闲 | **C** | service mode 下全 FF；正常模式未验证。工具会拒绝非 FF 区 |
| 5 | 日志被正常固件覆盖 | **C** | `0x84759000` 在镜像尾部未用区；正常模式未验证 |
| 6 | 恢复 | **A** | 纯 RAM；`--restore` 写回原 hook，拔电池也恢复 |

> 下一步如果需要“门过不过”的严格 0/1，再在 `0x83F7903A`/`0x83F79048` 之后加第二个 trace 点，
> 记录 `0x841B5DE6` 的返回值；第一版先解决“输入是什么”。
