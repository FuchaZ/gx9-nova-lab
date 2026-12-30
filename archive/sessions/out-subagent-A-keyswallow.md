# GX9 / navv4 · 串键与触摸隔离（keyswallow）——上游移植面 + 最小新增 hook

> 角色：subagent A（输入隔离）· 日期 2026-12-09
> 只读输入：`out/gx9_dec/03_program.bin`（9,895,936 B，链接基址 `0x03E80000`）、`repo/developer/src/**`（上游 NOVA 源码，**未改**）、
> `port/gx9/navv4/**`（**未改** `navanav.c`/`ui.c`/`nav_pages_v4.c`）、`reports/keyswallow-2026-12-08.md`、
> `reports/key-input-gx9.md`、`reports/touch-verify.md`、`reports/dispatcher-hunt.md`、`reports/osd-deep-2026-12-08.md`
> 新增（工作区，可丢）：`out/keyswallow/{gx.py,iref.py,q.py,ctx.py,win.py,scan.py,make_patch.py,verify_build.sh}`
> 新增（项目，交付物）：`port/gx9/navv4/keyswallow.{c,h}`、`port/gx9/navv4/keyswallow-integration.patch`、
> `port/gx9/navv4/test_keyswallow.py`
> **未 commit、未 push、未运行 `build_navv4_local.sh`、未写 `out/GX9LDR_NAVV4.BIN`。**

---

## 0. 一页纸

| # | 问题 | 结论 | 等级 |
|---|---|---|---|
| 1 | 上游 NOVA 有没有"吞键/吞触摸"？ | **有，而且是完整实现**：`fw.c:25 KEY_SITE 0x1651da` + `fw.c:245-255 install_key_hook()` + `fw.c:197-243 key_after()`；`fw.c:314-324 p_touch_enable()` + `fw.c:302-313 touch_after()`；`fw.c:508` 队列分发到 `menu.c:571 menu_key()` / `menu.c:717 menu_touch()`。**串键/触摸的根因是 navv4 没有移植这两段，不是缺少吞键 hook。** | **A** |
| 2 | 哪些能直接搬到 GX9 卡载荷？ | `key_after`/`touch_after` 的**逻辑**、`install_key_hook`/`p_touch_enable` 的**B.W 打补丁模式**、`st_touch_t`+`st_touch_lcd_x`、`plat.h` 的 `K_*` 位表：改常量即可。**但 `key_after` 里 `ks[0]=0` 这一步在 GX9 上无效**（相机不读 mask，读记录 → A 级证据），必须换成"记录静音"。 | A / B |
| 3 | GX9 按键链定位 | `key_scan 0x041B58A6`（调用者**只有** `0x041B5C12`，= 上游 `KEY_SITE` 的对应物，原字 `0xFE48F7FF` = `bl 0x041B58A6`）→ `key task 0x041B5BF4`（调用者 `0x03F793CE`/`0x03F794E4`）→ **发布者 `0x041B4EE4`**（调用者 `0x041B5CA0`/`0x041B60E8`；消息码 `0xE8001` 全镜像**唯一**字面量 `0x041B51E8`，装载点 `0x041B4F02`）→ 记录 `key+0x50 = 0x062191F8`（0x54 B）→ 队列 `0xC1`。 | **A** |
| 4 | GX9 触摸链定位 | `touch_scan 0x041F8DB4`（调用者**只有** `0x03F79462`，= 上游 `0x182408` 的对应物，原字 `0xFCA7F27F` = `bl 0x041F8DB4`）→ 事件构造器 `0x041F8A8A`（调用者**只有** `0x041F8E54`）→ 记录 `0x061F7AD4`（22 B，`st@+8`）→ 消息 `0xE8410`（字面量唯一，`0x03F7946C`）。 | **A** |
| 5 | GX9 的 "busy latch"（G9 的 `clear_key_and_touch_busy_latch`） | **按键侧找到了**：`0x05ECAC60+0x2c = 0x05ECAC8C`，发布成功路径在 `0x041B5CA8` 清它。我们的"假成功"返回值 1 正好走这条路径 → **latch 每次吞键都被原生清掉**。app 侧另有一个"读-改-写 bit1"的形态（`0x04251750 bic #2` on `0x0614CB48`），语义未定位（C）。 | A / C |
| 6 | app 侧（相机 UI）按键消息的消费点 | **未定位**（C）。队列 `0xC1` 的接收循环是 `0x03F6D59C`，只比较 `code == 0xE8003`；`0xE8001`（按键记录）在该循环里落到 trace 分支。分发器 `0x03F6D448` 按 `[msg+4]` type 分派（type `0xE` → `0x04251710`）。 | **C** |
| 7 | 本轮交付的隔离方案 | **方案 M（已实现、已离线验证）**：两个**原地 4 字节** patch——`0x041B4EE4 → movs r0,#1; bx lr`（按键发布静音，走"成功"分支顺带清 latch）、`0x041F8A8A → movs r0,#0; bx lr`（触摸事件静音，`touch_scan` 状态机照常跑）。**不需要 trampoline**（GX9 载荷距 program 约 58 MB，超出 B.W ±16 MB）。 | **A（离线）** |
| 8 | 完整贴上游的路线 | **方案 P**：near trampoline（loader 槽位剩 28 B）+ payload 侧 `key_after`/`touch_after` 的 C 移植（含坐标投递 `0x40000000\|st<<24\|(x+x>>3)<<12\|y`、`fw_down`/`touch_hold`、replay/inject）。设计与字节已给出（§3.1），本轮**未实施**（需改 `navanav.c` 的槽位所有权判定 + 新增汇编 tramp）。 | 设计 A / 实施未做 |

**一句话**：输入归属的设计是上游的，我们只补两处"上游在 GX9 上做不到"的地方——因为 GX9 的相机不读 mask（读记录），且 GX9 的载荷离 program 太远（B.W 不可达）。

---

