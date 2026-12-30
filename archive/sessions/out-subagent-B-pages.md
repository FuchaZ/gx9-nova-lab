# 子代理 B：把上游缺失页面补进 GX9 页面模型（navv5）

- 日期：2026-12-09（本地构建 commit cbb8dc5，作者仓库 HEAD 18e93af）
- 范围：**只写页面数据模型**（`port/gx9/navv4/nav_pages_v4.c|h`）+ 中文词条追加 + 必要测试；不接固件、不写相机设置、不改 `navanav.c`/`ui.c`、不 commit/push。
- 一句话结论：**页面模型从 6 页 / 28 行 / 121 值扩到 12 页 / 61 行 / 473 值**（新增 Looks / Tone tuner / Colour mixer / Hue per colour / Tools / About 共 6 页 / 33 行 / 352 值），上游字符串逐字节复制，中文 31 条纯追加，语言包 52,660 B 且字形全对，`build_navv4_local.sh` 全量构建 **PASS**（7 段门禁全绿，OSDOFF 按预期 SKIP）。

---

## 1. 交付物与改动文件

| 文件 | 状态 | 改动 |
|---|---|---|
| `port/gx9/navv4/nav_pages_v4.c` | 改 | +204 行：navv5 值表（6 张）、行表（6 张 R_LOOKS/R_TONE/R_MIX/R_HUE/R_TOOLS/R_ABOUT）、`PAGES[]`/`INFO[]` 各 +6 项；顶部注释加 navv5 段 |
| `port/gx9/navv4/nav_pages_v4.h` | 改 | `NAV_MAX_PAGES` 6 → **12**（`ui.c` 用它给每页的选择/值表定尺寸，必须是真实页数） |
| `port/gx9/navv4/v4-edits.patch` | 改 | `nav_pages_v4.c`/`.h` 两段用 `difflib` 重新生成（hunk 数仍 **5 / 3**，`check_navv4.py` 里 pin 的数字不用改）；其余三段（navanav.c/ui.c/ui.h）字节未动 |
| `port/gx9/navv4/check_navv4.py` | 改 | 新增 `PAGE_STRINGS_V5`（35 串）+ `CJK_KEYS_V5`（31 键）及对应检查组（+63 项） |
| `port/gx9/navv4/test_navv4_pages.py` | 改 | 6 页 → 12 页：表扩充、`pages=6`→`12`、回绕目标 5→11、P5 对 page≥6 改「翻页+释放取日志」、P6 翻转序列延到 11。**原 6 页的断言一条未删**（见 §8） |
| `port/gx9/navv4/test_navv4_edit.py` | 改 | E13 段 1 处：`pages=6` → `pages=12` |
| `port/gx9/navv4/test_navv5_pages.py` | **新增** | 独立测试 V1–V8（静态模型契约 + 新页可达/可翻/可编辑/字形/钳制），161 项 |
| `port/gx9/cjk/lang/zh.txt` | 改（纯追加） | 末尾追加 31 条中文（25 行标签 + 6 页标题），**既有行一字未动** |
| `port/gx9/navv4/build_navv4_local.sh` | 改（未跟踪的本地脚本） | 加入 `test_navv5_pages.py` 调用；`build-info.txt` 的 `pages=`/`new_pages=`/`language=` 三处文案同步为 12 页 |

未改：`navanav.c`、`ui.c`、`ui.h`、`nav_store_v4.*`、`repo/`（全程只读）、`port/gx9/navlib/*`。
工作区里另有其它代理新增的 `keyswallow.c/h`、`nav_camset.c/h`、`test_keyswallow.py`、`keyswallow-integration.patch`——**我没有触碰**，它们也不在 `build_navv4_local.sh` 的编译/链接清单里。

所有改动文件均为 **LF、无 CRLF**（逐文件用 `file` + 统计 `\r` 验证过；zh.txt 为 UTF-8）。

---

## 2. 新页面清单（页 / 行 / 值 / 上游行号）

页面上游定义（`repo/developer/src/pages.c`）：`pg_looks` :269、`pg_tone` :118、`pg_mixh` :134、`pg_mix` :137、`pg_tools` :275、`pg_about` :276；`TABS[]` :277。
值列表里 `ONOFF2` = `pages.c:221 static const char *const ONOFF2[] = {"OFF","ON"}`（基座文件已用它表示 toggle）。

