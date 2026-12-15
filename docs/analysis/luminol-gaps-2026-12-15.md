# Luminol M1–M6 在 GX9 上的缺口清单（并行只读盘点，2026-12-15）

> **角色**：只读/离线并行分析；**未修改 `archive/legacy/port/gx9/navv4/`、未改既有 docs、未写卡/刷机。**
> 依据：[`luminol.md`](luminol.md) §3/§4、[`luminol-upstream.md`](luminol-upstream.md)、
> [`openvg.md`](../../archive/docs/analysis/navv-legacy/openvg.md)、[`openvg-addresses.md`](openvg-addresses.md)、[`fdl.md`](fdl.md)、
> [`present-hook.md`](../../archive/docs/analysis/navv-legacy/present-hook.md)、[`flight-fhook.md`](../../archive/docs/analysis/navv-legacy/flight-fhook.md)、
> [`openvg-gap.md`](../../archive/docs/analysis/navv-legacy/openvg-gap.md)，以及当前绑定/代码：
> `archive/legacy/port/gx9/luminol/README.md`、`s5_fw_api_gx9.{c,h}`、`s5_fw_fdl_gx9.{c,h}`、
> `archive/legacy/port/gx9/navv4/nav_vg_state.h`、`navanav.c`、`sites.h`、`docs/status.md`、`docs/roadmap.md`。
> 证据口径：**A** 逐字节/真机；**B** 结构吻合/静态强；**C** 推断；**[未验证]** = 无证据。
> 配套洞/搬迁分析：[`ram-holes-2026-12-15.md`](ram-holes-2026-12-15.md)。

---

## 0. 一页总览

| 模式 | GX9 已有什么 | 最大缺口 | 需要新固件地址？ |
|---|---|---|---|
| **M1 present 前挂点** | 站点字节 A；`stubp.S` 28 B 离线 20/0（未飞）；FHOOK 开关已实现；固件自己在 `0x847F344C` 调 VG 层 A | 真机未飞（P1 闪烁/站点可能被 present 内二次 blit 覆盖）；B7 槽冲突；`vgFinish` 未接；依赖 O18 搬迁 | 否（站点已定位） |
| **M2 VG 图元** | 26 VG 地址 A；22 绑定；`vg_draw_path_dmp 0x848D5580`；真机像素 `F0AD14FF` A；几何层 host 71/0 未链接 | 产品化图元层未接（仍 CPU raster）；`vg_translate/scale` 未绑定（可由 delta 推，需复核）；`vg_draw_image` 未定位；alpha<255 未验 | 部分：translate/scale B 级 delta；draw_image C 级 |
| **M3 FDL 文字** | 引擎 6 入口定位（A/B）；字体是 vector path（A）；FDLPROBE 开关已实现（未飞）；草案 host 55/0 未链接；CJK 位图可用 | 3 个全局角色/ctx 来源 [C]；layout/draw 参数形状 [C]；颜色/RGBA 来源未定位；字体 loading/bank 等价物未定位；坐标/矩阵语义未证 | 入口已定位；全局语义待 FDLPROBE 飞行定型 |
| **M4 状态纪律** | `nav_vg_state.c` 13 标量 + 4 矩阵 + 2 paint；host 35/22；所需 VG get/set 全绑定 | 真机未验证（P2 对焦框）；geti 异常值的健壮性；未包产品绘制路径 | **否**（零新地址） |
| **M5 HUD 注册/可见性** | A 路线浮窗状态机/键位/长按/Fn2（真机 A） | 无 HUD 注册/可见性抽象与视口护栏/状态变化重绘；常驻唤出依赖 O18 | **否**（纯软件） |
| **M6 EGL epoch** | EGL 入口定位 + GAPIPROBE 真机（`gapi=0x30A1` 等）；`s5_gx9_vg_context_ready()` | **绑定仍用已否证的 `query_surface 0x847F8104` 且 dpy=0**；持久 paint 的 epoch/句柄失效未实现；context-lost 入口未定位；休眠重建未验 | `query_surface` 改为 `0x847F818C`（已有 A 级新址）；context-lost 入口 C 级 |

