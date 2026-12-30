# Luminol 移植 · 上游精读与 GX9 对照（第二轮，2026-12-14）

> **状态（2026-12-14）：现行细节证据；摘要与结论见 [`Luminol移植-总览-2026-12-14.md`](luminol.md)。**
> 本文保留 M1–M6 的逐行上游出处与 J1–J3 的完整推导。

> 承接：`Luminol移植清单-2026-12-13.md`（依赖清单）、`OpenVG-移植差距表-2026-12-13.md`（缺口矩阵）、
> `OpenVG-可见性突破与遗留问题-2026-12-14.md`（P1–P4）。
> 前三份回答「缺什么地址」；本文回答「上游到底是怎么实现的，我们能照搬到哪一步」。
>
> 证据标注：**[上游:文件:行]** 可直接复核；**推断** 未上机；**待验证** 需要一次真机或静态确认。
> 上游代码全部来自 `_refs/Luminol`（S5 / MC801 V2.90，只读参考）。

---

## 0. 一句话

上游值得移植的不是「21 个地址」，而是**六个实现模式**。其中两个直接命中我们当前的卡点：

- **页面合成器挂点**（menu_bg 模式）——它解释了闪烁的正解是「换挂点」，不是「拷得更快」；
- **完整 VG 状态保存清单**（13 标量 + 4 矩阵 + 2 paint）——它就是 P2「对焦框消失」的根因清单。

文字（FDL）仍是唯一真实的缺口，但上游把它的调用链形状写清楚了，可以按形状逆向，
而不是继续按地址硬套。

---

## 1. 上游的四层，与我们的位置

| 层 | 上游 Luminol | 我们 | 结论 |
|---|---|---|---|
| 引导 | Stage-1 loader `0x070FA000` + `S5DK` 头 32 B + CRC32 + 熔断 `S5_BOOT_GUARD`（`docs/reference/abi-v3.md` §2.1） | 卡加载 `0x0407D030` + 槽 `0x03E9F098` + `payload_seal.py` / `fuse.c` | **不移植**：我们的引导链已经跑通，换它只会引入新的变砖面 |
| 核心 | `S5_DK.BIN` ≈ 130 KiB：sched / sync / heap / kv / key / fs / ui / hook / plugin_mgr | `navv4` 镜像 253,084 B：store / keyfilter / keyswallow / fuse / osd_off / ui / pages / lut | 我们更小，但**没有统一的服务 ABI**；这是平台化才需要的 |
| 服务 | 11 域 Service Registry（`SYS3/SCH3/HOK3/HEP3/FS3/KV3/UI3/KEY3/PHO3/NET3/BT3`）（`docs/reference/abi-v3.md` §3） | `plat_gx9.h` + `s5_fw_api_gx9.{c,h}`（22 VG + 6 EGL） | **图形层 28/28 已落地**；服务层没有统一抽象，但有等价原语 |
| 插件 | 25 个 `.s5p`，`LIST.TXT` 热插拔，竞技场 1,012 KiB | 单一体 payload，`NOVAHOLD.CFG` 开关 | 只有「做平台」才需要插件化；浮窗/菜单不需要 |

**这张表的用处**：上游的「软件层」很大，但其中**图形路径**（我们缺的那部分）只有
`s5_ui_render.c` 2,113 行里的约 1,150 行；其余是插件生态、网络、KV、键位，
我们都已经有更小的 GX9 等价物。**不要整仓移植。**

---

## 2. 六个实现模式（上游出处 → 机制 → GX9 现状 → 移植动作）

### M1 挂点：页面合成器上的链式 BL 钩子（menu_bg）

**上游**（`plugins/menu_bg.c:37-38, 401-497`）：

```c
/* 05_postboot1 的页面合成器，两处调用点 */
VA_PB1_PAGE_COMPOSE_0  0x072895F8   /* BL 0x072890D8 */
VA_PB1_PAGE_COMPOSE_1  0x0728962E

static void handle_page_compose(page, a1, a2, a3, next_fn)
{
    /* 1. 先判断这一帧是不是「官方不透明菜单」+ 960x640 LCD：
     *    page 结构 +0x18/+0x1C 是 vis_w/vis_h，+0x2C 是 surface，
     *    surface +0x0E 是 front index，+0x10/+0x14 是两块帧缓冲物理地址 */
    if (eligible) { ... }
    /* 2. 先让固件自己合成这一页 */
    if (next_fn) next_fn(page, a1, a2, a3);
    /* 3. 合成完成、present 之前：vgFinish 排空 GPU，再直接改 front 帧缓冲 */
    vg_finish_fn f_finish = VA_VG_FINISH;   /* 0x065D92CA */
    f_finish();
    if (!is_fullscreen_opaque_menu(fb)) return;   /* 透明帧（LiveView）永不混合 */
    blend_official_menu_fb(fb_low);               /* NEON 8 像素、4 行条带 */
}
```

