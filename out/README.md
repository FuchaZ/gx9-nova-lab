# out · 实验产物与真机日志

> 状态：**现行**（2026-12-14）。本目录只放**产物和日志**，不维护分析文档。
> 分析在 [`../docs/analysis/`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive/docs/analysis/)，历史分析归档在
> [`../archive/out/`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/out/README.md)。

## 1. 目录

| 路径 | 内容 | 是否入库 |
|---|---|---|
| `hwlogs/<日期>-<批次>/` | 真机日志：`NOVAHOLD.LOG`、`NOVAHOLD.CFG`、`GX9BOOT.RUN`，每个目录一个 `README.md` | ✅ 文本 |
| `font-w300/` | 中文字体 wght 300 实验产物（截图、语言包、补丁） | ✅ |
| `novaui-opt/` | `NOVAUI.BIN` 精简版 A/B/C/M 产物、MiSans 扩充字清单与 `MANIFEST.txt`（`tools/repack_novaui.py` / `tools/rebuild_novaui_misans.py` 生成） | ✅ |
| `card-*/` | 逐次实验卡包（含回滚备份） | ❌ `.gitignore` |
| `GX9*.BIN` / `GX9LDR*.BIN` | 构建产物（`GX9LDR_NAVV4.BIN` 等） | ❌ 大二进制 |
| `packages/`、`fw15/`、`mem/` | 造包、解密组件、内存 dump | ❌ |

## 2. 真机日志索引

| 目录 | 内容 | 结论 |
|---|---|---|
| `hwlogs/20261215-lut-float-test1/` | LUT 浮窗 v1 首测（整体符合预期，Fn2 退出无效）→ v2 `8448c9ae…` 修 Fn2/DEL/Q.MENU 退出 + SET 自动收起；v2 真机复核 | ✅ 通过（用户：完全符合预期） |
| `hwlogs/20261215-lut-float-cardwrite/` | LUT 浮窗新镜像写卡记录（v1 未飞）：`GX9LDR.BIN` `10230b64…`（112,064 B）；清 `GX9BOOT.RUN`，备份 `_backups/_card_pre_lut-float_20261215/`；附上机清单 | 已首测（见 test1） |
| `hwlogs/20261215-navv35-flight/` | navv35 趟（VMA `0x04759000`）：仍重启；`NOVADBG='4'`、LOG 0 字节 | VMA 移位不修好；仍是时序竞态 → 待决定下一步 |
| `hwlogs/20261215-navv34c-flight/` | navv34c 趟：`NOVADBG.TXT='6'` → entry 走到 stage6 后重启；日志 4871 B | 排除浮窗预读；写卡 navv35（VMA `0x04759000`）待飞 |
| `hwlogs/20261215-float0-flight/` | FLOAT=0 趟（navv34b）：仍重启；`NOVAHOLD.LOG` **0 字节**（写 LOG 截断后挂） | 死点变化 → navv34c `NOVADBG.TXT` breadcrumb 定位 |
| `hwlogs/20261215-navv34b-soft/` | navv34b 第二趟（不拔电池/软关机）：仍重启；`cnry*` 仍全零 → RAM 记录不跨重启保留 | 下一步：CFG `FLOAT=0` 二分① 待飞 |
| `hwlogs/20261215-navv34b-flight/` | navv34b 趟（`1d7b2e50…`）：仍重启；`cnry*` 全零 = 拔电池清 RAM 后 dead record | 下一步：不拔电池再飞，读 stage=6/心跳 |
| `hwlogs/20261215-navv34-diag/` | navv34 DIAG 旧序趟：`when=install verdict=QUIET-READY`，`cnryc=1`（自污染假值） | O19 仍复现；已重建 navv34b `1d7b2e50…` 待飞 |
| `hwlogs/20261214-navv29-flight/` | navv29 首趟：`when=install verdict=QUIET-READY` | **O16 闭环**；O18 仍复现 |
| `hwlogs/20261214-navv28b-flight/` | navv28b 首趟：冷启动唤起 ✅、LUT 关、Wi-Fi 复位 | O18 与 entry/常驻钩子无关 |
| `hwlogs/20261214-navv28b-badseal/` | 冷启动首读丢 trailer（`when=badseal v=1`） | navv29 修复的依据 |
| `hwlogs/20261214-wifi-reset/` | navv25/26/27 三趟 Wi-Fi 复位 | 排除 entry 重入、LUT apply |
| `hwlogs/20261214-navv26/`、`pre-navv26/` | 同 boot entry 闸门与改前对照 | 已归档到 `docs-archive` 分支 `archive/docs/analysis/` 的 navv26 记录 |
| `hwlogs/20261209/`、`20261210/` | 早期 LUT / 菜单 / 闸门飞行 | 历史证据 |

## 3. 每次飞行的记录规则

1. 新建 `hwlogs/<YYYYMMDD>-<批次>/`，把 `NOVAHOLD.LOG`、`NOVAHOLD.CFG`、
   `GX9BOOT.RUN` 原样拷入；
2. 写该目录的 `README.md`：日期、镜像 sha256/大小、CFG 关键行、操作步骤、
   `NOVAHOLD.LOG` 的判读字段、结论（闭环/仍复现/待判）；
3. 重要结论同步到 [`../docs/status.md`](../docs/status.md)、
   [`../docs/open-issues.md`](../docs/open-issues.md) 与 [`../CHANGELOG.md`](../CHANGELOG.md)；
4. 分析推导不要写在这里；写到 `docs/analysis/` 对应文档。

## 4. 大文件与隐私

- 官方固件、解密组件、内存 dump、刷机包、相机原图都不入库（见 `.gitignore`）；
- EEPROM 文本 dump 含设备唯一标识，公开前必须脱敏；
- 卡包只保留本地，仓库里只留 `README.md` 说明。
