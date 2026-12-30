# Luminol 移植 · 总览（2026-12-14）

> **本文件是 Luminol 移植的现行入口。** 它合并了 2026-12-13 的 6 篇规划/清单/风险/设计文档
> 与 2026-12-14 的上游精读；旧篇保留为证据与时间线（见 §7），正文不删除。
>
> 证据口径：**[A]** 逐字节/真机可复验；**[B]** 结构吻合（序言、调用形态、常量）；**[C]** 推断。
> 上游代码全部来自 `_refs/Luminol`（S5 / MC801 V2.90，只读参考）。
>
> **状态更新（2026-12-15）**：项目已迁到 `nova-gx9` 基座（`xwx-maker/nova` `nova-gx9` v12.0 +
> `hoangphi01/novax9` 引导层）；“在 nova-gx9 基座上结合 luminol”是现行下一路线。
> 本文 §2 中旧 navv 的 A/B 路线（`archive/legacy/port/gx9/navv4/`、FHOOK/FDL 飞行）已随迁移归档，只作模式与证据参考；
> 现行基座见 [`nova-gx9.md`](nova-gx9.md)，缺口盘点见 [`luminol-gaps-2026-12-15.md`](luminol-gaps-2026-12-15.md)。

---

## 0. 一句话

Luminol 值得移植的不是「21 个地址」，而是**六个实现模式**；地址早已定位，当前真正的缺口只有
**FDL 文字接口**。A 路线（CPU raster 浮窗）已完成并存档；B 路线（OpenVG HUD）已到
**present 前跳板（FHOOK）+ FDL 只读探针（FDLPROBE）待飞**。

---

## 1. 路线判断：为什么是 Luminol，而不是继续 NOVA

| 证据 | 内容 | 等级 |
|---|---|---|
| 三家固件同源 | GX9 / GX80 / S5 共用 Panasonic KCSPEC GUI 栈；swap funnel、swap caller、`eglWaitClient` 逐字节相同 | A |
| EGL 层在手 | GX9 `0x847F7000..0x847FA000` 与 S5 EGL 跨度只差 1.3%，36 个函数序言 | A |
| VG 层完整 | 26/26 个 VG 入口按同一 delta 命中合法 Thumb 序言；固件自己就在 present 前画 VG | A |
| 挂点已掌握 | funnel `0x0480A442` 与 present `0x047F3314/0x047F3454` 都有字节级证据 | A |

**成本结论**：只做「LUT 浮窗」时，A 路线更快（已完成）；做「可持续扩展的相机 UI 平台」时，
Luminol 路线上限高一个量级。当前选择是**混合路线**：保留我们的 GX9 loader/门禁/卡包，
只移植 Luminol 的**软件层模式**与图形接口。

---

## 2. 已落地能力（按层）

| 层 | 已落地 | 证据 |
|---|---|---|
| 全屏菜单 | 7 个 L1 项（LUT / 界面 / 图像质量 / 视频 / 色彩调节 / 工具 / 关于）、48 行、409 值；中文；L2 真分组 / L3 行；Luminol 确认模型（SET=+1、AF/AE=-1、Fn2 退出） | 真机 |
| LUT | 4 个 S5L 17³ 槽 + `NOVALUTS.BIN`；强度 0–100%（10% 一档）；选择/强度持久化；apply 钩子 + `LUTKEEP` | 真机 |
| 浮窗（A） | `nav_float.c`：6 行 picker、软件 alpha、键位、catalog 窗口；`return 0` 不冻结 | unicorn 28 项 + 450 组混合 |
| 几何（A3） | `nav_float_geom.c`：卡片 / 6×41 行 / 滚动条 / 强度条 / band 裁剪的纯整数几何 | host 71/0，未链接 |
| 图形（B） | 22 VG + 6 EGL 绑定；`GAPIPROBE`/`GAPIVG`/`VGCLEAR`/`VGMIX`/`GPXPROBE` 真机通过 | 真机 |
| 状态纪律 | `nav_vg_state.c`：13 标量 + 4 矩阵 + 2 paint 保存/恢复（P2 修复） | host 35/22 序列 |
| present 前钩子 | `stubp.S` 28 B @ `0x03E9F0E4`；两站点共用 B.W；fail-closed 安装/恢复；`FHOOK`/`FHDRAW` | unicorn 20/0，未飞 |
| FDL 探针 | `FDLPROBE=1` 只读三个全局 + 相邻字段；默认 0 | 构建/门禁，未飞 |
| FDL 草案 | `s5_fw_fdl_gx9.{c,h}`：layout/draw + 5 全局只读 probe；50 B 上限、RAM-only | host 55/0，未链接 |
| 输入/安全 | keyfilter/keyswallow/keyhook、FUSE/SAFE/IDGATE、白屏守卫 | 真机 |

---

## 3. 上游六个实现模式（细节见旧篇 `Luminol上游精读与GX9对照`）

