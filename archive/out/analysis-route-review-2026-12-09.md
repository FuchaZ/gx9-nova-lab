# 路线复查：GX9 × NOVA，LUT 直出该怎么走（2026-12-09）

> 对象：本项目当前状态 + `frxncyyy/nova`（GX80）+ `LumiMod/Luminol`（S5）
> + 对方短版文档 `to-them-SHORT-2026-12-09.md` 与菜单作者的审计
> `gx9-nova-menu/reports/lut-audit-2026-12-09.md`。
>
> 方法：只读。所有 GX9 结论均用本仓库 `out/fw15/program.bin`（官方 1.5 明文）
> 重新反汇编核对；没有连相机、没有写任何东西。
>
> **2026-12-09 晚补记（对方回信后）**：首选钩点改为 **`0x8403E990` 入口**（扇入 2、序言干净），
> 一个 4 字节 `b.w` 同时覆盖 `0x8403F31E bl` 与 `0x8403F7B6 b.w` 两条 apply 路径；
> 双单点保留为 fallback。入口 stub 必须重放 `push {r4,lr}; sub sp,#0x20; mov r4,r0`，
> 工作后 `mov r0,r4; b.w 0x8403E996`（不要 `ldr pc,=偶数地址`，会切 ARM）。
> 先做只读计数版，确认每次输出都被调用，再开写入。
>
> **2026-12-09 17:53 Flight 2A 真机结果（已飞）**：
> `apst=0`、`apcalls=269`、`apbl=0/apbw=0/apoth=269`、`aplr=0x0403F323`、
> `apsec=0x0738E50C`、`apunit=0`、`apmode=0`、`apsig=0x8527C1F7/0xF35FFF5E`；
> `intact=36/36`、`held_ms=13525`、`kswinst=3 kswst=0`。
> **实际是 dispatcher 路径**（`aplr` 是 `0x0403F31E bl` 的返回地址 `0x0403F322` + Thumb 位，
> 且按 0x04 linked alias 执行）；`apbl/apbw=0` 是探针只比较 service/even 常量的分类 bug。
> **apply 看到的是 kind=0 slot 0**（`0x0738D028+0x14E4`），不是 kind=1；mode 0。
> `LUTWRITE=2` 写 kind=1 对这条路径无效；`LUTWRITE=1` 的 mode 7/自定义签名没有存活到本次。
> mode 7 的签名逻辑在 `0x0403E87E`（社区 issue #1 更正）：`0x423C628` 比较 bytes 0/1/2 +
> `u16@4/u16@6`（忽略 byte 3），0=相同、1=不同；不同时把 **section 签名拷到 shadow**、置
> `r6=1` 后 apply。shadow 是“上次已应用签名”，不是期望值；F2B 要写**变化**的签名，
> 不能复制 shadow。
> 下一步 F2B：在入口钩里写 **kind=0** section，mode=7、flags=0x07，写一个与 shadow 在被比较
> 字节上不同的签名；代码 patch/relay 改用 SMP 广播 I-cache 同步（`ICIALLUIS`）。

---

## 0. 一句话结论

**主线没有走歪，LUT 这一段走歪了半步。**

- 菜单 / 卡载荷 / 刷机与救回 / 按键隔离这条主线是正确的，而且就是 NOVA 的正统架构
  （SD 卡载荷、只改 RAM、拔卡即停用）。这部分应继续。
- LUT 的问题不是"地址找错了"，而是**一直在找"往哪个槽写"**。
  正确的问题是：**在 AVIO 把 section 提交给硬件之前，改它手里那个 section 指针**。
- 本项目已经找到 AVIO 路径，方向是对的；差的只是把"写槽"换成
  **钩 apply 的单点**（`0x8403F31E` 的 `bl` 和/或 `0x8403F7B6` 的 `b.w`）。
  这正是 nova 在 GX80 上（`p_code_patch(0xe6842)`）和 Luminol 在 S5 上
  （三个 BL 调用点）已经验证过的模式。
- "LUT 直出"在架构上可行：nova 在 GX80 上已验证同一张 IP register image 里的
  3D LUT 对**取景和 JPEG 都生效**，且必须用 `flags=0x07`（`0x05` 只出色度）。
  > 2026-12-09 晚更新：GX9 上 `0x07` 已被 F2B2 真机证实（至少一张 JPEG 带 LUT）；
  > `0x05` 是作者与 `Muyky/gx9-film-test` RAM 实现的写法，F2B3b 正在验证。`0x05 vs 0x07`
  > 仍未做同条件 A/B，不要直接固化某一方。
  GX9 的 section 布局与 GX80 同构（`+0x14E4`、729 节点、`+0xB70` 签名）。

