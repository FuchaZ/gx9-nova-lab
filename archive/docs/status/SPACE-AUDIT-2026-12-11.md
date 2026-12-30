# 工作区空间审计（2026-12-11）

> **P0 + P1 已执行（17:0x），实际释放约 0.5 GB；P2 / P3 未执行。**
> 执行明细见 §8。
> 工作区：`<repo>`
> 统计口径：磁盘占用（`du -sh`），包含 `.gitignore` 排除的本地大文件。

---

## 0. 总览

| 项 | 值 |
|---|---|
| 工作区总占用 | **约 5.1 GB** |
| 其中 `out/` | **4.8 GB（94%）** |
| 入库的源码/文档 | 约 15 MB（`.git` 仅 7 MB） |
| 可释放（保守估计） | **约 3.9–4.1 GB** |
| 清理后预期（全做） | 约 1.1 GB |
| **当前实际（P0+P1 后）** | **4.6 GB**（释放约 0.5 GB） |

**结论**：空间几乎全部由**固件包副本**占用（每个 97.8 MB），与文档无关。
大文件全部在 `.gitignore` 里，删除不影响仓库完整性。

---

## 1. 占用分布

### 1.1 一级目录

| 目录 | 占用 | 说明 |
|---|---|---|
| `out/` | 4.8 GB | 固件包、卡包备份、解包、RAM dump、真机日志 |
| `firmware/` | 194 MB | 官方包 `.bin`（97.8 MB）+ `.zip`（95.6 MB） |
| `tmp/` | 58 MB | 本地侦察克隆（gitignore） |
| `p2/` | 9.6 MB | 12-09 触摸/按键中间产物 |
| `.git` | 7.0 MB | 仓库历史（大文件未入库） |
| `tools/` | 5.7 MB | 造包/验签/反汇编工具 |
| `archive/` | 1.2 MB | 历史文档 |
| 其他 | < 1 MB | docs / patches / usb / port |

### 1.2 `out/` 细分

| 子目录 | 占用 | 性质 |
|---|---|---|
| `packages/` | **3.7 GB** | 38 个固件包（31 个一级 + 7 个 novax9 重打包） |
| `card-root-backup-2026-12-10/` | 492 MB | 卡根快照；其中 `_3key_test` 294 MB、`novax9-pre` 197 MB |
| `card-novax9-rollback/` | 196 MB | novax9 回滚包 ×2 |
| `card-vault-20261211/` | 100 MB | 卡备份 |
| `card-novax9-2026-12-10/` | 99 MB | novax9 测试包 |
| `card-flash-minimal/` | 98 MB | 12-18 原包 |
| `fw15/` | 98 MB | 官方包解包（35 组件） |
| `mem/` | 52 MB | RAM dump（证据） |
| `hwlogs/` | 27 MB | 真机日志/截图（证据） |
| `eep_dump/` | 3.5 MB | EEPROM dump（证据） |
| 其余 `card-*` | 约 5 MB | 卡载荷与 README（小文件，建议保留） |

---

## 2. 分级清单

### A · 必须保留（非它不可）— 约 590 MB

| 文件 | 大小 | 理由 |
|---|---|---|
| `firmware/GX9__V15.bin` | 97.8 MB | **官方 1.5 源包**，所有造包的前提 |
| `out/packages/GX9_minimal_v154_signed.bin` | 97.8 MB | **当前开发基线固件**（`669ca9d4…`） |
| `out/packages/GX9_official_v175_pver.bin` | 97.8 MB | 救回备用（项目签名 + 版本 0x75） |
| `out/packages/GX9_sigzero_official_v175.bin` | 97.8 MB | 方案 C 备用（全零签名） |
| `out/packages/GX9_restore_v174_signed.bin` | 97.8 MB | 回滚包 |
| `out/packages/GX9_hookmsg_v154_signed.bin` | 97.8 MB | 事故证据（`16da2b30…`） |

> ⚠️ `pver` 与 `sigzero` 两个包的**生成脚本在会话临时目录，已丢失**。
> 二选一：保留这两个包，或补两份脚本入库（推荐补脚本，见 §4）。

