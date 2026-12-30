# NOVA 卡载荷中文菜单显示异常：排查、根因与修复

2026-12-11 · 目标仓库 `FuchaZ/gx9-nova-lab`（本仓库）· 载荷源码基线
`gx9-nova-menu` @ `f2b-lut-apply-hook` / `2a6a941`

> 现象（用户描述）：NOVA 菜单中文出现"乱码 / 错字 / 方块"。
> 结论：**既不是乱码（编码），也不是错字（索引），而是缺笔**——汉字按最细字重出图，
> 细笔画在 4-bit 量化时整条归零。根因是可变字体 `NotoSansSC-VF.ttf` 的 `fvar` 默认
> `wght=100`，而生成脚本从不设置变体轴。

---

## 1. 结论先行

| 项 | 结果 |
|---|---|
| 根因 | `NotoSansSC-VF.ttf` 的 `fvar` `wght` 轴 **默认值 100（Thin）**；`fontlib.font()` 只 `truetype(path,size)`，不设轴 |
| 机制 | 13–27 px 细笔画 → `round(p*15/255)` 量化后大量像素归 0 → 笔画断裂 / 半字 / 空白块 |
| 回归起点 | 2026-12-09 `0675aa9`（LUT 页提交）把 VF 字体加进仓库；此前用静态 Regular 面（12-08 真机正常） |
| 修复 | CJK 面固定到 `NOVA_CJK_WGHT`（**默认 300**） |
| 取舍 | Regular(400) 块 68,288 B 超 `i18n_pack.c` 的 64 KiB；300 为 61,488 B，**只换语言包、载荷零改动** |
| 载荷 | **未变**，重建后仍 `88bac8f7…` / 231,248 B |
| 未验证 | wght=300 的真机观感、13 px caption 可读性、`bx/by` ±1 px 基线 |

---

## 2. 排查路径（按预定方向逐条排除）

### 2.1 编码与字形索引（方向 1）

- `mklang.py` 写的是 UTF-8 文本池（`v.encode()`），id 是英文原文的 FNV-1a。
- 真机侧 `gfx.c next_cp()` 正确解 1/2/3/4 字节 UTF-8；`i18n_pack.c tr()` 按同一个 FNV 查表。
- 独立解析器 `verify_glyphs.py` 重算每个 id、逐条核对 `zh.txt`：**79/79 条全等**。
- 字形表：`cp` 升序唯一、`off` 全部落在 blob 内、RLE 解码长度 == `w*h`。
- **决定性证据**：把包内 343 个字形与"同一字体、同一字重、独立重光栅"的结果逐字段比对 →
  **343/343 全等**（`verify-glyphs-w300.json`）。如果存在码点/字形 ID 错位，这里会大面积不等。

> 备注：`en.txt` 里 `Live LUT` 出现两次。同文本 → 同 id → 一条表项，不构成问题；
> 旧版 `verify_glyphs.py` 会因此整段中止，本次改为提示。

### 2.2 字体覆盖与回退（方向 2）

- `CJK_RANGES` 覆盖 `4E00–9FFF`、`3400–4DBF`、`3000–303F`、`FF00–FFEF`、`20000–2FA1F`。
- `cjk_face()` 用 fontTools 的 cmap 精确判断，缺字是**硬错误**，不会静默写 `.notdef`。
- 按 `@font` 分组逐字体核对被绘制字符：F_XS/F_SM/F_MD/F_LG/F_ROW 全部覆盖（新增测试 `C4`）。
- 结论：**不是缺字**。真机若缺字会画 `?`（`gfx.c qmark`），与用户描述不符。

### 2.3 字形图集 / 纹理（方向 3）

- 4-bit 内联 RLE，无外部图集；`adv16` 全部 == `size*16`（全角），横向不重叠。
- `by`（基线偏移）随字重变化 0–1 px，属于"略微偏下"，不足以解释大范围缺笔。
- 结论：**不是 UV/行高错位**；但字重确实改变了 `by`，这是需要真机确认的次要项。

### 2.4 渲染路径（方向 4）

- 构建日志无字体警告；`cjk_font_path()` 缺失是硬错误。
- `i18n_pack.c` 的加载：`strategy` 一次 `p_fread` 到 64 KiB `.bss`，超限整包拒绝（r=-4）。
- 修复前包 53,360/55,148 B、修复后 61,488 B，均 < 65,536。**不是加载失败**。

### 2.5 对比基线（方向 5）

| 卡包 | 语言包 | 字符串 | F_ROW glyphs | F_ROW ink 中位 | 真机 |
|---|---|---|---|---|---|
| `card-nova-zh`（12-08） | 37,512 B | 32 | 71 | **0.460** | 中文正常 |
| `card-ui-proto` …（12-09） | 53,360 B | 79 | 132 | 0.292–0.34 | — |
| `card-safety-gates` / `card-n12-lut`（12-10） | 53,360 B | 79 | 132 | **0.292** | 缺笔 |
| 本次（w300） | 61,540 B | 79 | 132 | **0.419** | 待上机 |

