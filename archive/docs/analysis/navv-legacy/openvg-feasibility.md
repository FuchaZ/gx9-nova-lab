# GX9 能否走 Luminol 那条内核 OpenVG HUD 浮窗路线

> **状态（2026-12-14）：已合并到 [`OpenVG路线-总览-2026-12-14.md`](openvg.md)。**
> 本文保留为证据与时间线（26/26 VG 的逐字节推导）；现行结论以总览为准。

> 2026-12-13 · **可行性研究**（只读分析，未改任何源码、未写卡、未碰相机）
>
> 结论一句话：**可行**。GX9 的 OpenVG 栈比原先估计的更完整——不仅有 API，
> 固件自己就在每帧用它在 present 之前绘制；且**不需要任何一次上机补 dump**，
> program + postboot1 的官方明文可以离线重建，全部 API 地址已逐字节核准。
>
> 本文每条判断都标证据等级：
> **A** = 逐字节/可复验的结构事实；**B** = 结构吻合（序言、调用形态、常量组合）；
> **C** = 推断（有多条间接支持，但没有直接字节对证）。
> 附「本轮否证」一节，记录三条被我实测推翻的假设，避免后来者重走。

---

## 0. 与原始设想的差异（先看这一节）

派发来的任务基于四个前提，其中**两个需要修正**，一个大幅简化：

| 原设想 | 实测 | 影响 |
|---|---|---|
| 「函数体大概率不在已 dump 范围」 | ✅ 成立，但**不需要 dump** —— postboot1 可离线解密 | Q4 从「N 次上机」变成「0 次」 |
| 「GX9 固件里这套栈存在但入口未定位」 | ✅ 已定位，且**固件自己在用** | Q1 从「待查」变成「已证」 |
| 「28 个固件图形入口地址全部来自 s5_v29.json，一个都不能直接搬到 GX9」 | ⚠️ **部分可搬**：VG 库内部间距与 S5 完全一致，用 delta 可精确映射（A 级，6 条独立交叉验证）；EGL 库**不可**用同一 delta | 需要区分对待 |
| 「Luminol 的 LUT 浮窗不自己写像素，调内核 OpenVG」 | ✅ 成立，GX9 有对应能力 | 路线模型可复用 |

---

## 1. 静态覆盖：为什么不需要上机补 dump

### 1.1 离线重建（A 级）

`tools/fw15_extract.py` 已具备全部条件：AES key `27e7c02234c61867935861fe5fb823d0`、
`.nova-src/installer/gx80inst/aes5.py` 解密模块、UPD 目录里逐组件的签名 sha256。

| 组件 | 大小 | 加载基址 | 解密结果 |
|---|---|---|---|
| `program` | 9,895,936 B | `0x83E80000` | SHA-256 校验 **OK** |
| `postboot1` | 4,456,448 B | `0x847F0000` | SHA-256 校验 **OK** |

两者合计覆盖 **`0x83E80000 .. 0x84C30000`（14.35 MB）**，即除
`postboot2/3/4/5` 与 `osddata` 之外的图形栈全部。

交叉验证：`postboot1.bin[:0x10000]` 与既有 RAM dump
（`out/mem/main_83e80000_00980000.bin` 的尾部 64 KiB）**逐字节相同**。
这与 `GX9-地址表-v0.md` §1.1 的 postboot1 基址推导互为印证。

> 复现脚本：`out/openvg-probe/extract_pb1.py`（产物落在 `out/openvg-probe/`，
> 不写 `out/fw15/`，避免与主会话产物冲突）。

### 1.2 唯一需要上机读的东西（A 级，但不阻塞）

静态镜像里的全局变量以 PC 相对字面量池形式出现，字面量是**链接地址**（`0x07xxxxxx`）。
运行时 = 链接 + `0x80000000`。这三个槽落在 `0x87xxxxxx`，静态镜像内没有其内容：

| 槽 | 链接地址 | 运行时 | 用途 |
|---|---|---|---|
| EGL 线程状态结构指针 | `0x07E67774` | `0x87E67774` | 37 个 EGL 函数共用的线程状态 |
| VG 全局结构基址 | `0x07E5BEE0` | `0x87E5BEE0` | `0x848D3E0C/3E12/3E6A/3E70/3E8E/3E9A/3EA0` 访问器共用 |
| VG 错误码槽 | `0x07E5FB34` | `0x87E5FB34` | `0x848D57D0/57D6` 读写 |

**这三处只影响运行时联调（想看真实指针值），不影响静态推导**，所以判断为不阻塞。

---

## 2. Q1 · GX9 有可调用的 OpenVG API 吗

**答：有，且是完整的 OpenVG 1.1 + DMP PICA200 扩展，固件自己每帧都在用。**

### 2.1 VG 库位置与形态（A 级）

API 簇在 **postboot1 `0x848D3000 .. 0x848D6000`**，底层实现在
`0x84823xxx / 0x84840xxx / 0x8484Exxx / 0x8485Fxxx`。

簇内函数的统一形态（A 级，逐字节）：

```
push {r4..}
bl   0x848D57B0        ; 取 VG 上下文：bl 0x848458B4 -> b.w 0x847F6D3E
cmp  r0, #0            ;   要求 [ctx+0x10] / [ctx+0x28] / [ctx+0x1c] 三者非空
beq  返回
... 按 handle 高 4 位分派： 1=path  2=image  4=paint  5=font-mask
```

`0x848D57B0` 的关键一步（A 级）：`bl 0x848D57B0` → `bl 0x848458B4` →
`b.w 0x847F6D3E`，即 **VG 的"上下文"就是 EGL 的线程状态结构**。
`0x847F6D3E` 是 EGL 的线程状态 getter（37 个 EGL 函数共用同一个）。
这说明 VG 与 EGL 共用一套线程状态，不是两套独立栈。

失败返回码（A 级）：`0x848D3F7C`（`vgGetError`）在无上下文时返回
`movw r1,#0x1007` = `VG_IMAGE_IN_USE_ERROR`；`0x848D465E` 在正常路径返回
`movw r8,#0x1000` = `VG_NO_ERROR`。