---

## 1. 当前项目的事实（只列已验证的）

| 项 | 状态 | 证据 |
|---|---|---|
| 菜单 11 页 / 47 行 / 432 值 | ✅ 真机 | `navv6-LUT`，`pages=11` 日志 |
| 按键隔离 | ✅ 真机（`kswinst=3`） | `SWALLOW=3` 日志 |
| 触摸隔离 | ✅ 真机（`kswst=0`） | 2026-12-09 晚日志 |
| LUT 页 `Off` + 15 个 LUT，可选可存 | ✅ 真机 | `navv6-LUT` |
| IP builder hook `0x841BAFC0` | ❌ 菜单期间不执行 | `lutcalls=0`（两次飞行） |
| 钩 `0x8405056C` 函数入口 | ❌ 读卡后关机 / 读卡中死机 | 3a/3b 两次飞行 |
| 直写 kind=1 槽 0 | ❌ 菜单没起来 | 2a 飞行 |
| 只读探针（kind=1 前 8 槽） | 地址可读，mode 是垃圾 | `lutrb=0xFF57ECE1` |
| AVIO 路径 | ✅ 静态定位；真机探针可读 | `PROGRESS.md` §1.4 |
| `LUTWRITE=1` 写 kind=0 槽 0 | 写入成功，但画面无 LUT | `lwmode=7`、`lwavg` 全 0 |
| `LUTWRITE=2`（kind=0 → kind=1 槽 0） | 卡已就绪，**未上机** | `PROGRESS.md` §1.5 |

**结论：菜单和输入层是资产，不要推倒；LUT 的图像层要换落点，不是换方向。**

---

## 2. nova 与 Luminol 到底做对了什么

### 2.1 nova（GX80）：钩单一调用点，改 register image

`developer/src/fw.c`：

```c
/* image-processing push hook */
p_code_patch(0xe6842, b, 4);      // 只改一条 bl，不碰 0xf7024 函数入口
```

`0xe6842` 是 `bl 0xf7024` 的**调用点**；`ip_tramp` 在 builder 每次构建 image 后，
拿返回的 image 指针改 LUT / tone / WB 字段，再让固件把 image 推给硬件。

`developer/DEVELOPERS.md` §5.5：

> mode 7, flags **0x07** absolute … 3D LUT verified on camera (**live view and JPEG**)
> with 0x07.

`developer/src/lut3d.c` 的 section 布局与 GX9 完全同构：

```
image + 0x14E4  section
  +0x00 u32 unit（builder 写，不要碰）
  +0x04 u8  flags（mode 7 用 0x05；nova 实际用 0x07 才得到完整 LUT）
  +0x06 u16 value
  +0x08 u32 mode（7 = custom）
  +0x0C 729 × {u16 a, u16 bc}
  +0xB70 u8[8] signature
```

**可搬的三条**：
1. 只改单一 `bl` 调用点；
2. 每帧/每次 push 都改 image，不依赖"写一次就永久生效"；
3. `flags=0x07`，并在签名变化时触发硬件重载。

### 2.2 Luminol（S5）：三个 BL 调用点，绝不钩函数入口

`sdk/include/common/s5_lv_lut.h`：

```c
#define S5_VA_LV_LUT_APPLY_CALL 0x066AE7DCu /* BL 0x066AE6BC inside 0x066AE6EC */
...
api->hook_bl(S5_VA_LV_LUT_APPLY_CALL, ...);
```

上游注释明确：**NEVER `hook_inline(0x066A07F4)`**，否则污染 Playback/测光/ISO。
它用 slot 指针 + dirty 标志，参数变更时推一次，硬件每帧自己查表。

**注意**：S5 的 slot 指针模型与 GX9 的 register image 不是一回事，地址不能搬；
能搬的是**粒度**（单一 BL）和**层**（AVIO/输出层，不是 builder）。

### 2.3 本项目与两者的关系

| 维度 | nova GX80 | Luminol S5 | 本项目 GX9 |
|---|---|---|---|
| 载荷 | SD 卡 `GX80LDR.BIN` | 刷底座 + SD 插件 | SD 卡 `GX9LDR.BIN` ✅ |
| 菜单 | 自绘 | 自绘 | 自绘中文 11 页 ✅ |
| LUT 层 | IP register image | AVIO slot | AVIO register image ✅（已定位） |
| 钩法 | 单一 `bl` | 三个 `bl` | ❌ 之前钩了函数入口 / builder |
| flags | 0x07 | 0xBEEF 表 | ❌ 代码里是 0x05 |

