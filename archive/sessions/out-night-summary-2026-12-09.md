# 夜间静态工作总览（2026-12-09 02:15）

> 用户目标：串键/触摸隔离、补齐缺失页面、值写进相机，尽量离线推进；真机部分等用户醒。

## 一、代码状态（gx9-nova-menu）

本地 `main` 两个 commit（均**未 push**，作者仓库无写权限）：

| commit | 内容 |
|---|---|
| `cbb8dc5` | 补 4 个链接脚本、可移植 `tools/env.sh`、`fontlib` 字体路径、`BUILD-LOCAL.md` |
| `d018718` | navv5 六页 + SWALLOW 输入隔离（默认关）+ camset 骨架 + 全部测试/门禁改动 |

产物：`out/GX9LDR_NAVV4.BIN` **211,692 B / sha256 `e4cef720…`**
（作者记录的 `ee57f176` 是集成前的 navv4 基线；当前是 12 页 + SWALLOW 的集成版。）

离线门禁全绿：check 392 / edit 406 / store 38 / pages 482 / navv5 161 / novahold 124，全部 0 失败。

## 二、三个目标的状态

### B · 补齐缺失页面 —— ✅ 离线完成

- 页面模型 6 → **12 页 / 61 行 / 473 值**；
- 新增 Looks / Tone tuner / Colour mixer / Hue per colour / Tools / About；
- 每个标题/行标签**逐字节**来自 `repo/developer/src/pages.c`；中文 31 条纯追加；
- 语言包 52,660 B，字形 0 不匹配；`test_navv5_pages` 161 项全过；
- 未移植：上游 `curve_panel` / `mixer_panel`（模型无 side 字段、`ui.c:149` 硬写 0），已列后续项。

### A · 串键/触摸隔离 —— ✅ 最小方案离线完成；完整移植有 2 个阻塞

- 关键发现：上游 `fw.c` 本来就有 `key_after` / `touch_after` / `install_key_hook` / `p_touch_enable`，
  navv4 漏移植；串键根因是“只移植了读 mask 的四键解码”；
- 本轮实现**方案 M**（最小、可证伪）：两处原地 4 字节 patch
  - 按键发布者 `0x041B4EE4 → movs r0,#1; bx lr`（假成功，固件自己清 busy latch `0x05ECAC8C`）
  - 触摸构造器 `0x041F8A8A → movs r0,#0; bx lr`（“无新事件”）
  - CFG `SWALLOW=0..3`，默认 0 = 一个字节都不写；
- 离线：`test_keyswallow` 29/0；沙箱整包链接成功；
- **真机（2026-12-09，`SWALLOW=3`）**：按键发布者 patch **成功**（`kswinst=1`），矩阵键串键消失；
  触摸构造器 `0x041F8A8A` **签名不匹配**（`kswst=0x43` = `KSW_WHY_TOUCH_SIG`），触摸仍生效，
  点屏仍会唤起对焦区域框。`kswq=1`、`kswl=0`，按键静音干净恢复。
  日志：`out/hwlogs/20261209/NAVV5-12pages-SW3.NOVAHOLD.LOG`。
  > ⚠️ 已被 2026-12-09 晚的 `kswst=0` 结果取代：触摸构造器 patch 现已应用；点屏 AF 框行为仍待复验。
- 完整贴上游的 P-1（touch tramp）已验证 tramp 16 B / B.W 可达 / unicorn 9/9 / 槽位所有权 9/9，
  **阻塞**：`p_code_patch` 在 navv4 是空实现；`menu_touch` 未移植（坐标投递无消费者）。
- **触摸未隔离的两个可能**：(a) 本机 `0x041F8A8A` 处字节与分析镜像 `GX9U` 不同（固件版本差异），
  需真机 dump 后修正签名；(b) 对焦区域框不走 `msg 0xE8410`，而是触摸坐标被 AF 任务直接消费，
  只 patch 构造器也挡不住——两种都要先拿真机字节/调用链证据。

### C · 值写进相机 —— 🚧 地址与结构已定案，仍差“行 → setter”表