### 页 6 `Looks` — `pages.c:269`，`it_looks[]` pages.c:152-172（8 行）

| # | 行标签 | 标签上游 | 值（本模型） | 上游值来源 | 帮助（逐字节，0 = 上游无） |
|---|---|---|---|---|---|
| 0 | `Cinelike D / V in Photo Style` | :154 | OFF / ON | :221 ONOFF2（上游 IT_TOGGLE） | The firmware's hidden styles 8 and 9 in the camera's own menu |
| 1 | `L.Monochrome D in Photo Style` | :155 | OFF / ON | :221 | The camera's L.Monochrome gets Panasonic's L.Monochrome D curve; its name stays L.Monochrome |
| 2 | `Strength` | :159 | 0%…100% 共 11（步 10） | IT_INT 0..100 step 10 unit "%" | Film: blends its 3D LUT toward neutral (0) / full film (100). Other looks: camera curve to look |
| 3 | `Film WB` | :161 | OFF / ON | :221 | Apply each film's characteristic white balance shift (warmth / tint) before the LUT so Auto WB does not cancel it |
| 4 | `WB warmth` | :162 | -12…+12 共 13（步 2） | IT_INT -12..12 step 1 | Amber (+) or blue (-) white balance shift before the film LUT. Peek (DISP.) to tune live |
| 5 | `WB tint` | :163 | -12…+12 共 13（步 2） | IT_INT -12..12 step 1 | Green (+) or magenta (-) white balance shift before the film LUT |
| 6 | `Look colour` | :171 | OFF / ON | :221 | Also apply the look's colour response, not only its tone |
| 7 | `Apply instantly` | :172 | OFF / ON | :221 | Write tone and saturation into every frame (image-engine hook) |

### 页 7 `Tone tuner` — `pages.c:118`，`it_tone[]` pages.c:110-116（6 行）

| # | 行标签 | 标签上游 | 值（本模型） | 上游值来源 | 帮助 |
|---|---|---|---|---|---|
| 0 | `Contrast` | :111 | -50…+50 共 11（步 10） | IT_INT -50..50 step 5 | S-curve around middle grey |
| 1 | `Shadows` | :112 | 同上 | IT_INT -50..50 step 5 | Open or deepen the dark tones |
| 2 | `Highlights` | :113 | 同上 | IT_INT -50..50 step 5 | Brighten or hold back the bright tones |
| 3 | `Midtones` | :114 | 同上 | IT_INT -50..50 step 5 | Overall brightness without moving black or white |
| 4 | `Black level` | :115 | 0%…30% 共 16（步 2） | IT_INT 0..30 step 1 unit "%" | Raise the darkest output (matte look, video pedestal) |
| 5 | `White level` | :116 | 0%…30% 共 16（步 2） | IT_INT 0..30 step 1 unit "%" | Lower the brightest output |

### 页 8 `Colour mixer` — `pages.c:137`，`it_mix[]` pages.c:135（8 行）

行标签（上游顺序）：`Reds`、`Oranges / skin`、`Yellows`、`Greens`、`Cyans`、`Blues`、`Violets`、`Magentas`。
值：全部 `-100%…+100% 共 11（步 20）`，上游 `MIX()` 宏 `pages.c:131` = IT_INT -100..100 step 5 unit "%"。
帮助：Reds = "Saturation of this colour band only"；Oranges / skin = "Skin tones live here"；Greens = "Foliage"；Blues = "Skies"；**Yellows / Cyans / Violets / Magentas 上游就是 0（无帮助）**，本模型照抄 0 —— `nav_page_row_help()` 返回 0，预览卡不画段落，与上游一致。
上游第 9 条 `:136 {"Hue per colour", IT_SUB, …, &pg_mixh, …}` 是打开子页的行，不是值行 —— 在这套平铺菜单里它就是**页 9**。

### 页 9 `Hue per colour` — `pages.c:134`，`it_mixh[]` pages.c:133（8 行）

行标签同页 8（上游顺序相同）；值：全部 `-24…+24 共 17（步 3）`，上游 `HUE()` 宏 `pages.c:132` = IT_INT -24..24 step 1；帮助八行统一 "Rotates this colour band (units to be calibrated)"（上游 `HUE()` 里就是同一串）。

