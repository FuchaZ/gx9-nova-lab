# NOVA 菜单移植：当前可静态掌握的接口与阻塞点（2026-12-12）

> **任务**：把能帮上后续 NOVA 菜单移植的静态信息尽量掌握。
>
> **范围**：只读兄弟仓库 `gx9-nova-menu`（`navv4`）+ 本仓库固件明文。**未改代码、未构建、未写卡。**
> 证据等级：**A** = 源码/字节可复核 · **B** = 多条 A 推得 · **C** = 推断 · **未证** = 明确没验证。

---

## 0. 一句话

**菜单的"显示/交互/持久化"三层都已成型且可扩展；真正卡住移植的只有一处：
"把菜单里的值写回相机"（`nav_camset`）仍是一个 `verified=0` 的骨架——
12 个相机行里只有 3 个找到了可调用 setter，且全部拒绝写入。**

---

## 1. 菜单架构的分层（A：源码）

| 层 | 文件 | 状态 | 说明 |
|---|---|---|---|
| 页面数据 | `nav_pages_v4.c/.h` | ✅ 稳定 | **纯数据**，`NAV_MAX_PAGES 11`、`NAV_LUT_PAGE 10`；不碰固件 |
| 绘制/交互 | `navanav.c`（2536 行） | ✅ 真机可用 | 换帧漏斗 hook、band 级 compose、按键解码 |
| 持久化 | `nav_store_v4.c` | ✅ | `a:\NOVAUI.CFG`，带 ADOPT/COMMIT 语义，写后回读 |
| 相机设置读写 | `nav_camset.c/.h` | ⚠️ **骨架** | 3 个 setter，`verified` 全为 0 |
| 崩溃保险 | `fuse.c/.h` | ✅ | `A:\GX9BOOT.RUN` 64 B，boot/fail/stage + CRC32 |
| LUT | `nav_lut*.c` | ✅ | 已在真机验证（预览 + JPEG） |
| 按键 | `keyfilter.c` / `keyhook.c` | ✅ | N12 常驻钩子 |
| OSD 屏蔽 | `osd_off.c` | ✅ | `OSDOFF=1` |

**这条分层很重要**：除 `nav_camset` 外，其余各层都有清晰的接口与判据，
新增页面/新行只要改 `nav_pages_v4.c`（数据）+ 可能的 `nav_camset.c`（写通道）。

---

## 2. 页面模型：新增页面的准确做法（A）

`nav_pages_v4.h` 的契约（8 个固定调用 + 3 个附加）：

```c
int          nav_page_count(void);
const char  *nav_page_title(int page);
int          nav_page_rows(int page);
const char  *nav_page_row_label(int page, int row);
int          nav_page_row_choices(int page, int row);
const char  *nav_page_row_value(int page, int row, int idx);
const char  *nav_page_row_help(int page, int row);     // 0 = 无 help
const nav_page_info *nav_page_get(int page);
int          nav_page_row_current(int page, int row);
```

**三条硬约束（改页面时必须遵守）**：

1. `NAV_MAX_PAGES` 必须等于真实页数——`ui.c` 用它来定每页选择表的大小；
2. 字符串是 **ASCII**，语言包按 **FNV 哈希**查找 ⇒ **不能随意改措辞**，否则中文包失配；
3. 所有函数都 bounds-safe：越界返回 `NULL` / `0` / `-1`，不 assert、不 trap。

> 实测教训（`PROGRESS §54.1`）：新增 `Chinese` 行时因为只打包了 `F_SM` 字形，
> 行值（F_MDB）与预览大字（F_LG）显示 `??`；修法是 `@font F_MD F_LG F_SM` 三档都打包。
> ⇒ **新增任何会出现在多个字号位置的字符串，都要在 zh.txt 里同时挂上它会被用到的所有字体档。**

### 2.1 发现一处**潜伏的数据不一致**（A，未触发但会误导）

`nav_pages_v4.c` 里有两处描述"每页几行"，它们**已经不一致**：

| 来源 | LUT 页（index 10）的行数 |
|---|---|
| `PAGES[]`：`{ "LUT", NA(R_LUT), R_LUT }` | **2**（`R_LUT[]` 有两项：`Live LUT` + `LUT strength`） |
| `INFO[]`：`{ "LUT", 1 }` | **1**（陈旧） |
| `nav_page_rows()` 实现 | 走 `PAGES[]` ⇒ 返回 **2** |
| `nav_page_get()` 实现 | 走 `INFO[]` ⇒ 返回 **1** |

