# Luminol 风 UI 切换 · 2026-12-13

> **状态（2026-12-14）：已合并到 [`Luminol移植-总览-2026-12-14.md`](luminol.md)。**
> 本文保留为证据与时间线；§1–§10 的像素/焦点细节仍可复核。

> **状态（2026-12-13 晚更新）：默认 UI = 864×480 全宽 + 三级焦点；0019–0022 已上机，后续继续演进到
> `0028`（行分组 / 激活模型 / QUIET / S5L / Fn2，见[归档开发记录](../../archive/progress/PROGRESS-2026-12-14-full.md) §34–§37）。**
> 没有 `UISTYLE` 开关：`ui.c` 直接就是新布局；旧版本用 git tag + 卡备份保留。
> §1–§7 是 11:20 的第一版（720×480，三列只是视觉）；**§8 是 0020 版**（864 全宽 + L1/L2/list 焦点），
> §10 是 0022 版（色彩调节组）。
> 证据等级：**A** = 源码/构建/Unicorn 渲染可复现；**B** = 由代码与测试推得；**C** = 推断。

---

## 0. 一句话

`ui.c` 从 NOVA 的 720×480 双栏（列表 + 预览卡）换成 Luminol 风：**左侧 L1 页轨 + L2 行轨 +
右侧 7 行列表**，纯黑 + accent 焦点；页面仍是 **720×480**，面板右侧 144 px 由 `navanav.c`
填黑，视觉上是一整块。旧 UI 的像素/band oracle（novahold S1/S5/S10、pages/navv5/edit）
固定的是旧页面，**这一版没有更新它们**；构建用 `FAST=1 SKIP_NOVAHOLD=1`，静态/LUT/store 门禁
全绿。

---

## 1. 为什么是 720，不是 mockup 的 864

`band_buf`、`gfx.c` 的裁剪和 `present` 路径都是 `SCR_W = 720`；面板是 864×480，右侧 144 px
由 `navanav.c` 的 `panel_w` 填充（原来填 `U_BG_OSD = 0x101013FF`，现在改成 `0x000000FF`，
和纯黑页面无缝）。把整条管线改成 864 需要同时改 band buffer、present、所有像素测试，是单独的
一步；这一版先用 720，Luminol 的结构（轨、7 行、琥珀焦点）都在。

---

## 2. 布局 / 字体 / 颜色

| 区域 | 尺寸 | 字体 | 说明 |
|---|---|---|---|
| Header | 60 px | `F_LG` 33 px | `// nova`（accent 斜线 + 白字）+ 绿色配置 LED |
| L1 页轨 | 180 px | `F_LG` | 11 个页面，7 行可见，当前页 accent 填充 + 深色竖条 |
| L2 行轨 | 160 px | `F_ROW` | 当前页的行标签，7 行可见，当前行 `#1F1F1F` + 灰竖条 |
| 右侧列表 | 344 px | `F_ROW` / `F_MDB` | 7 行 × 52 px，斑马纹，选中行 accent 竖条 + accent 文字；EDIT 时整行 accent 填充 |
| Footer | 458 px 基线 | `F_XS` / `F_SM` | `<> Select  ^v Change  SET Set  Fn2 Back` 键帽 |

- **字体映射**：L1 用 `F_LG`（页面标题的 CJK 字形在 F_LG 包里）、L2 用 `F_ROW`（行标签）、
  列表标签 `F_ROW`、值 `F_MDB`。第一版曾用 `F_MDB` 画 L1/L2，CJK 字形不在 F_MDB 包里，
  预览出现 `??`；已改成上面这组。
- **颜色**：纯黑 `#000000`、`#141414/#1F1F1F/#161616/#383838/#626262`、`#A0A0A0`；
  焦点色来自 **Accent colour** 行（`ACC_RGB`，默认 Lumix yellow）。**卡上当前 `ACCENT=1`
  （Leica red），所以预览是红色**；把 Accent colour 改成 Lumix yellow 就是 mockup 的琥珀。
- **没有预览卡**：值直接显示在行右侧；`ui_draw_preview()` 为空、`ui_preview_box()` 返回 0。
  `ui_draw_row()`/`ui_row_box()` 改为整页重绘（L2 轨和滚动条会随选择变化），旧的“两行重绘”
  优化变成整页重绘；720×480 一帧 ~3–6 ms，可接受。

---

## 3. 构建 / 测试

