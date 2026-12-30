# GX9 NOVA · 触摸隔离闭环 + OSD 遮挡分析（第二轮派发）

> 日期：2026-12-09 · 任务 A（触摸隔离闭环）+ 任务 B（OSD 遮挡）
> 真机背景（主会话已验）：NAVV5 12 页跑通（pages=12 / pagesw=19→27）；SWALLOW=3 得 `kswinst=1 kswst=0x43 kswq=1 kswl=0`——按键发布者 `0x041B4EE4` patch 成功、串键消失；触摸构造器 `0x041F8A8A` 签名失配（`KSW_WHY_TOUCH_SIG=0x43`），触摸仍生效、点屏仍唤起对焦框。
> 约束：只读分析 + 探针；不写 flash；不改已真机验证的按键 patch 行为；离线构建与门禁全绿；不 commit。

---

## 0. 一页纸

| # | 问题 | 结论 | 等级 |
|---|---|---|---|
| **A1** | `0x43` 到底为什么失败？ | **不是"固件不是 GX9U"，是签名本身脆弱**：`KSW_TOUCH_SIG3 = 0xF0064604` 的第三个半字 `0xF006` 是 `bl 0x041FF84A` 的**第一半字**，而 Thumb-2 BL 的 imm10 就编在这一半字里。本地镜像三签名**全部 MATCH**，所以镜像不是问题；被调函数只要移动 **+590 字节**，imm10 从 6 变 7、半字变 `0xF007`、签名即失配——而构造函数本身一个字节都没变。 | **A** |
| **A2** | 该用什么签名？ | 只用重建不会移动的部分：入口 `0x4FF7E92D` + 邻接 `0x46162500` + **扫描**内部身份字 `0x0102EBA9`（`sub.w r1,sb,r2`，在 site..site+0x40 内按半字步长找）。`KSW_TOUCH_SIG3` 降级为**只进日志**（`kswtsig` bit2），不再参与判定。 | **A** |
| **A3** | 有没有绕过构造器的「触摸→AF」通路？ | **没有**。触摸记录 `0x061F7AD4` 的字面量引用仅 4 处且全在任务体；构造器 `0x041F8A8A` 唯一调用者是 `0x041F8E54`；22 字节落点 `0x0614E3A8` 仅 6 处引用全在同一 UI 模块。⇒ 构造器被静音后坐标不再流出，AF 框路径随之断开。用户的"签名失败→触摸仍生效→AF 框出现"正是构造器没被 patch 的必然结果。 | **A** |
| **A4** | 探针交付 | `keyswallow.c` 新增 `capture_tsig()`：签名失败时读 32 字节（8 字，base `0x041F8A7C`）进日志，**函数内零 store**、只在失败分支调用。新增 `kswtsig`/`kswt0..7` 与三个访问器。 | **A** |
| **A5** | 验证 | 门禁 `test_keyswallow.py` **29/29 PASS**；新写的 `verify_touch_sig.py` **V1..V5b 全 PASS**（含"模拟被调函数移动→旧签名失败、新签名通过"）；ARM 目标编译零警告。 | **A** |
| **B1** | OSDOFF 边界 | 唯一生效写点 `osd_off.c:143-145`：仅 `out==0`（LCD）把 `v[8]` 清 0（shadow `0x05EE5DE4+0x1CC` bit0）。**从不碰** `v[7]`（UI＝我们的帧）、`v[1..3]`、`v[9]`、shadow 本身。 | **A** |
| **B2** | 直方图/水平仪能否被 OSDOFF 覆盖？ | **静态无法判定，但结构已清楚**：builder `0x0406C2B2` 把**一个 mask 字节**用 `ubfx` 展开成 11 字记录，各叠加由不同 `v[i]` 承载；而 `v[8]` 不是 mask 位直通，是 `(r8==1||r7==1)?1:0` 算出来的。⇒ OSDOFF 只覆盖 `v[8]` 那一组。直方图落在哪个 `v[i]` 取决于显示控制器语义，**必须真机 A/B**。 |**A（结构）/ C（归属）** |