**结论：本项目在架构上已经对齐 nova，唯一没对齐的是 LUT 的落点粒度。**

---

## 3. AVIO 路径的修正版（含对方漏掉的两道门）

### 3.1 真实调用链（逐跳有 `bl`/`b.w` 证据）

```
0x83F6FA42 / 0x83F6FB14        AVIO 输出任务（通道 0x23 / 0x22）
  -> 0x8403D77A
     -> 0x8403D2A6
        -> 0x8403D600 不是函数，是 0x8403D2A6 函数体内的标号
        -> 0x8403E042（0x8403D6B8 bl）
           -> 0x8403EE68（0x8403E062 bl；仅当 [avio+0x138] != 0xFF）
              -> 0x8405056C(channel, idx)     kind>=9 → kind=1 表
              -> ...
              -> 0x8403E990（0x8403F31E bl）  ★ apply
           -> 0x8403F71E（0x8403E076 bl；仅当 [avio+0x138] == 0xFF）
              -> 0x8403F5BC(image)            ★ 每次把 mode 清回 0
              -> 0x8403E990（0x8403F7B6 b.w）  ★ apply
```

`0x8403E990` 全 program 段只有 **两个**调用者：

```
0x8403F31E  bl   0x8403E990     （分发器路径，+0x138 != 0xFF）
0x8403F7B6  b.w  0x8403E990     （备用路径，+0x138 == 0xFF）
```

### 3.2 对方短版说对与说错的地方

| # | 短版说法 | 复核 | 说明 |
|---|---|---|---|
| 1 | `0x8405056C` 入口前 4 字节是 `cmp r0,#9; bhs`，`r0>=9` 会进 `tbb` 越界 | ✅ 字节属实 | `09 28 18 d2 df e8 00 f0` |
| 2 | 替换入口后 guard 被跳过，是毁机真因 | ⚠️ **未证实** | 我们手上的 `tmp/nav_lut_lookup_tramp.S` **重放了** `cmp r0,#9; bhs`；真正的崩溃原因还没有隔离。入口不能钩的理由是 **28 个调用点 / 24 个宿主函数**，不需要"guard 被跳过"这个假设 |
| 3 | "钩 builder 内的 bl" 功能是空的 | ✅ 对 | `lutcalls=0`，builder 在菜单期间不跑 |
| 4 | 槽步长 `0x843*4 = 0x20CC`，写到 `0x2104` 会多 0x38 写穿 | ❌ **算术错** | `0x843 × 4 = 0x210C`，不是 `0x20CC`。`0x2104` 在槽内还差 8 字节。本项目地址表 §2.2 早已记录过这个 0x20CC 是旧的口算错误（差 64 字节） |
| 5 | 签名闸门：不改签名就不上传 | ✅ 对，但不是硬伤 | `0x8403E87E` 比较 section 签名与影子表 `0x06359738 + unit*8`；**不同才上传**。我们的 `nav_lut_apply` 本来就写自定义签名，所以是"满足条件"，不是"被挡住" |
| 6 | 槽未激活：`table[0]==0`，写节点无效 | ❌ 与我们的日志不符 | 真机 `avtab=00000001/.../00000001`（8 槽全 1）；且 `0x8403EE6C movs r5,r0` + `0x8403EE78 bne` 表示 **channel != 0 时直接跳过 `table[idx]` 检查**，AVIO 通道 0x22/0x23 根本不走这个闸门。真正的门是 `avio+0x138` |
| 7 | 分发器不是 apply，apply 入口在 `0x8403F31E bl` | ✅ 对 | 但只说了一半：备用路径的 apply 在 `0x8403F7B6 b.w`；两条都必须考虑 |
| 8 | 唯一值得先做的是搞清"激活" | ✅ 方向对 | 但要读的是 `avio+0x138` 和两条 apply 路径，而不是 `0x06357F08` 的写入者（AVIO 通道会跳过它） |

**短版最值钱的一条**：不要钩 `0x8405056C` 的任何位置。
**短版最大的两个问题**：0x20CC 的算术错误，以及把 `table[0]` 当成 AVIO 的激活门。

### 3.3 对方漏掉的真正"激活"门：`avio+0x138`

`0x8403E042` 开头：