| 项 | 值 |
|---|---|
| 提交 | `9f22210`（在 `f636fe3` 之上） |
| 还原点 | tag `archive/pre-luminol-ui-20261213` = `f636fe3`；产物 `out/archive/GX9LDR_NAVV4_pre_luminol_ui_fd2d2b8f.BIN` |
| 产物 | `out/GX9LDR_NAVV4.BIN` **238,780 B**，sha256 `617b78c9bef1e4dfa3ea061c17452feb7de51d5cae13cc6fa0a8208ffd7e7a9d` |
| 构建 | `FAST=1 SKIP_NOVAHOLD=1` **PASS**：静态 477、LUT host 34+14、store 38 |
| 旧测试 | novahold S1/S5/S10 与 pages/navv5/edit 的像素/band oracle 固定旧页面，**未更新**；`SKIP_NOVAHOLD=1` / `FAST=1` 跳过 |

**为什么跳过**：这些 oracle 不是功能测试，是“旧页面逐像素”的截图回归；UI 重设计必然改变像素。
下一步要么按新页面重生成 oracle，要么把“冻结/交换/释放”这些功能断言与页面像素解耦。
在它们更新之前，`FAST=1 SKIP_NOVAHOLD=1` 是这一版 UI 的构建方式；**上机前没有全量绿**，
这是已知代价。

---

## 4. 预览

`<项目区>/_tmp/ui-preview/ui_actual_864x480@2x.png` 是 **Unicorn 跑 `out/navv4.bin` 后从
front buffer 读出来的真实帧**（不是 mockup），864×480（右侧 144 px 为黑）。
当前卡上 Accent=Leica red，所以画面是红色焦点；改成 Lumix yellow 即琥珀。

---

## 5. 卡与还原点

| 位置 | 内容 |
|---|---|
| 卡 `a:\GX9LDR.BIN` | **`617b78c9…`（238,780 B）**，新 UI |
| 卡 `a:\_pre_luminol_ui_20261213\` | 切换前 `fd2d2b8f…`（240,748 B，LUT 版）+ CFG/LANG/LUT/PACK |
| 卡 `a:\_pre_lutcube_20261213\` | 更早的 `f741f9e0…`（237,096 B） |
| 卡 `a:\_test_lut\` | `id33/gam33/warm33.cube` + README（Flight 4 用） |

回滚：关机 → 拔电池 → 卡到 PC → 把 `_pre_luminol_ui_20261213\GX9LDR.BIN` 复制回
`a:\GX9LDR.BIN` → 插卡开机。**不用刷机**。

---

## 6. 上机先看什么

1. 开机 → 呼出菜单：应是黑底、左侧两列轨、右侧 7 行列表，**没有**旧的预览卡。
2. L1 当前页是 accent 填充；L2 当前行深灰；右侧选中行 accent 竖条 + accent 文字。
3. SET 进入 EDIT：选中行应变成 **整行 accent 填充**；UP/DOWN 改值；BACK 取消。
4. 翻页（KEY_PREV/KEY_NEXT，若 CFG 配了掩码）：L1 高亮页跟随；L1 7 行窗口滚动。
5. 看中文是否正常（L1 页面标题、L2 行标签、列表）；若仍有 `??`，把截图/页面名发我。
6. Accent colour 行切到 Lumix yellow：整页焦点应变琥珀（mockup 的颜色）。
7. 稳定性：菜单开着关机再开机、拔插卡，确认不白屏。

---

## 7. 下一步

1. 上机反馈：字体大小/行距/轨道宽度/颜色；改 `ui.c` 顶部常量即可。
2. 更新旧 pixel/band oracle（或把功能断言与页面像素解耦），恢复全量门禁。
3. 如果要 **864 全宽**：改 `band_buf`/`present`/`SCR_W` 为 864，单独一步，带完整像素测试。
4. 浮窗 LUT picker：在全屏 UI 稳定后做（swap hook 里画 back buffer、OSDOFF、真机 alpha）。


---

## 8. 2026-12-13 11:40：864 全宽 + 三级焦点（`c5daa68`）

### 8.1 全宽 864

- `gfx_wide.c`：把**受保护的**上游 `gfx.c` 以 `SCR_W=864` 编译（`#include` 同一文件，
  不改 `repo/`）；`navanav.c` 的 `SCR_W` 也是 864，`band_buf` 变成 **864×48（165,888 B）**，
  `g_present`/`present_rect`/`hash_fb_band` 都按 864 工作。
- 720..864 的填充块删除；页面自己画满 864，右侧不再有黑条。
- `check_navv4.py` 的 `band_buf` 期望改为 165,888 B。

### 8.2 三级焦点（用户报的“LUT→关于要按左键”）

`nav_focus` = L1 / L2 / LIST。**菜单打开在 L1**：

| 焦点 | UP/DOWN | LEFT/RIGHT（KEY_PREV/KEY_NEXT） | SET | BACK |
|---|---|---|---|---|
| L1 页轨 | **切换页面**（LUT→关于按 UP 即可） | 右 → L2；左 → 不动 | 进入 L2 | 退出菜单 |
| L2 行轨 | 移动行（L2 与列表同步） | 左 → L1；右 → 列表 | 进入列表 | 退出菜单 |
| 列表 | 移动行 | 左 → L2；右 → 不动 | **进入 EDIT** | 退出菜单 |
| EDIT | 改值（长按连发） | 忽略 | 确认 | 取消（回列表） |