---

## 1. M1 —— 合成器挂点：present 之前直接写 front（menu_bg 模式）

**上游参考**：`plugins/menu_bg.c:401-497`（`next_fn` 之后、present 之前；先 `vgFinish` 再改 front；透明帧不混合）。
**GX9 对应**：`FHOOK`：两站点 `0x047F3314`/`0x047F3454`（都是 `bl 0x047F420A`，共用 `stubp.S` 28 B @
`0x03E9F0E4`，原字校验、fail-closed，离线 unicorn 20/0）。

| # | 状态 | 缺口 | 等级 |
|---|---|---|---|
| M1-1 | 已有（A/B） | 站点字节、原目的一致、返回值被覆盖、无 IT 块：`present-hook.md` §1–2；`FHOOK=1/FHDRAW=N` 已实现、默认 0 | A（静态）/ B（未飞） |
| M1-2 | **缺** | **真机未飞**：FHOOK 下顶部 48 行琥珀带是否稳定、是否闪；`out/card-fhook-20261214/` 已有首轮 A 趟日志但最终结论未闭环（P1 仍开） | A 级待飞 |
| M1-3 | **缺** | 静态已发现 present 在 flip 后有**两次** `bl 0x847F2ED6`（`0x847F3468`/`0x847F34B8`）写 `[surf+0x2c]`：present 钩子写的 front 可能被二次 blit 覆盖 → 需 B2 飞行判读，或把站点后移到 `0x847F34C8` 之后 / 钩 `0x847F2ED6` | B（静态） |
| M1-4 | **缺（B7）** | `0x03E9F0E4` 28 B 跳板与 `KEYFILTER` thunk 重叠，FHOOK 与 KEYFILTER 不能同开；需给 FHOOK 另开槽或迁 keyfilter | A（静态已知），修复未做 |
| M1-5 | **缺** | `vgFinish`/`eglWaitClient` 同步点未接：上游要求 CPU 改帧缓冲前先 `vgFinish`；当前 FHOOK 只写琥珀带，未在钩子里调 VG/同步。M2 卡片化后必须接 | B（软件） |
| M1-6 | **缺（跨 O18）** | 常驻前提：当前 payload 运行区 `0x00A13000` 在 Wi-Fi 后不可执行（A），搬迁到安全区（见 `ram-holes-2026-12-15.md`）后 FHOOK 每帧执行的钩子才可持续；搬迁后所有候选到 present 站点 ≤12.30 MiB（可直 BL），且 B7 可顺带解除 | A（失效）/ B（候选） |

**M1 没有新的固件地址缺口**；剩下的是验证/槽位/集成/搬迁。

---

## 2. M2 —— 绘制图元：S16 路径 + `vgDrawPathDMP`

**上游参考**：`s5_ui_render.c:286-405`（`ui_draw_rect/rrect/cut_tr/chevron/tri`；f32 颜色位模式常量；`vg_draw_path_dmp`）。
**GX9 对应**：`s5_fw_api_gx9.h` 已绑定 `vg_draw_path_dmp 0x848D5580` 等 22 个 VG；`vg_rect_try` 真机
像素 `0xF0AD14FF` 逐字节吻合（A）；`nav_float_geom.c` 纯整数几何 host 71/0（未链接）。

