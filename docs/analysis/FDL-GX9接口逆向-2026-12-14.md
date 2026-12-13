# GX9 FDL 矢量字体接口 · 逆向记录（2026-12-14）

> 承接 `OpenVG-GX9地址表-2026-12-13.md` §3（FDL 引擎已定位、接口不同）与
> `Luminol上游精读与GX9对照-2026-12-14.md` M3/J2（FDL 是唯一真实缺口）。
> 本文用 `out/openvg-probe/postboot1.bin`（基址 `0x047F0000`）手工反汇编，
> 给出两个入口的**参数形状**、槽引擎、三个全局的角色。
> 所有结论都是**静态推断**；未上机，字段含义待真机只读确认。

---

## 0. 一句话

GX9 的 FDL 是**槽式引擎**：`layout(ctx, utf8, len, flags, out)` 把文本排进上下文，
`draw(ctx, fontA, type, fontB, fontC)` 选 3 个字体槽后尾跳核心绘制。
它**没有 S5 的 `path` 对象**，也不是 `text_create_path/draw_path` 的薄封装——
所以 FDL 移植要写 GX9 自己的封装（约 2 个函数 + 1 个布局结构），**不是改地址**。

---

## 1. 入口一：`0x847FD316`（layout）

### 1.1 参数（按 r0–r3 + 栈）

| 位置 | 含义（推断） | 证据 |
|---|---|---|
| `r0` | `ctx`（FDL 上下文指针） | `movs r4,r0`，后文全部用 `[r4+…]` |
| `r1` | `utf8` 文本指针 | `cbz r1` → 返回 `-1` |
| `r2` | `len`（字符数） | `cmp r2,#0x32`（>50 返回 `-8`）；`strd r2,r1,[r5,#0xc]` |
| `r3` | `flags` | `lsls r3,r6,#0x1d/0x1f/0x1e` 三个位测试 |
| `[sp+0x38]` | `out`（输出指针） | `ldr r7,[sp,#0x38]`；结尾 `str r0,[r7]` |

返回：`0` 成功；`-1`（空 ctx）；`-8`（len 非法）；`-0xb`（`[ctx+0xc] != 1`）。

### 1.2 调用链

```
0x047FD316  layout(ctx, utf8, len, flags, out)
  ├─ [ctx+0xc] == 1 ?                         ; 上下文状态门
  ├─ 槽/布局字段：ctx+0x1c30, +0x1c2c, +0x1c20, +0xa8, +0x60, +0x84, +0xb0
  ├─ bl 0x0480E4D2                            ; 核心布局（把文本排进 ctx+0xa8 的描述）
  ├─ bl 0x048112DE                            ; 行/段处理
  ├─ bl 0x047FC792 / 0x047FC8AC               ; 收尾/提交
  ├─ bl 0x0482372C                            ; 共享缓冲池（G2）释放/回收
  ├─ bl 0x048236B4                            ; 共享助手
  └─ str r0,[out]                             ; 输出布局结果
```

**与 S5 的差别**：S5 的 `text_create_path(desc, utf8)` 只收 2 个参数并返回 `path`；
GX9 的 layout 收 5 个（含 len/flags/out），且**返回的是布局结果指针，不是 path 句柄**。

---

## 2. 入口二：`0x847FD962`（draw）

### 2.1 参数（按 r0–r3 + 栈）

| 位置 | 含义（推断） | 证据 |
|---|---|---|
| `r0` | `ctx` | `movs r4,r0`；`[slot+0x40] == r4` 的回指检查 |
| `r1` | `fontA`（槽 id 或描述） | `cbz r1` 直接失败；`bl 0x048018FA(ctx, r1)` |
| `r2` | `type`（字体样式/尺寸） | `[sp+8]` 在尾跳时装入 `r1`，交给 `0x047FD588` |
| `r3` | `fontB`（可选） | 非 0 时 `bl 0x048018FA(ctx, r3)` |
| `[sp+0x38]` | `fontC`（可选） | 非 0 时 `bl 0x048018FA(ctx, [sp+0x38])` |

