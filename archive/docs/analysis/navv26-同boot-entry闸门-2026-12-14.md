# navv26/navv27：Wi-Fi 连接复位（同 boot entry 闸门 + 诊断）— 2026-12-14

> 状态：**已上机，仍复现；排除两项，崩点已缩到 `entry()` 中段。**
> 卡上产物 `out/GX9LDR_NAVV4.BIN` **258,692 B /
> `af0ec40bbca63e610aa50de5a33b0688af60bd92866e04fdcab578cfaddb96e4`**（navv27 诊断版），
> 语言包 `NOVALANG.BIN` **70,832 B / `3edd0a22…`**（`NOVA_CJK_WGHT=450`）。
> 完整构建 EXIT=0：静态 551/0，pages 198/0，navv5 114/0，A3 71/0，FDL 55/0，
> edit 19/0，store 37/0，order 28/0，quiet 19/0，fhook 20/0，novahold 2/2；OSDOFF 因缺
> `out/ramdump/A1-liveview.BIN` SKIP（既有条件）。
>
> 本轮现场文件：`out/hwlogs/20261214-wifi-reset/`、`out/hwlogs/20261214-navv26/`、
> `out/hwlogs/20261214-pre-navv26/`。

## 0. 一句话结论

**Wi-Fi 连接复位不是 `entry()` 重入造成的，也不是 LUT apply 钩子造成的。**
现场日志停在 `when=boot-lo`（22 B），既没有 `when=repeat`，也没有 `when=boot-lut`：
`status` 别名正确、闸门没有误判，但 `entry()` 在 boot breadcrumb 之后、LUT 安装块之前
就崩了。剩余嫌疑集中在**这一段里的 5 处卡 I/O 与 Wi-Fi 的 SD 访问并发**（以及
`FLOAT=1`/`PERSIST=1` 两个仍常驻的入口）。

## 1. 实测时间线（同一台 GX9，1.54）

| # | 卡上 BIN | CFG | 结果 | 现场 |
|---|---|---|---|---|
| 1 | `09e691bd…`（navv25，256,336 B） | `QUIET=1 LUTAPPLY=2 LUTKEEP=1 FLOAT=1` | 崩 | `NOVAHOLD.LOG` 19 B **`when=boot`**；`GX9BOOT.RUN` = `boot=8 fail=0 stage=2 seq=16`（未变） |
| 2 | `a0e62b7a…`（navv26，256,524 B，带闸门） | 同上 | **仍崩**（用户：“连上一瞬间还是会重启”） | 未取到卡上日志（直接换 v27） |
| 3 | `af0ec40b…`（navv27，258,692 B，诊断版） | `LUTAPPLY=0 LUT=0 LUTKEEP=0`，其余同 | **仍崩** | `NOVAHOLD.LOG` 22 B **`when=boot-lo`**；`GX9BOOT.RUN` 未变；`NOVAHOLD.CFG` 已确认是改后版本 |

现场文件（全部入库，不含 BIN）：

```
out/hwlogs/20261214-pre-navv26/NOVAHOLD.LOG.old        19 B  when=boot
out/hwlogs/20261214-pre-navv26/GX9BOOT.RUN.old         64 B  boot=8 fail=0 stage=2 seq=16
out/hwlogs/20261214-navv26/NOVAHOLD.LOG.v26            19 B  when=boot
out/hwlogs/20261214-navv26/GX9BOOT.RUN.v26             64 B  同上
out/hwlogs/20261214-wifi-reset/NOVAHOLD.LOG.v27-lutoff 22 B  when=boot-lo
out/hwlogs/20261214-wifi-reset/NOVAHOLD.CFG.v27-lutoff 195 B LUTAPPLY=0 LUT=0 LUTKEEP=0
out/hwlogs/20261214-wifi-reset/GX9BOOT.RUN.v27-lutoff  64 B  boot=8 fail=0 stage=2 seq=16
```

## 2. 由现场能确定的事（已排除）

| 结论 | 证据 |
|---|---|
| **`status` 别名不是问题** | navv27 breadcrumb 写的是 `when=boot-lo`，即 `r0 == 0x03E9F100`；`bootgate_ls()` 拿到了 `loader_status` |
| **闸门没有误判为 repeat** | 没有 `when=repeat`；若闸门判定同 boot 重复，会写 21 B `when=repeat` 并返回 |
| **崩点不在 LUT 安装块** | 没有 `when=boot-lut`（该行在 LUT 安装之后、`nav_lut_ui_sync` 之前写） |
| **LUT apply 钩子不是根因** | 第 3 趟 `LUTAPPLY=0 LUT=0 LUTKEEP=0` 仍崩；`cfg.lut` 默认本来就是 0 |
| **QUIET 下 `GX9BOOT.RUN` 不变是正常的** | `quiet = cfg.quiet && cfg.persist && cfg.hook && !st.reopening`；QUIET 路径在 `fuse_arm()`/`install()` 之前返回，不 arm、不装 swap hook。**不能**用 `GX9BOOT.RUN` 不变判断“载荷未加载” |
| **载荷确实加载过** | 用户确认；旧日志 `verdict=HOOKED-THEN-RELEASED fl=1 fframes=282`（`out/card-fhook-20261214/LOG-H-float8-1214.txt`） |
| **卡不是满的、文件系统健康** | `SizeRemaining ≈ 119 GB`，`HealthStatus: Healthy`；`nfail=2 nofile=1` 是 `NOVAUI.CFG` 写失败（O17），不是空间问题 |