### 2.2 完整 VG API 表（A 级 —— 26/26 逐条核准）

**方法**：S5(MC801 2.90) 的 `s5_fw_vg_*` 入口在 program 域相邻排列，其**相对间距**
与 GX9 在 postboot1 的 VG 函数族**完全一致**。取 `s5_fw_vg_setf` 作锚点：

```
DELTA = 0x848D40B6 - 0x065D93BA = 0x7E2FACFC
```

把 registry 里 26 个 `s5_fw_vg_*` 全部按 `+DELTA` 映射，**26/26 首指令都是合法
Thumb 序言**（`push`/`push.w`），无一例外。

| 符号 | S5 原始地址 | 相对锚点 | **GX9 地址** | 首指令 |
|---|---|---|---|---|
| `s5_fw_vg_get_error` | `0x065D9280` | `-0x13A` | **`0x848D3F7C`** | `push {r4,lr}` |
| `s5_fw_vg_flush` | `0x065D92A2` | `-0x118` | **`0x848D3F9E`** | `push {r4,lr}` |
| `s5_fw_vg_finish` | `0x065D92CA` | `-0xF0` | **`0x848D3FC6`** | `push {r4,lr}` |
| `s5_fw_vg_load_identity` | `0x065D92F2` | `-0xC8` | **`0x848D3FEE`** | `push {r4,lr}` |
| `s5_fw_vg_load_matrix` | `0x065D9306` | `-0xB4` | **`0x848D4002`** | `push {r4,lr}` |
| `s5_fw_vg_get_matrix` | `0x065D931E` | `-0x9C` | **`0x848D401A`** | `push {r4,lr}` |
| `s5_fw_vg_translate` | `0x065D934E` | `-0x6C` | **`0x848D404A`** | `push {r4-r6,lr}` |
| `s5_fw_vg_scale` | `0x065D936A` | `-0x50` | **`0x848D4066`** | `push {r4-r6,lr}` |
| `s5_fw_vg_setf` | `0x065D93BA` | `0` | **`0x848D40B6`** | `push {r4-r6,lr}` |
| `s5_fw_vg_seti` | `0x065D93D6` | `+0x1C` | **`0x848D40D2`** | `push {r4-r6,lr}` |
| `s5_fw_vg_setfv` | `0x065D93F2` | `+0x38` | **`0x848D40EE`** | `push {r4-r6,lr}` |
| `s5_fw_vg_getf` | `0x065D9432` | `+0x78` | **`0x848D412E`** | `push {r4,lr}` |
| `s5_fw_vg_geti` | `0x065D9450` | `+0x96` | **`0x848D414C`** | `push {r4,lr}` |
| `s5_fw_vg_getfv` | `0x065D948C` | `+0xD2` | **`0x848D4188`** | `push {r4-r6,lr}` |
| `s5_fw_vg_set_param_i` | `0x065D9572` | `+0x1B8` | **`0x848D426E`** | `push.w {...}` |
| `s5_fw_vg_set_param_fv` | `0x065D961C` | `+0x262` | **`0x848D4318`** | `push.w {...}` |
| `s5_fw_vg_clear` | `0x065D9B0C` | `+0x752` | **`0x848D4808`** | `push.w {...}` |
| `s5_fw_vg_draw_path` | `0x065D9D4E` | `+0x994` | **`0x848D4A4A`** | `push.w {...}` |
| `s5_fw_vg_create_paint` | `0x065D9DA4` | `+0x9EA` | **`0x848D4AA0`** | `push {r4,lr}` |
| `s5_fw_vg_destroy_paint` | `0x065D9DBE` | `+0xA04` | **`0x848D4ABA`** | `push {r4,lr}` |
| `s5_fw_vg_set_paint` | `0x065D9DE8` | `+0xA2E` | **`0x848D4AE4`** | `push {r4-r6,lr}` |
| `s5_fw_vg_get_paint` | `0x065D9E04` | `+0xA4A` | **`0x848D4B00`** | `push {r4,lr}` |
| `s5_fw_vg_destroy_image` | `0x065D9EA0` | `+0xAE6` | **`0x848D4B9C`** | `push {r4,lr}` |
| `s5_fw_vg_draw_subimg_dmp` | `0x065DA76E` | `+0x13B4` | **`0x848D546A`** | `push.w {...}` |
| `s5_fw_vg_draw_path_dmp` | `0x065DA884` | `+0x14CA` | **`0x848D5580`** | `push.w {...}` |
| `s5_fw_vg_create_std_img_dmp` | `0x065DA992` | `+0x15D8` | **`0x848D568E`** | `push.w {...}` |

### 2.3 这不是循环论证：6 条独立语义交叉验证（A 级）

delta 映射若只用 registry 自证是循环的。下表每条都用**与 registry 无关**的
调用点证据独立确认语义，再与 delta 预测对照：

| API | GX9 地址 | 独立语义证据（固件调用点） | delta 预测 | 一致 |
|---|---|---|---|---|
| `vgSeti` | `0x848D40D2` | `0x8480A418`：`r0=0x1131`(VG_SCISSORING)、`r1=0` | 同 | ✅ |
| `vgSetfv` | `0x848D40EE` | `0x8480A42E`：`r0=0x1121`(VG_CLEAR_COLOR)、`r1=4`、`r2=sp` | 同 | ✅ |
| `vgLoadIdentity` | `0x848D3FEE` | `0x84815326`：紧跟 `vgSeti(VG_MATRIX_MODE, 0x1400 PATH_U2S)` | 同 | ✅ |
| `vgClear` | `0x848D4808` | `0x8480A43A`：`(x, w, y, h)`，且前设 SCISSORING/CLEAR_COLOR | 同 | ✅ |
| `vgGetError` | `0x848D3F7C` | 无上下文时返回 `0x1007`（VG_IMAGE_IN_USE_ERROR） | 同 | ✅ |
| `vgCreatePaint` | `0x848D4AA0` | `0x84814F70`：保存返回值，随后作 paint 句柄传给 `setParameter*` | 同 | ✅ |

