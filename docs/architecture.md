# 架构：固件、加载链与卡载荷

> 状态：**现行**（2026-12-18 更新：基座 NOVA GX9 v15.0 + 纯自定义 LUT + 浮窗/HUD 字体修复 + 水印中文回退；
> 加载器机型白名单同时接受 `DC-GX9` 与日版 `DC-GX7MK3`）。
> 本文只描述结构；当前值见 [`status.md`](status.md)，地址的字节级证据见
> [`analysis/addresses.md`](analysis/addresses.md)。旧 navv 路线已归档，见 §8。

## 1. 三层结构（现行：nova-gx9 基座）

```
相机固件（flash，一次性刷入）
  官方 GX9 1.5 明文 → 修改版持久化引导固件（DC-GX9 用 GX9__V15.bin；日版 DC-GX7MK3 用同内容改名的 GX7M3V15.bin）
  包头 0x0160 / Ver 1.6（e74d9bc9…；源自 hoangphi01/novax9）
  EEPROM policy 0x0001（gx9_setpolicy.py 解锁 1 字节）
        │
加载链（loader @ 0x047e0000，352 B）
  读 A:\GX9LDR.BIN → RAM 0x04758000
  校验 12 B GXLD 头 { "GXLD", file_size, entry_offset }
  跳 0x04758000 + entry_offset（0x0475800c | 1，Thumb）
  无自搬运、无 boot.S；每次冷启动直载
        │
卡载荷（RAM only；固定链接 0x04758000；feat/v15.2-port）
  gx9-studio：gx9_ldr.c / gx9_ui.c / gx9_hud.c / gx9_float.c / gx9_diffuse.h / gx9_color.h / gx9_edge.h / gx9_cube.c …
  资源：NOVAUI.BIN（M 版单一大字库 135,022 B）/ LUTS/*.cube（最多 64；旧 .S5L 兼容）/ GX9CFG.BIN
```

载荷**只改 RAM，不改固件**；拔卡或开机按住 `DISP` 1 秒 = 100% 原厂 GX9；卡上 `GX9BOOT.RUN`
3 次启动崩溃自动熔断（见 [`operations/recovery.md`](operations/recovery.md)）。

## 2. 加载链（现行）

| 阶段 | 位置 | 行为 |
|---|---|---|
| 官方底包 | `firmware/GX9__V15.bin` | 官方 1.5（`c08354c9…`）；本地自备，不进库 |
| EEPROM policy | `GX9F.TXT`（`ROM BACKUP` 导出） | `gx9_setpolicy.py` 把 `0xc00d` policy word 由 `0x0000` 改 `0x0001`；三件套 `GX9F/GX9A/GX9U.TXT` 齐全才能 `SDALL→DSC(FORCE)` 写回 |
| 引导固件 | DC-GX9 用 `GX9__V15.bin`，日版 DC-GX7MK3 用 `GX7M3V15.bin`（同内容、仅文件名不同；`0x0160` / `e74d9bc9…`） | 按住回放键 ▶ 开机触发更新；菜单版本仍显示 1.5；与 novax9 v0.1.0 同名资产同 hash |
| loader | `0x047e0000`（352 B） | 读 `A:\GX9LDR.BIN` → `0x04758000`；校验 GXLD 头；跳 `0x0475800c \| 1` |
| 卡载荷 | `GX9LDR.BIN`（固定链接 `0x04758000`） | `novax9_entry.S` → `gx9_ldr.c` 主循环；无自搬运 |
| 资源 | 卡根 `NOVAUI.BIN` / `LUTS/` | UI 字库与资源（单一大字库 M，135,022 B）/ 自定义 LUT `*.cube`（任意文件名，≤64，TITLE ≤25 字节；旧 `N.S5L` 兼容读取） |
| 持久化 | `GX9CFG.BIN` | 运行时写卡（自动保存界面/水印/LUT 选择与强度） |