**机制的三条关键**，逐条比地址更重要：

1. **挂点选在「固件完成合成之后、present 之前」**。此时本帧的 UI 已经画完，
   但还没交给显示；写 front 的内容不会被下一次合成抹掉。
2. **`next_fn` 先跑**。钩子只做「增量叠加」，不接管页面合成；失败时原函数已经执行过，
   最坏结果是这一帧没有壁纸，不是黑屏。
3. **`vgFinish` 是 GPU 与 CPU 的同步点**。CPU 改帧缓冲前必须确认 GPU 的绘制已经落盘，
   否则读到旧像素。这与我们在 `VGMIX` 里用 `eglWaitClient` 是同一件事的两种入口。

**GX9 现状**：

- 地址表 §8 已逐字节确认 present 前的可插入点：
  `0x847F3310`（commit 返回后）与 `0x847F3454`（BL present）；
  并且 `0x847F344C` 就是**固件自己调 VG 绘图层**的位置（`0x847F2F3E` → `0x8480A3C6`，
  三连 `vgSeti/vgSetfv/vgClear`）——「present 前 VG 可用」是固件走出来的事实，不是推断。
- 我们的钩子目前在 **swap funnel** `0x0480A442`（`archive/legacy/port/gx9/navv4/sites.h:38-63`），
  比 present 更靠内一层。这正是 P1 闪烁的结构性原因：funnel 返回后，固件还会重绘 front，
  我们的像素只活到下一次重绘（`gpxnf0=0` 就是证据）。
- **挂点距离**：present 点的低 VA 是 `0x047F3314`，到我们的近端跳板槽 `0x03E9F098`
  距离 `0x95427C` ≈ 9.78 MB（9.33 MiB）< ±16 MiB，**同一个槽位在射程内**（待静态复核 stub 余量）。
  这与 funnel 的距离 `0x96B3AA` ≈ 9.88 MB（9.42 MiB）同一量级。

**移植动作**：

1. 写一个 **链式 BL 钩子**（`hook_bl(site, hook_fn, &id, &next)` 的 GX9 版）。
   我们现有 `code_patch.c` 只有「覆盖 4 字节 + 跳回 continuation」，`osd_off.c` / `keyfilter`
   也是同一种；**没有保存原 BL 目标、没有链式 next**。上游 `s5_hook.c` 的站点/节点表是
   128/256 规模，我们只需要 1–4 个站点。
2. 钩子在 `next_fn` **之后**画卡片；画完直接写 **当前 front 帧缓冲**（不是 back），
   跳过 present 之后的任何固件重绘窗口。
3. 保留现有 funnel 路径作为退路（`FLOAT`/`FPROBE` 不动），新增开关（例如 `FHOOK=1`）。
4. 判据：同一张卡片，`FHOOK=1` 下**操作者看不到闪烁**；`NOVAHOLD.LOG` 里记录
   每帧 `vhook=1 vgfin=1` 与绘制行数。

### M2 绘制图元：S16 路径 + `vgDrawPathDMP`

**上游**（`sdk/src/s5_ui_render.c:286-405`）：

```c
static void ui_draw_rect(surf_h, x, y_top, w, h, modes)
{
    int16_t x0=x, x1=x+w, y0=surf_h-y_top-h, y1=surf_h-y_top;
    static const uint8_t segs[5] = { MOVE_TO, LINE_TO, LINE_TO, LINE_TO, CLOSE };
    int16_t coords[8] = { x0,y0, x1,y0, x1,y1, x0,y1 };
    vg_draw_path_dmp(0, VG_PATH_DATATYPE_S_16, F32_1_0, F32_0_0, 5, segs, coords, modes);
}
```

- rrect 是 10 段（MOVE + 4×(LINE+QUAD) + CLOSE），26 个坐标；`ui_draw_rrect` 先夹紧
  `r*2 > w/h`，再拼坐标。
- 还有 `ui_fill_cut_tr`（45° 切角）、`ui_draw_chevron`（描边箭头）、`ui_draw_tri`
  （实心三角）、`ui_draw_double_slash`（Luminol 标题前缀）。
