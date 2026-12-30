# NOVA GX9 · 文档归档分支（`docs-archive`）

> 本分支**只存放文档与历史归档**（转换到上游 `nova-gx9` 移植路线之前的分析文档 + 旧 `archive/` 归档），
> **不包含可运行固件、构建工具与分发物**——这些在 `main` 分支：
> <https://github.com/FuchaZ/gx9-nova-lab/tree/main>。

## 这个分支里有什么

原本在 `main` 上的下列文档/归档在 2026-12-31 整理到本分支（相对路径保持不变，文内交叉链接仍可用）：

| 目录 | 内容 |
|---|---|
| [`docs/analysis/`](docs/analysis/README.md) | 转换路线之前的专题分析：内存布局与固件挂载点（`addresses.md` / `firmware-hooks.md` / `openvg-addresses.md` / `fdl.md` / `static-analysis.md`）、LUT 浮窗与自定义 LUT（`lut-float-nova-gx9.md` / `s5l-lut.md`）、Luminol 调研（`luminol*.md`）、上游 v15.2→v15.3 差异盘点（`upstream-v15.3-gaps.md`）、基座来源（`nova-gx9.md`）、S5 助手调研（`s5-helper-research-2026-12-15.md`）、RAM 洞（`ram-holes-2026-12-15.md`）等；入口见 `docs/analysis/README.md` |
| [`archive/`](archive/README.md) | 历史归档：旧 navv 路线源码 `legacy/`、旧工具 `legacy-tools/`（`gx9-tool` / `lut-tool`；旧 `gx9-mac.zip` 被 `.gitignore` 的 `*.zip` 规则排除、未入库，保留在本地备份）、旧 SD 卡升级包 `gx9-studio-dist/`、被取代的旧文档 `docs/`（含 `navv-legacy/`、`operations/`）、早期分析 `analysis/`、逐日开发记录 `progress/`、`sessions/`、`out/`、`collab/`、`v6-black-screen-2026-12-06/` 以及 2026-12-05~06 的顶层旧报告 md |

## 与 `main` 的关系

- **`main`**：需要分发的内容（`gx9-studio/dist/`、`gx9-win/`、`gx9-mac/` 等）、工具与**现行**文档
  （根 `README.md`、`CHANGELOG.md`、`docs/README.md`、`docs/status.md`、`docs/open-issues.md`、`docs/roadmap.md`、
  `docs/architecture.md`、`docs/project-map.md`、`docs/operations/install.md` · `recovery.md` · `build.md` · `git-remotes.md`）。
- **`docs-archive`（本分支）**：从 `main` 迁出的上述分析文档与整个 `archive/`，不再随 `main` 更新；
  两个分支没有合并关系（本分支是 orphan 单提交）。
- 归档结论仅代表当时状态；现行结论以 `main` 的 `docs/status.md`、`docs/open-issues.md`、`docs/roadmap.md` 为准。

## 怎么查看

```bash
# 不切分支直接看某个文件
git show docs-archive:docs/analysis/addresses.md

# 或检出本分支浏览全部
git checkout docs-archive
```

在 GitHub 上直接浏览：<https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive> ·
[`docs/analysis/`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive/docs/analysis) ·
[`archive/`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive/archive)。
