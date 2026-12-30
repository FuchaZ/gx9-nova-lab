# GX9 自动触发（auto）方案 · 实现与验证

> 2026-12-06 · 纯离线（**未连接相机、未刷写**）
>
> 产物：`out/packages/GX9_auto.bin`、`out/GX9AUTO.bin`
>
> 关联：`GX9-地址表-v0.md` §6.6.6c、`out/analysis-cube-loader.md` §9

---

## 0. 一句话

把 A 站点从 `0x83F7905E`（三键维修路径）换到 `0x83F79020`（`0x83F7901E` 的第一条 `bl`），
让 loader **每次开机都执行**：不按三键，读卡成功就装 LUT；读不到卡就调原函数，相机保持原厂行为。

> **第一步验证包已造好（2026-12-06，未刷）**：`out/packages/GX9_auto_stage1.bin`。
> 它只把 `0x83F79020` 改到 8 B **等价转发桩**（`push {r4,lr}` / `bl 0x841B5DBC` / `pop {r4,pc}`），
> 不改变任何功能，用来先验证「这条每次开机都走的路径能安全改道、镜像尾部区能放代码」。
> 详见 `GX9-刷机路径与更正.md` §8.2。

---

## 1. 为什么不是 `0x83F79042`

`0x83F7901E` 的完整流程（A 级，反汇编）：

```asm
0x83F7901E  push {r4,r5,r6,lr}
0x83F79020  bl   0x841B5DBC     ← ★ auto hook 点（原字节 3cf2ccfe）
0x83F79024  ldr  r5, [pc,#0xc4]
0x83F79026  ldrh r0, [r5,#0x80]
0x83F7902A  mvn  r4, #0x80000000
0x83F7902E  mov  r6, #-1
0x83F79032  lsls r0, r0, #0x1a
0x83F79034  bmi  0x83F7906C     ; bit5 != 0 → 跳过
0x83F79036  bl   0x841B5DE6     ; 0x508 按键检查
0x83F7903A  cmp  r0, #1
0x83F7903C  bne  0x83F7906C     ; 不按键 → 跳过
0x83F7903E  bl   0x8420111A
0x83F79042  bl   0x841E7E40     ; 第二道门（bit2）
0x83F79046  cmp  r0, #1
0x83F79048  bne  0x83F7906C
...
0x83F7905E  bl   0x83F7BF94     ; 三键路径的读包调用（cube 模式 hook）
```

`0x83F79042` 在 `0x83F79036` 的按键检查**之后**，所以它仍然需要按三键。
真正无条件执行的是 `0x83F79020` 的 `bl 0x841B5DBC`。

---

## 2. `0x841B5DBC` 的调用约定

```asm
0x841B5DBC  ldr  r2, [pc,#0x138]
0x841B5DBE  movs r1, #0xC
0x841B5DC0  movs r0, #0
0x841B5DC2  push {r4,lr}
0x841B5DC4  bl   0x84073FD6
0x841B5DC8  pop.w {r4,lr}
0x841B5DCC  b    0x841B5886     ; 尾调用
```

- 只有一个调用者：`0x83F79020`（A 级）。
- 它自己设置 `r0/r1/r2`，不依赖调用者入参。
- `pop.w {r4,lr}` 恢复了 `lr = 0x83F79024`，再尾调 `0x841B5886`；
  `0x841B5886` 最终 `bx lr` 会回到 `0x83F79024`。所以原函数**会返回**，loader 可以
  `bl 0x841B5DBC` 后 `pop {..., pc}`，不会阻塞开机。

---

## 3. 改动

`GX9_auto.bin` 与官方包只差 3 处：

| # | 位置 | 内容 |
|---|---|---|
| 1 | `program+0x7A2BAA` | 官方公钥 → 项目公钥（64 B） |
| 2 | `program+0x0F9020` | `3cf2ccfe`（`bl 0x841B5DBC`）→ `def3eef7`（`bl 0x84758000`） |
| 3 | `program+0x8D8000` | loader blob（10,705 B） |

验证结果：

```
公钥 63 B / hook 4 B / blob 10,646 B / 区域外 0 B
blob 与 out/GX9AUTO.bin 一致: ✅
blob 尾部之后 256 B 仍为官方内容: ✅
```

> 公钥只统计到 63 B，是因为项目公钥与官方公钥有 1 字节相同；
> blob 只统计到 10,646 B，是因为 blob 里有 59 字节恰好等于原 `0xFF`。区域大小本身仍是 64 B / 10,705 B。

---

## 4. loader 行为

```
gx9_auto_entry():
  ├ 首次：清 .bss（g_boot_state 在 .data，只清一次）
  ├ 读卡：a:\LUTS\GX9.CUB / a:\LUTS\LUT.CUB / a:\GX9.CUB
  │   ├ 失败 → 不装 hook，直接调原函数（相机原厂行为）
  │   └ 成功 → lut3d_pack → 2916 B 节点表，g_ready = 1
  ├ 装 B 站点 hook：0x841BAFC0 ← bl gx9_ip_tramp（幂等）
  └ 调原函数 0x841B5DBC（auto）/ 0x83F7BF94（cube）
```

