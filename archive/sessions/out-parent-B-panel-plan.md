# B 后续项评估：curve_panel / mixer_panel 移植

> 2026-12-09 · 主会话 · 目标：navv5 页面已有列表/步进值，但 Looks / Tone tuner / Colour mixer 的
> 右侧面板（曲线、混色条）没有移植。评估两条路线与依赖。

## 结论

**面板不是纯 UI 工作。** 上游 `curve_panel` / `mixer_panel` 直接读 NOVA 的 look/tone/mixer 数据模型：

| 上游函数 | 依赖 | navv4 现状 |
|---|---|---|
| `pages.c:35 curve_panel` | `cfg.look`、`look_get()`、`tone_active()`、`cfg.t_*`、`look_curve_y()`、`preview_look` | **全部没有**（navv4 没移植 feat.c 的 look 引擎） |
| `pages.c:120 mixer_panel` | `cfg.cm_s0`、`cfg.cm_h0`、`BANDCOL[]` | **没有** |
| `feat.c:88 look_curve_y` | `rec_standard`、`look_get`、`rec_blend`、`knots_at`、`film_tab` | **没有** |

navv4 的 `ui.c:149` 明确 `PG.side = 0`；`nav_row`（`nav_pages_v4.c:211`）只有
`label / help / n / cur / v[]`，没有 side/panel 字段；`preview()` 只画
“图标 + 大值 + 5 项值窗口 + 换行帮助 + caption”。

## 路线 1：完整移植（上游语义，工作量大）

1. 把上游 `feat.c` 的 look/tone/mixer 数据模型搬进来：
   - `struct look`、`look_get()`、`rec_decode/rec_blend/knots_at`、`cfg.t_*`、`cfg.cm_*`；
   - `look_curve_y()`（含 `preview_look` 逻辑）与 `tone_active()`。
2. `nav_row` 加 `side` 字段（或 `nav_page_t` 加 `panel` 枚举），`ui.c` 的 `page_build()` 设置 `PG.side`。
3. 移植 `curve_panel` / `mixer_panel` 的绘制（`g_*` API 与上游一致，可直接搬）。
4. 数据来源问题：这些值目前只是页面模型里的字符串（`nav_pages_v4.c` 的 `cur` 固定），
   要让曲线/条随“选中行的值”变化，得先把行值接到数据模型（与 C 的“值写相机”同源问题）。
5. 工作量：feat.c 相关约 800–1200 行 + ui.c 面板约 150 行 + 测试；风险中高（绘制在冻结帧上，需像素 oracle）。

## 路线 2：显示版面板（小工程，视觉接近但不真实）

- 不移植 look 引擎；面板只画“当前选中值的静态形状”：
  - Tone tuner：用 5 个 `t_*` 值（来自页面值）画一条 S 曲线；
  - Colour mixer / Hue：用 8 条 bar（值来自页面值）；
  - Looks：画一条中性曲线 + 当前名称。
- 改动：`nav_row` 加 `panel` 枚举 + `ui.c` 画面板（约 120 行）；
- 优点：不动 feat.c、不碰相机；缺点：与上游“真实 LUT/相机曲线”不同，容易误导。
- 若走这条，必须在 UI 上标“preview only”（或干脆不画，保持列表）。

## 建议

- **短期**：保持现状（列表 + 步进值），不画面板；上游面板依赖的 look 引擎属于“值真正生效”的同一层，
  与 C 的 setter 表一起做才自洽。
- **中期**：先做 C 的“行 → setter”表与真机单字段 diff，确认行值与相机状态的关系；
  再决定面板是否接真实数据。
- **如果只想要视觉完整**：走路线 2，但明确标注 preview-only，且单独一轮做像素 oracle。

## 真机影响

面板绘制发生在冻结帧上，和现有页面绘制同一路径；不需要额外真机准备，
但新增绘制必须过 `test_navv5_pages` 的像素 oracle（当前只覆盖列表/值/帮助，不覆盖 side 面板）。
