# archive · 历史归档

> 本目录下的内容**不是现行结论**，只用于追溯当时的证据、过程与决策。
> 现行入口：[`../docs/README.md`](../docs/README.md) ·
> 当前状态：[`../docs/status.md`](../docs/status.md) ·
> 变更经过：[`../CHANGELOG.md`](../CHANGELOG.md)。

## 子目录

| 目录/文件 | 内容 | 是否入库 |
|---|---|---|
| [`legacy-tools/`](legacy-tools/README.md) | 已归档的旧版工具：`gx9-tool/`、`lut-tool/`、旧 `gx9-mac.zip`（v1.3.1；2026-12-23 从仓库根迁入；当前工具见 `gx9-win/` 与 `gx9-mac/`） | ✅（zip 本地保留） |
| [`gx9-studio-dist/`](gx9-studio-dist/README.md) | 旧版 SD 卡升级包 v12.0 / v14.1 / v15.0 / v15.2 / v15.3（2026-12-23 从 `gx9-studio/dist/` 迁入） | ✅ |
| [`legacy/`](legacy/README.md) | 旧 navv 路线源码与早期研究脚本：`port/`、`patches/`、`p1-touch/`、`p2/`、`tools/`（2026-12-16 从仓库根迁入） | ✅ |
| [`docs/`](docs/README.md) | 被取代的旧 docs：旧 navv 路线分析（2026-12-16 新增 `navv-legacy/` 与 `operations/`）、过时交接、已执行的救援方案、旧刷机记录 | ✅ |
| [`out/`](out/README.md) | 2026-12-08 ～ 12-13 的逐次分析、日报、与 novax9 的过程通信 | ✅ |
| [`progress/`](progress/README.md) | `PROGRESS.md` 全文（4150 行逐日开发记录） | ✅ |
| [`analysis/`](analysis/README.md) | 2026-12-05 ～ 12-10 的早期分析（启动链、门控、早期载荷、UI、外部侦察） | ✅ |
| [`v6-black-screen-2026-12-06/`](v6-black-screen-2026-12-06/GX9-变砖诊断与挽回评估.md) | v6 黑屏事故全过程与 `PLAYBACK + Q.MENU` 救回 | ✅ |
| [`handoff-legacy-2026-12-06.md`](handoff-legacy-2026-12-06.md) | 2026-12-06 ～ 12-08 的交接原文 | ✅ |
| `sessions/` | 2026-12-08 ～ 12-09 的会话派发/交付/夜间总结 | ✅ |
| `collab/` | 与另一路线的回信、发给对方的合并稿 | ❌ 本地保留 |
| 本层 `*.md` | 2026-12-05 ～ 12-06 的早期研究、实测汇总、loader3 报告、送修说明 | ✅ |

## 现行文档在哪里

| 需求 | 位置 |
|---|---|
| 全部文档入口 | [`../docs/README.md`](../docs/README.md) |
| 当前状态 | [`../docs/status.md`](../docs/status.md) |
| 未解问题 | [`../docs/open-issues.md`](../docs/open-issues.md) |
| 路线与下一步 | [`../docs/roadmap.md`](../docs/roadmap.md) |
| 安装/升级/用卡 | [`../docs/operations/install.md`](../docs/operations/install.md) |
| 构建 | [`../docs/operations/build.md`](../docs/operations/build.md) |
| 刷机 / 回滚 / 救砖 | [`../docs/operations/recovery.md`](../docs/operations/recovery.md) |
| 地址与专题分析 | [`../docs/analysis/README.md`](../docs/analysis/README.md) |
| 实验产物 | [`../out/README.md`](../out/README.md) |

## 使用规则

1. **不要在归档文档上继续追加新结论**；新结论写进 `docs/` 或 `CHANGELOG.md`。
2. 归档里的地址、字节、日志仍可引用，但**引用前先对照地址表与最新状态**。
3. 某条归档结论已被推翻时，在原文顶部加 `> ⚠️ 已过时：见 <替代文档>`，不删原文。
4. 归档只移动、不删除；需要恢复时从 git 历史取。
