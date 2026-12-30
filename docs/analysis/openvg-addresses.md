# GX9 OpenVG / EGL / FDL 地址表（2026-12-13）

> **状态（2026-12-14）：独立地址参考（仍现行）。** 路线结论见
> [`OpenVG路线-总览-2026-12-14.md`](../../archive/docs/analysis/navv-legacy/openvg.md)；本文只维护地址与判据。

> **来源**：并行会话（`openvg-feasibility`）的静态逆向成果 + 本会话的**独立复核**。
> 详细推导见 `OpenVG-可行性-2026-12-13.md`（35 KB，§0–§9）。
> 本文只收录**地址与判据**，供实现直接引用。
>
> **复核方式**（本会话独立做的，未照抄对方脚本）：
> 手工解码 Thumb-2 字节，逐个检查函数序言、参数寄存器使用、movw 常量。
> 下面每一项都标注了复核结论。

---

## 0. 前提：固件已解密

| 文件 | 大小 | 区间 | 校验 |
|---|---|---|---|
| `out/openvg-probe/program.bin` | 9,895,936 B | `0x83E80000..0x847F0000` | UPD 签名 sha256 通过 |
| `out/openvg-probe/postboot1.bin` | 4,456,448 B | `0x847F0000..0x84C30000` | 同上 |
| `out/openvg-probe/osdover.bin` | 8,781,824 B | 字体数据 | 同上 |

**独立交叉验证（本会话）**：`postboot1.bin[:0x10000]` 与我们已有的 RAM dump 尾部
（`out/mem/main_83e80000_00980000.bin` 的 `0x970000..`）**逐字节相同** → 解密可信。

复验命令：`py -3 out/openvg-probe/extract_pb1.py program postboot1 osdover`

---

## 1. EGL（7 个，delta **不适用**，需单独定位）

| 能力 | GX9 地址 | 判据（本会话复核） |
|---|---|---|
| `eglGetCurrentContext` | `0x847F99E8` | `push {r4,lr}; movs r4,#0; bl; cmp r0,#0; beq; ldr r1,[r0,#8]; movw r2,#0x3008` → **读 `[+8]` 的 API 字段** ✓ |
| `eglGetCurrentSurface` | `0x847F995E` | `push.w {r4-r8,lr}; movs r6,#0; mov r5,r0; bl; movw r2,#0x30A0` ✓ |
| `eglQuerySurface` | `0x847F8104` | `push.w {r4-r10,lr}; ldr r6,=const_table; mov r8,r1; mov r5,r0; bl`（4 参数） ✓ |
| `eglBindAPI` | `0x847F7128` | `push.w {r4-r10,lr}; ldr r7,=…; mov r5,r0; movw r6,#0` ✓ |
| `eglGetError` | `0x847F8392` | `movw r4,#0x338; bl; cmp r0,#0; ldr r1,[r0,#8]; movw r2,#0x3000; str r2,[r0,#4]` → **写回 EGL_SUCCESS** ✓ |
| initialize+bindAPI | `0x847F83D2` | 对 3 种 API 各 bind 一次并校验 `==0x3000` |
| `eglWaitClient` | `0x847F83AE` | **A 级**（与 GX80 逐字节相同） |

**缺口**：`eglQueryAPI` 未找到严格形态。**绕过**：直读 EGL 线程状态槽 `[+8]`
（`0x847F6D04` 初始化时写 `0x30A0`，`eglBindAPI` 改的也是 `[+8]`，A 级）。

**注意**：S5 的 8 个 `s5_fw_egl_*` 按 VG 的 delta 映射**只有 2 个落点正常**。
EGL 与 VG 不是同一段代码，**不能用同一个 delta**。

---

## 2. OpenVG（26 个，delta **成立**，26/26 已核准）

**锚点与 delta**：

```
s5_fw_vg_setf   = 0x065D93BA   (S5)
vg_setf (GX9)   = 0x848D40B6
DELTA = 0x848D40B6 - 0x065D93BA = 0x7E2FACFC
```

按 `+DELTA` 映射后 **26/26 首指令都是合法 Thumb 序言**；
另有 6 条与 registry 无关的调用点证据独立确认语义，6/6 一致。

### 2.1 浮窗最小子集（14 个，本会话逐项复核）