**6/6 一致** → delta 映射判为 A 级，不是循环论证。

### 2.4 固件自己就在用 OpenVG（A 级，这是最强的可行性证据）

**`0x8480A3C6` 是固件自带的"纯色矩形填充"**，完整链路：

```
vgSeti (VG_SCISSORING = 0x1131, 0)          @0x848D40D2   call@0x8480A418
vgSetfv(VG_CLEAR_COLOR = 0x1121, 4, sp)     @0x848D40EE   call@0x8480A42E
vgClear(x, w, y, h)                          @0x848D4808   call@0x8480A43A
```

细节值得抄（A 级）：

```
0x8480A3D0  ldr   r1, [pc]          ; r1 = 8bit→float 颜色查表基址
0x8480A3D6  ubfx  r2, r0, #0x10, #8 ; 拆出 a/r/g/b 四通道
0x8480A3DE  vldr  s0, [r2]          ; 查表得 float
0x8480A3E6  vstr  s0, [sp]          ; 依次写入 sp[0..3]
...
0x8480A41E  adds  r1, r5, r4        ; r1 = y + h
0x8480A424  ldrh  r0, [r0, #0xa]    ; r0 = 屏幕高（来自结构 +0xa）
0x8480A426  subs  r5, r0, r1        ; r5 = screen_h - (y + h)  ← Y 轴翻转
```

- **Y 轴翻转用屏幕高**：与 Luminol 的 `s_cur_surf_h` 语义完全一致（OWNS-UI 里
  "OpenVG bottom-up Y flip MUST use full EGL surf_h"）。
- **颜色 8bit → float 用查表**：与 Luminol `ui_u8_to_f32` 的隐含假设一致。
- 调用者：`0x847F3036 / 0x847F3064 / 0x847F3078 / 0x847F308C`，全部在
  函数 `0x847F2F3E` 内 —— 而 `0x847F2F3E` 是**渲染主函数里 present 之前**调用的
  纯 VG 绘图层（见 §3.3）。**这就是"GO1X 固件自己每帧用 OpenVG 画东西"的铁证。**

补充证据：

- `0x847F7518` `"Digital Media Professionals Inc."`，紧跟
  `0x847F754C` `" OpenGL"` / `0x847F7554` `" OpenVG"` / `0x847F755C` `" OpenGL_ES"`
  （DMP PICA200 全套图形栈）
- `0x8495E070` `"Photo %d - OpenVG error %d"` —— **固件自身运行时会报 OpenVG 错误**
- `0x84B4CBF0` 段有 DMP VG 扩展符号名：`vgCreateImageStandardDataDMP` /
  `vgCreateImageDataDMP` / `vgDrawPathDataDMP` / `vgDrawSubImageDMP` /
  `vgMultiDrawImageDMP` / `vgDrawSubImagesDMP` / `vgDrawPathDataArraysDMP`
- 调用规模：指向 VG 簇的 BL 目标 **109 个**，站点上千；单 `vgSeti` 一类就有
  **140 个调用点**，分布在 `0x84808xxx / 0x84814xxx / 0x84815xxx / 0x848E7xxx / 0x847FFxxx`

### 2.5 EGL 层：delta **不成立**，但有等价能力（A 级，含反证）

**反证（重要）**：把 S5 的 8 个 `s5_fw_egl_*` 按 S5→GX9 的 program 域 delta
（`0x7E33761E`）映射，**只有 2 个落点首指令正常，其余 6 个是普通数据/中段代码**。
所以 **EGL 库不能套用 VG 的 delta，也不能套 program 域 delta**。

改用「函数体内 EGL 常量指纹 + 调用形态」单独定位，结果（B 级→A 级）：

| 能力 | GX9 地址 | 判据 |
|---|---|---|
| 线程状态 getter | `0x847F6D3E` | `ldr r0,[pc]` 取 `0x07E67774`，`cbnz` 惰性初始化 |
| 状态结构初始化 | `0x847F6D04` | 写 `[+0]=x`、`[+4]=0x3000`(SUCCESS)、`[+8]=0x30A0`(GLES)、`[+0xc..+0x38]=0` |
| 核心等待/派发 | `0x847F7024` | 9 个调用者（含 `0x847F83BE`） |
| 按 api 分派 | `0x847F6E8C` | `sub r1,#0x3000; subs r1,#0xa0` → `cmp 0/1/2` = GLES/VG/GL |
| **`eglBindAPI`** | **`0x847F7128`** | `cmp r5,#1/#2` 合法；`movw 0x30A0/0x30A1/0x30A2` 三者齐备；非法返回 `0x3008` |
| **`eglGetError`** | **`0x847F8392`** | 读 `[+8]`、`[+4]=0x3000`、返回旧值 |
| **`eglWaitClient`** | **`0x847F83AE`** | 地址表 A 级（`70b543f2 0005fef7`） |
| **`initialize`+bindAPI** | **`0x847F83D2`** | 对 `0x30A0/0x30A1/0x30A2` 各 `bl 0x847F7024`，再逐个 `bl 0x847F6E8C` 校验 `==0x3000` |
| **`eglGetCurrentContext`** | **`0x847F99E8`** | 按 `[+8]` 分派：GLES→`[+0xc]`、**VG→`[+0x10]`**、GL→`[+0x14]`；先校验 `[+0x18]/[+0x1c]/[+0x14]` 非空 |
| **`eglGetCurrentSurface`** | **`0x847F995E`** | `cmp r5,#0x305a`(READ) / `#0x3059`(DRAW)，非法写 `0x300c` |
| **`eglQuerySurface`** | **`0x847F8104`** | 参数含 `0x3057`(EGL_WIDTH)；错误码 `0x3008/0x300d/0x3001` |

**关键点（A 级）**：`eglGetCurrentContext` 对 `EGL_OPENVG_API` 返回
**`status[+0x10]`**。Luminol 的 overlay 前置校验 `eglGetCurrentContext() != 0`
在 GX9 上直接可用，且不需要知道结构布局以外的任何东西。

### 2.6 VG 状态「读」能力齐全（A 级 —— 决定 HUD 能否不污染原生 UI）

