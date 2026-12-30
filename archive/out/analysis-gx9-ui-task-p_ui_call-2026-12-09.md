# GX9 UI 任务与 `p_ui_call` 静态方案（2026-12-09）

> **2026-12-09 晚原型已落地**：`port/gx9/navv4/native_gx9.{c,h}` + `navanav.c` 的
> `UIHOOK=0/1`、`UITEST=0/1`。构建 **221,524 B / `1ef0177f36ebcfd4bc9e9206d165936c763f51540723aec75b16c830461a3573`**，
> 六套门禁 0 失败；卡包在 `out/card-ui-proto/`。**还没有真机日志**。
> 原型补了一个静态方案里没写的关键点：UI 任务平时阻塞在 `msg_recv(-1)`，装钩不会唤醒它，
> 必须用固件自己的空闲 tick 发一条消息（§3.2 的 `ui_wake`）。
>
> 目标：把上游 NOVA `native.c` 的 UI 任务队列搬到 GX9，作为 `natmenu`/`nm_set` 的前置（N1）。
> 方法：只读反汇编本仓库 `out/fw15/program.bin`（官方 1.5 明文）+ `.nova-src` 上游源码。
> 没有连相机、没有写入。

---

## 0. 一句话

GX9 的 UI 任务收消息点是 **`0x03F6D5B4` 的 `bl 0x8421AE16`**（`msg_recv(0xC1, sp, -1)`，20 字节缓冲）。
它与 GX80 `native.c` 的 `UI_SITE 0xa355c` **同构**：把这一条 BL 换成 `nv_ui_recv`，在两次
`msg_recv` 之间跑队列里的 job，就能得到 GX9 的 `p_ui_call`。

---

## 1. 上游蓝图（GX80 `native.c`）

```c
#define UI_SITE      0xa355cu
#define FW_MSG_RECV  0x2b903eu

static void ui_run_jobs(void) { /* 逐个 p_call(j->fn, a0..a3)，写 ret/done */ }

int nv_ui_recv(int mbx, void *buf, int tmo)
{
    ui_run_jobs();
    for (;;) {
        int slice = min(tmo, UI_POLL_MS);   // tmo<0 时也切成 30 ms
        int r = recv(mbx, buf, slice);
        ui_run_jobs();
        if (r != -2) return r;              // 0=消息，-1=错误
        if (slice == tmo) return -2;         // 固件自己的超时
    }
}

int ui_call(fn,a0..a3)   // IRQ-locked enqueue，返回 ticket
int ui_wait(ticket,...)  // 轮询 done/ret
```

`ui_hook_enable()` 只做一件事：校验 `0xa355c` 是 `bl 0x2b903e`，然后用 4 字节 BL 换成 `nv_ui_recv`。
`nm_set` 的 job 就是通过 `p_ui_call` 排进 UI 任务，job 里再写固件菜单全局量并调用
`l2_handler(pidx)`。

---

## 2. GX9 的对应点（逐字节）

### 2.1 收消息点

```
0x03F6D59C  sub  sp, #0x18
0x03F6D59E  movs r1, #0x14
0x03F6D5A0  mov  r0, sp
0x03F6D5A2  blx  #0x41B4CB8        ; memset(sp, 0, 0x14)
0x03F6D5A6  mov.w r4, #-1
0x03F6D5AA  bl   #0x3F6CED4        ; 任务 tick / 前置
0x03F6D5AE  movs r0, #0xC1         ; ★ 队列 id = 0xC1（GX80 是 0x9E）
0x03F6D5B0  mov  r2, r4            ; timeout = -1
0x03F6D5B2  mov  r1, sp            ; 20 B 消息缓冲
0x03F6D5B4  bl   #0x421AE16        ; ★ msg_recv(0xC1, sp, -1)
0x03F6D5B8  adds r1, r0, #2
0x03F6D5BA  beq  #0x3F6D638        ; -2 -> 合成空闲 tick
0x03F6D5BC  adds r0, r0, #1
0x03F6D5BE  beq  #0x3F6D638        ; -1 -> 合成空闲 tick
0x03F6D5C0  ldr  r0, [sp, #8]      ; 消息 id（20 B 缓冲的 +8）
...
0x03F6D638  movs r0, #0xC1
0x03F6D63A  str  r0, [sp]          ; 空闲 tick {0xC1, 0xE8, ...}
0x03F6D63C  movs r0, #0xE8
0x03F6D63E  str  r0, [sp, #4]
```