- 颜色是 **float 位模式常量**（`C_AMBER = 0x3F800000/0x3F33B3B4/0x3DB0B0B1/...`），
  不是运行时 `(float)v/255`——原因与我们 `-mfloat-abi=soft` 一样：避免拉进
  `__aeabi_ui2f/fdiv`。

**GX9 现状**：

- `s5_fw_api_gx9.h` 已绑定 `vg_draw_path_dmp` `0x848D5580`，签名与上游逐参数一致。
- `navanav.c:1639-1696` 的 `vg_rect_try` 已经用同一组 segs/coords 画出探针矩形，
  `gpxb0 -> gpxa0 = 0xF0AD14FF` 证明路径与颜色都对。
- `nav_float.c:382-394` 的卡片几何是以 CPU raster 复刻上游 `lut17.c:5201` 的版式；
  **几何数据已经存在，缺的只是把 `g_fill/g_rrect` 换成 `vg_draw_path_dmp`**。

**移植动作**：把上游的五个图元函数原样搬成 `nav_vg_geom.c`（纯整数坐标 + 常量表），
卡片绘制从 `nav_float_draw` 的 raster 路径切到 VG 路径。**版式、配色、键位、状态机零返工**
（第一轮差距表已经写过这一点，本轮在上游找到了逐函数对应）。

### M3 文字：FDL 三步 + Y 翻转

**上游**（`sdk/src/s5_ui_render.c:1183-1243`）：

```c
uint32_t path = s5_fw_text_create_path(desc, utf8);   /* desc = {font_ptr, size} */
vg_seti(VG_MATRIX_MODE, VG_MATRIX_PATH_U2S);
vg_load_identity();
vg_translate(i32_to_f32(x), i32_to_f32(surf_h - y_top));   /* 翻转到左上原点 */
vg_scale(F32_1_0, F32_NEG_1_0);                            /* Y 反向 */
(void)s5_fw_text_draw_path(desc, path, ui_color_rgba(color_id));
s5_fw_text_release_path(path);
vg_load_identity();                                        /* 收尾：文字绘制会毁掉临时 paint */
vg_set_paint(paint_fill, VG_FILL_PATH);
vg_set_paint(paint_stroke, VG_STROKE_PATH);
```

**要点**：

- 文字不是「自己铺位图」，而是 **FDL 引擎把 UTF-8 变成 VG 路径**，再用当前 context 画；
  所以它天然共享卡片的变换与混合。
- Y 翻转用 `translate(x, surf_h - y) + scale(1, -1)`，`surf_h` 是 **EGL surface 高**
  （S5 是 768），而布局用的是**可见高**（S5 是 640）——两个量必须分开
  （`s5_ui_render.c:1973-1982`）。
- S5 的 `text_draw_path` 会**销毁它自己的临时 paint**，所以画完必须把我们的
  `paint_fill/paint_stroke` 重新 set 回去；否则下一帧框线消失。

**GX9 现状**：

- 地址表 §3 已确认 S5 的三个 `text_*` 在 GX9 上的 delta 映射**落到数据/中段代码**（A 级否证），
  必须用 GX9 自有引擎：`0x847FD316`（布局）/ `0x847FD962`（绘制）/ `0x848018FA`（槽查找）等。
- 字体确认是 **PATH 矢量**：`osdover.bin` 7 个 `FDL Font` 块，1,327 字形 / 96,589 B
  = 72.8 B/字形；`0x84814EFA` 的 paint→drawPath→destroyPaint 链是直接证据。
- **缺口是「上层上下文全局」**：Luminol 的 `0x0B14BF4C`（mode-1 ctx）/ `0x0B14BF44`（engine）
  / `0x0B14BF50`（bank id）在 GX9 上的等价物。候选已缩到三个 `.data` 字面量
  （`0x07DF2A74` / `0x07DF29FC` / `0x07DF2A64`，`Luminol移植清单` §2.3），
  但**哪个是哪个、结构布局如何，未验证**。
- 我们已有自建 CJK 位图字体（`ui_i18n.c` + 67,536 B 语言包），中文菜单已经能跑。
  **FDL 不是浮窗的必需项**；它是「任意字号、矢量、免字体包」的升级项。

**移植动作**（按成本排序）：

