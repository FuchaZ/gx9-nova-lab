# 上游 navv19 可复用性评估（2026-12-11）

> **前提事实**：兄弟项目**没有新提交**。`origin/main` 仍是 `dcd6f37`（navv19），
> GitHub API 的 `commits` / `releases` / 分支列表都确认这一点（只有 1 个 open issue，
> 2026-12-09 之后无更新）。本次评估针对的是 navv19 里**我们还没细看**的实现。

---

## 0. 结论摘要

| 可复用项 | 价值 | 状态 | 直接可用？ |
|---|---|---|---|
| `mute_key2` 的工程框架（站点/thunk/收养/fail-closed/SMP 写） | **高** | 未真机验证 | ✅ 框架可用，**清除语义要改** |
| `pix_guard` + `front_looks_like_pixels`（花屏） | **高** | 离线+设计 | ✅ 可直接移植 |
| `idgate` 收养（免拔电池） | 中 | 未真机验证 | ✅ 需参数化 |
| 写日志单出口 + 周期 final | 中 | 未真机验证 | ✅ 可直接移植 |
| `cardgate`（`GX9SAFE.TXT`） | 低 | 简单 | ✅ 可移植 |
| 页 0 / 页 9 真读写 + 白名单 | 高 | 真机写验证过 1 行 | ⚠️ 工作量大，需评估 |

---

## 1. `mute_key2`：框架可用，但**清除位置是错的**

### 1.1 它做对了什么（值得直接搬）

上游 `port/gx9/navv19/mute_key2.h/.c/.S` 是一个**工程完成度很高**的选择性按键过滤：

| 机制 | 实现 |
|---|---|
| 站点 | `0x041B5C2C`，原字 `0xFA90F7FF`（`bl 0x041B5150`） |
| 唯一性 | 4 字节 BL 在镜像里出现 **4 次**，用上下文区分：`0x041B5C28 = 0x0050F101`、`0x041B5C30 = 0x25006AE0`、`0x041B5C34 = 0xE02ABB90`、callee `0x041B5150 = 0x5FF0E92D` |
| thunk | `0x03E9F0E4`（loader slot padding，8 B）：`00 4b 18 47`（`ldr r3,[pc,#0]; bx r3`）+ `<handler|1>` |
| 执行顺序 | **先调原 builder，再清 record**（"call first, filter second"）——因为 builder 会覆盖 |
| 三态 | `ORIG` → 正常安装；`OUR_PATCH` → 收养（`adopt=1`）；`OTHER` → 拒绝并记录 `mutest=` |
| fail-closed | 任何一项不匹配，**一个字节都不写** |
| 写后回读 | 每次写都回读，不匹配则恢复 |
| 释放 | 只在站点仍是**我们自己的** B.W 时恢复原字；不擦 thunk（防止别的核还在 I-cache 里执行） |
| 同步 | `IRQ_LOCK … DCCMVAC/ICIALLUIS/BPIALLIS … IRQ_RESTORE` |
| 参数化 | `MUTE_MASK` 来自 CFG，默认 `KEY_UP|KEY_DOWN|KEY_PREV|KEY_NEXT|KEY_SET|KEY_BACK` |

这套框架的**每一处都是我们 `keyswallow.c` 缺的**：站点唯一性检查、收养、回读、thunk 复用。

### 1.2 它做错了什么（不能照搬）

`gx9_mute2_clear()` 只清 **`record+0x00`**（`MUTE2_RECORD = 0x062191F8`）：

```c
w = p_peek32(MUTE2_RECORD);
p_poke32(MUTE2_RECORD, w & ~g.mask);
```

但 `should_publish 0x841B4F22` 检查的是 **`record+0x04` 起的 12 个字段**，
**不含 `+0x00`**：

```
+0x04 / +0x08 / +0x0C   （组 A：新按下 / 按住 / 释放）
+0x14 / +0x18 / +0x1C   （组 B）
+0x24 / +0x28 / +0x2C   （组 C）
+0x48 / +0x4C / +0x50   （组 D）
```

更糟的是，`+0x00` 是 `record_writer` 的**输入**（`ldr r4, [r0]` = 上一帧掩码，
`r7 = r1 & ~r4` = 新按下）。**清 `+0x00` 会让下一帧所有按住的键都变成"新按下"**，
反而更容易触发发布。

上游自己承认这一点（`navv7/README.md:19`）：

> **记录首字的位布局不是我们测的**。我们用假 state 调真实 builder 时它写出的是 0x80
> （依赖实机按键状态），所以"清哪一位吞哪个键"的语义只有**第三方实机报告**作依据；
> 我们只证明了"按 mask 清位、别位不动"。

