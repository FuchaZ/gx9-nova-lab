# 项目地图：本体 / 现行基座 / 引导层 / 上游 / 参考

> 状态：**现行**（2026-12-18 修订：基座 NOVA GX9 v15.0；加载器支持 DC-GX9 / DC-GX7MK3；助手 v1.3.1）。本文是“谁是谁、谁有写权限、哪条结论能进验收”的唯一口径。
> 当前值（固件、卡上镜像、hash）见 [`status.md`](status.md)，不在这里重复维护。

## 0. 一句话

本仓库（**本体**）是文档 / 工具 / 知识库与唯一事实源：固件逆向、刷机/救回、地址表、
造包/验签工具、部署工具、文档与真机实验都在这里。2026-12-15 起**现行基座**是
`xwx-maker/nova` 的 `nova-gx9` 分支 v15.0（NOVA GX9 v15.0），**引导层**来自
`hoangphi01/novax9`。现行代码在分支 `feat/custom-lut-only`（本地 worktree `../gx9-nova-gx9`），
文档与工具在 `main`。旧 navv 自研载荷源码已归档到 `archive/legacy/port/`。

## 1. 相关项目

| 角色 | 仓库 | 是什么 | 我们与它的关系 | 写权限 |
|---|---|---|---|---|
| **本体** | <https://github.com/FuchaZ/gx9-nova-lab> | 文档 / 状态 / 分析 / 工具 / `gx9-win/` 官方安装工具 / 旧版 `gx9-tool/` / 旧源码归档 / 真机日志 | 唯一写通道与事实源；当前分支 `main`（文档/工具）与 `feat/custom-lut-only`（可构建源码） | ✅ |
| **现行基座** | <https://github.com/xwx-maker/nova>（`nova-gx9` 分支） | NOVA GX9 v15.0：`gx9-studio/` 源码 + 卡资产；`frxncyyy/nova` 的 fork | **应用层底包**。`feat/custom-lut-only` 已合并 `nova-gx9-v15.0`，并叠加 LUT 浮窗 v2、纯自定义 LUT、中文修复与 GX7MK3 机型白名单；本地 remote `nova` 只读（`pushurl=no_push`） | ❌（只 fetch） |
| **引导层** | <https://github.com/hoangphi01/novax9> | 修改版持久化引导固件 `GX9__V15.bin`（DC-GX9）/ 同内容改名 `GX7M3V15.bin`（日版 DC-GX7MK3）（Ver 1.6 / `0x0160`）+ `0x047e0000` loader + `gx9_setpolicy.py` + LUT 包 | **引导/安装层来源**：现行 flash `GX9__V15.bin`（`e74d9bc9…`）、`gx9_setpolicy.py`（`0b182759…`）、`NOVALUTS.BIN`（`bd14acf9…`）与 v0.1.0 release 同名资产逐字节同 hash；loader 读 `A:\GX9LDR.BIN` → `0x04758000` | ❌ |
| **上游父项目** | <https://github.com/frxncyyy/nova> | GX80/GX85 的 NOVA 界面层与 3D LUT（MIT + Commons Clause） | `xwx-maker/nova` 的 parent；`.nova-src/` 为本地只读克隆（不入库）；派生文件保留许可（见 [`../NOTICE`](../NOTICE)） | ❌ |
| **参考套件（下一路线）** | <https://github.com/LumiMod/Luminol> | DC-S5(D) 的模块化固件与插件套件（MIT） | “在 nova-gx9 基座上结合 luminol”的软件层模式参考（M1–M6）；S5L1 容器布局参考 | ❌ |
| **早期参考实现** | <https://github.com/angelevil-code/gx9-nova-menu> | GX9 的 RAM-only NOVA 菜单载荷（旧 navv 路线的对照） | 只读对照；合并前差异存档于 `archive/legacy/patches/` | ❌ |