关键约束：

- `__image_end - __image_start ≤ 0x38000`（224 KiB）；`__bss_end ≤ 0x047df000`（不碰 loader 与
  postboot1）。当前 v15.2 移植构建 `26f1ac35…`（118,372 B）：`__image=0x04758000..0x04774e64`，
  `__bss=0x04774e68..0x047c86f0`，距 `0x047df000` 余 **92,432 B**（距 `0x047e0000` 余 96,528 B）。
- 显示钩子里不做卡 I/O；0 VFP/NEON（`-mfloat-abi=soft`）。
- 冷启动：换 `GX9LDR.BIN` / `NOVAUI.BIN` 后必须拔电池约 30 s（电源开关不断 DRAM 供电）；
  进 NOVA 菜单长按 `MENU/SET` ≥ 0.5 s，浮窗长按 `AF/AE` ≥ 0.6 s。

## 3. 载荷模块（`feat/v15.2-port` 的 `gx9-studio/src/`）

| 层 | 文件 | 职责 |
|---|---|---|
| 入口 / 链接 | `novax9_entry.S`、`novax9_ldr.ld`、`gx9_tramp.S`、`gx9_ldr.c`、`gx9_model.h`、`gx9_live.h`、`gx9_level.h` | 12 B GXLD 头、入口、钩子 trampoline、主循环与键扫描、FN1 预览 / 拨轮 / 测光（v15.0 `gx9_live.h`）、水平仪 RAM 补丁（v15.0 `gx9_level.h`） |
| UI / HUD | `gx9_ui.c`、`gx9_hud.c`、`gx9_ovl.c`、`gx9_font.h` | 全屏菜单（含 720×52 预览条，由 DISP 进入；上游 Fn1 首页预览入口未移植）、3:2 HUD（v14.1 极简布局 / 测光 / 闪光灯图标 / 直方图诊断）、OSD 叠加、字体（`NOVAUI.BIN`） |
| 调色 / LUT | `gx9_cube.c`、`gx9_s5l.c/.h`、`gx9_grade.c`、`gx9_isp.c`、`gx9_post.c`、`gx9_grain.c`、`gx9_shelf.c` | `.cube`/S5L 解析与子集、LUT 应用、色调/白平衡、水印/颗粒（水印中文回退） |
| LUT 浮窗（增量） | `gx9_float.c/.h` + `gx9_ldr.c` 接入 | 8 行 × 34 px 玻璃卡片、长按 AF/AE、选择即生效、±10% 强度、Fn2/DEL/Q.MENU 退出、SET 收起 |
| 构建 / 测试 | `build.sh`、`tools/verify_gxld.py`、`tools/test_host.c`、`tools/test_float.c`、`tools/test_level.c`、`tools/sim_ui.c`、`tools/check_v14.py` | 构建、GXLD/内存/零 FPU 校验、host 测试、水平仪站点测试、v14 站点 / 缺字检查与模拟器 |

构建与验证见 [`operations/build.md`](operations/build.md)；接入点与证据见
[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)。

## 4. 仓库目录职责

| 目录/文件 | 职责 | 是否入库 |
|---|---|---|
| `README.md` | 用户门面：安装、AI 提示词、使用、FAQ | ✅ |
| `docs/` | 现行文档（入口 [`docs/README.md`](README.md)） | ✅ |
| `gx9-win/` | **项目官方安装工具**：C# WinForms「NOVA GX9 固件刷入助手」v1.4.0（源码、资源、构建脚本；面向普通用户的 Windows 推荐入口；内置 v15.2 载荷、直接 `.cube`、一键下载引导固件、恢复原厂向导） | ✅ |
| `gx9-mac/` | **项目官方安装工具（macOS）**：同一助手 macOS 版 v1.3.1（尚未同步 1.4.0 改动；Tkinter 向导、安全事务与恢复、集成 LUT） | ✅ |
| `gx9-tool/` | 旧版实验性 Python 工具（GUI+CLI；已被 `gx9-win/` 取代，仅保留参考） | ✅ |
| `tools/` | 离线工具：造包/验包/解包/烘焙/重打包/NOVAUI 字库/文档检查 | ✅ |
| `usb/` | service mode 工具（会连相机，慎用） | ✅ |
| `archive/` | 历史归档：旧文档、旧分析、旧源码（`archive/legacy/`） | ✅ |
| `out/` | 卡包、真机日志、实验产物索引（大二进制不入库） | 部分 |
| `firmware/` · `.nova-src/` · `repo/` | 本地官方固件 / 上游只读参考 | ❌ |
| `../gx9-nova-gx9/` | 本地代码 worktree（`feat/custom-lut-only`） | 独立分支 |

