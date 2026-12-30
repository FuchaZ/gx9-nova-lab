# GX9 按键 / 触摸事件分发函数 —— 静态定位报告

> 日期：2026-12-09 · 任务：静态定位 GX9 的按键事件分发与触摸事件分发，为「菜单显示期间吞键 / 吞触摸」提供候选 hook 点
> 输入（只读）：`gx9-nova-menu/out/gx9_dec/03_program.bin`（9,895,936 B，链接基址 **`0x03E80000`**，文件偏移 = 地址 − 基址）
> 方法：capstone 5.0.7 自建工具链（编码级 BL/BLX 扫描 + LDR-literal 交叉引用索引 + tbb 表解析），脚本全部落在会话临时目录，**未污染仓库**
> 约束遵守：**全程离线静态分析**；未连接相机、未读写 flash/EEPROM/RAM、未改任何功能源码、未 commit

**等级口径**：**A** = 指令级/字节级可复跑，且两条以上互相独立判据一致；**B** = 强推断（字节事实 + 结构同构，缺最后一环）；**C** = 猜测 / 未定位。

---

## 0. 一页纸

| # | 目标 | 地址 | 置信度 |
|---|---|---|---|
| **1** | **按键事件分发（叶子消费者）** | **`0x041448AA`** | **A** |
| **2** | **触摸事件分发（叶子消费者）** | **`0x0427FEAA`** | **A** |
| **3** | **事件总入口（按键与触摸共用）** | **`0x03F6D448`** | **A** |
| **4** | **消息 code 预分派器** | **`0x03F6D0EC`** | **A** |
| **5** | 收消息循环（mbx `0xC1`） | `0x03F6D59C`（recv 站点 `0x03F6D5B4`） | **A** |
| **6** | 按键记录发布者（生产侧） | `0x041B4EE4`（发送站点 `0x041B4F16`） | **A** |
| **7** | 触摸事件构造器（生产侧） | `0x041F8A8A`（唯一调用者 `0x041F8E54`） | **A** |
| **8** | 触摸扫描（站点） | `0x041F8DB4`（调用站点 `0x03F79462`） | **A** |
| 9 | 次级事件叶子（code `0xE830F`） | `0x04251354` | **B** |

**核心结论（三句话）**

1. **按键与触摸走的是同一条链路**，而不是两条：两者都由任务体 `0x03F793C6` 打包成 IPC 消息发到**同一个邮箱 `0xC1`**，由**同一个收消息循环 `0x03F6D59C`** 收取，进入**同一个事件总入口 `0x03F6D448`**，再由**同一个 code 预分派器 `0x03F6D0EC`** 按消息码分流，最后落到各自叶子（按键 `0x041448AA`、触摸 `0x0427FEAA`）。
2. 这两个叶子**都是「记录消费者」而非「参数分发」**：`0x041448AA` 的第一条实质动作是 `movs r2,#0x54` + memcpy，正好是 `key+0x50` 那条 **0x54 字节按键记录**的长度；`0x0427FEAA` 是 `movs r2,#0x16` + memcpy，正好是 **22 字节触摸记录**的长度。长度逐字吻合，是本轮最硬的一对判据。
3. 与 G9 先例（`anthtogs/lumix-g9-ram-unlocker` 的叶子分发器 `0x063F2482`）**结构同构**：GX9 的等价「叶子分发器」就是 `0x041448AA`（按键）/ `0x0427FEAA`（触摸），它们的共同上游 `0x03F6D448` 相当于 G9 的 `FSM_EVENT_DISPATCH`。

---

## 1. 方法与被验证的工具链

`out/ghidra/` 的既有导出（`functions.json` / `edges.tsv`）在本机**已不存在**，所以本轮重建了最小工具链：

| 能力 | 做法 | 为什么这样做 |
|---|---|---|
| BL/BLX 站点扫描 | 按 Thumb-2 T4 编码**逐半字**解码（`(h1&0xF800)==0xF000` 且 `h2&0xC000==0xC000`），不做线性反汇编 | 线性 `disasm` 在 9.9 MB program 上遇到字面量池会**失步**，之后整段解错（`kit/callsites.py` 的 docstring 已记录这个坑） |
| 常量交叉引用 | 扫描全部 `LDR(literal)`（T1 `0100 1Rt imm8` 与 T2 `1111 100x x101 1111`），解析 pool 地址后读 u32，建立 `value → [(site, pool)]` 索引 | 这是「谁用了某个地址/常量」的唯一可靠办法；只搜 4 字节模式会把命中和引用混为一谈 |
| tbb/tbh 解析 | **`table_base = tbb_addr + 4`（不做 4 字节对齐）**；第 k 项在 `base + k`（**1 字节步长**）；`target = base + 2*entry` | 项目已有结论（`reports/dispatcher-hunt.md §1`，unicorn 单指令实测过）：本项目两个镜像都存在 2 mod 4 地址上的 tbb，按 Align4 取表会落进指令内部 |

**工具链校准（必须先过这一关，否则后面全是噪声）**

| 校验项 | 期望（既有 A 级结论） | 实测 |
|---|---|---|
| `0x041B58A6`（key_scan）的调用者 | 只有 `0x041B5C12` | ✅ `0x041B5C12` |
| `0x041B5BF4`（按键任务体）的调用者 | `0x03F793CE`、`0x03F794E4` | ✅ 同 |
| `0x062191A8`（key mask）的 LDR-literal 引用 | 8 条，pool 均 `0x041B5F04` | ✅ 8 条，pool 同 |
| `0x04590334`（键码表）的引用 | `0x041B5D0A` | ✅ 同 |

四项全部与既有 A 级结论逐字一致 ⇒ 工具链可用于本轮新结论。

---

## 2. 按键事件分发链

### 2.1 全链（生产 → IPC → 分派 → 叶子）

```
① key_scan            0x041B58A6   三路 ADC → mask，str 到 [key+0x00]
                                     调用者：0x041B5C12（唯一）
② 按键任务体          0x041B5BF4   每 tick：key_scan → 构建记录 → 发布 → bit0/1 读改写
                                     调用者：0x03F793CE(r0=0)、0x03F794E4(r0=1)
③ 记录发布者          0x041B4EE4   memcpy(0x54 B from key+0x50) + msg_snd
   └ 发送站点         0x041B4F16   bl 0x0421ACF4
   └ 消息码           0x000E8001   字面量全镜像唯一 @0x041B51E8，唯一装载点 0x041B4F02
④ 记录                key+0x50 = 0x062191F8（0x54 字节）
────────────────────── IPC 邮箱 0xC1 ──────────────────────
⑤ 收消息循环          0x03F6D59C   msg_recv(mbx=0xC1, buf=sp, timeout=-1) @0x03F6D5B4
⑥ 事件总入口          0x03F6D448   每个 mbx-0xC1 消息的唯一入口
⑦ code 预分派器       0x03F6D0EC   ldr r0,[msg+8] → 按 code 分流
   └ code 0xE8001 落点 0x03F6D1E8   ldr r0,[msg+0xc]; bl 0x041448AA
⑧ 按键记录消费者      0x041448AA   movs r2,#0x54 + memcpy  ← 0x54 = 按键记录长度
```

### 2.2 消息结构体布局（新证据，本轮首次钉死）

`msg_snd`（`0x0421ACF4`）的收尾字段写入是**直接证据**，不是推断：

```
0x0421ACF4                       ; 参数：r0=mbx, r1=a2, r2=a3, r3=a4,
                                 ;       [sp+..]=a5(code), a6(data), a7, a8
0x0421ACFA  mov  r7, r3          ; r7 = a4
0x0421ACFC  mov  r8, r2          ; r8 = a3
0x0421ACFE  mov  sb, r1          ; sb = a2
0x0421AD04  ldrd fp, sl, [sp,#0x38]   ; fp = a5(code), sl = a6(data)
0x0421AD52  str.w fp, [r1, #8]        ; msg+0x08 = code
0x0421AD56  strd  sl, r7, [r1, #0xc]  ; msg+0x0c = data, msg+0x10 = a4
0x0421AD5A  strd  sb, r8, [r1]        ; msg+0x00 = a2,  msg+0x04 = a3
```

⇒ **消息体 20 字节（0x14）**：`{+0x00, +0x04, +0x08=code, +0x0c=data, +0x10}`。

接收侧用**完全相同的布局**印证：`0x03F6D5A2 blx 0x41B4CB8`（memset 20 字节栈缓冲）→ `0x03F6D5B4 msg_recv(0xC1, sp, -1)` → `0x03F6D5C0 ldr r0,[sp,#8]`（取 code）。

发送站点 `0x041B4F16` 附近的实参装配也逐项对上：

```
0x041B4F02  ldr  r0, =0x000E8001   ; a5 = code
0x041B4F04  subs r3, r4, #1        ; a4 = -1
0x041B4F06  ldr  r1, [sp, #0x10]   ; a2 = 消息缓冲
0x041B4F08  movs r2, #0            ; a3 = 0
0x041B4F0A  stm.w sp, {r0,r1,r2,r3}; 栈参数：a5=code, a6=data, a7=0, a8=-1
0x041B4F0E  movs r1, #8            ; a2 = 8
0x041B4F10  mov  r3, r2            ; a4 = 0
0x041B4F12  movs r2, #0xe          ; a3 = 0xE    ← 见 2.4，这是 subtype
0x041B4F14  movs r0, #0xc1         ; mbx = 0xC1
0x041B4F16  bl   0x0421ACF4
```

### 2.3 收消息循环 → 事件总入口 `0x03F6D448`