1. 先做**无文字的矩形 HUD**（卡片背景 + 选中条 + 强度条），文字继续用现有位图；
   这需要解决「CPU 位图 vs VG 卡片」在同一 surface 的先后关系——最稳妥是
   **CPU 位图先画进 band，再由 VG 画背景**？不行，VG 背景会盖住文字。
   所以更实际：**VG 画背景 → `vgFinish` → CPU 位图叠字 → 统一 blit**，或者
   直接把字做成 `vg_draw_image`（需要 `create_std_img_dmp`，已绑定）。
2. 再逆向 FDL 薄封装：从 `0x847FD962` 的调用者看参数寄存器（它内部 BL
   `0x848018FA ×3 / 0x848018EE ×6 / 0x848019EA ×3`），从 `0x847FD316` 追 ctx 全局。
   **这一步是本轮唯一需要新静态逆向的工作。**
3. 最后才替换 `ui_i18n` 的位图路径。

### M4 状态保存/恢复：13 标量 + 4 矩阵 + 2 paint

**上游**（`s5_ui_render.c:1987-2010` 保存，`2082-2104` 恢复）：

| 类别 | 项 |
|---|---|
| 10 个 int | `VG_MASKING` / `VG_SCISSORING` / `VG_COLOR_TRANSFORM` / `VG_MATRIX_MODE` / `VG_BLEND_MODE` / `VG_IMAGE_MODE` / `VG_RENDERING_QUALITY` / `VG_IMAGE_QUALITY` / `VG_FILL_RULE` / `VG_STROKE_JOIN_STYLE` |
| 1 个 float | `VG_STROKE_LINE_WIDTH` |
| 2 个 paint | `VG_FILL_PATH` / `VG_STROKE_PATH`（`vg_get_paint`） |
| 1 个数组 | `VG_CLEAR_COLOR` ×4 floats（`vg_getfv/setfv`） |
| 4 个矩阵 | `PATH_U2S` / `IMAGE_U2S` / `FILL_P2U` / `STROKE_P2U`（`seti(MATRIX_MODE)` → `get_matrix` → `load_identity`） |

恢复是**严格逆序**：`CLEAR_COLOR` → paint → 线宽 → 各 int → 4 矩阵 → 原 `MATRIX_MODE`。
设置前把状态归到已知值（`MASKING=0 SCISSORING=0 COLOR_TRANSFORM=0 BLEND=SRC_OVER
IMAGE_MODE=NORMAL RENDERING=BETTER IMAGE_QUALITY=BETTER FILL_RULE=NON_ZERO`），
这样绘制结果不依赖固件此刻的状态。

**GX9 现状**（`navanav.c:1639-1696`）：

- `vg_rect_try` 只保存 **4 项**：`FILL_PATH` paint、`MATRIX_MODE`、`BLEND_MODE`、
  `PATH_U2S` 矩阵；
- `vg_clear_try` 另存 2 项：`CLEAR_COLOR`、`SCISSORING`；
- 合计 6 项，**缺 7 个 int + 线宽 + STROKE paint + 3 个矩阵**。

**这几乎就是 P2 的根因**：对焦框消失但触摸对焦也失效，说明固件恢复绘制时依赖的状态
被我们改掉且没有还原。最可疑的是 `MASKING`（遮罩会让后续绘制整片丢弃）、
`FILL_RULE`（影响路径填充）与 `IMAGE_U2S`/`FILL_P2U` 矩阵（固件的图标/位图绘制用）。
**这一项不需要任何新地址**：`geti/seti/getf/setf/getfv/setfv/get_paint/set_paint/
get_matrix/load_matrix/load_identity` 全部已在 `s5_fw_api_gx9.h` 绑定。

**移植动作**：把 `navanav.c` 的两处探针绘制抽成 `nav_vg_state_save/restore`，按 M4 的
清单一次补齐；host 侧用 `S5_FW_HOST` 的桩断言调用顺序（`test_fw_api_gx9.c` 已有框架）。
这是本轮性价比最高的改动。

### M5 HUD 契约：注册 + 可见性门控

**上游**（`plugins/cinhud.c:848-860`，`651-678`，`682-705`）：

```c
static const S5UiHudSpec hud_spec = { .on_render = ch_hud_render, ... };
s_hud_handle = s_ui->register_hud(&hud_spec);

static void ch_hud_render(void *ctx, int32_t vp_w, int32_t vp_h) {
    if (!s_ui || !s_ui->gfx_fill_rrect || !s_ui->gfx_draw_text) return;
    if (vp_w < 64 || vp_h < 64) return;            /* 视口护栏 */
    ... 画红框/辅助线/状态栏 ...
}
```