### B · 建议保留（里程碑/证据）— 约 293 MB

| 文件 | 理由 |
|---|---|
| `out/packages/GX9_minimal_v52.bin` | 2026-12-08 首次刷入成功（中文菜单里程碑） |
| `out/packages/GX9_auto_stage1_3key.bin` | 三键入口恢复里程碑 |
| `out/packages/GX9_minimal_v153_v171_restore.bin` | 12-10～12-11 的旧基线 |

### C · 可删（可重建）— 约 293 MB

| 文件 | 重建方式 |
|---|---|
| `out/packages/GX9__V15_identical_bump.bin` | `py tools/gx9_build.py identical` |
| `out/packages/GX9__V15_identical_nobump.bin` | 同上 |
| `out/packages/GX9__V15_identical_v153.bin` | 同上 |

### D · 可删（历史实验包，哈希已记录）— 约 1.86 GB

19 个一级包，按用途：

| 类别 | 包 |
|---|---|
| 早期 loader/LUT | `GX9_stage1.bin`、`GX9_auto_stage1.bin`、`GX9_ldrhook.bin`、`GX9_ldrhook_stage1.bin`、`GX9_lut.bin`、`GX9_full.bin`、`GX9_cube.bin` |
| 早期 minimal | `GX9_minimal_v54.bin`、`GX9_minimal_v152_signed.bin`、`GX9_minimal_v153.bin`、`GX9_minimal_v153_auto_card_v170.bin`、`GX9_minimal_v153_auto_card_v172.bin`、`GX9_minimal_v153_v170_restore.bin` |
| 历史实验/未用 | `GX9_rollback_3key.bin`、`GX9_sigzero_v153.bin`、`GX9_official_v175.bin`、`GX9_hookmsg_v154.bin`、`GX9_hookmsg_v173.bin`、`GX9_hookmsg_v175.bin` |

> 这些包的 sha256 与差异区间都已写进 `PROGRESS.md` / 事故记录；
> 需要复现某一次实验时，按记录重造即可（依赖 §5 的私钥与脚本）。

### E · 可删（外部项目重打包）— 约 685 MB

`out/packages/novax9-project-signed/` 7 个文件（3 `.bin` + 4 `.upd`），
是 novax9 0.1.0 的重打包版本。外部项目已判定"不安装"，仅作调研；
调研结论在 `out/analysis-novax9-*.md`，包本身可删。

### F · 可删（卡包备份中的固件副本）— 约 980 MB

| 目录 | 可删部分 | 保留部分 |
|---|---|---|
| `out/card-root-backup-2026-12-10/` | 489 MB（5 个 97.8 MB 包） | 文本/日志 2.9 MB |
| `out/card-novax9-rollback/` | 196 MB（2 个包） | README |
| `out/card-vault-20261211/` | 98 MB | 文本 1.7 MB |
| `out/card-novax9-2026-12-10/` | 99 MB | 文本 0.9 MB |
| `out/card-flash-minimal/` | 98 MB | README |

> 这些目录的价值在"当时的卡根快照"（CFG/日志/README），
> 其中的 `.bin`/`.upd` 都是 A–E 类包的副本。

### G · 可删（重复/可重建/临时）— 约 260 MB

| 项 | 大小 | 说明 |
|---|---|---|
| `firmware/GX9__V15.zip` | 95.6 MB | `.bin` 已在，zip 重复 |
| `out/fw15/` | 98 MB | `tools/fw15_extract.py` 可重建 |
| `tmp/` | 58 MB | 侦察克隆（gitignore） |
| `p2/` | 9.6 MB | 12-09 中间产物 |

### H · 必须保留（唯一证据）— 约 83 MB

| 目录 | 大小 | 内容 |
|---|---|---|
| `out/mem/` | 52 MB | RAM dump（部分区段） |
| `out/hwlogs/` | 27 MB | 真机日志与截图 |
| `out/eep_dump/` | 3.5 MB | EEPROM dump（12-06/12-11） |

---

## 3. 预估释放

