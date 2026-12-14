# NOVA 菜单触发变化排查（2026-12-11，修正版）

> 本文对象：**我们自己的项目 `FuchaZ/gx9-nova-lab`（当前仓库）**。
> `frxncyyy/nova`（上游 NOVA）与 `hoangphi01/novax9` 是外部参考；
> `<兄弟工作树>` 是载荷源码工作树，不是项目本体。
>
> 修正说明：本文早前版本把差异归因于“novax9 的 `0x8407D06A` 钩子点”。
> 用户澄清后，结合本仓库 `GX9-刷机成功记录-2026-12-08.md` 与字节级反汇编，
> 结论已改为：**触发链没有被 novax9 破坏；12-08 的热插卡路径仍在当前固件里，
> 变的是卡侧 CFG/载荷与挂载状态。** 见 §7 更正记录。

> **2026-12-11 晚更新**：已用当前基线（`88bac8f7`/`d0b69c04` + w300 语言包）**复现“插卡即出菜单”**，
> 不需要再拍照写卡；与本文 §0 的 12-08 行为一致。之前的“必须拍一张”是特定 CFG/挂载时机下的窄口径，
> 不是落点限制。

---

## 0. 结论先行

1. **2026-12-08 我们项目就能“相机开着取景 → 插卡 → 约 5 秒出 NOVA 菜单”**。
   当时刷的是 `GX9_minimal_v52.bin`，program 只差 4 处 / 189 B：
   `0x03E9F000` 152 B loader stub、`0x03E9F100` 32 B status、版本字节、
   `0x8407D030 = 21 f6 e6 ff`（`bl 0x03E9F000`）。卡是 `NOVANAV_EDIT` 199,236 B，
   `NOVAHOLD.CFG` 只有 `SETTLE=3000`，没有 FUSE/SAFE/IDGATE/PERSIST。
2. **当前 `v171_restore` 的固件分区与 12:18 minimal base 逐字节相同**（只有 UPD
   header/CRC/签名不同）。`0x8407D030 = 21 F6 E6 FF`、`0x03E9F000` 152 B stub 都在；
   loader status 能读出 `open_rc=0 / bytes_read=0x38750 / ret=0`，`0x38750` = 231,248，
   正好是 N12 载荷大小。**卡被完整读入过，触发链没有丢。**
3. **当前与 12-08 的主要差异在卡侧**：
   - `SETTLE=8000`（12-08 是 3000）：在卡挂载回调里阻塞 8 秒；
   - `FUSE=1 / SAFE=1 / IDGATE=1`（12-08 全无）：装前写卡、查安全文件、查站点原值；
   - N12 `PERSIST=1`（12-08 无）：常驻 keyhook 残留会让下一次安装被 IDGATE 以
     `why=0x35` 拒绝；
   - 128 GB TF + SD 卡套的挂载/写入不稳定。
   这些足以把“热插卡 5 秒出菜单”变成“第一次只扫卡，要带卡重启/拍照写卡”。
4. **novax9 的 `0x8407D06A` 只是次要参考，不是根因**。它在同一卡事件回调里比
   `0x8407D030` 晚 `0x3A`；官方指令是 `bl 0x8420A77C`（`r0=0, r1=0xA8`，返回值未被使用），
   novax9 把整条替换成自己的 loader，并尾调原函数，所以体感“插卡即读”。
   我们 12-08 在更早的 `0x8407D030` 点也能即时，说明点位本身不是问题。
5. **上游 NOVA（frxncyyy/nova）的架构差距**：`nova_entry` 在 loader/media task 上下文
   只清 BSS、拷 .data、`acre_tsk(TA_ACT)` 创建任务；任务里才等 `fw_ready()`
   （UI app 1、live-view mode 0x18、funnel 原字稳定 600 ms），然后 bringup/install。
   我们的 `entry()` 直接在卡挂载回调里 `dly_tsk(SETTLE)` + install/compose，
   这是“第一次挂载失败、第二次才成功”的结构性原因，也是长期要改的地方。
6. **auto 桩更正**：`10 b5 5c f6 db f6 10 bd` 反汇编为
   `push {r4,lr}; bl 0x841B5DBC; pop {r4,pc}`，是**纯转发桩**，不是
   `0x83F6D5B4`（UI receive）。它既不读卡，也不触发菜单；`GX9_auto_stage1_3key`
   与 `8FA2D101` 的 8 B 桩逐字节相同。`gx9-main/CURRENT.md` 里“auto 桩会
   `bl 0x83F6D5B4`”的说法应更正。

---

## 1. 12-08 成功记录（本仓库事实）

`GX9-刷机成功记录-2026-12-08.md` 原文：

| 项 | 值 |
|---|---|
| 刷入包 | `GX9_minimal_v52.bin` |
| program 明文差异 | **4 处 / 189 B**：stub 152 B + status 32 B + 版本字节 + hook `21f6e6ff` |
| hook | `0x0407D030 = 21f6e6ff`（`bl 0x03E9F000`） |
| stub | `0x03E9F000 = 7fb588b0214c224e…`（152 B loader stub） |
| status | `0x03E9F100 = 00000000 34ff0200 00000000 01000000` |
| 读卡结果 | `0x0002ff34` = 196,404，正好是当时卡上 `GX9LDR.BIN` 大小 |
| 操作 | 三件套拷卡根 → 安全弹出 → **相机开着取景 → 插卡 → 等约 5 秒** |
| 结果 | 满屏中文 NOVA 界面，交互正常 |

这条记录直接证明：**“插卡即读卡 → 出菜单”不需要 auto 桩，也不需要 novax9 的
`0x8407D06A` 点位；`0x8407D030` + 152 B stub 本来就能做到。**

---

## 2. 当前固件的字节级状态（已证）

### 2.1 各底包关键字节