返回：`0` 失败；否则尾跳 `0x047FD588(slotA, type, slotB, slotC)` 的返回值。

### 2.2 调用链

```
0x047FD962  draw(ctx, fontA, type, fontB, fontC)
  ├─ bl 0x048018FA(ctx, fontA)      -> slot id sb
  ├─ if fontB: bl 0x048018FA(ctx, fontB) -> r6
  ├─ if fontC: bl 0x048018FA(ctx, fontC) -> r5
  ├─ bl 0x048018EE(ctx, sb)         -> slot ptr; [slot+0x40] == ctx ?
  ├─ bl 0x048018EE(ctx, r6/fontB)   -> slot ptr r8
  ├─ bl 0x048018EE(ctx, r5/fontC)   -> slot ptr r7
  └─ b  0x047FD588(slotA, type, slotB, slotC)
```

### 2.3 核心绘制 `0x047FD588`

```
r0 = slotA, r1 = type, r2 = slotB, r3 = slotC
  ├─ [slotA+0x40] == ctx ? [slotA+4] != 3 ?
  ├─ bl 0x047FBF5E(slotA->type, type)     ; flags -> 槽类型（1/2/4/8 -> 1/2/3/5/4/8）
  ├─ bl 0x047FBF96(type)                  ; type -> 0x2C / 0x28 / 0
  ├─ bl 0x048236B4 / 0x0482375C           ; 共享助手（G2）
  ├─ 写 ctx+0x1c4c / +0x1c50 / +0x1c58 / +0x1c60
  ├─ 读 [slotA+0x30]（计数）、[slotA+0x10]（标志）
  ├─ bl 0x04823892(slotA, -1)             ; 布局/换行
  └─ 绘制字形（G3 的尺寸因子）
```

**与 S5 的差别**：S5 的 `text_draw_path(desc, path, rgba)` 画一个 path、带显式 RGBA；
GX9 的 draw 是「3 个字体槽 + type」，**没有 path 参数、没有 RGBA 参数**，
颜色应在槽/绘制状态里（待验证）。

---

## 3. 槽引擎

| 地址 | 作用 | 证据 |
|---|---|---|
| `0x848018EE(ctx, id)` | `slot = *(u32*)ctx + id*0x44` | 4 条指令：`ldr r0,[r0]; add r1,r1,lsl#4; add r0,r0,r1,lsl#2; bx lr` |
| `0x848018FA(ctx, desc)` | 按 `desc[0]/desc[1]` 匹配槽表 `+0x34/+0x38`；找不到则分配；返回槽 id | `add r1,r0,r0,lsl#4`（stride 0x44）、`ldr r2,[r4]`（表基址）、`cmp ip,lr` 两次比较 |
| `0x848019EA(ctx, desc)` | 表遍历（上限 0x20） | `cmp r6,#0x20` 失败返回 `-3` |
| `0x848017B6` | 字体魔数判定 | — |
| `0x848016F8` | 扩展名判定（`.FDL/.BDF/.DIF`） | — |

槽结构（从 `0x048018FA` 的写入顺序推断）：

| 偏移 | 内容 |
|---|---|
| `+0x00` | id / 序号 |
| `+0x04` | 类型（0/1/…/8） |
| `+0x08` | 计数（ldrh） |
| `+0x0C` | 参数 0 |
| `+0x10` | 标志（ldrb） |
| `+0x30` | 字形/行计数 |
| `+0x34` | `desc[0]` 匹配键 |
| `+0x38` | `desc[1]` 匹配键 |
| `+0x3C` | 0 |
| `+0x40` | 回指 `ctx` |

---

## 4. 三个全局的角色

