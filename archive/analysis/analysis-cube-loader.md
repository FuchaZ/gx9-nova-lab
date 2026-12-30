# GX9 读卡版 LUT 载荷 · 实现与分析

> **文档状态：历史（2026-12-06）**。现行卡载荷路线见 [`README.md`](../README.md) §2（当前状态）/ §6（卡载荷用法）；
> 本文保留早期 `.cube` 读卡与等价性测试的实现记录。
>
> 2026-12-06 · 交付物：`out/GX9CUBE.bin` + `out/packages/GX9_cube.bin`
> 前置：`GX9-交接文档-当前状态.md` §3.5、`GX9-地址表-v0.md` §2.2 / §6.7 / §6.8

本文记录**「从卡读 `.cube`」载荷**的实现、每段的证据、自校验结果，以及**明确未验证的部分**。
不修改 `GX9-地址表-v0.md`（由主会话合并）；本文里与地址表冲突的两条实测结论见 §1。

---

## 0. 一句话

把「写死反相表」换成「开机时从 SD 卡读 `.cube` → 转 9×9×9 表 → 打包成硬件节点表 → 缓存」，
**拔卡即停用**由此成立。**纯离线可验证的部分全部验证通过**（含与上游 numpy 参考的逐字节比对）；
需要真机的部分在 §6 逐条列出。

```bash
# 一条命令重建（含 6 道自校验）
python tools/gx9_cbuild.py package

# 单独跑各层
python tools/gx9_cbuild.py check        # 编译 + 链接 + 全部自校验（不写文件）
python tools/gx9_cube_test.py           # 等价性测试：wasm 上跑同一份 cube.c vs 上游参考
python tools/gx9_pkgdiff.py out/packages/GX9_cube.bin   # 包内改动范围比对
python tools/gx9_build.py verify out/packages/GX9_cube.bin
```

---

## 1. ★ 与现有文档冲突的两条实测结论（以实测为准）

复跑时逐条重新反汇编了地址表里与本任务相关的每一条，发现**两条与文档不符**，
都会直接影响实现正确性。都已在代码注释里写明原因。

### 1.1 `fs_seek 0x84209CE8` 根本不接受 `whence`

地址表 §6.7 记的是：

```
fs_seek   0x84209CE8   s64 fs_seek(fs_file *f, int unused, s64 off, int whence)
```

反汇编 `0x84209CE8`：

```asm
0x84209ce8  push {r2, r3, r4, lr}      ; r2:r3 = s64 off 存到栈上
0x84209cea  ldrb r1, [r0, #4]          ; 已打开？
0x84209cf0  cbz  r1, → 0x80000005
0x84209cf2  ldrb r1, [r0, #7]          ; 可 seek？
0x84209cf4  cbz  r1, → 0x80000006
0x84209cf6  ldr  r0, [r0, #0x14]       ; 底层句柄
0x84209cf8  mov  r1, sp                ; ← 指向栈上的 s64
0x84209cfa  bl   0x8417988a            ; 底层实现
```

**`whence`（第 4 个参数）从头到尾没被读取。** 而底层 `0x8417988A` 开头就是

```asm
0x8417989e  strd r0, r0, [r5]          ; ★ 把输出清零
```

—— 它是「取当前位置并写回」，即 **`fs_tell`**，不是 seek。

真正带 `whence` 的是 **`0x84209C64`**（地址表 §6.7.1 已把它记为 vtable+3 的 `fs_seek`）：

```asm
0x84209c64  push {r4, r5, r6, lr}
0x84209c66  sub  sp, #0x18
0x84209c70  ldr  r0, [sp, #0x28]       ; ★ 第 4 个参数（栈上传入）= whence
0x84209c7c  cmp  r0, #1                ; 1 = CUR
0x84209c7e  bne  0x84209c94
...
0x84209ca8  cmp  r0, #2                ; 2 = END
0x84209caa  beq  0x84209cb0
0x84209cba  bl   0x84178b0a            ; 底层 seek(handle, &off) → 然后取位置
```

**为什么这不影响也不行**：`cube.c` 的 `p_fsize()` 就是 `fs_seek(END)` 取文件长度。
用错函数 → 永远返回当前位置（0）→ cube.c 认为文件 0 字节 → 解析失败。
更隐蔽的是：`p_fsize` 失败后 cube.c 有降级路径（把「读到数据后再出错」当 EOF），
它**不会报错**，只是会丢掉文件尾部不足一个 chunk 的数据 —— 而 `.cube` 最后几行正是数据行，
丢了就是 `CUBE_E_COUNT`。所以这条必须改对。

**本实现的处置**：`port/gx9_plat.c` 的 `p_fseek` / `p_fsize` 一律走 `0x84209C64`。
`GX9_FS_SEEK = 0x84209C64`，`GX9_FS_TELL = 0x84209CE8`，两个都在 `port/gx9_plat.h` 里
连同这段说明一起写明，避免后来人照旧表用错。

### 1.2 `icache_invalidate_all 0x843269A0` 只失效本核

地址表 §6.8.3 记的是：

```
icache_invalidate_all   0x843269A0   mcr p15,0,r0,c7,c5,0（ICIALLU）+ c7,c5,6（BPIALL）+ dsb/isb/dmb
```