**为什么现在不报错**：navv4 的构建跑的是 `test_navv4_pages.py` / `test_navv5_pages.py`，
它们校验的是**运行时日志的 `rows=`**（走 `nav_page_rows()`），**不读 `INFO[]`**。
而上游的 `navlib/test_nav_pages.c:146` 会断言 `info->rows == rows`——**那条测试没在 navv4 里跑**。

**更精确的判定（A）**：`nav_page_get()` 在 navv4 的**实际代码里 0 次调用**
（`ui.c` 0 次、`navanav.c` 0 次；只有 `nav_pages_v4.c` 的定义与 `.h` 的声明）。
⇒ `INFO[]` 很可能被链接器整体丢弃，**当前风险为零**。

⇒ **风险**：以后有人用 `nav_page_get()` 取行数（比如新写一个 UI 循环），
在 LUT 页会拿到 1 而不是 2，**少画一行且没有任何报错**。

**修复**：把 `INFO[]` 的 LUT 项改成 `{ "LUT", 2 }`。（一行，零风险。）

> 另外提醒：上游 `test_nav_pages.c` 的 `NEW_ROWS_MIN 3` 约束与 navv4 的现实不符
> （`Image Quality`=1、`Overlays`=2、`Tools`=2、`About`=1、`LUT`=2 都 < 3）。
> 所以**不要直接把上游那份测试搬来跑 navv4**，会得到一堆假失败。

---


### 2.2 菜单地图已导出（A）

为避免每次改菜单都要重读 564 行的 `nav_pages_v4.c`，本轮把**结构**抽成数据文件：

**[`gx9_menu_pages.json`](../../out/gx9_menu_pages.json)** —— 11 页 / 48 行 / 32 个值表。

| 页 | 行数 | 页 | 行数 |
|---|---|---|---|
| 0 Interface | 4 | 6 Colour mixer | 8 |
| 1 Image Quality | 1 | 7 Hue per colour | 8 |
| 2 Video | 8 | 8 Tools | 2 |
| 3 Overlays | 2 | 9 About | 1 |
| 4 Looks | 6 | 10 LUT | 2 |
| 5 Tone tuner | 6 | | |

内容为 `{label, ref, values[]}`，**不含任何逻辑**；
行数合计 48，与 `README` 的"11 页 / 48 行"逐一吻合（可作为一致性交叉校验）。

## 3. 移植的真正瓶颈：`nav_camset`（A + 未证）

### 3.1 现状

`nav_camset.h` 原文：

> `STATUS: SKELETON, not wired into navanav.c.`
> GX9 没有 GX80 那种集中式 level-2 handler / `G_BLOCK` / `page_table`；
> **设置块 `0x03EAF000`（`0x664` B）**，写操作分散在 **25 个调用点 / 30 条记录**。
> 12 个相机行里**只有 3 个**有可调用 setter；`verified = 0` ⇒ **`nav_cs_write()` 拒绝一切写入**。

### 3.2 三个已定位的 setter（A）

| 页 | 行 | 块内偏移 | setter 地址 | 值寄存器 | 宽度 | 范围 |
|---|---|---|---|---|---|---|
| 2 Exposure | 1 Metering Mode | `0x070` | `0x04016008` | **r1** | halfword | 0..2 |
| 3 Focus | 0 Focus Mode | `0x1D0` | `0x040265CC` | **r0** | byte | 0..3 |
| 1 Image Quality | 1 Picture Quality | `0x067` | `0x04026C78` | **r0** | byte | 0..6 |

> 注意 **Metering 是 r1**，另两个是 r0——这是 `nav_cs_field.value_reg` 的意义，
> 移植/新增 setter 时最容易踩的坑。

### 3.3 设置块基址的推算（A）

`nav_camset.h` 说块是"`eep_ow_a + 0x0F000`"。用固件分区表反推：

```
NAV_CS_BLOCK = 0x03EAF000
0x03EAF000 - 0x0F000 = 0x03EA0000   ← eep_ow_a 的运行时基址
```

（`eep_ow_a` 在 flash 里是 `0x019e0000`、131,072 B；运行时映射到 `0x03EA0000`。）

### 3.4 **重要负面发现：不能用固件默认值验证偏移**（A）

