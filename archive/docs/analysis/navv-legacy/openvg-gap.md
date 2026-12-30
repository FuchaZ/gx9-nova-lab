# Luminol OpenVG HUD → GX9 移植差距表（2026-12-13）

> **状态（2026-12-14）：已合并到 [`OpenVG路线-总览-2026-12-14.md`](openvg.md)。**
> 本文保留为证据与时间线；现行结论以总览为准。

> 配套：`LUT-浮窗-启动报告-2026-12-13.md`（问题定义）、`LUT-浮窗-设计-2026-12-13.md`（A 路线）、
> `_backups/navv23-float/README.md`（A 路线存档）。
> 本文只做**差距分析**，不重复并行会话的静态逆向（它的产物在 `out/openvg-probe/`，
> 结论文档为 `OpenVG-可行性-2026-12-13.md`）。
> 所有 S5 地址来自 `_refs/Luminol/registry/s5_v29.json`（MC801 / firmware 2.90），
> **一个都不能直接搬到 GX9**（program `0x83E80000` / postboot1 `0x847F0000`）。

---

## 0. 一句话

Luminol 的浮窗不是"自己画像素"，而是**借固件的 OpenVG 上下文**画；
它的全部成本 = 一张 **28 个入口**的固件 API 表 + **FDL 矢量字体** + **eglSwapBuffers 挂点**。
GX9 上这三样**都还没有可用的地址**，所以 B 路线的真正问题不是"怎么画卡片"，
而是"这 28 个入口能不能在 GX9 上定位"。卡片本身我们已经会画了（A 路线证明了）。

---

## 1. Luminol 的依赖清单（按调用链分层）

### 1.1 挂点（1 个）

| 依赖 | S5 地址 | 作用 | GX9 现状 |
|---|---|---|---|
| `eglSwapBuffers` | `0x064C3CDA` | `ui_hook_egl_swap` 在**原生呈现前**调 `s5_ui_render_overlay(dpy, surf)` | **未定位**。我们已有的是**更底层**的 swap 漏斗 `0x0480A442`（A 路线在用）。漏斗里能不能调 OpenVG，取决于"此时 context 是否有效"——**待验证** |

> 注：Luminol 的挂点比我们**更靠外**（在 eglSwapBuffers 入口），我们的漏斗在它内部。
> 这意味着：如果我们能在漏斗里确认 `eglGetCurrentContext() != 0` 且 API 是 OpenVG，
> 理论上可以在漏斗里直接画，不需要 eglSwapBuffers 的地址。**这是一条省掉 1 个入口的捷径**。

### 1.2 三道前置门（4 个 EGL 入口）

```c
cur_api  = s5_fw_egl_query_api();                    // 0x064C2386
cur_ctx  = s5_fw_egl_get_current_ctx();              // 0x064C38F6
cur_draw = s5_fw_egl_get_current_surf(EGL_DRAW);     // 0x064C3952
qw_ok    = s5_fw_egl_query_surface(dpy, surf, EGL_WIDTH, &qw);   // 0x064C2180
```
任一不满足 → `SKIP`，不画（`s5_ui_render.c:1958-1976`）。

| 入口 | S5 地址 | GX9 现状 |
|---|---|---|
| `egl_query_api` | `0x064C2386` | 未定位 |
| `egl_get_current_ctx` | `0x064C38F6` | 未定位 |
| `egl_get_current_surf` | `0x064C3952` | 未定位 |
| `egl_query_surface` | `0x064C2180` | 未定位 |
| `egl_get_error` | `0x064C0D74` | 未定位 |
| `egl_destroy_context` | `0x064C33EE` | 未定位（Luminol 用来失效 GPU 句柄） |
| `egl_terminate` | `0x064C111C` | 未定位（同上） |

**GX9 唯一的 A 级图形入口**：`eglWaitClient 0x847F83AE`（逐字节相同，
`docs/analysis/GX9-地址表-v0.md:297`）。它在 postboot1，说明 **postboot1 里确实有 EGL 层**。

### 1.3 绘制（26 个 OpenVG 入口）

S5 的地址是**连续的薄封装区**：`0x065D9280` … `0x065DA992`（跨度约 5.9 KB）。