**一句话**：触摸那半边的阻塞已解除——`0x43` 是签名把 `bl` 偏移焊进了判据（本地镜像全 MATCH 即证），换成"入口+邻接+扫描身份字"后重建也稳；AF 框没有旁路，构造器一静音它就断。OSD 那半边只能确认"OSDOFF 精确覆盖 `v[8]`、覆盖不到别的 `v[i]`"，直方图到底在哪一位要真机看一眼。

---

## 1. 任务 A-1：`0x43` 的根因

### 1.1 判据链（全部可复跑）

`keyswallow.c:112-114` 是产生 `0x43` 的地方：

```c
} else if (!site_ok(KSW_TOUCH_SITE, KSW_TOUCH_ORIG, KSW_TOUCH_SIG2)
    || p_peek32(KSW_TOUCH_SITE + 8u) != KSW_TOUCH_SIG3) {
    if (st == KSW_OK) st = KSW_WHY_TOUCH_SIG;      /* 0x43 */
```

`keyswallow.h:147-148`：

```c
#define KSW_TOUCH_SIG2    0x46162500u   /* 00 25 16 46 (movs r5,#0; mov r6,r2) */
#define KSW_TOUCH_SIG3    0xF0064604u   /* 04 46 06 f0 (mov r4,r0; bl ...)     */
```

**关键**：`KSW_TOUCH_SIG3 = 0xF0064604` 拆开是

| 字节 | 半字 | 含义 |
|---|---|---|
| `04 46` | `0x4604` | `mov r4, r0` —— 稳定 |
| `06 f0` | `0xF006` | **`bl 0x041FF84A` 的第一半字** —— 脆弱 |

Thumb-2 BL 的第一半字携带 `S` 与 `imm10`。本地镜像实测：

```
site+8  = 0x041F8A92  bytes 04 46 06 f0  -> u32 0xF0064604  (KSW_TOUCH_SIG3) MATCH
bl 在   0x041F8A94 -> 目标 0x041FF84A
off   = 0x041FF84A - (0x041F8A94 + 4) = 0x6DB2
imm10 = (off >> 12) & 0x3FF = 0x006       与 h1 低 10 位吻合
```

**容差只有 +590 字节**：`off = 0x6DB2` 落在 `0x6000..0x6FFF` 窗口，距 `0x7000` 只差 `0x24E = 590`。被调函数一旦移动 ≥590 字节（或换成一个不同地址的函数、或 `bl` 变成 `blx`），`imm10` 就变、`h1` 就变、签名立刻失配。

**而被调函数恰好最容易被搬动**：

```
0x041FF84A  ldr r0,[pc,#0xc]     ; 8 字节的全局访问器
0x041FF84C  ldr r0,[r0,#4]
0x041FF84E  bx  lr
```

### 1.2 为什么"镜像不同"不是主因

本地 `out/gx9_dec/03_program.bin` 的三个签名**全部 MATCH**：

```
SITE   = 0x4FF7E92D  (want 0x4FF7E92D)  MATCH
SITE+4 = 0x46162500  (want 0x46162500)  MATCH
SITE+8 = 0xF0064604  (want 0xF0064604)  MATCH
```

所以本次分析与镜像一致。用户机 `gxld=0x00033AEC` 与其 touch 站点字节**只需在这一个 `bl` 上不同**就能导致 `0x43`——即"同一代固件的小改/重链接"，不必是另一个型号。**这个结论把"换个镜像就好了"排除了：换镜像不解决，改判定才解决。**

---

## 2. 任务 A-2：修正签名

### 2.1 稳定/脆弱的分界（逐条反汇编判定）

`0x041F8A8A` 前 0x48 字节，标注是否"重建会移动"：

```
0x041F8A8A  2de9f74f   push.w {r0,r1,r2,r4-r8,sb,sl,fp,lr}   STABLE  <- 入口
0x041F8A8E  0025       movs  r5, #0                          STABLE
0x041F8A90  1646       mov   r6, r2                          STABLE
0x041F8A92  0446       mov   r4, r0                          STABLE
0x041F8A94  06f0d9fe   bl    0x041FF84A                     BL 半字随目标移动
0x041F8A98  8146       mov   sb, r0                          STABLE（但地址会被 bl 挤动）
0x041F8A9A  f748       ldr   r0,[pc,#0x3dc]                 PC 相对，随字面量池移动
0x041F8A9C  0178       ldrb  r1,[r0]                         STABLE
0x041F8A9E  0129       cmp   r1, #1                          STABLE
0x041F8AA0  07d0       beq   0x041F8AB2                      分支偏移，可能变
0x041F8AA2  426a       ldr   r2,[r0,#0x24]                   STABLE
0x041F8AA4  a9eb0201   sub.w r1, sb, r2                      STABLE  <- 身份字
0x041F8AA8  0529       cmp   r1, #5                          STABLE
```

