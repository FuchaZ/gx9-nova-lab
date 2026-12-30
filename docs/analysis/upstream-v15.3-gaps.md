# 上游 NOVA GX9 v15.3 差异与移植评估

> 状态：**参考**（只读分析；2026-12-22）。未修改 `gx9-studio/`、`gx9-win/`、`gx9-mac/` 源码，未提交 git。
> 后续：`gx9-win` 已升级到 1.5.0，`gx9-mac` 已重做为 1.5.0 并取回顶层；本文中关于 `gx9-mac` 仍 1.3.1 的描述已过时，仅作历史参考。
> 对照对象：上游 `xwx-maker/nova` 的 `nova-gx9` 分支 tag **`nova-gx9-v15.3`**（commit `074a826f855f77fe739f6a0c54870b889b139ec4`，
> 2026-12-22）相对 **`nova-gx9-v15.2`**（commit `9e1b6155a630f0c36e3f5d5118463e6537a4b3a4`，2026-12-19）的差异；
> 本地为 `feat/v15.2-port` 的 `gx9-studio/src`（重建基线 `GX9LDR.BIN` 118,372 B / `26f1ac35…`）、`gx9-win/` v1.4.0、
> `gx9-mac/` v1.3.1（尚未同步 1.4.0）。
> 证据口径：上游行为均为 tag 源码直读（外部参考，非真机）；本地体积/符号为临时目录用 `arm-none-eabi-gcc` 14.2 重建复验（A）；
> 所有功能在 GX9 真机上的效果**未验证（待真机）**。接口、地址与现有本地记录见
> [`nova-gx9.md`](nova-gx9.md)、[`lut-float-nova-gx9.md`](lut-float-nova-gx9.md)、[`../status.md`](../status.md)、
> [`../operations/build.md`](../operations/build.md)。

## 0. 结论速览

上游 v15.3 是一次大版本（40 个文件，+3,867 / −553 行；`GX9LDR.BIN` 147,248 B，BSS 381,488 B，余量 27.7 KiB），
主题是**取景直达交互（控制中心/双面板/三边手势）、菜单与主页重构、全局质感+冷边与按卷调整、构图线与水平仪补帧、
屏显校色实拍对照、日版 GX7MK3**。它**没有**改加载链、trampoline（仍 11 个）、`gx9_cube.c`、`gx9_grade.*`、`gx9_grain.*`、
`gx9_isp.*`、`gx9_edge.h` 或固件补丁站点（`sdk/gx9.h` 只新增 2 个 AE 偏移常量）。

### 0.1 Top 可移植项（按收益/风险排序）

| 优先级 | 上游项 | 估算增量 | 建议 |
|---|---|---|---|
| **P0** | M 档实时 EV 修复（`GX9_AE_EV3_OFF`/`GX9_AE_SV_OFF` + `gx9_oem_manual_ev` + `sample_grain_exposure` 参数次序修正） | 代码 <0.5 KB，BSS 0，无新跳板 | **强烈推荐**：修的是实际 BUG（本地 v15.2 仍传反 BV/SV） |
| **P0** | 双波轮解码修复（`gx9_read_dials`）+ 前轮调值/后轮切行 + 色彩分级波轮轴向 | 代码 ~0.3–0.6 KB；BSS 0（诊断快照可省 192 B） | **推荐**：修的是实际 BUG；需适配本地自研页面路由与 `test_host` |
| **P1** | 质感全局生效 + 调整按卷独立 + 暗角移入质感 + 新增「冷边」 | BSS +48 B（`g_tex/g_tex_io`）；代码 ~2 KB | **推荐**：调色工作流核心改进；需谨慎做 GX9CFG 第 3 块迁移并保留本地光晕 |
| **P1** | 构图线（5 种）+ 拍摄辅助/构图线子菜单 | BSS <100 B；代码 ~2–3 KB | **推荐**：独立、低风险；NOVAUI 补 1 个缺字「割」 |
| **P1** | 水平仪 8 ms 轮询 + 轴向脏矩形局部补帧（含 HUD 画布 rx/rw 重构） | 代码 ~1.5–2 KB；BSS 少量 | **推荐**：响应/帧率提升；需融合本地 2-bit/UTF-8 HUD 自研 |
| P2 | 控制中心 3×3 + 长按 `DISP` 双面板 + 48 px 内收+HUD 隐藏 + 三边跟手手势 | BSS ~250–300 B；代码 ~6–8 KB | **可选/需决策**：交互大升级；必须先重排事件常量并定浮窗/手势优先级 |
| P2 | 系统页 SD 容量环（`gx9_space.h` + 彩色环） | BSS 0；栈 288 B；代码 ~1.5 KB | **可选**：不依赖其他项，5 个新固件地址需签名校验 |
| P2 | 菜单/主页结构重组（显示移入系统、辅助独立页、首页 6 卡/更名） | 代码中–大；BSS 小 | **选择性**：保留本地纯 LUT 首页与工具页流程，只取结构性改进 |
| 暂缓 | 屏显校色 WYSIWYG + 最近实拍 JPEG 缩略图对照（`gx9_thumb/recent/cal_photo`） | BSS **+28,816 B**；代码 ~3–4 KB | **暂缓**：BSS 最大代价 + 多固件地址/SD I/O/按键交叉；除非明确需要实拍对照 |
| 不采纳 | 上游 4-bit NOVAUI.BIN（218,020 B）与 `NOVAUI_MAX_SZ` 228 KiB | 盲抄 +12,288 B BSS | **保持本地 MiSans 2-bit NOVAUI（135,022 B）**；只按需重建补字 |
| 已具备 | DC-GX7MK3 支持 | — | 本地 `gx9_model.h` 已等价；可补 `test_model.c` 单测 |
| 不搬 | 上游 `check.sh` 的作者本机路径、README/版本宣传文案 | — | 只参考其新增测试，不照抄 |

### 0.2 三条关键结论

1. **纯代码修复最值得先做**：`gx9_live.h` + `sdk/gx9.h` 的两处小改（M 档 EV、双波轮）几乎零内存成本，且上游 v15.3 顺带修了
   本地仍存在的 `sample_grain_exposure` 参数传反问题。
2. **不要整包照搬上游 v15.3**：上游把 `NOVAUI_MAX_SZ` 提高到 228 KiB（+12,288 B BSS）并新增 28.8 KB 校色照片池；
   本地已有纯自定义 LUT、浮窗 v2、2-bit MiSans 字库与中文回退，整包搬运会在交互、配置和 UI 上与本项目自研冲突。
3. **选择性移植后的预算充足**：本地 `__bss_end=0x047c86f0`，距 `0x047df000` 余 **92,432 B**（距 `0x047e0000` 96,528 B）。
   按 P0+P1 约 +0.1–0.3 KB BSS、+6–9 KB image；即使做到控制中心/手势（不含照片池与 NOVAUI 上限），
   BSS 余量仍在 ~91 KB 以上，image 约 133–137 KB（link cap 224 KiB）。

---

## 1. 上游 v15.3 发布与改动范围

### 1.1 发布元数据与资产

- Release：`NOVA GX9 v15.3`（tag `nova-gx9-v15.3`，commit `074a826f855f77fe739f6a0c54870b889b139ec4`，
  GitHub 发布时间 2026-12-21T16:25:01Z；tag 时间 2026-12-22 00:19:54 +0800）。
- 适用：DC-GX9 / 日版 DC-GX7MK3（`MC282`，官方 v1.5 / `0x0151`）；`GX9__V15.bin` 仍沿用 v9.0 的修改版引导固件。

| 上游 v15.3 资产 | 大小 | SHA-256 | 说明 |
|---|---:|---|---|
| `GX9LDR.BIN` | 147,248 B | `ad4f4226fb5ad1b9f0cf07fbfe1c98e49400dad5a68716bfc55de405c31fb960` | 必更；Zero-FPU，BSS 381,488 B，余量 27.7 KiB |
| `NOVAUI.BIN` | 218,020 B | `74d6229a4e230efc5721dc2df0a1253f33384c4de22be455e71805a9bf9d9f23` | 4-bit 单一大字库 513 字 + 图标/胶卷罐/水印包（v15.2 为 218,680 B / `bcd0232b…`） |
| `NOVALUTS.BIN` | 721,120 B | `bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8` | 与 v15.2 相同（本项目不使用内置 LUT 包） |
| `NOVAX9-Studio-v15.3-SDCard.zip` | 650,169 B | `8b6bc05a4d12b2d096c80122529505237240f3e64644586096243de359a9a606` | 一键包 |

上游 v15.2 对照：`GX9LDR.BIN` 126,848 B / `ea3e5e41…`；`NOVAUI.BIN` 218,680 B / `bcd0232b…`；
`NOVALUTS.BIN` 同上；`NOVAX9-Studio-v15.2-SDCard.zip` 632,674 B / `04ebab9e…`。

### 1.2 提交与文件范围

v15.2 → v15.3 只有一个压缩提交（`074a826`：Release NOVA GX9 v15.3）。`git diff --stat` 共 40 个文件、+3,867/−553 行：

| 文件 | 变更 | 说明 |
|---|---|---|
| `gx9-studio/src/gx9_ctrl.h` | 新增 704 行 | 控制中心 3×3、手势状态机、命中测试、UI 渲染（`GX9_CTRL_UI_IMPL`） |
| `gx9-studio/src/gx9_recent.h` | 新增 61 行 | `DCIM` 最近 JPEG 缩略图查找/读取 |
| `gx9-studio/src/gx9_space.h` | 新增 89 行 | SD 卡剩余/总容量（5 个固件函数 + 签名校验） |
| `gx9-studio/src/gx9_thumb.h` | 新增 97 行 | 有界 160×120 4:2:2 baseline JPEG 缩略图解码器 |
| `gx9-studio/src/gx9_ldr.c` | +1,474/−194 | 配置第 3 块、事件/路由、控制中心/手势、HUD 补帧、校色、系统页等 |
| `gx9-studio/src/gx9_ui.c` | +699/−282 | 主页/质感/调整/显示/辅助/构图线/系统/校色页与控制中心渲染 |
| `gx9-studio/src/gx9_ui.h` | +27/−3 | `UI_PAGE_ASSIST/GRID`、`HUD_GRID_*`、`ft_scroll`、`hud_grid/cool_edge`、`sd_*`、`cal_photo`、PEEK_X 48、NOVAUI_MAX_SZ |
| `gx9-studio/src/gx9_hud.c/h` | +108/−7、+20 | 画布 rx/rw、构图线绘制、水平仪轴向矩形/局部渲染 API |
| `gx9-studio/src/gx9_post.c/h` | +59/−22、+6/−2 | `gx9_post_apply_vignette_ex_yuv`（冷边） |
| `gx9-studio/src/gx9_cal.h` | +14/−3 | `gx9_cal_photo_t`（28,816 B）、`CAL_PHOTO_MAX_*`、`cal.photo`、版本串 `v15.3` |
| `gx9-studio/src/gx9_live.h` | +19/−6 | `gx9_scene_ev` 范围、`gx9_oem_manual_ev`、`gx9_read_dials` 重写 |
| `gx9-studio/src/gx9_lcd.h` | +3/−5 | 校色 WYSIWYG 的 `lcd_begin/lcd_control` 语义 |
| `gx9-studio/src/gx9_model.h` | +6 | 日版 GX7MK3 机型白名单（新文件） |
| `gx9-studio/sdk/gx9.h` | +2 | `GX9_AE_SV_OFF 0x003cu`、`GX9_AE_EV3_OFF 0x00c0u` |
| `gx9-studio/tools/*` | 多处 | 新增 `rc_config.py` 49、`route_rc2.py` 43、`test_rc.c` 77、`test_thumb.c` 14、`test_model.c` 7；`sim_ui.c` +105/−3；`test_host.c` +4/−1；`test_effects.c` 1 行；`check_v14.py` 1 行 |
| `gx9-studio/{cfg.sh,rc_test.sh,check.sh,build.sh}` | 小改/新增 | 测试脚本；`check.sh` 含作者本机固件路径 |
| `README.md`、`RELEASE_NOTES_v15.3.md`、图片、`SHA256SUMS.txt` | 文档/资产 | — |