Luminol 的 overlay 靠 13 个 `vgGeti` + `vgGetf` + `vgGetfv` + 2×`vgGetPaint`
保存原生状态、画完逆序恢复。GX9 这四项**全部存在且返回有效值**：

| getter | GX9 地址 | 形态（逐字节） |
|---|---|---|
| `vgGetf` | `0x848D412E` | `push{r4,lr}` → `bl ctx` → `vldr s0,[pc]` 默认值 → `bl 0x8482B378` → `vmov r0,s0` |
| `vgGeti` | `0x848D414C` | `push{r4,lr}` → `bl ctx` → `mov.w r0,#0` → `b.w 0x8482B3B0` |
| `vgGetfv` | `0x848D4188` | `push{r4-r6,lr}` → `bl ctx` → `b.w 0x8482B588` |
| `vgGetPaint` | `0x848D4B00` | `push{r4,lr}` → `bl ctx` → `mov.w r0,#0` → `b.w 0x84851A6C` |

**结论**：Luminol 那套「保存 13 态 + 4 矩阵 + 2 paint → 绘制 → 逆序恢复」的模型
在 GX9 上**逐项都有对应能力**，不需要降级为"只写不恢复"。

---

## 3. Q2 · UI 渲染 pass 在哪，消息与 GUI 绘制是什么关系

**答：渲染在 postboot1 的显示框架里，不在 program 的 UI 任务里。**
UI 任务（program）通过消息与全局状态**驱动**它，两者是"请求-渲染"关系。

### 3.1 UI 任务侧（program，A 级）

```
0x83F6D59C  sub  sp, #0x18
0x83F6D59E  movs r1, #0x14
0x83F6D5A0  mov  r0, sp
0x83F6D5A2  blx  #0x841B4CB8        ; memset(sp, 0, 0x14)
0x83F6D5A6  mov.w r4, #-1
0x83F6D5AA  bl   #0x83F6CED4        ; 任务前置
0x83F6D5AE  movs r0, #0xC1          ; ★ 队列 id = 0xC1
0x83F6D5B0  mov  r2, r4             ; timeout = -1
0x83F6D5B2  mov  r1, sp
0x83F6D5B4  bl   #0x8421AE16        ; ★ msg_recv(0xC1, sp, -1)
0x83F6D5B8  adds r1, r0, #2
0x83F6D5BA  beq  #0x83F6D638        ; -2 → 合成空闲 tick
0x83F6D5BC  adds r0, r0, #1
0x83F6D5BE  beq  #0x83F6D638        ; -1 → 合成空闲 tick
0x83F6D5C0  ldr  r0, [sp, #8]       ; ★ 消息 id
...
0x83F6D638  movs r0, #0xC1          ; 空闲 tick {0xC1, 0xE8, ...}
0x83F6D63A  str  r0, [sp]
```

与既有文档 `out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md` 完全一致。

消息分派函数 **`0x83F6D448`**（B 级）：按 `[r4+4]` 做 switch，实测 case：

```
5 → 0x842657B8      0x2B → 0x83F778DC     0xB4 → 0x842657B8
9 → 0x841AD690      0x2C → 0x840A0294     0xE9 → 0x84253298
0xB → 0x8425B802    0x2F → 0x840A0294     0x3006 → ...
0xE → 0x84251710    0x30 → 0x840A0294
0x6B → 0x83F77B8C
```

> ⚠️ `0x83F6D448` 的 case 分支全是业务处理（照片/DISP/NET 等），
> **没有一条直接落到 VG 绘制**。这印证了 §3.2 的结论。

### 3.2 `KCSPEC_ARM_OPENVG` 与 `GUI_CMD_RAWDEV_WB_*` 的真实性质（A 级否证）

派发任务猜测它们可能是挂点。实测三条查法**全部 0 命中**：

| 字符串 | 地址 | u32 引用 | LDR-literal 引用 | MOVW/MOVT 引用 |
|---|---|---|---|---|
| `KCSPEC_ARM_OPENVG` | `0x847F69CC` | 0 | 0 | 0 |
| `GUI_CMD_RAWDEV_WB_MULTI_REDRAW` | `0x847F6A38` | 0 | 0 | 0 |
| `GUI_CMD_RAWDEV_WB_MULTI_MOVING` | `0x847F6A60` | 0 | 0 | 0 |

它们与相邻的 `Create context!` / `Init Framework!` / `Terminate framework!` /
`CHANGE INDEX - COVER %d` / `SWITCH DISPLAY EVF %d` 一样，属于**日志/调试名表**。
**不能当挂点线索，也不要用它们做 pattern 搜索。**

### 3.3 真正的渲染 pass（B 级，链条逐层可验）

```
0x84878A44   框架回调/任务入口（无 BL 调用者、无 u32 引用 → 指针表注册）
   └─ bl 0x848782DE     显示模式切换（cmp r4,#3/#5/#6）
        └─ bl 0x848E4B20  渲染封装（末尾 bl 0x8487775E 写全局 +0x40）
             └─ bl 0x847F32A0   ★ UI 渲染主函数
```

`0x847F32A0` 内部（A 级，逐条）：

```
0x847F32AC  bl 0x8408D31C        ; 显示相关
0x847F32B2  bl 0x8408D314
0x847F32D8  bl 0x847F422E        ; 取色板项(idx) → sp
0x847F32DE  bl 0x847F4224        ; 交换(ldrd/strd 成对)
0x847F330C  bl 0x847F40C4        ; commit(idx)  → 0x847F1FAC → bl 0x8480A020
0x847F3314  bl 0x847F420A        ; ★ present
0x847F3322  bl 0x847F40C4        ; 第二次 commit
0x847F3328  bl 0x847F420A        ; ★ present（第二缓冲/第二屏）
0x847F344C  bl 0x847F2F3E        ; ★ 纯 VG 绘图层（见下）
0x847F3454  bl 0x847F420A        ; ★ present
```

**present 落地**（A 级）：