| 包 / 来源 | program 明文 sha256 前 16 | `0x83F79020` auto hook | `0x84759000` auto 桩 | `0x8407D030` 卡钩子 | `0x8407D06A` |
|---|---|---|---|---|---|
| 官方 1.5 | `72f1c9063ed462c6` | `3c f2 cc fe` | FF | `ff f7 5d fc` | `8d f1 87 fb` |
| novax9 1.6 | `548fcb3cce227d1b` | `3c f2 cc fe` | FF | `ff f7 5d fc` | `62 f3 c9 f7`（→ `0x847E0000`） |
| `GX9_auto_stage1_3key` | `69599d71972e29f4` | `df f3 ee f7` | `10 b5 5c f6 db f6 10 bd` | 官方 `ff f7 5d fc` | 官方 |
| `GX9_minimal_v153` / 12:18 原包 / `v171_restore` | `fa7b3d2b54dd8e69` | `3c f2 cc fe` | FF | `21 f6 e6 ff` | 官方 |
| `GX9_minimal_v153_auto_card_v170` / v172 | `9b4d579c5a023f5a` | `df f3 ee f7` | `10 b5 5c f6 db f6 10 bd` | `21 f6 e6 ff` | 官方 |

> `0x84759000` 的 8 B 桩反汇编：`push {r4,lr}; bl 0x841B5DBC; pop {r4,pc}`。
> 它是纯转发，不是 loader，也不是 UI receive。

### 2.2 minimal base 的 4 处 program 差异（审计工具输出）

```
program+0x01f000    152 B   ← loader stub（运行时 0x03E9F000）
program+0x01f100     32 B   ← loader status（运行时 0x03E9F100）
program+0x0e0002      1 B   ← 版本字节
program+0x1fd030      4 B   ← 卡钩子 21 f6 e6 ff
```

### 2.3 152 B stub 的行为（反汇编）

```
0x03E9F000  push {r0-r6,lr}; sub sp,#0x20
0x03E9F008  [status+0xc]++                       ; tries
0x03E9F018  blx fs_open(a:\GX9LDR.BIN, mode=2)
0x03E9F01c  status[0] = open_rc ; 失败则跳收尾
0x03E9F020  blx fs_read(handle, 0x04758000, 0x100000)   ; 最多 1 MiB
0x03E9F02c  status[1] = bytes_read
0x03E9F030  blx fs_close
0x03E9F036  bytes_read < 12 → 收尾
0x03E9F03a  校验 [0x04758000] == GXLD
0x03E9F042  dcache clean + icache invalidate
0x03E9F04e  blx 0x04758009（entry = base + (u32)[base+8]）
0x03E9F054  status[2] = entry 返回值
0x03E9F05e  尾调原 0x8407C8EE（返回值进事件状态机）
```

要点：**每次事件都读卡**；不区分事件码；读满 1 MiB；总是尾调原函数。
这与 `out/analysis-ldrhook-p0.md` 的 204 B 版本同源，152 B 是 12-08 实际成功版。

---

## 3. 为什么现在“不再插卡即出菜单”

### 3.1 卡侧 CFG 差异（主因）

| 键 | 12-08 成功卡 | 当前 N12 卡 | 当前 1cda2a30 卡 |
|---|---|---|---|
| `SETTLE` | **3000** | **8000** | **8000** |
| `FUSE` | 无 | **1** | **1** |
| `SAFE` | 无 | **1** | **1** |
| `IDGATE` | 无 | **1** | **1** |
| `PERSIST` | 无 | **1** | 无 |
| `LUTAPPLY` | 无 | 2 | 2 |
| `LUTKEEP` | 无 | 1 | 1 |
| `KEY_BACK` | `0x480` | `0x80` | `0x480` |

- **`SETTLE=8000`**：`entry()` 在卡挂载回调里 `dly_tsk(8000)`。12-08 的 3000 已经能等出
  5 秒菜单；8000 会把回调阻塞更久，容易撞上相机重挂载/关机/超时。`CURRENT.md`
  也记录过 `SETTLE=8000` 在 navv15 上单独造成重启循环。
- **`FUSE=1`**：装前写 `GX9BOOT.RUN` 并回读；卡套写入不稳定时 `why=0x31`，菜单不装。
- **`SAFE=1`**：卡根若有 `GX9SAFE.TXT` 直接 `why=0x32`，不装。
- **`IDGATE=1`**：检查 `0x0480A442` 等站点原值；上一轮 `PERSIST` keyhook 残留时
  `why=0x35`，不装。`BOOT7-IDGATE35` 日志就是实例。
- **`PERSIST=1`**：keyhook 活过 `entry()`；换卡/热插前不拔电池 ≥10 秒，下一次安装
  就可能被 `0x35` 拒绝。
- **`SETTLE=8000` + 三闸门 + PERSIST** 的组合，把 12-08 的“一次热插即成功”
  变成了“第一次只扫卡，要带卡重启/拍照写卡”。

### 3.2 操作方式差异

- 12-08 是 **相机已经开着取景，再插卡**（热插）。此时 UI/扫出已就绪，
  `0x8407D030` 回调里的 `entry()` 等 3 秒就能装。
- 如果是 **插着卡开机**，第一次“快读”只是启动扫卡；真正挂载回调可能被推迟到
  第二次带卡重启/拍照写卡。`N12-SUCCESS-20261211-BOOT3` 的 `boot=3` 就是
  “重启两次后第三次成功”的记录。
- 因此“插卡即出菜单”与“插着卡开机等菜单”不是同一条路径，不能混为一谈。

### 3.3 卡挂载可靠性

- 128 GB TF（microSD）+ SD 卡套；相机首次插卡间歇报“重新插入 SD 卡/换一张卡”、
  甚至“卡已满”，相机内格式化后仍出现。
- 挂载失败时 `0x8407D030` 回调不触发，就不会读卡；这不是载荷/菜单代码问题。
- 需要重插/换卡套、清洁金手指/卡座、直读 microSD；仍异常则做 2 GB 写读校验，
  或经确认重分区 32 GB FAT32。

