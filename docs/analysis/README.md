# 分析文档索引

> 状态：**现行索引**（2026-12-15 修订）。这里放现行总览、地址/接口与实现证据。
> 被完全取代的旧篇已移入 [`../../archive/docs/analysis/`](../../archive/docs/analysis/)；
> 仍然有用的细节篇保留在本目录，文件名统一为 kebab-case。

## 1. 现行总览（先读）

| 文档 | 内容 |
|---|---|
| [`nova-gx9.md`](nova-gx9.md) | **现行基座** NOVA GX9 v12.0（`xwx-maker/nova` `nova-gx9`）与底包来源 hash 核对（§3.1） |
| [`lut-float-nova-gx9.md`](lut-float-nova-gx9.md) | **现行** nova-gx9 基座上的 LUT 浮窗：接入点、渲染/按键/数据/清理方案与约束；**真机验证通过（v2，2026-12-15）**；§7.7 统一 SD 卡 S5L 模型（上限 64，2026-12-15 写卡待上机） |
| [`s5-helper-research-2026-12-15.md`](s5-helper-research-2026-12-15.md) | S5 助手 3.2.2 只读调研（原理、可借鉴/不可照搬、GX9 傻瓜部署工具方案建议；`gx9工具` 参考） |
| [`luminol.md`](luminol.md) | 下一路线参考：“在 nova-gx9 上结合 luminol”——路线判断、六个实现模式、依赖与缺口、风险 |
| [`openvg.md`](openvg.md) · [`lut-float.md`](lut-float.md) | **旧 navv 路线（已归档）**：OpenVG B 路线与 A 路线浮窗 |

> 旧 navv 路线已于 2026-12-15 归档；下面 §2–§5 中依赖 `port/gx9/navv4/` 的细节篇保留为历史证据与参考。

## 2. 地址与接口（现行参考）

| 文档 | 内容 |
|---|---|
| [`addresses.md`](addresses.md) | GX9 内存布局、OS 原语、逐字节证据；`gx9_analyze verify` 可复验 |
| [`openvg-addresses.md`](openvg-addresses.md) | VG 26/26、EGL 4/4、FDL 6 + 全局、挂点 |
| [`fdl.md`](fdl.md) | FDL layout/draw 参数、槽引擎、三个全局 |
| [`present-hook.md`](present-hook.md) | present 两站点字节、可链式判据、28 B 余量、跳板方案 |
| [`static-analysis.md`](static-analysis.md) | 2026-12-14 并行静态复核：querySurface、二次 blit、AF 框、fs 语义 |
| [`firmware-hooks.md`](firmware-hooks.md) | 固件挂载点总表 + 内存边界修正（96 KiB 尾洞 / 512 KiB 尾 FF 区 / 对齐） |
| [`ram-holes-2026-12-15.md`](ram-holes-2026-12-15.md) | 2026-12-15 并行洞枚举、插件区核实、候选表与 BL 距离 |
| [`luminol-gaps-2026-12-15.md`](luminol-gaps-2026-12-15.md) | 2026-12-15 并行 M1–M6 缺口清单（M3 FDL 是唯一真接口缺口） |

## 3. 实现细节与证据

| 文档 | 内容 |
|---|---|
| [`luminol-ui.md`](luminol-ui.md) | Luminol 风 UI：0019–0022 的像素、焦点、页面模型 |
| [`luminol-upstream.md`](luminol-upstream.md) | 上游 M1–M6 的逐行证据与 GX9 对照 |
| [`openvg-feasibility.md`](openvg-feasibility.md) | 26/26 VG 的逐字节推导与 dump/解密 |
| [`openvg-gap.md`](openvg-gap.md) | Luminol 依赖 → GX9 缺口的逐条矩阵 |
| [`lut-hardening.md`](lut-hardening.md) | LUT 读包路径：失败关闭、缓存、重试、host 测试 |
| [`s5l-lut.md`](s5l-lut.md) | S5L 17³ → GX9 9³ 的烘焙、子集与切表 |

## 4. 实测记录

| 文档 | 内容 |
|---|---|
| [`flight-fhook.md`](flight-fhook.md) | FHOOK/FDLPROBE 飞行配置 A/B/C、判读表、回退、写卡清单 |
| [`navv28-resident-payload.md`](navv28-resident-payload.md) | 静默载荷 RAM 常驻 + tick 无关闸门；O16 闭环、O18 判据 |
| [`o18-payload-region.md`](o18-payload-region.md) | O18 根因定位：payload 运行区 `0x00A13000` 在 Wi-Fi 后不可安全执行；12 组受控对照与搬迁/安全模式路线 |
| [`self-relocation.md`](self-relocation.md) | 自搬运（navv32）：LMA `0x00A13000` / VMA `0x04770000`、`boot.S`、BSS 压缩、测试 shim、验收 |
| [`lut-boot-reboot-2026-12-15.md`](lut-boot-reboot-2026-12-15.md) | navv32/33 + LUT 文件 → 开机重启（O19，未解）：现象矩阵、已排除项、未测二分 |

## 5. 已归档

以下旧篇被总览完全取代或已闭环，原文在
[`../../archive/docs/analysis/`](../../archive/docs/analysis/)：

- Luminol：路线评估、迁移计划、迁移风险清单、适配层设计、移植清单
- OpenVG：像素不可见问题描述、可见性突破与遗留问题、结论与下一步
- LUT：浮窗启动报告、浮窗设计（A 路线已存档，代码为准）
- 其他：GX9 总纲、GX9 SD 卡 hook 交付说明、O16 调研、navv26 闸门、代码迁入记录

> 归档文档只作时间线与证据，结论以本目录总览、[`../status.md`](../status.md)、
> [`../open-issues.md`](../open-issues.md) 为准。