- HUD 是「每帧回调、按可见区尺寸画」的纯函数；**没有自己的钩子**，搭 Core 的
  `eglSwapBuffers` 车。
- 可见性由**状态变化**驱动（`ch_sync_hud_vis` 只在 `want != cur` 时 `set_hud_visible`），
  拍照待机时暂停 2 Hz 重绘省电（`ch_want_hud_visible` 的 gate）。

**GX9 现状**：我们的浮窗等价于一个 HUD，但没有注册/可见性抽象；`nav_float` 由
`FLOAT/FPROBE` 开关与键位驱动，绘制在 `float_frame`（`navanav.c:1698` 起）。
**可借鉴的是两件事**：视口护栏（`vp_w/vp_h < 64` 直接不画）与「状态变化才重画」；
后者可以省掉现在每帧的卡片重建（如果切到 VG，成本更低，但仍有价值）。

### M6 生命周期：EGL epoch / 句柄失效重建 / 前置门

**上游**（`s5_ui_render.c:241-282`，`1950-1971`）：

- 每次渲染先过三道门：`egl_query_api() == EGL_OPENVG_API`、`egl_get_current_ctx() != 0`、
  `egl_get_current_surf(EGL_DRAW)` 为空或等于目标 surface；任一失败 → SKIP，不画。
- paint 句柄与「创建它时的 context/dpy/epoch」绑定；context 变了就 `ui_reset_gpu_handles()`，
  下次重建。收到 `VG_BAD_HANDLE_ERROR (0x1000)` 也立即重置。
- `egl_on_context_lost(dpy, ctx, is_terminate)` 主动失效句柄（休眠 `eglTerminate` 后
  GPU 句柄分配器从头开始，旧句柄会撞车）。

**GX9 现状**：

- 三道门已经用 `GAPIPROBE` 验证过：`gapi=0x30A1`、`gsdmatch=1`、`vgstep=2`（§42 飞行 2/5）。
  这正是上游前置门的 GX9 版。
- 我们每次绘制**临时 create/destroy paint**，天然规避句柄失效；但代价是每帧两次固件调用。
  一旦为了降成本改成持久 paint，**必须补 M6 的 epoch 机制**——这是「现在不做、以后要记得」的债。
- **P3（`eglQuerySurface` 返回 0/0）上游早有预案**：`surf_w=960, surf_h=640` 默认值 +
  `qw_ok && qw>=320 && qw<=1920` 才采用。我们应照抄这个「默认值 + 范围校验」，
  而不是继续把 0 当尺寸；同时也印证「Y 翻转基准」应取 record 的 `h`，不是 querySurface。

---

## 3. 对照矩阵

| 能力 | 上游实现 | 我们现在的实现 | 结论 |
|---|---|---|---|
| 全屏菜单 | `s5_ui_mgr.c` 3,062 行 + `s5_ui_render.c` panel/L1/L2/L3/dialog/toast | `ui.c` 902 行 + `nav_pages_v4.c` 715 行，12 页、Luminol 风格 | **已具备**；版式已对齐，不重做 |
| LUT 3D 直出 | `lut17.c` 5,865 行：NEON、Direct-YCbCr、CDU | `nav_lut*.c`：S5L 17³→9³、cube、apply trampoline | **已具备**；上游 NEON 内核未移植（性能债，不影响正确性） |
| LUT picker 浮窗 | `lut17.c:5201` HUD + `gfx_fill_rrect/gfx_draw_text` | `nav_float.c` 494 行，CPU raster + 软件 alpha | **版式/键位/状态机已移植**；绘制后端待切 VG（M2） |
| 矩形 HUD | `gfx_fill_rrect` → `vgDrawPathDMP` | `vg_rect_try` 探针（成功但只用于验证） | **入口已通**；缺产品化图元层 |
| 文字 HUD | FDL 矢量（3 入口 + 4 全局） | 自建 CJK 位图（67,536 B 语言包） | **可用**；FDL 是升级项，不是阻塞项 |
| VG 状态纪律 | 13 标量 + 4 矩阵 + 2 paint | 6 项（探针路径） | **缺口**，P2 根因；**零新地址可修** |
| 挂点 | `eglSwapBuffers`（S5 真的交换 back/front） | funnel `0x0480A442`；**GX9 不交换** | 上游挂点模式**不适用**；用 menu_bg 模式（M1） |
| 双缓冲 | EGL back/front + DMP 双 OSD plane | 固件只渲 front；back 是死缓冲 | 需要 present 前挂点或第二 OSD 平面 |
| 混合内核 | NEON 8 像素、4 行条带、`DCIMVAC`/条件 `DCCMVAC`，960×640 约 15–22 ms | 逐像素 C 循环，864×240 | **待 `blitms=` 量化**；若 > 2 ms 再移植 NEON |
| 插件平台 | S5P3 + 11 域 ABI + 热插拔 | 无（单体 payload） | 不在本轮范围 |
| 语言解锁 | `cn_lang.c` 27 国（`20_osdover` 槽位） | 自建 en/zh 语言包 | **已等价**；不移植 |
| 合成器壁纸 | `menu_bg.c` 页面合成钩子 + NEON | 无 | **M1 的附加收益**：同一挂点可做菜单壁纸 |