12-08 的包**不是本 VF 生成的**：拿它逐字形和本 VF 的不同字重比对，几何匹配率
`wght=300 → 20.2%`、`400 → 42.5%`、`450 → 46.1%`、`500 → 51.8%`，即那个"正常包"的字重约在 450–500。
VF 是在 12-09 的 `0675aa9` 才进仓库的——**回归从换字体那一刻开始**。

---

## 3. 根因机制

```
fvar: wght min 100.0  DEFAULT 100.0  max 900.0
PIL ImageFont.truetype('NotoSansSC-VF.ttf', size)   -> 取默认实例 = Thin(100)
```

`fontlib.font()` 从未调用 `set_variation_by_axes()`。对比实测（34 个常用汉字）：

| 字号 | wght=100 ink / RLE B·glyph | wght=400 ink / RLE |
|---|---|---|
| 13 | 0.532 / 81.7 | 0.633 / 100.3 |
| 16 | 0.442 / 109.1 | 0.613 / 135.3 |
| 20 | 0.411 / 144.2 | 0.567 / 182.6 |
| 24 | 0.367 / 177.9 | 0.520 / 227.6 |
| 27 | 0.344 / 205.5 | 0.496 / 269.9 |

Thin 在 20–27 px 时覆盖率只有 Regular 的 65–70%，且笔画端点/横画最易被量化抹掉。

---

## 4. 修复与取舍

| 方案 | 语言包 | 需改载荷 | 观感 |
|---|---|---|---|
| 不修（wght=100） | 55,148 B | 否 | 缺笔（现状） |
| **wght=300（本次）** | **61,488 B** | **否** | 与 12-08 接近，略细 |
| wght=400 | 68,288 B | **是**（`LANG_MAX` ≥ 72 KiB） | 最佳 |
| wght=500 | 70,416 B | 是 | 最粗，13 px 可能粘连 |

按协作决定取 **300**：不动 `i18n_pack.c`、不动 `GX9LDR.BIN`，只替换卡上 `NOVALANG.BIN`。
源码里保留 `NOVA_CJK_WGHT` 开关，将来想上 400 只需改 `LANG_MAX` + 环境变量。

### 改动清单

| 文件 | 改动 |
|---|---|
| `port/gx9/cjk/fontlib.py` | 新增 `CJK_WGHT_DEFAULT=300`、`cjk_wght()`、`cjk_font(size)`（pin + 缓存）；`cjk_face()`/`cjk_has_glyph()` 改走它 |
| `port/gx9/cjk/verify_glyphs.py` | 新增同样的 `cjk_face()`（独立实现）；`en.txt` 重复行改为提示；summary 记录 `cjk_wght` |
| `port/gx9/navv4/test_navv4_cjk.py` | **新增**：C1 可加载 / C2 结构 / C3 UTF-8+ID / C4 按字体覆盖 / C5 字重 ink 下限 |
| `port/gx9/navv4/build_navv4_local.sh`、`build_navv4.sh` | 打完语言包后调用 `test_navv4_cjk.py`（`--lang-max 65536`） |
| `port/gx9/nova_ui/i18n_pack.c` | **未改**（验证过与基线一致） |
| `port/gx9/cjk/mklang.py` | **未改**（验证过与基线一致） |

patch：`patches/gx9-nova-menu/0009-cjk-font-weight.patch`（必需）、`0010-cjk-regression-test.patch`（防回归）。

---

## 5. 验证

### 5.1 逐字形独立校验

```
TOTAL glyph comparisons 343, mismatches 0 -> ALL EQUAL
RLE round-trip 343/343 bytes identical
```

### 5.2 回归测试双向

| 输入 | 结果 |
|---|---|
| 修复后包 `NOVALANG.BIN` | `PASS: 79 strings, 343 glyphs, every assertion holds` |
| 修复前上机包 `card-n12-lut/NOVALANG.BIN` | **`FAILED: 7 assertion(s)`**（F_XS .444 / F_SM .387 / F_MD .344 / F_LG .273 / F_ROW .292 + 「pin 的 wght=100」两条） |

说明测试不是形式主义：它确实会把这次回归抓出来。

### 5.3 构建

- `FAST=1` 与全量 `build_navv4_local.sh` 均通过。全量里 unicorn 页面套件真的把新包画上了屏：
  `P5`（页 1–9）与 `V7`（navv5 六页）逐页 `[PASS] … the pack changes the picture`，
  标题带与每一行的标签带都因语言包而重绘。
- 产物载荷 **231,248 B / `88bac8f7…`**，与 12-10 上机验证的卡逐字节相同 → 修复未触碰载荷逻辑。
- `OSDOFF` 套件在副本里 SKIP：`out/ramdump/A1-liveview.BIN`、`out/loader_gx9.bin` 是未发布的硬件 dump，副本没有（与基线脚本行为一致）。

### 5.4 数值对照