### 3.4 已排除

- 不是 novax9 的固件残留：当前 program 分区与 12:18 minimal base 逐字节相同；
  `0x8407D06A` 已回到官方 `8d f1 87 fb`；`eep_fix policy=0`。
- 不是 auto 桩：minimal base 没有 auto 桩；12-08 成功时也没有。
- 不是 `0x8407D030`/152 B stub 丢失：回读和反汇编都确认存在。
- 不是 loader 读不到卡：`bytes_read=0x38750` 证明读满 231,248 B。

---

## 4. 上游对照

### 4.1 `frxncyyy/nova`（GX80 NOVA）

`developer/DEVELOPERS.md` §5.1 与 `src/fw.c`：

- **每次卡挂载**（media task）由固件内 loader 读 `a:\GX80LDR.BIN` 到 `0x800000`，
  校验 `GXLD` 头，跳到 `+8`。
- `nova_entry()` 在 loader 上下文**只做三件事**：清 BSS、拷 .data、`acre_tsk(TA_ACT)`
  创建任务。注释原文：
  > `nova_entry runs in the loader's context (media task, right after the card mounts,
  > possibly long before the UI is up): it only clears BSS, copies .data, and creates
  > NOVA's task.`
- `nova_task()` 才等待：
  - `st_ui_app() == 1`；
  - live-view memory mode `p_peek32(0x03c5b1f4) == 0x18`；
  - postboot1 funnel 原字（或我们的 b.w）；
  - 以上稳定 `READY_STABLE_MS = 600 ms`；
  - 然后 `nova_bringup()` → 安装 key hook / features / compose。
- 另有 `CARD_SETTLE_MS = 4000`：卡插入后 4 秒内不做文件访问（相机在重挂载）。
- 还支持 `DISP` 安全启动、`NOVA.RUN` 崩溃熔断。

**差距**：我们的 `entry()` 不是“创建任务后返回”，而是在卡回调里 `dly_tsk(SETTLE)`
并完成 install/compose。回调被占住，UI 未就绪时只能失败等下一次挂载。

### 4.2 `hoangphi01/novax9`（GX9 外部实现）

- 固件 diff：`0x83F1801A` policy `00→01`；`0x8407D06A` 官方 `bl 0x8420A77C`
  改为 `bl 0x847E0000`；新增 352 B loader。
- 在同一卡事件回调里，`0x8407D06A` 比我们的 `0x8407D030` 晚 `0x3A`。
- loader 反汇编要点：
  - 保存 `r0-r3`、APSR；
  - 检查键结构 `0x062191A8` 与 LUT 调用点 `0x0403F31E` 原字 `fb37f7ff`；
  - `fs_read(a:\GX9LDR.BIN → 0x04758000, max 0x80000)`；
  - 校验 `GXLD`、size、entry（≥12 且 < size）；
  - clean/invalidate cache；`bx base+entry`；
  - **尾调原 `0x8420A77C`**（原指令的返回值本来就没被使用）。
- 它没有改我们的 `0x8407D030`；`0x8407D030` 在官方与 novax9 里都是
  `ff f7 5d fc`。所以“novax9 让插卡即读”是因为它选了回调后半段的媒体调用点，
  不是因为它改了我们卡钩子。

**可借鉴**：`0x8407D06A` 作为“第二触发点/重试点”是有依据的；但 12-08 证明
`0x8407D030` 本身也能即时，所以优先修卡侧与 entry 架构，不急着改固件。

---

## 5. 验证矩阵（先做卡级，不动固件）

已生成：`out/card-trigger-hotplug-2026-12-11/`（载荷 `88bac8f7…`）。

| # | 卡 | 关键 CFG | 目的 |
|---|---|---|---|
| A | `out/card-novanav-edit/` | 12-08 原卡：`SETTLE=3000`、无闸门 | 最直接复现旧行为；若 A 成功，固件/触发链确认完好 |
| B | `card-trigger-hotplug` 默认 | `SETTLE=3000`、闸门全关、`PERSIST=0` | 当前载荷 + 旧时序，验证载荷本身 |
| C | `NOVAHOLD.CFG.gates` | `SETTLE=3000`、三闸门开、`PERSIST=0` | 判断闸门是否破坏热插卡 |
| D | `NOVAHOLD.CFG.settle8000` | `SETTLE=8000`、闸门关、`PERSIST=0` | 判断 8 秒阻塞是否破坏热插卡 |
| E | 当前 N12 卡 | `SETTLE=8000`、三闸门、`PERSIST=1` | 现状对照 |

操作（A–D 都一样）：拔电池 ≥10 秒 → 开机进 P/取景 → **相机开着时插卡** → 等 3–10 秒。
不要“插着卡开机”来判断热插卡路径。

判读：

- A 成功：我们的固件和 `0x8407D030` + 152 B stub 没问题；后续只需优化卡 CFG/载荷。
- B 成功、C 失败：闸门（优先查 `SAFE`/`IDGATE`/`FUSE`）是主因。
- B 成功、D 失败：`SETTLE=8000` 是主因。
- B 失败：当前载荷 entry/卡挂载本身有问题，下一步用 marker 包定位，或改 entry 架构。

---

## 6. 优化方案

### L1（零固件、零代码，先做）

1. 用 §5 的 A/B/C/D 找到具体变量；
2. 日常卡把 `SETTLE` 调回 3000 左右，关掉不必要的 `FUSE/SAFE/IDGATE/PERSIST`；
3. 热插卡时保持“相机已取景再插卡”；换卡前拔电池 ≥10 秒；
4. 解决 TF+SD 卡套的挂载/写入可靠性。

### L2（载荷源码，推荐长期方案）

照上游 NOVA 模型改造 `navv4` 的 `entry()`：

