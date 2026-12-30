# 地址表 25 条 · 可逐条交叉验证格式（2026-12-08）

> 给「热插卡 + 显示接管」路线的同项目同学。
> **用途**：你逐条核对后回一份「一致 / 冲突」清单。**冲突项比一致项更有价值** ——
> 一致只说明两边镜像同源，冲突才说明我们某一侧的地址体系或字段语义有错。
>
> **约定**：`服务地址 = 运行时地址 + 0x80000000`（本项目实测约定，与你的地址体系一致）。
> 本文件所有「服务地址」列都是 `0x8xxxxxxx`，你的运行时地址 = 它减 `0x80000000`。
>
> **数据来源**：本表**不是凭记忆填的**。每一行的「原始字节」都是
> `python gx9_analyze.py verify` 当场从 `out/fw15/*.bin`（官方 1.5 明文）读出来的，
> 并且每条都带一条**独立判据**（不是"读一下打印出来"）。脚本是唯一来源。
>
> **可信度**：
> - **A** = 字节精确 / 数学可判定（跨机型唯一强证据）
> - **B** = 唯一序言命中（弱一档，仍需调用图确认）
> - **-** = 未定位（如实列出，不填猜测）
>
> 复验命令、原始输出、统计、5 条未定位项在 §3–§5。

---

## 1. 25 条已复验条目