- `msg_recv` 地址：**`0x8421AE16`**（服务地址；linked `0x0421AE16`，Thumb 入口 `|1`）。
  本项目地址表 §6.8.4b 已把它定为 `tx_queue_receive` 语义：拷 20 字节，0=成功，-1=失败，-2=超时。
- **timeout 单位已确认是 ms**：`0x8421AE24` 把 `tmo/10+1` 再 `*10` 作为队列等待值；
  `UI_POLL_MS=30` 可以直接传 30。
- 队列 id **`0xC1`**（不是 GX80 的 `0x9E`）。
- 消息缓冲 **20 字节**，在 UI 任务栈上。
- 超时 **-1（永久）**；返回 -1/-2 时，循环自己在 `0x3F6D638` 合成 `{0xC1, 0xE8, ...}` 空闲 tick。
- 消息 id 在缓冲 `+8`；`0x3F6D5C0` 对 `0xE8003` 做减法分支（`sub #0xE8000; subs #3`）。
- UI 任务入口 **`0x03F6D59C`** 在任务表 `0x3F67AC4` 注册（表项形如 `{stack_ptr, entry}`；
  相邻栈指针 `0x06FA1BD8`/`0x06FAB858`，暗示栈约 0x9C80 B，**未最终确认**）。

### 2.2 与 GX80 的对照

| 项 | GX80 `native.c` | GX9 |
|---|---|---|
| 收消息点 | `0xa355c` `bl 0x2b903e` | **`0x03F6D5B4` `bl 0x0421AE16`** |
| 队列 id | `0x9E` | **`0xC1`** |
| 缓冲 | `sp`，20 B | `sp`，20 B（`memset 0x14`） |
| 超时 | 自定义 `nv_ui_recv` 切片 | 循环固定 `-1`，hook 里切片 |
| 返回约定 | 0=消息，-1/-2=空闲 | **相同**（`adds #2`/`adds #1`） |
| 消息 id 偏移 | `+?` | 缓冲 `+8` |

**结论**：形状完全同构，唯一的 GX9 差异是队列 id 0xC1 和地址。

---

## 3. GX9 `p_ui_call` 实施方案

### 3.1 安装

1. 校验 `0x03F6D5B4` 的 4 字节 = `ad f2 2f fc`（`bl 0x0421AE16`）；
2. 在 FF 尾部加 **第三个 relay** `0x84758020`（前两个：`0x84758000` builder/lookup，
   `0x84758010` LUT apply）：
   ```
   ldr.w r12, [pc, #4]
   bx    r12
   nop
   .word nv_ui_recv | 1
   ```
3. 用 BL 编码把 `0x03F6D5B4` 改成 `bl 0x04758020`（0x04 别名；site 到 relay 约 8.3 MB，
   在 ±16 MB 内）；写后回读、`dcache_clean`、`icache_invalidate_all`。

### 3.2 C 侧

把 `native.c` 的队列原样搬过来，只替换：

| 项 | GX80 | GX9 |
|---|---|---|
| `FW_MSG_RECV` | `0x2b903e` | **`0x8421AE16`** |
| `UI_SITE` | `0xa355c` | **`0x03F6D5B4`**（0x04 别名） |
| `p_ticks` | `0x325e8` | **`0x04079CE8`**（`gx9.h` `sys_ticks`；`plat_gx9.c` 注释 ms） |
| `irq_lock/restore` | `0x31ccc/...` | **`0x04326468 / 0x041B1C30`**（`gx9.h` 已声明，`code_patch.c` 已用） |
| `p_code_patch` | fw.c | payload 已有 `cp_patch`（`code_patch.c`，带 journal/cache）；relay 用 `p_poke32` |
| 唤醒 | `ui_wake` 发 `0xd2003` tick | **`ui_wake` 发 `{0xC1,0xE8,0xE8003,0,0}`**（`msg_snd 0x8421ACF4`） |

`nv_ui_recv(mbx, buf, tmo)`（**不切片**）：

