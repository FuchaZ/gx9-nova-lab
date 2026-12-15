# LUT 浮窗 · nova-gx9 接入点（2026-12-15）

> 状态：**真机验证通过（v2，2026-12-15 用户：完全符合预期）**。代码工作区 `../gx9-nova-gx9`（分支 `feat/lut-float`，
> 基线 `nova/nova-gx9` @ `f99a3c0` = NOVA GX9 v12.0）。本文记录读完
> `gx9-studio/src/gx9_ldr.c` / `gx9_hud.c` / `gx9_ui.c` 后的接入点与约束；
> 版式/键位参考旧 navv A 路线 `archive/legacy/port/gx9/navv4/nav_float.c/.h`。行号基于 `f99a3c0`。
> **2026-12-15 追加**：LUT 统一为 SD 卡 S5L 文件（上限 64，自带 56 条也转 S5L）；**真机复测通过（用户：本轮完全正常）**（§7.7）。

## 0. 一句话

nova-gx9 的显示是 `GX9_HUD_SITE`（`0x047f9e0c`，eglSwapBuffers 内 present 前）钩子
`gx9_hud_before()` 直接写 `incoming` 的 OSD0/OSD1 叠加层（864×480 可见、stride 5120、
像素 `0xRRGGBBAA`、低字节是 alpha）。**没有旧 navv 的 swap 漏斗 / front-back 语义，也不需要
"不冻结交换"处理**：处在 Live View 时不整屏覆写就是实时取景。浮窗只做一件事：
在 `gx9_hud_before()` 的 Live View 分支里，把 LUT 卡片（320×368、8 行×34 px、烟熏玻璃
alpha 148）渲染到 `g_band_buf`，再按卡片矩形 blit 到 `incoming`（1:1 LCD 坐标）。其余状态、
按键、LUT 数据与持久化都在现有任务/队列路径上，不动钩子里的 I/O。

## 1. 基座事实（与旧 navv 的差异）

| 维度 | 旧 navv A 路线 | nova-gx9 v12.0 |
|---|---|---|
| 显示 | `0x0480A442` swap 漏斗；`hook_swap` 抑制/放行；`FTARGET=1` front buffer；软件 alpha 混合取景像素；`return 0` 正常交换 | `GX9_HUD_SITE` → `gx9_hud_before()`（`gx9_tramp.S:37-50`）；present 前写 `incoming`（`GX9_OSD0/1`，`incoming` 由 `GX9_VOU_DISP_GEOM` 的 front 推导；`GX9_VOU_SCAN_PTR0` 未在 `gx9_ldr.c` 使用）；OSD 是带 alpha 的叠加层（alpha=0 露取景；HUD 的 alpha=42/165/224 半透明元素真机正常；原生 Fn 抽屉检测依赖低字节 alpha） |
| 浮窗绘制 | `nav_float_draw()` 画 band_buf，`nav_float_blit()` 逐像素软件混合到 front | 画到 `g_band_buf`（每带 864×16）；`gx9_osd_blit_cached()` 拷贝并 `dcache_clean_invalidate`；卡片 alpha 由显示层合成；如需保守可读 incoming 软件预混合（未验证必要）。画布与 OSD 都是 `0xRRGGBBAA`（`hud_blend_over` gx9_hud.c:33），**不像旧 navv 需要 0xAARRGGBB→0xRRGGBBAA 转换** |
| 版式 | 320×368 @ (20,56)，8 行×34 px，`FL_GLASS_A=148` | 同规格；位置需避让 nova-gx9 HUD 区（见 §4） |
| 键位 | UP/DOWN、SET、LEFT/RIGHT（强度 0..10 档）、AF/AE 开关、Fn2 退出；长按 UP/DOWN 连续（450/250 ms） | 同（10% = `strength` ±10）；唤起键待确认（推荐长按 AF/AE，保留长按 MENU 全屏菜单） |
| LUT 数据 | `nav_lut_*` + `NOVALUTS.BIN` / S5L 4 槽 + `NOVAUI.LUT` | `g_ldr.lut_count` / `g_lut_meta[]` / `g_cats[]` / `g_favs[]`；`gx9_apply_lut_slot()` / `gx9_stream_lut_blob()`；强度 `g_cur_rec.strength`（0..100）；持久化 `GX9CFG.BIN`（`g_cfg_dirty` debounce 自动存） |

## 2. 渲染接入点（`gx9_ldr.c` / `gx9_hud.c` / `gx9_ui.c` / `gx9_tramp.S`）

钩子链（**无需新增钩子 / trampoline**）：

- `gx9_tramp.S:37-50` `gx9_hud_tramp`：`bl gx9_hud_before` → tail-call `GX9_EGL_PRESENT_FN|1`。
- `gx9_ldr.c:1680` `gx9_hud_before()`：每帧、present 前、`g_ui_draw_lock` 保护（1689-1692），
  分支顺序：
  1. `1698` `g_ldr.open && !peek` → 全屏 UI（**不叠浮窗**，全屏菜单优先）；
  2. `1709` `g_ldr.open && peek` → 全屏 UI；
  3. `1717` `g_prefs.custom_hud_on` → `gx9_paint_custom_hud_target_locked(incoming)`（1457）；
  4. `1729` stock Live View → `gx9_paint_lv_stock_target_locked(incoming)`（1507）。

接入：只在分支 3、4 里加 `if (g_ldr.flt)`；分支 1、2 不动。改完后加锁语义保持原样
（custom 分支 1718 置 `g_ui_draw_lock=1..0`，stock 分支 1731 同）。`g_band_buf` 被 .cube work /
peek / diag 复用（213-225），必须在锁内使用。

### 2.1 定制 HUD 开（`gx9_paint_custom_hud_target_locked`，1457）

- 现状：30 个 16 px 带：`gx9_hud_render_band(&g_hud_st, y, 16, &g_band_buf[0][0])` →
  `gx9_osd_blit_cached(GX9_OSD0/1, ...)`；`fn_drawer_open` 时只 blit `0..HUD_FN_OPEN_X0(708)`，
  折叠时保留 `x=800..863 / y=200..439` 的原生 Fn 触控标签（1476-1504）。
- 接入：在 `gx9_hud_render_band` 之后、blit 之前调用
  `gx9_float_draw_band(&g_float_st, &g_band_buf[0][0], y, 16)`——往同一 band 画布以 SRC_OVER 叠卡片
  （非卡片区不改带像素；hud 先清 0 再写元素）。blit 照旧（全宽或让出区）。卡片关闭时该带自动
  回到 HUD/透明，**无残留**。卡片矩形须落在安全区：`x < 708`（避开 800..863/y=200..439 与展开让出区）。

