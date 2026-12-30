# settings+0xFBC 位语义完整实测（2026-12-06）

> 判据：全镜像 capstone 反汇编（skipdata），检索所有 `0xfbc` 引用点，
> 按「地址合成点 / 读点 / 写点」分类，再提取每个读点后续的位操作。
> 复现：`$TMPDIR/mk_il.py` 生成 `il.txt`（4,417,325 条），`$TMPDIR/bits_from_il.py` 提取位操作。

## 0. 结论先行（三条，其中两条纠正旧文档）

| # | 结论 | 旧文档说法 |
|---|---|---|
| 1 | **`+0xFBC` 的 3 个写入点全部不在 `settings(0x0634FCB8)` 上** | 旧文写「~0（只有 3 处非本结构）」，实际是 **3 处全是别的结构** |
| 2 | **找到 Photo Style 同步重算函数 `0x84003AB2`**，可直接调用 | 旧文只给了「置 bit1」的 B 级猜测，没有这个函数 |
| 3 | **bit0 是主状态机门控位**（置 1 才处理），不是旧文说的 bit1 | 旧文推测 bit1 |

## 1. 引用点统计（72 处）

| 类别 | 数量 | 说明 |
|---|---|---|
| `ldr`/`ldrb` 读 | **58** | 旧文说 44 次 `ldrh`；实测含 `ldrb` 共 58 |
| `addw`/`movw` 地址合成 | 11 | 其中 9 处基址 = `0x0634FCB8` |
| `str`/`strh` 写 | **3** | 见下，**全部不在 settings 上** |

## 2. 三个写入点的真实归属（本轮新证据）

| 地址 | 指令 | 目标基址 | 是否 settings |
|---|---|---|---|
| `0x8410F58A` | `strh.w r2,[r3,#0xfbc]` | **`0x06126B28`** | ❌ |
| `0x84152EB8` | `str.w r1,[r0,#0xfbc]` | **`0x06137C90`** | ❌ |
| `0x841C9E24` | `strh.w r3,[r1,#0xfbc]` | 动态（`add.w r1,r4,r0,lsl#1` 数组遍历） | ❌ |

> 字面量解算：`0x8410F586 ldr r3,[pc,#0x1d0]` → `lit@0x8410F758 = 0x06126B28`；
> `0x84152EB0 ldr r0,[pc,#0x94]` → `lit@0x84152F48 = 0x06137C90`。

**这印证并加强了旧文的更正**：`+0xFBC` 只在 `0x0634FCB8` 上是请求字。
`settings+0xFBC` 是**读—改—写自循环**（状态机自己置位、自己清位），外部只置位。

## 3. 位语义表（从 58 个读点提取，A 级）

| bit | 掩码 | 置位处 | 清零处 | 语义 |
|---|---|---|---|---|
| **0** | `0x0001` | `0x840BE4A8` `orr r1,r0,#1` | `0x840BE844` / `0x840BE88E` / `0x840BF2EA` | **主状态机门控**：`0x840BE86C lsls r1,r0,#0x1f; beq 跳过` → 为 1 才处理 |
| 1 | `0x0002` | `0x840BE8A4` `orr r1,r2,#2`；`0x840BEFE2` `orr r0,r0,#2` | `0x840BE4A4` `bic #6`；`0x840BEFCA` `bic #6` | 处理阶段 A |
| 2 | `0x0004` | `0x840D13CE` `orr #4` | `0x840BF3A4` / `0x840D24C6` `bic #4` | 处理阶段 B |
| 3 | `0x0008` | — | `0x840D90A4` / `0x840D90E6` `bic #8` | 子阶段 |
| 5 | `0x0020` | — | `0x840D652C` `bic #0x20` | 子阶段 |
| **6** | `0x0040` | `0x840BE8FC` / `0x840BF594` `orr #0x40` | `0x840D2642` `bic #0x140` | **Photo Style 模块自读**（见 §4） |
| 7 | `0x0080` | — | `0x840BF5A4` / `0x841192C8` `bic #0x80` | 与 bit6 成对（置6清7） |
| 8 | `0x0100` | `0x840BE69A` `orr #0x100` | `0x840BEEC0` `bic #0x100` | 大级别重算 |
| 9 | `0x0200` | — | `0x840D2642` `bic #0x140`（含 bit8） | 大级别重算（与 bit8 同清） |
| 12 | `0x1000` | `0x840BEFEE` `orr #0x1000` | `0x840BEFD0` `bic #0x1000` | 最高级别 |
| 13 | `0x2000` | — | `0x840D6AFA` `bic #0x2000` | 子阶段 |
| 14 | `0x4000` | — | `0x840D914C` `bic #0x4000` | 子阶段 |

## 4. ★ 最关键发现：Photo Style 模块自己读 bit6

`0x84003CA8`（在 Photo Style 模块内，距读表函数 `0x84003B50` 仅 0x1A8 字节）：