---

## 4. 本轮三条新判断

### J1 闪烁的根因是「窗口太窄」，不是「拷得慢」

证据链：

1. `idxflips=0`、`pshown` 恒指 front、`gpxnf0=0` —— GX9 在这套配置下**不交换缓冲区**，
   固件直接渲染 front 并持续扫描（§43）。
2. 我们的拷贝发生在 **funnel 返回之前**；funnel 返回后，固件同帧还有写入 front 的机会
   （OSD 合成、画面更新），我们的带只活到那次写入。
3. 上游 menu_bg 的正解是：**在固件完成合成之后、present 之前**直接改 front（M1）。
   此时本帧不会再被合成覆盖，下一帧开始时才重画——「每帧都重画」正好与扫描同步，
   不会出现「有时可见、有时不可见」的交替。

所以顺序应当是：

1. **先换挂点**（present 前，M1），观察闪烁是否消失；
2. 若仍有残余（例如固件在 present 内部还有一次写），再优化拷贝（NEON，M-混合）；
3. 若仍有竞争，才是**第二 OSD 平面**（`osd_off.h` 记录 v[9] 未使用；S5 有
   `Plane A 0x8DC00000 / Plane B 0x8DF00000` 与双 3 MiB OSD 帧缓冲，
   `docs/reference/hardware-and-fw.md` §2.2——硬件合成的长期解）。

**这条判断把 §43 的「A（量化 blitms）→ B（第二平面）」改成了
「M1（换挂点）→ NEON（若需要）→ 第二平面（若仍需要）」。**

### J2 FDL 是唯一真实缺口，而且不是「改地址」

- S5 的 `text_create_path/release_path/draw_path` 按 delta 映射到 GX9 是数据（A 级否证）。
- GX9 自有引擎已定位 6 处，但**接口形状不同**：
  `0x847FD316`（layout）内部 BL 8 个函数，`0x847FD962`（draw）内部 BL
  `0x848018FA ×3 / 0x848018EE ×6 / 0x848019EA ×3`——这两个更像是「高层文字布局/绘制」，
  不是 S5 的「create path / draw path」两个薄封装。
- 候选全局只有三个 `.data` 字面量（`0x07DF2A74` / `0x07DF29FC` / `0x07DF2A64`），
  但「引擎句柄 / mode-1 ctx / bank id」的角色未定。
- **结论**：FDL 需要一次「按调用链逆向」，不能靠地址表；而且**它不阻塞矩形 HUD**。
  正确顺序是先做「无文字卡片」，把 FDL 留到第二阶段。

### J3 P2 的修复清单可以逐条照抄，且零新地址

`navanav.c:1639-1696` 缺的 12 项全部有已绑定入口：

```c
/* 保存（示例，完整清单见 M4） */
i32 m   = vg_geti(VG_MASKING);
i32 sc  = vg_geti(VG_SCISSORING);
i32 ct  = vg_geti(VG_COLOR_TRANSFORM);
i32 im  = vg_geti(VG_IMAGE_MODE);
i32 rq  = vg_geti(VG_RENDERING_QUALITY);
i32 iq  = vg_geti(VG_IMAGE_QUALITY);
i32 fr  = vg_geti(VG_FILL_RULE);
i32 js  = vg_geti(VG_STROKE_JOIN_STYLE);
u32 lw  = vg_getf(VG_STROKE_LINE_WIDTH);
u32 ps  = vg_get_paint(VG_STROKE_PATH);
u32 cc[4]; vg_getfv(VG_CLEAR_COLOR, 4, cc);
/* 四个矩阵：seti(MATRIX_MODE) -> get_matrix -> load_identity */
```