### 页 10 `Tools` — `pages.c:275`，`it_tools[]` pages.c:251-260（2 行）

| # | 行标签 | 标签上游 | 值 | 帮助 |
|---|---|---|---|---|
| 0 | `USB webcam` | :257 | OFF / ON | Streams the camera picture over USB to the GX80 Webcam app on the PC |
| 1 | `Webcam: camera HUD (experimental)` | :258 | OFF / ON | Adds the camera's HDMI on-screen info to the webcam picture. Experimental: may stop the stream after some seconds. Without HUD is the stable mode |

### 页 11 `About` — `pages.c:276`，`it_about[]` pages.c:264-267（1 行）

| # | 行标签 | 标签上游 | 值 | 帮助 |
|---|---|---|---|---|
| 0 | `Firmware` | :266 | `1.2 + loader v6`（1 个值） | 0（上游无帮助字段文本） |

值不是编的：上游 `pages.c:262 static const char *inf_fw(item *it) { … return "1.2 + loader v6"; }`，本模型把它作为行内唯一值（`V_FIRMWARE`），渲染出来与上游 `value_text()` 的 `it->info(it)` 结果相同。单值行在本 UI 下是合法的：`nav_edit_step()` 对 `n <= 1` 直接返回（`navanav.c:685`），已由 V6 实测（SET/DOWN/UP 零重绘、`edits=0`）。

---

## 3. 未移植的上游行（逐条给行号与原因）

| 上游 | 行 | 类型 | 为什么没进 |
|---|---|---|---|
| `Photo Styles` / `Looks` / `Grain and texture` / `Options` | :153 / :156 / :166 / :170 | IT_HEADER | 分组标题，不是设置项；本模型的行类型没有 header（`nav_row` = label+值表+help） |
| `Look` | :157 | IT_SUB → `pg_look_browser` | 浏览卡上 GXL/LOOK 库的分页，运行期数据（`look_items[]`/`look_pages[]` 由卡上的 LOOKnn.GXL 生成）；本菜单无子页、无库 |
| `Live LUT` | :158 | IT_SUB → `pg_lut_browser` | 同上，需 `NOVALUTS.BIN` 与 `browsers_init()`（`pages.c` 里那段是运行期构造） |
| `Film variant` | :160 | IT_INT 0..4 + `inf_variant` | 值表不是源码数组，而是胶片库里同款底片各扫描版的名字（`pages.c:143-148` 运行期查询），无上游字符串可逐字节复制；同时它会让 Looks 变成 9 行，超过 `ui.c` 的 `UI_MAX_ROWS = 8` |
| `Tone tuner` / `Colour mixer`（Looks 内的跳转行） | :164 / :165 | IT_SUB | 子页跳转；本菜单平铺，两者各成独立页（页 7 / 页 8） |
| `Grain (photos)` / `Grain type` / `Texture (video / live)` | :167 / :168 / :169 | IT_CHOICE | 属"Grain and texture"分组，不在本轮缺失页范围内（`Texture` 已在页 1 的 `R_IQ` 里） |
| `Screenshot` | :253 | IT_ACTION | 只在 `#ifdef NOVA_TEST` 的开发者构建里存在，发布载荷没有 |
| `NOVA settings` | :255 | IT_INFO | 值来自 `feat_cfg_state()`（运行期字符串），源码里没有可复制的字面量 |
| `Reset NOVA settings` | :256 | IT_ACTION | 命令，不是值行 |
| `Save / restore camera settings` | :259（`G9P_TOOLS_ITEMS`，`g9menu.h:43`） | IT_SUB | G9P 相机设置子页，本菜单无子页 |
| `NOVA` | :265 | IT_INFO | 值 = `NOVA_VERSION`（`pages.c:11` 默认 `"slim 1"`），是另一个产品的版本串；GX9 载荷上写 "slim 1" 会误导，故不移植（要显示版本得先定义 GX9 载荷自己的版本串，属决策项） |
| `Shutter count` | :267 | IT_INFO | 值 = `inf_shots()`（`p_peek32(0x41e04)` 运行期计数），无字面量 |

