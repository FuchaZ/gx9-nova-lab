# Git 远端与分支约定

> 原则：**保留原地址 `origin = FuchaZ/gx9-nova-lab`**；所有我们的工作分支都推到这里；
> `xwx-maker/nova` 只作为**只读上游**（fetch 用，禁止 push）。不要求成为 nova 的分支或 fork。

## 1. Remotes

| 名称 | URL | 权限 | 用途 |
|---|---|---|---|
| `origin` | `https://github.com/FuchaZ/gx9-nova-lab.git` | 读写 | **原地址保留**；文档、工具与代码特性分支都推这里 |
| `nova` | `https://github.com/xwx-maker/nova.git` | **只读**（`pushurl` 已设为 `no_push`） | 只 `git fetch nova` 取上游 `nova-gx9` 参照 |
| `fork`（可选） | `https://github.com/FuchaZ/nova.git` | 读写 | 需要向上游发 PR 时才使用 |

## 2. 分支拓扑

| 分支 | 工作树 | 基于 / 历史 | 跟踪 | 内容 |
|---|---|---|---|---|
| `main` | `gx9-nova-lab`（默认分支） | 当前文档/工具基线 | `origin/main` | `README`、`docs/`、`gx9-win/`（官方安装工具）、`gx9-tool/`（旧版参考）、`tools/`、`out/novaui-opt/` 与归档 |
| `feat/custom-lut-only` | `../gx9-nova-gx9`（代码 worktree） | `nova/nova-gx9` @ `f99a3c0` + 我们的提交（LUT 浮窗、统一 S5L、纯自定义 LUT、字体/水印修复；HEAD `bf252d3` / `c55b8ddd…`） | `origin/feat/custom-lut-only` | 现行可构建源码 `gx9-studio/` 与 `build.sh` |
| `feat/lut-float` | — | `nova/nova-gx9` @ `f99a3c0` + 浮窗/统一 S5L 历史提交 | `origin/feat/lut-float` | 历史分支（`feat/custom-lut-only` 的父线） |

- 文档/工具改动提交到 `main`；构建 `GX9LDR.BIN` 的源码改动提交到 `feat/custom-lut-only`。
  两条历史相互独立，不要交叉发 PR。
- 若以后要向上游 `xwx-maker/nova` 提 PR：fork `xwx-maker/nova`（例如 `FuchaZ/nova`），
  把 `feat/custom-lut-only` 的提交推到 fork 的特性分支，再加 remote；**`origin` 原地址保持不变**。
- 不把构建产物/大二进制（固件、`out/card-*`、exe）提交进 `main`；发布走 GitHub Releases。

## 3. 常用命令

```bash
# 文档/工具更新（在 gx9-nova-lab，main）
git add <files> && git commit -m "docs: ..." && git push origin main

# 代码更新（在 ../gx9-nova-gx9；worktree 共享 .git）
git push origin feat/custom-lut-only

# 只拉上游参考（不会推到上游）
git fetch nova

# 确认 nova 只读
git remote -v   # nova ... (push) no_push
```