```asm
0x8403E048  ldrb.w r0, [r4, #0x138]   ; r4 = 0x86357328
0x8403E04C  mov    r5, r1
0x8403E04E  cmp    r0, #0xFF
0x8403E050  beq    0x8403E06C         ; == 0xFF：跳过 0x8403EE68，走 0x8403F71E
0x8403E05E  ldrd   r1, r2, [r4, #0x13c]
0x8403E062  bl     0x8403EE68
```

- `[avio+0x138] != 0xFF` → 用 `0x8405056C(channel, idx)` 取 kind=1 槽，apply 在 `0x8403F31E`。
- `[avio+0x138] == 0xFF` → 用固定图像：
  - 通道 0x22（LCD）→ `0x06359748`
  - 通道 0x23（HDMI）→ `0x0635B854`
  - apply 在 `0x8403F7B6`。

**为什么我们判断当前很可能是 0xFF 这条路**：
`avmode=0xFF5FFCE1` 是 kind=1 槽 0 的 mode。如果 `0x8403E990` 真的拿这个 mode 去走非 7 分支，
它会执行 `0x04693244 + mode*12` 的表索引；`0xFF5FFCE1 * 12` 是天文数字，必崩。
相机没崩，说明**这条 apply 当前没有对 kind=1 槽 0 执行** —— 也就是 `+0x138` 很可能就是 0xFF。

**这条推论必须在真机上用一次只读探针确认**（见 §5 的 Flight 0）。

> ⚠️ 已过时（2026-12-09 晚）：Flight 2A/2B/2B2 的 `aplr=0x0403F323` 证明 live 路径是
> dispatcher（`+0x138 != 0xFF`），不是本条推断的备用路径。保留为历史推导。

### 3.4 备用路径每次都会把 mode 清回 0

`0x8403F71E` 第一件事是 `bl 0x8403F5BC(image)`。后者在 `0x8403F70E..0x8403F71C`：

```asm
movw r2, #0x14E8
strb r1, [r0, r2]      ; flags = 0
adds r2, #2
strh r1, [r0, r2]      ; value = 0
adds r2, #2
str  r1, [r0, r2]      ; mode = 0
```

它每次都把 `flags/value/mode` 清零，但**不清 nodes 和签名**。

**推论：在备用路径上，任何"一次性写 slot"都会被下一次调用清掉。**
`LUTWRITE=2` 写 kind=1 槽 0，如果 live 路径是 0xFF 的备用路径，它既写错了对象，也活不过一帧。
这不是"激活没解出来"，而是**写点选在了会被重建的结构上**。

**正确的落点**：`0x8403F7B6` 的 `b.w`，它在 `0x8403F5BC` 清空之后、`0x8403E990` apply 之前。
在这里把 LUT 段补回去，apply 就能看到；备用路径每帧清一次，我们就每帧补一次。

---

## 4. 推荐的 LUT 架构（与 nova / Luminol 同构）

### 4.1 两个单点钩子（fallback；首选入口钩见顶部补记）

| 站点 | 原指令 | 作用 | 覆盖 |
|---|---|---|---|
| `0x8403F31E` | `bl 0x8403E990`（`ff f7 37 fb`） | 分发器路径 apply 前 | `+0x138 != 0xFF` |
| `0x8403F7B6` | `b.w 0x8403E990`（`ff f7 eb b8`） | 备用路径 apply 前 | `+0x138 == 0xFF`（当前很可能） |

两个站点都可以跳到同一个 trampoline：

```asm
; r0 = section pointer (image + 0x14E4), LR = 原返回地址
push {r0, r1, r2, r3, r12, lr}
bl   nav_lut_section_hook      ; C：只写 section，不做文件 IO
pop  {r0, r1, r2, r3, r12, lr}
b.w  0x8403E990                ; 原 apply，LR 不变
```

- **不碰 `0x8405056C` 的任何位置**（函数入口和 builder 内的两个 `bl` 都不碰）。
- **不碰 builder**。它跑不跑都不影响这条路径。
- **不用每帧重建 image**；只在 apply 前把 section 写对。

### 4.2 C 钩子只做四件事

```c
void nav_lut_section_hook(u8 *sec)   /* sec = image + 0x14E4 */
{
    u32 unit, mode;
    if (!g_lut_on || !g_lut_ready) return;
    unit = *(u32 *)sec;
    if (unit > 1) return;                 /* 只碰 unit 0/1，避开未初始化槽 */
    mode = *(u32 *)(sec + 8);
    if (mode != 7) g_serial++;            /* 被重建过：换签名，强制重传 */
    copy_nodes(sec + 0x0C, g_packed);     /* 729 × u32，预打包，非文件 IO */
    sec[4] = 0x07;                        /* flags：0x05 只出色度，0x07 才完整 */
    *(u16 *)(sec + 6) = 0;
    *(u32 *)(sec + 8) = 7;
    write_sig(sec + 0xB70, g_serial);
    dcache_clean(sec + 0x0C, 0xB64 + 8);  /* 或整个 0xC20 */
}
```