| # | 状态 | 缺口 | 等级 |
|---|---|---|---|
| M2-1 | 已有（A） | 26/26 VG 入口按 `DELTA=0x7E2FACFC` 命中合法序言；14 个最小子集逐项复核；`vg_draw_path_dmp` 真机探针成功 | A |
| M2-2 | **缺（产品化）** | `nav_float_draw` 仍是 CPU raster（`nav_float.c` 494 行）→ 需写成 `nav_vg_geom.c`：上游 5 个图元（rect/rrect/cut_tr/chevron/tri）+ 常量 f32 颜色表，接到 `vg_draw_path_dmp`；当前只有 `vg_rect_try`/`vg_clear_try` 探针 | B（接口齐，软件工作量） |
| M2-3 | **缺** | `vg_translate`/`vg_scale` **未在 `s5_fw_api_gx9.h` 绑定**（22 个里没有）；M2 的 S16 矩形不需要，但 M3 文字链（translate + scale(1,−1)）需要。GX9 地址可由 delta 推（B 级，需复核）：S5 `vg_translate 0x065D934E` → `0x848D404A`；S5 `vg_scale 0x065D936A` → `0x848D4066`。也可改用已绑定的 `vg_load_matrix 0x848D4002` 传变换矩阵绕过 | B（delta 推）；复核后 A |
| M2-4 | **缺（可选）** | `vg_draw_image` 系列未定位/未绑定（若以后想用“位图→VG 图像”替代 FDL 文字，只绑定了 `vg_create_std_img_dmp 0x848D568E`） | C（可选项） |
| M2-5 | **缺** | alpha<255 合成未验（P4/B4）：目前只在 alpha=255 测过；`VGSOLID=1` 对照或接受不透明卡片 | C（假设未验） |
| M2-6 | 已知（A） | Y 翻转基准：`vgClear(0,480,864,240)` 像素落在行 0..239，`y_mem = 719 − y_VG`；产品图元要把它接到 record 的 `h/stride`，并保留 band 裁剪/窗口 | 实测 A；接入待做 B |
| M2-7 | **缺（跨 M1）** | GX9 不交换 back/front：VG 画进 back 后仍需 CPU 搬 front（VGMIX）或 present 前写 front（FHOOK）；闪烁/窗口问题归 M1（P1） | A（行为）/ B（方案） |

---

## 3. M3 —— 文字：FDL 三步 + Y 翻转（**唯一真实接口缺口**）

**上游参考**：`s5_ui_render.c:1183-1243`（`text_create_path(desc,utf8)` → `VG_MATRIX_PATH_U2S` + translate + scale(1,−1) → `text_draw_path(desc,path,rgba)` → `release_path`；画完恢复 paint）。
**GX9 现实**：S5 的 `text_create_path/release_path/draw_path` 按 PB1 delta 映射到数据/中段（**A 否证**），
GX9 是**另一套槽式引擎**（`fdl.md`）：

| 项 | GX9 地址/对象 | 现状 | 等级 |
|---|---|---|---|
| layout | `0x847FD316` | 静态定位：`(ctx, utf8, len≤50, flags, out)`，`[ctx+0xc]==1` 状态门 | 入口 A/B；参数形状 C |
| draw | `0x847FD962` | 静态定位：`(ctx, fontA, type, fontB, fontC)`，槽查找后尾跳 `0x847FD588` | 入口 A/B；参数形状 C |
| 核心绘制 | `0x847FD588` | 内部 `0x047FBF5E/0x047FBF96` + G2 共享助手 | B |
| 槽索引 | `0x848018EE` | `ctx->[0] + id*0x44`（4 条指令） | A（形态） |
| 槽查找/分配 | `0x848018FA` | 按 `desc[0]/desc[1]` 匹配 `+0x34/+0x38`，找不到则分配 | B |
| 表遍历 | `0x848019EA` | 上限 0x20 | B |
| 扩展名/魔数 | `0x848016F8` / `0x848017B6` | `.FDL/.BDF/.DIF` / 魔数 | B |
| 三个全局 | `0x07DF2A74`（槽表/engine ctx）、`0x07DF29FC`（字体/字形缓冲池）、`0x07DF2A64`（度量/槽尺寸） | FDLPROBE 一次只读；角色为推断 | **C**（待飞升 B） |
| 相邻字面量 | `0x07DF2A58`、`0x07DF2A00` | 同一 `.data` 线，推断为同结构邻居 | C |
| 字体数据 | `out/openvg-probe/osdover.bin`：7 个 `FDL Font` 块，1,327 字形 / 96,589 B（72.8 B/字形） | 矢量 PATH，不是位图（A）；**0x0F000000+ 是原厂 OSD 映射禁区，绝不写** | A（结构/禁区） |

**缺口清单**：

