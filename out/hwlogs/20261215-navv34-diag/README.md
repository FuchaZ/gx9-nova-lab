# 2026-12-15 · navv34 DIAG 尾记录/心跳趟（旧序构建 `c582e594…`）—— 仍重启；已重建 navv34b

卡：`GX9LDR.BIN` = navv34 DIAG 旧序构建 `c582e5948d185cde…`（261,420 B；= 当时的
`out/GX9LDR_NAVV4.BIN`）；`NOVAHOLD.CFG` 189 B（`QUIET=1 … LUTAPPLY=2 LUTKEEP=1 FLOAT=1`）；
LUT 全套（`NOVALUTS.BIN` / `LUT00..03.S5L` / `NOVAUI.LUT` / `NOVAUI.CFG`）+ `NOVALANG.BIN`。

| 文件 | 内容 |
|---|---|
| `NOVAHOLD.LOG` | 4,871 B，`when=install verdict=QUIET-READY` |
| `NOVAHOLD.CFG` | 189 B |

日志读数（节选）：`gxld=0x0003FD04 seal=0 when=install verdict=QUIET-READY why=0 quiet=1 keyhook=0
luton=1 lutsel=5 lutn=12 lutld=0 apst=0 apprep=0 apcalls=2 apwrite=2 apbl=2 apbw=0 kh_n=3
fl=1 fp=0 ftgt=1 fglass=148 fframes=0 cnry=0 cnryc=1 cnryg=0 cnryst=0 cnryb0=0xFFFFFFFF
cnryu0=0xFFFFFFFF`。

与 `../20261215-lut-reboot/NOVAHOLD.LOG.navv33` 字段级对照仅 6 项不同：`gxld`
（0x3FCD4→0x3FD04）、`apsig`、`kh_n`（4→3）、`cnryc`（0→1）、`cnryb0`/`cnryu0`（0→FFFFFFFF）
→ 这份日志确由 navv34 DIAG 镜像写出。

## 判读

- **`cnryc=1` 是污染假读数**，不是"上一趟死在 stage1"：第一版 navv34 把清零/写 `stage=1`
  （`0x047580C0..`）放在 `canary_prev()` **之前**，`canary_prev()` 读到的是本趟自己刚写的
  `stage=1`，上一趟的真实记录被覆盖（`cnryb0/cnryu0=0xFFFFFFFF` 同证：那些字没人写过）。
- 本趟 entry 走到了 quiet 分支末尾：日志来自 `log_entry()`（`keyhook` 安装后、`return V_QUIET`
  前），说明 stage 1→5 都已执行（`lutn=12 lutsel=5 apcalls=2 apwrite=2` 亦吻合）。
- 旧序构建随后把 stage 继续写到 **5**（`0x047580C4=5`），并把心跳写到 `0x047580F0=3`
  （`kh_n=3`）、`0x047580F4=2`（`apcalls=2`）；**下一次开机的 `canary_prev()` 将读到这三个数**。
- 结论：**O19 仍复现**（entry 完成 quiet 分支、写日志后重启）；重启点在 `entry` 返回到固件之后。

## 已修并重建（navv34b `1d7b2e50…`，261,420 B）

- `navanav.c`：记录写入（magic / `stage=1` / 清 `F0`、`F4`）挪到 `canary_prev()` 之后；
  quiet 分支 `log_entry()` 之后补 `stage=6`（`return V_QUIET` 前）。
- 重新生成 `v4-edits.patch`（hunk 数 44/18/4/8/3 不变）；`FAST=1` 构建 **EXIT=0**、全门禁 0 failed。
- 已写卡：`F:\GX9LDR.BIN` = `1d7b2e50862b8a8d…`；卡包存档
  `out/card-navv34-diag-20261215/`。

## 下一趟（同卡 navv34b，不改文件）

安全弹出 → 拔卡 → 拔电池 ≥ 10 s → 开机不按键观察 30 s → 关机 → 插回电脑读日志：

| 字段 | 预期 | 含义 |
|---|---|---|
| `cnryc` | **5** | 旧序趟最终 stage（keyhook 安装后）；若 <5 则旧序趟死在更早 |
| `cnryg` | **3** | 旧序趟 `keyhook_wrap` 次数（=日志 `kh_n=3`，验证尾部心跳可写） |
| `cnryst` | **2** | 旧序趟 apply probe 次数（=日志 `apcalls=2`） |

再之后一趟（同卡再开机）`cnryc` 才会读到 navv34b 自己（应为 **6**，quiet 返回前）；
`cnryg/cnryst` 为 navv34b 趟内/返回后累计值 —— 用于判断 entry 返回后哪个钩子仍在跑。