要点：

1. **表必须在菜单侧预读、预打包**。`nav_lut_table()` 每次 open/seek/read/close，
   绝不能进 AVIO 钩子（会在显示路径里做文件 IO）。钩子只做内存拷贝。
2. **`flags=0x07`**。nova 的 GX80 实测：`0x05` 只应用色度，`0x07` 才是完整 3D LUT；
   取景和 JPEG 都验证过。GX9 的 `nav_lut_img.c` 现在写的是 `0x05`，这是很可能被忽略的第二个失败原因。
3. **签名是"变更检测"**。`0x8403E87E` 与影子表 `0x06359738 + unit*8` 比较；
   不同才上传并更新影子。换 LUT / 被重建时让 `g_serial` 变，才能触发重传；
   不要写死一个固定签名。
4. **`unit > 1` 直接返回**。kind=1 槽 0 的 unit 是 `0x3776FB70`（垃圾）；
   如果 live 路径意外走到它，钩子不应该往里写。
5. **失败关闭**：没有选中 LUT / 表未就绪时直接返回，原 apply 照常执行。

### 4.3 常驻问题：`AWAY=1` 是 LUT 直出的前提

当前 `NOVAHOLD` 的 `HOLD` 默认 60 秒，菜单退出后钩子会释放。
LUT 要用于**拍照/录像**，就必须在菜单关闭后继续存在。

- 短期：用 `AWAY=1`（钩子保持安装、菜单隐藏），把 LUT 钩子的生命周期绑在 AWAY 上。
- 长期：给 LUT 一个独立的 "resident" 状态；退出菜单只卸载 UI，不卸载图像钩子。
- 注意：`AWAY=1` 目前**未真机**，先做一次空载飞行确认它本身不会引入回归。
  > 2026-12-10 更新：AWAY=1 已真机（auto-hide + AF/AE 成功）；Fn2 语义与信息显示问题见
  > [`analysis-project-status-2026-12-10.md`](../analysis/analysis-project-status-2026-12-10.md)。

---

## 5. 三次飞行计划（一次只动一个变量）

### Flight 0（只读，零写入）：把 `+0x138` 和两条 apply 路径摸清

在现有 `AVPROBE` 上加读：

| 项 | 地址 |
|---|---|
| `avio+0x138`（字节） | `0x86357460` |
| `avio+0x120 / +0x130 / +0x134 / +0x146` | `0x86357448 / 0x86357458 / 0x8635745C / 0x8635746E` |
| `avio+0x13c / +0x140`（已有） | `0x86357464 / 0x86357468` |
| 0x29C 源指针 | `[0x863575C4 + 0xC]` = `0x863575D0` |
| 源指针的 `+0x138` | 若指针有效，读 `src+0x138` |
| 备用图像 A（LCD） | `0x86359748 + 0x14EC`（mode）、`+0x2054`（签名） |
| 备用图像 B（HDMI） | `0x8635B854 + 0x14EC`（mode）、`+0x2054`（签名） |
| 影子签名表 | `0x86359738` 起 16 字节 |
| 全局表（已有） | `0x85EEE9FC` |
| `avtab / avtab2`（已有） | `0x86357F08 / 0x86357F28` |

分别在 `entry` 和 `final` 各打一次（menu 刚起时 AVIO 可能还没配置好）。
**判据**：

- `+0x138 == 0xFF` ⇒ 当前走备用路径，下一步钩 `0x8403F7B6`，写 `0x06359748/0x0635B854` 的 section。
- `+0x138 != 0xFF` ⇒ 当前走分发器路径，下一步钩 `0x8403F31E`，写 `0x8405056C(channel, idx)` 的 section。
- 两边都读不到/全 0 ⇒ AVIO 结构基址或时序不对，先别写。

### Flight 1（写入，单点）：按 Flight 0 的结论写一次

