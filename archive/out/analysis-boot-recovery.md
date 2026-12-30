# GX9 启动链、变砖风险 与 开机 hook 点交叉验证

> 2026-12-06 · 纯静态分析（只读 `out/mem`、`out/fw15`、`port`、`tools` 的现有产物）
> 不连相机、不改代码、不写 `usb/`。
>
> 证据分级（本文统一使用）：
> - **A · 直接证据** —— 字节/字符串/结构字段本身可复现，语义无歧义（BL 解码、字符串、DTB 字段、字面量常量）。
> - **B · 强推断** —— 多个独立 A 级事实指向同一结论，但缺最后一环直接证明（如"loader3 不校验 program"）。
> - **C · 推测 / 未验证说法** —— 仅有间接线索或来自社区，本机无证据。
>
> 文中所有地址若无特别说明，均为 **program 的物理地址**（加载基址 `0x83E80000`，链接基址 `0x03E80000`，
> 两者恒差 `0x80000000`）。引用 program 内偏移时写作 `program+0xNNNN`。

---

## 0. 三十秒结论

| # | 问题 | 结论 | 等级 |
|---|---|---|---|
| 1 | `program` 是什么 | **ThreadX 5.6 SMP RTOS 本体 + 相机主应用**，裸机 ARM 镜像，不是 ELF | **A** |
| 2 | Linux 是什么 | **CPU3 上的单核子系统**，DTB 只声明 `cpu@3`，RAM 与 program 不重叠 | **A** |
| 3 | 谁加载谁 | **program 加载 Linux**：program 内有 `flash → RAM` 的 DTB / zImage / rootfs 搬运序列 | **A** |
| 4 | `program` 写坏后 Linux 还能启动吗 | **不能**（若坏在加载序列或其之前）。Linux 由 program 搬运，program 不跑就没有 Linux | **A/B** |
| 5 | Linux 侧有恢复通道吗 | **有，但全部以"program 能启动"为前提**：串口 console、rootfs、mtd、init 脚本都要 Linux 起来才存在 | **A** |
| 6 | 社区说法"GX9 是 Linux 上跑的所以更不易变砖" | **不成立**。Linux 反而是被 program 加载的下级；所有已知恢复入口（SD `.upd`、service mode、回放更新）都在 program 里 | **A（反驳）** |
| 7 | `0x83F79020` 的 `bl 0x841B5DBC` 会正常返回 `0x83F79024` 吗 | **会**。`0x841B5DBC` 尾跳 `0x841B5886`，后者两个出口都是 `pop {r4,pc}`，无等待循环 | **A** |
| 8 | `0x83F78E28` 到 hook 是无条件路径吗 | **是**。函数 `0x83F78CBA` 内 hook 之前的分支目标全部落在 hook 之前，无一条能跳过它 | **A** |
| 9 | hook 点**每次开机**都执行吗 | **静态不可证**。`0x83F78CBA` 在整个固件包内**没有任何 BL 调用者、也没有字面量函数指针**，只能经间接方式进入 → 是否为"每次开机必跑的主任务入口"仍需真机确认 | **B（间接）/ C（直接）** |
| 10 | 这个 hook 位置最大的风险 | 它在 **四条维护/恢复路径的共同入口**`0x83F7901E` 的**第一条 `bl`**上；hook 一旦跑飞，SD 更新、service mode、强制降级、回放更新会**一起失效** | **A** |

> **一句话**：GX9 不是"Linux 保护你"，而是"ThreadX 既当 bootloader 又当主系统，Linux 是它拉起来的 guest"。
> 因此**所有恢复通道都和 program 的完好性绑死**；把 hook 放在维护入口的第一条 `bl` 上，是"最省事"也是"最伤退路"的位置。

---

## 1. `program` 到底是什么（第一问）

### 1.1 它是 ThreadX 本体 · A 级

| 证据 | 位置 | 内容 |
|---|---|---|
| ThreadX 版本串 | `program+0x8D022C` | `ThreadX SMP/Cortex-A7/RVDS Version G5.6.1.5.1 / v2.0rel2.6` |
| ARM 向量跳板 | `program+0x0` | `ldr pc, [pc, #0x74]` → `0x04327CB4`（该处是完整 ARM 异常向量表，`b`/`push` 序列） |
| per-core 启动代码 | `program+0x4` | `mrc p15,0,r2,c0,c0,5` / `and r2,#3` / `mul r3,#0x1000,r2` / 设 4 个模式的 SP / `cpsie i` |
| 加载/链接基址 | — | 运行 `0x83E80000`，链接 `0x03E80000`，恒差 `0x80000000` |
| 无 ELF 头 | `program+0x0` | 首字节 `0x74`，非 `\x7fELF`；与 Linux 用户态程序无关 |

**A 级结论**：`program` 是一段裸机 ARM 镜像，自带异常向量、per-core 栈初始化、ThreadX SMP 内核。
**它不可能是 Linux 用户态进程**（不是 ELF，且不在 Linux 的 memory 范围内，见 §1.3）。

### 1.2 它是相机主应用，不是"协处理器小固件" · A 级

从 `program` 抽出的字符串（去重后 5338 条）覆盖了整机功能，说明它不是某个外设的辅助固件：