## 1. 方向纠正后的结论：先看上游，再谈新增

### 1.1 上游已有的输入处理（`repo/developer/src`，只读引用）

| 上游位置 | 做什么 | GX9 对应物 | 移植判定 |
|---|---|---|---|
| `fw.c:25` `#define KEY_SITE 0x1651da` | 按键 hook 站点 = `bl key_scan` 的调用点 | **`0x041B5C12`**（`ff f7 48 fe` = `bl 0x041B58A6`，`bl_scan` 全镜像**唯一**调用者） | **改常量即可** |
| `fw.c:445` `key_hook_site_ok()` 校验 `0xfed2f7ff` | 安装前确认站点仍是 `bl` | 校验 `0xFE48F7FF` | **改常量** |
| `fw.c:245-255` `install_key_hook()` | 校验 `(h1&0xf800)==0xf000 && (h2&0xd000)==0xd000`，手编码 Thumb-2 B.W，`p_code_patch(site,b,4)` | 同（目标改到 near tramp） | **可搬**（需 `p_code_patch`，见 §1.3-③） |
| `fw.c:197-243` `key_after(u16 *ks)` | 读 `ks[0]`（mask）给自己用；`S.open` 时 `ks[0]=0; ks[1]=0`（"相机看不到按键"）；方向键重复（`rep_scans>40`，每 9 scan）；`ks+0x26/+0x2a` 转盘→方向并入队后清零；`wait_release`；组合键 hold（`HOLD_SCANS`）+ 短按 8-scan 重放；`inject_mask`；S9 透传 | `ks = 0x062191A8`（**同一结构**：`+0x26/+0x28/+0x2a` 是转盘 u16，`key-input-gx9.md §2.4`） | **逻辑可搬**，但 `ks[0]=0` 在 GX9 **无效**（见 §1.2） |
| `fw.c:302-313` `touch_after(int r)` | 归属判定：`fw_down`（相机已看到按下，必须让它看到抬起）、`touch_hold`（菜单打开前开始的触摸留给相机）；否则事件变成队列项 `0x40000000\|st<<24\|(x + x>>3)<<12\|y`，固件拿到 0 | `r = 0x041F8DB4` 返回值；记录 `0x061F7AD4`（`st@+8`，`x/y` 0..639/0..479，`touch-verify.md §6.1` 同布局） | **逻辑可搬**（换记录指针常量） |
| `fw.c:314-324` `p_touch_enable(int on)` | 校验 `p_peek32(0x182408)==0xfe75f1ed`，B.W 到 `touch_tramp`；关时写回原 4 字节 | 站点 **`0x03F79462`**（`7f f2 a7 fc` = `bl 0x041F8DB4`，唯一） | **改常量 + 需要 near tramp** |
| `fw.c:508` | 队列分发：`k & 0x40000000` → `menu_touch(x,y,st)`，否则 `menu_key(k, raw)` | navv4 无队列（`navanav.c` 直接读 mask） | 未移植 |
| `menu.c:571` `menu_key(u32 k, u32 held)` | 方向/SET(`K_MENU`)/Fn2(back)/DISP(peek)/dial=next | navv4：`nav_key()` 只有 UP/DOWN/SET/BACK 的边沿 | 未移植（大工程） |
| `menu.c:717` `menu_touch(x,y,state)` | tap=选中+激活、drag 滚动+glide、slider 跟随手指、横向 swipe 翻页 | navv4 无触摸 UI | 未移植 |
| `plat.h:45-46` `K_*` 位表 | `K_UP=0x08 K_DOWN=0x10 K_RIGHT=0x20 K_LEFT=0x40 K_FN2=0x80 K_PLAY=0x100 K_AFAE=0x400 K_DISP=0x800 K_MENU=0x1000 K_MOVIE=0x2000 K_DIAL=0x8000 K_FN1=0x80000` | GX9 实测**逐位相同**，只有 `K_DIAL` 被 GX9 搬到 **bit26**（`key-input-gx9.md §9`） | **直接搬**（`K_DIAL` 例外） |
| `gx80_state.h:189-199` `st_touch_t` + `st_touch_lcd_x()` | 22 B 记录 + `x + (x>>3)` 640→720 | `0x061F7AD4` 同布局、同换算 | **直接搬** |
| `tramp.S:6-15` `key_tramp` | `push {r4,lr}; mov r4,r0; ldr r12,=key_scan; blx r12; mov r0,r4; bl key_after; pop {r4,pc}` | 结构可搬，**位置不同**（必须放 near 槽位，见 §3.1） | 结构可搬 |
| `tramp.S:51-58` `touch_tramp` | 同形，`r0=记录, r1=0` → `r0="新事件"` | 同 | 同上 |

> 结论：**"吞键/吞触摸"在上游不是新想法，是既有实现**。移植它的最大利好是 `K_*` 位表与 `st_touch_t` 布局在两代之间**逐位/逐字节一致**（GX9 实测），所以 `key_after`/`touch_after` 里的逻辑几乎可以原样搬。

### 1.2 为什么 `key_after` 不能原样搬：GX9 的消费面不同（A 级）

`reports/keyswallow-2026-12-08.md §2`（A 级，本次用 `iref.py` 复核过）：

* `0x062191A8`（mask）全镜像**只有 8 条 `ldr`**，全部在 `0x041B5BF4..0x041B5CF8`（按键任务体自己），且只做 bit0/bit1 读改写；
* 相机真正消费的是 `key+0x50 = 0x062191F8` 的 **0x54 字节记录**，由 `0x041B4EE4` `memcpy` 后经 `msg_snd(0xC1, 8, 0xE, code=0xE8001)` 发出（`0x041B4F16 bl 0x0421ACF4`）；
* 另有 raw-ADC 旁路 `0x041B5DCE..`，但它只对**组合键**成立（见 §2.1-⑤）。