| # | 名称 | 服务地址 | 运行时地址 | 原始字节（前 8 B） | 证据 / 判定 | 可信度 |
|---|---|---|---|---|---|---|
| 1 | `builder` | `0x841BA9EC` | `0x041BA9EC` | `2d e9 f0 47 00 f1 d8 04` | 序言 `push {r4-r10,lr}`；被 `0x841BAFC0` 处 `bl` 唯一调用 | **A** |
| 2 | `ip_hook_site` | `0x841BAFC0` | `0x041BAFC0` | `ff f7 14 fd 40 f6 28 21` | 该处是 `bl`，目标解出 `0x841BA9EC`（= `builder`） | **A** |
| 3 | `section_init` | `0x8403EBBE` | `0x0403EBBE` | `10 b5 04 46 00 f5 00 50` | 序言 `push {r4,lr}; mov r4,r0`；被 `builder` 内 `0x841BAA58` 的 `bl` 调用 | **A** |
| 4 | `lut_sec_clear` | `0x8403EB42` | `0x0403EB42` | `41 f2 e4 42 88 50 70 47` | 指令本身就是 `movw r2,#0x14E4 ; str r0,[r1,r2] ; bx lr`（清 LUT section），立即数按 Thumb-2 规则解码得 `0x14E4` | **A** |
| 5 | `SWAP_SITE`（交换漏斗） | `0x8480A442` | `0x0480A442` | `40 4a 70 b5 14 3a 0c 46` | 与 GX80 `0x00964408` 逐字节一致；`40 4a 70 b5` 在 postboot1（4.46 MB）内**唯一** | **A** |
| 6 | `swap_caller`（漏斗唯一调用者） | `0x847F420A` | `0x047F420A` | `38 b5 04 46 69 46 00 20` | 与 GX80 `0x00972E5A` 逐字节一致；函数内 `bl` 在 `0x847F4218`（入口 +`0x0E`）→ `0x8480A442` | **A** |
| 7 | `eglWaitClient` | `0x847F83AE` | `0x047F83AE` | `70 b5 43 f2 00 05 fe f7` | 与 GX80 `0x0098B31E` 逐字节一致 | **A** |
| 8 | `SET_SRC` | `0x8405F850` | `0x0405F850` | `2d e9 f0 4f b5 b0 04 46` | 序言在 program 内**唯一命中**；⚠ 全镜像**无 BL 调用者**，疑为函数指针表调用 | **B** |
| 9 | `VIS_SITE` | `0x8406C368` | `0x0406C368` | `13 f0 1f fb 0b f8 05 40` | 该处是 `bl`，目标解出 `0x8407F9AA`（= `VIS_APPLY`） | **B** |
| 10 | `VIS_APPLY` | `0x8407F9AA` | `0x0407F9AA` | `10 b5 ce b0 04 46 98 21` | 序言 `10b5ceb004469821` 在 program 内**唯一命中** | **B** |
| 11 | `verify_pubkey`（验签公钥） | `0x84622BAA` | `0x04622BAA` | `54 57 29 2f 06 fd 79 bf` | 64 B 满足 P-256 曲线方程且**不是**生成元（`mod 4 == 2`，与 GX80 的对齐方式相同）；描述符 `0x84622C44` 反向指向它 | **A** |
| 12 | `verify_desc`（验签描述符） | `0x84622C40` | `0x04622C40` | `40 00 00 00 aa 2b 62 04` | `u32[0]=64`（长度）、`u32[1]=0x04622BAA`（**linked 地址**，不是服务地址） | **A** |
| 13 | `aes_key`（AES-128 内容密钥） | `0x847502C4` | `0x047502C4` | `27 e7 c0 22 34 c6 18 67` | 16 B 全值 `27e7c02234c61867935861fe5fb823d0`，逐字节一致；上游 1.5 指纹一致（1.4 在 `0x8D0284`，1.5 偏移 `+0x40`） | **A** |
| 14 | `fs_open` | `0x84209A2C` | `0x04209A2C` | `2d e9 f0 47 86 b0 04 46` | `push.w{r4-r8,sb,sl,lr}; sub sp,#0x18; mov r4,r0; movs ip,r1`；mode 分支 0/1/2/3 + access 分支 0/1/2；成功时填 vtable；错误基址 literal `0x84209DB4` = `0x80000001` | **A** |
| 15 | `fs_read` | `0x84209BEA` | `0x04209BEA` | `1f b5 03 79 9b b1 43 79` | `push{r0-r3,r4,lr}; ldrb [r0,#4] cbz; ldrb [r0,#5] cbz; ldrb [r0,#0x18]`；查已打开+读权限，`ldr r0,[f+0x14]` 取句柄 → `bl 0x84178928`；返回字节数 / `0x8000xxxx` | **A** |
| 16 | `fs_write` | `0x84209C28` | `0x04209C28` | `1f b5 03 79 93 b1 83 79` | 同上，但查 `[f+6]` 写权限；句柄 → `bl 0x841789EA`，并经 `vtable+0xc` 调实际写 | **A** |
| 17 | `fs_close` | `0x84209BC0` | `0x04209BC0` | `10 b5 04 46 00 79 30 b1` | `push{r4,lr}; mov r4,r0; ldrb r0,[r0,#4]; cbz`；`ldr [r4,#0x14]` 句柄 → `bl 0x84178836` → 清 `[r4,#4]` | **A** |
| 18 | `fs_seek` | `0x84209CE8` | `0x04209CE8` | `1c b5 01 79 4f f0 ff 34` | `push{r2,r3,r4,lr}; ldrb r1,[r0,#4]; mov.w r4,#-1`。⚠ **这条地址表里名字有误**：它 `push {r2,r3,r4,lr}` 后只把 s64 off 交给 `0x8417988A`，而后者开头就 `strd r0,r0,[r5]` 清零再回填 —— 它是 **tell / size**，**不接受 whence**。真正带 whence 的是 `0x84209C64`（`cmp r0,#1/#2` 分派 SET/CUR/END，底层 `0x84178B0A`） | **A** |
| 19 | `dly_tsk` | `0x841B2F34` | `0x041B2F34` | `2d e9 f0 41 07 46 73 f1` | `push.w{r4-r8,lr}; mov r7,r0`；`blx run_tsk(0x8432643C)`；`mvn r5,#0x18; adds r7,r7,#1; str r7,[r4,#0x4c]` 置唤醒时刻。调用者传 `#0x3e8/#0x7d0/#0xa`，**单位 = ms** | **A** |
| 20 | `memset_neon` | `0x841B4CB8` | `0x041B4CB8` | `00 20 a0 e3 08 0b 2d ed` | ★ **ARM 模式**（capstone `CS_MODE_ARM`）：`vdup.32 q0/q1` + `vstm r0!,{d0-d3}`，每次 32 B | **A** |
| 21 | `memcpy_neon` | `0x841B4D0C` | `0x041B4D0C` | `f0 41 2d e9 20 20 52 e2` | ★ **ARM 模式**：`pld [r1,#0x80]` 预取 + `ldm/stm {r3-r8,ip,lr}`，每次 32 B | **A** |
| 22 | `dcache_clean`（clean+invalidate） | `0x84326778` | `0x04326778` | `30 40 2d e9 0c d0 4d e2` | ★ **ARM 模式**：`push {r4,r5,lr}`；循环 `mcr p15,0,r4,c7,c14,1`（**DCCIMVAC**，clean+invalidate）步长 `0x40`，末尾 `dmb sy`。**签名 `(u32 addr, u32 len)`**（`r4=r0=start`, `r5=r1=len`, `r5+=r4` 后按 `[[start, end)]` 循环） | **A** |
| 23 | `icache_inval` | `0x843269A0` | `0x043269A0` | `04 e0 2d e5 0c d0 4d e2` | ★ **ARM 模式**：`str lr,[sp,#-4]!`；`mcr p15,0,r0,c7,c5,0`（ICIALLU）+ `c7,c5,6`（BPIALL）+ `dsb/isb/dmb`，**无参数** | **A** |
| 24 | `irq_lock` | `0x841B1B50` | `0x041B1B50` | `ef f3 00 80 00 f0 80 00` | `mrs r0,apsr; and r0,#0x80; cpsid i; bx lr` —— **返回旧状态**；236 处调用 | **A** |
| 25 | `irq_restore` | `0x841B1B5C` | `0x041B1B5C` | `00 28 00 d1 62 b6 70 47` | `cmp r0,#0; bne +; cpsie i; bx lr`；82 处调用 | **A** |

