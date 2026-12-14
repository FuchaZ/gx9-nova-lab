# 菜单内重启白屏：OSD 钩子残留 + 新开机守卫（2026-12-13）

> **状态：已闭环（2026-12-13 02:07）。** 修复已构建（全量离线通过）、已写卡（`f741f9e0…`，237,096 B），
> 上机八趟未再白屏；其中 **flight 18 捕到了守卫触发的日志**：`when=install verdict=HOOKED
> stale=1 prevopen=1 left=0 fail=0`，同时取景正常（§7.1）。
>
> 证据等级：**A** = 日志/源码逐行可复核 · **B** = 由多条 A 推得 · **C** = 推断。
> 源码行号对应 `angelevil-code/gx9-nova-menu` 工作分支 `f2b-lut-apply-hook` @ `882e638`（修复前）
> 和 `7bd23d9`（修复），补丁 `patches/gx9-nova-menu/0017`。

## 0. 一句话

白屏不是新一趟菜单画错了。菜单打开时关机，GX9 软关机不清 RAM，**上一趟的钩子原样留到下一次
开机，并在载荷重新进入之前就动了显示路径**。去掉 OSDOFF 的钩子后不再白屏（A）。

## 1. 现象

在 NOVA 菜单打开时关机再开机：取景画面白屏/绿屏/彩色花屏，相机自己的 OSD、按键、拍摄都正常。
菜单关闭后关机、或拔电池后开机，一切正常。

## 2. 之前十几轮的共同点

ui_ready、pix_guard、DSB、TOCTOU、repaint、SETTLE、平面地址，改的全是**新一趟**的合成路径。
但四份白屏日志里新一趟都是 `composed=1`、`intact` 满分、`pfix=2`。§23（12-11）第一晚就写过
"下次开机钩子先于显示初始化接管"，pix_guard 也是冲着这个场景做的，但它假设旧钩子会 compose；
实际上旧钩子走的是释放分支（§4）。

## 3. 证据链

### 3.1 上一趟没释放就关机，是必要条件（A）

`apst=-1` 是 §67 记录过的指纹：上一趟没走释放路径，apply 站点还留着我们的 B.W，新一趟的
LUT 安装器拒绝。十份历史异常日志里九份带这个指纹，唯一的例外 run6 有解释（上一趟是唤回状态，
唤回不装 LUT 钩子）。

| 日志 | boot | 现象 | `apst` | `apcalls` |
|---|---:|---|---:|---:|
| run5-white | 22 | 白 | -1 | 0 |
| run6-white | 23 | 白 | 0 | 3002 |
| run7-flash | 25 | 彩条花屏 | -1 | 0 |
| run8（`_pre_navv21` 备份） | 27 | 绿 | -1 | 0 |
| run10-restart | 3 | 白 | -1 | 0 |
| run11-restart | 4 | 彩噪花屏 | -1 | 0 |
| run12-settle10 | 7 | 白 | -1 | 0 |
| §23 那趟（`_pre_transplant` 备份） | 13 | 花屏 | -1 | 0 |
| PROBE-1（`_pre_probe2` 备份） | 2 | 白 | -1 | 0 |
| 12-12 11:16 | 8 | 白 | -1 | 0 |

没有任何一份记录是"干净关机后出问题"。反例也有：§56 第一次从菜单重启正常，§67 那趟
`apst=-1` 但屏幕正常。所以它是必要条件，不是充分条件，中间有竞态。

### 3.2 单变量对照指向 OSDOFF（A）

2026-12-13 01:13，卡根 CFG 原版（`OSDOFF=1`），载荷 `119daf95`：菜单开着关机再开机，**1/1 白屏**。
卡根 CFG 只改一行 `OSDOFF=0`，其余不动：同样操作 **4/4 次不白屏**（`GX9BOOT.RUN` 计数 7→12，
最后一趟日志 `osdreq=0`）。`KEYFILTER=1`、`SWALLOW=0` 前后一致，不是变量。

### 3.3 只坏显示输出（A）

白屏时拍的 PANA4390–4393 在电脑上是正常照片。图像管线没坏，坏的只是取景画面的显示路径。

### 3.4 旧的释放路径确实在新一趟 entry 之前跑过（B）