- `entry()` 只做：payload 自校验、`init_mem`、`ui_init`、`cfg_load`、装前闸门、
  `key_setup`、页面初始值；
- 用 GX9 SDK 已有的 `acre_tsk`（`0x03FC2820`）、`T_CTSK`、`TA_ACT` 创建任务，
  栈放 `.bss`（24 KiB 量级）；
- 任务里等待“扫出记录稳定”而非固定 `SETTLE`：
  - `rec_load(RO_SCR_LCD, &r) == 0` 连续稳定 600 ms（对标上游 `READY_STABLE_MS`）；
  - 可选再加 UI app/live-view 判据（GX9 对应地址需另定位）；
  - 然后用现有 `install()`/`compose()` 逻辑；
- 这样卡挂载回调只负责读卡+创建任务，不阻塞；第一次热插卡就能等到 UI ready，
  不再依赖第二次挂载。

> GX9 端已有 `acre_tsk`/`dly_tsk`/`sys_ticks`，所以这不是“从零造任务 API”，
> 而是把 `entry()` 后半段搬进任务。需要在 `gx9-nova-menu` 工作树构建、离线测试、
> 再上机；不要直接改已上机通过的 `88bac8f7` 产物。

### L3（固件级，风险更高，非必要）

- 在 `0x8407D06A` 增加第二读卡钩子（novax9 点），尾调原 `0x8420A77C`；
  或在 152 B stub 里 `acre_tsk` 后把 entry 调用放进任务，保持载荷不变。
- 两者都要重签固件包、service mode 回读、准备回滚包；在 L2 未验证前不建议做。

---

## 7. 更正记录

本文早前版本（同日）写过：

- “novax9 的 `0x8407D06A` 位置更靠后，所以它的体感更即时，我们回滚后用的是更早的
  `0x8407D030`，因此第一次挂载失败。”——这只解释 novax9，不解释“我们项目自己在
  novax9 之前为何能插卡即读”。12-08 记录证明同一 `0x8407D030` 点本来就能热插即读。
- “`8FA2D101` 的 auto 桩会 `bl 0x83F6D5B4`（UI receive）。”——字节反汇编为
  `bl 0x841B5DBC`，是纯转发；`gx9-main/CURRENT.md` 的同一描述也应更正。
- 现在的主结论：**触发链完好；差异在卡侧 CFG/载荷/挂载状态与 entry 的同步阻塞架构。**

---

## 8. 证据文件

| 路径 | 内容 |
|---|---|
| `GX9-刷机成功记录-2026-12-08.md` | 12-08 热插卡 5 秒成功、`21f6e6ff`、152 B stub、196,404 B 读卡 |
| `out/analysis-ldrhook-p0.md` | `0x8407D030` 站点语义、必须尾调 `0x8407C8EE`、204 B loader |
| `out/packages/GX9_minimal_v153.bin` | minimal base，4 处差异（stub/status/version/hook） |
| `out/packages/GX9_minimal_v153_v171_restore.bin` | 当前固件容器，program `fa7b3d2b…` |
| `out/card-novanav-edit/` | 12-08 成功卡（`SETTLE=3000`、无闸门） |
| `out/card-trigger-hotplug-2026-12-11/` | 本次触发隔离卡（A/B/C/D 配置） |
| `out/hwlogs/20261210/BASELINE-1cda2a30-CURRENT-FW-20261211.NOVAHOLD.LOG` | 当前 minimal base 上 `composed=1`、`frames=166` |
| `out/hwlogs/20261210/N12-SUCCESS-20261211-BOOT3-88bac8f7.NOVAHOLD.LOG` | `boot=3`、`held_ms=12533`、`reopen=3` |
| `out/hwlogs/20261210/N12-LUT-COMBO-BOOT7-IDGATE35.NOVAHOLD.LOG` | keyhook 残留 `why=0x35` |
| `.nova-src/developer/src/fw.c` / `DEVELOPERS.md` | 上游 NOVA 的 entry→task→fw_ready 模型 |
| `<项目区>\_recon\novax9-v0.1.0\dec\program.bin` | novax9 `0x8407D06A` 与 loader 反汇编 |
| `<兄弟工作树>\port\gx9\navv4\navanav.c` | 我们的 `entry()` 同步 settle/install 实现 |
| `<兄弟工作树>\port\gx9\sdk\gx9.h` | `acre_tsk`/`T_CTSK`/`TA_ACT`/`dly_tsk`/`sys_ticks` |

---

## 9. 2026-12-11 01:36 SD 卡现场记录

> 用户把 SD 卡插到电脑后只读核对，然后写入 trigger-only CFG；未改固件、未改载荷。

### 9.1 写入前（卡上实际状态）

| 文件 | 值 |
|---|---|
| `<卡>/GX9LDR.BIN` | 229,776 B / `1cda2a30…`（安全闸门版，不是 N12） |
| `<卡>/NOVAHOLD.CFG` | 372 B / `49c70e89…`：**`SETTLE=8000`、`FUSE=1 SAFE=1 IDGATE=1`**、无 `PERSIST` |
| `<卡>/NOVALANG.BIN` | 53,360 B / `72400a95…` |
| `<卡>/NOVALUTS.BIN` | 2,220 B / `b80f55fa…`（GR-HI） |
| `<卡>/NOVAUI.CFG` | 54 B / `66597508…`，`LUT_IDX=1` |
| 根目录安全/日志文件 | **无** `GX9SAFE.TXT`、**无** `GX9BOOT.RUN`、**无** `NOVAHOLD.LOG` |
| `_baseline_1cda2a30_20261211/` | `CURRENT-FW.NOVAHOLD.LOG` 3,408 B、`CURRENT-FW.GX9BOOT.RUN` 64 B、`CANDIDATE_8FA2D101_0x0172.bin` 102,538,240 B（未刷） |