| 全局 | 角色（推断） | 引用点 | 用法证据 |
|---|---|---|---|
| `0x07DF2A74` | **FDL 槽表 / 引擎上下文基址**（槽数上限 + 槽数组指针） | `0x0480196E`、`0x04801A44`（`0x048018FA` 内）、`0x04801BC8`（`0x04801BA0` 内） | `ldr r0,[G1]; ldr r0,[r0]; cmp r3,r0`（上限）；`add r0,r0,lsl#4`（槽索引）；`0x048018EE` 用 `*(u32*)ctx` 作为槽数组 |
| `0x07DF29FC` | **FDL 字体/字形缓冲池状态**（+0 base、+4 flag、+8 size、+0xC cur） | `0x048236B6/6F2/72C/858/95A/960`（`0x048236B4–0x04823960` 共享助手簇） | `ldr r1,[G2]; ldr r2,[r1,#4]; cmp r2,#1; ldr r2,[r1,#8]; ldr r3,[r1,#0xC]; cmp r0,r3; 清零 [r1+8]/[r1+0xC]; else cmp r0,r2; ldr r1,[r1]; add r1,r2; cmp r1,r0; bl 0x0481E1B0` |
| `0x07DF2A64` | **FDL 全局字体度量/槽尺寸**（被测量、布局、绘制、缓存多处引用） | `0x047FBFB2`、`0x047FBFE4`、`0x047FC0FA`、`0x047FC1E4`、`0x047FC622`、`0x047FD792`（`0x047FD588` 内）、`0x04810C70`、`0x0481EB28`、`0x04820C94`、`0x04823CF6`、`0x04823DB8`、`0x04825124` | `ldr r3,[G3]; ldr r3,[r3]; add r3,r3,lsl#2; asr…`（×5/4 的尺寸换算）；`add r1,r5,r5,lsl#2`（同上） |

**相邻字面量**（同一条 `.data` 线上）：

| 地址 | 值 | 与 G3/G1 的关系 |
|---|---|---|
| `0x07DF2A00` | — | 被 `0x047FD588` 的 `ldr sl,[pc,#0x334]` 加载（`0x047FD94C`） |
| `0x07DF2A58` | — | 被 `0x047FBFB0` 的 `ldr r2,[pc,#0x374]` 加载（`0x047FC328`） |
| `0x07DF2A64` | G3 | 与 `0x07DF2A58` 相距 `0xC` |
| `0x07DF2A74` | G1 | 与 G3 相距 `0x10` |

**推断**：`0x07DF2A58..0x07DF2A74` 很可能是**同一个 FDL 引擎结构**的字段
（字号/槽尺寸 → 槽表指针），`0x07DF29FC` 是独立的缓冲池结构。
这与 S5 的 `0x0B14BF44`（engine）/`0x0B14BF4C`（mode-1 ctx）/`0x0B14BF50`（bank id）
**不是一一对应**——S5 是「引擎 + 当前 ctx + 当前 bank」，GX9 是「槽表 + 缓冲池 + 度量」。

---

## 5. 为什么不能改地址

| S5 的薄封装 | GX9 的对应物 | 差异 |
|---|---|---|
| `text_create_path(desc, utf8) -> path` | `0x847FD316(ctx, utf8, len, flags, out)` | 参数多 3 个；返回布局结果而非 path |
| `text_draw_path(desc, path, rgba)` | `0x847FD962(ctx, fontA, type, fontB, fontC)` | 没有 path、没有 rgba；按 3 个槽绘制 |
| `text_release_path(path)` | 无对应 | GX9 的布局结果在 ctx 里，由 `0x0482372C` 回收 |
| `fdl_set_prop(ctx, prop, lo, hi)` | 未定位 | 可能在 `0x848018FA` 的 desc 写入路径里 |
| `fdl_open_font_mem(engine, desc, mode, …)` | `0x848018FA/0x848019EA`（槽分配/遍历） | 接口不同 |
| `fdl_close_font(ctx)` | `0x0482372C`（G2 回收） | 语义不同 |