| 模块族 | 代表字符串 | 含义 |
|---|---|---|
| `NETMW_*` / `Netmw_*` | `NETMW_init`、`NETMW_request_samba_mount`、`NETMW_BT_wifi_connection_confirm_result` | 网络中间件：Wi-Fi / BT / Samba / Picmate |
| `AVIO_*` | `AVIO_AUDIO_Play_Init`、`AVIO_AUDIO_Rec_Init`、`AVIO_HdmiVenusInitialize`、`AVIO_PLANE_SetVisibility` | 音视频 / HDMI / 显示平面 |
| `CDC_*` | `CDC_PlayInit`、`CDC_RecInit` | 编解码控制 |
| `Sdds_*` / `Sdd_*` | `Sdds_SDInit:Sdds_SendCMD8`、`Sdd_IocCardInit` | 完整 SD 卡驱动（CMD8/ACMD41/CID/CSD/SCR…） |
| 文件系统 | `EXFAT`、`NO NAME`、`ldb_journal_wbtask.c`（postboot2） | FAT/exFAT |
| OSD | `OSD_DATA data addr mismatch.`、`FDL Font` | 屏显与字体 |
| 组件校验 | `fileinfo`、`ninsho_db`、`wifi_info`、`nfc_info`、`usbcharge`、`eep_ow_a/b`、`NBUSB micon firm addr mismatch.` | **这些正是 `out/fw15/` 里的组件名**，说明 program 负责校验/管理它们 |
| 固件更新 | `a:\%s.upd`、`a:\%se.upd` | **SD 卡固件更新路径** |
| 镜头 | `YOUNGNUO 25mm F1.7`、`LUMIX G VARIO 14-140/F3.5-5.6` | 镜头数据库 |

### 1.3 Linux 是 CPU3 上的单核子系统 · A 级

对 `out/fw15/dtb.bin`（2726 B，FDT version 17）做**逐节点结构块解析**，全部节点只有 10 类：

```
/                       compatible = "panasonic,pvc02v-brb"
/interrupt-controller@70001000   arm,cortex-a7-gic
/timer@7f02a000                  arm,sp804
/uart@7f050000..7f053000         4× pl011，仅 @7f053000 = okay
/sdio@7c300000..7c330000         4× panasonic,sdhci，仅 @7c320000 = okay
/clocks/pclk, /clocks/timclk
/cpus/cpu@3                      device_type=cpu, compatible=arm,cortex-a7, reg=0x3   ← 只有 cpu@3
/chosen                          bootargs = root=/dev/mtdblock0 slram=... console=ttyAMA,115200
/memory@90200000                 reg = 0x90200000, size = 0x02F00000  (47 MiB)
```

**关键点（全部 A 级）：**

1. `/cpus` 下**只有 `cpu@3`**，没有 `cpu@0/1/2`。Linux 只会用 CPU3 一个核。
2. `memory@90200000` = `0x90200000..0x93100000`；而 **program 在 `0x83E80000`**，两者**不重叠**，program 不在 Linux 的物理内存里。
3. DTB **没有** `reserved-memory`、`remoteproc`、`rpmsg`、`mailbox`、`smp` 相关节点。
   → Linux 侧**不存在**"加载协处理器固件"的标准机制；program 不是 Linux 用 remoteproc 拉起来的。
4. `bootargs` 里的 `slram0=0x93100000` / `slram1=0x93500000` 正好是两块 SquashFS
   （主 rootfs 600 inode / overlay 349 inode，均 `hsqs` + LZO）。

### 1.4 谁加载谁：program 把 Linux 搬进 RAM · A 级

**这是本次分析最硬的新证据。** `program` 内有一组 4 次「flash → RAM」搬运，
每次都用同一个包装函数 `0x841FFECE`：

```asm
; 0x841FFECE 开头（裁剪）
0x841FFECE  push.w {r4-r8,sb,sl,lr}
0x841FFED4  mov    r8, r0            ; arg0 = 源地址
0x841FFEDA  mov    r7, r1            ; arg1 = 目的地址
0x841FFED8  mov    r4, r2            ; arg2 = 长度
0x841FFEEA  sub.w  r6, r8, #0x40000000   ; ★ 以 0x40000000 为 flash 基址判定
0x841FFEF2  cmp    r6, r0(上限)      ; 越界 → 0x841FFF9C 报错返回
0x841FFEF8  add.w  r0, r8, r4        ; end = src + len
0x841FFEFC  cmp    r0, r1(上限)      ; 越界 → 报错
```

调用方 `0x8420045C`（函数 `0x8420045C`，由 `0x842004DE` 的 `tbb` 分派器调用）：

| # | 源（flash） | 目的（RAM） | 长度 | 目的 RAM 的物理地址 | 对应物 |
|---|---|---|---|---|---|
| 1 | `0x425A0000` | `0x10120000` | `0x1000` | `0x90120000` | 未定位（4 KiB，疑 ATAGS/参数区） |
| 2 | `0x425A0800` | `0x122FF000` | `0x1000` | **`0x922FF000`** | **DTB**（DTB 本体 2726 B 放在 4 KiB 槽） |
| 3 | `0x425C0000` | `0x12300000` | `0x280000` | **`0x92300000`** | **Linux zImage**（`zimage.bin` 精确 = 2,621,440 = `0x280000`） |
| 4 | `0x42840000` | `0x13100000` | `0x400000` | **`0x93100000`** | **主 rootfs**（`rootfs1.bin` 槽 4,194,304 = `0x400000`） |