这直接说明：用户当前测试用的卡不是 12-08 的 `SETTLE=3000` 无闸门卡，而是
`SETTLE=8000` + 三闸门的安全闸门卡。与 §3.1 的假设一致。

### 9.2 写入的 trigger-only CFG

备份：`<卡>/NOVAHOLD.CFG.bak-20261211`（`49c70e89…`），
并另存到 `out/card-root-backup-2026-12-10/NOVAHOLD.CFG.sd-20261211`。

新 CFG：`<卡>/NOVAHOLD.CFG`，491 B / `3f08f810…`

```text
SETTLE=3000
FUSE=0 SAFE=0 IDGATE=0 PERSIST=0
LUTAPPLY=0 LUTKEEP=0
KEY_BACK=0x480
SWALLOW=3
```

目的：只改卡侧变量，复现 12-08 的“相机取景 → 热插卡 → 菜单”。
载荷仍是 1cda2a30，不引入第二个变量。

### 9.3 下一步上机

1. Windows 安全弹出 SD 卡；
2. 拔相机电池 ≥10 秒；
3. **不插卡**开机，进 P/取景；
4. 相机开着时插入 SD 卡，等 3–10 秒；
5. 看菜单与卡根 `NOVAHOLD.LOG`（FUSE=0 不会写 `GX9BOOT.RUN`）；
6. 若菜单出现：触发链确认完好；再逐步恢复 `LUTAPPLY=2`、`FUSE/SAFE/IDGATE`，
   每次只改一个变量；
7. 若仍不出菜单：换 12-08 老卡 `out/card-novanav-edit/` 复测；仍失败则查卡套/挂载。

---

## 10. 2026-12-11 01:37 实测：事件源是“拍照写卡”，不是卡插入/开机

trigger-only CFG（`SETTLE=3000`、`FUSE=0 SAFE=0 IDGATE=0`、`LUTAPPLY=0`）上机后，
卡根写出了 `<卡>/NOVAHOLD.LOG`（3,401 B，01:37）。关键字段：

```text
gxld=0x00038168  seal=0  when=final  verdict=HOOKED-THEN-RELEASED  why=0
fuse=0  boot=0  fail=0  stage=0  refuse=-  cfg=32  cfgfile=1
composed=1  frames=132  suppressed=131  held_ms=5516  waited=0
```

判读：

- `gxld=0x38168` = 229,736 = 1cda2a30 载荷去掉 40 B GX9S 尾后的长度；卡被完整读入。
- `composed=1 / frames=132 / held_ms=5516`：菜单实际合成并保持了 5.5 秒。
- `waited=0`：`SETTLE=3000` 到期后 `rec_load` 第一次就成功，UI/扫出已经就绪。
- `fuse=0 / boot=0 / stage=0`：因为闸门全关，不是 FUSE 计数；不代表“没启动”。

**结论（修正 §3 的主因排序）**：

1. `SETTLE=8000`、三闸门、`PERSIST` 不是“完全不出菜单”的根因；它们会影响时序/可靠性，
   但不是事件源。
2. 真正的问题是 **`0x8407D030` 只在“媒体消息走到那一条”时才执行**；当前实测是
   **第二次重启后的第一次拍照写卡** 才触发。卡插入/普通开机没有把这条消息送到
   `0x8407D030`。
3. 因此把钩子从 `0x8407D030` 后移到 novax9 的 `0x8407D06A` **也解决不了**：两者在
   同一个媒体消息回调里，`0x8407D06A` 只是更靠后；回调没被调用时两者都不会执行。
4. 12-08 记录里的“相机开着取景 → 插卡 → 5 秒”说明当时卡插入/媒体初始化确实产生过
   这条消息；当前卡套/相机状态下这条消息只在写卡时出现。这是“体感变了”的直接原因。
5. L2（entry 创建任务等 UI ready）只解决“事件来了但 UI 未就绪”；本次日志 `waited=0`
   证明事件来时 UI 已就绪。**L2 单独不能解决“事件不来”**。

### 10.1 下一步优先级

| 方案 | 改动 | 能否解决“事件不来” | 风险 |
|---|---|---|---|
| 插卡后按 PLAYBACK / 进出回放，制造媒体读事件 | 零改动 | 先验证；若读事件也走 `0x8407D030`，可绕过拍照 | 最低 |
| auto-boot loader：`0x83F79020` + `acre_tsk` 任务重试 `fs_open(a:\GX9LDR.BIN)` | 新固件包 + 回滚 | **能**，不依赖媒体消息 | 中高（刷机） |
| L2：payload entry 创建任务等 UI ready | 载荷源码 | 不能单独解决；与 auto loader 可组合 | 中（重编载荷） |
| 后移钩子到 `0x8407D06A` | 固件包 | 不能，仍依赖同一回调 | 中高 |

**推荐顺序**：先用 PLAYBACK/回放做零改动验证；若读事件也不触发，直接做
auto-boot loader。auto loader 的骨架就是本项目 2026-12-06 设计过的
`0x83F79020` 自动路径，只是这次用 `acre_tsk` 把“读卡 + entry”放进任务，
避免在开机路径里阻塞/抢先。

---

### 10.2 本轮选择：PLAYBACK 读事件验证（零改动）

用户选择先验证“媒体读事件”是否也走 `0x8407D030`，不碰固件。卡上保持 trigger-only CFG
（`SETTLE=3000`、`FUSE=0 SAFE=0 IDGATE=0`、`LUTAPPLY=0`）。

步骤（A/B 两组，任选先做 A）：

**A. 插卡后进回放**
1. Windows 安全弹出 SD 卡；
2. 拔相机电池 ≥10 秒；
3. 不插卡开机，进 P/取景；
4. 插入 SD 卡，等 5 秒（预期仍无菜单）；
5. 按 `PLAYBACK` 进回放，等 5–10 秒；
6. 看菜单是否出现，取卡根 `NOVAHOLD.LOG`。