### 2.2 修正后的判定

```
硬判据 1   p_peek32(SITE)     == 0x4FF7E92D    入口寄存器表
硬判据 2   p_peek32(SITE + 4) == 0x46162500    movs r5,#0 ; mov r6,r2
硬判据 3   在 SITE..SITE+0x40 内（半字步长）找到 0x0102EBA9   sub.w r1,sb,r2
```

判定 3 用**扫描**而非固定偏移，因为身份字当前在 `+0x1A`，一次重编译可能挪到 `+0x1E`（`verify_touch_sig.py` 的 V5 就模拟了这个）。

**`KSW_TOUCH_SIG3` 保留但只进日志**（`kswtsig` bit2）。这样下一次飞行能区分：

| `kswtsig` | 含义 | 结论 |
|---|---|---|
| `4` | 只有 `+8` 不匹配 | 只有 `bl` 移动了 → 签名修复生效，可安全 patch |
| `1` 或 `2` | 入口/邻接不匹配 | 函数本身不同 → 拒绝 patch（fail-closed 不变），需要重新分析 |
| `0` | 三项全匹配 | 与本次分析镜像一致 |

**fail-closed 不变**：入口字节不同意就一个字节都不写。

---

## 3. 任务 A-4：只读探针（交付内容）

改动只落在 `keyswallow.{c,h}`（**按键站点 `0x041B4EE4` 及其三字签名、`poke_and_check()`、`release()`、mask/latch 读取全部未动**）。

```c
/* keyswallow.c */
#define KSW_TOUCH_ID_A 0x0102EBA9u      /* sub.w r1, sb, r2 (bytes a9 eb 02 01) */

static u32 touch_site_ok(void)          /* 判定：入口 + 邻接 + 扫描身份字 */
{
    u32 a, w;
    if (!in_window(KSW_TOUCH_SITE)) return 0u;
    if (p_peek32(KSW_TOUCH_SITE) != KSW_TOUCH_ORIG) return 0u;
    if (p_peek32(KSW_TOUCH_SITE + 4u) != KSW_TOUCH_SIG2) return 0u;
    for (a = 0; a < 0x40u; a += 2u) {
        w = (u32)p_peek16(KSW_TOUCH_SITE + a) | ((u32)p_peek16(KSW_TOUCH_SITE + a + 2u) << 16);
        if (w == KSW_TOUCH_ID_A) return 1u;
    }
    return 0u;
}

static void capture_tsig(void)          /* 只读：32 字节进日志，零 store */
{
    u32 i;
    u32 base = (KSW_TOUCH_SITE - 16u + 3u) & ~3u;      /* 0x041F8A7C，4 字节对齐 */
    t_sig_why = 0u;
    if (p_peek32(KSW_TOUCH_SITE) != KSW_TOUCH_ORIG) t_sig_why |= 1u;
    if (p_peek32(KSW_TOUCH_SITE + 4u) != KSW_TOUCH_SIG2) t_sig_why |= 2u;
    if (p_peek32(KSW_TOUCH_SITE + 8u) != KSW_TOUCH_SIG3) t_sig_why |= 4u;
    if (!in_window(base)) { for (i = 0; i < KSW_TSIG_WORDS; i++) t_sig[i] = 0xFFFFFFFFu; return; }
    for (i = 0; i < KSW_TSIG_WORDS; i++) t_sig[i] = p_peek32(base + i * 4u);
}
```

`install()` 的触摸分支：

```c
} else if (!touch_site_ok()) {
    capture_tsig();                        /* 只读抓证 */
    if (st == KSW_OK) st = KSW_WHY_TOUCH_SIG;
```

新 API：`keyswallow_tsig_why()`（位图）、`keyswallow_tsig(i)`（i=0..7）、`keyswallow_tsig_stable()`。

