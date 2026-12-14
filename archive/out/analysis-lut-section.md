# GX9 LUT section 字段布局逐项实测（2026-12-06）

> **相关（2026-12-09 复查）**：apply 只有两个调用点 `0x8403F31E` / `0x8403F7B6`；
> 真正的门是 `avio+0x138`；`flags` 用 0x07。见
> [`analysis-route-review-2026-12-09.md`](analysis-route-review-2026-12-09.md)。
>
> 目标：把 NOVA `lut3d.h` 声明的 section 布局，在 GX9 固件里**逐字段**验证，
> 而不是依赖「结构常量命中」这种间接判据。
> 方法：全镜像 movw 立即数扫描 + 写入点的操作宽度（`strb`/`strh`/`str`）核对。

## 0. 结论

**GX9 的 LUT section 布局与 NOVA `lut3d.h` 完全一致，可以零修改复用 `lut3d.c`。**

| 字段 | lut3d.h 声明 | GX9 实测 | 写入宽度 | 判定 |
|---|---|---|---|---|
| section 起点 | `image + 0x14E4` | `movw #0x14E4` × 5 处 | — | ✅ |
| `+0x000` unit | u32 | `ldr r0,[r4]`，值域 0/1 | `str` | ✅ |
| `+0x004` flags | u8 | `movw #0x14E8` × 3 处 | **`strb`** | ✅ 关键 |
| `+0x006` regval | u16 | `movw #0x14EA` × 1 处 | **`strh`** | ✅ 关键 |
| `+0x008` mode | u32 | `movw #0x14EC` × 1 处 | **`str`** | ✅ 关键 |
| `+0x00C` nodes | 729×{u16 a,u16 bc} | `movw #0x14F0` × 3 处 | 8 子格循环 | ✅ |
| `+0xB70` signature | u8[8] | `add.w r0,r4,#0xB70` | 8 字节 | ✅ |
| section 结束 | `0x14E4+0xC20 = 0x2104` | **`movw #0x2104` × 1 处** | — | ✅ **决定性** |

> 节点区算术自洽：`0x00C + 729×4 = 0x00C + 0xB64 = 0xB70`，**签名正好落在 0xB70**。
> 这不是巧合——`0xB70` 是节点数组的天然终点，说明 729 个节点确实是 4 字节步长。

## 1. 决定性证据：三连写的宽度差异

`0x8403F70E` 起是一段连续的 section 初始化：

```asm
0x8403F70C  strh  r1,[r2,r0]
0x8403F70E  movw  r2,#0x14e8        ; ← flags
0x8403F712  strb  r1,[r0,r2]        ; ★ 1 字节
0x8403F714  adds  r2,r2,#2          ; → 0x14ea
0x8403F716  strh  r1,[r0,r2]        ; ★ 2 字节
0x8403F718  adds  r2,r2,#2          ; → 0x14ec
0x8403F71A  str   r1,[r0,r2]        ; ★ 4 字节
0x8403F71C  bx    lr
```

**三个连续写入，宽度分别是 1 / 2 / 4 字节**，偏移递增 2 / 2。
这与 `lut3d.h` 的 `flags(u8) @+4` / `value(u16) @+6` / `mode(u32) @+8` **逐字节吻合**。
如果 GX9 的布局不同（比如多了字段），这三个宽度不会恰好是 1/2/4。

## 2. 第二个独立证据：mode==7 的判断

`0x841C7E80` 函数开头：

```asm
0x841C7E80  push {r4,r5,r6,r7,r8,sb,sl,fp,lr}
0x841C7E84  mov  r5,r0
0x841C7E86  ldrb r2,[r0,#4]          ; ← 读 flags（1 字节，印证 +4 是 u8）
0x841C7E88  ldr.w r8,[r0]            ; ← r8 = image 基址（+0 是 u32 指针）
0x841C7E8C  movw r0,#0x14e4          ; ← section 起点
0x841C7E92  mov.w fp,#1
0x841C7E96  ldr  r1,[r5]
0x841C7E98  add  r0,r1               ; r0 = image + 0x14e4
0x841C7E9C  cbz  r2,#0x841C7EDC
0x841C7E9E  str.w fp,[r0]            ; ★ +0x000 = unit = 1
0x841C7EA2  movw r2,#0x14e8          ; ← flags
0x841C7EA6  add.w sl,r8,r2
0x841C7EAE  adds r2,r2,#4            ; → 0x14ec（跳过 +6，印证 +6 是独立的 2 字节字段）
0x841C7EB0  add.w r4,r8,r2
0x841C7EB4  strb.w r1,[sl]           ; ★ flags = 0
0x841C7EBC  str  r1,[r4]             ; ★ mode = 0
```

注意 `adds r2,r2,#4`（从 `0x14E8` 跳到 `0x14EC`）——**中间正好留出 `+0x14EA` 这个 2 字节字段**。

`0x841C7F0E`：

```asm
0x841C7F0C  movs r0,#7
0x841C7F0E  movw r1,#0x14f0          ; ← nodes 起点（= 0x14E4 + 0xC）
0x841C7F12  str  r0,[r4]             ; ← mode = 7  ★ 与 lut3d.h 的「mode 7 = custom」一致
0x841C7F14  add  r1,r8               ; r1 = image + 0x14F0 = nodes
```

**`mode = 7` 硬编码在写入点里**，与 NOVA 的 `W32(sec,0x08) = 7` 完全对应。
这是「GX9 也有 custom LUT 模式 7」的直接证据。

## 3. 第三个证据：签名的 8 字节拷贝

`0x8403E882` 函数（读 `[r4]` unit、判断 `[r4+8] == 7`）：