### 2.2 stock Live View（`gx9_paint_lv_stock_target_locked`，1507）

- 现状：只做三件事——`gx9_hud_clean_native_level_box`、负 vignette 叠加、LV badge（1523-1540）——
  都是局部操作，不整屏覆写。
- 接入：在该函数末尾（或 1729 调用前）若 `g_ldr.flt`：
  - 对 `FL_RECT_Y..FL_RECT_Y+FL_RECT_H` 覆盖的每个 16 px 带：
    `gx9_float_draw_band(&g_float_st, &g_band_buf[0][0], y, 16)`；
    仅把卡片矩形 blit 到目标：`gx9_osd_blit_cached(fb, FL_RECT_X, y, FL_RECT_W, sh, &g_band_buf[by][FL_RECT_X], UI_SCR_W)`
    （`b0/b1` 按 `target_fb` 规则：0 = OSD0+OSD1 双写，incoming = 只写 incoming）。
  - **卡片矩形外一像素不写**（同旧 navv 契约）：不要整带 864 宽 blit（stock 模式其余区域有原生 OSD）。
- 退出清理：stock 模式关闭浮窗后卡片像素仍留在 incoming（custom HUD 模式每帧整带重写自动清）。
  关闭路径需把卡片矩形清透明：`gx9_osd_clear_stride_cached(GX9_OSD0/1, stride, FL_RECT_X, y, FL_RECT_W, h, g_zero_row)`
  （参考 `gx9_clear_fullscreen_both` 1664，持 `g_ui_draw_lock`），或退出后前几帧在 hook 里清。
  清两片 OSD（target 0）更稳。

### 2.3 非 1:1（EVF / HDMI）

`gx9_get_disp_geom`（1047）在非 1:1 时给出 `dst_ox/oy/w/h`，现有路径走
`gx9_osd_blit_scaled_cached`（`gx9_ui.c:2787`）。第一版可 gate 在 `is_1to1`（EVF 不显示浮窗）；
不能整带 scaled blit（会写卡片外像素），后续需要按卡片矩形的缩放 blit。

### 2.4 新模块 / 构建 / 字体

- 建议新模块 `gx9-studio/src/gx9_float.h/.c`：模板取 `gx9_hud.c` 的 band 画布
  （`hud_cv_t`:27、`hud_blend_over`:33、`hud_put`:49、`hud_fill_rrect`:75、`hud_stroke_rrect`:100、
  `hud_draw_text`:279，输出 `0xRRGGBBAA`）；或复用 `gx9_ui.c` 的 `cv_t`:378 / `blend_rgba`:386 /
  `fill_rrect`:545 / `stroke_rrect`:583 / `draw_text_clip`:780 / `draw_text`:907
  （但目前是 `static`，要么 expose 要么独立模块自带画布——推荐独立模块，接口仿 hud）。
- 字体：`gx9_ui.c:140-150` `gx9_ui_get_font_v2(0/1)` / `gx9_ui_get_font_wm()`（NOVAUI.BIN v4）。
  在 `gx9_ldr.c:1888` `gx9_load_ui_assets_from_sd()` 的 1900 行旁边加
  `gx9_float_set_fonts(gx9_ui_get_font_v2(0), gx9_ui_get_font_v2(1), gx9_ui_get_font_wm())`
  （同 `gx9_hud_set_fonts`）。
- 构建：`gx9-studio/build.sh` 加 `gx9_float.c`（同 hud 用 `CFLAGS_HOT` 编译到 `out/gx9_float.o`
  并链接进 ELF；`gx9_float` 渲染在帧钩子里，`-O2`）。
- Host：`tools/test_host.c` 加 `test_float`（混合/裁剪/8 行窗口/键纯函数）；
  `tools/sim_ui.c` `#include "../src/gx9_float.c"` 产出 864×480 预览 ppm。

## 3. 状态 / 按键接入点

- 新增状态：`gx9_ldr.c` 加 `g_ldr.flt`（`gx9_ldr_state_t` 139-181）或独立
  `static volatile u32 g_float_open` + `gx9_float_state_t g_float_st`（仿 `g_hud_st` 260）。
  不改 `g_ldr.open` 语义：它仍是全屏菜单（`gx9_vis_before` 1319、sentinel shield 3660、
  `gx9_hud_before` 1698 都以它为准）。
- 互斥：`g_ldr.open`（全屏）与 `g_ldr.flt` 不同时激活。`do_open`（3118 `EV_OPEN_MENU`）时清 `flt`；
  全屏 `gx9_close_menu_cleanly`（2707）回 Live View（不自动恢复浮窗）。

### 3.1 `gx9_key_after`（493，100 Hz key scan 钩子；只推事件，**不读卡/不 rebuild**）

- 现状：
  - `g_ldr.open` 分支（527-557）：吞 `NAV_SWALLOW_MASK`（45-47，**不含 `GX9_K_FN2`**）、
    `q_push(pressed)`、拨盘 `EV_DIAL_INC/DEC`；半按快门上升沿 → `q_push(EV_CLOSE_MENU)`（529-533）。
  - `wait_release`（559-571）：释放前持续吞 `NAV_SWALLOW_MASK`，最多 120 scans。
  - plain Live View 下长按 `GX9_K_MENU` ≥ `HOLD_SCANS`（26 行 `50u`，100 Hz → ~0.5 s）→
    `g_ldr.open=1; q_push(EV_OPEN_MENU)`（583-611）；未到阈值松开时
    `replay_bits=GX9_K_MENU; replay_scans=8` 补发短按（613-617）。
  - 离开 `0x1001` 清零 hold/replay（575-581）。
- 新增浮窗分支（优先级建议：`open` > `flt` > `wait_release` > live）：
  - 吞 `NAV_SWALLOW_MASK | GX9_K_FN2`，`q_push(pressed)`、拨盘 `EV_DIAL_INC/DEC`；半按快门上升沿 →
    `q_push(EV_CLOSE_FLOAT)`（同 529-533）。
  - 唤起（**推荐**）：长按 `GX9_K_AF_AE_LOCK` ≥ `HOLD_SCANS`（plain Live View、未 open/未 flt）→
    `g_ldr.flt=1; q_push(EV_OPEN_FLOAT)`；按住期间先吞掉 held/pres/rel/rep 的 AF/AE 位（同 MENU 长按
    586-589）；未到阈值松开 → `replay_bits=GX9_K_AF_AE_LOCK; replay_scans=8` 补发短按（613-617），
    保留相机短按 AF/AE 锁。保留长按 MENU → 全屏菜单（已真机验证）。可选：浮窗内长按 MENU →
    关浮窗 + 进全屏菜单。
  - `Fn2` 退出：`GX9_K_FN2`（`sdk/gx9.h:261`，0x00100000）不在 `NAV_SWALLOW_MASK`，浮窗内必须吞；
    退出后**保持吞到松开 + 少量 scans**（旧 O15 教训：否则相机看到同一次 Fn2 弹 Q.MENU）——可复用
    `wait_release` / `wait_release_scans` 机制并把 `GX9_K_FN2` 纳入其清理位。
  - 离开 `0x1001` 时（575-581）同时清浮窗长按状态。

