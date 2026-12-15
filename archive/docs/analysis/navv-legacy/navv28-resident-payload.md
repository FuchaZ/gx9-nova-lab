# navv28：静默载荷 RAM 常驻 + tick 无关的入口闸门（Wi-Fi 连接复位，2026-12-14）

> 状态：**已写卡（2026-12-14 21:08，卡上 `F:\GX9LDR.BIN`，回读 sha256 一致）；待上机。** 备份 `../_backups/_card_pre_navv28b_20261214/`。镜像（navv28b）**258,996 B /
> `3f280ed22cb7dbcc3374c34d6c20c74bdc03a838624d0c672d5f1b597d5049e2`**（FAST 与全量构建逐字节一致）。
> 静态 559/0；`test_navv4_gate.py` **31/0**（含 G6 软重启常驻唤回）；pages / navv5 / edit / store /
> order / quiet / fhook / novahold 全过。
>
> 上游文档：`docs/analysis/navv26-同boot-entry闸门-2026-12-14.md`（三趟实测现场）。

> **2026-12-15 更新**：O18 已定位到 payload 运行区 `0x00A13000` 在 Wi-Fi 后不可安全执行；
> 同代码在 `0x84758000` 尾部正常。后续路线见 [`o18-payload-region.md`](o18-payload-region.md)。

## 0. 一句话

**不再去“找 entry 中段哪一处卡 I/O 崩”，而是让静默载荷（QUIET）一旦加载就 RAM 常驻：**
同镜像 + 存活的 `.bss` + 卡上 CFG 未变 → 任何再次进入（媒体事件、tick 倒退、软关机重启）
都直接回到原厂路径，**不做任何卡 I/O、不 `init_mem`、不碰补丁**。判定**不再依赖 `sys_ticks`**。

## 1. 为什么换方向：navv27 结论里的三个洞

### 洞 1：闸门的“同一次上电”判据只有 tick 单调，而 tick 是普通 RAM 字

navv26/27 的 `bootgate_enter()`：

```
repeat  <=>  user[0]==MAGIC && (int)(now - user[2]) >= 0     // now = p_ticks()
```

它把“tick 没倒退”当作“还在同一次上电”。反汇编复核（`out/gx9_dec/03_program.bin`）：

| 地址 | 指令 | 含义 |
|---|---|---|
| `0x04079CE8` | `blx irq_lock; ldr r1,=0x05ED1BF4; ldr r4,[r1]; blx irq_unlock` | `sys_ticks` 只读这一个字 |
| `0x03F6FDF4` | `str r5,[r4]`（r5=0） | **tick 清零**；调用者 `0x03F67F4C` ← `0x03F600FC`（内核初始化链） |
| `0x0428EAAC` | `blx irq_lock; str r4,[r1]; …`（r1=0x05ED1BF4） | **tick 可直接写入**；调用者 `0x0428541A`（函数从 `[r4]` 取新值，`0x04285400`） |

也就是说 `0x05ED1BF4` 就是一个可被固件改写的全局字。**tick 倒退并不等于新上电。**
如果 Wi-Fi 握手期间它被归零/改写（或发生了软复位），闸门恰好 fail-open：
写 `when=boot-lo`，然后在**握手中间**跑一遍完整 entry —— 正是闸门要防的那件事。
这与三趟现场（navv26 加闸门仍崩；navv27 没有 `when=repeat`、只有 `when=boot-lo`）完全吻合。

### 洞 2：`when=boot-lo` 之后什么都没有，不等于“崩在 entry 中段”

QUIET 配置下，`when=boot-lo` 到 `when=boot-lut` 之间**唯一一个不留日志就 return 的出口**是
`payload_verify()` 失败：

```c
u32 avail = (status && ls && ls->bytes_read) ? ls->bytes_read : gx[1];
int vrc = payload_verify(gx, gx[1], avail);
if (vrc != PV_OK && !(vrc == PV_NO_TRAILER && avail == gx[1])) return 0;   // 静默
```

`avail` 是 loader **真的读到的字节数**（`ls->bytes_read`），它从未进过日志。loader 的
`fs_read` 在 Wi-Fi 写卡/SD 忙时短读（`avail < gx[1]`）→ `payload_seal_read` 返回
`PV_ERR_LENGTH` → `entry()` 静默 return 0：**卡上也只剩 22 B 的 `when=boot-lo`，而相机并不崩**。
所以“有 boot-lo 说明 loader 读卡成功 / 已排除 loader 1 MiB 读 / 崩点在 entry 中段”都不是定论。
（navv28 起：这条路径写一行 `when=badseal v=<vrc> av=<avail> sz=<gx[1]> t=<tries>`。）

### 洞 3：navv27 的 `when=repeat` 诊断本身在擦日志

