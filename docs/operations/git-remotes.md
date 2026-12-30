# Git 远端与分支约定

> 原则：`origin = FuchaZ/gx9-nova-lab` 保留为读写主远端；`xwx-maker/nova` 只作只读上游（`nova` remote，禁止 push）。

## 1. Remotes

| 名称 | URL | 权限 | 用途 |
|---|---|---|---|
| `origin` | `https://github.com/FuchaZ/gx9-nova-lab.git` | 读写 | 文档、工具与代码分支 |
| `nova` | `https://github.com/xwx-maker/nova.git` | 只读（`no_push`） | fetch 上游 `nova-gx9` 与 tags |
| `fork` | `https://github.com/FuchaZ/nova.git` | 可选读写 | 需要向上游发 PR 时使用 |

## 2. 当前分支

| 分支 | 内容 |
|---|---|
| `main`（当前） | v15.4 移植 + 96 自定义 LUT + NOVALUTS 热移除修复 + gx9-win/gx9-mac 1.6.1 单固件 + 可选内置胶卷库 NOVALUTS.BIN、动态更新 + 按 v15.4 实际功能修正教程/描述（按键绑定、机内 LUT 转换） + 工作区整理（`archive/` 与 `docs/analysis/` 已迁出，`main` 只留分发与工具） |
| `docs-archive` | **文档归档分支（orphan 单提交，与 main 无合并关系）**：转换路线之前的专题分析 `docs/analysis/` + 整个 `archive/`（旧工具、旧 SD 包、旧 navv 源码、历史文档/进度/协作记录）；入口见该分支根 `README.md` |
| `feat/v15.3-port` | 上一版 v15.3 + 96 槽扩展 |
| `backup/local-v15.3-port` | 本地旧版备份 |
| `feat/custom-lut-only`、`feat/lut-float` 等 | 历史分支（不再作为当前入口） |

## 3. 工作区结构约定

- 现行内容（`main`）：`gx9-studio/`（含 `dist/`）、`gx9-win/`、`gx9-mac/`、`docs/`（现行文档）、`tools/`、`out/`（本地，不入库）。
- 归档内容（`docs-archive` 分支，不在 `main`）：`archive/`（旧工具 `gx9-tool/`、`lut-tool/`、旧 `gx9-mac.zip`；旧 SD 包 `gx9-studio-dist/`；旧 navv 源码 `legacy/`）与 `docs/analysis/`。
- `tools/usb/` 为 service-mode 工具（慎用）。
- 大二进制、卡备份、固件 dump 不入库；`out/` 仅本地保留。

## 4. 常用命令

```bash
git fetch nova --tags       # 只读拉上游
git status --short
git add <files> && git commit -m "..."
git show docs-archive:docs/analysis/addresses.md   # 不切分支查看归档文档
git push origin main docs-archive                   # 推送 main 与文档归档分支
```