```
0x847F420A  push {r3,r4,r5,lr}
0x847F4214  ldr  r0, [r4, #0x2c]   ; 从对象取 buffer
0x847F4216  ldr  r0, [r0, #4]
0x847F4218  bl   0x8480A442        ; ★ SWAP funnel（地址表 A 级站点）
0x847F421E  ldr  r0, [sp]          ; 取回帧计数
0x847F4220  strh r0, [r1, #0xe]    ; 写回 [结构+0xe]
```

`0x8480A442` 内 `bl 0x84809F10` 取帧计数；函数 `0x8480A3C6` 尾部
`0x8480A460` 处 `b.w 0x848D3FC6`（= `vgFinish`）尾调 VG 簇。

### 3.4 ★ 最关键的借鉴点：固件自己在 present 之前画 VG（A 级）

`0x847F2F3E`（由渲染主函数在 present 之前调用）是**纯 VG 绘图层**，其内部：

```
0x847F2F5C  vldr s17, [r4]          ; 取位置/缩放
0x847F2F60  ldrh r0, [r4, #0x20]
0x847F2F74  bl   0x841D1758         ; 坐标变换
...
（多处 bl 0x8480A3C6 = vgSeti/vgSetfv/vgClear 三连）
```

**这意味着 GX9 的帧结构是**：

```
渲染主函数 0x847F32A0
  ├─ 绘制原生 UI（含 0x847F2F3E 这类 VG 绘图层）
  ├─ vgFinish（0x8480A460 尾调）
  └─ present（0x847F420A → 0x8480A442）
```

**与 Luminol 完全同构**：Luminol 的 `s5_ui_render_overlay` 也是在
`eglSwapBuffers` 内部、原生 UI 之后插入自己的 VG 绘制。
所以 **HUD 只需在 present 之前插一段 VG 绘制**，不需要另建 pass。

### 3.5 推荐挂点（按风险从低到高）

| 位置 | 地址 | 优点 | 风险 |
|---|---|---|---|
| **A. commit 之后、present 之前** | `0x847F330E..0x847F3314` | 原生 UI 已画完，缓冲未提交 | 中：需保证 VG 上下文有效 |
| **B. present 封装入口** | `0x847F420A` | 与 Luminol 的 swap hook 同位置模型 | 中：会被调用 6 次/帧，需幂等 |
| **C. SWAP funnel** | `0x8480A442` | 与地址表既有 A 级站点一致 | 高：内部含帧计数写回 |
| **D. 渲染主函数入口** | `0x847F32A0` | 每帧恰好一次 | 高：早于原生 UI，会被覆盖 |

**建议选 A 或 B**。A 的精确字节（供后续 patch）：

```
0x847F330C  00 f0 da fe      bl 0x847F40C4      (commit)
0x847F3310  65 48            ldr r0, [pc, #0x194]
0x847F3312  80 30            adds r0, #0x80
0x847F3314  00 f0 79 ff      bl 0x847F420A      (present)  ← 在此前插入
```

---

## 4. Q3 · FDL 字体在哪，是不是 Luminol 那样的 PATH 矢量字形

**答：是 PATH 矢量字形，与 Luminol 同构；字体数据在 `osdover`，postboot1 里另有一份内置。**

### 4.1 字体数据位置（A 级）

`osdover` 组件已离线解出（8,781,824 B，SHA-256 OK，`out/openvg-probe/osdover.bin`），
内含 **7 处 `FDL Font` 块**：

| 文件内偏移 | 结构 |
|---|---|
| `0x00000000` | 主块（头部字段不同，无偏移表） |
| `0x00019AC0` | 435 字形，31,699 B |
| `0x000DCE10` | 带头部 `info` 段标签 |
| `0x00123B74` | 较小块 |
| `0x0012B4EC` | 447 字形，32,843 B |
| `0x00228FD0` | 417 字形，30,048 B |
| `0x002A6110` | 28 字形，1,999 B |

postboot1 内另有内置 blob **`0x849883D0`**（47 字形，2,500 B），
说明**不依赖外部文件也能画字**。

块结构（B 级）：

```
+0x00  "FDL Font" + 8×00       16 B 魔数
+0x18  0x002e / 0x0013        字号/层级
+0x1C  0xffe7 / 0x4c          基线/度量
+0x40  u16 单调不减偏移表      ← 字形目录
       之后                    字形记录
```

### 4.2 判定为矢量（三重判据，A 级）

**A. 体量判据**（A 级）

| 块 | 字形数 | 数据量 | 平均 |
|---|---|---|---|
| `0x19AC0` | 435 | 31,699 B | 72.9 B/字形 |
| `0x12B4EC` | 447 | 32,843 B | 73.5 B/字形 |
| `0x228FD0` | 417 | 30,048 B | 72.1 B/字形 |
| `0x2A6110` | 28 | 1,999 B | 71.4 B/字形 |
| **合计** | **1,327** | **96,589 B** | **72.8 B/字形** |

对照：1-bit 16×16 位图 = 32 B，1-bit 32×32 = 128 B，8-bit 32×32 = 1024 B。
**73 B 只够 1-bit ≤19×19 点阵**，而 CJK 在 ≤19×19 下笔画必然粘连。
官方不会为 CJK 字体做这种取舍 → **位图假设不成立**。

**B. 结构判据**（A 级）

| 指标 | 实测 | 位图应有 |
|---|---|---|
| 最长同值游程 | **2 B** | ≥8 B |
| 众数（最常见字节）占比 | **33–34%** | 常 >50% |
| 唯一字节值 | **66–93 / 256** | 少（点阵颜色有限） |

→ 是几何数据，不是点阵。

**C. 调用判据**（A 级）

字体的绘制**真的走了 OpenVG 路径 API**：

```
0x84814EFA（由 0x848152D4 调用）
  ├─ bl 0x848D4AA0   vgCreatePaint
  ├─ bl 0x848D426E   vgSetParameteri(paint, 0x1A00 VG_PAINT_TYPE,
  │                                   0x1B00 VG_PAINT_TYPE_COLOR)
  ├─ bl 0x848D4318   vgSetParameterfv(paint, 0x1A01 VG_PAINT_COLOR, 4, &rgba)
  ├─ bl 0x848D4A4A   vgDrawPath
  └─ bl 0x848D4ABA   vgDestroyPaint
```