```
0x03F6D59C  sub  sp, #0x18
0x03F6D59E  movs r1, #0x14
0x03F6D5A0  mov  r0, sp
0x03F6D5A2  blx  0x41B4CB8          ; memset(buf, 0, 20)
0x03F6D5AA  bl   0x03F6CED4
0x03F6D5AE  movs r0, #0xc1
0x03F6D5B0  mov  r2, r4             ; r4 = -1
0x03F6D5B2  mov  r1, sp
0x03F6D5B4  bl   0x0421AE16         ; msg_recv(mbx=0xC1, buf, -1)
0x03F6D5B6  adds r1, r0, #2
0x03F6D5B8  beq  0x03F6D638         ; ret == -2 → 错误路径
0x03F6D5BC  adds r0, r0, #1
0x03F6D5BE  beq  0x03F6D638         ; ret == -1 → 错误路径
0x03F6D5C0  ldr  r0, [sp, #8]       ; r0 = msg+8 = code
0x03F6D5C2  sub.w r1, r0, #0xE8000
0x03F6D5C6  subs r1, r1, #3         ; r1 = code - 0xE8003
0x03F6D5C8  beq  0x03F6D5E4         ; code == 0xE8003 → 跳过 trace
0x03F6D5CA  bl   0x41B2EB4          ; ┐ trace/计时前缀
0x03F6D5CE  mov  r4, r0             ; │
0x03F6D5D0  bl   0x41AB0B0          ; │
0x03F6D5D4  ldr  r1, [pc, #0x130]   ; │
0x03F6D5D6  add.w r2, r0, r4, lsl #16 ; │
0x03F6D5DA  ldr  r3, [r1]           ; │
0x03F6D5DC  ldrd r0, r1, [sp,#4]    ; │
0x03F6D5E0  bl   0x41F2DBA          ; ┘
0x03F6D5E4  mov  r0, sp             ; ← 两条路径在此汇合
0x03F6D5E6  bl   0x03F6D448         ; ★ 事件总入口
```

**判据**：`beq` 分支与 fall-through 分支在 `0x03F6D5E4` 汇合后才 `bl 0x03F6D448`，所以除 `msg_recv` 失败外，**每一个** mbx-`0xC1` 消息都必进 `0x03F6D448`。

### 2.4 事件总入口 `0x03F6D448` 与 code 预分派器 `0x03F6D0EC`

```
0x03F6D448  push {r4,r5,r6,r7,lr}
0x03F6D44C  ldr  r7, [r0, #0xc]     ; r7 = msg+0xc = data 指针
0x03F6D450  mov  r4, r0             ; r4 = msg
0x03F6D454  bl   0x03F6D0EC         ; ★ 先做 code 预分派
0x03F6D458  cmp  r0, #0
0x03F6D45A  bne  0x03F6D4E6         ; 已被处理 → 直接返回
0x03F6D45C  ldr  r0, [r4, #4]       ; 否则按 msg+4 的 subtype 二次分派
0x03F6D45E  cmp  r0, #0x2f
...
```

`0x03F6D0EC` 是**按消息码分流的核心**，它的常量池给出了全部基准码：

| pool 站点 | 值 |
|---|---|
| `0x03F6D0EE` | `0x000E8305` |
| `0x03F6D100` | `0x000E8002` |
| `0x03F6D10C` | `0x0002C20A` |
| `0x03F6D13C` | `0xFFF47022` |

分工如下（`r1` 始终是「code 减去某个基准」）：

- `0xE8305`：直接比较（`beq`），并作为 **`tbb` 表基**（`r1 = code - 0xE8305`，15 项，覆盖 `0xE8305..0xE8313`）；
- `0xE8002`：直接比较（`beq`）；
- `0x2C20A`：**算术比较链**的基准 —— 按键码 `0xE8001` 就是从这条链落下去的。

**按键 code `0xE8001` 的落点（逐位复算通过）**

```
r1 = (0xE8001 - 0x2C20A) & 0xFFFFFFFF = 0x000BBDF7
r1 != 0xF7 ; r1 != 0xF8
r1b = (r1 - 0x2E00) & 0xFFFFFFFF = 0x000B8FF7
r1c = (r1b - 0x19) & 0xFFFFFFFF = 0x000B8FDE
r0  = (r1c + 0xFFF47022) & 0xFFFFFFFF = 0x00000000   ← beq 成立
⇒ 0x03F6D142  b 0x03F6D1E8
   0x03F6D1E8  ldr r0, [r4, #0xc]        ; r0 = msg+0xc = data
   0x03F6D1EA  bl  0x041448AA            ; ★ 按键记录消费者
```

> 这条链看着像魔法，但它是**编译器把一个 `switch` 折叠成减法 + 常量比较**的常规产物：`0xFFF47022` 是 `-(0x2C20A + 0x2E00 + 0x19 - 0xE8001)` 的补码，正好把 `0xE8001` 归零。三个减数与一个加数都能从 pool 里逐字读到，所以这是**可复算的常量事实，不是猜测**。

**触摸 code `0xE8410` 的落点（同样逐位复算通过）**

```
r1 = 0xE8410 - 0xE8305 = 0x10B
0x03F6D17C  cmp r1,#0xF  → 不等
0x03F6D180  bgt 0x03F6D198            ; 0x10B > 0xF
0x03F6D198  movw r2,#0x119 ; cmp r1,r2 ; subw r0,r1,#0x119 → r0 = 0xFFFFFFF2
0x03F6D1A6  adds.w r1, r0, #0xE → 0    ← 归零
⇒ 0x03F6D294  b 0x03F6D3E6
   0x03F6D3E6  ldr r0, [r4, #0xc]
   0x03F6D3E8  bl  0x0427FEAA           ; ★ 触摸记录消费者
```

**次级 code `0xE830F` 的落点（`tbb` 表）**

`tbb` 位于 `0x03F6D184`，表基 `0x03F6D188`，原始字节 `21 f0 21 21 21 6e 73 21 21 5a ef 52 ee 66 ed`：

| idx | code | 偏移 | 目标 | 首条指令 |
|---:|---|---|---|---|
| 10 | `0xE830F` | `0xEF` | `0x03F6D366` | `b 0x03F6D410` |
| 9 | `0xE830E` | `0x5A` | `0x03F6D23C` | `ldr r0,[r4,#0xc]` |
| 11 | `0xE8310` | `0x52` | `0x03F6D22C` | `ldr r0,[r4,#0xc]` |
| 13 | `0xE8312` | `0x66` | `0x03F6D254` | `ldr r0,[r4,#0xc]` |
| 其余 | — | `0x21` | `0x03F6D1CA` | `movs r5,#0`（未处理） |

`0x03F6D410  ldr r0,[r4,#0xc]; bl 0x04251354`。

### 2.5 按键记录消费者 `0x041448AA`（叶子）

```
0x041448AA  push.w {r4,r5,r6,r7,r8,lr}
0x041448AE  ldr  r6, [pc, #0x39c]      ; 0x06137C90
0x041448B0  sub  sp, #0x98
0x041448B2  movs r2, #0x54             ; ★ 0x54 = 按键记录长度
0x041448B4  mov  r4, r0                ; r4 = msg->data
0x041448B6  mov  r1, r0
0x041448B8  add  r0, sp, #0x44
0x041448BE  blx  0x41B4D0C             ; memcpy(sp+0x44, data, 0x54)
0x041448C2  movs r0, #6
0x041448C4  mov  r1, r4
0x041448C6  bl   0x041EB79C            ; 归还消息缓冲（size class 6）
0x041448CA  movs r2, #0x44
0x041448CC  mov  r0, sp
0x041448CE  add  r1, sp, #0x54
0x041448D0  blx  0x41B4D0C             ; memcpy(sp, sp+0x54, 0x44) 取记录体
```

**判据（三条独立）**

1. **长度判据**：`movs r2,#0x54` 与 `key+0x50` 记录的 0x54 字节**逐字相等**（`reports/keyswallow-2026-12-08.md §2.4` 已证发布侧 memcpy 长度也是 0x54）。
2. **唯一调用者**：`0x041448AA` 的调用者只有 `0x03F6D1EA`，而那里正是 `code == 0xE8001`（按键记录码）的分支。
3. **数据流**：`0x03F6D1E8 ldr r0,[r4,#0xc]` 传入的正是 `msg+0xc` = 发布侧 `memcpy` 进去的 0x54 字节记录副本。

---

## 3. 触摸事件分发链

### 3.1 全链

```
① touch_scan          0x041F8DB4   4 状态机（[0x05ECE5C8+0x20]）；状态 3 读设备记录 13 B
                                     调用者：0x03F79462（唯一）
② 事件构造器          0x041F8A8A   写 22 字节记录到 0x061F7AD4（st@+8、st2@+0x12）
                                     调用者：0x041F8E54（唯一，在 touch_scan 内）
③ 发送站点            0x03F7947E   bl 0x0426BE88（msg_snd_B）
   └ 消息码           0x000E8410   字面量 @0x03F79668，唯一装载点 0x03F7946C
   └ 负载             data=0x061F7AD4（触摸记录），len=0x16
────────────────────── IPC 邮箱 0xC1（与按键同一个）──────────────────────
④ 收消息循环          0x03F6D59C   （同 §2.3）
⑤ 事件总入口          0x03F6D448   （同一个，按键/触摸共用）
⑥ code 预分派器       0x03F6D0EC   （同一个）
   └ code 0xE8410 落点 0x03F6D3E6   ldr r0,[msg+0xc]; bl 0x0427FEAA
⑦ 触摸记录消费者      0x0427FEAA   movs r2,#0x16 + memcpy   ← 22 = 触摸记录长度
```

