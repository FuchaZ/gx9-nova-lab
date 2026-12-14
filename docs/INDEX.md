# docs · 全仓库 Markdown 地图与维护规则（2026-12-13）

> 根目录只保留 [`README.md`](../README.md) 与 [`PROGRESS.md`](../PROGRESS.md)。
> 分类导航见 [`docs/README.md`](README.md)；分析产物在 [`out/`](../out/README.md)；
> 历史归档在 [`archive/`](../archive/README.md)。

---

## 0. 第一次读什么

| 顺序 | 文档 | 为什么 |
|---|---|---|
| 0 | [PROJECT-MAP.md](PROJECT-MAP.md) | **四个项目的关系（本体/兄弟/同类型/上游父项目）、引用规则、当前值快照** |
| 0.5 | [OPEN-ISSUES.md](OPEN-ISSUES.md) | **当前未解问题 + 判据**（O1..O17 / B1..B6 / 已关闭 C1..C7）——「现在还卡在哪」只看这份 |
| 1 | [README.md](../README.md) | 项目是什么、当前状态、快速开始 |
| 2 | [PROGRESS.md](../PROGRESS.md) | 只记事实的当前进度与待办（顶部有 2026-12-14 摘要） |
| 3 | 三篇现行总览 | [Luminol 移植](analysis/Luminol移植-总览-2026-12-14.md) · [OpenVG 路线](analysis/OpenVG路线-总览-2026-12-14.md) · [LUT 浮窗](analysis/LUT浮窗-总览-2026-12-14.md) |
| 4 | [rescue/POSTMORTEM-2026-12-11.md](rescue/POSTMORTEM-2026-12-11.md) | 最近一次事故的完整复盘：时间线、根因、决策树 |
| 5 | [analysis/GX9-地址表-v0.md](analysis/GX9-地址表-v0.md) | 所有地址的字节级证据 |
| 6 | [status/GX9-交接文档-当前状态.md](status/GX9-交接文档-当前状态.md) | 接手要看的历史 + 现状（顶部有 2026-12-14 指针） |

> 刷机前必读：[flash/GX9-刷机路径与更正.md](flash/GX9-刷机路径与更正.md)；
> 事故与救回：[rescue/](rescue/README.md)。

---

## 1. 状态图例

| 标记 | 含义 | 维护规则 |
|---|---|---|
| **现行** | 当前结论/操作以它为准 | 有新事实就更新；更新后同步 README/PROGRESS |
| **参考** | 仍然有用，但不是第一入口 | 只补“已过时”指针，不重写原文 |
| **历史** | 过程记录/已被取代 | 顶部加状态横幅；原文不删，避免丢证据 |
| **本地** | `.gitignore` 排除，不入公开仓库 | 不放隐私/密钥；公开前另存脱敏版 |

---

## 2. docs 分类文档

### rescue · 救砖与救回

| 文档 | 角色 | 状态 |
|---|---|---|
| [POSTMORTEM-2026-12-11.md](rescue/POSTMORTEM-2026-12-11.md) | **事故复盘（唯一权威）**：精确到分钟的时间线、技术/决策根因、恢复决策树、教训 | **现行（先读）** |
| [INCIDENT-2026-12-11-hookmsg-boot-loop.md](rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md) | hookmsg 插卡崩事故原始记录；§10 救回成功 | 已解决 |
| [RESCUE-PLAN-2026-12-11.md](rescue/RESCUE-PLAN-2026-12-11.md) | 七套方案矩阵 A–G | 现行参考（A 已执行） |
| [SERVICE-MODE-FLASH-PROCEDURE.md](rescue/SERVICE-MODE-FLASH-PROCEDURE.md) | 唯一验证过的 service mode 刷机流程 | **现行** |
| [GX9-变砖诊断与挽回评估.md](../archive/v6-black-screen-2026-12-06/GX9-变砖诊断与挽回评估.md) | v6 黑屏事故与 `PLAYBACK + Q.MENU` 救回 | 历史（必读） |

### flash · 刷机

| 文档 | 角色 | 状态 |
|---|---|---|
| [RESTORE-DEV-ENV.md](flash/RESTORE-DEV-ENV.md) | 从官方固件恢复到开发基线（可复现 6 步 + 8 项核对） | **现行** |
| [GX9-刷机路径与更正.md](flash/GX9-刷机路径与更正.md) | 两条更新路径、版本、三键门、回滚 | **现行（必读）** |
| [GX9-刷机成功记录-2026-12-08.md](flash/GX9-刷机成功记录-2026-12-08.md) | 中文菜单成功里程碑 | 历史（顺序仍有效） |
| [GX9-造包链验证报告.md](flash/GX9-造包链验证报告.md) | 造包 / 验签链验证 | 参考 |

### 总入口 · 项目地图