repeat 分支每次命中都 `p_file_write(LOG_PATH, 21 B)`（truncate 写）。同一次开机里**每拍一张
照片**就是一个媒体写事件 → repeat → 上一趟的 entry 日志被替换成 21 B `when=repeat`。
它违反 navv26 自己的“repeat 绝不写卡”合同；navv28 删掉该写。

## 2. 新判据（tick 无关）

状态仍在 `loader_status.user[0..3]`（`0x03E9F110..`，`init_mem` 清不到；软关机不清）：

| 槽 | 含义 |
|---|---|
| `user[0]` | `BG_MAGIC`（`0x31304742`，"BG01"） |
| `user[1]` | 本会话 entry/repeat 次数（日志 `bprev=` 用） |
| `user[2]` | 最近一次判定时的 tick（仅旧规则 / 日志用） |
| `user[3]` | **`image_build_id()`**：GXLD size word ^ GX9S trailer CRC（`image_build_id()`，读取 `0x00A13000+4` 与 `0x00A13000+sz+0x10`，边界钳制） |

`bootgate_enter()`（navv28）：

```
user[0] == BG_MAGIC:
    若 user[3] == image_build_id():                      // 同一个镜像
        若 st.magic == NVNV && st.quiet == 1:            // 上一趟是静默载荷且 .bss 还活着
            若 cfg_probe_stamp() == cfg_stamp:           // 卡上 CFG 与这趟解析的逐字节相同
                → repeat（计数 +1，更新 user[2]，return 0；不写卡、不碰 .bss）
            // CFG 变了 → 落到完整 entry
        否则若 (int)(now - user[2]) >= 0:                // 旧的 navv26/27 规则，仅非 QUIET 流
            → repeat
    否则（换了镜像 / 新构建 / 电池拔出后 user[] 乱值）→ 完整 entry
```

- `cfg_stamp` 由 `cfg_load()` 在解析时写入（`cfg_hash()`：FNV-1a ^ (n·0x9E3779B1)）；
  `cfg_probe_stamp()` 在闸门里用同样的 `p_file_read(CFG_PATH→CFG_ALT)` 重读重算。
  0 = 卡上无可读 CFG（“一直没 CFG”与“读失败”都算不变 → 保守 repeat）。
- **为什么两种解释都覆盖**：无论 Wi-Fi 时是“tick 被改”还是“真的被弄重启了一次”——
  只要 RAM 还在、镜像没变、CFG 没改，entry 就不重跑；相机直接用常驻载荷继续
  （QUIET 的唤出走 `nav_keyhook_event → nav_reopen`，不依赖 entry 重跑：`nav_reopen` 会
  `rec_load` 取当前显示记录并设 `st.t0 = p_ticks()`；上一趟开着的 swap hook 由 `hook_swap`
  的新开机守卫让位）。
- **改 CFG 仍然生效**：卡上 `NOVAHOLD.CFG` 变了 → `cfg_stamp` 不等 → 完整 entry（G4 已测）。
  CFG-only 的 A/B 矩阵照旧可用。换 BIN 也必触发完整 entry（`user[3]` 不等，G5 已测）。
- **非 QUIET 流不变**：`st.quiet != 1` 时仍用原来的 tick 规则，菜单开机自动弹出等行为不动。

### 边界 / 要记住的事

- 同镜像 + 同 CFG 的**软关机重启不再重跑 entry**：QUIET 靠常驻 keyhook 长按唤出；这是 navv28
  有意的“RAM 常驻”语义。换卡上的 `NOVALUTS.BIN` / S5L / `NOVAUI.CFG` 不会在重启时自动重读
  （闸门只比较 `NOVAHOLD.CFG`）——要重读请同时改 CFG/换 BIN，或拔电池。
- 从 navv27 升到 navv28：旧 `user[3]` 存的是 tick，必不等于新 build id →  upgrade 后第一次
  媒体事件会跑一次完整 entry（正是期望）。
- 电池拔出（RAM 清）→ `user[0]`/`st.magic` 都不成立 → 完整 entry（冷启动行为不变）。

## 3. 实现与离线验证

| 位置 | 改动 |
|---|---|
| `port/gx9/navv4/navanav.c` | `image_build_id()`；`cfg_hash()/cfg_probe_stamp()/cfg_stamp`（`cfg_load()` 写入）；`bootgate_enter()/bootgate_commit()` 新判据；`payload_verify` 失败写 `when=badseal`；删除 `when=repeat` 写卡 |
| `port/gx9/navv4/check_navv4.py` | navv28 的 5 条新钉住（build id / cfg stamp / quiet 闸门 / tick 规则只留非 QUIET / badseal 不静默）；`NAV_LOG_STRINGS` 去 `when=repeat` 加 `when=badseal`；hunk 数仍 43/18/4/8/3 |
| `port/gx9/navv4/test_navv4_gate.py` | 新 unicorn 套件 **21/0**：G1 首次静默 entry 提交闸门；G2 **tick 倒退仍是 repeat 且不写卡**（navv27 的洞）；G3 正向 tick 同；G4 改了 CFG → 完整 entry；G5 换了 build id → 完整 entry |
| `build_navv4_local.sh` / `build_navv4.sh` | 串入 `test_navv4_gate.py` |