- **GX9 用户设置块基址 = `0x03EAF000`**（`eep_ow_a + 0x0F000`），733 条基址+偏移引用、487 个偏移；
- 块长 **`0x664`**（初始化器 `movw #0x664` + EEPROM 实测 + `memcpy(0x0612A410, 0x3EAF000, 0x664)` 三重验证）；
- 默认值初始化器 `0x0401DB86` 的 7 个立即数在 `GX9U` 里 **7/7 逐字节吻合**；
- GX9 **没有** GX80 式集中 `l2 handler` / `G_BLOCK` / `page_table`；`0x0402xxxx` 是一组 setter
  （326 个 `bl` 调用点、20+ 目标），入参 `r0=新值`、同值去重；
- 运行期有**三份**设置态：`0x3EAF000`（持久）、`0x0612A410`（工作副本）、`0x0613Bxxx`（散落热变量）；
- `nav_camset.c/h` 骨架已入库（全部字段 `verified=0`，`nav_cs_write()` 现在不会写任何地址）；
- **仍缺**：`navv4 行 → setter 地址` 表（从 326 个调用点逐个对字段偏移反推），必须真机单字段 diff 定案。

## 三、醒来后的真机清单

1. **B 页面 ✅ 已完成（2026-12-09）**：卡根换 `out/GX9LDR_NAVV4.BIN` + `port/gx9/navv4/out/NOVALANG.BIN`，
   插卡 → ←/→ 翻到 Looks / Tone / Colour / Hue / Tools / About，**12 页全部可翻、中文无 `?`**。
   日志证据：`pages=12 pagesw=19 page=9 ui=Hue per colour rows=8 edits=7 keys=50`，
   `verdict=HOOKED-THEN-RELEASED why=0`，归档 `out/hwlogs/20261209/NAVV5-12pages-SW0.NOVAHOLD.LOG`。
   串键/串触摸确实依旧（与 `SWALLOW=0` 预期一致）。
2. **A 吞键/触摸**：CFG 先 `SWALLOW=0` 跑一遍（✅ 已跑，行为与 navv4 一致），再 `SWALLOW=3`：
   - 按 ↓/↑/SET/Fn2：相机不再改驱动模式/自拍；
   - 点屏：不再改对焦区域；
   - 退出后相机按键功能恢复（release 有 60 ms 安静等待）；若异常立即 `Fn2` 或断电（RAM 载荷可逆）。
   - 卡包已备好：`out/card-nova-v5-s3/`，卡上 `NOVAHOLD.CFG` 已换成 `SWALLOW=3`。
3. **C 字段**：service 模式导出 `GX9U` → 只改一个设置（如 Aspect Ratio）→ 再导出 → diff；
   同时读 `0x3EAF000+off` / `0x0612A410+off` / `0x0613Bxxx`，确定 `get_addr` 该指哪份。

## 四、风险

- 方案 M 写的是 program 段的运行期副本（与 OSDOFF 同类），**运行期可写性未真机验证**；失败关闭 + 写后回读；
- `SWALLOW` 默认 0，未开启时 navv4 行为逐字节不变（有测试基线）；
- C 的任何字段偏移都**未 verified**，禁止在真机 diff 前打开写路径。

## 五、后续更新（02:50 之后）

- 本地新增 commit **`3dc3969`**（camset 候选表：Metering `0x04016008`、Focus `0x040265CC`、Quality `0x04026C78`，全部 `verified=0`）。
- `camset-static` 第五轮修正了窗口污染（190 → 30 条 / 25 setter）：12 行里 **3 行可执行、3 猜测、5 未定位**；
  入参寄存器不统一（Metering 在 r1，其余 r0）、case 体无 `push` 不能直接 `bl`、值需 `value → raw` 转换。
- 第六轮已派发：从 `0x41AFE5E` 反查 case 体群入口 + `[rX,rY]` 计算偏移扫描补齐 5 行。
- P-1 预检：`p1-touch/touch_own.c` 编译通过（416 B）；槽位所有权 patch 对当前 `navanav.c` 可干净应用（偏移 9 行）；
  `test_touch_tramp_unicorn.py` 与 `test_slot_ownership.py` 均 `RESULT: PASS`。