用 `CS_MODE_ARM` 反汇编确实如此 —— 但 **ICIALLU/BPIALL 是「本核」语义**。
NOVA 在 GX80 的 `nv_icache_all`（`tramp.S:43`）用的是 **`c7,c1,0` / `c7,c1,6`**
（ICIALLUIS / BPIALLIS，inner-shareable 广播）。

```asm
; 0x843269A0（ARM 态，逐条）
0x843269a0  str  lr, [sp, #-4]!
0x843269b0  bl   0x84326758           ; irq_disable
0x843269b4  dsb  sy
0x843269bc  mcr  p15, #0, r0, c7, c5, #0   ; ICIALLU  ← 只本核
0x843269c0  mcr  p15, #0, r0, c7, c5, #6   ; BPIALL   ← 只本核
0x843269c4  dsb  sy
0x843269c8  isb  sy
0x843269dc  bl   0x84326758/…68            ; irq_restore
```

GX9 是**四核** Cortex-A7（DTB `cpus/cpu@3`）。装 hook 的核是启动流程里的那个，
跑 builder（event 0x304）的很可能是别的核。只失效本核的 icache → 另一个核仍用旧指令 →
现象是「hook 看起来装上了但画面没变化」，而这种失败**无法从现象上区分于「链路没通」**，
排查成本极高。

**本实现的处置**：`port/gx9_cube.c` 的 `gx9_install_hook()` 自己发广播版：
`dmb sy` → `DCCIMVAC`（clean 到 PoU）→ **`dsb sy`** → `ICIALLUIS` + `BPIALLIS` → `dsb` → `isb`。
中间的 `dsb` 是 ARM ARM 对自修改代码的要求（icache 失效不能先于 clean 完成）。
构建时会逐条反汇编核对这 6 条指令（见 §4.2 的 `.text.entry` 反汇编）。

---

## 2. 内存布局

### 2.1 blob 内部（进镜像，随包刷入）

```
0x84758000  .text.entry   646 B    gx9_loader_entry（A 站点入口，必须是首字节）
0x84759000  .text.tramp    78 B    gx9_ip_tramp（B 站点，★钉在固定地址）
0x84759080  .text       6,364 B    cube_convert / lut3d_pack / lut3d_apply_packed / plat
0x8475a95c  .rodata       116 B    "a:\LUTS\GX9.CUB" 等字符串 + 常量表
0x8475a9d0  .data           1 B    g_boot_state（★必须在镜像内，见 §2.3）
            ─────────────────────
            blob 合计   10,705 B   0x84758000..0x8475a9D1
```

### 2.2 运行期 RAM（**不**进镜像，即 NOLOAD，刷入后是 0xFF）

```
0x8475a9d4  .bss        5,288 B    g_packed / g_table / g_ready / g_serial / gx9_status …
0x8475be7c  .work      53,760 B    cube_convert 的工作缓冲（CUBE_WORK_SIZE = 0xD200）
            ─────────────────────
            合计      0x84758000..0x8476907C（末端距 blob 区上界 0x847F0000 还有 573 KiB 余量）
```

### 2.3 关键符号地址（真机诊断用）

| 符号 | 地址 | 说明 |
|---|---|---|
| `gx9_status[8]` | **`0x8475BDF0`** | 诊断块，见 §5 |
| `p_fread`→`cube_rd_err` | `0x8475BE18` | 首次 `fs_read` 的原始错误码 |
| `cube_rd_size` | `0x8475BE1C` | `p_fsize()` 拿到的文件长度 |
| `cube_rd_pos` | `0x8475BE20` | 出错时的读位置 |
| `cube_rd_err2` | `0x8475BE24` | 重试后的错误码 |
| `g_packed` | `0x8475A9F8` | 2916 字节硬件节点表（ip_edit 的数据源） |
| `g_serial` | `0x8475BDEC` | 表内容指纹（FNV-1a） |
| `g_ready` | `0x8475BDE8` | 1 = `g_packed` 有效 |
| `g_boot_state` | **`0x8475A9D0`** | 1 = `.bss` 已清过（见下） |
| `g_work` | `0x8475BE7C` | 工作缓冲起点 |

### 2.4 ★ `.data` 与 `.bss` 的区别在这里是关键

`g_boot_state` 被迫留在 `.data`（镜像内、初值确定 0），不能放 `.bss`：

- `.bss` 在镜像里是 **0xFF**（NOLOAD，官方明文那 622,592 字节全 FF，已复核），
  所以入口必须显式清零 —— 这是 C 的 `.bss` 语义要求。
- 但如果**每次**进 A 站点都清一遍 `.bss`，第二次清零会把 `g_packed`（正在被另一个核上的
  `ip_edit` 使用）抹掉。
- 因此：`g_boot_state` 放 `.data`（初值 0），第一次进站点时清 `.bss` 并置 1，之后不再清。

这条不变式**由构建脚本断言守住**（`tools/gx9_cbuild.py` 的检查 2b）：
若 `g_boot_state` 落进 `[__bss_start, __bss_end)` 就直接报错退出。
当前：`g_boot_state @ 0x8475a9d0`，`.bss` 范围 `0x8475a9d4..0x8475be7c` → 不重叠 ✅