| 入口 | S5 地址 | 浮窗卡片是否需要 |
|---|---|---|
| `vg_get_error` | `0x065D9280` | 可选（诊断） |
| `vg_flush` | `0x065D92A2` | 可选 |
| `vg_finish` | `0x065D92CA` | 可选 |
| `vg_load_identity` | `0x065D92F2` | **需要** |
| `vg_load_matrix` | `0x065D9306` | **需要** |
| `vg_get_matrix` | `0x065D931E` | **需要**（保存状态） |
| `vg_translate` | `0x065D934E` | **需要** |
| `vg_scale` | `0x065D936A` | **需要** |
| `vg_setf` | `0x065D93BA` | 可选 |
| `vg_seti` | `0x065D93D6` | **需要**（BLEND_MODE / MASKING / SCISSORING / MATRIX_MODE） |
| `vg_setfv` | `0x065D93F2` | **需要**（CLEAR_COLOR 保存/恢复） |
| `vg_getf` | `0x065D9432` | 可选 |
| `vg_geti` | `0x065D9450` | **需要**（保存 13 个状态） |
| `vg_getfv` | `0x065D948C` | **需要** |
| `vg_set_param_i` | `0x065D9572` | **需要**（PAINT_TYPE） |
| `vg_set_param_fv` | `0x065D961C` | **需要**（PAINT_COLOR） |
| `vg_clear` | `0x065D9B0C` | 不需要（卡片不铺底） |
| `vg_draw_path` | `0x065D9D4E` | 可选（Luminol 用 DMP 版） |
| `vg_create_paint` | `0x065D9DA4` | **需要**（2 个） |
| `vg_destroy_paint` | `0x065D9DBE` | **需要** |
| `vg_set_paint` | `0x065D9DE8` | **需要** |
| `vg_get_paint` | `0x065D9E04` | **需要**（保存状态） |
| `vg_destroy_image` | `0x065D9EA0` | 不需要 |
| `vg_draw_subimg_dmp` | `0x065DA76E` | 不需要 |
| `vg_draw_path_dmp` | `0x065DA884` | **需要**（Luminol 实际用这个画 rrect） |
| `vg_create_std_img_dmp` | `0x065DA992` | 不需要 |

**浮窗卡片最小 VG 子集 = 14 个**（加粗项）。

### 1.4 文字（3 个 FDL 入口 + 全局上下文）

| 依赖 | S5 地址 | 作用 |
|---|---|---|
| `text_create_path` | `0x072A09B6` | 把 UTF-8 串变成 VG 路径 |
| `text_release_path` | `0x072A09BE` | 释放路径 |
| `text_draw_path` | `0x072A09F0` | 画路径 |
| `fdl_set_prop` | `0x072A38A8` | 设置字号/字重（Luminol 用） |
| `fdl_open_font_mem` | `0x072A50BA` | 打开内存字体 |
| `fdl_close_font` | `0x072A5206` | 关闭字体 |

全局状态（`s5_ui_render.c:74-80`）：

| 地址 | 含义 |
|---|---|
| `0x0B14BF44` | FDL 引擎 handle（`0x072A9522`），10 个字体槽，384 KiB 池 |
| `0x0B14BF4C` | 当前 mode-1 字体上下文（`text_create_path` 用） |
| `0x0B14BF50` | 当前字体 bank ID（0=EN, 1=JA, 2=SC, 3=TC…） |
| `0x06F4968C` | 字体 RTOS 信号量 ID（`0x138`） |
| `0x073D7BA4` | Base font（Bank 0），2,411 字形 |
| `0x0F000000` | `20_osdover.bin` 10 MiB，多语言矢量字形集 |

**GX9 现状**：`FDL Font` 字符串 @`0x8401586C`（program），
`KCSPEC_ARM_OPENVG` @`0x847F69CC`（postboot1），`GUI_SKT_SwitchDisplay` @`0x847F66A0`。
**引擎与字体上下文地址全部未定位**。

### 1.5 视口解析（2 个数据地址）

```c
disp_idx = *(u32 *)0x0B14BFC0;                 // 0=LCD, 1=EVF
d        = *(u32 *)(0x0B352DE8 + i*0x38);      // display table
vw = d[6]; vh = d[7];                          // vis_w / vis_h
```

GX9 已有自己的等价物：`RO_SCR_LCD 0x07F98248` + record 的 `w/h/stride`
（`sites.h:97`），A 路线已经在用。**这一层不需要移植**。

---

## 2. 差距矩阵

| 层 | Luminol 依赖 | GX9 已有 | 缺口 | 取证难度 |
|---|---|---|---|---|
| 挂点 | `eglSwapBuffers` | swap 漏斗 `0x0480A442`（更内层） | 漏斗里能否调 VG（context 有效性） | **中**：一次只读探针可答 |
| 前置门 | 4 个 EGL 查询 | 无 | 4 个地址 | **高**：需要 dump 完整 postboot1 |
| 绘制 | 14 个 VG | 无（仅字符串证据） | 14 个地址 | **高**：同上 |
| 文字 | 3 个 FDL + 上下文 | 无（仅 `FDL Font` 字符串） | 3 个地址 + 4 个全局 | **最高**：FDL 在 postboot1 深处 |
| 视口 | 2 个数据地址 | 已有（record） | 无 | — |

**结论**：B 路线 = 定位 **21 个函数地址**（4 EGL + 14 VG + 3 FDL）+ **4 个全局上下文**。

---

## 3. 三条可能的捷径（按性价比排序）

### 捷径 1：在漏斗里画，省掉 eglSwapBuffers（省 1 个入口）

我们的漏斗 `0x0480A442` 比 `eglSwapBuffers` 更靠内，且**已经在钩子里**。
如果在漏斗里读一次 `eglGetCurrentContext()`（需要这 1 个入口）非 0，
就可以直接调 VG 绘制，然后 `return 0` 让固件正常交换。
**代价**：1 个 EGL 入口 + 14 个 VG 入口 + 3 个 FDL = 18 个。

