# O18：Wi-Fi 复位根因定位 —— payload 运行区（2026-12-15）

> **状态：根因已定位（行为 A 级，机制 B 级）；修复尚未实施。**
> 现行入口：[`../open-issues.md`](../../../../docs/open-issues.md) O18 · [`../status.md`](../../../../docs/status.md) §5 ·
> [`../roadmap.md`](../../../../docs/roadmap.md) P0。本文记录 2026-12-15 的受控真机对照、证据矩阵与后续路线。

## 0. 一句话

**Wi-Fi 启动后，payload 所在的 `0x00A13000` 区不再能安全执行运行时 C 代码。**
同一条调用链放在 `0x04758040`（`0x84758000` 尾部 FF 区）就完全正常；放在 payload 的 C 代码
（即使不调回调、不写 payload 静态变量、不加栈）就会卡死/重启。

这不是 loader 读卡、不是 keyhook 写法、不是 relay 地址、不是栈大小、也不是 payload 静态变量。
这是**代码所在地址**的问题。

## 1. 受控对照（全部同一台 GX9 1.54，同一张卡）

最小配置（除非特别说明）：`QUIET=1 HOOK=1 PERSIST=1 LDRONCE=1`，其余
`LUTAPPLY/LUTKEEP/FLOAT/PIXGUARD/KEYFILTER/OSDOFF/SWALLOW=0`。
所有诊断镜像都曾用 `FAST=1` 完整构建，静态门禁/测试通过；临时改动均已恢复，正常 navv30
仍为 `4e6fd5e9…`。

| # | 卡上/镜像 | 关键变量 | Wi-Fi 结果 |
|---|---|---|---|
| 1 | 无卡 | 无载荷、无卡上文件 | ✅ 不重启 |
| 2 | 除 `GX9LDR.BIN` 外全部文件 | loader `fs_open` 失败，无 1 MiB 读 | ✅ 不重启 |
| 3 | `GX9LDR.BIN` 首 4 B `GXLD`→`NOPE`（`7e0a2d00…`） | loader 读卡但魔数失败，不进 entry | ✅ 不重启 |
| 4 | 诊断镜像 `3865aad0…`（允许 QUIET 无 PERSIST） | entry 完整、`PERSIST=0`、无 keyhook | ✅ 不重启 |
| 5 | navv30 `4e6fd5e9…` + 最小 QUIET（`PERSIST=1`） | 只装 keyhook（无 LUT/float 等） | ❌ 卡死/重启 |
| 6 | 同上 + `WAKEKEY=0`，全程不按键 | 无菜单唤出，keyhook 仅空闲运行 | ❌ 重启 |
| 7 | 诊断镜像 `6638d62b…`（keyhook 包装器不调 `nav_keyhook_event`） | 补丁/relay/包装器在，回调禁用 | ❌ 重启 |
| 8 | 诊断镜像 `eea7b139…`（relay-only） | 只写 `0x04758030` 12 B，不改站点 | ✅ 不重启 |
| 9 | 诊断镜像 `56e9da17…`（relay 搬到 `0x03E9F0E4`） | 完整 keyhook，换 relay 地址 | ❌ 重启 |
| 10 | 诊断镜像 `b45896e6…`（relay 直接尾跳原厂 `key_scan`） | 站点补丁 + relay，不执行 payload 代码 | ✅ 不重启 |
| 11 | 诊断镜像 `8971ebb8…`（payload C 包装器，无 BSS/回调） | 执行 payload 代码、无静态变量 | ❌ 重启 |
| 12 | 诊断镜像 `6bb3d819…`（尾部汇编 stub，16 B 栈） | 同样的嵌套调用/栈，代码在 `0x04758040` | ✅ 不重启 |

> 诊断镜像只作本地证据，已移到仓库外的 `../_backups/_o18-diag_20261215/`。
> 当前卡上是 #12 的 KHSTUB16 诊断镜像：Wi-Fi 正常，但菜单不会唤出（stub 只调原厂
> `key_scan`，不执行 payload/不调回调）。

### 1.1 逐层排除

- **卡上其他文件 / 文件系统**：无卡、除 `GX9LDR.BIN` 外全在都正常 → 不是卡/文件系统。
- **loader 读卡 / 1 MiB `fs_read` / entry 首次运行**：#3 loader 只读卡不进 entry 正常；
  #4 entry 完整执行（无 keyhook）正常。