```c
ui_run_jobs();
r = msg_recv(mbx, buf, tmo);   /* tmo = -1：保持固件原来的永久阻塞 */
ui_run_jobs();
return r;
```

> ⚠️ 静态方案最初照上游 `native.c` 把等待切成 30 ms。GX9 的 UI 循环超时是 **-1**，
> 切片的副作用是让循环每 30 ms 合成一次空闲 tick，持续改变 UI 任务节拍。原型改成
> “生产者 `ui_call` 后调 `ui_wake` 唤醒一次；没 job 时 UI 任务照原样阻塞”。这样 job
> 延迟由唤醒消息决定，且空闲时零额外 tick。

- `msg_recv` 用 `((int(*)(int,void*,int))(0x8421AE16|1))` 调用；
- 返回 0/-1/-2 原样交回 UI 循环；循环自己合成空闲 tick；
- job 队列 `ui_job {fn,a[4],seq,done,ret}`、`ui_call`/`ui_wait` 照 `native.c`；
- `ui_wait` 的“不要在自己栈上等”保护照搬（`ui_sp_hint`）。

### 3.2.1 原型实现（2026-12-09 晚，`native_gx9.c/h`）

**代码形状**：站点是调用点，不是函数入口，所以**不需要** replay prologue 的 trampoline：

```
0x03F6D5B4  ad f2 2f fc   bl 0x0421AE16      ; 原指令
0x03F6D5B4  ea f3 34 f5   bl 0x04758020      ; 原型的 BL（编码字 0xF534F3EA）
0x04758020  df f8 04 c0   ldr.w r12,[pc,#4]
0x04758024  60 47 00 bf   bx r12 ; nop
0x04758028  05 a7 a1 80   .word nv_ui_recv|1  ; 载荷服务地址
```

`bl` 把 LR 设成 `0x03F6D5B8`；relay 用 `bx r12` 进 `nv_ui_recv`，不改 LR；
`nv_ui_recv` 返回时直接回到原 `msg_recv` 的返回点。所以只有 4 字节站点 + 12 字节 relay。

**唤醒（原型新增，静态方案漏掉的一步）**：UI 任务平时阻塞在 `msg_recv(0xC1,sp,-1)`；
只改站点不会让它返回，排队的 job 要等下一条真实消息。但本载荷 `SWALLOW=3` 正好静音了
按键/触摸消息，所以可能永远没有“下一条”。原型在**装钩后**和**每次 `ui_call` 后**调用
`ui_wake()`：

```c
/* msg_snd(0x0421ACF4) 的 20 B 块布局：+0=arg2, +4=arg3, +8=arg5, +0xC=arg6, +0x10=arg4 */
send(0xC1, 0xC1, 0xE8, 0, 0xE8003, 0, 0, 10);
```

这正好生成 UI 循环在 `0x03F6D638` 自己合成的空闲 tick `{0xC1,0xE8,0xE8003,0,0}`。
UI 任务从原 `msg_recv` 返回、处理 tick、下一轮就进 `nv_ui_recv`；`nv_ui_recv` 在
`msg_recv` 前后各跑一次 `ui_run_jobs()`，job 就在唤醒消息到达后执行。`p_ui_call` 自动
做 `ui_call + ui_wake`；`ui_call` 本身只入队（可在 IRQ 上下文），调用者要在任务上下文补
`ui_wake()`。`ui_wake()` 用 10 ms 超时，队列满也不会阻塞生产者；返回值记在 `uiwk=`。

**配置/日志**（`navanav.c`）：

| CFG | 默认 | 含义 |
|---|---|---|
| `UIHOOK=0/1` | 0 | 装 UI 任务钩子；失败只记日志，不 REFUSE |
| `UITEST=0/1` | 0 | 装钩后排队一个 no-op job 并等 300 ms |

日志新增：`uihook= uist= uirecv= uijobs= uitest= uitk= uiself= uiq= uiwk=`。
`uihook=1` 且 `uist=0` 是装钩成功（`uihook=0` 时 `uist=0` 只是默认值）；`uirecv>0` 是 UI 任务
真的进了 `nv_ui_recv`；`uiself=1` 是 no-op job 真的在 UI 任务里跑（不是载荷自己的任务）。
`uist`/`uiwk` 的负码在日志里是无符号十进制。

