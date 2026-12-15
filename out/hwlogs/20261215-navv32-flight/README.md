# 2026-12-15 · navv32 自搬运首趟（无 LUT 文件）—— 真机通过

卡：`GX9LDR.BIN` = navv32 `3f31938dbdf2…`（261,372 B，body VMA `0x04770000`）；`NOVAHOLD.CFG`
189 B（`QUIET=1 … LUTAPPLY=2 LUTKEEP=1 FLOAT=1`）；`NOVALANG.BIN` 67,536 B。
卡上**没有** `NOVALUTS.BIN` / `LUT0x.S5L` / `NOVAUI.LUT` / `NOVAUI.CFG`（见 `out/card-reloc-20261215/`）。

| 文件 | 内容 |
|---|---|
| `NOVAHOLD.LOG` | 4,914 B，`when=final verdict=HOOKED-THEN-RELEASED …` |
| `NOVAHOLD.CFG` | 189 B |

日志读数（节选）：`when=final verdict=HOOKED-THEN-RELEASED why=0 fail=0 frames=29 suppressed=0
passed=29 fframes=28 fpx=3332896 fsel=0 lutn=0 lutsel=0 lutld=1 apst=0 apprep=-5 apcalls=389
apwrite=0 kh_n=1064 keyhook=0 quiet=1`。

## 判读

- **自搬运可用**：entry 在 VMA `0x04770000` 跑完并写入完整日志；长按 AF/AE 唤出浮窗
  （`fframes=28`）；`keyhook` 回调（VMA 代码）被调 `kh_n=1064`；apply 钩子被调用 389 次
  （`apprep=-5`，无表 → 不写）。
- 操作者口径：“全部符合预期”。
- 注意：这趟**没有** LUT 文件（`lutn=0 lutsel=0`），`nav_lut_table` / `nav_s5l_title` 的深读取
  路径未被走到。加上 LUT 文件后开机重启 —— 见 `../20261215-lut-reboot/`。