| 字体 | 字号 | w100（坏） | w300（修） | 12-08 正常 | 提升 |
|---|---|---|---|---|---|
| F_XS | 13 | 0.490 | **0.545** | 0.556 | +11% |
| F_SM | 16 | 0.433 | **0.480** | 0.543 | +11% |
| F_MD | 20 | 0.353 | **0.408** | 0.470 | +16% |
| F_LG | 27 | 0.321 | **0.381** | 0.454 | +19% |
| F_ROW | 24 | 0.343 | **0.419** | 0.460 | +22% |

---

## 6. 产物与 SHA-256

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `out/font-w300/NOVALANG.BIN` | 61,540 B（block 61,488） | `2a81ba206efcf5102157334c02ee2a3f5bf8000d0f3e8bce6d7e1baf2453cbd2` |
| `out/card-n12-lut-cjk-2026-12-11/` | 5 文件 | 载荷 `88bac8f7…` + 新 `NOVALANG.BIN` `2a81ba20…`（可直接拷卡） |
| `out/font-w300/0009-cjk-font-weight.patch` | 7,240 B | 必需补丁 |
| `out/font-w300/0010-cjk-regression-test.patch` | 17,088 B | 防回归补丁 |
| 载荷 `GX9LDR.BIN`（不变） | 231,248 B | `88bac8f77471b15a61b157efdabeb713e6899c34fc377f5b16236a4b13e4f41e` |
| 修复前语言包（对照） | 53,360 B | `72400a95057851c3c13466f6b3d4e70d0d037bc70054d13b45e1e6460d4e9527` |

---

## 7. 已排除 / 未排除

### 已排除（离线可证）

1. 编码（UTF-8/GBK）错误 —— 文本表逐条等于 `zh.txt`，id 重算一致
2. 字形索引 / 码点错位 —— 343/343 逐字段全等
3. 缺字回退成 `?` / 方块 —— 所有被绘制字体 pack 覆盖完整
4. 包结构损坏 / 越界 —— id 升序唯一、offset 合法、RLE 全可解
5. 语言包超限被拒 —— 61,488 ≤ 65,536，余 4,048 B
6. 修复影响载荷 —— 重建载荷 `88bac8f7…` 不变

### 未排除（必须真机）

1. **wght=300 的实际观感**：数值上比 100 好 11–22%，但比 12-08 的 ≈450–500 略细。LCD 对比度低时可能仍觉淡。
2. **13 px F_XS（预览卡 caption）中文可读性**：13 px 汉字本就紧。
3. **`bx/by` 随字重 0–1 px 的基线/行距**：需看真机是否与拉丁混排时偏下。

### 上机判据（按顺序）

1. 只把 `NOVALANG.BIN` 覆盖到卡根（`GX9LDR.BIN`/`NOVAHOLD.CFG`/`NOVAUI.CFG`/`NOVALUTS.BIN` 全部不动）。
2. 进 NOVA 菜单 → 「界面 / 语言 / 菜单样式 / S9 菜单辅助线 / 强调色」应笔画齐全，无缺横、无空白块。
3. 翻到第 1–5 页 → 标题（F_LG）与行标签（F_ROW）清晰、行内不重叠。
4. 打开预览卡片 → 底部小字（F_XS）与帮助文字（F_SM）无整字缺失。
5. 若仍偏淡 → 记录现象；改 `NOVA_CJK_WGHT=400` 并把 `i18n_pack.c` 的 `LANG_MAX` 提到 ≥72 KiB 后**重编载荷**再上机。不要直接跳到 500+（`LANG_MAX` 撑不住）。

---

## 8. 复现命令

```bash
# 生成 wght=300 的语言包（打完 0009 patch 之后）
cd <兄弟工作树>/port/gx9/cjk
NOVA_CJK_FONT="<兄弟工作树>/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
NOVA_CJK_WGHT=300 \
python mklang.py ../navv4/out/NOVALANG.BIN
# 期望：block 61488 B, fits (4048 B spare), file 61540 B

# 逐字形校验
NOVA_CJK_FONT="…/NotoSansSC-VF.ttf" NOVA_CJK_WGHT=300 \
python verify_glyphs.py ../navv4/out/NOVALANG.BIN /tmp/verify.json
# 期望：343/343 ALL EQUAL

# 回归测试
cd ../navv4
NOVA_CJK_FONT="…/NotoSansSC-VF.ttf" NOVA_CJK_WGHT=300 \
python test_navv4_cjk.py --pack out/NOVALANG.BIN --lang-max 65536
# 期望：PASS
```

未打 patch 的树无法用 `NOVA_CJK_WGHT`；此时直接用 `out/font-w300/NOVALANG.BIN` 上机即可。

---

## 9. 相关文件

- 交付说明与上机步骤：`out/font-w300/README.md`
- 对照图：`out/font-w300/side-by-side-menu-w100-vs-w300.png`（推荐）、`side-by-side-w100-vs-w300.png`
- 逐字形校验：`out/font-w300/verify-glyphs-w300.json`
- 历史状态：`PROGRESS.md` §16
- 构建副本（临时，已清理；按 §8 的复现命令可重建）
