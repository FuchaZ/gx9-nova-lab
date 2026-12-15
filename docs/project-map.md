# 项目地图：本体 / 现行基座 / 引导层 / 上游 / 参考

> 状态：**现行**（2026-12-15 修订：迁移 nova-gx9 后更新）。本文是“谁是谁、谁有写权限、哪条结论能进验收”的唯一口径。
> 当前值（固件、卡上镜像、hash）**不在这里维护**，见 [`status.md`](status.md)。

## 0. 一句话

本仓库（**本体**）是**文档 / 工具 / 知识库基线与唯一事实源**：固件逆向、刷机/救回、地址表、
造包/验签工具、旧 navv 载荷源码、文档与真机实验都在这里。2026-12-15 起**现行基座**是
`xwx-maker/nova` 的 `nova-gx9` 分支 v12.0（NOVA GX9 v12.0），其**引导层**来自
`hoangphi01/novax9`。现行代码工作在 worktree `../gx9-nova-gx9`（分支 `feat/lut-float`）；
本仓库保留为文档 / 工具 / 知识库。其它项目只作**只读参考 / 上游**，不在那里开发。

## 1. 相关项目

| 角色 | 仓库 | 是什么 | 我们与它的关系 | 写权限 |
|---|---|---|---|---|
| **本体** | <https://github.com/FuchaZ/gx9-nova-lab> | 文档 / 状态 / 分析 / 工具 / 旧 navv 源码 / 真机日志 | 唯一写通道与结论事实源；文档分支 `feat/luminol-route`（与 `main` 同一提交）与代码分支 `feat/lut-float` 都推这里 | ✅ |
| **现行基座** | <https://github.com/xwx-maker/nova>（`nova-gx9` 分支） | NOVA GX9 v12.0：`gx9-studio/` 源码 + 卡资产（`GX9LDR.BIN` / `NOVAUI.BIN` / `NOVALUTS.BIN`）；`frxncyyy/nova` 的 fork，`main` 保持 GX80/GX85 原版 | **应用层底包**。代码 worktree `../gx9-nova-gx9` 基于 `nova/nova-gx9` @ `f99a3c0`（tag `nova-gx9-v12.0`）+ 我们的提交 `a01ebb8`、`5570fce`、`3365315`（统一 S5L LUT：LUT 上限 64、自带 56 条 S5L；`gx9_s5l.c/.h`、`gx9_ldr.c`、`gx9_cube.c/.h`、`build.sh`、`tools/test_host.c`）；本地 remote `nova` 只读（`pushurl=no_push`） | ❌（只 fetch） |
| **引导层 / 同类型** | <https://github.com/hoangphi01/novax9> | GX9 独立预发布：修改版持久化引导固件 `GX9__V15.bin`（Ver 1.6 / `0x0160`）+ `0x047e0000` loader + `gx9_setpolicy.py` + 326 表 LUT 包 | **引导 / 安装层底包来源**：现行 flash `GX9__V15.bin`（`e74d9bc9…`）、`gx9_setpolicy.py`（`0b182759…`）、`NOVALUTS.BIN`（`bd14acf9…`）与 novax9 v0.1.0 release 同名资产**逐字节同 hash**；loader 读 `A:\GX9LDR.BIN` → `0x04758000`、校验 12 B `GXLD` 头。**未采用它自己的最新 payload**（v0.1.0 `GX9LDR.BIN` 206,688 B / v0.2.2 120,860 B）。2026-12-14 起其许可为 **GPLv3**；只读参考 | ❌ |
| **上游父项目** | <https://github.com/frxncyyy/nova> | GX80/GX85 的 NOVA 界面层与 3D LUT（MIT + Commons Clause，禁止销售） | `xwx-maker/nova` 的 parent；`.nova-src/` 是本地只读克隆（`a9cc1b0`，**不入库**）；`port/gx9/` 与 nova-gx9 派生保留许可（见 [`../NOTICE`](../NOTICE)） | ❌ |
| **参考套件（下一路线）** | <https://github.com/LumiMod/Luminol> | DC-S5(D) 的模块化固件与插件套件（MIT） | 下一路线“在 nova-gx9 基座上结合 luminol”的软件层模式参考（M1–M6：合成器挂点、VG 图元、FDL 文字、状态纪律等）；本地只读参考在 `_refs/Luminol`；S5L1 容器布局见 [`../NOTICE`](../NOTICE) | ❌ |
| **早期参考实现** | <https://github.com/angelevil-code/gx9-nova-menu> | GX9 的 RAM-only NOVA 菜单载荷（旧 navv 路线的对照来源） | 只读对照。`port/gx9/` 已于 2026-12-13 整体迁入本仓库（合并前差异留在 `patches/gx9-nova-menu/`）；旧 navv 路线已随 nova-gx9 迁移归档（2026-12-15） | ❌ |