所以上游那句 `ks[0] = 0; ks[1] = 0`（"相机看不到按键"）在 GX9 上只会让我们自己的解码看到 0，而相机照收记录。**这就是"必须新增"的那一半**，也是 §3.2 方案 M 的全部内容。

### 1.3 三处"上游有、但 GX9 上缺件"的移植缺口（都是新增，不是重写）

| # | 缺口 | 上游有 | GX9 现状 | 补法 |
|---|---|---|---|---|
| ① | **记录静音点** | `key_after` 清 `ks[0]` 就够 | 相机读记录（A） | 在发布者 `0x041B4EE4` 静音（§3.2），或方案 P 里 `key_after` + 发布静音双管 |
| ② | **near trampoline** | payload 距 `KEY_SITE` 7.7 MiB，B.W 直达 | 载荷 `0x00A13000` 距 program 约 58 MB，**超出 B.W ±16 MiB**；loader 槽位 `0x03E9F098..0x03E9F0FF` 已被 navv4 swap stub（48 B）+ osd_off tramp（28 B）占 76 B，**剩 28 B**；且 `navanav.c:803 slot_is_our_stub()` 只认这两个 blob | 方案 P：扩槽位所有权（改 `navanav.c`，patch 可带）或另找 near 空间 |
| ③ | **`p_code_patch`** | `fw.c:63-72` 完整实现（对齐字写 + 全核 I-cache + 中断锁 + journal） | `plat_gx9.h` 明确 `p_code_patch` **未移植**（`PLAT_GX9_ALLOW_UNPORTED` 下是 no-op，"NEVER implemented"）；`osd_off.c:101`、`keyswallow.c` 各自内联了一份 | 抽一个共享实现（新代码，~30 行），两处复用 |

---

## 2. GX9 静态定位：候选地址、调用链、判据

> 口径：`out/gx9_dec/03_program.bin`，链接基址 `0x03E80000`，文件偏移 = 地址 − 基址。
> 所有调用者数量来自 `iref.py` 的**精确 BL/BLX 编码扫描**（手工解码 + capstone 复核；`kit/callsites.py` 的线性扫描会在字面量池处失步，本报告不依赖它）。

### 2.1 按键链（五级，A 级）

```
① key_scan            0x041B58A6   ADC(0x0621935A/5C/5E) → mask，写 [key+0x00]
                                     调用者：0x041B5C12（唯一）
② key task body       0x041B5BF4   每 tick：key_scan → 记录构建(0x041B5150) → 发布 → bit0/1 读改写
                                     调用者：0x03F793CE(r0=0)、0x03F794E4(r0=1)
③ publisher           0x041B4EE4   memcpy(0x54 from key+0x50) + msg_snd(0xC1,8,0xE,code=0xE8001)
                                     调用者：0x041B5CA0（扫描路径）、0x041B60E8（命令键路径）
                                     原字节：30 b5 85 b0 05 46 00 24 ... 尾部 0x041B4F16: 65 f0 ed fe
④ record / msg        key+0x50 = 0x062191F8（0x54 B），msg code 0x000E8001
                                     字面量 0x041B51E8 全镜像唯一，装载点 0x041B4F02（唯一）
⑤ raw-ADC 旁路        0x041B5DCE / 0x041B5DE6 / 0x041B5E1A / 0x041B5E4E / 0x041B5E92 / 0x041B5EB0
                                     消费者 0x03F7901E（tick）、0x04101164
```

**⑤ 的判据（重要，用来回答"普通方向键会不会从旁路走"）**：
六个谓词都把三路 ADC 用同一组解码器（`0x041B57A2` 阶梯B、`0x041B57E2` 阶梯A、`0x041B5830` 阶梯C）重新解一遍，
然后 `movw r1,#set; bics r1, r0; bne skip` → **`set AND NOT mask == 0` 即"set 的每一位都被按住"**。
实测集合（逐条反汇编）：

| 谓词 | set | 含义 |
|---|---|---|
| `0x041B5DCE` | `0x00080080` | Fn1 + Fn2 |
| `0x041B5DE6` | `0x508` | AE-LOCK + PLAY + UP |
| `0x041B5E1A` | `0x520` | AE-LOCK + PLAY + RIGHT |
| `0x041B5E4E` | `0x1010` | MENU/SET + DOWN（另加阶梯A 原始值落在窄窗 `0x80..0xF0` 且 `0x041E7E40()==1`） |
| `0x041B5E92` | `0x510` | AE-LOCK + PLAY + DOWN |
| `0x041B5EB0` | `0x510` | 同上 |

⇒ **单个方向键不是任何 set 的子集**，所以"↓ 打开自拍/驱动模式"不可能来自这条旁路，只能来自记录消息（③④）。
⇒ 唯一需要留心的组合是 `SET + DOWN`（菜单里完全可能发生：SET 进 EDIT 后按住 DOWN 连调），它要同时满足阶梯A 窄窗 + `0x041E7E40()==1`，概率低但**列入真机验证清单**（§6 V6）。

### 2.2 触摸链（三级，A 级）

```
① touch_scan        0x041F8DB4   4 状态机([0x05ECE5C8+0x20])；状态3 读设备记录 13 B → 调构造器
                                  调用者：0x03F79462（唯一）＝ 上游 0x182408 的对应物
② constructor       0x041F8A8A   写 22 B 记录到 0x061F7AD4（st@+8、st2@+0x12）并返回"新事件"
                                  调用者：0x041F8E54（唯一，在 touch_scan 内）
                                  原字节：2d e9 f7 4f 00 25 16 46 04 46 06 f0 ...
③ msg               0xE8410（字面量 0x03F79668 唯一，装载点 0x03F7946C）+ 0xE830F（另一路：0x05ECA9C6 的 u16，非触摸）
                                  发送点：0x03F7947E（记录指针 0x061F7AD4，len 0x16）
```