### 3.2 触摸记录消费者 `0x0427FEAA`（叶子）

```
0x0427FEAA  push {r4,lr}
0x0427FEAC  mov  r4, r0                ; r4 = msg->data
0x0427FEAE  mov  r1, r0
0x0427FEB0  ldr  r0, [pc, #0xa0]       ; 0x0614E410
0x0427FEB2  movs r2, #0x16             ; ★ 0x16 = 22 = 触摸记录长度
0x0427FEB4  subs r0, #0x68             ; dst = 0x0614E3A8
0x0427FEB6  blx  0x41B1CB4             ; memcpy(0x0614E3A8, data, 22)
0x0427FEBA  mov  r0, r4
0x0427FEBC  bl   0x0426BEFA            ; 释放消息缓冲
```

**判据（三条独立）**

1. **长度判据**：`movs r2,#0x16` = 22，与触摸记录 `st_touch_t` 的 22 字节（`reports/touch-verify.md §2.2`）逐字相等；发送侧 `0x03F7946A movs r0,#0x16` 也是 22。
2. **唯一调用者**：只有 `0x03F6D412`… 严格说只有 `0x03F6D3E8`（`code 0xE8410` 分支）。
3. **数据流**：`0x03F6D3E6 ldr r0,[r4,#0xc]` 传入 `msg+0xc` = 发布侧负载指针 `0x061F7AD4`。

### 3.3 关于 `0xE830F` 的更正（避免误标为触摸）

`0xE830F` 的 data 是 `record+2` 处的 **u16**（发送侧 `0x03F79408 strh r0,[r5,#2]` → `0x03F7940A adds r1,r5,#2`），落在 `0x04251354`，而后者是 `ldrh r0,[r0]` 后按 `1 / 2 / 3 / 0x800 / 0x802 / 0x8FE` 分派的状态码开关。

⇒ 它**不是触摸坐标通路**，而是同一任务体发出的另一类事件（状态/命令）。因此 `0x04251354` 只标 **B**，不标 A，也不建议作为触摸 hook 点。

---

## 4. 候选 hook 点（面向「菜单显示期间吞键 / 吞触摸」）

> **重要前提（方向纠正）**：本项目是**移植上游 NOVA**，不是重写。上游 `repo/developer/src/fw.c` **本来就有**完整的输入归属实现：
> `fw.c:25 KEY_SITE` + `fw.c:197 key_after()` + `fw.c:245 install_key_hook()` + `fw.c:302 touch_after()` + `fw.c:314 p_touch_enable()`，
> 再由 `menu.c:571 menu_key()` / `menu.c:717 menu_touch()` 消费。**下游 navv4 只移植了「读 mask 的四键解码」，漏了这两段。**
> 因此下表严格分成两类，**凡上游无对应实现的，明确标注「新增」**。

### 4.1 与上游一一对应的点（优先，属于「补移植」）

| 上游符号 | 上游地址（GX80 v1.3） | **GX9 对应** | 用途 | 等级 |
|---|---|---|---|---|
| `KEY_SITE`（`bl key_scan` 调用点） | `0x001651da` | **`0x041B5C12`**（原字 `ff f7 48 fe` = `bl 0x041B58A6`） | `key_after()` 挂载点：key_scan 之后立刻拿到 mask | A |
| `p_touch_enable` 的站点 | `0x00182408` | **`0x03F79462`**（原字 `7f f2 a7 fc` = `bl 0x041F8DB4`） | `touch_after()` 挂载点：touch_scan 之后立刻拿到记录 + 返回值 | A |
| `st_touch_t` 记录 | `0x01fc3bcc`（22 B，`st@+8`） | **`0x061F7AD4`**（22 B，`st@+8`） | `touch_after()` 读坐标 | A |
| `K_*` 位表 | `plat.h:45-46` | 逐位相同（仅 `K_DIAL` 移到 bit26） | `key_after()` 的键判定 | A |
| `key_after()` 的 `ks` 参数 | 按键结构指针 | **`0x062191A8`**（`ks[0]`=mask，`+0x26/+0x2a`=转盘 u16） | 同结构 | A |

### 4.2 上游**没有**、必须新增的点（本轮静态定位的产物）

| 候选 | 地址 | 为什么是「新增」 | 等级 |
|---|---|---|---|
| **按键记录发布静音** | **`0x041B4EE4`** | 上游只需 `ks[0]=0`（GX80 的相机读 mask）；**GX9 的相机不读 mask，读 `key+0x50` 的 0x54 字节记录**（A 级），所以必须在发布函数处静音。上游无此实现。 | A |
| 触摸事件构造静音 | `0x041F8A8A` | 上游 `touch_after` 靠返回值 + 记录改写即可；GX9 的 `0x041F8A8A` 已是「记录构造 + 返回值」的唯一出口，作为替代静音点存在，但**上游无对应**（上游是在 task body 调用位挂 tramp）。 | A |
| **按键叶子消费者** | **`0x041448AA`** | 上游对应的是 `menu.c:571 menu_key()`（应用侧分发），**不是固件侧**。`0x041448AA` 是**相机 UI 侧**的按键记录消费者，上游无对应实现。**仅作参考/只读观测点**，不建议在此吞（它在相机 UI 内部，动它风险高）。 | A |
| **触摸叶子消费者** | **`0x0427FEAA`** | 同上：相机 UI 侧的触摸记录消费者，上游无对应。**仅作参考**。 | A |
| **统一事件入口** | **`0x03F6D448`** | 上游无此层（GX80 的按键走 mask、触摸走 task body）。GX9 的按键与触摸在这里**汇合**，是「一次吞掉全部输入」的天然单点。**新增候选，风险中高**（它同时处理 `0x2f/0xe/5/9/0xb/0x2b/0x2c/0x30/0x6b/0xb4/0xe9/0x3006` 等其它子类型）。 | A（地址）/ B（是否可安全跳过） |
| code 预分派器 | `0x03F6D0EC` | 上游无。比 `0x03F6D448` 更靠里，**不建议**（它的返回值语义是「已处理」，改造需同步维护 `r5` 返回值）。 | A（地址）/ C（改造风险） |

### 4.3 建议（按上游优先 + 风险）

| 顺序 | 方案 | 落点 | 与上游关系 |
|---:|---|---|---|
| 1 | **触摸走完整上游移植**（P-1） | 站点 `0x03F79462` + near tramp + payload 侧 `touch_after()` | **逐行对应 `fw.c:302-313`**，属补移植 |
| 2 | **按键走「上游逻辑 + GX9 记录静音」**（P-2） | `0x041B5C12`（`key_after`）+ `0x041B4EE4`（记录静音） | `key_after` 对应 `fw.c:197-243`；**记录静音是新增**（GX9 消费面不同） |
| 3 | 若 P-1/P-2 的 near slot 不可行 | 退回 `0x041B4EE4` / `0x041F8A8A` 原地 4 字节 patch（方案 M） | **新增**（上游是 tramp 方案） |

**明确不建议**：在 `0x041448AA` / `0x0427FEAA` / `0x03F6D0EC` 上做吞键 —— 它们是**相机 UI 内部**的消费者，改它们等于改相机行为，且上游无对应实现，违反「移植优先、不自创输入系统」的原则。可**只读观测**（例如 diag 计数）。

---

## 5. 与既有报告的关系（两处需要更正/升级）

| 既有结论 | 本轮结果 |
|---|---|
| `reports/keyswallow-2026-12-08.md §8`：「0x54 字节消息的**接收端分派**只到 `0x0421AE16(8,...)` + `0x03F794D2 tbb`；具体哪一支消费未定位」（C） | **已闭合到 A**：按键 `0xE8001` 的接收分派是 `0x03F6D59C`（mbx `0xC1`，**不是** `8`）→ `0x03F6D448` → `0x03F6D0EC` → `0x041448AA`。原报告的 `0x03F794D2 tbb` 是**另一个邮箱 `8` 的控制通道**，与按键记录无关。 |
| `out-subagent-A-keyswallow.md §2.4`：「app 侧消费端：**未定位（C）**」 | **已闭合到 A**：见上一行。同时更正其 `§2.4` 里「`0xE8001` 与 `0xE8410` 在该循环里落到 trace 分支」的表述 —— 二者确实经过 trace 前缀，但**随后仍然进入 `0x03F6D448`**（`0x03F6D5E4` 是两条路径的汇合点），并未被丢弃。 |
| `reports/touch-verify.md §3.1`：「接收侧：静态没找到。两个消息码在各自镜像里只出现 1 次」 | **部分更正**：`0xE8410` 的接收侧现在有明确落点 `0x0427FEAA`；但**接收侧并不直接比较 `0xE8410` 这个字面量**——它比较的是 `code - 0xE8305` 后的**偏移量**（`0x10B`），再经 `0x119`/`0xE` 的算术链归零。这正是「字面量只出现 1 次」的原因，也是原报告找不到接收侧的原因。 |

---

## 6. 下一步验证建议

### 6.1 静态上还可再收的一环（低成本）

| # | 做什么 | 期望 |
|---|---|---|
| S1 | 对 `0x03F6D0EC` 的**全部**常量链做枚举，列出 `0xE8000..0xE8FFF` 每个 code 的落点 | 得到完整的「消息码 → 叶子」映射表，确认按键/触摸之外还有哪些事件共用这条链（评估方案 4.2「统一入口」的风险） |
| S2 | 查 `0x03F6D448` 的 subtype 分派表（`0x2f/0xe/5/9/0xb/0x2b/0x2c/0x30/0x6b/0xb4/0xe9/0x3006`）分别对应什么 | 判断在 `0x03F6D448` 层「一刀切」会误伤哪些子系统 |
| S3 | 反汇编 `0x041448AA` 全函数，定位它写入的相机 UI 状态字段 | 若将来要在按键叶子做**只读**观测（diag），需要知道哪些字段可安全读 |