- **失败安全**：读不到卡、文件过大、解析失败，都只是“不装 hook”，不会阻止开机。
- **幂等**：`g_ready` 为 1 时不再重复读卡；`gx9_install_hook` 检查原字节，已经是新值就跳过。
- **不写 flash / EEPROM**：只改 RAM 里的 B 站点指令，重开机即恢复（待机不丢，拔电池丢）。

---

## 5. 与上游 GX80 的对照

| 项 | GX80（NOVA） | GX9 auto |
|---|---|---|
| 触发 | `0x1A8020`，**每次卡挂载** | `0x83F79020`，**每次开机** |
| 载荷 | `a:\GX80LDR.BIN` | 读卡 `.cube` |
| 拔卡 | 不运行 | loader 读不到 `.cube` → 不装 hook |
| 恢复 | 改固件包回滚 | 同（刷回 `GX9__V15_identical_bump.bin`） |
| 改代码频率 | 换卡上文件 | ���换卡上 `.cube`；改 loader 本身才需重刷 |

> 严格说，GX9 的 auto **不是**“卡挂载事件触发”，而是“每次开机初始化时触发”。
> 在 `program` 里没有找到 GX80 那种 media task 的卡挂载回调（`fs_open` 调用者里没有
> media/card 路径；`card`/`mount` 字符串分别属于 `app_m_net_chang_card_state` 和
> `NETMW_request_samba_mount`，都不是 SD 卡）。所以“每次开机”是当前最接近上游的等价物。

---

## 6. 验证（全部离线）

| 检查 | 结果 |
|---|---|
| `python tools/gx9_cbuild.py auto` | ✅ 2396 条指令逐条双解码器一致；分支/常量白名单全过；hook 字 `f01ef19e` |
| auto loader 尾调用 | ✅ `movw r0,#0x5dbd` / `movt r0,#0x841b` = `0x841B5DBD`（`0x841B5DBC\|1`） |
| `python tools/gx9_build.py verify out/packages/GX9_auto.bin` | ✅ CRC、签名（项目公钥）、版本 `0x0152` |
| `python tools/gx9_pkgdiff.py --auto out/packages/GX9_auto.bin` | ✅ 3 处，区域外 0 B |
| `python tools/gx9_cbuild.py check`（cube 回归） | ✅ 原 `gx9_loader_entry` / `0x83F7BF94` 不变 |
| `python gx9_analyze.py verify` | ✅ 25 通过 / 0 失败 / 5 未定位 / 1 运行期地址 |

产物：

```
out/GX9AUTO.bin      10,705 B  sha256 9ce8a9898b179d09f6a83ad58ab3cf91e9a61a223a89ea950c35a26c5f7c3980
out/packages/GX9_auto.bin  102,538,240 B  sha256 29a7a9edc724b2afa0cd9739a9306d74f6440cb08bcc80d1bd5edf7a1bf188c3
```

---

## 7. 未验证 / 风险（刷前必读）

| # | 项 | 级别 | 说明 |
|---|---|---|---|
| 1 | `0x83F7901E` 是否每次开机执行 | **B/C** | `0x83F78CBA`（外层函数）在整个固件包内 0 个 BL 调用者、0 个字面量指针，只能间接进入；85 条分支全查，hook 之前无分支能跳过它。**「每次开机」静态不可证，需真机确认** |
| 2 | `0x83F79020` 执行时文件系统是否就绪 | **B** | 同一函数内 `0x83F7905E` 能读 `MC282*.upd`，推断 FS 已就绪；但 `0x83F79020` 更早，未直接验证 |
| 3 | 栈深度 | **C** | auto 入口 24 B + `cube_convert` 264 B + `p_fopen`/`fs_read` 内部；原路径 `0x83F7BF94` 自己 `sub sp,#0xbc`，说明这个上下文的栈需求本来就不小。余量未知 |
| 4 | 每次开机读卡耗时 | **B** | 33³ `.cube` 约 1.4 MB，读+解析要几百毫秒；如果固件看门狗余量小，可能表现为开机变慢甚至重启循环。护栏是 16 MB 上限，建议先用小 N |
| 5 | 待机唤醒 vs 冷启动 | **C** | GX9 的电源开关是**待机**，不是断电。如果待机唤醒不重新执行 `0x83F7901E`，auto loader 不会跑。这一点没有验证过；这也是三键诊断里一直存在的前提问题 |
| 6 | 正常 P 模式下 `0x84758000` 是否仍为空 | **C** | service mode 下逐 KiB 全 FF；正常 P 模式没有 `04DA:2370`，现有 USB 通道读不了。auto 包刷入后如果该区被正常模式占用，loader 可能覆盖正在使用的内存 |
| 7 | 刷坏后的恢复 | **A/B** | `program` 是 Linux 的 bootloader：坏在加载序列之前 → Linux 也起不来；`loader3` 直接跳 `0x03E80004`，未见校验，不是安全网。见 `out/analysis-boot-recovery.md` §2 |
| 8 | hook 位于四条维护路径的总入口 | **A** | `0x83F7901E` 是 SD 更新/强制降级/service mode/回放更新的共同入口；blob 跑飞会让四条退路一起失效。loader 必须无条件返回、保全寄存器、幂等 |