构建：`FAST=1` 与全量均 EXIT=0；静态 **556/0**；栈 `entry` 帧 160 B（≤256），新函数 8–24 B。

## 4. 下一趟上机判读

写卡：`GX9LDR.BIN` = 本镜像（258,984 B / `30f0a986…`）；CFG/语言包/LUT 不动。

| 结果 | 结论 |
|---|---|
| Wi-Fi 连接不再卡死/重启，浮窗与 LUT 仍可用 | **闸门 fail-open（tick）是本因** → O18 闭环；把本判据固化 |
| 仍复位，且日志是 `when=badseal …` | 是 loader 短读（`av < sz`）→ 方向转向 loader 的 1 MiB 读与 FS 并发（不是 entry） |
| 仍复位，且日志停在 `when=boot-lo`（无 badseal、无 repeat 写） | 说明 entry 在闸门之后仍被完整执行并有东西卡死；下一步只剩常驻 keyhook/keyfilter 与 Wi-Fi 栈本身（可 `PERSIST=0 KEYFILTER=0` 或 `HOOK=0` 只读飞行做零成本对照） |
| 重启后浮窗唤不出 | 常驻语义有缺口：查 `pkh_*`（keyhook 是否还在）/`when=*`；临时回退：CFG 改一行触发完整 entry 或拔电池 |

> 注意：**卡上 CFG 改一行**（例如 FUSE 默认为 1 本来就够）都算“CFG 变了”→ 下一次媒体事件
> 会跑完整 entry——所以 CFG-only 的矩阵实验照旧有效。

## 5. 与 O16（冷启动 → 热重启一次才能唤起）的关系，以及 navv28b

### 5.1 为什么这两个问题是一件事

两件事的根都是：**载荷唯一的入口是媒体 type 0/2 的写卡事件（`0x8407D030`），时机不可控**；
而旧设计把"每次上电"都当成"重新跑一遍 `entry()`"。

- "冷启动 → 热重启一次 → 菜单才能唤起"这条老流程，在旧闸门（navv26/27）下其实等于**骗一次
  第二次 entry**：热重启（软关机→开机）让 `sys_ticks` 归零，闸门把 `now < user[2]` 当成"新上电"，
  于是完整地又跑了一次 `entry()`。
- navv28 把静默载荷变成 **RAM 常驻**：软关机后热重启，同镜像 + 活着的 `.bss` + 同 CFG → **repeat**，
  `entry()` 不再重跑。所以旧流程里"靠热重启重跑 entry"的那条路**没有了**——
  必须让常驻状态本身能唤起，否则连"冷启动→热重启"这条 ritual 都会失效。

### 5.2 navv28b：常驻状态下唤回的三处修订

1. **`nav_reopen()` 先刷新 tick 派生状态，再 `install()`**（`navanav.c`）。
   软重启后（没有 entry 重跑）`st.t0` / `st.open_t` 仍是上一趟上电的 tick。`hook_swap` 的
   later-boot guard（`st.t0 && (int)(p_ticks() - st.t0) < 0`）与 3 s 看门狗
   （`p_ticks() - st.open_t >= 3000`）在 `install()` 打完漏斗的那一刻就会读到它们；
   旧代码在 `install()` **之后**才写 `st.t0` / `st.open_t`，中间只要有一次交换进来，
   就会 `leftover_recover(); unhook();` → **这次唤回被静默取消（看起来就是"唤不起"）**。
   现在 `st.t0 = st.open_t = tnow;`（以及 `frames/composed/repaint/away/dead`）都在 `install()`
   之前；`install()` 失败时把 `st.open_t` 清 0（不装看门狗）。
2. **`nav_keyhook_event()` 的按住计时在 tick 回退时重定基准**：关机时正按着键的 `st.kh_t` 来自
   上一趟上电；`p_ticks()` 归零后无符号差是巨大值，会在第一个采样就"到达阈值"。
   现在 `held = tnow - st.kh_t; if ((int)held < 0) { st.kh_t = tnow; held = 0u; }`。
3. **冷启动唤回的重试窗口 10 次 / 2.5 s → 100 次 / 10 s**（`navv9` 的 `summon_pending` 重试）：
   首次冷启动的按住可能早于显示记录可读；记录晚于 2.5 s 出来的那次按住原本会被丢掉。
   同时 tick 回退（新上电）时清掉上一趟的 pending。

