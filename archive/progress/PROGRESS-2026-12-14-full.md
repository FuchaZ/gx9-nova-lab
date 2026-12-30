# GX9 × NOVA 进度与待办（事实版）

> **2026-12-14 摘要（最新）**：B 路线已进入“可见但未稳”。A2 状态括号（`nav_vg_state`）、
> present 前跳板（`FHOOK`）与 FDL 只读探针（`FDLPROBE`）已实现并过门禁；镜像 navv25
> **255,592 B / `fd9b44a9…`**，**未写卡**。三篇现行总览：
> [`Luminol移植`](../../docs/analysis/luminol.md) ·
> [`OpenVG路线`](../docs/analysis/navv-legacy/openvg.md) ·
> [`LUT浮窗`](../docs/analysis/navv-legacy/lut-float.md)；飞行配置与判据见
> [`FHOOK-FDLPROBE-飞行说明`](../docs/analysis/navv-legacy/flight-fhook.md)。
>
> **2026-12-14（navv26→navv27）· Wi-Fi 连接复位：已上机三趟，仍复现；排除两项，崩点缩到 entry 中段。**
> 第 1 趟 navv25 现场 `NOVAHOLD.LOG` 19 B `when=boot`；第 2 趟 navv26（同 boot entry 闸门，
> 状态在 `loader_status.user[]`，不在 `.bss`）**仍崩**；第 3 趟 navv27（诊断版）
> 且卡上 `LUTAPPLY=0 LUT=0 LUTKEEP=0`，**仍崩**，现场 **22 B `when=boot-lo`**：
> `status` 低别名正确、闸门没有误判为 repeat（无 `when=repeat`）、也没有 `when=boot-lut`
> ——崩点在 boot breadcrumb 之后、LUT 安装块之前。
> **已排除**：entry 重入、LUT apply 钩子、status 别名、loader 读 1 MiB（有 boot-lo 说明读卡成功）、
> QUIET 下 `GX9BOOT.RUN` 不变（QUIET 不 `fuse_arm()`，属正常）。
> **剩余嫌疑**：entry 中段 5 处卡 I/O 与 Wi-Fi 的 SD 并发（`cfg_load`/`fuse_probe`/
> `fuse_card_file_present`/`nav_store_load_v4`/`nav_float_enter`）、tick 被 Wi-Fi 重置导致闸门误判、
> `FLOAT=1`/`PERSIST=1` 两个常驻入口。卡上产物 **258,692 B / `af0ec40b…`**（navv27），完整构建 EXIT=0。
> 现场文件 `out/hwlogs/20261214-wifi-reset/`；分析见
> [`docs/analysis/navv26-同boot-entry闸门-2026-12-14.md`](../docs/analysis/navv26-同boot-entry闸门-2026-12-14.md)。
>
> **已过时结论索引**（原文保留，仅供时间线）：21 个地址“未定位”（已全部定位，见地址表）；
> “back 会被扫描/需要 eglSwapBuffers”（GX9 不交换，back 是死缓冲）；H1–H6 像素假设（已由
> `VGMIX` 回答）；“A 路线为主”（已存档，B 路线为主）；“源码未迁入”（已迁入，见 §40）。
>
> **最新状态（2026-12-13 19:10）**：卡载荷 `00a8b62f…`（244,528 B，`0028`）已写卡；
> **Fn2 退出 ✅（不再弹 Q.MENU）；首次插卡冷启动 ❌（仍无法唤起，热启动后才行）**。
> 最近三轮 `0026`（LUT 持久化 + LUT 页 A/B 两态）、`0027`（S5L 17³ + 4 槽缓存）、
> `0028`（Fn2 退出 + 冷启动看门狗 / 面包屑）的完整事实见 **§37**；未解问题见
> [`docs/OPEN-ISSUES.md`](../../docs/open-issues.md) O15/O16/O17。
>
> 参考实现 `origin/main` 已到 `d7ad69a`（navv51 / stage 2：boot guard + RAM fuse、864 三栏、
> OSD 平面整场关闭；**据其报告，未在本机复验**）。

> **2026-12-13 12:45 · 颜色类页面合并为「色彩调节」组（`0022`，源码 `ab2931e`），已写卡
> `1edb5d58…`（240,376 B）+ `NOVALANG d303dbf6…`（63,860 B）。**
> L1 从 11 项收成 7 项：LUT / 界面 / 图像质量 / 视频 / **色彩调节** / 工具 / 关于。
> 色彩调节的二级是 叠加 / 风格 / 色调调节 / 色彩混合 / 分色色相，三级是选中子页的行与值。
> 静态 503/0、store 38/0、rail order 16/0。卡上回滚点 `_pre_colourgroup_20261213`。
> 卡已于 12:50 从电脑安全弹出，等待真机验证。
> 另：用户指示以后阶段性构建**直接写卡**，不再单独询问。详见 §33。

> **2026-12-13 12:05 · LUT 页提到最前 + 导轨逻辑收紧（`0021`，源码 `3b04341`，产物 `699c5d06…`，未写卡）。**
> LUT 是第 0 页、打开菜单时就在它上面；Interface 移到第 1 页（四个持久设置仍归它）。
> 导轨两端夹紧（不再回卷）、L1 增滚动条、页眉显示当前页标题、L2 加宽到 200 px。
> 新增 `test_navv4_order.py` 10/0；静态 485/0、store 38/0。详见 §32。

> **2026-12-13 11:40 · UI 切为 Luminol 风格（默认生效，无开关）：`0019` 全屏页 → `0020` 864 全宽 + 三级焦点。**
> 用户上机反馈两处（菜单未占满 864；三级菜单形同虚设、LUT→关于要按左而不是上）已在 `0020` 修复；
> 卡载荷 `03b9d428…`（239,308 B）。详见 §31 与 [`docs/analysis/Luminol-UI-2026-12-13.md`](../../docs/analysis/luminol-ui.md) §8。
> 注意：旧像素/band 判据仍钉在改版前的页面，本版构建需 `FAST=1 SKIP_NOVAHOLD=1`，全绿待重生成。

> **2026-12-13 02:10 · 菜单内重启白屏：已修复并闭环 —— `f741f9e0…`（237,096 B）。**
> 根因：菜单开着关机后上一趟的 OSD 钩子留到下一次开机，并在载荷重新进入之前动了显示路径。
> 上机八趟不白屏；flight 18 捕到守卫触发（`when=install stale=1 prevopen=1 left=0 fail=0`），同一趟取景正常。
> 本线源码 @ `e9b861f`（工作树干净，51 个提交），补丁到 `0017`。卡上回滚点 `119daf95`。
> 详见 §29、§30 与 [`out/analysis-white-screen-osd-leftover-2026-12-13.md`](../out/analysis-white-screen-osd-leftover-2026-12-13.md)。

> **2026-12-12 12:00 · 兄弟基线同步（文档层，未动代码/卡）**：兄弟
> `angelevil-code/gx9-nova-menu` 的 `origin/main` 已从 `01af662`（navv22–24）推进到
> **`7eef63e`**（2026-12-12 11:30，navv29）：navv28 `AWAY` 让实时 LUT 在真机成立
> （取景整幅反相 + JPEG 反相，`awaylut=1 lutstr=4`），navv29 是拍照链只读仪表；
> 下一步 navv31 修 Fn2 切换。本线源码基线仍是本地分支 `f2b-lut-apply-hook` @ `cdc35f5`
> （fork 点 `18e93af`；本线 41 提交 / 上游 44 提交，零共享；上游 navv5 起改为每版一目录），补丁集仍只到 `0013`；
> 该工作树另有 3 处未提交的 PROBE-1/2 探针改动。
> 详见 [`README.md`](README.md) §6 与 [`patches/gx9-nova-menu/README.md`](../legacy/patches/gx9-nova-menu/README.md)。


> **2026-12-11 凌晨更新**：12:18 原包已确认 = `out/card-flash-minimal/GX9__V15.bin`
> （`347AC656…`，0x0153，program `fa7b3d2b…`）；与当前 `v171_restore` 的固件分区
> 逐字节相同（仅 UPD header/CRC/签名不同）。`8FA2D101` 是 17:32 重建包
> （program `9b4d579c…` = base+76），不是 12:18 原包。`1cda2a30` 基线已恢复；
> 菜单/LUT 行为与 12:18 日志同构；触发仍依赖带卡重启/拍照写卡，根因在挂载/状态，
> 不在固件。详见 `gx9-main/CURRENT.md` 顶部与 `gx9-main/reports/2026-12-11-*.md`。

> 2026-12-09 晚 · 只记录已确认的事实、日志与实验结果。
> 推断、假设和可行性估计不写入本文；未验证项单独列在 §5。
> 文档地图与状态见 [`docs/INDEX.md`](../../docs/README.md)。

> **2026-12-11 上午：hookmsg 实验（已刷入，插卡必崩，软件路已尽）**
>
> - 目标：把读卡从 `0x8407D030` 前移到 `0x8407CF9A`（媒体循环第一轮），让“插卡即出菜单”。
> - 包 `GX9_hookmsg_v154_signed.bin`（`16da2b30…`，`0x0154`，项目签名）**刷入成功**。
> - **插卡必崩并循环重启**；**拔卡完全正常**（固件未损坏）。换卡、清理卡根、任何模式均无效。
> - 已试 8 种软件手段全部失败：gate patch（重启即清）、软关机+三键（关门清 RAM）、
>   `PLAYBACK + Q.MENU`（仍走媒体任务）、改字面量、直接写 `status[0x14]`（被 D-cache 刷新冲掉）。
> - 根因：`0x9c` 只写 D-cache，而该 hook 在媒体任务循环里执行，此时缓存已刷新。
> - **结论：软件层到头，需编程器/维修治具整体重刷 flash。** 详见
>   [`docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md`](../docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md)。
> - 新增刷机流程文档：[`docs/rescue/SERVICE-MODE-FLASH-PROCEDURE.md`](../docs/operations/service-mode-flash.md)
>   ——service mode 写**项目公钥**（+`policy=1`）→ **不关机直接拔线** → 插卡进回放按「是」。
>   实测确认：只写 `policy=1` 而公钥仍是官方，必卡 30%。
> - 可复现脚本：`out/incident-2026-12-11/`（7 个，只读/只写 RAM）。

---

## 0. 一句话

菜单/LUT/刷机/救回已真机跑通；**LUT 颜色**已用 Cb/Cr 修正表验证（暖橙 + GR-HI 黑白 JPEG），
**菜单守卫**（alpha 90%→50%）修复后 11 页菜单 + LUT 页真机可用；**SMP 跨核缓存**修复已构建
（v6/v8）。**主动呼出**：AWAY 路线已退役；N12 常驻按键钩子（上游 `key_after` 模型）已按
“钩子常驻、菜单开关只改状态”实现，2026-12-10 上机通过——Fn2 退出后 AF/AE 半秒长按可呼出、
可多次复现（`reopen=4`）。当前 SD 已到 `5c0492ab…`（UI 焦点 + OSDOFF 重装），见 §22–§23。
navv10（221,448 B `8a390f05…`）三卡未上机，navv11 未开始。

---

## 目录

| 节 | 内容 | 日期 |
|---|---|---|
| §1 | 已确认的事实（地址、行为、反汇编） | 累计 |
| §2 | 当前卡上状态 | 12-11 |
| §3–§5 | 待做（静态 / 真机 / 未验证） | — |
| §6 | 安全边界 | — |
| §7–§12 | 安全闸门、LUT 静态收口、上机修正、N12 键钩子 | 12-10 |
| §13–§15 | novax9 调研、实机尝试、回滚 | 12-10 |
| §16 | 中文菜单缺笔（VF 字重） | 12-11 |
| §17–§19 | 触发回归、EEPROM 排除、task 模型 | 12-11 |
| §20 | hookmsg 事故救回（官方 1.5） | 12-11 下午 |
| §21 | 开发基线恢复 + 复盘定稿 | 12-11 傍晚 |

> 最新结论以 §20–§21 与 [README §2](README.md) 为准；历史细节见各节与 `archive/`。

## 1. 已确认的事实

### 1.1 相机与刷机

| 事实 | 证据 |
|---|---|
| 相机正常工作 | 多次真机测试 |
| flash 是 `GX9_auto_stage1_3key.bin` | README §2 |
| 回放模式可刷项目签名包、可回滚 | 已验证两次 |
| 黑屏救回 `PLAYBACK + Q.MENU` + 插卡 | 真机 |
| 三键冷启动 `Playback + AF/AE LOCK + ↑` | 真机 |

### 1.2 菜单与输入

| 事实 | 证据 |
|---|---|
| 菜单 11 页 / 47 行 / 432 值 | `navv6-LUT` 真机 |
| 翻页、编辑、持久化、中文 | 真机 |
| 按键隔离 `SWALLOW=3`：`kswinst=3` | 真机日志 |
| 触摸隔离 `SWALLOW=3`：`kswst=0` | 2026-12-09 晚真机日志 |
| LUT 页 `Off` + 15 个 LUT，可选可存 | 真机 |

### 1.3 LUT 旧路径（已失败）

| 做法 | 真机结果 |
|---|---|
| hook builder `0x841BAFC0` | `lutcalls=0`，菜单期间不触发 |
| hook `0x8405056C` 函数入口（C） | 读卡后关机 |
| hook `0x8405056C` 函数入口（纯汇编） | 读卡中死机 |
| 直写 kind=1 槽（固定 `LUTIDX=0`，旧版） | 菜单没起来（未走到 `log_final`） |
| 旧探针扫 kind=1 前 8 槽 | `lutrb=0xFF57ECE1`、`lutfind=0xFFFFFFFF` |

### 1.4 AVIO 路径（静态 + 真机日志）

反汇编确认的调用链：

```
0x83F6FA42 / 0x83F6FB14        AVIO 输出任务（通道 0x23 / 0x22）
  -> 0x8403D77A -> 0x8403D2A6 -> 0x8403D600
     -> 0x8403E0B4 / 0x8403E042
        -> 0x8403EE68(channel, idx, aux, 1)
           -> table[idx] @ 0x86357f08（8 x u32；仅 channel==0 才查；
              0x8403EE6C movs r5,r0 + bne 使 0x22/0x23 跳过）
              == 0 -> 0x8403EEA0（不调用 0x8403E990）
              != 0 -> 0x8405056C(channel, idx) -> 0x8403E990(image+0x14E4)
                      -> 0x8403E87E -> 0x84040D18 -> 0x84046828
                      -> 0x85EEE9FC
```

| 事实 | 证据 |
|---|---|
| AVIO 结构 `0x86357328`；`+0x13c` 传给 `0x8403EE68` 作为 idx；`+0x140` 是 aux | 反汇编 `0x8403E042` |
| `0x8405056C(channel, idx)` 的 channel=0x22/0x23 >= 9，走 kind>=9 分支，base `0x0739D888` | 反汇编 + 地址表 §2.2 |
| `0x8403EE68` 先查 `table[idx] @ 0x86357f08`；`==0` 走 `0x8403EEA0`，不调用 `0x8403E990`。**只对 channel==0 成立**；`movs r5,r0` + `bne` 使 AVIO 0x22/0x23 跳过整段检查 | 反汇编 `0x8403EE6C..80` |
| `0x8403E990` 读 section 的 unit/value/flags，调用 `0x84040D00/0D0C`，再 `0x8403E87E` | 反汇编 |
| `0x8403E87E` 在 mode != 7 时跳过签名比较 | 反汇编 |
| `0x84046828` 把节点写到 `0x85EEE9FC` | 反汇编 |

真机 `AVPROBE=1` 日志（多次）：

```
avid=0  avaux=0 或 0xFFFFFFFF
avtab=00000001/.../00000001       # 8 槽全 1
avtab2=0000000E/07/08/09/0A/0B/0C/0D
avm0=0x00000000                   # kind=0 槽 0 section mode
avm1=0xFF5FFCE1                   # kind=1 槽 0 section mode
avg=00000000/...                  # 全局表 0x85EEE9FC 全 0
d0=00000000/200001F8/00000000/8527C1F7/F35FFF5E/00000000
d1=3776FB70/8454FCBF/FF5FFCE1/96964D0F/D2ECF33B/1B2E7CF9
```

已确认：

- `avtab` 8 槽全 1。
- `avtab2` 8 个槽的模式是 `0x0E/0x07..0x0D`。
- kind=0 槽 0（`0x0738D028`）的 unit=0、section mode=0、签名非零。
- kind=1 槽 0（`0x0739D888`）的 unit=`0x3776FB70`、section mode=`0xFF5FFCE1`、签名为垃圾。
- 全局表 `0x85EEE9FC` 全 0。

### 1.5 LUTWRITE 实验

**`LUTWRITE=1`（写 kind=0 槽 0）**：

```
lw=1
lwmode=0x00000007
lwsig=0x00CD204F/0x554D63A9
lwavg=00000000/...       # 写入后全局表仍全 0
lwavm1=0xFF5FFCE1        # kind=1 槽 0 mode 未变
lwd1u=0x3776FB70         # kind=1 槽 0 unit 未变
```

- 写入 kind=0 成功（`lwmode=7`）。
- 写入后 AVIO 的全局表仍全 0。
- kind=1 槽 0 未变化。
- 用户设置手动白平衡后，退出菜单看取景，**没有 LUT 效果**。

**`LUTWRITE=2`（菜单退出后复制 kind=0 模板到 kind=1 + 写 LUT section）**：

- 2026-12-09 16:45 已上机（旧卡 `GX9LDR.BIN` 217,800 B `086a1c62…`，CFG `LUTWRITE=2`）。
- 日志：`out/hwlogs/20261209/LUTWRITE2-086a1c62.NOVAHOLD.LOG`（2718 B）。
- 结果：`lw2=1`、`lw2mode=0x00000007`、`lw2avg` 8 个 word 全 0（写入后**立刻**读）；
  `intact=41/41`、`repairs=0`、`kswst=0`，菜单/显示稳定。
- 注意：这是**旧载荷**，不含 Flight 0 的 `av138/avsrc/avalt*` 字段；`lw2avg=0` 是立刻读，
  不能区分“没被消费”和“还没到下一帧 apply”。判 live 路径要靠 Flight 0 只读卡。

### 1.6 2026-12-09 复查（静态 + 前序日志）

| 事实 | 证据 |
|---|---|
| `0x8403E990`（LUT apply）全段只有两个调用者 | `0x8403F31E bl`、`0x8403F7B6 b.w` |
| `0x8403E042` 在调 `0x8403EE68` 前先读 `[avio+0x138]`，`==0xFF` 时改走 `0x8403F71E` | `0x8403E048 ldrb.w` / `0x8403E04E cmp #0xFF` / `0x8403E050 beq` |
| `0x8403F71E` 用固定图像：通道 0x22 → `0x06359748`，0x23 → `0x0635B854` | `0x8403F71E` 的 r4 选择 |
| `0x8403F71E` 每次先 `0x8403F5BC`，后者把 `0x14E8/0x14EA/0x14EC`（flags/value/mode）写 0 | `0x8403F70E..0x8403F71C` |
| `channel != 0` 时 `0x8403EE68` 跳过 `table[idx]` 检查 | `0x8403EE6C movs r5,r0` + `0x8403EE78 bne` |
| stride = `0x210C`（`0x843×4`），不是 `0x20CC` | `0x840505A8/A8/AC`；地址表 §2.2 |
| LUT 段实际写入足迹到 `0x205C`（签名末），不碰 `0x2104` | `nav_lut_apply` 的字段范围 |
| nova GX80 用 `flags=0x07` 才得到完整 LUT，取景和 JPEG 都生效 | `.nova-src/developer/DEVELOPERS.md` §5.5 |

> 推论（未真机）：`avmode=0xFF5FFCE1` 若被 apply，非 7 分支会用 `0x04693244 + mode*12`
> 索引天文数字地址，必崩；相机没崩 ⇒ 当前 live 路径很可能就是 `avio+0x138 == 0xFF`
> 的备用路径。Flight 0 只读确认。

### 1.7 Flight 0 真机日志（2026-12-09 16:51）

| 事实 | 证据 |
|---|---|
| 载荷正确 | `gxld=0x0003569C` = 218,780 B；`when=final`；`held_ms=10670`；`frames=240` |
| 显示/输入稳定 | `intact=29/29`、`repairs=0`、`kswinst=3 kswst=0` |
| 最终 AVIO 快照被清零 | `av138=0`、`avsrc=0`、`avalt0m/1m=0`、`avshadow=0`；`when=final` 时 `0x86357328` 已不是 live 配置 |
| kind=1 槽 0 仍有旧 `LUTWRITE=2` 的 section | `avm1=0x00000007`、`avs1=0x008C3E4C/0x564E35F4`、`d1=00000000/200001F8/00000007/...` |
| 全局表仍 0 | `avg` 全 0 |
| 日志 | `out/hwlogs/20261209/FLIGHT0-5ec62ebd.NOVAHOLD.LOG`（2878 B） |

结论：Flight 0 的 final 快照**不能**判 live 路径；但它证明了：
(a) 菜单/输入稳定；
(b) 旧 `LUTWRITE=2` 写的 kind=1 slot 0 section 在相机 RAM 中存活（相机没断电）；
(c) 全局表 `0x85EEE9FC` 仍未更新。
下一步用 `0x8403E990` 入口钩的只读计数版，直接在 apply 调用现场看 LR 与 section 指针。

### 1.9 上游 natmenu：值写相机的正解（2026-12-09 补记）

| 事实 | 证据 |
|---|---|
| 上游 `nm_set` 不写设置结构体，而是 `p_ui_call` 把 job 排进固件 UI 任务 | `.nova-src/developer/src/natmenu.h` / `natmenu.c:257` |
| UI job 保存 `G_BLOCK`、写 page/item/value/level、调 `l2_handler(pidx)`、读回 | `.nova-src/developer/src/natmenu.c:207-255` |
| `p_ui_call` = `ui_hook_enable()` + `ui_call(fn,a0..a3)` | `.nova-src/developer/src/fw.c:289` |
| `DEVELOPERS.md` §5.4：84 个设置走 level-2 commit，61 个交接固件屏幕 | `.nova-src/developer/DEVELOPERS.md` |
| GX9 的 `p_ui_call` 曾是 `-1` 空桩；**2026-12-09 晚原型已补**（`native_gx9.c`，`UIHOOK=1`，未真机） | `port/gx9/navv4/plat_gx9.h:56` / `plat_gx9.c:100`；原型见 §1.11 / §2.3 |
| GX9 无 GX80 式中央 l2；已知 3 个可调 setter | `nav_camset.h`：Metering `0x04016008`、Focus `0x040265CC`、Quality `0x04026C78` |

完整分析：`out/analysis-native-menu-upstream-2026-12-09.md`。
这条推翻了 camset 线“只能写设置块”的前提：不是 GX9 不能做，是 **`p_ui_call` 没补**。

### 1.10 验签链更正（2026-12-09）

| 事实 | 证据 |
|---|---|
| ECDSA 核心 1=成功、0=失败；包装取反后 0=成功、1=失败 | `0x0402AFD2 bl 0x0402B82A` / `0x0402AFD6 cbz` / `0x0402AFD8/DE` |
| **验签失败是致命的** | `0x04027850 bne 0x04027950` → `0x040279F8` 错误出口（`r6=0x80000066`） |
| `policy==1` 是单独旁路 | `0x04027808/0A/0C/0E`：`0x83F1801A==1` → `0x04027854` status 0，继续安装 |
| 全零签名是单独 unsigned gate | `0x04027812 cbz 0x04027864`；`0x04027864 ldrb [sl,#0x68]`；`0x0402786A bne 0x04027854` |
| 旧模型“三条路都汇到 `0x04027854`、验签失败不阻止安装” | ❌ **撤回**；失败路径不经过 `0x04027854` |
| 本项目 `0x0152` 全零包成功 | 走 `policy==1` 旁路；`0x0153` 卡 30% 是版本/写入判定，不是 ECDSA 放行 |
| 未解 | `[sl+0x68]` 与 `0x05EC9AF4` 的关系；对方 9 份 dump 该全局=1，为何其全零包仍能进安装 |

详见 `out/analysis-ecdsa-sigzero-2026-12-08.md` 顶部更正块与 §6 末尾。

### 1.11 GX9 UI 任务收消息点（2026-12-09 静态）

| 事实 | 证据 |
|---|---|
| `0x03F6D5B4` 是 UI 任务里的 `bl 0x8421AE16` | 字节 `ad f2 2f fc`；`msg_recv(0xC1, sp, -1)` |
| 队列 id `0xC1`；20 B 缓冲；-1/-2 合成空闲 tick | `0x3F6D5AE/B0/B2`；`0x3F6D5B8..BE`；`0x3F6D638` |
| `msg_recv` 的 `tmo` 输入是 **ms**（`tmo/10+1` 再 `*10`） | `0x8421AE24`；`UI_POLL_MS=30` 可直接用 |
| UI 任务入口 `0x03F6D59C`，任务表 `0x3F67AC4`，栈约 0x9C80 B | 任务表 `{stack_ptr, entry}`；待最终确认 |
| 与 GX80 `native.c` 的 `UI_SITE 0xa355c` 同构 | `.nova-src/developer/src/native.c:36-133` |
| `p_ui_call` 方案 | `out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md`；第三个 relay `0x84758020` |
| **原型已构建（离线）** | `native_gx9.{c,h}` + `UIHOOK/UITEST`；221,524 B `1ef0177f…`；六套门禁 0 失败；卡包 `out/card-ui-proto/` |
| **UI 任务阻塞点** | 装钩后 UI 任务仍在原 `msg_recv(-1)` 里；原型用 `msg_snd 0x0421ACF4` 发固件自己的空闲 tick `{0xC1,0xE8,0xE8003,0,0}` 唤醒 |

### 1.12 Flight 2A 真机日志（2026-12-09 17:53）

| 事实 | 值 |
|---|---|
| 载荷 | 219,852 B / `3349ca0a…`；`gxld=0x00035ACC`；`when=final`；`verdict=HOOKED-THEN-RELEASED` |
| 菜单/显示 | `held_ms=13525`、`frames=292 suppressed=291 passed=1`、`intact=36/36`、`repairs=0` |
| 输入隔离 | `kswreq=3 kswinst=3 kswst=0` |
| 入口钩 | `lutapply=1 apst=0 apcalls=269 apbl=0 apbw=0 apoth=269` |
| 调用现场 | `aplr=0x0403F323 aplr`、`apsec=0x0738E50C`、`apunit=0`、`apmode=0`、`apsig=0x8527C1F7/0xF35FFF5E` |
| 日志 | `out/hwlogs/20261209/FLIGHT2A-3349ca0a.NOVAHOLD.LOG`（3,023 B，sha256 `351f9bc1…`） |

判读：

- `aplr=0x0403F323` 是 **dispatcher 路径**的返回地址：`0x0403F31E bl 0x0403E990` 返回 `0x0403F322`，
  Thumb 位 +1，且这版代码按 0x04 linked alias 执行。探针比较的是 `0x8403F322/0x8403E07A`
  （service/even），所以 269 次全落进 `apoth`——**分类 bug，不是路径不明**。
  实际 live 路径是 dispatcher，不是 `avio+0x138==0xFF` 的备用固定图像路径。
- `apsec=0x0738E50C` = kind=0 slot 0（`0x0738D028+0x14E4`）的 section，**不是 kind=1**。
  `LUTWRITE=2` 写的 kind=1 slot 0 对这条路径无效；`LUTWRITE=1` 写 kind=0，但本次测试看到的
  mode 是 **0**、签名是原始 `0x8527C1F7/0xF35FFF5E`，说明那次 mode 7/自定义签名没有存活到这次
  （相机重启/固件重置）。
- mode 7 的签名逻辑在 `0x0403E87E`（**2026-12-09 社区 issue #1 更正**）：
  `0x423C628(section+0xB70, shadow)` 只比较 bytes 0/1/2 与 `u16@4/u16@6`（**忽略 byte 3**），
  返回 **0=相同、1=不同**。相同时 `r6=0`，跳过 LUT；**不同时**它把 section 的 8 字节
  **拷到 shadow**（`memcpy(shadow, section, 8)`），置 `r6=1`，然后才 apply。
  **shadow 是“上次已应用的签名”，不是期望值**；所以 F2B 不能把 shadow 复制进 section
  （那样会变成“相同”→跳过）。要触发重载，写一个与 shadow 在**被比较字节**上不同的新签名：
  `nav_lut_apply()` 的 FNV 签名本身可用；若恰好与 shadow 相同，翻转 byte 0 再写。
- 下一步 F2B：在 apply 入口钩里写 **kind=0 section**（复用 `nav_lut_apply()` 的节点写入），
  设 `flags=0x07`、`mode=7`、`value=0`，写上述**会变化的签名**；日志加
  `apwrite/apsh0/apsh1`。代码 patch/relay 的安装改用 SMP 广播 I-cache 同步
  （`ICIALLUIS`，见 §1.13）。

### 1.13 社区 issue #1（2026-12-09）：可吸收内容

`https://github.com/FuchaZ/gx9-nova-lab/issues/1`（作者 Muyky）声称在 DC-GX9 v1.5
（`0x0151`）上已用 **`0x0403F31E` 单点 hook** 跑通 **Live View + JPEG 同步 9×9×9 硬件 3D LUT**
与零闪烁 HUD。可吸收/需核对的点：

| 点 | 内容 | 对我们的影响 |
|---|---|---|
| 路径确认 | `0x0403F31E bl 0x0403E990` 单点 hook 实机 Live View + JPEG 双生效 | 与 Flight 2A 的 dispatcher 结论一致；方向确认 |
| 签名语义 | `0x423C628` 比较 bytes 0/1/2 + `u16@4/u16@6`，**忽略 byte 3**；0=相同、1=不同；不同时把 section 签名拷到 shadow、置 `r6=1` 后 apply | **更正**：shadow 是“上次已应用签名”，不是期望值；F2B 要写**变化**的签名，不能复制 shadow |
| SMP I-cache | `0x043269A0` 可能只失效本核；给出 `DCCMVAC` + `ICIALLUIS/ICIALLU/BPIALLIS/BPIALL` 的广播同步序列 | 代码 patch/relay 安装应改用 SMP 同步；UI hook 同理 |
| RAM 空洞 | `0x03F20000..0x03F50000` 在 flash 里全 FF，但运行时前 192 KiB 会被改写；安全区 `0x04757800..0x047F0000` | 我们的 relay `0x04758020` 在安全区内；UI 站点 `0x03F6D5B4` 不在被改写段内，但它是代码站点，不是 relay |
| 偏移说法 | 作者说 `0x0403E870` 内部是 `image+0x205C`，不是 `+0x14E4` | 我们的 `0x0403F31E` 调用点反汇编是 `r0 = r4 + 0x14E4`，Flight 2A 日志 `apsec=0x0738E50C`；**以 hook 拿到的 section 指针为准**，不按 `image+offset` 硬编码 |
| 后续功能 | HUD hook `0x047F9E0C`（`bl 0x0483DEC6`）、选择性吞键 `0x041B5C2C`（`bl 0x041B5150`）、只读 NAND `0x041FFECE` | 非 F2B；记录为后续可用项 |

> 注意：issue 是作者的自述，未附代码/日志；上面的“路径确认”与我们的 Flight 2A 独立吻合，
> 但 `image+0x205C` 与我们的反汇编不一致。F2B 仍以 `r0` section 指针和本地日志为准。

### 1.14 Flight 2B 真机日志（2026-12-09 18:47）

| 事实 | 值 |
|---|---|
| 载荷 | 222,464 B / `80352f11…`；`gxld=0x00036500`；`when=final`；`verdict=HOOKED-THEN-RELEASED` |
| 菜单/显示 | `held_ms=23014`、`frames=446 suppressed=445`、`intact=55/55`、`repairs=0`、`kswinst=3 kswst=0` |
| 入口钩 | `lutapply=2 apst=0 apcalls=171 apbl=171 apbw=0 apoth=0 aplr=0x0403F323` |
| apply 现场 | `apsec=0x0739AB54`（kind=0 slot 6，`0x07399670+0x14E4`）、`apunit=0`、`apmode=0`、`apsig=0x00CD204F/0x554D63A9` |
| 写入 | `apwrite=171`、`apwmode=7`、`apwflags=7`、`apwsig=0x00CD204F/0x554D63A9`、`apsh0=0x00CD204E`、`apsh1=0x554D63A9`、`apsel=1` |
| 日志 | `out/hwlogs/20261209/FLIGHT2B-80352f11.NOVAHOLD.LOG`（3,199 B，sha256 `5614a2d5…`） |

判读：

- **写入路径已工作**：`apcalls=171`、`apwrite=171`，每次 apply 都写；`apwmode=7`、`apwflags=7`；
  签名 `0x00CD204F` 与 shadow `0x00CD204E` 在 byte 0 上不同（被比较字节），会触发重载；
  `apbl=171/apbw=0` 证明 dispatcher，分类 bug 已修。
- **apply 看的是 kind=0 slot 6**（`0x0739AB54`），不是 Flight 2A 的 slot 0（`0x0738E50C`）。
  这说明 live section 会变；F2B 的 writer 按 hook 拿到的 `r0` 写，所以覆盖到了真正的 section。
  `LUTWRITE=1` 写 slot 0 对这次路径无效，原因就在这里。
- **`apwrite=171 = apcalls`**：每次 apply 前 section 的 mode 都是 0（`apmode=0`），
  说明固件在两次 apply 之间把 mode 重置了；writer 每帧重写。功能上没问题，
  但意味着 **hook 必须保持安装** 才能持续出 LUT；菜单退出时 `lut_release_all()` 会移除 apply 钩子，
  退出后的 live view 可能没有 LUT。菜单本身又冻结显示，所以“菜单期间是否能看到 LUT”要看实际现象。
- **`apsel=1` 不是 3**：install 时 `nav_lut_sel()` 为 0，prepare 强制了 table 1（Flashback Gold）；
  `NOVAUI.CFG LUT_IDX=3` 没有在 prepare 时生效；最终 `lutsel=2` 是页面选择。
  所以这次写的是 table 1，不是 GL200。
- **待确认**：取景里是否真的出现了 LUT。日志只能证明 section 被写、mode 7、签名触发条件满足；
  是否出图要看实际画面。

### 1.15 Flight 2B2 真机结果（2026-12-09 19:08）

| 事实 | 值 |
|---|---|
| 载荷 | 222,512 B / `76bc4bfe…`；`gxld=0x00036530`；`when=final`；`verdict=HOOKED-THEN-RELEASED` |
| 菜单/显示 | `held_ms=8210`、`frames=198`、`intact=24/24`、`kswinst=3` |
| 配置 | `lutkeep=1`、`lutsel=3`、`lutapply=2`、`apst=0` |
| apply | `apcalls=489 apbl=489 apbw=0`；`apsec=0x0739CC60`（kind=0 slot 7）、`apunit=0`、`apmode=0` |
| 写入 | `apwrite=489`、`apwmode=7`、`apwflags=7`、`apsel=3`、`apwsig=0x00A3844C/0x574F811E`、`apsh0=0x00A3844D`（byte0 不同） |
| 日志 | `out/hwlogs/20261209/FLIGHT2B2-76bc4bfe.NOVAHOLD.LOG`（3,198 B，sha256 `658507ec…`） |

**真机现象（用户确认）**：

- **预览出 LUT**：木头橙红色变成蓝色（GL200）；F2B2 的 `LUTKEEP=1` + `LUTSEL=3` 生效。
- **JPEG 实际已烧录（2026-12-09 晚更正）**：卡上的 `PANA4258.JPG`（F2B2 期间拍摄）在电脑上
  直接看就是蓝色（中心像素约 `(50,131,197)`，底部 `(41,100,145)`）；`PANA4260.JPG`（F2B3
  REFUSE 之后拍摄）是橙色 `(103,59,32)`。**F2B2 的 apply 钩子确实烧进了至少一张 JPEG**；
  之前“最终 JPEG 未生效”是看错了 4260/回放，已撤回。
- **持久性**：`LUTKEEP=1` 保留 apply 钩子；**拔卡、关机重启后 LUT 仍在**；拔电池约 10 秒再上电才恢复。
  说明相机“关机”是待机，RAM/钩子未丢；只有拔电池才真正清除。
- `apwrite=489 = apcalls`：固件仍每帧把 section mode 重置为 0，钩子必须保持安装；
  `apsec` 在 2A/2B/2B2 分别是 slot 0/6/7，writer 按 `r0` 写，覆盖了实际 section。

**结论**：LUT 直出**已经成功过**（F2B2 的 PANA4258 蓝色 JPEG）；不是“只有预览”。
F2B3 的 4260 原色是因为那次 REFUSE/没装钩（见 §1.17）。下一步 F2B3b 用短 CFG 重测，
确认作者 0x05/每次无条件写是否更稳定；F2B2 的 0x07/skip 配方是已知可工作的基线。
`LUTKEEP=1` 是测试模式，测试后必须拔电池恢复，不能当日常卡。

### 1.16 issue 作者对 JPEG 的回复（2026-12-09）

作者确认（实机）：

- **硬件 apply 只有一条漏斗 `0x0403F31E`**，没有第二条 still/JPEG apply；
  `0x0403E990 → 0x0403E87E → 0x04040D18 → 0x04046828/0x040466C4` 是唯一 MMIO 写链。
- image struct（r4）和 builder 分开：`0x0403EE68` 先从 `0x0405056C(r0,r1)` 取当前管线的 r4，
  再传 `sec = r4 + 0x14E4` 给 `0x0403F31E`。
- **同一个 section、同偏移，但 unit 分 0/1**：上游按 `r5 == 0x22` 传 unit 0，否则 unit 1；
  `0x0403EAAE(unit, r4)` 先把 unit 写进 `sec+0x000`，然后才 apply。
- 作者写法：**不碰 `sec+0x000`**；`sec[0x004] = 0x05`（bit0+bit2 硬件使能）、
  `u16@6=0`、`mode=7`、729 节点、8 字节签名（含 `3L`/`0x4C33`）；**每次进都无条件写**。
  `0x0403E990` 每次把 sec[4] bit0 写进硬件 CFG `0x040466C4`；如果某帧被“已写入/签名存在”
  跳过 sec[4]=0x05，表在但 CFG 没开，JPEG 就原色。`0x0403E87E` **按 unit 各自维护签名/mode
  缓存**（shadow `0x06359738 + unit*8`），只要不按 unit 过滤，Live View 和 JPEG 各自刷硬件。
- `+0x205C` 是签名后面的字段（`0x14E4+0xB70+8`）；真正 section 基址始终是 `r4+0x14E4`。

**旧前提已撤回**：F2B2 的 `PANA4258.JPG` 在电脑上直接看是蓝色（F2B3 的 4260 才是原色）；
所以“2B2 JPEG 原色”不成立。作者规则仍有价值：它解释的是 `sec[4]` 与 per-unit 缓存细节；
F2B3/F2B3b 按 `0x05` + 每次无条件写 + 不写 unit 修正，并加 `apu0/apu1` 计数。

### 1.17 F2B3 首次测试：REFUSE + 回放蓝是显示层，JPEG 文件仍是橙色（2026-12-09 19:30）

| 事实 | 值 |
|---|---|
| 日志 | `when=install verdict=REFUSE why=0x16 cfg=23`；`gxld=0x364F0` |
| LUT | `lutapply=0 apcalls=0 apwrite=0 apu0=0 apu1=0`——**这次根本没装 LUT 钩子** |
| 卡 | F2B3 的 `NOVAHOLD.CFG` 注释过长，超过**单次读入上限 1023 B**（`cfgbuf[1024]`，`p_file_read(..., sizeof-1)`）；`LUTAPPLY`（offset 1018）被切，`LUTSEL=3`（offset 998）已解析但未执行（F2B2 是 `cfg=25`，F2B3 只有 `cfg=23`） |
| REFUSE | `why=0x16` = front buffer 像素守卫；“在**回放模式**插卡”只是推断，日志没有 playback 字段 |
| 4258 | **PANA4258.JPG（F2B2 期间拍摄）在电脑上直接看是蓝色**：直读原图中心约 `(36,114,186)`、底部中点约 `(19,35,58)`（旧记的 `(50,131,197)`/`(41,100,145)` 采样点不同，已按原图重测）；**F2B2 确实烧进了 JPEG** |
| 4260 | `PANA4260.JPG`（F2B3 REFUSE 之后拍摄）木头约 `(103,59,32)`，橙色；这次没有钩子，所以原色 |
| 4259 | 场景/取景不同，像素不呈蓝色；需要时再单独看 |
| 旧钩子 | 蓝色回放不是显示层错觉：4258 文件本身就是蓝的；旧 `LUTKEEP=1` 钩子确实烧了 still。关机/待机不清，**拔电池约 10 s** |

**结论**：**LUT 直出已经成功过（F2B2 的 PANA4258 蓝色 JPEG）**；之前的“JPEG 未生效”是看错了
4260（F2B3 REFUSE/无钩子）。F2B3 没有测到作者规则；F2B3b 用短 CFG 重测，确认 0x05/每次无条件写
是否更稳定。测完必须把 JPEG 拷到电脑看文件本身。

### 1.18 独立实现对照：Muyky/gx9-film-test（2026-12-09 深夜，只读）

| 事实 | 证据 |
|---|---|
| 纯 RAM 注入的 GX9 v1.5 胶片项目，README 声称 9×9×9 硬件 3D LUT 在 Live View + JPEG 双生效 | `tmp/gx9-film-test-recon/README.md`（单提交 `540a42a`） |
| hook 的是**单点** `0x0403F31E`（`bl 0x0403E990`，原字 `0xFB37F7FF`），不是函数入口 | `poc/gx9_tramp.S` 的 `gx9_lut_tramp`；`sdk/gx9.h` 的 `GX9_LUT_SITE` |
| 写入：`sec[4]=0x05`、`u16@6=0`、`mode=7`、729 节点、签名尾部 `0x4C33`；**不写 `sec+0`、不按 unit 过滤** | `poc/gx9_ldr.c:1236-1257` |
| 每次调用无条件写；关闭时清 `sec[4]`/mode | 同上 |
| 签名含单调 serial（字节 0-2 + 高字节），比较器忽略 byte 3；尾部固定 `0x4C33` | `poc/gx9_ldr.c:500-505` |
| 装钩前校验原字；装钩用 `DCCMVAC + ICIALLUIS + ICIALLU + BPIALLIS + BPIALL + DSB + ISB` | `poc/gx9_tramp.S` 的 `gx9_icache_sync_smp` |
| 与 F2B3b 的差别：钩点（单 BL vs `0x8403E990` 入口）与签名格式（serial+`0x4C33` vs 本项目固定 8 字节） | 对照 `nav_lut_img.c` |
| 仓库没有真机日志/JPEG 证据，只有 README 自述 | `find` 无 evidence 目录 |

**结论**：核心配方（`0x05` + 每次无条件写 + mode 7 + 不写 unit）与 F2B3b 一致，且这是一个
**独立实现**，显著提高 F2B3b 的置信度。若 F2B3b 仍原色，优先试它的签名格式（serial + `0x4C33`）
或单点 `0x0403F31E` 钩法；若 `apwsig` 与 `apsh0/1` 相同，说明可能被“签名已存在”跳过。
详见 [`out/analysis-muyky-gx9-film-test-2026-12-09.md`](../analysis/analysis-muyky-gx9-film-test-2026-12-09.md)。

### 1.19 2B3b 真机结果更正（2026-12-09 21:30）

| 事实 | 值 |
|---|---|
| 日志 | `when=install verdict=REFUSE why=0x16 cfg=25 cfgfile=1`；`gxld=0x364F0` |
| LUT 钩子 | **装上了**：`apst=0`、`apsel=3`、`luton=1`、`lutsel=3`；`apcalls=0` 是安装后 49 ms 的快照 |
| REFUSE | `why=0x16` front buffer 像素守卫；只撤菜单钩子；`LUTKEEP=1` 跳过 `nav_lut_apply_release()`，apply 钩子留在 RAM |
| 证据 | `apst=0` 只有站点为原字才返回（F2B2 残留会 `-1`）；`PANA4261`（21:30:11）木桌蓝、`PANA4260`（19:35，F2B3 无钩）橙；同机同 EXIF |
| 结论 | **2B3b 的 LUT 功能成功；菜单没弹是守卫拒绝**；蓝是 NOVALUTS 表的 Cb/Cr bug（§1.20） |
| 4262 | 另一个场景（蓝柜子本身是蓝的），单看统计不能证明；钩子当时仍活着 |

### 1.20 LUT 变蓝根因：`tmp/cube2novaluts.py` Cb/Cr 轴写反

| 事实 | 证据 |
|---|---|
| 脚本第 126–127 行把 `cb` 用了 `icr`、`cr` 用了 `icb` | `tmp/cube2novaluts.py:126-127` |
| 15 个源 .cube 跑脚本的输出与卡上 `NOVALUTS.BIN` 逐字节相同 | 15/15 记录；GL200 单独验证 |
| 修正两行后输出恰为卡上表的色度轴转置 | `fixed == transpose(stored)` |
| GL200 `t[4][3][5]`（暖输入）实测 `(Y=36,Cb=41,Cr=22)`；冷输入节点反过来 | 表数据 |
| 输入 RGB(180,90,40)：卡上表输出约 `(74,132,201)` 蓝；修正表约 `(199,95,14)` 暖橙 | 离线查表 |
| 旧测试没拦住：`gx9_cube_test.py` 只测 NOVA `cube.c/lut3d.c`，不经过该脚本；恒等表对 Cb/Cr 交换对称 | 代码路径 |

**修复（已完成，2026-12-09 深夜）**：交换两行，重生成 `NOVALUTS.BIN`（新表 33,188 B /
`cef15d2a…`）；`tools/test_novaluts_cbcr.py` PASS（暖/冷/中性节点）；2B3b 卡包与 <SD卡> 已换新表。
真机已验证：PANA4263 木桌暖橙、PANA4272 GR-HI 黑白（§1.22/§1.23）。详见
[`out/analysis-lut-cbcr-swap-2026-12-09.md`](../out/analysis-lut-cbcr-swap-2026-12-09.md)。

### 1.21 navv10 / navv11 调研结论（2026-12-09 深夜）

| 项 | 值 |
|---|---|
| navv10 | `origin/main` f78a2ad；221,448 B `8a390f05…`；9 页 + Camera；页 0 24 读/22 写；SMP、选择性静音、GX9S 自校验；**从未上真机** |
| 三卡 | 探针v3-安全 → 设置读取 → navv10-真读写；同一张 SD 卡依次替换；备选 navv10-对照（REAL=0） |
| USB | 普通 PTP `gphoto2 --list-all-config`，约 10 分钟，默认只读；不是 service mode |
| 构建 | 公共仓库缺 `repo/`、`out/`、链接脚本；测试不需要重建，用 artifacts 组卡 |
| 合并 | f2b + origin/main：3 个冲突文件（navanav.c 2 处、check_navv4.py、v4-edits.patch）；LUT 文件零冲突；只保住 navv4 LUT，不带进 navv10 |
| navv11 | navv10 + LUT apply；新建 worktree/目录；用 `gx9_code_write*`、中继 `0x04758010`；5 步（基线→纯拷贝 cmp→只读 LUT→写 LUT→页 0 集成） |

详见 [`out/analysis-navv10-integration-2026-12-09.md`](../out/analysis-navv10-integration-2026-12-09.md)。

### 1.22 LUT 修正表真机验证（2026-12-09 22:20）

| 事实 | 值 |
|---|---|
| 卡 | 2B3b 包；`NOVALUTS.BIN` = 修正表 `cef15d2a…` |
| 日志 | `when=install verdict=REFUSE why=0x16 cfg=25`；`apst=0`、`apcalls=2`、`apbl=2`、`apwrite=2`、`apwmode=7`、`apwflags=5`、`apsel=3`、`apu0=2`、`apu1=0` |
| 签名 | `apwsig=0x00A3844D/0x574F811E`，`apsh0=0x00A3844D`——首次 apply 已把新节点写入；之后签名相同会跳过重传（换表时需换签名或拔电池） |
| 菜单 | 仍 `REFUSE why=0x16`；apply 钩子在守卫前安装，`LUTKEEP=1` 保留 |
| 照片 | `PANA4263.JPG`（22:19:28）木桌中心 `(204,124,9)`、底部 `(189,102,0)`，暖橙；旧表是蓝色 |
| 证据 | `out/hwlogs/20261209/LUT-FIX-cef15d2a.NOVAHOLD.LOG`、`PANA4263-LUT-FIX-evidence.jpg` |
| 结论 | **Cb/Cr 修正表真机验证通过，LUT 颜色正常**；菜单守卫仍是独立问题 |

### 1.23 菜单恢复 + LUT 页闭环（2026-12-09 23:14）

| 事实 | 值 |
|---|---|
| 载荷 | v4 `42da7011…`（222,976 B）：alpha 阈值 90%→50%、采样前 clean+invalidate、`PL0` 校正 `front/back`、5 秒重试 |
| 日志 | `when=final verdict=HOOKED-THEN-RELEASED why=0`；`composed=1`、`held_ms=6244`、`intact=18/18`、`pixres=0`、`pixt=0`、`pixa=1360`、`pfix=2` |
| 菜单 | `ui=LUT`、`page=10 pages=11`、`edits=1`、`keyreads=148`；LUT 页可进入编辑态 |
| LUT | `apst=0`、`apcalls=373`、`apwrite=373`、`apwmode=7`、`apwflags=5`、`apsel=1`、`apu0=373`、`apu1=0` |
| 照片 | `PANA4272.JPG` 高对比黑白（R=G=B，中心 90/90/90）；`apu1=0` 但 JPEG 仍有 LUT，**apu1 不是 still 判据** |
| 证据 | `out/hwlogs/20261209/MENU-LUT-OK-42da7011.NOVAHOLD.LOG`、`PANA4272-GRHI-MENU-evidence.jpg` |
| 结论 | **守卫根因是 alpha 90% 太严（抗锯齿 OSD 68%）；50% 后菜单恢复，LUT 页选表 + JPEG 链路闭环** |
| 未证明 | 多表实时切换（本次单表 GR-HI）；`0x05`/`0x07` 纯亮度判据；守卫修复尚未进 navv11 |

### 1.24 SMP 跨核 I-cache 修复（v6，2026-12-09 深夜）

| 事实 | 值 |
|---|---|
| 五条补丁路径 | swap / mute / osd_off / LUT apply / UI hook |
| 修复 | 写代码前后 `irq_lock/irq_restore`；统一 `gx9_icache_sync_smp`（DCCMVAC + ICIALLUIS + ICIALLU + BPIALLIS + BPIALL + DSB + ISB） |
| 构建 | v6 **223,260 B / `96fa6fc5…`**；393 项静态检查 0 失败 |
| 行为 | 与 v4 一致：菜单出现、LUT 页可用、Fn2 正常退出；v8 也包含此修复 |
| 未证明 | 跨核实际执行（MPIDR）、`ACTLR.SMP` 是否置位；FUNNEL/touch/OSD 半字对齐残余窗口 |

详见 [`out/analysis-smp-fix-2026-12-09.md`](../out/analysis-smp-fix-2026-12-09.md)。

### 1.25 主动呼出 v7/v8：auto-hide 成功，Fn2 语义有已知问题（2026-12-10 凌晨）

> 后续：AWAY 路线已退役；N12 常驻键钩子 2026-12-10 上机通过，见 §12。

| 事实 | 值 |
|---|---|
| v7 `1640e453…` | HOLD 15 秒自动隐藏 → AF/AE 呼出成功（用户确认）；隐藏时 `blank_osd` 清 OSD、唤醒重装 SWALLOW/OSD |
| v8 `6beb341f…` | 可见 Fn2 也进入 AWAY；隐藏 AF/AE 呼出；隐藏 Fn2 彻底退出 |
| v8 日志 | `when=final`、`awayn=2`、`awake=1`、`awayf=758`、`awaydead=0`、`cfg=28`；日志 `out/hwlogs/20261210/AWAY8-6beb341f.NOVAHOLD.LOG` |
| 已知问题 1 | `blank_osd` 清整块 OSD 平面，相机边缘信息（曝光/直方图）在隐藏态消失；隐藏 Fn2 彻底退出后恢复 |
| 已知问题 2 | 隐藏 Fn2 是完整 `unhook()`，之后 AF/AE 不能再呼出；与“Fn2 退出后仍可呼出”不符 |
| 正确解 | 常驻按键钩子（上游 NOVA `key_after` 模型）：钩子常驻、菜单开关只改状态；不依赖 AWAY/交换钩子，也不丢相机信息 |
| <SD卡> | 已恢复为 v4 `42da7011…` 已知正常卡；实验卡 `out/card-away1-bad/`、`card-away2/`、`card-away3/` 不要日常用 |

详见 [`out/analysis-away-summon-2026-12-09.md`](../analysis/analysis-away-summon-2026-12-09.md) 与
[`out/analysis-project-status-2026-12-10.md`](../analysis/analysis-project-status-2026-12-10.md)。

---

## 2. 当前卡上状态

### 2.1 Flight 0 只读探针卡（2026-12-09，已备）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **218,780 B / `5ec62ebd…`** |
| `NOVALANG.BIN` | 55,200 B / `2a48a366…` |
| `NOVAHOLD.CFG` | `SWALLOW=3`、`LUT=0`、`LUTWRITE=0`、`AVPROBE=1` |
| `NOVALUTS.BIN` | 本卡不带（Flight 0 不需要） |
| `NOVAUI.CFG` | 本卡不带 |

卡包路径：`out/card-lut-flight0/`（含 `README.md` 与 `怎么用.txt`）。
这版**不装 LUT 钩子、不写图像槽**，只读 `avio+0x138`、`0x29C` 源指针、两条备用图像的
mode/签名与 shadow。判读见卡包 `README.md`。

> ✅ **2026-12-09 16:5x 卡已更新为 Flight 0**：`<SD卡>\GX9LDR.BIN` = 218,780 B / `5ec62ebd…`，
> CFG `LUTWRITE=0 / LUT=0 / AVPROBE=1 / SWALLOW=3`；`NOVALANG.BIN` = 55,200 B / `2a48a366…`。
> 旧包与旧日志备份在 `out/card-avprobe-backup-086a1c62/`；卡上的旧日志改名为
> `NOVAHOLD-086a1c62.LOG`。现在可以直接上机测 Flight 0。

> 旧卡（`LUTWRITE=2` / `086a1c62…`）保留在 `out/card-avprobe/` 等目录，作为历史，不再作为下一步。

### 2.2 Flight 2A 入口钩只读卡（2026-12-09 17:12，已测）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **219,852 B / `3349ca0a62b1cbb487f5fb08529d309c6e7e54522d1ee54c57427242c237dec8`** |
| `NOVALANG.BIN` | 55,200 B / `2a48a366…` |
| `NOVAHOLD.CFG` | `SWALLOW=3`、`LUT=0`、`LUTWRITE=0`、`LUTAPPLY=1`、`AVPROBE=0` |

- 卡包：`out/card-lut-flight2a/`（含 `README.md` / `怎么用.txt`）。
- 构建：6 套门禁 **0 失败**（393/406/38/423/167/124），novahold 三套回归通过。
- 构建期修掉一个真 bug：`nav_lut_apply_release()` 以前在**没装钩**时也会按“地址不等于原字”
  写回 `0x403E990`；现在只在本次装过才恢复。
- 这版**只读**：入口钩记录 `apcalls/apbl/apbw/aplr/apsec/apunit/apmode/apsig`，不写 section。
- 卡已写入 `<SD卡>\`；旧日志保留为 `NOVAHOLD-086a1c62.LOG` 与 `NOVAHOLD-FLIGHT0-5ec62ebd.LOG`。
- **2026-12-09 17:53 真机结果**：`apst=0`、`apcalls=269`、`apbl=0/apbw=0/apoth=269`、
  `aplr=0x0403F323`、`apsec=0x0738E50C`、`apunit=0`、`apmode=0`、
  `apsig=0x8527C1F7/0xF35FFF5E`；菜单稳定（`intact=36/36`、`held_ms=13525`）。
  `aplr` 证明实际走 **dispatcher**（0x04 alias + Thumb 位），`apoth` 是探针只比较
  service/even 常量的分类 bug；`apsec` 是 **kind=0** slot 0，不是 kind=1。详见 §1.12。
- 日志：`out/hwlogs/20261209/FLIGHT2A-3349ca0a.NOVAHOLD.LOG`。

### 2.3 UI 原型卡（2026-12-09 晚，已备，未上机）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **221,524 B / `1ef0177f36ebcfd4bc9e9206d165936c763f51540723aec75b16c830461a3573`** |
| `NOVALANG.BIN` | 53,360 B / `72400a95…` |
| `NOVAHOLD.CFG` | `SWALLOW=3`、`LUT=0`、`LUTAPPLY=0`、`LUTWRITE=0`、`AVPROBE=0`、`UIHOOK=1`、`UITEST=1` |

- 卡包：`out/card-ui-proto/`（含 `README.md` / `怎么用.txt`）。
- 构建：六套门禁 **0 失败**（393/406/38/423/167/124），novahold 三套回归通过。
- 判据：`uist=0` + `uirecv>0` + `uiself=1`（`uijobs>=1`、`uiq=0`）；`uiwk=` 是唤醒发送的返回值。
- **<SD卡> 现在是 Flight 2B3b；本包没有写入**（旧包保留在 `out/card-ui-proto/`，基于 F2B 前的树，
  缺 SMP 广播 I-cache 同步，**不建议上机**）。UI N1 专用卡见 `out/card-ui-n1/`（用当前 9f20d762 重建）。

### 2.4 Flight 2B 写入卡（2026-12-09 晚，已测）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **222,464 B / `80352f11491b7b74d907eb9b12570e6d65d4a26576ad631df876ab9df20bcf4b`** |
| `NOVALANG.BIN` | 53,360 B / `72400a95…` |
| `NOVALUTS.BIN` | 33,188 B / `1d971974…`（必须有） |
| `NOVAUI.CFG` | `LUT_IDX=3`（写第 3 张卡表） |
| `NOVAHOLD.CFG` | `LUTAPPLY=2`、`LUT=0`、`LUTWRITE=0`、`AVPROBE=0`、`SWALLOW=3` |

- 卡包：`out/card-lut-flight2b/`（含 `README.md` / `怎么用.txt`）。
- 构建：六套门禁 **0 失败**（393/406/38/423/167/124），novahold 三套回归通过。
- 实现：安装时预打包 729 节点（hook 内无文件 IO）；第一次 apply 写 kind=0 section
  `0x0738E50C`，`flags=0x07`、`value=0`、`mode=7`；签名与 shadow 在被比较字节上不同
  （不复制 shadow，byte 3 忽略）；代码 patch/relay 改用 SMP 广播 I-cache 同步。
- 判据：`apst=0`、`apcalls>0`、`apbl>0`、`apbw=0`、`apwrite>=1`、`apwmode=7`、
  `apwflags=7`、`apsel=3`；取景出现 LUT。
- 旧 Flight 2A 日志在卡上保留为 `NOVAHOLD-FLIGHT2A-3349ca0a.LOG`。
- **2026-12-09 18:47 真机结果**：`apst=0`、`apcalls=171`、`apbl=171`、`apbw=0`、
  `apwrite=171`、`apwmode=7`、`apwflags=7`、`apsel=1`；`apsec=0x0739AB54`（kind=0 slot 6），
  `apwsig=0x00CD204F/0x554D63A9` 与 `apsh0=0x00CD204E` 在 byte0 不同。写入路径工作；
  但 `apsel=1` 说明 prepare 时 store 选择为 0，强制了 table 1，不是 `LUT_IDX=3`；
  `apwrite=apcalls` 说明固件每次 apply 前把 mode 重置为 0，hook 必须保持安装。
  取景是否出图待确认；日志见 §1.14。

### 2.5 Flight 2B2 卡（2026-12-09 晚，已测：预览 + JPEG 均出 LUT）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **222,512 B / `76bc4bfe81fe00cb0886c9afffa733877b14768bf87f1ff79effd37fc79edf9b`** |
| `NOVALANG.BIN` | 53,360 B / `72400a95…` |
| `NOVALUTS.BIN` | 33,188 B / `1d971974…` |
| `NOVAUI.CFG` | `LUT_IDX=3` |
| `NOVAHOLD.CFG` | `LUTAPPLY=2`、**`LUTKEEP=1`**、**`LUTSEL=3`**、`LUT=0`、`LUTWRITE=0`、`AVPROBE=0`、`SWALLOW=3` |

- 卡包：`out/card-lut-flight2b2/`（含 `README.md` / `怎么用.txt`）。
- 针对 2B 的两个事实：① `apwrite=apcalls`、`apmode=0` 写前——固件每次 apply 前把 mode 重置，
  钩子必须保持安装；② `apsel=1` 不是 3——prepare 时 store 选择为 0。
- 改动：`LUTKEEP=1` 现在也跳过 `nav_lut_apply_release()`，菜单退出后 apply 钩子继续写；
  `LUTSEL=3` 在 prepare 前强制 GL200；钩子是 RAM 补丁，**必须拔电池约 10 秒才清除**（关机/待机不清）。
- 2026-12-09 19:08 结果：**预览出 LUT**（橙红→蓝，GL200），`apsel=3`、`apwrite=489`、`apwmode=7`；
  **PANA4258.JPG 在电脑上是蓝色（已烧录）**；`PANA4260.JPG`（F2B3 REFUSE 后）是原色。
  之前“JPEG 未生效”是看错了 4260，已撤回。详见 §1.15 / §1.17。
- 构建速度：`FAST=1` 跳过三套重 Unicorn UI/页面套件和 OSDOFF，实测 **32 s**；全量构建约 10 min。
  出卡前仍跑全量。

### 2.6 Flight 2B3 卡（2026-12-09 晚，已测：REFUSE，未装钩）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **222,448 B / `9f20d7628876e17de149aba3d8d7ca275faff6a0468fdd2947d9de36539073c6`** |
| `NOVALANG.BIN` | 53,360 B / `72400a95…` |
| `NOVALUTS.BIN` | 33,188 B / `1d971974…` |
| `NOVAUI.CFG` | `LUT_IDX=3` |
| `NOVAHOLD.CFG` | `LUTAPPLY=2 / LUTKEEP=1 / LUTSEL=3 / LUT=0 / LUTWRITE=0 / AVPROBE=0 / SWALLOW=3` |

- 按 §1.16 作者规则：`flags=0x05`、不写 `sec+0`、**每次 apply 无条件写** sec[4]/value/mode/729 节点/签名；
  新增 `apu0/apu1` 计数（apply 按 unit）。
- 卡包：`out/card-lut-flight2b3/`；旧 2B2 日志在卡上保留为 `NOVAHOLD-FLIGHT2B2-76bc4bfe.LOG`。
- 判据：`apwrite=apcalls`、`apwmode=7`、`apwflags=5`、`apsel=3`；`apu0>0`；拍 JPEG 后 `apu1>0`；
  若 JPEG 带 LUT → 直出打通。`apu1=0` 则 still 没进 apply；`apu1>0` 但 JPEG 原色则试作者签名/查 sec[4] 覆盖。
- `FAST=1` 构建实测 69 s（本次）；全量未跑，LUT-only 改动，静态/store/novahold 回归通过。
- **首次测试结果**：`when=install verdict=REFUSE why=0x16 cfg=23`，`lutapply=0`/`apcalls=0`/`apwrite=0`；
  CFG 注释过长，超过单次读入上限 1023 B；`LUTAPPLY`（offset 1018）被切，`LUTSEL=3`（offset 998）
  已解析但未执行。`why=0x16` 是 front buffer 像素守卫；“回放插卡”只是推断。**这次没有测到作者规则**；
  回放蓝是显示层 LUT，JPEG 文件仍是橙色（详见 §1.17）。

### 2.7 Flight 2B3b 卡（2026-12-09 晚，已写 <SD卡>，待测）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | 222,448 B / `9f20d762…`（与 2B3 同 payload） |
| `NOVALANG.BIN` | 53,360 B / `72400a95…` |
| `NOVALUTS.BIN` | 33,188 B / `cef15d2a…`（2026-12-09 深夜换成 Cb/Cr 修正表） |
| `NOVAUI.CFG` | `LUT_IDX=3` |
| `NOVAHOLD.CFG` | **无注释短版**（280 B，25 key）：`LUTAPPLY=2 / LUTKEEP=1 / LUTSEL=3 / LUT=0 / LUTWRITE=0 / AVPROBE=0 / SWALLOW=3` |

- 卡包：`out/card-lut-flight2b3b/`；F2B3 的 REFUSE 日志在卡上保留为 `NOVAHOLD-F2B3-REFUSE-9f20d762.LOG`。
- 测试步骤（必须按顺序）：先拔电池 10 s → 回到 P/取景（不要回放）→ 插卡 → 菜单起来 → 拍 JPEG →
  退出 → 拔电池 10 s → 卡插电脑 → **把 JPEG 拷到电脑看文件本身**。
- 判据：`cfg=25`、`lutapply=2`、`apst=0`、`apwrite=apcalls`、`apwflags=5`、`apsel=3`、`apu0>0`、
  拍 JPEG 后 `apu1>0`；若 PC 上 JPEG 仍是橙色，说明 apply 只在显示层，需要找 still/JPEG 编码路径。

---

## 3. 待做：纯静态分析

| # | 任务 |
|---|---|
| S1 | 找 `0x86357f08`（table）与 `0x86357f28`（table2）的写入者 |
| S2 | 分析 `0x8403EEA0` 轻量路径的语义 |
| S3 | 分析 `0x8403E990` / `0x8403E87E` / `0x84040D18` / `0x84046828` 的完整条件 |
| S4 | 分析 `0x83F6FA42` / `0x83F6FB14` 的 AVIO 任务入口与 `0x86357328` 初始化 |
| S5 | 分析 `0x0739D888` 为什么是垃圾：谁初始化/释放它 |
| S6 | 分析 `0x8403E87E` 的 mode/signature 条件与 `0x85EEE9FC` 的写入条件 |
| S7 | 对比 GX9 section 与 S5 0xBEEF 表（研究参考） |
| S8 | 确认 `avio+0x138` 的写入者/语义（谁把它设成 0xFF 或非 0xFF） |
| S9 | ✅ 入口钩 trampoline 已实现只读版：`0x8403E990`（Flight 2A，219,852 B `3349ca0a…`）；双单点 `0x8403F31E` + `0x8403F7B6` 保留为 fallback。预打包表、无文件 IO、serial 递增 |
| S10 | ✅ GX9 UI 任务收消息点：`0x03F6D5B4` = `bl msg_recv(0xC1, sp, -1)`；见 `out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md` |

## 4. 待做：需要真机

### 4.1 2026-12-09 复查后的顺序（以此为准）

| # | 任务 | 前置 | 判据 |
|---|---|---|---|
| **F0** | **Flight 0（只读）**：读 `avio+0x138`、`[0x863575D0]` 源指针、备用图像 `0x06359748/0x0635B854` 的 mode/签名 | ✅ 卡已备：`out/card-lut-flight0/`（218,780 B `5ec62ebd…`） | 确定 live 路径是 `0xFF` 还是非 `0xFF` |
| **F1** | **Flight 1（诊断写）**：只写一条路径的 section，`flags=0x07`，读回 mode/sig/`0x85EEE9FC` | F0 | apply 是否接受 section（`avg` 是否非 0） |
| **F2A** | **Flight 2A（只读入口钩）**：已测（2026-12-09 17:53）：`apst=0`、`apcalls=269`、`aplr=0x0403F323`（dispatcher）、`apsec=0x0738E50C`（kind=0）、`apmode=0` | ✅ 日志：`out/hwlogs/20261209/FLIGHT2A-3349ca0a.NOVAHOLD.LOG` | 已判：实际是 dispatcher + kind=0；`apbl/apbw` 的 0 是分类 bug |
| **F2B** | **Flight 2B（写入）**：✅ 已测 <SD卡>（222,464 B `80352f11…`）：`apcalls=171`、`apwrite=171`、`apwmode=7`、`apwflags=7`、`apsel=1`、`apsec=0x0739AB54`（slot 6）；签名与 shadow 在 byte0 不同，写入路径工作 | ✅ F2B 日志：`out/hwlogs/20261209/FLIGHT2B-80352f11.NOVAHOLD.LOG` | 取景是否出图待确认；`apsel=1` 非 3，`apwrite=apcalls` 说明 hook 需保持安装 |
| **F2B2** | **Flight 2B2（保持钩子 + 显式选表）**：✅ 已测（222,512 B `76bc4bfe…`）：`LUTKEEP=1` 让 apply 钩子在菜单退出后继续写；`LUTSEL=3` 强制 GL200；`apsel=3`、`apwrite=489`、`apwmode=7`、`apsec=0x0739CC60`（slot 7） | ✅ 日志：`out/hwlogs/20261209/FLIGHT2B2-76bc4bfe.NOVAHOLD.LOG` | **预览 + PANA4258.JPG 均出 LUT（已验证文件蓝色）**；PANA4260（F2B3 REFUSE 后）原色；`LUTKEEP=1` 需拔电池 10s 清除 |
| **F2B3** | **Flight 2B3（作者规则：0x05 + 每次无条件 + unit 0/1）**：✅ 已测（222,448 B `9f20d762…`）：`flags=0x05`、不写 `sec+0`、每次 apply 都写、`apu0/apu1` 计数 | ✅ 日志：`NOVAHOLD-F2B3-REFUSE-9f20d762.LOG` | ❌ 这次 REFUSE（`why=0x16`，回放插卡）+ CFG 截断，`lutapply=0`，未测到规则；回放蓝是显示层，JPEG 文件橙色 |
| **F2B3b** | **Flight 2B3b（短 CFG 重测）**：✅ 已测（2026-12-09 21:30）：`cfg=25`、`apst=0`、`apsel=3`、`luton=1`；**apply 钩子已装**；菜单 `verdict=REFUSE why=0x16`，未弹；`LUTKEEP=1` 让钩子留在 RAM | ✅ F2B3 日志 + `<SD卡>/NOVAHOLD.LOG` | LUT 预览/JPEG 生效（PANA4261 蓝桌）；但蓝是 NOVALUTS 的 Cb/Cr bug；无 `when=final` 的 apcalls/apu0/apu1；**菜单已在 v4 修复，见 §1.23** |
| **F3** | **Flight 3（直出/回放）**：拍 JPEG、录视频、回放 guard | F2 | JPEG 是否烘进 LUT；回放是否双层 |
| H5 | 触摸隔离复验、AWAY 常驻、camset diff、P-1、`0x8407D030` | 非 LUT | 见对应报告 |

### 4.2 旧计划（保留为历史）

| # | 任务 | 前置 |
|---|---|---|
| H1 | ~~`LUTWRITE=2` 上机~~ → 仅在 F0 确认 `avio+0x138 != 0xFF` 时才有意义 | F0 |
| H2 | ~~如果 H1 不生效：在 `AWAY`/swap hook 期间写 kind=1~~ → 已被 F2 取代 | F0 |
| H3 | ~~找 event 0x304 触发 builder~~ → 不再需要（钩 apply 即可） | — |
| H4 | ~~读 `avtab/avtab2` 的写入者~~ → AVIO 通道会跳过该表；优先级下调 | S1 |

### 4.3 值写相机（natmenu 路线，非 LUT）

| # | 任务 | 前置 | 判据 |
|---|---|---|---|
| **N1** | ✅ GX9 `p_ui_call` 原型已构建（221,524 B `1ef0177f…`）：`0x03F6D5B4 → bl 0x04758020`，`ui_wake` 发空闲 tick；卡包 `out/card-ui-proto/`；先排 no-op job | 真机只读 | `uist=0`、`uirecv>0`、`uiself=1`；不崩、不重入 |
| **N2** | `gx9_nm_set(row,value)`：校验 + `p_ui_call(setter_job)` + poll + 读回；先接 3 个已知 setter | N1 | 单字段读回一致 |
| **N3** | `gx9_allmenu.xml` 行 → setter / 原生屏幕映射 | N2 | 12 行中可执行的先跑通 |
| **N4** | 真机单字段 diff（GX9U 前后） | N2 | offset/raw/读回定案 |

### 4.4 navv10 / navv11（2026-12-09 深夜）

| # | 任务 | 前置 | 判据 |
|---|---|---|---|
| **N10-1** | navv10 三卡真机：探针v3-安全 → 设置读取 → navv10-真读写 | artifacts 组卡；同一张 SD 卡 | 见 `out/analysis-navv10-integration-2026-12-09.md` §2 |
| **N10-2** | ✅ 修 Cb/Cr、重生成 `NOVALUTS.BIN` | 已完成 | 新表 `cef15d2a…`；`tools/test_novaluts_cbcr.py` PASS；真机暖橙 + GR-HI 黑白 |
| **N11** | 合并 f2b + origin/main，建 navv11（navv10 + LUT apply） | N10-1 / N10-2 | navv10 基线 466 断言 PASS；navv11 纯拷贝 cmp 相同；只读→写→页 0 集成；**把 v4 守卫（alpha 50 / clean+invalidate / PL0 / retry）与 SMP 修复一并带进 navv11** |
| **N12** | ✅ **已上机通过（2026-12-10，§12）**：**常驻按键钩子（上游 `key_after` 模型）**——键扫描站点常驻，AF/AE 长按 → 重新安装交换钩子 + compose；菜单关闭正常 `unhook()` | 无（替代 AWAY） | `reopen=4`、`reopenf=0`、`awayn=0`；Fn2 退出后 AF/AE 半秒长按可呼出；相机信息显示不丢 |
| **N13** | 多表实时切换：2 表包（GR-HI + PT400）上机，菜单换表画面立即变；否则双缓冲重打包 + 签名 serial | 2 表包 `out/NOVALUTS_2lut.bin` | 换表后预览/JPEG 立即变；`nav_lut_set` 触发的重打包路径 |
| **N14** | `0x05`/`0x07` 纯亮度对照：Y 反相、Cb/Cr 恒等的 LUT 各测一次 | 纯亮度表 | 0x05 下画面是否变；决定 luma 位 |

---

## 5. 未验证项（不作为事实）

> 2026-12-09 之后 F2 系列已推进：LUT 直出（预览 + JPEG）由 F2B2 / 2B3b / v4 真机验证
> （§1.15 / §1.22 / §1.23），本节中 `LUTWRITE=2` 的疑问已被 apply 钩子路线取代，保留作历史。

- `0x0739D888` 是否可写、是否是 AVIO 真正使用的 image。
- ~~`LUTWRITE=2` 是否能让 LUT 生效。~~（已被 F2 系列取代）
- `avtab2` 的 `0x0E` 等值是否对应 LUT 模式。
- 写 kind=1 是否会导致菜单起不来/黑屏。
- S5 的方法论是否适用于 GX9 的 kind=1 槽。

---

## 6. 安全边界

- 不要再 hook `0x8405056C` 函数入口、`0x841BAFC0`，或盲写 image 槽。
- 新写入实验前先只读；写前备份、写后读回。
- 卡载荷不持久，异常时拔卡重启。

---

## 7. 2026-12-10：载荷安全闸门移植（FUSE / SAFE / IDGATE + GX9S）

**来源**：兄弟项目 `gx9-nova-menu` 的 `navv15`（`fuse.c/h`、`idgate.c/h`、`payload_verify.c/h`、
`payload_seal.py`），按本地 v8 分支的站点/CFG 适配后接入 `port/gx9/navv4/navanav.c`。

**实现**
- `FUSE=1`（默认）：卡根 `a:\GX9BOOT.RUN` 64 B；`install()` 前写 ARMED 并整份回读，首帧 compose 后写 READY；
  连续 3 次 ARMED 未到 READY / 文件损坏 / 写不进 → 零钩子，`why=0x31 refuse=fuse`。
- `SAFE=1`（默认）：卡根存在 `a:\GX9SAFE.TXT`（内容不读）→ 零钩子，`why=0x32 refuse=safefile`。
- `IDGATE=1`（默认）：`0x03F60002 ∈ {0x0151,0x0154}`、`DC-GX9 @0x03F1C020`、loader 钩字 `0x0407D030`、
  本飞站点原值（swap `0x0480A442`；`SWALLOW!=0` 时 `0x041B4EE4`；`UIHOOK=1` 时 `0x03F6D5B4`）；
  拒绝码 `0x33/0x34/0x36/0x35`。
- `GX9S`：`payload_seal.py` 追加 40 B 尾；`entry()` 先 `payload_verify()`，坏 CRC/坏长度/多余字节/截尾
  直接 `return 0` 到原厂路径（无日志、无卡写、无补丁）；旧格式（恰好在 GXLD size word 结束）仍运行。
- 日志新增 `seal= fuse= boot= fail= stage= refuse=`；拒绝时 `stub=0`。

**产物**：`out/GX9LDR_NAVV4.BIN` **229,780 B / `bac6338ba4661d7fc7678d8227830101532f69d9875a435578611e944fc584be`**
（裸包 229,740 B / `5c19084a…`；安全闸门阶段的 226,072 B 是历史）。卡包：`out/card-safety-gates-2026-12-10/`。

> 后续：首版 `bac6338b…` 上机被 `why=0x33` 拒；补 `0x0152/0x0153` 后 `1cda2a30…` 已于
> 2026-12-10 上机通过，见 §9/§10。

**离线验证（全部本机 unicorn/静态）**
- `check_navv4.py` 414/0（新增闸门组）；novahold 回归 124/0；store 38/0；edit 406/0；pages 423/0；navv5 pages 167/0。
- 闸门探针：fresh → `stage=2 fail=0` 且写 64 B 卡文件；SAFE → `0x32`；fail=3 / ARMED fail=2 → `0x31`；
  IDGATE 坏版本/坏机型/坏 loader → `0x33/0x34/0x36`；`FUSE=0 SAFE=0 IDGATE=0` → 旧行为。
- GX9S 探针：sealed → `seal=0`；raw → `seal=1`；坏 CRC/坏 size word/多余字节/截尾 → 无日志、无卡写。

**边界**
- **未上真机**。FUSE 是卡上持久状态；同一张卡才连续计数，换卡换计数。
- 真机顺序：先只读卡（探针v3/设置读取）→ 再安全闸门卡；换版本先关机重启。
- `FUSE=1` 会在卡上写 64 B `GX9BOOT.RUN`，与“只改 RAM”的旧承诺不同；可以 `FUSE=0` 只保留 SAFE+IDGATE。


---

## 8. 2026-12-10：LUT 静态收口（默认不改变已验证路径）

**做了什么**
- `LUTFLAGS=0x05/0x07`：默认 **0x07**（F2B2 真机 + navv13 bit1 = Y from LUT）；0x05 可切回旧行为，做上机 A/B。
- `LUTPROBE=1`：只读 kind0/1 slot0/1 的 `unit/flags/value/mode/sig0/sig1`，**零写**。
- 多表：`nav_lut_set()` 触发 `nav_lut_apply_repack()`，每次重打包换签名 serial；选择 0 有显式 disable。
- `LUT3D_HOOK=1`（默认 0）：合并兄弟 navv13 的调用点钩 `0x0403F31E`、跳板 `0x03E9F0EC`、relay；与 `LUTAPPLY` 强制互斥；默认 0 完全走旧路径。
- 新增 `tools/test_lut_pack_order.py`：复算 727/729、检查本地 15 张 `NOVALUTS` 表、非对称渐变轴序。

**验证**：`check_navv4` 426/0；novahold 124/0；store 38/0；edit 406/0；pages 423/0；navv5 pages 167/0；LUT3D pack 39/0、hook 95/0；本地轴序 47/47；Cb/Cr PASS；LUTPROBE 对 LUT 区 0 写。
主 BIN 验证：`LUT3D_HOOK=0` 站点不动；`=1` 写 BL/跳板、`l3dst=0`，释放恢复 `ff f7 37 fb`。

**仍未上机**：`0x05` 纯亮度 A/B、多表 UI 切换、`LUT3D_HOOK` 真机可写性、8 B 跳板两次
4 B 写窗口。（`0x07` 已由 §10 上机；`LUTKEEP` 已由 F2B2/N12 实际使用。）

**早报**：`out/lut-static-report-2026-12-10.md`。

---

## 9. 2026-12-10 上机修正：IDGATE 版本白名单补 0x0152/0x0153

**现象**：首版安全闸门卡 `bac6338b…` 上机无菜单、无 LUT，读卡 1–2 秒。日志
`when=install seal=0 verdict=REFUSE why=0x33 refuse=idgate stub=0`。

**根因**：本机固件版本字是 **0x0153**（`program+0xE0002`，刷机包
`out/card-flash-minimal/GX9__V15.bin` 的 `program+0xE0000` = `51 01 53 01`）；
从兄弟 navv15 抄来的白名单只有 `{0x0151, 0x0154}`。不是卡根依赖缺失：五件套齐全、
`seal=0`、日志由相机写入，说明载荷已运行，只是装前闸门拒绝。

**修复**：`idgate.h` 增加 `IDG_FWVER_152/IDG_FWVER_153`，`idgate.c` 接受
`0x0151..0x0154`；重建并重封 GX9S。

**产物**：`out/GX9LDR_NAVV4.BIN` **229,776 B / `1cda2a307f86042b…`**
（裸包 229,736 B，GX9S CRC `0x3ADF625C`）。卡包
`out/card-safety-gates-2026-12-10/` 与 SD 卡已同步。

**验证**：完整构建 PASS（静态 426/0；novahold 3 套；store 38/0；edit 406/0；pages 423/0；
navv5 167/0；OSDOFF）；`NOVALANG.BIN` 重建后 hash 不变（`72400a95…`）；
`payload_seal.py verify` PASS。FAST=1 产物与全量逐字节一致（迭代用 FAST，出卡跑全量）。

---

## 10. 2026-12-10 上机：安全闸门卡通过，Fn2 退出后不能呼出（已知问题复现）

**结果**：修正版 `1cda2a30…` 上机通过。日志
`out/hwlogs/20261210/SAFETY-GATES-1cda2a30.NOVAHOLD.LOG`：

- 闸门：`seal=0 stage=2 fail=0 refuse=-`；`GX9BOOT.RUN` 64 B（`GX9F`、stage=2、fail=0）。
- 安装：`stub=48 kswinst=3 composed=1 frames=116`。
- LUT：`luton=1 lutsel=1 lutflags=7`；`apcalls=295 apwrite=295 apwmode=7 apwflags=7`；
  画面与 JPEG 符合预期（`0x07` 首次真机）。
- 退出：`verdict=HOOKED-THEN-RELEASED`。

**已知问题**：Fn2 退出后 AF/AE LOCK 无法再次呼出。Fn2 走 `unhook()`，交换钩子已移除，
没有常驻按键钩子；与状态汇总 §2 已知问题 #2 相同，不是本轮闸门/LUT 改动引入。
**下一步**：P0 常驻按键钩子（常驻钩子 + 菜单开关只改状态），不再改 AWAY/交换钩子。
→ **已闭环**：N12 常驻按键钩子 2026-12-10 上机通过（§12，`reopen=4`）。

---

## 11. 2026-12-10 构建约定：默认 `FAST=1`

- 日常迭代（**默认用这条**）：
  `FAST=1 PY=py NOVA_CJK_FONT="…/NotoSansSC-VF.ttf" sh port/gx9/navv4/build_navv4_local.sh`
  （约 32 s；跳过 edit/pages/navv5/OSDOFF；保留静态 442、store 38、novahold 124；
  产物与全量逐字节一致）。
- **出卡前**去掉 `FAST=1` 跑一次全量（约 10 min）——唯一需要全量的情况。
- **必须 `PY=py`**：本机没有 `python`；否则 size-word/封尾步骤失败，`out/GX9LDR_NAVV4.BIN`
  可能还是上一次的旧文件（hash 看似正确，其实没重建）。
- 源码工作树：`<兄弟工作树>`（`port/gx9/navv4/`）；本仓库只存文档/证据/卡包。

---

## 12. 2026-12-10 N12 常驻按键钩子（已上机通过；LUT 组合卡待上机）

- 兄弟仓库 `f2b-lut-apply-hook` 提交 **`2a6a941`**：`keyhook.c/h` + `PERSIST=1` +
  `nav_reopen()` + IDGATE 键站点 + `check_navv4` 第 19 组 + `v4-edits.patch` 38 hunks。
- 站点 `0x041B5C12`（原字 `ff f7 48 fe` = `bl 0x041B58A6`）→ relay `0x04758030`；
  **站点半字对齐**，4 字节读写都用两个对齐的 16-bit 访问；BL 字节 `a2 f1 0d f2`。
- `PERSIST=1` 默认 0；`KEY_BACK=0x80`（仅 Fn2）；AF/AE 按住 600 ms 重开；
  关闭后必须先松手再武装；REFUSE 路径释放钩子。
- 构建：FAST 442/0 + 406/0 + 38/0 + 423/0 + 167/0 + 124/0；
  产物 **231,248 B / `88bac8f77471b15a61b157efdabeb713e6899c34fc377f5b16236a4b13e4f41e`**；
  FAST 与全量逐字节一致。
- 卡包 `out/card-n12-keyhook-2026-12-10/`；当时 SD 卡已写入（CFG 365 B，`PERSIST=1`、`KEY_BACK=0x80`）。
- **上机判据**（2026-12-10 已通过，见下）：`persist=1 keyhook=0 kh_n>0 reopen>=1 reopenf=0 awayn=0`；
  测试步骤见卡包 `README.md`。
- 已知边界：PERSIST v1 重开只重装 SWALLOW；OSDOFF/UIHOOK/LUT 不在重开路径（本卡全关）；
  键钩子活过 `entry()`，换卡前必须拔电池 ≥10 s。
- **2026-12-10 上机结果（已通过）**：日志
  `out/hwlogs/20261210/N12-KEYHOOK-88bac8f7.NOVAHOLD.LOG`：
  `persist=1 keyhook=0 kh_n=3105 reopen=4 reopenf=0 awayn=0 kswinst=3 kswst=0`；
  用户确认 Fn2 退出后 AF/AE 半秒长按可呼出，可多次复现。
- **LUT 未生效说明**：N12 测试卡 `LUTAPPLY=0` 是“一次只动一个变量”的隔离设计；
  菜单能选表，但没装 apply 钩子，所以取景不变。组合卡
  `out/card-n12-lut-2026-12-10/` 已备（同一载荷 `88bac8f7…`；`LUTAPPLY=2`、
  `LUTKEEP=1`、`LUTSEL=1`；GR-HI 单表），待上机。

---

## 13. 2026-12-10 novax9 v0.1.0 调研（含一次未成功的上机尝试，见 §14）

- 来源：`hoangphi01/novax9` v0.1.0 pre-release（2026-12-09/10），MIT + Commons Clause；
  源码未公开。发布物：`GX9LDR.BIN` 206,688 B、`NOVALUTS.BIN` 721,120 B（326 表）、
  `MC282.upd` 102,538,240 B、`gx9_setpolicy.py` 15,743 B；分析物在
  `<项目区>\_recon\novax9-v0.1.0\`。
- 固件 diff：`MC282.upd` 与官方 GX9 1.5 同尺寸；UPD 目录 36 项，只有 `program` / `eep_fix`
  明文 hash 变化。`program` 7 处 / 353 B：`0x83F1801A` `00→01`（policy）、`0x8407D06A`
  一条 BL 改到 `0x847E0000`、新增 352 B loader；`eep_fix 0x03F1801A` `00→01`。
- loader `0x847E0000`：读 `a:\GX9LDR.BIN` 到 `0x04758000`（上限 `0x80000`），校验 `GXLD`
  头/size/entry（入口 +0x0C）；读键结构 `0x062191A8`，检查 LUT 调用点 `0x0403F31E`
  原字 `fb37f7ff`。
- 载荷：明文、基址 `0x04758000`、BSS `0x0478A760..0x047B1DD8`；直接引用 `0x041B5C12`
  （与 N12 同站点）、`0x062191A8`、`0x0403F31E/0x0403E990`、`0x05F8D8A0/0x07F981AC`；
  字符串含 326 部胶片名、`a:\NOVALUTS.BIN`、`KEY PROBE`、hold DISP。
- LUT 包：**NLUT**，8 B 头（`NLUT` + count=326 + stride=2212），每条 2,212 B；与本项目
  `nav_lut.c` 同族，但我们只收 group==11、上限 32，该包 group 0–10，**不能直接显示**；
  转包（≤32 条、group 改 11）后可用。
- 事实：键/LUT 站点与本项目独立吻合；安装链是 EEPROM policy + 刷 1.6 固件；
  本机是 0x0153 自制固件/loader。2026-12-10 用项目签名重打包尝试刷入，**未成功**（见 §14）。
  可行动项是离线转包 326 表 LUT。
- 全文：`out/analysis-novax9-2026-12-10.md`（含 §14 实机尝试记录）。

---

## 14. 2026-12-10 novax9 实机尝试（事实记录，未成功）

- 相机当前版本：**1.5**（用户读数）；用户报告电池满电。
- 第一次卡：`GX9__V15.bin` **19d928fd…**（program 版本 0x0151，header 0x0160）+ novax9
  `GX9LDR.BIN` `d72fbdb1…` + `NOVALUTS.BIN` `bd14acf9…`，并含本项目旧文件。
  用户报告：插卡开机后相机**反复自动重启**；之后相机版本仍为 1.5。
- 清理卡根为只有 novax9 的 `GX9LDR.BIN`/`NOVALUTS.BIN` 后，用户确认相机版本 1.5。
- 固件单独刷写卡：卡根只放 `GX9__V15.bin` **19d928fd…**（program 0x0151 / header 0x0160）。
  用户点击确认升级后：
  - 更新提示显示升级到 **1.5**，不是 1.6；
  - 进度到约 **25%** 时弹出 **“请关闭相机然后重新打开”**；
  - 用户照做后**未升级成功**；进入回放模式仍显示升级界面；再次开始升级重复同样步骤。
- 之后已重建 `GX9__V15.bin` **be9bc7f3…**（program 与 header 版本字均为 0x0160），写入 SD 根；
  **该新包尚未上机尝试**。回滚包 `82904ef5…`（program/header 0x0170）已备。
- 当前 SD（exFAT，128 GB）：根目录只有 `GX9__V15.bin`（be9bc7f3）+ `DCIM`/`PRIVATE`；
  novax9 的 `GX9LDR.BIN`/`NOVALUTS.BIN` 在
  `out/card-root-backup-2026-12-10/novax9-payload/`；原卡旧文件在
  `out/card-root-backup-2026-12-10/novax9-pre/`。
- **未确认**：25% 中断的原因；新包是否能完成升级；相机在中断后是否有残留写入。
  本记录只写观察到的事实；没有再做重试。

---

## 15. 2026-12-10 晚：novax9 回滚、当前固件状态与菜单阻塞

### 15.1 上游回滚结论（A）

- `hoangphi01/novax9` **没有固件回滚/降级方案**。install 页第 4 步明确写 firmware flash
  是 "the one step you cannot undo"；`Uninstall and revert` 只做卡拔出/删卡载荷 +
  EEPROM `GX9F.TXT` 写回，不会把 1.6 固件刷回 1.5。
- 仓库当前 0 个 issue；`rollback`/`revert`/`downgrade`/`1.5`/`brick` 搜索 0 命中。
- 回 1.5 走本项目自制恢复包，不能等上游。

### 15.2 novax9 实机与回滚（用户观察 + 本项目复验）

- novax9 1.6 最终刷入成功；用户实测：
  - 半按快门时取景畸变/抽搐；
  - LUT 没有真正写进照片文件。
- 回滚包 `out/packages/GX9_minimal_v153_auto_card_v170.bin`：
  - 102,538,240 B，SHA-256 `8fa2d10184e6c9ffbd869c074013a7a3d5750f3f6778e1ca94e8c4c32be085eb`
  - 包头 `0x0170`，program `0x0153`
  - 基包 `GX9_minimal_v153.bin`，明文只改 76 B：
    项目公钥 64 B、`0x83F79020` auto hook 4 B、`0x84759000` auto 桩 8 B
  - 保留 `0x8407D030` 卡钩子 + `0x03E9F000` 152 B stub
  - 目录 SHA/CRC/项目签名通过；刷入后在 service mode 回读：
    - `0x03F60000 = 51 01 53 01`
    - `0x83F79020 = df f3 ee f7`
    - `0x84759000 = 10 b5 5c f6 db f6 10 bd`
    - `0x8407D030 = 21 f6 e6 ff`
    - 公钥 `0x84622BAA = a5 17 81 16 …`（项目公钥）
    - `eep_fix+0x1801A = 0`
- 当前固件 == novax9 前的工作底包形态（0x0153 + 项目公钥 + auto 桩 + 卡钩子）。

### 15.3 当前阻塞（未决）

- `1cda2a30` 安全闸门卡（闸门开/关）仍不出现菜单；最新几次测试卡根没有
  `NOVAHOLD.LOG`/`GX9BOOT.RUN`，说明载荷没进入 FUSE。
- canary（本次重建 `out/canary-build/canary.bin`，2,132 B，
  `9b810793eb6fec553b41979a9c5ec1946171f2f41aee75d838d9e0a1b258505e`）曾在
  `GX9_minimal_v153` 底包上写出 `GX9TRIG.TXT`，证明挂载成功时 loader/entry 正常。
- status canary `gx9-nova-menu/out/canary-build/status.bin`（2,180 B，
  `8e4266c1dad72a018ce61b7d64bee257ef8ce313e752d16df92fdd1945628017`）写出
  `GX9STAT.TXT`：`STATUS 03E9F100 00000000 00000884 00000000 00000001 …`、
  `GXLD 00000884`。`bytes_read=0x884` 是实际文件长度，当前 loader status/GXLD size
  正常；`payload_verify` 的 `avail` 不是本次无日志的原因。
- DISPHOLD read-only（`GX9LDR_DISPHOLD.BIN` 11,060 B / `1f176e3b…`，
  `HOOK=0/PROBE=1/DRAW=0`）写出 `HOOKDRAW.LOG`：`verdict=PROBEONLY why=0`、
  `site=0x0480A442`、`rec=0x07F98198`、`PL0 864×480`。`init_mem`/CFG/显示记录/
  平面几何正常；菜单问题收敛到 UI/data 初始化、install 近桩或 compose。
- DISPHOLD `HOOK=1/DRAW=1/PATTERN=1/HOLD=5000` 已把屏幕接管成洋红；日志同时给出
  `stub=48 frames=74 suppressed=1` 和 `REFUSE why=0x21`（`WHY_FUNNEL`）。显示接管/近桩
  实际生效；`0x21` 可能是上一个菜单载荷残留的 RAM funnel hook。下一次测试前必须拔电池
  ≥10 s，复测仍出现则读 postboot1 漏斗/字面量字节。
- **冷启动复测已通过**：`verdict=HOOKED-THEN-RELEASED why=0`、`stub=48`、
  `frames=131 suppressed=130 passed=1 held_ms=5093`；洋红约 5.09 s 自动恢复。证据
  `out/hwlogs/20261210/DISPHOLD-HOOKED-THEN-RELEASED-2026-12-10T18-05-45.HOOKDRAW.LOG`
  （670 B，`6be929fc…`）。先前的 `why=0x21` 是残留 RAM funnel hook，不是底包问题。
- debug E1B 包 `GX9LDR_NAVV4_DEBUG.BIN`（231,440 B / `92c9d542…`）只写出
  `GX9E1.TXT`，`E1B/E2` 均缺失；同一轮相机首次插入报“卡已满”，重插才正常。离线
  `payload_seal.py verify` 对 debug 和原 `1cda2a30` 均 PASS，`loader_status`
  `{open_rc,bytes_read,ret,tries,user[4]}` 字段正确。E1-only 是**卡写入/挂载异常**，
  不能据此判断 seal/init_mem。停止在该卡上继续做载荷结论；换已知好卡/卡套后再测。
- 相机首次插卡间歇报“重新插入 SD 卡/换一张卡”，在相机内格式化后仍出现；优先怀疑
  microSD 卡套/金手指/卡座接触，不能再用同一轮无日志结果判断菜单载荷。
- 卡上照片已备份：`<项目区>\_card_backup_2026-12-10`
  （72 files / 955,285,122 B）。

### 15.4 当前卡与下一步

- 当前 SD 卡是 **128 GB TF + SD 卡套**，新卡，用户没有备用 SD；卡上有 debug E1 包，
  写入/挂载不可靠。**项目暂停在此，不再做硬件/载荷测试。**
- 下一步顺序：
  1. 重插/更换 TF 卡套、清洁金手指/卡座、直接读 microSD；
  2. 相机内格式化；连续写 canary/status 确认多个小文件可落地；
  3. 仍报“卡满/重新插入” → 2 GB 写读校验或经确认重分区 32 GB FAT32；
  4. 卡稳定后再做 gates-off `1cda2a30` 菜单测试。
- 全文与证据：[`out/analysis-novax9-rollback-2026-12-10.md`](../out/analysis-novax9-rollback-2026-12-10.md)。

---

## 16. 2026-12-11 中文菜单缺笔/方块：根因是可变字体字重，不是编码

**结论**：菜单中文的"乱码/错字/方块"不是 UTF-8/GBK 编码问题，也不是字形索引错位，而是
`NotoSansSC-VF.ttf` 的 `fvar` 把 **`wght` 轴默认值设成 100（Thin）**，而 `fontlib.py` 从不设置变体轴，
于是每个汉字都按最细字重光栅化；13–27 px 的细笔画量化成 4-bit 后整条笔画归零，真机上即缺笔/半字/空白块。

**证据（全部离线）**

- `fvar axes: [('wght', 100.0, **100.0**, 900.0)]`；`PIL truetype` 不设轴 = 取该默认实例。
- 包内 343 个字形与"同字体同字重的独立重光栅"**343/343 逐字段全等** → 生成链无错位。
- 同一字符集跨版本比较：F_ROW ink 中位数 12-08 `0.460`（正常）→ 12-10 上机 `0.292` → 修复后 `0.419`。
- 12-08 那个正常包**不是本 VF 生成的**（几何匹配在 wght 450–500 最高 51.8%）；VF 是 2026-12-09
  `0675aa9`（LUT 页）才进仓库的——回归从此刻开始。

**改动（只碰构建期字形，不碰载荷逻辑）**

- `port/gx9/cjk/fontlib.py`：新增 `cjk_font()`，把 CJK 面固定到 `NOVA_CJK_WGHT`（默认 300）；
  `cjk_face()` / `cjk_has_glyph()` 走它。静态 OTF 无 `fvar` 时 `set_variation_by_axes` 抛错即忽略。
- `port/gx9/cjk/verify_glyphs.py`：同步同一字重；`en.txt` 重复行（`Live LUT`）由"中止"改为"提示"。
- 新增 `port/gx9/navv4/test_navv4_cjk.py`（C1–C5：可加载、结构、UTF-8/ID、按字体覆盖、**字重 ink 下限**），
  并接入两个 `build_navv4*.sh`。
- **`i18n_pack.c` / `LANG_MAX` 未改**（wght=400 的块 68,288 B 会超 64 KiB；按决定取 300 = 61,488 B）。

**产物**

| 项 | 值 |
|---|---|
| 语言包 | `out/font-w300/NOVALANG.BIN`，61,540 B（block 61,488），sha256 `2a81ba206efcf5102157334c02ee2a3f5bf8000d0f3e8bce6d7e1baf2453cbd2` |
| 载荷 | **不变**：重建后仍 231,248 B / `88bac8f77471b15a61b157efdabeb713e6899c34fc377f5b16236a4b13e4f41e` |
| patch | `patches/gx9-nova-menu/0009-cjk-font-weight.patch`（必需）、`0010-cjk-regression-test.patch`（防回归） |
| 对照图 | `out/font-w300/side-by-side-menu-w100-vs-w300.png` |
| 说明 | `out/font-w300/README.md`；源码副本在 `tmp/cjkbuild/`（gitignore） |

**验证**

- `verify_glyphs.py`：343/343 全等、RLE 343/343 一致。
- `test_navv4_cjk.py`：新包 PASS；**修复前的上机包 7 项 FAIL**（5 项 ink + 2 项字重），证明测试有效。
- 全量 `build_navv4_local.sh` 通过，载荷 sha256 仍 `88bac8f7…`（见 §16 产物表）。

**未排除（需真机）**：wght=300 在 LCD 上的实际观感（比 12-08 的 ≈450–500 略细）；13 px F_XS caption 可读性；
`bx/by` 随字重 ±1 px 的基线对齐。若上机仍偏淡，再走 `NOVA_CJK_WGHT=400` + 提高 `LANG_MAX` 并重编载荷。

上机只需替换卡上 `NOVALANG.BIN`，`GX9LDR.BIN` 保持 `88bac8f7…` 不动；判据见 `out/font-w300/README.md` §6。

---

## 17. 2026-12-11 01:43 SD 实况：当前是 12:18 旧卡；13:40 N12 修复“退出后呼出”

- 当前 SD：`GX9LDR.BIN` = **1cda2a30**（12:06 构建、12:18 上机），`NOVAHOLD.CFG` 本轮结束
  已恢复为原 12:18 配置（`SETTLE=8000`、`FUSE=1 SAFE=1 IDGATE=1`，`49c70e89…`；
  trigger-only 保存在 `out/card-trigger-hotplug-2026-12-11/NOVAHOLD.CFG.sd-trigger-only`），
  `NOVALANG.BIN` 仍是 53,360 B 旧包。
- 12:18 日志 `SAFETY-GATES-1cda2a30`：`boot=1`、`composed=1`、`held_ms=1122`，
  无 `persist/reopen` 字段；图片里的“Fn2 退出后 AF/AE 无法呼出”就是这一版。
- 13:40 日志 `N12-KEYHOOK-88bac8f7`：`boot=2`、`composed=1`、`held_ms=1505`、
  **`persist=1 keyhook=0 kh_n=3105 reopen=4 reopenf=0`**；N12 常驻键钩子已上机通过，
  Fn2 退出后长按 AF/AE 可再次呼出。
- 01:37/01:43 旧卡日志：`gxld=0x38168`、`when=final`、`composed=1`、`waited=0`、
  `held_ms≈5.5 s`；菜单能合成，但载荷是旧版，且仍要“第二次重启+第一次拍照写卡”才触发。
- N12 卡包已备：`out/card-n12-lut-2026-12-10/`、`out/card-n12-lut-cjk-2026-12-11/`
  （N12 + LUT + w300）。**当前 SD 尚未换入**；恢复时先换 N12 卡，按“P/取景插卡”复测
  初次触发，再决定是否做 auto-boot loader。
- 本轮按用户要求先收手：不改 SD、不刷固件、不再上机。

---

## 18. 2026-12-11 用户纠正：初次触发回归发生在 novax9 之后；ROM BACKUP 已排除 EEPROM policy

- 13:40 时初次触发**正常**；12:18 和 13:40 同一张 `1cda2a30`/N12 卡都是“P/取景插卡→菜单”。
  问题是在 15:00 左右尝试 novax9、再回自己项目之后才出现。当前 SD 是旧卡不是原因。
- novax9 安装链：Step 3 用 service mode `ROM BACKUP (SD → DSC)` **写 EEPROM**
  （`0x03f1801a` policy=1）；Step 4 刷 1.6；其 Uninstall 明确要求把原始 `GX9F.TXT`
  写回 EEPROM 才算完全恢复。我们回滚只刷了 program，`eep_fix+0x1801A=0` 只是 program
  内镜像，不是 EEPROM 实际值。
- 原始 dump：`out/eep_dump/GX9F.TXT`（2026-12-06，FIX，`02240a40…`，word `0xc00d=0x0000`）。
- 下一步（未执行）：service mode `ROM BACKUP (DSC → SD)` 导出当前 GX9F/A/U，与原始 dump
  逐 word 对比；确认差异后，满电用 `ROM BACKUP (SD → DSC)` 写回原始 `GX9F.TXT`；
  只写 FIX，不盲写 ADJUST/UPDATE。写回后再按“P/取景插卡”复测初次触发。
- 若 EEPROM 恢复后仍晚触发，再做 auto-boot loader（`0x83F79020` + `acre_tsk` 任务重试读卡）。
  N12 修复的是“Fn2 退出后 AF/AE 呼出”，与初次触发是两件事。
- 本轮未写 EEPROM、未换载荷、未刷固件；SD CFG 已恢复 12:18 原配置（`49c70e89…`）。

### 18.1 2026-12-11 01:55 ROM BACKUP 实测（更新）

- `GX9F.TXT` 当前 `02240a40…` = 12-06 原始，**0 words 差异**；policy word `0xc00d=0x0000`
  （factory）。`GX9A.TXT` 当前 `546dffea…` = 原始，**0 words 差异**。
- **EEPROM policy/FIX 假设排除**：当前 policy 仍是 factory，不是 1。
- 只有 `GX9U.TXT` 变化：`3f78a284…` vs 原始 `9f7127c7…`，**111 words**；字符串偏移
  `0xb07e` 从 `SMFD4Q50` 变成 `SDSM128`，该区还含 `Info`/`Artist`/`User1..4`，
  更像 SD 卡/用户/更新元数据，不是 policy。
- 当前 dump 存档：`out/eep_dump/20261211/`。
- 用户确认：12:18/13:40 用的是**同一张 128 GB TF+卡套**；没有确定的 Step 2 pre-novax9 dump。
- 下一步：相机“重置设置”（复位前后各导一次 GX9U 对比）→ 换卡/FAT32（基线卡包
  `out/card-1cda2a30-baseline-2026-12-11/`）→ 仍不行再 auto loader。
  **不要写 GX9U/EEPROM**：UPDATE 区含卡/用户数据，盲写风险高。
- Step 2 dump 搜索（2026-12-11）：`<项目区>`、`<项目区>`、`<用户目录>`
  （Downloads/Desktop/Documents，深度 7）都没有 12-10 的 pre-novax9 `GX9F/A/U.TXT`；
  只有 12-06 baseline/latest/reset 和 12-11 current。项目记录
  `analysis-novax9-2026-12-10.md` §11.5 / `analysis-novax9-rollback-2026-12-10.md` §3.2
  说明实际路径是“项目签名重打包 + policy=1 仅 RAM”，**未执行 Step 2/EEPROM policy 写**；
  所以没有 Step 2 dump 是未执行，不是漏记。若用户单独做过，文件不在工作区。
- 2026-12-11 用户反馈：近期插卡没有“重新插入/卡已满”弹窗，卡套嫌疑下调；无多余 SD。
  `GX9U.reset.TXT` 与当前相差 710 words（比原始 111 更多），reset 是广谱改动且无菜单设置
  备份，**暂不做 reset**。下一步只做重插/清洁卡套；若不变转 auto loader/找 pre-novax9 dump。

---

## 19. 2026-12-11 card-only task 模型实验（上游 NOVA entry→task）

- 改动 `navanav.c`：`entry_pre()` 做 `payload_verify + init_mem()`（BSS/任务栈在建任务前清零）；
  `entry_after_init()` 保留原安装流程；新 `entry()` 只 `acre_tsk` 创建 **24 KiB 栈、priority 150**
  的任务，失败回退同步路径。**不刷固件、不写 EEPROM。**
- 构建：`FAST=1` + 仅跳过 `navanav.c` provenance；静态 **440/0**、store **38/0**、novahold
  3 套 PASS；产物 **232,492 B / `2292603d…`**，GX9S verify PASS（CRC32 `0xEF761CDB`）。
- 卡包：`out/card-task-model-2026-12-11/`（payload 232,492 B、NOVALANG 55,200 B /
  `2a48a366…`、GR-HI LUT、`NOVAUI.CFG`、task-test `NOVAHOLD.CFG`：`SETTLE=3000`、
  `FUSE=0 SAFE=0 IDGATE=0`、`PERSIST=0`、`LUTAPPLY=0`）。
- 源码/构建记录：`out/task-model-2026-12-11/`（`navanav.c.taskmodel`、`check_navv4.py.taskmodel`、
  `build-info.txt`）。
- 风险：card-only，不刷固件，最坏黑屏/卡死，拔卡/拔电池恢复；与 v6 / auto loader 的固件风险不同。
- 上机顺序：A 开机取景插卡；B 插卡冷启动；C 拍照写卡。A/B 出菜单 → task 解决 entry 时序；
  只有 C → 事件源仍未解决，再决定是否做 auto-boot loader。**2026-12-11 02:44 已写入 F:；
  旧卡根备份在 `<卡>/_pre_task_model_20261211/`；未刷固件/EEPROM。**
- **2026-12-11 02:45 上机结果**：行为仍一致，只有第二次开机第一次拍照写卡才触发；
  日志 `gxld=0x38C04`（新 payload）、`composed=1`、`waited=0`、`held_ms=5366`、`stub=48`。
  task 模型没有改变事件源；entry 时序不是瓶颈。下一步转固件 auto-boot loader 或继续定位
  卡插入/挂载消息，不再在 payload 的 entry/task/SETTLE 上继续试。


---

## 20. 2026-12-11 下午：hookmsg 事故救回成功（官方 1.5 原版）

- 方法：卡根官方原包改名 `MC282.upd`（`c08354c9…`，`0x0151`，官方签名）→ 拔电池 ≥2 分钟 → P 档
  → 三键 ↑（`AF/AE + PLAY + ↑`，`0x508`）冷启动 → AF 灯常亮 10–20 秒（门过、读包走通、
  卡在 program 启动前挂载，插卡不再崩）→ 回放 updater 读卡根 `GX9__V15.bin`（项目签名，
  program 官方原样 + program 内版本 `0x75`，包头 `0x175`）→ 弹更新 → 按「是」→ 约 25% 弹
  “请关闭相机然后重新打开” → 照做重启 → program 回到官方 1.5。
- 25% 提示是更新器写入阶段结束后的重启提示，不能单独当失败判据；novax9 那次的 25% 是
  “包版本与机身相同”，这次包版本高于机身，重启后写入已完成。
- service mode（`04DA:2370`）只读核对：`0x8407CF9A` / `0x8407D030` / `0x8407D06A` /
  `0x84758000` / `0x84759000` / `0x847E0000` / `0x03E9F000` / `0x83F60000`（= `51 01 51 01`）
  / 公钥块 `0x84622BAA` 全部与官方逐字节相同；policy `0x0000`。
- 结论：“软件层到头、需编程器”作废；不需要拆机。`0x510`（↓）在本机从未跑通，实际成功的是 ↑。
- 详见 `docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md` §10。

---

## 21. 2026-12-11 傍晚：开发基线恢复 + 事故复盘定稿

- **开发基线恢复（12-11 16:4x–16:5x）**
  - flash：刷入 `GX9_minimal_v154_signed.bin`（`669ca9d4…`，包头/program `0x0154`，项目签名）。
    service mode 先 `gx9_pubkey.py --apply` 写项目公钥（读回一致，63 字节变化）→ 不关机拔线
    → 插卡回放 → 弹更新 → 按「是」→ 25% 重启提示 → 照做。
  - service mode 只读 **8/8 通过**：`0x8407D030=21f6e6ff`、`0x8407CF9A=40f155fa`、
    `0x84758000` 全 FF、`0x83F79020=3cf2ccfe`、`0x83F7905E=02f099ff`、
    `0x83F60000=51015401`、`0x03E9F000=7fb588b0…`（152 B stub）、公钥块 `5457292f…`（官方）。
  - 卡：`out/card-n12-lut-cjk-2026-12-11/` 5 件套（`88bac8f7…` + w300 中文 + GR-HI）。
  - 真机：菜单呼出/隐藏 ✅、LUT ✅。`0x8407D030` 需拍照写卡触发（落点行为，非失败）。
- **复盘定稿**：`docs/rescue/POSTMORTEM-2026-12-11.md`（时间线精确到分钟、技术/决策根因、
  恢复决策树、五条教训）。核心结论：不是"软件路已尽"，而是把 v6 黑屏（program 死）的结论
  套到了 program 仍运行的场景；真正解法是让卡在 program 启动前挂载，消除"FS 未就绪"前提。
- **文档**：`docs/rescue/README.md` 增加恢复路径决策树；INCIDENT/RESCUE-PLAN/README 同步
  状态与路径；新增 `docs/flash/RESTORE-DEV-ENV.md`（从官方恢复开发基线的可复现步骤）。

---

## 22. 2026-12-11 晚：字体缺字修复 + LUT 回放门控（均上机通过）

- **字体 `?` 缺字**：LUT 页 help 文本被 `@font F_LG` 打包，但 `ui.c` 用 `F_SM` 绘制，
  导致 F_SM 缺 9 个字（自身彩级中的；即应）。修法：help 移入 `@font F_SM`、行标签移入
  `@font F_ROW F_XS`。F_SM 字形 32→41，block 61,488→59,792 B；语言包
  `adbf9eac…`（59,844 B）。F_SM ink 中位数 .480→.449，回归阈值 .455→.440（仍高于 w100 的 .433）。
- **LUT 回放**：A/B 对照确认回放走 `0x0403E07A`（alternate fixed image），与取景的
  `0x0403F322`（dispatcher）不同路径。修法：apply hook 按 LR 分流，固定图像路径把 section
  恢复 `mode/flags/value=0`；不新增局部变量（避开诊断载荷卡死过的栈问题）。
  上机：取景有 LUT、回放恢复原色；日志 `apcalls=1645 apbl=1553 apbw=92 apfix=92`。
- **触发**：已复现“插卡即出菜单”（无需拍照），与 12-08 行为一致。
- 产物：载荷 `d0b69c04…`（231,348 B）+ 语言包 `adbf9eac…`。
- 详见 `out/analysis-lut-playback-guard-2026-12-11.md`。

---

## 23. 2026-12-11 深夜：UI 焦点 + OSDOFF 真机结果（含花屏新问题）

- **通过**：进入编辑的焦点立即出现（`st.repaint=1` → swap 下一帧整页 recompose）；OSDOFF 菜单内生效，
  且呼出后未再覆盖（`nav_reopen` 补装 `osd_off_install`）；菜单下关机正常。
- **副作用（`SWALLOW=0` 的预期代价）**：菜单操作同时被相机接收（方向键/MENU 触发相机界面）。
  根治需按码过滤（`keyswallow.h` 记录过码 `4/8/0x10/0x400`，写码点未定位）。
- **新问题**：菜单打开时关机 → 再开机**花屏** → 拔卡重启恢复。
  推断原因：GX9 软开关**关机不清 RAM**，载荷与 swap hook 残留，下次开机钩子先于显示初始化接管。
  临时规避：关机前 Fn2 退出菜单，或开机前拔卡。根治：首次 swap 的就绪检测 / 关机清理。
- **待办**：① 按码过滤（P0）；② 花屏（P0）；③ 快门半按隐藏菜单（P1，需先确认半按码）；
  ④ `edit` 套件 6 项断言随 `st.repaint` 更新（P2）。
- 产物：`GX9LDR 5c0492ab…`（231,548 B）+ `NOVALANG adbf9eac…`，CFG `OSDOFF=1 SWALLOW=0`。
- 详见 `out/analysis-ui-focus-osdoff-swallow-2026-12-11.md`。


---

## 24. 2026-12-11 晚：状态同步（兄弟项目上游 navv19 + SD 实况归档 + 文档修正）

**兄弟项目 `gx9-nova-menu`**

- 我方分支 `f2b-lut-apply-hook`：工作树干净，32 个上游没有的提交（本线 navv4）。
- 上游 `origin/main` 已前进到 **`dcd6f37` = navv19 release**；与我方完全分叉（25 个我方没有的提交）。
  上游走的是 navv2→navv19 主线，不是 navv4 分支。
- navv19 已解决、我方仍欠的三件事：
  1. **钩子自举**（`idgate_check` 接受"原值或本飞行自己的钩子字"）：上次没正常退出留下的钩子
     不再拒掉下一次插卡，**不用拔电池**；野值仍 fail-closed。我方 `PERSIST=1` 仍需拔电池。
  2. **写日志落盘**：`p0/p9_commit()` 单出口、每次返回恰好落盘一次；每 200 帧周期重写
     `NOVAHOLD.LOG`（`when=final`）；成功 toast `Wrote OK`。我方 final 只在按 Fn2 时写。
  3. **白名单门控写**：navv18 起 13/38 行证明无副作用，2026-12-11 首次真机写验证
     （Color Space sRGB→AdobeRGB→sRGB，4/4）。我方 navv10 三卡从未上机。
- 上游其他能力：页 0/页 9 真读写真写、实时 3D LUT（navv13）、SMP 发布、选择性键 mute、
  零持久状态恢复模型（navv17 起 fuse 退役）、**921 断言**。
- 我方独有、上游没有的：
  1. **CJK VF 字重修复**（`NOVA_CJK_WGHT=300`）——上游 `fontlib.py` 用静态 OTF，不处理变体轴；
  2. **LUT 回放门控**（固定图像路径 `0x0403E07A` 清 section）——上游 `lut_hook.c` 只处理
     dispatcher 路径 `0x0403F31E`，无回放分支；
  3. **中文词条 221 行**（上游 `zh.txt` 136 行）。

**SD 实况归档**

- `<卡>` 实际运行：`GX9LDR.BIN 5c0492ab…`（231,548 B）+ `NOVALANG adbf9eac…`（59,844 B）
  + `SWALLOW=0 OSDOFF=1 PERSIST=1 LUTAPPLY=2`。
- 归档为 `out/card-ui-focus-swallow0-2026-12-11/`（含 18:36 `NOVAHOLD.LOG`）。
  旧卡包 `card-ui-focus-osdoff-2026-12-11/` 是中间版（`57c73978…` 231,528 B + `SWALLOW=3`），保留对照。
- 18:36 日志：`boot=13 when=final verdict=HOOKED-THEN-RELEASED held_ms=1613`、
  `apcalls=0 lutcalls=0 reopen=0` → 正常呼出→Fn2 退出，**未踩花屏路径**，也不能判 LUT 回放。

**文档修正**

- `README.md` §2/§6、`docs/status/GX9-交接文档-当前状态.md` §1、`out/README.md` 卡包表：
  `88bac8f7` → `5c0492ab`，并补 `57c73978` 中间版与吞键/花屏 P0 标记。
- `PROGRESS.md` §0 的"`88bac8f7` 已备待上机"改为指向 §22–§23。

**未做（有意）**：未改 SD、未刷固件、未写 EEPROM、未动上游仓库。

---

## 25. 2026-12-11 深夜：按码过滤的写码点已定位（纯静态）

- **推翻旧结论**：`keyswallow.h` 写"记录码 4/8/0x10/0x400 的写入者未定位，按码过滤只能是猜测"。
  实际写入点是 **`0x041B4F6C`**（record_writer），且过滤应放在**合并掩码层**，不需要 record 码映射。
- **输入链路**（全部字节级证据，链接地址 + 0x80000000 = dump 地址）：
  - `key+0x1E` → `0x841B57A2` → PLAY `0x100`
  - `key+0x20` → `0x841B57E2` → Fn1 `0x80000` / DISP `0x800` / AE `0x400` / `0x4000`
  - `key+0x22` → `0x841B5830` → UP `0x08` / DOWN `0x10` / RIGHT `0x20` / LEFT `0x40`
  - 参考值表在 flash `0x83F19000 + 0x1AE..0x1B4`，窗口 ±0x38..0x70
  - AE 另有范围映射 `0x841B60F8`：`adc-0x14B <= 0x70 → 0x400`
- **record 结构**（`0x062191F8` = key+0x50，0x54 B）：4 组 × 4 字段
  （`+0x00/10/20/44` 掩码，`+0x04/14/24/48` 新按下，`+0x08/18/28/4C` 按住，`+0x0C/1C/2C/50` 释放）。
  `should_publish 0x841B4F22` 检查 12 个字段；`publisher 0x841B4EE4` memcpy 0x54 + `msg_snd 0xE8001`。
- **写码点**：`0x841B4F6C` 尾部两条 `strd`（`0x841B4FEC`/`0x841B4FF0`）写全部 4 组字段；
  5 个调用点 `0x841B5438/544A/5458/5468/5478`，前四个是组 A/C/B，最后一个是命令键组 D。
- **按码过滤落点**：patch `0x841B4F6C` 入口，`r1 &= ~SWALLOW_BITS`；按 `r0 == record+0x44`
  跳过组 D。`SWALLOW_BITS = K_UP|K_DOWN|K_LEFT|K_RIGHT|K_MENU|K_FN2|K_AFAE|K_DISP|K_PLAY|K_DIAL`。
- **电源/快门**：电源拨杆状态在 `key+0x1B`（`0x7F094040` bit4）/ `key+0x1C`（`0x7F091000+0x10` bit2），
  **不进 record**；半按快门 `K_HALF=0x01` 显式放行。这解释了为什么按码过滤比 `SWALLOW=3` 整体 mute 安全。
- **未闭合**：5 张表的内容（运行时构建，初始化代码未定位，但不影响过滤）、全按快门的码、
  `0x4000`/`0x200` 两个未记录位、组 D 的位定义。
- 详见 `out/analysis-keycode-filter-2026-12-11.md`。**未改 SD、未刷固件、未上机。**

---

## 26. 2026-12-11 深夜：上游 navv19 可复用性评估（上游无新提交）

- **事实核查**：兄弟项目 `origin/main` 仍是 `dcd6f37`（navv19），无新提交、无 Releases、
  无新分支（`git ls-remote` + GitHub API 双重确认）。本次评估针对 navv19 里未细看的实现。
- **`mute_key2` 框架可用，但清除位置是错的**：
  - 可用：站点 `0x041B5C2C`（`bl 0x041B5150`）、thunk `0x03E9F0E4`（8 B）、
    "先调 builder 再清 record"、站点唯一性上下文、三态收养、fail-closed、写后回读、
    IRQ 锁 + SMP 写、释放不擦 thunk。
  - **错误**：`gx9_mute2_clear` 只清 `record+0x00`，而 `should_publish 0x841B4F22` 检查
    `+0x04/08/0C/14/18/1C/24/28/2C/48/4C/50`（不含 `+0x00`）；且 `+0x00` 是
    `record_writer` 的输入（上一帧掩码），清它会让下一帧所有按住键变成"新按下"。
  - 上游自己承认"记录首字的位布局不是我们测的"，且 navv19 卡配置 `MUTEKEY=0`（未启用）。
  - **正确做法**：清组 A/B/C 的 `+0x04/08/0C`、`+0x14/18/1C`、`+0x24/28/2C`，保留组 D。
- **`pix_guard` 是花屏正解**：`front_looks_like_pixels` 采样 front buffer，
  判全 0/全 FF/alpha 不合法/全同色；`pix_guard` 200 ms 重试、15 s 超时、超时 fail-closed。
  移植点 = 首次 compose 前（不是只在 install 里）。
- **`idgate` 收养**：`idgate_check` 接受"原值或本飞行自己的钩子字"，解决 `PERSIST` 拔电池。
- **写日志单出口**：`p0/p9_commit` 单出口 + 每 200 帧周期 `when=final`，解决"菜单下关机证据全丢"。
- **`cardgate`**：`GX9SAFE.TXT` 只读门控，唯一不会被自己写坏的门。
- **页 0/9 真读写 + 白名单**：高价值但工作量大，单独排期。
- 优先级：pix_guard → mute_key2 框架（改清除语义）→ idgate 收养 → 写日志 → cardgate → 页读写。
- 详见 `out/analysis-upstream-reuse-2026-12-11.md`。**未改 SD、未刷固件、未上机。**

---

## 27. 2026-12-11 深夜：navv19 五项复用全部落地（1596 断言全过）

- **pix_guard**（花屏正解）：`pix_guard.c/h` 新增，采样 front buffer 8 点，判全 0/全 FF/
  alpha 不合法/全同色；未就绪放行一帧重试，300 帧超时后 unhook。集成在 `hook_swap`
  首次 compose 前；CFG `PIXGUARD=`/`PIXRETRY=`；日志 `pix=/pixz=/pixo=/pixa=/pixu=`。
- **按码过滤**（吞键正解）：`keyfilter.c/h/.S` 新增，patch `record_writer` 入口
  `0x041B4F6C` → thunk `0x03E9F0E4` → `kf_entry`；在掩码层过滤且**只清组 A**
  （组 B/C/D 放行，避免位空间不同构误伤）；CFG `KEYFILTER=`/`MUTE_MASK=`；
  日志 `kf=/kfmask=/kffired=/kfcleared=`。
- **idgate 收养**（免拔电池）：`idgate_check` 加 `mute2_patch`/`key_patch`，接受
  "原值或本飞行自己的字"；`keyhook` 导出 `keyhook_patch()`。
- **写日志单出口 + 周期 final**：`log_emit(2)` 每 200 个被抑制 exchange 重写
  `when=final`，不锁 `logged_final`，真正按 Fn2 仍写更新的 final。
- **cardgate fail-safe**：`fuse_card_file_present` 改为只有 `-1`（open 失败）才算不存在。
- **cancel 残留修复**：`nav_cancel_edit` 总是单行重绘（去掉 "nothing changed 就 return"）。
- **测试同步**：`edit`/`v5` 套件 4 处 `st.repaint` 时序断言更新（compose 计数、cancel 重绘、
  NAV move 基线、单值行基线）。
- **构建**：全量 1596 条断言全过（442+406+38+419+167+124），产物 `233504 B / d80601d5…`。
- **归档**：`patches/gx9-nova-menu/0012-navv19-transplant-2026-12-11.patch`（普通 diff）。
- **上游问题文档**：`<用户目录>\Desktop\gx9-nova-menu-上游问题说明.md`（子代理生成，
  含 MUTEKEY 清错字段的完整证据链与修法）。
- **未上机**：SD 未换、固件未刷、EEPROM 未写。

---

## 28. 2026-12-11 20:34 写入 SD（待上机）

- 卡包 `out/card-transplant-2026-12-11/`：`GX9LDR d80601d5…`（233,504 B）+ `adbf9eac…` 中文
  + GR-HI + CFG `2c6c1866…`（`SWALLOW=0 KEYFILTER=1 PIXGUARD=1 PIXRETRY=300 PERSIST=1 OSDOFF=1`）。
- 已写入 `<卡>`：5 件套哈希逐项校验通过。
- 旧文件备份：`<卡>/_pre_transplant_20261211/`（`5c0492ab…` + 旧 CFG + 18:36 日志 + `GX9BOOT.RUN`）。
- FUSE 计数：`boot=13 fail=0 stage=2`，不会拒绝。
- 判据：`out/card-transplant-2026-12-11/README.md`（A 首次插入 / B 按码过滤 / C 电源快门 /
  D 花屏 / E 免拔电池 / F 周期日志）。
- **未刷固件、未写 EEPROM**。

---

## 29. 2026-12-11 深夜：上机 run1 的两个 bug 与修复（8fb217aa）

**run1 日志（`kf=0x51`）**：`verdict=HOOKED`、`pix=130`、`reopen=1`、`kh_n=1244`、
`kffired=0`、`kfcleared=0`。现象：Fn2 退出后 AF/AE 呼不出、OSD 不恢复、按键被屏蔽（快门仍可用）。

**bug 1：keyfilter 签名错，一个字节没写（`kf=0x51`）**

- `KF_ORIG` 抄了上游 `MUTE2_CALLEE_W`（那是 **`0x041B5150`** 的序言 `0x5FF0E92D`），
  但 `record_writer 0x041B4F6C` 的真实序言是 **`0x41F0E92D`**（`2d e9 f0 41`，
  `push.w {r4,r5,r6,r7,r8,lr}`，24 B）。
- `KF_NEXT_W` 只取了 2 字节（`0x00006804`），实际 4 字节是 `0xF04F6804`（`04 68 4f f0`）。
- `kf_entry` 重放的 `push.w {r4-r11,lr}`（36 B）也要改成 `{r4-r8,lr}`（24 B）。
- **"按键被屏蔽"不是 keyfilter 造成的**：`kffired=0` 证明 `kf_entry` 从未执行。

**bug 2：`nav_reopen()` 在键任务里 `dly_tsk(SETTLE=8000)`，卡死 8 秒**

- `nav_reopen` 调用完整 `install()`，而 `install()` 无条件 `dly_tsk(cfg.settle_ms)`。
- 这解释了"AF/AE 长按后仍在取景模式、按键无响应"——键任务被阻塞 8 秒。
- 修法：加 `st.reopening` 标志，重新呼出时跳过 SETTLE（显示已就绪）。

**顺带修 `port/gx9_lut.h` 的崩溃调用（上游作者 issue 反馈）**

- `gx9_ps_recalc_now(style_row, 0)` 的第二个参数是**输出块指针**，不是标量。
- 上游独立反汇编：`0x04003120` 会写 `[r1]`、`[r1+0x100]`、`[r1+0x106]`，传 0 = 写地址 0 = data abort。
- 改为 `static u32 out_block[0x108/4]`。该函数目前**没有调用者**，属预防性修复。
- 另：上游说 `settings+0xFB0` 不要写、`+0xFBC` bit6 不是触发位；免费触发器是菜单项
  `0x0032`（`writes=[]`，只调 `0x0413E53A`）。

**产物**：`233524 B / 8fb217aa…`，已写 SD（`GX9LDR.BIN`）。run1 日志备份在
`out/card-transplant-2026-12-11/NOVAHOLD.LOG.run1-kf51` 与 `<卡>/_pre_transplant_20261211/`。
**未刷固件、未写 EEPROM。**

---

## 30. 2026-12-11 深夜：run2 重启根因（kf_entry 破坏调用者 r4）与修复（2cfc792d）

- **run2 现象**：菜单加载后重启（`boot` 13→16），`NOVAHOLD.LOG` 未更新（停在 20:36）。
- **根因**：`8fb217aa` 修好了 keyfilter 签名（`kf=0x51` → 装上），但 `kf_entry` 在重放
  `push.w {r4-r8,lr}` 之前把 `r4` 设成了 filtered mask。重放的 push 保存的是 filtered mask，
  `record_writer` 的 `pop.w {r4-r8,pc}` 把它还给调用者 **`0x041B5150`**，而调用者的 `r4`
  正是 **record 指针** → 后续 `strd` 写错地址 → data abort → 重启。
- **修复**：`kf_entry` 在重放 push 前 `ldr r4, [sp, #0x10]` 恢复调用者 r4；
  反汇编验证 `c: 9c04 ldr r4,[sp,#0x10]`，且 `14: e92d 41f0 push.w {r4,r5,r6,r7,r8,lr}`
  与固件 `0x41F0E92D` 一致。
- **诊断**：日志新增 `kfsw=`（实际读到的站点字）、`kfnw=`（实际读到的邻居字）。
  下次若 `kf=` 仍非 0，可直接看出是哪一步不匹配。
- **产物**：`2cfc792d…`（233,696 B），已写 SD。
- **未刷固件、未写 EEPROM**。

---

## 31. 2026-12-11 深夜：run3 唤不起的根因（pix_guard alpha 判据）与修复（669f65e2）

- **run3 日志**：`kf=0`（keyfilter 终于装上）、`kffired=32`、`kfcleared=8`、`why=0x16`、
  `pix=301`、`frames=1`、`reopen=2 reopenf=0`、`verdict=HOOKED-THEN-RELEASED`。
- **根因 1**：`PIX_ALPHA_PCT=60` 是照 GX80 经验定的，GX9 的健康帧只给出
  `pixz=3 pixa=3 pixu=3`（8 个采样点里 3 个 alpha 合法 = 37.5% < 60%），pix_guard 永远判失败，
  301 次后超时 `unhook()`。
- **根因 2**：超时路径只 `unhook()`，没有释放 keyfilter/keyswallow/OSDOFF/LUT，
  所以菜单没了但按键仍被清、OSD 仍关着 —— 这就是"唤不起 + 按键被屏蔽 + OSD 消失"。
- **修复**：
  1. `PIX_ALPHA_PCT` 60 → 25（2/8），保留三个硬判据（全 0 / 全 FF / 全同色）。
  2. pix 超时路径补 `lut_release_all()` / `keyfilter_release()` / `keyswallow_release()` /
     `osd_off_disarm(1)`，再 `unhook()`。
- **产物**：`669f65e2…`（233,708 B），已写 SD。
- **未刷固件、未写 EEPROM**。

---

## 32. 2026-12-11 深夜：run4 可唤起但串键（只过滤组 A 不够）（495b505c）

- **run4 日志全绿**：`pix=0`（alpha 判据修复生效）、`kf=0`、`kffired=3684`、
  `kfcleared=84`、`reopen=1 reopenf=0`、`why=0`、`verdict=HOOKED-THEN-RELEASED`。
- **用户反馈**：隐藏后可唤起（`nav_reopen` 修复生效），但**按键屏蔽失效，菜单串键**。
- **根因**：`kf_filter` 只过滤组 A（`rec == KF_RECORD`）。发布给相机的 record 是 0x54 字节
  的整块，相机可能读任意一组，组 B/C 里的菜单位仍会被看到。
- **修复**：改为过滤组 A/B/C（`rec != KF_GROUP_D` 即过滤），保留组 D（命令键，
  电源/快门可能在其中）。组 B 的转盘 `1/2/4/8` 和 `0x200` 不在 `KF_DEF_MASK` 里，
  AND-NOT 不会误伤。
- **产物**：`495b505c…`（233,708 B），已写 SD。
- **未刷固件、未写 EEPROM**。

---

## 33. 2026-12-11 深夜：run5 白屏根因（ui_init 的 ui_ready 跨关机存活）（f07d5572）

- **run5 现象**：未串键（组 A/B/C 过滤生效），但菜单打开时关机再重启 → **取景画面一片白**，
  OSD 正常，只有 LCD 平面的图像异常。
- **日志**：`frames=31`、`reopen=0`、`apcalls=0`（LUT 未应用）、`lutst=0`、`pix=0`、`kf=0`。
- **根因**：`ui.c` 的 `ui_init()` 第一行是 `if (ui_ready) return;`，而 `ui_ready` 是 static，
  GX9 软关机不清 RAM，重启后仍是 1 → `ui_init()` 直接返回，`ui_page` 保持上次的页（可能是
  11 = LUT 页），`nav_mode` 可能还是 `MODE_EDIT`。`compose` 画这个页 → 白页；相机自己的
  OSD 叠加在上面，所以"OSD 正常、只有取景画面白"。
- **修复**：`entry()` 在 `ui_init()` 之后强制重置 `nav_mode = MODE_NAV`、`ui_set_edit(-1)`、
  `ui_set_page(0)`、`pix_guard_reset()`（`g.ok` 也是 static）。
- **产物**：`f07d5572…`（233,784 B），已写 SD。
- **未刷固件、未写 EEPROM**。

---

## 34. 2026-12-11 深夜：run6 白屏仍在 + 当前状态汇总（37010695，待验证）

**run6 现场（`2cfc792d` + 服务层修复）**

- 日志：`page=0`、`mode=NAV`、`pix=0`、`reopen=4`、`kf=0`、`apcalls=3002`、`when=final`。
- **白屏仍在**：菜单打开时关机 → 重启 → 取景画面全白，OSD 正常。
- 已排除 LUT：run5 的 `apcalls=0`、`lutst=0` 同样白屏。

**本轮修复（`37010695`，待验证）**

- 新发现：`ui_set_page(0)` 在 `p == ui_page` 时**直接 return**，不重建 `PG`；而 `ui_init()`
  又被 `ui_ready`（static，软关机不清 RAM）跳过。所以 `PG` 一直是上次航班的数据。
- 修法：`ui.c` 新增 `ui_reset()`（清 `ui_ready/ui_page/SEL/ui_first/ui_edit_row/ui_sel_mem`），
  `entry()` 里先 `ui_reset()` 再 `ui_init()`。

**累计已上机验证**

| 项 | 状态 | 证据 |
|---|---|---|
| keyfilter 组 A/B/C 过滤 | ✅ 未串键 | run5 用户反馈 |
| pix_guard | ✅ `pix=0`，花屏未复现 | run4/run5 |
| `nav_reopen` 隐藏后唤起 | ✅ `reopen=4` | run6 |
| idgate 收养（免拔电池） | ⚠️ 未单独验证 | — |
| 周期 `when=final` 日志 | ✅ | run6 |
| cardgate fail-safe | ⚠️ 未单独验证 | — |
| **关机重启白屏** | ❌ 仍在（本轮修 `ui_reset` 待验证） | run5/run6 |

**当前 SD**：`GX9LDR 37010695…`（233,868 B）。
**未刷固件、未写 EEPROM。**

---

## 35. 2026-12-11 深夜：run7 加载变快（5 s），白屏变花屏 + 发现 .bss 越界证据

**兄弟项目调研（`origin/main` 到 `f2b864e`）**

- 上游新增 5 个提交，含 **`navv20`**：LUT apply 两条入口都装上，relay 按 `lr & ~1` 分流
  （`0x0403E07A` 回放 → 恢复原厂 section；`0x0403F322` dispatcher → 正常写）。**与我们的
  LUT 回放门控同一方案**（我们 12-11 的 `611587e`，`apfix=92` 真机验证过）。它用手写 Thumb-2
  relay（零栈帧、不改 LR），比我们的更谨慎，可对照。
- **加载慢的答案**：上游卡包 `SETTLE=3000`，我们卡包 `SETTLE=8000`（代码默认两边都是 3000）。
  已把卡包改成 `3000`，真机 ~5 s 出菜单（原来是 10 s+）。
- 上游 `ui_init()` 与我们**一字不差**（同样 `if (ui_ready) return;`），没有 `ui_reset`。它
  "重启不出问题"很可能是没踩到这个组合（总在页 0 关机，或 `PAGE=` 非零让 `ui_set_page` 真重建）。

**run7 结果**

- 加载 ~5 s ✅；`ui_reset` 让白屏变成**花屏**（彩色竖条纹），OSD 正常、只有 LCD 平面异常。
- 日志：`page=0`、`mode=NAV`、`pix=0`、`reopen=4`、`kf=0`、`frames=75`、`composed=1`、
  `intact=9/9`、`w=1280 h=720 stride=5120 panelw=864`、`front=pshown=0x09A2C800`。

**新证据（关键）**

- 日志 `pixz=1214`，但 `pix_guard_zero()` 只可能返回 0..8（8 个采样点）。`sb_d` 输出正常，
  所以 `st.pixzero` 真的是 1214 → **`.bss` 存在越界写**，`pix_guard.c` 的 `g` 被外部覆盖。
- 怀疑同一个越界同时破坏了 `band_buf`（138,240 B）→ 花屏。已排除：`ui_init`/`PG`、
  `g_fill`/`g_band` 的裁剪（`eff()` 正确）、`g_present` 的 stride（与 `r.front` 一致）、
  `row()` 的 label/字体。
- 符号表已 strip，`llvm-nm` 拿不到 `band_buf` 与 `g` 的相对布局，下一步需要从 `.map` 或
  `readelf -s` 看。

**当前 SD**：`GX9LDR 37010695…` + `SETTLE=3000`。**未刷固件、未写 EEPROM。**

---

## 36. 2026-12-11 深夜：novax9 issue #4 调研（Muyky 的真机方案，与我们的差异）

**来源**：`hoangphi01/novax9` issue #4（"把 film LUT 接进 stills/JPEG 编码"）。
评论者 **Muyky**（`Muyky/gx9-film-test`）给出了真机验证的方案，并**明确引用
`FuchaZ/gx9-nova-lab#1`** 作为独立佐证。

**Muyky 的核心结论**

1. **全固件只有一个 LUT3D MMIO 漏斗**：`0x0403f31e`（`bl 0x0403e990`，opcode `0xfb37f7ff`），
   取景与 JPEG 共用。与我们的 `analysis-lut-section.md`（`fb 37 f7 ff`）完全一致。
2. **apply 序列**（`sec = image+0x14e4`）：
   - **不要覆盖 `sec+0x000`**（保留 unit 0/1）
   - **`sec[0x004] = 0x07`**（不是 0x05；0x05 跳过 luma Y 通道）
   - `*(u16*)(sec+0x006) = 0`、`*(u32*)(sec+0x008) = 7`
   - 复制 729×4 B 节点到 `sec+0x00c`
   - **`sec+0xb70` 写 8 字节单调 serial 签名**（`0x0423c628` 比较 per-unit `0x06359738[unit]`，
     **忽略 byte 3**；返回 1 → 硬件表上传）
   - 调原 `0x0403e990(sec)`
3. **回放**：`0x0403f31e` 把 LUT **烘焙进 JPEG**，回放读的是已烘焙的 JPEG，**不会二次分级**，
   所以 `gx9_lut_before()` **不检查** `0x05ec0b4c`；该字只用于 OSD HUD 门控
   （`0x1001` = live view，`0x3001` = playback）。
4. **SMP**：`0x043269a0` 只失效本地核；代码补丁要用
   `IRQ_LOCK(0x04326468)` + `DCCMVAC` + `ICIALLUIS` + `BPIALLIS` + `DSB` + `ISB` +
   `IRQ_RESTORE(0x041b1c30)`（与我们的 `smp_cache.c` 一致）。
5. **AF 半按闪烁（issue #5）**：把 live-view chip blit 移到 `0x047f9e0c`（`eglSwapBuffers` 内），
   **写到 uncached `OSD0/OSD1` at `0x19a2c800`/`0x19db0800` + `dsb sy`**。

**与我们现状的差异（可能关系到花屏）**

| 项 | 我们 | Muyky |
|---|---|---|
| LUT 回放 | 按 LR 分流（`0x0403E07A` 恢复原厂） | 不检查，回放天然不走漏斗 |
| 显示写入地址 | `0x09A2C800`（cached）+ `dcache_clean` | `0x19A2C800`（uncached）+ `dsb sy` |
| 签名 | （待查） | 单调 serial，byte 3 被忽略 |

**待查**：我们的 `compose` 写 `0x09A2C800` + `dcache_clean(0x0432688C)`，该函数是否含 `DSB`；
若不含，显示（uncached）可能读到未完成的写。

**未刷固件、未写 EEPROM。**

---

## 37. 2026-12-11 深夜：novax9 项目调研 + 给作者的提问草稿

- **novax9 项目**：GX9 专用 film LUT + 屏幕菜单，SD 卡加载，card-out = stock。
  其 `docs/DEVELOPER.md` 已把 Muyky/FuchaZ 的方案列为 "strongest current lead"。
- **关键文档**：
  - `docs/DEVELOPER.md` "Where to start"：capture pipeline 地址（`0x040513bc` / gate `0x04051a42`、
    stills builder `0x041c7e80` **HOT**、cmd3 `0x0425392e`、`0x074f2544` 是 expander 输出）。
  - `SAFE_RULE.md` §5：**不要写 display-compositor / OSD plane-enable / IBIS 寄存器**
    （会触发 boot/restart loop）——我们的 `OSDOFF` 可能踩线。
  - `code/`：公开骨架（`hook_skeleton.c`、`preimage.h`、`sim_check.py`、`build.sh`）。
- **提问草稿**：`out/question-to-novax9-2026-12-11.md`
  （6 个问题：apply 入口数量、OSD plane-enable 边界、软关机残留、`request+0xb70` 签名、
  HOT 判定、`0x19A2C800` uncached；附我们能回报的 4 项）。
- **未刷固件、未写 EEPROM。**

---

## 38. 2026-12-11 深夜：花屏根因——固件 dcache_clean 只到 DMB，缺 DSB（2f4ed003）

- **反汇编 `0x0432688C`（firmware `dcache_clean`）**：
  ```
  843268b4  e2844040  add r4, r4, #64
           ee074f3a  mcr 15,0,r4,cr7,cr10,{1}   @ DCCMVAC per 64 B line
  843268c4  f57ff05f  dmb sy                    @ ★ DMB，不是 DSB
  ```
  DMB 只保证访问顺序，不保证写完成。显示侧通过 **uncached 别名**（`0x19A2C800`）读同一块物理内存，
  CPU 的写必须在面板 latch 之前完成。Muyky 的真机笔记明确说 `dsb sy`——正是这个差异。
- **修复**：`plat_gx9.h` 是受保护输入（`check_navv4` 钉住 `nova_min` 副本，改它会让构建失败），
  所以在 `navanav.c` 里加 `nav_flush()` = `plat_flush()` + `__asm__ volatile("dsb sy" ::: "memory")`，
  替换 3 处显示相关 `plat_flush`（`compose_band` / `present_rect` / `blank_osd`）。
- **产物**：`2f4ed003…`（233,880 B），已写 SD。
- **未刷固件、未写 EEPROM**。

---

## 39. 2026-12-11 深夜：run8 绿屏现场（日志只有 final，无 install 节）

**现场（`2f4ed003` + `OSDOFF=1`）**

- 图 1：取景画面**均匀绿色**，OSD（P/STD./MP4 FHD60p/4:3 L/AFS/电量/±0/9999）**全部正常**。
- 图 2：相机**原生 Photo Style 菜单**正常显示（绿底）——相机 UI 平面正常。
- 日志（`boot=27`，164 帧，正常退出）：`verdict=HOOKED-THEN-RELEASED`、`why=0`、`pix=0`、
  `kf=0`、`kffired=2896`、`kfcleared=20`、**`apcalls=0`**、`osdreq=1`、**`osdarm=0`**、
  `osdst=0`、`osd0=0x10001`、`page=0`、`mode=NAV`。
- **日志只有 `when=final`，没有 `when=install`**——但这是**正常**的：成功路径（`V_HOOKED`）
  只在退出时写 `log_final()`，`log_entry()` 只用于 `V_REFUSE`/`V_PROBEONLY`。

**已排除**

| 嫌疑 | 证据 |
|---|---|
| LUT | `apcalls=0`，从头到尾没调用 apply |
| OSDOFF | `osdarm=0`（未 arm），`osd0=0x10001`（bit0=1，OSD 正常） |
| pix_guard | `pix=0`（首次通过） |
| UI 状态 | `page=0`、`mode=NAV`（`ui_reset` 生效） |
| 相机 UI | 图 2 原生菜单正常 |

**剩下的嫌疑**

1. **video 平面本身**：我们只写 OSD0（`r.front=0x09A2C800`，Muyky 的 uncached 别名是
   `0x19A2C800`），从不写 video 平面。绿色可能是相机自己的 video 管线未初始化。
2. **`compose` 未执行**：若 `st.composed` 或 pix_guard 在重启后阻止了首次 compose，OSD0 保持
   旧内容，video 透出。但 `pix=0` 说明 pix_guard 是通过的。

**待确认**：绿屏是"插卡开机后立即出现"还是"关机重启后出现"；重启后 `NOVAHOLD.LOG` 是否有
新的 `when=final`（说明载荷加载并运行过）。**未刷固件、未写 EEPROM。**

---

## 40. 2026-12-11 深夜：给 novax9 issue #5（AF 半按闪烁）的回复草稿

- **issue #5 内容**：应用 film 后，半按快门自动对焦时 live-view 短暂**拉伸/闪烁**，颜色一直正确；
  任何 LUT、focus peaking 开关、AFS/AFC 都一样；0.1.1 曾尝试修复但完全禁用了 film look，0.1.2 回滚。
  作者没有 AF 镜头，无法复现。
- **我们能提供的三层帮助**（草稿 `out/reply-to-novax9-issue5-2026-12-11.md`）：
  1. **Muyky 已在 issue #4 的附注里给出真机验证的解法**（`0x047f9e0c` inside `eglSwapBuffers`
     + 写 uncached `OSD0/OSD1` `0x19a2c800`/`0x19db0800` + `dsb sy`），但 issue #5 正文没有引用。
  2. **我们刚测到的 `DMB` vs `DSB` 陷阱**：固件 `dcache_clean 0x0432688C` 结尾是
     `f57ff05f dmb sy`（只排序不保证完成），写 cached 别名 + 显示读 uncached 时必须补 `dsb sy`。
  3. **`pix_guard` 思路**：按 buffer 内容（全 0/全 FF/全同色/alpha 不合法）门控重绘，
     把"画进了正在被 resize 的 buffer"变成"等一个 exchange"。
- **反向提问**：我们的绿屏（软关机后重启、OSD/原生菜单正常、`apcalls=0`、`osdarm=0`），
  问对方是否见过、哪个 `image`/`sec` 字段或平面需要在 `entry()` 重置。
- **未刷固件、未写 EEPROM**。

---

## 41. 2026-12-11 深夜：给 novax9 issue #5 的回复草稿（中文版，待确认）

**用户提供的关键实测**：我们的 LUT 管线**没有**半按对焦拉伸/闪烁的 bug，而且**一直用 AF 镜头测试**。

**草稿要点**（`out/reply-to-novax9-issue5-zh-2026-12-11.md`）：

1. **我们的 LUT 不靠每帧重绘**：写 section（`image+0x14E4`）+ 相机自己 apply（`0x0403F31E`），
   payload 不参与每帧合成 → 没有"重绘没跟上相机重合成"的时序窗口。
2. **判断**：novax9 的拉伸大概率不在 LUT 漏斗，而在 **overlay 重绘路径**（缓存了旧的
   `w/h/stride`，半按切换分辨率时拿旧值画）。
3. **转述 Muyky 在 #4 附注里的真机解法**：`0x047f9e0c` inside `eglSwapBuffers` + uncached
   `OSD0/OSD1` + `dsb sy`；issue #5 正文没有引用。
4. **我们刚测到的 `DMB` vs `DSB` 陷阱**：`0x0432688C` 结尾是 `dmb sy`，写 cached 别名时
   必须补 `dsb sy`。
5. **`pix_guard` 的 buffer 内容门控**：按内容判断能不能画，而不是按帧计数。
6. **反向提问**：我们的软关机重启绿屏（`apcalls=0`/`osdarm=0`，OSD 与原生菜单正常），
   问对方是否见过、哪个字段需要在 `entry()` 重置。
7. **边界**：不承诺实机测试；不公开密钥/flash/boot 细节。

**待办**：用户确认中文后翻成英文发布。

**未刷固件、未写 EEPROM。**

---

## 42. 2026-12-11 深夜：novax9 issue #5 回复定稿（删边界段）+ 新 issue 草稿（6 问 + 开源）

- **issue #5 回复**：删掉末尾"附：我这边的边界"整段（用户要求），其余保留：
  我们的 LUT 管线无半按拉伸（AF 镜头实测）、LUT 不靠每帧重绘、判断在 overlay 路径、
  Muyky 的 #4 附注解法、`DMB` vs `DSB`、`pix_guard`、反向提问绿屏。
- **新 issue 草稿**（`out/question-to-novax9-new-issue-zh-2026-12-11.md`），6 个问题：
  1. **软关机重启绿屏**（最紧急；`apcalls=0`/`osdarm=0`/`osd0=0x10001`/只写 OSD0）；
  2. **`0x0403f31e` 几条入口**（Muyky 1 条 vs navv20 的 `0x0403F7B6` 第二条）；
  3. **`request+0xb70` 完整字节布局**（byte 3 被忽略的坑）；
  4. **HOT 判定标准**（我们的 `0x041B4F6C` 每键 tick 一次算不算）；
  5. **cached vs uncached**（`0x09A2C800`+DMB vs `0x19A2C800`+DSB）；
  6. **NOVAX9 开源计划**（film engine/菜单层是否会开源；若不，能否公开 `sec` 字段 spec）。
- 附"我们能回报的"4 项（LR 分流实现、`record_writer` 调用图、键位表、`pix_guard`/`OSDOFF` 数据）。
- **待办**：用户确认中文后翻英文发布（两个文档）。
- **未刷固件、未写 EEPROM。**

---

## 43. 2026-12-11 深夜：novax9 独立 issue 合并版定稿（中文，待翻译）

- **合并版**：`out/issue-to-novax9-merged-zh-2026-12-11.md`（把 #5 回复与 6 个问题合成一个 issue）。
  结构：**一、我们能帮上的（#5 半按拉伸）→ 二、我们想请教的六件事 → 三、我们能回报的**。
- **优化点**：
  1. 帮助在前、提问在后，读起来是互助而不是索取；
  2. 去掉两份草稿间的重复（DMB/DSB、cached/uncached 各只出现一次）；
  3. 1.3 的"overlay 缓存旧 geometry"明确标为**判断**而非实测；
  4. 2.1 绿屏放在提问第一位（最紧急）；
  5. 2.6 开源问题分三问（计划 / 时间表 / 契约 spec），并明确"理解安全顾虑，没有压力"。
- **保留**：两份旧草稿（`reply-to-novax9-issue5-zh-*`、`question-to-novax9-new-issue-zh-*`）
  作为历史，以合并版为准。
- **待办**：用户确认后翻英文，作为一个独立 issue 发出。
- **未刷固件、未写 EEPROM。**

---

## 44. 2026-12-11 深夜：三条线的加载架构对比（父项目 / novax9 / 我们）

**父项目（GX80，`DEVELOPERS.md` 5.1）**

```
firmware（一次性：接受项目签名 + SD loader v6）
  └─ 每次卡挂载：加载 a:\GX80LDR.BIN 到 0x800000，验证 GXLD 头，跳 +8
       └─ nova_entry()：等待 UI app 1 / live-view mode 0x18 / postboot1 present / 稳定 0.6 s
```

**novax9（GX9，`DEVELOPER.md` "How NOVAX9 loads"）**

```
firmware（一次性：policy 0x03f1801a 00->01 + 0x0407d06a 的 bl 重定向到 0x047e0000）
  └─ loader（352 B，0xFF slack）读 a:\GX9LDR.BIN 到 0x04758000，验证 GXLD，跳 +0x0C
       └─ 引擎装 0x0403f31e（capture/live）+ 0x041b5c12（key-scan）
```

**我们（GX9，`navv4`）**

```
firmware（一次性：0x8407D030 的 bl -> stub 0x03E9F098）
  └─ stub（48 B，官方 loader slot 的 padding）-> blob 0x84758000 -> payload 0x00A13000
       └─ entry() 装 FUNNEL（swap）等
```

**关键差异（结构性）**

| 项 | 父项目 | novax9 | 我们 |
|---|---|---|---|
| payload 链接地址 | `0x800000` | `0x04758000` | **`0x00A13000`** |
| B.W 从 hook 可达 | ✅ | ✅（7.2 MB） | ❌（~128 MB） |
| 需要 stub | 否 | 否 | **是**（`0x03E9F098`） |
| stub 位置 | — | — | **官方 loader slot 的 padding** |
| 每次启动重载 | ✅ | ✅ | ✅（但 FUNNEL patch 是 RAM 残留） |
| 等待就绪 | UI app 1 / mode 0x18 / postboot1 / 0.6 s | 未知 | `SETTLE=3000` + `WAIT` 轮询 |

**结论**

- 父项目与 novax9 都**不需要 stub**：payload 落在 B.W 可达区，loader 直接 `bl` 过去。
- 我们因为 payload 在 `0x00A13000`（离 postboot1 约 62 MiB），必须用 stub 中转；stub 又必须挤在
  官方 loader slot 的 padding 里，且要处理 `slot_is_our_stub` / `wipe_stub` / 与 OSDOFF/keyfilter
  共享同一段 padding 的边界——**这是"一读卡就重启"这类事故的结构性来源**（历史上 hookmsg 事故
  是另一条：`0x8407CF9A` 时机太早，已复盘）。
- **可选方向**：把 payload 直接链接到 `0x84758000`（novax9 用的落点，B.W 可达），去掉 stub 中转。
  代价是改 `nova_payload_gx9.ld` + 全量重新验证地址表与所有站点。
- 另一条：借鉴父项目的**等待就绪条件**（UI app 1 / live-view mode 0x18 / postboot1 / 稳定 0.6 s），
  比我们的 `SETTLE` 盲等更可靠。

**未刷固件、未写 EEPROM。**

---

## 45. 2026-12-11 深夜：给 novax9 的 issue v2（按已知加载架构重写）

- **v2 相对 v1 的变化**：读完 `DEVELOPER.md` 的 "How NOVAX9 loads" 后，删掉能自答的问题，
  新增两个真正缺的。
- **新增章节二**："你们的 loader map 改变了我们的三个判断"——对照表（payload 地址、B.W 可达、
  stub、每次重载），并明说我们怀疑绿屏来自"引擎重载但 RAM patch 残留"。
- **新增问题 3.6**：长按 DISP（`0x041b5c12`）与小药丸浮窗的绘制路径（是 `0x0403f31e` 还是另一个
  显示层 hook、怎么避免与相机重合成冲突、绘制频率）。
- **改写问题 3.1**：绿屏，新增"你们的 loader 在软关机唤醒时也会重跑吗"（结构性）。
- **改写问题 3.2**：`0x0403f31e` 第二条——用"你们只 guard 了一条"作为反向证据。
- **简化 3.7**：README 已说 "fully open-sourced in stages"，所以只问时间表 + 契约 spec。
- **保留**：一（#5 的实测与判断）、四（可回报五项，新增"纯 RAM vs loader 的踩坑记录"）。
- **待办**：用户确认后翻英文，作为一个独立 issue 发出。
- **未刷固件、未写 EEPROM。**

---

## 46. 2026-12-11 深夜：novax9 issue v3（去掉"读了他的项目"的表述）

- **用户要求**：文档里不提"读过他们的文档/测过他们的 build"。
- **v3 改动**：
  - 删掉"读完你们的 How NOVAX9 loads 之后"整段；
  - 章节二从"你们的 loader map 改变了我们的判断"改为**只讲我们自己的架构**（payload `0x00A13000`、
    B.W 不可达、stub `0x03E9F098`），对照表换成"我们 vs navv20"（公开信息，非 novax9 内部）；
  - 3.1 去掉"你们的 loader 在软关机唤醒时是否重跑"的因果铺垫，改为直接问绿屏；
  - 3.2 去掉"你们只 guard 了一条"的反向证据，改为陈述我们自己只确认了一条；
  - 3.6 去掉"我们测过你们的 build"，改为"听说你们的做法是……"。
- **保留**：一（#5 的实测与判断）、四（可回报五项）。
- **待办**：用户确认后翻英文发布。
- **未刷固件、未写 EEPROM。**

---

## 47. 2026-12-11 深夜：已向 novax9 发出独立 issue #6

- **URL**：https://github.com/hoangphi01/novax9/issues/6
- **标题**：`From an independent GX9 port: a data point for the AF half-press stretch, plus a few questions`
- **内容**（英文，7842 字符）：一、#5 的反向实测（我们的管线无半按拉伸，AF 镜头）；二、我们自己的
  架构卡在哪（payload `0x00A13000`、B.W 不可达、stub `0x03E9F098`、对照 navv20）；三、七个问题
  （绿屏、`0x0403F31E` 第二条、`request+0xB70` 布局、HOT 判定、cached/uncached、长按 DISP 与
  药丸浮窗、开源时间表）；四、可回报五项。
- **方式**：`gh issue create -R hoangphi01/novax9`（`gh` 已登录 `FuchaZ`，scopes 含 `repo`）。
- **英文稿**：`out/issue-to-novax9-v3-en-2026-12-11.md`；中文稿 `out/issue-to-novax9-v3-zh-2026-12-11.md`。
- **未刷固件、未写 EEPROM。**

---

## 48. 2026-12-11 深夜：项目状态汇总（当前事实）

**相机 / 固件**：开发基线 `0x0154`（`GX9_minimal_v154_signed`）：`0x8407D030 = 21f6e6ff`（卡钩子）
+ `0x03E9F000` 152 B stub；`0x8407CF9A`、`0x84758000`、`0x83F79020` 均为官方；公钥官方、policy `0x0000`。

**SD 卡（F:）**：`GX9LDR 2f4ed003…`（233,880 B）+ `NOVALANG adbf9eac…` + GR-HI；
CFG `60a24278…`（`SETTLE=3000`、`SWALLOW=0 KEYFILTER=1 PIXGUARD=1 PIXRETRY=300 PERSIST=1 OSDOFF=1`）。

**已上机验证（本轮 navv19 五项复用）**

| 项 | 状态 | 证据 |
|---|---|---|
| keyfilter 组 A/B/C 过滤 | ✅ 未串键 | run5 用户反馈 |
| pix_guard | ✅ `pix=0` 首次通过 | run4/5/7 |
| `nav_reopen` 隐藏后唤起 | ✅ `reopen=4` | run6 |
| 周期 `when=final` 日志 | ✅ | run6 |
| 加载速度 | ✅ ~5 s（`SETTLE=3000`，原 10 s+） | run7 |
| `nav_flush` 补 DSB | ✅ 花屏消失（变绿屏） | run8 |

**未解决**

- **软关机重启绿屏**：OSD 与相机原生菜单正常，只有 video 平面绿；`apcalls=0`、`osdarm=0`、
  `pix=0` 已排除 LUT / OSDOFF / pix_guard；怀疑与"引擎重载但 RAM patch 残留"或 video 平面初始化有关。
- `pixz=1214`（`pix_guard_zero()` 只可能 0..8）指向 `.bss` 越界写，待定位。
- idgate 收养、cardgate fail-safe 未单独上机验证。

**外部**

- 已向 novax9 发独立 issue #6：<https://github.com/hoangphi01/novax9/issues/6>
  （#5 的反向实测 + 七个问题：绿屏、`0x0403F31E` 第二条、`request+0xB70`、HOT、cached/uncached、
  长按 DISP 与药丸浮窗、开源时间表）。
- 三条线加载架构对比：父项目（`0x800000`）与 novax9（`0x04758000`）的 payload 都在 B.W 可达区，
  **不需要 stub**；我们的 payload 在 `0x00A13000`，必须用 `0x03E9F098` 中转——这是"一读卡就重启"
  这类事故的结构性来源（见 §44）。

**下一步**：等 novax9 回复；或先做 B（验证 `0x05EC0B4C` 的 live view/playback 语义，替换 `SETTLE` 盲等）。

**未刷固件、未写 EEPROM。**

---

## 49. 2026-12-11 深夜：与兄弟项目的开发基线核对（只读）

**三方基线（本次核对后的实际状态）**

| 项 | 固件实验室（本仓库） | 兄弟工作树 `gx9-nova-menu` | 上游 `origin/main` |
|---|---|---|---|
| 分支/提交 | `main @ d6397b7`（clean） | `f2b-lut-apply-hook @ 53eaf34`（clean；代码基线 `aef61b9` + 报告 `53eaf34`） | `60c451a`（navv21 + navv24） |
| 源码目录 | 只存文档/补丁/工具 | `port/gx9/navv4/` | `port/gx9/navv2x/` |
| 卡载荷 | `2f4ed003…`（233,880 B） | `out/GX9LDR_NAVV4.BIN` = `2f4ed003…` | `artifacts/GX9LDR_NAVV21/24.BIN` |
| 关系 | — | 与上游从 `18e93af` 分叉；本地多 17、上游多 31 | — |

- **基线已固化**：兄弟工作树原来的 18 项 dirty 改动已提交为 **`aef61b9`**（`4982318` 之上），
  工作树 clean；`git apply -R --check patches/.../0012-...patch` 在该 commit 上仍返回 OK，
  证明 `0012` 与基线逐字一致；产物 `2f4ed003` 与 `out/card-transplant-2026-12-11/` 一致。
- 12-10 的 blocker 报告单独提交为 `53eaf34`，不与代码基线混在一起。
- **不能直接 rebase 上游**：上游走 `navv2x/`，我们走 `navv4/`，源码树不同；只能特性级移植。
- 本次文档改动：`README.md` §6、`patches/gx9-nova-menu/README.md` 头部与 0012 段。
  兄弟仓库只做了上面两个本地提交（未 push）；**未改 SD、未刷固件、未写 EEPROM**。

**用户反馈**：同一套 NOVA 菜单，兄弟项目那边实机测试无 bug，**菜单下重启无花屏**；我们的
`2f4ed003` 在 run8 出现软关机重启绿屏。以下只列事实，不把推断写成结论：

| 事实 | 证据 |
|---|---|
| 兄弟 README 自述 navv4“**尚未真机验证**”；真机通过的是 12-08 的 v3 菜单与 12-10 的 `1cda2a30`（闸门日志） | `port/gx9/navv4/README.md` §闸门；`reports/2026-12-10-1.53-menu-blocker.md` |
| `2f4ed003` 比 `1cda2a30` 多：CJK w300、LUT apply、`PERSIST=1`、`OSDOFF=1`、pix_guard、keyfilter、idgate 收养、周期 final、cardgate | `patches/.../0011`、`0012` |
| run7 日志 `pixz=1214`、`pixu=1214`，而 `pix_guard_zero()` 只可能返回 0..8 → 采样计数越界，指向 `.bss` 写坏 | `out/card-transplant-2026-12-11/NOVAHOLD.LOG.run7-flash` |
| run7 同时 `persist=1 keyhook=0`、`osdarm=0`、`composed=1`；绿屏时 OSD/原生菜单正常，只有 video 平面绿 | 同上；README §2 |
| 固件基线不同：我们 `0x0154`，兄弟 12-10 的 blocker 记录是 `0x0153` | 本仓库 §48；兄弟 blocker 报告 |

**待确认（用户掌握）**：“兄弟项目实机无 bug / 重启无花屏”对应的是哪个构建与 CFG
（v3？`1cda2a30`？`2f4ed003`？是否 `PERSIST=0/OSDOFF=0`）。这决定下一步是对照二分还是修移植缺陷。

**下一步候选**

1. **最小对照**（不改代码）：同卡只改 CFG，依次关 `PERSIST`、`OSDOFF`、`PIXGUARD`/`KEYFILTER`，
   定位绿屏是否由本轮新增项触发。
2. **修 `pix_guard` 越界**：`pixz/pixu` 超过 8 本身就是硬证据；先查结构体/`.bss` 布局与
   `pix_guard_zero()` 的计数域。
3. 若 1/2 都不解释：对比兄弟 12-08 v3 与 `2f4ed003` 的显示路径（funnel/compose/`nav_flush` DSB）。

**未刷固件、未写 EEPROM、未改 SD。**

---

## 50. 2026-12-11 深夜：准备上游 navv21 真机测试卡（未写卡）

**来源**：`gx9-nova-menu` `origin/main @ 60c451a` 的 `artifacts/GX9LDR_NAVV21.BIN`
（247,500 B / `b72f4d11…`），原样未改。上游自述 navv21 **offline only、从未上真机**。

**卡包**：`out/card-upstream-navv21-2026-12-11/`（5 件套，`card-*` 按 .gitignore 不入库）：

| 文件 | 大小 | 来源 |
|---|---:|---|
| `GX9LDR.BIN` | 247,500 B | 上游 artifacts，原样 |
| `NOVAHOLD.CFG` | 394 B | mk_cards 的 CFG 模板（`LUTHOOK=1 LUTPROBE=0`、`SETTLE=3000`、`MUTEKEY=0`） |
| `NOVALANG.BIN` | 75,008 B | `artifacts/NOVALANG_NAVV9.BIN`，sha256 等于 navv21 构建脚本的 `NOVALANG_SHA` |
| `NOVALUT.BIN` | 2,948 B | 按 navv13 README §5 格式重建（上游 `tools/gen_lut_bin.py` 未入库）；CRC 已校验 |
| `NOVAUI.CFG` | 133 B | `LUTSTR=2`（50%）+ 四个界面键 |

**兼容性核对（全部匹配）**：navv21 `idgate` 接受 `IDG_FWVER_154 = 0x0154`、
`IDG_LOADER_HOOK = 0xFFE6F621`（我们的 `21 f6 e6 ff`）、`IDG_SWAP_ORIG = 0xB5704A40`；
载荷落点 `0x00A13000`、status `0x03E9F100` 与我们烧的 152 B stub 同一套；
stub `PAYLOAD_MAX = 1 MiB`，247,500 B 远低于上限。

**验证**：`check_card_cfg.py` PASS、`payload_seal.py verify` PASS。
上游 `mk_cards` 的第三重 unicorn 启动校验缺未入库的 `test_applier_unicorn.py`
（上游 checkout 与本机都没有），**启动级只能上真机**。

**未做**：未写 `<卡>`、未刷固件、未改 EEPROM。测试步骤与回滚见卡目录 README。

---

## 51. 2026-12-11 深夜：navv21 测试卡回滚

- `<卡>` 已回滚到 `2f4ed003` 开发卡（7 文件，逐项核对：`GX9LDR 2f4ed003…`、CFG `60a24278…`、
  `NOVALANG adbf9eac…`、`NOVALUTS b80f55fa…`、`NOVAUI 66597508…`、`NOVAHOLD.LOG`、`GX9BOOT.RUN`）。
  备份目录 `<卡>/_pre_navv21_20261211/` 保留。
- **上游 navv21 的触发行为与本线相同**（用户真机观察）：菜单不是插卡即出，而是要第二次开机后
  **第一次拍摄/写卡**时才出现。原因是触发点由**固件** `0x8407D030` + 媒体 type 0/2 决定，
  与卡上跑哪份载荷无关；上游 navv21 与我们共用同一个 152 B stub。
- navv21 的 LUT strength / 日志判据未记录（本轮只确认触发行为）。
- **未刷固件、未写 EEPROM、未改 SD 卡内容（已还原）。**

---

## 52. 2026-12-11 23:24：run9 唤不起 + OSD 屏蔽的根因（pix_guard 误判）与修复

**run9 日志**（`2f4ed003`，`out/card-transplant-2026-12-11/NOVAHOLD.LOG.run9-23h24`）：

```
verdict=HOOKED pix=89 pixz=8 pixo=0 pixa=8 pixu=8 kf=0 kffired=1368 kfcleared=171
persist=1 keyhook=0 kh_n=1145 reopen=1 reopenf=0 osdreq=1 osdoff=1 osdarm=1 osd0=0x10001C40
frames=90 suppressed=109 passed=4294967277 composed=0 held_ms=3407
pixz=1865 pixo=0 pixa=2011 pixu=1865
```

- **AF/AE 唤出其实成功**：`reopen=1`、`reopenf=0`、`kh_n=1145`、`keyhook=0`。
- **菜单没画出来**：`pix=89`、`pixz=8`、`composed=0` —— 重开后首帧卡在 pix_guard，
  8 个采样点全零被判"缓冲未就绪"，一直不放行 compose。
- **OSD 被关**：`osdoff=1 osdarm=1`——重开时 OSDOFF 已重新 arm，而菜单没显示，
  所以只剩"OSD 被屏蔽"的观感。`osd0=0x10001C40` 的 bit0=0。
- **纠正 §35/§48 的“`.bss` 越界”**：日志里有两个 `pixz`。第一行（`pixz=8`）是
  pix_guard 的 8 点采样器；第二行（`pixz=1865`）是 navanav 的 **2048 点**采样器，
  健康帧本来就有约 91% 是零（`pixa=2011/2048`）。1865 在 0..2048 内，**不是越界**；
  §35 把第二行误读成 `st.pixzero`，`.bss` 越界结论作废。

**根因**：pix_guard 用 8 个等距点判"全零=未初始化"。GX9 健康帧约 91% 采样为 0，
8 点全零的概率约 47%；重开路径又没有 latch，于是重开后一直等不到"看起来像像素"的帧。

**修复**（兄弟仓库 `f2b-lut-apply-hook @ 883c970`）：

1. `PIX_SAMPLES` 8 → **64**：全零读数才真正意味着缓冲是空的。
2. `PG_FORCE_AFTER=8`：连续 8 次失败后**接受并 compose**，不再让过期读数把菜单藏住；
   `nav_flush()` 的 DSB 修复已消除花屏根因，`PIXRETRY` 仍在之后作为 fail-closed 路径。
3. `nav_reopen()` 里 `pix_guard_reset()` + `pix_guard_latch()`：重开时显示层已初始化，
   与跳过 `SETTLE` 同理。
4. `v4-edits.patch` 重算（hunk 仍 46）。

**验证**：FAST 442/0、38/0、124/0；**全量构建 PASS**（含 novahold 三套回归），产物 sealed
**233,928 B / `efe11a41…`**，FAST 与全量逐字节一致。卡包 `out/card-pixguard-fix-2026-12-11/`。

**未刷固件、未写 EEPROM、未写 SD。**

---

## 53. 2026-12-12 凌晨：菜单下重启白屏（run10）——显示路径，不是 pix_guard

**用户实测（`efe11a41` 修复卡）**

- 前四步（插卡→Fn2 退出→AF/AE 长按唤出→反复）全部正常，pix_guard 修复有效。
- **在 NOVA 菜单下关机重启**：取景白屏，相机其他功能正常；按回放会唤起 NOVA 菜单；
  菜单似乎只有首页和 LUT 页，左右键无法继续翻页。

**run10 日志**（`out/card-pixguard-fix-2026-12-11/NOVAHOLD.LOG.run10-restart`）：

```
verdict=HOOKED-THEN-RELEASED pix=0 composed=1 intact=9/9
front=0x09DB0800 back=0x09A2C800 pshown=0x09DB0800 pfix=2
page=7 pages=11 fullpage=7 pagesw=4
osdarm=0 osd0=0x10001C41 apcalls=0 lutst=0
```

- 载荷本身正常：`pix=0`（guard 首次通过）、`composed=1`、`intact=9/9`（我们写的 band0
  与 compose 时一致）、`front == pshown == 0x09DB0800`（扫描输出确实指向我们的 buffer）。
- 页模型与翻页也在跑：`pages=11`、`page=7`、`pagesw=4`、`fullpage=7`。
- `osdarm=0`、`osd0=0x10001C41`（bit0=1，OSD 正常）、`apcalls=0`（LUT 未参与）。
- **结论**：白屏不是 pix_guard、不是页模型，也不是我们的画面被覆盖（intact 完好）。
  这是 §39 绿屏同一条线：**软关机重启后取景的显示路径（video 平面/plane 选择）没有把
  我们的 OSD0 上屏；回放路径会重新初始化显示，所以菜单在回放里可见。**

**待确认**（一次 30 秒对照即可区分）：

1. 重启白屏 → 按回放 → 菜单出现 → 按左/右翻页 → 取卡看日志：
   - `pagesw`/`page` **增加** → 按键到达载荷、页在换，问题在回放模式的**重绘/上屏**；
   - `pagesw` 不增加 → 左右键在回放路径被过滤/没到载荷。
2. 回放里看到菜单后，按回放键切回取景：菜单是否消失、白屏是否回来（判断是“显示平面选择”
   还是“取景平面未初始化”）。

**下一步（§48 的 B）**：用 `0x05EC0B4C` 的 live view/playback 门控（低 16 位 `0x1001` =
live view、`0x3001` = playback，Muyky 真机笔记）替换/补充 `SETTLE` 盲等，或记录该字与
plane `sel/addr` 后再决定是否只在回放/就绪后接管。

**未刷固件、未写 EEPROM、未写 SD。**

---

## 54. 2026-12-12 凌晨：首页 Language 行只留中文（c810662e）

**需求**：首页 Interface 的语言选项只保留中文，其他语言不留。

**实现**（兄弟仓库 `f2b-lut-apply-hook @ 37d8c92`）：

- `V_LANG = {"Chinese"}`（`nav_pages_v4.c`）；`zh.txt` 新增 `Chinese = 中文`，
  中文卡显示「中文」，英文卡/无包时显示 `Chinese`（语言包按 FNV 查英文键）。
- `v_lang` 默认 0；`R_IFACE` Language 行 `cur = 0`。
- `ui.c` 的 `TW` 宽度表同步为一项（novahold 的 `tw=` oracle）。
- `ui_oracle.py` 同模型（一项、`Chinese`）。
- 语言包 59,860 B / `28811137…`。

**测试适配**（语言行是 intentional delta）：

- 页面/编辑/store 默认值 `[0,0,1,0]`；store 的 S2/S5 改为编辑 row 1（Menu style）。
- edit 的 E2/E7/E9 编辑 row 1；E5/E11/E12 断言 row 0 一项不可步进，循环测试覆盖 rows 1/2/3。
- K4（`KEYADDR=0 == novahold`）与 pages 的 `p1_is_navv2` 逐字节基线**跳过**：语言行
  有意与 novahold/navv2 不同；其余 oracle/交互测试保留。
- 页模型总数 417 → 398 values；navv4 trimmed 68 → 49。

**全量构建 PASS**：442/348/38/401/167/124 checks、0 failed；
产物 sealed **233,668 B / `c810662e…`**。卡包 `out/card-lang-zh-only-2026-12-12/`。

**已写 `<卡>`**（备份 `<卡>/_pre_lang_20261212/` = 上一张 `efe11a41` pix_guard 修复卡）。

### 54.1 2026-12-12 00:46：语言行的「??」修复

- **现象**：`28811137…`（59,860 B）语言包下，Language 行右侧和预览大字显示 `??`，只有预览列表
  的「中文」正常。
- **根因**：`Chinese` 条目落在 `zh.txt` 的 `@font F_SM` 分组里，只打包了 F_SM 的字形；
  行值用 F_MDB（借 F_MD）、预览大字用 F_LG，两者没有字形。
- **修复**：给 `Chinese` 前置 `@font F_MD F_LG F_SM`，重打包
  **60,520 B / `0dc32f42…`**；CJK 回归 PASS（80 strings / 344 glyphs）。
  兄弟仓库 `87509aa`。
- 卡包 `out/card-lang-zh-only-2026-12-12/NOVALANG.BIN` 已更新；**已写入 `F:`**
  （`0dc32f42…`，60,520 B；只换 `NOVALANG.BIN`，载荷仍 `c810662e`）。

**未刷固件、未写 EEPROM。**


---

## 53. 2026-12-11 23:5x：上游 novax9 回复已到 + 我们的 give-back 回帖 + LUT flags A/B 素材

**上游回复**（`#issuecomment-7625150449`，2026-12-11 23:21）要点：

- **3.7 兑现**：`docs/CAPTURE-LUT-SPEC.md`（6,458 B）已公开，覆盖单漏斗、两个 apply 调用者、
  `sec` 字段、`0x07` vs `0x05`、`+0xB70` 布局与比较器、HOT 规则，不含 key/源码。
- **3.2 确认**第二条 apply 是 `0x0403F7B6`（`b.w 0x0403E990`，`LR = 0x0403E07A`），回放/自动回看；
  并给出 UI mode 寄存器 **`0x05EC0B4C`：`0x1001` = live view、`0x3001` = playback**。
- **3.3** `+0xB70` 与我们 `sig_write()` 逐字节一致；验证法 = 纯 luma 负片表。
- **3.4** 我们的 `0x041B4F6C`（20–30 Hz）属 borderline，可容忍；硬禁 `0x04230a02`、`0x041c7e80`。
- **3.5** 他们写 cached + `dcache_clean`，承认 `dmb sy` 不足，将加 `dsb sy`。
- **3.6** 浮窗走独立 display-layer（VD/vsync 尾部），每显示帧一次；确认"缓存 geometry → 半按后
  stale"就是 #5 的成因。
- **3.1 绿屏**：没遇到同形态；建议查 plane-enable / `sec`/image 字段在 wake 时的半状态并在 entry reset。
- **开源**：约 35%，分阶段 + disclosure ledger；content key / signing key / engine 源码仍私有。

**我们的回帖**（英文，已发）：<https://github.com/hoangphi01/novax9/issues/6#issuecomment-7625639404>
（15,734 字符；中文稿 `out/reply-to-novax9-issue6-zh-2026-12-11.md`，英文稿
`out/reply-to-novax9-issue6-en-2026-12-11.md`）

- **Give-back 1**：`0x062191A8` 键结构位表 + 3 个 ADC 解码器 + AE 范围映射 + 电源不走 record。
- **Give-back 2**：`record_writer 0x041B4F6C` 调用图（record 4 组、12 个发布字段、两条 `strd`、
  5 个调用点）；附更正：只清 `record+0x00` 对 `should_publish` 无效。
- **Give-back 3**：`pix_guard` 判据 + 真机 `pix=0` + `pixz` 误读教训；`OSDOFF` 硬件数据。
- **Give-back 4**：插卡必崩事故复盘 + 三个 flash 路线 bug（前移崩、RAM 绕过失效、task 模型无效）。
- **向对方提问 9 条**（专攻 flash/loader）：`0x8407D06A` vs `0x8407D030` 的触发条件、FS 就绪检测、
  loader 返回路径与失败回退、`GXLD` 头、payload 超 ±16 MiB、增量包、policy 语义、
  **软唤醒是否重跑 loader / 是否 reset 显示状态**、落点安全检查清单。
- 纠正：payload 距离是 `0x0407D030 − 0x00A13000 = 0x0366A030` ≈ **54 MiB**（旧文写 62 MiB）。

**LUT flags A/B 素材**（待上机）：

| 文件 | 内容 |
|---|---|
| `out/lut-ab-2026-12-11/NOVALUTS.BIN` | 2,220 B，单表 `LUMA-NEG`（Y 反转、Cb/Cr 恒等），group 11 |
| `out/lut-ab-2026-12-11/README.md` | 上机步骤与判据表（`0x07` → 负片；`0x05` → 正常） |
| `tools/make_luma_neg_lut.py` | 可复跑生成器（黑/白/中灰/色度四角自校验） |

独立复核：`Y ladder [63,55,47,39,31,23,15,7,0]` 严格递减；`black (63,32,32)`、`white (0,32,32)`、
`mid (31,32,32)`、`chroma (31,63,0)/(31,0,63)`。

**未刷固件、未写 EEPROM、未改 SD 卡。**

---

## 55. 2026-12-12 凌晨：菜单内重启花屏（run11）——显示路径的 buffer 竞争

**现场（`c810662e` + 一项语言行）**：在 Nova 菜单里（LUT 页，`page=10`）关机重启，屏幕花屏
（彩噪声 + 部分内容），相机 OSD 部分可见。

**run11 日志**（`out/card-restart-settle10-2026-12-12/NOVAHOLD.LOG.run11-restart`）：

```
verdict=HOOKED-THEN-RELEASED pix=0 composed=1 intact=17/17
front=0x09A2C800 pshown=0x09A2C800 pfix=2 PL0 addr=0x19DB0800
osdarm=0 osd0=0x10001C40  (bit0=0, OSD 关着)
page=10 pages=11 reopen=3 held_ms=2990
```

- **我们的画面本身是好的**：`composed=1`、`intact=17/17`。
- **两个 buffer 的对不上**：entry 时 `pshown=0x09A2C800`（front），随后 plane 表指到
  `0x19DB0800`（back）；我们冻结/写 front，相机仍在另一个 buffer 上画 → 花屏。
- **OSD 未恢复**：`osdarm=0` 但 `osd0` 的 bit0=0，说明 disarm 后 OSD 使能位没有回到 1。
- 与 §39（绿屏）/§53（白屏）同源：软关机重启后的取景显示路径，不是菜单逻辑。

**零代码对照（已写 SD）**：`out/card-restart-settle10-2026-12-12/` 把 `SETTLE` 3000 → 10000，
只改 `NOVAHOLD.CFG`（`7aeeff85…`），载荷/语言包不变；旧 CFG 备份 `<卡>/_pre_settle10_20261212/`。

**下一步**：若 SETTLE=10000 仍花屏 → 做 first-flight warm-up（先放行 N 帧真实 swap 再冻结）
或按 §48 B 用 `0x05EC0B4C` 判 live view；若好了 → 只是初始化时机，需换更可靠的等待条件。

**未刷固件、未写 EEPROM。**

---

## 56. 2026-12-12 凌晨：SETTLE=10000 实验结果——第一次正常，第三次开机白屏

**操作与结果**（`c810662e` + `SETTLE=10000`）：

1. 第一次从 Nova 菜单重启：**正常**（10 秒等待足够）。
2. 第二次重启（第三次开机）：**白屏**；相机 OSD 正常；进入回放模式**也白屏**。

**run12 日志**（`out/card-restart-settle10-2026-12-12/NOVAHOLD.LOG.run12-settle10`）：

```
verdict=HOOKED-THEN-RELEASED pix=0 composed=1 intact=10/10
osdarm=0 osd0=0x10001C41  (bit0=1, OSD 正常)
page=0 pages=11 reopen=1 held_ms=847
front=0x09A2C800 pshown=0x09A2C800 PL0 addr=0x19DB0800
```

- 我们的画面在 buffer 里是完好的（`intact=10/10`、`composed=1`），OSD 也使能（bit0=1）。
- 白屏仍来自取景显示路径：entry 时 `pshown=front`，平面表随后指到 `back`；`PL0 addr=0x19DB0800`
  与 front 不同。回放这次也没有把画面救回来。
- `SETTLE` 10 秒**不足以根治**：第一次重启正常说明时机有影响，但多轮重启后仍失败，
  说明还有 RAM 残留/显示状态累积（或 plane 表与 EGL front 不同步）。

**已恢复日常 CFG**：`SETTLE=3000`（`60a24278…`）。10000 版备份在
`<卡>/_pre_settle10_20261212\NOVAHOLD.CFG.settle10000`。

**下一步**（按优先级）：

1. **按 PL0 表校正 compose 目标**：`rec_load` 目前信任 `RO_PLANE_TAB+0x0C`（EGL 记录），
   但日志里它与 `PL0 addr` 不一致；以平面表为准可能直接消除“写错 buffer”。
2. **first-flight warm-up**：entry 后先放行 N 帧真实 swap，再 compose/冻结，避免与相机初始化竞争。
3. `0x05EC0B4C` 的 live view/playback 门控（§48 B），替换 SETTLE 盲等。

**未刷固件、未写 EEPROM。**

---

## 57. 2026-12-12 凌晨：借鉴 navv22——统一释放 + 逐站点回读（abb33a24）

**来源**：上游 `origin/main @ 01af662` 的 navv22“一条释放路径 + 逐站点回读”。
我们的释放序列原先散在 5 处（pix 超时、预算耗尽、Fn2/BACK、两条 entry 拒绝）。

**实现**（兄弟仓库 `f2b-lut-apply-hook @ 5dc4ae4`）：

- 新增 `nav_release_all()`：释放 keyfilter / keyswallow / OSDOFF / LUT / keyhook 后，
  **逐个回读**：交换漏斗 `0x0480A442`、OSD applier `0x0407F9AA`、keyfilter 站点
  `0x041B4F6C`、keyhook 站点 `0x041B5C12`（半字对齐读）、thunk `0x03E9F0E4`、
  OSD 使能位 `+0x1CC`；**最后**才 `unhook()` 恢复漏斗。
- 不一致数记入 `g_rbad`，日志新增 **`rbad=`**。
- 5 处重复序列全部替换；checker 改为验证 REFUSE 路径经 `nav_release_all()` 释放 keyhook。
- `v4-edits.patch` 重算（46 hunks）。

**全量构建 PASS**：442/348/38/401/167/124 checks、0 failed；产物 **233,896 B / `abb33a24…`**。

**卡包**：`out/card-release-readback-2026-12-12/`（+ 语言包 `0dc32f42…`，`Chinese = 中文`）。
**已写 `<卡>`**（备份 `<卡>/_pre_release_20261212/` = 上一张 `c810662e` 卡）。

**待真机判据**：退出后 `rbad=0`、`osd0` bit0=1、`verdict=HOOKED-THEN-RELEASED`；
菜单内重启是否改善（若 `rbad` 非 0，日志直接指出哪个站点没还原）。

**下一步**：navv21 的 LUT 强度移植（`lut9.c` / `lut_str.c` / `lut_cfg.c` + LUT 页一行）。

**未刷固件、未写 EEPROM。**

---

## 58. 2026-12-12 凌晨：LUT 可调强度（f6efe704）

**兄弟项目 LUT 线（`origin/main @ 01af662`）**

- **navv13**：实时 3D LUT 的基础（`0x0403F31E` dispatcher，729 节点 section、签名）。
- **navv20**：apply 两条入口 `0x0403F31E`（dispatcher）与 `0x0403F7B6`（固定图像/回放）都装上；
  relay 按 `lr & ~1` 分流：回放路径把 section 恢复原厂（flags/value/mode=0），不写 `sec+0x000`。
- **navv21**：强度。`lut9.c` 逐字移植 `lutc.c:53-61`：
  `out = identity + s/100×(card−identity)`，6-bit、四舍五入；五档 0/25/50/75/100；
  100% 字节复制卡表；混合表 serial `(card & 0xFFFFFF) | ((0x4D+rung)<<24)`；
  持久化 `LUTSTR=` 写 `a:\NOVAUI.CFG`；`LUTHOOK=1` 才真写，`LUTPROBE=1` 只观察。
  全部 offline，从未真机。

**我们的移植**（兄弟仓库 `f2b-lut-apply-hook @ cdc35f5`）

- `nav_lut_img.c`：`g_lut_mix[2187]` + `g_lut_rung`（默认 4 = 100%）；
  `lut_effective()` 按同一公式混合（三重循环 + 常量除法，**无 `__aeabi_uidiv`**）；
  100% 直接返回卡表；签名 serial 带上 rung，固件会重载。
- `nav_pages_v4.c`：LUT 页第 2 行 **`LUT strength`**（0/25/50/75/100，默认 100%）。
- `navanav.c`：row 1 的 SET 确认调用 `nav_lut_set_strength()`；日志新增 **`lutstr=`**。
- `en.txt` / `zh.txt`：`LUT strength` / `LUT 强度`（F_ROW/F_XS；help 进 F_SM）。

**验证**：全量 442/348/38/**405**/**168**/124 checks、0 failed；
产物 sealed **234,352 B / `f6efe704…`**；语言包 **62,256 B / `ff9575e7…`**。
页模型变为 LUT 页 2 行、48 rows / 403 values。

**卡包**：`out/card-lut-strength-2026-12-12/`。**已写 `<卡>`**
（备份 `<卡>/_pre_lutstr_20261212/` = 上一张 `abb33a24` 卡）。

**已知边界**：强度目前只在 RAM，重启回 100%；`LUTSTR=` 持久化（`lut_cfg.c`）还没接。
强度只影响卡表路径，`Live LUT=Off` 时无效。

**未刷固件、未写 EEPROM。**

---

## 59. 2026-12-12：姊妹机型横向对比——"G85 内录 10bit"前提核实

**目标任务**：GX9 视频各规格解锁。先核实事前假设（"G85 已有人跑通内录 10bit / 偏门全开"）。

**器材（全部离线，未真机）**

- 新拿到 G80/G81/G85（`MC361`）、GX80/GX85/GX7M2（`MC262`）、GX8 的官方固件夹具；
  其中 **G80/G85 的 encMode=3 密钥已公开**在 `iampaulc/open-camera-firmware` 的 `keys.json`。
- 本机复跑解密，判据 = 目录内签名 SHA-256：**G80 OK=23 BAD=0**、**GX80 OK=24 BAD=0**、**GX9 OK=35 BAD=0**。
- ⚠️ 这些仓库 `decrypted_partitions/` 里 `flg=3` 的 `.bin` 是**密文抽取不是明文**，必须自己解密。
- GX9 夹具与本仓库 `firmware/GX9__V15.bin` **SHA-256 同一**（`c08354c9…`），用的是我们自己的官方包。
- 新增工具 `tools/lumix_unpack.py`（按机型字自动查密钥）+ `tools/test_lumix_unpack.py`（自检含端到端解密）。
  顺带修掉一个真 bug：机型字是 **NUL 结尾变长字段**，按 4 字节读会把 `MC262` 截成 `MC26`。

**结论（字节级，A）**

1. **G80/G85 与 GX80/GX85 的固件里 10bit 档位 = 0、HEVC 档位 = 0**；
   `postboot2` 里也只有 AVC 四件套（`avcC/avc1/mp42avc1/H264`），
   **没有** `hvcC`/`hvc1`/`mp42hvc1`/`H265`/`V-LogL`/`HLG`/`422`。
   GX9 的 `postboot2` **这七样全有**。
2. 两台姊妹机的 `v_quality` 档位集合**逐 id 完全相同（各 87 条）**，且**全部是 GX9 的 222 条的子集**；
   GX9 独有 135 条 = 102 个 10bit + 8 个 a6k + 12 个 c4k + 13 个高帧率/高码率。
   ⇒ 三台是**同一份档位词汇表的"完整版 / 裁剪版"**，10bit 一开始就是"高配机型的增量"。
3. 公开渠道也没有任何 G85/GX85 内录 10bit 的可复核实现；eoshd 的 BTM_Pix（GX80/85 WiFi-CGI hack，
   726 楼）原话是"命令能被接受只因为相机本来就能做"，**连 VLog 在他手上都是 `game over`**；
   唯一沾边的高规格记录是 **GX9 上跑到 200mbps HD**（不是 G85、不是 10bit）。
   ⇒ 用户看到的"G85 10bit"最可能是**外录（HDMI 4:2:2 10bit 到录机）被当成内录**。

**新发现的靶子形状（来自本仓库 `out/gx9_curmenu.xml` 的运行时求值结果）**

- 该快照当时 Rec Format = `mp4ed`；`mp4`/`mp4ed` 两个 8bit 族逐条摊开后：
  - `mp4` 族：`30p/25p/24p @100Mbps 4K`、`60p/50p@28M`、`30p/25p@20M`、`30p/25p@10M` 都是 `yes`；
    `a4k`、`4Mbps`、`24Mbps` 是 `no`。
  - `mp4ed` 族：**只有 `mp4ed_50p_100mbps` 一个 `yes`**，同族其余 21 条 8bit 全 `no`。
- ⇒ 判定粒度是**"逐条目（片门×帧率×码率）的资格位"**，不是位深/帧率/码率/当前格式，
  也不是"整族一刀切"；**10bit 没有被单独针对**，它只是和同族 8bit 一起被判 `no`。
- **国行 GX9 无 NTSC/PAL 可选项**（用户确认）⇒ S5 团队那条"改制式解锁"的路线对本机不适用，
  少一个未知量。
- 反直觉旁证：`videoformat_mp4hevc` 是 `yes`（格式能选），但 `mp4hevc_*_10bit` 三档全 `no`
  ⇒ **格式门与档位资格位是两个独立判定**。

**下一步（未做）**

- 离线：反汇编 `postboot5` 里 `no\0\0yes\0`（`0x2cf5c`）周边的三处 `yes` 指针表
  （`0x053E39CC` / `0x053E9B4C` / `0x053EA7D0`）与模板生成器（`0x053E1290`），反向找资格位的写入者。
- 真机（最低风险，纯 RAM）：先放行一个**被关的 8bit 档**（`mp4ed_24p_100mbps_4k`）录 5 s，
  把"资格位闸门"与"编码器位深能力"解耦；再试 10bit。
- 判据只认**产物文件 + 断电重启后回读**，不信菜单返回码（S5 的 `a6k` 会"返回 ok 却静默改容器"）。

**完整报告**：[`out/analysis-sibling-models-2026-12-12.md`](../out/analysis-sibling-models-2026-12-12.md)

**未刷固件、未改相机、未写卡。**

---

## 60. 2026-12-12 夜间（通宵离线）：档位资格位体系逆向

**范围**：全部离线静态分析（`postboot5` 明文 + capstone）。未真机、未构建、未刷写、未改二进制。

**核心成果（A：逐条反汇编可复核）**

1. **定位到判定函数 `0x53DCBFC`**：`(sb 子状态, r8 状态值, slot 档位编号) → "yes"/"no"`。
   内部先查表 `table = 0x08A97368`，`ldr.w r0,[r0,r4,lsl #2]`，**值必须 ∈ {1,2}**，
   否则直接 `"no"`；然后 `tbb [pc,sb]` 按 `sb` 散转；收尾 `slot==0x15A` 硬编码为 `no`。
2. **`yes/no` 转换器 `0x53EA6F4`**：`1`/`2` → `"yes"`，其它 → `"no"`。
3. **222 处调用零遗漏提取**：按 Thumb-32 `bl` 的 `imm24` 直接解码定位；
   顺带还原 `slot ↔ 档位名` **186 条**（`out/gx9_quality_slots.json`）。
   slot 区间 `228..390`；`10bit` 落在 **70 个 slot（275..389）**。
4. **`mp4hevc` 三模板是死模板**：`0x0542CAB5/CB05/CB55` 在整份 `postboot5` 里**零引用**，
   从未进入生成流程 → 走 HEVC 10bit 的成本高于 `mp4ed`/`mov`。
5. **表在 `postboot5` 内只读**：548 处读、**0 处写**；36 个 `str [rX,rY,lsl#2]` 候选写入点
   的基址**无一**是 `0x08A97368`；`program`/`postboot1`/`postboot2` 里该地址字面量 **0 处**。
6. **不在静态段表里**：`program` 头部 `0x83E80100` 的段装载表（每项 `{src,dst,size,0x03E800C8}`）
   最后一项是 `0x05431C14 → 0x089B4000, size=0x493C`；
   `0x08A97368` 距 `0x089B4000` 有 `0xE3368`，**超出所有装载项** → 只能是运行时代码写入。

**最接近真相的归因（B）**

`table[slot]` 是**主判别**，`sb`/`r8` 是次级条件。决定性证据：
`mp4ed` 族在 `gx9_curmenu.xml` 里**只有 `mp4ed_50p_100mbps`（slot 263..265）是 `yes`**，
而 `mp4ed_24p/25p/30p_100mbps_4k`（251..258）与 `*_c4k/a4k` 全 `no`，
这些条目的 `sb` 取值相同 → **唯一差别只能是表值**。

⇒ **只改 sb 不可能奏效；必须先改 `table[slot]`。**

**诚实标注的未完成项**

- 未定位 `table[0x08A97368]` 的**写入者**（已排除 `postboot5` 内与本轮静态段表）。
- 用 `sb` 单独拟合 `curmenu` 的 `yes/no` **不完整**（§4.3 已列出反例），
  说明还有未分离的因素（表值 / 第三条生成路径 / `r8` 动态取值）。
- 未确认编码器能否真出 10bit 流。

**下一步（按优先级）**

0. **真机只读取样** `0x089B4000..0x08AAC09C`，直接看 `table[275..389]` 的真实值（低风险，只读）。
1. 离线补 §4.3 缺口：查 `mp4ed_50p_100mbps` 那组"无 sb 记录却 yes"的路径。
2. 找表的写入者（`program` 里"段基址+偏移"的间接写）。
3. 真机：RAM 改 `table[mp4ed_24p_100mbps_4k]` = 1，录 5 s（8bit 先验，解耦编码器能力）。
4. 成功后再试 10bit slot。

**产出**：
`out/analysis-quality-slot-system-2026-12-12.md`（主报告）、
`out/gx9_quality_slots.json`（186 条 slot 映射）、
`out/repro-extract-quality-slots-2026-12-12.md`（复现说明）、
`tools/gx9_quality_slots.py`（提取工具，222/222 可复跑）。

**未刷固件、未改相机、未写卡。**

---

## 61. 2026-12-12 夜间：菜单内重启白屏——静态根因定位（TOCTOU）

**范围**：只读兄弟仓库源码 + 真机日志。未改代码、未构建、未写卡。

**根因（A）**：`rec_load()` 在 entry 时刻读一次 `RO_PLANE_TAB+0x0C` 定下 `front`，
`line 2524` 用它 compose 一次后 `st.composed=1` 并返回 `V_HOOKED`；
进主循环后**只有 `st.repaint` 置位才会重画**，而第一次 swap 时 `repaint=0`
⇒ **整场停在那张按 entry 快照画的画面上**。而相机随后仍在翻页。

**证据链（两份日志逐字段）**

```
rec=... idx=0 ... front=0x09A2C800 back=0x09DB0800 pshown=0x09A2C800 pfix=2   ← entry 时刻
probe=1 n=60 flips=11 dAB=0                                                  ← 之后 960ms 翻 11 次
PL0 out=0 sel=6 addr=0x19DB0800 sq=0x50 w=864 h=480                          ← probe 结束时真实上屏
```

- `0x19DB0800 & ~0x10000000 = 0x09DB0800 = back`（**不是 front**）⇒ 上屏的是 FB_A，我们画的是 FB_B。
- `dAB=0`：front/back 逐点相同 ⇒ **不能靠"比较内容"判断哪个在上屏**（这条对以后所有判断都适用）。
- `composed=1`、`intact=17/17`（run11）/`10/10`（run12）⇒ **我们画的 buffer 是干净的，只是不在屏上**。
- `osd0` 的 bit0 两次都白屏但取值不同（run11=0、run12=1）⇒ **OSD 使能位不是白屏的决定因素**（负面结论）。

**为什么 SETTLE 加深没用（B）**：`flips=11/960ms` ⇒ 平均约 87 ms 翻一次。
`SETTLE` 只是把"读快照"的时刻往后推，**不改变"读一次定死"的结构**，只换了个抽签时刻。
这解释了"第一次正常、第三次白屏"的随机性。

**修复（最小改动，一行）**：entry 收尾处补
`st.repaint = 1u;` —— 让**第一次真实 swap** 用当帧新鲜的 `r.front` 重画一次。
主循环 `line 1235` 本来就是 `compose(r.front, ...)`（当帧新鲜），
`line 1244` 也每帧 `st.front = r.front`；缺的只是"进循环后第一次重画"这一下。

**同时确认的冻结机制**：`*idxp = (u32)r.idx`（`line 1326`）把当帧 idx 原值写回，
相机认为交换已发生、不再推进 ⇒ 一旦画对 buffer，冻结就能保持住。

**给后续移植的建议**

1. 加 `st.repaint = 1u`（一行）。
2. **`dAB` 别再用作"哪个在上屏"的判据**（内容可能完全相同）。
3. **`SETTLE` 不要再加大**（3 s 足够；加大只是换抽签）。
4. 排查 `PL0 sel=6` / `out=0` 语义，为"直接信 PL0 选址"铺路。
5. **日志补一条**：compose 之后再读一次 `PL0 addr`，与 compose 目标并列打印——下次白屏一眼定位。

**顺带修正上一轮的一个措辞**：`mp4ed_50p_100mbps`（slot 263..265）并非"第三条生成路径"，
它的编号走的是循环变量 `r7`（`mov r2,r7` + `adds r7,r7,#1` 的批量模式），
`out/gx9_quality_slots.json` 里**已正确收录**（`at=0x053e1124/113c/116e`）。
`table[slot]` 是主判别的结论不受影响。

**完整报告**：[`out/analysis-restart-blank-rootcause-2026-12-12.md`](../out/analysis-restart-blank-rootcause-2026-12-12.md)

**未改代码、未构建、未写卡、未碰相机。**

---

## 62. 2026-12-12 夜间（续）：NOVA 菜单移植的接口盘点与两处修正

**范围**：只读兄弟仓库 `gx9-nova-menu/port/gx9/navv4` + 本仓库固件明文。未改代码、未构建、未写卡。

**分层盘点（A）**

| 层 | 状态 | 说明 |
|---|---|---|
| 页面数据 `nav_pages_v4.c` | ✅ | 纯数据；`NAV_MAX_PAGES 11`、`NAV_LUT_PAGE 10` |
| 绘制/交互 `navanav.c` | ✅ | 2536 行，真机可用 |
| 持久化 `nav_store_v4.c` | ✅ | ADOPT/COMMIT，写后回读 |
| **相机设置 `nav_camset.c`** | ⚠️ **骨架** | 3 个 setter，`verified` 全 0 |
| 崩溃保险 `fuse.c` | ✅ | 64 B + CRC32，fail-closed，ARM→READY |
| LUT / 按键 / OSD | ✅ | 均已真机验证 |

**三类修正（都影响后续判断）**

1. **`0x0612A410` 不是"静态缺口"**：它**不在任何镜像里**（`postboot5` 止于 `0x05570000`），
   `postboot5`/`program`/`postboot1` 里对它**零引用** ⇒ 它是**纯 RAM**，
   所以"扫工作副本找那 4 行"必须**真机 dump**，离线做不到。
   （`nav_camset.c` 的注释称其为"唯一剩余的静态缺口"，按地址归属应改判为动态。）

2. **不能用固件默认值验证 camset 偏移**：`eep_ow_a` 只有 **2% 字节非零**（3,862/131,072，
   首个非零在 `0x1FE`），`0x067`/`0x070`/`0x1D0` 三个字段处**全为 0x00**。
   ⇒ "偏移对"与"偏移错但碰巧是 0"**无法区分**，`verified` 必须保持 0，
   只能靠真机单字段差分。

3. **`INFO[]` 有一处陈旧数据**：`nav_pages_v4.c` 的 `INFO[]` 写 `{ "LUT", 1 }`，
   而 `PAGES[]` 的 `NA(R_LUT)` = **2**（`Live LUT` + `LUT strength`）。
   当前**零风险**（`nav_page_get()` 在 `ui.c`/`navanav.c` 里 0 次调用，`INFO[]` 很可能被丢弃），
   但以后用它取行数会在 LUT 页少画一行。修法：改成 `{ "LUT", 2 }`（一行）。

**最有价值的接续发现（A）**

`nav_pages_v4.c` 明确写着 Video 页"**Touches no camera state ... selecting a value only changes
what the row shows until a camera-state writer is wired**"。该页 8 行里有 4 行正是规格主线的东西：

| 行 | 值表 |
|---|---|
| `Hidden quality` | `Camera menu` / `FHD 60p/30p/24p 200M ALL-I` / `FHD ... 100M` / `FHD ... 50M` |
| `4K bitrate (experimental)` | `Camera (100)` / `125` / `150` / `200 Mbps` |
| `Open gate` | `Off` / `4:3 24p` |
| `4K 24p` | `Off` / `24.00p (crop)` / `23.98p full width` / `24.00p full width` |

⇒ **菜单外壳已现成，缺的只是"写相机"这一层**；
而这一层的靶子（`table[0x08A97368]` + `sb` 分支）昨晚已经定位到表与函数级。
**两条线在这里接上了。**

**camset 的三个已知 setter（此前未在 PROGRESS 记录，补上）**

| 页/行 | 块内偏移 | setter | 值寄存器 | 宽度 | 范围 |
|---|---|---|---|---|---|
| 2/1 Metering Mode | `0x070` | `0x04016008` | **r1** | halfword | 0..2 |
| 3/0 Focus Mode | `0x1D0` | `0x040265CC` | r0 | byte | 0..3 |
| 1/1 Picture Quality | `0x067` | `0x04026C78` | r0 | byte | 0..6 |

设置块基址推算：`0x03EAF000 - 0x0F000 = 0x03EA0000` ⇒ **`eep_ow_a` 运行时基址 `0x03EA0000`**。

**完整报告**：[`out/analysis-nova-port-interfaces-2026-12-12.md`](../out/analysis-nova-port-interfaces-2026-12-12.md)

**未改代码、未构建、未写卡、未碰相机。**

---

## 63. 2026-12-12 上午：部署 PROBE-1 诊断卡（白屏第 N 轮，改为"让相机自己说"）

**背景**：白屏/花屏已查 8 轮无果（§39/§53/§55/§56）。本轮不再猜，改为**纯诊断**。

**先纠正我自己上一轮的一个错误结论（重要）**

我曾在 `out/analysis-restart-blank-rootcause-2026-12-12.md` 里说
"`rec_load()` 只在 entry 读一次、之后不再更新 front，加 `st.repaint=1` 即可修"。
**这是错的**：`navanav.c:2484-2499` 在 `install()` 之后**本来就会重读** record。
⇒ "加 repaint"**不解决问题**，该方案已作废（原报告已标注修正）。

**已确认的硬事实（不再重复推导）**

- `reports/plane-present.md` §2.4/§2.6：`sel=6` → 平面表槽 0（即日志 `PL0`），
  `addr` 就是**图形/UI 平面源地址**；表基址 `0x05F8D890`，每槽 `0x44` B。
- 固件改平面源**只有两条路**：`0x47F2032` / `0x47F328C`，都在**显示模式建立/切换**时。
  **没有"每帧重设"的调用者** ⇒ 重启（= 显示模式切换）会重指平面源，这是最可疑的点。
- 两个缓冲间距 `0x384000` = `1280*720*4`，与 `FB_SPAN` 一致（同一块 UI 双缓冲）。
- `PL0 w=864 h=480` 是**面板可见平面**尺寸，不是 UI 页面尺寸（页面 720 宽 + 补边）。

**本轮部署的东西：PROBE-1（只加日志，零行为改变）**

`navanav.c` 三处改动（已同步进 `v4-edits.patch`，hunk 46→45）：

1. `st` 新增 `pl0_after / pl0_match / pl0_mis / pl0_x / pl0_first`；
2. compose 之后立刻读一次 `RO_PLANE_TAB+0x0C`；
   **并且此后每次 swap 都比对一次**（`st.composed` 为真时），记录"平面源跑到别处"的次数与首犯；
3. 日志新增 5 个字段：`pl0a=`（compose 后平面地址）、`pl0m=`（是否等于我们画的）、
   `pl0n=`（之后跑偏次数）、`pl0x=`（第一次跑偏时的地址）、`pl0f=`（第几帧跑的）。

**这张卡要回答的唯一问题**

> 冻结之后，相机有没有把 UI 平面源改成另一个 buffer？

- `pl0m=1` 且 `pl0n=0` → 平面没动，白屏另有原因（转查显示合成/EGL）
- `pl0m=0` → **compose 时就画错了 buffer**（`rec_load` 重读时机仍有问题）
- `pl0n>0` → **相机在冻结后偷偷改源**（`pl0x` 会指名改到哪，`pl0f` 指出第几帧）

**构建与部署**

- 产物 **234,556 B / sha256 `6719fe22d016a8acf79b69728ae13164ef63ecf9f49f04763a9b03fc3014e9eb`**。
- 构建 PASS（`payload_seal.py verify` PASS，CRC32 `0x60EEA95C` MATCH）。
- ⚠️ `check_navv4.py` 报 1 项 `size word == file size` FAIL ——**是过时断言**：
  封尾（`GX9S` 40 B）引入后，header 只计镜像不计封尾。旧卡（已验证的 `f6efe704`）
  同样是 `234,312` vs `234,352`（差 40），口径完全一致。**不影响上机。**
- SD 卡：`<卡>/GX9LDR.BIN` 已替换；备份在 `<卡>/_pre_probe1_20261212/`（旧 `f6efe704`）。
  CFG **未改动**（`SETTLE=3000 PROBE=1 INTACT=1 PIXGUARD=1`），保证只有一个变量。

**上机步骤（按用户实测行为修正，2026-12-12 10:45）**

> ⚠️ 我先前写的"插卡后要拍一张才出菜单"是**照抄 README 的旧说明，与用户实际体验不符**。
> 用户的实际行为是：**插卡、读完卡就出 NOVA 菜单**（无需拍照）。
> 事实澄清：
> - `0x8407D030` 位于**事件回调** `0x8407CF78` 内，**不是启动早期路径**；
>   地址表 §3.2 记录过实测：**不插卡开机 → 进正常界面 → 热插卡 → 载荷执行**，
>   说明该回调在显示初始化之后**仍会再次进入**；
> - 所以"插卡读完即出菜单"是**正常行为**，旧文档"必须拍照"的说法不准确（已更正）。
> 我只加了 5 个只读 `p_peek32` 与日志字段，**没有碰任何触发/落点逻辑**（`git diff` 可证）。

1. 插卡 → 等菜单出现（**按用户实际行为：读完卡即出，无需拍照**）；
2. 按 Fn2 退出菜单；
3. **在菜单里关机重启**（复现白屏/花屏的那个操作）；
4. 开机后把卡取出，读 `<卡>/NOVAHOLD.LOG`，看 `pl0a/pl0m/pl0n/pl0x/pl0f` 五个字段。

**未刷固件、未写 EEPROM。**

### 63.1 2026-12-12 10:45：用户指出一处事实错误（已更正）

**用户反馈**：他的实际行为是「**插上卡、读完卡就出现 NOVA 菜单**」，不是"要拍一张"。
并质问是否我把触发模式改掉了。

**核查结论（A）**

1. **我没有改任何触发逻辑**。相对基线 `cdc35f5`，改动只有 3 个文件：
   `navanav.c`（+26 行）、`v4-edits.patch`、`check_navv4.py`（1 行 pin）。
   `navanav.c` 的新增内容里 **`0x8407` / `loader` / `STUB_SLOT` / `FUNNEL` 关键字命中数 = 0**。
   产物层面：新旧 BIN 的 **entry 处指令逐字节相同**，只差 size word 与新增的 204 B 探针。

2. **是我把事实理解错了**。README/`docs/flash/RESTORE-DEV-ENV.md` 里那句
   "插卡后要拍照一张" — 依据是"`0x8407D030` 在媒体 type 0/2 分支内"。
   但 `docs/analysis/GX9-地址表-v0.md` §3.2 有更硬的实测记录：
   > 另一路线实测「**不插卡开机 → 进正常界面 → 热插卡 → 载荷执行**」，
   > 说明该回调在显示初始化之后**仍会再次进入**。

   `0x8407D030` 位于**事件回调** `0x8407CF78` 内，**不是启动早期路径**。
   所以"插卡读完即出菜单"是**正常且符合预期的**，不需要拍照。

3. **已更正**：`README.md` 的注意段、`PROGRESS.md` §63 的上机步骤，都改成了
   "插卡读完即出菜单（无需拍照）"，并注明旧说法不准确。

**教训**：我引用 `README` 的旧操作说明时没有回到底层证据（地址表 §3.2 的实测），
把"某个历史阶段的落点行为"当成了"当前必须的操作"。以后写操作步骤必须以
**最近的真机实测 + 地址表**为准，不以文档里的操作口决为准。

---

## 64. 2026-12-12 11:20：唤不起的根因找到（`navv22` 统一释放拆掉了常驻 keyhook）

**现象**：用户报告 `f6efe704`（LUT 强度版）**AF/AE 唤不起 NOVA 菜单**，此前 `c810662e` 可以。

**根因（A，逐行对照两个提交）**

`5dc4ae4`（navv22「一条释放路径 + 逐站点回读」）把原本散在 5 处的释放序列合并为
`nav_release_all()`，并在其中**无条件**调用 `keyhook_release()`：

```c
/* navv4/navanav.c:1109 nav_release_all()  ← f6efe704 用这条 */
lut_release_all();
osd_off_disarm(1);
keyhook_release();      /* ← 把键扫描站点的 bl 还原了 */
...
unhook();
```

而**能唤起的 `c810662e`（87509aa）两条正常退出路径都只做**：

```c
lut_release_all();
osd_off_disarm(1);
nav_persist();
unhook();               /* ← 没有 keyhook_release() */
```

`keyhook_release()` 会把 `0x041B5C12` 的 `bl` 还原成原厂指令
⇒ **`nav_keyhook_event()` 从此不再被调用** ⇒ `kh_armed` 永远停在 `unhook()` 写入的 0
⇒ AF/AE 长按无人接收 ⇒ **唤不起**。

**证据链**

| 版本 | 提交 | 正常退出是否释放 keyhook | 实测 `reopen` |
|---|---|---|---|
| `2f4ed003` | `883c970` | 否 | **1** ✅ |
| `efe11a41` | `aef61b9` | 否 | **1** ✅ |
| `c810662e` | `87509aa` | 否 | **1** ✅ |
| `f6efe704` | `cdc35f5` | **是**（经 `nav_release_all`） | **0** ❌ |
| PROBE-1 | +探针 | **是** | **0** ❌（`rbad=1`） |
| PROBE-2 | +探针 | **是** | **0** ❌（`rbad=0`，但 `kh_n=7`、`kh0=0`） |

**顺带解释 `rbad=1`（PROBE-1）**：`nav_release_all()` 先 `keyhook_release()`，
随后 `if (kh_site_word() != 0xFE48F7FFu) bad++` —— 这一步**本应通过**；
但 `osd_off_disarm(1)` 的 replay 在 `osd0` 上留下 bit0=0，命中
`if (cfg.osdoff && !(osd_off_shadow() & 1u)) bad++` ⇒ `rbad=1`。
⇒ `rbad` 与"唤不起"是**同一次释放的两个症状**，不是两个独立 bug。

**修复方向（未实施，需用户确认）**

`nav_release_all()` 里把 `keyhook_release()` 改为**只在真的不该保留时**才调用，即沿用
`line 2335/2341` 已有的条件：

```c
if (!cfg.persist && keyhook_armed()) keyhook_release();
```

即：**`PERSIST=1` 时正常退出不拆键钩子**（这正是 `c810662e` 的行为）。

**本轮已做：恢复到 `c810662e`**

- 恢复源：`<卡>/_pre_release_20261212/`（`reopen=1` 的实测备份）。
- 恢复后核对：`GX9LDR c810662e…`(233,668 B)、`NOVAHOLD.CFG 60a24278…`、
  `NOVALANG 0dc32f42…`(60,520 B，含中文 `Chinese`)、`NOVALUTS b80f55fa…`、`NOVAUI 66597508…`。
- 实验状态已另存 `<卡>/_pre_restore_20261212/`（PROBE-2 卡 + 其日志）。

**未刷固件、未写 EEPROM。**

---

## 65. 2026-12-12 11:20：白屏边界收敛（本轮不写卡）

**用户实测（`c810662e` 恢复后）**：**能唤起 ✅、白屏依旧 ❌**。

这条实测的价值极大：它**同时排除了两件事**——
① 白屏与 LUT 强度无关；② 白屏与 navv22 统一释放无关。
因为 `c810662e` 既没有 LUT 强度、也没走 `nav_release_all()`。

**四次日志横向对比（A）**

| 场景 | `front` | `pfix` | `intact` | `flips` | `dAB` | `PL0` 原值 | `osd0` |
|---|---|---|---|---|---|---|---|
| run11（花屏） | `0x09A2C800` | 2 | 17/17 | 11 | 0 | `0x19DB0800` | `0x10001C40` |
| run12（白屏） | `0x09A2C800` | 2 | 10/10 | 8 | 0 | `0x19DB0800` | `0x10001C41` |
| PROBE-1 | `0x09DB0800` | 2 | 17/17 | 9 | 0 | `0x19DB0800` | `0x10001C40` |
| **11:16 本次** | `0x09DB0800` | **2** | **9/9** | 14 | 13 | `0x19DB0800` | `0x10001C41` |

**读法**：`PL0 addr & ~0x10000000` **恒等于** `front`（四次全中）；
`pfix=2` 恒成立；`composed=1`、`intact` 满分。
⇒ **平面地址从来没出错。白屏与平面层无关。**

**本轮永久排除的方向（不要再走）**

| # | 方向 | 否定证据 |
|---|---|---|
| 1 | 平面源指向另一 buffer | `PL0 & ~bit28 == front`，四次全中 |
| 2 | `rec_load` TOCTOU | `navanav.c:2484` 本来就会在 `install()` 后重读；且 `pfix=2` |
| 3 | 画面被相机覆盖 | `intact` 满分（9/9~17/17） |
| 4 | pix_guard 挡住 compose | `composed=1`、`pix=0`，且有 `PG_FORCE_AFTER=8` 兜底 |
| 5 | OSD 使能位 | 两次白屏 `osd0` bit0 分别为 0/1 |
| 6 | 页模型 / 翻页 | `pages=11`、`page=0`、`pagesw` 正常 |
| 7 | `SETTLE` 太短 | 3000→10000 仍白屏（run12） |
| 8 | **LUT 强度改动** | `c810662e`（无强度）白屏依旧 |
| 9 | **navv22 统一释放** | `c810662e`（无 navv22）白屏依旧 |

**剩下三类可能（未证，按可测性排序）**

1. **合成/后处理层没把平面送出去** —— 平面配置正确 ≠ 上屏。
   最可疑：固件只在**显示模式切换**时重指平面源（`0x47F2032`/`0x47F328C`），
   重启后是否需要再触发一次？
2. **EGL 层的 front 与我们认定的不同** —— 我们只 `EGL_WAIT_CLIENT`，不校验 surface 对应。
3. **重启后"场"的尺寸配置不一致** —— `panelw=864` vs record `w=1280`。
   **白 ≠ 花屏**：花屏是内容错位，白屏更像"读到全零/全白"，与尺寸/stride 解释不一致吻合。

**下一轮建议（零风险优先）**

1. **白屏后切一次「回放」再切回取景**，看画面是否恢复（恢复 ⇒ 显示模式切换能修好）。
2. 白屏下按 Fn2 等键，看有无任何反应。
3. 只读探针：每次 swap 打印 `surface` 参数与 `rec.surf` 比对。
4. 只读探针：读 `0x47F2032` 路径用的描述符（`sq/w/h`）与 record 比对。

**完整报告**：[`out/analysis-blank-screen-convergence-2026-12-12.md`](../out/analysis-blank-screen-convergence-2026-12-12.md)

**本轮未写卡**（用户要求先收敛）。**未刷固件、未写 EEPROM。**


---

## 66. 2026-12-12 14:06：LUT 强度 / 唤回 / 吞键修复上机通过（卡 `a044df8a`）

**载荷**：`GX9LDR.BIN` 234,852 B / `a044df8a…`；`NOVALANG` 62,256 B / `ff9575e7…`；
卡包 `out/card-lut-strength-fix-2026-12-12/`。

**真机日志**（`when=final`）：

- `reopen=3 reopenf=0`：AF/AE 长按唤回 3 次全成功。
- `rbad=0`：回读校验按 PERSIST 期望本构建 BL，不再误报。
- `keys=23 keyreads=328 kh_n=3016`：菜单解码 23 次按键，常驻键钩子执行 3016 次。
- `kfcleared=73`：keyfilter 仍吞掉相机对菜单键的动作；`keybad=0`。
- `apwrite=1715 apwmode=7 apwflags=7`：LUTAPPLY 路径实际写 section。
- `verdict=HOOKED-THEN-RELEASED`、`fail=0 stage=2`、`pix=0 composed=1 intact=39/39`。
- 最终 `lutstr=4`（100%）；25/50/75 的逐档视觉确认待补。

- 用户体感（2026-12-12）：菜单操作更流畅，未再出现吞键（主观观察，未量化）。

**代码修复**：

1. `nav_release_all()`：`if (!cfg.persist && keyhook_armed()) keyhook_release();`；
   回读期望改为 PERSIST 时的 `keyhook_patch()`。
2. `nav_lut_apply_prepare()`：调用 `lut_effective(t)`；`nav_lut_set_strength()` 变化时
   触发 `nav_lut_select_hook()` repack；repack 前清 `g_apply_prepared`。
3. 键捕获：`nav_keyhook_event()` 在每次键扫描把 0→1 边沿 latch 到 `st.kh_press`，
   `hook_swap` / `away_tick` 合并消费。

**已实现待上机**：LUT 强度持久化（`a:\NOVAUI.LUT`，提交 `a44b849`）。**未做**：25/50/75 逐档真机记录、白屏。


---

## 67. 2026-12-12 15:1x：第二次启动 LUT 不生效（`apst=-1`）——收养自己的 apply 站点

**用户日志（第二次启动）**：`lutstr=1`（持久化读到了 25%）、
`apst=0xFFFFFFFF`（-1）、`apcalls=0 apwrite=0 apsig=0/0`、`verdict=HOOKED-THEN-RELEASED`。
菜单/持久化/按键正常，只有 LUT 不生效。

**根因**：`0x0403E990` 是 RAM 里的 program 代码。上一轮没走释放路径就关机，
站点保留本构建的 B.W；`nav_lut_apply_install()` 只接受官方原值，看到自己的 B.W 就返回 -1，
LUT 引擎没安装。toggling/强度只改 RAM 变量，不会重装。

**修复**（提交 `b704ae79` 构建）：
1. `nav_lut_apply_install()`：`p_peek32(APPLY_SITE) == 本构建 B.W` 时**收养**——
   不重写站点，只刷新 relay 字面量并 arm；官方原值正常写；外来字仍拒绝。
2. `nav_lut_strength_load()` 改用 `nav_lut_set_strength_raw()`，启动读档不触发
   上一轮残留的 repack 钩子。

**待上机复测**：复现“菜单开着直接软关机 → 再开机”，日志应为 `apst=0`、`apcalls>0`、
`apwrite>0`、`apsig` 非 0，取景/JPEG 有 look。


---

## 68. 2026-12-12 15:4x：重启后 LUT 需再点一次 + EDIT 长按连发

**现象**：收养修复后 `apst=0`，但重启后仍要进菜单点一次 LUT 才真正生效。

**根因**：固件 `0x0403E87E` 把 section 签名与 per-unit shadow（`0x86359738` / `+8`）比较，
相同就跳过上传。软关机后 shadow 还在，而本次 `h + serial(1)` 与上次相同 → 被当成“已应用”，
直到操作员点一次 LUT 改变 serial。

**修复**：`nav_lut_apply_prepare()` 算完签名后，按固件规则（byte0/1/2 + u16@4 + u16@6，
byte3 忽略）与两个 unit 的 shadow 比较；相同就递增 serial 重算，直到两个都不同。
这样每次 install/repack 都强制固件重新上传。

**长按连发**：`nav_key_repeat()` 只在 `MODE_EDIT` 生效——首次按下仍一步，
400 ms 后每 100 ms 重复值切换；`MODE_NAV` 不连发，选中行只移动一次。

**产物**：`GX9LDR.BIN` 235,720 B / `8ddeecb3…`；卡包
`out/card-lut-immediate-repeat-2026-12-12/`。**待上机**：重启不点 LUT 即生效；
EDIT 长按快速换档；NAV 长按只移动一次。


---

## 69. 2026-12-12 15:5x：签名强制 / 长按连发已上机；用户报告疑似串键

**本轮卡**：`GX9LDR 8ddeecb3…`（235,720 B）+ `NOVALANG ff9575e7…` + GR-HI +
`NOVAUI.LUT`（当前 `LUTSTR=4`）。已上机：LUT 强度/持久化/页面同步/apply 收养/唤回正常；
签名强制换新与 EDIT 长按连发已上机。

**新问题（未定位）**：用户报告**疑似串键**——按键出现串扰/一次按键触发多项的现象。
现象细节、具体按键组合与当轮 `NOVAHOLD.LOG` 尚未记录，**不做推断**。

候选排查方向（未验证）：
1. `kh_press` 边沿 latch：键钩子每次扫描 latch，交换钩子合并消费；多核/扫描时序可能重复或
   把相邻按键合并成一次多 bit press。
2. EDIT 长按连发：`nav_key_repeat()` 依赖 held 位与 `p_ticks()`；若键字残留或时间基准异常，
   可能在松开后继续重复。
3. 多 bit 同时解码：`nav_key()` 对 `press` 里的多个位按 BACK→PREV→NEXT→UP→DOWN→SET 顺序
   依次执行；一次 press 带两个位就会触发两个动作。

**未改代码**；白屏仍未解。下一轮先取串键当轮的日志与复现步骤，再决定是否给 latch/repeat 加隔离。

## §20 2026-12-12 深夜–12-13：三次飞行、一次回退、LUT 根因（本线 @ `4c6b9c1`）

**产物**：`out/GX9LDR_NAVV4.BIN` **236,636 B / `a5a1f433…`**（sealed）。门禁：静态 466 + EDIT 348 +
持久化 38 + 页模型 405 + navv5 168 + novahold 124，全 0 failed；两次链接同哈希；0 告警。
本线工作树 `D:Agents\LUMIX\gx9-nova-menu`（上游仓库，我们无写权限）@ `4c6b9c1`；
改动以 `patches/gx9-nova-menu/0015-our-line-2026-12-12-fix-set.patch` 交付。

### 飞行 1：`896881c1` 插卡即重启（已回退）
- 日志：`when=install`（死在释放之前）、`GX9BOOT.RUN stage=ARMED`、`boot=3 / fail=0`、
  `apcalls=0 / apwrite=0`、`frames=0`。
- 判读：`fail=0` 而 `boot=3` ⇒ 前两趟都写到过 READY 才崩；READY 当时只由我们新加到
  `hook_swap` 的那行写 ⇒ **显示钩子里做了卡 I/O**（`fs_open/write/read/close`），违反
  `hook_swap` 的"除 final 日志外不做文件 I/O"契约。第三趟起不来（白屏）是因为显示路径已被
  前一次崩溃破坏，再无 swap。
- 处置：READY 回到 `entry()`；同时撤掉 pix_guard 的逐点 `clean+inv`（它让守卫在挂载后
  ~50 ms 就接受 `0x010101FF` 空画面），fuse 改回 `p_file_read`（只把判据从 `n<0` 收紧为 `n==-1`）。

### 飞行 2：`47a5e32a` 不重启、LUT 不生效（已修）
- 日志：`apst=-5`、`apsel=0`、`apcalls=0`，但 `lutsel=1 / luton=1 / lutstr=2`、`luterr=0`。
- 判读：`luterr=0` ⇒ 表记录读根本没执行；`-5` 是"选择 ≤ 0"。释放时的 `lutsel=1` 来自菜单里
  按 SET 时 `nav_lut_set()` 直接赋值。也就是说 **装表那一刻 `nav_lut_sel()` 是 0**，
  而两个输入（store 的 `LUT_IDX`、包的记录数）都是刚挂载时可能失败的卡读，失败结果被缓存整趟。
- 处置：`lut_want` 记住显式请求（CFG `LUTSEL` / 菜单）、包读失败就地重试、**被 clamp 的值不落盘**；
  `nav_lut_table()` 记录读 3 次重试；新增 `lutn=` / `lutld=` / `luterr=` 诊断。
  主机夹具 + 卡上真实 `NOVALUTS.BIN`（ASan/UBSan）10 组全过（open/seek/read 三类瞬时失败均恢复）。

### 顺带修掉（审计 P0/P1）
- `nav_lut_lookup_install()` 永久拒绝（该站点真机切断过相机电源）；释放字 `30 d2` → `18 d2`
  （= `bhs 0x840505A2`，与跳板一致，错了两月）。
- `leftover_recover()`：上一趟未释放的漏斗/键发布口/keyfilter/OSD/lookup 在闸门之前按"精确字"恢复
  （`left=`）。此前只有 keyhook 有收尸路径 ⇒ 一次掉电后就是"拒绝 + 键全死 + 拔电池"。
- 默认 `MUTE_MASK` 与组 B 拨盘位冲突（`0x8` 既是 `K_UP` 又是转盘 2 负方向）—— 串键的具体嫌疑；
  组 B 不再清拨盘 nibble，`kf_filter()` 的错误注释一并改正。
- `GX9BOOT.RUN` 读错误不再当"新卡"；`rbad=` 补审键发布口/触摸/UI recv；`nav_reopen()` 不再在
  按键任务里调 OSD builder；`LOGPERIOD=`（默认 0，swap 钩子不再周期写卡）。

### 兄弟工作树 navv41 的教训（要抄）
他们 `origin/main` 到 `521a8b5`：**CFG 616 B 被 511 B 缓冲截断，丢掉第 529 字节的 `AWAY=1`**，
整趟按 AWAY=0 跑、arm 段没进、继电器跑 926 次但 section 一个字节没写（`apbl=0`）。同一张卡 A/B：
navv40 `apbl=0` vs navv41 `apbl>0`。我们的 `cfgbuf[1024]`（可用 1023）目前安全（卡上 370 B），
但"超长静默截断、可能截在数字中间"必须补：记 `cfgtrunc=1` 并拒绝。

### 待做
1. 把 `a5a1f433` 写卡（读卡器未挂载时卡上是 `7966b1c4`）→ 判据：`apst=0`、`apcalls>0`、
   `apwrite>0`、`apsel=1`，异常时看 `lutn/lutld/luterr`。
2. 卡上 CFG 超长守卫（`cfgtrunc`）。
3. 串键复核（`KEYFILTER=1` 下拨后盘两个方向；`kfcleared` 不应随拨盘涨）。
4. 菜单内重启白屏仍未解（今晚证明 READY-in-hook 会独立造成重启，已回退）。

### 飞行 3：`a5a1f433` 上机 **通过**（2026-12-12 23:45 的日志）
- `verdict=HOOKED-THEN-RELEASED`、`when=final`、`stage=2`、`fail=0`、`boot=4`、`left=0`、`reopen=2`。
- LUT：`apst=0 · apsel=1 · apcalls=1008 · apbl=1006 · apbw=2 · apfix=2 · apwrite=1003 ·
  apwmode=7 · apwflags=7 · apwsig == apsh0/1`；`lutn=1 lutld=0 luterr=0`。
  冷启动就生效；dispatcher 路径写了 1003 次 section，回放/固定图那 2 次被正确跳过（`apfix=2`）。
- 强度：`lutstr` 2→3（用户调到 75%），`NOVAUI.LUT` 已落盘 ⇒ repack 钩子在跑。
- 页：`page=10 sel=1 pagesw=1`，`composed=1 panelw=864`。
- **`rbad=1` 是误报**（`kswreq=0 kswinst=0 uihook=0`）⇒ 已改为"只审计这趟真装过的站点"；
  并把兄弟 navv41 的 **CFG 超长**教训做成闸门（`cfgover` / `why=0x37`）。新产物 `119daf95`。
- 有意行为：`osdst=255 osdoff=0` —— 唤回（PERSIST）后不再在按键任务里重装 OSDOFF，
  所以唤回之后相机的水平仪/直方图会回来，直到下次插卡。

## §21 2026-12-13 凌晨：仓库整理（四个项目的口径统一）

**背景**：项目区里同时存在四个项目，文档里"兄弟/上游/对方"的叫法互相矛盾，且多处"当前值"
停在 12-11/12-12。这次按用户给的血缘关系一次性定死口径。

**新增**：`docs/PROJECT-MAP.md` —— 唯一口径：
- **本体** = 本仓库 `FuchaZ/gx9-nova-lab`（刷机/救回/卡包/工具/文档；唯一写通道）
- **兄弟** = `angelevil-code/gx9-nova-menu`（载荷源码 + 门禁 + 装机报告；我们无写权限，
  交付走 `patches/gx9-nova-menu/0001..0016`；它的 `main` 是 navv33→41 另一条线）
- **同类型** = `hoangphi01/novax9`（只作参考，未安装）
- **上游父项目** = `frxncyyy/nova`（UI 层 + 3D LUT，MIT + Commons Clause，禁售）
并写清：关系演变（12-08 刷机线 vs 卡载荷线 → 12-10 合流）、5 条引用规则（外部结论不得进"已验证"、
两条线只做特性级互移、引用必须 file:line、固件/密钥/dump 不入库、地址结论要字节级+可信度分级）。

**修正的过时结论**：
- `README` §1 加四个项目的指针；§6 当前卡包 `8ddeecb3` → **`119daf95`**（含上机已证的四项），
  源码基线 `6ef711e` → **`882e638`**，上游 `e27be0e`(navv33) → **`521a8b5`**(navv41)，
  分叉计数 46/48 → **48/58**；§9 外部链接按角色重写（本体/兄弟/同类型/上游/旁证）。
- `docs/INDEX.md`：标题日期 → 12-13；"第一次读什么"加第 0 项 PROJECT-MAP；新增"总入口 · 项目地图"小节。
- `docs/README.md`：分类表与"第一次读"都加上 PROJECT-MAP。
- `docs/flash/RESTORE-DEV-ENV.md`：加 12-13 指针 —— `88bac8f7` 是 12-11 基线，**恢复流程不变**，
  只把 BIN 换成当前产物。
- `docs/status/GX9-交接文档-当前状态.md`：加指针，说明它停在 12-12 凌晨，现行状态看 README §2 / PROJECT-MAP §4。
- `docs/analysis/GX9-总纲.md`：加指针 —— 路线判断写于 12-05/06，仍有效的是固件身份/地址口径/证据分级。

**没动**：`docs/rescue/POSTMORTEM-2026-12-11.md`（事故复盘，日期自带，历史正确）、
`docs/analysis/GX9-地址表-v0.md`（现行参考）、`archive/`（历史归档）。

**链接检查**：上面 7 个文件的相对链接全部可解析（0 broken）。

## §22 2026-12-13 凌晨：去掉仓库里写死的盘符与本机绝对路径

**动机**：README/文档/脚本里到处是写死的绝对路径（项目区 / 卡 / 用户目录 / Python 安装目录）。
别人 clone 下来照着跑必然失败，也泄露本机布局。

**做法**（分三类，不是一键替换）：

1. **文档**：统一成占位符 `<repo>` / `<兄弟工作树>` / `<卡>` / `<项目区>` / `<用户目录>` / `<Python>`，
   规则写进 [`docs/PROJECT-MAP.md`](../../docs/project-map.md) §6。README §5.1 的构建示例改成
   `NOVA_SRC` 变量（PowerShell 与 Git Bash 两份都给）。
2. **脚本**：不写死绝对路径 ——
   - `out/hookmsg-2026-12-11/make_*.py`：仓库根从 `Path(__file__).resolve().parents[1]` 推导；
   - `out/incident-2026-12-11/*.py`（8 个）：`sys.path` 指向 `parents[2]/usb`，`ROOT` 同法；
   - `usb/*.py`（9 个）：libusb 候选改成 `%LOCALAPPDATA%\…\Escrcpy\…`（账户无关）+ 已有的
     `GX80_LIBUSB` 环境变量，不再带用户名；
   - 全部 `py_compile` 通过。
3. **历史日志/报告**：绝对路径换成占位符，**语义不变**（当时就是那台机器那张卡）；`archive/` 同样处理。

**没有动的**：固件侧 `a:\GX9LDR.BIN` / `a:\NOVALUTS.BIN` 这类**卡内路径**（协议的一部分，
不是本机盘符）；README 里的 `X:\work\gx9-nova-menu` 是示例占位，明确标了"例"。

**复查**：所有盘符开头的绝对路径、Git-Bash 的 `/d/...` 形式、用户目录与 Python 安装目录前缀
在所有 tracked 的 md/py/sh/ps1/json 里 **0 命中**；脚本内无占位符残留。

**遗留**：`out/keyswallow/write_h.py` 是 `.gitignore` 里的本地草稿（且在我动它之前就编译不过），
不在公开仓库里，未处理。

## §23 2026-12-13 凌晨：目录自解释（补齐 6 个 README）

**问题**：9 个顶层目录里 6 个没有 README（`port/ tools/ usb/ patches/ p1-touch/ p2/`），
`p1-touch/`、`p2/` 这种名字离开上下文完全看不出是什么。全仓库 177 篇 Markdown 里只有 21 篇在 `docs/`，
入口全靠 README 一张表撑着。

**做法**：给 6 个目录各写一份"这是什么 / 状态（现行·参考·历史）/ 文件清单 / 从哪进"的 README，
并在 README §8 的 `out/` 行标注"README 是索引"。链接全部相对路径，`broken=0`。

**顺带核实**：仓库 tracked 内容只有 **约 5.5 MB**（177 篇 md + 源码 + 补丁）；
4.6 GB 全在 `out/`（packages 3.4 GB、卡备份 ~0.9 GB、mem 52 MB）与 gitignored 的
`firmware/ 98 MB`、`.nova-src/ 18 MB`、`.reasonix/ 4.8 MB` —— 这些**不该进 git**，属于"归档策略"问题，
不是仓库结构问题。

## §24 2026-12-13 凌晨：仓库改名 `gx9-firmware-lab` → `gx9-nova-lab`

- GitHub：`FuchaZ/gx9-firmware-lab` → **`FuchaZ/gx9-nova-lab`**（公开；GitHub 自动保留旧名的 redirect，
  旧链接仍可用）。本地 `origin` 已同步成新 URL，`git fetch` 通过。
- 本地工作目录：`未命名项目/` → **`gx9-nova-lab/`**（与远端同名，不再"未命名"）。
- 文档：19 个文件里的旧仓库名/旧目录名全部替换（README 标题、PROJECT-MAP 的"本体"行、
  POSTMORTEM 的推送记录、novax9 往来信、`out/font-w300/README.md` 的相对路径等）。
  旧名残留 `grep` = 0。
- 兄弟工作树 `gx9-nova-menu` 里指向旧名的链接**未改**（我们无写权限）；GitHub redirect 会兜住。

## §25 2026-12-13 凌晨：分支整理（本体只留 main；兄弟工作树只留工作分支）

**本体 `gx9-nova-lab`**：只有 `main`。删掉已并入 main 的 `docs/lut-2026-12-09`
（本地 + 远端；内容在 main 里，无损失）。远端现在也只有 `main`。

**兄弟工作树 `gx9-nova-menu`**（我们无写权限，只在本地整理）：

| 分支 | 处置 |
|---|---|
| `f2b-lut-apply-hook` @`882e638` | **保留**（我们的产品分支，48 个提交未 push，交付走 `patches/`） |
| `lut3d-static`（已并入 f2b） | 打 tag `archive/lut3d-static-2026-12-10` 后删除 |
| `feat/away-linger`（1 个独有提交 `9cf4171`） | 打 tag `archive/away-linger-2026-12-09` 后删除 |
| `main` @`b3e8ca9`（旧位置，已被 f2b 包含；`origin/main` 是上游） | 打 tag `archive/main-stale-2026-12-09` 后删除**本地** main；`origin/main` 仍跟踪 |
| `wip/2026-12-10-1.53-menu-blocker` | **保留**：它被 `gx9-main/` 那个检出占用；等 `gx9-main` 退休时一起归档 |

口径（写进 PROJECT-MAP §4）：**本体的主分支 = `main`；兄弟的 `main` 是上游、只读，我们不在上面开发。**
删除前都打了 `archive/*` tag，任何一个旧提交都能取回。

## §26 2026-12-13 凌晨：兄弟仓库的定位更正为"参考实现"

**用户的更正**：`angelevil-code/gx9-nova-menu` **也只是参考**，唯一的特殊性是**与我们同一起点
`18e93af`**，所以同年份的代码结构一致、移植成本低。

**口径改动**（`docs/PROJECT-MAP.md` §0/§1/§3、`README.md` §1、`patches/README.md`、
`patches/gx9-nova-menu/README.md`）：

- 兄弟项目从"载荷源码的事实来源 + 交付对象"改为 **"参考实现（同起点）"**；
- `patches/0001..0016` 的定位从"交付通道"改为 **"我们相对参考树的差异"**：用于重建我们的线、
  或把改动重放到更新的参考版本上 —— **不是交付给对方**（也无写权限）；
- 引用规则第 2 条相应改成"参考实现只做特性级移植/对照，不欠它结构一致"。

**新增 §1.1「为什么载荷源码没有搬进本仓库」**：构建输入是参考树的 `navv3/ navv2/ novahold/
novanav/ hookdraw/ repo/developer/src/ + protected-before.txt`，硬搬要连四类输入一起搬
（5 MB 仓库会变成 ~40 MB 源码副本，还要重做许可标注），所以采用"参考克隆 + 补丁"。

## §27 2026-12-13 凌晨：项目区（工作区根）整理

整理前根目录 14 项、6.8 GB，混着"仓库 / 参考 / 备份 / 中间产物 / 未版本化通信"。整理后 6 项：

```
backups/  _refs/  _tmp/  gx9-nova-lab/  gx9-nova-menu/  README.md
```

1. **退休 `gx9-main/`（42 MB）**：它是 `gx9-nova-menu` 的 **linked worktree**（分支 `wip/2026-12-10-1.53-menu-blocker` @56b0221）。
   先把 4 个未提交文档落账（`d57431f`：12-11 的 LUT 组合 / N12 boot3 报告 + 固件还原记录），
   打 tag `archive/wip-153-menu-blocker-2026-12-11`，再 `git worktree remove`；
   残留只有一个指向 `gx9-nova-menu/repo` 的符号链接（无内容），已删。**分支与提交都还在**。
2. **协作信归位**：根目录 8 封 → `archive/collab/`。5 封与归档副本**逐字节相同**（哈希核对后删根副本），
   3 封根上独有的（`collab-2026-12-08.md` / `collab-25-addresses.md` / `collab-requests.md`）移入。
   `.gitignore` 新增 `archive/collab/*` + `!archive/collab/README.md` —— 正文仍**不入库**，
   与既有"过程性通信不进公开仓库"的策略一致。
3. **根目录三分**：`_tmp_*`（20 个日志/中间补丁，1.6 MB）→ `_tmp/2026-12/`；
   `novax9/ _recon/ _audit_scratch/ _stage_navv28_lut/`（357 MB）→ `_refs/`；
   `_card_backup_*` ×2 + `_git_backup_*`（1.4 GB）→ `_backups/`。
4. **四份索引**（都在仓库外，本地说明）：工作区根的 `README.md`（布局/铁律/找东西）、
   `_tmp/README.md`、`_refs/README.md`、`_backups/README.md`。

**结果**：根目录一眼能看懂 —— 两个仓库 + 参考 + 备份 + 临时 + 一份总览；
"仓库里 4.6 GB 只有 5.5 MB 是 tracked"这件事也写清楚了（其余是 `out/` 产物与 gitignored 输入）。

## §28 2026-12-13 凌晨：把"当前遇到的问题"收进唯一清单

**审计结论**：问题**记了，但散在四处且自相矛盾**——

1. 散：README §2「真机状态」一行、§3「已知限制」、§6「卡包」备注、PROGRESS §20「待做」；
2. 矛盾：README §2 的「卡载荷」行还写 `a5a1f433`（236,636 B），而同段开头、§6、PROJECT-MAP §4
   都是 `119daf95`（236,912 B）——卡上实际也是 `119daf95`；
3. 悬空引用：README 里三处「§65」是**参考实现** PROGRESS 的节号，本仓库根本没有 §65；
4. 已过时：§20「待做」第 2 条（CFG 超长守卫）已经由 `0016` 做完了，却还挂着"待做"；
5. 没记：审计里那批 P3（pix_guard 唤回不生效 / `PIXRETRY>PG_FORCE_AFTER` 分支不可达 /
   `nav_camset` 未接线 / `code_patch` 死代码 / 语言包 22 条死译文 + 加载器未校验内部偏移）
   **一条都没进仓库**，只在我和你的对话里。

**处置**：新增 **`docs/OPEN-ISSUES.md`** —— 唯一清单，12 条未解（O1..O12：现状 / 下一步判据 / 归属），
外加 6 条已关闭留档（C1..C6，含各自的关闭依据）。同时：

- README §2「卡载荷」行改成 `119daf95`，并注明"= 上机通过的 `a5a1f433` + rbad/cfgover 两处"；
- README §2「LUT 首次开机生效」从 ⏳ 改成 ✅（`a5a1f433`：`apcalls=1008 apwrite=1003`）；
- README 三处「§65」→ 指向 `OPEN-ISSUES` O3；
- `docs/INDEX.md`（第 0.5 项）、`docs/README.md`、`PROJECT-MAP` §5 入口表都加上 OPEN-ISSUES；
- §20「待做」第 2 条状态以本节为准：**已完成**。

**规则**（写进 OPEN-ISSUES 顶部）：解决一项就把状态改 ✅ 并附证据（`out/` 报告或卡上日志字段），
不删行；新问题按 `O<编号>` 追加。

---

## §29 2026-12-13 01:55：菜单内重启白屏——定位到 OSD 钩子残留，新开机守卫 `f741f9e0`

> 报告：[`out/analysis-white-screen-osd-leftover-2026-12-13.md`](../out/analysis-white-screen-osd-leftover-2026-12-13.md)。
> 本节只记事实、日志和结果；未验证项单列在后面，不作为事实。

**一句话**：白屏不是新一趟菜单画错了。菜单打开时关机，GX9 软关机不清 RAM，上一趟的钩子原样留到
下一次开机，并在载荷重新进入之前动了显示路径。去掉 OSDOFF 的钩子后不再白屏。

### 本轮时间线（2026-12-13）

| 时间 | 做了什么 | 结果 |
|---|---|---|
| 00:15–01:05 | 静态复核：十轮修复的共同点、日志指纹、旧钩子在新一次开机的路径 | 见下"事实" |
| 01:11–01:12 | 卡上建 `_bisect_20261213/`：原版 CFG 副本 + 三个变体（A `OSDOFF=0`、B 再关 LUT、C 再关 PERSIST/KEYFILTER） | 卡根文件未动 |
| 01:13 | 原样复现：`119daf95` + 原版 CFG，菜单开着关机再开机 | **白屏**（boot 7）。日志 `apst=0 left=0 composed=1 intact=12/12`。白屏时拍的 PANA4390–4393 是正常照片 |
| 01:18–01:19 | 变体 A：卡根 CFG 只改 `OSDOFF=0` | 菜单开着关机再开机 **4 次都不白**（计数 8–12，最后一趟 `osdreq=0`） |
| 01:25–01:48 | 改代码、补测试、两次全量构建 | 全量 PASS |
| 01:49 | 新载荷写入卡根，旧载荷备份到 `_pre_staleguard_20261213/` | `f741f9e0…`，237,096 B |
| 01:50–01:51 | 上机三趟（boot 13–15，全部到 READY，`fail=0`） | 用户报告**未白屏**。最后一趟日志 `stale=0 prevopen=0` |

### 事实（A：日志 / 源码逐行可复核）

1. **十份历史异常日志里九份是 `apst=-1`**（上一趟没走释放路径，apply 站点还留着我们的 B.W）：
   run5/7/8/10/11/12、§23 那趟、PROBE-1、12-12 11:16。例外是 run6（`apst=0`，上一趟是唤回状态）。
   没有任何一份记录是"干净关机后出问题"。反例：§56 第一次从菜单重启正常，§67 那趟 `apst=-1` 但屏幕正常。
2. **只坏显示输出**：白屏时拍的四张照片在电脑上正常。
3. **单变量对照**：只改 `OSDOFF=0` 后 4/4 不白屏，原版 1/1 白屏。`KEYFILTER=1`、`SWALLOW=0` 前后一致。
4. **旧钩子在新一趟 entry 之前跑过释放分支**：run11 和 11:16 用的构建还没有任何恢复代码，
   entry 时 OSD applier（`osdst=0`）和漏斗（`why=0`）却已是原字，而 apply 站点还是我们的补丁（`apst=-1`）。
5. **代码事实（@ `882e638`）**：
   - `p_ticks()` 就是固件 `sys_ticks`，反汇编是 irq_lock → 读 `0x05ED1BF4` → irq_unlock；
   - `hook_swap` 的释放条件 `(p_ticks() - st.t0) >= cfg.hold_ms`（`navanav.c:1374`）：开机后 tick 重新开始，
     `st.t0` 是上一趟的大数，无符号相减得到巨大的值 ⇒ 下一次开机的第一次有效交换走上一趟的释放分支
     （`nav_release_all()` 含 `osd_off_disarm(1)` 重放旧的 11 字记录 → `nav_persist()` → `log_final()` 写卡）；
   - 在此之前 armed 的 `osd_vis_filter` 从开机起就在改固件送的 LCD 记录（`osd_off.c:138`）；
   - `leftover_recover()` 只在新一趟 entry 里跑（`navanav.c:2555`），所以日志里 `left` 恒为 0。
6. **"LUT 中继悬空"这个并列候选已排除**：01:13 那趟是 `apst=0` 仍然白屏（`b01fd19` 已修中继刷新）。

### 修复（`7bd23d9` + `7ea72b4`，补丁 `0017`）

1. `hook_swap` 第一条语句：`st.t0` 非零且 `p_ticks()` 小于它 ⇒ tick 重新开始 ⇒ 后来的开机。只调
   `leftover_recover()` 恢复站点并 `unhook()`，放行这次交换。不重放、不写卡、不 compose。
2. `osd_vis_filter`：直读 tick 字 `0x05ED1BF4`，倒退就 disarm，之后逐条放行（不调固件函数）。
3. 日志新增 `stale=`（bit0 交换钩子 / bit1 OSD 过滤器遇到过新开机）和 `prevopen=`，在 `init_mem()` 之前、
   带 magic 读取。
4. 门禁：静态 466 → **477**（钉住守卫是首句、这条路径不做卡 I/O / 重放 / 释放 / compose、tick 字进白名单、
   让位链栈预算 168 B）。`v4-edits.patch` 用 difflib 重算，仍是 49 个 hunk。
5. 测试：`test_navv4_edit.py` 新增 E14（16 项）和 E15（11 项）。

**门禁结果**：全量构建 2026-12-13 01:48 —— 静态 477、交互与编辑 375、持久化 38、页面 405、
navv5 页面 168、novahold 回归 124，**全部 0 failed**。日志 `_tmp/2026-12/build-navv4-staleguard-full-20261213.log`。
产物 **`f741f9e0225e39ce5bc049f69265d7a8b9ee77080ca9ae0bdd84a153e92d7cbb`**（237,096 B）。

### 上机（A）

卡根 `GX9LDR.BIN` = `f741f9e0…`，CFG 原版（`OSDOFF=1`）。01:50–01:51 三趟，`GX9BOOT.RUN` 计数 12→15。
最后一趟日志：

```
when=final verdict=HOOKED-THEN-RELEASED why=0x00000000 boot=15 fail=0 stage=2
cleaned=1 left=0 stale=0 prevopen=0
reopen=3 held_ms=7560 osdreq=1 osdarm=0 osdst=255 rbad=0 apst=0 apcalls=1086 apwrite=1086
```

- 证明了的：新载荷正常运行（菜单、唤回、LUT 写入、释放），`rbad=0`、`cfgover=0` —— §20 待做的
  两处（0016）已上机。
- **没证明的**：`stale=0 prevopen=0` 说明它前面那趟（flight 14）是按 Fn2 退出菜单后才关机的，守卫没被触发。
  所以这三趟的"不白屏"还没有和修复建立因果。

### 未验证（不作为事实）

1. **守卫触发的日志**。判据：开机 → 菜单出现后**不按 Fn2** 直接关机 → 开机 → 等菜单出现、不按任何键
   直接关机取卡，日志应为 `when=install verdict=HOOKED ... prevopen=1 stale=1`（或 `3`）、`left=0`。
2. 到底是"开机期间 armed 的过滤器改记录"还是"第一次交换重放旧记录"弄坏了画面。修复把两个一起去掉。
3. `sys_ticks` 在软关机后归零只有间接证据（上面事实 4），没有直接读数。
4. OSD 那段没有真实固件 builder 的离线测试：本机缺 `out/ramdump/A1-liveview.BIN`，构建脚本跳过
   OSDOFF 套件；E15 是直接植入状态调过滤器。
5. 顺手改了 `test_navv4_osdoff.py` 一处重复映射（12-10 的 harness 改动后它在 O0 就报 `UC_ERR_MAP`），
   该文件在本机跑不起来，这处修改没有被执行验证。

### 对旧记录的更正

- §61 / §63 的 TOCTOU 方向（`rec_load` 读快照的时机）：与白屏无关，作者已在 §63 作废方案 A。
- §65 第 5 条"OSD 使能位已排除"**不成立**：它只比较了 final 日志时刻的 `+0x1CC` bit0，没有排除
  OSDOFF 的钩子本身在下一次开机期间生效。同节第 8、9 条（LUT 强度、统一释放）仍然成立。
- §34 "已排除 LUT：run5 的 `apcalls=0`" 措辞不严谨：`apcalls` 只数新一趟的调用，看不到旧镜像的动作。
  结论不受影响（01:13 那趟 `apst=0` 仍白屏）。
- OPEN-ISSUES O1 的判据 `left=1` 在带卡开机时不可能出现：旧钩子在 entry 之前已经自己走完路径。
  已改为看 `stale=` / `prevopen=`。O5（`119daf95` 未上机）已闭环。

### 文件

- 卡包（本地，不入库）：`out/card-stale-guard-2026-12-13/`，含三份日志副本：
  `LOG-white-before-fix-0113.TXT`、`LOG-osdoff0-variantA.TXT`、`LOG-fix-flight15.TXT`。
- 卡上备份：`_pre_staleguard_20261213/GX9LDR.BIN`（`119daf95`）；`_bisect_20261213/`（CFG 副本与三个变体）。
- 回滚：`119daf95` 复制回卡根。不换载荷的规避：`OSDOFF=0`。

**未刷固件、EEPROM 未写。**

---

## §30 2026-12-13 02:10：白屏闭环——捕到守卫触发的现场（flight 18）

**动作**：按 §29 的判据复测：开机 → 菜单出现后**不按 Fn2** 直接关机 → 开机。共三趟（计数 15→18）。

**证据（A）**：`NOVAHOLD.LOG`，`when=install`（这一趟的第一个日志，菜单刚起来）：

```
when=install verdict=HOOKED why=0x00000000 boot=18 fail=0 stage=2
cleaned=1 left=0 stale=1 prevopen=1  rbad=0 cfgover=0
composed=1 pl0m=1 pl0n=0  osdoff=1 osdarm=1 osd0=0x10001C40
```

读法（与 §29 预设判据逐条对照）：

| 字段 | 值 | 含义 |
|---|---|---|
| `prevopen` | 1 | 上一趟关机时菜单还开着 —— 白屏的触发条件 |
| `stale` | 1 | 只置 bit0：上一趟的交换钩子确实还在，并在新一趟 entry 之前认出"后来的开机"、让位了 |
| `stale` bit1 | 0 | OSD 过滤器在收到第一条可见性记录之前就被 `leftover_recover` 恢复了站点，所以没机会自己判定 |
| `left` | 0 | 守卫自己已经归还，`leftover_recover` 找不到东西 —— 印证 O1 判据的更正 |
| `fail` | 0 | 这把位干净，没有崩溃 |
| 取景 | 正常 | 同一趟用户确认不白屏；PANA4397/4398 正常 |

3 趟里只要有一趟是"退出菜单后关机"，日志就会被它覆盖（`stale=0 prevopen=0`），这是 §6.3 那三趟
没留下证据的原因；本条能留下，是因为最后那趟关机时菜单是开着的。

**结论**：白屏 = 菜单开着关机后，上一趟的钩子在下一次开机、载荷重新进入之前动了显示路径。
`f741f9e0` 的新开机守卫挡住了这个窗口。反向预测也成立：分析里写"若 `prevopen=1` 仍白屏，说明坏事
发生在关机瞬间" —— 现在 `prevopen=1` 且不白屏。

**留档**：OPEN-ISSUES 把 O1、O3 标为 ✅，新增 C7；报告
`out/analysis-white-screen-osd-leftover-2026-12-13.md` §6.2 记 flight 18 原文；卡包目录第四份日志
`LOG-guard-fired-flight18.TXT`。

**仍未分辨**（不影响结论）：是"开机期间 armed 的过滤器改记录"还是"第一次交换重放旧记录"弄坏了画面。
两者被一起删掉；若将来要让 OSDOFF 在旧钩子残留时也立即生效，需要这个分辨。

**未刷固件、EEPROM 未写。**

## §31 2026-12-13 上午：UI 切到 Luminol 风格（`0019` → `0020`，默认生效，无开关）

用户决定：不留 `UISTYLE` 开关，直接切过去；切之前先在卡上留还原点（`617b78c9`）。
本段未上机；下面的“验证”都是离线/主机审查，不是真机结论。

### `0019` Luminol 风第一版（`9f22210`，720 宽页）
- 按松下原厂 Luminol 版式重画：顶部标题栏 + 左侧 L1 页栏 + L2 行栏 + 右侧值列表（7 行窗口），
  黑底、深灰行、白色正文、琥珀色焦点；页脚键帽提示；右上 `// nova` 标识。
- 字体：L1 用 `F_LG`（33 px，CJK 页名）、L2/行名 `F_ROW`（29 px）、值 `F_MDB`（24 px）、页脚 `F_XS/F_SM`。
- 仍沿用上游 `gfx.c` 的 720 宽画布，右侧 144 px 由 `navanav.c` 填底色。

### 用户上机反馈（2026-12-13）
1. 菜单没占满 864×480 面板；
2. 菜单逻辑没跟着 UI 改：三级菜单形同虚设；要从 LUT 切到“关于”必须按 **左**，按 **上** 无效。

### `0020` 修复（`c5daa68`，卡 `03b9d428…`）
- **占满全宽**：新增 `navv4/gfx_wide.c`（`#undef SCR_W` / `#define SCR_W 864` 后 `#include` 受保护的
  `repo/developer/src/gfx.c`，不改 `repo/`），`navanav.c` 同步 `SCR_W=864`；`band_buf` 720→864×48
  （165,888 B）；`present_rect`/`hash_fb_band` 按 864 走；去掉右侧补条与 `U_BG_OSD`。
- **真三级焦点**：`nav_focus ∈ {FOCUS_L1, FOCUS_L2, FOCUS_LIST}`。
  - 进入菜单焦点在 L1；`UP/DOWN` = 在当前栏内移动（L1 里切页：LUT 按 **上** 到“关于”）；
  - `LEFT/RIGHT` = 换焦点栏（L1→L2→列表）；`SET` = 下移一级，在列表上 = 进入 EDIT；
  - `BACK` = 取消 EDIT / 退回上一级 / 退出菜单；EDIT 中 `UP/DOWN` 改值。
  - 渲染跟随焦点：焦点栏琥珀底/琥珀条；L1 在列表获得焦点时收成 40 px 色条，把宽度让给列表。
- **ui.c 864 布局**：L1 180（收起 40）/ L2 160 / 列表余宽；行高 52、可视 7 行、页脚 `HINTS_BASE=458`；
  新增 `ui_set_focus()/ui_focus()`。

### 验证
- `build_navv4_local.sh`（`FAST=1 SKIP_NOVAHOLD=1`）全过：**239,308 B / sha256 `03b9d428…`**；
  store 套件 **38/0**（新增 `focus_list()`：两次 `SET` 把焦点从 L1 送到列表，再执行行/EDIT 用例）。
- 离线预览：`_tmp/ui-preview/ui_actual_864x480@2x.png`（unicorn 跑 `NOVALANG/NOVAUI.CFG/NOVAUI.LUT/NOVALUTS`）。
- 卡：`F:\GX9LDR.BIN` = `03b9d428…`，备份 `_pre_wideui_20261213`（`617b78c9`）、
  `_pre_luminol_ui_20261213`（`fd2d2b8f`）、`_pre_lutcube_20261213`（`f741f9e0`）。

### 已知缺口（不作为已验证）
- 旧像素/band 判据（novahold S1/S5/S10、`test_navv4_pages.py`、`test_navv5_pages.py`、
  `test_navv4_edit.py`）仍钉在改版前的页面 → 本版构建走 `FAST=1 SKIP_NOVAHOLD=1`；
  要先重生成/解耦这些 oracle 才能全绿。
- 取景上浮窗 LUT picker（原始 UI 目标）尚未实现，待全屏菜单稳定后再做。
- 真机尚未复核 `0020`（等用户上机反馈）。

## §32 2026-12-13 12:05：LUT 页提到最前 + 导轨逻辑（`0021`，`3b04341`）

用户要求：继续优化菜单逻辑与分类，LUT 子页排到最前，整体检查人性化/好用。

### 改了什么
- **LUT 第一**：`nav_pages_v4.c` 的 `PAGES[]/INFO[]` 把 LUT 放到索引 0；Interface 移到 1，
  其余页面依次 +1（顺序：LUT / 界面 / 图像质量 / 视频 / 叠加 / 风格 / 色调调节 / 色彩混合 /
  逐色色相 / 工具 / 关于）。页面内容零改动。
- **入口页**：菜单打开在 LUT（`NAV_LUT_PAGE_IDX=0`）。`PAGE=` 仍可指定：0=LUT（默认）、1=界面……
  `VAL0..VAL3` 与 `NOVAUI.CFG` 仍写在 Interface 页（`NAV_IFACE_PAGE=1`）；store 的提交/采纳、
  `ui.c` 的 `value_slot()`、Interface 图标、Accent 行读取全部钉在 Interface 页。
- **导轨两端夹紧**：`nav_page_step()` 在首页按 UP、末页按 DOWN 不动作——不再从 LUT 回卷到关于。
- **L1 滚动条**：11 页 > 7 行窗口，导轨右侧加 3 px 轨道/滑块，能看出窗口外还有页。
- **页眉显示当前页标题**：`// nova | LUT`；列表焦点时 L1 折叠成 40 px 竖条，标题仍在页眉，
  不会失去方向感。
- **L2 加宽** 160 → 200 px：中文行名（如「S9 菜单辅助线」）不再被截断；列表相应窄 40 px。
- `v4-edits.patch` 重新生成：navanav 47 / ui 17 / ui.h 3 / nav_pages 7 / nav_pages_v4.h 3 hunks。
- 新增 `test_navv4_order.py`（O1–O6，10 项）：入口页、顶端夹紧、LUT↔界面、10 次 DOWN 到末页、
  第 11 次不动、逐页记住选中行、LUT 页两行可选。

### 门禁（离线）
- `FAST=1 SKIP_NOVAHOLD=1` PASS：静态 **485/0**（新增第 20 组「LUT page first」）、store **38/0**、
  rail order **10/0**、LUT host **34+14**、CJK pack。
- 产物 **239,512 B / `699c5d06…`**；`NOVALANG` 仍 `ff9575e7…`（62,256 B，与卡一致）。
- 预览（Unicorn 真实帧）：`_tmp/ui-preview/ui_page0_864x480.png`（LUT 页）、
  `_tmp/ui-preview/ui_page1_864x480.png`（界面页）。

### 卡
- **未写卡**（本轮没有明确要求；卡上仍是 `03b9d428…`）。要上机时把
  `gx9-nova-menu/out/GX9LDR_NAVV4.BIN`（`699c5d06…`）复制为 `a:\GX9LDR.BIN` 即可；
  `NOVALANG.BIN` 不用换。

### 已知
- 旧像素/band 判据仍未更新（novahold/pages/navv5/edit），构建继续 `FAST=1 SKIP_NOVAHOLD=1`。
- 「Leica red / Teal / Mono」三个 accent 值没有 zh 翻译，中文界面里保持英文（值表来自
  pages.c:216，`zh.txt` 只译了 Lumix yellow）。补译文会改 `NOVALANG` 的 sha，留待一起做。
- 真机未测 `699c5d06…`。

## §33 2026-12-13 12:40：颜色类页面合并为「色彩调节」（`0022`，`ab2931e`）

用户要求：把 叠加 / 风格 / 色调调节 / 色彩混合 / 逐色色相 整合到一个「色彩调节」菜单，
二级是子项，三级是子项的调节。

### 结构
- **L1 收成 7 项**：LUT / 界面 / 图像质量 / 视频 / **色彩调节** / 工具 / 关于。
- **色彩调节 = 组**（数据页 11，本身 0 行）：子页仍是原来的数据页，索引不变——
  Overlays 4 / Looks 5 / Tone tuner 6 / Colour mixer 7 / Hue per colour 8。
- **二级**：组页的 L2 显示五个子页标题（叠加 / 风格 / 色调调节 / 色彩混合 / 分色色相），
  UP/DOWN 在 L2 切换子页（`ui_sub_step()`，日志 `subsw=`）。
- **三级**：列表显示选中子页的行与值；SET 进 EDIT、UP/DOWN 改值，与普通页一致。
- 每个子页保留自己的选中行（`ui_sel_mem[子页]`）；组页记住上次打开的子页（`ui_sub_mem[组]`）。
- 焦点语义不变：L1/L2/列表；列表焦点时 L1 收成 40 px 竖条。

### 实现
- `nav_pages_v4.c`：`nav_page_t` 增加 `subs/nsub`；`COLOUR_SUBS={4,5,6,7,8}`；组页追加为索引 11；
  `L1_ORDER={0,1,2,3,11,9,10}`；`nav_page_count()` 返回导轨长度 7，新增 `nav_page_l1()` /
  `nav_page_l1_pos()` / `nav_page_subs()` / `nav_page_sub_page()`。
- `ui.c`：`ui_sub` + `disp_page()`；`page_build()` 从子页取行、标题仍用组页；`ui_set_page()` 取
  L1 位置；`ui_page_next/prev()` 两端夹紧；L2 画子页标题；`ui_sub_step()`。
  `NAV_MAX_PAGES` 12、`NAV_MAX_SUBS` 5。
- `navanav.c`：`MAX_PAGE=6`；`nav_step()` 在 L2 且组页时走 `ui_sub_step()`，计 `subsw=`；
  其余（LUT 0 / Interface 1 / store 提交 / PAGE= 默认）不变。
- **语言包**：`zh.txt` 增加 `Colour = 色彩调节`，并把 Video/Overlays 与 Looks..About 两段标题
  的字体标注改为 `@font F_LG F_ROW`（子页标题在 L2 用 F_ROW 画）。
  `NOVALANG` 62,256 → **63,860 B / `d303dbf6…`**（LANG_MAX 余 1,676 B）。
- **修掉 0021 的一个回归**：页眉标题在 0021 里用 F_ROW 画，中文标题显示为 `??`（F_ROW 没打包
  标题字形）。现在页眉标题用 F_LG（与导轨一致），C4 的字体标注也覆盖了 L2 的子页标题。

### 门禁（离线）
- `FAST=1 SKIP_NOVAHOLD=1` PASS：静态 **503/0**（第 20 组改为「rail + groups」）、store **38/0**、
  rail order **16/0**（新增 O7：组页/子页切换与逐子页行记忆）、LUT host 34+14、CJK pack。
- 产物 **240,376 B / `1edb5d58…`**；`NOVALANG d303dbf6…`（63,860 B）。
- 预览：`_tmp/ui-preview/ui_page4_864x480.png`（色彩调节，叠加子页）、
  `_tmp/ui-preview/ui_colour_looks_864x480.png`（风格子页 + 列表焦点，L1 收成竖条）。

### 卡
- **已写卡（2026-12-13 12:45）**：`a:\GX9LDR.BIN` = `1edb5d58…`（240,376 B），
  `a:\NOVALANG.BIN` = `d303dbf6…`（63,860 B）；写入后核对 sha256、`Write-VolumeCache F`。
- **12:50 已从电脑安全弹出，等待真机验证。**
- 备份 `a:\_pre_colourgroup_20261213\` = `03b9d428…` + `NOVALANG ff9575e7…`（及 CFG/LUT/GR-HI）。
- 用户指示：以后阶段性构建完成后直接写卡，不再单独询问。

### 已知
- 旧像素/band 判据仍未更新，构建继续 `FAST=1 SKIP_NOVAHOLD=1`。
- 「Leica red / Teal / Mono」仍无 zh 翻译（本轮语言包只为组标题/子页字形扩充）。
- 真机未测。

## §34 2026-12-13 14:30：L2 真分组 + Luminol 确认态（navv8，`0023`）

用户要求：三级菜单里二级和三级几乎一致（两列都是行名），要真正的分级；确认态逻辑参照
LumiMod/Luminol。用户拍板：**L2=分组、L3=设置行**；确认态照 Luminol 的 `s5_ui_mgr.c`。
用户新指示：**不要直接写卡**（覆盖 §33 的"构建完直接写卡"）。

### 结构（真分级）
- 普通页的行划分为语义分组，L2 显示分组标题、L3 只显示该组的行（行号可跳号）：
  - LUT 常规(0,1)；界面 语言与菜单(0,1) / 显示(2,3)；图像质量 常规(0)；
  - 视频 录制(0,4,7) / 画质(1,2) / 传感器(3,6) / 特效(5)；工具 摄像头(0,1)；关于 信息(0)。
- 色彩调节组页保持 0022 语义（L2=五个子页、L3=子页行平铺）。
- 行号仍是数据行索引（nav_store / LUT / cfg VALn 契约不变）；组内步进经 `ui_row_neighbor()`
  （Video 录制组 0→4→7 跳号，O8 钉住）。

### 确认态（Luminol 模型，s5_ui_mgr.c 的 ui_adjust_item）
- **取消模态 EDIT**：删掉「SET 进编辑 → UP/DOWN 改值 → SET 确认 / Fn2 取消」三段式。
- 列表里 **SET = 值 +1 环绕并立即生效**（原 confirm 的 store 提交 / LUT 写入前移到按下的那一刻）；
  **AF/AE = -1**（Luminol DIAL_L 在这台机身上的对应键）；单值行按键无效（不计 edits）。
- SET 在 L1/L2 仍是下探一列；<> 只换列；Fn2 退出。
- **未保存指示**：页眉 LED 绿=干净 / 琥珀=有未落盘的持久化更改（`ui_set_dirty`，日志 `dirty=`）。
- 页脚提示随焦点列切换并中文化：轨道「SET 进入」/ 列表「SET 改值」（Select/Move/Enter/Change/Back
  五个词条入 en/zh）。
- 日志去掉 `mode=` / `pageblocked=` / `editbands=`；banner 改 `NOVANAV-ACTIVATE v2`。

### 实现
- `nav_pages_v4.h/c`：`NAV_MAX_GROUPS=4` + GROUPS 表（行索引列表，允许跳号）+ 五个访问器
  （groups / group_title / group_rows / group_row / group_of）。
- `ui.c`：bucket 抽象（bucket_n/row/pos）；`ui_sub` 统一为 L2 桶（组或子页）；逐组行记忆
  `ui_grp_sel`；lum_l2 画桶标题（不再重复行名）；lum_list 只画桶内行；dirty LED；动态提示；
  lum_div 加 volatile（编译器把减法循环识别成除法，链出 __aeabi_uidiv）。
- `navanav.c`：`nav_activate(dir)` 替代 enter/confirm/cancel_edit；`nav_move` 走
  `ui_row_neighbor`；`nav_key`：SET=下探/激活、AF/AE=回退；删 hold-repeat。
- **语言包**：en/zh 追加 11 个组标题 + 5 个提示词；`LANG_MAX` 64→**80 KiB**
  （`nova_ui/i18n_pack.c` / mklang.py / 构建脚本 --lang-max 三处同步；zh 块 67,484 B 会顶爆 64 KiB）。
  `NOVALANG` **67,536 B / `d9b59638…`**。
- 测试：`test_navv4_edit.py` 重写为激活契约 E1–E8；store 的 S2/S6/S7/S8 改新流程（S6 经 L2 切到
  Display 组）；order 的 O5/O6 适配 + 新 O8（组行跳号、换组落行）。`make_v4_patch.py` 新增；
  v4-edits.patch 重算（hunk 钉 44/18/4/8/3）；check_navv4 同步（EDIT 断言改激活断言）。

### 门禁（离线）
- `FAST=1 SKIP_NOVAHOLD=1` PASS：静态 **520/0**、store **37/0**、rail order **23/0**（新 O8）、
  LUT host 34+14、CJK pack **97 词 / 388 字形** 全绿。
- 产物 **241,124 B / `d200fac7…`**（`gx9-nova-menu/out/GX9LDR_NAVV4.BIN`）。
- 预览（Unicorn 真实帧）：`_tmp/ui-preview/v8_lut_l1`（LUT 页 +「进入」提示）、
  `v8_video_l1`（视频四分组）、`v8_video_list`（录制组行 +「改值」提示）、
  `v8_lut_dirty`（激活强度后 LED 琥珀、L1 收条）。
- 本机构建要点：`LC_ALL=C`（manifest 排序）、`NOVA_CJK_FONT` 指 `cjk/fonts/NotoSansSC-VF.ttf`、
  `PY` 用带 unicorn 的 python。

### 卡
- **未写卡**（用户指示：不要直接写卡，覆盖 §33 的旧指示）。
- 要上机时自行复制：`a:\GX9LDR.BIN` = 241,124 B `d200fac7…`；`a:\NOVALANG.BIN` = 67,536 B
  `d9b59638…`；旧包备份建议 `_pre_nav8_20261213\`。

### 已知
- test_navv4_pages.py / test_navv5_pages.py 的像素/宽度预言仍钉在旧布局（且引用已删除的
  nav_mode/nav_edit_row），全量构建会挂——与 0021 起的已知缺口相同，构建继续
  `FAST=1 SKIP_NOVAHOLD=1`。
- 「Leica red / Teal / Mono」三个 accent 值仍无 zh 翻译。
- 真机未测 `d200fac7…`。

### §34 补记（2026-12-13 14:50）：已写卡
- 用户说"现在可以上卡我测试了"，本轮经用户明确同意写卡（此前"不要直接写我的卡"是常态约束：**默认不写，每次写都要用户点头**）。
- **已写卡（F: LUMIX）**：`a:\GX9LDR.BIN` = 241,124 B `d200fac7…`、`a:\NOVALANG.BIN` = 67,536 B
  `d9b59638…`；写后逐文件核对 sha256 一致，`Write-VolumeCache F` 已刷新。
- 备份 `F:\_pre_nav8_20261213\` = 旧 `1edb5d58…` + `NOVALANG d303dbf6…`（及 CFG/LUT 共 6 个文件）。
- 自动弹出未生效（Eject 动词发出但卷未卸载），**用户手动安全弹出**。

### §34 补记 2（2026-12-13）：真机测试通过 + 卡根清理
- 用户真机测试**本轮没问题**（分组 / SET 即时改值 / AF/AE 回退 / dirty LED / 中文提示）。
- 卡根清理（用户勾选执行）：删 `_test_lut`（3 个 .cube 测试文件）、`_fail_/_ok_/_bisect_` 调试快照、
  17 个 `_pre_*` 回滚文件夹、Luminol S5 材料（`MODS/` 16 个 .s5p、`LUT/` 4 个 .S5L、`S5_DK.BIN`）。
  DCIM（98 个文件 / 715 MB）与 nova 现役文件未动。
- **回滚备份改存本机**（用户要求"备份放本机，SD 卡里不用留"）：全部 `_pre_*` 已复制到
  `_backups/_card_pre_nav8_20261213/`、`_card_pre_colourgroup_20261213/`、`_card_pre_others_20261213/`（15 个旧夹 / 90 文件）。
- 卡根现役清单：GX9LDR.BIN（d200fac7…）、NOVALANG.BIN（d9b59638…）、NOVAHOLD.CFG、NOVAUI.CFG、
  NOVAUI.LUT、NOVALUTS.BIN、GX9BOOT.RUN、NOVAHOLD.LOG、README.md + DCIM/PRIVATE。


## §35 2026-12-13 16:00：触发方式——静默加载 + AFL 长按唤起（navv9，`0024`）+ SETTLE 3000→1000

用户要求：开机不要自动弹菜单，改为静默加载、长按半秒左右的 AFL 唤起（唤起方式与现在的重呼一致）。
另问「3000 ms 固定睡眠能否去掉」，拍板：**保留睡眠、默认改为 1000 ms**。

### 触发（QUIET）
- **CFG 新键 `QUIET=1`**（默认 0 = 现行为不变）：boot 完全不碰显示——无 SETTLE 睡眠、无取景等待、
  无 swap hook、无合成、不武装 FUSE。载荷只做：门禁/身份、store 加载、图像侧（LUT 查找/应用钩子）、
  驻留键钩，然后等待。日志 `verdict=QUIET-READY quiet=1`。
- **唤起 = 现有重呼路径**：长按 AF/AE ≥ 600 ms（`KH_HOLD_MS`）→ `nav_keyhook_event` → `nav_reopen()`
  → 装 swap hook、下一交换合成菜单。与 Fn2 关闭后的再呼出完全同一条路。
- **QUIET 需要 PERSIST=1**（没有驻留键钩就没有唤起手段）；QUIET=1 + PERSIST=0 被忽略、照旧自动弹
  （日志 `quiet=2`）。静默路径不武装 FUSE（其「成功=第一帧菜单」契约无法在按键任务里落卡写 READY，
  与今日重呼同一取舍）。
- **已知限制**：OSDOFF 在唤起路径不装（nav_reopen 里既有的按键任务死锁规避），静默模式下菜单上会
  看到相机自己的 OSD 叠加——与今天的重呼一致。

### SETTLE 3000→1000
- `DEF_SETTLE_MS` 3000→**1000**：睡眠只是垫场，真正的就绪门是 WAIT 轮询（250 ms × 上限 10 s）与
  PIXGUARD 重试；`SETTLE=` 仍是配置项，现场可覆盖。
- **卡上 `NOVAHOLD.CFG` 显式写着 `SETTLE=3000`，要生效需把该行改为 1000（或删掉该行）**。

### 实现
- `navanav.c`：`V_QUIET=3` + `cfg.quiet`（解析/默认/日志 `quiet=`）；entry 里 `if (!quiet)` 包住
  显示接管段（SETTLE/WAIT/probe/FUSE/install/OSDOFF/SWALLOW/KEYFILTER），UIHOOK/LUT/键钩共用；
  静默返回放在键钩装好之后（`st.done=1` 让键钩开始听长按）。
- **门禁**：check_navv4 新增 QUIET 组 6 个钉子（CFG 键、SETTLE=1000、opt-in 条件、wrap 在睡眠之前、
  键钩装好后才返回、返回先于 entry 尾部合成）+ verdict `QUIET-READY` + 日志 `quiet=`；
  v4-edits.patch 重算（**45**/18/4/8/3）。
- **新测试 `test_navv4_quiet.py` Q1–Q4（16/0）**：Q1 静默装载（verdict / composed=0 / 漏斗未动 /
  帧缓冲与固件帧逐字节相同）；Q2 按住 AF/AE 跨 600 ms 唤起（unicorn 直调 `nav_keyhook_event`，
  漏斗被补丁、下一交换合成菜单）；Q3 无 PERSIST 回退自动弹（quiet=2）；Q4 无 `SETTLE=` 时虚拟时钟
  恰为 1000 ms。Q1/Q2 需在 unicorn 里先种键钩现场原字（`0x041B5C12=0xFE48F7FF` + relay FF 填充），
  否则 IDGATE 对 PERSIST 航班拒 0x35。

### 门禁（离线）
- `FAST=1 SKIP_NOVAHOLD=1` PASS：静态 **529/0**、store **37/0**、order **23/0**、quiet **16/0**、
  LUT host 34+14、CJK pack 97 词/388 字形。
- 产物 **241,212 B / `bf64cd22…`**（`gx9-nova-menu/out/GX9LDR_NAVV4.BIN`）；`NOVALANG` 不变
  `d9b59638…`（67,536 B）。

### 卡
- **未写卡**（默认不写；要上机说一声）。上机需要三步：`a:\GX9LDR.BIN` 换 `bf64cd22…`；
  `a:\NOVAHOLD.CFG` 里 `SETTLE=3000` 改成 `SETTLE=1000` 并加一行 `QUIET=1`（`PERSIST=1` 已有）；
  `NOVALANG.BIN` 不用动。备好的整份 CFG 见 `gx9-nova-menu/out/NOVAHOLD.QUIET.CFG`。

### 已知
- OSDOFF × QUIET：唤起的菜单没有 OSDOFF（相机 OSD 叠加可见），与今日重呼一致；要彻底解决需把
  `osd_off_install()` 挪到安全上下文（留待后续）。
- FUSE 在静默路径不武装（日志 `fuse=1` 但 READY 不写，语义是「本航班没有显示接管」）。
- 旧像素/band 预言未更新不变，构建继续 `FAST=1 SKIP_NOVAHOLD=1`；真机未测 `bf64cd22…`。

## §36 2026-12-13 晚：QUIET 真机排障——冷启动坏、热重启好（navv10 `339ff6ed`）

### 时间线与一次误读（先纠正）
- `bf64cd22`（navv9 QUIET 首版）已写卡。用户实测：**开机不弹菜单 ✓（QUIET 生效），AFL 无法唤起 ✗**；
  再测（换构建前后共两次）依旧。
- **误读纠正**：我一度把卡上 `NOVAHOLD.LOG`（14:39，`gxld=0x3ADBC`=241,084）当成 navv9 的会话日志来分析
  （里面有 `reopen=1`、`edits=5`、`pagesw=16` 的"活会话"）——那其实是 **navv8（d200fac7）的测试会话**。
  关键证据是时间戳：该日志 14:39 写于 navv9 写卡之前，navv9 航班**从未覆盖它**。
- **结论修正**：navv9 载荷在两次开机里都没写过日志 = `entry()` 没跑完（任何跑完的 entry 都必写日志，
  静默分支也有 log_entry）。开机不弹 + AFL 无反应 + 日志不动，三件事同源。
- 本地 `payload_seal.py verify`：卡上 `bf64cd22`、备份的 `d200fac7`、新构建全 **PASS**（CRC 匹配），
  排除"封签坏导致载荷静默不跑"。

### navv10 构建（`339ff6ed`，241,536 B）——诊断先行
- **开机面包屑**：entry 第一行 `p_file_write(LOG_PATH, "NOVA-GX9 when=boot\n")`，三种结果定案
  （只剩面包屑=entry 中途死 / 旧日志=加载器没跳入 / 完整日志=载荷没问题）。写预算升为
  boot/entry/final 三次 truncate-write。
- **入场第一行收残留钩子**：`keyhook_armed() → keyhook_release()`（恢复键扫描现场原字）+
  新增 `nav_lut_apply_retarget()`（LUTKEEP 驻留的 apply 蹦床字面量重指本版，不解除武装）。
  动机：换构建后 `keyhook_wrap`/`nav_lut_apply_hook` 在镜像内偏移改变，上一航班驻留钩子的
  跳转字面量指向旧偏移 = 每次扫描/apply 往新镜像里乱跳。
- `AFLHOLD=`（200..5000，默认 500 ms，原固定 600 偏长）、PROBE-2 计数器真正接线
  （`kh0/khkw/khaf/khhit/khrc/khmax`——此前只声明打印、从未递增）、`MAGENTA=1` 洋红合成诊断、
  日志 `scr=`（匹配 LCD/TV 记录）、`quiet=`。测试 `test_navv4_quiet.py` Q1-Q5（19/0）。
  门禁 541/0；v4-edits.patch 45/18/4/8/3。

### 真机结果（本轮，用户口述）
- **冷启动（拔电/冷电池起）**：AFL **无法唤起**菜单。
- **热重启一次（不拔电，RAM 保留）**：**正常**——AFL 唤起、菜单可用。
- 卡上现有日志（navv10，`when=install verdict=QUIET-READY`）：`quiet=1 keyhook=0`（静默装载成功、
  键钩武装）、`kh0=1`（钩子见过空闲字、待命）、**`khaf=0 khhit=0 khmax=0`（钩子从未见到 AFL 长按）**、
  `reopen=0`、`composed=0`、无 final 行。该日志是**最后一次（热）启动的入场快照**（写于 entry，
  后续没有 final 覆盖——热启动那次应是带着开着的菜单关的机）。

### 结论与下一嫌疑（待一轮带标记的实测定案）
- **残留钩子乱跳理论反转**：热（RAM 有残留）反而好、冷（RAM 干净）反而坏。早释放/重指保留
  （是正确防护），但不是本次冷启动故障的解释。
- **新主嫌 = 冷启动时机**：QUIET 装载不等显示器（去掉了 SETTLE/WAIT），entry 很快返回；此时
  相机显示层可能还没就绪。按 AFL → `nav_reopen` → `install` 可能成、合成被 pix_guard 拦
  （`PG_FORCE_AFTER=8` 强行放行、`PIXRETRY=300` 放行上限）或合成后被固件的显示初始化刷掉；
  更关键的是**隐形会话期间 `st.done=0`，钩子对一切 AFL 按键直接 return**——第一下没看见，
  后面全被吞。热重启时显示层已就绪，一按就成。
- 次嫌：冷启动时 `install()` 的前置内存条件（stub 槽 FF 填充、漏斗原字）或键扫描结构初始化
  时机（`kw==0` 待命采样）。
- 候选修法（下一轮）：唤起时显示层未就绪则**挂起等待**而不是放行/释放；或冷启动后给唤起加
  "显示就绪再合成"的门；或 AFL 在隐形会话期间按住 ≥阈值时强制重走唤起。
- **真机日志是热启动快照**，冷启动现场已被覆盖；下轮构建加"冷启动场次标记"后再取证。

### 卡
- 现卡 = `339ff6ed…`（navv10）+ `NOVAHOLD.CFG`（QUIET=1/SETTLE=1000/AFLHOLD 默认）。
  备份链：`_backups/_card_pre_nav9_20261213/`（navv8 d200fac7 + 14:39 日志）、
  `_card_pre_nav10_20261213/`（bf64cd22 + 旧日志）。
- **工作方式确认**：默认不写卡、回滚存本机、卡上不留测试残留（维持 §34 补记规则）。
- 差异快照 `patches/gx9-nova-menu/0025-summon-diag-2026-12-13.patch`（`d646082` → navv9+navv10
  提交的全量差异，含 0024 的 QUIET/SETTLE 部分；0024 保留为过程快照）。

## §37 2026-12-13 18:05–19:10：LUT 持久化 / S5L 17³ / Fn2 退出 + 首次冷启动排障（`0026`–`0028`）

三轮连续构建，均写卡并被下一轮替换；当前卡 = `0028` 的 `00a8b62f…`（244,528 B）。

### 0026（18:05）：LUT 持久化 + LUT 页 A/B 两态

**上机根因**（navv10 `339ff6ed` 日志）：`lutn=5`（GR-HI + 4 个 cube 槽）说明包/槽扫描正常，
`lutsel=2` 说明菜单选择链路正常；但 `apst=-5 apcalls=0 apwrite=0` —— 安装时 `nav_lut_sel()`
判成 0，apply 钩子根本没装，菜单里 9 次切换只改内存。`NOVAUI.CFG` 的 `LUT_IDX` 仍是 1
（`NOVAUI.LUT` 的 `LUTSTR=4` 写入成功）。

**修复**
- `nav_lut_apply_install()` 即使 prepare 失败也装钩子（`g_apply_write=1`、select hook 照设），
  `apprep=` 记 prepare 结果；
- entry 对 store/pack 各加一次延迟重试（20 ms×3）；
- 包暂时读不到（`n==0`）时选择请求仍写 store；
- 选择同时写进已验证可写的 `NOVAUI.LUT`（`LUTSEL=`，启动优先读它）；
- store 保存加一次重试并记 `nsave/nfail/npend/nofile`；
- 交互：仅 LUT 页改为 A/B 两态。A = 选中行；B = 调节值（页眉 `EDIT`、值块 `< >`、
  页脚 `SET Next / AF/AE Prev / <> Leave / Fn2 Done`）。第一次 SET/AF-AE 进入 B，第二次才改值；
  BACK 先退出 B，再按才关菜单。其他页面保持“SET 立即改值”。

**门禁**：`FAST=1 SKIP_NOVAHOLD=1` PASS：静态 541/0、store 37/0、order 28/0、quiet 19/0、
LUT/cube host 全过；`test_navv4_edit.py` 19/0。全量 `test_navv4_pages.py` 仍是 navv6 前的页面表
（已知过期，不是本次回归）。产物 **242,788 B / `94814b0a…`**；`NOVALANG` 仍 `d9b59638…`；
已写卡（后被 0027 替换；回滚 `_backups/_card_pre_lutfix_20261213/`）。

### 0027（18:50）：LUT 切换卡顿 → S5L 17³ + 4 槽缓存

**根因**：每次切到 `.cube` 都在菜单/显示钩子里同步读 1 MB、解析 35,937 行；只有一个 9³ 缓存槽，
A→B→A 会重读 A。上机反馈“能切换但很卡”。

**格式**：S5L1（LumiMod/Luminol，MIT）：64 B 头 + 2,944 B 9³ `0xBEEF`（GX9 不用）+
19,652 B Direct-YCbCr 17³。17³ 节点 `0,16,…,255` 包含 GX9 9³ 节点 `0,32,…,224,255`，
直接取子集（`255` 用 16）；8-bit → 6-bit（`(v+2)>>2`）。

**载荷**：新增 `nav_lut_s5l.c/.h`；`nav_lut.c` 四槽优先 `LUT00.S5L..LUT03.S5L`（否则 `.cub`），
每槽 2,187 B 缓存；S5L 标题进菜单；`luterr=8` 表示 S5L 头/CRC/读失败。
**工具**：`tools/bake_s5l_gx9.py`（cube → 17³/33³ GX9-delta 表 → S5L1；标题/style/CRC/batch/info）。
**精度**：S5 助手默认 clip 与现行表超范围 maxdiff 29；GX9-delta 版 GL200/Kodak/HASSELBLAD/
Polaroid 全部 maxdiff=1、无一 >1（4 张真实 S5L 经载荷 C 解析器复核）。
**门禁**：静态 541/0、store 37/0、order 28/0、quiet 19/0、S5L host ALL PASS；BSS 453,596 B，
槽尾余量 479,260 B。产物 **243,716 B / `545e603f…`**，已写卡（18:48；回滚
`_backups/_card_pre_s5l_20261213/`）。
**真机**：用户确认“一切生效”（切换、标题、画面）。

### 0028（19:10）：Fn2 退出泄漏修复 + 首次冷启动排障

**Fn2 → Q.MENU**：`nav_release_all()` 不再立即 `keyfilter_release()`；退出时把 keyfilter
缩窄为 `KF_K_FN2` 并保持到键松开 +150 ms，由驻留键钩释放（`kfg=` 可验）；`kf_filter`
对 group D 只清 Fn2（0x80），功率/快门位不动。
**真机**：用户确认 Fn2 退出 ✅，不再弹 Q.MENU。

**首次冷启动（真机后仍未解决）**
- 干净 entry（键字为 0）直接武装键钩；
- AFL 阈值到达先 `rec_load`，显示记录未就绪就挂起，并在 100 ms×10 / 2.5 s 内重试；
- 上一趟的 `kh_n/kh0/armed/hits/rc/done` 在下次开机以 `pkh_*` 写日志；
- `nav_reopen` 成功但 3 s 内没有 compose 时，`hook_swap` 看门狗 `nav_release_all()+unhook()`
  交还相机（`rwd=1`），避免 `st.done=0` 的隐形会话吞掉后续 AF/AE；
- entry 新增 `when=boot-lut` / `when=boot-key` 面包屑；卡上日志最后一行就是停点
  （`when=boot` 表示死在 store/LUT 之前）。

**门禁**：`FAST=1 SKIP_NOVAHOLD=1` PASS：静态 541/0、store 37/0、order 28/0、quiet 19/0。
产物 **244,528 B / `00a8b62f…`**；`NOVALANG` 未变；已写卡（回滚
`_backups/_card_pre_cold2_20261213/` = `1c3d2bc6…` + 4 个 S5L + 旧 `NOVAUI.LUT`）。
**真机**：Fn2 ✅；**首次插卡冷启动仍无法唤起 ❌**（热启动后才行），看 `pkh_*` / `when=*`（O16）。

### 卡与源码（本轮结束时的现场）
- 现卡：`00a8b62f…` + `NOVALANG d9b59638…` + GR-HI `b80f55fa…` + `LUT00..03.S5L`；
  `NOVAHOLD.CFG` = `QUIET=1 SETTLE=1000 PERSIST=1 KEYFILTER=1 PIXGUARD=1 OSDOFF=1 SWALLOW=0
  LUTAPPLY=2 LUTKEEP=1`；`NOVAUI.LUT` = `LUTSTR=3` + `LUTSEL=5`；`NOVAUI.CFG` 仍 `LUT_IDX=1`（O17）。
- 源码：兄弟工作树 `f2b-lut-apply-hook` @ `26ae31f`（navv10）+ **工作树未提交的 0026–0028**
  （12 个修改文件 + `nav_lut_s5l.c/.h`、`test_nav_lut_s5l.c` 新增）；补丁 `0001..0028`。
- **参考实现动态（未复验）**：`origin/main` 已到 `d7ad69a`（navv51 / stage 2）——真机 GX9 菜单可用，
  reset loop 由 boot guard + RAM fuse 解决，864 三栏 + Fn2，OSD 平面整场关闭（`osd0=0x10001C40`）
  消除 AF 叠加框；film 页 SET 仍在显示回调里读卡（`filmpend=0`）。只作参考线索，不入“已验证”。

## §38 2026-12-13 晚：LUT 浮窗专项启动报告（下一阶段入口）

- 下一阶段 = **LUT 浮窗**：不冻结交换，在每帧交换前把卡片画进即将显示的 buffer，再让固件正常
  swap（`hook_swap` 的 float 分支 `return 0`）。当前全屏菜单是冻结交换（`compose` + `return 1`），
  不是浮窗；原路线图 P1 已完成，不要重做。
- 关键未知（P0 必答）：新帧在 `back` 还是 `front`；显示层是否认 alpha；不冻结叠加是否残留/撕裂；
  每帧混合成本。`gx9_swapprobe` 的设计是“冻结 + 画 front”，未找到上机记录。
- 推荐 P0 做在 navv4 里（同一漏斗钩子、CFG、日志、卡），加 `FPROBE=1`；不要复活旧探针的部署链。
- 报告：`docs/analysis/LUT-浮窗-启动报告-2026-12-13.md`（项目区根目录有同名工作副本）。
- 当前约定不变：默认不写卡，P0/P2 上机前需用户明确点头；工作树 `0026–0028` 未提交，勿 reset。

## §39 2026-12-13 22:00–22:30：LUT 浮窗 A 路线落地并验证（navv23，已存档）

- **做了什么**：把 Luminol 的 Live View LUT picker（`_refs/Luminol/plugins/lut17.c:5201`）
  移植到 GX9 的 CPU raster 路径。新增 `nav_float.c/.h`（卡片绘制、软件 alpha 混合、键位、
  catalog 窗口、FPROBE），`navanav.c` 加 `hook_swap` 浮窗分支（**`return 0` 不冻结**）、
  CFG（`FLOAT/FPROBE/FTARGET/FBLEND/FALPHA/FWAIT/FLIVE/FKEY_PREV/FKEY_NEXT/FRECT*`）、
  entry/reopen/release 生命周期与日志（`fl/fp/ftgt/fblend/falpha/fwait/fframes/fpx/fcost/fsel/fscr/frect`）；
  `nav_lut.{c,h}` 加只读 `nav_lut_is_s5l()`。
- **关键设计**：卡片画在 `band_buf`（864×48），`nav_float_blit()` 逐像素
  `mul8()` 混合进固件即将扫描输出的 buffer，**矩形外一个像素不写**，结果 alpha 固定 255
  （不依赖显示层认不认 alpha）。卡片 320×368 @ (20,56)，Luminol 376×432 的 0.85 等比缩放，
  6 行 × 41 px，琥珀 `#F0AD14`，烟熏玻璃 `#0B0D12D4`。
- **验证**：host `test_nav_float.c` 450 组 alpha/颜色与浮点参考实现 ±1 LSB 内一致；
  unicorn `test_navv4_float.py` **28 项 PASS**（F1 交换真实发生不冻结、F2 矩形外零字节变化、
  F3 日志、F4 `FTARGET=0/1/2` 分别写 back/front/both、F5 Fn2 恢复 funnel）；
  静态门禁 **541/0**，store 37/0、order 28/0、quiet 19/0；镜像 248,760 B 两次链接字节一致。
- **默认关闭**：`FLOAT`/`FPROBE` 默认 0，现有全屏菜单路径零改动。
- **真机未测**（需用户点头写卡）。
- **存档**：`_backups/navv23-float/`（全部改动文件 + `README.md`，含恢复命令与卡上测试矩阵）。
  设计：`docs/analysis/LUT-浮窗-设计-2026-12-13.md`。
- **路线切换**：用户决定主攻 **B 路线**（内核 OpenVG HUD，Luminol 原实现），A 路线封存为退路。
  B 路线的静态逆向由并行会话负责（`out/openvg-probe/`）；本会话从**接口契约 + 移植差距表 +
  真机只读探针**切入，产物不重叠。

## §40 2026-12-13 23:40：确立开发基线——代码迁入本仓库，其余项目降为参考

- **问题**：navv1–navv23 的全部代码此前在 `D:/1Agents/LUMIX/gx9-nova-menu`，
  其 origin 是 `angelevil-code/gx9-nova-menu`（**上游 fork，无写权限**）。
  本地 `f2b-lut-apply-hook` 领先上游 **62 个 commit 且不在任何远端分支上**——
  目录一旦损坏，23 个迭代只剩 `patches/` 可重建。本仓库只存文档与补丁，靠单向同步。
- **动作**：把代码闭包整体迁入本仓库，**保持相对路径结构不变**
  （`build_navv4_local.sh` 的 `$NOVA = port/gx9/../..` 在新仓库根同样成立，脚本一行未改）：
  - `port/gx9/`（35 MB：navv4/navv3/navv2/navlib/nova_min/nova_ui/cjk 含 19 MB 字体/
    luminol/novahold/novanav/hookdraw/sdk + 全部工具脚本 + `nova_payload_gx9.ld`）
  - `repo/`（上游 NOVA 源码，`gfx.c`/`assets.c`/`menu.h` 是受保护构建输入）
  - `tools/env.sh`、`tools/payload_seal.py`
  - `out/` 的 4 个受保护历史 BIN（provenance 门禁校验 sha256）
- **迁移必改的两处**（不是代码问题）：
  1. `port/gx9/navv4/out/protected-before.txt` 重建——它是**路径/大小/mtime** 清单，
     复制会改变所有 mtime，旧基线永远不可能匹配。重建方式见迁移记录 §2.1。
  2. `.gitignore` 增加 `port/gx9/*/out/`、`repo/**/out/`、`__pycache__`。
- **验证**：`FAST=1 SKIP_NOVAHOLD=1` 在新位置 **541 checks / 0 failed**；
  镜像 `out/GX9LDR_NAVV4.BIN` **249,964 B**；store 37/0、order 28/0、quiet 19/0。
- **基线口径（此后固定）**：
  | 仓库 | 定位 |
  |---|---|
  | `gx9-nova-lab` | **唯一开发基线**：代码 + 构建 + 门禁 + 文档 + 真机实验 |
  | `gx9-nova-menu` | **参考项目（只读）**：上游对照，不再开发 |
  | `_refs/`（Luminol、novax9、nova…） | **参考项目（只读）** |
- **文档同步**：`README.md` §1/§5.1/参考项目、`docs/PROJECT-MAP.md` §0/§1/源码行、
  项目区 `README.md` 均已改写；新增 `docs/analysis/代码迁入与仓库关系-2026-12-13.md`。
- **遗留**：`gx9-nova-menu` 那 62 个 commit 的 git 历史未并入（文件字节相同，
  历史留在原 checkout）。如需完整历史，可用 `git bundle` / `git filter-repo` 再处理。

## §41 2026-12-13 23:40–23:56：VGRECT 三级探针落地并写卡（B 路线首次上机准备）

- **目标**：把"能不能在 GX9 上直接用固件 OpenVG 画东西"从推断变成一次上机可答的问题。
- **实现**：`port/gx9/navv4/navanav.c` 的 `hook_swap` 里加三级链，逐级门控：
  | 级别 | CFG | 动作 | 风险 |
  |---|---|---|---|
  | 1 | `GAPIPROBE=1` | 读 `eglGetCurrentContext()` + `[ctx+8]`，记 `gctx/gapi/gready` | **零**（图形栈每帧都在做） |
  | 2 | `+GAPIVG=1` | 再调 `vgGeti(VG_MATRIX_MODE)` + `vgGetError()` | 小（全 payload 唯一进固件图形栈处，单独开关） |
  | 3 | `+VGRECT=1` | 每帧画一个半透明琥珀矩形，持续 `GAPDRAW=180` 帧 | 中（第一次真写像素到取景） |
  每帧 `return 0` 放行，不冻结、不耗预算；`GAPDRAW` 帧后 unhook + 写最终日志。
- **绘图细节**：矩形是 VG 路径（MOVE_TO + 3×LINE_TO + CLOSE，S16 坐标，实心 paint），
  用 `vg_draw_path_dmp`（Luminol 实际用的 DMP 变体）。颜色是 4 个 **float 位模式**
  （payload 是 `-mfloat-abi=soft` 且不链 libgcc，`(float)v/255` 会拉进
  `__aeabi_ui2f/__aeabi_fdiv`）—— 琥珀 240/173/20，60% alpha。
  Y 按 480（实测面板高）翻转。
- **本轮发现的三个真实缺陷**（都已修）：
  1. **`187dd4b` 的探针日志加到了错误的 checkout**：一条 `cd A || cd B` 回落到了
     `gx9-nova-menu`，导致那次提交的探针"读值但不输出"——比没有探针更糟。现在日志在
     正确位置，含全部新字段。
  2. **`entry()` 的全屏 compose 没排除 GAPIPROBE**：探针飞行会先画一屏冻结菜单，
     把取景盖掉。已加 `!cfg.gapiprobe`。
  3. **`out/gx9_dec/` 迁移时漏了**（98 MiB 解密分区，`test_navv4_store.py` 的输入）：
     store 套件 `FileNotFoundError` → `set -e` 让脚本在 seal 前退出 → 卡上会留 12-10 的旧
     BIN。已补入并加 `.gitignore`（固件内容，与 `out/mem/*.bin` 同规则）。
- **卡上状态**（2026-12-13 23:55 写入）：
  `GX9LDR.BIN` **251,020 B / sha256 `afed1607…`**；`NOVAHOLD.CFG` = `QUIET=0 SETTLE=1000
  PERSIST=1 KEYFILTER=1 PIXGUARD=1 OSDOFF=1 SWALLOW=0 LUTAPPLY=2 LUTKEEP=1 GAPIPROBE=1
  GAPIVG=1 VGRECT=1 GAPDRAW=180`；新增 `VG-TEST.txt`（卡上测试说明与判读表）。
  **`QUIET=0` 是刻意的**：`QUIET=1` 不装 swap hook，探针永远不会跑。
- **备份**：`_backups/_card_pre_vg_20261213/`（写卡前全部根目录文件 + DCIM 文件清单；
  DCIM 未复制，只记了 115 个文件的清单用于事后核对）。
- **待做**：真机验证。判据见卡上 `VG-TEST.txt` 与
  `docs/analysis/OpenVG-GX9地址表-2026-12-13.md` §8。

## §42 2026-12-14 00:00–01:00：OpenVG 路线六次飞行——调用全通，像素落点未知

### 六次飞行的时间线（每次都是真机）

| # | 载荷 / 开关 | 结果 | 被什么挡住 |
|---|---|---|---|
| 1 | GAPIPROBE=1 | `gctx=1`、`gready=0`、没画 | 我拿 context 指针推 API id（`0x847F99E8` 返回的是标志位，不是指针） |
| 2 | +GAPISURF=1 | `gsgerr=0x30A1`、`gsdraw` 与 record 一致、`gsdmatch=1` | ——（这一轮定位了问题 1） |
| 3 | +VGRECT=1 | 对焦框消失、触摸对焦失效、几秒后恢复；无矩形 | 我销毁了固件正在用的 paint；没设 identity 矩阵 |
| 4 | 状态保存/恢复后 | `verdict=REFUSE why=0x31 frames=0` | **fuse 拒绝**：三次探针飞行被记成三次崩溃（我跳过 compose 时连 `fuse_ready()` 一起跳过了） |
| 5 | +fuse 修复 | `gready=1 gvgm=0x1400 gvge=0 vgstep=2 gdframe=180`，仍无矩形 | 对焦框仍消失；像素不可见 |
| 6 | +VGCLEAR=1（vgClear 色带） | 同样全部成功，屏幕零变化 | **当前卡点：像素落点未知** |

### 已经确证的（真机证据，不是推断）

1. **VG 入口可用**：`vgGeti(VG_MATRIX_MODE)` 返回 `0x1400`（合法），`vgGetError()==0`。
2. **context / API / surface 都对**：`eglQueryAPI()` 返回 `0x30A1`；
   `eglGetCurrentSurface(EGL_DRAW)` 等于 record 的 surface（`gsdmatch=1`）。
3. **我们确实与固件共用同一个 VG context**：第 3 次飞行时对焦框消失、触摸对焦失效，
   几秒后自行恢复——这是直接的行为证据。
4. **两种绘制路径都"成功"但都不可见**：`vgDrawPathDmp`（矩形）与 `vgClear`（色带）。

### 当前问题（精确表述）

> **OpenVG 调用全部成功返回，但像素没有出现在面板上。**
> 不是"能不能调"的问题（已确证），而是"画到了哪里"的问题。

六条互斥假设与各自的验证手段，见
[`docs/analysis/OpenVG-像素不可见-问题描述-2026-12-14.md`](../docs/analysis/OpenVG-像素不可见-问题描述-2026-12-14.md) §2：
H1 画到 back 但被重绘覆盖 / H2 画到第三块 buffer / H3 viewport 不符 /
H4 固件在我们之后又画了一遍 / H5 合成丢弃 alpha / H6 `vgClear` 在该实现中不产生可见输出。

### 本轮新增的探针（待上机）

- **`GPXPROBE=1`**：在 `vgClear` 前后读 front/back 各两个采样点（`gpxb0..3` / `gpxa0..3`），
  直接回答"像素有没有落到一个我们能叫出名字的 buffer 上"。这是现有探针一直缺的一环
  （此前只读返回值，不读像素）。
- **`VGSOLID=1`**：用 alpha=255 画同一条带，把 H5（合成丢弃 alpha）从其余假设里分开。

当前卡：`GX9LDR.BIN` **252,604 B / sha256 `e7205bc8`**，
`NOVAHOLD.CFG` = `QUIET=0 … GAPIPROBE=1 GAPIVG=1 GAPISURF=1 VGCLEAR=1 VGSOLID=1 GPXPROBE=1 GAPDRAW=180`。

### 结论不下的判断

**不下"OpenVG 路线不可行"的结论。** 已证与未证必须分开：
"能不能调"已证；"像素能不能到面板"未证，且有 6 条可验证的解释而非一个死结。
下一轮一次上机即可把 6 条砍到 1–2 条。

## §43 2026-12-14：OpenVG 第一次可见——以及它带出的四个问题

### 突破

`VGMIX=1`（VG 画进 `back` + CPU 把一条带拷到 `front`）之后，操作者确认：

> **看到了，一直在闪烁；下半屏没有，大概上半屏区域有。**

这是路线 B 第一次让 VG 画的像素出现在面板上。同时验证了三件事：

1. VG 的像素**确实上了屏**（不再是"调用成功但看不见"）；
2. **Y 映射是 `y_mem = 719 - y_VG`**——`vgClear(0,480,864,240)` 落在内存行 0..239，
   正是屏幕上半部分；
3. **区域叠加在原理上成立**：只覆盖 240 行，其余画面正常。

### 关键数据（同一份日志）

```
gpxb0=0x00000000 -> gpxa0=0xF0AD14FF -> gpxnb0=0xF0AD14FF
gpxnf0=0x00000000
idx=1  idxflips=0  pshown=0x09DB0800  front=0x09DB0800  back=0x09A2C800
vgstep=2  vgret=0  gvge=0  blitrows=240  vgmix=1
```

**确定的机制**：GX9 在这套配置下**不交换缓冲区**（180 次交换 idx 一次未翻转、plane 恒指
`front`）。固件直接渲染 `front`，EGL 的 `back` 是死缓冲。凡画进 `back` 的像素必须由 CPU
搬到 `front` 才可见。

### 四个遗留问题

| ID | 问题 | 状态 |
|---|---|---|
| **P1** | **闪烁**：拷贝只存活于「funnel 返回 → 固件下次渲染 front」的窗口内，`gpxnf0=0` 证明下一帧已被覆盖 | 已加 `blitms=` 计时，待一次飞行区分"拷得慢"还是"窗口不稳" |
| **P2** | **对焦框仍消失**（每轮都有）：仅保存/恢复了 5 项状态，Luminol 是 13 标量 + 4 矩阵 + 2 paint | 缺口最可能在 `VG_MASKING`/`VG_FILL_RULE`/`VG_IMAGE_MODE`/`VG_RENDERING_QUALITY` 与其余三矩阵 |
| **P3** | `eglQuerySurface(dpy=0,…)` 返回 `qw=0 qh=0` | surface 尺寸只能从采样反推（720 高） |
| **P4** | 半透明（alpha<255）的合成行为未验证 | 只在 alpha=255 下确认过格式为 `0xRRGGBBAA` |

### 已成立 / 未达成

**已成立**：调 VG ✅ 硬件光栅化 ✅ 像素上屏 ✅ 只覆盖指定区域 ✅
**未达成**：无闪烁叠加 ❌ 不干扰固件 ❌

### 下一步（三选一，见文档）

- **A** 用 `blitms=` 量化闪烁根因（成本最低，一次飞行）
- **B** 换到第二 OSD 平面（`osd_off.h` 记录 v[9] 未使用）——从根上消除竞争与闪烁
- **C** 接受当前形态，先做 6 行浮窗卡片，验证版式/键位/LUT 联动，回头再治闪烁

**推荐**：A → 若无法低成本解决则 B；C 可与 A/B 并行。

文档：`docs/analysis/OpenVG-可见性突破与遗留问题-2026-12-14.md`（含四条工程教训：
采样点须覆盖可能映射、cache clean 不是 GPU 屏障、日志缓冲要留余量、"返回成功"≠"像素到位"）。

## §44 2026-12-14：Luminol 移植第二轮调研——六个实现模式

- **做法**：不再找地址，改读上游「怎么实现」。精读 `s5_ui_render.c`（前置门、状态保存/恢复、
  图元、FDL 文字、GPU 句柄生命周期）、`plugins/menu_bg.c`（页面合成器链式 BL 钩子）、
  `plugins/cinhud.c`（HUD 注册/可见性）、`plugins/lut17.c`（picker 版式），
  逐条对照本仓库 `navanav.c` / `nav_float.c` / `s5_fw_api_gx9`。
- **六个模式**：M1 合成器挂点（next_fn 之后、present 之前直接写 front）、
  M2 S16 + `vgDrawPathDMP` 图元、M3 FDL 三步 + `translate/scale(1,-1)`、
  M4 13 标量 + 4 矩阵 + 2 paint 状态纪律、M5 HUD 注册/可见性门控、
  M6 EGL epoch / 句柄失效 / 前置门。
- **三条新判断**：
  1. **J1 闪烁的正解是换挂点**：`idxflips=0`/`gpxnf0=0` 证明窗口问题不是拷贝速度问题；
     上游 menu_bg 在「合成之后、present 之前」写 front，正是地址表 §8 的
     `0x847F3310` / `0x847F3454`。下次真机先做 `FHOOK` A/B，再谈 NEON。
  2. **J2 FDL 是唯一真实缺口**，且接口与 S5 不同（`0x847FD316`/`0x847FD962` 是布局/绘制，
     不是 create/draw path）；不阻塞矩形 HUD，排到第二阶段。
  3. **J3 P2 零新地址可修**：`navanav.c:1639-1696` 只保存 6 项，上游是 19 项；
     补齐 `vg_geti/seti/getf/setf/getfv/setfv/get_paint` 即可（全部已绑定）。
- **文档**：`docs/analysis/Luminol上游精读与GX9对照-2026-12-14.md`（含上游/本仓库行号索引、
  不移植清单、A1–A5 动作、风险表）。同步 `docs/analysis/README.md`、`docs/INDEX.md`。
- **下一步顺序**：A2 状态补齐（不写卡）→ A1 present 挂点静态确认 + 跳板余量 →
  A3 图元几何单测 → A5 一次飞行（blitms + FHOOK A/B）→ FDL 逆向 → 第二 OSD 平面只读探针。
- **约束不变**：默认不写卡；工作树 dirty 勿 reset；`0x0F000000+` 原厂 OSD 区绝不写。

## §45 2026-12-14：A2 状态括号 / A1 present 挂点 / FDL 逆向

- **A2（已落地，未写卡）**：把 OpenVG 状态括号抽成 `port/gx9/navv4/nav_vg_state.{c,h}`，
  保存 10 个 int + 线宽 + 2 paint + `CLEAR_COLOR` + 4 矩阵，设 9 项已知状态，恢复严格逆序；
  `vg_clear_try` / `vg_rect_try` 的 4–6 项临时保存删除。新增 `test_nav_vg_state.c`
  （host，`-DNAV_VG_STATE_HOST -DS5_FW_HOST`），断言 save 35 次 / restore 22 次调用顺序与嵌套 no-op，
  **PASSED**。构建：镜像 **253,476 B**，静态门禁 **541/0**，store 37/0、order 28/0、quiet 19/0，
  两次链接字节一致，`build_navv4.sh: PASS`（FAST=1，UI/OSDOFF 未跑）。
  - 构建脚本 `build_navv4_local.sh` 增加 `nav_vg_state.c` 的编译/链接与 host 测试；
    `v4-edits.patch` 重新生成后 hunk 数仍为 44（pin 未变）。
  - 构建时 CJK 字体需 `NOVA_CJK_FONT=fonts/NotoSansSC-VF.ttf`（默认路径的 Noto OTF 不在本机）。
- **A1（静态确认，未写卡）**：`docs/analysis/OpenVG-present挂点-静态确认-2026-12-14.md`。
  两处 `bl 0x047F420A`：`0x047F3314` / `0x047F3454`，均为 4 字节 BL、前后无 IT/PC 相对依赖、
  返回值被下一条覆盖、原目标相同 → 可链式且可共用跳板。站点到 `0x03E9F0E4` 均 9.33 MiB；
  槽余 28 B，20 B 共用跳板刚好够（余 8 B），建议先 A 接法验证、再迁新 104 B 槽。
  `sites.h` 增量草案在文档 §4（落地需同步 `hookdraw/sites.h`）。
- **FDL（静态逆向，未写卡）**：`docs/analysis/FDL-GX9接口逆向-2026-12-14.md`。
  - `0x847FD316(ctx, utf8, len≤50, flags, out)`：布局；检查 `[ctx+0xc]==1`，调用
    `0x8480E4D2/0x848112DE/0x847FC792/0x847FC8AC`，结果写 `out`。
  - `0x847FD962(ctx, fontA, type, fontB, fontC)`：三次 `0x848018FA` 槽查找 + `0x848018EE`
    取槽（`*(u32*)ctx + id*0x44`），尾跳 `0x847FD588` 核心绘制。
  - 三个全局：`0x07DF2A74` 槽表/引擎上下文、`0x07DF29FC` 字体缓冲池（+0/+4/+8/+0xC）、
    `0x07DF2A64` 字体度量/槽尺寸因子；`0x07DF2A58..0x74` 推断为同一结构。
  - **结论**：GX9 没有 S5 的 `text_create_path/draw_path` 薄封装，必须写自己的封装；
    不阻塞矩形 HUD，排第二阶段。
- **下一步（需要用户点头才能写卡）**：
  1. 一次飞行验证 A2：`GAPIPROBE=1 GAPIVG=1 VGCLEAR=1 VGMIX=1 GPXPROBE=1`，看对焦框是否恢复、
     `blitms=` 是否 < 2 ms；
  2. 同一飞行或下一次：present 前 A 接法（`0x047F3314`/`0x047F3454` 共用 20 B 跳板）画卡片，
     看闪烁是否消失；
  3. FDL 只读探针（G1/G2/G3 三个全局 + 相邻字段），一次飞行。
- **文档索引**：`docs/analysis/README.md`、`docs/INDEX.md` 已补 A1/FDL 两篇。

## §46 2026-12-14：FHOOK（present 前跳板）与 FDLPROBE 落地

- **FHOOK**：`stubp.S` 链接在 `0x03E9F0E4`（28 B，正好用完 swap 48 + OSD 28 之后的槽尾）；
  两站点 `0x047F3314` / `0x047F3454` 改写为 B.W `0x9EE6F6AB` / `0x9E46F6AB`，共用跳板；
  `fhook_install()` 校验两站点原字、槽 0xFF/自认、B.W 编解码回验、逐字节读回；
  `present_hook()` 每帧计数，`FHDRAW=N` 时在 front 顶部写 48 行琥珀带
  （cache clean_inv → p_poke32 → flush）；`fhook_remove()` 只恢复持有我们 B.W 的站点。
  CFG `FHOOK`/`FHDRAW` 默认 0；日志 `fhook/fhst/fhf/fhr/fhp`。
  `test_navv4_fhook.py`（unicorn）**20/0**：安装、release 恢复、FHOOK=0 零写入、
  站点原字错误时 `fhst=0x29` 且两站点都不写。
- **FDLPROBE**：`fdl_probe_run()` 在 entry 一次读取 `0x07DF2A74/0x07DF29FC/0x07DF2A64/
  0x07DF2A58/0x07DF2A00`，对 plausible RAM 指针解引用前 2–3 字；只读、默认 0；
  日志 `fdlp/fg1/fg2/fg3/fa58/fa00/f1a..f3b`。
- **构建**：`FAST=1 SKIP_NOVAHOLD=1` 门禁 **541/0**；store 37/0、order 28/0、quiet 19/0、
  FHOOK 20/0；镜像 `out/GX9LDR_NAVV4.BIN` **255,592 B**，
  sha256 `fd9b44a9655b6e070b9e302c31003eee9daa098210231718e5093f0bf7f9ef87`。
- **完整构建的既有遗留**：`test_navv4_pages.py` 仍按旧 11 页平面模型断言
  （page 0 = Interface / 4 行），与当前 7-rail + Colour 子页模型不符；与本轮三功能无关，
  重写该测试应另开任务。本轮飞行说明已注明。
- **文档**：`docs/analysis/FHOOK-FDLPROBE-飞行说明-2026-12-14.md`（配置 A/B/C、判读表、回退、
  写卡清单）；`docs/analysis/README.md`、`docs/INDEX.md` 已补。
- **下一步（需要用户点头写卡）**：配置 A 验证 A2 对焦框 + FDL 三全局；配置 B 验证
  present 前写 front 是否无闪烁；配置 C 只计数基线。

## §47 2026-12-14：离线收口——页面测试债清零，A3 几何层与 FDL 草案落地

- **B5 测试债清零**：`test_navv4_pages.py` 按当前模型重写（12 数据页 / 7 条 L1 rail /
  行组 / Colour 五子页），**198/0**；`test_navv5_pages.py` 重写（host 模型转储 + 子页交互），
  **114/0**。旧的“KEY_NEXT 翻页 / 11 页平面 / 两行重绘”假设全部移除。
- **完整构建**：`FAST` 未设 **EXIT=0**；静态 541/0，edit 19/0、store 37/0、order 28/0、
  quiet 19/0、FHOOK 20/0；镜像 `out/GX9LDR_NAVV4.BIN` **255,592 B / sha256 `fd9b44a9…`** 未变，
  受保护源码清单未变。OSDOFF 因缺 `out/ramdump/A1-liveview.BIN` 明确 SKIP。
- **A3 几何层**：新增 `nav_float_geom.{c,h}`（卡片 / 6×41 行 / 滚动条 / 强度条 / band 裁剪的
  纯整数几何），host **71/0**；ARM freestanding 编译通过（最大栈 16 B，无 libc/除法 helper），
  未链接镜像。
- **FDL 草案**：新增 `port/gx9/luminol/s5_fw_fdl_gx9.{c,h}`（layout/draw + 5 全局只读 probe，
  50 B 上限，RAM 窗口 `0x04000000..0x0EFFFFFF`），host **55/0**；ARM 编译通过；
  文件头标注 [C]，**未链接镜像**，等 FDLPROBE 飞行定型。
- **门禁调整**：novahold 的 `test_novahold_unicorn.py` 固定 pre-Luminol 720×480 页面，
  与当前 864 全宽 Luminol UI 不符；navv4 完整构建改跑 `test_navv4_novahold_nonpixel.py`
  （repair + idxflip，KEYADDR=0，2/2）。旧 oracle 只作历史对照，不再阻塞门禁。
- **未上机**：本轮全部离线；FHOOK / FDLPROBE 飞行、P1 闪烁、P2 对焦框、P3/P4 仍未验证。
  下一步仍是飞行说明里的配置 A/B/C。

## §48 2026-12-14：写卡 navv25（配置 A 待飞）

- **卡上镜像**：`fd9b44a9…`（255,592 B，navv25：A2 状态括号 + FHOOK + FDLPROBE），
  `NOVALANG d9b59638…` 未变，`LUT00..03.S5L` / `NOVALUTS.BIN` / `NOVAUI.*` 未动。
- **卡上 CFG**：配置 A —— `QUIET=0 SETTLE=1000 PERSIST=1 KEYFILTER=1 PIXGUARD=1 OSDOFF=1
  LUTAPPLY=2 LUTKEEP=1 GAPIPROBE=1 GAPIVG=1 GAPISURF=1 VGCLEAR=1 VGSOLID=1 GPXPROBE=1
  VGMIX=1 GAPDRAW=180 FHOOK=0 FDLPROBE=1`。
- **预置的另外两份 CFG**：`out/card-fhook-20261214/NOVAHOLD-C.cfg`（`FHOOK=1 FHDRAW=0`）、
  `NOVAHOLD-B.cfg`（`FHOOK=1 FHDRAW=180`）。
- **备份**：`_backups/_card_pre_fhook_20261214/`（原卡镜像 `c0358978…` 253,084 B + 原 CFG +
  `NOVAUI.CFG`/`NOVAUI.LUT` + 4 个 S5L + `NOVALUTS.BIN`）。
- **待飞**：配置 A（P2 对焦框 / `blitms` / FDL 三全局）→ 配置 C（钩子只计数）→ 配置 B
  （present 前写 front）。结果回来前不下结论。

## §49 2026-12-14：首轮上机（配置 A）结果——三条硬结论

- **航次**：`LOG-A-1214-1225.txt`（存档 `out/card-fhook-20261214/`）。`frames=180`、
  `held_ms=7961`、`seal=0`、`verdict=HOOKED-THEN-RELEASED`。CFG 为配置 A
  （`GAPIPROBE=1 … VGMIX=1 FHOOK=0 FDLPROBE=1`）。
- **菜单没出现，且这是配置使然**：`composed=0 suppressed=0`。`hook_swap()` 的
  `cfg.gapiprobe` 分支每帧 `return 0` 放行、从不 compose，到 `GAPDRAW` 就 release。
  所以这一趟**本来就不会弹菜单**；"黄色色带"是 `VGMIX` 的 240 行拷贝，不是菜单。
  菜单回归必须用不带 `GAPIPROBE` 的配置（新 `NOVAHOLD-D-menu.cfg`）。
- **闪烁有了量化答案**：`blitms=7`（拷贝 240 行 × 864 px），超过 5 ms 阈值 ⇒ **P1a（拷贝慢）**；
  同时 `idxflips=0`、`gpxnf0=0` 仍成立（不交换、拷完即被固件重绘）。
- **P2 不能归因**：这一趟没有"菜单打开期间"，且 `VGMIX` 每帧覆盖 240 行，AF 框可能只是被盖住。
  需要分离变量：纯读（E）→ 加 VG 入口（F）→ 画但不拷（G）→ 拷（H）。
- **FDL 三个全局的推断被否证**：`fg1=0x0000000A fg2=0x00060000 fg3=0x00000100`，
  `fa58=1 fa00=1`——全是小整数，不是 RAM 指针。`0x07DF2A74/0x7DF29FC/0x7DF2A64` 更像是
  结构体字段/配置值，不是"槽表/缓冲池/度量"指针。FDL 封装草案的参数形状仍是 **[C]**，
  下一步要按"结构体首址 + 偏移"重新逆向，或另找真正的 context 指针。
- **其它读数**：`gpxnb0=0xF0AD14FF`（VG 画进 back 成功）、`gpxa0=0xF0AD14FF`（拷贝后 front 有）、
  `qw=0 qh=0`（P3 复现）、`gsdmatch=1`（surface 匹配）、`gvgm=0x1400 gvge=0`（VG 正常）、
  `lutsel=3 lutn=5 apwrite=476`（LUT 正常）、`osdst=0`（OSDOFF 安装/恢复正常）。
- **下一轮**：D（菜单回归，必做）→ E（纯读 P2 对照）→ 视 E 结果走 F/G → B2（菜单 + FHOOK）。

## §50 2026-12-14：并行静态分析回报——P3 结案、P2 假设被否证、FHOOK 站点存疑

- **并行会话**（`static-analysis`）：产出 `docs/analysis/静态分析-并行-2026-12-14.md`（700 行），
  只读、只新增该文档，未改源码、未写卡。
- **P3 结案（A 级）**：`0x847F8104` 不是 `eglQuerySurface`（2 参数、销毁类）；
  真正 4 参数实现在 `0x847F818C`（`EGL_WIDTH 0x3057`→`[surf+0x30]`，`EGL_HEIGHT 0x3056`→`[surf+0x2c]`）。
  两者都要求 `dpy ∈ {1,2}`，真机传 `dpy=0` 必然返回 0/0。修法：改地址 + `dpy=1`，或继续用 record 尺寸。
- **P2 的 VG 假设被否证**：AF 框走 `0x847F2F3E`（浮点 2D 引擎 + `0x8480A3C6`），
  反汇编里没有 EGL/VG 入口；`nav_vg_state` 的 13+4+2 与它看不到因果链。
  新嫌疑：`OSDOFF=1` 关 OSD 平面、或 `VGMIX` 覆盖 240 行。需要 E/G/G2 分离。
- **FHOOK 站点存疑**：present 在 `bl 0x847F420A`（flip 等待）之后还有两次 `bl 0x847F2ED6`
  （`0x847F3468`、`0x847F34B8`），写同一 surface 的 `[surf+0x2c]`。挂在 `0x847F3454`
  之前写 front 可能被覆盖；B2 用来验证，若被覆盖则移到 `0x847F34C8` 之后或钩 `0x847F2ED6` 调用点。
- **O17 事实纠正**：12-14 日志是 `nsave=0 nfail=0 npend=0 nofile=1`（不是 12-13 的 `nfail=8`），
  即一次写都没发生；`nofile=1` 是唯一异常，需按“读不到已被证明存在的文件”解释。
- **D 趟真机判读（`LOG-D-1214-1245.txt`）**：菜单 ✅（`composed=1 suppressed=289 page=0 rows=2
  lutsel=3 edits=1 keys=13`），键位/LUT/改值都工作。`osdst=255` 不是安装失败，而是
  `nav_reopen()` 的既定行为（`reopen=2`、`khhit=2`、`khmax=500`）：**唤回路径故意不重装 OSDOFF**
  （在按键任务里装会锁 0x13 死锁，见 navanav.c 2462-2468，即 O4）。首次插卡弹出的那一轮 OSDOFF
  是装的，唤回两次后 `osdoff` 被清零并记 `osdst=0xFF`——所以“菜单中触摸对焦、原机按键生效”
  是唤回后的已知状态，不是本轮回归。另：`KEYFILTER` 只改按键发布记录，**不覆盖触摸通道**；
  默认掩码也只含 上/下/左/右/MENU/Fn2/AF-AE（`kfmask=0x14F8`），`Q.MENU`/`DISP`/`PLAY` 本就不屏蔽。
  该趟 `kffired=1256 kfcleared=105` 证明过滤器在工作。
- **P2 判读方法修正**：由于唤回不重装 OSDOFF，任何“菜单打开期间”的 AF 框观察都必须区分
  **首次弹出**与**唤回后**。要验证 `OSDOFF` 是否就是 AF 框消失的元凶，下一趟 E/G2 必须
  **一次弹出就观察，不要 Fn2 后再唤回**。
- **飞行矩阵已改**：`out/card-fhook-20261214/` 的 E/G 改为 `OSDOFF=0`，新增
  `NOVAHOLD-G2-osdoff-readonly.cfg`（`OSDOFF=1` 纯读对照）；`NOVAHOLD-B2-menu-fhook.cfg` 保留，
  预期由“验证 P1”改为“同时验证站点是否被二次 blit 覆盖”。

## §51 2026-12-14：按键屏蔽边界与 FHOOK 槽位冲突（静态确认）

- **FHOOK 与 KEYFILTER 槽位完全重叠（A 级，阻塞 B2）**：
  `sites.h:160 PRESENT_STUB = 0x03E9F0E4`（`stubp.S` 28 B）与
  `keyfilter.h:66 KF_THUNK = 0x03E9F0E4`（8 B thunk）是同一地址。
  entry 先 `fhook_install()`（navanav.c:3881）后 `keyfilter_install()`（:3896），
  所以共同开启时 keyfilter 会覆盖 stubp 前 8 B，present 站点会跳进 `kf_entry`/`record_writer`。
  **B2（菜单 + FHOOK=1）在修好前不能飞**；修法是为 FHOOK 找新槽（需 `holecheck`）或迁 keyfilter thunk，
  并加互斥断言。
- **按键仍被相机消费的边界（B8）**：`kf_filter()` 对 group A/C 清全掩码、group B 去拨盘位、
  **group D（command keys）只清 Fn2**（keyfilter.c:113-119）。D 趟 `kffired=1256 kfcleared=105`
  证明清位在发生；若 MENU/SET/方向的消费者读 group D，就仍响应。零成本判别：菜单里**只按方向键**
  看相机是否还动；只在 MENU/SET 时动即为 group D 边界。
- **触摸不是 KEYFILTER 的覆盖范围**：它只改按键发布记录；菜单中“触摸对焦仍工作”属于
  OSDOFF/菜单遮挡层面的观察，不能用来判断 KEYFILTER。
- **新增对照 CFG**：`out/card-fhook-20261214/NOVAHOLD-F-maskall.cfg`（`MUTE_MASK=0xFFFFFFFF`）、
  `NOVAHOLD-F-swallow.cfg`（`SWALLOW=1`，静音 publisher）。两者都可能连电源/快门一起静音
  （可能无法关机，需拔电池），只在确认消费者路径时短时使用。

## §52 2026-12-14：A 路线 LUT 浮窗真机成功 + 8×34 版式 + 8 条 LUT

- **A 路线真机成立**：`FLOAT=1` + `FTARGET=1` 下浮窗出现，操作者确认**完全不闪**、
  `↑/↓` 切换 LUT、`SET` 烧录均正常。关键在 `FTARGET`：默认 `0` 画进 back，而 GX9 不交换
  buffer（`idxflips=0`），back 是死缓冲——**这就是“按键有效但浮窗不见”的全部原因**，改为 `1`
  画 front 即可见且不闪（固件没有在 present 前覆盖该区域）。
- **版式改版（2026-12-14）**：`FL_ROWS 6→8`、`FL_ROW_H 41→34`、行标签 `F_ROW→F_SM`、
  tag `52x25→52x21`、`FL_BAR_Y=FL_FOOT_Y+26`（412）。`FL_H` 仍 368，卡片矩形不变，
  “矩形外零写入”契约与其测试不变。几何单测同步到 8×34（**71/0**）。
- **玻璃透明度可调**：新增 `FGLASS=1..255`（默认 148 = 旧 0xD4/212 的 70%），
  `nav_float_set_glass()/nav_float_glass()`，日志 `fglass=`。
- **LUT 目录扩容**：`NOVALUTS.BIN` 由 1 条扩到 **8 条**（Flashback Gold / Fuji C200 / GOLD200 /
  Kodak 5203 / Kodak 5207 / Leica M9 / Portra400 / RetroCINE，9³，17,704 B / `d036450f…`），
  加 4 个 S5L 槽 = 13 行 catalog，正好验证 8 行窗口的滚动。
- **构建**：完整构建 `EXIT=0`；镜像 `b160b608…`（255,736 B），`v4-edits.patch` 因
  `navanav.c` 新增 FGLASS 重新生成（44/18/4/8/3 hunks）。
- **卡上**：`GX9LDR.BIN=b160b608…`、`NOVALUTS.BIN=d036450f…`、`NOVAHOLD.CFG` = FLOAT 浮窗配置
  （`FTARGET=1 FGLASS=148 MUTE_MASK=0x8BDF8 OSDOFF=0`）。

## §53 2026-12-14：浮窗改为“长按 DISP 唤出”+ 全掩码按键隔离

- **WAKEKEY（新 CFG，2026-12-14）**：长按召唤键与菜单的 AF/AE 功能分开。
  `nav_keyhook_event()` 改用 `cfg.wakekey`（默认 `DEF_KEY_AFAE=0x400`），
  `WAKEKEY=0x800` 即 DISP，菜单里的 AF/AE（`nav_activate(-1)`）不受影响。
  日志新增 `wake=0x...`。
- **插卡不自动弹**：`QUIET=1` 下 entry 不接管显示、不装 swap hook/filter，只装常驻键钩子；
  长按 DISP ≥ `AFLHOLD=600` 走 `nav_reopen()` → `install()` → `nav_float_enter()`，
  swap hook 进入 `float_frame` 分支。`nav_float_enter()` 幂等（重新读选择/清帧计数）。
- **浮窗下方向键穿透机身**：`MUTE_MASK=0x8BDF8` 时 `kfcleared=39` 但相机仍响应方向键；
  全掩码 `0xFFFFFFFF` 的上一轮已验证能完全屏蔽（`kfcleared=155`、操作者确认）。
  浮窗配置改用全掩码；代价是浮窗打开期间快门半按也被屏蔽，`Fn2` 退出后 keyfilter 释放、相机恢复。
- **透明度**：`FGLASS=148` 已生效（日志 `fglass=148`），但视觉效果仍偏“深色滤镜”；
  操作者决定先放一放，不阻塞浮窗功能。
- **构建**：`EXIT=0`；镜像 `23840416…`（255,824 B）。`v4-edits.patch` 因 WAKEKEY 重新生成，
  `navanav.c` 的 hunk pin 44 → 43（`check_navv4.py` 同步）。
- **卡上**：`GX9LDR.BIN=23840416…`、`NOVAHOLD.CFG` = `QUIET=1 FLOAT=1 FTARGET=1 FGLASS=148
  WAKEKEY=0x800 AFLHOLD=600 MUTE_MASK=0xFFFFFFFF`；`NOVALUTS.BIN` 8 条 + 4 个 S5L 未动。

## §54 2026-12-14：浮窗 3 秒自动关闭已修；DISP 短按副作用记录

- **浮窗“几秒后自己消失”的根因（A 级）**：`nav_reopen()` 设 `st.open_t`，而 `hook_swap()` 的
  navv9 看门狗 `if (st.open_t && !st.composed && now - open_t >= 3000)` 在浮窗分支（`float_frame`）
  之前执行；浮窗按设计从不 compose，于是 3 秒后 `nav_release_all(); unhook()` 把卡片自己关掉。
  **修复**：看门狗条件加 `&& !cfg.flt && !cfg.fprobe`，浮窗不再受“未合成”看门狗约束。
- **DISP 短按副作用（已知限制）**：长按唤出是“事后拦截”——DISP 按下瞬间相机已经执行它自己的
  显示切换。payload 无法在不吞掉正常 DISP 的前提下阻止这一次短按。可接受的替代：
  ① 接受长按前的这一次显示切换；② 换回 AF/AE 长按（短按是锁焦，副作用更小）；
  ③ 选一个相机短按无功能的键（需先实测键位）。
- **构建**：`EXIT=0`；镜像 `dca5b2a8…`（255,836 B）；`v4-edits.patch` 重生成，`navanav.c` 仍 43 hunks。
- **卡上**：`GX9LDR.BIN=dca5b2a8…`，其余（`NOVALUTS.BIN` 8 条、`NOVAHOLD.CFG` 的
  `QUIET=1 FLOAT=1 FTARGET=1 FGLASS=148 WAKEKEY=0x800 MUTE_MASK=0xFFFFFFFF`）未变。

## §55 2026-12-14：唤醒键换回 AF/AE

- **决定**：`WAKEKEY=0x800`（DISP）的代价是按下瞬间先执行相机自己的显示切换——长按是事后拦截，
  无法在不吞掉正常 DISP 的前提下阻止。操作者选择换回 **`WAKEKEY=0x400`（AF/AE）**：
  短按是锁焦，副作用比 DISP 小；浮窗内 AF/AE 仍是“LUT 开关切换”（`nav_float_key`），
  长按唤出与短按功能不冲突。
- **卡上**：`NOVAHOLD.CFG` 的 `WAKEKEY=0x800` → `0x400`，镜像仍是 `dca5b2a8…`（无需重建）。
  配置备份 `out/card-fhook-20261214/NOVAHOLD-I-float-afae.cfg`。

## §56 2026-12-14：上下键长按自动重复（浮窗 + 菜单列表）

- **为什么要做**：按键解码只认 0→1 边沿（`press = kw & ~prev`），按住不放就没有新边沿，
  所以“点一次走一行”是结构性的，不是手感问题。
- **浮窗（`nav_float_hold`）**：`float_frame()` 每帧把实时键字与 `p_ticks()` 传进来；
  同一个 UP/DOWN 键字持续 450 ms 后开始重复，之后每 250 ms 一步。周期比菜单慢，因为
  每切一个 LUT 都要重打包表。释放或换键即复位。
- **菜单列表（`nav_hold_repeat`）**：只在 `nav_focus == FOCUS_LIST` 且非 `nav_edit` 时重复，
  450 ms 后每 120 ms 一步。**L1/L2 保持单步**——翻页/换组是整页 recompose，重复会拖垮画面。
- **接口**：`nav_float_hold(unsigned kw, unsigned now)` 用 `unsigned` 而不是 `u32`，
  这样 `nav_float.h` 单独被包含时不需要 gfx 的 typedef。
- **构建**：`EXIT=0`；镜像 `cb8d4808…`（256,072 B）；`v4-edits.patch` 重生成，`navanav.c` 仍 43 hunks。
- **卡上**：`GX9LDR.BIN=cb8d4808…`，`NOVAHOLD.CFG` 保持 `QUIET=1 FLOAT=1 FTARGET=1 FGLASS=148
  WAKEKEY=0x400 AFLHOLD=600 MUTE_MASK=0xFFFFFFFF`。

## §57 2026-12-14：LUT 强度改 10% 一档（11 档）+ 强度键长按重复

- **档位**：rung 0..4（0/25/50/75/100 %）→ **0..10（0/10/…/100 %）**。
  `nav_lut_img.c`：默认 rung 10、clamp 10、`pct = rung * 10`，`rung >= 10` 仍是卡表字节复制。
- **持久化**：新写 `LUTPCT=0..100`（与 `LUTSEL=` 同一 `NOVAUI.LUT`）；旧卡 `LUTSTR=0..4`
  仍读，并按 `v*25/10` 映射到最近 10 %（旧 3=75 % → 7=70 %）。`test_nav_lut_pack.c` 第 7 节
  重写（save/load/LUTPCT 缺数字/999 clamp/旧 LUTSTR 迁移/越界保持 100 %）。
- **菜单**：`V_STRENGTH` 11 项（0%..100%），`cur=10`；模型值总数 403 → **409**
  （`test_navv5_pages.py` V1 同步）；11 项仍在 `UI_MAX_CHOICES=20` 内，UI 上限不用动。
- **浮窗**：强度条 `pct = rung*10`（11 档），prev/next 上限 10；
  `nav_float_hold()` 现在也覆盖强度键（`fl.prev|fl.next`），450 ms 后每 250 ms 一步
  （每步都重打包，和切 LUT 同周期）。
- **构建**：`EXIT=0`；镜像 `09e691bd…`（256,336 B）；`v4-edits.patch` 重生成（8 hunks 不变）。
- **卡上**：`GX9LDR.BIN=09e691bd…`，配置/`NOVALUTS.BIN`/S5L 未变。

## §58 2026-12-14：A 路线浮窗收口，工作区文档同步并推送

- **真机确认（操作者）**：8 行浮窗不闪、LUT 切换/烧录正常、10% 强度档与长按连续符合预期。
- **文档同步**：README §2/§3（卡上 `09e691bd…`、256,336 B、A 路线浮窗 ✅、B 路线暂缓、P3 已定位）、
  `PROJECT-MAP` 当前卡载荷/镜像/测试基线、`port/gx9/navv4/README.md`（256,336 B / `09e691bd…`）、
  交接文档指针、`LUT浮窗-总览` §5、`FHOOK-FDLPROBE-飞行说明` 加“现行 A 路线镜像”注记。
- **提交/推送**：本轮改动分三次提交（`74a7fec` 浮窗 8 行/FGLASS/WAKEKEY/看门狗、`cf58bce` 长按重复、
  `4906f7b` 10% 强度档），随后一次文档同步提交；`git push origin feat/luminol-route`。

## §59 2026-12-14：navv28 —— Wi-Fi 复位换方向：静默载荷 RAM 常驻 + tick 无关闸门

- **为什么换方向**（详见 `docs/analysis/navv28-常驻静默载荷-tick无关闸门-2026-12-14.md`）：
  1. navv26/27 的闸门把 `p_ticks()` 没倒退当作“同一次上电”，但 tick 字 `0x05ED1BF4` 是普通 RAM 字
     （反汇编：`0x03F6FDF4` 清零、`0x0428EAAC` 可写），tick 倒退时闸门 **fail-open** →
     在 Wi-Fi 握手中间跑完整 entry。
  2. QUIET 下 `when=boot-lo` → `when=boot-lut` 之间**唯一静默 return** 是 `payload_verify()` 失败
     （`avail=ls->bytes_read` 从未进日志 → loader 短读即可复现同一张 22 B 日志，且相机不崩）。
  3. navv27 的 `when=repeat` 写卡在每次拍照（媒体写事件→repeat）都会截断日志，违反“repeat 不写卡”。
- **新判据（tick 无关）**：`loader_status.user[0..3]` = magic / 计数 / tick / **build id**
  （`image_build_id()` = GXLD size ^ GX9S trailer CRC）。`user[3]==image_build_id()` 且
  `st.magic==NVNV && st.quiet==1` 且 `cfg_probe_stamp()==cfg_stamp`（卡上 CFG 未变）→ repeat：
  不写卡、不 `init_mem`、不碰补丁。改 CFG / 换镜像 / 拔电池 → 完整 entry；非 QUIET 保留旧 tick 规则。
  `payload_verify` 失败改写 `when=badseal v= av= sz= t=`；删除 `when=repeat` 写卡。
- **离线**：新 `test_navv4_gate.py` **21/0**（G2 = tick 倒退仍 repeat 且不写卡）；静态 **556/0**；
  `v4-edits.patch` 重生成（43/18/4/8/3 不变）；FAST 与全量构建 EXIT=0；镜像 **258,984 B /
  `30f0a98622c79718ad3ddeda12705e4a099b1bc41f552ebf26d2a9110ee24f51`**（**未写卡**）。
- **边界**：同镜像 + 同 CFG 的软关机重启不再重跑 entry（静默常驻；唤出走 keyhook → nav_reopen）；
  换 `NOVALUTS.BIN`/S5L/`NOVAUI.CFG` 不会自动重读（闸门只比 `NOVAHOLD.CFG`）——要同时改 CFG/换 BIN
  或拔电池。CFG-only 矩阵仍有效（改 CFG 即触发完整 entry）。
- **下一趟上机判读**：不再复位 → 闭环；仍复位且 `when=badseal` → loader 短读；仍复位且停在
  `when=boot-lo` → 闸门后仍被完整执行，剩 keyhook/keyfilter/Wi-Fi 栈（`PERSIST=0 KEYFILTER=0`/`HOOK=0` 对照）。

## §60 2026-12-14：navv28b —— 常驻静默载荷的唤回修订（O16 × O18 同源）

- **关系**：O18（Wi-Fi 复位）与 O16（冷启动→热重启一次才能唤起）同源——载荷唯一入口是媒体
  type 0/2 写卡事件（`0x8407D030`，时机不可控），旧流程的“热重启一次”实际是靠 tick 归零让闸门
  再跑一遍 `entry()`。navv28 改成静默载荷 RAM 常驻后，软关机热重启不再重跑 entry，所以必须让
  常驻状态本身能唤起。
- **navv28b 三处修订**（`navanav.c`）：
  1. `nav_reopen()` 在 `install()` **之前**刷新 `st.t0/st.open_t/frames/composed/repaint/away/dead`
     —— 软重启后这些还是上一趟的 tick，`hook_swap` 的 later-boot guard / 3 s 看门狗会在 install
     后的窗口命中并 `unhook()`，把这次唤回静默取消（看起来就是“唤不起”）；install 失败清 `open_t`。
  2. `nav_keyhook_event()` 按住计时在 tick 回退时重定基准（`if ((int)held < 0) { kh_t = tnow; held = 0; }`）。
  3. 冷启动记录重试窗口 10 次/2.5 s → 100 次/10 s；tick 回退时清 `summon_pending`。
- **覆盖范围**：能修“tick 回退/残留 tick 让唤回被 guard 取消”这一类 O16；修不了“冷启动后根本没
  有写卡事件 → entry 从未运行”这一类（12-11 实测：插卡/普通开机不产生 type 0/2，拍照写卡才产生）
  ——判据见 `docs/analysis/navv28-常驻静默载荷-tick无关闸门-2026-12-14.md` §5.4 的下一趟流程。
- **离线**：`test_navv4_gate.py` 加 **G6**（tick 回退 + repeat 不重跑 entry → 唤回仍装钩并画进
  前台）→ 31/0；静态 **559/0**（+3 条 navv28b 钉住）；hunks 仍 43/18/4/8/3；FAST 与全量 EXIT=0。
  镜像 **258,996 B / `3f280ed22cb7dbcc3374c34d6c20c74bdc03a838624d0c672d5f1b597d5049e2`**。
- **写卡（21:08）**：`F:\GX9LDR.BIN` = `3f280ed2…`（258,996 B，回读 sha256 一致）；`NOVAHOLD.CFG`（195 B）/ `NOVALANG.BIN`（70,832 B）/ `NOVALUTS.BIN` / `LUT00..03.S5L` / `NOVAUI.*` 未动；
  备份 `../_backups/_card_pre_navv28b_20261214/`（原 navv27 `af0ec40b…` + CFG/LOG/GX9BOOT.RUN）。Eject 动词发出后卷仍在（同既往）→ **需手动安全弹出**。

## §61 2026-12-14 21:09：navv28b 首趟上机 —— 冷启动唤起 ✅ / LUT 关着 / Wi-Fi 仍复位

- **现场**：`out/hwlogs/20261214-navv28b-flight/`（`NOVAHOLD.LOG` 4,564 B `when=final`、CFG、GX9BOOT.RUN）。
  日志读数：`bprev=0 btries=2 quiet=1 reopen=1 reopenf=0 rwd=0 stale=0 fframes=56 fpx=6665792
  luton=0 lutapply=0 apwrite=0 lutsel=0`。
- **冷启动唤起 ✅**：这趟就是冷启动直接长按唤起的（`reopen=1 fframes=56`）→ O16 的“残留 tick /
  later-boot guard 取消唤回”这条被 navv28b 修掉；多组冷起复验后可按 O16 关闭条件销项。
- **LUT 不生效 = CFG 被 navv27 诊断轮关掉**：卡上 CFG 是 12-14 15:29 的
  `LUTAPPLY=0 LUT=0 LUTKEEP=0` 版（`out/hwlogs/20261214-wifi-reset/NOVAHOLD.CFG.v27-lutoff`），
  日志 `luton=0 apcalls=0 apwrite=0` 与之一致。**已改回 `LUTAPPLY=2 LUTKEEP=1`**（189 B /
  `13d53397…`），其余行未动。
- **Wi-Fi 连接仍复位**：但卡上日志仍是 4,564 B 的 `when=final`（没有 `when=boot-lo`、也没有
  `when=badseal`）→ 热重启后的 entry 都走了 navv28 的 repeat（不写卡），**崩点不在 entry 主体**。
  剩余嫌疑：① loader 自身（`fs_read` 1 MiB）；② gate repeat 里的那一次 CFG 读
  （`cfg_probe_stamp` 195 B）；③ 常驻 keyhook / Wi-Fi 栈本身。
- **下一轮判据**：CFG 已改 → 下次 entry 是**完整 entry**，日志的 `bprev=` = 上一趟 `user[1]`：
  `bprev≥2` → Wi-Fi 时 gate 的确被 repeat 命中过（entry 被拦后仍重启）；`bprev==1` → 上一趟没有
  entry 被调用。另加脱载荷对照：`GX9LDR.BIN` 改名 + 拔电池 ≥10 s → 冷启动 → 连 Wi-Fi。

## §62 2026-12-14 晚：navv29 —— 冷启动首读丢 trailer（`when=badseal v=1`）→ entry 内重读一次

- **现场**：`out/hwlogs/20261214-navv28b-badseal/`（LOG 50 B `NOVA-GX9 when=badseal v=1 av=258996 sz=258956 t=1`、
  CFG 189 B、GX9BOOT.RUN）。卡上 `GX9LDR.BIN`（`3f280ed2…`）逐字节完好；`av = sz + 40` 说明 loader 读到了全长、
  size word 正确，但 `base+sz` 处不是 `"GX9S"` → **冷启动第一次读之后 trailer 40 B 不在 RAM 镜像里**。
  entry 因此 `return 0`（原厂路径）、没装 keyhook → 冷启动唤不起；旧代码这条路径静默（`when=badseal` 是
  navv28 才加的诊断），**这就是 O16「冷启动唤不起、热重启后才行」的直接原因**。
- **重要旁证**：这轮 payload 没运行（没装任何钩子），用户仍报告 Wi-Fi 连接后重启 → **O18 与 entry 主体 /
  常驻钩子无关**；只剩 loader 的 `fs_read` 1 MiB / 固件本身 / 相机 Wi-Fi 栈。下一轮「脱载荷对照」
  （`GX9LDR.BIN` 改名 + 拔电池 ≥10 s → 冷启动 → 连 Wi-Fi）一刀切开。
- **修复（navv29）**：`entry()` 在 `vrc == PV_NO_TRAILER && avail == gx[1] + 40` 时用
  `p_file_read("a:\GX9LDR.BIN", (void *)gx, 0x00100000u)` **重读一次镜像**再 `payload_verify()`（CRC 仍要过整图，
  只能救完好文件）；仍失败才写 `when=badseal` 并 `return 0`。
- **离线**：`test_navv4_gate.py` 加 **G7**（抹掉内存 trailer：无卡文件 → control 写 `badseal v=1`；有卡文件 →
  重读救回、跑完整 quiet entry）→ **37/0**；静态 **562/0**；FAST EXIT=0；
  镜像 **259,008 B / `9bac30be3bfbb30ac41c1aad3516289448d7aca140dc5d028240a8faeb663ac6`**。
- **卡上**：CFG 189 B（`LUTAPPLY=2 LUTKEEP=1`，不动）；`GX9LDR.BIN` 写 navv29。

## §63 2026-12-14 晚：navv29 首趟上机 —— 冷启动即可唤起 ✅（O16 闭环）/ Wi-Fi 连接仍重启 ❌

- **现场**：`out/hwlogs/20261214-navv29-flight/`（`NOVAHOLD.LOG` 4,537 B `when=install verdict=QUIET-READY`、CFG 189 B 16 键、
  `GX9BOOT.RUN` 64 B）。读数：`bprev=0 btries=1 keyhook=0 kh_n=3 quiet=1 luton=1 lutsel=5 lutapply=2 apwrite=1 fl=1 ftgt=1`、`reopen=0 fframes=0`。
- **冷启动即可唤起（O16 闭环）**：entry 完整执行（`verdict=QUIET-READY`），navv29 的 trailer 重读救回了冷启动首读
  （本轮没有 `when=badseal`）；操作者确认冷启动后长按 AF/AE 即唤出 LUT 浮窗与菜单 → **O16 真机确认修复**。
- **Wi-Fi 连接依旧重启（O18 未闭环）**：操作者确认手机点 Wi-Fi 连接后相机重启；日志停在 `when=install`
  （没有 `when=final`）→ 重启发生在菜单关闭写 final 日志之前。`bprev=0`（拔电池冷启动）说明本趟 loader 只命中 1 次。
  与 navv28b badseal 趟（payload 根本没运行、Wi-Fi 仍重启）合并看：**O18 与 entry 主体 / 常驻钩子无关**；
  剩余嫌疑：loader 在每次媒体写卡事件上的 `fs_read` 1 MiB、刷入的 1.54 固件本身、相机 Wi-Fi 栈。
- **下一趟（待做）**：navv30 `LDRONCE=1` —— entry 成功后把 `0x0407D030` 恢复 stock `bl 0x0407C8EE`，
  媒体回调不再走 loader（无 1 MiB 读、无 entry 调用），载荷仍 RAM 常驻；日志 `ldrdis=` 判读。仍重启 → 与 loader 无关（配脱载荷对照）。