**底包来源一句话**：**引导层**（flash 固件 + loader + policy 解锁脚本 + `NOVALUTS.BIN`）来自
`hoangphi01/novax9`；**应用层**（`GX9LDR.BIN` 源码 / `NOVAUI.BIN` 资产）来自 `xwx-maker/nova`
的 `nova-gx9` v12.0（基于 `frxncyyy/nova`、复用 novax9 loader ABI）；**我们的增量**是 LUT 浮窗 v2
（`feat/lut-float`）。逐项 hash 对照见 [`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1。

旁证（归入“参考”，不是角色）：

- <https://github.com/Muyky/gx9-film-test>：第三方 GX9 纯 RAM 实现；只作 JPEG/颜色层面旁证。
- `iampaulc/*-firmware-tools`、`williamwu1234/S5-reverse-engineering-core`：只在早期姊妹机型
  对照中使用；结论不进“已验证”。

## 2. 载荷源码在哪里

**现行（nova-gx9 基座）**：worktree `../gx9-nova-gx9/gx9-studio/`（分支 `feat/lut-float`，基于
`nova/nova-gx9` @ `f99a3c0`）。我们的浮窗改动在 `src/gx9_float.c/.h`、`src/gx9_ldr.c`、
`build.sh`、`tools/test_float.c`（提交 `a01ebb8` + `5570fce`）；统一 S5L LUT 改动（上限 64、自带 56 条
S5L）在 `src/gx9_s5l.c/.h`、`src/gx9_cube.c/.h`、`src/gx9_ldr.c`、`build.sh`、`tools/test_host.c`，
导出工具 `tools/nova_builtin_to_s5l.py`（提交 `3365315`，2026-12-15；真机复测通过）。接入点与约束见
[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)。

**历史（旧 navv 路线，已归档）**：本仓库 `port/gx9/navv4/` 是旧路线基线（2026-12-13 从
`gx9-nova-menu` 整体迁入），2026-12-15 迁移 nova-gx9 后不再作为现行基座，只作历史与回归参考；
`navv2/`、`navv3/` 等是只读输入。

构建输入与上游引用：

- `.nova-src/`：`frxncyyy/nova` 的本地只读克隆（`a9cc1b0`，**不入库**；按许可不公开）；
  引用上游 NOVA 以 `.nova-src/developer/src/<file>:<line>` 为准。
- `repo/`：目前仅残留 `developer/tools/` 快照（旧文档里的 `repo/developer/src/` 已不存在，
  按 `.nova-src/developer/src/` 对照）。
- `port/gx9/navv4/out/protected-before.txt`：旧 navv 路线的保护清单（历史）。

迁移记录原文已归档：
[`../archive/docs/analysis/代码迁入与仓库关系-2026-12-13.md`](../archive/docs/analysis/代码迁入与仓库关系-2026-12-13.md)。

## 3. 引用规则（硬性）

1. **外部项目的结论只能写“参考 / 旁证 / 据称”，不得进“已验证”表。**
   例如 novax9 的 EEPROM policy、过缓冲屏 replay 方案、参考实现的 navv51 报告，
   未经本机复验只能标注来源。
2. **参考实现只做特性级移植/对照**：自 fork 点 `18e93af` 起双方零共享；读它的报告/代码 →
   移植到我们的结构 → 用我们的门禁证明。不欠它结构一致，也不往里交付。
3. 引用上游 NOVA（`frxncyyy/nova` / `xwx-maker/nova`）必须给
   `.nova-src/developer/src/<file>:<line>`（现行 worktree 代码给
   `../gx9-nova-gx9/gx9-studio/src/<file>:<line>`）；派生文件保留 `NOTICE` 与许可。
4. **官方固件、密钥、EEPROM/RAM dump 一律不入库**（`.gitignore` 已排除 `firmware/`、
   `repo/`、`.nova-src/`、`out/` 下的大二进制）。
5. **引导层资产（novax9，GPLv3）只在本地 `out/` 使用/留存，不随本仓库分发**；如需再分发，
   按其 GPLv3 条款处理（见 [`../NOTICE`](../NOTICE)）。应用层 `xwx-maker/nova`
   的 `nova-gx9` 分支与本仓库为 AGPL-3.0；上游父项目 `frxncyyy/nova` 及
   `nova-gx9` 的 `main` 分支仍为 MIT + Commons Clause，禁止销售。
6. **社区分享 / 外部 issue（如 novax9 的过缓冲屏 replay 思路）只记为“参考线索”**，
   未在本机复验前不进“已验证”，见 [`open-issues.md`](open-issues.md) 的“参考线索”。
7. 地址类结论的最低门槛：字节级原始数据 + 可信度分级（见
   [`analysis/addresses.md`](analysis/addresses.md)）。

## 4. 找东西的入口

| 想知道 | 去哪 |
|---|---|
| 当前做到哪、卡上是什么 | [`status.md`](status.md) |
| 底包来源与 hash 对照 | [`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1 |
| 现在还卡在哪 | [`open-issues.md`](open-issues.md) |
| 下一步做什么 | [`roadmap.md`](roadmap.md) |
| 系统分层与目录职责 | [`architecture.md`](architecture.md) |
| 地址与原始字节 | [`analysis/addresses.md`](analysis/addresses.md) |
| 刷机 / 回滚 / 救砖 | [`operations/rescue.md`](operations/rescue.md) |
| 变更经过 | [`../CHANGELOG.md`](../CHANGELOG.md) |
| 全部文档 | [`README.md`](README.md) |

## 5. 路径约定（仓库里不写死盘符/个人目录）

| 占位符 | 含义 | 落到你的机器 |
|---|---|---|
| `<repo>` | 本仓库根 | clone 到哪就是哪 |
| `<参考工作树>` | `gx9-nova-menu` 的本地克隆（只读） | 建议与 `<repo>` 同级 |
| `<卡>` | 相机的 SD 卡 | Windows 常见 `F:`，Linux `/media/$USER/<label>` |
| `<项目区>` | 放多个工作树的父目录（`_backups/` 在本仓库之外） | 任意 |
| `a:\NAME.EXT` | **固件自己的卡内路径**（协议的一部分） | 原样保留，不要替换 |

规则：

1. 命令示例用变量，不写字面盘符；
2. 脚本从 `__file__` 推导或读环境变量，不写死绝对路径；
3. 历史日志里的绝对路径已换成占位符，语义不变；
4. `a:\` 开头的串是固件侧卡路径，不是本机盘符。

相关环境变量：

- `NOVA_SRC`：构建脚本的输入根（现行指向本仓库根）；
- `GX80_LIBUSB`：service mode 工具用的 `libusb-1.0.dll`（`usb/`）。