**为什么这是 A 级**：

- `0x280000` 与 `out/fw15/zimage.bin` 的字节数**完全相等**（不是近似）。
- `0x400000` 与 `out/fw15/rootfs1.bin` 的组件槽大小**完全相等**。
- 目的地址 `0x922FF000` / `0x92300000` / `0x93100000` 与 DTB `bootargs` 里写的
  DTB 位置、`root=`/`slram0` 地址**一一对应**。
- 源地址全部落在 `0x40000000` 段，且包装函数第一件事就是 `sub #0x40000000` 做 flash 区判定。

> **结论（A）**：`program`（ThreadX）在启动时**主动从 flash 把 DTB、Linux 内核、rootfs 搬进 RAM**。
> Linux 不是"自己起来"的，也不是被别的 Linux 组件拉起来的 —— **program 就是它的 bootloader**。

### 1.5 旁证：loader3 是多核启动器，最后跳进 program · B 级

`loader3`（`0x80000000` 起 512 KiB，前 40 KiB 明文）的明文段：

```asm
0x80000074  reset: 关中断 / 关 I-cache、MMU / sp = 0x11000
0x8000009C  mrc  p15,0,r0,c0,c0,5      ; MPIDR
0x800000AC  beq  core0 路径            ; 否则 b 0x8000027C（从核）
...
0x800001BC  ldr r1, =0x70002000        ; 每核 0x8000 步进的 SRC 寄存器组
0x800001D8  str r3=1,  [r1]            ; 释放复位
0x800001E8  mov r3,#0xF0
0x800001EC  str r3,    [r1,#4]
...
0x8000036C  从核等待表：每核槽 0x8000 间隔，写 0xFF 报到，
            然后 spin 等主核填入入口，mov pc, r2
...
0x80000408  ldr pc, [pc, #0xDC]        ; → [0x800004EC] = 0x03E80004
```

- `0x03E80004` = program 链接基址 + 4，正是 program 的 **per-core 初始化入口**
  （`program+0x4` 处 `mrc p15,...,c0,c0,5` 读 MPIDR）。
  跳过 `program+0x0` 的 `ldr pc,[pc,#0x74]`（那是异常跳板）。
- loader3 字面量池里有 **`0x03E80000`（program 链接基址）** 和 **`0x83E70000`**（比加载基址低 `0x10000`，
  疑为解密/解压暂存区）。
- loader3 的 IRQ handler（`0x8000004C`）：

```asm
0x8000004C  push {r0,r1}
0x80000050  mov  r0, #0xB000
0x80000054  ldr  r0, [r0]        ; r0 = *(0xB000)
0x80000058  ldr  r0, [r0]        ; r0 = **0xB000
0x8000005C  and  r0, r0, #3
0x80000060  cmp  r0, #0
0x80000068  beq  0x80000070      ; =0 → 普通路径
0x8000006C  ldr  pc, [pc, #0x41C] ; → [0x80000490] = 0x03E80000  ← 转发给 program 的向量表
```

**而 program 侧正好有一个函数在写这个控制字**（`0x83F790AC`）：

```asm
0x83F790B0  movw r0, #0xB000
0x83F790B4  ldr  r5, [r0]        ; r5 = *(0xB000)
0x83F790C6  str  r4, [r5]        ; **0xB000 = mode（1 或 2）
```

**B 级结论**：GX9 是**双 OS 共享中断**结构 —— `*(*(0xB000)) & 3` 决定 IRQ 是被 ThreadX 处理还是
被转发到 `0x03E80000`（program 向量表）。program 通过写这个控制字来**切换中断归属**。
`0x83F78CBA` 里连续调用了 `0x83F790AC(1)` 和 `0x83F790AC(2)`，是系统级的初始化动作。

### 1.6 postboot1–5 是带加载头的模块，同属 ThreadX 空间 · A 级

`out/fw15/postboot*.bin` 全部以 ASCII **`LOAD`**（`4C 4F 41 44`）开头，后跟目标地址：

| 组件 | 头部字段（u32） | 目标地址形态 |
|---|---|---|
| postboot1 | `0x07E67C4C, 0x07FF1904, 0x07DF0000, 0x07E67C4C, 0x04B4CCB8, 0x04BC4904` | `0x87DF0000` |
| postboot2 | `0x0833C580, 0x089A6FF0, 0x08030000, 0x0833C580, 0x04FB62EC, 0x052C286C` | `0x88030000` |
| postboot3 | `0x089B0000 ×4, 0x0537001C ×2, 0xFFFFFFFF` | `0x889B0000` |
| postboot4 | `0x089B2000 ×4, 0x0539001C ×2, 0xFFFFFFFF` | `0x889B2000` |
| postboot5 | `0x089B893C, 0x08AAC09C, 0x089B4000, 0x089B893C, 0x05431C14, 0x05436550` | `0x889B4000/893C` |

这些目标地址都在 `0x87DF0000..0x08AAC09C`（物理 `0x87DF0000..0x88AAC09C`），
**在 program 的 `0x83E80000..0x8485_7000` 之上、Linux 的 `0x90200000` 之下** —— 独立的 ThreadX 模块区。