**构建/静态核对**：

- 六套门禁 0 失败（393/406/38/423/167/124），novahold 三套回归通过；
- `ui_bl_encode` 被 clang 常量折叠成 `0xF534F3EA`，与独立 Python 编码一致；
- `ui_relay_write` 的 `movw/movt` 是 `0x04758020`；`ui_poke_code` 的站点是 `0x03F6D5B4`；
- `0x04758020` 在 `program.bin` 和 `0x83E80000` 运行期 dump 里都是全 FF；
- 产物 221,524 B `1ef0177f…`，卡包 `out/card-ui-proto/`。

### 3.3 GX9 `nm_set` 形状

```c
int gx9_nm_set(int row, u16 value)
{
    /* 1) 校验 row/value/可用性（GX9 行表或 nav_cs_*） */
    /* 2) save UI context（若找到 GX9 的菜单全局量；没有就先不存） */
    /* 3) p_ui_call(gx9_nm_job | 1, row, value, seq) */
    /* 4) ui_wait(seq, 1500, &ret) → 读回 → 返回 0/错误码 */
}
```

`gx9_nm_job(row, value)` 在 UI 任务里跑：
- 三个已知 setter 直接 `p_call`（`p_call(fn,a,b,c,d)` → r0=a, r1=b, r2=c, r3=d）：
  - Metering `0x04016008`：`strh r1,[lit]; strh.w r1,[lit,#0x70]; bx lr`；**value 放 r1**
    → `p_call(0x04016008|1, 0, value, 0, 0)`；
  - Focus `0x040265CC`：`strb r0,[lit,#0x1d0]; strb r0,[lit]; b 0x40261D6`；**value 放 r0**
    → `p_call(0x040265CC|1, value, 0, 0, 0)`；
  - Quality `0x04026C78`：`strb r0,[lit,#0x67]; strb r0,[lit,#-0x21]; b.w 0x41AFE5E`；**value 放 r0**
    → `p_call(0x04026C78|1, value, 0, 0, 0)`；
- 三个 setter 的寄存器约定已用官方明文逐条确认；它们不是中央 l2，但副作用会跟着走（Focus/Quality
  的公共尾 `0x40261D6` / `0x41AFE5E`）。
- 如果没有 GX9 中央 l2，就先只做这三个；其它行继续走“未定位/原生屏幕”；
- 读回用 `nav_cs_read`（设置块）或 setter 自己的 getter，未验证前不打开写。

---

## 4. 静态验证清单（下一步，不需要相机）

> **2026-12-09 晚已做**：站点字节、BL 编码、relay 地址、`msg_snd` 块布局、六套门禁、
> novahold 回归、`ui_wake` 的 tick 布局。未做：真机；`msg_snd` 在装钩任务上下文里的
> 实际返回（`uiwk=`）与 tick 的副作用。

1. **确认 UI 任务循环**：`0x03F6D59C` 已确认是任务入口（任务表 `0x3F67AC4`）；
   栈约 0x9C80 B（待最终确认）。`0x03F6D5B4` 在循环顶部，输出期间每轮都会走。
2. **确认 `msg_recv` 的 timeout 单位**：已确认输入是 **ms**（`tmo/10+1` 再 `*10`）；
   `UI_POLL_MS=30` 可用。`p_ticks`（`0x04079CE8`）单位仍建议复核（GX80 同位置是 ms）。
3. **确认 `0xC1` 队列**的其它发送者/消息 id（`0xE8003` 等），避免 hook 改变调度。
4. **确认 UI 任务栈余量**：`nv_ui_recv` + job 的 C 栈是否安全；GX80 的 `ui_wait` 栈保护。
5. ✅ **`irq_lock/restore` 地址**：`0x04326468/0x041B1C30` 已在 `gx9.h` 声明，`code_patch.c` 已用。
6. ✅ **三个 setter 的入参/返回**：Metering `0x04016008` 用 **r1**；Focus `0x040265CC` / Quality
   `0x04026C78` 用 **r0**；都已逐条反汇编确认。是否要求 UI 任务上下文仍需真机验证（N2 的 job 会在 UI 任务里跑）。
