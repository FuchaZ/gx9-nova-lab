# 静态分析（并行线）— 2026-12-14

> 范围：纯静态。不写卡、不刷机、不跑真机、不改源码。
> 镜像：`out/gx9_dec/03_program.bin`（基址 `0x83E80000`，9,895,936 B）、
> `out/gx9_dec/05_postboot1.bin`（基址 `0x847F0000`，4,456,448 B）。
> 链接地址 = 运行时地址 − `0x80000000`（`program` 链接基址 `0x03E80000`，`postboot1` 链接基址 `0x047F0000`）。
> 证据分级：**A** = 逐字节可复验；**B** = 结构吻合（指令形态/调用契约一致，但无符号表佐证）；**C** = 推断。

---

## 0. 四节结论速览

| 节 | 一句话结论 | 级别 |
|---|---|---|
| O17 | `0x84209BC0` 与 `0x84209BDC` **都是 close**（核心 / 幂等包装），README 与 loader 都没写错；`nofile=1` 只说明 `read_card()` 拿不到可引用的文件，`nfail=8` 最可能是「写完读回校验不符」而非「open 失败」 | A（入口语义）/ C（根因排序） |
| P3 | `0x847F8104` **不是** `eglQuerySurface`（它只有 2 个参数）；真正的 4 参数实现在 **`0x847F818C`**，且两者都要求 dpy ∈ {1,2} —— 真机传 `dpy=0` 必然被拒，这才是 `qw=0 qh=0` 的直接原因 | A |
| present | **是**，`bl 0x847F420A` 之后还有写路径：`0x847F3468` 与 `0x847F34AC` 的 `bl 0x847F2ED6` 会把行数据 blit 进同一批 surface 的 buffer | A |
| AF 框 | AF 框绘制（`0x847F2F3E`）走 **2D 硬件引擎**（`0x8480A3C6` → `0x848Dxxxx`），**不读任何 VG 状态**；`nav_vg_state.c` 的 13+4+2 清单与 AF 框消失**无因果关系** | A（调用链）/ B（因果判断） |

---

## 1. O17 — GX9 文件系统语义

### 1.1 四个入口的判定（先回答「哪个是 close」）

README §7 写 `fs_close = 0x84209BC0`，`archive/legacy/port/gx9/loader_gx9.S:70` 与 `archive/legacy/port/gx9/sdk/gx9.h:16` 用 `0x04209BDC`。
**两个都是 close，层次不同，不存在「谁写错」**。

原始字节（`program`，逐字节可复验）：

```
0x84209BC0  10 b5        push {r4, lr}
0x84209BC2  04 46        mov  r4, r0
0x84209BC4  00 79        ldrb r0, [r0, #4]        ; 已打开标志
0x84209BC6  30 b1        cbz  r0, 0x84209BD6
0x84209BC8  60 69        ldr  r0, [r4, #0x14]     ; 底层句柄
0x84209BCA  00 21        movs r1, #0
0x84209BCC  6e f7 33 fe  bl   0x84178836         ; 底层 close
0x84209BD0  00 20        movs r0, #0
0x84209BD2  20 71        strb r0, [r4, #4]        ; 清「已打开」
0x84209BD4  10 bd        pop  {r4, pc}
0x84209BD6  77 48        ldr  r0, [pc, #0x1dc]    ; lit@0x84209DB4 = 0x80000001
0x84209BD8  00 1d        adds r0, r0, #4          ; → 0x80000005（未打开）
0x84209BDA  10 bd        pop  {r4, pc}
0x84209BDC  10 b5        push {r4, lr}            ; ← 包装入口
0x84209BDE  01 79        ldrb r1, [r0, #4]
0x84209BE0  09 b1        cbz  r1, 0x84209BE6
0x84209BE2  ff f7 ed ff  bl   0x84209BC0         ; 调核心
0x84209BE6  00 20        movs r0, #0
0x84209BE8  10 bd        pop  {r4, pc}
0x84209BEA  1f b5        push {r0-r4, lr}         ; ← fs_read 起点
```

| 名称 | 地址 | 判定 | 返回值 | 级别 |
|---|---|---|---|---|
| **fs_close（核心）** | `0x84209BC0` | 查 `[f+4]` → 取 `[f+0x14]` 调 `0x84178836` → 清 `[f+4]` | 成功 `0`；未打开 `0x80000005` | A |
| **fs_close（包装）** | `0x84209BDC` | 先查 `[f+4]`，为 0 直接返回；否则调核心，**无条件返回 0** | 恒 `0` | A |
| `0x84209BD6` | — | **不是函数入口**：它是核心 close 的「未打开」分支返回点（`cbz` 目标）。直接 `bl` 它会 `pop {r4,pc}` 而无对应 `push`，破坏栈 | — | A |

> 结论：`loader_gx9.S` / `gx9.h` 用的 `0x04209BDC` 是**包装**（幂等、错误被吞掉、恒返回 0），
> README/地址表写的 `0x84209BC0` 是**核心**（未打开时报 `0x80000005`）。
> 对 `plat_gx9.c`（`fs_close(&f)` 不检查返回值）两者行为等价；
> 对任何**检查返回值**的调用者，只有包装才保证「未打开不报错」。

### 1.2 fs_open：mode 与 access 的真实语义

`0x84209A2C` 序言 `2d e9 f0 47 86 b0`（`push.w {r4-r8,sb,sl,lr}` + `sub sp,#0x18`），
参数 `r0 = fs_file*`、`r1 = path`、`r2 = mode`、`r3 = access`。

**mode 先被映射到 `r7`，再作为底层 `opens` 的第 5 个参数：**

```
0x84209A3E  82 b3        cbz  r2, 0x84209AA2   ; mode 0
0x84209A40  01 2a        cmp  r2, #1
0x84209A42  32 d0        beq  0x84209AAA       ; mode 1
0x84209A44  02 2a        cmp  r2, #2
0x84209A46  32 d0        beq  0x84209AAE       ; mode 2
0x84209A48  03 2a        cmp  r2, #3
0x84209A4A  24 d1        bne  0x84209A96       ; 其它 → 0x80000001
0x84209A4C  03 27        movs r7, #3           ; mode 3
```

底层 `0x84178700` 把 mode 翻成 open 标志位（`0x84178754` 起）：

```
0x84178754  40 f2 00 41  movw r1, #0x400
0x84178758  57 b1        cbz  r7, 0x84178770    ; mode 0 → r4 = 0x400
0x8417875A  01 2f        cmp  r7, #1
0x8417875C  08 d0        beq  0x84178770       ; mode 1 → r4 = 0x400（与 mode 0 相同）
0x8417875E  03 2f        cmp  r7, #3
0x84178760  08 d0        beq  0x84178774       ; mode 3 → r4 = 0x200
0x84178762  04 2f        cmp  r7, #4
0x84178764  0b d1        bne  0x8417877E       ; mode 2 → r4 保持 0
0x8417877A  40 f2 00 14  movw r4, #0x100        ; mode 4 → 0x100
```