> 注：`program.bin` 自己**没有** `LOAD` 头（直接是向量表），说明它是被 loader3 单独处理的组件。

### 1.7 内存布局总表

| 物理地址 | 内容 | 依据 |
|---|---|---|
| `0x80000000` | loader3（40 KiB 明文 + 472 KiB 密文） | 真机 dump + 反汇编 |
| `0x80120000` | SMP 引导桩（0x150 B，跳 `0x92300000`） | 真机 dump |
| `0x83E80000` | **program / ThreadX**，9.4 MiB | dump + 组件 |
| `0x87DF0000`–`0x88AAC09C` | postboot1–5 模块 | `LOAD` 头 |
| `0x90200000`–`0x93100000` | **Linux RAM**（47 MiB，DTB `memory@90200000`） | DTB |
| `0x922FF000` | DTB（`0x122FF000` 视角） | DTB + program 加载表 |
| `0x92300000` | Linux zImage（`0x12300000` 视角） | zImage 头 + 加载表 |
| `0x93100000` | slram0 = 主 rootfs（`0x13100000` 视角） | bootargs + 加载表 |
| `0x93500000` | slram1 = overlay（`0x13500000` 视角） | bootargs |

> **注意地址双视角**：program 内部同时使用 `0x1xxxxxxx`（= 物理 − `0x80000000`）和 `0x9xxxxxxx`（物理直连）
> 两套写法指向同一块内存，这是 MMU 把 DDR `0x80000000` 映射到虚拟 `0x00000000` 造成的。

---

## 2. 变砖风险（第一问后半）

### 2.1 写坏 program 会发生什么

| 损坏位置 | 后果 | 等级 |
|---|---|---|
| `program+0x0`（向量跳板）/ `+0x4`（per-core 初始化） | CPU 一进入 program 就跑飞 → **完全砖** | **A** |
| §1.4 的加载序列（`0x8420045C` 及其分派器 `0x842004DE`） | DTB / zImage / rootfs 不被搬入 → **Linux 起不来** | **A** |
| 加载序列**之前**的初始化（含 `0x83F78CBA`） | 同上（Linux 加载发生在初始化之后） | **B** |
| 加载序列**之后**的业务代码（UI / 拍摄 / 网络） | Linux 已启动，可能保住串口/rootfs；但 SD 更新、service mode 若已失效则**无法再刷回** | **B** |

**关键判断（B 级）**：`loader3` 明文段里**未见对 program 的校验调用**，它只做
「解密/装载 → `ldr pc, [0x800004EC]`（= `0x03E80004`）」。也就是说 **program 写坏后 loader3 仍会照跳**，
由 program 自己崩。这与项目文档「`loader3` 在 `program` 损坏时能否启动仍未知」一致，
本文的答案是：**loader3 本身能跑到跳转点，但它跳进去的 program 会崩，于是启动流程停在这里。**

### 2.2 Linux 侧恢复通道：逐条评估

| 通道 | 依赖什么才能用 | 能不能救 program | 等级 |
|---|---|---|---|
| **串口 console**（`ttyAMA` 115200，DTB 唯一 okay 的 UART） | **Linux 已启动**（`console=` 是 Linux 的） | 不能直接救；只能观察/进 shell 改 rootfs（但 rootfs 在 slram，掉电即失） | A |
| **rootfs / init.d**（`S02-mount`/`S03-modules`/`netstart`/`lighttpd`） | Linux 已启动 | 不能，rootfs 是只读 SquashFS + RAM overlay | A |
| **mtd / mtdblock0–3**（`/dev/mtdblock0..3`） | Linux 已启动 | 不能，只是块设备节点 | A |
| **SD 卡 `a:\MC282.upd`** | **program 的 `0x83F7901E` 活着 + 按键 `0x508` + `0x7F093080` bit5=0 + `0x7F088010` bit2=0** | 能（这是刷回的唯一已知入口之一） | A |
| **service mode（USB `04DA:2370`）** | **program 的 `0x83F7901E` 活着 + 按键 `0x520`** | 能（项目就是靠它 dump） | A |
| **官方回放模式更新** | program 任务 `0x83F6DAA6` + UI 正常 | 能 | A |
| **bootrom / ROM 级** | 未知（loader3 之前的加密段） | 未定位 | C |

> **致命点**：`0x508`（SD 更新）、`0x510`（强制/降级）、`0x520`（service mode）**三者都由 `0x83F7901E` 分派**，
> 而 `0x83F7901E` 正是本次 hook 的宿主函数。见 §3.6。
>
> 换句话说：**Linux 侧的"恢复通道"全部排在 program 之后**。program 一坏，
> 「串口/rootfs/mtd」这些看起来很像退路的东西**一个都不存在**，因为它们的前提是 Linux 已经起来。

### 2.3 社区说法评估

> 社区说法：**「GX9 是 Linux 上跑的，所以比 GX80/GX85 更不容易变砖」**

