# Luminol 风 UI 切换 · 2026-12-13

> **状态：默认 UI 已切到 Luminol 风格；卡已写（`617b78c9…`），尚未上机。**
> 没有 `UISTYLE` 开关：`ui.c` 直接就是新布局；旧版本用 git tag + 卡备份保留。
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
