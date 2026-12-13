# docs · 文档分类导航

> 根目录只保留 [`README.md`](../README.md) 与 [`PROGRESS.md`](../PROGRESS.md)；
> 其余文档按主题放在这里，方便查找。分析与日志仍在 [`../out/`](../out/README.md)，
> 历史归档在 [`../archive/`](../archive/README.md)。

## 分类

| 目录 | 内容 | 入口 |
|---|---|---|
| [`rescue/`](rescue/README.md) | **救砖 / 救回**：事故记录、救援方案、service mode 刷机流程、v6 黑屏事故 | [rescue/README.md](rescue/README.md) |
| [`flash/`](flash/README.md) | **刷机**：刷机路径与更正、成功记录、造包链验证 | [flash/README.md](flash/README.md) |
| [`analysis/`](analysis/README.md) | **三篇现行总览 + 地址 + 细节**：Luminol 移植 / OpenVG 路线 / LUT 浮窗；GX9 与 OpenVG 地址表；FDL/FHOOK 细节 | [analysis/README.md](analysis/README.md) |
| [`status/`](status/README.md) | **交接 / 当前状态** | [status/README.md](status/README.md) |
| [`PROJECT-MAP.md`](PROJECT-MAP.md) | **项目地图**：本体 / 兄弟 / 同类型 / 上游父项目 + 引用规则 | [PROJECT-MAP.md](PROJECT-MAP.md) |
| [`OPEN-ISSUES.md`](OPEN-ISSUES.md) | **当前未解问题与判据**（唯一清单） | [OPEN-ISSUES.md](OPEN-ISSUES.md) |
| [`INDEX.md`](INDEX.md) | 全仓库 Markdown 地图与维护规则 | — |
| [`../out/`](../out/README.md) | 分析产物与真机日志（40+ 篇） | [../out/README.md](../out/README.md) |
| [`../archive/`](../archive/README.md) | 历史归档（会话、协作、早期报告） | [../archive/README.md](../archive/README.md) |

## 第一次读什么

0. [`PROJECT-MAP.md`](PROJECT-MAP.md) —— 四个项目的关系与引用规则（先读这个再读别的）
1. [`../README.md`](../README.md) —— 项目是什么、当前状态、快速开始
2. [`../PROGRESS.md`](../PROGRESS.md) —— 事实版进度与待办（顶部有 2026-12-14 摘要）
3. **三篇现行总览**：[`analysis/Luminol移植-总览`](analysis/Luminol移植-总览-2026-12-14.md) ·
   [`analysis/OpenVG路线-总览`](analysis/OpenVG路线-总览-2026-12-14.md) ·
   [`analysis/LUT浮窗-总览`](analysis/LUT浮窗-总览-2026-12-14.md)
4. [`rescue/POSTMORTEM-2026-12-11.md`](rescue/POSTMORTEM-2026-12-11.md) —— 最近一次事故的完整复盘
5. [`analysis/GX9-地址表-v0.md`](analysis/GX9-地址表-v0.md) —— 地址与字节级证据

## 常用入口

- **相机插卡崩 / 黑屏 / 开不了机** → [`rescue/`](rescue/README.md)
- **想刷固件 / 回滚 / 造包** → [`flash/`](flash/README.md)
- **查地址 / 反汇编证据** → [`analysis/GX9-地址表-v0.md`](analysis/GX9-地址表-v0.md)
- **了解当前做到哪** → [`../PROGRESS.md`](../PROGRESS.md)