| mode | 底层 open 标志 | 语义 | 证据 |
|---|---|---|---|
| 0 | `0x400` | create（**与 mode 1 完全同码**） | `0x84178770` |
| 1 | `0x400` | create / 截断 | 同上 |
| 2 | `0x000` | 只读打开 | `0x8417877E` |
| 3 | `0x200` | 定位写（官方 `0x840E594A` 用） | `0x84178774` |

**mode=1 是否截断 —— 是，且是「create 失败再 truncate」两步式**：

```
0x841787B2  a0 f5 24 41  sub.w r1, r0, #0xa500
0x841787B6  06 39        subs r1, #6               ; r0 == 0xA406 ?
0x841787B8  01 d1        bne  0x841787C0
0x841787BA  01 2f        cmp  r7, #1               ; 只有 mode == 1
0x841787BC  06 d0        beq  0x841787CE
0x841787CE  45 f4 00 63  orr  r3, r5, #0x800       ; ★ 加 0x800 重试（truncate）
0x841787D2  01 e0        b    0x841787D8
0x841787D8  01 ac        add  r4, sp, #4
0x841787DA  33 43        orrs r3, r6
0x841787DC  07 cc        ldm  r4!, {r0, r1, r2}
0x841787DE  21 f7 61 fc  bl   0x8409a0a4          ; 重新 open
```

这解释了 `PAYLOAD-RULES` rule 8 的真机实测（`fs_open(mode=1)` 会清空旧内容）：
底层先按 create 打开，遇 `0xA406`（已存在）时**只对 mode 1** 追加 `0x800` 重试 —— 结构上是 O_TRUNC。
级别 **B**（标志位含义未追到 FAT 层 `0x84099F08` 内部；rule 8 的真机实测把它抬到 A 级行为事实）。

**access 决定「读/写权限字节」，不是 open 标志：**

```
0x84209A4E  4b b3        cbz  r3, 0x84209AA4     ; access 0
0x84209A50  01 2b        cmp  r3, #1
0x84209A52  33 d0        beq  0x84209ABC       ; access 1
0x84209A54  02 2b        cmp  r3, #2
0x84209A56  1e d1        bne  0x84209A96       ; 其它 → 0x80000001
0x84209A58  01 26        movs r6, #1           ; access 2: r6=1
0x84209A5A  98 46        mov  r8, r3           ;          r8=2
0x84209A5C  01 25        movs r5, #1           ;          r5=1
0x84209AB2  4f f0 00 08  mov.w r8, #0          ; access 0: r8=0
0x84209AB6  01 26        movs r6, #1           ;          r6=1
0x84209AB8  45 46        mov  r5, r8           ;          r5=0
0x84209ABC  00 26        movs r6, #0           ; access 1: r6=0
0x84209ABE  4f f0 01 08  mov.w r8, #1          ;          r8=1
0x84209AC2  cb e7        b    0x84209A5C        ;          r5=1
```

| access | `[f+5]` 读权限 | `[f+6]` 写权限 | 底层 flags 位 |
|---|---|---|---|
| 0 | 1 | 0 | `0x1` |
| 1 | 0 | 1 | `0x2` |
| 2 | 1 | 1 | `0x4` |

成功路径（`0x84209AE4`）写入结构：`[f+0]=vtable 0x04622098`、`[f+0x14]=句柄`、
`[f+4]=1`（已打开）、`[f+5]=r6`、`[f+6]=r5`、`[f+7]=1`、`[f+8]=0`、`[f+0xc]=[f+0x10]=0`、`[f+0x18]=0`。
`fs_file` 在 `gx9.h:11` 是 `u8 raw[0x20]` —— 最大写偏移 `0x18`，**不越界**。

**错误码族**（基址 literal `0x84209DB4 = 0x80000001`）：

| 返回 | 触发 | 证据 |
|---|---|---|
| `0x80000002` | `path == NULL` | `0x84209A3A` / `0x84209A9C` |
| `0x80000001` | mode/access 越界 | `0x84209A96` |
| `0x8000000F` | 路径解析失败（`0x840E59BC` 返回负）或未分类底层错误 | `0x84209AE0` |
| `0x80000011` | 底层 `0xA503` | `0x84209A8A` |
| `0x80000012` | 底层 `0xA404` | `0x84209AC4` |
| `0x80000013` | 底层 `0xA409` | `0x84209AD2` |

**路径解析 `0x840E59BC` 只接受驱动器名 `a` 或 `b`**（小写化后与 `0x840E5D38`="a"、
`0x840E5D3C`="b" 比较）：

```
0x840E5D38  61 00 00 00    ; "a"
0x840E5D3C  62 00 00 00    ; "b"
0x840E59D6  03 2a        cmp  r2, #3          ; 驱动器名长度必须 ≤ 3
0x840E5A08  41 f2 58 e8  blx  0x84326abc       ; strcmp(小写名, "a")
0x840E5A12  41 f2 54 e8  blx  0x84326abc       ; strcmp(小写名, "b")
```

`NAV_STORE_PATH = "a:\\NOVAUI.CFG"`（`nav_store.h:61`）的驱动器名是 `a`，**格式合法**。

### 1.3 fs_read / fs_write：返回值与短读语义

```
0x84209BEA  1f b5        push {r0-r4, lr}
0x84209BEC  03 79        ldrb r3, [r0, #4]     ; 已打开?
0x84209BEE  9b b1        cbz  r3, 0x84209C18   ; → 0x80000005
0x84209BF0  43 79        ldrb r3, [r0, #5]     ; ★ 读权限
0x84209BF2  a3 b1        cbz  r3, 0x84209C1E   ; → 0x80000006
0x84209BF4  03 7e        ldrb r3, [r0, #0x18]  ; append 标志
0x84209BF6  1b b1        cbz  r3, 0x84209C00
0x84209BF8  01 23        movs r3, #1
0x84209BFA  8d f8 0c 30  strb.w r3, [sp, #0xc]
0x84209BFE  03 ab        add  r3, sp, #0xc
0x84209C00  00 24        movs r4, #0
0x84209C02  cd e9 00 43  strd r4, r3, [sp]
0x84209C06  40 69        ldr  r0, [r0, #0x14]  ; 底层句柄
0x84209C08  02 ab        add  r3, sp, #8       ; &out_bytes
0x84209C0A  6e f7 8d fe  bl   0x84178928        ; 底层 read
0x84209C0E  48 b1        cbz  r0, 0x84209C24
0x84209C10  68 48        ldr  r0, [pc, #0x1a0] ; 0x80000001
0x84209C12  0a 30        adds r0, #0xa         ; → 0x8000000B
0x84209C24  02 98        ldr  r0, [sp, #8]     ; ★ 成功 = 实际字节数
```