run11 和 11:16 两趟用的构建还没有任何恢复代码（`leftover_recover`、`osd_off_recover` 都是之后
才加的）。这两趟 entry 时：OSD applier 已是原字（`osdst=0`），漏斗也是原字（`why=0`），而 apply
站点还是我们的补丁（`apst=-1`）。program 区没被重载（否则 `apst` 不会是 -1），而能在 entry 之前
把 OSD applier 恢复原字的只有旧 `hook_swap` 的释放分支。

### 3.5 "LUT 中继悬空"这个并列候选已排除（A）

旧代码遇到 `apst=-1` 不刷新中继字面量，换过构建后 apply 入口会跳进新镜像的任意位置。`b01fd19`
的收养逻辑已经修了它。01:13 那趟是 `apst=0` 仍然白屏，所以它不是原因。

## 4. 机制（代码事实，@ `882e638`）

- `p_ticks()` 就是固件的 `sys_ticks`（`plat_gx9.c:33`）。反汇编 `0x04079CE8`：
  irq_lock → 读 `0x05ED1BF4` → irq_unlock，即"开机以来的毫秒"。
- GX9 软关机不清 RAM：`navanav.c:2366`、`480`、`1546`，`osd_off.c:321`，以及 §22 的 LUTKEEP 实测。
- `hook_swap` 的释放条件是 `(p_ticks() - st.t0) >= cfg.hold_ms`（`navanav.c:1374`）。开机后 tick
  从小数重新开始，`st.t0` 是上一趟的大数，无符号相减得到一个巨大的值。于是**下一次开机的第一次
  有效交换走的是上一趟的释放分支**（1375–1387）：`nav_release_all()`（含 `osd_off_disarm(1)`，把
  上一趟存的 11 字可见性记录重放进 applier，`osd_off.c:300`）→ `nav_persist()` → `log_final()`
  （在显示任务里写卡，`navanav.c:2082`）。
- 在此之前，从开机起，armed 的 `osd_vis_filter` 就在改固件送的每一条 LCD 记录（`osd_off.c:138`）。
- `leftover_recover()` 只在新一趟 entry 里跑（`navanav.c:2555`），晚于这段窗口。旧钩子已经自己
  卸掉，所以日志里 `left` 恒为 0。
- 决定画面平面（PIC1/PIC2）显不显示的可见性 applier，正是 OSDOFF 挂钩的函数（`sites.h:129`）。

**没有证明的（C）**：到底是"开机期间 armed 的过滤器改记录"还是"第一次交换时重放旧记录"弄坏了
画面。修复把两个一起去掉。

## 5. 修复（`7bd23d9`，补丁 0017）

1. **`hook_swap` 第一条语句**：`st.t0` 非零且 `p_ticks()` 小于它，说明 tick 重新开始，这是后来的
   开机。此时只调 `leftover_recover()` 恢复站点字节并 `unhook()`，放行这一次交换。不重放、不写卡、
   不 compose。
2. **`osd_vis_filter`**：直接读 tick 字 `0x05ED1BF4`，发现倒退就 disarm，之后逐条放行。过滤器在
   关 IRQ、持锁 0x13 的上下文里运行，所以不调固件函数。
3. **日志**：新增 `stale=`（bit0 交换钩子、bit1 OSD 过滤器遇到过新开机）和 `prevopen=`（上一趟
   关机时菜单还开着）。在 `init_mem()` 之前读取，带 magic 判断。
4. **门禁**：静态检查 466 → 477。钉住"守卫是首句""这条路径不做卡 I/O / 重放 / 释放 / compose"，
   tick 字进地址白名单，让位链栈预算 168 B。
5. **测试**：`test_navv4_edit.py` 新增 E14（16 项）与 E15（11 项）。

没动的：释放路径的其余部分、LUT、按键过滤、常驻键钩子。

## 6. 验证

### 6.1 离线（A）

全量构建 2026-12-13 01:48：静态 477、交互与编辑 375、持久化 38、页面 405、navv5 页面 168、
novahold 回归 124，全部 0 失败。日志 `_tmp/2026-12/build-navv4-staleguard-full-20261213.log`。
产物 `f741f9e0225e39ce5bc049f69265d7a8b9ee77080ca9ae0bdd84a153e92d7cbb`。

**缺口**：OSDOFF 套件（O0–O4）在这台机器上被跳过，缺 `out/ramdump/A1-liveview.BIN`。E15 是直接
植入状态调过滤器，不是对着真实 builder 跑的。

### 6.2 上机（A）