| 分句 | 判定 | 依据 |
|---|---|---|
| 「GX9 是 Linux 上跑的」 | **不准确（C 级错误）** | Linux 只是 CPU3 上的单核子系统；主系统是 program（ThreadX），且由 program 从 flash 装载（§1.4 A 级） |
| 「所以更不容易变砖」 | **不成立（A 级反驳）** | ① Linux 由 program 加载，program 坏 → Linux 不启动；② 所有已知刷写/恢复入口（SD `.upd`、service mode、回放更新）都在 program 内部；③ Linux 的恢复能力（串口/rootfs）只有在 Linux 已启动时才存在 |
| 该说法可能源自哪里 | **部分合理但被误用** | GX9 确实比 GX80/GX85 多一个 Linux（有 `ttyAMA`、`mtdblock`、完整的 `/etc/init.d`）。**如果只是 program 的后期业务代码坏了、Linux 已经起来**，GX9 的确比单 OS 机器多一层"能看见/能改"的空间（B 级）。但这对**早期初始化/加载路径**上的损坏**完全不适用** |

**结论**：把 GX9 当成"Linux 设备所以安全"是**危险的误判**。正确说法是：
**GX9 = ThreadX 主系统 + Linux 子系统；program 是单点故障。**

### 2.4 风险矩阵（对本次 hook 方案）

| 风险 | 触发条件 | 后果 | 缓解 |
|---|---|---|---|
| **R1 断恢复路** | hook 代码在 `0x83F79020` 跑飞 | `0x83F7901E` 后续 4 组按键判定全部不可达 → SD 更新 / service mode / 强制降级 / 回放更新**一起失效**，且此时 Linux 尚未启动 | hook 必须**无条件原样返回**；blob 里任何失败路径都要 `bx lr` 回到 `0x83F79024` |
| **R2 栈帧破坏** | hook 改动 `r4/r5/r6/lr` | 返回后 `0x83F79024` 处 `ldr r5,[pc,#0xC4]` 等依赖崩溃 | blob 必须自己 `push/pop` 保存全部被改寄存器；`lr` 不可覆盖 |
| **R3 早于 Linux 加载** | hook 里做了重活/等硬件 | 若 `0x83F78CBA` 早于 §1.4 的加载序列（B 级判断：是），超时/挂死 → Linux 永不启动 | hook 内设超时；不要把阻塞调用放进这个位置 |
| **R4 不可重入** | `0x83F7901E` 可能被多次调用（同类 `0x841B5DE6` 有 2 个调用者） | blob 状态被重复初始化 | blob 需自身幂等（首次设 `done` 标志） |
| **R5 签名/长度** | 包体积变化 | 更新器按组件整体写 program（`GX9-刷机路径与更正.md` §3） | 保持长度不变或按现有造包链约束 |

---

## 3. `0x83F79020` 是否每次开机执行（第二问）

### 3.1 字节与 BL 解码 · A 级

```
0x83F7901E: 70 b5        push {r4, r5, r6, lr}      ← 函数入口（0x83F7901E）
0x83F79020: 3c f2 cc fe  bl  0x841B5DBC            ← ★ hook 点，原字节 3cf2ccfe
0x83F79024: 31 4d        ldr  r5, [pc, #0xC4]      ← 返回点
```

手工按 Thumb-2 BL 编码验证（`f23c`/`fecc`）：
`S=0, imm10=0x23C, J1=1, J2=0 → I1=0, I2=1`，偏移 `= (0x23C<<12)|(0x6CC<<1) = 0x23CD98`，
`target = 0x83F79020 + 4 + 0x23CD98 = 0x841B5DBC` ✅
返回地址 `= 0x83F79020 + 4 = 0x83F79024` ✅

> `out/mem/main_83e80000_00980000.bin` 与 `out/fw15/program.bin` 在同偏移逐字节一致，
> 该处不是运行时修改过的内存。

### 3.2 调用链 · A 级

```
0x83F78CBA  push.w {r0-r8,sb,sl,lr}      ← 函数入口
   │  ... 初始化（0x83F790AC(1) 切 IRQ 路由、0x83F78C5A、0x83F7A718、
   │       0x83F78BE6、0x83F76292、0x83F790AC(2)、0x83F791E0 …）
   ├─ 0x83F78E28  bl 0x83F7901E          ← ★ 唯一静态调用点
   │     └─ 0x83F7901E  push {r4,r5,r6,lr}
   │          0x83F79020  bl 0x841B5DBC  ← ★★★ hook
   │          0x83F79024  …
   │          0x83F790A2  pop {r4,r5,r6,pc}   ← 正常返回
   ├─ 0x83F78E2C  bl 0x83F78570
   │  ... 继续收尾
   └─ 0x83F78EFA  pop.w {r0-r8,sb,sl,lr}
      0x83F78EFE  b.w 0x8407E4E4         ← 尾调用（状态检查，会返回）
```

- `0x83F7901E` 的**唯一** `bl` 调用点：`0x83F78E28`（`gx9_analyze.py callers` + 手工暴力扫描一致）。
- `0x83F78E28` 所在函数：**`0x83F78CBA`**（入口 `push.w`，结束 `0x83F78EFA pop.w`，尾调 `0x8407E4E4`），
  函数范围 `0x83F78CBA..0x83F78F00`，共 222 条指令。

### 3.3 `0x83F78E28` 在无条件路径上 · A 级

对 `0x83F78CBA..0x83F78F00` 全函数解析分支：