`0x848D4A4A` 内部 `bl 0x848D47C2` / `bl 0x8483FF72(ctx, 2)` —— 句柄类 **2 = path**，与 §2.1 的分派表一致。

### 4.3 FDL 是私有二级格式（写下来免得后来者白费力气）

我尝试把字形记录直接当 OpenVG 路径段流解析，**三种候选解释全部否证**（B 级）：

| 假设 | 自洽率 |
|---|---|
| H1 纯 OpenVG SEG 流（2 B 短整型坐标） | **0 / 432 = 0.0%** |
| H2 u16 坐标点序列（值 < 8192） | 4 / 432 = 0.9% |
| H3 3 字节记录（flag 集中） | 41 / 432 = 9.5% |

字形内部也不是简单的自索引表（"u16 单调且末项 ≤ 切片长" 满足率 0/432）。

**结论：FDL 是私有二级格式（子表 + 轮廓记录），不要试图自己解析；直接调用固件引擎。**

### 4.4 GX9 自有的 FDL 引擎入口（A/B 级）

| 地址 | 首指令 | 作用 | 判据 |
|---|---|---|---|
| `0x848016F8` | `push {r4,lr}` | 字体格式判定（按扩展名） | `adr` 常量实测 `'.FDL'`@`0x84801AF4`、`'.fdl'`、`'.BDF'`@`0x84801B04`、`'.bdf'`、`'.DIF'`@`0x84801B14`、`'.dif'` |
| `0x848017B6` | `push {r4,lr}` | 格式判定 2（按 8/9 字节魔数） | `cmp [r0+4],#8` + `memcmp(...,8)` |
| `0x848018EE` | `ldr r0,[r0]` | 字体槽索引：`slot_table + idx*0x44` | `add.w r1,r1,r1,lsl #4` + `lsl #2` = ×0x44 |
| `0x848018FA` | `push.w {...}` | 槽查找/装载 | 返回 4 / -2 |
| `0x848019EA` | `push.w {...}` | 字体表遍历（上限 0x20 槽） | `cmp r6,#0x20` |
| `0x847FD316` | `push.w {...}` | 文字布局/绘制（UTF-8、调引擎） | 内部 3 次 `bl 0x848018EE` |
| `0x847FD962` | `push.w {...}` | 文字绘制（6 参数） | 3 次 `bl 0x848018FA` |

加载器支持 6 种扩展名（A 级，逐条 `adr` + `memcmp` 实测）：
`.FDL` / `.fdl` / `.BDF` / `.bdf` / `.DIF` / `.dif`（另有 `.TTF/.OTF/.TTC` 字符串在表内）。

### 4.5 S5 的 text 三入口**不能**按 postboot1 偏移搬（A 级否证）

| S5 符号 | S5 地址 | 按 delta 映射到 GX9 | 实际内容 |
|---|---|---|---|
| `text_create_path` | `0x072A09B6` | `0x848299B6` | `strd r2,r3,[r4,#0x5c]`（数据/中段代码） |
| `text_release_path` | `0x072A09BE` | `0x848299BE` | `str r2,[r4,#0x64]` |
| `text_draw_path` | `0x072A09F0` | `0x848299F0` | `strb r7,[r3,#0xb]` |

`PB1_DELTA = 0x7D589000`，但 postboot1 内部布局与 S5 不同 → **delta 不可用**。

---

## 5. Q4 · 要补哪些 dump 才能把这条路线做实

### 答：**不需要补 dump。最少 0 次上机。**

| 内容 | 状态 |
|---|---|
| VG API 26 个入口 | ✅ 静态已定（A 级） |
| EGL 10 个关键能力 | ✅ 静态已定（A 级） |
| VG 状态读写（13 态 + 4 矩阵 + 2 paint） | ✅ 全部存在（A 级） |
| UI 渲染 pass 与挂点 | ✅ 静态已定（B 级） |
| FDL 引擎入口 | ✅ 静态已定（B 级） |
| 字体数据 | ✅ 已离线解出（A 级） |
| 3 个运行时全局槽的**内容** | ⚠️ 需上机读，但不阻塞开发 |

### 5.1 若坚持要上机验证，最小集合（一次即可）

只要读 **一段** 就够（跨度 `0xB894` B，实际可只读 `0x200` B 的首字）：

| 区间 | 长度 | 读什么 | 用途 |
|---|---|---|---|
| `0x87E5BEE0` | `0x40` | VG 全局结构基址 | 确认 VG 全局指针非空 |
| `0x87E67774` | `0x40` | EGL 线程状态指针槽 | 确认 EGL 状态已初始化 |
| `0x87E5FB34` | `0x10` | VG 错误码槽 | 确认无残留错误 |

**建议做法**：先 `0x87E5BEE0` 解引用一次，再读 `[+0x10]/[+0x1c]/[+0x28]` 三个字段
（即 `0x848D57B0` 校验的三个偏移），看是否非空。**一次上机足够。**

### 5.2 明确**不需要**的 dump

- ❌ `postboot1` 全长 —— 已离线解出（4,456,448 B，SHA-256 OK）
- ❌ `program` —— 同上（9,895,936 B，SHA-256 OK）
- ❌ `postboot2/3/4/5` —— 图形栈不在那里（VG 引用零散布）
- ❌ `osdover` —— 已离线解出（8,781,824 B）

---

## 6. Q5 · 结论

### 6.1 判定：**可行**，且**不需要上机即可进入实现**

| 维度 | 结论 | 等级 |
|---|---|---|
| 有可调用的 OpenVG API | ✅ 完整 1.1 + DMP 扩展，26 个入口 | **A** |
| EGL 支持 OpenVG 客户端 API | ✅ `eglBindAPI`/`initialize` 显式处理 `0x30A1` | **A** |
| VG 状态可读（能保存/恢复，不污染原生 UI） | ✅ `vgGeti/getf/getfv/getPaint` 全在 | **A** |
| 有可插入的每帧渲染点 | ✅ `0x847F32A0`，present 前 | **B** |
| 固件自己在 present 前画 VG | ✅ `0x847F2F3E` | **A** |
| FDL 字体是 PATH 矢量 | ✅ 72.8 B/字形，走 `vgDrawPath` | **A** |
| 需要补 dump | ❌ **不需要**（0 次上机） | **A** |
| 需要改 navv4 | ❌ 本轮未改，也不建议现在改 | — |