**底包来源一句话**：**引导层**来自 `hoangphi01/novax9`；**应用层**来自 `xwx-maker/nova`
`nova-gx9` v15.0（基于 `frxncyyy/nova`、复用 novax9 loader ABI）；**我们的增量**是 LUT 浮窗 v2 +
纯自定义 SD LUT + 中文 LUT 名修复 + DC-GX7MK3 机型精确白名单。逐项 hash 对照见 [`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1。

旁证（参考，不是角色）：`Muyky/gx9-film-test`（第三方 GX9 纯 RAM 实现，仅 JPEG/颜色旁证）；
`iampaulc/*-firmware-tools`、`williamwu1234/S5-reverse-engineering-core`（早期姊妹机型对照）。

## 2. 代码与资产在哪里

| 位置 | 内容 |
|---|---|
| `feat/custom-lut-only` 分支 `gx9-studio/` | 现行源码（`gx9_ldr.c`、`gx9_ui.c`、`gx9_hud.c`、`gx9_float.c`、`gx9_s5l.c`、`gx9_post.c`…）与 `build.sh` |
| `main` 分支 `out/novaui-opt/` | NOVAUI 字库变体 `NOVAUI_A/B/C/M.BIN`（M 为当前验证版） |
| `main` 分支 `tools/` | 离线工具：解包/造包/验签/LUT 烘焙/NOVAUI 重打包/文档链接检查 |
| `main` 分支 `gx9-win/` | **项目官方安装工具（Windows）**：C# WinForms「NOVA GX9 固件刷入助手」v1.3.1（Windows 原生向导；只读选卡、事务备份/回滚、恢复写卡前、顶栏独立 LUT 转换入口、GitHub Release 自动更新、DC-GX9 / DC-GX7MK3 支持） |
| `main` 分支 `gx9-mac/` | **项目官方安装工具（macOS）**：同一助手 macOS 版 v1.3.1（Tkinter 分步向导；`/Volumes` + `diskutil` 只读卷探测、事务备份/回滚/恢复、顶栏独立 LUT 转换入口、自动更新、DC-GX9 / DC-GX7MK3 支持；GitHub Actions 构建 `.app`） |
| `main` 分支 `gx9-tool/` | 旧版实验性 Python 工具（已被 `gx9-win/` / `gx9-mac/` 取代，仅保留参考） |
| `main` 分支 `usb/` | service mode 工具（会连相机，慎用） |
| `archive/legacy/port/` | 旧 navv 载荷源码（`navv4/` 为旧基线；历史与回归参考） |
| `archive/legacy/patches/` | 相对参考实现的历史补丁集（`gx9-nova-menu/`） |
| `archive/legacy/p1-touch/`、`p2/` | 早期触摸/按键探针与原型 |
| `archive/legacy/tools/` | 早期研究脚本（`archive/legacy/tools/gx9_analyze.py`、`gx9_probe.py`、`gx9_recovery_probe.py`） |
| `.nova-src/` | `frxncyyy/nova` 本地只读克隆（不入库）；引用上游以 `.nova-src/developer/src/<file>:<line>` 为准 |
| `repo/` | 旧上游 NOVA 残留快照（仅 `developer/tools/`，不入库） |

## 3. 引用规则（硬性）

1. **外部项目的结论只能写“参考 / 旁证 / 据称”**，不得进“已验证”表。
2. **参考实现只做特性级移植/对照**：读报告/代码 → 移植到我们的结构 → 用我们的门禁证明。
3. 引用上游 NOVA（`frxncyyy/nova` / `xwx-maker/nova`）必须给
   `.nova-src/developer/src/<file>:<line>`（现行 worktree 代码给 `gx9-studio/src/<file>:<line>`）；
   派生文件保留 `NOTICE` 与许可。
4. **官方固件、密钥、EEPROM/RAM dump、私钥一律不入库**。
5. **引导层资产（novax9，GPLv3）不随本仓库分发**：其仓库目前未公开完整 loader/固件源码，
   本仓库不重新托管二进制；用户直接从 `hoangphi01/novax9` v0.1.0 release 下载并核对 hash
   （见根 README）。应用层 `xwx-maker/nova` 的 `nova-gx9` 分支与本仓库为 AGPL-3.0；
   上游父项目 `frxncyyy/nova` 及 `nova-gx9` 的 `main` 分支仍为 MIT + Commons Clause，禁止销售。
6. **社区分享 / 外部 issue 只记为“参考线索”**，未在本机复验前不进“已验证”，见
   [`open-issues.md`](open-issues.md)。
7. 地址类结论的最低门槛：字节级原始数据 + 可信度分级（见 [`analysis/addresses.md`](analysis/addresses.md)）。

## 4. 找东西的入口

| 想知道 | 去哪 |
|---|---|
| 当前做到哪、卡上是什么 | [`status.md`](status.md) |
| 底包来源与 hash 对照 | [`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1 |
| 现在还卡在哪 | [`open-issues.md`](open-issues.md) |
| 下一步做什么 | [`roadmap.md`](roadmap.md) |
| 系统分层与目录职责 | [`architecture.md`](architecture.md) |
| 地址与原始字节 | [`analysis/addresses.md`](analysis/addresses.md) |
| 安装/升级/用卡 | [`operations/install.md`](operations/install.md) |
| 构建 | [`operations/build.md`](operations/build.md) |
| 刷机/回滚/救砖 | [`operations/recovery.md`](operations/recovery.md) |
| 变更经过 | [`../CHANGELOG.md`](../CHANGELOG.md) |
| 全部文档 | [`README.md`](README.md) |
| 历史归档 | [`../archive/README.md`](../archive/README.md) |

## 5. 路径约定（不写死盘符/个人目录）

| 占位符 | 含义 |
|---|---|
| `<repo>` | 本仓库根（clone 到哪就是哪） |
| `<卡>` | 相机的 SD 卡（Windows 盘符 / Linux `/media/$USER/<label>`） |
| `a:\NAME.EXT` / `A:\NAME.EXT` | 固件自己的卡内路径（协议的一部分，原样保留） |

规则：命令示例用变量或相对路径；脚本从 `__file__` 推导或读环境变量；固件侧 `a:\` 路径原样保留。
相关环境变量：`NOVA_SRC`（构建脚本输入根）、`GX80_LIBUSB`（service mode 工具用 libusb DLL）。