地址表 §3 的「S5 的 3 个 `text_*` 按 delta 映射是数据」与本节的参数差异是同一结论的两个证据：
**GX9 没有 S5 那层薄封装，必须写自己的封装。**

---

## 6. 移植建议（下一步，不需要写卡）

### 6.1 最小封装（先只读/测量，不绘制）

```c
/* nav_fdl.h -- GX9 FDL 的最小接口（形状来自本文反汇编，待真机确认） */
typedef struct { u32 ctx; u32 layout_out; u32 w, h; } nav_fdl_box;

/* layout: 把 utf8 排进 ctx；返回 0 成功 */
int nav_fdl_layout(u32 ctx, const char *utf8, int len, u32 flags, u32 *out);

/* draw: 用 3 个字体槽绘制；返回 0 成功 */
int nav_fdl_draw(u32 ctx, u32 fontA, u32 type, u32 fontB, u32 fontC);
```

### 6.2 先做的三件事（按风险从低到高）

1. **只读探针**：在 payload 里读 `0x07DF2A74`、`0x07DF29FC`、`0x07DF2A64` 及相邻字段，
   确认三个全局的结构（`[G1]` 是否指向槽数组、`[G2+8]` 是否 size、`[G3]` 是否尺寸因子）。
   **零写入**，一次飞行。
2. **调用 layout 但不 draw**：用 `ctx` = 只读探针拿到的指针，layout 一个短字符串，
   检查返回与 `out`，不画像素。风险：layout 可能写 ctx；先在备份/只读上下文中试。
3. **调用 draw 一个短字符串**：在 `present` 前挂点（A1 的跳板）里画一个固定字符串，
   观察是否出现、是否干扰固件。**需要写卡**。

### 6.3 与现有位图字体的关系

- 现有 `ui_i18n.c` 的 4-bit 位图（67,536 B 语言包）**不阻塞**矩形 HUD；
- FDL 的价值是矢量、任意字号、免字体包；在 FDL 未通之前，卡片文字继续用位图。

---

## 7. 待验证清单

| # | 事项 | 方法 |
|---|---|---|
| 1 | `0x847FD316` 的 `ctx` 从哪来（`0x07DF2A74` 指向的结构？） | 只读探针：读 `[0x07DF2A74]`、`[0x07DF29FC]`、`[0x07DF2A64]` |
| 2 | `draw` 的 `type` 取值与字号的关系（`0x047FBF96` 的 0x2C/0x28） | 静态交叉 + 真机试 1/2/4/8 |
| 3 | 颜色/RGBA 在哪里设置（draw 没有 rgba 参数） | 看 `0x047FD588` 是否读槽的 paint/ctx 字段；或 `0x84814EFA`（vgCreatePaint）的调用点 |
| 4 | `layout` 的 `len` 是字节数还是字符数 | 用 ASCII/中文各试一次，比较 `out` |
| 5 | 三个全局在休眠/EGL context lost 后是否重建 | 参考 Luminol `s5_ui_on_egl_context_lost`，真机热重启前后读值 |

---

## 8. 地址与行号索引

| 主题 | 地址 / 文件 |
|---|---|
| layout 入口 | `0x847FD316`（低 VA `0x047FD316`） |
| draw 入口 | `0x847FD962`（低 VA `0x047FD962`） |
| 核心绘制 | `0x847FD588` |
| 槽指针 | `0x848018EE` |
| 槽查找/分配 | `0x848018FA` |
| 表遍历 | `0x848019EA` |
| 魔数 / 扩展名 | `0x848017B6` / `0x848016F8` |
| 共享缓冲池助手 | `0x8482372C`、`0x848236B4`、`0x8482375C` |
| 全局 G1/G2/G3 | `0x07DF2A74` / `0x07DF29FC` / `0x07DF2A64` |
| 相邻字面量 | `0x07DF2A00`、`0x07DF2A58` |
| dump | `out/openvg-probe/postboot1.bin`（基址 `0x047F0000`） |
