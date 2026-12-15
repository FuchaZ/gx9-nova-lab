# 2026-12-15 · navv34b DIAG 趟（`1d7b2e50…`）—— 仍重启；`cnry*` 全零（拔电池清 RAM）

卡：`GX9LDR.BIN` = navv34b `1d7b2e50862b8a8d…`（261,420 B）；`NOVAHOLD.CFG` 189 B；
LUT 全套 + `NOVALANG.BIN`。

| 文件 | 内容 |
|---|---|
| `NOVAHOLD.LOG` | 4,871 B，sha256 `346b2c89f6e157c3…`（≠ 上一份 `22ff4f5a…` → 新趟） |
| `NOVAHOLD.CFG` | 189 B |

日志读数（节选）：`gxld=0x0003FD04 when=install verdict=QUIET-READY why=0 quiet=1 keyhook=0
luton=1 lutsel=5 lutn=12 lutld=0 apst=0 apprep=0 apcalls=2 apwrite=2 apbl=2
apsig=0x8427C1F7/0x721FDE16 kh_n=4 fl=1 fp=0 fframes=0 cnry=0 cnryc=0 cnryg=0 cnryst=0
cnryb0=0x00000000 cnryu0=0x00000000`。

## 判读

- 日志确由 navv34b 写出（`apsig` 尾 `0x7217DE56→0x721FDE16`、`kh_n 3→4`）。
- 又是 `when=install verdict=QUIET-READY`：entry 再次走到 quiet 分支 `log_entry()`（keyhook 安装后、
  `return V_QUIET` 前）→ **O19 仍复现**。
- **`cnry*` 全零 = dead record**：`canary_prev()` 在 `0x047580C0 != "CNRY"` 时全部返回 0
  （`canary.c:189` "dead record: after a battery pull"）。不是走到 stage 0，而是上一趟旧序趟留在
  `0x047580C0..` 的记录（stage 5、F0=3、F4=2）读不到了 —— 上一轮测试流程要求**拔电池 ≥ 10 s**，
  RAM 掉电，整条记录被清。**跨拔电池不保留**（文档原话即如此）。
- 本趟 navv34b 自己已写：`stage=6`（`log_entry()` 后、`return V_QUIET` 前）、心跳 `F0`/`F4`
  （entry 返回后由 key scan / apply probe 调用累计）→ 留在相机 RAM。**下一趟若不拔电池**
  （软关机/重新开机）会被 `canary_prev()` 读到。

## 下一趟（不改卡、不改镜像；先别拔电池）

1. 弹出 F:，卡插回相机；
2. 开机，不按键，观察 30 s（会重启，别管）；
3. 用相机**电源开关**软关机（**不要拔电池**），等 ~3 s；
4. 拔卡，插回电脑读 `NOVAHOLD.LOG`。

| `cnryc` | 含义 |
|---|---|
| **6** | 上一趟 navv34b 写到了 `return V_QUIET` 前（预期）；RAM 跨软关机保留 → `cnryg`/`cnryst` 有效 |
| 1–5 | 上一趟中途挂（与日志矛盾则说明写日志后、写 6 前出问题） |
| **0** | 记录又被清 → RAM 不跨异常重启/软关机保留，改用卡上 breadcrumb |

`cnryg` = 上一趟 entry 返回后到重启前 `keyhook_wrap` 被调用次数；`cnryst` = apply probe 调用次数
（两者都从 entry 的清零起累加）。