### 3.2 主循环 `gx9_ldr_step`（2977，20 ms ≈ 50 Hz，task 上下文）

- 队列解析（3092-3111）：现有 `ud/lr/dial/btn_set(MENU)/btn_del/btn_disp/btn_afae`；新增
  `btn_fn2 = ev & GX9_K_FN2`。方向映射：`DOWN` ud++ / `UP` ud--（3109-3110）；`dial`（拨盘）。
- 新增 `else if (g_ldr.flt)` 状态机（放在 `if (g_ldr.open) { ... }`（3130）之后；`do_close` 3113 对
  浮窗即 Fn2 关闭；`do_open` 3118 时清 flt）：

| 输入 | 浮窗动作 | 现有 API（`gx9_ldr.c`） |
|---|---|---|
| UP / DOWN | catalog 上/下一行（8 行窗口循环；含可选 OFF 行） | 浮窗 sel/scroll + `gx9_apply_lut_slot(slot, keep_fav_cat)`（2629）或 `gx9_step_film(±1)`（2644，选择即生效时） |
| 长按 UP/DOWN/LEFT/RIGHT | 按住 450 ms 后每 250 ms 重复（旧 `FL_REP_DELAY/PERIOD`） | `gx9_ldr_step` 用 `g_ldr.raw_keys`（507）+ `sys_ticks()` 同键计时（step 50 Hz；`gx9_key_after` 只给 0→1 沿） |
| SET（`GX9_K_MENU`） | 重新应用当前行 | `gx9_apply_lut_slot()` |
| LEFT / RIGHT | 强度 ±10%（0..100） | `g_cur_rec.strength = clamp_i(strength ± 10, 0, 100); gx9_mark_recipe_edited();`（2698 → rebuild graded LUT + `recipe_save_slot` + cfg dirty） |
| AF/AE（`GX9_K_AF_AE_LOCK`） | LUT 开/关 | `g_ldr.lut_enabled ^= 1; gx9_sync_isp_state();`（699）+ `g_cfg_dirty=1; g_cfg_wait_ticks=0;`（同 `UI_HIT_TOGGLE_LUT` 2744-2749；开启时按需 `gx9_apply_lut_slot`） |
| Fn2 | 关闭浮窗 + 清卡片矩形 +（可选）立即存 cfg | 新 `gx9_close_float_cleanly()`（参照 `gx9_close_menu_cleanly` 2707） |

- 数据快照 `gx9_float_refresh_state()`（task 上下文）：仿 `gx9_ui_refresh_state()`（926）/
  `gx9_hud_refresh_state()`（1186），把 8 行窗口的 name/slot/active、当前 `film_name`、`active_slot`、
  `strength`、`lut_enabled`、类别名、语言等填进 `gx9_float_state_t`；hook 里只渲染 snapshot。
  行映射复用 `gx9_ui_refresh_state()` 1005-1040 的逻辑（`g_ui.shelf_tiles` 每页 12 个；浮窗 8 行窗口
  可复用同一映射或按 `g_cats[cid].start_idx+pos` / `g_favs[]` / `g_pack_lut_count+pos` 重算）。
- LUT 读卡：`gx9_apply_lut_slot` → `gx9_stream_lut_blob`（1904）：当前 slot 仅 rebuild；否则读
  `NOVALUTS.BIN` 一条 2187 B（`NLUT_REC_SIZE 2212`、`g_nlut_raw_buf` 188）或 `.cube`
  （`gx9_cube_load_hw` 1918，33³ 慢）——**全部在步进/任务上下文调用，绝不在 hook**。若选择即生效
  （旧 `live` 语义），每次 UP/DOWN 触发一次读卡（与现有全屏菜单 `gx9_step_film` 一致，v12 真机可用）；
  不新增多槽缓存（见 §5）。
- 自动保存：`g_cfg_dirty` 的 40 tick（~800 ms）debounce 已在 3697-3702（`gx9_st_plain_liveview()` 时
  `gx9_save_cfg_path(CFG_PATH_SD)` 写 `GX9CFG.BIN`）。浮窗动作标脏即可；**不新增 store 键**。
- 离开 Live View / 唤醒 / reset 清理：
  - `tick_wake || scr_wake`（2992-3012）：清 `g_ldr.open` 时并清 `flt`（并清卡片/置 force repaint）；
  - `cur_scr != 0x1001`（3072-3080）：同样；
  - watchdog（509-525）清 open 时清 flt；
  - `disabled_session`（3601）与 warm resurrect（4328 / 4388 / 4502 `gx9_sd_entry` reentry）复位。
- `gx9_vis_before`（1319）：现状只在 `g_ldr.open` 时遮 Planes A/B/C（原生对焦框/水平仪/peaking）。
  浮窗是 Live View 实时叠加 → **不要**扩大 vis_before 遮罩（保留原生对焦框；卡片矩形若覆盖会盖住
  该块原生 OSD，可接受）。

## 4. 版式与避让（常量化）

- 沿用旧 A 路线：`FL_W=320`、`FL_H=368`、`FL_ROW_H=34`、`FL_ROWS=8`、`FL_HEAD_Y=FL_Y+46`、
  `FL_LIST_Y=FL_Y+53`、footer/bar（`nav_float.h:30-49`）；`FL_GLASS_A=148`；palette：
  琥珀 `#F0AD14`、玻璃 `#0B0D12`、frosted 边框 alpha 0x32、hairline 0x24、track 0x28、
  knob `#F4F6F9`（`nav_float.c:31-45`）。
- nova-gx9 让出区（**卡片矩形不得进入**）：
  - `HUD_NATIVE_FN_X0=800`、`HUD_NATIVE_FN_Y0=200`、`HUD_NATIVE_FN_Y1=440`
    （折叠时 x=800..863 / y=200..439 的 3 个原生 Fn 触控标签，`gx9_hud.h:14-19`）；
  - `HUD_FN_OPEN_X0=708`（展开时 x=708..863 全高让出，`gx9_ldr.c:1476-1504`）。