**逐文件对照（上游改动 ↔ 本地 `gx9-studio/` 现状）**：

| 上游 v15.3 改动文件 | 本地对应现状 | 合并方式 |
|---|---|---|
| `src/gx9_ctrl.h`（新） | 无 | 新增文件；先做事件位重排与浮窗优先级，可选 P2 |
| `src/gx9_recent.h`（新） | 无（`gx9_catalog.h` 已有 `gx9_find/gx9_volume/ascii_fold`） | 随 #7 暂缓；读图借用 `g_band_buf`（需 `lock_scratch`） |
| `src/gx9_space.h`（新） | 无；sdk 已有 `gx9_st_card_present`/版本地址 | 可选 P2；5 个 FW 地址需签名校验 |
| `src/gx9_thumb.h`（新） | 无 | 随 #7 暂缓；可先做纯 host 解码测试 |
| `src/gx9_ldr.c` | 本地同名但大幅自研（纯 LUT、浮窗 v2、S5L 兼容、CFG_VER 11、目录扫描） | 逐 hunk 手工合并；**不可整文件覆盖** |
| `src/gx9_ui.c` | 本地同名且纯 LUT 自研（无 canister/胶片描述） | 逐函数挑选；保留本地首页/工具/校色/描述/字库回退 |
| `src/gx9_ui.h` | 本地 v15.2 + 纯 LUT 删减（PEEK_X 16、无 ASSIST/GRID、无 cool_edge/hud_grid） | 增量加字段/枚举/API；不要删本地已有字段 |
| `src/gx9_hud.c` / `.h` | 本地 v15.2 + 2-bit/UTF-8/中文 film whisper 回退 | 合并 `hud_cv_t rx/rw`、grid、level rect；保留本地字形/回退 |
| `src/gx9_post.c` / `.h` | 本地 v15.2 + CJK 水印回退 | 合并 `vignette_ex`/cool_edge；保留本地 CJK 回退 |
| `src/gx9_cal.h` | 本地 = v15.2（无 photo 字段） | 仅 #7 需要加 `gx9_cal_photo_t`/`photo`；版本串按本地发布策略 |
| `src/gx9_live.h` | 本地 = v15.2 | P0 直接移植（`scene_ev`/`oem_manual_ev`/`read_dials`） |
| `src/gx9_lcd.h` | 本地 = v15.2 | 与 #7 一起单列评估；不要顺手合并 |
| `src/gx9_model.h` | 本地已有等价白名单（带 null 保护） | 保留本地；可选补 `test_model.c` |
| `sdk/gx9.h` | 本地 = v15.2（仅差 2 个 AE 偏移） | 直接加 `GX9_AE_SV_OFF`/`GX9_AE_EV3_OFF` 两行 |
| `tools/test_rc.c`、`test_thumb.c`、`test_model.c`、`rc_config.py`、`route_rc2.py`、`sim_ui.c`、`test_host.c`、`test_effects.c`、`check_v14.py` | 本地测试集不同（`test_host/test_float/test_color/test_edge/test_effects/test_level/test_vfmt/test_catalog/sim_ui/emu_*`） | 参考并适配所选项；`rc_config.py` 需适配本地 `CFG_VER=11` 与光晕 |
| `cfg.sh`、`rc_test.sh`、`check.sh`、`build.sh` | 本地仅 `build.sh`（自动探测工具链/Python） | 参考新增测试命令；不采用上游作者本机路径/固定目录/`../../beforeNova` |
| `README.md`、`RELEASE_NOTES_v15.3.md`、`SHA256SUMS.txt`、`docs/gx9-studio/images/*`、`dist/*` | 本地有独立 README/发布链 | 不采用；本地发布按仓库 `docs/` 规范更新 |

**未改动**（对本地移植有利）：`gx9_tramp.S`、`novax9_ldr.ld`、`novax9_entry.S`、`gx9_cube.c/h`、`gx9_grade.c/h`、
`gx9_grain.c/h`、`gx9_isp.c/h`、`gx9_edge.h`、`gx9_catalog.h`、`gx9_shelf.c/h`、`gx9_color.h`、`gx9_diffuse.h`、
`gx9_level.h`、`gx9_burst.h`、`gx9_vfmt.h`、`gx9_hist.h`、`gx9_font.h`、`gx9_logo.h`、`gx9_groups.h`、`gx9_index.h`。

### 1.3 Release notes 主题（上游自述，参考）

1. 极简半透明 3×3 控制中心 + 长按 `DISP` 双面板同屏 + 三边实时跟手手势；
2. 主页更名 `NOVA GX9`、6 张卡片精简居中、左下胶片说明放大居中；
3. 「工具」页升级为「系统」页（彩色环形 SD 容量图）、「显示」移入系统首行、「屏显校色」移入显示页、
   「拍摄辅助」独立子菜单 + 5 种构图线；
4. 「质感」全局生效（除应用浓度）+ 「调整」按卷独立保存 + 暗角移入质感 + 新增「冷边」；
5. 全界面双波轮加速 + 色彩分级波轮方向修复；
6. 极简 HUD M 档实时 EV 修复 + 水平仪补帧提速；
7. 屏显校色所调即所得 + `DISP` 载入最近实拍 JPEG 缩略图、长按全屏；
8. 新增日版 DC-GX7MK3 支持。

---

## 2. 上游 v15.3 逐项改动（代码级，参考）

### 2.1 控制中心、双面板与三边手势

- **控制中心 `gx9_ctrl.h`（新）**：`CC_X=472, CC_Y=12, CC_W=344, CC_H=456, CC_ITEMS=9`；
  3×3 九宫格（胶卷/浓度/水印、色彩密度/对比度/颗粒、HDF/高光滚降/暗角），底部 `CC_BAR`（减/滑条/加），
  底部 footer 三个纯图形图例（D-pad、波轮、关闭 X）。按键/触摸/双波轮均可调；`CC_ANIM_FRAMES=8` 滑入/透明度缓动。
  触摸命中 `gx9_ctrl_hit_test`（含 `tx<CC_X-8` 关闭、footer `ly>=426 && lx>=224` 关闭）。
- **长按 `DISP` 双面板**：`gx9_key_after` 新增 `disp_hold_scans`/`disp_combo_fired`，长按约 0.5 s（`HOLD_SCANS`）
  后同时设 `g_ctrl.active=1`、`g_ui.peek=1`、`g_peek_from_lv=1`，推 `EV_OPEN_DUAL`；`gx9_ldr_step` 做双面板入场/关闭、
  左侧胶片列表触摸切卷/分类、右侧控制中心触摸/按键/双波轮、`DISP`/`DEL` 关闭、半按快门关闭。
- **紧贴 48 px 黑边**：`gx9_ui.h` 的 `PEEK_X` 从 16 改为 48；控制中心 `CC_X=472`（472+344=816）；左侧 `48..295`。
- **手势状态机**：`gx9_ctrl.h` 提供 `gx9_lv_gest_t`（旧阈值手势）与 `gx9_drag_gest_t`（跟手拖动/松手吸附）；
  `gx9_touch_after` 用 `gx9_drag_gest_feed` 驱动左缘右滑（胶片预览）、右上电池/EV 条左滑（控制中心，严格避开
  `y>=200` 的原厂 Fn 标签区）、顶缘下滑（NOVA 主菜单）。触摸按下先吞事件；松手按距离/速度决定吸附展开或回弹；
  `gx9_ldr_step` 负责逐帧绘制（`gx9_paint_peek_anim_locked`、`gx9_paint_ctrl_locked`、`gx9_paint_top_shade_locked`）
  与最终状态切换；Q.MENU/原生模态、半按快门时中止/让位。
- **隐藏其余 HUD/硬件叠加**：`gx9_hud_before` 新增 `g_ctrl.active && !g_ldr.open` 分支（清 OSD 后只画控制中心/预览）；
  `gx9_vis_before` 条件从 `g_ldr.open` 扩展为 `g_ldr.open || g_ctrl.active || (g_drag.active && g_drag.started &&
  zone∈{LEFT,RIGHT})`；即使 `custom_hud_on==0`，`gx9_hud_before` 也运行只读 Q.MENU 检测以保证手势让位。
- **其他**：`gx9_ui.c` 新增 `gx9_ui_render_peek_slice_alpha()`（按 Q8 透明度缩放预览列表切片）；
  `gx9_key_after` 增加 `dial_raw[24]/dial_decode[24]` 诊断快照（仅在拍照日志中输出）；
  `gx9_ldr.c` 新增 `EV_OPEN_CTRL`（`0x00800000`）、`EV_OPEN_DUAL`（`0x00040000`）、`EV_CAL_DISP_LONG`（`0x81000001`）事件定义，
  其中 v15.3 只实际入队 `EV_OPEN_DUAL`（长按 DISP）与 `EV_CAL_DISP_LONG`（校色页长按 DISP）；`EV_OPEN_PEEK/CTRL`
  的处理分支仍在 `gx9_ldr_step` 中但无入队点（v15.2 遗留/备用）；`g_ldr_state_t` 未扩容（仍 288 B）。

### 2.2 主页、菜单架构、系统页、拍摄辅助与构图线

- **主页**：`render_page_home` 改为 6 张等大图标卡片（质感/胶卷架/个性化/拍摄辅助/调整/系统），标题 `NOVA GX9`；
  左下为放大居中的胶片说明（新增 `draw_text_wrap_center_box`，168 B）；移除卡片副标题/圆点/箭头；`HOME_FOCUS_INTERFACE`
  改名 `HOME_FOCUS_ASSIST`（`UI_PAGE_INTERFACE` 仍保留，但入口改为系统页第 0 行）。
- **菜单枚举**：`gx9_ui.h` 新增 `UI_PAGE_ASSIST=14`、`UI_PAGE_GRID=15`、`HOME_FOCUS_COUNT` 仍 7；
  `HUD_GRID_OFF/THIRDS/GRID16/DIAG/GOLDEN/COUNT=5` 同时定义在 `gx9_hud.h` 与 `gx9_ui.h`（用 `GX9_GRID_DEFINED` 保护）。
- **系统页（原工具页）**：`render_page_tools` 标题改「系统」；左卡删除硬件诊断文字，改为 `NOVA GX9 / GX9_VERSION`
  + **彩色环形 SD 容量图**（`draw_sd_ring`，外径 78/内径 64，按剩余百分比变色：≤12% 红、≤30% 琥珀，其余青→绿→琥珀渐变，
  中心百分比、下方「xx GB / xx GB」）；右列 4 项（显示 / LUT 管理 / 配置备份 / 临时关闭）。
  进入系统页或该页发生 dirty 时（1 s 节流）调用 `gx9_sd_space(&g_ui.sd_free_mb, &g_ui.sd_total_mb)`。