**面板（父会话关心的 `curve_panel` / `mixer_panel`）没有移植，原因是模型与 UI 都没有这个字段：**
- 上游 `pg_looks`(:269)、`pg_tone`(:118) 带 `curve_panel`（`pages.c:35`），`pg_mix`(:137)、`pg_mixh`(:134) 带 `mixer_panel`（`pages.c:120`），`look_side` 在 `pages.c:75`。
- GX9 这边 `nav_row`（`nav_pages_v4.c` 的 row 结构）只有 `label / help / n / cur / v[]`，**没有 side 回调字段**；`ui.c:149` 明确 `PG.side = 0`，`preview()`（`ui.c:349-374`）只画"图标 + 大值 + 5 项值窗口 + 换行帮助 + caption"，没有面板分支。
- 要吃上面板需改 `ui.c`（加 `side` 透传 + `curve_panel`/`mixer_panel` 的移植版 + `look_curve_y`/`cfg.t_*`/`cfg.cm_*` 数据源），这超出本轮"只改 nav_pages_v4.*、zh.txt、测试"的边界，也是与另一代理并行时的冲突面。**已列为后续项（§10）**，本轮不自行发明面板画法。

---

## 4. 页面顺序建议（依据 `pages.c:277`）

上游 `TABS[] = {&pg_looks, &pg_video, &pg_expo, &pg_focus, &pg_over, &pg_disp, &pg_tools, &pg_about}`。

建议（=本轮实现）：**已有 6 页位置不动**（0 Interface / 1 Image Quality / 2 Exposure / 3 Focus / 4 Video / 5 Overlays），新页追加，且按上游父子关系排：

```
6 Looks  →  7 Tone tuner  →  8 Colour mixer  →  9 Hue per colour  →  10 Tools  →  11 About
```

理由：
1. `Looks` 是 `TABS` 第一项，也是 `Tone tuner`(:164) 与 `Colour mixer`(:165) 的父页；`Hue per colour`(:136) 是 `Colour mixer` 的子页 → 6/7/8/9 保持"父在子前"。
2. `Tools`、`About` 在 `TABS` 里紧挨末尾且 `Tools` 在前 → 10/11 与上游一致。
3. 之所以不把 Looks 插到第 0 页：`P1`（page 0 必须与 navv2 逐字节相同）、`nav_store`（page 0 的 4 个持久设置）、`NOVAUI.CFG` 的键都绑在 page 0 上，移动会破坏既有契约。追加在末尾是唯一不伤已有门禁的顺序。

---

## 5. `IT_INT` 行：为什么是"步进列表"，以及每行采用的步长

上游 `IT_INT` 是**步进器**不是值列表：`menu.c:121` 直接打印数字（`min < 0` 且值为正时带 `+`，再拼 `unit`），`menu.c:128` 的 `change()` 按 `step` 加减并**钳制**在 `min..max`。本模型没有步进器（`nav_row` 只有字符串值表），所以每个 IT_INT 行都被枚举成"从 min 到 max 的每一档"，字符串写法与 `menu.c:121` 一致（`+` 前缀、`%` 单位）——**因此这些值不是上游的"字符串"（上游根本没有字符串），而是上游 min/max/step/unit 的确定性渲染**。

一行的值上限由 `ui.c:98` 的 `UI_MAX_CHOICES = 20`（Language 行的规模）决定，超出会被 `page_build()`（`ui.c:153`）静默截断，所以"上游 step 需要超过 20 档"的行，用**上游 step 的最小整数倍**走完同一区间（两端点保持精确、不出现区间外的值）：

| 行 | 上游 min/max/step | 采用的步长 | 值个数 | 备注 |
|---|---|---|---|---|
| `Strength` | 0..100 / 10 | 10（=上游） | 11 | 原样 |
| `WB warmth` / `WB tint` | -12..12 / 1 | 2 | 13 | 上游 25 档 |
| `Contrast` / `Shadows` / `Highlights` / `Midtones` | -50..50 / 5 | 10 | 11 | 上游 21 档（只超 1 档，改用 10 后两端仍精确） |
| `Black level` / `White level` | 0..30 / 1 | 2 | 16 | 上游 31 档 |
| `Colour mixer` 8 行 | -100..100 / 5 | 20 | 11 | 上游 41 档 |
| `Hue per colour` 8 行 | -24..24 / 1 | 3 | 17 | 上游 49 档 |