### 捷径 2：不用 FDL，用我们已有的字体（省 3 个入口 + 4 个全局）

A 路线的 CPU raster 字体（`F_ROW`/`F_LG`/`F_MDB`，`.nova-src/developer/src/assets.c`；旧路径 `repo/developer/src/assets.c`）
是 4-bit RLE 位图。OpenVG 需要**矢量路径**，所以不能直接用。
但可以：把位图字形转成 VG 的 `vg_draw_image`（需要 `create_std_img_dmp`），
或者**继续用 CPU raster 画文字、只把卡片背景交给 VG**（混合方案）。
**代价**：混合方案要解决"CPU 写进 VG 正在渲染的 surface"的同步问题，风险高。

### 捷径 3：只做"半透明卡片背景"，文字仍用 CPU（省 3 个 FDL）

如果 VG 只能拿到 rrect 能力（14 个入口），文字用现有 CPU 字体画在
`band_buf` 再 blit —— 但那样又回到 A 路线的混合成本，且要和 VG 抢同一个 surface。
**不推荐**。

---

## 4. 与 A 路线的对比（为什么 B 值得试）

| 维度 | A 路线（已存档，已验证） | B 路线（OpenVG） |
|---|---|---|
| 半透明 | 软件 `mul8()`，**已验证**（450 组合） | 硬件 `SRC_OVER`，天然 |
| 残留风险 | 取决于固件是否整帧重绘（**未验证**） | 无（VG 每帧重画） |
| 每帧成本 | 360×368 混合 ≈ 1.5–3 ms（估） | GPU，可忽略 |
| 矩形外零写入 | **已验证**（unicorn F2） | 天然（VG 只画自己的路径） |
| 前置条件 | 无（现有钩子即可） | **21 个地址 + 4 个全局** |
| 工作量 | 已完成 | 多轮 RE + 多次写卡 |

**B 路线的价值**：如果 21 个地址能定位，浮窗就是"零成本、零残留、真半透明"的最终形态，
而且**同一套能力可以做整个 Luminol 风格菜单**（不止 LUT 卡片）。

**B 路线的风险**：21 个地址里只要 FDL 那 3 个拿不到，文字就得另想办法；
如果 VG 入口全拿不到，B 路线直接归零。

---

## 5. 取证路径（我能做、并行会话做不了的）

并行会话在做**静态逆向**（在 dump 里找地址）。我这边可以补**真机证据**：

### 5.1 只读 RAM 探针（GFXPROBE）

在 navv4 payload 里加 `GFXPROBE=1`：上机时**只读** dump 一段 RAM，回答：

1. **漏斗时刻的 EGL 状态**：`eglGetCurrentContext()` 是否非 0？
   → 这决定"捷径 1"是否成立，也是 B 路线最小的一个可验证假设。
2. **VG 状态块的位置**：Luminol 依赖 `vgGeti(VG_MATRIX_MODE)` 等 13 个状态。
   如果 GX9 的 VG 实现有全局状态块，它会在某个 RAM 区间；
   我们可以扫 `0x0B14Bxxx`（S5 的对应区间）附近的 GX9 等价物。
3. **UI 平面 buffer 的地址与格式**：`RO_PLANE_TAB + 0x0C` 已经是 A 路线在用的，
   但 VG 渲染的目标 surface 可能是另一个地址。
4. **`KCSPEC_ARM_OPENVG` 附近的代码**：静态，但可以验证"它是不是 VG 初始化的日志串"。

**探针只读，不写一个字节**，风险为零。

### 5.2 与并行会话的分工

| 谁 | 做什么 | 产物 |
|---|---|---|
| 并行会话 | 静态逆向：在 dump 里找 21 个入口的候选地址 | `out/openvg-probe/`、`OpenVG-可行性-*.md` |
| 本会话 | 真机只读探针 + 差距表 + 移植设计 | `GFXPROBE`（navv4）、本文 |

---

## 6. 结论

1. **B 路线可行性的唯一判据是 21 个地址**，不是卡片怎么画。
2. 卡片版式、配色、键位、状态机、混合算术**已经在 A 路线里做完并验证**，
   切到 B 只需要把"画"换成 VG 调用，其余**零返工**。
3. **最短验证路径**：先定位 1 个 `eglGetCurrentContext`（或等价物），
   在漏斗里只读确认 context 非 0 —— 这一步就能判定"捷径 1"成立与否，
   也决定 B 路线是否值得继续投入。
4. 如果 21 个地址全部拿不到，A 路线（已存档）是唯一退路，且它已经验证过
   "不冻结 + 半透明 + 矩形外零写入"三件事。

---

## 7. 下一步

1. 等并行会话的静态逆向结论（21 个地址的候选）。
2. 我这边：设计 `GFXPROBE` 只读探针（`b_probe`），把"漏斗时刻 EGL 状态"做成一次上机就能回答的问题。
3. 若并行会话给出候选地址，用 `GFXPROBE` 在真机上校验（只读，零风险）。