- 若是备用路径：在菜单退出后（`log_emit(final)` 之前）写 `0x06359748`（LCD）的 LUT 段，
  `flags=0x07`、`mode=7`、自定义签名，`dcache_clean`，读回 `mode/sig` 和 `0x85EEE9FC`。
  这一步**只验证写进去能不能被 apply 读到**；它会被下一帧 `0x403F5BC` 清掉，
  所以预期是"写后立刻看取景可能有一瞬"，或者根本没有 —— 真正的验证在 Flight 2。
- 若是分发器路径：`LUTWRITE=2` 的思路可用，但要把 `flags` 改成 `0x07`，
  并在写前确认 `[avio+0x13c]` 的 idx、`0x8405056C` 返回的 image。

**Flight 1 的目的不是让 LUT 永久生效，而是验证 section 写对、签名/上传逻辑对。**
如果 `lwavg`（全局表）在写后变成非 0，说明 `0x84046828` 被触发，section 被 apply 接受；
如果仍是全 0，说明 apply 没走到这个 section，Flight 2 的钩子才是答案。

### Flight 2（钩子，正式方案）：首选 `0x8403E990` 入口钩（见顶部补记）；双单点 fallback

- 备份原 4 字节，校验 `0x8403F31E == ff f7 37 fb` 和/或 `0x8403F7B6 == ff f7 eb b8`；
- 用 B.W/BL 编码器跳到 trampoline；写后回读、`dcache_clean`、`icache_invalidate_all`；
- `LUT=1` 时才安装；默认 0 时字节完全不变；
- 钩子里只做内存写，不做文件 IO；
- 退出时恢复原 4 字节；
- `AWAY=1` 时保持安装，让 LUT 在拍摄时继续生效。

**判据**：

1. 取景出现 LUT 效果（与 `Off` 对比）；
2. `0x85EEE9FC` 全局表非 0；
3. 切换 LUT / `Off`，画面跟着变；
4. 菜单退出后（AWAY）仍然生效；
5. 拍一张 JPEG，与 `Off` 对比 —— 若 JPEG 也有 LUT，直出成立；
6. 回放/自动回看没有双层 LUT（若出现，再加 playback guard）。

### Flight 2A 结果（2026-12-09 17:53）与 Flight 2B 设计

Flight 2A（只读计数）已飞，日志见 `out/hwlogs/20261209/FLIGHT2A-3349ca0a.NOVAHOLD.LOG`：

- `apst=0`、`apcalls=269`、`apbl=0/apbw=0/apoth=269`、`aplr=0x0403F323`；
- `apsec=0x0738E50C`（kind=0 slot 0）、`apunit=0`、`apmode=0`、
  `apsig=0x8527C1F7/0xF35FFF5E`；
- 菜单稳定：`intact=36/36`、`repairs=0`、`held_ms=13525`、`kswinst=3 kswst=0`。

结论：

1. **live 路径是 dispatcher**。`aplr=0x0403F323` 是 `0x0403F31E bl 0x8403E990` 的返回地址
   `0x0403F322` 加 Thumb 位；调用代码按 0x04 linked alias 执行。探针比较的是
   `0x8403F322/0x8403E07A`（service/even），所以 269 次全落进 `apoth`——分类 bug，
   不是“路径不明”。备用固定图像路径（`0x8403E07A`）没有出现。
2. **apply 看的是 kind=0 slot 0**（`0x0738D028+0x14E4`），不是 kind=1。
   `LUTWRITE=2` 写 kind=1 对这条路径无效。`LUTWRITE=1` 写的 kind=0 在本次飞行里
   mode 已经是 0、签名是原始值——那次 mode 7/自定义签名没有存活到这次。
3. **mode 7 的签名逻辑（社区 issue #1 更正）**：`0x423C628(section+0xB70, shadow)` 只比较
   bytes 0/1/2 + `u16@4/u16@6`（**忽略 byte 3**），返回 **0=相同、1=不同**。相同时 `r6=0`，
   跳过 LUT；**不同时**它把 section 的 8 字节 **拷到 shadow**（`memcpy(shadow, section, 8)`），
   置 `r6=1`，然后才 apply。**shadow 是“上次已应用签名”，不是期望值**——把 shadow 复制进
   section 会让比较变成“相同”→跳过。`nav_lut_apply()` 的 FNV 签名本身可用；若它与 shadow
   恰好相同，翻转 byte 0（被比较字节）再写。

Flight 2B（写入）设计：