- 共 **85 条分支类指令**（含 `bl`）。
- `0x83F78E28` **之前**的分支只有 10 条，目标全部落在 `0x83F78CF2 / 0x83F78D54 / 0x83F78DD8 /
  0x83F78DE8 / 0x83F78DF4 / 0x83F78DF8`，**全部 < `0x83F78E28`**。
- **没有任何一条分支能从 hook 之前跳到 hook 之后** → 从函数入口到 `0x83F78E28` 是**直线路径**。

> 所以项目文档「`0x83F78E28` 是无条件执行」这一条**成立**（本次独立复核，结论一致）。

### 3.4 ★ 新发现：`0x83F78CBA` 没有任何静态调用者 · A 级

这一条此前文档没有记录，是本次交叉验证的关键：

| 检查 | 方法 | 结果 |
|---|---|---|
| `bl`/`blx` → `0x83F78CBA` | 全 9.4 MiB 暴力解码 Thumb-2 BL（含 BLX） | **0 处** |
| ARM `bl` → `0x83F78CBA` | 全镜像 4 字节对齐扫描 `0x0Bxxxxxx` | **0 处** |
| 字面量 `0x83F78CBA`（ARM 指针） | 13 个组件（program/postboot1-5/apu_*/loader*/zboot/zimage） | **0 处** |
| 字面量 `0x83F78CBB`（Thumb 指针，|1） | 同上 | **0 处** |
| 函数内自引用 | — | 无 |

**这意味着什么**：`0x83F78CBA` 只能通过**间接方式**进入 —— 典型是
①**ThreadX 线程入口**（入口地址放在 TCB/创建参数里，运行时才写）；
②运行时构造的函数指针表；③异常/向量间接跳转。

**旁证（同一模式）**：Linux 加载分派器 `0x842004DE`（`tbb` 5 路分派，case 0 → `0x8420045C` 搬 DTB/zImage/rootfs，
case 2 → `0x842004B4` 分配 `0x900000`）**同样是 0 个静态 `bl` 调用者**。
而 Linux 显然**每次开机都要被加载** —— 这说明「本固件里 0 静态调用者 = 任务入口」是**常态**，不是异常。

### 3.5 `0x841B5DBC` → `0x841B5886` 会正常返回 · A 级

> **2026-12-06 晚勘误**：本节原文把 `0x841B5DBC` 的字面量写成 `0x7F093080`，实际是
> `0x0621933C`（键状态结构）；`0x7F093080` 是第一道门 `0x83F79024` 的 `[r5,#0x80]`。
> 见 `out/analysis-gate-crosscheck.md` §9。

```asm
0x841B5DBC  ldr  r2, [pc, #0x138]   ; r2 = 0x0621933C   ← 键状态结构（2026-12-06 勘误）
0x841B5DBE  movs r1, #0xC
0x841B5DC0  movs r0, #0
0x841B5DC2  push {r4, lr}
0x841B5DC4  bl   0x84073FD6         ; 通用寄存器写（内部有 bl 0x841B1DAC，疑似锁/关中断）
0x841B5DC8  pop.w {r4, lr}          ; ★ lr 原样恢复
0x841B5DCC  b    0x841B5886         ; ★ 尾调用（不是 bl，栈已平衡）
```

```asm
0x841B5886  ldr  r2, [pc, #0x22C]
0x841B588A  movs r0, #0x14
0x841B5888  movs r1, #7
0x841B588C  push {r4, lr}
0x841B588E  bl   0x84073FD6
0x841B5892  ldr  r0, [pc, #0x224]
0x841B5894  ldr  r1, [pc, #0x21C]
0x841B5896  subs r1, #0x18
0x841B5898  ldrh r0, [r0]
0x841B589A  cbz  r0, 0x841B58A0
0x841B589C  strh r0, [r1, #2]
0x841B589E  pop  {r4, pc}           ; ★ 出口 1：返回 0x83F79024
0x841B58A0  movw r0, #0x200
0x841B58A4  b    0x841B589C         ; ★ 出口 2：同样 pop {r4, pc} → 0x83F79024
```

**验证结论**：
1. `0x841B5DBC` 的 `push {r4,lr}` / `pop.w {r4,lr}` **栈平衡**，`lr` 未被破坏。
2. `b 0x841B5886` 是**尾调用**，不是新增调用帧。
3. `0x841B5886` 的**两个出口都是 `pop {r4,pc}`** → 都会返回 `0x83F79024`。
4. 两函数内**没有循环、没有 `wfi`、没有信号量等待**（`0x84073FD6` 内部有多次条件分支，
   会调 `0x841B1DAC`（疑似锁），但**未见自旋等待循环**；其最坏耗时未做实测 → **C 级**）。

> 所以「不会阻塞开机」在**「无阻塞调用」的意义上成立（A）**，
> 「最坏情况耗时可忽略」只是**推断（C）**。

### 3.6 hook 位置的真实含义：它是四条维护路径的总入口 · A 级

`0x83F7901E` 内部就是四条维护/恢复路径的分派点（本次独立复核掩码）：