`0x041F8A8A` 的返回值**就是** `touch_scan` 的返回值（`0x041F8E58 mov r7,r0` → `0x041F8E5A mov r0,r7`），
而任务体 `0x03F793C6` 只在 `touch_scan` 返回非 0 时发 `0xE8410`（`0x03F79466 cbz r0`）。
⇒ **构造器返回 0 = 任务体不发消息**，且设备侧握手（13 B 读 + `0x41BE292` ack）已在此前完成。

### 2.3 busy latch：G9 的 `clear_key_and_touch_busy_latch` 在 GX9 的原生等价（A 级）

`0x041B5BF4` 的收尾：

```
041b5c9c  ldr  r0,=key ; adds r0,#0x50     ; 记录指针
041b5ca0  bl   0x041B4EE4                  ; <== 发布
041b5ca4  cbz  r0, 0x041b5cae              ; r0==0 -> 回滚路径（memcpy 记录 ← 备份）
041b5ca6  strb r5,[r4]      ; r5=0 -> [0x05ECAC60]=0
041b5ca8  str  r5,[r4,#0x2c] ; <== 清 busy latch 0x05ECAC8C
```

* latch 地址：**`0x05ECAC60 + 0x2c = 0x05ECAC8C`**（读点 `0x041B5C0C`/`0x041B5C30`，唯一写点 `0x041B5CA8`）；
* **发布返回 1（成功）才清 latch**；返回 0 会走 `0x041B5CAE..0x041B5CF6` 的回滚（把 `key+0xA4` 备份拷回 `key+0x50`、恢复 0x0C 字节状态、必要时置 `[mgr]=1`）。
* ⇒ 我们的"假成功"必须返回 **1**（不是 0）。这就是 G9 那条"每次吞键都要清 latch"的 GX9 原生做法：**让固件自己清**，我们不写。
* 本模块另外在日志里读它（`kswl=`）作为"没有卡住的 pending 事件"的证据。

app 侧另有一个形态相似的"读-改-写一位"（**C 级，未定位语义**）：
`0x04251710`（由 `0x03F6D448` 的 type `0xE` 分支调用）对消息码 `0xE006` 做
`ldr r0,[0x0614CB44,#4]; lsls r2,r0,#0x1e; bpl ...; bic r0,r0,#2; str r0,[0x0614CB44,#4]`
（`0x04251750`/`0x04251754`），并把 `0x0F0F0002` 作为返回值。**这可能是 GX9 的 touch/key busy 位**，
但消息族 `0xE003/0xE006/0xE011` 的来源与语义都没有定位，本轮不用它。

### 2.4 app 侧消费端：**未定位（C）**——如实记录

* 队列 `0xC1` 的接收循环 = `0x03F6D59C`（`bl 0x0421AE16(0xC1, &msg, -1)` at `0x03F6D5B4`），
  20 字节消息 `{+0=8, +4=0xE, +8=code, +0xC=payload, +0x10=len}`；
* 该循环只比较 **`code == 0xE8003`**（`0x03F6D5C2 sub.w r1,r0,#0xe8000; subs r1,#3; beq`），
  命中后进 `0x03F6D448`（按 `[msg+4]` type 分派：`0xE → 0x04251710`，`0xE9 → 0x04253298` …）；
* **`0xE8001`（按键记录）与 `0xE8410`（触摸）在该循环里落到 trace 分支**（`0x03F6D5E0 bl 0x041F2DBA`），
  我们没能定位它们的消费函数（与 `reports/keyswallow-2026-12-08.md §8` 的"接收端分派未定位"一致）。
* 这一点**不阻塞方案**：我们拦的是生产侧（记录发布 / 事件构造），不依赖消费侧地址。

### 2.5 判据汇总

| 断言 | 判据 | 等级 |
|---|---|---|
| `0x041B4EE4` 是按键记录的唯一发布者 | 消息码 `0x000E8001` 的 4 字节字面量全镜像 **1 处**（`0x041B51E8`），唯一装载点 `0x041B4F02` 在函数体内；函数尾部 `0x041B4F16` 就是 `bl 0x0421ACF4`（msg_snd） | A |
| 它只有两条调用路径 | 精确 BL 扫描：`0x041B5CA0`（扫描）、`0x041B60E8`（命令键）；无函数指针字面量 | A |
| 入口 8 字节签名全镜像唯一 | `30 b5 85 b0 05 46 00 24` 命中 **1** 次（`0x041B4EE4`） | A |
| 没有跳进 `+2` 的 BL | 精确扫描 `0x041B4EE6`：0 个 | A |
| `0x041F8A8A` 是触摸事件唯一构造器 | 精确 BL 扫描调用者 = `0x041F8E54`（在 `touch_scan` 内）；8 字节签名 `2d e9 f7 4f 00 25 16 46` 唯一 | A |
| 构造器返回值 = `touch_scan` 返回值 | `0x041F8E54 bl` → `0x041F8E58 mov r7,r0` → `0x041F8E5A mov r0,r7`；任务体 `0x03F79466 cbz r0` 才发消息 | A |
| latch 只在成功分支清 | `0x041B5CA4 cbz r0,<rollback>` / `0x041B5CA8 str r5,[r4,#0x2c]` | A |
| app 侧消费点 | — | **C（未定位）** |

---

## 3. 方案

### 3.1 方案 P（完整贴上游，推荐路线；本轮只做设计）

目标：把 `key_after`/`touch_after` 连同"给 Nova 的输入投递"一起移植，做到与上游行为一致。

**P-1 触摸（优先，用户最痛）**