| 符号 | GX9 地址 | 复核 |
|---|---|---|
| `vg_geti` | `0x848D414C` | `push {r4,lr}; mov r4,r0; bl; …` ✓ |
| `vg_getf` | `0x848D412E` | 同形态 ✓ |
| `vg_getfv` | `0x848D4188` | `mov r4,r2; mov r5,r1; mov r6,r0` → **3 参数** ✓ |
| `vg_seti` | `0x848D40D2` | `mov r4,r1; mov r5,r0` → (param,value) ✓ |
| `vg_setf` | `0x848D40B6` | 同形态 ✓ |
| `vg_setfv` | `0x848D40EE` | 3 参数 ✓ |
| `vg_set_param_i` | `0x848D426E` | `push.w {r0-r2,r4-r7,lr}; sub sp,#8` ✓ |
| `vg_set_param_fv` | `0x848D4318` | `push.w {r2-r8,r10,lr}` ✓ |
| `vg_get_matrix` | `0x848D401A` | `push {r4,lr}; mov r4,r0; bl` ✓ |
| `vg_load_matrix` | `0x848D4002` | 同形态 ✓ |
| `vg_load_identity` | `0x848D3FEE` | `push {r4,lr}; bl; cmp; beq; pop` ✓ |
| `vg_create_paint` | `0x848D4AA0` | `push {r4,lr}; bl; movs r1,r0; mov.w r0,#0`（无参，返回 handle） ✓ |
| `vg_destroy_paint` | `0x848D4ABA` | 薄封装 ✓ |
| `vg_set_paint` | `0x848D4AE4` | `mov r4,r1; mov r5,r0` → (paint,mode) ✓ |
| `vg_get_paint` | `0x848D4B00` | 薄封装 ✓ |
| **`vg_draw_path_dmp`** | **`0x848D5580`** | `push.w {r4-r10,lr}; sub sp,#0x1c`（DMP 扩展版，Luminol 实际用这个画 rrect） ✓ |

### 2.2 其余（可选/诊断）

| 符号 | GX9 地址 |
|---|---|
| `vg_get_error` | `0x848D3F7C` |
| `vg_finish` | `0x848D3FC6` |
| `vg_clear` | `0x848D4808` |
| `vg_draw_path` | **`0x848D4A4A`** |
| `vg_draw_subimg_dmp` | `0x848D546A` |
| `vg_create_std_img_dmp` | `0x848D568E` |

### 2.3 两条必须记住的纠错

1. **`0x848D4844` 不是 `vgDrawPath`**。它是 image 类绘制入口
   （参数 `r0-r3` + 栈上 `0x30/0x34`，共 8–9 个）。
   本会话独立复核：`push.w {r0-r10,lr}; mov r9,r1; mov r10,r0; mov r4,r2; mov r5,r3; ldr r8,[sp,#0x30]`
   —— 参数个数与 `vgDrawPath`（2 个）不符。**正确地址是 `0x848D4A4A`**。
2. **`vgClear` 的 Y 翻转用屏幕高**：`0x8480A3C6` 的填充序列是
   `vgSeti(VG_SCISSORING,0)` → `vgSetfv(VG_CLEAR_COLOR,4,sp)` → `vgClear(x,w,y,h)`，
   其中 `r5 = screen_h - (y+h)`，与 Luminol 的 `s_cur_surf_h` 语义一致。

---

## 3. FDL 字体（GX9 自有，**不能用 S5 的 `s5_fw_text_*`**）

**A 级否证**：S5 的 `s5_fw_text_create_path/release_path/draw_path`
按 `PB1_DELTA=0x7D589000` 映射到 `0x848299B6/BE/F0`，落点全是数据/中段代码。

GX9 自有 FDL 引擎：

| 功能 | GX9 地址 | 判据 |
|---|---|---|
| 扩展名判定 | `0x848016F8` | `.FDL/.fdl/.BDF/.bdf/.DIF/.dif`（`adr` + `memcmp` 实测） |
| 魔数判定 | `0x848017B6` | — |
| 槽索引（×0x44） | `0x848018EE` | — |
| 槽查找/装载 | `0x848018FA` | — |
| 表遍历（上限 0x20） | `0x848019EA` | — |
| 文字布局与绘制 | `0x847FD316` / `0x847FD962` | — |

**字体确认是 PATH 矢量**（与 Luminol 一致）：

- `osdover.bin` 内 **7 个 `FDL Font` 块**，1,327 字形 / 96,589 B = **72.8 B/字形**
  （位图 1-bit 32×32 要 128 B；CJK ≤19×19 必然粘连）
- 最长同值游程仅 2 B、众数占比 33%、唯一值 66–93/256 → 不是位图
- 绘制真走 `vgDrawPath`：`0x84814EFA` = `vgCreatePaint` → `vgSetParameteri(0x1A00,0x1B00)`
  → `vgSetParameterfv(0x1A01,4,…)` → `vgDrawPath` → `vgDestroyPaint`

**FDL 是私有二级格式，不要自己解析**（三种假设自洽率 0% / 0.9% / 9.5%，全否证）。
必须复用固件引擎。

---

## 4. 挂点：GX9 固件自己就在 present 前用 OpenVG 画

渲染主函数 `0x847F32A0` 的内部顺序（A 级）：

```
0x847F330C  bl 0x847F40C4   commit
0x847F3314  bl 0x847F420A   present        ← 在此前插入 HUD
0x847F344C  bl 0x847F2F3E   ★ 纯 VG 绘图层
0x847F3454  bl 0x847F420A   present
```

`0x847F2F3E` 内部调 `0x8480A3C6`（三连 vgSeti/vgSetfv/vgClear）。

**含义**：固件自己在 present 之前用 VG 画东西，证明
「present 前调 OpenVG」这条路**在 GX9 上是固件自己走的路径**，
不是我们的假设。B 路线的挂点从"推测"变成"照抄固件的做法"。

