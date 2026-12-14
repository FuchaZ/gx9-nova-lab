# 2026-12-14 · Wi-Fi 连接复位：三趟现场

同一台 GX9（1.54）。每趟都是：插卡 → 冷启动 → 不拔电热重启一次 → 手机点 Wi-Fi 连接。

| 文件 | 来自哪趟 | 内容 |
|---|---|---|
| `../../hwlogs/20261214-pre-navv26/NOVAHOLD.LOG.old` | 第 1 趟（navv25 `09e691bd…`） | 19 B `NOVA-GX9 when=boot` |
| `../../hwlogs/20261214-pre-navv26/GX9BOOT.RUN.old` | 第 1 趟 | `boot=8 fail=0 stage=2(READY) seq=16` |
| `../../hwlogs/20261214-pre-navv26/NOVAHOLD.CFG.old` | 第 1 趟 | `QUIET=1 LUTAPPLY=2 LUTKEEP=1 FLOAT=1 …` |
| `../../hwlogs/20261214-navv26/NOVAHOLD.LOG.v26` | 第 2 趟（navv26 `a0e62b7a…`） | 19 B `NOVA-GX9 when=boot` |
| `../../hwlogs/20261214-navv26/GX9BOOT.RUN.v26` | 第 2 趟 | 同上 |
| `NOVAHOLD.LOG.v27-lutoff` | 第 3 趟（navv27 `af0ec40b…`） | 22 B **`NOVA-GX9 when=boot-lo`** |
| `NOVAHOLD.CFG.v27-lutoff` | 第 3 趟 | `LUTAPPLY=0 LUT=0 LUTKEEP=0`，其余同第 1 趟 |
| `GX9BOOT.RUN.v27-lutoff` | 第 3 趟 | 同上 |

## 判读

- `when=boot-lo` = `entry()` 收到了 `r0 == 0x03E9F100` 并写下了 boot breadcrumb。
- 没有 `when=repeat` = 闸门没有判定“同 boot 第二次 entry”。
- 没有 `when=boot-lut` = 崩点在 boot breadcrumb 之后、LUT 安装块之前（5 处卡 I/O 所在区间）。
- `GX9BOOT.RUN` 不变 = QUIET 路径不 `fuse_arm()`，属正常，**不是**“载荷未加载”的证据。

完整分析见 `docs/analysis/navv26-同boot-entry闸门-2026-12-14.md`。