**另有 1 条「运行期 RAM 地址」**（不在任何固件明文组件内，`verify` 单列，不做字节校验）：

| 名称 | 运行期地址 | 服务别名 | 证据 / 判定 | 可信度 |
|---|---|---|---|---|
| `ps_settings` | `0x0634FCB8` | `0x8634FCB8` | RAM 结构基址；`+0xFBC` 被 `ldrh` 读 44 次、`+0xFB0` 被 `strb` 写 78 次（Photo Style 重算请求） | **A** |

---

## 2. 与你的条目直接相关的字节级事实（请重点核这几条）

这三条是本轮离线**新解出来**的，直接影响「冻结交换」怎么写，比地址本身更重要：

| # | 事实 | 原始字节 / 依据 |
|---|---|---|
| 1 | `0x8480A442` 的**真实签名**是 `int funnel(u32 arg0, u32 *out)`；函数体是 `ldr r2,[pc,#0x100]` →（literal `@0x8480A544`，值 `0x07DF5BFC`）→ `subs r2,#0x14` → `mov r4,r1; mov r5,r0; mov r1,r0; ldr r0,[r2,#4]; bl 0x847F9CE6; mov r0,r5; bl 0x84809F10; str r0,[r4]; movs r0,#1; pop {r4,r5,r6,pc}` | `40 4a 70 b5 14 3a 0c 46 05 46 01 46 50 68 ef f7 49 fc 28 46 ff f7 5b fd 20 60 01 20 70 bd` |
| 2 | 调用者 `0x847F420A` 把结果写回 record 用的是 **`strh`（u16）**，不是 `str`。也就是说 **`record+0x0E` 是 u16** | `0x847F421C: e1 6a` = `ldr r1,[r4,#0x2c]` → `0x847F4220: c8 81` = `strh r0,[r1,#0x0e]` |
| 3 | 漏斗的 `arg0` **恒等于** `*(u32*)(record+0x04)`，因为调用者先 `ldr r0,[r4,#0x2c]` 再 `ldr r0,[r0,#4]` 才 `bl`。这条可以当成 record 地址的**自校验锚点** | `0x847F4214: e0 6a` / `0x847F4216: 40 68` / `0x847F4218: 16 f0 13 f9` |