| # | 缺口 | 说明 / 判据 | 等级 |
|---|---|---|---|
| M3-1 | **ctx 来源与三个全局的角色未证** | `0x07DF2A74` 是否就是 `ctx`（`layout`/`draw` 的 r0）；`[G1]` 是否指向槽数组；`G2` 的 `+8` 是否 size、`G3` 是否尺寸因子 | C → FDLPROBE 真机读后 B |
| M3-2 | **layout/draw 参数形状未证** | `len` 是字节数还是字符数（中文/ASCII 各试一次）；`flags` 的 3 个位（`lsls #0x1d/#0x1f/#0x1e`）；`type` 取值与字号关系（`0x047FBF96` 的 `0x2C/0x28/0`）；返回值（`0`/`-1`/`-8`/`-0xb`）语义；`out` 指针类型 | C；`s5_fw_fdl_gx9.h` 已标 [C] 未链接 |
| M3-3 | **颜色/RGBA 来源未定位** | GX9 `draw` 没有 rgba 参数（S5 有）；颜色应在槽/ctx/paint 状态某处，未验证；`0x84814EFA`（vgCreatePaint→drawPath→destroyPaint）是字体位图路径的另一条线索 | C |
| M3-4 | **字体加载/ bank / 语言** | S5 的 4 个全局（engine `0x0B14BF44`、mode-1 ctx `0x0B14BF4C`、bank id `0x0B14BF50`、RTOS 信号量 `0x06F4968C`）在 GX9 的等价物未定位；`osdover` 字体如何映射到 RAM、槽分配参数 `desc` 结构未证 | C |
| M3-5 | **坐标/矩阵语义未证** | S5 用 `VG_MATRIX_PATH_U2S` + `translate(x, surf_h−y)` + `scale(1,−1)`；GX9 FDL 是否自带变换、Y 原点/可见高与 surface 高的关系未知；需要 M2-3 的 translate/scale 或矩阵 | C |
| M3-6 | **对固件状态的副作用未知** | GX9 `draw` 是否改 paint/matrix/MASKING 等固件状态；S5 的 `text_draw_path` 会销毁临时 paint（画完要重设）。GX9 必须用 M4 括号包住并从 `vgGetError` 检查 | C（安全必需） |
| M3-7 | **未链接/未上机** | `s5_fw_fdl_gx9.{c,h}` host 55/0，等 FDLPROBE 飞行定型参数形状后才链接；当前文字用自建 4-bit CJK 位图（67,536 B 语言包）可用，不阻塞矩形 HUD | B |

**明确不是缺口**：不需要 S5 的 `text_create_path/release_path/draw_path` 三个地址（已 A 否证）；GX9 没
有 path 对象，必须用 GX9 自己的封装（`fdl.md` §5）。

---

## 4. M4 —— 状态纪律：13 标量 + 4 矩阵 + 2 paint

**上游参考**：`s5_ui_render.c:1987-2010`（保存）、`2035-2043`（设已知值）、`2082-2104`（严格逆序恢复）。
**GX9 对应**：`archive/legacy/port/gx9/navv4/nav_vg_state.{c,h}`：13 项标量/paint/矩阵 + `VG_CLEAR_COLOR`；
host `test_nav_vg_state` **35/22**（保存/恢复调用序列断言）。

| # | 状态 | 缺口 | 等级 |
|---|---|---|---|
| M4-1 | 已有（A/B） | 全部所需 VG 调用（`geti/seti/getf/setf/getfv/setfv/get_paint/set_paint/get_matrix/load_matrix/load_identity`）都在 `s5_fw_api_gx9.h` 已绑定；`nav_vg_state.c` 已链接进 navv4 | A（绑定）/ B（host） |
| M4-2 | **缺（真机）** | P2 对焦框是否不再消失：状态括号是实现后的验证项，**未飞**；需要与 M1/GAPIPROBE 一起的飞行判据 | 待飞 B |
| M4-3 | **缺（健壮性）** | 若某 `vg_geti` 在 GX9 返回 0 或报错，恢复会把固件状态写成 0；应先 host 桩跑通序列，上机逐调用查 `vgGetError`（`luminol-upstream.md` J3） | C（风险） |
| M4-4 | **缺（集成）** | 目前只包 `vg_rect_try`/`vg_clear_try` 探针；尚未包 M2 产品图元、FHOOK/M3 文字绘制 | B（软件） |
| M4-5 | — | **无新地址缺口**（明确：M4 是“零地址”缺口） | — |