我去 `dec_gx9/11_eep_ow_a.bin` 读这三个偏移，得到的都是 **0**，但**这不能作为"偏移正确"的证据**：

| 检查 | 结果 |
|---|---|
| `eep_ow_a` 大小 | 131,072 B |
| **非零字节** | 仅 **3,862** 个（**2%**） |
| 首个非零字节 | offset `0x1FE` |
| 三个字段所在区间（`0x067` / `0x070` / `0x1D0`） | **全为 0x00** |

⇒ `eep_ow_a` 是一块**稀疏的默认值 overlay**（不是运行时设置块），
三个字段在这里恰好都是 0，**"偏移对"和"偏移错但碰巧是 0"无法区分**。

**结论**：`verified` 仍必须是 0。要变 1，只能靠真机的**单字段差分**：
改一个值 → 读回 → 看目标偏移是否随之变化。**这一步无法用静态分析替代。**

### 3.5 剩下 9 个相机行的状态（A）

`nav_camset.c` 注释给出分布：**3 个可调用 setter + 1 个需要原生编辑器（Bracketing）+ 4 个猜测 + 4 个未定位**。
唯一剩余的静态缺口是工作副本 **`0x0612A410`**（尚未扫描）。

**本轮的静态核查结果（A，重要）**：这个工作副本**扫不了，因为它在固件里不存在**：

| 检查 | 结果 |
|---|---|
| `0x0612A410` 落在哪个镜像区间 | **都不在**（`postboot5` 结束于 `0x05570000`，它在之后） |
| `postboot5` 里对该地址的字面量引用 | **0 处** |
| `program` / `postboot1` 里 | **0 处 / 0 处** |

⇒ **`0x0612A410` 是纯 RAM 地址**（BSS/堆），没有任何镜像包含它，
所以"扫描工作副本找那 4 行"**不能靠静态分析完成，必须真机 dump**。

> 这条修正很重要：`nav_camset.c` 的注释把它写成"唯一剩余的**静态**缺口"，
> 但按地址归属判断，它其实是**动态**缺口。省下白找的时间。

---


### 3.6 **Video 页的 8 行全部"只显示、不写相机"**（A，与规格解锁直接相关）

`nav_pages_v4.c` 的注释原文（第 252-254 行）：

> `page 4: NOVA's Video tab (pages.c:270) ... **Touches no camera state: this model is the menu,
> not the feature -- selecting a value only changes what the row shows until a camera-state writer
> is wired** (same rule as pages 1..3).`

Video 页 8 行（`R_VIDEO[]`）与它们对应的上游值表：

| 行 | 值表 | 与"规格解锁"的关系 |
|---|---|---|
| `Remove 29:59 limit` | `OFF/ON` | 录影时限 |
| **`Hidden quality`** | `Camera menu` / `FHD 60p 200M ALL-I` / `FHD 30p 200M ALL-I` / `FHD 24p 200M ALL-I` / `FHD 60p 100M` / `FHD 30p 100M` / `FHD 24p 100M` / `FHD 60p 50M` / `FHD 30p 50M` | **昨晚 10bit/档位主线的同族能力** |
| **`4K bitrate (experimental)`** | `Camera (100)` / `125 Mbps` / `150 Mbps` / `200 Mbps` | 码率档 |
| **`Open gate`** | `Off` / `4:3 24p` | 片门全开 |
| **`4K 24p`** | `Off` / `24.00p (crop)` / `23.98p full width` / `24.00p full width` | 帧率/画幅 |
| `Ultraviolet` / `Synchro Scan` / `Auto level control off` | `OFF/ON` | 其他 |

**结论（A）**：

1. **菜单侧已经完全就绪**——这 4 个与"规格解锁"直接相关的行，值表、标签、help 都有了；
2. **写侧完全没接**——`nav_camset` 只覆盖 page 1/2/3 各 1 行，**Video 页 8 行一条都没接**；
3. ⇒ **"菜单能选"≠"相机会变"**。要让这些行真的生效，需要的正是昨晚那条链：
   `table[0x08A97368]` 的资格位 + `sb` 分支（见 `out/analysis-quality-slot-system-2026-12-12.md`）。

> 这条把"菜单移植"和"规格解锁"两条线接上了：
> **菜单是现成的外壳，缺的是"写相机"这一层；而那一层的靶子昨晚已经定位到表与函数级。**