```
站点   0x03F79462  bl 0x041F8DB4   原字 0xFCA7F27F（7f f2 a7 fc）
      ↓ 改成 B.W → near tramp（loader 槽位剩余 28 B，0x03E9F0E4..0x03E9F0FF）
near tramp（≈24 B，tramp.S 风格，绝对跳转解决 58 MB 距离）
    push {r4,r5,r6,lr}
    mov  r4, r0            ; 触摸记录
    mov  r5, r1            ; 参数（GX9 传 1，见 touch-verify.md §2.4）
    ldr  r12, =0x041F8DB5  ; 原函数
    blx  r12
    mov  r1, r5
    mov  r2, r0            ; 原返回值
    mov  r0, r4
    ldr  r12, =ksw_touch_after   ; 载荷内 C 函数
    blx  r12
    pop  {r4,r5,r6,pc}
payload 侧 ksw_touch_after(rec, param, r)  ← 逐行对应 fw.c:302-313
    mine = armed && menu_visible
    if (fw_down || (!mine && !touch_hold)) { if (r) fw_down = (st==1||st==3); return r; }
    if (r) { if (mine) nav_push_touch(st, x + (x>>3), y); touch_hold = (st==1||st==3); }
    return 0;
```

要点（全部来自上游，不要改）：
* `fw_down` 保证"菜单打开前按下的手指，抬起事件仍给相机"，否则相机会永远认为手指没抬；
* `touch_hold` 保证"菜单关闭后仍在屏幕上的手指"不会把后续移动漏给相机；
* 坐标换算是 `x + (x>>3)`（640→720），不是 `*9/8`（无除法）；
* 关掉时写回原 4 字节（`p_touch_enable(0)` 的语义）。

**P-2 按键**

```
站点   0x041B5C12  bl 0x041B58A6   原字 0xFE48F7FF（ff f7 48 fe）
near tramp（同 P-1 风格）→ payload ksw_key_after(ks)
    raw = ks[0]                       ; 我们自己的边沿解码用它（等价上游 raw=ks[0]）
    ... 上游 key_after 的组合键/replay/inject/转盘逻辑 ...
    ks[0] = 0; ks[1] = 0              ; 上游语义（GX9 上这一步只对 mask 生效）
    + 新增：发布静音（§3.2 的 0x041B4EE4 patch）——否则相机仍收到记录
```

**P 的代价与前置条件**

| 项 | 说明 |
|---|---|
| near 槽位 | 只剩 28 B；`navanav.c:803 slot_is_our_stub()` 与 `wipe_stub()` 只认 swap stub + osd tramp，必须同步扩展（这属于改 `navanav.c`，需要新 patch hunk） |
| `p_code_patch` | 需要一个共享实现（§1.3-③） |
| 触摸 UI | `nav_push_touch` + `menu_touch` 的移植是另一个量级（`menu.c` 1420 行 + `ui.c`）；本轮 navv4 的 `navanav.c` 只有四键边沿解码，接不上触摸 |
| 风险 | 高（两条 tramp 都跑在固件的 GUI/按键任务里；tramp 里任何 fault 都会杀任务） |

⇒ 建议：**P-1（触摸）单独一轮做**，因为它只需要 near tramp + 一个短 C 函数；P-2 与"menu.c 输入状态机移植"合并做。

### 3.2 方案 M（本轮实现、已离线验证）：两个原地 4 字节 patch

**为什么可以不用 tramp**：我们的两个站点都在**函数入口**，且"静音"这个语义可以表达成"立刻返回一个值"：

| 站点 | 原字 | 原指令 | patch 字 | patch 指令 | 语义 |
|---|---|---|---|---|---|
| `0x041B4EE4` | `0xB085B530` | `push {r4,r5,lr}; sub sp,#0x14` | `0x47702001` | `movs r0,#1; bx lr` | "发布成功"→ 不发消息、**走成功分支顺带清 latch** |
| `0x041F8A8A` | `0x4FF7E92D` | `push.w {r0,r1,r2,r4-r11,lr}` | `0x47702000` | `movs r0,#0; bx lr` | "无新事件"→ `touch_scan` 返回 0、不发 `0xE8410` |

**判定条件（什么时候吞）**：`armed` 的窗口 = navanav 的 hold 生命周期，即
`install()` 里 funnel 校验/打补丁成功之后 → `hook_swap()` 的任一释放路径（预算 `FRAMES`/`HOLD` 用完、NAV 里 BACK、以及两条 fail-closed 返回）。
**不在这个窗口里 = 一个字节都没改**（`SWALLOW=0` 默认时连 `install()` 都不调用）。

**busy latch 清理**：按键侧靠"假成功=1"让固件自己清 `0x05ECAC8C`（§2.3，A 级）；
触摸侧没有 app 侧 latch（`touch_scan` 的状态机在固件任务里自己推进，不依赖消息被消费），
所以不需要额外清；日志里仍读 latch（`kswl=`）作为证据。

**释放/恢复**：`keyswallow_release()`
1. 读 `0x062191A8`（mask）与 `0x05ECAC8C`（latch）写日志；
2. **有界等待**（`KSW_RELEASE_STEPS=30 × dly_tsk(2)` = 60 ms）直到 `quiet`（mask==0 且记录 `+4/+8/+0xC` 三个码字为 0）——
   目的：避免"退出瞬间把手里还按着的键原样发布给相机一次"（上游靠 `wait_release` 解决同一问题）；
3. 逐个站点：**只有当前字仍等于我们的 patch 字**才写回原字（别人的字节不动），`dcache_clean(4)` + `icache_invalidate_all()`，读回校验，失败重试一次；
4. `g.bits = 0`，状态码写日志。

**失败关闭**：
* 安装前校验"入口字 + 后一个字 + 函数内身份字"（key 侧还校验 `0x041B4F16` 的 `bl 0x0421ACF4` 编码）；
* 任一不符 → 该站点**一个字节都不写**，返回 `KSW_WHY_*`（`0x41..0x46`），另一个站点可独立成功（部分安装也如实记录 `kswinst=`）；
* 写后读回失败 → 立刻写回原字再报错；
* 恢复时若读回失败 → 报 `KSW_WHY_KEY_BACK`/`KSW_WHY_TOUCH_BACK`，并在日志里留下非 0 的 `kswst=`。

**与上游的差异表（必须让评审看到）**