## 5. 运行数据流（现行）

```
SD 卡根
  GX9LDR.BIN      主程序（12 B GXLD 头 + 固定链接 0x04758000；v15.2 移植版 118,372 B / 26f1ac35…）
  NOVAUI.BIN      UI 资源/字体（单一大字库 M，135,022 B / ea9d8d8e…）
  LUTS/            *.cube（任意文件名，≤64，TITLE ≤25 字节 UTF-8；旧 1..64.S5L 兼容）
  GX9CFG.BIN      运行时持久配置（自动保存）
        │
loader 0x047e0000 → 0x04758000（GXLD 校验）→ entry
        ├─ gx9_hud_before()：custom HUD / stock 卡片矩形叠加；v14.1 Q.MENU 识别与 Fn 抽屉避让
        ├─ gx9_key_after() + gx9_ldr_step()：长按 AF/AE 唤起浮窗、方向键/拨盘、SET/退出；DISP 全屏预览（Fn1 首页预览未移植）
        ├─ LUT：gx9_apply_lut_slot / 强度 ±10% / 持久化
        └─ 全屏 UI：长按 MENU/SET ≥ 0.5 s 打开
```

## 6. 安全边界

- **可读**：`0x80000000..0x84800000`、`0x90000000..0x94000000`；
- **绝对不读**：`0x40000000`、`0x70000000..0x80000000`（会冻结相机）；
- **绝不写**：`0x0F000000+`（NAND/字体区）、`0x8405056C`、`0x841BAFC0`、`0x8407CF9A`、
  `0x83F79020`、EEPROM 校准区；
- **现行回滚**：拔卡 / 开机按住 `DISP` 1 秒 = 原厂；彻底回滚 = 原厂 EEPROM 母版写回 + 官方 v1.5，
  见 [`operations/recovery.md`](operations/recovery.md)。

## 7. 历史附录：旧 navv 路线（已归档）

2026-12-15 前使用自研 navv 载荷（`0x0154` 固件 + `0x8407D030` 卡钩子 + `0x00A13000` 载荷，
A/B 浮窗路线）。已因 O18/O19 迁移到 nova-gx9；旧源码和文档移动到
[`../archive/legacy/`](../archive/legacy/README.md) 与
[`../archive/docs/analysis/navv-legacy/`](../archive/docs/analysis/navv-legacy/)。

## 8. 延伸阅读

- 地址与字节：[`analysis/addresses.md`](analysis/addresses.md)
- 现行基座与底包：[`analysis/nova-gx9.md`](analysis/nova-gx9.md)
- LUT 浮窗：[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)
- Luminol / 接口：[`analysis/luminol.md`](analysis/luminol.md) · [`analysis/fdl.md`](analysis/fdl.md) · [`analysis/openvg-addresses.md`](analysis/openvg-addresses.md)
- 构建/安装/恢复：[`operations/build.md`](operations/build.md) · [`operations/install.md`](operations/install.md) · [`operations/recovery.md`](operations/recovery.md)
- 变更时间线：[`../CHANGELOG.md`](../CHANGELOG.md)
