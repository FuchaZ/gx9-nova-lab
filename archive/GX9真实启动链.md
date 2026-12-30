# GX9 真实启动链 —— 实测结论

> 2026-12-05 · 真机读取（service mode，`04DA:2370`）· **全程只读**
>
> 这份文档推翻了交接文档里若干关于 GX9 架构的假设。
> 每一条都有原始字节作为证据，均可复现。

---

## 0. 核心发现（三句话）

1. **GX9 跑的是 Linux。** `0x922ff000` 是 DTB，`chosen` 节点写着
   `root=/dev/mtdblock0 ... console=ttyAMA,115200`。
2. **`0x80120000` 不是 zboot**，只是一个 **0x150 字节的 SMP 引导桩**，跳向 `0x922ff000`。
3. **SD 卡控制器在 DTB 里是启用的**（`sdio@7c320000`，其余三个 `disabled`）——
   这意味着「从 SD 卡恢复」在硬件层是可行的，但**不在 loader3 里实现**。

---

## 1. 实测读取记录

| 步骤 | 地址 | 大小 | 结果 |
|---|---|---|---|
| probe | 5 个点 | 5 KiB | 全可读，两个对照点**逐字节一致** |
| loader3 | `0x80000000` | 512 KiB | 512/512 块成功，3.2 s |
| zboot(桩) | `0x80120000` | 384 KiB | 384/384 块成功，2.4 s |
| **DTB** | `0x922ff000` | 68 KiB | 68/68 块成功，0.4 s |

产物：`out/mem/loader3.bin`、`zboot.bin`、`zboot_main.bin`（各带 `.okmap`）

---

## 2. `0x80120000` 的真身：SMP 引导桩

### 2.1 代码

```asm
0x80120000  cpsid  if                  ; 关中断
0x80120004  mov    r0, #0
0x80120008  mcr    p15,0,r0,c7,c5,6    ; 失效分支预测
0x8012000c  mcr    p15,0,r0,c7,c5,0    ; 失效 I-cache
0x80120010  mrc    p15,0,r0,c1,c0,0    ; 读 SCTLR
0x80120014  orr    r0, r0, #0x1000     ; 开 I-cache
0x80120018  mcr    p15,0,r0,c1,c0,0
0x8012001c  bl     #0x801200f8         ; ← 辅助初始化
0x80120020  mrc    p15,0,r0,c1,c0,0
0x80120024  bic    r0, r0, #0xd        ; 关 MMU 等
0x80120028  mcr    p15,0,r0,c1,c0,0
0x80120030  mcr    p15,0,r0,c8,c7,0    ; 失效 TLBs
0x80120034  mrc    p15,0,r0,c1,c0,1    ; 读 ACTLR
0x80120038  orr    r0, r0, #0x1800     ; SMP 位
0x8012003c  mcr    p15,0,r0,c1,c0,1
0x80120040  mrc    p15,0,r0,c0,c0,5    ; 读 CPU ID（MPIDR）
0x80120044  ldr    r1, [pc,#0x110]     ; 0x000003ff
0x80120048  and    r0, r0, r1          ; 取核心号
0x8012004c  mov    r1, #3
0x80120050  cmp    r1, r0
0x80120054  bne    #0x80120074         ; ≠3 → 走从核路径
0x80120058  ldr    r2, [pc,#0x100]     ; 0x70002000
0x8012005c  mov    r3, #3
0x80120060  str    r3, [r2]            ; ← 写 SMP 启动寄存器
0x80120064  mov    r0, #0
0x80120068  ldr    r2, [pc,#0xf4]      ; 0x922ff000
0x8012006c  ldr    r3, [pc,#0xf4]      ; 0x92300000
0x80120070  mov    pc, r3              ; ← 跳向 0x92300000
```

### 2.2 字面量池（决定性）

```
0x8012015c  0x00000f03      ; 辅助标志
0x80120160  0x90200000      ; RAM 基址（与 DTB memory@90200000 一致）
0x80120164  0x922ff000      ; ← DTB 地址
0x80120168  0x92300000      ; ← 跳转目标
0x8012016c  0x70002000      ; SMP 启动寄存器
0x80120170  0x70002004
0x80120174  0x70001f10
0x80120178  0x000003ff      ; 核心号掩码
```

**结论：`0x80120000` 是 0x150 字节的 SMP 引导桩，不是 zboot 主体。**

> ⚠️ 修正交接文档：「`zboot` 在 `0x80120000`」**不对**。
> `0x80120000` 只是跳板；真正的载荷在 `0x922ff000`（DTB）→ `0x92300000`（内核）。

---

## 3. `0x922ff000` = Flattened Device Tree

### 3.1 DTB 头（逐字段解析）

```
magic      0xd00dfeed  ✅ 标准 DTB
totalsize  2,726 B (2.7 KiB)
version    17
boot_cpuid 0
struct @   0x922ff038
strings @  0x922ff9b4
```

### 3.2 `chosen` 节点（**最关键**）

```
root=/dev/mtdblock0 slram=slram0,0x93100000,+0x00400000,slram1,0x93500000,+0x00900000
console=ttyAMA,115200 lpj=6213632
```

**逐项解读：**

| 参数 | 含义 |
|---|---|
| `root=/dev/mtdblock0` | **根文件系统在 MTD（flash）第 0 块** |
| `slram0,0x93100000,+0x00400000` | RAM 0x93100000 起 4 MiB 挂为块设备 |
| `slram1,0x93500000,+0x00900000` | RAM 0x93500000 起 9 MiB |
| `console=ttyAMA,115200` | **串口控制台 115200**（PL011） |
| `lpj=6213632` | BogoMIPS 标定值（≈621 MHz） |