- HUD 左栏 `x=0..47`（模式圆/状态堆叠/`LUT` 徽标）、右栏 `x=816..863`（电量环/EV/时钟）、
  底部读数 `y=439..466`、顶部 film whisper `y≈15..40`、HUD 直方图 `x=576/618..742, y=442..466`。
  推荐卡片 `x=52, y=56, w=320, h=368`（x=52..372、y=56..424；不压 48 px pillarbox、不压底部读数、
  `x<708` 自动避开 Fn 区）；旧 navv 的 `x=20` 会压左栏 → **位置待确认（建议 52,56）**。
  `fn_drawer_open` 时卡片 x<708 自动安全，无需额外裁剪。
- 字体复用 NOVAUI.BIN v4；文案可复用 `gx9_ui.c` 的中英常量/`L(st, cn, en)` 风格（浮窗文案在代码里，
  NOVAUI.BIN 是字体图集不是语言包）；无需新资源包。
- 内容建议：header `LUT` + amber 竖条 + 计数（当前/总数）+ 当前类别名；8 行窗口（OFF 行可选，见 §6）；
  选中行 amber 底（alpha 240）+ 暗色字；底部强度条 + `%` + 状态点（绿 = `g_ldr.lut_enabled &&
  slot == active_slot`，灰 = off）；右侧 tag 可选（旧版是 17/9，新版可显示 NLUT/CUB 或省略）。

## 5. 约束与测试

- 体积 / BSS：`GX9LDR.BIN` 105,868 B / cap `0x38000`（229,376 B）；`__bss_end ≤ 0x047df000`，
  v12 基线实测余 6,240 B 距 `0x047df000`（10,336 B 距 `0x047e0000`；`gx9_ldr.c:948` 的
  `ram_free_kb`；`verify_gxld.py` 校验）；本次实现后余量见 §7.2（v2 余 664 B；§7.7 统一 S5L 后余 3,160 B）。浮窗状态 + renderer
  静态只几十~几百字节；**不要加 8 槽 LUT 缓存**（8×~2.9 KiB ≈ 23 KiB 顶穿 BSS）。带缓冲复用
  `g_band_buf[16][864]`（55,296 B）与 `g_zero_row`。
- zero-FPU / ABI：`-mfloat-abi=soft -ffreestanding -nostdlib`；`verify_gxld.py` 检查 0 VFP/NEON、
  0 nand/flash/eep 写符号、全部 tramp 的 BL 在 ±16 MiB（不新增 trampoline）。保持 `hud_blend_over`
  的常量 `/255` / shift 风格，避免链 `__aeabi_uidiv`（旧 `nav_float` 的 `fl_div` 原因）。
- 性能：custom HUD 每帧本来 30 带渲染 + blit（真机可用）；浮窗只叠加相交带（320×368 → 23/30 带），
  `-O2` 编译；不写卡 I/O；每帧只写卡片矩形（stock）或既有整带（custom HUD）。
- Host：`tools/test_host.c` 加 `test_float`（混合/裁剪/8 行窗口/键纯函数）；`tools/sim_ui.c` 渲染
  864×480 预览 ppm（取景底图 + 卡片）。
- 构建：`gx9-studio/build.sh` 全量（非 FAST）→ `out/GX9LDR.BIN` → `tools/verify_gxld.py` +
  `arm-none-eabi-size`。
- 真机（用户点头写卡后）：Live View 下浮窗可见 ≥10 s、手在镜头前动取景实时更新、无残留；
  `Fn2` 退出不弹相机 Q.MENU；反复唤起；拍照/回放正常；`GX9CFG.BIN` 落盘（选择/强度保持）；
  custom HUD on/off 两种都测；原生 Fn 抽屉展开/折叠不遮挡；UI scale 不影响（浮窗自绘固定 px）；
  EVF 若 gate 则确认 EVF 不显示浮窗、回 LCD 恢复。
- 回归注意：不动 `gx9_hud_before` 的 `g_ldr.open` 分支与 `gx9_vis_before`；不改 `g_ldr.open`
  全屏菜单语义；不动 `gx9_apply_lut_slot` / `gx9_stream_lut_blob` 的对外读卡协议（§7.7 仅扩展自定义槽：
  先试 S5L、`.cube` 回退；内置 NLUT 路径不变）；不改
  `gx9_ui_hit_test` / 8 页渲染（触摸菜单不变）；`gx9_key_after` 的 `NAV_SWALLOW` 语义不变（仅新增
  浮窗分支）；`gx9_ldr_state_t` 扩展需保持同镜像内 warm-DRAM 检查兼容（`gx9_task_alive` magic /
  `task_gen` 不变）。

## 6. 决策项（已按推荐默认实现，见 §7）

1. **唤起键**：推荐**长按 AF/AE ≥0.5 s 进浮窗**，长按 MENU 仍开全屏菜单（与旧 navv 一致，不破坏现有
   真机菜单习惯）。备选：长按 MENU 改开浮窗、浮窗内再进全屏菜单。
2. **catalog 范围**：推荐**当前类别（`active_cat`）+ 可选 OFF 首行 + 8 行滚动**（与 `gx9_step_film` /
   Shelf 页语义一致）；备选全量 56+ 平铺跨类别。
3. **选择即生效（旧 `live`）还是只选 SET 应用**：推荐**选择即生效**（与现有 `gx9_step_film` / 菜单
   拨盘体验一致，v12 真机单槽读卡切 LUT 已流畅）；若真机觉卡顿再改为"移动只选 / SET 应用"。
4. **卡片位置**：推荐 **(52,56) 320×368**（避左 48 px 栏 / 底部读数 / Fn 区）；备选沿用旧 (20,56)。

## 7. 实现记录（2026-12-15，离线完成，未上机）

> 用户 2026-12-15 指示"直接推进"，按 §6 推荐默认实现；工作树 `../gx9-nova-gx9` 分支 `feat/lut-float`。

### 7.1 改动清单