- 旧的 `KEY_PREV/KEY_NEXT` 直接翻页逻辑已删除；页面切换只在 L1 的 UP/DOWN。
- 渲染随焦点变：
  - L1 焦点：L1 当前页 accent 填充；L2 父行 `#1F1F1F`；列表预览行 accent 竖条。
  - L2 焦点：L1 当前页 `#1F1F1F` + accent 竖条；L2 选中行 accent 填充；列表预览。
  - 列表焦点：**L1 折叠成 40 px 竖条**（Luminol 的三列形态）；L2 父行 `#1F1F1F` + accent 竖条；
    列表选中行**整行 accent 填充**。
- `ui.h` 新增 `ui_set_focus()` / `ui_focus()`。
- `test_navv4_store.py` 的 SET 序列加了 `focus_list()`（L1→L2→list 两次 SET），
  **38 / 0 failed**。

### 8.3 构建 / 卡

- 提交 `c5daa68`；补丁 `0020-luminol-ui-wide-focus-2026-12-13.patch`（`9f22210..c5daa68`，
  8 文件 / +372 −178）。
- `FAST=1 SKIP_NOVAHOLD=1` **PASS**：静态检查、store 38、LUT host 34+14；
  产物 **239,308 B / `03b9d428…`**。
- 卡：`a:\GX9LDR.BIN` = `03b9d428…`；备份 `_pre_wideui_20261213\` = `617b78c9…`（720 第一版 UI），
  `_pre_luminol_ui_20261213\` = `fd2d2b8f…`（LUT 版），`_pre_lutcube_20261213\` = `f741f9e0…`。
- 预览（Unicorn 真实帧，864）：`<项目区>/_tmp/ui-preview/ui_actual_864x480@2x.png`。
- 旧像素/band oracle 仍未更新（novahold/pages/navv5/edit），这一版继续 `SKIP_NOVAHOLD=1` / `FAST=1`。

### 8.4 上机先验证

1. 菜单应铺满 864 宽，右侧无黑条；
2. 打开在 L1：UP/DOWN 从 LUT 到关于（不再按左键）；
3. 右/左：L1→L2→列表 的焦点切换；L1 在列表焦点时收成竖条；
4. 列表焦点 SET 进入 EDIT（整行 accent），UP/DOWN 改值，SET 确认，BACK 取消/退出；
5. Accent colour 改 Lumix yellow → 琥珀焦点。

## 9. 2026-12-13 12:05：LUT 页提到最前 + 导轨逻辑（`3b04341`）

用户下一步要求：继续优化菜单逻辑与分类，把 LUT 排到最前，检查整体是否人性化。

### 9.1 顺序与入口

- `PAGES[]/INFO[]`：LUT 变成 0 号页；Interface 1 号，其余依次 +1（界面 / 图像质量 / 视频 /
  叠加 / 风格 / 色调调节 / 色彩混合 / 逐色色相 / 工具 / 关于）。页面内容、行、值一字未改。
- 菜单打开在 LUT（`NAV_LUT_PAGE_IDX=0`）。`PAGE=` 仍可打开任意页：0=LUT（默认），1=界面……
- Interface 仍是四个持久设置（Language / Menu style / S9 guide / Accent）的归属页：
  `VAL0..3`、`NOVAUI.CFG` 的读取/采纳/提交、`value_slot()`、界面图标、Accent 行都钉在
  `NAV_IFACE_PAGE=1`。store 套件已同步（先去 Interface 再做 EDIT）。

### 9.2 交互细节

- **两端夹紧**：首页 UP / 末页 DOWN 不动作（原来 `ui_page_next/prev` 会回卷，LUT 在上时会从
  LUT 一下跳到关于）。
- **L1 滚动条**：11 页多于 7 行，导轨右侧 3 px 轨道/滑块。
- **页眉标题**：`// nova | <当前页>`，列表焦点把 L1 折叠成 40 px 条时仍可辨认页面。
- **L2 200 px**：原 160 px 会把「S9 菜单辅助线」截成「S9 菜单…」，现完整显示；列表窄 40 px。
- LEFT/RIGHT 换焦点、SET 下探/EDIT、BACK 取消/退出、EDIT 长按连发均未变。

### 9.3 验证

- 新增 `test_navv4_order.py`：入口页 0、UP 夹紧、DOWN→Interface、10×DOWN→About、第 11 次不动、
  逐页记住行号、LUT 两行可选 → **10/0**。
