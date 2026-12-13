# out · 分析产物索引

> 本目录只放**现行/仍有用**的分析。历史过程记录已归档到
> [`../archive/analysis/`](../archive/analysis/README.md)。
> 当前状态见 [`../README.md`](../README.md) 与 [`../PROGRESS.md`](../PROGRESS.md)。
> 大体积产物（`fw15/`、`packages/`、`card-*/`、`mem/*.bin`）不入库。

## 现行（当前开发相关）

| 文档 | 内容 |
|---|---|
| [analysis-nova-menu-roadmap-2026-12-10.md](analysis-nova-menu-roadmap-2026-12-10.md) | NOVA 菜单推进路线（三方核查） |
| [analysis-nova-trigger-after-novax9-2026-12-11.md](analysis-nova-trigger-after-novax9-2026-12-11.md) | 触发变化排查（`0x8407D030` 落点、152 B stub） |
| [analysis-nova-menu-cjk-2026-12-11.md](analysis-nova-menu-cjk-2026-12-11.md) | 中文缺笔根因（VF 字重）+ w300 修复 |
| [analysis-task-model-2026-12-11.md](analysis-task-model-2026-12-11.md) | card-only task 模型实验（事件源未解） |
| [analysis-route-review-2026-12-09.md](analysis-route-review-2026-12-09.md) | LUT 路线复查 |

## 能力与地址

| 文档 | 内容 |
|---|---|
| [analysis-lut-section.md](analysis-lut-section.md) | LUT section 字段布局逐项实测 |
| [analysis-lut-cbcr-swap-2026-12-09.md](analysis-lut-cbcr-swap-2026-12-09.md) | LUT 变蓝根因（Cb/Cr 轴） |
| [lut-static-report-2026-12-10.md](lut-static-report-2026-12-10.md) | LUT 静态收口（flags/轴序/多表/调用点钩） |
| [lut3d-hook-report-2026-12-10.md](lut3d-hook-report-2026-12-10.md) | LUT3D_HOOK 静态分支报告 |
| [analysis-menu-lut-success-2026-12-09.md](analysis-menu-lut-success-2026-12-09.md) | 菜单恢复 + LUT 页闭环 |
| [analysis-guard-0x16-2026-12-09.md](analysis-guard-0x16-2026-12-09.md) | `why=0x16` 守卫诊断 |
| [analysis-smp-fix-2026-12-09.md](analysis-smp-fix-2026-12-09.md) | SMP 跨核 I-cache 修复 |
| [analysis-ldrhook-p0.md](analysis-ldrhook-p0.md) | 卡加载点 `0x8407D030` 离线包与审计 |
| [analysis-ecdsa-sigzero-2026-12-08.md](analysis-ecdsa-sigzero-2026-12-08.md) | ECDSA 全零签名复核（签名/公钥机制） |
| [analysis-native-menu-upstream-2026-12-09.md](analysis-native-menu-upstream-2026-12-09.md) | 上游 natmenu：值写相机的正解 |
| [analysis-gx9-ui-task-p_ui_call-2026-12-09.md](analysis-gx9-ui-task-p_ui_call-2026-12-09.md) | UI 任务 `0x03F6D5B4` 与 `p_ui_call` |
| [analysis-navv10-integration-2026-12-09.md](analysis-navv10-integration-2026-12-09.md) | navv10 整合与 navv11 移植 |
| [analysis-boot-recovery.md](analysis-boot-recovery.md) | 启动链、变砖风险、恢复入口 |

## 外部调研