| 阶段 | 动作 | 释放 | 风险 |
|---|---|---|---|
| **P0** | 删 G（zip / fw15 / tmp / p2） | **约 260 MB** | 零（可重建/重复） |
| **P1** | 删 C（3 个 identical） | 293 MB | 零（脚本可重建） |
| **P2** | 删 F 中的固件副本，保留文本 | 980 MB | 低（副本） |
| **P3** | 删 D + E（历史实验包 + novax9 重打包） | 2.5 GB | 中（需按记录重造） |
| 合计 | — | **约 4.0 GB** | — |

**只做 P0–P2**：释放约 **1.5 GB**，工作区降到 ~3.6 GB，且不动任何历史实验包。
**全做**：释放约 **4.0 GB**，工作区降到 ~1.1 GB。

---

## 4. 建议补充（避免"删了重建不出来"）

| 项 | 说明 |
|---|---|
| 补 `make_sigzero.py` / `make_pver.py` | 目前只在 `$TMPDIR`，已丢失；补进 `out/incident-2026-12-11/` 或 `tools/` |
| 备份项目私钥 | `.nova-src/installer/project/keys/gx80_custom_p256.json`（92 B）是重造所有项目签名包的前提，**不在库里**，建议单独加密备份 |
| 保留 `firmware/GX9__V15.bin` | 唯一官方源，所有重造的基础 |

---

## 5. P3 之前需要确认的前提

1. **是否还需要复现历史实验**（stage1 / cube / ldrhook / auto / minimal v5x）？
   若不需要，D 类可直接删。
2. **项目私钥是否已备份到工作区之外**？若丢失，所有项目签名包都无法重造。
3. **`out/mem/` 与 `out/hwlogs/` 是否需要长期保留**？它们是唯一证据，建议保留。

---

## 6. 附：兄弟目录（不在本工作区，仅供参考）

`<项目区>\` 总计约 **6.8 GB**：

| 目录 | 占用 | 说明 |
|---|---|---|
| `gx9-nova-lab/` | 5.1 GB | 本工作区 |
| `gx9-nova-menu/` | 359 MB | 载荷源码与构建产物 |
| `_card_backup_2026-12-10/` | — | 照片备份（不要删） |
| `_git_backup_gx9_20261208/` | — | 仓库备份 |
| `_recon/`、`novax9/`、`gx9-main/` | — | 外部项目侦察克隆 |

---

## 7. 本报告未做的事

- 没有删除、移动、重命名任何文件；
- 没有修改 `.gitignore`；
- 没有触碰 `firmware/`、`out/`、`tmp/`、`p2/`；
- 仅执行了 `du` / `find` / `ls` 只读统计。

---

## 8. 执行记录（2026-12-11 17:0x）

**已执行：P0 + P1**，实际释放约 **0.5 GB**（5.1 GB → 4.6 GB）。

| 已删除 | 大小 |
|---|---|
| `firmware/GX9__V15.zip`（`.bin` 已在） | 95.6 MB |
| `out/fw15/`（`tools/fw15_extract.py` 可重建） | 98 MB |
| `tmp/`（外部项目侦察克隆） | 58 MB |
| `p2/` 未跟踪副本（`a/`、`b/`、`copy/`、`b2_probe.py`、`d_c.diff`、`d_h.diff`、`ksw_new.o`） | 9.6 MB |
| `out/packages/GX9__V15_identical_{bump,nobump,v153}.bin`（`gx9_build.py` 可重建） | 293 MB |

**保留**（原本在 `p2/` 但已入库）：`keyswallow-touch-probe.patch`、`verify_touch_sig.py`。

**清理后**：

| 项 | 值 |
|---|---|
| 工作区总占用 | **4.6 GB** |
| `out/` | 4.5 GB（`packages/` 3.4 GB） |
| `firmware/` | 98 MB |
| `p2/` | 24 KB |
| `tmp/` | 已删除 |

**未执行**：P2（卡包备份中的固件副本，约 980 MB）、P3（历史实验包 + novax9 重打包，约 2.5 GB）。
执行前请先确认 §5 的三个前提（是否需要复现历史实验、私钥是否已备份）。