```
0x84209C28  1f b5        push {r0-r4, lr}
0x84209C2A  03 79        ldrb r3, [r0, #4]
0x84209C2C  93 b1        cbz  r3, 0x84209C54   ; → 0x80000005
0x84209C2E  83 79        ldrb r3, [r0, #6]     ; ★ 写权限
0x84209C30  9b b1        cbz  r3, 0x84209C5A   ; → 0x80000006
0x84209C32  03 7e        ldrb r3, [r0, #0x18]  ; append
0x84209C48  6e f7 cf fe  bl   0x841789ea        ; 底层 write
0x84209C4C  40 b1        cbz  r0, 0x84209C60
0x84209C4E  59 48        ldr  r0, [pc, #0x164] ; 0x80000001
0x84209C50  0b 30        adds r0, #0xb         ; → 0x8000000C
0x84209C60  02 98        ldr  r0, [sp, #8]     ; ★ 成功 = 实际写入字节数
```

| 调用 | 成功 | EOF | 失败 |
|---|---|---|---|
| `fs_read(f, buf, len)` | 实际读到的字节数（可 < len，**短读合法**） | `0` | `0x8000000B`（int 为负） |
| `fs_write(f, buf, len)` | 实际写入的字节数（可 < len） | — | `0x8000000C`（int 为负） |

**短读是合法的**：`fs_read` 原样返回底层 `[sp+8]`，不做「读满或报错」的循环。
`nav_store.c:149` 的 `read_card()` 用 `guard < 8u` 最多 8 轮补齐 —— 对 1 KiB 上限够用，
但**若底层每轮只回 1 字节，最多只能读到 8 字节且不报错**（静默截断，不是 `nofile`）。

**close 是否必需**：是。`[f+4]` 与 `[f+0x14]` 只有核心 close（`0x84209BC0`）会清/释放；
包装（`0x84209BDC`）在 `[f+4]==0` 时不会调用底层。`plat_gx9.c` 的 `p_fopen` 复用同一个 `g_stream`，
每次 `p_fopen` 会先 `fs_close` 旧句柄 —— 这里用包装是安全的（未打开时不重复关）。

### 1.4 `nofile=1` / `nfail=8` 的根因排序

**先纠正一处事实**：任务描述里的 `nofile=1 nfail=8 npend=1` 是 **2026-12-13** 的日志
（`docs/open-issues.md:21` 记的就是这一组）。**今天（12-14）的日志是另一组**：

```
out/card-fhook-20261214/LOG-A-1214-1225.txt:5
  ... nsave=0 nfail=0 npend=0 nofile=1 ...
```

即今天**一次写都没发生**（`nsave=0`、`npend=0`），`nofile=1` 是唯一的异常。
所以两组数要分开解释。

`nav_store.c` 的统计口径（`nav_store_stats[5]`，`nav_store.c:55`）：

| 字段 | 索引 | 何时 ++ |
|---|---|---|
| `nsave` | `[2]` | `save()` 全部校验通过（`nav_store.c:298`） |
| `nfail` | `[3]` | `read_card < 0`（:288）、`build` 失败（:289）、`nn` 越界（:290）、`p_file_write != nn`（:291）、**读回不符**（:294/:296） |
| `nofile` | `[1]` | `load()` 里 `read_card != 1`（:233） |

`read_card` 只有三种「不是 1」的结果（`nav_store.c:139-163`）：
`0` = `p_fopen` 失败；`-1` = 文件大于 1024 B；`-2` = `p_fread` 返回负。

**卡上 `NOVAUI.CFG` 是 54 字节**（`archive/docs/operations/firmware-identity.md:85`），
内容正是本模块的五个键：

```ini
LANG_IDX=1
MENU_STYLE=0
S9_GUIDE=1
ACCENT=1
LUT_IDX=1
```

`11+13+11+9+10 = 54` ✓ —— **文件格式完全正确，说明历史上至少有一次写入成功过**。
因此 `-1`（超 1 KiB）可直接排除。

**`nofile=1` 的可能根因（按可能性排序）：**