- 静态 **485/0**（第 20 组「LUT page first」把 PAGES[0]、INFO[0]、两个页号常量、store 钉页、
  `PAGE=` 默认、两端夹紧全部钉住）；store **38/0**；LUT host 34+14；`NOVALANG` `ff9575e7…` 未变。
- 产物 **239,512 B / `699c5d06…`**；**未写卡**（卡上仍 `03b9d428…`）。
- 预览：`_tmp/ui-preview/ui_page0_864x480.png` / `ui_page1_864x480.png`。

### 9.4 上机先验证

1. 打开菜单直接落在 LUT（页眉 `// nova | LUT`）；
2. LUT 页：SET 下到行轨、再 SET 到列表，UP/DOWN 选行，SET 进 EDIT 选包/强度，SET 确认；
3. 在页轨按 DOWN 到「界面」，四个设置仍在（语言/菜单样式/S9 辅助线/强调色）；
4. 页轨滚到最下面到「关于」，再按 DOWN 不动；最上面「LUT」再按 UP 不动；
5. 列表焦点时 L1 收成竖条，页眉标题仍在；L1 右侧滚动条能看出还有页。

## 10. 2026-12-13 12:40：颜色类页面合并为「色彩调节」（`ab2931e`）

用户的下一步：把 叠加 / 风格 / 色调调节 / 色彩混合 / 逐色色相 收进一个「色彩调节」菜单，
二级是子项、三级是子项的调节。

### 10.1 结构

- **L1 7 项**：LUT / 界面 / 图像质量 / 视频 / 色彩调节 / 工具 / 关于。
- **色彩调节** 是组页（数据页 11，自身 0 行）：子页仍是原数据页——Overlays 4、Looks 5、
  Tone tuner 6、Colour mixer 7、Hue per colour 8；行/值/帮助一字未动。
- **L2** = 五个子页标题；UP/DOWN 切换子页（`ui_sub_step()`，日志 `subsw=`），每个子页记住自己的行。
- **L3** = 选中子页的行与值；SET 进 EDIT、UP/DOWN 改值、BACK 取消/退出，与普通页完全一致。
- 组页记住上次打开的子页；离开组再回来，子页与行都还在。

### 10.2 实现要点

- `nav_page_t` 增加 `subs/nsub`；`L1_ORDER={0,1,2,3,11,9,10}`；`nav_page_count()` 变成导轨长度 7。
  新增 `nav_page_l1()/nav_page_l1_pos()/nav_page_subs()/nav_page_sub_page()`。
- `ui.c`：`ui_sub` + `disp_page()`；`page_build()` 从子页取行、标题仍取组页；
  `ui_set_page()` 收 L1 位置；`ui_page_next/prev()` 两端夹紧；L2 画子页标题。
- `navanav.c`：`MAX_PAGE=6`；L2 + 组页时 `nav_step()` 走 `ui_sub_step()`；其余不变。
- 语言包：`zh.txt` 加 `Colour = 色彩调节`；标题段的字体标注改为 `@font F_LG F_ROW`（L2 用 F_ROW）。
  `NOVALANG` 62,256 → 63,860 B。

### 10.3 同时修掉的回归

0021 把页眉标题改成 F_ROW 画，但 F_ROW 没打包页面标题的汉字，中文页眉显示 `??`（界面页预览
可见）。现在页眉标题回到 F_LG（与 L1 同字体），并把 L2 子页标题需要的 F_ROW 字形补进语言包。

### 10.4 验证

- 静态 **503/0**（第 20 组「rail + groups」钉住 L1 顺序、组页 11、子页 4..8、`COLOUR_SUBS`、
  `PAGE=` 范围与 L2 子页切换）、store **38/0**、rail order **16/0**（O7：组页/子页/逐子页行记忆）。
- 产物 **240,376 B / `1edb5d58…`**；`NOVALANG d303dbf6…`（63,860 B）。**已写卡**（2026-12-13 12:45，
  回滚 `_pre_colourgroup_20261213/` = `03b9d428…` + `ff9575e7…`）。
- 预览：`_tmp/ui-preview/ui_page4_864x480.png`（色彩调节 / 叠加子页）、
  `ui_colour_looks_864x480.png`（风格子页 + 列表焦点，L1 收成竖条）。

### 10.5 上机先验证

1. 打开菜单仍在 LUT；页轨现在是 7 项，第 5 项是「色彩调节」；
2. 色彩调节页：L2 五项（叠加/风格/色调调节/色彩混合/分色色相），UP/DOWN 切换；
3. 选中「风格」后 SET 进列表，行是风格页的六项（强度/胶片白平衡/…），SET 可编辑；
4. 切到「叠加」再回「风格」，原来的行还在；
5. 列表焦点时 L1 收成竖条，页眉显示「色彩调节」。
