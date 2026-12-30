# 架构：固件、加载链与卡载荷

> 状态：**现行**（2026-12-23 更新：NOVA GX9 v15.4 移植 + 96 自定义 LUT + 内置包热移除修复）。
> 当前数值见 [`status.md`](status.md)，地址证据见 [`analysis/addresses.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/addresses.md)。

## 1. 三层结构

```
相机固件（flash，一次性刷入）
  官方 GX9 1.5 → 修改版持久化引导固件（DC-GX9 用 GX9__V15.bin；日版 DC-GX7MK3 用 GX7M3V15.bin）
  包头 0x0160 / Ver 1.6（e74d9bc9…；hoangphi01/novax9）
  EEPROM policy 0x0001（gx9_setpolicy.py 解锁 1 字节）
        │
加载链（loader @ 0x047e0000）
  读 A:\GX9LDR.BIN → RAM 0x04758000
  校验 12 B GXLD 头 { "GXLD", file_size, entry_offset }
  跳 0x04758000 + 0x0C | 1（Thumb）
        │
卡载荷（RAM only；固定链接 0x04758000；feat/v15.4-port）
  gx9-studio/src：gx9_ldr.c / gx9_ui.c / gx9_hud.c / gx9_ctrl.h / gx9_diffuse.h / gx9_cube.c / gx9_post.c / gx9_grade.c / gx9_isp.c …
  资源：NOVAUI.BIN（v15.4，219,808 B）/ 可选 NOVALUTS.BIN（56 款）/ LUTS/*.cube（最多 96）/ GX9CFG.BIN
```

载荷只改 RAM：拔卡或开机按住 `DISP` 1 秒 = 原厂；`GX9BOOT.RUN` 3 次启动崩溃自动熔断。

## 2. 加载链

| 阶段 | 位置 | 行为 |
|---|---|---|
| 官方底包 | `firmware/GX9__V15.bin`（本地自备，不入库） | 官方 1.5（`c08354c9…`） |
| EEPROM policy | `GX9F.TXT` 等三件套 | `gx9_setpolicy.py` 把 `0xc00d` policy word 从 `0x0000` 改 `0x0001`；三件套必须同时在卡根，`SDALL→DSC(FORCE)` 写回 |
| 引导固件 | `GX9__V15.bin` / 日版 `GX7M3V15.bin` | 按住回放键 ▶ 开机触发；修改版 102,538,240 B / `e74d9bc9…` |
| loader | `0x047e0000` | 读 `A:\GX9LDR.BIN` → `0x04758000`，校验 GXLD 头，跳 `+0x0C` |
| 卡载荷 | `GX9LDR.BIN` | 固定链接 `0x04758000`；`novax9_entry.S` → `gx9_ldr.c` 主循环 |
| 资源 | `NOVAUI.BIN` / `LUTS/` / `NOVALUTS.BIN` | UI 资源与字库；自定义 `.cube`（任意文件名，Lite 最多 96）；可选内置胶卷库 |
| 持久化 | `GX9CFG.BIN` / `GX9LMGR.BIN` | 运行时配置与 LUT 管理器启用/改名状态 |

关键约束：image ≤ 224 KiB（`0x38000`）；`__bss_end < 0x047df000`；0 VFP/NEON；显示钩子里不做卡 I/O。

## 3. 载荷模块（`gx9-studio/src/`）

| 层 | 文件 | 职责 |
|---|---|---|
| 入口/链接 | `novax9_entry.S`、`novax9_ldr.ld`、`gx9_tramp.S`、`gx9_ldr.c`、`gx9_model.h`、`gx9_live.h`、`gx9_level.h` | GXLD 头、入口、trampoline、主循环、机型白名单 |
| UI/HUD | `gx9_ui.c/.h`、`gx9_hud.c`、`gx9_ctrl.h`、`gx9_ui.h` | v15.4 菜单/控制中心/按键绑定/胶卷架、极简 HUD、手势/触摸 |
| LUT/调色 | `gx9_cube.c/.h`、`gx9_catalog.h`、`gx9_index.h`、`gx9_grade.c/.h`、`gx9_isp.c/.h`、`gx9_post.c/.h`、`gx9_diffuse.h`、`gx9_grain.c/.h` | `.cube` 解析/机内重采样（33→17/9）、目录枚举（96）、LUT 管理、质感/HDF/颗粒/水印 |
| 辅助 | `gx9_font.h`、`gx9_edge.h`、`gx9_hist.h`、`gx9_vfmt.h`、`gx9_lcd.h`、`gx9_thumb.h`、`gx9_recent.h` | 字体、水平仪、直方图、视频格式、屏显校色、缩略图/最近照片 |
| 构建/测试 | `build.sh`、`tools/verify_gxld.py`、`tools/test_host.c`、`tools/test_card.c`、`tools/sim_ui.c`、`tools/test_*.c` | 构建、GXLD/内存/零 FPU 校验、host 测试、模拟器 |

## 4. 仓库目录职责

| 目录/文件 | 职责 |
|---|---|
| `README.md` | 项目总览、当前版本、工具/构建入口 |
| `docs/` | 现行文档（入口 [`README.md`](README.md)） |
| `gx9-studio/` | 现行固件源码、构建脚本、测试工具、`dist/` 当前产物 |
| `gx9-win/` | 现行 Windows 安装助手（单固件 + 可选内置胶卷库、本地/在线动态更新） |
| `gx9-mac/` | 现行 macOS 安装助手（Python/Tkinter，单固件 + 可选内置胶卷库、本地/在线动态更新，功能与 `gx9-win` 对齐） |
| `tools/` | 离线开发工具；`tools/usb/` 为 service-mode 工具（慎用） |
| `developer/`、`site/`、`app/`、`webcam/`、`installer/` | 上游/周边开发资源 |
| `out/` | 本地实验产物、备份与日志（大文件不入库） |

> 历史归档（`archive/`：`legacy-tools/` 旧 `gx9-tool`/`lut-tool`/旧 `gx9-mac.zip`、`gx9-studio-dist/` 旧 SD 包、`legacy/` 旧 navv 源码）与转换路线之前的专题分析（`docs/analysis/`）在 [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive) 分支，不在 `main`。

## 5. 数据流（卡根）

```
GX9LDR.BIN（主程序）+ NOVAUI.BIN（资源）
  ├─ gx9_load_pack_meta()：NOVALUTS.BIN / GX9LUTS.BIN 内置包元数据
  ├─ gx9_scan_custom_cubes()：LUTS/*.cube（目录上限 96）；包状态变化时重映射槽位/收藏/配方
  ├─ gx9_key_after()/gx9_ldr_step()：长按快捷键、控制中心、菜单与 LUT 管理/机内转换
  └─ 全屏 UI / HUD / LUT 渲染
```

## 6. 安全边界

- 可读：`0x80000000..0x84800000`、`0x90000000..0x94000000`；绝对不读 `0x40000000`、`0x70000000..0x80000000`。
- 绝不写：`0x0F000000+`（NAND/字体区）、EEPROM 校准区与恢复文档列出的禁止地址。
- 回滚：拔卡 / 开机按住 `DISP` 1 秒；彻底回滚 = 原厂 EEPROM 母版写回 + 官方 v1.5，见 [`operations/recovery.md`](operations/recovery.md)。

## 7. 延伸阅读

- 状态：[`status.md`](status.md) · 问题：[`open-issues.md`](open-issues.md) · 路线：[`roadmap.md`](roadmap.md)
- 安装/构建/恢复：[`operations/install.md`](operations/install.md) · [`operations/build.md`](operations/build.md) · [`operations/recovery.md`](operations/recovery.md)
- 变更：[`../CHANGELOG.md`](../CHANGELOG.md) · 归档：[`../archive/README.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/README.md)