---

## 5. 运行时槽（3 个，静态拿不到，**不阻塞开发**）

| 槽 | 地址 | 用途 |
|---|---|---|
| EGL 线程状态槽 | `0x87E67774` | `[+8]` = 当前 API（0x30A0/0x30A1/0x30A2） |
| VG 全局结构槽 | `0x87E5BEE0` | `[+0x10]/[+0x1c]/[+0x28]` |
| VG 错误码槽 | `0x87E5FB34` | — |

如需上机确认，**一次足够**：读 `0x87E5BEE0` 再解引用看三个字段是否非空。

---

## 6. 与 Luminol 的差距：从 21 个降到 0

| 层 | 差距表要求 | 现在 |
|---|---|---|
| 挂点 | `eglSwapBuffers` | **不需要**（漏斗更内层，且固件自己在 present 前画） |
| 前置门 EGL | 4 | **4/4 已定位**（`queryAPI` 用直读槽绕过） |
| 绘制 VG | 14 | **14/14 已定位**（26/26 全部核准） |
| 文字 FDL | 3 + 4 全局 | **引擎已定位 6 处**；上层上下文全局仍缺（缺口 #1） |
| 视口 | 2 | 不需要（record 已有） |

**唯一剩下的缺口**：FDL 上层上下文全局（Luminol 的 `0x0B14BF4C` 的 GX9 等价物）。
它只影响**文字绘制**，不影响矩形/图像 HUD。

---

## 7. 工具坑（会直接影响探针结论的可信度）

1. **capstone 线性反汇编遇数据区就停**：在 9.9 MB 混合镜像上拿到的调用者是 0。
   必须按 16 位半字手工解码。
2. **`MOVT` 是 `0xF2Cx`**：掩码必须 `(hw1 & 0xFB00) == 0xF200`。
   用 `(hw1 & 0xFBF0) == 0xF240` 会**漏掉全部 MOVT**（并行会话曾漏 3,774 条），
   导致所有「地址构造」类引用查不到。
3. **`KCSPEC_ARM_OPENVG`(`0x847F69CC`) 是日志名表，不是分派键**，别拿来做 pattern。

> 本会话的教训补充：我第一次扫 OpenVG 常量时用错掩码（`0xFB80`），
> 结果 `total 0`；修正为 `0xFBF0` 后扫到 1149 个。
> 但那次扫描只覆盖到 `0x84800000`，而真正的 VG 在 `0x848D3xxx` —— 所以「扫不到」
> 既可能是掩码错，也可能是范围不够。**两者必须分开排除**。

---

## 8. 挂点选择（本会话复核后的修正）

并行会话给的挂点是 `0x847F330E..0x847F3314`。逐字节核对后修正为：

```
0x847F330C  bl 0x847F40C4        commit
0x847F3310  ldr r0,[pc,#0x194]   ← present 的参数准备（4 B，不可覆盖）
0x847F3312  adds r0,#0x80
0x847F3314  bl 0x847F420A        present
```

**可插入点是 `0x847F3310`（commit 返回后），不是 `0x847F330E`**（那是 BL 指令的第 3 个字节）。

另一处同样的序列（`0x847F3442` 起）更清楚，因为它带条件判断：

```
0x847F3442  bl 0x847F40C4        commit
0x847F3446  ldrb.w r0,[r10]
0x847F344A  cbz r0, +2           ← 条件：只有非 0 才画
0x847F344C  bl 0x847F2F3E        ★ 固件自己的 VG 绘图层
0x847F3454  bl 0x847F420A        present
```

### 8.1 两条挂点路线，推荐后者

| 路线 | 位置 | 优点 | 风险 |
|---|---|---|---|
| A 路线（已实现） | swap funnel `0x8480A442` | 已在手，已验证 | funnel 在最底层，**VG context 可能已解绑** |
| **B 路线（推荐）** | present 调用前 `0x847F3314` / `0x847F3454` | **固件自己就在这画 VG**，context 必然有效 | 需要 hook 一个 BL 调用点（Luminol 的 `s5_hook_bl` 正是干这个） |

**结论**：B 路线不应复用 A 路线的 funnel 钩子，而应 hook present 的调用点。
这不是推测——`0x847F344C` 就是固件在同一个位置做同样的事。

### 8.2 固件的 VG 绘图层是什么

`0x847F2F3E` 本体：

```
push.w {r4-r10,lr}
ldr r0,[pc,#0x10c]; subs r0,#0x34
vpush {d8-d9}; sub sp,#8
ldr.w r10,[r0,#0x1c]
...
vldr d8,[r4]; ldrh r0,[r4,#0x20]; sxth r6,r0
vldr s18,[pc,#0xf4]; vmov.f32 s0,s18
```

**带 VFP 浮点坐标变换的专用绘图层**，不是通用 API。
它的价值不在「可以直接调用」，而在「证明 present 前 VG 可用」。
我们要画 HUD，应该自己调 `vg_*` 那 14 个入口，而不是调它。