> 由此推出一条纪律：**「把 `*idxp` 原样写回」必须通过 `*out`（arg1）走**，而不是直接改 `record+0x0E` 然后指望它生效 ——
> 因为调用者在 `bl` 返回后会**无条件**用 `*out` 的低 16 位覆盖 `record+0x0E`。直接写 record 会被它盖掉。
> 详见 `analysis-swap-probe-plan.md`。

---

## 3. 复验命令

```bash
cd "<项目根>"

# 唯一数据来源：逐条复验（A 类按 note 里的签名重算，不是读一下打印）
python gx9_analyze.py verify
```

预期输出末行：`复验：25 通过 / 0 失败 / 5 未定位 / 1 运行期地址`
（本次实跑结果见 §4，逐字复制，未改动。）

如需单条复核（下面四条都实跑过，输出与本文一致）：

```bash
# 官方组件基址：program 0x83E80000（9.9 MB）、postboot1 0x847F0000（4.46 MB）
python gx9_analyze.py dasm 0x847f420a        # 反汇编：能直接看到 strh r0,[r1,#0xe]
python gx9_analyze.py callers 0x847f420a     # 谁调用漏斗调用者 → 6 处
python gx9_analyze.py sites                  # NOVA 的 GX80 站点在 GX9 的可匹配性
python gx9_analyze.py holecheck 0x84758000 0x847F0000   # blob 洞的 BL/常量命中数（应为 0）
```

---

## 4. 本次实跑输出（逐字复制，未改动）

```text
dump: main_83e80000_00980000.bin  9,961,472 bytes  0x83e80000..0x84800000

=== GX9 地址表 v0 · 逐条复验 ===
官方明文目录：<项目根>\out\fw15

  ✅ builder            0x841ba9ec  [A]  2de9f04700f1d804  序言 push {r4-r10,lr}
  ✅ ip_hook_site       0x841bafc0  [A]  fff714fd40f62821  bl → 0x841ba9ec
  ✅ section_init       0x8403ebbe  [A]  10b5044600f50050  序言 push {r4,lr}; mov r4,r0
  ✅ lut_sec_clear      0x8403eb42  [A]  41f2e44288507047  movw #0x14e4
  ✅ SWAP_SITE          0x8480a442  [A]  404a70b5143a0c46  与 GX80 逐字节一致
  ✅ swap_caller        0x847f420a  [A]  38b5044669460020  与 GX80 逐字节一致
  ✅ eglWaitClient      0x847f83ae  [A]  70b543f20005fef7  与 GX80 逐字节一致
  ✅ SET_SRC            0x8405f850  [B]  2de9f04fb5b00446  序言唯一命中
  ✅ VIS_SITE           0x8406c368  [B]  13f01ffb0bf80540  bl → 0x8407f9aa
  ✅ VIS_APPLY          0x8407f9aa  [B]  10b5ceb004469821  序言唯一命中
  ✅ verify_pubkey      0x84622baa  [A]  5457292f06fd79bf  P-256 曲线点（非生成元）
  ✅ verify_desc        0x84622c40  [A]  40000000aa2b6204  len=64, ptr=0x4622baa (期望 linked 0x4622baa)
  ✅ aes_key            0x847502c4  [A]  27e7c02234c61867  AES-128 key 逐字节一致
  ✅ fs_open            0x84209a2c  [A]  2de9f04786b00446  push.w{r4-r8,sb,sl,lr}; sub sp,#0x18; mov r4,r0; movs ip,r1
  ✅ fs_read            0x84209bea  [A]  1fb503799bb14379  push{r0-r3,r4,lr}; ldrb [r0,#4] cbz; ldrb [r0,#5] cbz; ldrb [r0,#0x18]
  ✅ fs_write           0x84209c28  [A]  1fb5037993b18379  push{r0-r3,r4,lr}; ldrb [r0,#4] cbz; ldrb [r0,#6] cbz; ldrb [r0,#0x18]
  ✅ fs_close           0x84209bc0  [A]  10b50446007930b1  push{r4,lr}; mov r4,r0; ldrb r0,[r0,#4]; cbz
  ✅ fs_seek            0x84209ce8  [A]  1cb501794ff0ff34  push{r2,r3,r4,lr}; ldrb r1,[r0,#4]; mov.w r4,#-1
  ✅ dly_tsk            0x841b2f34  [A]  2de9f041074673f1  push.w{r4-r8,lr}; mov r7,r0
  ✅ memset_neon        0x841b4cb8  [A]  0020a0e3080b2ded  ARM: mov r2,#0
  ✅ memcpy_neon        0x841b4d0c  [A]  f0412de9202052e2  ARM: push {r4,r5,r6,r7,r8,lr}
  ✅ dcache_clean       0x84326778  [A]  30402de90cd04de2  ARM: push {r4,r5,lr}
  ✅ icache_inval       0x843269a0  [A]  04e02de50cd04de2  ARM: str lr,[sp,#-4]!
  ✅ irq_lock           0x841b1b50  [A]  eff3008000f08000  mrs r0,apsr; and r0,#0x80; cpsid i; bx lr
  ✅ irq_restore        0x841b1b5c  [A]  002800d162b67047  cmp r0,#0; bne +; cpsie i; bx lr
  [RAM] ps_settings        0x0634fcb8  [A]  RAM 结构基址；+0xFBC 被 ldrh 读 44 次、+0xFB0 被 strb 写 78 次
  [--] KEY_SITE           GX80 0x1651da  → GX9 未定位
  [--] touch_hook         GX80 0x182408  → GX9 未定位
  [--] rec_limit_29_59    GX80 0x0be240  → GX9 未定位
  [--] SRC_SITE0          GX80 0x970f78  → GX9 未定位
  [--] SRC_SITE1          GX80 0x97249c  → GX9 未定位

复验：25 通过 / 0 失败 / 5 未定位 / 1 运行期地址
```