卡根 `GX9LDR.BIN` = `f741f9e0…`，CFG 原版 `OSDOFF=1`。2026-12-13 01:50–02:07 共八趟
（`GX9BOOT.RUN` 计数 12→18，全部到达 READY，`fail=0`），**没有再白屏**。

**关键一趟：flight 18**（`when=install`，关机时菜单开着）：

```
when=install verdict=HOOKED why=0x00000000 boot=18 fail=0 stage=2 cleared=1 cleaned=1
left=0 stale=1 prevopen=1  rbad=0 cfgover=0
composed=1 pl0m=1 pl0n=0   osdoff=1 osdarm=1 osd0=0x10001C40
```

读法：

- `prevopen=1`：上一趟关机时菜单还开着，正是白屏的触发条件。
- `stale=1`（bit0）：新开机时上一趟的交换钩子确实还在，并且**在新一趟 entry 之前就认出来、让位了**。
  bit1（`osd_off_stale`）没有置位，说明过滤器在被 disarm 之前没有收到可见性记录 —— `leftover_recover`
  随后把它的站点字节恢复。
- `left=0`：正因为守卫自己已经归还，`leftover_recover` 找不到东西可恢复。这也验证了 O1 判据的更正。
- `fail=0`：守卫这把位是干净的，没有崩溃。
- 这一趟取景正常（用户确认），照片 PANA4397/4398 正常。

**对照的反向预测成立**：分析写"若 `prevopen=1` 仍白屏，说明坏事发生在关机瞬间"。现在是
`prevopen=1` 且不白屏，与"坏事发生在下次开机的窗口、守卫挡住了"一致。

### 6.3 更早的三趟（flight 13–15）

最后一趟日志是 `when=final ... stale=0 prevopen=0`：它前面那趟是按 Fn2 退出菜单后才关机的，
守卫没有被触发。这三趟的"不白屏"不能单独作为证据，所以当时只记为"已上机、证据待补"。

## 7. 未验证 / 后续

1. **守卫触发的日志 —— 已捕到**（§6.2 flight 18）。判据原本是"开机 → 菜单出现后不按 Fn2 直接关机 →
   开机 → 菜单出现"，实际那一趟正是这样做的。
2. **仍未分辨**：是"开机期间 armed 的过滤器改记录"还是"第一次交换重放旧记录"弄坏了画面。修复把两个
   一起去掉，所以不影响结论，但对"能不能只靠其中一个恢复 OSDOFF"有意义。若将来要让 `OSDOFF`
   在旧钩子残留时也能立即生效，需要这个分辨。
3. `sys_ticks` 在软关机后归零只有间接证据（§3.4 + flight 18 的 `stale=1`），没有直接读数。
4. OSD 那段没有真实 builder 的离线测试（缺 `out/ramdump/A1-liveview.BIN`），只有 E15 的植入状态测试。
   flight 18 的 `osdoff=1 osdarm=1 osd0=0x10001C40` 是它在真机装成功的证据，但"旧钩子残留时过滤器的
   让位"只有代码和 E15。
5. 复现时不要开 `LOGPERIOD`：周期写卡排在记录读取和释放判断之前，旧钩子会在开机更早时写卡。

## 8. 对旧结论的更正

- `analysis-restart-blank-rootcause-2026-12-12.md`：TOCTOU 与方案 A 已由作者作废，本文不重复。
- `analysis-blank-screen-convergence-2026-12-12.md`：第 5 条"OSD 使能位已排除"只看了 final 日志
  时刻的 `+0x1CC` bit0，没有排除 OSDOFF 的钩子本身在开机期间生效。第 8 条"LUT 强度已排除"、
  第 9 条"统一释放已排除"仍然成立。§3.1 怀疑的"合成/后处理层"实际就是可见性 applier。
- OPEN-ISSUES O1 原判据 `left=1` 在带卡开机时不可能出现：旧钩子在 entry 之前已经自行让位。

## 9. 文件

- 卡包：`out/card-stale-guard-2026-12-13/`（本地，不入库），含四份日志副本
  `LOG-white-before-fix-0113.TXT`、`LOG-osdoff0-variantA.TXT`、`LOG-fix-flight15.TXT`、
  `LOG-guard-fired-flight18.TXT`。
- 卡上备份：`_pre_staleguard_20261213/GX9LDR.BIN`（`119daf95`）、`_bisect_20261213/`（三个 CFG 变体）。
- 回滚点：`119daf95`。不换载荷的规避：`OSDOFF=0`。

**未刷固件、未写 EEPROM。**