**这是教科书式的嵌入式 Linux 启动参数。GX9 就是 Linux 设备。**

### 3.3 设备树节点全表（**DTB 结构块权威解析**）

| 节点 | 地址 | 大小 | status | 说明 |
|---|---|---|---|---|
| `interrupt-controller@70001000` | GIC | 0x19000 | — | `arm,cortex-a7-gic` |
| `timer@7f02a000` | SP804 | 0x1000 | — | `arm,sp804` |
| `uart@7f050000` | PL011 | 0x1000 | **disabled** | |
| `uart@7f051000` | PL011 | 0x1000 | **disabled** | |
| `uart@7f052000` | PL011 | 0x1000 | **disabled** | |
| **`uart@7f053000`** | **PL011** | **0x1000** | **✅ okay** | **唯一启用的串口** |
| `sdio@7c300000` | SDHCI | 0x1000 | disabled | |
| `sdio@7c310000` | SDHCI | 0x1000 | disabled | |
| **`sdio@7c320000`** | **SDHCI** | **0x1000** | **✅ okay** | **唯一启用的 SD 控制器** |
| `sdio@7c330000` | SDHCI | 0x1000 | disabled | |
| `cpus/cpu@3` | Cortex-A7 | — | — | 4 核（MPIDR 3） |
| `memory@90200000` | — | 0x2f00000 | — | 47 MiB RAM |

板级名：`panasonic,pvc02v-brb`

> ⚠️ **更正**：本节早先版本写成「`uart@7f050000` 和 `@7f053000` 都 enabled」——**错了**。
> 逐节点走 DTB 结构块（`FDT_BEGIN_NODE`/`FDT_PROP`）确认：**只有 `uart@7f053000` 是 `okay`**，
> 另外三个 UART 全是 `disabled`。`console=ttyAMA` 指的就是这个 `@7f053000`。

> 🔑 **两个「唯一」都很关键：**
> - `uart@7f053000` 是**唯一**启用的串口 → console 就在这，找到测试点即可拿 shell
> - `sdio@7c320000` 是**唯一**启用的 SD 控制器 → SD 卡即插即用是真的
> 但 **loader3 不读 SD 卡**（见 §2.3），所以「SD 恢复」需要别的组件实现。

---

## 4. 修正交接文档

| 交接文档原文 | 实测结果 |
|---|---|
| `dtb` = `0x822ff000` | **❌ 实际 `0x922ff000`**（高地址位不同，`0x8` vs `0x9`） |
| `zboot` = `0x80120000` | **⚠️ 只是 SMP 桩**（0x150 B），主体在 `0x922ff000` → `0x92300000` |
| 「GX9 是 ARM Cortex-A7 / ThreadX SMP」 | **⚠️ 内核是 Linux**（DTB + bootargs 直接证明）；ThreadX 可能是别的组件 |
| 「JTAG/UART 无驱动」 | **⚠️ DTB 里 `uart@7f050000` 和 `@7f053000` 都是 enabled**，console 走 `ttyAMA` |

**最后一条尤其重要**：交接文档说「第 4 个 UART 标 okay 但无驱动」——
实测 DTB 显示 **`uart@7f050000`（console）和 `uart@7f053000` 都 enabled**。
如果物理上能找到测试点，**串口控制台 115200 就是最强的调试/恢复通道**。

---

## 5. 这对移植项目意味着什么

### 5.1 恢复方案的图景变了

```
之前假设（交接文档）：
  program 写坏 → 无恢复 → 不可逆变砖

现在实测：
  GX9 启动链 = 桩(0x80120000) → 内核(0x92300000) → Linux → mtdblock0 rootfs
  ├─ loader3(0x80000000)  明文段无 SD/FS 逻辑
  ├─ DTB 里 SD 控制器(0x7c320000) 启用
  └─ 两个 UART enabled（115200）
```

**三条潜在恢复路径，之前都不知道：**

| 路径 | 依据 | 可行性 |
|---|---|---|
| **UART 控制台** | DTB `console=ttyAMA,115200` | ⭐⭐⭐ 若找到测试点，可进 U-Boot/内核 shell |
| SD 卡恢复 | `sdio@7c320000` enabled | ⭐⭐ 需要知道谁在用这个控制器 |
| `MC282.upd` | program 里有 `a:\%s.upd` 逻辑 | ⭐ 依赖 program 完好 |

### 5.2 但「砖后能否启动」仍未定论

`0x80120000` 桩在**加密的 bootrom / 更底层**之后运行。
它之前有没有「失败就找 SD 卡」的逻辑，**不在我们读到的范围**（那些是加密段）。

**下一步该读的：**

```bash
# 内核起点（跳转目标）
python usb/gx9_loader_probe.py dump 0x92300000 0x92400000 --out kernel_head

# U-Boot / 更早期的加载器（地址未知，需从桩的调用链推）
```

---

## 6. 诚实的不确定性

| 项 | 状态 |
|---|---|
| `0x92300000` 是 Linux 内核 | **高度可能**（桩跳向它、DTB 相邻、熵 7.25 像压缩内核） |
| 内核是压缩的（zImage） | **可能**（熵 7.25–7.48，且能看到 `libc_fatal`/`memset`/`munmap` 等符号碎片） |
| 有没有 U-Boot | **未知**（桩直接跳内核，可能没有 U-Boot） |
| UART 测试点物理位置 | **未知**（需拆机或服务手册） |
| 「砖后能否启动」 | **仍未定论** |
| 加密段（loader3 后 470 KiB）内容 | **未知**（AES 加密） |
