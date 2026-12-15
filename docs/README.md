# 文档索引与维护规范

> **这是全仓库文档的唯一入口。** 根目录 [`README.md`](../README.md) 只做项目门面，
> 细节一律从这里进入。`docs/` 下不再有第二份阅读顺序。

## 0. 事实只写在这四处

| 想知道 | 只看这一份 | 不要去哪里找 |
|---|---|---|
| 现在是什么状态 | [`status.md`](status.md) | 旧交接文档、旧分析 |
| 还没解决什么 | [`open-issues.md`](open-issues.md) | README 的“已知问题”段 |
| 下一步做什么 | [`roadmap.md`](roadmap.md) | 旧路线评估 |
| 发生过什么重要变更 | [`../CHANGELOG.md`](../CHANGELOG.md) | [`PROGRESS` 全文归档](../archive/progress/PROGRESS-2026-12-14-full.md) |

其余文档只做**解释、证据或操作**，不重复维护现状。发现冲突时，以这四份为准，
并在冲突处标注日期后修正。

## 1. 第一次读（按顺序）

| 顺序 | 文档 | 用途 |
|---|---|---|
| 1 | [`project-map.md`](project-map.md) | 相关项目地图、底包分层、写权限、引用规则 |
| 2 | [`architecture.md`](architecture.md) | 固件 / 加载链 / 载荷三层架构与目录职责 |
| 3 | [`status.md`](status.md) | 当前固件、卡上镜像、构建基线、已验证能力 |
| 4 | [`open-issues.md`](open-issues.md) · [`roadmap.md`](roadmap.md) | 卡在哪、下一步 |
| 5 | [`analysis/nova-gx9.md`](analysis/nova-gx9.md) · [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) · [`analysis/luminol.md`](analysis/luminol.md) | 现行基座与 LUT 浮窗；下一路线 Luminol 参考（旧 A/B 路线见 `status.md` 历史段） |
| 6 | [`operations/`](#4-操作手册) | 刷机、救砖、构建、用卡 |

> 只想知道“相机插卡崩了怎么办”：直接看 [`operations/rescue.md`](operations/rescue.md)。
> 只想复跑构建：直接看 [`operations/build.md`](operations/build.md)。

## 2. 文档分层

| 层 | 目录/文件 | 写什么 | 谁维护 |
|---|---|---|---|
| 事实 | `status.md`、`open-issues.md`、`roadmap.md`、`CHANGELOG.md` | 当前状态、未解问题、下一步、变更 | 每次状态变化 |
| 解释 | `project-map.md`、`architecture.md` | 项目关系、系统分层、目录职责 | 结构变化时 |
| 总览 | `analysis/*.md` 的总览篇 | 一条路线的结论、证据链、判据 | 路线推进时 |
| 证据 | `analysis/` 的细节篇 | 地址、字节、反汇编、host 测试 | 只追加，不改结论 |
| 操作 | `operations/*.md` | 可复跑的流程与核对清单 | 流程变化时 |
| 历史 | [`../archive/`](../archive/README.md) | 被取代的过程、已闭环事故、旧版本文档 | 只读 |

## 3. 技术文档索引

### 3.1 现行基座与总览（先读）

| 文档 | 内容 |
|---|---|
| [`analysis/nova-gx9.md`](analysis/nova-gx9.md) | 现行基座 NOVA GX9 v12.0（`xwx-maker/nova` `nova-gx9`）与底包来源 hash 核对（§3.1） |
| [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) | **现行** nova-gx9 上的 LUT 浮窗：接入点、渲染/按键/数据/清理；**v2 真机验证通过（2026-12-15）** |
| [`analysis/luminol.md`](analysis/luminol.md) | 下一路线参考：“在 nova-gx9 上结合 luminol”——六个实现模式、依赖缺口、FDL |
| [`analysis/openvg.md`](analysis/openvg.md) · [`analysis/lut-float.md`](analysis/lut-float.md) | **旧 navv 路线（已归档）**：OpenVG B 路线与 A 路线浮窗（历史参考） |

### 3.2 地址与接口（现行参考）

| 文档 | 内容 |
|---|---|
| [`analysis/addresses.md`](analysis/addresses.md) | GX9 内存布局、OS 原语、逐字节证据（`gx9_analyze verify` 可复验） |
| [`analysis/openvg-addresses.md`](analysis/openvg-addresses.md) | OpenVG / EGL / FDL 26+4+6 地址与挂点 |
| [`analysis/fdl.md`](analysis/fdl.md) | FDL layout/draw 参数、槽引擎、三个全局 |
| [`analysis/present-hook.md`](analysis/present-hook.md) | present 两站点字节、跳板、槽余量 |
| [`analysis/static-analysis.md`](analysis/static-analysis.md) | 2026-12-14 并行静态复核（querySurface、二次 blit、AF 框、fs） |

### 3.3 实现细节与证据

| 文档 | 内容 |
|---|---|
| [`analysis/luminol-ui.md`](analysis/luminol-ui.md) | Luminol 风 UI：0019–0022 的像素、焦点、页面模型 |
| [`analysis/luminol-upstream.md`](analysis/luminol-upstream.md) | 上游 M1–M6 的逐行证据与 GX9 对照 |
| [`analysis/openvg-feasibility.md`](analysis/openvg-feasibility.md) | 26/26 VG 的逐字节推导 |
| [`analysis/openvg-gap.md`](analysis/openvg-gap.md) | Luminol 依赖 → GX9 缺口的逐条矩阵 |
| [`analysis/lut-hardening.md`](analysis/lut-hardening.md) | LUT 读包路径的失败关闭、缓存、重试与 host 测试 |
| [`analysis/s5l-lut.md`](analysis/s5l-lut.md) | S5L 17³ → GX9 9³ 的烘焙、子集与切表 |
| [`analysis/flight-fhook.md`](analysis/flight-fhook.md) | FHOOK/FDLPROBE 飞行配置 A/B/C、判读、回退 |
| [`analysis/navv28-resident-payload.md`](analysis/navv28-resident-payload.md) | 静默载荷 RAM 常驻 + tick 无关闸门（O16 闭环、O18 判据） |

### 3.4 实验产物与日志

- [`../out/README.md`](../out/README.md)：卡包、真机日志（`out/hwlogs/`）、字体实验的索引。
- `out/` 只放**产物和日志**；分析文档不在这里维护。

## 4. 操作手册

| 文档 | 用途 |
|---|---|
| [`operations/nova-gx9-migration.md`](operations/nova-gx9-migration.md) | **现行**：nova-gx9 迁移 / 安装步骤、底包来源、回滚 |
| [`operations/build.md`](operations/build.md) | **历史**：旧 navv 路线构建（`FAST=1` / 全量）；现行构建见 README §3 与 `../gx9-nova-gx9/gx9-studio/build.sh` |
| [`operations/card.md`](operations/card.md) | **历史**：旧 navv 路线卡根 / CFG 键；现行用卡见 `operations/nova-gx9-migration.md` §2 |
| [`operations/flash.md`](operations/flash.md) | 刷机两条路径、版本机制、三键门、造包链 |
| [`operations/restore-dev-env.md`](operations/restore-dev-env.md) | 从官方固件恢复到开发基线（6 步 + 8 项核对） |
| [`operations/service-mode-flash.md`](operations/service-mode-flash.md) | 唯一真机验证过的 service mode 刷机流程 |
| [`operations/rescue.md`](operations/rescue.md) | 救砖决策树、硬规则、两条只读核对清单 |
| [`operations/postmortem-2026-12-11.md`](operations/postmortem-2026-12-11.md) | hookmsg 事故完整复盘（唯一权威） |
| [`operations/firmware-identity.md`](operations/firmware-identity.md) | 固件身份、差异点、公钥/包/卡 hash |

## 5. 命名与写作规范

1. **文件名**：现行文档一律小写 kebab-case（`open-issues.md`、`present-hook.md`）；
   标题用中文，写在文件第一行。历史文档保留中文原名与日期，因为它本身就是时间线。
2. **现行文档不带日期**：日期属于记录，不属于事实。日期只出现在 `CHANGELOG.md`、
   证据日志与历史归档里。
3. **一个事实只维护一处**：状态进 `status.md`，问题进 `open-issues.md`，计划进
   `roadmap.md`。其它文档用链接，不复制表格。
4. **不写逐日流水**：构建、上机、失败与修复写进 `CHANGELOG.md` 的一条记录，
   详细的逐趟日志放 `out/hwlogs/` 或归档，不在正文里堆叠。
5. **状态横幅**：每篇文档开头写一行状态（`现行` / `参考` / `历史`），
   历史文档必须写“已归档，替代文档是……”。
6. **证据门槛**：地址类结论给原始字节 + 可信度（A/B/C）；真机结论给日志字段；
   外部项目结论只能写“参考/据称”，不进“已验证”。
7. **链接**：只用相对路径；不写本机盘符；固件侧 `a:\` 路径是协议的一部分，原样保留。

## 6. 归档规则

- 被新总览完全取代、问题已闭环、或只对当时决策有意义的文档 → 移入
  [`archive/docs/`](../archive/docs/)，在 [`archive/README.md`](../archive/README.md) 登记。
- 归档**只移动，不删除**；原文里的旧结论保留，顶部加“已归档”说明。
- 仍有独立参考价值的细节（地址推导、依赖矩阵、逐函数设计）不进归档，
  在 `analysis/` 保留并重命名为 kebab-case。

## 7. 更新流程

1. 新结论先改 `status.md` / `open-issues.md` / `roadmap.md`；
2. 技术细节追加到 `analysis/` 对应文档；
3. 重要变更在 `CHANGELOG.md` 记一条（日期 + 版本 + 证据）；
4. 确认没有第二份“当前状态”表；
5. 跑一次链接检查：`python tools/check_docs_links.py`（断链时退出码为 1）。