### 6.2 真机验证清单（**不要**在静态阶段替代）

> 前提：全部只读观测，不加任何写操作；必须先有 fail-closed 守卫。

| # | 观察点 | 期望 | 失败判据 |
|---|---|---|---|
| V1 | `0x041B4EE4` 入口断点，按 UP/DOWN/MENU | 每次按键活动命中一次；`r0` = `0x062191F8` | 不命中 → 记录发布走了别的路径 |
| V2 | `0x041448AA` 入口断点，同上 | 每次按键活动命中一次；`r0` 指向 0x54 字节，且首字与 dump 里 `key+0x50` 一致 | `r0` 首字 ≠ dump → 数据流判断错 |
| V3 | `0x03F7947E`（触摸发送）断点，手指点屏 | 命中；栈参数 `[sp]=0xE8410`，`[sp+4]=0x061F7AD4`，`[sp+8]=0x16` | 不命中 → 触摸不走这条 |
| V4 | `0x0427FEAA` 入口断点，手指点屏 | 命中；`r0` 首两字 = `x/y`（0..639 / 0..479） | 坐标超范围 → 记录布局判断错 |
| V5 | `0x03F6D448` 入口断点，同时按键 + 触摸 | **同一入口**都能命中，且 `msg+8` 分别是 `0xE8001` / `0xE8410` | 只命中一种 → 「共用入口」结论错 |
| V6 | `0x041B5E4E`（`SET+DOWN` 组合谓词） | 菜单里 `SET` 后按住 `DOWN` 连调时，观察它是否被触发 | 触发 → raw-ADC 旁路会漏键，需额外处理 |

### 6.3 飞行前必须确认的红线

1. **不要**在 `0x03F6D448` / `0x03F6D0EC` 上做无意测试 —— 它们是相机 UI 的事件总入口，写坏 = 整个 UI 失去输入。
2. **不要**碰 `0x041448AA` / `0x0427FEAA` 的写语义（它们是相机自己的消费者）。
3. 任何 trampoline 都必须放在 **B.W ±16 MiB 可达**的 near 槽位（GX9 载荷距 program 约 58 MB，B.W 不可达 —— 这是 A 报告已给出的约束，本轮确认 `0x03F79462` 与 `0x041B5C12` 都在 program 段内，同样受限）。

---

## 7. 未定位（明确写出来，不编地址）

| 项 | 状态 | 影响 |
|---|---|---|
| `0x03F6D448` 的 12 个 subtype 分支各自语义 | **未定位（C）** | 决定「统一入口一刀切」的风险等级 |
| `0x03F6D0EC` 对 `0xE8000..0xE8FFF` 的完整映射 | **部分（仅 3 个 code 已复算）** | 见 §6.1 S1 |
| GX9 是否有 G9 那样的 key/touch busy latch | **按键侧有（`0x05ECAC8C`，A 报告已证），触摸侧未定位（C）** | 若在触摸侧做「吞」，需确认是否有等价 latch 要清 |
| `0xE830F` 事件的语义 | **C** | 已排除它是触摸坐标通路（§3.3） |
| `0x04251354` 的状态码 `1/2/3/0x800/0x802/0x8FE` 含义 | **C** | 同上 |

---

## 8. 复现（只读，全部离线）

```bash
# 工具库（本轮自建，位于会话临时目录，不随仓库分发）
#   gx9.Img(path, base=0x03E80000)
#   gx9.bl_sites(img, lo, hi)        -> 编码级 BL/BLX 站点
#   gx9.callers(img, target)         -> 某地址的全部调用者
#   gx9.const_index(img)             -> value -> [(site, kind, pool)]
#   gx9.tbb_targets(img, addr, n)    -> tbb 表解析（1 字节步长，base=addr+4）

# 1) 校准（应与既有 A 级结论逐字一致）
python gx9.py callers 0x041B58A6     # 期望：0x041B5C12
python gx9.py callers 0x041B5BF4     # 期望：0x03F793CE / 0x03F794E4
python gx9.py xref 0x062191A8        # 期望：8 条，pool 0x041B5F04

# 2) 关键反汇编
python gx9.py 0x041B4EE4 0x60        # 按键记录发布者
python gx9.py 0x03F6D59C 0x60        # 收消息循环（mbx 0xC1）
python gx9.py 0x03F6D448 0x40        # 事件总入口
python gx9.py 0x03F6D0EC 0x60        # code 预分派器
python gx9.py 0x041448AA 0x30        # 按键记录消费者（0x54）
python gx9.py 0x0427FEAA 0x18        # 触摸记录消费者（0x16）
python gx9.py 0x03F79462 0x10        # 触摸发送站点
python gx9.py 0x03F7947E            # 触摸 msg_snd_B

# 3) 常量（决定 code 落点的四个池）
python -c "import sys; sys.path.insert(0,'.'); import gx9; i=gx9.Img(); \
[print(hex(a), hex(i.u32(a))) for a in (0x03F6D2E8,0x03F6D2EC,0x03F6D2F0,0x03F6D2F8)]"
# 期望：0xE8305 / 0xE8002 / 0x2C20A / 0xFFF47022
```

**核心常量复算（可直接当断言用）**

```python
code = 0xE8001
r1 = (code - 0x2C20A) & 0xFFFFFFFF
r1c = ((r1 - 0x2E00) - 0x19) & 0xFFFFFFFF
assert (r1c + 0xFFF47022) & 0xFFFFFFFF == 0      # -> 0x03F6D1E8 -> 0x041448AA

code = 0xE8410
r1 = (code - 0xE8305) & 0xFFFFFFFF               # = 0x10B
assert ((r1 - 0x119) + 0xE) & 0xFFFFFFFF == 0    # -> 0x03F6D294 -> 0x03F6D3E6 -> 0x0427FEAA
```

---

## 9. 证据索引（地址 → 判据）

| 地址 | 角色 | 关键判据 | 等级 |
|---|---|---|---|
| `0x041B58A6` | key_scan | 唯一调用者 `0x041B5C12`；ADC 解码常量 | A（既有） |
| `0x041B5BF4` | 按键任务体 | 调用者 `0x03F793CE`/`0x03F794E4` | A（既有） |
| `0x041B4EE4` | 按键记录发布者 | code `0xE8001` 字面量唯一 `0x041B51E8`；唯一装载点 `0x041B4F02`；`movs r2,#0x54` + `bl 0x0421ACF4` | A |
| `0x041B4F16` | 发送站点 | `bl 0x0421ACF4`，实参 `mbx=0xC1 / a3=0xE / a5=0xE8001` | A |
| `0x041F8DB4` | touch_scan | 唯一调用者 `0x03F79462`；被调 `0x041F8A8A` | A |
| `0x041F8A8A` | 触摸构造器 | 唯一调用者 `0x041F8E54`；写 22 B 到 `0x061F7AD4` | A |
| `0x03F7947E` | 触摸发送站点 | `bl 0x0426BE88`，`a5=0xE8410`、`a6=0x061F7AD4`、len `0x16` | A |
| `0x03F6D59C` | 收消息循环 | `msg_recv(0xC1, sp, -1)`；memset 20 B；两路径汇合后才调下一层 | A |
| `0x03F6D448` | 事件总入口 | 每个 mbx-0xC1 消息必经；先调 `0x03F6D0EC`，按 `msg+4` 二次分派 | A |
| `0x03F6D0EC` | code 预分派器 | 读 `msg+8`；`0xE8305`(tbb 基)/`0xE8002`/`0x2C20A`(+`0xFFF47022` 折叠) | A |
| `0x041448AA` | **按键分发（叶子）** | `movs r2,#0x54`；唯一调用者 `0x03F6D1EA`；入参 = `msg+0xc` | **A** |
| `0x0427FEAA` | **触摸分发（叶子）** | `movs r2,#0x16`；唯一调用者 `0x03F6D3E8`；入参 = `msg+0xc` | **A** |
| `0x04251354` | 次级事件叶子 | `ldrh r0,[r0]` + 状态码开关；data 是 `record+2` 的 u16 | B |
| `0x03F6D184` | tbb 表 | 表基 `0x03F6D188`，15 项，`r1=code-0xE8305` | A |

---

# 第二轮：P-1 触摸完整上游移植 —— 可行性核算与交付

> 目标：实施 P-1（触摸的完整上游移植），或给出 28 B 槽位 / tramp 不可行的字节级证据与替代。
> **结论：P-1 技术上可行**（槽位、B.W、字节全都够），但**它不是「纯移植」**——见 §R4 的两处新增。
> 交付物：`p1-touch/`（tramp 汇编 + C 移植 + 槽位 patch + 三个离线测试）。
> 约束遵守：**未改 `navanav.c` 本体**（patch 只产出、未应用）；**未运行 `build_navv4_local.sh`**（未碰 `out/`）；未 commit；未改 `nav_pages_v4.c` / `check_navv4.py` / `zh.txt`。

## R0. 一页纸

