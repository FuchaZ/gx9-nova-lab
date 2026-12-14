# 2026-12-14 21:09 · navv28b 首趟上机（冷启动唤起 ✅ / LUT 关着 / Wi-Fi 仍复位）

同一台 GX9（1.54）。卡上 `GX9LDR.BIN` = navv28b `3f280ed2…`（258,996 B），
`NOVAHOLD.CFG` 当时还是 navv27 诊断轮的 **LUT 关闭**版（195 B，`LUTAPPLY=0 LUT=0 LUTKEEP=0`）。

| 文件 | 内容 |
|---|---|
| `NOVAHOLD.LOG` | 4,564 B，`when=final verdict=HOOKED-THEN-RELEASED`（最后一次成功会话的完整日志） |
| `NOVAHOLD.CFG` | 195 B —— 上机当时的 CFG（**修改前**，LUTAPPLY=0 LUT=0 LUTKEEP=0） |
| `GX9BOOT.RUN` | 64 B，`GX9F boot=8 fail=0 stage=2`（未变） |

## 日志读数（关键字段）

```
when=final verdict=HOOKED-THEN-RELEASED  bprev=0 btries=2  fuse=1 boot=9 stage=2  refuse=-
quiet=1 keyhook=0 kh_n=499 kh0=0 ... reopen=1 reopenf=0 rwd=0  stale=0 prevopen=0 left=0
frames=57 suppressed=0 passed=57 composed=0 held_ms=3274  site=0x0480A442 stub=48 cleaned=0
luton=0 lutsel=0 lutn=12 lutapply=0 lutstr=10  apcalls=0 apwrite=0
fl=1 ftgt=1 fglass=148 fframes=56 fpx=6665792 fcost=51 fsel=0
```

## 判读

- **冷启动唤起 ✅**：`quiet=1 reopen=1 reopenf=0 fframes=56` —— 常驻静默载荷的唤回通了（O16 的
  “tick 残留被 guard 取消”这条被 navv28b 修掉；本轮就是冷启动直接长按唤起的）。
- **LUT 不生效 = CFG 关闭**：`luton=0 lutapply=0 lutkeep=0 apcalls=0 apwrite=0 lutsel=0`。
  这是 12-14 15:29 navv27 Wi-Fi 诊断轮把 `LUTAPPLY / LUT / LUTKEEP` 全改成 0 留下的
  （`out/hwlogs/20261214-wifi-reset/NOVAHOLD.CFG.v27-lutoff` 同一份），不是回归。
  → 已把卡上 CFG 改回 `LUTAPPLY=2 LUTKEEP=1`（189 B / sha256 `13d53397…`）；其余行未动。
- **Wi-Fi 连接仍复位，但日志没有被改写**（仍是 4,564 B 的 `when=final`，没有 `when=boot-lo`，
  也没有 `when=badseal`）→ 热重启后 / Wi-Fi 前的 entry 都被 navv28 的 repeat 闸门挡下
  （repeat 不写卡），**崩点不在 entry 主体**。剩余嫌疑：
  1. loader 自身（`0x8407D030` → `fs_read` 1 MiB → `entry`，每次 media 写卡事件都会走）；
  2. navv28 gate 的 repeat 路径里那一次 CFG 读（`cfg_probe_stamp()` → `p_file_read` 195 B）；
  3. 常驻 keyhook（`PERSIST=1`）/ Wi-Fi 栈本身（与载荷无关）。
- **下一步判据**（本轮已把 CFG 改成 `LUTAPPLY=2 LUTKEEP=1`）：
  - CFG 变了 → 下次 entry 会走**完整 entry**，日志里 `bprev=` = 上一趟 `user[1]`（含 Wi-Fi 时的
    repeat 次数）：`bprev≥2` → 上一趟 Wi-Fi 时 gate 确实被 repeat 命中过（entry 被拦下后仍重启）；
    `bprev==1` → 上一趟根本没有 entry 被调用（Wi-Fi 时没有 media 事件/loader 没被调）。
  - 脱载荷对照：`GX9LDR.BIN` 改名（如 `GX9LDR.OFF`）+ **拔电池 ≥10 s** 清 RAM → 冷启动 → 连 Wi-Fi。
    仍重启 → 与载荷无关（Wi-Fi 栈/相机自身）；不重启 → 载荷常驻部分（keyhook / gate 的 CFG 读 /
    loader）仍是元凶。改回文件名即恢复。