| 能力 | 上游 `key_after`/`touch_after` | 方案 M（本轮） |
|---|---|---|
| 相机看不到按键 | `ks[0]=ks[1]=0`（GX9 无效） | 发布者静音（有效） |
| 相机看不到触摸 | 返回 0 + 归属判定 | 构造器返回 0（无归属判定） |
| 触摸坐标给 Nova | `q_push(0x40000000\|…)` → `menu_touch` | **无**（本轮不做触摸 UI） |
| 手指在菜单打开前按下 | `fw_down` 透传抬起 | **无**（会连抬起一起吞 → 需真机验证 V3） |
| 菜单关闭后仍在屏上的手指 | `touch_hold` 继续隐藏 | **无**（需 V4） |
| 短按组合键重放 / inject / 转盘 | 有 | **无**（`navanav` 本来也没有这些功能） |
| 代码足迹 | 2 条 tramp + ~50 行 C | **2 个 4 字节 patch + 1.2 KB C**（`keyswallow.o` text 1228 B、bss 22 B） |

⇒ 方案 M 是**上游语义的"静音子集"**，不是新的输入系统：它不产生任何输入、不改 mask、不碰记录、不接管 UI。

### 3.3 选择建议

| 场景 | 选择 |
|---|---|
| 只想让"菜单里的方向键/点屏"不再动相机 | **方案 M**（已实现；`SWALLOW=1/2/3`） |
| 想让触摸也能操作 Nova 菜单 | 方案 P-1（touch tramp + `touch_after` + `menu_touch`） |
| 想与上游完全一致（组合键、重放、转盘、S9 透传） | 方案 P-1 + P-2 + `menu.c` 输入状态机移植 |

---

## 4. 代码与补丁

### 4.1 新增文件（项目内，LF）

| 文件 | 行数 | 内容 |
|---|---|---|
| `port/gx9/navv4/keyswallow.h` | ~200 | 两个站点的地址/原字/签名/身份字、状态码、API、以及**上游对照段**（逐条 `file:line`）与"什么不做" |
| `port/gx9/navv4/keyswallow.c` | ~200 | `keyswallow_install/release/installed/bits/status/quiet/mask/latch`；`site_ok()`/`poke_and_check()`/`ksw_quiet()` |
| `port/gx9/navv4/keyswallow-integration.patch` | 236 行 | 改 `navanav.c` + `build_navv4.sh`（见 4.2） |
| `port/gx9/navv4/test_keyswallow.py` | ~300 | 29 项离线测试（§5.3） |

### 4.2 接入 patch（`keyswallow-integration.patch`，已 `git apply --check` 通过）

| 位置 | 改动 |
|---|---|
| `navanav.c` include 段 | `+ #include "keyswallow.h"` |
| `hstate` | `+ u32 kswreq, kswinst, kswst;` |
| `cfg_t` | `+ u32 kswallow;` |
| `cfg_default()` | `+ cfg.kswallow = 0u;`（默认 0：不写一个字节） |
| `cfg_parse()` | `+ SWALLOW=0..3`（在 `OSDOFF` 分支之后） |
| `install()` | OSDOFF 安装块之后：`st.kswst = keyswallow_install(cfg.kswallow); st.kswinst = keyswallow_bits();` |
| 4 条释放路径（`hook_swap` 预算/HOLD、NAV 里 BACK、`rec_load` fail、`pix` fail） | `+ keyswallow_release();` **在 `osd_off_disarm(1)` 之前** |
| `log_emit()` | `+ kswreq= kswinst= kswst= kswq= kswm=0x… kswl=0x…` |
| `build_navv4.sh` | `+ clang $CF -fstack-usage -c keyswallow.c -o "$OUT/keyswallow.o"`；两次链接都加 `"$OUT/keyswallow.o"`（`osd_off.o` 之后） |

应用方式（仓库根目录）：

```
git apply -v port/gx9/navv4/keyswallow-integration.patch
```

> **必须同时注意**：`check_navv4.py` 会把 `navanav.c` 从 `navv3/navanav.c + v4-edits.patch` **逐字节重建**并比对。
> 应用本 patch 后 `navanav.c` 不再等于"base+patch"，所以要么把这 10 个 hunk 同步进 `v4-edits.patch`，
> 要么让 checker 以"base + v4-edits.patch + keyswallow-integration.patch"为期望。**这一步留给 lead 决定**（本轮未改 `v4-edits.patch`）。

### 4.3 卡片开关

```
SWALLOW=0   # 默认：不安装，navv4 行为逐字节不变
SWALLOW=1   # 只吞按键（记录发布静音）
SWALLOW=2   # 只吞触摸（事件构造静音）
SWALLOW=3   # 两者都吞（推荐的首飞配置）
```

与 `OSDOFF` 正交：`OSDOFF=1` 管"相机 OSD 平面（AF 网格/箭头）"，`SWALLOW` 管"相机输入"。

---

## 5. 离线验证结果

### 5.1 编译（payload 的 CF，`tools/env.sh` 的 clang 23.1.6）

```
cd port/gx9/navv4 && . ../../../tools/env.sh
clang $CF -fstack-usage -c keyswallow.c -o /d/tmp/ksw/keyswallow.o
```
结果：**0 warning、0 error**。`keyswallow.su`：`install` 40 B、`release` 40 B 栈帧。
`llvm-size`：text **1228 B**、bss 22 B。

### 5.2 沙箱整包构建 + 链接（不碰 `out/`、不跑 `build_navv4_local.sh`）

脚本：`out/keyswallow/verify_build.sh`（复制源码到 `<本地路径>/tmp/ksw/tree`，取 `make_patch.py` 打好的 `navanav.c`，用与 `build_navv4.sh` **相同**的 clang/ld.lld 命令行）：