| 项 | 结果 |
|---|---|
| 28 B 槽位够不够？ | **够**。汇编实测 tramp = **16 B**，槽位正好 **28 B**（`0x03E9F0E4..0x03E9F0FF`），剩 12 B |
| B.W 到得了吗？ | **到得了**。站点 `0x03F79462` → 槽位 `0x03E9F0E4` = **872 KiB**（限 ±16 MiB），编码 `25 f7 3f be` 已验证 |
| 槽位是空的吗？ | **是**。`03_program.bin` 在 `0x03E9F098..0x03E9F0FF` **全是 0xFF**（逐 16 字节核对） |
| tramp 契约对吗？ | **对**。unicorn 9/9 PASS：`r0/r1` 原样进 `touch_scan`、`touch_after` 收到其返回值、`r4` 存活、`sp` 平衡、控制回到调用者 |
| C 移植对吗？ | **对**。宿主测试 15/15 PASS，含 `fw.c:307` 的「菜单打开前开始的触摸必须还给相机」硬案例 |
| 槽位所有权冲突？ | **有，可修**。`slot_is_our_stub()` 只认 2 个租户，第三个租户会让**下一次安装**以 `WHY_SLOT` 拒绝整个飞行。patch 已给出，dry-run + 逻辑测试 9/9 通过 |
| 能直接上真机吗？ | **不能**。三处先决（§R7），其中 `p_code_patch` 是**真阻塞** |

**一句话**：槽位和 tramp 都不是问题（16 B 塞进 28 B，872 KiB 远在 B.W 内），**真正的问题是 navv4 还没实现代码写入原语 `p_code_patch`（当前是空函数），以及 `touch_after` 的「坐标投递给 NOVA」那一半在 navv4 里没有消费者**（navv4 无事件队列、无 `menu_touch`）。

## R1. 槽位容量：28 B 的可达性与实测

**槽位布局（`sites.h` + `osd_off.c` 注释 + 镜像逐字节核对，三方一致）**

```
STUB_SLOT = 0x03E9F098,  STUB_SLOT_LEN = 104 (0x03E9F098..0x03E9F0FF)
  +0x00 .. +0x2F   (48 B)  NOVAHOLD swap trampoline        navanav install()
  +0x30 .. +0x4B   (28 B)  OSDOFF visibility trampoline    osd_off install()
  +0x4C .. +0x63   (28 B)  all 0xFF  <-- 剩余，给 P-1      => 0x03E9F0E4
```

**判据 1（镜像实证）**：`03_program.bin` 在 `0x03E9F098..0x03E9F0FF` 逐 16 字节读出全 `FF`。

**判据 2（B.W 可达）**：

```
站点  0x03F79462  "bl 0x041F8DB4"   原字节 7f f2 a7 fc (= 0xFCA7F27F)
目标  0x03E9F0E4                    偏移 -893826 = 872 KiB
限    ±16 MiB = 16,777,216          裕度约 19 倍
编码  25 f7 3f be                   （用项目自己的 enc_bw 算法复核，与 dec_bw 往返一致）
```

**判据 3（工具链实测）**：用 LLVM-MinGW 23.1.6 在**真实地址** `0x03E9F0E4` 链接，产出 **16 B**：

```
03e9f0e4  b500        push {lr}
03e9f0e6  f359 fe65   bl 0x041F8DB4        (imm = 0x359cca)
03e9f0ea  4b01        ldr r3,[pc,#4]       base Align(0x03E9F0EA+4,4)=0x03E9F0EC, +4 = 0x03E9F0F0
03e9f0ec  4798        blx r3
03e9f0ee  bd00        pop {pc}
03e9f0f0  0130a100    .word ksw_touch_after|1
```

⇒ **容量结论：A 级**。28 B 装 16 B，剩 12 B 继续读 0xFF。

## R2. tramp 契约：为什么不用保存 r0/r1（这是能塞进 16 B 的原因）

上游 `touch_tramp`（`tramp.S:51-58`）是 `push {r4,lr}` / `mov r4,r0` / `blx` / `bl touch_after` / `pop {r4,pc}`，它保存 `r4` 而不保存 `r0`，因为：

**`touch_after(int r)` 只接收「新事件标志」，记录从全局 `ST_TOUCH_REC` 读。** 这是 `fw.c:302` 的签名决定的，不是我们的选择。所以 tramp 不需要跨调用保存 `r0`/`r1`。

**现场寄存器约束（逐条反汇编核对）**

```
0x03F7945A  movs r0,#1          ; ...
0x03F7945E  mov  r1,r0          ; r1 = 1
0x03F79460  ldr  r0,[pc,#0x200] ; r0 = 0x061F7AD4 (record)
0x03F79462  bl   0x041F8DB4     ; <== 站点
0x03F79466  cbz  r0,...         ; 只消费 r0
0x03F7946E  movs r3,#0          ; r3 被重新加载 -> 可破坏
```

`r4` 由 `0x03F79402 mov.w r4,#-1` 设置、在 `0x03F79470 strd r0,r4,[sp,#8]` 使用 ⇒ **必须存活**。本 tramp 全程不写 `r4`，且 `touch_scan` / `touch_after` 都是 AAPCS 函数会自行保存它，故无需显式保护。

**unicorn 实测（`p1-touch/test_touch_tramp_unicorn.py`，9/9 PASS）**

| 断言 | 结果 |
|---|---|
| `touch_scan` 收到 `r0=0x061F7AD4, r1=1` | PASS |
| `touch_after` 收到 `touch_scan` 的返回值 `1` | PASS |
| 调用者在 `r0` 看到 `touch_after` 的返回值（0 = 已吞） | PASS |
| `r4` 存活（`0xDEADBEEF`） | PASS |
| `sp` 平衡 | PASS |
| 控制回到调用者（PC == 返回地址） | PASS |
| 直通用例：`touch_after` 返回原值时 `r0==1` 抵达调用者 | PASS |
| 负对照：字面量偏 1 字节（`0x03E9F0EC`）触发 `UC_ERR_INSN_INVALID` | PASS |
| 执行轨迹 `0x3e9f0e4 → 0x41f8db4 → 0x3e9f0ea → 0xa13000 → 0x3e9f0ee → RET` | PASS |

> **踩过的坑（已写进 `stubt.S` 注释，避免下一个人重复）**：`.syntax unified` 下 GNU as 的 `.align n` 是 **2^n**，第一版 `ldr r3,[pc,#0]` 实际指向了 `blx` 半字本身。必须用显式 `#4` 偏移（或具名 label）。这个 bug 只有 unicorn 能抓到——静态看字节完全正常。

## R3. C 移植：逐行对应 `fw.c:302-313`

`p1-touch/touch_own.c` 的 `ksw_touch_after()`：

| `fw.c` 行 | 上游 | 移植 | 一致性 |
|---|---|---|---|
| 302 | `int touch_after(int r)` | `int ksw_touch_after(int r)` | 同 |
| 304 | `volatile const st_touch_t *t = ST_TOUCH_REC;` | `ksw_touch_rec`（默认 `0x061F7AD4`） | 同结构、同 `st@+8` 偏移 |
| 305 | `static int fw_down;` | `ksw_fw_down` | 同 |
| 306 | `int mine = S.open;` | `ksw_menu_is_up()` | **新增注入**（navv4 无 `S.open`） |
| 307 | `if (fw_down || (!mine && !touch_hold)) { if (r) fw_down = (t->st==1||t->st==3); return r; }` | 逐字相同 | 同 |
| 308 | `u32 st=t->st, x=t->x+(t->x>>3), y=t->y;` | 逐字相同 | 同（640→720 换算） |
| 309 | `if (mine) q_push(0x40000000\|...)` | `ksw_queue_touch(...)` | **新增注入**（navv4 无队列） |
| 310 | `touch_hold = (st==1\|\|st==3);` | 逐字相同 | 同 |
| 312 | `return 0;` | 逐字相同 | 同 |

**宿主测试（`p1-touch/touch_own_test.c`，15/15 PASS）**，其中三条是真正的判据：

1. **投递值精确**：`st=1, x=100, y=50` → 期望 `0x41070032`，实测 `0x41070032`；且 `x` 缩放 100→112（`100 + 100>>3`）。
2. **硬案例 `fw.c:307`**：菜单关闭时按下（相机已看到 press）→ 菜单中途打开 → 抬起**必须还给相机**（实测返回 1），且**不得**投递给 NOVA。
3. **`TOUCH OFF` 回归**：菜单关闭且无 hold 时原值透传。

> 测试宏本身也踩了一个坑：`CHECK(name, cond)` 里 `cond` 被 `printf` 和 `if` 各求值一次，导致 `ksw_touch_after` 被调用两遍（`seen=13` 对应 7 次逻辑调用）。已修正为单次求值——**这类测试工具 bug 会让结果看起来「差一点就过」，比直接失败更危险**。

## R4. 两处「上游没有、必须新增」——不藏

| # | 缺口 | 上游怎么做 | GX9 现实 | 处理 |
|---|---|---|---|---|
| **N1** | **代码写入原语** | `fw.c:63-72 p_code_patch()`：对齐字写 + 全核 I-cache + 中断锁 + journal | `plat_gx9.c:113` 是**空函数**，注释自己写「never a no-op success」 | **真阻塞**。必须实现（可复用 `navanav.c` 内联的 `mem_copy`+`p_poke8`+`dcache_clean`+`icache_invalidate_all`，约 30 行） |
| **N2** | **坐标投递的消费者** | `q_push(0x40000000\|...)` → `fw.c:508` → `menu.c:717 menu_touch(x,y,st)` | navv4 **无事件队列、无触摸 UI**（`menu_touch` 从未移植） | 已做成**可注入回调**：默认 NULL ⇒ 只做「吞」，不做「投递」。要投递得先移植 `menu_touch`（大工程） |