**统计口径**：25 = 逐条做了独立字节/数学校验且通过；0 = 校验不过的条数为 0（不是"没查"）；
5 = 明说未定位（不猜）；1 = 运行期 RAM 地址（不在明文组件内，单列，不做字节校验）。

**分布**：A 类 22 条（其中 **4 条是 ARM 态函数**：`memset_neon` / `memcpy_neon` / `dcache_clean` / `icache_inval`，表中已标 ★）、B 类 3 条、运行期 RAM 1 条。

---

## 5. 5 条未定位项（如实写「未定位」，不填猜测）

| 名称 | GX80 地址 | GX9 状态 | 已尝试的判据（全部 0 命中） |
|---|---|---|---|
| `KEY_SITE`（按键扫描 hook） | `0x001651DA` | **未定位** | GX80 `KEY_SCAN`(`0x164F82`) 序言 `2de9f84f044641f0` 在 GX9 **0 命中** |
| `touch_hook`（触摸注入） | `0x00182408` | **未定位** | GX80 `touch_main`(`0x3700F6`) 序言 `2de9f0417f4d0426` 在 GX9 **0 命中** |
| `rec_limit_29_59` | `0x000BE240` | **未定位** | 用户明确不在意，本轮未追 |
| `SRC_SITE0`（显示源设置） | `0x00970F78` | **未定位** | 字节 `5ff77fd9` 在 GX9 postboot1（4.46 MB）**0 命中** |
| `SRC_SITE1`（显示变更后重指） | `0x0097249C` | **未定位** | 字节 `5df7edde` 在 GX9 postboot1 **0 命中** |

> `KEY_SITE` / `touch_hook` 的目标函数**序言都匹配不上**，说明 GX9 的按键/触摸驱动实现与 GX80 差异较大
> （很可能换了供应商），需要从字符串或寄存器访问特征入手，不能靠字节沿用。
> **这 5 条请当作「两边都还没有」处理，不要按地址换算去用。**

---

## 6. 请你回填的格式（省你时间，直接照这个填）