- **keyhook 补丁站点 / relay 地址**：#8 只写 relay 正常；#9 换到 `0x03E9F0E4` 仍崩；
  #10 relay 直接尾跳 `key_scan` 正常。
- **keyhook 回调 / payload 静态变量**：#7 禁用回调仍崩；#11 连 `kh_calls++` 和
  `kh_diag_never` 读取都去掉仍崩。
- **任务上下文 / 额外栈 / 嵌套调用**：#12 在尾部汇编里保留 16 B 栈和同样的嵌套调用，正常。
- **唯一剩下的变量**：执行代码的地址是 payload `0x00A205F4` 还是尾区 `0x04758040`。

## 2. 机制判断

### 2.1 为什么 `0x00A13000` 可能是运行时危险区

`0x00A13000` 是当年按 **UPD 段表**挑出来的“空洞”（`kit/memplan.py`）：

- 段表里 `program` 之后、`postboot1` 之前有一段 `0x009F0000..0x00C40000` 的 hole；
- 选择依据是“不与任何 type=2/3 段相交”，并且 **只在 service mode 读过全 FF**；
- `memplan.py` 自己把两个风险列为 **U1 / U3**：
  - **U1**：段表的 `size` 是否为真实装载长度（还是压缩长度）未知；
  - **U3**：这些段/空洞在正常运行期（尤其 Wi-Fi/APU 起来后）是否仍是同一块可用 RAM，未知。
- `docs/analysis/addresses.md` §6.0 也明确写着：`0x84758000` 洞的洁净性
  **只在 service mode 验证，正常 P 模式未测**。

现在的现象与 U1/U3 完全吻合：**正常启动时 payload 在那个地址可以运行；Wi-Fi 启动后，
同一地址的运行时 C 代码不再可靠。** 最可能的解释是 program 的运行时 BSS/堆（或 Wi-Fi/APU
启动时的分配/映射）覆盖/占用了这块“空洞”。**尚未直接测量**“覆盖 vs 映射失效”，因此机制
暂记为 B 级；但“执行地址是唯一变量”是 A 级。

### 2.2 为什么之前十几轮修改都没用

navv25–30 的每次修复都在改 **payload 逻辑**：entry 闸门、LDRONCE、keyhook 回调、BSS 变量、
relay 地址……这些都在同一个不可靠的代码地址区内执行。**逻辑正确也救不了地址失效**。
真正的分界不是“哪段代码”，而是“代码放在哪个内存区”。

## 3. 修复路线（待选）

### A. 根治：搬 payload 到运行时安全的区（自搬运，不重刷固件）

已验证：`0x04758000..0x04770000`（96 KiB，全 FF + 静态零引用）中的 relay/汇编 stub 在
Wi-Fi 下稳定；`0x04758040` 的 16 B 栈 stub 正常。

**2026-12-15 修正**：早先写的 `0x04758000..0x047E0000`（557 KB）把
`0x04770000..0x047F0000` 算进来了，那 512 KiB 是固件 loader 的**插件预留区**
（`a:\GX9.PLG` 会被读到这里，见 `archive/analysis/analysis-native-loader.md` §3），
不能当常驻区。真正的尾洞只有 **96 KiB**；插件区是“条件可用”（卡上没有 `GX9.PLG` 时不被覆盖）。
详见 [`firmware-hooks.md`](../../../../docs/analysis/firmware-hooks.md) §1.1。

| 项 | 值 |
|---|---:|
| 当前 payload 文件 image | 260,940 B（`.hdr` 8 + `.text` + `.got` + `.data`） |
| 当前 `.bss` | 458,564 B |
| 合计 | **719,504 B** |
| 尾洞 `0x04758000..0x04770000` | **98,304 B（96 KiB）** |
| 插件区 `0x04770000..0x047F0000` | 524,288 B（512 KiB，可能被 `GX9.PLG` 覆盖） |
| 需压缩（若用插件区） | **≈ 195.2 KB**，且无余量 |

可压缩项：

- `band_buf` 165,888 B → 16 行（55,296 B）省 **110,592 B**；
- `s_s5l_body` 146,692 B → 17³ 缓冲（22,596 B）省 **124,096 B**（33³ 支持可改流式保留）；
- 两项合计 234,688 B，对 512 KiB 窗口留 39,448 B 余量，不必再动 `langbuf`。

搬迁同时要：

- 自搬运：链接到目标 VMA，LMA 仍在 `0x00A13000`；boot 段在旧区（Wi-Fi 前）拷 image、
  清 BSS、刷 cache、跳 VMA。**不改 loader、不重刷固件**；