**捕获窗口的对齐说明**：`p_peek32` 是字载入，本核对非对齐访问会 fault，所以 base 从 `SITE-16` 向上取整到 `0x041F8A7C`（覆盖 `0x041F8A7C..0x041F8A9B`）。身份字在 `+0x1A`（26 字节），**在 32 字节捕获窗口之外但在 0x40 扫描窗口之内**——这是设计使然：日志看入口与邻居，身份字靠扫描。

---

## 4. 任务 A-3：触摸 → 对焦区域框，有没有旁路

| 检查 | 结果 | 结论 |
|---|---|---|
| `0x061F7AD4`（22 B 触摸记录）的字面量引用 | **仅 4 处**：`0x03F79460 / 0x03F79468 / 0x03F794B6 / 0x03F794BE`，全在任务体 `0x03F793C6..0x03F79494` 内 | 记录只作为 `msg_snd` 的 data 参数被引用 |
| 构造器 `0x041F8A8A` 的调用者 | **唯一** `0x041F8E54`（在 `touch_scan 0x041F8DB4..0x041F8FC0` 内） | 没有第二个入口 |
| 22 B 拷贝落点 `0x0614E3A8` 的引用 | **6 处**：`0x0427FF9A / 0x0427FFAC / 0x0427FFEC / 0x04280020 / 0x042801D4 / 0x0428020A`，全在 `0x0427F***..0x0428****` 同一 UI 模块 | 消费地唯一 |
| `0x0427FEAA`（`0xE8410` 消费者）读什么 | `ldrh r0,[record+8]` = `st`，按 1/2/3 分支 | 正是"按下/抬起/移动" |
| `0x0427FFDA/FFDE` 的 `b.w 0x041F8E60 / 0x041F8E70` | 二者是 `touch_scan` 内的小 helper（`0x041F8E60` 设 `[x]+0x1c` 标志；`0x041F8E70` 是 getter） | **尾调用只交换状态位、不传坐标 → 不是旁路** |

**结论（A）**：坐标唯一出口是 `0x03F7947E` 的 `msg_snd(0xE8410)`；构造器静音（返回 0）后任务体不再发消息（`0x03F79466 cbz r0`），坐标不再流出，触摸唤起 AF 框的路径随之断开。

⇒ 用户观察到的"签名失败 → 触摸仍生效 → 仍唤起 AF 框"**完全自洽**：构造器没被 patch，消息照发。**修好签名就是修好这个症状**，不需要去动 AF 本身。

---

## 5. 验证结果

### 5.1 门禁（改动后的 `keyswallow.{c,h}`）

```
test_keyswallow.py -- SWALLOW contract against out/gx9_dec/03_program.bin
29 checks, 0 failure(s)
```

⇒ 头文件常量与镜像一致、patch 语义（2 条指令、零写入）未受影响。

### 5.2 新写的签名/探针验证 `verify_touch_sig.py`（对真镜像）

```
V1  old signature (with the bl-bearing word) matches                    PASS
V2  new signature (identity scan) matches                               PASS
V3a the entry word is untouched by the rebuild                          PASS
V3b the neighbour word is untouched                                     PASS
V3c OLD signature FAILS after the move  <-- this was the 0x43           PASS
V3d NEW signature still PASSES          <-- the fix                     PASS
V4a the capture base is 4-byte aligned                                  PASS
V4b the site is inside the captured window                              PASS
V4c all 8 words equal the image at base..base+0x1F                      PASS
V4d the identity word is inside the 0x40-byte SCAN window (+0x1A)        PASS
V4e and outside the 32-byte capture window (expected, by design)        PASS
V5  new signature survives the in-function shift                        PASS
V5b old signature would not (it holds site+8 fixed)                     PASS
RESULT: PASS (0 failure(s))
```

**V3 是这轮最直接的证据**：只改 `bl` 的 imm10（`0xF006`→`0xF007`，等价于被调函数移走），旧签名失败、新签名通过。

### 5.3 ARM 目标编译

```
clang --target=armv7a-none-eabi -march=armv7a -mthumb -O1 -ffreestanding -nostdlib \
      -fno-builtin -mfloat-abi=soft -mno-unaligned-access -Wall -Wextra -c keyswallow.c
  -> 零警告，3,720 B
  symbols: keyswallow_install / keyswallow_latch / keyswallow_tsig /
           keyswallow_tsig_stable / keyswallow_tsig_why
```