### 6.2 与 Luminol 的对应关系（可照抄 / 必须重写）

**可以照抄的部分**（模型层面）：

- `s5_ui_render_overlay` 的三段式：前置校验 → 保存 13 态 + 4 矩阵 + 2 paint → 绘制 → 逆序恢复
- 前置校验的三条件：`eglQueryAPI() == EGL_OPENVG_API` / `ctx != 0` / draw surface 匹配
- Y 轴翻转用**屏幕高**（GX9 `0x8480A426` 就是这么做的）
- HUD 注册模型：`register_hud` + `set_hud_visible` + `render_active_huds`
- 颜色 8bit → float 的查表做法

**必须重写的部分**（地址层面）：

| 项 | Luminol (S5) | GX9 |
|---|---|---|
| VG 库 | program `0x065D9280..` | **postboot1 `0x848D3F7C..0x848D568E`** |
| EGL 库 | program `0x064C0D74..` | **postboot1 `0x847F6D04..0x847FABxx`** |
| FDL 文本 | postboot1 `0x072A09B6/9BE/9F0` | **`0x848016F8/17B6/18EE/18FA/19EA` + `0x847FD316/FD962`** |
| swap 挂点 | S5 的 `eglSwapBuffers` | **`0x847F420A` → `0x8480A442`** |
| FDL 上下文 | `0x0B14BF44/4C/50` | **未定位到等价全局**（见 §6.4 缺口 1） |

### 6.3 建议的实施路径（若决定切换路线）

1. **先做只读验证**（不上机）：用 `out/openvg-probe/q4_delta_map.py` 复算 26 个地址，
   与本机明文逐字节对照。
2. **写一个纯探测 HUD**：只画一个 `vgSetfv(VG_CLEAR_COLOR)+vgClear` 的小方块，
   挂 `0x847F330E..0x847F3314`（commit 之后、present 之前）。
3. **验证不污染**：每次绘制前 `vgGeti` 三个最敏感的态（`VG_MASKING`/`VG_SCISSORING`/
   `VG_MATRIX_MODE`），画完恢复，比对前后值。
4. **再加文字**：走 `0x847FD316`/`0x847FD962`，先只画 ASCII，确认不崩。
5. **最后接 LUT**：HUD 内容接现有 LUT 数据。

### 6.4 已知缺口（如实记录，未解决）

| # | 缺口 | 影响 | 下一步 |
|---|---|---|---|
| 1 | **FDL 上层"上下文"全局未定位** | Luminol 用 `0x0B14BF4C` 直接操作 FDL 上下文；GX9 的等价槽没找到 | 反汇编 `0x848018FA`（槽查找）的入参来源 |
| 2 | `0x84878A44` 的注册位置未找到 | 影响"什么时候第一次渲染"的预期 | postboot2/3/4/5 里搜 u32 |
| 3 | `0x8480A442` 内部帧计数语义未完全解 | 只影响诊断，不影响绘制 | 反汇编 `0x84809F10` |
| 4 | 3 个运行时槽内容未读数 | 只影响联调断言 | 一次上机即可（§5.1） |
| 5 | VG 上下文结构完整布局未定 | 若要做比 Luminol 更激进的接管才需要 | 跟踪 `0x848D57B0` 全部分支 |

### 6.5 若"不可行"会是什么样（对照，说明我不是只找正面证据）

满足任一条我就会判不可行，而三条都**没有**被观测到：

- ❌ 找不到 VG 绘制 API → 实际找到 26 个，且 6/6 独立交叉验证
- ❌ EGL 不支持 OpenVG 客户端 API → 实际 `0x847F83D2` 显式 bind 并校验 `0x30A1`
- ❌ 无法保存/恢复 VG 状态 → 实际 4 个 getter 齐全
- ❌ 固件根本不用 VG（那 API 可能是死代码）→ 实际 `vgSeti` 有 140 个调用点，
  且 `0x847F2F3E` 每帧在 present 前调用

---

## 7. 本轮否证（避免后来者重走）

| 假设 | 否证方式 | 结论 |
|---|---|---|
| `0x11xx` 密集区 `0x84129000..0x8412BFFF` 是 OpenVG 实现 | `0x8413CACE` 反汇编：`push{r4,lr}; movw r4,#0xffff; ldrh r3,[r2]; strb r1,[r2,#2]` —— 按 u16 key 查 8 字节表项的 setter | **不是 OpenVG**，是寄存器 ID 表 |
| `0x1000..0x1008` 是 VG 错误码族 | 全镜像 393 处散布在 `0x83F6xxxx..0x8432xxxx`；`0x1000`=4096 是常见缓冲区大小 | 只有在 **VG 实现簇内**统计才有意义（簇内 12 + 底层 121 处） |
| `0x848D4844` 是 `vgDrawPath` | 反向 delta：落在 `vgClear`(+0x3C) 与 `vgDrawPath`(-0x206) 之间；底层 `0x84840596` 含 `0x1005 VG_UNSUPPORTED_IMAGE_FORMAT_ERROR` | **是 image 类绘制入口**；真正的 `vgDrawPath` = `0x848D4A4A` |
| EGL 库可用 program 域 delta 映射 | 8 个 `s5_fw_egl_*` 映射后仅 2 个首指令正常 | **不可**，必须用常量指纹单独定位 |
| S5 postboot1 的 text 入口可按偏移搬 | 3 个落点全是数据/中段代码 | **不可**，须用 GX9 自有 FDL 引擎入口 |
| `KCSPEC_ARM_OPENVG` / `GUI_CMD_RAWDEV_WB_*` 是挂点线索 | 三种查法（u32 / LDR-literal / MOVW-MOVT）全部 0 引用 | **不是**，是日志名表 |