恢复按**逆序**；中间「设已知值」的阶段也照上游的 8 个 seti 抄。
**风险**：如果某项在 GX9 上 `geti` 返回 0 或报错，恢复时会把它写成 0——所以要先
在 host 桩上跑一遍调用序列，再上机时用 `gvge` 检查每一步的 `vgGetError`。

---

## 5. 明确不移植的清单

| 项 | 理由 |
|---|---|
| Stage-1 loader / `S5DK` / `S5P3` 插件头 | 我们已有卡加载 + `payload_seal` + fuse；换它只会新增变砖面 |
| `dram_alloc` 16 MiB 托管堆 | payload `.bss`（约 1.1 MiB）够浮窗；插件平台才需要 |
| `s5_net.c` / `netssh` / `lumixlab` | 无网络/无线需求；且要 CPU3 Linux 侧配合 |
| `20_osdover.bin` 10 MiB 字体 | **GX9 上 `0x0F000000..0x0FA00000` 是原厂 OSD 映射，写入即毁**（S5 的禁区规则同样适用） |
| `v_patch` / `burst` / `flash` / `shutoff` / `dualiso` / `sd_fix` | 全部绑定 MC801 的具体函数地址与机型语义；GX9 地址不通用，收益也不在 UI |
| `cn_lang` 27 语言 | 我们已有 en/zh 语言包，够用 |
| `menu_bg` 的壁纸资产格式 | 可借模式（M1），不必借 `S5B` 资产与 NEON 内核 |

---

## 6. 可执行动作（不需要写卡，按顺序）

### A1 静态：确认 present 挂点可链式

- 复核 `0x047F3310` / `0x047F3454`（低 VA）的 16 字节上下文：必须是合法 `BL`，
  且前后没有 PC 相对寻址/IT 块（上游 `S5_HOOK_ERR_UNSAFE_PROLOGUE` 的判据）。
- 复核 `0x03E9F098` 槽位到两处的距离（≈9.78 MB / 9.88 MB，即 9.33 / 9.42 MiB，均在 ±16 MiB 内），
  以及 104 B 是否够放第二个跳板（如果不够，在 `0x047Fxxxx` 附近找新的空地）。
- **产物**：一页 `sites.h` 增量（地址 + 原始字节 + 距离），不改现有代码。

### A2 代码（静态可验证）：按 M4 补齐状态保存/恢复

- 抽 `nav_vg_state_save/restore`，替换 `vg_rect_try` / `vg_clear_try` 的两套临时保存。
- host 侧在 `test_fw_api_gx9.c` 加断言：保存/恢复调用序列、参数顺序、逆序。
- 静态门禁 + F2「矩形外零字节变化」不变。
- **这是 P2 的修复，也是 M2 卡片化的前置**。

### A3 host：图元几何单测

- 把上游 `ui_draw_rect/rrect/cut_tr/chevron/tri` 的 segs/coords 生成器搬成纯整数函数，
  对 320×368 卡片、6 行 × 41 px、强度条、滚动条逐点断言坐标与上游一致（允许 1 px 舍入）。
- 不需要固件、不需要写卡；用 `test_nav_float.c` 的现有框架扩展。

### A4 文档：NEON 混合内核的可移植要点（仅在 `blitms` 证明需要时）

- 上游 `menu_bg.c`：4 行条带（15 KiB << 32 KiB L1）、`DCIMVAC` 先失效、NEON 8 像素、
  **只对脏行 `DCCMVAC`**、`vgFinish` 在混合前。
- 我们的 band 是 864×240 RGBA（829 KB），若逐像素循环 > 2 ms，按此内核改造。

### A5 真机（需要明确点头）：一次飞行拿两件事

- `GAPIPROBE=1 GAPIVG=1 VGCLEAR=1 VGMIX=1 GPXPROBE=1`（现有配置）读 `blitms=`，
  区分 P1a（拷贝慢）与 P1b（窗口不稳）；
- 同一飞行里用 `FHOOK`（若 A1 已完成）对比「present 前写 front」是否无闪烁；
- 判据：`blitms < 2` 且 `FHOOK` 下操作者无闪烁 → P1 关闭；否则按 J1 的顺序继续。

---

## 7. 风险与边界

