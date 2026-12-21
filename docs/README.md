# 文档索引与维护规范

> **全仓库文档的唯一入口。** 根目录 [`README.md`](../README.md) 只做项目门面
> （安装、AI 部署提示词、使用、FAQ）；本目录放技术文档、事实源与操作手册。

## 0. 事实只写在这四处

| 想知道 | 只看这一份 | 不要去哪里找 |
|---|---|---|
| 现在是什么状态 | [`status.md`](status.md) | 旧交接、旧分析、历史日志 |
| 还没解决什么 | [`open-issues.md`](open-issues.md) | README 的“已知限制”段 |
| 下一步做什么 | [`roadmap.md`](roadmap.md) | `archive/` 旧路线评估 |
| 发生过什么重要变更 | [`../CHANGELOG.md`](../CHANGELOG.md) | `archive/progress/` 全文 |

其余文档只做**解释、证据或操作**，不重复维护现状。发现冲突时以这四份为准并修正。

## 1. 第一次读（按顺序）

| 顺序 | 文档 | 用途 |
|---|---|---|
| 1 | [`project-map.md`](project-map.md) | 相关项目地图、底包分层、写权限、引用规则 |
| 2 | [`architecture.md`](architecture.md) | 固件 / 加载链 / 卡载荷三层架构与目录职责 |
| 3 | [`status.md`](status.md) | 当前固件、卡上文件、构建基线与已验证能力 |
| 4 | [`open-issues.md`](open-issues.md) · [`roadmap.md`](roadmap.md) | 卡在哪、下一步 |
| 5 | [`analysis/README.md`](analysis/README.md) · [`operations/`](#3-操作手册) | 专题分析与可执行手册 |

## 2. 文档分类

| 类别 | 位置 | 内容 |
|---|---|---|
| 事实 | `status.md`、`open-issues.md`、`roadmap.md`、`../CHANGELOG.md` | 现状、未解问题、计划、变更 |
| 解释 | `project-map.md`、`architecture.md` | 项目关系、系统结构、目录职责 |
| 专题分析 | [`analysis/`](analysis/README.md) | 现行基座、LUT 浮窗、地址/接口、Luminol 研究、调研 |
| 操作手册 | [`operations/`](operations/install.md) | 安装用卡、构建、刷机/回滚/救砖、Git 约定 |
| 历史归档 | [`../archive/`](../archive/README.md) | 旧路线文档、旧分析、旧源码（`legacy/`）、事故记录 |

### 2.1 专题分析（现行）

| 文档 | 内容 |
|---|---|
| [`analysis/nova-gx9.md`](analysis/nova-gx9.md) | 基座 NOVA GX9 v15.0 与底包来源 hash 核对（§3.1 / §5） |
| [`analysis/upstream-v15.3-gaps.md`](analysis/upstream-v15.3-gaps.md) | 上游 NOVA GX9 v15.3 差异盘点与本地 v15.2-port 移植评估（只读分析） |
| [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) | LUT 浮窗 v2 接入点、渲染/按键/数据/清理；纯自定义 LUT 记录 |
| [`analysis/s5l-lut.md`](analysis/s5l-lut.md) | S5L 17³ → GX9 9³ 烘焙、子集与切表 |
| [`analysis/luminol.md`](analysis/luminol.md) | 下一路线：在 nova-gx9 上结合 luminol 的总览 |
| [`analysis/luminol-gaps-2026-12-15.md`](analysis/luminol-gaps-2026-12-15.md) · [`luminol-ui.md`](analysis/luminol-ui.md) · [`luminol-upstream.md`](analysis/luminol-upstream.md) | Luminol 缺口清单、UI 与上游证据 |
| [`analysis/addresses.md`](analysis/addresses.md) · [`firmware-hooks.md`](analysis/firmware-hooks.md) | GX9 内存布局、OS 原语、固件挂载点总表 |
| [`analysis/openvg-addresses.md`](analysis/openvg-addresses.md) · [`fdl.md`](analysis/fdl.md) | OpenVG/EGL/FDL 地址与 FDL 逆向（参考） |
| [`analysis/static-analysis.md`](analysis/static-analysis.md) · [`ram-holes-2026-12-15.md`](analysis/ram-holes-2026-12-15.md) | 并行静态复核、RAM 洞枚举 |
| [`analysis/s5-helper-research-2026-12-15.md`](analysis/s5-helper-research-2026-12-15.md) | S5 助手只读调研（`gx9-tool` 参考） |

被取代的旧 navv 路线分析（LUT 浮窗 A 路线、OpenVG B 路线、O18 自搬运等）已移入
[`archive/docs/analysis/navv-legacy/`](../archive/docs/analysis/navv-legacy/)。

<a id="3-操作手册"></a>
## 3. 操作手册

| 文档 | 用途 |
|---|---|
| [`operations/install.md`](operations/install.md) | 现行安装/升级/卡根布局/资产获取与校验速查 |
| [`operations/build.md`](operations/build.md) | 现行 `GX9LDR.BIN` 构建与 host 测试 |
| [`operations/recovery.md`](operations/recovery.md) | 刷机规则、回滚与救砖决策树、绝对禁止事项 |
| [`operations/git-remotes.md`](operations/git-remotes.md) | Git 远端、分支与推送约定 |

历史操作文档（旧 navv 构建/用卡、service mode 刷机、开发基线恢复、2026-12-11 事故复盘等）在
[`archive/docs/operations/`](../archive/docs/operations/)。

## 4. 相关仓库位置

| 位置 | 内容 |
|---|---|
| 本仓库 `main` | 文档、工具、官方安装工具 `gx9-win/`、旧版实验性 `gx9-tool/`、`out/` 索引与 `main` 上的 `NOVAUI` 字库变体 |
| `feat/custom-lut-only` 分支 | 现行可构建源码（`gx9-studio/`、`build.sh`）；`GX9LDR.BIN` 从该分支构建 |
| [`../archive/legacy/`](../archive/legacy/README.md) | 旧 navv 载荷源码、补丁、探针与早期研究脚本 |
| [`../tools/`](../tools/README.md) · [`../usb/`](../usb/README.md) | 离线工具 / service mode 工具（会连相机，慎用） |
| [`../gx9-win/`](../gx9-win/README.md) | **项目官方安装工具（Windows）**：C# WinForms「NOVA GX9 固件刷入助手」v1.4.0（向导、安全事务与恢复、直接 `.cube` LUT、引导固件一键下载/探测、恢复原厂向导、自动更新、DC-GX9 / DC-GX7MK3） |
| [`../gx9-mac/`](../gx9-mac/README.md) | **项目官方安装工具（macOS）**：同一助手的 macOS 版 v1.3.1（尚未同步 1.4.0 改动；Tkinter 向导、`/Volumes` + `diskutil` 卷探测、安全事务与恢复、LUT 转换、自动更新；`build-mac.sh`） |
| [`../gx9-tool/`](../gx9-tool/README.md) | 旧版实验性 Python 工具（已被 `gx9-win/` / `gx9-mac/` 取代，仅保留参考） |
| [`../out/README.md`](../out/README.md) | 产物与日志索引（大二进制不入库） |

## 5. 命名与写作规范

1. 现行文档用 kebab-case；现行文档不带日期（日期属于 `CHANGELOG.md`、日志与归档）。
2. 一个事实只维护一处：状态进 `status.md`，问题进 `open-issues.md`，计划进 `roadmap.md`。
3. 不写逐日流水；构建/上机/失败记录进 `CHANGELOG.md`，细节进 `out/hwlogs/` 或归档。
4. 每篇文档开头写状态横幅（`现行` / `参考` / `历史`）；历史文档必须标明替代文档。
5. 证据门槛：地址给原始字节 + 可信度（A/B/C）；真机结论给日志字段；外部结论只能写“参考/据称”。
6. 链接只用相对路径；不写本机盘符；固件侧 `a:\` 路径原样保留。

## 6. 归档规则

- 被取代的路线、闭环事故、旧源码 → 移入 [`../archive/`](../archive/README.md)，在
  [`archive/README.md`](../archive/README.md) 与 [`archive/docs/README.md`](../archive/docs/README.md) 登记。
- 归档只移动、不删除；旧结论保留，顶部标明归档状态。
- 更新文档后跑一次链接检查：`python tools/check_docs_links.py`。