- **显示页**：6 行（语言/操作导航/HUD LUT 图标/极简 HUD/**屏显校色**/进入动画），第 4 行进入 `UI_PAGE_CAL`；
  HUD 水平仪开关移出显示页。
- **拍摄辅助页**：5 行（假色/高光裁切/夜视红 三个独立开关、HUD 水平仪、构图线入口）；`assist_step` 实现开关切换，
  构图线行进入 `UI_PAGE_GRID`；构图线页 5 行（关闭/三分法/4x4 网格/对角线/黄金分割），`grid_set` 写入 `g_ui.hud_grid`。
  `draw_assist_grid_lines` 在左卡预览当前构图线；`g_grid_cn/en` 提供中英文名。
- **构图线 HUD 绘制**：`gx9_hud.c` 新增 `hud_draw_grid`（三分法 x=304/560、y=160/320；4×4 x=240/432/624、
  y=120/240/360；黄金分割 x=341/523、y=183/297；对角线 `dx=(yy*767+239)/479`；颜色 `RGBA(252,253,255,84)`；
  遵守 48 px 黑边、`preserve_fn` 与 `fn_drawer_open` 避让），并在 `gx9_hud_render_band` 中绘制；
  `hud_cv_t` 增加 `rx/rw`，`hud_put`/`hud_fill_rect` 改为任意矩形画布（供局部水平仪重绘复用）。
- **持久化**：构图线不复用 `gx9_cfg_t` 字段，而是塞进 `io->prefs.ui_scale` 高 4 位
  （`io->prefs.ui_scale = (u8)(2u | ((g_ui.hud_grid & 7u) << 4))`；加载取 `>>4 & 7` 后仍强制 `ui_scale=2`）；
  `gx9_ui_refresh_state` 同步 `g_ui.hud_grid`、`g_ui.cool_edge`。

### 2.3 质感全局 + 调整按卷 + 暗角移入质感 + 冷边

- **配置模型**：新增 `gx9_tex_cfg_t`（24 B：magic `GXTX`、version 1、roll/density/hdf/grain_level/dynamic/film_wb_off/
  cnr/vignette/cool_edge、pad[3]、checksum）；`g_tex`/`g_tex_io` 各 24 B；`tex_hash` 为 FNV-1a。
  `gx9_save_cfg_path` 在原有 `gx9_cfg_t` + `fx_io` 之后追加写第 3 块 `g_tex_io`；`gx9_load_cfg_path` 读第 2 块 `fx_io`
  后再读第 3 块（缺失/旧配置时按活动槽迁移：`FX_ROLL/DENSITY/HDF/DYNAMIC/CNR` 与 `recipes[active]` 的
  `grain_level/film_wb_off/vignette` → `g_tex`）。
- **按卷/全局分工**：
  - 全局质感 = `roll, density, hdf, grain_level, dynamic, film_wb_off, cnr, vignette, cool_edge`；`tex_apply_to_active()`
    回填到 `gx9_fx` / `g_cur_rec`；`tex_capture_from_active()` 反向采集。
  - 按卷保存 = `g_recipes[slot]` 中的调整项（exposure/contrast/shadows/highlights/blacks/whites/saturation/warmth/tint/
    tone_preset/ft_*/hsl_*/halation? 见下）以及 `film_fx[slot]` 中仅 `FX_WHEEL..FX_CNR-1`（三向色轮 6 个值）和 `strength`。
    `recipe_save_slot` 会清掉 `grain_level/film_wb_off/vignette`；`recipe_load_slot` 读取按卷色轮后调用
    `tex_apply_to_active()`，使换卷不覆盖全局质感。
  - 上游 `recipe_per_lut_used` 判断按卷是否改过；上游 `recipe_load_slot` 仍把 `g_cur_rec.halation = 0`（且 v15.3
    质感 9 行中没有光晕行；属于上游 v15.2 已移除光晕后的遗留不一致，**本地不可照抄**——本地明确保留光晕）。
- **冷边**：`gx9_post.c` 新增 `gx9_post_apply_vignette_ex_yuv(..., vig, cool_edge)`：边缘按 falloff 叠加降低色度
  + `cb +`、`cr −` 的灰青偏移（low-luma 时按 `lum/16` 衰减）；`gx9_post_apply_vignette_yuv`/`gx9_post_apply_vignette`
  保留为 `cool_edge=0` 包装。`gx9_post_any_active()` 判定改为 `g_tex.vignette != 0 || g_tex.cool_edge != 0`；
  `gx9_grain_blend_hook` 的暗角调用点改调 `ex` 版本并传 `g_tex.cool_edge`。
- **UI**：质感页 9 行（浓度/高光滚降/色彩密度/HDF/颗粒/自动白平衡/仅色度降噪/暗角 JPG/冷边 JPG），滚动 7 行
  （新增 `ft_scroll`）；保存/重置行号变 9/10（本地为 8/9）；调整页从 9 行减为 8 行（移除暗角，`tone_preset` 变第 7 行）。
  `gx9_ui_state_t` 增加 `ft_scroll`、`cool_edge`、`sd_free_mb/sd_total_mb`、`assist_row/grid_row`、`hud_grid`、`cal_photo` 等字段。
- **配置兼容**：上游 `CFG_VER` 仍为 10（接受 9/10）；本地 `CFG_VER` 为 11（接受 9/10/11，`recipes[96]` 布局兼容）。
  上游第 3 块追加在原有 2 块之后，为本地 GX9CFG 的向后兼容迁移提供了可行模板。

### 2.4 双波轮与色彩分级轴向修复

- `gx9_live.h` 的 `gx9_read_dials` 重写：

  ```c
  int primary=(i8)evt[0x3d], secondary=(i8)evt[0x3f], aux=(i8)evt[0x40];
  *front = aux ? aux : primary;
  *rear = secondary;
  if(primary) for(unsigned i=3;i<16;i+=4) evt[i] &= (u8)~0x0cu; /* 清 0x041b5000 重复上报的 button bank 26/27 */
  evt[0x3d] = evt[0x3f] = evt[0x40] = 0;
  for (unsigned i = 0x10; i <= 0x1c; i += 4) evt[i] &= (u8)~GX9_K_DIAL_BANK_MASK;
  ```

  旧版是 `front=evt[0x3f]`、`rear=evt[0x40]+evt[0x3d]`；两个通道被折叠/互换，直接造成「色彩分级波轮分配相反」。
- `gx9_key_after` 在 UI 打开时增加 `dial_raw[24]/dial_decode[24]/dial_count` 诊断快照（192 B BSS；仅诊断用途）。
- `gx9_ldr_step` 路由改为：**前波轮调值、后波轮切行**（首页后波轮切焦点；`UI_PAGE_COLOR` 保持前/后轮分别调 Cb/Cr；
  胶卷预览/控制中心交互各自处理）；旧版是 `dial = fdial + rdial` 两者合并调值。
- 新增 `tools/route_rc2.py`：从 `gx9_ldr.c` 抽出路由代码生成 host 断言，验证菜单行列、三向色轮轴向、控制中心双波轮。

### 2.5 M 档实时 EV 修复与水平仪补帧

- **SDK 偏移**：`GX9_AE_SV_OFF 0x003cu`（i16，相对 ISO100 的 Sv APEX·256）、`GX9_AE_EV3_OFF 0x00c0u`
  （i8，原厂 M 档实时测光 1/3 EV，−9..+9）。
- **`gx9_live.h`**：`gx9_scene_ev` 的 Sv 下限从 512 放宽到 -512；新增 `gx9_oem_manual_ev(oem_ev3, bv, sv, ex, fallback)`
  （先信原厂 i8 EV，无效再回退 `gx9_scene_ev`）。
- **`gx9_ldr.c`**：
  - `gx9_hud_refresh_state` M 档：先 `gx9_manual_ev(...)`，再
    `gx9_oem_manual_ev(*(i8*)(AE_LIVE_BASE+0xc0), *(i16*)(AE+0x00), *(i16*)(AE+0x3c), &exif, ev3)`（**修正 BV/SV 参数次序**）。
  - `sample_grain_exposure()` 同步修正为 `gx9_scene_ev(*(i16*)(AE+0x00), *(i16*)(AE+0x3c), ...)`；
    本地 v15.2 移植仍是旧顺序 `gx9_scene_ev(*(AE+0x3c), *(AE+0), ...)`（见 §3.3）。
- **水平仪提速**：`gx9_edge.h` 未改（`edge_smooth` 在 v15.2 已存在；release notes 的“姿态平滑”据源码实为既有平滑 + 新轮询/局部重绘）。
  `gx9_ldr.c` 新增 `gx9_level_poll_now`（8 ms 节流，调用 `gx9_poll_live_accel(1)` 并在 irq 锁内写 `g_hud_st` 的
  `level_ori/valid/roll10/pitch10`）、`gx9_level_record_front`、`gx9_level_invalidate_front`、
  `gx9_paint_level_axis_locked`；主循环在自定义 HUD 下每 80 ms 做一次 `gx9_hud_refresh_state`，
  前缓冲状态变化（front/valid/ori/fn/grid/120 ms）时整帧重绘，否则在 14 ms 最小间隔内只重绘变化的轴矩形。
  `gx9_hud.c` 提供 `gx9_hud_level_axis_rects` 与 `gx9_hud_render_level_rect`（用独立画布重绘 grid+spirit level）。
  局部重绘直接写 OSD0/OSD1，避免整屏刷新；`gx9_hud_before` 记录 front 并在 Q.MENU 时失效缓存。

### 2.6 屏显校色 WYSIWYG + 最近实拍 JPEG 对照

- `gx9_cal.h`：`CAL_PHOTO_MAX_W/H=240`、`CAL_PHOTO_MAX_Y=19200`、`CAL_PHOTO_MAX_C=9600`；
  `gx9_cal_photo_t`（w/h/src_w/src_h/valid/orient/pad[2]/seq + Y 19200 B + C 9600 B = **28,816 B**）；`gx9_cal_t` 增加 `photo`。
- `gx9_thumb.h`：有界解码 GX9 160×120 4:2:2 baseline EXIF 缩略图（校验 SOI/APP1/DQT/DHT/SOF0 固定布局，`g_band_buf` 作为读缓冲）。
- `gx9_recent.h`：用 `gx9_volume/gx9_find/gx9_find_end`（`gx9_catalog.h` 已声明）遍历 `\DCIM\*` 及其子目录，
  数字排序取最近 JPEG，再读文件到 `g_band_buf` 并用 `gx9_thumbnail` 解码到 `g_cal_photo`；含 4 处只读固件签名校验
  （`0x04179b28==0x4301f24a`、`0x041796d0==0x4fffe92d`、`0x0417984a==0xb57c`、`0x03f9bf9c==0x223fb570`）。
- `photo_toggle`、`cal_draw_photo`、校色页重写（DISP 载入实拍图、长按 DISP 全屏、SET 原色对比、AE 重置；
  24 色卡/实拍图二选一）；`gx9_ui_state_t.cal_photo` 指针由 `gx9_ui_refresh_state` 绑定。