7. **第一次真机**只排队一个 no-op job（写日志/读一个只读地址），确认：
   - `nv_ui_recv` 被调用；
   - job 在 UI 任务里跑；
   - 不崩、不重入、消息不丢。
   再排队一个无害 setter，单字段读回。

---

## 5. 风险

- **唤醒 tick 的副作用**：`ui_wake()` 把固件自己的空闲 tick 投进 `0xC1`，UI 任务会像
  “收消息超时”一样处理它。真实消息走 `0x3F6D5E4 → dispatcher 0x3F6D448`；固件自己合成的
  tick 还多走 `0x3F6D5CA` 的一次 trace-log 调用（`0x841F2DBA`），唤醒消息跳过它——这是
  唯一的路径差异。唤醒只在**装钩时和每次 job 入队后各一次**，不是周期性。没有真机日志前
  不能排除它会刷新相机自己的 UI 后层。判据：菜单仍稳定、`intact` 正常；若唤醒后立刻异常，
  把 `UIHOOK` 设 0 完全关掉（`UITEST=0` 不够：装钩时仍会唤醒一次）。
- **UI 任务栈**：hook 在 UI 任务栈上多一层 C 调用；如果栈余量小，可能溢出。第一次只读 no-op，观察。
- **重入**：`nv_ui_recv` 只应在 UI 任务里跑；`ui_call` 的 producer 可能在别的任务/IRQ；
  队列 head/tail 必须 IRQ-locked。
- **超时切片**：固定 `-1` 切成 30 ms 会改变 UI 任务的空闲节拍；如果固件依赖长等待，
  先只切到 100 ms 或更保守，观察帧率/按键。
- **消息顺序**：hook 在 `msg_recv` 前后跑 job，不解析/不吞消息；job 只做 setter，不发消息。
- **回滚**：安装失败/异常时恢复 `0x03F6D5B4` 原 4 字节；relay 留在 FF 尾部无害。

---

## 6. 与 LUT 的关系

- UI 任务钩子和 LUT apply 钩子是两个独立站点：
  - LUT：`0x8403E990` 入口（已做只读 Flight 2A）；
  - UI：`0x03F6D5B4` 的 `bl msg_recv`（本文）。
- 两者都用“单点 + relay”的形状，互不冲突；relay 分别用 `0x84758010` / `0x84758020`。
- `p_ui_call` 也是未来 `nm_set`、原生菜单交接、任何“必须在 UI 任务跑”的 setter 的底座。

---

## 7. 关键地址/字节速查

| 项 | 值 |
|---|---|
| UI recv site | **`0x03F6D5B4`**，原字节 `ad f2 2f fc` |
| msg_recv | **`0x8421AE16`**（Thumb `|1`） |
| 队列 id | **`0xC1`** |
| 消息缓冲 | `sp`，**0x14 = 20 B** |
| 超时 | `-1`（循环固定）；hook 切片；输入单位 **ms** |
| 空闲 tick | `0x3F6D638`：`{0xC1, 0xE8, ...}` |
| UI 任务入口 | **`0x03F6D59C`**；任务表 `0x3F67AC4`（`{stack_ptr, entry}`） |
| UI 任务栈 | 约 0x9C80 B（`0x06FA1BD8..0x06FAB858`，待最终确认） |
| 第三个 relay | **`0x04758020`**（0x04 别名；site→relay ≈ 8.3 MB） |
| 新 BL 编码字 | **`0xF534F3EA`**（`0x03F6D5B4 → 0x04758020`；clang 常量折叠已核对） |
| 唤醒发送 | **`msg_snd 0x8421ACF4`**；块布局 `+0=arg2,+4=arg3,+8=arg5,+0xC=arg6,+0x10=arg4` |
| 唤醒 tick | **`{0xC1,0xE8,0xE8003,0,0}`**，与 `0x03F6D638` 合成的一致 |
| `p_ticks` | `0x04079CE8` |
| `irq_lock/restore` | `0x04326468 / 0x041B1C30`（待复核调用契约） |
| 已知 setter | Metering `0x04016008`(r1) / Focus `0x040265CC`(r0) / Quality `0x04026C78`(r0) |
| 上游参照 | `.nova-src/developer/src/native.c:36-133`（`UI_SITE`/`nv_ui_recv`/`ui_call`/`ui_wait`） |