| 调用点 | 被调函数 | 掩码 | 动作 |
|---|---|---|---|
| `0x83F79036` | `0x841B5DE6` | **`0x508`** | `a:\MC282e.upd` / `a:\MC282.upd` 更新 |
| `0x83F79074` | `0x841B5EB0` | **`0x510`** | 强制/降级（跳过版本比较） |
| `0x83F7907E` | `0x841B5E1A` | **`0x520`** | **service mode** |
| `0x83F79086` | `0x841B5E4E` | 第四组（另行加载） | 置标志 |
| `0x83F7905E` | `0x83F7BF94` | — | SD 卡 `.upd` 扫描（`a:\%s.upd` @ `0x83F7C110`） |

而 **`0x83F79020` 是这段逻辑的第一条 `bl`，排在所有按键判定之前**。

> **这是本次分析最重要的风险结论**：hook 越靠 `0x83F7901E` 的**开头**，一旦跑飞，
> 被一起带走的恢复通道就越多。选 `0x83F79020` 的好处是"无条件、每次开机"，
> 代价是"**失败即断掉所有维护入口**"。

### 3.7 「每次开机执行」的证据强度汇总

| 命题 | 证据 | 等级 |
|---|---|---|
| `0x83F7901E` 一旦被调用，就必定执行到 `0x83F79020` | 函数序言后第一条 `bl`，A 级 | **A** |
| `0x83F78E28` 一旦函数被调用，就必定到达 | 85 条分支检查，无跳过路径 | **A** |
| `0x83F78CBA` 是**系统初始化序列** | 函数体内 `0x83F790AC(1)/(2)` 切换 IRQ 路由（写 `*(0xB000)`），大量子系统初始化调用 | **A（函数性质）** |
| `0x83F78CBA` 是**主任务入口 → 每次开机必跑** | 0 静态调用者 + 同类 `0x842004DE`（Linux 加载器）也是 0 静态调用者 | **B** |
| `0x83F78CBA` 在**所有启动模式**（含 service mode / USB 模式）下都会跑 | **未定位** | **C** |

**诚实结论**：
- 「只要开机进到 ThreadX 的初始化流程，hook 就一定会执行」—— **可以按 A/B 级采信**。
- 「**每一种**开机方式（正常拍照 / 回放 / service / USB）都会走到」—— **不能静态证明**。
  而这正好是"恢复通道"最需要保证的场景：如果某个模式不走 `0x83F78CBA`，
  那么在该模式下就**没有**自动 hook，也就**没有**自动恢复逻辑。

> 项目文档 `GX9-交接文档-当前状态.md` 把这条标为「❌ 仍需真机确认」，**本次复核后仍应保持这个标记**。
> 本文把它的证据从"仅知无条件路径"提升到"无条件路径 + 无静态调用者（任务入口模式）"，
> 但**没有**把它提升到可以免真机验证的程度。

---

## 4. 未定位项与已试判据

| 项 | 状态 | 已试判据 / 失败原因 |
|---|---|---|
| `0x83F78CBA` 的**调用来源**（谁创建这个任务/填这个指针） | **未定位** | ① 全镜像 Thumb-2 BL/BLX 暴力解码 → 0；② ARM BL 扫描 → 0；③ 13 个组件的字面量 `0x83F78CBA`/`0x83F78CBB` → 0；④ RAM dump 里同样 0；⑤ 可能是运行时构造，静态不可见 |
| `0x83F7901E` 是否在 service / USB 模式下执行 | **未定位** | 没有找到"按启动模式分派到 `0x83F78CBA`"的调用点；`0x842004DE` 的模式分派（`tbb` 0–4）里**没有**出现 `0x83F78CBA` |
| `0x10120000`（flash `0x425A0000` 的目的地）是什么 | **未定位** | 不在 DTB 的 `memory` 节点内（低 `0xE0000`）；疑为 ATAGS/早期参数区；program 内无对应字符串 |
| `0x84073FD6` 的**最坏耗时** | **未实测** | 只做了静态反汇编：无自旋循环，但内部调用 `0x841B1DAC`（疑锁）→ 需真机或更深的锁分析 |
| **APU**（`apu_boot.bin` 262144 B / `apu_inst.bin` 11264 B）的角色 | **未定位** | `apu_boot.bin` 含 C++ 异常表（`__cxxabiv1`、`std::exception`）与自定义头 `06 01 00 00`；`apu_inst.bin` 高熵（11 KiB）。与 program/Linux 的加载关系未找到字面量交叉引用 |
| rootfs **fragment 表** | **工具缺陷，未读到文件内容** | `out/mem/rootfs_full.sqfs` 的 `fragment_table_start = 0x372756`，但该处 `hdr = 0x268F`（> 8192 上限）且 LZO 解压失败；overlay `0x7F9679` 处同样异常。`tools/sqfs_read.py::_read_fragment` 直接按裸数组读，**漏了 squashfs 的 metadata block 层**。目录树（`tree_full.txt`）可读，文件内容不可读 |
| Linux 与 ThreadX 的**数据通道**（除 `0xB000` 中断路由外） | **未定位** | DTB 无 `mailbox`/`rpmsg`；program 内无 `remoteproc`/`rpmsg` 字符串；`NETMW_request_samba_mount` 暗示存在 RPC，但通道未定位 |
| flash 完整分区表 | **未定位** | 只从 `0x8420045C` 反推出 4 个 (src,dst,len)；`0x40000000` 段的完整映射未解析 |