**这是本轮唯一一处"不是逐字节照抄"的地方，且是可逆的**：每张值表的注释都写明上游 range/step 与所用步长；一旦 `ui.c` 的 `UI_MAX_CHOICES` 提到 64，按注释把步长换回上游值即可（模型结构不变）。V1 会逐行验证"首/末值 = 上游 min/max、所用步长是上游 step 的整数倍且整除区间"。

其余行的值一律逐字节复制：toggle 用 `pages.c:221 ONOFF2`（与基座页 0 的 `S9 menu guide line` 完全相同的约定）；About 用 `pages.c:262` 的字面量。

**其它 UI 上限（都已满足）**：
- 一页最多 `UI_MAX_ROWS = 8` 行（`ui.c:97`）→ 新页分别是 8 / 6 / 8 / 8 / 2 / 1 行；
- 一行最多 `UI_MAX_CHOICES = 20` 个值（`ui.c:98`）→ 新行最多 17；
- 帮助串 ≤ `NAV_HELP_CAP = 256`（`nav_pages_v4.c:26-28`），否则 `nav_page_row_help()` 返回 0（等于"无帮助"）→ 全模型最长 **146 B**（仍是页 1 的 Texture 行），新页最长 145 B（Webcam HUD）；
- "一行最多 6 个值"只是可读性预算，基座已有反例（`V_LANG` 20、`V_VQN` 9、`V_GUIDES` 9），本轮继续沿用 20 的硬上限。

---

## 6. 语言包与字形

`port/gx9/cjk/lang/zh.txt`：**只追加了 31 条**（`@font F_ROW F_XS` 25 条行标签 + `@font F_LG` 6 条页标题），既有 136 行一字未动（文件 3,820 → 5,375 B）。帮助文字**没有**翻译（页 1..5 的先例也没有），保持英文。

生成（`NOVA_CJK_FONT=<菜单源码树>/port/gx9/cjk/fonts/NotoSansSC-VF.ttf`）：

```
zh  简体中文  partial   76 / 770 strings ( 9%)  block 52608 B
      glyph packs {'F_XS': 129, 'F_SM': 32, 'F_MD': 6, 'F_LG': 32, 'F_ROW': 132}
../navv4/out/NOVALANG.BIN: LANG_MAX 65536 B (i18n_pack.c:36), largest block zh 52608 B: fits (12928 B spare)
../navv4/out/NOVALANG.BIN: 1 languages, 52660 bytes
```

| 指标 | 之前（navv4） | 现在（navv5） |
|---|---|---|
| zh 条目 | 45 | **76**（+31） |
| zh 块 | 39,912 B | **52,608 B**（+12,696） |
| LANG_MAX 余量 | 25,624 B | **12,928 B** |
| 字形数 F_ROW / F_XS / F_LG | 100 / 97 / 20 | **132 / 129 / 32** |
| 包文件 | 39,964 B | **52,660 B** |

独立字形校验（`port/gx9/cjk/verify_glyphs.py`，自写 NLNG/LBLK 解析器 + PIL 重新栅格化逐像素比对）：

```
TOTAL glyph comparisons 331, mismatches 0 -> ALL EQUAL
RLE round-trip 331/331 bytes identical
```

> 注意：`zh.txt` 原本由 `make_zh.py` 生成，本轮按 navv4 的先例直接追加；若以后重跑 `make_zh.py`，navv5 这 31 条会被覆盖 —— 应把它们并入 `make_zh.py` 的表（已列 §10）。

---

## 7. 测试结果

### 7.1 静态模型契约（`test_navv5_pages.py --static-only`）

```
47 checks, 0 failed
```

覆盖：12 页/标题顺序/行数；页 0..5 仍是 navv4 的 28 行 121 值；每页 ≤8 行、每行 1..20 值、`cur` 在列表内、帮助 ≤256 B、值全为可打印 ASCII；新页每个标题/标签都在 `pages.c` 里逐字节出现；每个 IT_INT 行的首/末值 = 上游 min/max 且步长合规；7 个 toggle 严格用 ONOFF2；About 字面量正确；每个标题/标签都是 `lang/en.txt` 的原行且有 `zh.txt` 译文。

### 7.2 完整构建（`cd port/gx9/navv4 && NOVA_CJK_FONT=… sh build_navv4_local.sh`）