- `keys-static` 第三轮（`p_code_patch`）已回信：上游 `fw.c:63-72` 的移植完成，**33 项 host 断言 PASS**、
  ARM 零警告、无未定义符号；入口因与 `plat_gx9.c` 的空桩冲突而改名 **`cp_patch`**，已编译/链接进构建
  （未被调用，`--gc-sections` 丢弃，BIN 哈希不变）。
- `camset-static` 第六轮已回信并**更正**第五轮：case 体没有 `push` 是复用调用者栈帧，`b` 链以 `bx lr` 收尾，
  所以 Focus/Quality 的 setter **可以 `p_call`**；三行全部中高置信。Bracketing 需原生界面；
  4 行仅猜测、4 行未定位，唯一剩余静态缺口是**工作副本 `0x0612A410` 未扫描**。
- 本地新增 commit **`f19ea05`**（`code_patch.c/h` + `cp_patch` 接入 + camset 第六轮表）。
- 构建 `f19ea05` 全绿：check 392 / edit 406 / store 38 / pages 482 / navv5 161 / novahold 124，
  产物仍 **211,692 B / `e4cef720…`**（未调用 `cp_patch`，行为零变化）。
- **P-1 仍差**：tramp + `touch_after` + 槽位所有权 patch 的 `install()` 接入，以及真机对
  `0x03F79462` 所在页的**运行期可写性**验证；`cp_patch` 已就绪，但不能宣称“已安装”。

---

## 六、LUT 图像应用：已停止 → 2026-12-09 晚重新打开（历史结论）

> **2026-12-09 晚更新**：LUT 已重新打开，AVIO apply 路径已定位；见 `PROGRESS.md` §2/§5。
> 下面的"已停止"保留为当晚的历史结论。

**目标**：把卡上（`.cube` → 9³）的 3D LUT 实时应用到取景画面。

**结果（历史）**：界面完成并通过真机（11 页菜单、LUT 页可选可存），**图像应用未成功，已停手**。
失败原因尚未完全隔离；以下是五次真机飞行的记录。

| # | 做法 | 真机证据 |
|---|---|---|
| 1 | hook IP builder `0x841BAFC0` | `lutcalls=0`（12 s、37 s 两次），菜单期间从不触发 |
| 2a | 从 swap hook 每帧直写 kind=1 槽 `0x0739D888` | **菜单没起来**（未走到 `log_final`）；写槽可能致命 |
| 2b | 改为只读探针（前 8 槽）| `lutrb=0xFF57ECE1`、`lutfind=0xFFFFFFFF`；地址可读，前 8 槽无合法 mode（kind=1 共 164 槽）|
| 3a | hook 取 image 函数 `0x8405056C` + C 统计 | **相机读卡后自己关机** |
| 3b | 同上改纯汇编计数（不调 C；仍有 16 B `push/pop` + 一个静态计数）| **读卡过程中死机** |

**根因（未完全隔离）**：GX9 的 `0x8405056C` 不是"IP 每帧入口"，而是被多任务（很可能含中断）
共用的取缓冲函数；替换**函数入口**会影响全部 25 处调用者，这是 3a/3b 死机的主要嫌疑。但 3b
仍有 16 B 栈使用、一个静态计数写，并经过 `0x84758000` 的 12 字节 relay，这些都还没排除。
GX80 的对应做法是 hook **单一调用点** `0xe6842`（`bl 0xf7024`），不是函数入口；GX9 的
register image / LUT section 布局与 GX80 同构（`out/analysis-lut-section.md` 逐字段验证），
差异在触发路径，不在架构。

**保留物**：LUT 页（`Off` + 15 个名字，存 `LUT_IDX`）、`NOVALUTS.BIN`（33,188 B，15 条 9³ 表）、
`tools/cube2novaluts.py` 离线转换脚本。

**替代**：PC 端用原始 33³ `.cube` 离线套 LUT（精度比 9³ 更高，无风险）。
