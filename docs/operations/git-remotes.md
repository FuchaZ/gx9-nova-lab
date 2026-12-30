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
| `main`（当前） | v15.4 移植 + 96 自定义 LUT + NOVALUTS 热移除修复 + gx9-win/gx9-mac 1.6.1 单固件 + 可选内置胶卷库 NOVALUTS.BIN、动态更新 + 按 v15.4 实际功能修正教程/描述（按键绑定、机内 LUT 转换） + 工作区整理（已推送 `origin/main`） |
| `feat/v15.3-port` | 上一版 v15.3 + 96 槽扩展 |
| `backup/local-v15.3-port` | 本地旧版备份 |
| `main` | 旧文档/工具基线（保留历史） |
| `feat/custom-lut-only`、`feat/lut-float` 等 | 历史分支（不再作为当前入口） |

## 3. 工作区结构约定

- 现行内容：`gx9-studio/`、`gx9-win/`、`gx9-mac/`、`docs/`、`tools/`、`archive/`。
- 旧工具：`archive/legacy-tools/`（`gx9-tool/`、`lut-tool/`、旧 `gx9-mac.zip`）；旧 SD 包：`archive/gx9-studio-dist/`。
- `tools/usb/` 为 service-mode 工具（慎用）。
- 大二进制、卡备份、固件 dump 不入库；`out/` 仅本地保留。

## 4. 常用命令

```bash
git fetch nova --tags       # 只读拉上游
git status --short
git add <files> && git commit -m "..."
```
