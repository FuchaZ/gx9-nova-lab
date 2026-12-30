# 文档索引与维护规范

> **全仓库文档入口。** 根 [`README.md`](../README.md) 为项目总览；本目录放状态、路线、操作手册与专题分析。

## 0. 事实只写在这四处

| 想知道 | 只看这一份 |
|---|---|
| 现在是什么状态 | [`status.md`](status.md) |
| 还没解决什么 | [`open-issues.md`](open-issues.md) |
| 下一步做什么 | [`roadmap.md`](roadmap.md) |
| 发生过什么重要变更 | [`../CHANGELOG.md`](../CHANGELOG.md) |

其余文档只做解释、证据或操作，不重复维护现状。

## 1. 第一次读（按顺序）

| 顺序 | 文档 | 用途 |
|---|---|---|
| 1 | [`project-map.md`](project-map.md) | 相关项目地图、角色与路径 |
| 2 | [`architecture.md`](architecture.md) | 固件/加载链/卡载荷架构与目录职责 |
| 3 | [`status.md`](status.md) | 当前固件、卡上状态、构建基线与验证结果 |
| 4 | [`open-issues.md`](open-issues.md) · [`roadmap.md`](roadmap.md) | 未解问题与下一步 |
| 5 | [`analysis/README.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/README.md) · [`operations/`](#3-操作手册) | 专题分析与操作手册 |

## 2. 文档分类

| 类别 | 位置 | 内容 |
|---|---|---|
| 事实 | `status.md`、`open-issues.md`、`roadmap.md`、`../CHANGELOG.md` | 现状、未解问题、计划、变更 |
| 解释 | `project-map.md`、`architecture.md` | 项目关系、系统结构、目录职责 |
| 专题分析 | [`analysis/`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/README.md) | 基座、地址/接口、LUT、Luminol 调研等（历史分析标注“参考”） |
| 操作手册 | [`operations/`](operations/install.md) | 安装/升级/构建/恢复/Git 约定 |
| 历史归档 | [`../archive/`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/README.md) | 旧路线文档、旧源码、旧工具（`archive/legacy-tools/`）、旧 SD 包（`archive/gx9-studio-dist/`） |

### 2.1 专题分析（现行/参考）

| 文档 | 内容 |
|---|---|
| [`analysis/nova-gx9.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/nova-gx9.md) | 基座来源与 hash 对照 |
| [`analysis/upstream-v15.3-gaps.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/upstream-v15.3-gaps.md) | 上游 v15.3 差异盘点（历史参考） |
| [`analysis/lut-float-nova-gx9.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/lut-float-nova-gx9.md) | 早期 LUT 浮窗/自定义 LUT 记录（历史参考） |
| [`analysis/addresses.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/addresses.md) · [`firmware-hooks.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/firmware-hooks.md) | 内存布局、OS 原语、固件挂载点 |
| [`analysis/luminol.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/luminol.md) 等 | Luminol 路线调研 |
| [`analysis/s5-helper-research-2026-12-15.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/s5-helper-research-2026-12-15.md) | S5 助手只读调研（旧 `gx9-tool` 参考） |

被取代的旧 navv 路线分析已移入 [`archive/docs/analysis/navv-legacy/`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive/archive/docs/analysis/navv-legacy)。

## 3. 操作手册

| 文档 | 用途 |
|---|---|
| [`operations/install.md`](operations/install.md) | 安装/升级/卡根布局/资产获取与校验 |
| [`operations/build.md`](operations/build.md) | 当前 `GX9LDR.BIN` 构建与 host 测试 |
| [`operations/recovery.md`](operations/recovery.md) | 刷机规则、回滚与救砖 |
| [`operations/git-remotes.md`](operations/git-remotes.md) | Git 远端、分支与推送约定 |

## 4. 仓库位置

| 位置 | 内容 |
|---|---|
| `gx9-studio/` | 现行固件源码（v15.4 + 96 槽）、`build.sh`、测试工具与当前 `dist/` |
| `gx9-win/` | **官方 Windows 安装助手**（单固件 + 可选内置胶卷库、本地/在线动态更新） |
| `gx9-mac/` | **官方 macOS 安装助手**（Python/Tkinter + PyInstaller；单固件 + 可选内置胶卷库、动态更新，与 `gx9-win` 1.6.1 对齐） |
| `tools/` | 离线开发工具；`tools/usb/` 为 service-mode 工具（慎用） |
| `out/` | 本地实验产物、备份与日志（大文件不入库） |

> 历史归档（旧工具 `gx9-tool/`、`lut-tool/`、旧 `gx9-mac.zip`，旧 SD 卡升级包 v12.0–v15.3，旧 navv 源码与 `docs/analysis/` 专题分析）在
> [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive) 分支的 [`archive/`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/README.md)，不在 `main`。

## 5. 归档规则

- 被取代的工具、路线、旧包 → 移入 [`docs-archive` 分支的 `archive/`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/README.md)，并在其 `archive/README.md` 登记。
- 归档只移动、不删除；旧结论保留，顶部标明归档状态。
- 更新文档后跑一次链接检查：`python tools/check_docs_links.py`。