| 文件 | 改动 |
|---|---|
| `gx9-studio/src/gx9_float.h` / `.c`（新增） | 卡片渲染器：8 行×34 px、320×368 @ (52,56)、圆角 12 + 1 px 霜边、烟熏玻璃 alpha 148（直接覆写保真）、琥珀 `#F0AD14`、OFF 行 + 当前类别 catalog 行、`STD`/`CUB`/`OFF` 标签、右侧滚动条、底部强度条（0..100%）、NOVAUI.BIN v4 字体（fwm 标题 / f0 行+计数 / f1 百分比）；波段画布 0xRRGGBBAA、SRC_OVER；`gx9_float_draw_band()` 只清/画 `GX9_FLT_RECT`；头文件含编译期几何断言（避开左 48 px 栏 / 底部读数 y=439 / HUD_FN_OPEN_X0=708）。 |
| `gx9-studio/src/gx9_ldr.c` | ① `gx9_ldr_state_t` 加 `flt`；`EV_OPEN_FLOAT=0x04000000`/`EV_CLOSE_FLOAT=0x02000000`；新增 `g_flt_st` 快照与 `g_flt_ready/g_flt_hold_kw/g_flt_hold_next/g_flt_remember` 等状态。② 渲染：`gx9_paint_custom_hud_target_locked()` 的 1:1 带循环在 `gx9_hud_render_band` 后叠加 `gx9_float_draw_band`（既有 `g_ui_draw_lock` 内）；`gx9_paint_lv_stock_target_locked()` 末尾仅对卡片矩形覆盖的 16 px 带渲染并 `gx9_osd_blit_cached()` 卡片子矩形（`&g_band_buf[by][GX9_FLT_RECT_X]`, stride 864），卡片外零写入。③ 按键：`gx9_key_after()` 新增长按 `GX9_K_AF_AE_LOCK` ≥ `HOLD_SCANS`(50 scans@100Hz≈0.5 s，plain Live View) → `g_ldr.flt=1; q_push(EV_OPEN_FLOAT)`；按住期间吞 AF/AE 位，未到阈值松开 `af_replay_scans=8` 补发短按；浮窗分支吞 `NAV_SWALLOW_MASK|GX9_K_FN2`、推按下沿与拨盘、半按快门 → `EV_CLOSE_FLOAT`；`Fn2` 关后 `swallow_fn2_until_release` 吞到松开（O15 教训）。长按 MENU → 全屏菜单原逻辑不动。④ `gx9_ldr_step()`：快照初始化/同步；`else if (g_ldr.flt)` 状态机——UP/DOWN/拨盘移动选择（选择即 `gx9_apply_lut_slot`）、LEFT/RIGHT 强度 ±10（`g_cur_rec.strength` + `gx9_mark_recipe_edited`）、SET 重应用、AF/AE 开关（`lut_enabled` + `gx9_sync_isp_state`，记住上次行）、Fn2 关闭（清 OSD 卡片矩形 + `gx9_paint_dirty(DIRTY_NONE)` + 若脏立即 `gx9_save_cfg_path`）；长按连续 `gx9_float_repeat_tick()` 用 `g_ldr.raw_keys` + `sys_ticks()`（450 ms 延迟 / 250 ms 周期，同 nav_float）；`gx9_float_sync_state()` 末尾持 `lock_scratch` 调 `gx9_ui_refresh_state()` 同步 LV `[LUT]` badge。⑤ 清理：wake (`tick_wake/scr_wake`)、离开 `0x1001`、watchdog（置 `g_flt_clear_pending`，step 顶部清）、工具禁用、warm resurrect、`gx9_sd_entry` reentry 统一清 `flt/ready/hold` 并清卡片；`gx9_load_ui_assets_from_sd()` 调 `gx9_float_set_fonts()`。 |
| `gx9-studio/build.sh` | 本机工具链/Python 回退（`arm-none-eabi-gcc` 不在 `$ROOT/toolchain/...` 时用 PATH；`python3` 缺失时用 `python`）；`gx9_float.c` 用 `-Os` 编译（`-O2` 会使 image 超 BSS 上限 540 B）并链接。 |
| `gx9-studio/tools/test_float.c`（新增） | host 单测+预览：关闭不写像素；卡片矩形外 0 像素；玻璃 alpha 148 统计；波段确定性；scroll/sel/strength 变化只改矩形内；输出 PPM（叠加假取景底）。 |
| `gx9-studio/.gitignore` | 忽略本地 `gx9-studio/out/`（构建产物）。 |

### 7.2 构建 / 静态验证（离线，本机 GCC 14.2.1）

- 命令：`cd ../gx9-nova-gx9/gx9-studio && PY=python sh ./build.sh`。
- 结果（PASS）：
  - `GX9LDR.BIN` = **112,064 B**，`sha256 10230b6482259b1ebee8ede8a21f8d4e796dab88a4f50a5c11ef231b3f051a98`；`__image = 0x04758000..0x047735c0`（109.4 KiB）；
  - `__bss = 0x047735c0..0x047decf8`（429.8 KiB）；距 `0x047df000` 链接上限余 **0x308 = 776 B**，距 `0x047e0000` loader 余 **4,872 B**；
  - `verify_gxld.py`：0 VFP/NEON、10 条 trampoline BL 全在 ±16 MiB、无 nand/flash/eep 写符号；`arm-none-eabi-nm` 查无 `__aeabi_*div` 符号；
  - 基线对照（同工具链，f99a3c0 快照）：`GX9LDR.BIN` 106,720 B，`__bss_end=0x047dd7a0`，距 `0x047df000` 6,240 B → 本次实现消耗约 5.5 KiB image+BSS 预算，后续再加功能前需先腾余量。
  - 注：`dist/GX9LDR.BIN`（105,868 B / `e3e71b60…`）是上游发行镜像，与源码重建（基线 106,720 B / `313da6fa…`）不同，勿拿 dist 的 hash 对比重建产物。
  - 注意：`__bss_end` 必须保持 ≤ `0x047df000`（ld 脚本 ASSERT）且 `verify_gxld.py` 另打印到 `0x047e0000` 的 margin；两条数字别混。
- `tools/test_float.c` host 测试（GCC LLVM-MinGW）：
  ```
  gcc -std=c99 -O2 -Wall -Wextra -Werror -DGX9_HOST_TEST -I sdk -I src \
      tools/test_float.c src/gx9_float.c -o "$TMPDIR/test_float.exe"
  "$TMPDIR/test_float.exe" dist/NOVAUI.BIN "$TMPDIR/float_preview.ppm"
  ```
  → `ALL gx9_float HOST TESTS PASSED`（nz=118,940、glass-alpha=102,004、max-alpha=255、outside=0）。
- 现有 `tools/test_host.c`（含 `dist/NOVALUTS.BIN` 参数）编译并 `ALL v12.0 HOST TESTS PASSED`；`tools/sim_ui.c` 可编译（未改其输出）。

### 7.3 已采用的默认（对应 §6）