- `gx9_lcd.h`：`lcd_begin` 不再 `cal_reset`/清 row/scroll；`lcd_control` 改为
  「toggle=1 只恢复（restore）；toggle=0 若未 live 则 begin 后立即 `lcd_update(c,0)`」，以支持所调即所得/常驻 LCD 应用；
  `gx9_ldr.c` 在调整/对比/重置时调用 `lcd_control(c,0)`，不再由页面 `Fn1` 手动切换实时（旧本地是 Fn1 切 LCD/RAM）。
- `gx9_key_after` 在 `UI_PAGE_CAL` 且非 peek 时单独跟踪 `cal_disp_scans`/`cal_disp_fired`：
  短按 `DISP` 推 `GX9_K_DISP`，长按（≥45 扫描或 450 ms）推 `EV_CAL_DISP_LONG`。

### 2.7 日版 DC-GX7MK3 支持

- 新增 `gx9_model.h`：`gx9_supported_model(const volatile unsigned char *m)` 精确匹配 `DC-GX9` 或 `DC-GX7MK3`
  （`m[0..4]` 必须 `DC-GX`，`GX9`/`GX7MK3` 完整串 NUL 结尾）；新增 `tools/test_model.c` 覆盖正/反例。
- 本地 `gx9_model.h` 已有等价实现（多了 `if (!m) return 0;` 空指针保护；逻辑与上游一致），见 [`lut-float-nova-gx9.md`](lut-float-nova-gx9.md) 与 [`../status.md`](../status.md)。

### 2.8 测试与构建脚本变动

- 新增 `tools/rc_config.py`（从 `gx9_ldr.c` 抽配置/迁移代码生成 `out/config.c`，校验旧配置→新配置→保存→重载、
  全局质感/单卷 HSL/三向色轮/构图线迁移）、`tools/route_rc2.py`、`tools/test_rc.c`（容量、边缘手势、RC3 跟手拖动/吸附、
  原生 Fn 避让、九宫格）、`tools/test_thumb.c`（真实 JPG 缩略图解码与截断拒绝）、`tools/test_model.c`。
- `tools/sim_ui.c` 扩展：Tools/Assist/Grid/Home 命中、40 组 HUD 局部/整帧一致性对比、控制中心/双面板/顶栏渲染输出。
- `tools/test_host.c` 更新拨轮期望（新解码 `f==2 && r==-1` 及清除位）；`tools/test_effects.c` 更新 `gx9_scene_ev(a[3],a[0],…)`。
- `check_v14.py` 仅把 NOVAUI 上限断言从 221,184 改为 233,472；`build.sh` 只改版本横幅；`check.sh` 改为探测 `toolchain`
  并写入作者本机的固件目录路径——**只能参考，不能照抄**。

---

## 3. 本地 v15.2-port 现状、冲突面与实测基线

### 3.1 本地已有能力（与上游 v15.3 对照）

| 能力 | 本地现状（`feat/v15.2-port`） | 上游 v15.3 关系 | 冲突/合并要点 |
|---|---|---|---|
| 机型白名单 | `gx9_model.h` 已接受 `DC-GX9` + `DC-GX7MK3`（完整串、NUL 结尾、带空指针保护） | 上游新增同名 `gx9_model.h`（逻辑等价） | 无冲突；补 `test_model.c` 即可 |
| 纯自定义 SD LUT | 上限 64，直接读 `A:\LUTS\*.cube`/`*.CUB`（任意文件名、UTF-8 TITLE ≤25 B、9³ 推荐、旧 `.S5L` 兼容），`gx9_catalog.h` `GX9_DIR_CAP 64` | 上游仍是内置 `NOVALUTS` + LUT 管理/转换；`gx9_cube.c` 未改 | 本地保留；上游 LUT 管理/系统页行 1 不要覆盖本地 LUT 模型；`gx9_lut_meta`/`CFG_MAX_LUTS` 保持 |
| LUT 浮窗 v2 | 长按 `AF/AE` 唤出（0.5 s），`DISP` 进微调，`Fn2`/`DEL`/半按快门退出；OSD 浮窗；`g_ldr.flt` | 上游 `gx9_ctrl.h` 长按 `DISP` 双面板 + PEEK_X 48 + 三边手势；`EV_OPEN_PEEK/CTRL/DUAL` | **事件常量撞号** + 键位优先级 + 手势在 `g_ldr.flt` 期间禁用；HUD/paint 路径需让浮窗优先 |
| 字体/UI 资产 | 本地 NOVAUI.BIN 135,022 B / `ea9d8d8e…`（MiSans-Medium 629 汉字 / 737 字形，2-bit AA，F0=F1=F2；无胶卷罐，纯代码 LUT 图形） | 上游 NOVAUI 218,020 B（4-bit，513 字）；`NOVAUI_MAX_SZ 233,472`；新 UI 字符串 | 不换上游资产；新文案仅缺 1 字「割」（见 §3.4）；不要抬 `NOVAUI_MAX_SZ` |
| HUD 自研 | `gx9_hud.c` 支持 2-bit AA + UTF-8 解码 + 中文 film whisper 回退到 F0；水印 CJK 回退在 `gx9_post.c` | 上游 `gx9_hud.c` 画布 rx/rw + grid + level rect；`gx9_post.c` 冷边 | 修改区域大体不重叠；合并时保留本地 UTF-8/2-bit/中文回退，并把 grid/level rect 适配到本地画布 |
| 光晕 Halation | 本地质感页第 7 行滑条（`g_cur_rec.halation` 0–9，随卷保存），v15.0 起保留 | 上游 v15.3 质感 9 行**没有光晕**，`recipe_load_slot` 还把 `halation=0` | **本地必须保留**；做全局质感时决定光晕是全局还是继续按卷（建议继续按卷或作为第 10 行全局项，不能照抄清零） |
| 配置 | `CFG_VER=11`，`gx9_cfg_t` + `fx_io` 两块；recipes[96]；`prefs.ui_scale` 强制 2；`reserved_ovl` 存 logo/level_on | 上游 `CFG_VER=10`，追加第 3 块 `GXTX`，`ui_scale` 高 4 位存 `hud_grid`，旧配置迁移 | 追加第 3 块 + 旧第 2 块迁移可行；保持本地 `CFG_VER=11` 兼容读 9/10/11；会丢弃非活动槽的旧质感值（与上游一致） |
| 页面自研 | 首页 7 焦点（含 `HOME_FOCUS_INTERFACE`，质感为左下按钮，纯 LUT 图形/文案）；工具页「DC-GX9 自检 + 5 项」；显示页第 4 行 HUD 水平仪；校色页自研（24 色卡 + Fn1 LCD/RAM） | 首页 6 卡/更名；系统页 4 行 + SD 环；显示页第 4 行改校色；辅助页/构图线页；校色页含实拍图 | 需逐页手工合并；保留本地纯 LUT 页面与中文文案；新增 `ASSIST/GRID` 页与显示/系统页入口需重排索引/命中测试 |
| 安装工具 | `gx9-win` v1.4.0 内嵌本地 v15.2 载荷（`Consts.cs` LdrSha/UiSha/LdrSize/UiSize、`build.ps1` 资源、`package-dist.ps1` 校验清单）；`gx9-mac` 仍 v1.3.1 / v15.0.1 哈希 | 上游仓库的安装器与本地无关 | 任何固件/UI 变更都要同步重建 `gx9-win/res`、更新 `Consts.cs`/清单/说明；`gx9-mac` 还落后 v15.0.1 两版，需一并同步 |

### 3.2 实测重建基线（临时目录，GCC 14.2，A）

在临时副本执行 `sh build.sh`（不改工作区源码）：

| 代码版本 | `GX9LDR.BIN` | text / data / bss | `__image` | `__bss` | 距 `0x047df000` | 距 `0x047e0000` |
|---|---:|---|---|---|---|---:|---:|
| 本地 `feat/v15.2-port` | **118,372 B** / `26f1ac35…` | 118,328 / 44 / **342,152** | `0x04758000..0x04774e64` | `0x04774e68..0x047c86f0` | **92,432 B** | 96,528 B |
| 上游 v15.2（tag `9e1b6155…`） | 125,748 B / `3688c7ea…` | 125,696 / 52 / 339,984 | `0x04758000..0x04776b34` | `0x04776b38..0x047c9b48` | 87,224 B | 91,320 B |
| 上游 v15.3（tag `074a826f…`） | 146,172 B / `48b02ef4…` | 146,120 / 52 / **381,488** | `0x04758000..0x0477bafc` | `0x0477bb00..0x047d8d30` | 25,296 B | 29,392 B |

> 注：上游 v15.3 release 资产为 147,248 B / `ad4f4226…`（作者工具链镜像差异；重建 image 少 1,076 B），
> BSS 381,488 B 与 release notes 一致（release 报 `__bss=0x0477bf30..0x047d9160`，余量 28,320 B 至 `0x047e0000`）。
> 本地重建与 `docs/operations/build.md` 状态数字逐字节一致（118,372 B / `26f1ac35…`；`verify_gxld` PASS：0 FPU/NEON、11 trampolines）。

**上游 v15.2 → v15.3 的 BSS 增量分解（+41,504 B）**：

| 符号/来源 | 增量 | 说明 |
|---|---:|---|
| `g_cal_photo`（新） | **+28,816 B** | 校色实拍图 Y/C 缓冲（`0x7090`） |
| `g_nvui_mem`（`NOVAUI_MAX_SZ` 221,184 → 233,472） | **+12,288 B** | 仅为容纳 218,020 B 的 4-bit NOVAUI；本地 135 KB 不需要 |
| `dial_raw[24]` + `dial_decode[24]` | +192 B | 新拨轮诊断快照（可省） |
| `g_ctrl`/`g_drag`/`g_lv_gest` | 12 + 22 + 6 = +40 B | 控制中心/三边手势状态 |
| `g_tex` + `g_tex_io` | +48 B | 全局质感配置（各 24 B） |
| `g_ui`（`gx9_ui_state_t`） | +24 B | 新字段（`ft_scroll`/`hud_grid`/`cool_edge`/`sd_*`/`assist_row`/`grid_row`/`cal_photo` 等） |
| 其他静态（recent/level front 等） | 约 +96 B | 对齐/零散静态 |
| **合计** | **+41,504 B** | 与实测 BSS 差一致 |

**上游 v15.2 → v15.3 的代码增量（text +20,424 B；GCC 14.2 重建）**主要新函数/增量（节选）：

