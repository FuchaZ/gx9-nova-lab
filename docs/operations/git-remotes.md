# Git 远端与分支约定（2026-12-15）

> 原则：**保留原地址 `origin = FuchaZ/gx9-nova-lab`**；所有我们的工作分支都推到这里；
> `xwx-maker/nova` 只作为**只读上游**（fetch 用，禁止 push）。不要求成为 nova 的分支或 fork。

## 1. Remotes

| 名称 | URL | 权限 | 用途 |
|---|---|---|---|
| `origin` | `https://github.com/FuchaZ/gx9-nova-lab.git` | 读写 | **原地址保留**；文档分支、代码特性分支都推这里 |
| `nova` | `https://github.com/xwx-maker/nova.git` | **只读**（`pushurl` 已设为 `no_push`） | 只 `git fetch nova` 取上游 `nova-gx9` 参照 |

## 2. 分支拓扑

| 分支 | 工作树 | 基于 / 历史 | 跟踪 | 内容 |
|---|---|---|---|---|
| `main` | `gx9-nova-lab`（默认分支，暂未动） | 旧 navv 文档基线 | `origin/main` | 暂落后 `feat/luminol-route`；需要时 `--ff-only` 快进 |
| `feat/luminol-route` | `gx9-nova-lab`（当前 HEAD） | 由 `main` 前进 51 个文档提交 | `origin/feat/luminol-route` | 文档/状态/知识库：nova-gx9 迁移、LUT 浮窗接入/实现/首测/修复/复核 |
| `feat/lut-float` | `../gx9-nova-gx9`（代码 worktree） | `nova/nova-gx9` @ `f99a3c0` + `a01ebb8` + `5570fce`；与 `main` **无共同祖先** | `origin/feat/lut-float` | `gx9-studio/src/gx9_float.c/.h`、`gx9_ldr.c`、`build.sh`、`tools/test_float.c` |

- 两个 `feat/*` 分支是**独立历史**（各自跟踪 `origin` 同名分支）；不要互相 merge，也不要向 `main` 发 PR。
- `feat/lut-float` 从上游 `nova/nova-gx9` 的 `f99a3c0` 直接分叉，**历史里完整包含 nova v12.0 的提交**；它托管在我们
  原仓库 `origin` 下即可，不需要成为 `xwx-maker/nova` 的分支。
- 若以后想向上游 `xwx-maker/nova` 提 PR：先 fork `xwx-maker/nova`（例如 `FuchaZ/nova`），把 `feat/lut-float`
  的同样提交推到 fork 的特性分支，再加 remote（如 `nova-fork`）；**`origin` 原地址保持不变**。

## 3. 常用命令

```bash
# 文档更新后（在 gx9-nova-lab，当前 feat/luminol-route）
git push origin feat/luminol-route

# 代码更新后（在 ../gx9-nova-gx9 或本仓库均可；worktree 共享 .git）
git push origin feat/lut-float

# 只拉上游参考（不会推到上游）
git fetch nova

# 可选：让 GitHub 默认 main 显示当前文档（快进，无 merge 提交）
git switch main && git merge --ff-only feat/luminol-route && git push origin main

# 可选：确认 nova 只读（已配置为 no_push）
git remote -v   # nova ... (push) no_push
```