而且 navv19 的卡配置是 `MUTEKEY=0`——**这块功能从未启用**。

### 1.3 正确的清除位置（我方静态分析）

`0x841B5150` 的 `r4` 在 `0x841B51B8` 被重置：

```asm
841b5154: add.w r4, r0, #0x30     ; r4 = record+0x30
...
841b51b8: ldr r0, [r4], #-0x30    ; r0=[record+0x30], r4 = record  ← 关键
...
841b5436: mov r0, r4              ; r0 = record（不是 record+0x30）
841b5438: bl 0x841B4F6C            ; record_writer(record, ...)
```

所以 5 个调用写的是：

| 调用点 | 目标 | 写入字段 |
|---|---|---|
| `0x841B5438` / `0x841B544A` | `record+0x00` | `+0x00/04/08/0C`（组 A） |
| `0x841B5458` | `record+0x20` | `+0x20/24/28/2C`（组 C） |
| `0x841B5468` | `record+0x10` | `+0x10/14/18/1C`（组 B） |
| `0x841B5478` | `record+0x44` | `+0x44/48/4C/50`（组 D） |

**正确做法**：清 `should_publish` 检查的 12 个字段中、属于要吞的那些组的
`+0x04/+0x08/+0x0C`（组 A）、`+0x14/+0x18/+0x1C`（组 B）、`+0x24/+0x28/+0x2C`（组 C），
**保留组 D**（命令键，可能含电源相关）。

### 1.4 复用建议

1. 搬 `mute_key2` 的**安装/收养/回读/释放/SMP 写**框架（这些是纯工程，无争议）。
2. 把 `gx9_mute2_clear` 改成清 **4 组 × 3 字段**（按 `MUTE_MASK` 逐位与），
   并跳过组 D（`rec == record+0x44` 时不清）。
3. 保留 `MUTE_MASK` 参数化，默认值按我方 §1.2 的掩码表（含 `K_LEFT/K_RIGHT/K_MENU/K_AFAE/K_DISP/K_PLAY`）。
4. **上机前必须离线证明**：用 unicorn 构造 `record`，跑 `record_writer` + 清位，
   断言 `should_publish` 在"只有菜单键"时返回 0、"含半按快门"时返回 1。

---

## 2. `pix_guard`：花屏的直接解法（高价值，可直接移植）

### 2.1 实现

```c
static u32 front_looks_like_pixels(u32 base, u32 stride)
{
    u32 extent = (SCR_H - 1) * stride + SCR_W * BYTES_PX;
    u32 step = (extent / SAMPLES) & ~3;
    u32 first = p_peek32(base);
    u32 alpha_ok = 0, zero = 0, ones = 0, uniform = 0;
    for (i = 0; i < SAMPLES; i++) {
        u32 v = p_peek32(base + i * step);
        u32 alpha = v & 0xFF;
        if (alpha == 0 || alpha == 0xFF) alpha_ok++;
        if (v == 0) zero++;
        if (v == 0xFFFFFFFF) ones++;
        if (v == first) uniform++;
    }
    if (zero == SAMPLES || ones == SAMPLES) return WHY_PIX;   /* 全 0 / 全 FF */
    if (alpha_ok * 100 < SAMPLES * ALPHA_PCT) return WHY_PIX; /* alpha 不合法 */
    if (uniform == SAMPLES) return WHY_PIX;                   /* 全同色 */
    return 0;
}

static u32 pix_guard(u32 base, u32 stride)
{
    for (;;) {
        why = front_looks_like_pixels(base, stride);
        if (!why) return 0;
        if (waited >= 15000) return why;      /* 15 s 超时 */
        dly_tsk(200); waited += 200;
    }
}
```

### 2.2 为什么它能治我们的花屏

我们的花屏根因：**关机不清 RAM → 载荷与 swap hook 残留 → 下次开机钩子先于显示初始化接管
→ 用旧的 front/back/stride 去 compose**。

`pix_guard` 在 **paint 之前**检查 front buffer 的内容：
- 显示未初始化时，front buffer 通常是全 0、全 FF 或全同色 → 判定"未就绪"
- 未就绪就等 200 ms 重试，最多 15 s
- 超时则 fail-closed（`unhook()` + 恢复 OSD + 拒绝），不会画出花屏

### 2.3 移植点

