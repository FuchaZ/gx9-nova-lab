# 2026-12-15 · navv34b DIAG 第二趟（不拔电池 / 软关机）—— 仍重启；`cnry*` 仍全零

卡：`GX9LDR.BIN` = navv34b `1d7b2e50862b8a8d…`（261,420 B，未改动）；`NOVAHOLD.CFG` 189 B
（`QUIET=1 … FLOAT=1 …`，本趟前与上一份相同）；LUT 全套 + `NOVALANG.BIN`。

| 文件 | 内容 |
|---|---|
| `NOVAHOLD.LOG` | 4,871 B，sha256 `3239587fafd54afa…`（新一份，由 navv34b 写出） |
| `NOVAHOLD.CFG` | 189 B（本趟用，`FLOAT=1`） |

日志读数（节选）：`gxld=0x0003FD04 when=install verdict=QUIET-READY why=0 quiet=1 keyhook=0
luton=1 lutsel=5 lutn=12 lutld=0 apst=0 apprep=0 apcalls=4 apwrite=4 apbl=4
apsig=0x0039DE4B/0x5949B591 apu0=4 fl=1 fp=0 fframes=0 kh_n=4 cnry=0 cnryc=0 cnryg=0 cnryst=0
cnryb0=0x00000000 cnryu0=0x00000000`。

## 判读

- 新趟日志 + navv34b 哈希 → 这次确实是同一镜像的又一趟。entry 再次走到 quiet 分支
  `log_entry()`（`apcalls=4 apwrite=4 apbl=4` 较上趟 2 变），**仍重启 → O19 复现**。
- **`cnry*` 仍全零 = dead record**（`canary_prev()` 在 `0x047580C0 != "CNRY"` 时全零）。这次
  流程**没有拔电池**（软关机重开），仍读不到上一趟 navv34b 写的 `stage=6` / 心跳 → **尾部 RAM
  记录不跨这次重启/软关机循环保留**。RAM 记录方案作废，不再靠它跨趟读数。
- 本趟 entry 内 apply probe 调用数 4（上趟 2）、`apbl=4 apu0=4`，LUT 全套仍载入（`lutn=12 lutsel=5`）。

## 下一趟：O19 二分 ① —— 只改卡上 CFG（不改镜像）

本趟归档后已将 `NOVAHOLD.CFG` 的 `FLOAT=1` 改为 **`FLOAT=0`**（189 B，同长替换；`FTARGET=1`
保留，无影响）：
跳过 `nav_float_enter()` 的 8 次 `nav_lut_table` 预读，其余（LUT 载入、apply 钩子、keyhook、quiet）不变。

飞行：安全弹出 → 插卡 → 开机不按键观察 30 s → 关机 → 插回电脑读日志。

| 结果 | 判读 |
|---|---|
| **不重启**（出现 `when=final … frames=` 或正常可用） | 嫌疑在浮窗预读路径（`nav_lut_table → lut_read_record → p_fopen/p_fseek`） |
| **仍重启**（`when=install verdict=QUIET-READY`） | 排除浮窗预读；下一步二分 ②（还原压缩项）或 ③（换 VMA 段） |