| 文档 | 角色 | 状态 |
|---|---|---|
| [PROJECT-MAP.md](PROJECT-MAP.md) | **四个项目的关系（本体/兄弟/同类型/上游父项目）、引用规则、当前值快照** | **现行（先读）** |

### analysis · 总纲与地址

| 文档 | 角色 | 状态 |
|---|---|---|
| [Luminol移植-总览-2026-12-14.md](analysis/Luminol移植-总览-2026-12-14.md) | **Luminol 移植总览**：路线、已落地、六模式、依赖/缺口、风险、下一步 | **现行** |
| [OpenVG路线-总览-2026-12-14.md](analysis/OpenVG路线-总览-2026-12-14.md) | **OpenVG 路线总览**：证据链、地址摘要、P1–P4、FHOOK、FDL、判据 | **现行** |
| [LUT浮窗-总览-2026-12-14.md](analysis/LUT浮窗-总览-2026-12-14.md) | **LUT 浮窗总览**：需求、A 路线存档、B 路线、LUT 数据链、当前飞行 | **现行** |
| [GX9-总纲.md](analysis/GX9-总纲.md) | 全局判断、目标、路线（含历史更正） | 参考 |
| [GX9-地址表-v0.md](analysis/GX9-地址表-v0.md) | 地址 + 原始字节 + 可信度 | **现行参考** |
| [OpenVG-GX9地址表-2026-12-13.md](analysis/OpenVG-GX9地址表-2026-12-13.md) | VG 26/26、EGL 4/4、FDL 6 + 全局、挂点 | **现行参考** |
| [FDL-GX9接口逆向-2026-12-14.md](analysis/FDL-GX9接口逆向-2026-12-14.md) | FDL layout/draw、槽引擎、三个全局 | **现行细节** |
| [静态分析-并行-2026-12-14.md](analysis/静态分析-并行-2026-12-14.md) | P3 真地址、present 二次 blit、AF 框非 VG、fs 语义 | **现行细节** |
| [OpenVG-present挂点-静态确认-2026-12-14.md](analysis/OpenVG-present挂点-静态确认-2026-12-14.md) | 两站点、跳板、余量 | **现行细节** |
| [FHOOK-FDLPROBE-飞行说明-2026-12-14.md](analysis/FHOOK-FDLPROBE-飞行说明-2026-12-14.md) | 下一次飞行的配置 A/B/C、判读、回退 | **现行（飞行入口）** |
| [navv26-同boot-entry闸门-2026-12-14.md](analysis/navv26-同boot-entry闸门-2026-12-14.md) | Wi-Fi 连接复位：三趟实测、已排除项、崩点区间与下一轮 A/B 矩阵 | **现行（实测记录）** |
| [navv28-常驻静默载荷-tick无关闸门-2026-12-14.md](analysis/navv28-常驻静默载荷-tick无关闸门-2026-12-14.md) | Wi-Fi 复位换方向：静默载荷 RAM 常驻 + tick 无关闸门（navv28/28b/29；O16 真机闭环，O18 未闭环） | **现行（含真机记录）** |
| 旧篇（Luminol 7 篇 / OpenVG 5 篇 / LUT 4 篇） | 已合并；每篇开头有状态横幅 | 历史/证据 |

### status · 交接与当前状态

| 文档 | 角色 | 状态 |
|---|---|---|
| [GX9-交接文档-当前状态.md](status/GX9-交接文档-当前状态.md) | 交接：现状、卡包、风险 | 现行（含历史段落） |

---

## 3. out/ 分析产物

- **总索引**：[out/README.md](../out/README.md)（每份分析的角色、日期、状态）
- 最新、优先读：
  - [out/analysis-nova-trigger-after-novax9-2026-12-11.md](../out/analysis-nova-trigger-after-novax9-2026-12-11.md) —— 触发变化排查（修正版）
  - [out/analysis-nova-menu-cjk-2026-12-11.md](../out/analysis-nova-menu-cjk-2026-12-11.md) —— 中文菜单 wght 根因
  - [out/lut-static-report-2026-12-10.md](../out/lut-static-report-2026-12-10.md) —— LUT 静态收口
  - [out/lut3d-hook-report-2026-12-10.md](../out/lut3d-hook-report-2026-12-10.md) —— LUT3D_HOOK 报告
  - [out/analysis-novax9-2026-12-10.md](../out/analysis-novax9-2026-12-10.md) —— novax9 调研（§14 25% 中断先例）
  - [out/analysis-ecdsa-sigzero-2026-12-08.md](../out/analysis-ecdsa-sigzero-2026-12-08.md) —— 全零签名与验签链
- 卡包说明：`out/card-*/README.md`

---

## 4. 维护规则

- 根目录**只放** README / PROGRESS；新文档按主题进 `docs/<category>/`。
- 移动文档后用 `grep`/链接检查脚本确认无断链（本项目用 `check_links` 风格脚本）。
- 状态变化先改 `README.md` §2 与 `PROGRESS.md`；再同步 `docs/README.md` 与本文件。