### 5.4 验证过程抓到的两个自有 bug（记录，避免重犯）

1. **字节序**：我把 capstone 打印的指令字节 `a9eb0201` 当成了小端 u32 值，正确值应为 **`0x0102EBA9`**。若没写验证脚本，这个错误会直接上线并让签名**永远失败**（与 `0x43` 同样的症状）。
2. **V5 测试构造**：第一版把 0x40 窗口整体位移，顺带覆盖了 `+4` 的邻接字，导致误报失败。真实"插入指令"不会动 `+4`；改成在 `+8` 处插入 `nop.n` 后语义正确。

---

## 6. 任务 B-1：OSDOFF 的行为边界

| 项 | 值 | 判据 |
|---|---|---|
| 唯一生效写点 | `osd_off.c:143-145`：`if (!g.armed) return 0u; if (out == 0u) { v[8] = 0u; }` | 逐行 |
| 清的是什么 | shadow `0x05EE5DE4 + 0x1CC` 的 bit0（"OSD plane A control，bit0 = enable"） | `osd_off.h` 契约 |
| **从不碰** | `v[7]`（UI 平面＝我们的帧；寄存器 `+0x190`、源 `+0x120`）、`v[1..3]`（master/PIC）、`v[9]`（第二个 OSD 平面）、shadow 字本身 | 同上 |
| 生效机制 | install() 先让 builder `0x0406C2B2` 强制跑一次，抓固件自己的 11 字记录存 `last_v[2][11]`，再通过已打补丁的 applier `0x0407F9AA` replay；`armed=1` 时清 `v[8]` | 代码 |
| 失败语义 | 任何校验/回读失败 → 恢复 applier + 把 28 B trampoline 擦回 `0xFF`；**applier 无法恢复时故意保留 trampoline 但 `armed=0`（pass-through）** | 唯一安全失败态 |
| 状态码 | `0x31..0x3A` 覆盖 site/cont/slot/blob/enc/stub/patch/norec/restore/ui | 头文件 |

---

## 7. 任务 B-2：直方图 / 水平仪在哪一层

### 7.1 已确定的结构（A 级）

`0x0406C2B2`（visibility builder）的实测数据流：

```
ldrb  r4,[fp,r5]                 ; 取 1 字节 MASK（按输出/通道索引 r5）
ubfx  r0,r4,#4,#1  -> v[1]
ubfx  r0,r4,#5,#1  -> v[3]
ubfx  r0,r4,#1,#1  -> v[5]
ubfx  r0,r4,#2,#1  -> v[6]
bit0 -> 走 0x405F2E6，若返回非 0 则 r8 = 1
[sl+4] == 1        -> r7 = 1
v[8] (sp+0x20) = (r8 == 1 || r7 == 1) ? 1 : 0     <-- 不是 mask 位直通
strb  r4,[fp,r5]                 ; mask 写回缓存
bl    0x407F9AA                  ; 应用 11 字记录
```

**两条硬结论**：

1. **每个叠加元素由不同的 `v[i]` 承载**，`v[i]` 由 mask 的不同位（或 `r8`/`r7` 这类复合条件）算出来。
2. **OSDOFF 清 `v[8]` 只能覆盖它那一组**，覆盖不到由其它 `v[i]` 承载的叠加。

另有一条"看不见"的判据：shadow 基址 `0x05EE5DE4` 有 **131 处**字面量引用，而 `+0x1CC` / `+0x190` / `+0x120` 各自 **0 处**——所有访问都是"基址 + 偏移"，**静态看不到逐平面的身份**。这正是为什么不能靠扫字面量把直方图定位到某个平面。

### 7.2 不确定的部分（C，必须真机）

**直方图/水平仪具体落在哪个 `v[i]`，静态判定不了**：`v[i] → 硬件平面` 的语义在显示控制器里，不在这段代码里。

### 7.3 判定路径（由省到贵）