```asm
0x84003C96  ldr  r0,[pc,#0xb0]        ; lit@0x84003D48 = 0x0634FCB8   ← settings
0x84003C98  str  r5,[r4,#0x10]
0x84003C9A  ldr.w r0,[r0,#0x5b0]
0x84003C9E  cmp  r0,#5
0x84003CA2  movs r0,#0
0x84003CA4  str  r0,[r4,#0x14]
0x84003CA6  ldr  r0,[pc,#0xa0]        ; 同一个 0x0634FCB8
0x84003CA8  ldrb.w r0,[r0,#0xfbc]     ; ★ 读请求字低字节
0x84003CAC  ubfx r0,r0,#6,#1          ; ★★ 提取 bit6（掩码 0x40）
0x84003CB0  str  r0,[r4,#0x18]        ; 存进输出结构 +0x18
```

**判定：bit6 = 「Photo Style 待重算」**，且这是**固件自己的 Photo Style 模块**在消费它，
不是某个无关状态机。这比旧文推测的 bit1 有强得多的证据链。

## 5. ★★ 第二个关键发现：存在同步重算函数 `0x84003AB2`

`0x840BF5A2` 是一条「Photo Style 改变」的处理路径，它在置 bit6 之后**直接调用重算函数**：

```asm
0x840BF58A  ldr  r0,[pc,#0x1a4]        ; lit = 0x0634FCB8
0x840BF58C  addw r1,r0,#0xfbc
0x840BF590  ldrh.w r0,[r0,#0xfbc]
0x840BF594  orr  r0,r0,#0x40           ; 置 bit6
0x840BF598  strh r0,[r1]               ; 写回
0x840BF59A  ldr  r0,[pc,#0x194]        ; 同一个 settings
0x840BF59C  addw r1,r0,#0xfc2
0x840BF5A0  ldrh.w r0,[r0,#0xfc2]
0x840BF5A4  bic  r0,r0,#0x80           ; 清 +0xFC2 的 bit7
0x840BF5A8  strh r0,[r1]
0x840BF5AA  ldr  r1,[pc,#0x194]        ; lit@0x840BF740 = 0x06350A48
0x840BF5AC  movs r0,#0
0x840BF5AE  bl   0x84003AB2            ; ★★ 立刻同步重算
```

而 `0x84003AB2` 的实现（**这就是可直接调用的重算封装**）：

```asm
0x84003AB2  push {r4,r5,lr}
0x84003AB4  sub  sp,#0x1c
0x84003AB6  mov  r4,r1                 ; 参数2
0x84003AB8  mov  r5,r0                 ; 参数1 = style 索引
0x84003ABA  mov  r0,sp
0x84003ABC  bl   0x84003BF4            ; 清空 0x1c 字节栈结构
0x84003AC0  mov  r2,r4
0x84003AC2  mov  r1,sp
0x84003AC4  mov  r0,r5
0x84003AC6  bl   0x84003120            ; ★ Photo Style 主入口（地址表 §6.5.2 已记）
0x84003ACA  add  sp,#0x1c
0x84003ACC  pop  {r4,r5,pc}
```

签名：**`void pstyle_recalc(u32 style_row, u32 param_block)`**，Thumb 调用用 `0x84003AB3`。

`0x84003120` 主入口签名（实测）：`(r0 = style, r1 = src 块, r2 = dst 块)`，
内部第一条就是 `bl 0x84003B50`（读表函数）。

## 6. 移植该怎么做（可执行）

### 首选：走固件自身机制（推荐，与固件行为一致）

```c
/* 我的 LUT / tone record 改完之后 */
*(volatile u16 *)(0x0634FCB8 + 0xFBC) |= 0x0040;   /* bit6 = Photo Style 待重算 */
/* 其余 bit 由固件状态机自己置/清，不要碰 bit0/bit1/bit2 */
```

### 备用：直接同步重算（用于验证，需确认上下文）

```c
typedef void (*pstyle_recalc_t)(u32 style_row, u32 param_block);
((pstyle_recalc_t)0x84003AB3)(style_index, 0);   /* 在非 UI 任务里调用要谨慎 */
```

> ⚠️ 同步调用会**立刻**在调用者上下文里跑完整重算，而 GX80 的 `pstyle_refresh()`
> 只是挂请求让固件在它自己的帧任务里算。**优先用 bit6，只有在验证时用直接调用。**

### 绝对不要做的

- ❌ 不要写 `settings+0xFB0`（那是 style 索引，写错会让固件切风格）
- ❌ 不要往 `0x06126B28` / `0x06137C90` 的 `+0xFBC` 写任何东西（无关结构）
- ❌ 不要动 bit0（主状态机门控，破坏了整个状态机就停摆）

## 7. 可信度

| 项 | 级 | 依据 |
|---|---|---|
| 三位写点归属 | **A** | 字面量精确解算 |
| bit6 = PS 重算标志 | **A** | Photo Style 模块自身 `ubfx #6,#1` 读取 |
| `0x84003AB2` = 重算封装 | **A** | 反汇编完整，内部调已知主入口 |
| bit6 置位足以完成一次重算 | **B** | 需真机验证；但路径与固件自身一致 |
| 其余 bit 语义 | **C** | 只观察到读写，未确定含义 |