> **N2 是本轮最重要的诚实结论**：P-1 的「吞触摸」那一半今天就能落地，「NOVA 拿到坐标」那一半**在 navv4 里无处可去**。所以本轮交付的 C 移植是**完整但半空转**——逻辑逐行对应上游，投递钩子默认不接。这符合「移植优先、不重写」，也符合「不要自创一套输入系统」：我们没有发明触摸 UI，只把上游的钩子点留出来。

## R5. 槽位所有权 patch（这是「不修就一定炸」的一处）

**问题机理（`navanav.c:803-822` 原文）**

```c
off = blen;                                    /* 48: swap blob 之后 */
if (p_peek8(STUB_SLOT + off) != STUB_SLOT_FILL) {
    if (!osd_off_slot_matches()) return 0;     /* 只认 osd_off 这一个 28 B 租户 */
    off += 28u;
}
for (; off < STUB_SLOT_LEN; off++)
    if (p_peek8(STUB_SLOT + off) != STUB_SLOT_FILL) return 0;   /* 其余必须全 0xFF */
```

P-1 在 `+0x4C` 写了 16 B ⇒ 这段返回 0 ⇒ `install()` 随后命中
`for (i=0; i<STUB_SLOT_LEN; i++) ... return WHY_SLOT;`
⇒ **下一次飞行的整个安装被拒绝**。这与 `reports/hw-flight-2.md` 记录的 DISPHOLD 失效同一模式。

**patch（`p1-touch/navanav-slot-ownership.patch`，只产出不应用）**

- 新增 `touch_slot_matches()`：按 12 B 固定形状 + 排除运行期字面量来识别自己的 tramp；
- `slot_is_our_stub()` 里加第三租户分支，并**校验 `+0x30..+0x4B` 间隙必须仍是 0xFF**（OSDOFF=0 但 TOUCH=1 时这个分支才可达，若不查间隙就会放过脏字节）；
- `sites.h` 加 `STUB_TOUCH_OFF/STUB_TOUCH_LEN/TOUCH_SITE/TOUCH_SCAN`。

**验证**

| 步骤 | 结果 |
|---|---|
| `git apply --check`（对真仓库，dry-run） | **通过**，且 `git status` 显示两文件未被改 |
| 在独立副本上 `git apply` + 用仓库同参数 `clang --target=armv7a-none-eabi ...` 编译 | **通过**，产出 36 KB `navanav.o`，**无警告** |
| 逻辑测试 `test_slot_ownership.py`（按真实字节布局） | **9/9 PASS** |

逻辑测试覆盖的场景（含两个 P-1 专有分支与两个敌意场景）：

| 场景 | 期望 | 结果 |
|---|---|---|
| swap only | ours | PASS |
| swap + osd_off | ours | PASS |
| **swap + osd_off + touch** | ours（P-1 主路径） | PASS |
| **swap + touch，无 osd_off** | ours（P-1 间隙路径，`0x30..0x4B` 必须 FF） | PASS |
| 敌意：`+0x4C` 是外人写的垃圾 | NOT ours → `WHY_SLOT` | PASS |
| 敌意：自己的 tramp 但 `+0x5C` 有垃圾 | NOT ours（尾部必须 FF） | PASS |
| TOUCH OFF 回归 | 与 pre-patch 行为完全一致 | PASS |

## R6. 代码位置（交付物清单）

```
<项目根>\p1-touch\
  stubt.S                          近端 tramp 汇编，16 B，注释含 .align 陷阱
  stubt.bin                        汇编产物（16 B 证据，可 xxd 核对）
  touch_own.c                      payload 侧 touch_after 移植（逐行对应 fw.c:302-313）
  touch_own_test.c                 宿主测试（15 断言）
  navanav-slot-ownership.patch     槽位所有权 patch（未应用，git apply --check 通过）
  test_touch_tramp_unicorn.py      unicorn tramp 契约测试（9 断言）
  test_slot_ownership.py           槽位判定逻辑测试（9 断言）
```

**落到仓库时各文件应放的位置**（本轮未做，等 lead 拍板）：

| 交付物 | 目标路径 | 需要谁改 |
|---|---|---|
| `stubt.S` | `port/gx9/navv4/stubt.S` | 新增（还需在 `build_navv4.sh` 加 `clang ... -c stubt.S`，以及 `osd_stub.ld` 式的 `.stubt` 段链接到 `0x03E9F0E4`） |
| `touch_own.c` | `port/gx9/navv4/touch_own.c` | 新增 |
| `navanav-slot-ownership.patch` | 应用到 `navanav.c` + `sites.h` | 需 lead 批准（会改 `navanav.c` 本体） |
| **install 逻辑** | `navanav.c` 的 `install()` 里、`osd_off_install()` 之后 | **本轮未写**：需 `p_code_patch`（N1）+ 写 `+0x4C` 的 16 B + B.W 到 `0x03F79462` + 双向校验 |

## R7. 必须先解决的三个先决条件（上真机前）

| # | 先决条件 | 为什么必须先做 | 缺了会怎样 |
|---|---|---|---|
| **1** | **实现 `p_code_patch`**（N1） | 站点 `0x03F79462` 的 4 字节打补丁没有任何可用原语 | patch 调空函数 ⇒ 静默无事发生，日志会说「已安装」但相机行为不变（**最坏的失败形态：假成功**） |
| 2 | 决定 N2（坐标投递） | 不移植 `menu_touch` 就没有消费者 | 触摸被吞但 NOVA 也拿不到 ⇒ 相当于「触摸彻底失效」而非「NOVA 接管」 |
| 3 | 注意 `osd_off` 的 `cache_sync()` 范围 | 它 `dcache_clean(OSD_STUBV, 28+28=56)` = `0x03E9F0C8..0x03E9F0FF`，**覆盖我们 +0x4C 那段** | 只是 cache clean（不写字节），**本身无害**；但若将来有人把它改成「写」就会抹掉 touch tramp，需在注释里钉死 |

> 第 1 条是**真阻塞**：没有 `p_code_patch` 就没有「安装」，只有「设计」。第 2 条是**产品取舍**（要不要顺便把触摸 UI 也移植）。第 3 条只是**维护性提醒**。

## R8. 真机验证清单（离线全部通过后，最小一次飞行）

> 前提：`p_code_patch` 已实现且带 journal；`TOUCH=0` 是默认值，不装任何东西。

| # | 观察点 | 期望 | 失败判据 |
|---|---|---|---|
| T1 | `TOUCH=0` 起飞，记录三个计数 | 全 0；站点 `0x03F79462` 原始 4 字节仍是 `7f f2 a7 fc` | 有任何非 0 ⇒ 卸载路径不干净 |
| T2 | `TOUCH=1`，菜单**关**，点屏 | `ksw_touch_passed` 增长，`swallowed` 不增长；相机正常响应触摸 | 相机迟钝/丢触摸 ⇒ tramp 破坏了 r0 或 lr |
| T3 | `TOUCH=1`，菜单**开**，点屏 | `swallowed` 增长；相机**看不到**触摸（无 AF 点选、无网格） | 相机仍响应 ⇒ 站点没被改到（查 `p_code_patch`） |
| T4 | **菜单开时手指按住不放，中途关菜单** | 抬起事件**必须**还给相机（`fw.c:307` 硬案例） | 相机「粘住」一个按下状态 ⇒ 归属逻辑错 |
| T5 | `TOUCH=1` 后**不断电**再飞一次 `TOUCH=1` | 安装成功（不出现 `WHY_SLOT`） | 出现 `WHY_SLOT` ⇒ 槽位所有权 patch 没生效 |
| T6 | `TOUCH=1` 后断电，再飞 `TOUCH=0` | 正常安装（会 `wipe_stub`） | 拒绝安装 ⇒ 所有权识别不完整 |

**红线**

1. **不要在 `p_code_patch` 未实现时飞**——那会得到「假成功」，比失败更难诊断。
2. **不要**把 tramp 放到 28 B 之外（`+0x5C..+0x63` 必须保持 0xFF，`slot_is_our_stub` 会校验）。
3. `0x03F79462` 的原始 4 字节必须**原样可恢复**（`7F F2 A7 FC`），卸载时写回。

## R9. 如果 lead 判定「P-1 暂缓」

**替代方案：保留方案 M（触摸静音）**，即 A 报告 §3.2 的原地 4 字节 patch：

```
0x041F8A8A  (触摸事件构造器)  ->  movs r0,#0 ; bx lr   (00 20 70 47)
```

- 优点：不需要 near tramp、不碰槽位；
- 缺点：**只吞不投递**，且把构造器整体短接（`touch_scan` 的状态机照常跑，设备握手不受影响）；
- 与 P-1 的关系：**M 是 P-1 的真子集**（P-1 的 N2 没解决时，效果接近 M 但多占槽位）。

> 建议：**如果只想要「菜单期间别让相机乱动」，M 就够，且风险更低**。如果目标是「上游完整输入归属 + 将来接触摸 UI」，P-1 的 tramp/槽位这一层已经验证可用，**卡点只在 `p_code_patch` 和 `menu_touch` 两个上游移植项**，不是本方案的技术缺陷。

## R10. 本轮交付的边界（不藏）

| 做了 | 没做 |
|---|---|
| tramp 汇编 + 字节级实测（16 B/28 B） | `install()` 的实际写入代码（需 `p_code_patch`） |
| tramp 的 unicorn 契约验证（9/9） | 真机任何验证 |
| `touch_after` C 移植 + 宿主测试（15/15） | `menu_touch`（NOVA 侧触摸 UI） |
| 槽位所有权 patch + dry-run + 逻辑测试（9/9） | patch 的实际应用（`navanav.c` 本体未改） |
| B.W 编码双向验证（`25f73fbe`） | 与 `osd_off` 同时启用的联合飞行 |
| 三个先决条件与真机清单 | — |