1. 唤起：长按 **AF/AE ≥0.5 s** 进浮窗；长按 **MENU** 仍开全屏菜单；**Fn2** 退出。短按 AF/AE 在未达阈值松开时通过 8-scan replay 交还相机（不破坏 AE 锁）。
2. catalog：**当前类别（`active_cat`）+ 首行 OFF + 8 行滚动**；收藏/我的 LUT 类别沿用 g_favs / pack+cube 映射。
3. **选择即生效**（UP/DOWN 移动即 `gx9_apply_lut_slot`；SET 重应用；LEFT/RIGHT 强度 ±10，0..100；AF/AE 开关）。
4. 卡片位置 **(52,56) 320×368**，避开 HUD 左/右栏、底部读数与 Fn 让出区（编译期 `#error` 守卫）。

### 7.4 已知限制 / 真机前待确认

- **真机验证（v1 首测 + v2 复核，2026-12-15）见 §7.6**：v2 用户反馈“完全符合预期”。真机验证清单见 §5（重点：关闭后无残留、Fn2 不弹 Q.MENU、AF/AE 长按误触/短按 AE 锁、custom HUD on/off、GX9CFG.BIN 持久化）。
- EVF/HDMI（`gx9_get_disp_geom().is_1to1 == 0`）：第一版**不绘制浮窗**（仍可长按唤起/按键/退出，只是 EVF 不显示）；后续需按卡片矩形的缩放 blit。
- stock LV（custom HUD OFF）下卡片矩形直接覆盖 OSD 层该区域的相机原生元素（对焦框/水平仪线等），半透明玻璃透出的是取景视频；退出时清卡片矩形为透明，等相机/固件重画该区域原生 OSD。
- 卡片内不切类别（类别由全屏菜单切换）；卡片只列当前类别行 + OFF。
- 余量：`__bss_end` 距 `0x047df000` 仅 776 B，继续加代码/静态数组前需评估或压缩。
- 卡片文本按单字节 ASCII 渲染（`u16 cp=(u8)*s++`，同 `gx9_hud.c`）；当前卡片文案全英文（`LUT`/`OFF`/`STD`/`CUB`/`%`/LUT 名）。若以后加中文标签需按 `gx9_ui.c:662` 的 `utf8_next` 方式解码（NOVAUI v2 字体含中文）。

### 7.5 并行静态审计（2026-12-15，只读 + `$TMPDIR` 快照）