- 站点距离（以插件区 `0x04770000` 估算）：`0x041B5C12`≈6.0 MB、`0x0403F31E`≈7.3 MB、
  `0x047F3314/3454`≈0.8 MB，全部在 Thumb-2 BL ±16 MB 内，**可以去掉所有 relay**；
- 更新 `check_navv4.py`（LMA/VMA 双基址）、链接脚本、`v4-edits.patch`、卡包与回滚文档；
- 保留 `0x04758000..0x04770000`、插件区与 postboot1 `0x047F0000` 的边界检查。

代价：BSS 压缩 + 自搬运 boot 段（离线可完成）；**收益**：从根上解决 Wi-Fi 与所有运行时钩子。
设计见 [`self-relocation.md`](self-relocation.md)。

### B. 临时：Wi-Fi 安全模式

- `PERSIST=0`（不装 keyhook），并确保 Wi-Fi 后没有 payload 常驻钩子在跑；
- 已验证 #4（QUIET 无 PERSIST）Wi-Fi 正常；
- 代价：菜单/AF-AE 唤回不可用；LUT apply 等常驻功能可能也要关闭；只能“连 Wi-Fi 前用菜单/LUT”。

### C. canary 验证（已实现，navv31，待 1 趟）

`CANARY=1`：entry 在 Wi-Fi 前把四个 payload 字（`0x00A13000`、`+8`、`0x00A20000`、
`0x00A40000`）记为 base；尾部 stub（`0x04758040`，116 B）每次 key scan 调原厂 `key_scan`
后读同四个字并与 base 比较，读前写 `state=1`、读后清 0。记录在 `0x047580C0`
（不在 `.bss`，软关机保留），下次开机 entry 写 `cnryc/cnryg/cnryst/cnryb0/cnryu0`。

- `cnryg>0`：区被数据重写（机制从 B 升 A，并留下被写入的值）；
- `cnryc>0 && cnryg=0`：区未被覆盖，断点不在“写”；
- `cnryst=1`：读操作本身 fault（比覆盖更强）。

只改卡：镜像仍由现有 loader 读入，不刷固件、不改 loader（`build-info`：260,940 B /
`4280ed97…`，静态 569/0）。bootgate 在 `CANARY=1` 时不判 repeat，否则记录会被“repeat 不写卡”挡住。

### D. 改走 xwx-maker / novax9 的 `0x04758000` 路线

- 他们的 payload 也在 `0x04758000`，与我们的结论方向一致；
- 但他们使用 novax9 的修改版固件（`e74d9bc9…`）与 EEPROM policy 安装链；payload ABI
  （12 B GXLD 头、入口 `+0x0C`、≤512 KiB）与我们的 8 B 头/入口 `+8` / 259 KB 不一致；
- 换过去不是“插上就能用”，且其 LUT/UI 不是我们的功能；不保证保留现有能力。

## 4. 当前卡与产物

- 卡上当前是 **KHSTUB16 诊断镜像** `6bb3d819…`（259,252 B）+ 最小 QUIET CFG
  `b420d484…`（106 B）；Wi-Fi 正常，菜单唤不出；不是发布镜像。
- 正常 navv30（含 `LDRONCE=1` 代码）仍是 `4e6fd5e9…`（259,184 B）。
- 诊断镜像与每次试飞的卡上备份在仓库外：
  `../_backups/_o18-diag_20261215/`、`../_backups/_card_pre_o18-*_20261215/`。

## 5. 证据等级与边界

| 结论 | 等级 | 依据 |
|---|---|---|
| Wi-Fi 后执行 payload `0x00A13000` 区 C 代码会崩；尾部同代码正常 | **A** | #11 vs #12 的受控真机对照；其余变量逐项排除 |
| 原因很可能是 program 运行时 BSS/堆（或 Wi-Fi/APU）占用该“空洞” | **B** | U1/U3 风险 + 行为吻合；未直接测量覆盖 |
| 搬 payload 到尾部可行 | **B** | 尾部 stub/relay 在 Wi-Fi 下已验证；尺寸压缩与 loader 改动尚未实施 |
| 外部项目/EEPROM 固件路线 | **C** | 未在本机安装；ABI/安装链不兼容 |

> 本文只做定位与路线记录；**没有刷固件、没有改 EEPROM、没有把外部项目结论写进“已验证”**。
> 后续任何修复都必须经过本仓库的离线门禁 + 本机真机复验。