## 3. 崩点所在的代码区间

`entry()` 里三条 breadcrumb 的顺序（`port/gx9/navv4/navanav.c`）：

```
bootgate_enter()            3725  when=repeat（命中时）
boot breadcrumb             3793  when=boot / boot-lo / boot-hi / boot-other
   ...  ← 崩在这里（有 boot-lo，没有 boot-lut）
boot-lut                    4103  when=boot-lut
boot-key                    4128  when=boot-key
install                     3986/4095  when=install
```

即 `3793 → 4103` 之间。这段里的**卡 I/O** 与**常驻入口**：

| 顺序 | 调用 | 卡 I/O | 备注 |
|---|---|---|---|
| 1 | `cfg_load()` | 读 `A:\NOVAHOLD.CFG`（回退 `HOOKDRAW.CFG`） | 195 B |
| 2 | `gate_eval()` → `fuse_probe()` | 读 `A:\GX9BOOT.RUN`（64 B）+ 写后回读 | `FUSE=1` 默认 |
| 3 | `gate_eval()` → `fuse_card_file_present()` | 读 `A:\GX9SAFE.TXT`（不存在，`fs_open` 失败） | `SAFE=1` 默认 |
| 4 | `nav_store_load_v4()`（失败后 `dly_tsk(20)` 再读一次） | 读 `A:\NOVAUI.CFG` | 旧日志 `nofile=1 nfail=2` |
| 5 | `nav_float_enter()` | 读 `NOVALUTS.BIN` / `LUT00..03.S5L`，预热槽缓存 | `FLOAT=1` 常驻 |
| 6 | `key_setup()` / `keyhook_install()` | 无 | `PERSIST=1`；装常驻按键钩 |

**关键不对称**：这些卡 I/O 在“正常开机、不连 Wi-Fi”时同样执行且不崩。所以要么是
**Wi-Fi 连接时恰好有 entry 在跑**（并发），要么是**第二次 entry 被 tick 重置误判为
新 boot**，要么是 `FLOAT`/`PERSIST` 两个常驻入口与 Wi-Fi 栈冲突。

## 4. 剩余假设（按可能性排序）

### H1：entry 中段的卡 I/O 与 Wi-Fi 的 SD 访问并发
- 支持：崩点恰在 5 处卡 I/O 之间；旧日志已有 `NOVAUI.CFG` 读写异常（`nfail=2 nofile=1`）；
  Wi-Fi 图传/Samba 要挂载并读 SD。
- 反对：无 Wi-Fi 时同样的卡 I/O 不崩，必须是“同时”才成立。
- 判据：卡上 CFG 逐项减少读卡（`FUSE=0`、`SAFE=0`、`FLOAT=0`），或构建 v4 在每处
  I/O 后加 breadcrumb（`when=boot-cfg/boot-gate/boot-store/boot-float`）。

### H2：第二次 entry，但 tick 被 Wi-Fi 重置，闸门误判为“新 boot”
- 支持：没有 `when=repeat`，但日志恰好停在 `boot-lo`，与“第二次 entry 写 boot-lo 后崩、
  覆盖了第一次的 install”一致。
- 反对：`bprev` 还没读到（需要下一次开机第一次 entry 才写出）。
- 判据：下次开机日志里的 `bprev`（≥2 = 上一趟重入）；或 `btries` 的增量。

### H3：`nav_float_enter()` 的读卡/预热（`FLOAT=1` 仍在）
- 支持：`FLOAT=1` 未改，`nav_float_enter()` 在 entry 任务里读 `NOVALUTS.BIN`、
  `LUT00..03.S5L` 预热槽缓存。
- 判据：`FLOAT=0`（同时 `PERSIST=0`，否则没东西可呼出）。

### H4：`keyhook`（`PERSIST=1`）与 Wi-Fi 的按键/事件路径冲突
- 支持：QUIET 下 keyhook 是唯一常驻的固件代码站点之一（`0x041B5C12`）。
- 判据：`PERSIST=0`（失去呼出，仅定位）。