**B. 回放态插卡/重插**
1. 相机开机（可先不插卡），进回放；
2. 在回放界面插入 SD 卡；
3. 或用回放键翻看一张卡上的照片（制造媒体读）；
4. 等 5–10 秒，看菜单与日志。

判读：

- **菜单出现**：媒体读事件也会走到 `0x8407D030`；routine 可改成
  “插卡 → 按 PLAYBACK → 菜单”，不必拍照写卡。下一步再决定是否做 auto loader。
- **仍不出现**：只有写事件会走这条回调；`0x8407D030` 不是通用卡事件钩子。
  下一步应做 auto-boot loader（`0x83F79020` + `acre_tsk` 任务重试读卡）。
- 日志看 `when=final` 是否新增、`composed=1`、`waited=`；
  若日志时间没变，说明这次动作没有触发 loader。

---

## 11. 2026-12-11 01:43 复核：当前 SD 是 12:18 旧卡；13:40 N12 才是“退出后呼出”修复版

用户指出：当前 SD 上仍是 12/10 12:18 左右的旧版本；图片里“Fn2 退出后 AF/AE 无法
再次呼出”的问题，后来已经修了。核对结果：

### 11.1 当前 SD（01:43）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **1cda2a30**（229,776 B，12:06 构建、12:18 上机） |
| `NOVAHOLD.CFG` | **本轮结束已恢复为原 12:18 配置**（`SETTLE=8000`、`FUSE=1 SAFE=1 IDGATE=1`，`49c70e89…`）；trigger-only 版本保存在 `out/card-trigger-hotplug-2026-12-11/NOVAHOLD.CFG.sd-trigger-only` |
| `NOVALANG.BIN` | 53,360 B / `72400a95…`（旧语言包，w300 未换） |
| 01:43 `NOVAHOLD.LOG` | `gxld=0x38168`、`when=final`、`composed=1`、`waited=0`、`held_ms=5804`；**没有** `persist/reopen` 字段 |

即：菜单一旦被触发就能合成（5.8 s），但载荷是旧版，没有 N12 常驻键钩子。

### 11.2 12:18 旧日志 vs 13:40 N12 日志

| 项 | 12:18 `1cda2a30` | 13:40 `88bac8f7`（N12） |
|---|---|---|
| 载荷 | 229,776 B / `1cda2a30…` | 231,248 B / `88bac8f7…` |
| `boot` | 1 | 2 |
| `composed` / `held_ms` | 1 / 1122 | 1 / 1505 |
| `persist` | 无 | **1** |
| `keyhook` / `kh_n` | 无 | **0 / 3105** |
| `reopen` / `reopenf` | 无 | **4 / 0** |
| 结论 | Fn2 退出后不能呼出 | **Fn2 退出后 AF/AE 长按可再次呼出** |

13:40 N12 日志证明：图片里的“退出后无法呼出”问题确实已由 N12 修复；当前 SD 的旧卡
没有这段代码，所以行为与图片一致是预期的。

### 11.3 这对“第二次重启+第一次拍照写卡才出菜单”的含义

- 当前旧卡 01:37/01:43 的两次成功都是 `composed=1`、`waited=0`，说明事件到来时 entry
  是正常的；问题仍是**事件源**（`0x8407D030` 只在媒体写事件走到）。
- N12 README 的上机步骤是“P/取景插卡，等菜单出现”，它同时修了退出后呼出；
  但 N12 是否也让初次触发提前，**必须把 N12 换到卡上按同样步骤复测**，不能拿当前
  旧卡的行为代表 N12。
- N12 卡包已备：
  - `out/card-n12-lut-2026-12-10/`（N12 + LUT，旧语言包）
  - `out/card-n12-lut-cjk-2026-12-11/`（N12 + LUT + w300 语言包）
- 当前按用户要求**先收手**：不改 SD、不刷固件、不再做上机实验；恢复时先换 N12 卡，
  再决定是否需要 auto-boot loader。

---

## 12. 2026-12-11 用户纠正 + ROM BACKUP 实测：policy 已排除，只有 GX9U 卡/用户元数据不同

用户澄清：**13:40 时初次触发不存在问题**；12:18 和 13:40 同一张 `1cda2a30`/N12 卡都是
“P/取景插卡 → 菜单”。问题是在 **15:00 左右尝试 novax9、再回到自己项目**之后才出现。
所以“当前 SD 是旧卡”不是原因；要查 novax9 留下的持久状态。

### 12.1 2026-12-11 01:55 ROM BACKUP 实测结果

| 文件 | 12-06 原始 | 当前（01:55） | 差异 |
|---|---|---|---|
| `GX9F.TXT`（FIX） | `02240a40…` | `02240a40…` | **0 words**；policy word `0xc00d = 0x0000`（factory） |
| `GX9A.TXT`（ADJUST） | `546dffea…` | `546dffea…` | **0 words** |
| `GX9U.TXT`（UPDATE） | `9f7127c7…` | `3f78a284…` | **111 words** |

当前 dump 已存档：`out/eep_dump/20261211/`（`GX9F`/`GX9A`/`GX9U`）。

**结论：EEPROM policy/FIX 假设被排除。** 当前 policy 仍是 factory `0x0000`；`GX9A` 也未变。
所以“novax9 把 EEPROM policy 留成 1”这个解释不成立。

### 12.2 GX9U 的 111 words 差异是什么

- `GX9U` 是 UPDATE 区（`0x03ea0000` 起），不是 policy/FIX。
- 可打印字符串偏移 `0xb07e`：12-06 是 `SMFD4Q50`，当前是 `SDSM128`。
- 该区还含 `Info` / `Artist` / `User1..4` / `_NEW_` / `PANA_ANA` 等字符串。
- 这些更像 **SD 卡标识 / 用户设置 / 使用计数 / 更新元数据**，不是固件 policy 字节。
- 12-06 的 dump 距当前 5 天，期间拍了很多照片、换/格式化过卡；GX9U 差异可能是正常使用/
  卡变化，也可能是 1.6 启动写回，但目前**不能**归因于 novax9。