| 功能 | 新/改函数（符号尺寸，B） |
|---|---:|
| 控制中心/手势 | `gx9_ctrl_render_slice` 2,292；`gx9_ctrl_step_item` 276；`gx9_ctrl_set_slider` 376；`gx9_paint_ctrl_locked` 384；`gx9_paint_top_shade_locked` 476；`gx9_paint_peek_anim_locked` 360；`gx9_ui_render_peek_slice_alpha` 864；`gx9_touch_after` 308→1,428（+1,120）；`gx9_key_after` 1,056→1,632（+576）；`gx9_ldr_step` 10,196→12,440（+2,244） |
| 辅助/构图线/系统 | `render_page_assist` 1,412；`draw_assist_grid_lines` 268；`assist_step` 116；`grid_set` 32；`draw_sd_ring`/`sd_cw_qdeg`/`sd_ring_color`/`append_mb_cap` 等内联进 UI（`append_mb_cap` 100） |
| 质感/冷边/配置 | `gx9_post_apply_vignette_ex_yuv` 54+700（替换 480）；`tex_capture_from_active` 136；`tex_apply_to_active` 64；`gx9_load_cfg_path` +460；`gx9_save_cfg_path` +112；`recipe_per_lut_used` 100 |
| HUD 构图线/水平仪补帧 | `hud_draw_grid` 336；`hud_grid_hline` 76；`hud_grid_vline` 48；`gx9_hud_level_axis_rects` 186；`gx9_hud_render_level_rect` 88；`hud_draw_level_axis` 260；`gx9_paint_level_axis_locked` 208；`gx9_level_record_front` 108；`gx9_level_invalidate_front` 32 |
| 校色实拍对照 | `recent_read` 1,352；`recent_visit` 276；`recent_search` 108；`photo_toggle` 128；`cal_draw_photo` 572；`cal_page`/`cal_rgb` 增长（`cal_rgb` 264）；`gx9_ui_render_peek_slice_alpha`（同列） |
| 其他 | `render_page_home` 2,768→1,752（−1,016，但本地自研为 3,112，不能直接对比）；`render_page_interface` 1,556→1,524；`render_page_finetune` 1,004→1,288；`render_page_adjust` 1,340→1,100；`gx9_ui_hit_test` 1,754→2,138；`render_page_watermark` 归类变化较大（符号归属变化，勿当功能增量） |

### 3.3 本地 v15.2-port 与上游 v15.3 的具体冲突点

1. **事件常量撞号（必须先修）**
   - 本地 `EV_OPEN_FLOAT = 0x01000000u`、`EV_CLOSE_FLOAT = 0x00800000u`（`gx9_ldr.c:55-56`）。
   - 上游 v15.2/v15.3 `EV_OPEN_PEEK = 0x01000000u`；v15.3 新增 `EV_OPEN_CTRL = 0x00800000u`、
     `EV_OPEN_DUAL = 0x00040000u`、`EV_CAL_DISP_LONG = 0x81000001u`。
   - 上游 v15.3 实际只入队 `EV_OPEN_DUAL`（长按 DISP）与 `EV_CAL_DISP_LONG`，但 `gx9_ldr_step` 仍保留
     `else if (ev == EV_OPEN_PEEK) do_open_peek=1;` / `else if (ev == EV_OPEN_CTRL) do_open_ctrl=1;` 的精确比较分支；
     若照抄上游事件常量与事件循环，本地 `EV_OPEN_FLOAT`（0x01000000）会被当成 `EV_OPEN_PEEK`、`EV_CLOSE_FLOAT`
     （0x00800000）会被当成 `EV_OPEN_CTRL`，浮窗与预览/控制中心相互串扰；`EV_CAL_DISP_LONG` 含 `0x01000000` 位，
     若改用位掩码判断也会撞上 `EV_OPEN_FLOAT`。移植控制中心/手势/peek 前必须重新分配未用事件位（例如把上游
     `EV_OPEN_CTRL/DUAL` 改到未占用位，或直接不复制未使用的 `EV_OPEN_PEEK/CTRL` 分支），并复核 `q_pop` 精确比较顺序。
2. **`DISP` 与 `AF/AE` 键位**
   - 本地浮窗 v2：正常取景长按 `AF/AE` → 浮窗；浮窗内 `DISP` → 进入 `UI_PAGE_FINETUNE`；`Fn2`/`DEL`/半按快门退出。
   - 上游 v15.3：正常取景长按 `DISP` → 左胶片预览+右控制中心双面板；`UI_PAGE_CAL` 内 `DISP` 短按实拍/长按全屏。
   - 可实现共存：`g_ldr.flt` 分支（本地在 `gx9_key_after` 中早返回）必须排在新增的 `DISP` 长按分支之前；
     且 `DISP` 长按只在 `!g_ldr.flt && !g_ldr.open && !g_ctrl.active && gx9_st_plain_liveview()` 时生效；
     浮窗激活期间 `gx9_touch_after` 需禁止三边手势/长按双面板，并在 `gx9_vis_before`/`gx9_hud_before` 保留浮窗优先。
   - 若移植校色页实拍对照（`cal_disp_scans`），本地校色页现有 `DISP=放大`、`Fn1=LCD/RAM` 行为会被替换，需要先决策。
3. **质感/暗角/光晕语义**
   - 本地 `film_fx[slot] = gx9_fx`（整组 11 个 FX 都按卷保存），`g_cur_rec` 里 `grain_level`/`film_wb_off`/`vignette`/
     `halation` 都按卷保存；本地质感页 8 行（含光晕）、调整页 9 行（暗角在第 7 行、基础曲线第 8 行）。
   - 上游改为全局质感（除浓度）+ 按卷调整（色轮/HSL 等），暗角移入质感、冷边新增；上游把 `halation` 在加载时清零。
   - 迁移策略需明确：建议保留光晕（可继续按卷或一并升为全局第 10 行），不要照抄上游清零；旧 GX9CFG（v11）读取时把
     活动槽的质感值迁移到 `g_tex`，其他槽的旧质感值不迁移（与上游一致）。
4. **页面/索引/布局**
   - 本地 `gx9_ui.h`：`HOME_FOCUS_INTERFACE=4u`；无 `UI_PAGE_ASSIST/GRID`；`UI_PAGE_TOOLS` 5 行（`tools_row` 0..4：
     我的 LUT 扫描 / 屏显校色 / 拍摄辅助 / 配置备份 / 临时关闭）；`UI_PAGE_INTERFACE` 第 4 行 `hud_level_on`。
   - 上游：`HOME_FOCUS_ASSIST=4u`；`UI_PAGE_ASSIST=14`、`UI_PAGE_GRID=15`；`UI_PAGE_TOOLS` 4 行（显示 / LUT 管理 /
     配置备份 / 临时关闭）；`UI_PAGE_INTERFACE` 第 4 行进入 `UI_PAGE_CAL`；`assist_row`/`grid_row` 新增游标。
   - 任何页面合并都要同步 `gx9_ui_hit_test`、`gx9_handle_touch`、`gx9_ldr_step` 键盘/双波轮路由、`sim_ui.c`。
5. **HUD / 绘制路径**
   - 本地 `gx9_hud.c` 修改了字形解析（2-bit/UTF-8/中文 film whisper），上游修改了 `hud_cv_t`/`hud_put`/`hud_fill_rect`
     并新增 grid/level rect；`gx9_hud_render_band` 本地还带有中文回退逻辑。合并时保留本地字形/中文回退，
     `gx9_hud_render_level_rect` 需基于合并后的 `hud_cv_t`（rx/rw）工作。
   - 本地 `gx9_paint_custom_hud_target_locked`、`gx9_paint_lv_stock_target_locked`（浮窗 stock 回退）、`gx9_hud_before` 与
     上游 `g_ctrl.active`/drag/level front 分支交叉；必须加"浮窗优先"条件。
6. **`gx9_live.h`/EV 修正**
   - 本地 `gx9_live.h` 与 v15.2 相同（旧 `read_dials`；`scene_ev` 旧范围）。
   - 本地 `gx9_ldr.c` 两处仍用旧参数次序：HUD M 档（`gx9_scene_ev(*(AE+0x3c), *(AE+0), ...)`）与
     `sample_grain_exposure`（同）。上游 v15.3 改成 `(*(AE+0), *(AE+0x3c), ...)` 且 HUD 先读 `AE+0xc0` 的 i8。
   - 本地 `gx9_hud_refresh_state` 没有 `gx9_oem_manual_ev`；SDK 也没有 `GX9_AE_SV_OFF/GX9_AE_EV3_OFF`。
7. **校色 LCD 语义**
   - 本地 `gx9_lcd.h` 与 v15.2 相同：`lcd_begin` 会 `cal_reset` 并清 row/scroll；`lcd_control(c,1)` 切实时、
     再 toggle 恢复；本地校色页用 `Fn1` 切换 LCD/RAM。
   - 上游 v15.3 改为常驻/所调即所得；移除 `Fn1` 语义、进入页面调整即写 LCD、退出不自动 `cal_reset`。这是可观察的
     硬件行为变化（会改变用户现有使用习惯），建议单列实验或仅在同时移植实拍对照时再评估；**不要顺手合并**。
8. **既有 LUT/字库/配置不要被覆盖**
   - 上游 `gx9_ui.c` 仍引用 `gx9_ui_pick_canister`、13 胶卷罐 sprite、内置胶片/分类描述；本地已删除这些并改为纯 LUT 图形/描述，
     不能直接把上游 `gx9_ui.c`/`gx9_ui.h` 整文件覆盖本地版本（会编译失败并丢失本地功能）。
   - 上游 `gx9_cube.c/h`、`gx9_catalog.h` 虽未变，但本地版本已定制（64 槽、任意文件名、UTF-8 TITLE、`GX9_DIR_CAP 64`），保持不动。
   - 上游 `gx9_ui.c` 新增 `draw_text_wrap_center_box` 等（`grain_label` 在 v15.2 已有）；合并时按函数级别挑选。

### 3.4 NOVAUI 字库与字符串覆盖（实测）

- 本地 `gx9-studio/out/NOVAUI.BIN`（= `out/novaui-opt/NOVAUI_M.BIN`）：**135,022 B / `ea9d8d8e…`**，
  magic `NVUI` v4，F0=F1=F2 共 **737 字形（CJK 629）**，2-bit AA；`gx9-studio/dist/NOVAUI.BIN`（321,924 B / `209808f1…`）
  是旧 v12 资产，不是当前字库。
- 上游 v15.2 → v15.3 NOVAUI：218,680 → **218,020 B**；F0/F1/F2 各 **515 → 513 字形**（4-bit AA）；
  新增字形 `于割叠当待构法状知系统网装`，移除 `击就工常摸染流渲源点畅绪触资超`；
  三个字体段之后的非字体资产段大部分不变（尾部 84,284 字节相同；无新增图标/胶卷罐资产段）。`NOVAUI_MAX_SZ` 221,184 → 233,472（注释仍写 216 KiB，已过时）。
- 以本地字库为基准扫描字符串字面量（去注释）：本地 v15.2 源码 **0 缺字**（与 `check_v14.py` 一致）；
  **上游 v15.3 全量源码**缺 **56** 个非 ASCII 字符，其中绝大多数（55 个）来自上游仍保留而本地已删除的胶片描述文案
  （如 丝/丰/低/充/典/兼/净/创/利/围…），**v15.3 新增功能/页面真正新增的缺字只有「割」（U+5272，来自「黄金分割」）**。
  也就是说：移植 P1 的构图线等 v15.3 新页面后，本地 NOVAUI 只需补「割」（以及合并后 `check_v14.py` 实际报出的字符），
  重建方法见 `docs/operations/build.md`（`tools/rebuild_novaui_misans.py --in out/novaui-opt/NOVAUI_C.BIN
  --extra-chars-file out/novaui-opt/misans_extra_chars.txt --out out/novaui-opt/NOVAUI_M.BIN --update-extra-file`）。
  重建后仍 ~135 KB ≪ 216 KiB，**不要**提高 `NOVAUI_MAX_SZ`（否则 +12,288 B BSS）。

### 3.5 安装工具（`gx9-win` / `gx9-mac`）影响