---

## R11. 并发协作提醒（本轮实测到的事实）

本轮进行期间，**另一个会话正在修改同一个 `navanav.c`**（加入 `keyswallow.h` 集成：
`keyswallow_release()`、`cfg.kswallow`、`st.kswreq/kswinst/kswst` 等，共 +41 行）。
这一改动**不是本报告产生的**——本 patch 的任何标记（`touch_slot_matches` / `STUB_TOUCH_OFF`）
都不在其 diff 中，已逐条核对确认。

**影响与处置**

| 项 | 事实 |
|---|---|
| `slot_is_our_stub()` 是否已被对方改过？ | **没有**。对方改的是 `cfg_t`、`hstate`、`hook_swap()` 与 include |
| 本 patch 对 pristine `HEAD` | `git apply --check` **通过**（零偏移） |
| 本 patch 对**当前工作树**（含对方改动） | `git apply --check` **通过**，hunk 偏移 9 行 |
| 冲突风险 | **两个会话都要在 `install()` 里插入自己的分支**：keyswallow 插在 `hook_swap` 的释放路径，本 patch 插在 `install()` 的槽位判定。两者位置相邻但**不重叠**，所以都能应用；但**谁先落盘决定谁的后应用要 rebase** |

**建议的落盘顺序**（避免互相踩）

1. 先让 keyswallow 的改动落盘并编译通过（它已经在工作树里了）；
2. 再应用本 patch（偏移 9 行，`git apply` 会自动处理）；
3. 两者都落盘后，**必须重跑一次 `check_navv4.py` 与 `build_navv4`**，因为槽位布局的断言可能被任一方新增的常量影响。

> 这也说明一件事：`STUB_SLOT` 这块 104 B 的 padding 现在有**三个租户**（swap / osd_off / touch），
> 而**三个会话分别在不同的时间往里面加东西**。`slot_is_our_stub()` 是唯一的仲裁点——
> 本 patch 之后它认识第三个租户，但**下一次再加第四个头**时，这套「按偏移顺序逐段认」的写法会越来越脆。
> 若将来还要加，建议改成「租户登记表」：`{offset, len, shape_hash}` 数组 + 一个循环，
> 而不是再写一段 `if (p_peek8(...) != FILL) { ... off += N; }`。

---

## R12. 第二轮最终验收摘要

| 验证项 | 命令 | 结果 |
|---|---|---|
| tramp 契约（unicorn） | `python p1-touch/test_touch_tramp_unicorn.py` | **PASS**（9/9） |
| 槽位判定逻辑 | `python p1-touch/test_slot_ownership.py` | **PASS**（9/9） |
| C 移植（宿主） | `clang -std=c99 ... -o t.exe p1-touch/touch_own_test.c && ./t.exe` | **PASS**（15/15） |
| C 移植（ARM 目标） | `clang --target=armv7a-none-eabi ... -c p1-touch/touch_own.c` | **PASS**（无警告，1,976 B） |
| tramp 汇编（真实地址） | `clang --target=armv7a-none-eabi -c stubt.S` + `ld.lld -Ttext=0x03E9F0E4` | **PASS**（16 B，字节与 unicorn 测试一致） |
| patch 可应用性（HEAD） | `git apply --check` | **PASS**（零偏移） |
| patch 可应用性（当前工作树） | `git apply --check` | **PASS**（偏移 9 行） |
| patched `navanav.c` 编译 | 仓库同参数 `clang --target=armv7a-none-eabi ...` | **PASS**（36 KB，无警告） |
| 仓库功能源码改动 | `git status port/gx9/navv4/navanav.c port/gx9/navv4/sites.h` | **本报告零改动**（`navanav.c` 的 `M` 来自另一会话的 keyswallow 集成） |
| `out/` 目录 | 未运行 `build_navv4_local.sh` | **未触碰** |
| commit | — | **未 commit** |

---

# 第三轮：P-1 前置原语 `p_code_patch` —— GX9 实现

> 目标：实现 P-1 的真阻塞 `platform_gx9.c:113` 空函数 `p_code_patch`。纯静态移植，**未接真机**。
> **结论：已完成。** 逐行对应 `fw.c:63-72`；host 测试 **33 项全 PASS**；ARM 目标编译零警告；反汇编证实三条写入路径与上游一致。
> 交付物在 `p1-touch/code_patch.{c,h}` + `p1-touch/code_patch_test.c`。**未改 `plat_gx9.c`、未改 `osd_off.c`/`keyswallow.c`、未 commit、未跑 `build_navv4_local.sh`。**

## S0. 一页纸

| 项 | 结果 |
|---|---|
| 实现完成？ | **是**。`p1-touch/code_patch.c`（新文件，未接入构建） |
| 与上游一致？ | **是**，`fw.c:63-72` 逐行对应；三处上游做不到的标为 NEW |
| host 测试 | **PASS**（33 断言，9 组） |
| ARM 目标编译 | **PASS**，零警告，1,732 B 目标文件 |
| 反汇编实证 | **PASS**：对齐=单条 `str`；半字=高先低后；字节=循环；固件地址全部正确解析 |
| 现在能上真机？ | **还不能**：①未接入构建 ②program 段运行期可写性未实测（§S6） |
| 改动风险 | **零**（纯新增文件，`plat_gx9.c` 原样） |

**一句话**：原语写好了、测透了、字节级对上了；剩下的是把它接进 `build_navv4.sh` 并在真机上验证「program 段真的可写」这一条从未被单独证明过的前提。

## S1. 上游对应关系（逐行）

`repo/developer/src/fw.c:63-72`：

```c
void p_code_patch(u32 addr, const u8 *b, u32 n)
{
    nj_note(addr, b, n, 1);            /* journal first (warm restart) */
    u32 irq = irq_lock();
    if (n == 4 && !(addr & 3)) nv_store32(addr, b[0]|b[1]<<8|b[2]<<16|b[3]<<24);
    else if (n == 4 && !(addr & 1)) { ((volatile u16*)addr)[1] = b[2]|b[3]<<8;
                                      ((volatile u16*)addr)[0] = b[0]|b[1]<<8; }
    else for (u32 i = 0; i < n; i++) ((volatile u8*)addr)[i] = b[i];
    irq_restore(irq);
    dcache_clean((void *)(addr & ~0x3fu), 0x80); nv_icache_all();
}
```

GX9 版对照：

| `fw.c` 行 | 上游 | GX9 | 判定 |
|---|---|---|---|
| 65 | `nj_note(addr,b,n,1)` | **无** | **NEW-1**：`unhook.c` 未移植，无对象可调 |
| 66 | `irq_lock()` | `irq_lock 0x04326468` | 同名映射（但语义更强，见 §S3） |
| 67 | `nv_store32(...)` | 一条 `*(volatile u32*)CP_PTR(addr)` | **NEW-2**：`nv_store32` 就是 `str r1,[r0]`，C 等价 |
| 68 | 两个半字，高先低后 | **顺序完全相同** | 一致 |
| 69 | 逐字节 | 逐字节 | 一致 |
| 70 | `irq_restore(irq)` | `irq_restore 0x041B1C30` | 一致 |
| 71 | `dcache_clean(addr&~0x3f, 0x80)` | `dcache_clean 0x0432688C`，同样 `&~0x3f` / `0x80` | **完全一致** |
| 71 | `nv_icache_all()`（`c7,c1` 全核） | `icache_invalidate_all 0x043269A0`（`c7,c5` 本核） | **NEW-3**，见 §S4 |
| — | 无 | **回读校验** | **NEW-4**（上游没有） |

## S2. 实现要点（`p1-touch/code_patch.c`）

三个入口：

| 函数 | 签名 | 用途 |
|---|---|---|
| `p_code_patch` | `void (u32 addr, const u8 *bytes, u32 n)` | **plat.h 原签名**，任何 fw.c 式调用者不改一行即可链接 |
| `code_patch_verified` | `int (u32 addr, const u8 *bytes, u32 n)` | 同上 + 回读，返回 `CP_E*` |
| `code_patch_word` | `int (u32 addr, u32 word)` | 4 字节对齐快速路径（P-1 实际要用的） |

状态码（替换上游的"无返回值"）：

```
CP_OK=0  CP_EBADARG=-1  CP_EBADALIGN=-2  CP_EBADADDR=-3  CP_EREADBACK=-4
```

**一个刻意的细节（与上游一致，改了就会破坏兼容）**：对齐只在 `n==4` 时要求。
`fw.c:69` 的字节循环**接受任意地址**，所以 `n<4` 时不许拒绝奇数地址——第一版我要求"Thumb 代码必须半字对齐"，测试立刻抓出来（case 3 FAIL）。改成 `n==4 && (addr&1)` 才拒。
**这条正是"逐行对应"的价值所在：凭直觉加严会拒绝上游合法的调用。**

**地址窗口**：`0x01000000..0x08000000`，与 `fw.c:57` 的 `nj_note` 守卫同一个窗口。P-1 的两个目标（`0x03F79462` 站点、`0x03E9F0E4` 槽位）都在内。

## S3. `irq_lock` 的真实语义（本轮实测，比预期强）

`0x04326468` 的 ARM 反汇编：

