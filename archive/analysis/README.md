# archive/analysis · 历史分析归档

> 2026-12-06 ～ 12-10 的过程记录与已被取代的分析。**原文保留、不删证据**；
> 现行结论见 [`../../out/README.md`](../../out/README.md) 与
> [`../../docs/INDEX.md`](../../docs/README.md)。

## 启动链 / 门控 / 恢复

| 文档 | 内容 |
|---|---|
| [analysis-boot-recovery.md](../out/analysis-boot-recovery.md) | 启动链、变砖风险、开机 hook 点（部分现行） |
| [analysis-gate-crosscheck.md](analysis-gate-crosscheck.md) | 开机门控交叉验证（上游 1.4 ↔ 本地 1.5） |
| [analysis-gate-trace.md](analysis-gate-trace.md) | 三键门五值 trace |
| [analysis-gate-trace-result.md](analysis-gate-trace-result.md) | 三键门 trace 真机结果 |
| [analysis-ff088010.md](analysis-ff088010.md) | `0xFF088010` bit2 外设分析 |
| [analysis-rom-backup.md](analysis-rom-backup.md) | ROM BACKUP 工厂菜单实测与事故复盘 |
| [analysis-bank35.md](analysis-bank35.md) | `0x35` 读设置区 bank 为什么没实现 |

## 早期载荷 / loader / 触发

| 文档 | 内容 |
|---|---|
| [analysis-cube-loader.md](analysis-cube-loader.md) | 读卡版 LUT 载荷（cube） |
| [analysis-auto-trigger.md](analysis-auto-trigger.md) | `0x83F79020` auto 触发方案 |
| [analysis-auto-loader-safety.md](analysis-auto-loader-safety.md) | auto loader 离线安全评估 |
| [analysis-native-loader.md](analysis-native-loader.md) | 最小原生插件 loader 原型 |
| [analysis-second-trace.md](analysis-second-trace.md) | 第二 trace 点设计与离线验证 |
| [analysis-swap-probe-plan.md](analysis-swap-probe-plan.md) | 显示冻结范围探针设计 |
| [analysis-away-summon-2026-12-09.md](analysis-away-summon-2026-12-09.md) | 主动呼出调研与 AWAY 失败复盘（AWAY 已退役） |

## UI / trace / 协作

| 文档 | 内容 |
|---|---|
| [analysis-ui-sites.md](analysis-ui-sites.md) | NOVA UI 站点再定位 |
| [analysis-trace-crosscheck.md](analysis-trace-crosscheck.md) | RAM-only trace blob 离线交叉验证 |
| [analysis-ps-request.md](analysis-ps-request.md) | `settings+0xFBC` 位语义实测 |
| [collab-25-addresses.md](collab-25-addresses.md) | 地址表 25 条交叉验证格式 |
| [collab-requests.md](collab-requests.md) | 资料互换请求清单 |
| [analysis-collab-crosscheck-2026-12-08.md](analysis-collab-crosscheck-2026-12-08.md) | 另一路线回信交叉验证 |

## 外部项目 / 状态快照

| 文档 | 内容 |
|---|---|
| [analysis-github-recon.md](analysis-github-recon.md) | GitHub GX9/Lumix 首次侦察 |
| [analysis-github-recon-2.md](analysis-github-recon-2.md) | GitHub GX9/Lumix 复查 |
| [analysis-luminol-s5-lut.md](analysis-luminol-s5-lut.md) | Luminol（S5）实时 LUT 可借鉴点 |
| [analysis-muyky-gx9-film-test-2026-12-09.md](analysis-muyky-gx9-film-test-2026-12-09.md) | Muyky 纯 RAM 3D LUT 对照 |
| [analysis-project-status-2026-12-10.md](analysis-project-status-2026-12-10.md) | 项目状态汇总（12-10 凌晨稿，已被 PROGRESS 取代） |