**跑过两次，均 `build_navv4.sh: PASS`。** 最后一次（修正注释行号、重生成 patch 之后）逐段结果：

| 段 | 结果 |
|---|---|
| 编译（clang，5 个 .c + 汇编 + 两次独立链接字节相同） | OK |
| `check_navv4.py` | **392 checks, 0 failed**（原 329 / 0，+63：V5 字符串 35 项 + CJK 31×2） |
| `test_navv4_edit.py`（K/E 套件，含 E13） | **406 checks, 0 failed**（52.3 s） |
| `test_navv4_store.py`（S1–S8） | **38 checks, 0 failed** |
| `test_navv4_pages.py`（P1–P6，12 页版） | **482 checks, 0 failed**（83.0 s；原 263 / 0，39.3 s） |
| `test_navv5_pages.py`（V1–V8，新） | **161 checks, 0 failed**（56.1 s） |
| `test_navv4_osdoff.py` | **SKIP** —— `out/ramdump/A1-liveview.BIN` 与 `out/loader_gx9.bin` 未发布（本地脚本的预期分支） |
| `test_novanav_regression.py`（novahold 三套 + KEYADDR=0） | **124 checks, 0 failed**（9.2 s） |

产物：`out/GX9LDR_NAVV4.BIN` **210,340 B**（原 207,472，+2,868），`sha256=b5fe75023fb6afd4e33f2834f1244f3d2ac7bb4f813fa7122237fa1148b206ee`，`_end=0x00a7aa2c`（槽末端 `0x00b33000`，余 ~755 KB），两次链接字节相同。

本地脚本与仓库 `build_navv4.sh` 的差异（预期，未改仓库脚本）：`GUARD_BINS` 只 4 个（仓库版 7 个，缺 `NOVAHOLD`/`NOVANAV`/`NOVAHOLD_PIN_ZH` 三个未发布 BIN），OSDOFF 段有 `SKIP` 分支。

---

## 8. 对现有门禁的影响（需要更新的断言，逐条）

### 8.1 `test_navv4_pages.py`（已改；**原 6 页断言全部保留**）

| 位置 | 原断言 | 改法 |
|---|---|---|
| 模块常量 | `NPAGES = 6`、`PAGE_TITLES/PAGE_LABELS/PAGE_ROWS` 只到 5 | 扩到 12；新增 `FIRST_V5 = 6` |
| `P1`（`KEYADDR=0`） | `page=0 pages=6` | `page=0 pages=12`（两颗 log 字段） |
| `P2`（NEXT→页 1） | `final log pages=6` | `pages=12`（其余断言不动） |
| `P3` | `for p in (1..5)` 用 `PAGE=n` oracle；`NEXT on the last page wraps to 0`（末页 = 5）；`PREV on page 0 wraps to page 5`；`for p in (4,3,2,1,0)`；`after twelve flips` | 0..5 的 oracle 断言**原样保留**；新增：页 6..11 各用一次**独立航次**（翻到该页→BACK→读释放日志 `page=/ui=/rows=/fullpage=`，并记下帧）建立 oracle，主航次逐页比对"字节相同"；回绕目标改 11；数字改为 `2 * NPAGES` flips。**原因**：`PAGE=` 是 CFG 键，被 `navanav.c:1353/1441` 的 `MAX_PAGE = 5` 限住，页 ≥6 只能翻页到达 |
| `P5` | 内层 `run(page, sel, with_pack)` 用 `PAGE=/SEL=`；`pages=6`；直接用 `frame(m)`/`m.log()` | 内层改成 `grab()` 返回 `(frame, log)`；页 ≥6 走"翻页 + 按 DOWN 选行 + BACK 取日志"；`pages=12`。**逐页的"标题带变化 + 每个可见行标签带变化 + tw= 变化"断言一条未删** |
| `P6` | `pages=6`；翻转序列 `(4, 5, 0)`；`pagesw=3`；`wrapped to page 0 of 6` | `pages=12`；序列 `(4,5,6,…,11,0)`；`pagesw=9`；`0 of 12`；新增"3..11 各页帧两两不同" |

### 8.2 `test_navv4_edit.py`

| 位置 | 原 | 改 |
|---|---|---|
| E13 段末 | `final log page=1 pages=6` | `page=1 pages=12`（唯一的硬编码页数） |

### 8.3 `check_navv4.py`