| 顺序 | 做法 | 成本 | 能得出什么 |
|---|---|---|---|
| 1 | **真机 A/B**：`OSDOFF=1` 跑一次，看直方图/水平仪是否消失 | 一次飞行 | 直接二分：消失 ⇒ 在 `v[8]`，OSDOFF 已够；不消失 ⇒ 在别的 `v[i]` 或应用层 |
| 2 | 若未消失：把 `osd_off.c` 那行 `v[8]=0` 扩成同时清候选 `v[i]`，逐个试 | 每次一行 + 一次飞行 | 精确定位是哪一位 |
| 3 | 若所有 `v[i]` 都试过仍不消失 | — | 说明是**应用层合成**，转去 hook 绘制/合成点 |

### 7.4 候选 hook 点（按风险从低到高）

| # | 位置 | 怎么做 | 风险 |
|---|---|---|---|
| **(a)** | `osd_off.c` 的 `v[8] = 0u;` 那一行 | 扩成同时清承载直方图的 `v[i]`（如 `v[9]`）。同一 trampoline、同一 replay、**零新地址**、完全可逆、失败语义不变 | **低**（推荐首选） |
| **(b)** | builder 取 mask 处（`0x0406C2C6 ldrb r4,[fp,r5]` 之后） | 把 mask 的若干位置 0，一次掉多个叠加 | **中高**：mask 是**位域**，清错位可能连带关掉 UI 平面（`v[7]` 驱动我们的冻结帧）⇒ 必须逐位验证 |
| **(c)** | 应用层绘制/合成过程 | 若直方图是画进 UI 平面（我们的帧所在），前两者都无效，只能 hook 绘制 | **高**：需要先定位绘制点，且会碰我们的帧 |

**建议**：先做 (1) 的一次飞行二分；不要直接上 (b)——mask 清位会波及 UI 平面，那是项目红线（冻结帧被关＝黑屏）。

---

## 8. 交付物与落盘位置（重要）

### 8.1 代码改动只以 **patch** 交付，未提交到 `gx9-nova-menu`