| 风险 | 说明 | 缓解 |
|---|---|---|
| present 前挂点被后续 present 覆盖 | 固件可能在 present 内部还有一次 front 写 | 上游 menu_bg 在同一位置成功；先用 `FHOOK` 做 A/B，保留 funnel 退路 |
| 链式 BL 钩子写坏显示任务 | 需要保存原 BL 目标、构造返回链、cache 同步 | 只钩 1–2 个站点；安装前逐字节校验；失败即 `REFUSE` 不写 |
| 状态恢复把固件状态写成 0 | GX9 某项可能不支持 `geti` | host 桩先跑序列；上机时每步查 `vgGetError` |
| FDL 逆向引入 NAND 读 | S5 的 CJK 字体从 `20_osdover` 读，GX9 对应区是**禁区** | 只读 RAM 里的已映射字体；**绝不写 `0x0F000000+`** |
| NEON 内核移植引入 FPU 依赖 | 上游用 softfp + NEON，我们的 payload 是 soft-float 且不链 libgcc | 只用整数 NEON（`vld1/vst1/vmul` 的 u8 路径）或先不做 |
| 第二 OSD 平面未知 | `osd_off.h` v[9] 只是「未使用」的记录，未证明可写/可合成 | 先只读探针；不把它当 Plan A |

---

## 8. 下一步顺序（与 §43 的 A/B/C 对齐）

| 顺序 | 动作 | 对应问题 | 需要写卡 | 预期产出 |
|---|---|---|---|---|
| 1 | A2 状态补齐（M4） | P2 对焦框消失 | 否 | 探针不再干扰固件；为卡片化铺路 |
| 2 | A1 present 挂点静态确认 + 跳板方案 | P1 闪烁 | 否 | `sites.h` 增量 + 可链式判据 |
| 3 | A3 图元几何单测（M2） | 卡片 VG 化 | 否 | 与上游逐点一致的几何层 |
| 4 | A5 一次飞行（blitms + FHOOK A/B） | P1 / P3 / P4 | **是** | 闪烁根因定性 |
| 5 | FDL 逆向（M3/J2） | 文字矢量 | 否（静态） | 3 入口 + 3 全局的角色 |
| 6 | 第二 OSD 平面只读探针 | P1 长期解 | 是（只读） | 平面使能位/buffer/格式 |

**一句话**：先把「不依赖新地址」的两件事做完（状态纪律、图元几何），
再用一次飞行决定「换挂点是否足够」；FDL 与第二平面都排在这之后。

---

## 9. 本轮对上游文档的引用索引

| 主题 | 上游文件 | 行 |
|---|---|---|
| EGL 前置门 | `sdk/src/s5_ui_render.c` | 1950–1971 |
| 视口/翻转基准 | 同上 | 1973–1982 |
| 状态保存 | 同上 | 1987–2010 |
| 状态设置 | 同上 | 2035–2043 |
| 状态恢复（逆序） | 同上 | 2082–2104 |
| GPU 句柄/epoch | 同上 | 241–282 |
| 图元（rect/rrect/cut-tr/chevron/tri） | 同上 | 286–405 |
| FDL 文字绘制 | 同上 | 1132–1243 |
| 公共 HUD 接口 | 同上 | 1297–1318 |
| 页面合成钩子时序 | `plugins/menu_bg.c` | 401–459 |
| 链式 BL 安装/自愈 | 同上 | 461–497 |
| HUD 渲染/可见性 | `plugins/cinhud.c` | 641–678, 682–705, 848–860 |
| LUT picker 版式 | `plugins/lut17.c` | 5201–5333 |
| 内存版图/禁区 | `docs/reference/memory-map.md` | §一、§四 |
| GPU/OSD 双平面 | `docs/reference/hardware-and-fw.md` | §1.2、§2.2 |
| 11 域服务/UI 服务 | `docs/reference/abi-v3.md` | §3 |

我们这边的对应物：

| 主题 | 文件 | 行 |
|---|---|---|
| funnel 钩子/站点 | `archive/legacy/port/gx9/navv4/sites.h` | 38–63 |
| VG 探针与 VGMIX | `archive/legacy/port/gx9/navv4/navanav.c` | 1605–1696, 1834–1926 |
| 浮窗卡片（raster） | `archive/legacy/port/gx9/navv4/nav_float.c` | 382–394, 453–490 |
| GX9 图形绑定 | `archive/legacy/port/gx9/luminol/s5_fw_api_gx9.h` | 30–80 |
| 地址表（VG/EGL/FDL/挂点） | `docs/analysis/OpenVG-GX9地址表-2026-12-13.md` | §3、§4、§8 |
