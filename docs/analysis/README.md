# 分析文档索引

> 状态：**现行索引**。这里放现行基座、LUT/图形接口、Luminol 研究与调研证据。
> 旧 navv 路线（A/B 路线、自搬运、O18 等）的分析已移到
> [`../../archive/docs/analysis/navv-legacy/`](../../archive/docs/analysis/navv-legacy/)。

## 1. 现行基座与 LUT 浮窗（先读）

| 文档 | 内容 |
|---|---|
| [`nova-gx9.md`](nova-gx9.md) | 基座 NOVA GX9 v15.0（`xwx-maker/nova` `nova-gx9`）与底包来源 hash 核对（§3.1 / §5） |
| [`upstream-v15.3-gaps.md`](upstream-v15.3-gaps.md) | 上游 NOVA GX9 v15.3 相对 v15.2 的改动盘点、与本地 v15.2-port 的冲突面与逐项移植评估（只读分析） |
| [`lut-float-nova-gx9.md`](lut-float-nova-gx9.md) | 现行 LUT 浮窗 v2：接入点、渲染/按键/数据/清理、纯自定义 LUT 记录与真机验证 |
| [`s5l-lut.md`](s5l-lut.md) | S5L 17³ → GX9 9³ 烘焙、子集与切表 |
| [`s5-helper-research-2026-12-15.md`](s5-helper-research-2026-12-15.md) | S5 助手 3.2.2 只读调研（`gx9-tool` 方案参考） |

## 2. 下一路线：Luminol 结合

| 文档 | 内容 |
|---|---|
| [`luminol.md`](luminol.md) | 总览：路线判断、六个实现模式、依赖缺口、风险 |
| [`luminol-gaps-2026-12-15.md`](luminol-gaps-2026-12-15.md) | M1–M6 缺口清单（M3 FDL 是唯一真接口缺口） |
| [`luminol-ui.md`](luminol-ui.md) | Luminol 风 UI：像素、焦点、页面模型 |
| [`luminol-upstream.md`](luminol-upstream.md) | 上游 M1–M6 的逐行证据与 GX9 对照 |

## 3. 地址、接口与独立复核

| 文档 | 内容 |
|---|---|
| [`addresses.md`](addresses.md) | GX9 内存布局、OS 原语、逐字节证据（`archive/legacy/tools/gx9_analyze.py verify` 可复验） |
| [`firmware-hooks.md`](firmware-hooks.md) | 固件挂载点总表 + 内存边界修正 |
| [`openvg-addresses.md`](openvg-addresses.md) | OpenVG / EGL / FDL 26+4+6 地址与挂点（参考） |
| [`fdl.md`](fdl.md) | FDL layout/draw 参数、槽引擎、三个全局 |
| [`static-analysis.md`](static-analysis.md) | 并行静态复核：querySurface、二次 blit、AF 框、fs 语义 |
| [`ram-holes-2026-12-15.md`](ram-holes-2026-12-15.md) | RAM 洞枚举、插件区核实、候选表与 BL 距离 |

## 4. 已归档（旧 navv 路线）

以下旧篇被现行路线取代或仅作历史证据，统一放在
[`../../archive/docs/analysis/navv-legacy/`](../../archive/docs/analysis/navv-legacy/)：

- LUT 浮窗旧总览与加固：`lut-float.md`、`lut-hardening.md`
- OpenVG 旧路线：`openvg.md`、`openvg-feasibility.md`、`openvg-gap.md`、`present-hook.md`、`flight-fhook.md`
- 旧 navv 运行时与自搬运：`navv28-resident-payload.md`、`o18-payload-region.md`、`self-relocation.md`、
  `lut-boot-reboot-2026-12-15.md`

结论以 [`../status.md`](../status.md)、[`../open-issues.md`](../open-issues.md) 与
[`../roadmap.md`](../roadmap.md) 为准。