### 7.1 工具坑（会直接影响结论正确性）

- **capstone 的线性反汇编一遇数据区就停**，在 9.9 MB 混合镜像上几乎不可用
  （我第一版就是这样拿到"0 个调用者"）。必须自己按 16 位半字手工解码。
- **`MOVT` 的编码是 `0xF2Cx`**，掩码必须用 `(hw1 & 0xFB00) == 0xF200`；
  我一开始用 `(hw1 & 0xFBF0) == 0xF240`，把 **3,774 条 MOVT 全漏了**，
  导致所有"地址构造"类引用都查不到。
- 正确编码：
  - `BL`：`(hw1 & 0xF800)==0xF000 && (hw2 & 0xD000)==0xD000`
  - `B.W`：`(hw1 & 0xF800)==0xF000 && (hw2 & 0xD000)==0x9000`
  - `MOVW/MOVT`：`(hw1 & 0xFB00)==0xF200 && !(hw2 & 0x8000)`，`hw1 & 0x80` 区分
  - `LDR(literal)`：`(hw1 & 0xF800)==0x4800`，目标 `((addr+4)&~3) + imm8*4`

---

## 8. 产物与复验

### 8.1 新增文件（只在这两处）

```
docs/analysis/OpenVG-可行性-2026-12-13.md      ← 本文
out/openvg-probe/                              ← 脚本与中间数据
```

未修改：`port/gx9/navv4/` 任何文件、`PROGRESS.md`（已归档）、`README.md`、`out/fw15/`。

### 8.2 `out/openvg-probe/` 清单

**基础设施**

| 文件 | 作用 |
|---|---|
| `gx9probe.py` | 从 RAM dump 读地址/字符串（早期版本，postboot1 仅 64 KiB） |
| `gx9img.py` | **统一两段式地址读取**（program + postboot1 全长），核心 |
| `thumbscan.py` | 手工解码扫描（仅 dump 范围） |
| `thumbscan_all.py` | **手工解码扫描（全长镜像）**，核心 |
| `extract_pb1.py` | 离线解密 program / postboot1 / osdover（SHA-256 校验） |
| `disrange.py` | 批量反汇编指定地址 |
| `refs.py` / `xref.py` / `addrbuild.py` | 引用查找（u32 / LDR-literal / MOVW-MOVT） |

**Q1（OpenVG 存在性）**

| 文件 | 产出 |
|---|---|
| `q1_egl_scan.py` / `q1_egl_scan2.py` | EGL getter 的 37 个调用者，定位 EGL 层边界 |
| `q1_enums.py` / `q1_cluster.py` | `0x30A1`(EGL_OPENVG_API) 3 处、EGL/VG 常量分布 |
| `q1_rare.py` / `q1_vgerr.py` / `q1_errcodes.py` | VG 专有常量与错误码族（含误报排除） |
| `q1_apimap.py` | VG 簇 114 个入口的表 |
| `q1_extent.py` | postboot1 头 64 KiB 的 dump 内外目标分类 |
| `q1_verify_4844.py` | **核准 `0x848D4844` 是 image 而非 path** |
| `q1b_strings.py` / `q1b_symtab.py` | 全镜像字符串普查、符号名引用核查 |

**Q2（渲染 pass）**

| 文件 | 产出 |
|---|---|
| `q2_chain.py` / `q2_trace.py` | 调用链回溯（以 BL 目标为函数边界） |
| `q2_pass.py` / `q2_consts.py` | 绘图层区间与 VG 常量分布 |
| `q2_vguser.py` / `q2_regtable.py` | VG 用户代码与注册表回溯 |

**Q3（字体）**

| 文件 | 产出 |
|---|---|
| `q3_osdover.py` / `q3_builtin.py` / `q3_hdr.py` | 字体块定位与头部解析 |
| `q3_glyph.py` / `q3_glyphrec.py` / `q3_verdict.py` | 字形统计与矢量判定 |
| `q3_segparse.py` / `q3_twolevel.py` | 三种格式假设的自洽率（全部否证） |
| `q3_engine.py` / `q3_fdldraw.py` / `q3_ext.py` | FDL 引擎入口与扩展名表 |

**Q4（dump 需求）**

| 文件 | 产出 |
|---|---|
| `q4_runtime.py` / `q4_globals.py` | 3 个运行时全局槽 |
| `q4_delta_map.py` | **26 个 VG 入口的 delta 映射**（核心交付） |
| `q4_crosscheck.py` | **6 条独立语义交叉验证**（核心交付） |
| `q4_egl_delta.py` / `q4_egl_find.py` | EGL delta 反证 + 常量指纹定位 |
| `q4_getters.py` / `q4_getstate.py` | VG 状态读取能力确认 |
| `q4_s5map.py` | S5 偏移映射的否证 |
| `q4_hookpoint.py` / `q4_queryapi.py` | 挂点与精确字节 |

**数据文件**（可由 `extract_pb1.py` 重建，未纳入版本库）
`program.bin` / `postboot1.bin` / `osdover.bin`

### 8.3 一键复验

```bash
cd out/openvg-probe
py -3 extract_pb1.py program postboot1 osdover   # 重建明文 + SHA-256 校验
py -3 q4_delta_map.py                            # 26 个 VG 入口，应全部 OK
py -3 q4_crosscheck.py                           # 应 6/6 一致
py -3 q3_verdict.py                              # 字体矢量判定
```

---

## 9. 给主会话的一句话

**可以切这条路。**
GX9 的 OpenVG 不是"存在但够不着"，而是"固件自己每帧在用、入口全部逐字节可查、
且不需要任何一次上机 dump"。

唯一需要重写的是**地址表**（VG 在 postboot1 的 `0x848Dxxxx`，不在 program），
以及**不要用 S5 的 text 三入口**（布局不同）。模型层面（overlay 三段式、
13 态保存恢复、HUD 注册、Y 翻转用屏幕高）可以整套照搬。

建议先做步骤 2 的"小方块"探测，那是整个路线里风险最低、信息量最大的一次验证。