> **结论：auto 包已经做到“能造、能验、改动范围可证明”，但上述 1、4、5、6、7 都没有真机证据。
> 现在刷它仍然是“用一次不可逆的写 flash 换一次验证”，风险与 `GX9_lut.bin` 同级或更高**
> （因为它每次开机都执行，出错窗口更大）。

---

## 8. 怎么造 / 怎么验

```bash
# 编译 + 6 道自校验（不写文件）
python tools/gx9_cbuild.py auto

# 生成 blob
python tools/gx9_cbuild.py auto-emit out/GX9AUTO.bin

# 造包（内部会调 gx9_patch.py build --auto）
python tools/gx9_cbuild.py auto-package

# 验签 + 区域比对
python tools/gx9_build.py verify out/packages/GX9_auto.bin
python tools/gx9_pkgdiff.py --auto out/packages/GX9_auto.bin
```

对应源码：

| 文件 | 作用 |
|---|---|
| `port/gx9_cube.c` | 同一份 loader；`-DGX9_AUTO_ENTRY=1` 时入口改名 `gx9_auto_entry`，尾调 `0x841B5DBC` |
| `port/gx9_auto.ld` | auto 模式的链接脚本（入口 `gx9_auto_entry`，其余布局同 `gx9_blob.ld`） |
| `tools/gx9_cbuild.py` | `auto` / `auto-emit` / `auto-package` 三个命令 |
| `tools/gx9_patch.py` | `build --auto`：站点 `0x83F79020`、原字节 `3cf2ccfe` |
| `tools/gx9_pkgdiff.py` | `--auto`：按 `0x83F79020` 划分 hook 区域 |

---

## 9. 与 Linux / 变砖的关系（截至 2026-12-06）

> 这一节只写已有证据能支撑的结论；完整启动链分析见 `out/analysis-boot-recovery.md`。

| 问题 | 结论 | 依据 |
|---|---|---|
| GX9 有没有 Linux | ✅ **有**，但只是 **CPU3 上的单核子系统**（由 `program` 加载） | rootfs、`/lib/modules/3.18.18/`、DTB、`console=ttyAMA`、glibc/PAM/lighttpd |
| 相机主程序 `program` 是 Linux 用户态进程吗 | ❌ **不是**；它是 **ThreadX 本体 + 相机主应用** | 裸机 ARM 镜像、无 ELF 头、`program+0x8D022C` 有 ThreadX 5.6 版本串；不在 rootfs，地址在 Linux RAM 之外 |
| 那 `program` 是什么 | **ThreadX 本体，同时是 Linux 的 bootloader** | `0x8420045C` 把 DTB（`0x922FF000`）/ zImage（`0x92300000`）/ rootfs（`0x93100000`）从 flash 搬进 RAM；长度与组件精确相等 |
| `program` 写坏后 Linux 还能不能启动 | ❌ **不能**（若坏在加载序列或其之前） | Linux 由 program 搬运；program 不跑就没有 DTB/zImage/rootfs。详见 `out/analysis-boot-recovery.md` §1.4、§2.1 |
| 能不能从 Linux 侧恢复 `program` | ❌ **对早期初始化不适用** | 串口/rootfs/mtd/init 全以 Linux 已启动为前提；而 Linux 又要 program 来启动 |
| “GX9 比 GX80 更不容易变砖” | ❌ **不成立**（社区原话） | Linux 是被 program 加载的下级；SD `.upd`、service mode、回放更新都在 program 里。唯一合理处：Linux 已起来后、后期业务代码坏了时多一层可观测空间 |

> **对 auto 包的直接含义**：`0x83F79020` 是 `0x83F7901E` 的第一条 `bl`，而 `0x83F7901E` 是
> SD 更新（`0x508`）、强制降级（`0x510`）、service mode（`0x520`）、回放更新四条维护路径的
> 共同入口。blob 一旦跑飞，四条退路会**一起失效**。所以 loader 必须无条件原样返回、
> 保全 `r4/r5/r6/lr`、并自带幂等（见 `out/analysis-boot-recovery.md` §3.6、§5）。
>
> **实务结论**：不要把“GX9 是 Linux”当成刷机安全垫。`program` 就是 Linux 的 bootloader，
> 它坏了 Linux 也起不来；`loader3` 直接跳 `0x03E80004`，未见校验，不是安全网。
> `GX9_auto.bin` 的风险比 `GX9_lut.bin` / `GX9_cube.bin` 更高（auto 每次开机都执行，
> 且 hook 位于四条维护路径的总入口）。