### H5：loader 的 `fs_read 1 MiB`
- **本次已基本排除**：现场有 `when=boot-lo`，说明 loader 的 `fs_open/fs_read/fs_close`
  都成功了，`entry()` 也跑到了 breadcrumb。若崩在读卡，连 `boot-lo` 都不会有。

## 5. 下一步（按成本）

1. **卡上 CFG 只改一项 `FLOAT=0`**（`PERSIST=1` 保留，仍可呼出？不能——`FLOAT=0` 就没有
   浮窗；用 `FLOAT=0 PERSIST=1` 测“浮窗入口”与“keyhook”分开）。见第 6 节矩阵。
2. **卡上 CFG 改 `PERSIST=0`**（只定位，失去呼出）。
3. **构建 v4：entry 内每处卡 I/O 后加 breadcrumb**，一次上机定位 H1。
4. **下次开机读 `bprev`**，直接判 H2（零成本）。

## 6. 下一轮 A/B 矩阵（只改卡上 `NOVAHOLD.CFG`）

| 组 | 关键 CFG | 若仍崩说明 | 若不崩说明 |
|---|---|---|---|
| A | `FLOAT=0 PERSIST=0`（零钩子、entry 仍跑） | 与钩子/浮窗无关，指向 entry 卡 I/O（H1） | — |
| B | `FLOAT=0 PERSIST=1` | keyhook 不是根因 | keyhook 与 Wi-Fi 冲突（H4） |
| C | `FLOAT=1 PERSIST=0` | 浮窗入口不是根因 | `nav_float_enter` 读卡与 Wi-Fi 冲突（H3） |
| D | `FUSE=0 SAFE=0`（少两次读卡） | 不是 fuse/safe 读卡 | fuse/safe 读卡与 Wi-Fi 冲突（H1 子项） |

> 注：`QUIET=1` 时 `PERSIST=0` 会让 `quiet` 失效（`quiet` 需要 `cfg.persist`），从而走
> 显示接管路径（装 swap hook）。若要“纯 entry、不装任何钩子”，用 `QUIET=0 PERSIST=0
> DRAW=0` 或 `HOOK=0`（只读飞行）。

## 7. 实现细节（navv26 + navv27）

| 位置 | 改动 |
|---|---|
| `entry()` 第一条 | `bootgate_enter(status)`；同 boot 重复 → `return 0`（stub `.Ldone` → 原厂路径） |
| `payload_verify()` 通过后 | `bootgate_commit(status)`；坏镜像不提交 |
| 闸门状态 | `loader_status.user[0..3]`（`0x03E9F100+0x10`），**不在 `.bss`** |
| 状态别名 | `bootgate_ls()` 接受 `0x03E9F100` 与 `0x83E9F100`（`(status & 0x7FFFFFFF) == 0x03E9F100`） |
| 诊断 breadcrumb | `when=boot-lo` / `boot-hi` / `boot-other` / `when=repeat`（navv27） |
| 日志 | `bprev=`（上一趟开机 entry 次数）、`btries=`（loader 累计 `0x0407D030` 命中数） |
| 门禁 | 静态 551/0；hunk 数 43；`v4-edits.patch` 同步更新 |

反汇编（`port/gx9/navv4/out/navanav.disasm.txt`）：`entry` 在 `a1301a` 先
`bl bootgate_enter`，`cmp r0,#0` 后 `beq.w a137ca`，该路径 `mov r0,r4`（r4=0）→
`add sp,#0x4c` → `pop`。

**已知偏离**：navv26 的设计是“repeat 不写卡”；navv27 为诊断在 repeat 分支加了
21 B `when=repeat` 写入。定位结束后应移除，或改成只写 `loader_status.user[3]` 时间戳
（由下次开机读）。

## 8. 边界与不承诺

- 闸门只挡 `entry()` 重入；loader 每次 `0x0407D030` 命中仍先 `fs_read 1 MiB`。
- `bprev` 依赖 RAM 在崩溃重启后保留；若崩溃复位清 RAM，`bprev` 恒为 0/1，改用 `btries`
  增量或 service mode 读 `0x83E9F110` 的 `BG01`。
- FUSE 连续失败保护（三次 `ARMED` 未 `READY`）在 QUIET 下不触发（不 arm），不会干扰本问题。

## 9. 与参考实现的关系

参考实现的三分法结论是“任务被建两次”；我们这条线不建任务，但**同样受 `0x0407D030`
可重复触发**影响。参考实现的“无任务版”消除了双任务共用栈，**不能**消除 loader 每次
媒体写事件重读 1 MiB 的窗口，也不能消除 entry 中段卡 I/O 与 Wi-Fi 的并发。两边的共同
根因是“载荷的加载与初始化绑定在一个可重复、时机不可控的媒体事件上，且不幂等”，但
**本次现场表明，即使 entry 只跑一次，也仍会崩**——所以问题不止于幂等。
