# 2026-12-15 · navv34c 趟（卡上 breadcrumb `NOVADBG.TXT`）—— `'6'`；entry 全走到 stage6 后重启

卡：`GX9LDR.BIN` = navv34c `a62f35e9732e8e34…`（261,468 B；= navv34b + `dbg_stage()` 卡上
breadcrumb）；`NOVAHOLD.CFG` 189 B（`FLOAT=0`、`FTARGET=1`、`QUIET=1 LUTAPPLY=2 PERSIST=1`）；
LUT 全套 + `NOVALANG.BIN`。

| 文件 | 内容 |
|---|---|
| `NOVADBG.TXT` | 1 B = **`6`**（sha256 `e7f6c011…`） |
| `NOVAHOLD.LOG` | 4,871 B（sha256 `17bda2c0…`；`when=install verdict=QUIET-READY`） |
| `NOVAHOLD.CFG` | 189 B（`FLOAT=0`） |

日志读数（节选）：`gxld=0x0003FD34 … when=install verdict=QUIET-READY why=0 quiet=1 keyhook=0
luton=1 lutsel=5 lutn=12 lutld=0 apst=0 apprep=0 apcalls=3 apbl=3
apsig=0xBFEE0572/0x75EFD212 apwrite=3 kh_n=5 fl=0 fp=0 cnry*` 全零。

## 判读

- **`NOVADBG.TXT = '6'`** → entry 走完了 stage 1→6：init_mem、cfg_load、float/FDL 预读（FLOAT=0
  跳过）、LUT load/install、keyhook install、quiet 分支 `log_entry()` 之后的 stage6 —— 随后重启。
- 上一趟（同 `FLOAT=0`、navv34b）`NOVAHOLD.LOG` 是 0 字节，这趟（navv34c、仍 `FLOAT=0`）日志
  4871 B 完整写出并到 stage6：**死点是时序竞态**（上一趟撞在写 LOG 中途，这趟撞在后面）。
- 排除：`FLOAT` 浮窗预读（FLOAT=0 也一样走到 6 后重启）；先前“无 LUT 趟正常”（无 LUT 不触发）。
- O19 的形态确定：**entry 完整返回前后（quiet 分支）被异步重启**。

## 下一步：navv35（`8b251539…`，261,468 B，已写卡，CFG 回 `FLOAT=1`）

未测二分③的变体：body VMA 从 `0x04770000` 移到 **`0x04759000`**（窗 `0x04758000..0x047F0000`，
608 KiB；`0x04758000..0x04759000` 留给 DIAG 记录/桩 `0x04758040..0x047580F8`）。改动：
`nova_payload_gx9.ld`、`check_navv4.py` 的 `VMA_BASE`、`test_navv4_reloc.py` 的 FW hook 拆分符号化。
`FAST=1` 构建 EXIT=0、门禁 0 failed。

飞行：安全弹出 → 插卡 → 开机不按键观察 30 s →（若菜单可出，长按 AF/AE ≥ 600 ms）→ 关机 → 插回。

| 结果 | 判读 |
|---|---|
| **不再重启** | 地址段假设成立（原 `0x04770000` 区被固件用/冲突）→ 记 O19 修复方向 |
| **仍重启**（日志 `when=install verdict=QUIET-READY`/或 0 字节） | 排除该地址段；下一步还原压缩项（S5L 流式 / `BAND_H` 48） |