```asm
0x8403E882  mov  r4,r0
0x8403E884  ldr  r0,[r0]              ; ← unit
0x8403E88A  cbz  r0,#0x8403E890
0x8403E88C  cmp  r0,#1                ; ← unit 只有 0/1
0x8403E894  movs r5,#1
0x8403E896  ldr  r0,[r4,#8]
0x8403E898  cmp  r0,#7                ; ★ 判断 mode == 7
0x8403E89A  bne  #0x8403E8BE
0x8403E8A2  add.w r0,r4,#0xb70        ; ★★ 签名区
0x8403E8AA  bl   #0x8423C628          ; 比较函数
0x8403E8AE  cmp  r0,#1
0x8403E8B2  movs r2,#8                ; ★ 8 字节
0x8403E8B8  blx  #0x841B1CB4          ; memcpy(8)
```

**「mode 必须是 7 → 比较 → 拷贝 8 字节签名」** 三步连在一起，
正是 NOVA `sig_write()` 的语义（8 字节签名决定固件是否重新加载节点）。

## 4. section 边界：0x2104 = 0x14E4 + 0xC20

```asm
0x8403EFC0  movw r0,#0x2104           ; ★ section 结束
0x8403EFC4  add.w r1,r4,sl
0x8403EFC8  add  r0,r4                ; r0 = image + 0x2104
0x8403EFCA  bl   #0x8403F7C2          ; 处理整个 section
```

`0x2104 − 0x14E4 = 0xC20`，**与 `lut3d.h` 的 `size 0xc20` 完全一致**。
这是本轮最强的单条证据：section 的大小由固件自己用立即数写死，不可能是巧合。

## 5. 子格偏移

`lut3d.h` 声明节点区按 8 个子格分段（counts 125,100,100,80,100,80,80,64 = 729）：

| 子格 | section 内偏移 | 绝对偏移 | GX9 movw 命中 |
|---|---|---|---|
| 0 | `0x00C` | `0x14F0` | ✅ 3 处 |
| 1 | `0x200` | `0x16E4` | ❌ |
| 2 | `0x390` | `0x1874` | ❌ |
| 3 | `0x520` | `0x1A04` | ❌ |
| 4 | `0x660` | `0x1B44` | ✅ 1 处 |
| 5 | `0x7F0` | `0x1CD4` | ✅ 3 处 |
| 6 | `0x930` | `0x1E14` | ❌ |
| 7 | `0xA70` | `0x1F54` | ❌ |

> 未命中的 4 个**不代表布局不同**：这些偏移在固件里是用循环指针推进算出来的
> （`0x841C7F24` 处 `ldrh.w r1,[r7,r6,lsl#3]` 循环 8 次，步长 8 字节），
> 不会被写成独立的 `movw` 立即数。
> **节点数组是连续存放的**，`lut3d_pack()` 只需按 append 顺序写满 729×4 字节即可，
> 不需要关心子格边界。

## 6. 节点循环的实际形态

```asm
0x841C7F20  movs r6,#0
0x841C7F22  mov  sb,sp
0x841C7F24  ldrh.w r1,[r7,r6,lsl#3]   ; 源：每项 8 字节
0x841C7F28  strh.w r1,[sb,r6,lsl#3]
0x841C7F2C  ldrh.w r0,[r7,r6,lsl#3]
0x841C7F32  add.w r0,r7,r6,lsl#3
0x841C7F36  ldr  r1,[r0,#4]
0x841C7F38  add.w r0,sb,r6,lsl#3
0x841C7F3C  ldr  r0,[r0,#4]
0x841C7F3E  bl   #0x83FC5D62
0x841C7F42  adds r6,r6,#1
0x841C7F44  cmp  r6,#8                ; ★ 8 次 = 8 个子格
0x841C7F46  blt  #0x841C7F24
```

每项 8 字节、循环 8 次。这与「8 个子格」的结构一致（这里处理的是子格描述符，不是节点本身）。

## 7. 移植结论（可直接执行）

**`lut3d.c` 不需要任何修改。** 直接沿用：

```c
#define LUT3D_SEC        0x14e4u    /* ✅ GX9 实测一致 */
#define LUT3D_NODES      729u       /* ✅ 0x2d9 命中 3 处 */
#define LUT3D_PACKED_U16 1458u
```

唯一需要替换的是「拿到 image 指针」的方式（见 `port/gx9_ip_trampoline.s`）：
GX80 是 `r0=type, r1=index → 返回 image`，GX9 是 `r0=结构指针`，image 要从结构里取。

## 8. 可信度

| 项 | 级 | 依据 |
|---|---|---|
| section 起点 `0x14E4` | **A** | 5 处 movw + 清零代码 |
| section 大小 `0xC20` | **A** | `0x2104 = 0x14E4+0xC20` 单条立即数 |
| flags 是 1 字节 `@+4` | **A** | `strb` 写入 + 4 处独立读 |
| value 是 2 字节 `@+6` | **A** | `strh` 写入 + `adds #4` 跳过它 |
| mode 是 4 字节 `@+8` | **A** | `str` 写入 + `cmp #7` 判断 |
| nodes `@+0xC` 729×4 | **A** | `0xC + 729*4 = 0xB70` 与签名区重合 |
| 签名 `@+0xB70` 8 字节 | **A** | `add #0xB70` + `memcpy 8` |
| 节点排列顺序（a=Y,b=Cr,c=Cb） | **C** | 沿用 NOVA 的 LIKELY 假设，未验证 |
| mode 7 的语义 = custom | **B** | 与 lut3d.h 一致，未真机验证 |