```
== near stubs:  swap stub 48 B, visibility trampoline 28 B
== compile:     all objects built (no diagnostics)
== link:        link OK   (ld.lld --no-undefined --gc-sections)
   raw image: 211652 B, first 4 bytes = GXLD
   a13208: bl 0xa16a4c <keyswallow_install>
   a13210: bl 0xa16e08 <keyswallow_bits>
   a1323a: bl 0xa16c38 <keyswallow_release>     <- hook_swap 预算/HOLD
   a13288: bl 0xa16c38 <keyswallow_release>     <- NAV 里 BACK
   a13952: bl 0xa16c38 <keyswallow_release>     <- 两条 fail-closed 返回（LLVM 合并了相同前缀）
   a14fba/a14fd0/a14fe6: keyswallow_quiet/mask/latch（日志）
```
* 源码里是 **4** 处 `keyswallow_release()`，编译后 3 个 `bl`：两条 fail-closed 路径共享同一个调用块（tail-merge）。
* 镜像 211,652 B vs 已发布 `GX9LDR_NAVV4.BIN` 207,472 B → **+4,180 B**（keyswallow 自身 1.2 KB，其余是 `.text` 0x800 对齐后 `.data` 起点平移）。
* 载荷窗口（`0x00a13000..0x00b23000`，2.31 MiB 空洞）余量仍 >2 MB。

### 5.3 unicorn 测试：`python -B port/gx9/navv4/test_keyswallow.py` → **29 checks, 0 failure**

| 组 | 断言 |
|---|---|
| K1–K4 | `keyswallow.h` 里每个地址都在 `03_program.bin` 窗口内；数据常量不被误当地址；镜像大小 = 9,895,936 |
| K5–K6 | 站点实字节 = 头文件常量：`0x041B4EE4: 30 b5 85 b0`、`+4: 05 46 00 24`、`0x041B4F16: 65 f0 ed fe`；`0x041F8A8A: 2d e9 f7 4f`、`+4: 00 25 16 46`、`+8: 04 46 06 f0` |
| K7 | 两个 8 字节入口签名在全镜像**各命中 1 次** |
| K8–K9 | 精确 BL 扫描：publisher 调用者 = `{0x041B5CA0, 0x041B60E8}`；构造器 = `{0x041F8E54}` |
| K10 | 没有 BL 跳到 `站点+2`（patch 覆盖完整入口） |
| K11 | patch 字反汇编 = `movs r0,#1; bx lr` / `movs r0,#0; bx lr` |
| U1–U3 | 打上 patch 后：publisher 返回 **1**、**恰好执行 2 条指令**、**0 次内存写** |
| U4–U5 | 原字节下：publisher 会走到 `0x041EB75C`（消息缓冲分配，9 步）→ 身份确认，不是"本来就返回"的函数 |
| U6–U8 | 打上 patch 后：构造器返回 **0**、2 条指令、0 次内存写 |
| U9–U10 | 写回原字后 `0x4FF7E92D` 复原，首条指令回到 `push.w {…}` |

> 每个用例都用**新开的 unicorn 实例**：unicorn 有翻译块缓存，在同一实例里改写站点字节后会继续执行旧指令（本轮踩到过，已写进测试注释）。

### 5.4 patch 自检

```
git apply --check -v port/gx9/navv4/keyswallow-integration.patch
  Checking patch port/gx9/navv4/build_navv4.sh...
  Checking patch port/gx9/navv4/navanav.c...
```
通过（在另一位代理已改动 `nav_pages_v4.c`/`check_navv4.py` 的工作区上验证，说明 hunk 上下文与那些改动不冲突）。

### 5.5 没有做的验证（明确写出来）

* 没有真机飞行（本轮无硬件）；
* 没有在模拟器里启动整个 navv4 镜像（`kit/sim` 的整包启动需要 UI 任务/EGL 桩，超出本任务）；
* 没有验证 `0x03E80000` 段的**运行期可写性**：本轮靠 `osd_off.c`（同一段、`0x0407F9AA`、真机飞过的 OSDOFF）作为先例，并靠"写后读回"兜底 → 真机清单 V1 专门验这一条。

---

## 6. 必须真机验证的清单

> 前置：`SWALLOW=0` 先飞一次（应当与 navv4 **逐字节等价**：`kswreq=0 kswinst=0 kswst=0`），再飞 `SWALLOW=3`。
> 立即回退的统一办法：**把卡上的 CFG 改回 `SWALLOW=0`（或删掉这一行）**，重新插卡；因为 `SWALLOW=0` 时 `install()` 直接返回、一个字节都不写，而每次退出菜单都会 `release()` 恢复。