## 4. 持久化层：可以直接复用的语义（A）
`nav_store_v4.h` 把"所见即所写"这件事处理得很干净，新增设置项时应沿用：

- **ADOPT**：卡上无可用 `NOVAUI.CFG` 时，把页面当前显示的值作为基线（`g_val == g_saved`），
  于是"什么都没改"仍然是 `dirty=0`，**不会凭空写卡**；
- **COMMIT**：page 0 的 SET 确认才是一次显式持久化；
  空卡时"SET→SET 不动"仍会写出与屏幕一致的四个值；
- `nav_store_pending()` = `dirty || 一次性强制保存`，`nav_persist()` 据此决定是否写。

> 这条设计对移植很有价值：**它把"写卡"与"改值"解耦**，
> 新增一个只读页（比如以后想加的"相机状态查看"页）**不会意外产生写操作**。

---

## 5. 崩溃保险：`fuse` 的状态机（A）

`fuse.h` 定义了一个 64 字节、带 CRC32 的卡上记录：

```
+0x00 u32 magic "GX9F"   +0x04 u16 ver
+0x06 u16 boot_count     +0x08 u16 fail_count
+0x0a u16 stage (0 none / 1 ARMED / 2 READY / 3 REFUSED / 4 SAFE)
+0x0c u32 seq            +0x10 u32 crc32 (over +0x00..+0x0f)
```

策略：**fail-closed**——文件缺失视为全新；短文件/坏 magic/坏 CRC/stage>4 一律当作
`fail_count=3`（**拒绝安装**）；三次失败后载荷什么都不装，直到有人删掉该文件。

> 当前日志 `stage=2 fail=0` = **READY**（上次成功）。所以
> `PROGRESS` 里"载荷未进入 FUSE"的疑虑，应理解为**本轮没有产生新的状态写入**
> （`DRAW=0` 时不写 READY），而不是闸门逻辑坏了。

**这条对移植很关键**：任何新载荷都要**保持"先 ARM 后 READY"的顺序**，
否则一次崩溃就会被记成失败，三次之后卡就"变砖"（不装载荷）。

---

## 6. 显示层：本次顺带定位的白屏根因（详见另一份报告）

`out/analysis-restart-blank-rootcause-2026-12-12.md`。

一句话：`rec_load()` 在 entry 读一次 `PL0+0x0C` 定 `front`，
compose 一次后就把画面冻在那；而相机随后仍翻页（`flips=11/960ms`）。
最小修复是 entry 收尾补 `st.repaint = 1u`，让第一次真实 swap 用当帧新鲜的 `r.front` 重画。

> 对移植的意义：**任何"接管显示"的新功能都会踩同一个坑**——
> 不要在 entry 快照上做决定，要在每次 swap 的当帧参数上做决定。

---

## 7. 本轮可交付的移植清单

| # | 事项 | 依据 | 代价 |
|---|---|---|---|
| 1 | 新增页面：只改 `nav_pages_v4.c`（数据）+ `zh.txt`/`en.txt`（记得挂全字体档） | §2 | 小 |
| 2 | 新增"持久化设置项"：沿用 ADOPT/COMMIT，不要自己写卡 | §4 | 小 |
| 3 | **要写相机设置**：必须先做真机单字段差分把 `verified` 变 1 | §3.4 | 需真机 |
| 4 | 离线待办：~~扫工作副本 `0x0612A410`~~ → **改判为动态**（纯 RAM，镜像里没有），需真机 dump | §3.5 | 需真机 |
| 5 | 新增载荷：保持 ARM→READY 顺序，别破坏 fuse | §5 | 小 |
| 6 | 任何接管显示的功能：用当帧参数，不要用 entry 快照 | §6 | 小 |
| 7 | 把 `INFO[]` 的 `{ "LUT", 1 }` 改成 `{ "LUT", 2 }` | §2.1 | 一行 |
| 8 | **要让 Video 页那 4 个规格行生效**，得先接通 `table[0x08A97368]` 的资格位 | §3.6 | 见另一份报告 |

---

## 8. 明确未做的事

- **未改任何代码**，未构建，未写卡，未碰相机。
- 未验证 `nav_camset` 的三个偏移（§3.4 已说明静态不可证）。
- 未扫描工作副本 `0x0612A410`（已列为下一步）。
- 未分析 `PL0 sel=6` / `out=0` 的语义。
- `nav_pages_v4` 的 11 页内容未逐条与固件对照（只看了结构与约束）。