---

## 5. M5 —— HUD 注册与可见性门控

**上游参考**：`plugins/cinhud.c:641-705, 848-860`（`register_hud` + `on_render(ctx,vp_w,vp_h)`；视口
`vp_w/vp_h < 64` 不画；状态变化才 `set_hud_visible`；待机 2 Hz 降频）。
**GX9 对应**：我们的浮窗本身就是 HUD 等价物（`nav_float.c`，A 路线真机可用：8 行×34 px、玻璃 alpha、
长按连续、`Fn2` 退出），但没有注册/可见性抽象。

| # | 缺口 | 说明 | 等级 |
|---|---|---|---|
| M5-1 | HUD 注册表/回调协议 | GX9 无 Luminol 的 `s_ui` 服务注册表；需在 payload 内自建轻量 `hud_spec{on_render, ...}` + 当前 `want/cur` 可见性状态；纯软件，无新固件地址 | C/B（软件） |
| M5-2 | 视口护栏与重绘节流 | 未实现 `vp_w/vp_h < 64` 护栏；当前每帧重建卡片，未按“状态变化才重绘/暂停 2 Hz”优化 | B（软件） |
| M5-3 | 常驻态唤出依赖 O18 搬迁 | 当前 payload 区 Wi-Fi 后不可执行（A）；搬迁后 `nav_keyhook_event` 长按唤出/菜单仍须真机复验（navv28b/navv29 曾在旧区验证 A，但新区无证据） | A（旧区）/ 待验（新区） |
| M5-4 | 已有等价物 | 视口尺寸用 record（`RO_SCR_LCD 0x07F98248`）+ 平面表只读；FUSE/SAFE/IDGATE/白屏守卫等本地状态机可复用 | A（已有） |

**无新固件地址缺口**（纯软件 + 依赖搬迁与真机验收）。

---

## 6. M6 —— 生命周期：EGL epoch / 句柄失效 / 前置门

**上游参考**：`s5_ui_render.c:241-282, 1950-1971`（三道门；paint 句柄绑定 context/dpy/epoch；
context 变化或 `VG_BAD_HANDLE_ERROR 0x1000` → `ui_reset_gpu_handles()`；`egl_on_context_lost`）。

**GX9 已有**：

- EGL 地址：`eglGetCurrentContext 0x847F99E8`、`eglGetCurrentSurface 0x847F995E`、
  `eglBindAPI 0x847F7128`、`eglWaitClient 0x847F83AE`（A 逐字节同 GX80）；
  `eglQueryAPI` 在 `s5_fw_api_gx9.h` 中是 `0x847F8392`，注释记 **真机 2026-12-14 返回 `0x30A1`**（A，on-camera）；
  `openvg.md` 地址摘要同；`openvg-addresses.md` §1 表仍把 `0x847F8392` 标作 `eglGetError` 并写
  “`queryAPI` 未找到严格形态”（**旧文冲突，以真机结果为准**）。
- `eglQuerySurface`：`openvg.md` §3.5 已把 P3 结案为**真地址 `0x847F818C`**（4 参数，`dpy ∈ {1,2}`）；
  `0x847F8104` 是 2 参数销毁类、已否证；**但 `s5_fw_api_gx9.h:67` 仍为 `0x847F8104`**，
  `navanav.c:1975-76` 调 `s5_fw_egl_query_surface(0u, r.surf, …)` → 地址错且 `dpy=0` 必被拒（**A**）。
- 前置门：`s5_gx9_vg_context_ready()`（ctx 非 0 且 `[ctx+8]==0x30A1`）；GAPIPROBE 真机
  `gapi=0x30A1`、`gsdmatch=1`、`vgstep=2`（A）；API id 读 `[ctx+8]` 绕过 `eglQueryAPI`（A 结构）。