| # | 模式 | 上游出处 | GX9 对应 |
|---|---|---|---|
| M1 | 合成器挂点：`next_fn` 之后、present 之前直接写 front | `plugins/menu_bg.c:401-497` | `FHOOK`：`0x047F3314/0x047F3454` → 共用跳板 |
| M2 | S16 路径 + `vgDrawPathDMP` 图元 | `s5_ui_render.c:286-405` | `vg_rect_try` / 待卡片化 |
| M3 | FDL 文字：`translate + scale(1,-1)` | `s5_ui_render.c:1183-1243` | GX9 接口不同，需自写封装 |
| M4 | 13 标量 + 4 矩阵 + 2 paint 状态纪律 | `s5_ui_render.c:1987-2104` | `nav_vg_state.c` |
| M5 | HUD 注册 / 可见性门控 | `plugins/cinhud.c` | 浮窗状态机（已有） |
| M6 | EGL epoch / 句柄失效重建 | `s5_ui_render.c:241-282` | 临时 paint 规避；持久 paint 时要补 |

---

## 4. 依赖与缺口

- Luminol 源码实际引用 **66 个 `s5_fw_*`**；`registry/s5_v29.json` 共 128 个函数符号。
- GX9 已绑定 **22 VG + 6 EGL**；源码需要的 20 个 VG 里 18 个已覆盖（`vg_scale`/`vg_translate`
  可由 delta 推出，B 级）。
- **FDL 6 个**：S5 的 `text_create_path/release_path/draw_path` 在 GX9 上是数据（A 级否证）；
  GX9 自有引擎已定位（`0x847FD316` layout / `0x847FD962` draw），**接口不同**，必须写封装。
  **草案已写**（`archive/legacy/port/gx9/luminol/s5_fw_fdl_gx9.{c,h}`，host 55/0，未链接）；参数形状仍为 [C]，
  等 `FDLPROBE` 飞行定型。
- **fs 13 个**：GX9 6 个入口签名全不同；浮窗路径用 `p_file_*` 即可，不必逐个实现。
- **dram 4 个**：路径 A/B 都不需要（payload `.bss` 约 1.1 MiB 够用；插件平台才要 16 MiB 池）。
- 文件闭包：最小可编译集合约 **3,100–3,600 行**（含头文件），不是整个 SDK 的 12,000+ 行。

---

## 5. 风险（现行版）

| ID | 风险 | 触发 | 缓解/判据 |
|---|---|---|---|
| R1 | FDL 接口对不上 | 文字画不出/崩溃 | 先做无文字矩形 HUD；FDL 只需 GX9 封装，不改地址 |
| R2 | 漏斗/挂点 context 无效 | VG 调用失败 | `GAPIPROBE` 已证 `gapi=0x30A1`、`gready=1`；present 前更安全 |
| R3 | 跳板 ±16 MiB / 写坏显示任务 | 相机异常 | `FHOOK` 两站点均 9.33 MiB；原字节校验、读回、失败不写 |
| R4 | 闪烁 / 时序 | 卡片可见但不稳 | `FHOOK` 在 present 前写 front；仍闪则第二 OSD 平面 |
| R5 | FDL 需要 NAND 读字体 | 触碰禁区 | **绝不写 `0x0F000000+`**；只读已映射 RAM |
| R6 | 测试基线过时 | 完整构建失败 | **已解决（2026-12-14）**：pages/navv5 重写（198/0、114/0），完整构建 EXIT=0；novahold 旧像素 oracle 移出 navv4 门禁 |

---

## 6. 现行下一步（按顺序）

1. **写卡配置 A**：`GAPIPROBE=1 … VGMIX=1 GPXPROBE=1 FDLPROBE=1 FHOOK=0`
   —— 验证 A2 对焦框是否恢复、`blitms`、FDL 三个全局。
2. **写卡配置 B**：`FHOOK=1 FHDRAW=180` —— 验证 present 前写 front 是否无闪烁。
3. 若 B 稳定：把 `nav_float_draw` 的 CPU raster 换成 VG 图元（M2），文字仍用现有位图。
4. 若 B 仍闪：第二 OSD 平面只读探针（`osd_off.h` v[9]）。
5. FDL 封装（M3）：草案已写（host 55/0，未链接），等 FDLPROBE 飞行定型参数形状后再链接。
6. ~~重写 `test_navv4_pages.py` 以匹配 7-rail + Colour 子页模型~~ **已完成（2026-12-14）**：
   pages 198/0、navv5 114/0，完整构建 EXIT=0；另加 A3 几何层 71/0。

---

## 7. 旧篇索引（保留为证据）

| 旧篇 | 现在的作用 |
|---|---|
| `Luminol路线评估-2026-12-13.md` | 同源证据与成本对比的完整推导 |
| `Luminol迁移计划-2026-12-13.md` | 工作分解与两条路径的工作量 |
| `Luminol迁移风险清单-2026-12-13.md` | R1–R6 的展开与检测方法 |
| `Luminol适配层设计-2026-12-13.md` | 绑定评审、SoftFP、语义隔离、竞技场 |
| `Luminol移植清单-2026-12-13.md` | 66 个函数、文件闭包、`vg_scale` 推导 |
| `Luminol-UI-2026-12-13.md` | 0019–0022 的 UI 像素/焦点细节 |
| `Luminol上游精读与GX9对照-2026-12-14.md` | M1–M6 的逐行证据与 J1–J3 |