| # | 名称 | 你的运行时地址 | 你 dump 的原始字节 | 判定 | 备注 |
|---|---|---|---|---|---|
| 1 | `builder` | | | 一致 / 冲突 / 未覆盖 | |
| 2 | `ip_hook_site` | | | 一致 / 冲突 / 未覆盖 | |
| 3 | `section_init` | | | 一致 / 冲突 / 未覆盖 | |
| 4 | `lut_sec_clear` | | | 一致 / 冲突 / 未覆盖 | |
| 5 | `SWAP_SITE` | | | 一致 / 冲突 / 未覆盖 | |
| 6 | `swap_caller` | | | 一致 / 冲突 / 未覆盖 | |
| 7 | `eglWaitClient` | | | 一致 / 冲突 / 未覆盖 | |
| 8 | `SET_SRC` | | | 一致 / 冲突 / 未覆盖 | |
| 9 | `VIS_SITE` | | | 一致 / 冲突 / 未覆盖 | |
| 10 | `VIS_APPLY` | | | 一致 / 冲突 / 未覆盖 | |
| 11 | `verify_pubkey` | | | 一致 / 冲突 / 未覆盖 | |
| 12 | `verify_desc` | | | 一致 / 冲突 / 未覆盖 | |
| 13 | `aes_key` | | | 一致 / 冲突 / 未覆盖 | |
| 14 | `fs_open` | | | 一致 / 冲突 / 未覆盖 | |
| 15 | `fs_read` | | | 一致 / 冲突 / 未覆盖 | |
| 16 | `fs_write` | | | 一致 / 冲突 / 未覆盖 | |
| 17 | `fs_close` | | | 一致 / 冲突 / 未覆盖 | |
| 18 | `fs_seek`(`0x84209CE8` = tell) | | | 一致 / 冲突 / 未覆盖 | |
| 19 | `dly_tsk` | | | 一致 / 冲突 / 未覆盖 | |
| 20 | `memset_neon`(ARM) | | | 一致 / 冲突 / 未覆盖 | |
| 21 | `memcpy_neon`(ARM) | | | 一致 / 冲突 / 未覆盖 | |
| 22 | `dcache_clean`(ARM) | | | 一致 / 冲突 / 未覆盖 | |
| 23 | `icache_inval`(ARM) | | | 一致 / 冲突 / 未覆盖 | |
| 24 | `irq_lock` | | | 一致 / 冲突 / 未覆盖 | |
| 25 | `irq_restore` | | | 一致 / 冲突 / 未覆盖 | |

**最想要的 5 条**（优先级从上到下，都是我们判据最弱或语义最有争议的）：

1. **#18 `fs_seek`** —— 我们这边认定它其实是 tell/size，真正带 whence 的是 `0x84209C64`。**这条会不会冲突最有价值。**
2. **#6 `swap_caller`** —— 漏斗唯一调用者。请顺带确认：你能看到 `0x847F420A` 有 6 个调用者
   （`0x847F2E46`、`0x847F2E5A`、`0x847F3314`、`0x847F3328`、`0x847F3454`、`0x847F3490`）吗？
3. **#5 `SWAP_SITE`** —— 请确认 `0x8480A442` 在 postboot1 内**唯一**（我们看到 `40 4a 70 b5` 只有 1 处）。
4. **#22 `dcache_clean`** —— 我们按 `(u32 addr, u32 len)` 调用它。请确认你的 `plat_gx9.c` 是同一签名。
5. **#13 `aes_key`** —— 16 B 全值，逐字节比对即可。

> ⚠️ 只想提醒一句：**#22/#23 是 ARM 态函数**，从 Thumb 代码里必须经函数指针 `blx` 过去；
> 若你那边写成直接调用（编译器生成 `bl`），会静默跑飞。这条我们踩过。

---

## 7. 变更记录

| 日期 | 内容 |
|---|---|
| 2026-12-08 | 首次导出。25 条复验 + 1 条运行期 RAM + 5 条未定位。附 §2 三条字节级新事实（漏斗签名 / `strh` u16 / `arg0 == *(record+4)`）。 |