**缺口清单**：

| # | 缺口 | 说明 | 等级 |
|---|---|---|---|
| M6-1 | **绑定/调用方仍用旧 `0x847F8104`** | 改为 `0x847F818C` + `dpy∈{1,2}`，或统一用 record 的 `w/h/stride`（已有 `RO_SCR_LCD 0x07F98248`）作视口；同时统一 `openvg-addresses.md` §1 的旧值 | **A**（已证伪/已证真址） |
| M6-2 | **持久 paint 的 epoch/句柄失效未实现** | 目前每次绘制临时 `create/destroy paint`（天然规避失效，代价每帧两次固件调用）；若换成持久 paint，必须实现 context/dpy/epoch 绑定、错误 `0x1000` 重置、`ui_reset_gpu_handles` 等价 | B（软件） |
| M6-3 | **context lost 通知入口未定位** | S5 的 `eglDestroyContext`/`eglTerminate`（用于主动失效句柄）在 GX9 未定位；若不做持久 paint 可暂不需要，否则需只读探针/静态逆 | C |
| M6-4 | **休眠/热重启后 VG/FDL/EGL 状态与全局重建未验** | FDL 三个全局、paint 句柄、`[ctx+8]` 在休眠/软重启后的值无真机数据；上游 `egl_on_context_lost` 的 GX9 等价路径待验证 | C |
| M6-5 | **同步点未接** | `eglWaitClient 0x847F83AE`/`vgFinish 0x848D3FC6` 在 VGMIX（CPU 拷 back→front）与 FHOOK（present 前写 front）中何时调用未定型；M1/M2 都需要 | A（地址）/ B（时序待定） |
| M6-6 | **默认/异常兜底** | S5 的 `surf_w=960, surf_h=640` 默认 + `320≤qw≤1920` 校验；GX9 应照抄“默认+范围校验”，但以 record 的 h 为 Y 翻转基准（P3 已给结论，未接） | B（设计） |

---

## 7. 跨 M1–M6 的平台化缺口（常驻 payload）

| # | 缺口 | 依据/状态 | 等级 |
|---|---|---|---|
| P-1 | **搬迁目标与自搬运** | `self-relocation.md` 机制已写（LMA/VMA 分离、boot 段 108 B 已写）；VMA=`0x04770000` 链接实验 `_end=0x0481FAA8`，超插件区 195,240 B；候选与洞见 [`ram-holes-2026-12-15.md`](ram-holes-2026-12-15.md) §5 | 设计 B；未刷/未飞 |
| P-2 | **体积压缩** | `band_buf` 48→16 行 −110,592、`s_s5l_body` 4→2 槽 −73,346、`langbuf` −11,278（≈−195,216）；若用 576/608 KiB 可少压 | 账目 B |
| P-3 | **目标区运行期自检** | 建议把 navv31 `CANARY` 思路扩到目标区（`0x04770000` 首/中/尾 + `0x047E0000`），一次飞行把插件区从 B 升 A 或证伪 | 未做（建议） |
| P-4 | **Wi-Fi 后验收** | 冷启动→拍照媒体事件→连 Wi-Fi 30–60 s 不重启→长按 AF/AE 菜单/浮窗可用；缺一不可 | 待飞 |
| P-5 | **文档一致性债务** | `openvg-addresses.md` §1（query_api/query_surface 旧值）、`addresses.md` §6.0（`0x84758000` 64K 对齐说法）、`s5_fw_api_gx9.{c,h}`（`0x847F8104`）需统一；本分析未改既有 docs | A（事实） |

---

## 8. 结论（一句话）

GX9 的 M1/M2/M4/M6 主要剩**验证与软件集成**（少数绑定/地址需按已有 A/B 级结论更新），
M3（FDL 文字）是**唯一真实接口缺口**（入口已定位、参数/全局/颜色仍为 C，等 FDLPROBE 飞行定型）；
所有模式“在 Wi-Fi 后可持续运行”的共同前提是 O18 搬迁 + 一次目标区 canary 真机验收。