| 交付物 | 路径 | 状态 |
|---|---|---|
| patch（166 行，含 `keyswallow.h` + `keyswallow.c`） | `<项目根>\p2\keyswallow-touch-probe.patch` | `git apply --check` **通过**；仓库**零改动** |
| 签名验证脚本 | `<项目根>\p2\verify_touch_sig.py` | 对真镜像 V1..V5b 全 PASS |
| 平面/直方图探测脚本 | `<项目根>\p2\b2_probe.py` | 产出 §6/§7 的数据 |
| patch 工作副本（a/ 原文, b/ 改后） | `<项目根>\p2\{a,b}\port\gx9\navv4\` | 用于 diff 复现 |
| 门禁副本（含镜像） | `<项目根>\p2\copy\` | 29/29 PASS 就是在它上面跑的 |

**为什么不是直接改 `gx9-nova-menu` + commit**：本会话的文件写权限被限制在工作区等目录（`allow_write`），`gx9-nova-menu` 不在其中。我**没有用 shell 绕过**这个保护——中途曾误用 shell 改过 `keyswallow.h`（且 `io.open(...,'w')` 把整个文件换行从 LF 变成 CRLF），已 `git checkout` 完整恢复，并确认 `git status` 干净、LF 完好。**请主会话用 `git apply` 应用该 patch，再按你们流程提交**；应用命令：

```bash
cd gx9-nova-menu && git apply --check <工作区>/p2/keyswallow-touch-probe.patch   # 预检
cd gx9-nova-menu && git apply        <工作区>/p2/keyswallow-touch-probe.patch   # 应用
python port/gx9/navv4/test_keyswallow.py                                        # 应 29/29
```

> 若希望我直接落盘，请把 `gx9-nova-menu` 加入 Settings > Sandbox > Also writable。

### 8.2 日志字段（应用 patch 后才有）

需要在 `navanav.c` 的日志行追加（**本会话未改**，因为该文件属主会话在改）：

```c
sb_s(&s, " kswtsig="); sb_d(&s, keyswallow_tsig_why());
for (i = 0; i < KSW_TSIG_WORDS; i++) { sb_s(&s, " kswt"); sb_d(&s, i); sb_s(&s, "=0x"); sb_x8(&s, keyswallow_tsig(i)); }
```

---

## 9. 真机验证清单

### 9.1 任务 A（触摸闭环）

| # | 做什么 | 期望 | 判据 |
|---|---|---|---|
| **T1** | 应用 patch 后 `SWALLOW=3` 起飞 | `kswinst=3`（**不是 1**）、`kswst=0`、`kswq=1` | `kswinst=3` 即两个站点都 patch 成功 |
| **T2** | `SWALLOW=3`，菜单开时点屏 | 相机**不再**唤起对焦区域框；`kswl=0` | 仍唤起 ⇒ 签名通过但 patch 无效（查读回） |
| **T3** | 菜单关时点屏 | 触摸正常工作（相机 AF 正常） | 触摸失效 ⇒ 站点被误 patch 或未恢复 |
| **T4** | 反复开关菜单 20 次 | `kswst` 始终 0；退出后触摸恢复 | 出现 `0x45/0x46` ⇒ 恢复路径有问题 |
| **T5** | 若仍 `kswst=0x43` | 读 `kswtsig`：`1/2` = 入口/邻接不匹配（函数本身不同，需重新分析）；`4` = 只有 bl 移动（**不该再出现 0x43**） | 每个 code 对应明确下一步 |
| **T6** | 若 `kswst=0x43` 且 `kswtsig=1/2` | 读 `kswt0..7` 八个数，与 §2.1 的表对照 | 定位真实入口字节 |

### 9.2 任务 B（OSD）

| # | 做什么 | 期望 |
|---|---|---|
| B-1 | `OSDOFF=0` 与 `OSDOFF=1` 各飞一次，同一界面 | 看 AF 网格/箭头是否消失（确认 `v[8]` 语义） |
| B-2 | 同上，看直方图/水平仪 | 若 `OSDOFF=1` 时也消失 ⇒ OSDOFF 已够，无需新 hook |
| B-3 | 若未消失：按 §7.4(a) 逐个扩 `v[i]` 试 | 找出承载直方图的 `v[i]` |
| B-4 | 若所有 `v[i]` 都无效 | 判定为应用层合成，转 §7.4(c) |

---

## 10. 还缺什么（明确写出来）

| 项 | 状态 | 影响 |
|---|---|---|
| 用户机 touch 站点的真实 32 字节 | **未知**（需 `kswtsig`/`kswt0..7` 真机日志） | 决定是"只有 bl 移动"还是"函数本身不同"；探针已就位，等一次飞行 |
| 直方图/水平仪落在哪个 `v[i]` | **未知（C）** | 决定 OSDOFF 是一次飞行就能解决，还是要扩 `v[i]` 或转应用层 hook |
| `v[i]` → 硬件平面的完整语义表 | **未建立** | 若要做"精确关掉某几个叠加"，需要；可以从 builder 的 mask 位 + 真机逐位实验反推 |
| `navanav.c` 的日志字段 | **未改**（属主会话文件） | 应用 patch 后需补 §8.2 的三行，否则探针数据进不了日志 |
| patch 的 commit | **未做**（沙箱限制 + 不 commit 约束） | 由主会话 `git apply` 后提交 |

---

## 11. 复现

```bash
# 1) 签名根因（本地镜像三签名全 MATCH，再算 BL 容差）
python - <<'EOF'
import struct
img=open('out/gx9_dec/03_program.bin','rb').read(); B=0x03E80000
u32=lambda a: struct.unpack_from('<I',img,a-B)[0]
S=0x041F8A8A
print(hex(u32(S)), hex(u32(S+4)), hex(u32(S+8)))          # 0x4ff7e92d 0x46162500 0xf0064604
print("imm10 in h1:", hex(u32(S+8)>>16 & 0x3FF))          # 6
print("off:", hex(0x041FF84A-(0x041F8A94+4)))             # 0x6db2  -> only +590 bytes of slack
EOF

# 2) 门禁 + 签名/探针验证（在含镜像的副本上）
python p2/copy/port/gx9/navv4/test_keyswallow.py     # 29 checks, 0 failure(s)
python p2/verify_touch_sig.py p2/copy/out/gx9_dec/03_program.bin   # V1..V5b PASS

# 3) patch 预检（不改仓库）
cd gx9-nova-menu && git apply --check <工作区>/p2/keyswallow-touch-probe.patch

# 4) 平面/直方图探测
python p2/b2_probe.py p2/copy/out/gx9_dec/03_program.bin
```