- 在 `0x8403E990` 入口钩里写 **kind=0** section（`sec = 0x0738E50C`）：
  - 复用 `nav_lut_apply()` 的 729 节点写入（`sec+0xC`，8 组）；
  - `flags=0x07`、`value=0`、`mode=7`；
  - **写一个会变化的签名**（FNV 即可），并保证它与 shadow 在 bytes 0/1/2 或
    `u16@4/u16@6` 上不同；不要复制 shadow；byte 3 不参与比较，不能把 serial 只放在 byte 3；
  - 写后 `dcache_clean`；第一次写后如果固件重置，下一次 apply 再写（或每次检查
    `mode/sig` 后按需重写）；
  - 日志加 `apwrite/apsh0/apsh1`，`apcalls` 继续计数。
- 代码 patch/relay 安装改用 SMP 广播 I-cache 同步（`ICIALLUIS`），不要只依赖
  `0x043269A0` 的本核失效。
- 先在取景看 LUT 是否出现；再切 LUT/Off、退出菜单看是否跟随。

> 2026-12-09 晚：F2B 卡已构建并写 <SD卡>（222,464 B / `80352f11…`），
> `LUTAPPLY=2`、`LUT_IDX=3`、`NOVALUTS.BIN` 在卡上；待真机。

### Flight 3（直出与回放 guard）

- 拍 JPEG / 录一段视频，确认 LUT 是否烘进文件。
- 若 JPEG 没有：说明静态照片走的是另一个 image/unit（nova 注释：unit 0 = live/movie，
  unit 1 = stills）。需要找静态路径的 apply 或 builder，把同样的 section 写进去。
- 若回放出现双层 LUT：按 Luminol 的做法，在回放/自动回看时恢复原厂 section（或跳过钩子）。

---

## 6. 对"nova 菜单功能"的延伸

LUT 钩子一旦成立，同一张 register image 里的其它 NOVA 图像功能都可以复用这个落点：

| 功能 | GX80 对应 | GX9 可行性 |
|---|---|---|
| V-Log L | tone record 42 B → pstyle 行 | GX9 Photo Style 表 `0x844CB6B4`（59 行）已定位；tone 段 `+0x5C/+0x68` 与 GX80 同构 |
| Cinelike D/V | Photo Style 行 | GX9 原生有 Cinelike D/V（无需移植） |
| Tone tuner | `tone_install` | `+0x5C/+0x68` 字段已逐项核对 |
| Colour mixer / 饱和度 | `chroma_install` | `+0x800` 4 个增益，同构 |
| Film WB | `wb_scale3` | `+0x10/+0x2E/+0x44`，builder 副本 `+0x4C..+0x52` 同构 |
| Texture / grain | `mg_grain_edit` | 取决于 GX9 的 grain 段；先不动 |

**顺序建议**：先把 LUT 单点钩子跑通，再在同一钩子里加 tone/WB/chroma；
一次只加一个字段，每次都用取景/JPEG 对照。

值写相机（camset）是另一条独立线，不依赖 LUT 钩子，可并行推进；
但不要让它挡住 LUT 直出。

---

## 7. 还开放的问题（不要当成事实）

1. `avio+0x138 == 0xFF` 是否就是当前 live 状态（Flight 0 回答）。
2. 备用图像 `0x06359748 / 0x0635B854` 的 unit 是 0 还是 1，是否对应 LCD/HDMI。
3. `0x8403E990` 的 `0x8403E87E` 闸门在 GX9 上是否与 GX80 完全同语义（字节级同构，
   但 GX9 的 `0x8403E87E` 还多了一个 `0x04693244` 的 mode 表分支；GX80 是否有对应物未核对）。
4. `flags=0x07` 在 GX9 上是否同样得到完整 LUT（0x05 只出色度是 GX80 的实测；
   GX9 需要用 0x07/0x05 各飞一次对比）。
5. 静态照片是否走同一个 apply；若不走，静态路径的 image/unit 在哪。
6. `AWAY=1` 的生命周期与 LUT 钩子的释放顺序（先真机空载验证 AWAY）。
7. 28 个调用点的 icache 一致性：钩 `0x8403F31E/0x8403F7B6` 只改 4 字节，
   但仍需 `dcache_clean + icache_invalidate_all`；四核一致性仍是最大未解风险。

---

## 8. 给对方的回信要点（可直接用）

1. **`0x20CC` 是算错的**：`0x843 × 4 = 0x210C`。`0x2104` 在槽内还差 8 字节，
   不存在"写穿 0x38"。我们地址表 §2.2 早就修正过这个口算。
2. **`table[0]==0` 不是 AVIO 的门**：`0x8403EE6C movs r5,r0` + `0x8403EE78 bne`
   表示 channel != 0 时直接跳过 `table[idx]`；AVIO 通道 0x22/0x23 根本不查这张表。
   真机 `avtab` 也是 8 槽全 1。