我们的 swap hook 在 `compose` 之前。移植时：
1. 把 `front_looks_like_pixels` 的判据照搬（`SAMPLES` / `ALPHA_PCT` 用上游常量）。
2. `pix_guard` 的重试放在**首次 swap**（`st.frames == 0`）或 `st.front` 变化时。
3. 超时路径必须走我们现有的 `unhook()` + OSD 恢复，不要新造退出路径。
4. 日志字段沿用上游命名（`pix_zero/pix_ones/pix_alpha/pix_uniform/pix_tries`），
   便于两边日志对照。

### 2.4 边界

- 上游的 `pix_guard` 是**安装时**检查，不是"每次开机"。我们的花屏是**开机时**，
  所以要把检查放在"首次 compose 前"，而不是只在 install 里。
- 如果显示初始化后画面是纯色（比如全黑场景），`uniform == SAMPLES` 会误判。
  上游用 `SAMPLES` 个采样点 + `ALPHA_PCT` 阈值降低误判，但仍需真机确认。

---

## 3. `idgate` 收养：免拔电池（中价值）

上游 navv19 的改法：

```c
idgate_check(want_swap, want_mute2, want_uirecv,
             swap_patch, mute2_patch, uirecv_patch);
/* 检查 4/5/6 各接受 {原值, 该飞行要写的 patch 字} */
```

三个 patch 字由模块自己算（`nav_swap_patch()` / `mute_key2_patch()` / `ui_recv_patch()`），
与安装器共用同一个编码器。

**我方对应**：`idgate.c` 现在只接受原值，所以 `PERSIST=1` 留下的钩子会让下次插卡被拒，
用户被迫拔电池。移植这套"接受原值或本飞行自己的字"即可。

**注意**：上游的 `install()` 三态收养（`site == patch` → 收养）我们也有（`cleaned=1`），
缺的只是 `idgate_check` 的参数化。

---

## 4. 写日志单出口 + 周期 final（中价值）

上游 navv19：

1. `p0_commit()` / `p9_commit()` 改成单出口包装：body 跑完（成功、拒绝、回滚、超时）
   **返回前恰好调用一次** `p?_evt_save()`。
2. 成功 toast `Wrote OK`；失败按原因分类提示。
3. `hook_swap()` 用独立帧计数 `LOG_PERIOD_FRAMES=200`，每 200 个被抑制的 exchange
   调 `log_emit(2)` 重写 `NOVAHOLD.LOG`（`when=final`），**不设置** `logged_final`。

**我方对应**：我们的 `NOVAHOLD.LOG` 只在按 Fn2 时写 `when=final`；菜单下关机就全丢。
移植"每次提交即落盘 + 周期 final"能解决 18:36 日志那种"只有 install 节"的情况。

---

## 5. `cardgate`：`GX9SAFE.TXT`（低价值，简单）

上游 navv17 起唯一的持久化门控：

```c
#define CARD_SAFE_PATH "a:\\GX9SAFE.TXT"
/* 1 = 文件存在（或存在但不可读）；0 = 不存在。只读，不写、不删、不改名。 */
u32 card_file_present(const char *path);
```

存在则"本次飞行不安装任何东西"。恢复 = 删文件。

**为什么值得移植**：这是唯一一个**不会被自己写坏**的门控（载荷从不写它），
比我们现有的 `SAFE=1`（如果依赖写文件）更安全。

---

## 6. 页 0 / 页 9 真读写 + 白名单（高价值，但工作量大）

上游 navv18 起：13/38 行白名单，2026-12-11 首次真机写验证（Color Space 4/4）。

**复用成本**：需要把 `page0_live.c` / `page9_live.c` / `whitelist.c` 整套搬过来，
还要适配我们的页模型。**建议单独评估**，不与 P0 混做。

---

## 7. 优先级建议

| 顺序 | 事项 | 理由 |
|---|---|---|
| 1 | **pix_guard 移植** | 花屏是 P0，实现现成，风险最低 |
| 2 | **mute_key2 框架 + 修正清除语义** | 吞键是 P0，框架现成，只需改清除位置 |
| 3 | `idgate` 收养 | 解决拔电池，改动小 |
| 4 | 写日志单出口 | 证据不丢 |
| 5 | `cardgate` | 简单，可顺手做 |
| 6 | 页 0/9 真读写 | 工作量大，单独排期 |

---

## 8. 未验证声明（必须保留）

- 上游 navv7/navv19 的 `MUTEKEY=2` **从未真机验证**（其 README 明说"本项目没有 navv7 的相机飞行记录"）。
- `pix_guard` 的判据在**安装时**验证过设计，但"开机首次 compose"场景未测。
- `idgate` 收养、写日志单出口、`cardgate` 都只有离线证据。
- 以上任何一项移植后，都需要按我方"离线全量 + 真机判据"的流程走一遍。