| 文档 | 内容 |
|---|---|
| [gx9_menu_pages.json](gx9_menu_pages.json) | **菜单地图**：11 页 / 48 行 / 32 个值表（`nav_pages_v4.c` 的结构快照，纯数据） |
| [analysis-white-screen-osd-leftover-2026-12-13.md](analysis-white-screen-osd-leftover-2026-12-13.md) | **菜单内重启白屏：OSD 钩子残留 + 新开机守卫**（**已闭环**）：`apst=-1` 指纹、`OSDOFF=0` 单变量对照、白屏时照片正常、下一次开机第一次交换走上一趟的释放分支；修复 `f741f9e0`（`0017`），八趟不白屏，flight 18 捕到守卫触发（`stale=1 prevopen=1 left=0`） |
| [../docs/analysis/S5L-17x17x17-2026-12-13.md](../docs/analysis/S5L-17x17x17-2026-12-13.md) | **S5L 17³ 切表（`0027`，真机已确认）**：切换卡顿根因、GX9-delta 烘焙、`LUT00..03.S5L` 载荷；本目录 `s5l-card-20261213/` 是本地 LUT 包（不入库） |
| [analysis-blank-screen-convergence-2026-12-12.md](analysis-blank-screen-convergence-2026-12-12.md) | **白屏边界收敛**：四次日志横向对比，排除 9 个方向。**其中"OSD 位已排除"已被 12-13 报告更正**（只看了 final 日志时刻的使能位） |
| [analysis-nova-port-interfaces-2026-12-12.md](analysis-nova-port-interfaces-2026-12-12.md) | **NOVA 菜单移植接口盘点**：分层表、`nav_camset` 三个 setter、`eep_ow_a` 基址、Video 页只显示不写相机、两处数据修正 |
| [analysis-restart-blank-rootcause-2026-12-12.md](analysis-restart-blank-rootcause-2026-12-12.md) | **菜单内重启白屏/花屏的静态根因**（历史）：`rec_load` 的 TOCTOU、`PL0` bit28 别名、`dAB=0` 陷阱。**方案 A 已由作者作废**，结论以 12-13 报告为准 |
| [analysis-quality-slot-system-2026-12-12.md](analysis-quality-slot-system-2026-12-12.md) | **档位资格位体系逆向**：判定函数 `0x53DCBFC`、表 `0x08A97368`、222 处调用与全部 slot 编号、`mp4hevc` 死模板 |
| [repro-extract-quality-slots-2026-12-12.md](repro-extract-quality-slots-2026-12-12.md) | 资格位映射的复现说明（方法/地址/边界） |
| [analysis-sibling-models-2026-12-12.md](analysis-sibling-models-2026-12-12.md) | **姊妹机型横向对比（G85·GX85·GX9）**：G80/GX80 明文字节级证据、档位集合同源关系、`postboot2` HEVC 对照、G85 10bit 前提核实 |
| [analysis-novax9-2026-12-10.md](analysis-novax9-2026-12-10.md) | novax9 v0.1.0 调研（§14 25% 中断先例） |
| [analysis-novax9-rollback-2026-12-10.md](analysis-novax9-rollback-2026-12-10.md) | novax9 回滚与状态 |
| [analysis-novax9-menu-mount-2026-12-11.md](analysis-novax9-menu-mount-2026-12-11.md) | novax9 菜单挂载逆向 |
| [analysis-10bit-gx9-2026-12-10.md](analysis-10bit-gx9-2026-12-10.md) | 内录 10bit 现状 |
| [analysis-upstream-nova-nonlut-2026-12-10.md](analysis-upstream-nova-nonlut-2026-12-10.md) | 上游非 LUT 功能移植调研 |

## 事故（已关闭）

| 文档 | 内容 |
|---|---|
| [analysis-ui-focus-osdoff-swallow-2026-12-11.md](analysis-ui-focus-osdoff-swallow-2026-12-11.md) | **UI 焦点 / OSDOFF / 吞键副作用**：真机结果、花屏新问题、待办 |
| [analysis-keycode-filter-2026-12-11.md](analysis-keycode-filter-2026-12-11.md) | **按码过滤静态分析**：写码点 `0x041B4F6C` 已定位、record 4 组结构、ADC 梯解码器、电源/快门不走 record |
| [analysis-upstream-reuse-2026-12-11.md](analysis-upstream-reuse-2026-12-11.md) | **上游 navv19 可复用性评估**：mute_key2 框架可用但清除位置有误、pix_guard 是花屏正解、idgate 收养、写日志单出口 |
| [analysis-lut-playback-guard-2026-12-11.md](analysis-lut-playback-guard-2026-12-11.md) | **LUT 回放门控**：A/B 诊断（固定图像路径）、LR 分流修法、上机 `apfix=92` 验证 |
| [analysis-hookmsg-2026-12-11.md](analysis-hookmsg-2026-12-11.md) | hookmsg 包构造与失败分析（历史；复盘见 [`../docs/rescue/POSTMORTEM-2026-12-11.md`](../docs/rescue/POSTMORTEM-2026-12-11.md)） |

## 卡包（本地，不入库）

当前基线与常用卡包：

> **最新卡（2026-12-13 晚，`00a8b62f…`，`0028`）不在此目录**：回滚备份在
> `<项目区>/_backups/_card_pre_cold2_20261213/`（旧卡 `1c3d2bc6…` + 4 个 S5L + 旧 `NOVAUI.LUT`）。
> 下表的 `out/card-*` 是 12-11/12-12 的历史实验卡包。

| 目录 | 内容 |
|---|---|
| `card-ui-focus-swallow0-2026-12-11/` | **当前 SD 实况**：`5c0492ab…` + `adbf9eac…` 中文，`SWALLOW=0 OSDOFF=1`；带 18:36 真机日志 |
| `card-n12-lut-cjk-2026-12-11/` | 稳定基线：`88bac8f7…` + w300 中文 + GR-HI |
| `card-ui-focus-osdoff-2026-12-11/` | UI 焦点中间版：`57c73978…` + `SWALLOW=3` |
| `card-n12-lut-2026-12-10/` | N12 + LUT（旧语言包） |
| `card-1cda2a30-baseline-2026-12-11/` | 1cda2a30 基线卡 |
| `card-task-model-2026-12-11/` | task 模型测试卡 |
| `card-safety-gates-2026-12-10/` | 安全闸门卡 |

其余 `out/card-*` 是逐次实验的卡包备份（`ls out/card-*`）。每个目录内的 `README.md` 说明用途与判据。