---

## 3. 架构与每段证据

### 3.1 两个站点，职责严格分开

```
A 站点 0x83F7905E（开机路径；原指令 `bl 0x83F7BF94`）
  gx9_loader_entry()
    ├ 首次：清 .bss（只一次，§2.4）
    ├ 读卡：p_fopen → p_fsize（★走 0x84209C64）→ cube_convert 流式解析
    ├ 失败 → 什么都不做（g_ready 保持 0，hook 不装）→ 拔卡即停用成立
    ├ 成功 → lut3d_pack → 2916 字节节点表进 g_packed，算 serial
    ├ 装 B 站点 hook（0x841BAFC0 写成 `bl gx9_ip_tramp`）+ 广播刷 cache
    └ 尾调用 0x83F7BF94（行为与未改造时完全一致）

B 站点 0x841BAFC0（event 0x304 触发，**不是每帧** —— 地址表 §2.3）
  gx9_ip_tramp(struct)
    ├ image = 0x8405056C(1, [struct+0xd8+0x2e8])    ← 与 builder 内部完全相同的取法
    ├ 调原 builder 0x841BA9EC(struct)                ← 原有行为一步不改
    └ lut3d_apply_packed(image, g_packed, serial)    ← 只拷缓存，**绝不读卡**
```

### 3.2 ★ A 站点上下文能不能读文件系统？能，且有直接证据

地址表 §6.6.6b 说 A 站点原指令是 `bl 0x83F7BF94`。反汇编 `0x83F7BF94` 的 `bl` 目标：

```
0x83f7bfbc  ldr  r6, [pc, #0x14c]     ; lit@0x83F7C10C，紧随其后 0x83F7C110 = "a:\%s.upd"
0x83f7c03a  bl   0x840E5A38           ; 查文件存在
0x83f7c048  bl   0x840E5A38
0x83f7c072  bl   0x84014F80           ; 主处理
```

而 `0x84014F80` 内部 `0x84014FEE` 就是一条教科书式的 `fs_open(f, path, 2, 0)`。
**这个上下文本来就在做文件 IO**，所以在 A 站点读 `.cube` 是安全的。

另一条独立证据：`0x83F7BF94` 不读 `r0-r3` 入参（逐条扫了它的 149 条指令，
没有一条在写入前读 r0/r1/r2/r3）—— 所以 loader 尾调用它时不必透传寄存器。

### 3.3 为什么读卡必须在 A 站点，不能在 ip_edit

NOVA 的 `cube.h` 原文：

