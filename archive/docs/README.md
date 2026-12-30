# 归档文档（原 docs/ 与历史路线资料）

> **按键口径说明**：旧文档中出现的「三键 ↑」「AF/AE LOCK + PLAYBACK + ↑」等为旧开发路线记录；
> 现行操作口径：service mode / 工程菜单 = 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 开机（随后 AF/AE LOCK + MENU/SET + 左方向键）；
> 刷机 / 固件更新 = 只按住回放键（▶）开机。
> 本目录收集被取代、已闭环或只对当时决策有意义的旧文档。
> 现行结论以 [`../../docs/README.md`](../../docs/README.md) 指向的文档为准。
> 2026-12-14 首批从 `docs/` 移出；2026-12-16 又将旧 navv 路线的分析与操作文档移入
> `analysis/navv-legacy/` 与 `operations/`。

## 1. analysis/

| 文件 | 归档原因 | 现行替代 |
|---|---|---|
| `GX9-总纲.md` | 2026-12-05/06 的路线判断，已被项目地图与架构取代 | [`../../docs/project-map.md`](../../docs/project-map.md) · [`../../docs/architecture.md`](../../docs/architecture.md) |
| `GX9-SD卡hook方案-交付说明.md` | 早期 SD hook 方案，已被卡载荷路线取代 | [`../../docs/architecture.md`](../../docs/architecture.md) |
| `Luminol路线评估/迁移计划/迁移风险清单/适配层设计/移植清单-2026-12-13.md` | 规划已执行，被总览合并 | [`../../docs/analysis/luminol.md`](../../docs/analysis/luminol.md) |
| `LUT-浮窗-启动报告/设计-2026-12-13.md` | 问题定义与 A 路线设计已实现，代码为准 | [`../../archive/docs/analysis/navv-legacy/lut-float.md`](analysis/navv-legacy/lut-float.md) |
| `OpenVG-像素不可见/可见性突破/结论与下一步-2026-12-13~14.md` | H1–H6 已被回答，结论被总览取代 | [`../../archive/docs/analysis/navv-legacy/openvg.md`](analysis/navv-legacy/openvg.md) |
| `O16-首次插卡冷启动菜单调研.md` | O16 已由 navv29 闭环（旧路线已归档） | [`../../docs/README.md`](../../docs/README.md) |
| `navv26-同boot-entry闸门-2026-12-14.md` | 旧闸门 fail-open，被 tick 无关闸门取代 | [`../../archive/docs/analysis/navv-legacy/navv28-resident-payload.md`](analysis/navv-legacy/navv28-resident-payload.md) |
| `代码迁入与仓库关系-2026-12-13.md` | 迁移已完成，关系口径在项目地图 | [`../../docs/project-map.md`](../../docs/project-map.md) |

### 2026-12-16 新增：`navv-legacy/`

旧 navv 路线专题分析（从 `docs/analysis/` 移入）：`lut-float.md`、`lut-hardening.md`、
`openvg.md`、`openvg-feasibility.md`、`openvg-gap.md`、`present-hook.md`、`flight-fhook.md`、
`navv28-resident-payload.md`、`o18-payload-region.md`、`self-relocation.md`、
`lut-boot-reboot-2026-12-15.md`。现行替代为 `docs/analysis/lut-float-nova-gx9.md`、
`docs/architecture.md` 与 `docs/status.md`。

## 2. status/

| 文件 | 归档原因 |
|---|---|
| `GX9-交接文档-当前状态.md` | 内容停在 2026-12-12，已被 `docs/status.md` 取代 |
| `SPACE-AUDIT-2026-12-11.md` | 一次性磁盘审计报告 |

## 3. flash/

| 文件 | 归档原因 |
|---|---|
| `GX9-刷机成功记录-2026-12-08.md` | 历史里程碑；操作顺序见 `docs/operations/recovery.md` |
| `GX9-造包链验证报告.md` | 历史验证记录；现行工具见 `docs/operations/build.md` 与 `archive/docs/operations/flash-legacy.md` |
| `GX9-刷机路径与更正-2026-12-06-full.md` | 12-06 完整实测原文（stage1/auto v1–v4、USB 协议、三键门） |

## 4. rescue/

| 文件 | 归档原因 | 现行替代 |
|---|---|---|
| `INCIDENT-2026-12-11-hookmsg-boot-loop.md` | 事故原始记录，已解决 | [`../../archive/docs/operations/postmortem-2026-12-11.md`](operations/postmortem-2026-12-11.md) |
| `RESCUE-PLAN-2026-12-11.md` | 七套方案矩阵，方案 A 已执行 | [`../../docs/operations/recovery.md`](../../docs/operations/recovery.md) |

## 5. 2026-12-16 新增：`operations/`

旧 navv 路线的操作文档（从 `docs/operations/` 移入）：`build-navv-legacy.md`、`card-navv-legacy.md`、
`firmware-identity.md`、`flash-legacy.md`、`service-mode-flash.md`、`restore-dev-env.md`、
`postmortem-2026-12-11.md`、`nova-gx9-migration-2026-12-15.md`、`rescue-legacy.md`。
现行操作手册改为 `docs/operations/install.md`、`build.md`、`recovery.md`、`git-remotes.md`。

## 6. 其他

| 文件 | 内容 |
|---|---|
| `patches-gx9-nova-menu-2026-12-14-full.md` | 补丁集旧 README；旧补丁索引在 [`../../archive/legacy/patches/gx9-nova-menu/README.md`](../legacy/patches/gx9-nova-menu/README.md) |
| `navv4-readme-2026-12-14-full.md` | `navv4/README.md` 旧版（navv15–29 逐版本记录）；当前在 [`../../archive/legacy/port/gx9/navv4/README.md`](../legacy/port/gx9/navv4/README.md) |