- 新增 `PAGE_STRINGS_V5`（12 个标题/标签 + About 字面量与 `+100%`/`+24`/`0%` 三个值串，共 35）→ "navv5 页的标题/行标签/步进值在镜像里"。
- 新增 `CJK_KEYS_V5`（31 键）→ 并入原 CJK 循环：每个键必须是 `en.txt` 原行且 `zh.txt` 有 `= 译文`。
- **provenance 不能绕过**：`check_navv4.py` 要求 `nav_pages_v4.c == navlib/nav_pages.c + v4-edits.patch`（`provenance()`，`check_navv4.py:748-776`）。既然改了 `.c/.h`，`v4-edits.patch` 里这两段必须重生成 —— 已用 `difflib.unified_diff(base, mine, n=3)` 重新生成并用 checker 自己的 `patch_files()`/`apply_hunks()` 验证"应用后与文件逐字节相同"（`c` 5 hunks / `h` 3 hunks，与 pin 的 `5/3` 一致，所以 hunk 计数断言**不需要改**）。

### 8.4 仓库里的 `build_navv4.sh`（**未改**，需 owner 同步 2 处）

1. 在 `test_navv4_pages.py` 之后加一行调用 `test_navv5_pages.py`（参数同 `--bin/--readelf/--pack`）。
2. `build-info.txt` 里 `pages=6: … = 28 rows, 121 values` 与 `new_pages=` 两行文案（本地脚本已改成 12 页 + navv5 明细）。
> 该脚本在本机本来就无法跑（`GUARD_BINS` 里 3 个未发布 BIN 不存在），所以我没有改动它以免留下未验证的修改。

---

## 9. 上机确认清单（烧到 GX9 后按顺序看）

1. **页面数与顺序**：菜单应为 12 页，标题依次 Interface / Image Quality / Exposure / Focus / Video / Overlays / **Looks / Tone tuner / Colour mixer / Hue per colour / Tools / About**。
2. **翻页键**：`KEY_PREV`/`KEY_NEXT` 默认 **0 = 关闭**（GX9 左右键位未实测）。上机前要在 `a:\NOVAHOLD.CFG` 里配好 mask，否则新页根本翻不到（旧 6 页也只能靠 `PAGE=`）。
3. **`PAGE=` 只能开 0..5**：`navanav.c` 的 `MAX_PAGE = 5` 会用 CFG 范围检查拒掉 `PAGE=6..11`（不是故障，是取值失败）。要直接用 `PAGE=6` 开机需改 `navanav.c`（本轮范围外）。
4. **`Looks`（8 行）**：第 1/2/4/7/8 行是 OFF/ON，第 3 行 `Strength` 0%…100% 步 10，第 5/6 行 `WB warmth`/`WB tint` 为 -12…+12 **步 2**（13 档，不是上游的 25 档）。看：值文字右对齐不压行标签、卡片 5 项窗口与长帮助（"Apply each film's …"113 B、"L.Monochrome …"92 B）不被截成怪句子。
5. **`Tone tuner`（6 行）**：Contrast/Shadows/Highlights/Midtones 是 -50…+50 **步 10**；Black/White level 0%…30% **步 2**。看：`+` 前缀与 `%` 单位是否与上游观感一致，EDIT 一步是否落在预期的 10/2 档。
6. **`Colour mixer`（8 行，±100% 步 20）与 `Hue per colour`（8 行，±24 步 3）**：看 8 行里的 Yellows/Cyans/Violets/Magentas **无帮助段落**（上游就是 0），选中它们时卡片下方应留白而不是残留上一行的文字。
7. **8 行页的滚动**：列表窗口只有 4 行，从第 4 行往下是"整页重组"路径（`scrolls=` 计数）。看：翻到第 5..8 行时有没有闪烁/一帧错位（这是 navv4 既有行为，不是本轮引入）。
8. **`Tools`（2 行）**：只有 `USB webcam` 与 `Webcam: camera HUD (experimental)` 两个开关；`Screenshot`（仅 TEST 构建）、`NOVA settings`、`Reset NOVA settings`、`Save / restore camera settings` 不在——不是漏，见 §3。
9. **`About`（1 行）**：`Firmware` 显示 `1.2 + loader v6`（上游 `pages.c:262` 的字面量）。**GX9 的机身固件确实是 1.2，但 "loader v6" 是上游 NOVA 的 loader 版本**，在 GX9 载荷上没有意义 —— 是否改口径（例如显示 GX9 载荷自己的版本串）需要 owner 决定；改词必须同时改 `en.txt`/`zh.txt`（FNV 键）。
10. **单值行行为**：在 `About` 页按 SET 进入 EDIT 后，UP/DOWN **不应有任何反应、不应重绘、不应写卡**（`navanav.c:685`；已由 V6 实测）。
11. **中文**：12 页标题、61 行标签应无 `?` 回退；页 6..11 的标题带与每个可见行标签带都要变成中文。若看到 `?`，说明卡上的 `NOVALANG.BIN` 是旧包（本轮包 52,660 B / zh 块 52,608 B）。
12. **值不写相机**：本轮仍是"数据模型"，选中值只改显示（与页 1..5 同一规则）；`a:\NOVAUI.CFG` 只有 page 0 的 4 个设置会落盘。**"值写进相机"是后续任务**。
13. **面板缺失**：选中 `Looks`/`Tone tuner`/`Colour mixer`/`Hue per colour` 时，右侧预览卡**没有**曲线图 / 色带条（上游有 `curve_panel`/`mixer_panel`）。这是本轮的已知缺口（§3、§10），不是渲染故障。
14. **OSDOFF** 与本轮无关，且在本地构建里是 SKIP（缺未发布的 A1 dump/loader），上机时按 navv4 原说明单独验。