> Context: a task that may use the file system (NOVA's own task). **Not reentrant**
> (uses p_fopen's single stream).

`p_fopen` 的实现是**单流**（一个静态 `fs_file`）。`ip_edit` 会在图像管线里跑，
每帧或每次事件读卡既慢又和别的文件操作抢同一个流。所以：
- 卡只在 A 站点读一次（**每次开机一次**，第二次进站点直接复用 `g_ready`）
- `ip_edit` 每次只做 2916 字节 memcpy + 4 个字写

### 3.4 B 站点契约为什么不冲突（与 GX80 的差异）

| 项 | GX80 | GX9（本载荷） |
|---|---|---|
| 入参 | `r0=type, r1=index` | **`r0 = r4 = 结构指针`**（调用点 `0x841BAFBE mov r0, r4`）|
| 返回 | `r0 = image` | builder **返回时不设 r0** |
| image 取法 | 用返回值 | 自己 `0x8405056C(1, [struct+0xd8+0x2e8])` |

trampoline 用 C 写，**不需要手写汇编**：AAPCS 规定 r4-r11 callee-saved，
编译器自动保存/恢复。实际生成（`0x84759000`，78 B、28 条）：

```asm
0x84759000  push  {r4, r5, r7, lr}          ; ← 只保存它用到的
0x84759004  ldr.w r1, [r0, #0x3c0]          ; = struct+0xd8+0x2e8 = 结构+0x3c0
0x84759008  movw  r2, #0x56d / movt #0x8405 ; r2 = 0x8405056D（get_image|1）
0x8475900c  mov   r5, r0                    ; r5 = struct
0x84759012  movs  r0, #1                    ; kind = 1
0x84759014  blx   r2                        ; image = get_image(1, idx)
0x84759016  movw  r1, #0xa9ed / movt #0x841b  ; r1 = 0x841BA9ED（builder|1）
0x8475901a  mov   r4, r0                    ; r4 = image
0x84759020  mov   r0, r5
0x84759022  blx   r1                        ; 原 builder(struct)
0x84759024  movw  r0, #0xbde8 / movt #0x8475  ; &g_ready
0x8475902c  ldr   r1, [r0]
0x8475902e  cmp   r1, #0
0x84759030  it    eq
0x84759032  popeq {r4, r5, r7, pc}          ; 未就绪 → 直接返回
0x84759034  ldr   r2, [r0, #4]              ; r2 = g_serial
0x84759036  ldr   r1, [r0, #0x24]           ; gx9_status[ST_IMG]++
0x8475903a  str   r1, [r0, #0x24]
0x8475903c  movw  r1, #0xa9f8 / movt #0x8475  ; r1 = &g_packed
0x84759040  mov   r0, r4                    ; r0 = image
0x84759046  pop.w {r4, r5, r7, lr}
0x8475904a  b.w   0x8475A8F2               ; 尾调用 lut3d_apply_packed(image, packed, serial)
```

**关键核对**（这是最容易出致命错的地方）：
- 调用者 `0x841BAFA6` 在 hook 点之后还要用 **r4 / r5 / r6**（`0x841BAFC4` `mov r0, r6`、
  `0x841BAFDE` `mov r1, r5`、`0x841BAFE4` `add.w r0, r4, #0x3c8`）。
- 本 trampoline **完全没碰 r6**（只用 r4/r5/r7，且都 push/pop）→ 调用者的 r6 原值保留 ✅
- 参数顺序 `r0=image, r1=packed, r2=serial` 与 `lut3d_apply_packed` 签名一致 ✅

### 3.5 复用上游代码，而不是重写

| 复用的 | 来源 | 为什么能直接用 |
|---|---|---|
| `cube_convert()` | `.nova-src/developer/src/cube.c` **未改一行** | 纯数学 + 只依赖 plat 的 `p_*` |
| `lut3d_pack()` | `.nova-src/developer/src/lut3d.c` **未改一行** | 纯数学，与地址无关 |
| `lut3d_apply_packed()` | 同上 | section 布局 `0x14E4 / +4 flags / +6 value / +8 mode / +0xC nodes / +0xB70 sig` 与 GX9 逐字段一致（`port/gx9_lut.h` 有 GX9 侧实测依据） |

**被 gc-sections 丢弃的部分**（必须丢弃，因为它们硬编码了 GX80 地址）：
`cube_list` / `cube_path` / `cube_display_name` / `one_find` / `find_cb` / `take` / `is_cub`。
`cube_list` 里写着 `0x2baf3a|1`、`0x2baaea|1` 这类 **GX80** 地址，编进 GX9 载荷一定会跑飞。
构建脚本逐个数了它们不在符号表里，并**扫了整个 blob 确认无任何 GX80 地址**（§4.4）。

### 3.6 新写的 plat 层（`port/gx9_plat.c`）

`cube.c` 只需要 5 个函数：

| 函数 | 实现 | 备注 |
|---|---|---|
| `p_fopen(path)` | `fs_open(&f, path, 2, 0)` | mode=2 / access=0 = 只读 |
| `p_fread(dst, n)` | `fs_read(&f, dst, n)` | 返回字节数或 `0x8000xxxx`（负） |
| `p_fclose()` | `fs_close(&f)` | — |
| `p_fseek(off)` | `fs_seek(&f, 0, off, 0)` | ★ 走 `0x84209C64`，§1.1 |
| `p_fsize()` | `fs_seek(&f, 0, 0, 2)` 后 `fs_seek(&f,0,0,0)` | ★ whence=2 取长度 |

**另外自己实现了 `memcpy` / `memset` / `memmove`** —— 不是为了 cube.c，
而是**编译器**会为结构体整体赋值和零初始化自动生成对它们的调用。
（探针实测：`big_t` 整体赋值生成 `bl memcpy`。）固件的 `memcpy 0x841B4D0C` 是
**ARM 态**，从 C 调必须靠 `blx`；一旦编译器把它折叠成 `bl` 就会以 Thumb 态跳进 ARM 指令、
静默跑飞。这条载荷在开机路径 + 图像管线里，跑飞代价太大，所以自己实现（纯 Thumb、可逐条校验）。

### 3.7 安全护栏

| 护栏 | 值 | 作用 |
|---|---|---|
| 文件大小上限 | 16 MiB | 转换**前**先 `p_fopen`+`p_fsize` 探一次，超限直接跳过该候选。避免放错文件（如整个 RAW）拖死启动路径 |
| hook 三态安装 | 新值/原值/其它 | 原值 → 装；已是新值 → 跳过（幂等）；其它（别的 mod 在改）→ **不碰** |
| 读卡失败 | 不装 hook | `g_ready` 保持 0，B 站点保持原样 → **拔卡即停用** |
| 只清一次 `.bss` | `g_boot_state` | 避免第二次进站点抹掉正在用的节点表（§2.4） |

---

## 4. 自校验

### 4.1 六道检查（`python tools/gx9_cbuild.py check`）

```
=== GX9 C 载荷构建 ===
  工具链  …\ndk\27.0.12077973\toolchains\llvm\prebuilt\windows-x86_64\bin
  hook 字 0xf01ef19e  (0x841bafc0: bl 0x84759000)
  cc      gx9_plat.c       3,892 B
  cc      gx9_cube.c      57,164 B
  cc      cube.c          11,840 B
  cc      lut3d.c          4,824 B
  钉死    gx9_loader_entry 0x84758000  ✓ 0x84758000
  钉死    gx9_ip_tramp     0x84759000  ✓ 0x84759000
  不变式  g_boot_state @ 0x8475a9d0 在 .bss 范围外 （.bss 0x8475a9d4..0x8475be7c）✓

=== 校验 · blob 10,705 B · 0x84758000..0x8475a9d1 ===

--- 段布局 ---
  .text.entry  0x84758000..0x84758286      646 B
  .text.tramp  0x84759000..0x8475904e       78 B
  .text        0x84759080..0x8475a95c    6,364 B
  .rodata      0x8475a95c..0x8475a9d0      116 B
  .data        0x8475a9d0..0x8475a9d1        1 B
  合计覆盖 7,212 B
  ✅ 末端 0x8475a9d1 < 0x847f0000（blob 区上界）

--- 逐指令自校验（边界取自 llvm-objdump，逐条 capstone 复核）---
  .text.entry    209 条指令 +   0 处数据 → 无缝覆盖 646 B ✅
  .text.tramp     28 条指令 +   0 处数据 → 无缝覆盖 78 B ✅
  .text         2159 条指令 +  89 处数据 → 无缝覆盖 6,364 B ✅
  ✅ 全部 2396 条指令：capstone 与 llvm-objdump 的长度/字节逐一相同；89 处内嵌数据不参与反汇编

--- 引用白名单检查 ---
  直接分支 292 处；重建 32 位常量 33 个，其中落在地址区需核验 62 处
  本载荷地址范围 0x84758000..0x8476907c（含 .bss/.work）
  ✅ 全部分支目标与固件代码区常量都在白名单内

--- hook 字 ---
  期望 hook 字 0xf01ef19e（0x841bafc0: bl 0x84759000）
  ✅ hook 新指令 0xf01ef19e 存在于 @ 0x8475805e
  ✅ hook 原指令 0xfff714fd 存在于 @ 0x84758052
  ✅ hook 站点地址 0x841bafc0 存在于 @ 0x8475804e

--- 提示（不阻断）---
  · movw/movt 常量 @ 0x847581e4 → 0x811c9dc5（区外常量，按数据看待）

✅ 全部自校验通过
```

六道检查分别是：

1. **无未定义符号**（`llvm-nm -u` 必须空）—— 抓漏实现的 plat 函数、
   以及 64 位除法会引入的 `__aeabi_uldivmod`
2. **钉死符号地址** —— `gx9_loader_entry=0x84758000`、`gx9_ip_tramp=0x84759000`
   （前者由 `gx9_patch.py` 的 `bl 0x84758000` 决定，Thumb 入口指针为 `0x84758001`；后者是 hook 字的编码目标）
3. **不变式**：`g_boot_state` 不在 `.bss` 清零范围（§2.4）
4. **逐指令双解码器交叉** —— 用 `llvm-objdump` 定指令/数据边界，逐条喂给 capstone 复核
   **长度与字节完全相同**；并要求「指令 + 内嵌数据」无缝铺满每个代码段（无空洞）
5. **引用白名单** —— 每条直接分支目标、每个 `movw/movt` 重建出的 32 位常量、
   每个 PC 相对字面量：凡落在**固件代码区**（`0x80000000..0x8000A000` ∪ `0x83E80000..0x84800000`）
   的必须在白名单里；落本载荷自己的范围（含 `.bss`/`.work`）的放行
6. **hook 字** —— 期望值必须真的出现在载荷里、并能反解回 `0x84759000`

### 4.2 校验实现里踩过的四个坑（写下来，避免重复）

| 坑 | 症状 | 正解 |
|---|---|---|
| `llvm-objdump` 的字节列是**显示序** | 4 字节指令全被解成 2 字节，`movw` 变垃圾 | 解析后**逐 halfword 反转**才是内存序（`_swap16`） |
| `llvm-objdump` 缺 `--mcpu` | 大量 Thumb-2 编码解成 `<unknown>`，指令数 2486 vs 2404 | 必须带 `--mcpu=cortex-a7` |
| 纯 capstone 线性反汇编 `.text` | clang 把 `tbb` 跳转表、字面量池放进 `.text`；数据会被解成**合法**指令（`16 16` → `movs r6,#0x16`），「全段完整解码」看起来通过但什么都没证明 | 以 objdump 的指令/数据边界为准，capstone 只做逐条复核；再要求覆盖性无缝 |
| capstone 的 ARM 分支 `imm` 是**有符号 32 位** | `0x84758028` 出现为 `-0x7b8a7fd8`，白名单判定全失败 | 比较前 `& 0xFFFFFFFF` |

另外两个小坑：`llvm-objdump -h` 的行是 `Idx Name Size VMA Type`（**没有 LMA 列**，
别照抄 GNU objdump 的 6 列正则）；`movw` 的寄存器跟踪要在处理 `movw` **之前**读写集合，
否则它自身的写会把刚记下的低半字清掉。

### 4.3 ★ 等价性测试：wasm 上跑同一份 `cube.c` / `lut3d.c`

这是本载荷里**唯一带实质逻辑**的部分（读卡 + 解析 + 转换 + 打包），
也是唯一能纯离线证明「对」的部分。做法：把**同一份源文件**编到 `wasm32`，
用 Node 跑起来，与上游 `tools/cube2gx3.py`（numpy 浮点参考）逐字节比对。

```
python tools/gx9_cube_test.py

=== GX9 载荷等价性测试（wasm 上跑同一份 cube.c / lut3d.c）===
  wasm    12,947 B
  用例    5 个

=== ident（17³ 恒等）  cube_convert rc=0 ===
  ✅ A) 转换器：2187 表与 cube2gx3.py 逐字节一致
  ✅ B) 打包器：2916 节点表与参考打包逐字节一致
  ✅ C) image 写入：flags/value/mode/节点/签名 全对，签名之后未被污染（sig=7856344c1258334c）

=== n2（最小 N=2 恒等）  cube_convert rc=0 ===
  ✅ A) 转换器：2187 表与 cube2gx3.py 逐字节一致
  ✅ B) 打包器：2916 节点表与参考打包逐字节一致
  ✅ C) image 写入：… 全对

=== fancy（17³ 对比度 1.35）  cube_convert rc=0 ===
  ✅ A) 转换器：6/2187 字节差 ±1 LSB（0.27%，cube.h 明示的整型舍入平局）
  ✅ B) 打包器：2916 节点表与参考打包逐字节一致
  ✅ C) image 写入：… 全对

=== domain（N=5 + DOMAIN + 通道交换）  cube_convert rc=0 ===
  ✅ A) 转换器：3/2187 字节差 ±1 LSB（0.14%，cube.h 明示的整型舍入平局）
  ✅ B) 打包器：2916 节点表与参考打包逐字节一致
  ✅ C) image 写入：… 全对

=== n33（33³ 对比度，最常见尺寸）  cube_convert rc=0 ===
  ✅ A) 转换器：4/2187 字节差 ±1 LSB（0.18%，cube.h 明示的整型舍入平局）
  ✅ B) 打包器：2916 节点表与参考打包逐字节一致
  ✅ C) image 写入：… 全对

✅ 全部等价性测试通过
```

三级验证把不同问题分开：

- **A 转换器**：恒等 LUT 必须**逐字节**相同（无舍入平局可争）；
  非恒等允许 ±1 LSB —— 这是 NOVA `cube.h` 明写的
  「same bytes as tools/cube2gx3.py except +-1 LSB where the float reference lands on
  a rounding tie: integer maths here」。实测 0.14–0.27%，符合预期。
- **B 打包器**：同一张 2187 表，wasm 的 `lut3d_pack` 与参考打包**逐字节一致**。
- **C image 写入**：`flags=0x05` / `value=0` / `mode=7` / 节点区等于 packed / 签名 8 字节正确，
  且**签名之后到 section 末尾保持测试填充值**（证明只写了该写的地方，没越界）。

> 这一步的价值：Cube 解析涉及定点数、流式状态机、trilinear 插值，是最容易写错的部分。
> 现在它有了与上游浮点参考的逐字节对照 —— 且**跑的是相机载荷里的同一份文件**。

### 4.4 包内改动范围（`python tools/gx9_pkgdiff.py`）

解密改造包与官方明文逐字节比对：

```
=== GX9_cube.bin vs 官方明文 ===
  program  9,895,936 B
  官方 sha256 72f1c9063ed462c6105f1f7ddfadef58…
  改造 sha256 81eff1b83c5dc8d2ceda8a99a8e16ba1…

  差异块 62 处，共 10,713 字节
    （全部落在三处：公钥、A 站点 hook、loader blob）

  公钥 63 B / hook 4 B / blob 10,646 B / 区域外 0 B
  blob 与 out/GX9CUBE.bin 一致: ✅（10,705 B）
  blob 尾部之后 256 B 仍为官方内容: ✅

✅ 改动范围完全符合预期（3 处）
```

**区域外 0 字节** —— 这是「只改了该改的地方」的硬证据。
（公钥是 63 B 而非 64：原公钥与新公钥有一个字节恰好相同，diff 只算不同的字节。）

验签与版本号：

```
python tools/gx9_build.py verify out/packages/GX9_cube.bin
  crc_ok           True
  signature        395910d461005aa337dd0fe2a539e769…
  签名(项目公钥)         ✅ 通过
  版本号            0x0152（= 0x0151 + 1）
```

### 4.5 回归：既有产物未被破坏

```
python gx9_analyze.py verify   → 25 通过 / 0 失败 / 5 未定位 / 1 运行期地址
python tools/gx9_chain.py check → 5 项全绿（回调槽/blx 计数/末指令/区间/上界）
sha256 out/packages/GX9_lut.bin    bace4b13e29b89e1ab4d5c647609d8dc137e4030b4298f3c29c56c3d9a5a4483
sha256 out/packages/GX9_full.bin   74850c493fb8ceef9a6e0ca6f6898ebd8c7ac67db192912b24ade8a39afcf32f
sha256 out/packages/GX9_stage1.bin 782f353e214caa6ee0fb76ea4471914a04781c065a00f3baf431c3514f619e3e
```

三个既有包的哈希与 `GX9-SD卡hook方案-交付说明.md` §2 记录的**完全一致** ——
`GX9_lut.bin` 等旧包原样保留，`tools/gx9_tramp.py` / `tools/gx9_chain.py` 一行未改。

---

## 5. 真机诊断块（刷上之后怎么判断）

A 站点执行完，`gx9_status[8]` @ **`0x8475BDF0`** 记录了全过程：

| 索引 | 地址 | 含义 | 正常值 |
|---|---|---|---|
| 0 `ST_TRIED` | `0x8475BDF0` | A 站点进入次数 | 1（正常开机一次） |
| 1 `ST_PATH` | `0x8475BDF4` | 命中的候选路径序号 | 0 / 1 / 2；**-1 = 一个都没读到** |
| 2 `ST_CONV` | `0x8475BDF8` | `cube_convert` 返回码 | **0 = CUBE_OK** |
| 3 `ST_SIZE` | `0x8475BDFC` | `p_fsize()` 拿到的文件长度 | 文件字节数（**若为 -1 说明 seek 语义又不对**） |
| 4 `ST_RDERR` | `0x8475BE00` | 首次 `fs_read` 原始错误码 | 0（没出错） |
| 5 `ST_HOOK` | `0x8475BE04` | hook 安装结果 | **1 = 新装**，2 = 早已是新的，0 = 未装 |
| 6 `ST_SERIAL` | `0x8475BE08` | 表内容指纹 | 非 0 |
| 7 `ST_IMG` | `0x8475BE0C` | `ip_edit` 调用次数 | 随 event 0x304 增长 |

判读表（配合 `usb/gx9_loader_probe.py` 定点读，**不要扫描**）：

| `ST_CONV` | `ST_HOOK` | 含义 | 下一步 |
|---|---|---|---|
| 0 | 1 | ✅ 全通 | 看 `ST_IMG` 是否增长 → 再判断画面 |
| -1 | 0 | 卡上没有 `.cube`（或路径不对） | 确认 `a:\LUTS\GX9.CUB` |
| -2 (`CUBE_E_READ`) | 0 | `fs_read` 出错 | 看 `cube_rd_err`(0x8475BE18) 是不是 `0x8000xxxx` |
| -3 (`CUBE_E_NOSIZE`) | 0 | 没读到 `LUT_3D_SIZE` | 文件格式问题 |
| -6 (`CUBE_E_COUNT`) | 0 | 数据行数 != N³ | 文件被截断（很可能是 §1.1 那个 seek 问题） |
| **-10 (`GX9_E_TOOBIG`)** | 0 | 文件 > 16 MiB，护栏主动拒绝 | 放错文件了；换成正常的 `.cube` |
| 0 | 0 | 转换成功但 hook 没装 | hook 站点字节不是原值（有别的 mod） |
| 0 | 1，`ST_IMG`=0 | hook 装了但 `ip_edit` 没被调用 | event 0x304 没发生（**只能真机查**） |

> `GX9_E_TOOBIG = -10` 刻意避开 `cube.h` 的 `CUBE_E_*`（-1..-9），
> 否则 `-2` 会被误读成 `CUBE_E_READ`。

---

## 6. ⛔ 明确未验证的部分

**所有需要真机的项都在这里。不要用静态分析再回答它们。**

| # | 未验证项 | 为什么静态无法回答 | 真机上怎么判 |
|---|---|---|---|
| 1 | **B 站点 hook 是否真的生效**（写 icache 后另一个核是否看到新指令） | 取决于运行时哪个核跑 builder、cache 一致性是否如假设。已按 ARM ARM 发广播版（§1.2），但无法证明 | `ST_HOOK=1` 且画面变化 → 生效；`ST_HOOK=1` 但画面不变 & `ST_IMG>0` → icache 问题 |
| 2 | **event 0x304 何时发生** | 地址表 §2.3 / §6.5 已确认「挖尽」：msg `0x5B` 发送方未定位 | `ST_IMG` 是否增长、何时增长 |
| 3 | **LUT 轴序（a=Y, b=Cr, c=Cb）** | 地址表 §8.1b 四条判据全灭；沿用 NOVA 的 LIKELY | 加载一张已知色偏的 LUT，看颜色往哪个方向偏 |
| 4 | **A 站点上下文的栈深度够不够** | 未知。本载荷最深路径 `gx9_loader_entry(32) + cube_convert(264) + p_fread→fs_read 固件内部`，约 300 B + 固件内部用量。原始路径只调 `0x83F7BF94`（它自己 `sub sp,#0xbc`），所以原路径的栈需求也不小 —— 但没有证据表明余量够 | 开机异常/重启循环 → 首先怀疑栈；可把 `GX9_MAX_CUBE_BYTES` 调小或用小 N 的 `.cube` 对照 |
| 5 | **`fs_read` 在文件末尾的行为** | 地址表 §6.7 记 GX80 上会返回 `0x8000xxxx` 而非 0。GX9 未验证。`cube.c` 两种情况都能退化处理（但会丢尾部数据） | 看 `ST_CONV`：若是 `-6 (CUBE_E_COUNT)` 就是这个问题 → 说明 §1.1 的 `p_fsize` 没生效 |
| 6 | **`fs_open` 能否接受 `a:\LUTS\` 子目录** | 路径规范化函数 `0x840E59BC` 处理 `:` 与大小写折叠，但「子目录是否存在、要不要先创建」未验证 | `ST_CONV=-1` 且 `ST_PATH=-1` → 换 `a:\GX9.CUB`（根目录，第 3 个候选） |
| 7 | **正常 P 模式下 blob 区是否仍全 FF** | 交接文档 §3.3 待办；service mode 已验 608 KiB 全 FF | 开机进正常模式后定点读 `0x84758000` 前 64 B |
| 8 | **整条链路（hook → trampoline → image 改写）** | 本包与 `GX9_lut.bin` 是同一条链，只是载荷不同。**`GX9_lut.bin` 的「画面反相」验证还没做过** | 推荐顺序：`stage1` → `GX9_lut.bin`（看是否反相）→ 本包 |

### 6.1 已知风险（非缺陷，但要知情）

| 风险 | 说明 |
|---|---|
| **启动路径耗时** | 读一个 33³ 的 `.cube`（约 1.4 MB 文本）要几百毫秒。A 站点在开机路径上，如果固件有看门狗且余量小，可能表现为开机变慢甚至重启。护栏是 16 MiB 上限 + 建议用小 N（17³/33³） |
| **`.work` 是 53.7 KiB 的 NOLOAD 区** | 它在镜像里是 0xFF，`cube_convert` 会写满自己要用的部分（已核：它先写 `line`/`chunk`，`b0` 与 `planes` 都在 `started` 之后才写，没有「读未初始化」的路径）。但如果将来有人改了 `cube.c` 使其读工作区初始值，这条就不成立了 |
| **`.bss` 5.3 KiB 需要入口清零** | 已实现（只一次，§2.4）。若有人把 `g_boot_state` 挪进 `.bss`，构建脚本会报错（检查 2b） |
| **没有跨进程/跨任务的互斥** | `p_fopen` 的单流状态是全局的。本载荷只在 A 站点读卡（每次开机一次），`ip_edit` 不读卡，所以不冲突。但若将来在别处也读卡，要自己加锁 |

---

## 7. 产物清单

| 文件 | 大小 | 说明 |
|---|---|---|
| **`out/packages/GX9_cube.bin`** | 102,538,240 B | **可刷包**（公钥 + A 站点 hook + 10,705 B 载荷）<br>sha256 `d3f97830d119c23e47a096697ad391e965273df60ebca92155c077f16556a31f` |
| **`out/GX9CUBE.bin`** | 10,705 B | 载荷 blob（拷到卡上不需要，它已经编进包里）<br>sha256 `ef3fbfeb9bce62f3420726f8bbcd2c51af9bdea45078184d320b1b62a3153855` |
| `port/gx9_plat.h` | — | GX9 固件 API 绑定（含 §1 两条勘误的完整说明） |
| `port/gx9_plat.c` | — | plat 子集实现 + 自实现的 memcpy/memset/memmove |
| `port/gx9_cube.c` | — | loader 入口 + C trampoline + ip_edit |
| `port/gx9_blob.ld` | — | 链接布局（含 5 条 ASSERT） |
| `port/gx9_hostsim.c` | — | wasm 侧探针（不进相机载荷） |
| `tools/gx9_cbuild.py` | — | 构建 + 6 道自校验 |
| `tools/gx9_cube_test.py` | — | 等价性测试（wasm vs 上游 numpy 参考） |
| `tools/gx9_pkgdiff.py` | — | 包内改动范围比对 |

### 7.1 SD 卡上放什么

```
a:\LUTS\GX9.CUB      ← 首选（8.3 名字；"GX9.CUB"，不是 "GX9.cube"）
a:\LUTS\LUT.CUB      ← 备选
a:\GX9.CUB           ← 再备选（根目录，排除子目录问题）
```

选哪个由 `ST_PATH` 告诉你（0/1/2）。三个都没命中 → `ST_PATH = -1`。

### 7.2 出厂前的最后确认（纯离线，已全过）

```bash
python gx9_analyze.py verify                                  # 25 通过 / 0 失败
python tools/gx9_chain.py check                               # 5 项全绿（旧链路未坏）
python tools/gx9_cbuild.py check                              # 6 道全过
python tools/gx9_cube_test.py                                 # 等价性 5 用例全过
python tools/gx9_pkgdiff.py out/packages/GX9_cube.bin         # 区域外 0 字节
python tools/gx9_build.py verify out/packages/GX9_cube.bin    # 签名 / CRC / 版本号
```

---

## 8. 一句话总结

**「从卡读 `.cube`」的载荷做完了，纯离线能验的全验了** —— 包括与上游 numpy 参考的逐字节比对、
2396 条指令的双解码器交叉、包内改动范围 0 字节越界。
**剩下的全是真机问题**，其中最该先回答的还是交接文档里那条：
`GX9_lut.bin` 刷上后画面会不会反相（那是整条链的判据，本包只是换了载荷）。

---

## 9. auto 模式（2026-12-06 新增）

同一份 `gx9_cube.c` 现在支持 `-DGX9_AUTO_ENTRY=1`：入口改名 `gx9_auto_entry`，
链接脚本 `port/gx9_auto.ld`，hook 点从 `0x83F7905E` 换到 `0x83F79020`，
尾调用从 `0x83F7BF94` 换到 `0x841B5DBC`。这样每次开机都执行 loader，不依赖三键。
产物 `out/packages/GX9_auto.bin`（sha256 `29a7a9ed…`），**未刷**。
详细地址、验证与风险见 `out/analysis-auto-trigger.md`。