- `gx9-win/` v1.4.0 当前内嵌本地 v15.2 载荷：`gx9-win/res/GX9LDR.BIN` = 118,372 B / `26f1ac35…`、
  `gx9-win/res/NOVAUI.BIN` = 135,022 B / `ea9d8d8e…`（与仓库当前构建一致）。
- 关键常量/清单：`gx9-win/src/Consts.cs`（`EmbeddedReleaseTag="gx9-nova-v15.2"`、`NovaVersion`、`LdrSha/UiSha/LdrSize/UiSize`）、
  `gx9-win/build.ps1`（`/resource:$resDir\GX9LDR.BIN,res.GX9LDR.BIN` 与 `NOVAUI.BIN`）、
  `gx9-win/tools/package-dist.ps1`（发布目录 `校验.txt` 硬编码两行载荷 SHA/大小）、`gx9-win/src/SelfTest.cs`（断言内嵌哈希/大小）、
  `gx9-win/src/UI/Tools.cs`（关于页署名“来自 xwx-maker/nova nova-gx9 v15.2”）。
- `gx9-mac/` 仍为 v1.3.1 / v15.0.1：`gx9-mac/gx9mac/consts.py` 的 `NOVA_VERSION`、`LDR_SHA=97a8f208…`、
  `UI_SHA=1d4d341d…`、`LDR_SIZE=120736`、`UI_SIZE=261146` 均落后于当前 v15.2 构建（更落后于 v15.3）。
- 结论：v15.3 移植一旦改变 `GX9LDR.BIN`/`NOVAUI.BIN`，必须同步重建 `gx9-win` 资源并更新 `Consts.cs`、发布清单、说明文档；
  `gx9-mac` 需按新载荷/字库一并升级（至少追平 v15.2，再谈 v15.3）。本分析未改任何安装工具源码。

---

## 4. 逐项移植评估

> 表中“代码/BSS”为上游函数在 GCC 14.2 重建下的符号尺寸/结构大小，实际合并成本还取决于与本地自研的适配；
> 所有新增项均为**纯整数/零堆**（`verify_gxld.py` 会复核 0 VFP/NEON），且上游未新增 trampoline/固件站点
> （`gx9_tramp.S` 未改；`sdk/gx9.h` 仅 +2 个 AE 偏移；`gx9_catalog.h` 的 `gx9_find/gx9_volume` 本地已存在）。

| # | 项 | 上游改了什么（参考） | 与本地冲突 | 工作量/风险（BSS/代码/约束） | 建议 |
|---:|---|---|---|---|---|
| 1 | **M 档实时 EV + `scene_ev` 参数修正** | `sdk/gx9.h` +`GX9_AE_SV_OFF=0x3c`/`GX9_AE_EV3_OFF=0xc0`；`gx9_live.h` `scene_ev` Sv 下限 −512、新增 `gx9_oem_manual_ev`；`gx9_ldr.c` HUD M 档读 i8 原厂 EV（先 manual 后 OEM）并修正 BV/SV 顺序；`sample_grain_exposure` 修正参数顺序；`test_host.c`/`test_effects.c` 更新 | 本地 `gx9_live.h` 同 v15.2；本地 HUD（`gx9_ldr.c` ~1639–1647）与 `sample_grain_exposure`（~2698–2702）仍是旧顺序，且无 `gx9_oem_manual_ev`；无结构冲突 | 代码 <0.5 KB；BSS 0；0 FPU；无跳板/站点。风险低：需真机验证 M 档 HUD EV 随光圈/快门/ISO 变化、动态颗粒曝光（以及 `gx9_scene_ev` 对 HUD 旧场景的回归） | **P0 强烈推荐**；改 2 个头文件 + 2 处调用 + 测试期望 |
| 2 | **双波轮解码修复 + 菜单前/后轮 + 色轮轴向** | `gx9_live.h` `gx9_read_dials` 重写（front=aux?0x40:0x3d；rear=0x3f；清理 0x3d/0x3f/0x40 及 button-bank 位）；`gx9_key_after` 加 `dial_raw/dial_decode` 快照（192 B）；`gx9_ldr_step` 前轮调值/后轮切行（`HOME` 后轮切焦点；`COLOR` 保持前后轮分轴）；`route_rc2.py` 测试 | 本地页面路由自研（首页 7 焦点、纯 LUT、浮窗、色轮），目前 `dial=fdial+rdial` 合并且 `test_host` 断言旧解码；需逐页改路由，防与浮窗/菜单冲突 | 代码 ~0.3–0.6 KB；BSS 0（若不需要拍照诊断可去掉 192 B 快照）；0 FPU；无跳板。风险低–中：硬件输入映射变化需真机确认；本地自研页面的行为回归范围较广 | **P0 推荐**；先改 `gx9_live.h` 解码，再逐页适配本地路由；补 `route` 风格 host 测试 |
| 3 | **质感全局 + 冷边 + 调整按卷 + 暗角移质感** | `gx9_post.c/h` `gx9_post_apply_vignette_ex_yuv`（700+54 B，替换旧 480 B）；`g_tex/g_tex_io`（各 24 B）+ `GXTX` 第 3 块写/读/迁移；`tex_apply_to_active`/`tex_capture_from_active`；`recipe_save_slot` 仅按卷存色轮、`recipe_load_slot` 应用全局质感；`gx9_post_any_active`/暗角调用点；质感页 9 行+`ft_scroll`、调整页 8 行；`rc_config.py` 测试 | 本地 `CFG_VER=11` + `fx_io` 两块，`film_fx[slot]=gx9_fx` 全按卷；本地质感页 8 行含光晕、调整页 9 行含暗角；上游将 `halation` 清零——**本地保留光晕**；`ui_scale` 高 4 位本地可用于 `hud_grid`；涉及配置读写/UI 行号/命中测试/键盘路由 | BSS +48 B（若 `g_tex/g_tex_io`）+少量；代码 ~1.5–2.5 KB；0 FPU；无跳板。风险中：旧 GX9CFG 迁移（活动槽→全局）、光晕/暗角语义、旧 `gx9_recipe_is_modified` 与首页圆点、用户已有按卷质感设置的预期变化；需 host 配置测试 + 真机对比 | **P1 推荐**；保留本地光晕（建议继续按卷或新增全局光晕行，二者选一并在文档写清）；用 `gx9_save/load_cfg` 合成用例覆盖 v11→v12 迁移后再上机 |
| 4 | **构图线 + 拍摄辅助/构图线页** | `gx9_hud.c` `hud_draw_grid`/`hud_cv_t rx/rw`；`gx9_ui.h` `HUD_GRID_*`、`UI_PAGE_ASSIST=14/GRID=15`、`assist_row/grid_row`；`gx9_ui.c` `render_page_assist`（1,412 B）/`render_page_grid`/`draw_assist_grid_lines`（268 B）/`g_grid_cn/en`；`gx9_ldr.c` `assist_step`（116 B）/`grid_set`（32 B）/页面路由/`grid` 存 `prefs.ui_scale` 高 4 位；`sim_ui.c` 命中/渲染测试 | 本地无辅助/构图线页，首页第 4 焦点是 `INTERFACE`，工具页把 `assist_mode` 当循环项；本地 HUD 有 2-bit/UTF-8/中文回退改动（需合并而非覆盖）；新增文案「黄金分割」等需 NOVAUI 补「割」 | BSS <100 B；代码 ~2–3 KB（含 UI/路由/HUD 绘制）；0 FPU；无跳板。风险低–中：HUD 叠加需 `sim_ui` 40 组对比；页面入口/返回路由调整；不涉及 SD/配置新块（复用 `ui_scale` 高 4 位，需确认旧配置兼容） | **P1 推荐**；可先做 HUD 构图线 + 最小设置入口，再并入辅助页/菜单重组 |
| 5 | **水平仪 8 ms 轮询 + 局部轴向补帧** | `gx9_hud.c/h` 新增 `gx9_hud_level_axis_rects`（186 B）/`gx9_hud_render_level_rect`（88 B）；`gx9_ldr.c` `gx9_level_poll_now`（8 ms 节流）、`gx9_level_record_front`（108 B）、`gx9_level_invalidate_front`（32 B）、`gx9_paint_level_axis_locked`（208 B）、主循环判定（80 ms 状态刷新/14 ms 轴更新/120 ms 全帧）；`gx9_hud_before` Q.MENU 失效缓存；`sim_ui` 40 组局部/整帧对比 | 本地 HUD 自研（2-bit/UTF-8/中文回退）修改同一 `gx9_hud.c`；本地主循环/`gx9_hud_before`/float card 渲染路径与上游新分支交叉，需加浮窗优先与 EVF/非 1:1 判断；`edge_smooth` 本已存在 | BSS 少量（`g_level_front_*`/grid 约 <20 B）；代码 ~1.5–2 KB；0 FPU；无跳板；局部重绘复用 `g_band_buf`（55,296 B 足够，单轴矩形最大 376×33 或 40×343）。风险中：局部/整帧像素一致性、局部重绘与原厂 Fn 标签/黑边/直方图叠加、菜单/浮窗切换边界、真机帧率/闪烁 | **P1 推荐（可排在 3/4 后）**；移植 `sim_ui` 的 40 组对比到本地测试，再做真机 |
| 6 | **系统页 SD 容量环** | 新 `gx9_space.h`：5 个 FW（`0x040ebc84`/`0x04179b28`/`0x04177f42`/`0x04177f88`/`0x03fa8bf8`）带签名校验；`gx9_sd_space()`；UI `draw_sd_ring`（彩色环、`append_mb_cap` 100 B）；`g_ui.sd_free_mb/total_mb`；系统页进入/脏刷新（1 s 节流）；`test_rc.c` 容量测试 | 本地工具页是“DC-GX9 自检”左卡 + 5 行自研；需重排 UI（或只替换左卡）；本地工具行含义不同（我的 LUT 扫描/校色/辅助/备份/关闭 vs 上游 4 行）；不涉及本地 LUT 模型 | 代码 ~1.5 KB（环/格式化/内联）；BSS 0；栈 +288 B（`info[44]` 176 B + `geom[28]` 112 B，任务栈 16 KiB 内安全）；0 FPU；无跳板/站点（FW 函数指针不是 hook 站点）。风险低–中：地址签名在本地固件上需复核/仿真；不匹配时会安全返回 0（“未知”）；UI 重排回归 | **P2 可选**；做系统页/菜单重组时顺带；先 host `test_rc` + 真机容量显示校验 |
| 7 | **校色 WYSIWYG + 实拍 JPEG 对照** | `gx9_cal.h` `gx9_cal_photo_t`（**28,816 B**）/`cal.photo`；`gx9_thumb.h` 160×120 4:2:2 baseline 解码器；`gx9_recent.h` DCIM 查找/读取（`gx9_find`/`gx9_volume` 已在本项目 `gx9_catalog.h`，4 个固件签名）；`photo_toggle`/`cal_draw_photo`/校色页重写；`gx9_lcd.h` 常驻语义；`gx9_key_after` cal DISP 短/长按；`gx9_ui_state_t.cal_photo`；`test_thumb.c` | 本地 `gx9_cal.h/lcd.h` 同 v15.2；本地校色页/键位自研（DISP 放大、Fn1 LCD/RAM、返回工具页）；本地 `g_ui` 需加指针；与浮窗/菜单/触摸/OSD 绘制交叉；上游把 `lcd_control` 改为常驻会改变现有校色体验 | BSS **+28,816 B**（仅此一项）；代码 ~3–4 KB（recent/thumb/photo/cal UI）；0 FPU；无跳板/站点；栈小（读缓冲用 `g_band_buf` 需 `lock_scratch`）。风险高：固件 FS/地址签名与 SD I/O 上下文、JPEG 缩略图格式硬编码（非 160×120 4:2:2 baseline 会拒绝）、全屏/长按/浮窗/校色状态交叉、BSS 余量从 92,432 降至约 63.6 KB（若同时抬 NOVAUI_MAX 则约 51 KB），需真机与多张 SD 卡验证 | **暂缓**（除非明确需要实拍对照）；可先单独做 `gx9_thumb` 纯 host 解码测试（0 固件依赖），不要先动 `gx9_lcd.h` 常驻语义；不要和 NOVAUI_MAX 提升同时做 |
| 8 | **控制中心 3×3 + 长按 DISP 双面板 + 48 px 内收 + HUD/Plane 隐藏** | `gx9_ctrl.h` 704 行（控制中心/手势/命中/渲染）；`gx9_ui.c` 末尾 `GX9_CTRL_UI_IMPL` 渲染（2,292 B）与 `peek_slice_alpha`（864 B）；`gx9_ldr.c` `g_ctrl`/`g_drag`/手势事件/长按 DISP（`EV_OPEN_DUAL`）/`gx9_ctrl_handle_touch`/双面板循环/`gx9_paint_ctrl_locked`/动画（`gx9_play_ctrl_open_animation`、`gx9_play_dual_open_animation`）/顶栏 shade（476 B）；`gx9_hud_before`/`gx9_vis_before`/`gx9_paint_dirty_target` 分支；`PEEK_X=48`；tests | **事件常量撞号**（§3.3-1）；本地长按 `AF/AE` 浮窗 v2 与浮窗内 `DISP` 语义；本地无 live peek；本地自研首页/工具页/悬浮卡片路径；`g_ctrl.active` 需在 `vis_before`/`hud_before`/`paint`/touch 中完整接入；`g_prefs.touch_on`/EVF/非 1:1/原生 Fn/Q.MENU/半按快门交叉 | BSS ~280–300 B（`g_ctrl` 12 + `g_drag` 22 + `g_lv_gest` 6 + `dial_*` 192 + `g_ui` 字段）；代码 ~6–8 KB（含动画/触控/渲染/peek alpha）；0 FPU；无跳板；风险中–高（交互状态机复杂，需真机覆盖浮窗/菜单/EVF/HDMI/原生 Fn 抽屉/半按快门/Q.MENU/边缘手势）；`gx9_ctrl_render_slice` 只用本地已有 UI 原语，适配量中等 | **P2 可选/需产品决策**；若做，先修事件位、定义浮窗优先与手势禁用规则；可拆成两阶段：先做控制中心+长按 DISP（不含三边手势），验证后再加跟手手势 |
| 9 | **三边跟手手势（左 peek/右 CC/顶 shade）** | `gx9_ctrl.h` `gx9_drag_gest_t`+`gx9_drag_gest_feed`/`gx9_drag_alpha_q8`/`gx9_drag_snap_step`；`gx9_touch_after` 手势入口（+1,120 B）；`gx9_ldr_step` 拖动/吸附/绘制（`gx9_paint_peek_anim_locked`、`gx9_paint_ctrl_locked`、`gx9_paint_top_shade_locked`、`gx9_restore_hud_strip_locked`）；Q.MENU/原生模态让位；`test_rc.c` 手势用例 | 与 #8 绑定；另需处理：本地 `g_ldr.flt` 激活时禁止手势/触摸、`g_prefs.touch_on`、非 1:1 EVF/HDMI 不绘制、原生 Fn `y>=200` 避让、`gx9_vis_before` 屏蔽 Plane A/B/C、`gx9_hud_before` 隐藏 HUD；本地 `gx9_touch_after` 为 v15.2 基线；`gx9_ui_render_peek_slice_alpha` 需要本地 peek 渲染 | 与 #8 合并计：手势部分代码 ~2–3 KB，BSS ~40 B；0 FPU；无跳板。风险中–高：边缘误触/短拉回弹/反滑取消、原厂 Fn 标签冲突、Q.MENU 让位、浮窗误触发、半按快门中断；需 `test_rc` + 真机 | **与 #8 一起决定**；若只取核心，可先做“顶缘下滑开菜单/左缘轻扫预览”而暂缓右缘控制中心手势 |
| 10 | **主页/菜单结构重组与视觉改版** | `render_page_home` 改 6 卡居中/更名（本地 `render_page_home` 3,112 B 自研，改为纯 LUT 图形/文案）；`draw_text_wrap_center_box`（168 B）；系统页 4 行、显示页第 4 行进校色、辅助页/构图线页、`HOME_FOCUS_ASSIST`；`sim_ui` 对应断言 | 本地首页纯 LUT 自研（无胶卷罐/胶片描述/`Fn1` 预览/DISP peek）；本地工具页 5 行；本地显示页第 4 行 HUD 水平仪；本地「我的 LUT」扫描与 `UI_PAGE_LUT_MGR` 自研；状态文档明确“不移植上游 Fn1 首页全屏预览入口与 DISP peek 菜单” | 代码中–大（UI 重构约 3–5 KB 改动，视保留项）；BSS 小；0 FPU；无跳板。风险中：视觉/触控回归、文案缺字（本地字库需补字）、导航习惯改变；无内存压力 | **P2 选择性**：不整体照搬主页外观；保留本地纯 LUT 首页/工具页流程；只吸收辅助页/构图线页/系统页容量环/显示页校色入口等结构项 |
| 11 | **NOVAUI 228 KiB 上限与上游 4-bit 资产** | `NOVAUI_MAX_SZ 221,184→233,472`（`gx9_ui.h`、`check_v14.py`）；上游 `NOVAUI.BIN` 218,020 B / 513 字形 / 4-bit | 本地 135,022 B / 737 字形 / 2-bit / F0=F1=F2；混用上游资产会丢 MiSans、2-bit、中文回退与本地新增字形；上游新 UI 需补字仅「割」 | 若照抄 `NOVAUI_MAX_SZ`：BSS **+12,288 B**（`g_nvui_mem`），无收益；重建本地 MiSans 字库：体积 ~135 KB，0 BSS 增量（除非新增大量字），需运行 `rebuild_novaui_misans.py` + `check_v14.py` | **不采纳**上游资产/上限；按需用本地流程重建补字 |
| 12 | **GX7MK3 支持** | `gx9_model.h` 新文件 + `test_model.c` | 本地 `gx9_model.h` 已等价（带空指针保护） | 无代码/BSS 增量；可选补 `test_model.c`（7 行）| **已具备**；把 `test_model.c` 合入测试即可 |
| 13 | **测试/脚本参考** | `test_rc.c`、`test_thumb.c`、`test_model.c`、`rc_config.py`、`route_rc2.py`、`sim_ui.c` 扩展、`test_host.c`/`test_effects.c` 期望更新、`cfg.sh`/`rc_test.sh`；`check.sh` 路径改写 | 本地测试在 `docs/operations/build.md` 有既定集合（`test_host`/`test_float`/`test_color`/`test_edge`/`test_effects`/`test_level`/`test_vfmt`/`test_catalog`/`sim_ui`/`emu_*`/`check_v14`）；上游 `check.sh` 硬编码作者本机路径和 `../../beforeNova`，不可照抄；本地测试需加 `test_host` 新 decode 期望、`test_effects` scene_ev 顺序、`sim_ui` 新页/40 组 HUD 对比、配置迁移用例 | 只增加测试代码，不增加固件 BSS；`test_thumb.c` 需真实 JPEG 样本；`rc_config.py` 需适配本地 `CFG_VER=11`/`gx9_cfg_t` 字段与 `GX9CFG.BIN` 旧文件 | **按所选项配套移植**；至少补 `test_model`、`route_rc2` 风格路由测试、`rc_config` 风格配置迁移测试、`sim_ui` 构图线/水平仪对比 |
| 14 | **`gx9_lcd.h` 所调即所得语义** | `lcd_begin` 不重置 row/scroll/cal；`lcd_control(toggle)` 改为常驻应用；`gx9_ldr.c` 调整时直接 `lcd_control(c,0)`；校色页移除 Fn1 实时切换 | 本地校色页 `Fn1` 手动切 LCD/RAM、`lcd_begin` 重置、退出/返回路径依赖旧语义；直接改会改变用户现有校色流程与硬件 LCD 值恢复行为 | 代码 ~0.2 KB；BSS 0；0 FPU；无跳板。风险中（校色值何时写入/恢复 LCD、退出页面是否保留；需真机确认相机 LCD 回收行为） | **单独评估/暂缓**；若只做校正 UI 排版而不做 photo 对照，可保留本地旧语义；若做 #7 再一起按上游语义实现并真机验证 |