### 12.2.1 Step 2 dump 搜索（2026-12-11）

- 搜索范围：`<项目区>`、`<项目区>`、`<用户目录>`（Downloads/Desktop/Documents，
  深度 7），按 `GX9F*`/`GX9A*`/`GX9U*`/`*policy1*` 和 `EEPROM DATA INFORMATION` 文本搜索。
- 结果只有三套：
  - 12-06 `out/eep_dump/GX9F/GX9A/GX9U.TXT` + `latest/` + `GX9U.reset.TXT`；
  - 12-11 `out/eep_dump/20261211/`（本次 ROM BACKUP）；
  - **没有 12-10 的 pre-novax9 Step 2 dump**。
- 项目记录：`out/analysis-novax9-2026-12-10.md` §11.5 与
  `out/analysis-novax9-rollback-2026-12-10.md` §3.2 明确写：实际路径是
  “项目签名重打包 + `policy=1` 仅 RAM”，**没有执行 novax9 Step 2/EEPROM policy 写**。
  所以没有 Step 2 dump 是“这一步未执行”，不是漏记。
- 如果用户单独执行过 Step 2，文件可能在别的 PC/U 盘，或被后续相机内格式化覆盖；
  当前工作区没有。

### 12.3 下一步（用户已确认：同一张 128 GB TF+卡套；无 Step 2 dump）

> **2026-12-11 用户反馈**：近期插卡没有“重新插入 SD 卡/卡已满”弹窗，卡套/接触嫌疑下调；
> 且没有多余 SD 卡。`GX9U.reset.TXT` 与当前相差 **710 words**（比原始 111 还多），说明
> “重置设置”是广谱改动，不是针对这 111 words 的定点排除；加上没有菜单用户设置备份，
> **暂不做 reset**。下一步只做重插/清洁卡套；若行为不变，转 auto loader 或继续找
> pre-novax9 `GX9U.TXT`。

1. 先做**相机“重置设置”**（只重置用户设置，不动校准/固件）；复位前后各做一次
   `ROM BACKUP (DSC → SD)`，把 GX9U 再对比一次。若触发恢复，说明是某个设置项。
2. 再试**另一张卡/小容量 FAT32**：用 `out/card-1cda2a30-baseline-2026-12-11/` 的
   1cda2a30 + 原 CFG 5 件套（或把当前 128 GB 重分区 32 GB FAT32），按“P/取景插卡”复测。
   若换卡后插卡即出菜单，问题在 128 GB TF+卡套/格式。
3. 若同一张卡、换卡都晚触发：找 novax9 Step 2 的 pre-novax9 `GX9U.TXT`（用户不确定，
   可再翻一下安装目录），或把当前 GX9U 与复位后的 GX9U 对比，锁定差异字段。
4. **不要写 GX9U/EEPROM**：FIX 已是 factory；UPDATE 区含卡/用户数据，盲写风险高。
5. 以上都排除后，再做 auto-boot loader。

### 12.4 若卡/设置都排除

再做 auto-boot loader（`0x83F79020` + `acre_tsk` 任务重试 `fs_open(a:\GX9LDR.BIN)`），
不再依赖媒体消息。N12 修复的“退出后呼出”与此是两件事。

---

## 13. 2026-12-11 静态复算：`0x8407D030` 的进入条件（新增证据）

> 方法：对官方 1.5 `program.bin`（9,895,936 B，明文，基址 `0x83E80000`）做
> **按 2 字节对齐的全镜像扫描**，而不是线性反汇编（后者会在数据段错位）。
> 两个坑已修：capstone 的 `op.imm` 是**有符号 32 位**（`0x8407C8EE` 读成
> `-2079864594`，必须 `& 0xFFFFFFFF`）；`movw/movt` 的 `0xF24x/0xF2Cx` 前缀
> 落在 BL 的 `0xF000..0xF7FF` 区间内，必须解码后按 mnemonic 分流。

### 13.1 `0x8407CF78` 是媒体消息循环，`0x8407D030` 只在类型 0/2 分支

```asm
0x8407cf98  ldr  r0,[r5]
0x8407cf9a  bl   #0x841bd448        ; 取消息 → r0
0x8407cf9e  adds r0,#0x32
0x8407cfa0  beq  #0x8407cffc        ; 无卡/未挂载 → 收尾退出
0x8407cfaa  ldr  r0,[r6,#4]
0x8407cfac  ldr  r0,[r0]
0x8407cfae  cbz  r0,#0x8407cfde     ; 子对象为空 → 0xd016 → b 0x8407cf84（回到循环头）
0x8407cfc8  ldr  r4,[r0,#4]
0x8407cfca  ldr  r0,[r4,#8]         ; ★ 类型门
0x8407cfcc  cbz  r0,#0x8407d020     ; type 0 → r1=0
0x8407cfd4  beq  #0x8407d024        ; type 2 → r1=1
0x8407cfd6  cmp  r0,#5
0x8407cfd8  beq  #0x8407cfdc        ; type 5 ┐
0x8407cfda  movs r0,#5              ; type 1 ┘ 合并到 5
0x8407cfdc  b    #0x8407d112        ; ★ type 1/5 → 走另一支，不经过 0x8407d030
0x8407d02a  bl   #0x84179d06        ; 取事件码 → r0
0x8407d02e  movs r1,#1
0x8407d030  bl   #0x8407c8ee        ; ★ 我们的 hook（type 0/2 才到这里）
```

- **type 0/2** → `0x8407d020/0x8407d024` → `0x8407d030`（读卡入口）。
- **type 1/5** → `0x8407d112`，该分支是
  `ldr r1,[r5,#0x20] … ldrd r0,r2,[r5,#0x1c] … blx r2`，
  即**调用已注册的回调**，不读卡。