### 5.3 O16 的两种可能，以及 navv28b 能/不能覆盖哪种

| O16 的机制 | navv28b 是否解决 | 判据 |
|---|---|---|
| **A. 冷启动 entry 之后 tick 曾经回退 / 残留 tick 状态**：唤回时 `install()` 后 guard/看门狗命中 → 静默 unhook → "唤不起" | **是**（第 1、2 条直接把旧 epoch 的 tick 清掉） | 冷启动后长按能唤起 |
| **B. 冷启动后根本没有媒体写卡事件 → `entry()` 从未运行**（12-11 实测：插卡/普通开机不产生 type 0/2，拍照写卡才产生） | **否**——payload 没在 RAM 里，任何载荷侧改动都无从谈起 | 冷启动长按无反应且卡上日志停在上一趟（无 `when=boot*`） |

也就是说：如果 O16 是 A，navv28b 就是一起修掉；如果是 B，那"冷启动→热重启"之所以成功，
恰恰是**热重启过程中的写卡事件触发了 entry**（关机写卡/开机挂载），载荷侧能做的只是
"常驻 + 不打断"（navv28 之后它就一直在了），而不是让冷启动首屏直接出菜单。

### 5.4 下一趟上机流程（一趟同时回答 O16 / O18 / 闸门）

1. 写卡 navv28b（`GX9LDR.BIN` = 本镜像；CFG 保持现用 `QUIET=1 PERSIST=1 FLOAT=1 ...`）。
2. **冷启动**（拔电池 ≥10 s 或换卡后首次上电）→ 等相机进取景 → 长按 AF/AE 一次
   → 看浮窗是否出现（O16 判据）。
3. **不拔电热重启一次**（不拍照）→ 长按 AF/AE → 此时 entry 不会重跑（闸门 repeat），
   浮窗应仍能出现（常驻唤回判据，navv28b 的 G6 离线验证的就是这条）。
4. 拍一张照（媒体写卡事件 → loader → entry → 闸门 repeat；不写日志）。
5. 手机点 Wi-Fi 连接 → 看是否复位（O18 判据）。
6. 取卡读日志：`bprev=`（上一趟 entry 次数，2+ = 有 repeat）、`btries=`、`stale=`、
   `reopen/reopenf/rwd`、`when=*`。
   - 冷启动长按无反应且 `bprev=0` → 支持机制 B（entry 未跑）。
   - 冷启动长按无反应但 `bprev≥1` → 看第 3 步：热重启后能唤起 = 常驻路径 OK，问题在冷启动当下。

## 6. 2026-12-14 晚第二趟：`when=badseal v=1` —— 冷启动首读丢 trailer（navv29）

- **现场**：`out/hwlogs/20261214-navv28b-badseal/`。`NOVAHOLD.LOG` 只有 50 B：
  `NOVA-GX9 when=badseal v=1 av=258996 sz=258956 t=1`。
- **判读**：卡上 `GX9LDR.BIN`（`3f280ed2…`）文件完好（trailer 40 B 为 `GX9S`）；
  `av=258996 = sz 258956 + 40`（loader 读到了全长、size word 对），但内存 `base+sz` 处 4 字节不是
  `GX9S` → `payload_verify` 返回 `PV_NO_TRAILER` → entry 写 badseal 后 `return 0` → 没装 keyhook →
  唤不起。**旧的 O16（首次冷启动唤不起、热重启后才行）= 这条静默 return 0**（`when=badseal` 是 navv28
  才加的，以前看不到）。
- **navv29 修复**：`vrc == PV_NO_TRAILER && avail == gx[1] + 40` 时用
  `p_file_read("a:\GX9LDR.BIN", (void *)gx, 0x00100000u)` 重读一次镜像，再 `payload_verify()`；
  CRC 仍要过整张镜像，只救“文件确实完好”的情况；仍失败才写 `when=badseal` 并 `return 0`。
  `test_navv4_gate.py` 加 **G7**（抹掉内存 trailer → 无卡文件 control 写 `badseal v=1`；有卡文件 →
  重读救回、走完整 quiet entry）→ 37/0；静态 562/0；镜像 **259,008 B / `9bac30be…`**。
- **O18 旁证**：本轮 payload 根本没运行（没有任何钩子），Wi-Fi 连接后仍重启 → **O18 与 entry 主体 /
  常驻钩子无关**；剩下 loader 的 `fs_read` 1 MiB / 固件本身 / 相机 Wi-Fi 栈。下一步：脱载荷对照
  （`GX9LDR.BIN` 改名 + 拔电池 ≥10 s → 冷启动 → 连 Wi-Fi）。
