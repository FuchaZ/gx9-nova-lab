# LUT 浮窗 · 总览（2026-12-14）

> **本文件是 LUT 浮窗的现行入口。** 合并了启动报告、A 路线设计、LUT 静态加固与 S5L 数据链；
> A 路线完整存档在 `_backups/navv23-float/`，B 路线（OpenVG/FHOOK）见
> `OpenVG路线-总览-2026-12-14.md`。旧篇保留为证据（见 §6）。
>
> **状态更新（2026-12-15）**：旧 navv 路线已归档；本页记录的 A 路线（CPU raster）与 B 路线
> 是旧基座上的实现，保留为历史证据与版式/键位参考。现行 nova-gx9 基座上的 LUT 浮窗
> （v2 真机通过，`GX9LDR.BIN` `8448c9ae…`）见 [`lut-float-nova-gx9.md`](../../../../docs/analysis/lut-float-nova-gx9.md)；
> 现行基座见 [`nova-gx9.md`](../../../../docs/analysis/nova-gx9.md)。

---

## 0. 一句话

LUT 浮窗要的是**不冻结交换**的 Luminol picker。**A 路线（CPU raster + `return 0`）已在真机验证：
浮窗不闪、`↑/↓` 切换与 `SET` 烧录正常。** 现行版式 8 行 × 34 px，玻璃 alpha 由 `FGLASS` 调
（默认 148 = 旧 0xD4 的 70%）；B 路线（OpenVG/FHOOK）作为可选升级，暂缓。

---

## 1. 需求与两条路线

| 路线 | 做法 | 状态 |
|---|---|---|
| **A** | `hook_swap` 里把卡片画进 `band_buf`，逐像素软件 alpha 混合进 `FTARGET=1` 的 **front**，`return 0` | ✅ **真机验证（2026-12-14）：不闪、切换/烧录正常** |
| **B** | 在 present 前用固件 OpenVG 画卡片（或 CPU 写 front），不冻结交换 | 入口已通；`FHOOK` 待飞 |

A 路线证明的三件事对两条路线都成立：**不冻结交换**、**半透明**、**矩形外零写入**。

---

## 2. A 路线（现行，真机验证）

- 文件：`port/gx9/navv4/nav_float.c/.h` + `nav_float_geom.c/.h`（几何单测）；
- 版式：320×368 @ (20,56)，**8 行 × 34 px**（2026-12-14），琥珀 `#F0AD14`，烟熏玻璃 `#0B0D12`，
  alpha 由 `FGLASS` 调（默认 148 = 旧 0xD4 的 70%）；
- 键位：UP/DOWN/`SET`/LEFT/RIGHT（强度）/`Fn2`；catalog = `NOVALUTS.BIN` 记录 + `LUT00..03.S5L`；
- **真机验证（2026-12-14）**：`FLOAT=1 FTARGET=1` 下浮窗不闪、切换/烧录正常。
  **`FTARGET` 必须为 1**：GX9 不交换 buffer，默认的 back 是死缓冲，画进去永远不可见；
- **3 秒自动关闭已修**：`hook_swap` 的 navv9 看门狗不再作用于 `FLOAT`/`FPROBE`；
- 触发：`QUIET=1` 插卡不弹，长按 `WAKEKEY`（默认 AF/AE，可设 DISP `0x800`）≥ `AFLHOLD` 唤出；
- 已知限制：DISP 短按会先执行相机自己的显示切换（事后拦截）；浮窗打开期间 `MUTE_MASK=0xFFFFFFFF`
  会连快门半按一起屏蔽（`Fn2` 退出后恢复）。

---

## 3. B 路线（现行）

| 里程碑 | 状态 |
|---|---|
| VG 可调、像素上屏 | ✅ 已证（`F0AD14FF`） |
| `VGMIX`（back → front CPU 搬运）可见 | ✅ 操作者确认 |
| 状态括号（P2 对焦框） | ✅ 代码 + host 测试，待飞 |
| present 前跳板（`FHOOK`） | ✅ 代码 + unicorn 20/0，待飞 |
| 无闪烁 | ❌ 待飞判定 |
| 卡片 VG 图元化 | 待做（几何已在 `nav_float.c`） |
| FDL 文字 | 待做（见 OpenVG 总览 §6） |

`FHOOK` 的两组飞行配置：A（`FHOOK=0 FDLPROBE=1`，验证状态括号/FDL）、
B（`FHOOK=1 FHDRAW=180`，验证 present 前写 front）、C（`FHDRAW=0` 基线）。
详见 `FHOOK-FDLPROBE-飞行说明-2026-12-14.md`。

---

## 4. LUT 数据链（已稳定）

| 项 | 现状 |
|---|---|
| S5L | 17³ Direct-YCbCr，22,660 B（64 B 头 + 19,652 B 表）；GX9 取 9³ 子集，maxdiff=1 |
| 槽位 | 4 个：GL200 / Kodak 2383 / HASSELBLAD Blue / Polaroid 600 |
| 强度 | 0–100%（10% 一档，2026-12-14），实时重打包；`NOVAUI.LUT` 的 `LUTPCT=` 持久化（旧 `LUTSTR=` 仍读） |
| 选择 | `LUTSEL=` 写 `NOVAUI.LUT`，启动优先读它；`NOVAUI.CFG` 的 store 写入仍失败（O17） |
| 静态加固 | 失败关闭、按记录缓存、瞬时失败有界重试、包长上限、host 测试（`LUT-静态加固`） |
| apply | `0x8403E990` 钩子 + `LUTKEEP`；冷启动生效已真机确认 |

---

## 5. 当前飞行

B 路线的静态/真机条目仍见 `FHOOK-FDLPROBE-飞行说明-2026-12-14.md`（那份说明的镜像 `fd9b44a9…`
是 B 路线首轮；**现行 A 路线镜像是 `09e691bd…`，浮窗已真机可用**）：

- 配置 A：A2 对焦框 + FDL 三个全局；
- 配置 B：present 前写 front 是否无闪烁；
- 配置 C：`FHDRAW=0` 只计数基线。

**未写卡**；写卡需要用户点头。

---

## 6. 旧篇索引（保留为证据）

| 旧篇 | 现在的作用 |
|---|---|
| `LUT-浮窗-启动报告-2026-12-13.md` | 问题定义、显示架构、P0 矩阵 |
| `LUT-浮窗-设计-2026-12-13.md` | A 路线的逐函数设计 |
| `LUT-静态加固-2026-12-13.md` | 读包路径三项加固与 host 测试 |
| `S5L-17x17x17-2026-12-13.md` | S5L 17³ → GX9 9³ 的烘焙与切换细节 |