---

## 10. 未完成 / 建议下一步

1. **预览面板未移植**（`curve_panel` pages.c:35、`mixer_panel` pages.c:120、`look_side` pages.c:75）。要做需要：`nav_row` 加 side 字段 → `ui.c` 把 `PG.side` 透传（现在硬写 0，`ui.c:149`）→ 移植 `curve_panel`/`mixer_panel`（依赖 `look_curve_y`、`cfg.t_*`、`cfg.cm_*`、`g_rrect/g_plot`）。**这需要改 `ui.c`，与本轮"只改 nav_pages_v4.*/zh.txt/测试"的边界和另一代理的并行面相冲突**，故留给下一轮；本轮不自行设计面板画法。
2. **`IT_INT` 粒度**：现在是被 `ui.c:98` 的 20 档上限压过的步长（见 §5）。把 `UI_MAX_CHOICES` 提到 64（`ui.c:98`，`.bss` 代价 (64-20)×8×4 = 1,408 B）后，按值表注释把步长换回上游值即可恢复 21/31/41/49 档。
3. **`PAGE=` 覆盖新页**：要 `PAGE=6..11` 直接开机，需要 `navanav.c` 的 `MAX_PAGE`（:209，用于 :1353 与 :1441）跟着 `NAV_MAX_PAGES` 走。
4. **`Looks` 的第 9 行 `Film variant`**：需要先给 `nav_page_row_*` 增加"运行期值列表"能力（或在移植胶片库后枚举扫描版），否则只能空着。
5. **`zh.txt` 与 `make_zh.py` 的一致性**：把 navv5 的 31 条并入 `make_zh.py` 的翻译表，否则重跑生成器会丢掉这一段（目前是"手写追加"，与 navv4 的 13 条同状态）。
6. **仓库 `build_navv4.sh` 同步**（§8.4 两处）与 `build-info.txt` 文案。
7. **未上机**：全部结论来自主机仿真（unicorn）与静态检查；真机（键位 mask、滚动观感、中文渲染、字段长度）待现场确认，清单见 §9。

---

## 附：一句话数字回顾

- 模型：**6 页/28 行/121 值 → 12 页/61 行/473 值**（新增 6 页/33 行/352 值；新页行数 8/6/8/8/2/1，单行值数 2..17）
- 语言包：zh **76 条 / 52,608 B 块 / 52,660 B 文件**（LANG_MAX 余 12,928 B），字形 F_ROW 132 / F_XS 129 / F_LG 32；`verify_glyphs` 331 字形 0 不匹配
- 门禁：check_navv4 **392/0**、edit **406/0**、store **38/0**、pages **482/0**、**navv5 161/0**、regression **124/0**、OSDOFF **SKIP**、构建 **PASS**，BIN 210,340 B / `b5fe7502…`