### 4.1 关键约束复核

- **0 FPU / 零堆**：#1–#14 中上游新增的 `gx9_ctrl.h`、`gx9_recent.h`、`gx9_space.h`、`gx9_thumb.h`、`cal_draw_photo`、
  `draw_sd_ring`、`hud_draw_grid` 均为整数运算；`gx9_sd_space`/`gx9_thumb`/`recent_read` 使用固定数组或 `g_band_buf`，
  无 `malloc`；合并后必须重跑 `build.sh` 末尾 `verify_gxld.py`（0 VFP/NEON、GXLD 头、内存边界、11 trampoline BL 距离）。
- **trampoline / 固件站点**：上游 `gx9_tramp.S`、`novax9_ldr.ld`、`novax9_entry.S` 未改；`sdk/gx9.h` 仅加 2 个 AE 偏移
  （非 `*_SITE`）；`check_v14.py` 的原始站点字仍 20 个；本地 `verify_gxld.py` 仍检查 11 个跳板（`gx9_key_tramp`…
  `gx9_skip_blur_tramp`），均在 ±16 MiB Thumb-2 BL 窗口。`gx9_space.h` 新增的 5 个 FW 函数指针调用不是 hook 站点
  （只读调用/读缓存），不占 trampoline。
- **栈**：`gx9_sd_space` 局部 `u32 info[44]`（176 B）+ `u32 geom[28]`（112 B）= 288 B；本地任务栈 `g_task_stack` 16 KiB、
  resurrect 栈 12 KiB，安全。`recent_read` 用 `lock_scratch()` 借 `g_band_buf`（55,296 B）读 JPEG；`gx9_thumb` 写
  `g_cal_photo`（若不做 #7 无此缓冲）。
- **BSS 边界**：本地 `__bss_end < 0x047df000`（`.ld` ASSERT 与 `verify_gxld.py` 双重）；当前余量 92,432 B。
  所有上游增量若全部照抄 +41,504 B（其中 41,104 B 是 `g_cal_photo` + `NOVAUI_MAX_SZ`），不做这两项则不到 ~1 KB。

---

## 5. 内存/链接预算情景（估算）

