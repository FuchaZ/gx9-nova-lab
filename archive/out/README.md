# 历史分析归档（原 out/）

> 2026-12-08 ～ 12-13 的逐次分析与过程通信，**只作时间线与证据**，不是现行结论。
> 现行对应文档见 [`../../docs/analysis/`](../../docs/analysis/) 与
> [`../../docs/open-issues.md`](../../docs/open-issues.md)。

## 1. 分析与根因（按主题）

| 主题 | 文件 |
|---|---|
| 启动/救回 | `analysis-boot-recovery.md`、`analysis-blob-safety.md`、`analysis-ldrhook-p0.md` |
| LUT | `analysis-lut-section.md`、`analysis-lut-cbcr-swap-2026-12-09.md`、`analysis-lut-playback-guard-2026-12-11.md`、`lut-static-report-2026-12-10.md`、`lut3d-hook-report-2026-12-10.md`、`lut-ab-2026-12-11/` |
| 菜单/UI | `analysis-menu-lut-success-2026-12-09.md`、`analysis-native-menu-upstream-2026-12-09.md`、`analysis-gx9-ui-task-p_ui_call-2026-12-09.md`、`analysis-task-model-2026-12-11.md`、`analysis-keycode-filter-2026-12-11.md`、`analysis-ui-focus-osdoff-swallow-2026-12-11.md` |
| 白屏 | `analysis-blank-screen-convergence-2026-12-12.md`、`analysis-restart-blank-rootcause-2026-12-12.md`、`analysis-white-screen-osd-leftover-2026-12-13.md` |
| 触发/闸门 | `analysis-guard-0x16-2026-12-09.md`、`analysis-nova-trigger-after-novax9-2026-12-11.md` |
| 移植/接口 | `analysis-nova-menu-roadmap-2026-12-10.md`、`analysis-nova-port-interfaces-2026-12-12.md`、`analysis-navv10-integration-2026-12-09.md`、`analysis-upstream-nova-nonlut-2026-12-10.md`、`analysis-upstream-reuse-2026-12-11.md` |
| 相机能力 | `analysis-10bit-gx9-2026-12-10.md`、`analysis-quality-slot-system-2026-12-12.md`、`repro-extract-quality-slots-2026-12-12.md`、`analysis-sibling-models-2026-12-12.md` |
| 安全/签名 | `analysis-ecdsa-sigzero-2026-12-08.md` |
| 路线 | `analysis-route-review-2026-12-09.md`、`analysis-route-split-and-offline-plan.md` |
| 外部项目 | `analysis-novax9-2026-12-10.md`、`analysis-novax9-menu-mount-2026-12-11.md`、`analysis-novax9-rollback-2026-12-10.md` |
| 其他 | `analysis-smp-fix-2026-12-09.md`、`analysis-nova-menu-cjk-2026-12-11.md` |

## 2. 过程通信与日报

- `MORNING-REPORT-2026-12-12.md`、`MORNING-REPORT-2-2026-12-12.md`
- `issue-to-novax9-*.md`、`question-to-novax9-*.md`、`reply-to-novax9-*.md`
  —— 与 novax9 作者的 issue/回帖草稿，属于过程通信，不是本项目结论。

## 3. 引用规则

- 归档文档里的地址、字节、日志仍可引用，但**先对照** `docs/analysis/addresses.md`、
  `docs/analysis/openvg-addresses.md` 与最新状态。
- 已被取代的结论在原文里保留；不要据此更新 `status.md` 的“已验证”表。
- 新分析请写到 `docs/analysis/`，不要继续放在本目录。