| # | 步骤 | 期望（通过判据） | 失败判据 → 立即回退 |
|---|---|---|---|
| **V1** | `SWALLOW=3` 起飞，进菜单，退出。看日志 `kswinst=3 kswst=0` | 两个站点都 patch 成功、读回一致；退出后 `kswq=1`（或 0 但 `kswm=0`）、`kswl=0` | `kswst=0x42/0x44` → 写不进（段不可写/被别的东西改了）；`0x41/0x43` → 站点字节不符（固件版本不对）。**回退**：`SWALLOW=0` |
| **V2** | 菜单里按 ↑↓←→ SET Fn2，各 3 次 | 菜单正常动；**相机无任何反应**（不开驱动模式菜单、不改自拍、不进对焦点选择、不出 AF 网格） | 相机仍反应 → 说明还有别的消费路径（见 V6/§2.4）；回退 `SWALLOW=0` 并抓 `kswl=`/`kswm=` |
| **V3** | 菜单里**按住**屏幕 2 s 再抬起，然后退出菜单，再点屏幕 | 菜单期间相机不改对焦区域；退出后第一次点屏**正常**（相机有反应） | 退出后相机"点不动" → `fw_down` 等价缺失（方案 M 没有它）：说明触摸抬起被吞。回退 `SWALLOW=0`，并把 V3 记为方案 P-1 的必做理由 |
| **V4** | 手指按在屏幕上时按 BACK 退出菜单，手指仍在屏上滑 | 菜单关掉后相机**不应**把这次滑动当成对焦区域拖动 | 相机跟着手指拖 → 需要方案 P-1 的 `touch_hold` |
| **V5** | 菜单里按住 ↓ 不放 3 s，再退出 | 相机不应进入任何"↓ 相关"模式 | 出现 → 退出瞬间的残留发布（`kswq=0` 会暴露）；回退 `SWALLOW=0`，并把 `KSW_RELEASE_STEPS` 加大（或先松开再退出） |
| **V6** | 菜单里 SET 进 EDIT，按住 SET 再连按 ↓ 5 次 | 相机无反应（`SET+DOWN` 是 §2.1-⑤ 的旁路集合，需阶梯A 窄窗 + `0x041E7E40()==1` 才触发） | 相机有反应 → 旁路命中；回退 `SWALLOW=0`，并把该组合记入方案 P-2 的必做理由 |
| **V7** | 菜单里按 DISP（`0x800`）、PLAY（`0x100`）、AE-LOCK（`0x400`） | 这三个**不在**本任务的"要吞"清单里，但方案 M 是"全静音"，所以它们也不会到相机 —— 确认这符合预期（不会出现"想用 DISP 安全启动/回放"的操作） | 若需要保留它们 → 方案 M 做不到，必须走方案 P-2（上游 `key_after` 只清 mask 里的指定键… 实际上游也是全清，所以这是设计选择） |
| **V8** | 退出菜单后，立刻连按 ↑↓ 各 3 次（相机快捷键） | **完全正常**（`SWALLOW=0` 的窗口内不写一个字节；退出时 `release()` 恢复原字） | 相机按键迟钝/丢失 → 恢复失败（看 `kswst=0x45/0x46`）；**立即**改 `SWALLOW=0` 并重新插卡 |
| **V9** | 开机时按住 DISP 1 s（安全启动路径） | 与 `SWALLOW=0` 时一致（我们的 patch 只在 `entry()` 之后安装，且只在菜单 hold 期间） | 安全启动失效 → 说明 install 太早；回退 `SWALLOW=0` 并把 install 挪到 `hook_swap` 第一次调用内 |
| **V10** | 连续开关菜单 10 次（每次 3 s 内） | `kswinst`/`kswst` 每次都干净；无崩溃、无黑屏；日志无 `0x45/0x46` | 任何一次异常 → 立刻 `SWALLOW=0`，拔电池（patch 只在 RAM，断电即复原） |

**风险与立即回退（汇总）**

| 风险 | 后果 | 回退 |
|---|---|---|
| 站点段不可写（`0x03E80000` 段实为 XIP） | `kswst=0x42/0x44`，**什么都没改** | 无（设计上就安全）；`SWALLOW=0` |
| 写进了一个错地址 | 钩子里 fault → GUI 任务死 → 黑屏 | 已有地址窗口/签名/读回三重守卫；**拔电池**（RAM patch 消失） |
| 退出瞬间把按住的键发布一次 | 相机动作一次 | `SWALLOW=0`；或先松开键再退出（V5 验证） |
| 触摸抬起被吞 | 相机"点不动" | `SWALLOW=2` 关掉触摸静音，只留按键（`SWALLOW=1`） |
| 相机快捷键被过度静音 | 菜单期间 DISP/PLAY 也不能用 | 这是方案 M 的设计边界（V7）；需要细粒度就上方案 P |

---

## 7. 边界与未定位

1. **app 侧按键/触摸消费点未定位（C）**。`0xE8001`/`0xE8410` 在 `0xC1` 队列的接收循环 `0x03F6D59C` 里落到 trace 分支；`0x03F6D448` 的 type 分派与 `0x04251710` 的 `0xE003/0xE006/0xE011` 消息族语义未定位。本方案不依赖它。
2. **`0x05ECAC8C` 的置位者未定位（C）**。模块 `0x041B4C00..0x041B6200` 内对 `+0x2c` 的写只有 `0x041B5CA8`（清）；置位者在别处（可能是别的任务/中断），对本方案无影响（我们依赖的是"清"）。
3. **`0x04251710` 的 `bic #2`（`0x0614CB48`）是否就是 GX9 的 touch/key busy 位**：形态相似，语义未证（C）。
4. **`0x03E80000` 段的运行期可写性**：靠 OSDOFF 先例 + 读回兜底；V1 专门验证。
5. 方案 P 的 near tramp **未实施**：槽位只剩 28 B，且 `navanav.c:803 slot_is_our_stub()` 的所有权判定需要同步扩展（本轮不改 `navanav.c` 的既有逻辑）。
6. 本轮没有把 `menu.c` 的输入状态机（tap/drag/swipe、K_MENU/Fn2/DISP、dial）移植进 navv4：那是"上游 UI 移植"，与本任务的"隔离"正交。

---

## 8. 复现

```bash
# 0) 静态索引（工作区，一次性）
cd <repo>/out/keyswallow
python iref.py                 # 精确 BL/字面量索引 -> iref.pkl（约 3 s）
python q.py 0x000E8001 0x000E8410 0x062191A8 0x041B4EE4 0x041F8A8A

# 1) 反汇编片段
python ctx.py 0x041B5CA0 0x14 0x14     # 发布 + latch 清除
python ctx.py 0x03F79462 0x18 0x20     # touch_scan 调用点 + 0xE8410 发送
python gx.py   0x041F8A8A 0x40         # 触摸事件构造器

# 2) 编译新文件（payload 的 CF）
cd <兄弟工作树>/port/gx9/navv4 && . ../../../tools/env.sh
clang $CF -fstack-usage -c keyswallow.c -o /d/tmp/ksw/keyswallow.o

# 3) 沙箱整包构建 + 链接（不碰 out/）
sh <repo>/out/keyswallow/verify_build.sh

# 4) 离线测试
cd <兄弟工作树> && python -B port/gx9/navv4/test_keyswallow.py --verbose

# 5) 接入 patch 自检
git apply --check -v port/gx9/navv4/keyswallow-integration.patch
```