- 核对 `f99a3c0` 接入点行号全部一致；纠正：`incoming` 由 `GX9_VOU_DISP_GEOM` 的 front 推导，`GX9_VOU_SCAN_PTR0` 未用；`GX9_OSD0/1` blit stride 固定 5120，浮窗只在 1:1 画。
- 基线独立构建结果与主会话一致：106,720 B、`__bss_end=0x047dd7a0`、距 `0x047df000` 6,240 B（10,336 B 距 `0x047e0000`），无 `__aeabi_*`；`test_host` 全 PASS、`sim_ui` 可运行（12 ppm；cwd 需有 `out/`，`test_cube_file` Windows 落 `C:\tmp\`）。
- 字体实测：v2[0] lineH=24/502、v2[1] 29/502、v2[2] 38/312、wm 35/95；三套 v2 含 ASCII+中文，wm 仅 ASCII。卡片采用 v2[0]@256 行、v2[1]@180 百分比、wm@200 标题（与建议一致）。
- 已按审计修正：`flt` 字段追加到 `gx9_ldr_state_t` 末尾（保 warm-DRAM 旧偏移）；stock LV 静止无 swap 时 12 Hz 重绘 front 的兜底（`g_last_hud_swap_tick` 在 stock present 也更新）；`gx9_close_menu_cleanly()` 清 `flt`；文档余量数字改为实测口径。
- 仍未覆盖/已接受：stock 退出清两片 OSD 卡片矩形会抹掉该矩形内原生 OSD（等固件重绘）且 task 清 front 与 present 有理论竞态；EVF/HDMI 非 1:1 不显示；`build.sh` 工具链回退依赖 PATH 有 `arm-none-eabi-gcc`。

### 7.6 真机首测、v2 修复与复核通过（2026-12-15）

- **v1 首测（用户，真机 `10230b64…`，112,064 B）**：整体符合预期（唤起、取景实时、选择/强度/滚动、HUD/持久化等）；
  **Fn2 退出无效**，仅半按快门/对焦可退出；追加需求：**SET 确认后浮窗自动隐藏**。测试后 `GX9CFG.BIN`
  更新为 `da8f8495…`（持久化路径工作）；`GX9BOOT.RUN` 重建。
- **根因（静态）**：
  - 实体 Fn2/Q.MENU 不只出现在 group A（`evt+0x00`）的 `GX9_K_FN2=0x00100000`；它还可能被映射为
    `GX9_K_DELETE(0x80)/GX9_K_Q_MENU(0x2000)/GX9_K_PLAY(0x20)`（v12 菜单的 `btn_del` 组），或出现在
    **命令键 group D**（0x54 字节记录 `evt+0x44..0x53`，由 `KEY_PACK` 内 `record_writer` 写入，掩码来自
    `[raw+0x3C] ← [0x05ecac60+0x40]`；raw 布局 `0x80`（旧 navv K_FN2）或 logical `0x00100000`）。
  - v1 浮窗分支吞了 `btn_del` 却在状态机里忽略它；只读/清 group A 四字，未处理 group D。
- **v2 修复（`gx9_ldr.c`）**：
  - 新增 `FLT_GD_FN2_MASK (GX9_K_FN2 | GX9_K_DELETE)` 与 `flt_gd_held/flt_gd_swallow`：浮窗内读
    `evt+0x44` 命中即 `q_push(EV_CLOSE_FLOAT)`，并清 `evt+0x44/+0x48/+0x4c/+0x50` 候选位。
  - 浮窗关闭条件由 `do_close_float || btn_fn2` 扩为 `|| btn_del`；关闭时置 `swallow_fn2_until_release`，
    守卫同时清 group A `GX9_K_FN2` 与 group D 候选位，直到两处都无对应位才释放。
  - `SET` 改为：`gx9_float_apply_row(g_flt_st.sel)` 应用当前行后 `gx9_close_float_cleanly()` 自动收起；
    半按快门仍关闭；其余交互不变。
- **v2 构建（PASS）**：`GX9LDR.BIN` **112,176 B**，
  `sha256 8448c9ae5fbaaa18958f1adc3b53d6cf4e6e8ace93f5620df5c33bdadd693060`；
  `__image=0x04758000..0x04773630`，`__bss=0x04773630..0x047ded68`；
  距 `0x047df000` 余 **0x298 = 664 B**，距 `0x047e0000` 余 **4,760 B**；0 VFP/NEON，无 `__aeabi_*div`；
  host `test_float` / `test_host` 全 PASS。
- **写卡**：v2 已写卡根 `F:\GX9LDR.BIN`（`cmp` 一致）；写前备份 v1 测试后状态
  `../_backups/_card_pre_lut-float-fix1_20261215/`（含测试后的 `GX9CFG.BIN` `da8f8495…`）；原 v12 备份仍在
  `../_backups/_card_pre_lut-float_20261215/`；保留 `NOVAUI.BIN`/`NOVALUTS.BIN`/`GX9CFG.BIN`，清 `GX9BOOT.RUN`；
  卡包快照 `out/card-lut-float-20261215/` 已更新。记录与复核清单见
  [`out/hwlogs/20261215-lut-float-test1/README.md`](../../out/hwlogs/20261215-lut-float-test1/README.md)。
- **v2 真机复核通过（用户，2026-12-15）**：反馈 **“测试完毕，完全符合预期”**——Fn2/DEL/Q.MENU 退出、SET 应用并自动收起、半按快门退出、其余交互（唤起/选择/强度/开关/持久化等）均正常；无残留、不弹相机 Q.MENU。复核后卡上 `GX9CFG.BIN` 为 `28fa6607…`（持久化生效）。**任务收口**。

### 7.7 LUT 上限 64 + 统一 SD 卡 S5L 文件（2026-12-15，真机复测通过）

**最终模型（2026-12-15 用户定稿）**

- **LUT 总数上限 64**；每一个 LUT（自带 56 条 + 用户新增）都是 SD 卡上的 S5L 文件：
  `A:\LUTS\1.S5L .. 64.S5L`（`A:\LUTS\1..64.CUB` 与卡根 `A:\CUSTOM1..8.S5L/.CUB` 仅作回退）。
  自带 56 条占 1..56（`Classic Chrome` … `V-Log to 709`，按 `g_curated_films[]` 顺序），新 LUT 放 57..64
  （`bake_s5l_gx9.py --nova-slots --start 57`）或替换任一槽。`NOVALUTS.BIN` 不再需要（仅无 S5L/CUB 文件时
  兼容回退旧 NLUT/GX9L 包）。
- **自带 56 条也是 S5L 文件**：`tools/nova_builtin_to_s5l.py` 从 `NOVALUTS.BIN`（`bd14acf9…`）按
  `g_curated_films[]` 导出 `1.S5L..56.S5L`（22,660 B/张）：
  - 原 9³ 6-bit 表（`(iy*9+icb)*9+icr` 布局）的原节点放到 17³ 网格偶坐标 `0,2,...,14,16`（bit-exact：
    值写 `q*4`，固件 `(v+2)>>2` 还原 q）；奇数节点三线性插值（GX9 不读）。
  - S5L1 头 flags `BEEF9|YCBCR17`、BEEF 零块、CRC32、title=精选名。
  - 生成结果用实际 C 读取器 `gx9_s5l.c` 与 `NOVALUTS.BIN` 原表逐条对拍：`ok=56 fail=0`。
- **UI 与扫描**：`gx9_scan_custom_cubes` 改为扫描 `A:\LUTS\1..64.S5L`（每个槽先 `.S5L` 再 `.CUB`，
  回退卡根 `CUSTOM1..8`）；全部归入“我的 LUT / SD LUT”统一类别（`CAT_MYLUT_ID`），内置 7 大类取消；
  `cat_count=0` 时侧栏显示 ★收藏 + 我的 LUT 两个虚拟标签（`gx9_step_category` / 货架按键条件已放宽）。
  旧 `GX9CFG.BIN` 布局保持 96 recipes（`CFG_MAX_LUTS=96`）可继续读取；`MAX_LUTS=64`、`MAX_SD_CUBES=64`。

**代码改动（worktree `../gx9-nova-gx9` `feat/lut-float`，提交 `3365315`）**

| 文件 | 改动 |
|---|---|
| `gx9_s5l.{c,h}`（新增） | 旧 `nav_lut_s5l.c` 移植：S5L1 头校验 magic/version/flags、CRC32（nibble 表）失败关闭；17³ → 9³ 729 点子集。**首测修复（2026-12-15）**：17³ 改为 1 次 open + 一次读取 body（22,596 B）到调用方 scratch（`g_band_buf` 55 KB）后 RAM 校验 CRC/取点（旧实现逐行 68 B `fw_fread` 约 380 次 + 3 次 open，卡上超过 `HEARTBEAT_MAX=300`/3 s 看门狗会让 `gx9_key_after` 清 `g_ldr.flt`，表现为切一个 LUT 后浮窗自隐藏）；`GX9_S5L_SCRATCH` 400→22,660；33³ 改为大块 CRC + `fw_fseek`/只读 81 个网格行。无新增静态缓冲。 |
| `gx9_ldr.c` | `MAX_LUTS 64`、`MAX_SD_CUBES 64`、`CFG_MAX_LUTS 96`；`gx9_scan_custom_cubes` 统一扫 1..64 S5L（S5L 标题一次 open，不再额外 `fw_fopen` 探测）；`gx9_load_luts_from_sd` 先扫描，0 个文件才回退 GX9LUTS/NLUT；设置 `active_cat=CAT_MYLUT_ID`、`gx9_step_category` 与货架按键允许无内置类；提示文案改 LUT/S5L；容量随 64；读取后重置 `heartbeat` 再 `gx9_build_graded_lut()`。 |
| `gx9_cube.{c,h}` | `gx9_cube_load_hw()` 增调用方 2,187 B 临时表参数（复用 `g_nlut_raw_buf`），删除 `g_cube_tmp_table`。 |
| `build.sh` / `tools/test_host.c` | 链接 `gx9_s5l.c`；host `fw_fopen` 强制二进制；新增 `test_s5l_file()` 合成 17³/33³、标题、坏 magic/CRC/短读。 |
| `tools/nova_builtin_to_s5l.py`（本仓库） | 导出 56 个自带 S5L（见上）；`--out-dir` 指定目录；每生成一张立即逐点 roundtrip 校验并写 `S5L.TXT`。 |
| `tools/bake_s5l_gx9.py`（本仓库） | `--nova-slots` 支持 64 槽 + `--start N`（默认 1；追加新 LUT 用 `--start 57`）。 |

**验证（2026-12-15，离线 + 写卡）**

- 构建 PASS：`GX9LDR.BIN` **113,404 B** /
  `sha256 1c1fb91e96f6589a3238755a425dfd054aa41f35eb98621ba63625ce8b048d5b`；
  `__image=0x04758000..0x04773afc`，`__bss=0x04773afc..0x047de3a8`（距 `0x047df000` 余 **3,160 B**、
  距 `0x047e0000` 余 7,256 B）；`verify_gxld.py` PASS；0 VFP/NEON；无 `__aeabi_*`。
- `tools/test_host.c`（含 `test_s5l_file`）与 `tools/test_float.c` 全 PASS。
- 真实 33³ `.cube`（`gam33`/`warm33`）与 `bake_s5l_gx9.py` 17³ S5L 对拍 maxdiff=1（242/278 个码差 1）。
- 56 个自带 S5L 经 C 读取器对拍原 `NOVALUTS.BIN` 表：`ok=56 fail=0`（逐字节一致）。
- **首测反馈与修复（2026-12-15）**：`0989925c…` 上机测试“浮窗上下切 LUT 异常，切换一个后浮窗自隐藏”。
  按心跳看门狗路径定位（旧 S5L 读取每槽 ~380 次 68 B 小读 + 3 次 open，同步超 3 s 时键钩子清 `g_ldr.flt`），
  改为 17³ 一次 open + 22.6 KB 大块读（见上）。重建 `GX9LDR.BIN` **113,404 B** /
  `sha256 1c1fb91e96f6589a3238755a425dfd054aa41f35eb98621ba63625ce8b048d5b`；
  `__image=0x04758000..0x04773afc`，`__bss=0x04773afc..0x047de3a8`（距 `0x047df000` 余 **3,160 B**、
  距 `0x047e0000` 余 7,256 B）；host 测试与 56 条 S5L 读取校验仍 PASS；备份
  `../_backups/_card_pre_s5l_fastread_20261215/` 后写 `F:\GX9LDR.BIN`（读回一致），**复测通过（2026-12-15 用户：本轮完全正常）**。
- **写卡（F:）**：首版备份 `../_backups/_card_pre_s5l_unified_20261215/`（旧 `GX9LDR.BIN 8448c9ae…`、
  `NOVALUTS.BIN`、`NOVAUI.BIN`、`GX9CFG.BIN`、`GX9BOOT.RUN` 等）→ 写入 `F:\LUTS\1..56.S5L` + `S5L.TXT`，
  `NOVALUTS.BIN`、`GX9BOOT.RUN` 移出卡根；修复后重写 `F:\GX9LDR.BIN`（`1c1fb91e…`）。卡包快照
  `out/card-s5l-unified-20261215/`（含 `SHA256SUMS.txt`）已更新为修复版。真机验证清单见 open-issues N7（**✅ 已闭环**）。
- host CPU 基准：`.cube` 解析 6.4 ms vs S5L 读取含 CRC 0.28 ms（≈23×；I/O 970 KB vs 22.6 KB ≈43×）。

**限制**

- 仍为单槽缓存（`g_loaded_slot`）：A→B→A 会重读约 22.6 KB；旧 4 槽缓存需再腾约 8.7 KiB BSS，当前余量 3,160 B。
- `.cube`/`NOVALUTS.BIN` 兼容回退保留（较慢）；`.cube` 解析器每次同步读整张文本，仅建议少量旧文件使用。
- 旧 `GX9CFG.BIN` 的 favorites/active_slot 按旧 56 条顺序映射；新模型 1..56.S5L 保持同一顺序。

### 7.8 中文 LUT 名全链路补齐（2026-12-16，真机验证通过）

- **浮窗/HUD 2-bit + UTF-8 修复（985690ae…，106,256 B，真机验证通过 2026-12-16）**：`gx9_float.c` 按 glyph flags
  读 2-bit（`{0,96,188,255}`）并按 UTF-8 解码；`gx9_hud.c` 同 2-bit/UTF-8，非 ASCII 片名改用 `f0` 按行高缩放。
- **水印中文回退（c55b8ddd…，106,592 B，真机验证通过 2026-12-16）**：`gx9_post.c` 的
  `wm_measure_aa_tracked` / `wm_draw_aa_tracked` 改用 `wm_utf8_next` 按码点解码；`wm` 的 Futura 字体优先（纯
  ASCII/符号路径不变），缺字时依次回退 `NOVAUI f1`(20pt) / `f0`(16pt)，按 `line_h` 换算缩放并使用 2-bit
  LUT `{0,96,188,255}`（`gx9_post_set_cjk_fonts`，`gx9_ldr.c` 加载 NOVAUI 时绑定，`sim_ui.c` 同步）。
  `__image=0x04758000..0x04772060`，`__bss=0x04772060..0x047dc708`（距 `0x047df000` 余 10,488 B）；
  `verify_gxld.py` PASS（0 FPU / 10 trampolines）；`test_host.c` 新增 `test_watermark_cjk`（`理光负片` 宽度
  169 vs 无回退 109，839 暗像素；opt-in argv[2]），`test_float.c` / `sim_ui.c` 回归 PASS；HASSY/FUJI/DARK/CORNER
  四种样式宿主渲染确认中文与 ASCII 混排正常。
- **自动补字 + NOVAUI_M 601 汉字（fbc83da5…，254,326 B，真机验证通过 2026-12-16）**：
  `tools/rebuild_novaui_misans.py` 新增 `--lut-dir <PATH>`（递归扫描 `.S5L/.cube/.CUB` 标题 CJK）与
  `--update-extra-file`（重建成功后自动追加新字到 `out/novaui-opt/misans_extra_chars.txt`），`--font` 缺省
  探测 `%APPDATA%` / `%LOCALAPPDATA%`。扫描卡包 + 本地 `D:/LUMIXs5/已转换lut` 共 337 个 LUT 文件，补出
  `丽塔宝炮`（extra 320→324），三套字体各 601 CJK，较 C +117,136 B，`NOVAUI_MAX_SZ` 余 69,258 B；
  自检 PASS，`sim_ui` exit 0 且 14 PPM md5 与旧 M 一致。`gx9-tool` 写卡计划新增缺字警告
  （`lut.ui_font_chars` / `missing_title_chars`）；新增 `tools/test_rebuild_novaui_misans.py`（4 项）与
  `gx9-tool/gx9tool/tests/test_lut_glyphs.py`（4 项），gx9-tool 全套 110 项 OK（1 跳过）。
- **写卡/验证**：先备份 `../_backups/_card_pre_watermark_cjk_20261216/`（21 文件）→ `gx9-tool` 事务
  （`20261215T173425Z_…`）只替换 `F:\GX9LDR.BIN` 与 `F:\NOVAUI.BIN`，读回一致；`GX9CFG.BIN`、`LUTS/` 19 文件
  未变。**真机验证通过（2026-12-16 用户：测试通过）**。代码提交：`gx9-nova-gx9` `bf252d3`；
  `gx9-nova-lab` `f8e938d` / `1d14f67`。