---

## 5. 对本次「auto 开机跑 loader」包的直接影响

1. **hook 点选择是对的**：`0x83F79020` 确实是「只要进初始化流程就一定执行」的最早位置（§3.3 A 级）。
2. **风险是"退路连带失效"**：它在四条维护路径的第一条 `bl` 上（§3.6 A 级）。
   **建议**：blob 里第一条指令就 `push {r0-r3,r12,lr}`，最后 `pop` + `bx lr`；
   所有失败路径都必须返回 `0x83F79024`；不要依赖任何未初始化寄存器。
3. **"每次开机"仍应保留真机验证**：`0x83F78CBA` 无静态调用者（§3.4 A 级），
   所以「哪个模式会走到它」无法静态回答。**最低成本的验证**：
   把 blob 做成"仅写一个可读标志/点亮一个可观测量"的形态，刷入后分别以
   正常 / 回放 / service / USB 四种方式开机，读回标志是否被写。
4. **不要指望 Linux 侧兜底**：§2.2 已说明所有 Linux 通道都以 program 能启动为前提。
   在当前"只信任项目签名"的状态下（`GX9-刷机路径与更正.md` §0），
   **program 一旦坏到起不来，就没有已知的救回办法**。
5. **`loader3` 不是安全网**：它直接跳 `0x03E80004`，未见校验（§2.1 B 级）。

---

## 6. 复现命令

```bash
# 1) program 的 ThreadX 版本串
python -c "import pathlib;d=pathlib.Path('out/fw15/program.bin').read_bytes();i=d.find(b'ThreadX');print(hex(i), d[i:i+60])"

# 2) DTB 全节点解析（确认只有 cpu@3、无 remoteproc）
python - <<'EOF'
import pathlib,struct
d=pathlib.Path('out/fw15/dtb.bin').read_bytes()
_,ts,os_,ost,_,_,_,_,ss,sz=struct.unpack_from('>10I',d,0)
s=d[ost:ost+ss]; p=os_
while p<len(d):
    t,=struct.unpack_from('>I',d,p); p+=4
    if t==1:
        e=d.find(b'\0',p); print('/'+d[p:e].decode('latin1','replace')); p=(e+4)&~3
    elif t==2: pass
    elif t==3:
        ln,no=struct.unpack_from('>II',d,p); p+=8
        n=s[no:s.find(b'\0',no)].decode('latin1','replace')
        if n in ('compatible','status','reg','bootargs','device_type'): print('   ',n,'=',d[p:p+ln])
        p=(p+ln+3)&~3
    elif t==9: break
EOF

# 3) hook 点字节 / BL 解码
python -c "import pathlib;d=pathlib.Path('out/fw15/program.bin').read_bytes();print(d[0xF9020:0xF9028].hex())"   # 3cf2ccfe314db5f8

# 4) 调用者与分支检查
python gx9_analyze.py dasm 0x83F7901E 40
python gx9_analyze.py dasm 0x83F78E28 40
python gx9_analyze.py dasm 0x841B5DBC 12
python gx9_analyze.py dasm 0x841B5886 16
python gx9_analyze.py callers 0x83F7901E
python gx9_analyze.py callers 0x83F78CBA
python gx9_analyze.py callers 0x842004DE

# 5) program 里的 flash→RAM 加载表
python - <<'EOF'
import pathlib,struct
d=pathlib.Path('out/fw15/program.bin').read_bytes()
for a in range(0x3805E0,0x38061C,4):
    print(hex(0x83E80000+a), hex(struct.unpack_from('<I',d,a)[0]))
EOF

# 6) LOAD 头的目标地址
python - <<'EOF'
import pathlib,struct
for f in ('postboot1','postboot2','postboot3','postboot4','postboot5'):
    d=pathlib.Path(f'out/fw15/{f}.bin').read_bytes()
    print(f, d[:4], [hex(v) for v in struct.unpack_from('<6I',d,4)])
EOF
```

---

## 7. 与既有文档的关系

| 既有结论 | 本文复核 |
|---|---|
| `GX9-总纲.md` §2「真实启动链 = 桩 → DTB → 内核 → rootfs」 | **补充**：桩与 DTB 之间的加载者是 program（ThreadX），不是 U-Boot |
| `GX9-总纲.md` §1「ThreadX 可能存在某个引导阶段或协处理器」 | **确认**：ThreadX 是 program 本体，且是主系统；Linux 是子系统 |
| `GX9-地址表-v0.md` §6.6.5「`0x83F78E28` 无条件执行」 | **确认**（独立复核 85 条分支） |
| `GX9-交接文档-当前状态.md`「`0x83F7901E` 是否每次开机执行 ❌ 仍需真机确认」 | **维持该标记**；新增"外层函数 0 静态调用者"证据（§3.4） |
| `GX9-刷机路径与更正.md` §10「程序坏到起不来没有恢复办法」 | **确认并给出原因**：Linux 由 program 加载，所有恢复入口都在 program 内 |
| `archive/GX9真实启动链.md` §5.2「砖后能否启动仍未定论」 | **收窄**：若坏在 `program+0x4`/加载序列/之前 → 不能；若坏在 Linux 已起来之后 → 可能保住串口 |