| # | 假设 | 支持 | 反对 | 可验证判据 | 级别 |
|---|---|---|---|---|---|
| 1 | **`fs_open(path,2,0)` 失败**（`p_fopen` 返回 −1 → `read_card` 返回 0） | 文件明明存在（54 B）却打不开；`nofile` 与 `nfail` 同趟出现，指向同一入口 | `NOVAUI.LUT` 用同一 `a:\` 前缀且能写 | 在 `p_fopen` 失败处记录 `fs_open` 的返回码：`0x8000000F`=路径/设备，`0x80000011`=`0xA503`，`0x80000012`=`0xA404`，`0x80000013`=`0xA409` | C |
| 2 | **`p_fread` 返回负**（`0x8000000B` → `read_card` 返回 −2） | `fs_read` 失败时返回 `0x8000000B`，`k < 0` 命中 | 同一次上机 `NOVAUI.LUT` 的读回校验能过 | 在 `p_fread` 处记录 `fs_read` 返回码 | C |
| 3 | 文件被别的模块写成 > 1024 B | — | 清单实测 54 B | `p_fsize` 或卡上直接看大小 | A（已排除） |

**`nfail=8`（12-13）的可能根因（按可能性排序）：**

| # | 假设 | 支持 | 反对 | 可验证判据 | 级别 |
|---|---|---|---|---|---|
| 1 | **读回校验不符**（`nav_store.c:294/296`）：`p_file_write` 返回 54（声称成功），但立即 `read_card` 读到**旧内容**；`nold == nn == 54`，逐字节比较失败 | 代码注释自己写了「this card filesystem has no fsync, so a short write can still report success」（`nav_lut.c:532-534`）；写→关→立刻重开读，目录项/簇可能还没落盘 | `NOVAUI.LUT` 的同样读回校验能过 | 把 `stats[3]++` 拆成 5 个计数器（`read_card<0` / `build` / `write!=nn` / `nold!=nn` / 字节不符），上机看落在哪个 | C |
| 2 | **`p_file_write` 返回值 ≠ nn**（`nav_store.c:291`）：底层 `fs_write` 短写或返回 `0x8000000C` | `fs_write` 返回的是**实际写入字节数**，不是「成功/失败」；短写不报错 | 54 B 很小，一次写完概率高 | 记录 `fs_write` 的原始返回值 | C |
| 3 | **`fs_open(mode=1, access=1)` 失败**：create→truncate 两步在「文件已存在」时走 `0x800` 重试，若重试仍失败则 `p_file_write` 返回 −1 | `0x841787CE` 的重试路径是独立分支，未在真机验证过 | `NOVAUI.LUT` 也用 `(1,1)` 且写成功 | **最干净的二分**：把卡上 `NOVAUI.CFG` **删掉**再上机让 store 写一次。成功 ⇒ 失败点在「已存在文件的 truncate 重试」；仍失败 ⇒ 与文件存在性无关 | C |
| 4 | `build()` 缓冲溢出（`nav_store.c:211/219`） | — | 5 个键共 ~60 B，远小于 1024 | 记录 `build` 返回 −1 的次数 | A（已排除） |

**关键对照（这条最有信息量）**：同一个 `p_file_write`（`plat_gx9.c:53-60`，`fs_open(1,1)`→`fs_write`→`fs_close`）
对 `a:\NOVAUI.LUT` 成功、对 `a:\NOVAUI.CFG` 失败。
两者**唯一的结构差异**是「目标文件当时是否已存在」：
`NOVAUI.LUT` 首次写时是新建（走 create 成功路径），`NOVAUI.CFG` 已存在 54 B（走 `0xA406`→`0x800` 重试）。
这把假设 3 的权重抬高到与假设 1 并列。

### 1.5 本节结论

- `0x84209BC0` = close 核心，`0x84209BDC` = close 幂等包装，**两者都正确**；`0x84209BD6` 不是入口。
- `mode=1` 与 `mode=0` 在底层**同码**（`0x400`），都是 create；已存在时**仅 mode 1** 追加 `0x800` 重试（truncate）。
- `fs_read` 成功返回**实际字节数**（短读合法，`0` = EOF），失败返回 `0x8000000B`；`fs_write` 成功返回**实际写入字节数**，失败返回 `0x8000000C`。
- `close` 必需；包装版对「未打开」是安全的空操作。
- `nofile=1` = `read_card != 1`；卡上文件 54 B 已排除「过大」，剩下「open 失败」与「read 失败」两条。
- `nfail=8` 最可能是**读回校验**或**写返回值**，其次是「已存在文件 truncate 重试失败」；用「删卡上文件再写」的二分实验可以一次性区分。

---

## 2. P3 — `eglQuerySurface`

### 2.1 `0x847F8104` 不是 eglQuerySurface

`0x847F8104` 的序言与全部参数使用（`postboot1`，逐字节）：

```
0x847F8104  2d e9 f0 47  push.w {r4-r8, sb, sl, lr}
0x847F8108  7c 4e        ldr  r6, [pc, #0x1f0]   ; lit@0x847F82FC = 0x07E67774
0x847F810A  88 46        mov  r8, r1             ; ★ r1 = 一个对象指针
0x847F810C  05 46        mov  r5, r0             ; ★ r0 = 1 或 2
0x847F810E  fe f7 16 fe  bl   0x847F6D3E         ; 取 EGL 线程状态
0x847F8112  04 00        movs r4, r0
0x847F8114  2b d0        beq  0x847F816E
0x847F8116  01 2d        cmp  r5, #1
0x847F8118  04 d0        beq  0x847F8124
0x847F811A  02 2d        cmp  r5, #2
0x847F811C  02 d0        beq  0x847F8124
0x847F811E  43 f2 08 00  movw r0, #0x3008       ; EGL_BAD_DISPLAY
0x847F8122  20 e0        b    0x847F8166
0x847F8124  29 46        mov  r1, r5
0x847F8126  30 46        mov  r0, r6
0x847F8128  02 f0 e2 fa  bl   0x847FA6F0         ; 按 index 查 display 对象
0x847F812C  05 00        movs r5, r0
0x847F812E  18 d0        beq  0x847F8162
0x847F8130  28 69        ldr  r0, [r5, #0x10]
0x847F8132  b0 b1        cbz  r0, 0x847F8162
0x847F8134  05 f1 18 00  add.w r0, r5, #0x18
0x847F8138  41 46        mov  r1, r8
0x847F813A  81 46        mov  sb, r0
0x847F813C  2a f0 3e fd  bl   0x84822BBC        ; 在 display+0x18 的表里查 r8
0x847F8140  43 f2 0d 07  movw r7, #0x300d       ; EGL_BAD_SURFACE
0x847F8144  88 b1        cbz  r0, 0x847F816A
0x847F8146  40 46        mov  r0, r8
0x847F8148  af f3 00 80  nop.w
0x847F814C  06 00        movs r6, r0
0x847F814E  0c d0        beq  0x847F816A
0x847F8150  41 46        mov  r1, r8
0x847F8152  48 46        mov  r0, sb
0x847F8154  2a f0 3c fd  bl   0x84822BD0        ; 从表中摘除
0x847F8158  30 46        mov  r0, r6
0x847F815A  31 f0 8d f8  bl   0x84829278
0x847F815E  38 b1        cbz  r0, 0x847F8170
```

**形态**：2 个参数（`r0` = display 索引，必须 1 或 2；`r1` = 对象指针），返回 `1/0`，
错误码 `0x3008`(BAD_DISPLAY) / `0x3001`(NOT_INITIALIZED) / `0x300D`(BAD_SURFACE)。
行为是「查 display → 查对象是否属于它 → 从表里摘除 → 释放」。

**判定：这是 `eglDestroySurface(dpy, surf)` 一类的销毁入口，不是查询入口。级别 B**
（错误码与表操作吻合，但没有导出符号表可对名）。

### 2.2 真正的 eglQuerySurface = `0x847F818C`

紧邻其后的 `0x847F818C` 是**四参数**函数：

```
0x847F818C  2d e9 f0 47  push.w {r4-r8, sb, sl, lr}
0x847F8190  5a 4f        ldr  r7, [pc, #0x168]   ; 0x07E67774
0x847F8192  1c 46        mov  r4, r3             ; ★ r3 = EGLint* value
0x847F8194  90 46        mov  r8, r2             ; ★ r2 = attribute
0x847F8196  89 46        mov  sb, r1             ; ★ r1 = surface
0x847F8198  06 46        mov  r6, r0             ; ★ r0 = dpy
0x847F819A  fe f7 d0 fd  bl   0x847F6D3E
0x847F819E  05 00        movs r5, r0
0x847F81A0  75 d0        beq  0x847F828E
0x847F81A2  01 2e        cmp  r6, #1
0x847F81A4  04 d0        beq  0x847F81B0
0x847F81A6  02 2e        cmp  r6, #2
0x847F81A8  02 d0        beq  0x847F81B0
0x847F81AA  43 f2 08 00  movw r0, #0x3008       ; ★ dpy 必须是 1 或 2
0x847F81AE  3e e0        b    0x847F822E
0x847F81BE  9c b3        cbz  r4, 0x847F8228       ; value == NULL
0x847F8228  03 e0        b    0x847F8232
0x847F8232  43 f2 0c 00  movw r0, #0x300c       ; EGL_BAD_PARAMETER
```

**属性分发表**（`r1` = attribute）：

```
0x847F820A  43 f2 57 03  movw r3, #0x3057       ; EGL_WIDTH
0x847F8214  60 d0        beq  0x847F82D8
0x847F82D8  00 6b        ldr  r0, [r0, #0x30]    ; → [surface + 0x30]
0x847F82DA  20 60        str  r0, [r4]           ; *value = 它

0x847F8218  a8 f5 40 51  sub.w r1, r8, #0x3000
0x847F821C  28 39        subs r1, #0x28          ; r8 == 0x3028 ?
0x847F821E  59 d0        beq  0x847F82D4
0x847F8220  2e 29        cmp  r1, #0x2e          ; r8 == 0x3056（EGL_HEIGHT）
0x847F8222  4d d1        bne  0x847F82C0
0x847F8224  5d e0        b    0x847F82E2
0x847F82E2  c0 6a        ldr  r0, [r0, #0x2c]    ; → [surface + 0x2c]
```

| attribute | 常量 | 读的字段 | 证据 |
|---|---|---|---|
| `0x3057` | **EGL_WIDTH** | `[surface+0x30]` | `0x847F820A` → `0x847F82D8` |
| `0x3056` | **EGL_HEIGHT** | `[surface+0x2c]` | `0x847F8220` → `0x847F82E2` |
| `0x3081` | EGL_HORIZONTAL_RESOLUTION | `[surface+0x3c]` | `0x847F81FC` → `0x847F82EE` |
| `0x3090` | EGL_SWAP_BEHAVIOR | `[surface+0x54]` | `0x847F81EE` → `0x847F830C` |
| `0x3028` | （内部） | `[surface+0x28]` | `0x847F821E` → `0x847F82D4` |

**判定：`0x847F818C` 是 `eglQuerySurface(dpy, surface, attribute, value)`。级别 A**
（四参数 + EGL 属性常量 + `str [r4]` + `EGL_BAD_ATTRIBUTE 0x3004` 全部逐字节可复验）。

### 2.3 为什么真机 `qw=0 qh=0` —— 两层原因叠加

`navanav.c:473` 声明了 `u32 qw, qh;` 并调用 `S5_GX9_EGL_QUERY_SURFACE`（`s5_fw_api_gx9.h:67` = `0x847F8104`）。

| 层 | 事实 | 后果 |
|---|---|---|
| **① 地址错** | 调的是 `0x847F8104`（2 参数），传 `(dpy=0, surf, attr, &val)`。函数只读 `r0`/`r1`，`r2`/`r3` 被忽略 | `r0=0` 不在 {1,2} → 写 `EGL_BAD_DISPLAY 0x3008` 到 `[state+4]`，`*value` 一次都没写 → `qw/qh` 保持初值 0 |
| **② dpy 错** | 即使改到 `0x847F818C`，`0x847F81A2` 仍要求 `dpy ∈ {1,2}` | 传 `dpy=0` 依然被拒（同样 `0x3008`） |

**所以「dpy 取值错」和「地址错」同时成立，不是二选一**；「该实现不填」不成立 ——
`0x847F818C` 在属性命中时会 `str r0,[r4]`，只是没走到。

**修正后的调用**：

```c
/* dpy 必须 1 或 2；attr 用 0x3057 / 0x3056 */
u32 w = 0, h = 0;
eglQuerySurface(1, surf, 0x3057, (i32 *)&w);
eglQuerySurface(1, surf, 0x3056, (i32 *)&h);
```

**验证判据**：在日志里同时记录**两次调用的返回值**与 `w/h`。
- 返回 `1` 且 `w>0` ⇒ 完全修复；
- 返回 `0` 且 `w==0` ⇒ 读 `[state+4]`（`0x847F6D3E` 返回值 + 4）看是 `0x3008`（dpy）还是 `0x300D`（surface 不属于该 dpy）；
- 返回 `1` 但 `w==0` ⇒ surface 的 `+0x30` 本身没被填，属于实现层问题（此时才轮到「不填」假设）。

### 2.4 与 `0x847F99E8` / `0x847F995E` 的关系

| 地址 | 参数 | 返回 | 判定 | 证据 | 级别 |
|---|---|---|---|---|---|
| `0x847F99E8` | `(void)` | 当前 context（取 `[ctx+0x14]`） | **eglGetCurrentContext** | `10 b5` 序言；按 `[state+8]` 分派 `0x30A0→[state+0xc]`、`0x30A1→[state+0x10]`、`0x30A2→[state+0x14]`；失败写 `0x3008` | A |
| `0x847F995E` | `(readdraw)` | 当前 surface | **eglGetCurrentSurface** | `2d e9 f0 41` 序言；`cmp r5,#0x305a`(EGL_READ) / `#0x3059`(EGL_DRAW)，非法写 `0x300c`；按 `[state+8]` 分派后取 `[state+0x30]/[state+0x24]`（`0x30A0`）、`[state+0x34]/[state+0x28]`（`0x30A1`） | A |
| `0x847F8104` | `(dpy, surf)` | `1/0` | **不是 query**；销毁类 | 见 §2.1 | B |
| `0x847F818C` | `(dpy, surf, attr, val*)` | `1/0` | **eglQuerySurface** | 见 §2.2 | A |

三者共享同一个 EGL 线程状态取用入口 `0x847F6D3E`（`ldr r0,[0x07E67774]`，惰性初始化后返回 `+0x1c`），
错误码写在 `[state+4]`。**`0x847F99E8` / `0x847F995E` 的地址是对的**，只有 `0x847F8104` 用错了。

### 2.5 不依赖 querySurface 的尺寸来源（判据）

真机日志已给出两组几何，**都不需要 EGL**：

```
LOG-A-1214-1225.txt:2  rec=0x07F98198 ... w=1280 h=720 stride=5120 front=0x09DB0800 back=0x09A2C800
LOG-A-1214-1225.txt:3  ... panelw=864
LOG-A-1214-1225.txt:8  PL0 out=0 sel=6 addr=0x19A2C800 sq=0x00000050 w=864 h=480
```

| 来源 | 字段 | 值 | 用途 |
|---|---|---|---|
| record | `w` / `h` / `stride` | 1280 / 720 / 5120（= 1280×4） | **scan-out buffer 几何**：写整块时用；`stride` 是行字节数 |
| record | `front` / `back` | `0x09DB0800` / `0x09A2C800` | 双缓冲地址 |
| 日志 | `panelw` | 864 | **可见面板宽度** |
| 日志 | `PL0.w/h` | 864 / 480 | 可见区域（plane 0） |

**判据**：NOVA 的可见窗口是 **864×480**（panelw / PL0），而 scan-out buffer 是 **1280×720 stride 5120**。
两者不等 —— 用 `record.w/h` 直接当「屏幕尺寸」会把 720 宽的窗口画到 1280 的 buffer 上，
横向多出 416 px。**尺寸来源必须区分「buffer 几何」与「可见几何」**，这一点比 querySurface 更重要。

---

## 3. present 函数体是否二次写 front

### 3.1 函数边界

`present` 体 = `0x847F32A0 .. 0x847F34FE`（链接 `0x047F32A0..0x047F34FE`）：

```
0x847F32A0  2d e9 f0 4f  push.w {r4-r8, sb, sl, fp, lr}
0x847F32AA  8d b0        sub  sp, #0x34
0x847F32AC  9a f4 36 f0  bl   0x8408D31C        ; 关中断/锁
0x847F32B2  9a f4 2f f0  bl   0x8408D314
0x847F32B6  df f8 ec 81  ldr.w r8, [pc, #0x1ec] ; lit@0x847F34A4 = 0x07DF53D0
```

`0x07DF53D0` 是 present 的全局状态：`[+1]`、`[+6]`、`[+8]`、`[+0xb]`、`[+0x14]`、`[+0x20]` 等被读写。

### 3.2 `bl 0x847F420A` 的三个站点与它们之间的绘制

| 站点 | 指令 | 参数 | 之后发生什么 |
|---|---|---|---|
| ① | `0x847F3314  bl 0x847F420A` | `r0 = 0x07F981C8+0x80 = 0x07F98248` | `0x847F3320 bl 0x847F40C4(1)`；`0x847F3328 bl 0x847F420A(0x07F98280)`（条件 `[r8+0x20]+1 != 0`） |
| ② | `0x847F3454  bl 0x847F420A` | `r0 = 0x07F98248` | **`0x847F3468 bl 0x847F2ED6(0x07F98248, [r8+0xc], [sb+4])`** ← 写路径 |
| ③ | `0x847F3490  bl 0x847F420A` | `r0 = [sp+0x2c] = 0x07F98280` | **`0x847F34AC bl 0x847F2ED6(...)`** ← 写路径 |

`0x847F420A` 本体（`0x847F420A..0x847F4222`）：

```
0x847F420A  38 b5        push {r3, r4, r5, lr}
0x847F420C  04 46        mov  r4, r0
0x847F420E  69 46        mov  r1, sp
0x847F4210  00 20        movs r0, #0
0x847F4212  00 90        str  r0, [sp]
0x847F4214  e0 6a        ldr  r0, [r4, #0x2c]   ; buffer 描述
0x847F4216  40 68        ldr  r0, [r0, #4]
0x847F4218  16 f0 13 f9  bl   0x8480A442        ; 等待/提交（结果写 [sp]）
0x847F421C  e1 6a        ldr  r1, [r4, #0x2c]
0x847F421E  00 98        ldr  r0, [sp]
0x847F4220  c8 81        strh r0, [r1, #0xe]    ; 清 desc+0xe
0x847F4222  38 bd        pop  {r3, r4, r5, pc}
```

**它不写像素**：只取 `[desc+0x2c]→[+4]` 调 `0x8480A442`，再把 `[desc+0xe]`（u16）清零。
形态是「等待上一次 flip 完成 + 清 busy 标志」。

`0x847F2ED6` 本体（`0x847F2ED6..0x847F2F38`）**才是写像素的**：

```
0x847F2ED6  2d e9 f0 4f  push.w {r4-r8, sb, sl, fp, lr}
0x847F2EE0  05 46        mov  r5, r0            ; 目标 surface 描述
0x847F2EE4  1e 46        mov  r6, r3            ; 源偏移数组
0x847F2EEC  91 46        mov  sb, r2            ; 行数
0x847F2F00  05 a9        add  r1, sp, #0x14
0x847F2F02  01 f0 ed f8  bl   0x847F40E0
0x847F2F16  cd f8 00 b0  str.w fp, [sp]          ; fp = 0x0406EB1D（常量参数）
0x847F2F1A  56 f8 24 10  ldr.w r1, [r6, r4, lsl #2]
0x847F2F1E  e8 6a        ldr  r0, [r5, #0x2c]   ; ★ 目标 buffer
0x847F2F22  01 fb 08 22  mla  r2, r1, r8, r2     ; 偏移 = src[i]*stride + base
0x847F2F26  83 89        ldrh r3, [r0, #0xc]
0x847F2F2E  6c f4 3b f6  bl   0x8405FBA8        ; ★ 真正的行 blit
0x847F2F32  64 1c        adds r4, r4, #1
0x847F2F34  4c 45        cmp  r4, sb
0x847F2F36  ee d3        blo  0x847F2F16
```

### 3.3 结论

**是 —— `bl 0x847F420A` 之后确实还有写 front 的路径，而且是同一个 surface。**

- **写的是哪个 buffer**：`0x847F2ED6` 的目标是 `[r5+0x2c]` 指向的 buffer，`r5` 就是传给 `0x847F420A` 的同一个 surface 描述符（`0x07F98248` 或 `0x07F98280`）。
- **条件**：
  - surface A 的绘制在 `0x847F342E: ldrb r0,[fp]` → `cmp r0,#1` 成立、且 `0x847F3446: ldrb r0,[sl]` 非零时执行（`sl = 0x07DF53D0+0x14`）；
  - surface B 的绘制在 `0x847F346E: ldrb r0,[r4,#1]` → `cmp r0,#1` 成立、且 `0x847F3484: ldrb r0,[sl,#1]` 非零时执行。
- **顺序是「先提交/等待，再绘制」**：`0x847F420A` 是 flip 完成等待，`0x847F2ED6` 才是本帧的合成。所以 FHOOK 若挂在 `0x847F3454` **之前**，固件随后仍会用 `0x847F2ED6` 把内容写进同一 surface —— 这正是「FHOOK 仍闪」的结构原因。
- **级别 A**（函数边界、参数、blit 目标寄存器全部逐字节可复验）。

### 3.4 对 FHOOK 退路的判据

| 退路 | 依据 | 风险 |
|---|---|---|
| **挂在 `0x847F34C8`（`bl 0x847F4250`，最后同步）之后** | `0x847F34C8` 之后到 `0x847F34FE` 只有 `[r8+6]=1`、`r5\|=r6`、`[r8+8]=0` 与返回，**没有任何 `bl 0x847F2ED6`** | 需要在返回前插入，跳板空间比 `0x847F3454` 紧 |
| **挂在 `0x847F2ED6` 入口**（合成函数本身） | 它是唯一把行数据写进 surface buffer 的出口（`0x847F2F2E` 的 `0x8405FBA8`） | 每帧被调 2 次（A/B 各一），钩子要幂等 |
| **第二 OSD 平面** | 与 present 的 surface A/B 无关；日志里 `PL1/PL2/PL3` 全 0（未使用） | 需要单独配置平面寄存器，且要与 `osd_off.c` 的既有开关协调 |
| 挂在 `0x847F3454` 之前（现状） | — | **必然被 `0x847F3468` 的 blit 覆盖** |

---

## 4. AF 框绘制依赖的 VG 状态

### 4.1 入口与调用链

`0x847F344C` 的 `bl 0x847F2F3E` 就是 AF 框绘制（条件：`0x847F3446 ldrb r0,[sl]` 非零，`sl = 0x07DF53D0+0x14`）。

`0x847F2F3E..0x847F3096` 的**全部**外部调用：

| 站点 | 目标 | 作用 | 证据 |
|---|---|---|---|
| `0x847F2F74` | `0x841D1758` | float→int（负值截断/饱和） | `vmov s0,r0` / `ubfx r1,r0,#0x17,#8` / `vcmpe` |
| `0x847F2FA6` | `0x841D16E4` | float→int（带 `0x3F800000` 饱和） | 同上 |
| `0x847F2FD2` | `0x841D1758` | 同上 | — |
| `0x847F3002` | `0x841D16E4` | 同上 | — |
| `0x847F3036` | `0x8480A3C6` | **2D 矩形合成** | 见 §4.2 |
| `0x847F3064` | `0x8480A3C6` | 同上 | — |
| `0x847F3078` | `0x8480A3C6` | 同上 | — |
| `0x847F308C` | `0x8480A3C6` | 同上 | — |

**没有任何 `0x847F8xxx` / `0x847F9xxx`（EGL）或 VG 入口。**

### 4.2 `0x8480A3C6` 是 2D 硬件引擎，不是 OpenVG

```
0x8480A3C6  2d e9 ff 41  push.w {r0-r8, lr}
0x8480A3D0  5d 49        ldr  r1, [pc, #0x174]  ; lit@0x8480A548 = 0x07DF5710（颜色 float 表）
0x8480A3D2  0a 98        ldr  r0, [sp, #0x28]   ; 第 5 参数 = 目标描述符
0x8480A3D6  c0 f3 07 42  ubfx r2, r0, #0x10, #8 ; 拆通道
0x8480A3DE  92 ed 00 0a  vldr s0, [r2]           ; 查表
0x8480A410  41 f2 31 10  movw r0, #0x1131
0x8480A418  c9 f0 5b fe  bl   0x848D40D2        ; ★ 2D 引擎命令 0x1131
0x8480A428  41 f2 21 10  movw r0, #0x1121
0x8480A42E  c9 f0 5e fe  bl   0x848D40EE        ; ★ 2D 引擎命令 0x1121
0x8480A43A  ca f0 e5 f9  bl   0x848D4808        ; ★ 2D 引擎绘制
```

`0x848D4808` 再往下是 `0x848D57B0` / `0x848D47C2` / `0x8483FF72` / `0x848423CA` / `0x8483F8D8`
—— 整条链是 `0x848Dxxxx` 的 2D 加速器驱动，**与 `0x847F8xxx` 的 EGL/VG 层没有交集**。
`0x848D4808` 的调用者全镜像只有 3 处（`0x8480A43A`、`0x8480C4F6`、`0x8480C534`），
`0x8480A43A` 就在 `0x8480A3C6` 里。

### 4.3 AF 框真正依赖的状态

从 `0x847F2F3E` 的字段访问可逐条列出：

| 依赖 | 地址/字段 | 读法 | 证据 |
|---|---|---|---|
| AF 框描述数组 | `0x07F98248 + sl*56`（`sl = [0x07DF53D0+0x1c]`） | `r4 = r0 + sl*8*7` | `0x847F2F50`–`0x847F2F58` |
| 缩放系数 X / Y | `[r4+0x00]` / `[r4+0x04]` | `vldr s17/s18` | `0x847F2F5C`、`0x847F2FB2` |
| 偏移 X / Y | `[r4+0x10]` / `[r4+0x14]` | `vcvt.f32.s32` | `0x847F2F78`、`0x847F2FD6` |
| 源 buffer | `[r4+0x18]` | `ldr r2` | `0x847F3030`、`0x847F3072` |
| 高度/边界 | `[r4+0x1c]` | `ldr r0` | `0x847F303A`、`0x847F307E` |
| 框 X / Y | `[r4+0x20]` / `[r4+0x24]` | `ldrh` + `sxth` | `0x847F2F60`、`0x847F2F64` |
| 目标 buffer | `[0x07F982B8 + sl*8 + 4]` | `ldr r5` | `0x847F3020`–`0x847F3024` |
| 颜色表 | `0x07DF5710` | float 查表 | `0x8480A3D0` |
| 屏幕几何 | `[0x07FB9720 + 0xa]`（u16） | `ldrh` | `0x8480A422`–`0x8480A426` |

**其中没有一项是 OpenVG 状态**（没有 `vgGeti`/`vgGetfv`/`vgGetMatrix`/`vgGetPaint` 的调用形态，
也没有对 VG 上下文对象的访问）。

### 4.4 与 `nav_vg_state.c` 清单的对照

`nav_vg_state.c` 保存 **13 标量 + 4 矩阵 + 2 paint + clear color**：

| 保存项 | AF 框是否读 | 说明 |
|---|---|---|
| `MASKING` / `SCISSORING` | **否** | AF 框走 2D 引擎，2D 引擎有自己的裁剪寄存器（`0x07FB9720+0xa`） |
| `COLOR_TRANSFORM` | **否** | — |
| `MATRIX_MODE` | **否** | — |
| `BLEND_MODE` | **否** | 2D 引擎用 `0x1131` 命令设颜色，不走 VG blend |
| `IMAGE_MODE` / `IMAGE_QUALITY` / `RENDERING_QUALITY` | **否** | — |
| `FILL_RULE` / `STROKE_JOIN_STYLE` / `STROKE_LINE_WIDTH` | **否** | — |
| `FILL_PATH` / `STROKE_PATH` paint | **否** | — |
| `CLEAR_COLOR` | **否** | — |
| 4 个矩阵 | **否** | — |

**结论：`nav_vg_state.c` 的保存清单与 AF 框消失之间，静态上看不到因果链。**
文件头注释里「The states we skipped … are exactly the ones a firmware AF overlay can depend on」
这一句**没有得到本次反汇编的支持**。

**AF 框消失的更可能机制（C 级，待上机区分）**：

| 假设 | 机制 | 判据 |
|---|---|---|
| ① 像素覆盖 | 我们的 VG/2D 绘制覆盖了 AF 框所在矩形，固件不重绘 | 记录 AF 框矩形（`[r4+0x20..0x24]`）与我们的绘制矩形，看是否相交 |
| ② 2D 引擎状态被改 | 我们的绘制路径若也用了 `0x8480A3C6`/`0x848Dxxxx`，会改颜色表/裁剪寄存器 | 在 `0x8480A3C6` 入口记录 `0x07DF5710` 与 `0x07FB9720+0xa` |
| ③ 平面/图层顺序 | AF 框在另一个 plane，我们的输出 plane 压在它上面 | 查 `PL0..PL3` 的 `sel/addr`（日志里 PL1-3 全 0） |
| ④ 帧时序 | AF 框只在特定帧绘制，我们覆盖了那一帧 | 记录 `0x847F3446` 的 `[sl]` 在每帧的值 |

### 4.5 本节结论

- AF 框绘制 `0x847F2F3E` **不依赖任何 VG 状态**，它走 2D 硬件引擎（`0x8480A3C6` → `0x848D40D2/0x848D40EE/0x848D4808`）。
- 按任务要求「找不到就写未定位」：**「AF 框依赖的 VG 状态」未定位 —— 静态证据表明不存在这样的依赖**。
- `nav_vg_state.c` 的 13+4+2 清单本身没有缺口问题；它的价值在 VG 自身的状态隔离，不在 AF 框。

---

## 5. 哪些结论会随上机结果改变

| 结论 | 会怎么变 | 改变它的观测 |
|---|---|---|
| **O17 `nofile=1` 根因**（§1.4 排序 1/2） | 若日志显示 `fs_open` 返回 `0x8000000F`，则「路径/设备」成立，排序 1 升为 A；若返回 `0x80000011`/`12`/`13`，则是 FAT 层错误码，需要另查 `0x8409A0A4` 内部 | 在 `p_fopen` 失败处打印 `fs_open` 返回码 |
| **O17 `nfail=8` 根因**（§1.4 排序 1/2/3） | 「删掉卡上 `NOVAUI.CFG` 再写」若成功 ⇒ 假设 3（truncate 重试）成立，排序 1/2 降级；若仍失败 ⇒ 假设 3 排除 | 卡上删除 `NOVAUI.CFG` 后的一次 save |
| **`mode=1` 截断**（§1.2，B 级） | 已由 rule 8 真机实测支撑；若某次实测发现「mode=1 不截断」，则是 `0x800` 标志含义与推断相反，需重解 `0x84099F08` | 写前在文件尾留哨兵，写后读回看哨兵是否消失 |
| **`0x847F8104` = 销毁类**（§2.1，B 级） | 若在别处观察到「调它之后 surface 仍可用」，则它不是 destroy，需要重判（可能是 `eglMakeCurrent` 或 `eglSwapBuffers`） | 调 `0x847F8104(dpy, surf)` 后立刻 `eglQuerySurface(0x847F818C)` 看 surface 是否还合法 |
| **`eglQuerySurface = 0x847F818C`**（§2.2，A 级） | 只会在「属性常量不在表里」时被修正（表已覆盖 `0x3056/0x3057`，覆盖率高） | 传 `dpy=1` 后 `w/h` 是否非零 |
| **`qw=0 qh=0` 的两层原因**（§2.3） | 若 `dpy=1` + `0x847F818C` 仍返回 0，则「dpy 必须是 1/2」这条被推翻，需要重看 `0x847FA6F0` 的 display 索引表 | 日志里的返回值 + `[state+4]` 错误码 |
| **present 二次写**（§3.3，A 级） | 若把 FHOOK 移到 `0x847F34C8` 之后仍闪，则说明还有第三条写路径（可能在 `0x847F4250` 内部），需要继续往下反汇编 | FHOOK 移位后的闪烁计数 |
| **AF 框不依赖 VG**（§4.4，A/B 级） | 若真机上「只保存 4 项时 AF 框消失、保存 13+4+2 后恢复」这一对照成立，则说明存在**间接**依赖（例如 VG 驱动内部改写了 2D 引擎寄存器），需要把 `0x848Dxxxx` 与 `0x847F8xxx` 的共享寄存器找出来 | 二分保存项：只保存 masking+blend vs 全量，看 AF 框是否恢复 |

---

## 6. 未解决的点

1. **`0x84178700` 的 `0xA406` 具体含义**未追到 FAT 层（`0x8409A0A4` → `0x84099F08`）。目前只能凭 `0x800` 重试的结构与 rule 8 的实测判定 mode=1 截断。
2. **`0x847F8104` 的确切 EGL 名字**未定（销毁类，B 级）。没有导出符号表可对名。
3. **`0x8480A442`（present 的 flip 等待）**只看到「取 `[desc+0x2c]→[+4]`、清 `[desc+0xe]`」，其内部是否也写 buffer 未展开。
4. **AF 框消失的真实机制**未定位（4 个假设都在 C 级）。静态上 AF 框与 VG 无交集，但「VG 驱动改写 2D 引擎共享寄存器」这条间接路径没有排除。
5. **`nofile=1` 与 `nfail=8` 是否同源**未定 —— 若 `fs_open` 对 `NOVAUI.CFG` 始终失败（无论 mode），两者同源；若只有 mode=1 失败，则不同源。§1.4 的二分实验能一次区分。

---

## 附：本次使用的地址速查

| 符号 | 地址 | 镜像 | 说明 |
|---|---|---|---|
| `fs_open` | `0x84209A2C` | program | 4 参数 |
| `fs_read` | `0x84209BEA` | program | 3 参数，返回字节数 |
| `fs_write` | `0x84209C28` | program | 3 参数，返回字节数 |
| `fs_close` 核心 | `0x84209BC0` | program | 未打开 → `0x80000005` |
| `fs_close` 包装 | `0x84209BDC` | program | 恒返回 0 |
| 底层 opens | `0x84178700` | program | mode→flags，`0xA406`→`0x800` 重试 |
| 底层 close | `0x84178836` | program | — |
| 底层 read | `0x84178928` | program | — |
| 底层 write | `0x841789EA` | program | — |
| 路径解析 | `0x840E59BC` | program | 只认 `a`/`b` |
| 官方写整文件 | `0x840E58E4` | program | `fs_open(1,1)` |
| 官方读 N 字节 | `0x840E598E` | program | `fs_open(2,0)` |
| `eglQuerySurface` | **`0x847F818C`** | postboot1 | **正确地址** |
| （误用） | `0x847F8104` | postboot1 | 2 参数，销毁类 |
| `eglGetCurrentContext` | `0x847F99E8` | postboot1 | 0 参数 |
| `eglGetCurrentSurface` | `0x847F995E` | postboot1 | 1 参数 `0x3059/0x305A` |
| EGL 状态取用 | `0x847F6D3E` | postboot1 | `[0x07E67774]` |
| present 体 | `0x847F32A0..0x847F34FE` | postboot1 | — |
| present 提交 | `0x847F420A` | postboot1 | 不写像素 |
| present 合成 | `0x847F2ED6` | postboot1 | 写 `[surf+0x2c]` |
| AF 框绘制 | `0x847F2F3E` | postboot1 | 4× `0x8480A3C6` |
| 2D 矩形合成 | `0x8480A3C6` | postboot1 | 2D 引擎 |
| 2D 引擎绘制 | `0x848D4808` | postboot1 | — |