| 情景 | 相对本地基线 BSS 增量 | 预估 `__bss_end` | 距 `0x047df000` | 距 `0x047e0000` | 预估 image | 说明 |
|---|---:|---:|---:|---:|---:|---|
| 本地基线（实测） | — | `0x047c86f0` | **92,432 B** | 96,528 B | **118,372 B** | `26f1ac35…`，host/模拟全 PASS，待真机 |
| P0（#1+#2） | 0 B（若不保留 dial 诊断；保留则 +192 B） | `0x047c86f0`（或 `+192`） | ~92,432 B | ~96,528 B | ~119–120 KB | 仅头文件/调用点/测试改动 |
| P0+P1（#1–#5，不含 #6–#10） | 约 +100–300 B（`g_tex/g_tex_io` 48 + HUD/UI 字段 + 小静态） | ~`0x047c88xx` | ~92.1–92.3 KB | ~96.2–96.4 KB | ~124–127 KB（代码 +6–9 KB） | 推荐首批落地范围 |
| P0+P1 + 控制中心/手势/系统页（#6–#9） | 约 +400–700 B | ~`0x047c8axx` | ~91.7–92.0 KB | ~95.8–96.1 KB | ~132–137 KB（代码 +13–18 KB） | 不含 #7 照片池、不含 #10 整页改版；仍远低于 224 KiB cap |
| **全包照抄上游 v15.3 增量**（含 #7 + #11） | **+41,504 B** | ~`0x047d2910` | **~50,928 B** | ~55,024 B | ~138–140 KB（按上游 text +20,424 B 推） | 仅作上限参考；本地合并还会带来适配差异，不应这样搬 |
| 上游 v15.3 release 实际 | 339,984→381,488（相对上游 v15.2） | `0x047d9160` | 24,224 B | 28,320 B | 147,248 B | 上游自身余量已缩至 27.7 KiB |

> 预算结论：本地余量 92,432 B 足以覆盖 P0+P1+可选交互项（估算仍余 ~91 KB）；真正吞预算的是校色照片池
> （28,816 B）与 `NOVAUI_MAX_SZ`（12,288 B），这两项本项目当前都不需要。每次改动后以 `sh build.sh` 输出的 `verify_gxld.py`
> 数字为准，不以本表估算替代。

---

## 6. 建议落地顺序与验收

### 6.1 Phase A（P0，仅小改；最低风险）

1. `gx9-studio/sdk/gx9.h` 增加 `GX9_AE_SV_OFF 0x003cu`、`GX9_AE_EV3_OFF 0x00c0u`。
2. `gx9-studio/src/gx9_live.h` 同步上游 `gx9_scene_ev`（Sv −512..4096）、`gx9_oem_manual_ev`、`gx9_read_dials` 重写。
3. `gx9-studio/src/gx9_ldr.c`：
   - `gx9_hud_refresh_state` M 档改为 `gx9_manual_ev(...)` 后 `gx9_oem_manual_ev(AE+0xc0, AE+0, AE+0x3c, ...)`；
   - `sample_grain_exposure` 改为 `gx9_scene_ev(AE+0, AE+0x3c, ...)`；
   - 按本地页面语义适配 `gx9_ldr_step` 的前/后波轮路由（保留本地首页 7 焦点、浮窗、色轮页面逻辑；`g_ui.page==UI_PAGE_COLOR`
     保持前后轮分轴；检查 `gx9_float` 的 dial 处理不被后轮误触发）。
4. 测试：更新本地 `test_host.c` 拨轮期望；`test_effects.c` 更新 `gx9_scene_ev` 参数；补 `test_model.c`；
   运行 `test_host`、`test_effects`、`test_color`、`test_edge`、`sim_ui`、`verify_gxld`；真机验证 M 档 HUD EV 随参数变化、
   菜单/色轮前后轮方向、动态颗粒曝光。

### 6.2 Phase B（P1，调色/HUD/构图线）

1. #3 全局质感 + 冷边 + 按卷调整：新增 `gx9_tex_cfg_t`/`g_tex`/`g_tex_io`/`tex_*`；`gx9_save_cfg_path`/`load_cfg_path` 追加第 3 块
   （保持 `CFG_VER=11` 可读旧 9/10/11；缺第 3 块按活动槽迁移）；`recipe_save_slot/load_slot`、`gx9_post.c/h` 冷边；
   本地质感页加冷边行（并保留光晕行，重新排 `ft_row`/`ft_scroll`/触控命中/键盘路由/保存重置行号）；调整页去暗角行并调整
   `adj_row` 索引（本地现有 9 行→8 行）；首页/`gx9_ui_state_t` 同步；写配置迁移 host 测试（参照 `rc_config.py`，适配本地 v11 与光晕）。
2. #4 构图线：`gx9_hud.c/h` grid 绘制与枚举；本地 UI 增加构图线设置入口（可先加入本地工具/显示页，后续再并入辅助页）；
   `prefs.ui_scale` 高 4 位存 `hud_grid`（确认旧 v11 配置中 `ui_scale=2` 保持兼容）；重建 NOVAUI 补「割」。
3. #5 水平仪局部补帧：在本地 HUD 合并 `rx/rw` 画布、`gx9_hud_level_axis_rects`/`gx9_hud_render_level_rect`/`gx9_paint_level_axis_locked`；
   本地 `gx9_hud_before`/主循环加入 8 ms 轮询、前缓冲记录/失效、80 ms 状态刷新、14 ms 局部轴刷新；保留本地浮窗绘制优先与
   中文回退；移植 40 组局部/整帧一致性模拟测试。
4. 测试：`sh build.sh`（`verify_gxld.py`）、`test_host`、`test_color`、`test_effects`、`test_float`、`sim_ui`（新渲染 + HUD 对比）、
   `check_v14.py`（缺字 0）；真机验证质感全局/按卷切换、冷边/暗角、构图线叠加（Fn/黑边/直方图）、水平仪流畅度、配置升级/回退。

### 6.3 Phase C（P2，交互与菜单可选）

1. 先定 **事件位重排**（解决 `EV_OPEN_FLOAT/EV_CLOSE_FLOAT` 与 `EV_OPEN_PEEK/EV_OPEN_CTRL` 撞号）与 **键位优先规则**
   （浮窗 v2 激活时独占；普通取景长按 DISP 才进入双面板；手势在 `g_ldr.flt`/菜单/Q.MENU/半按快门时禁用）。
2. #8/#9 控制中心 + 双面板 + 三边手势：新增 `gx9_ctrl.h`（复用本地 UI 原语，`GX9_CTRL_UI_IMPL` 放进本地 `gx9_ui.c` 末尾）；
   `gx9_ui.c` 增加 `gx9_ui_render_peek_slice_alpha`；`gx9_ldr.c` 接入 `g_ctrl`/`g_drag`/长按 DISP/触控/绘制/动画/HUD/vis 分支；
   移植 `test_rc.c` 手势/九宫格用例与 `sim_ui.c` 控制中心/双面板渲染检查。
3. #6 系统页容量环与 #10 选择性菜单调整：本地工具页左卡替换为 `draw_sd_ring`（或新增系统页），显示页第 4 行改为校色入口/或
   保持本地水平仪开关但新增构图线/辅助入口；把 HUD 水平仪开关/构图线入口按本地流程安排，不强行照搬上游 4 行系统页；
   在 NOVAUI 重建后更新字库。
4. 测试：`test_rc`（gesture/CC/容量）、`route_rc2` 风格路由、`sim_ui`、`test_host`；真机覆盖 LCD/EVF/HDMI、原生 Fn 抽屉、
   Q.MENU 让位、半按快门、边缘手势、浮窗与双面板互斥、冷启动/热睡眠恢复。

### 6.4 暂缓/不做

- #7 校色照片对照与 `gx9_lcd.h` 常驻语义（BSS 28,816 B + 固件 FS/JPEG 限制 + 交互面大；除非产品明确要求）。
- #11 上游 NOVAUI 4-bit 资产与 `NOVAUI_MAX_SZ` 提升。
- 照抄上游 `README.md`/`check.sh`/`RELEASE_NOTES_v15.3.md`（不适用于本项目发布/路径）。
- 不修改本地既有纯自定义 LUT 模型、`gx9_cube.c`、`gx9_s5l.c`、`gx9_float.c/h`、中文回退与 GX7MK3 白名单。

### 6.5 移植后的发布同步（不在本次分析执行）

任何 `GX9LDR.BIN`/`NOVAUI.BIN` 变化后，需同步：

- 重建 `NOVAUI_M.BIN`（若新增字符），更新 `gx9-studio/out/NOVAUI.BIN` 与发布资产；
- `gx9-win/res/GX9LDR.BIN`、`gx9-win/res/NOVAUI.BIN`、`gx9-win/src/Consts.cs`（`LdrSha/LdrSize/UiSha/UiSize`、`EmbeddedReleaseTag`、
  `NovaVersion`）、`gx9-win/tools/package-dist.ps1` 的 `校验.txt`、`Tools.cs` 关于页署名；
- `gx9-mac/gx9mac/consts.py`（`LDR_SHA/UI_SHA/LDR_SIZE/UI_SIZE/NOVA_VERSION/APP_VERSION`）与 `gx9-mac` 的 v15.2 未同步项；
- `docs/status.md`、`docs/open-issues.md`、`docs/roadmap.md`、`CHANGELOG.md` 与安装说明（按仓库“事实只写一处”约定）。

---

## 7. 复验方法与证据记录

- **上游获取**：`git fetch nova --tags` 后可直接用 tag `nova-gx9-v15.3`（commit `074a826f…`）与 `nova-gx9-v15.2`
  （commit `9e1b6155…`）做 `git diff --stat`、`git show <tag>:gx9-studio/src/...`；也可从
  `https://github.com/xwx-maker/nova/releases/tag/nova-gx9-v15.3` 核对资产 SHA-256。
- **本地实测**（在临时副本执行 `sh build.sh`，未改工作区源码）：
  - 本地基线：`GX9LDR.BIN` 118,372 B / SHA-256 `26f1ac3529943251f060b0502775925f7a260db5d84f678873acbc2e95f068b9`，
    `__image=0x04758000..0x04774e64`，`__bss=0x04774e68..0x047c86f0`，`verify_gxld` PASS（0 FPU/NEON、11 trampolines）。
  - 上游 v15.3：`GX9LDR.BIN` 146,172 B / `48b02ef4…`，text/data/bss = 146,120/52/381,488，
    `__image=0x04758000..0x0477bafc`，`__bss=0x0477bb00..0x047d8d30`（与 release asset 147,248 B / `ad4f4226…`
    的差异来自重建工具链版本；BSS 与 release notes 的 381,488 B 一致）。
  - 上游 v15.2：`GX9LDR.BIN` 125,748 B / `3688c7ea…`，bss 339,984，用于计算 v15.2→v15.3 增量。
- **字库扫描**：解析 `gx9-studio/out/NOVAUI.BIN` 的 `NVUI` v4 字体表（F0/F1/F2 各 737 字形，CJK 629）与源码字符串字面量
  （去 `//`/`/* */` 注释）对比：本地 v15.2 源码缺字 0；上游 v15.3 全量缺字 56（其中新增功能缺字仅「割」U+5272；
  另 55 个为本地已删除的胶片描述字符）；上游 v15.2→v15.3 NOVAUI 字形差异与段偏移已核对（非字体段无新增资产）。
- **未修改清单**：`gx9-studio/`、`gx9-win/`、`gx9-mac/` 源码均未改动；仅在 `docs/analysis/` 新增本文并更新索引；
  未提交 git。