```
mrs   r3, apsr           ; save caller state
cpsid i                  ; disable IRQ on THIS core
mrc   p15,0,r2,c0,c0,5   ; MPIDR -> core id
and   r2, r2, #3         ; core & 3
ldr   r1, [r0, #8] / cmp / beq    ; already owned by this core?
ldrex r1, [r0] ... strex          ; spin on a global word
...
mov   r0, r3 ; bx lr     ; return the caller's APSR
```

⇒ 它**不是**简单的关中断，而是「关本核中断 + 读 MPIDR + 跨核 `ldrex/strex` 自旋锁」。镜像里 296 处 `ldrex` 半字也印证多核。

**意义**：临界区在**核间互斥**，比上游（关本核中断）更强。所以「多个核同时改同一段代码」这个风险被 `irq_lock` 本身挡住了。
但它**管不到别的核的 I-cache**——那才是 `nv_icache_all` 要解决的，见 §S4。

## S4. NEW-3：I-cache 是本核还是全核（唯一需要真机的事）

| | 操作码 | 覆盖 |
|---|---|---|
| 上游 `nv_icache_all` | `mcr p15,0,r0,c7,c1,0` / `c7,c1,6`（ICIALLUIS/BPIALLIS） | **全核**（inner-shareable） |
| GX9 `0x043269A0` | `mcr p15,0,r0,c7,c5,0` / `c7,c5,6`（ICIALLU/BPIALL） | **仅调用核** |

**三条实测判据**：

1. GX9 镜像里 `c7,c1`（全核）操作**出现 0 次**（逐 4 字节对齐扫描全部 9.9 MB）。
2. GX9 自己的 loader stub（`0x03E9F000`）在写完整块镜像后用 `dcache_clean` + `0x043269A0`，**同样只用本核**。
3. 上游 `fw.c:60-62` 的注释明说固件自己的 flush（GX80 `0x434250` → GX9 `0x043269A0`）"only covers the calling core"——所以上游才自己写了全核版。

**实现选择**：默认用本核（与固件自己的做法一致），全核版放在 `CODE_PATCH_ALL_CORE_ICACHE` 开关后面（默认 0），需要时一行打开。
**这是本实现唯一需要真机才能定的事**：如果 patch 后某个核执行旧指令（表现为钩子偶发不触发），就打开那个开关。

## S5. 离线验证结果

**host 测试（`p1-touch/code_patch_test.c`，33 断言 / 9 组，全 PASS）**

| 组 | 验证什么 | 结果 |
|---|---|---|
| 1 | 4 字节对齐 → 一次 32 位写；lock/clean/icache 各一次；clean 是 64 字节对齐且 `len=0x80` | PASS |
| 2 | `addr&1==0 但 &3!=0` → 两半字写；相邻字节不动 | PASS |
| 3 | `n=2` 奇数地址 → 走字节路径（上游允许） | PASS |
| 4 | `n=3` → 字节路径；第 4 字节不动 | PASS |
| 5 | 六种非法参数**在动手之前**就拒绝（lock/clean 均未发生） | PASS |
| 6 | **写入没生效时返回 `CP_EREADBACK`**（上游没有这保证） | PASS |
| 7 | `code_patch_word` 小端落字正确 | PASS |
| 8 | `p_code_patch`（void）成功/失败都通过 diag 反映 | PASS |
| 9 | 读回失败时锁仍释放（临界区平衡） | PASS |

> 组 6 是关键：用"写入被撤销"模拟只读页——这正是上游 `p_code_patch` **发现不了**的失败形态（它会报告成功，钩子却永不生效）。

**ARM 目标编译 + 反汇编实证**

```
clang --target=armv7a-none-eabi -march=armv7a -mthumb -O1 -ffreestanding -nostdlib \
      -fno-builtin -mfloat-abi=soft -mno-unaligned-access -c code_patch.c
  -> 零警告，1,732 B

对齐路径:  b8: 6031        str  r1,[r6]           <=== 单条 32 位写，= nv_store32
半字路径:  c4: 8071        strh r1,[r6,#0x2]      <=== 高半字先
           ce: 8031        strh r1,[r6]           <=== 低半字后（与 fw.c:68 顺序一致）
字节路径:  94: f811 4b01   ldrb r4,[r1],#1
           98: f802 4b01   strb r4,[r2],#1        <=== 循环
锁:        72: movw r0,#0x6468 / 76: movt r0,#0x432   -> 0x04326468  irq_lock
            d0: movw r1,#0x1c30 / d4: movt r1,#0x41b   -> 0x041b1c30  irq_restore
clean:     da: bic  r0,r6,#0x3f                      <=== addr & ~0x3f
           de: movw r4,#0x688c / e2: movt r4,#0x432   -> 0x0432688c  dcache_clean
           e6: movs r1,#0x80                         <=== 0x80
icache:    ea: add.w r0,r4,#0x114                     -> 0x043269a0  icache_invalidate_all
回读:      f2..100: ldrb/cmp 循环
```

⇒ 三条写入路径、四个固件地址、clean 的对齐与长度，**全部在机器码层面确认**。

## S6. 与 `osd_off` / `keyswallow` 的关系（以后如何复用）

| 现状 | 以后 |
|---|---|
| `osd_off.c` 自带 `p_poke8` + `dcache_clean` + `icache_invalidate_all`（`osd_off_install` 内联） | 可换成 `code_patch_word(0x0407F9AA, bw_word)`；**额外得到回读**（现在它自己用 `p_peek32` 比对，等价但分散） |
| `keyswallow.c` 同理，每个站点 4 字节 | 同上 |
| `navanav.c` 的 `wipe_stub` / `unhook` | 同 |

**本轮不动它们**（避免回归）。替换是纯收益：三份内联实现 → 一份带回读、带锁、带对齐策略的实现。
**唯一的注意**：`code_patch_verified` 的读回会把"写不进"变成错误码；现有调用者若不看返回值，行为不变（`p_code_patch` 仍是 void）。

**新发现（值得记一笔）**：`0x04326468` 是跨核自旋锁，所以**现有那三份内联实现其实都没有拿锁**（它们直接 `p_poke8`）。这不是 bug（单次 patch 极小），但 P-1 会同时改站点+槽位两处，拿锁是更稳的做法。

## S7. 接入构建（下一步，未做）

需要三处（**本轮均未执行**，因为会碰 `build_navv4.sh`，那是主会话在改的文件）：

1. `build_navv4.sh` 加 `clang $CF -c code_patch.c -o "$OUT/code_patch.o"`；
2. 把它加进链接行；
3. `plat_gx9.h` 的 "NOT PORTED" 注释里，把 `p_code_patch` 那行改成「已由 `code_patch.c` 提供」。

在此之前，`p1-touch/code_patch.c` 是**未接入**的独立文件——这符合"不改 B/主会话正在改的文件"。

## S8. 真机验证清单（`p_code_patch` 专有）

> 全程只读观测 + 单次可回滚的 4 字节 patch。**必须先在 `FRAMES` 最小、`HOLD` 最短的配置下试。**

| # | 验什么 | 方法 | 期望 | 失败判据 |
|---|---|---|---|---|
| **C1** | **program 段运行期可写**（最重要的未知） | 选一个**不被执行**的 padding 字（如 `0x03E9F0F8`，镜像里是 `FF`），`code_patch_word` 写入 `0xA5A5A5A5`，读回，再写回 `0xFFFFFFFF` | 读回 `0xA5A5A5A5`；`cp_applied=1` | 返回 `CP_EREADBACK` ⇒ 该段只读（或 MMU 按页写保护）**整个 P-1 方案要改道** |
| C2 | 写代码后新指令真的执行 | 在 `0x03E9F0E4` 装 P-1 tramp + 打 B.W，菜单开时点屏 | 触摸被吞（`swallowed` 增长） | 相机仍响应 ⇒ I-cache 本核不够（打开 `CODE_PATCH_ALL_CORE_ICACHE` 重试） |
| C3 | 本核 vs 全核 I-cache | 先在 C2 失败时打开开关重试同一场景 | 打开后生效 | 打开后仍不生效 ⇒ 不是 I-cache 问题，回到 C1 |
| C4 | 回读不误报 | 正常安装后查 `cp_last` | `CP_OK`，`cp_failed=0` | 误报 `CP_EREADBACK` ⇒ `dcache_clean` 长度/对齐需调 |
| C5 | 跨核锁不死锁 | 让 UI 任务持续跑，同时安装 | 安装很快返回，无卡顿 | 卡死/掉帧 ⇒ `irq_lock` 与我们持有的其他锁有嵌套问题 |
| C6 | 回滚 | 把站点 4 字节写回 `7F F2 A7 FC` | 触摸恢复正常 | 恢复不了 ⇒ journal 缺失的代价，需人工重启 |

> **C1 是 P-1 的真前提**：整个项目此前只写过 `0x03E9F098`（loader 槽位，属 program 段）且飞行成功 —— 这是**间接**证据，说明 program 段**至少那一段**可写。但"整段可写"（尤其 `0x03F79462` 站点所在页）**从未被单独验证**。

## S9. 本轮交付边界

| 做了 | 没做 |
|---|---|
| `p_code_patch` 完整实现（3 个入口，逐行对应上游） | 接入 `build_navv4.sh`（会碰主会话文件） |
| host 测试 33 断言全 PASS | 真机任何验证 |
| ARM 目标编译零警告 | program 段可写性实测（C1） |
| 机器码级确认三条写入路径与固件地址 | 把 `osd_off`/`keyswallow` 的内联实现换成它 |
| 发现 `irq_lock` 是跨核自旋锁、GX9 无全核 I-cache | 打开 `CODE_PATCH_ALL_CORE_ICACHE` 的实测 |