- `0x8407C8EE` 是「事件码 → 动作码」状态机，返回 `0/0x4A/0xF/0x4B/5`；
  `0x4A` 只在 `r1` 的 bit0 为 0 时返回。
- 全镜像 `bl 0x8407C8EE` 共 **11 处**：`0x8407b412`、`0x8407cb10`、`0x8407cd06`、
  `0x8407cd5c`、`0x8407cd76`、`0x8407cd8a`、`0x8407d030`、`0x8407d046`、`0x8407d2b0`、
  `0x8407dd6a`、`0x8407ddea`。`0x8407D030` 只是其中之一。

**结论**：`0x8407D030` 的触发条件 = 相机媒体任务收到**类型 0 或 2 的媒体消息**。
插卡/普通开机不产生这条消息（02:45 实测卡根无新日志），拍照写卡才产生。

### 13.2 novax9 相对官方只有 3 处改动，且没有动我们的 hook

逐字节全量 diff（`out/fw15/program.bin` vs `_recon/novax9-v0.1.0/dec/program.bin`）：

| 地址 | 官方 | novax9 | 大小 | 性质 |
|---|---|---|---|---|
| `0x83F1801A` | `00` | `01` | 1 B | 全零数据区里的孤立字节 |
| `0x8407D06A` | `8d f1 87 fb`（`bl 0x8420A77C`） | `62 f3 c9 f7`（`bl 0x847E0000`） | 4 B | 挂 loader |
| `0x847E0000..0x847E015F` | `FF…` | 352 B loader（含 `a:\GX9LDR.BIN`、`NOVA` 字符串） | 352 B | 新增 |

合计 **353 B / 3 处**。`0x8407D030` **没有**被 novax9 改；auto hook `0x83F79020`
也没有被改。

- `0x8407D06A` 与 `0x8407D030` **在同一个 type 0/2 分支里**，只晚 `0x3A`。
  所以即使 novax9 体感更即时，它也**没有新的媒体事件源**。
- `0x83F1801A` 不是代码：program 内 **0 对** `movw/movt` 构造该页，页面内只有
  1 个 32-bit 字（`0x8455f0ec = 0x83f1819d`，属字符串表），**没有任何指令读它**。
  且 12-08 我们自己的 minimal 包没改它也做到了“插卡即读” →
  **排除为本次差异主因**。

### 13.3 这把可选项收缩到两条

| 方案 | 是否解决“消息不来” | 风险 | 现有基础 |
|---|---|---|---|
| 零改动：插卡后按 PLAYBACK/回放，制造媒体读事件 | 若能触发即证明读事件也走该分支 | 无 | §10.2 步骤已写 |
| auto-boot loader（`0x83F79020` + `acre_tsk` 重试 `fs_open`） | **能**，完全不依赖媒体消息 | 中高（刷机） | `out/GX9AUTO.bin`、`out/analysis-auto-loader-safety.md` |
| 在媒体循环更早处新增 hook（如 `0x8407cf84` 之后无条件调用 loader） | 能，但要刷机且每次消息都读卡 | 中高 | 需新造包 |
| 卡侧 CFG/entry/task 继续调 | **不能** | 低 | 已全部排除（02:45 实测） |

---

## 14. 2026-12-11 本轮选择：A（零改动 PLAYBACK 验证）

用户选择先做零改动验证：**不刷固件、不改卡包**。卡保持 02:45 的 task-model 卡原样
（`GX9LDR.BIN` 232,492 B / `2292603d…`、`SETTLE=3000`、闸门全关、`PERSIST=0`），
因为“移动/删除卡根文件”本身就是卡内容变化，会污染“内容不变”这个前提。

**关键判据**：卡根 `NOVAHOLD.LOG` 的 mtime 必须晚于 `2026-12-11 02:45:42`。
mtime 不变 = loader 这一轮根本没被调用；mtime 变新 = 调用到了。

### 14.1 A 组：插卡后进回放（卡不动）

1. Windows 安全弹出 `F:`；
2. 拔相机电池 **≥10 秒**；
3. **不插卡**开机，进 P/取景；
4. 插入 SD 卡，等 5 秒（预期：仍无菜单）；
5. 按 **PLAY / 回放**键进回放，等 5–10 秒；
6. 若仍无菜单，在回放里**翻一张照片**（下一张 / 放大），再等 5–10 秒。

判读：

- **mtime 变新且 `composed=1`** → 媒体**读**事件也走 type 0/2 分支。
  routine 可改成“插卡 → 按 PLAY → 出菜单”，不必拍照、不必刷固件。
- **mtime 不变** → 读事件不走该分支；`0x8407D030` 只对“相机自身写卡”这条消息生效，
  下一步只剩 auto loader（B）或新增 hook（C）。

### 14.2 B 组：回放态插卡

1. 拔电池 ≥10 秒；不插卡开机，**直接按 PLAY 进回放**；
2. 在回放界面插入 SD 卡，等 5–10 秒；
3. 再看一次 `NOVAHOLD.LOG` 的 mtime。

若 B 组也触发，说明“回放态”本身就满足消息条件，日常 routine 用“回放态插卡”最省事。

### 14.3 可选强判别（A/B 都不出时再做）

在电脑上往卡根写一个 1 字节的 `PROBE.TXT`（**不动**那 5 个 payload 文件），插卡复测：

- **触发** → 条件是“卡内容变化”，routine 可以“每次插卡前写一个时间戳文件”，仍然零固件；
- **不触发** → 是“相机自身写入动作”这个事件，不是内容差异；读事件也不会触发，
  直接转 auto loader。

---

> 本文不改变固件、卡包或相机状态。A–E 的相机验证尚未执行；
> L2/L3 是设计方案，不是已实现代码。