3. **真正的门是 `avio+0x138`**：`== 0xFF` 时走 `0x8403F71E` 的备用固定图像路径，
   apply 在 `0x8403F7B6 b.w`；`!= 0xFF` 时才走 `0x8403EE68`，apply 在 `0x8403F31E bl`。
   你们只提了后者，漏了前者。
4. **签名闸门是"变更检测"，不是"禁止上传"**：我们本来就写自定义签名；
   需要的是换签名时触发重传，以及在 image 被重建后重新触发。
5. **"guard 被跳过"不是已证真因**：我们手上的 lookup trampoline 源码重放了
   `cmp r0,#9; bhs`。真正的教训是"不要钩 28 路共享入口"，不是"重定位一定会丢 bhs"。
6. **钩子不是坏事，钩错地方才是**：`0x8403F31E` 和 `0x8403F7B6` 各自只有一个调用者，
   apply 是只读的，钩在它前面是低风险；真正危险的是 `0x8405056C` 和 builder。
7. **`flags` 要用 0x07**：nova 在 GX80 上验证 `0x05` 只出色度，`0x07` 才是完整 LUT，
   取景和 JPEG 都生效。GX9 现在代码里是 0x05。

---

## 9. 代码改动清单（下一版 payload）

| # | 文件 | 改动 | 风险 |
|---|---|---|---|
| 1 | `nav_lut_img.c` | `LUT_FLAGS 0x05` → `0x07`（或 CFG 可选） | 低 |
| 2 | `nav_lut_img.c` | 新增 `nav_lut_section_hook(u8 *sec)`：只写 section，无文件 IO | 低 |
| 3 | `nav_lut_img.c` | 新增预打包缓存 `u32 g_packed[729]`，选 LUT 时填充 | 低 |
| 4 | `nav_lut_tramp.S` | 新增 AVIO apply trampoline（push 6 寄存器 → C → pop → `b.w 0x8403E990`） | 中 |
| 5 | `nav_lut_img.c` | `nav_lut_img_install()` 改为 patch `0x8403F31E` 和/或 `0x8403F7B6`，校验原字节、回读 | 中 |
| 6 | `navanav.c` | `LUT=1` 时安装 AVIO 钩子；`AWAY=1` 时保持；退出时恢复 | 中 |
| 7 | `nav_lut.c` | 选 LUT 时只读一次表 → 打包 → 设置 `g_serial++`；钩子里不再读文件 | 低 |
| 8 | `navanav.c` | AVPROBE 增加 `+0x138`、源指针、备用图像 mode/sig，entry/final 各一次 | 零风险 |
| 9 | 测试/门禁 | 原字节校验、`LUT=0` 字节不变、钩子只改 4 字节、写后回读 | 低 |

**安全边界（不变）**：
- 不钩 `0x8405056C` 的入口，也不钩 builder 内的两个 `bl`；
- 不盲写 kind=1 槽 0（unit 是垃圾）；
- 写前备份、写后读回、失败关闭；
- 任何钩子默认 `LUT=0` 关闭，字节级不变；
- 每次真机飞行只动一个变量。

---

## 10. 结论（给决策用）

1. **主线正确**：菜单、卡载荷、输入隔离、刷机/救回都应保留。
2. **LUT 落点要换**：从"写槽"换成"钩 apply 的两个单点"。
   `0x8403F31E`（分发器路径）+ `0x8403F7B6`（备用路径）覆盖全部两个 apply。
3. **当前最可能的 live 路径是 `+0x138 == 0xFF` 的备用路径**：因为 kind=1 槽 0 的
   垃圾 mode 一旦被 apply 会索引天文数字的表地址，相机必崩；相机没崩，说明没走它。
   所以 `LUTWRITE=2` 很可能失败，而且失败原因不是短版说的三条。
   > ⚠️ 已过时（2026-12-09 晚）：Flight 2A/2B/2B2 的 `aplr=0x0403F323` 表明实际走 dispatcher；
   > 见 `PROGRESS.md` §1.12。保留为历史。
4. **"LUT 直出"架构可行**：nova 在 GX80 上已验证同一 register image LUT 对取景和 JPEG
   都生效；GX9 的 section 同构。先取景，再 JPEG，再回放 guard。
5. **下一步只需一次只读飞行**：读 `avio+0x138` 和两条 apply 路径的 image。
   这一次飞行就能把"写哪里"钉死，之后所有写入都有据可依。
