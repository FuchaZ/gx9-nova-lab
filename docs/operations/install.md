# 安装、升级与用卡（现行）

> 状态：**现行**。本文是现行 nova-gx9 基座上部署流程的技术速查；
> **面向普通用户的官方安装工具**见 [`gx9-win/`](../../gx9-win/README.md)（「NOVA GX9 固件刷入助手」v1.4.0，Windows 原生向导，支持 DC-GX9 / 日版 DC-GX7MK3）；
> 带完整操作说明与 AI Agent 提示词的面向用户版见根目录 [`README.md`](../../README.md)
> 的 [部署方式总览](../../README.md#deploy-overview)、[升级/更新](../../README.md#upgrade)、
> [首次安装](../../README.md#first-install) 与 [AI 提示词](../../README.md#ai-deploy)。

## 1. 两层部署

| 层 | 做什么 | 什么时候需要 |
|---|---|---|
| 相机端（一次性） | 备份本机 EEPROM 三件套 → `gx9_setpolicy.py` 解锁 policy（1 字节）→ 刷修改版引导固件（DC-GX9 用 `GX9__V15.bin`；日版 DC-GX7MK3 用 `GX7M3V15.bin`） | 仅原厂未解锁机身（从未装过 novax9 / NOVA GX9） |
| SD 卡端（运行时） | 卡根放 `GX9LDR.BIN` + `NOVAUI.BIN`（可选 `LUTS/*.cube`）→ 拔电池约 30 秒冷启动 | 所有用户；后续升级只换卡文件 |

- 已解锁机身：不需要再刷机。
- 原厂机身：先完成相机端 6 步（见 README `#first-install`），写运行卡与升级相同。

## 2. 获取文件

| 文件 | 来源 | 校验 |
|---|---|---|
| `GX9LDR.BIN` | 按 [`build.md`](build.md) 从 `feat/v15.2-port` 分支构建 `gx9-studio/out/GX9LDR.BIN`（新 v15.2 Release 尚未发布；旧 `v15.0.1` Release 仍是 v15.0 移植版） | 118,372 B / `26f1ac35…` |
| `NOVAUI.BIN` | 本分支 `gx9-studio/out/NOVAUI.BIN` 或 `out/novaui-opt/NOVAUI_M.BIN` 改名（单一大字库 M，629 汉字） | 135,022 B / `ea9d8d8e…` |
| `GX9__V15.bin`（仅首次安装；DC-GX9 用此名，日版 DC-GX7MK3 原样改名 `GX7M3V15.bin`） | 从 [`hoangphi01/novax9` v0.1.0 release](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0) 下载（本仓库不重新分发 GPLv3 引导层） | 102,538,240 B / `e74d9bc9…` |
| `gx9_setpolicy.py`（仅首次安装） | 同上 | 15,743 B / `0b182759…` |
| `LUTS/*.cube`（可选） | 直接把 3D `.cube` 放进卡根 `LUTS/`（任意文件名，≤64 个，推荐 `LUT_3D_SIZE 9`；`.vlt`/`LUT_1D_SIZE` 不支持；旧 `N.S5L` 兼容）；不需要 `NOVALUTS.BIN` | 原始 cube 大小 |

说明：引导层文件不放进本仓库 Release，是因为 `hoangphi01/novax9` 虽为 GPLv3，但完整源码目前未公开；
本仓库不重新托管这些二进制。详见根 README 与 `NOTICE`。

## 3. 卡根布局

```
<SD 卡根>/
├─ GX9LDR.BIN      # 主程序（v15.2 移植版 118,372 B / 26f1ac35…）
├─ NOVAUI.BIN      # UI 字库与资源（单一大字库 135,022 B / ea9d8d8e…）
├─ LUTS/           # 可选：*.cube（任意文件名，总数 ≤ 64；旧 N.S5L 兼容）
└─ GX9CFG.BIN      # 相机首次运行自动生成，不要手工创建
```

- 卡载荷只改 RAM；拔卡或开机按住 `DISP` 1 秒即回原厂启动。
- 升级时保留 `GX9CFG.BIN` 与 `LUTS/`；清理旧 navv 遗留文件（`NOVAHOLD.CFG`、`NOVAHOLD.LOG`、
  `NOVALANG.BIN`、`NOVAUI.CFG`、`NOVAUI.LUT`、`GX9BOOT.RUN`、`NOVADBG.TXT`，先备份）。
- 换 `GX9LDR.BIN` / `NOVAUI.BIN` 后必须冷启动（拔电池约 30 秒）；GX9 电源开关是软关机。

## 4. 验收

取景约 1 秒后：**长按 `MENU/SET` ≥ 0.5 秒**进 NOVA GX9 菜单；**长按 `AF/AE` ≥ 0.6 秒**唤出 LUT 浮窗（浮窗内 `DISP` 进 LUT 微调页，`DEL` 回浮窗）；
主页 `DISP` / `Fn1` 进胶卷架（浏览不应用，`SET` 才应用）；「显示 → 极简取景 HUD」打开 HUD（直方图需在原厂菜单开启）。失败时按根 README FAQ 排查，不要盲目重刷。

## 5. 写卡与回滚

- 手动：先备份卡上将被覆盖的文件 → 复制到卡根（不能套文件夹）→ 安全弹出 → 插回相机 → 冷启动。
- **当前推荐安装工具：`gx9-win/`「NOVA GX9 固件刷入助手」v1.4.0**（C# WinForms，Windows 10/11）与 **`gx9-mac/`「NOVA GX9 固件刷入助手」v1.3.1**（纯 Python 标准库 + Tkinter，macOS 12+；尚未同步 1.4.0 改动）：
  - 首次安装 / 已解锁升级 / 恢复原厂（卸载 NOVA）向导；Windows 版内置 `GX9LDR.BIN` v15.2 移植版（118,372 B / `26f1ac35…`，支持 DC-GX9 / 日版 DC-GX7MK3）、`NOVAUI.BIN`（135,022 B / `ea9d8d8e…`）、解锁脚本；
  - 引导固件：Windows 版可从 `hoangphi01/novax9` v0.1.0 一键下载并校验 `GX9__V15.bin`（约 98 MB），也可自动探测程序旁（`素材\引导固件-修改版` 等，递归深度 3）或手动选择；按机型写入 `GX9__V15.bin` / 日版 `GX7M3V15.bin`；
  - 自定义 LUT：Windows 版直接把 `.cube` 写入卡根 `LUTS\`（任意文件名，最多 64，写入 `TITLE` 作机内名称）；macOS 版仍为 S5L 烘焙；
  - 只读选卡护栏（FAT32/exFAT 可移动盘，不写探测文件）、卷身份绑定、写前自动备份、写后读回核对、失败自动回滚；工具箱可恢复到任意一次写卡前；
  - 自动更新：从 GitHub Release 下载并校验 `GX9LDR.BIN` / `NOVAUI.BIN`（只接受比当前载荷标签更新的 Release；不替换 exe，不下载引导固件）；
  - 构建：Windows 用 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File gx9-win\build.ps1` → `gx9-win\out\NOVA GX9 固件刷入助手.exe`（1.4.0 尚未发布 Release）；macOS 用 `PYTHON=<带 Tk 的 Python 3.12> bash gx9-mac/build-mac.sh` → `gx9-mac/dist/NOVA GX9 固件刷入助手.app`（GitHub Actions `build-mac.yml` 分别构建 arm64 / x64 zip）；
  - macOS 版使用 `/Volumes` + `diskutil info -plist` 只读探测 FAT32/exFAT 可移动卡，卷身份用 `VolumeUUID`/`DiskUUID` + 格式 + 容量绑定；未做 Apple 公证，首次打开需右键 → 打开或 `xattr -dr com.apple.quarantine`；LUT 用文件/文件夹选择（无拖拽）；
  - Windows 版 1.4.0 仍需在真实 SD 卡/真机验证 v15.2 载荷与恢复原厂向导；首次真机使用请先备份卡并用备用卡走一遍。
- 手动流程与 AI 提示词继续作为备用 / 高级方案保留；旧版 `gx9-tool/`（Python/tkinter 实验性工具）已被 `gx9-win/` / `gx9-mac/` 取代，仅保留参考。
- 回滚/救回见 [`recovery.md`](recovery.md)。

## 6. 按键区分（service mode vs 刷机）

- **进入 service mode**：关机、插卡、模式转盘 `P`；按住 **右方向键（WB）+ 回放键（▶）+
  AF/AE LOCK** 不放，再拨电源开关开机（service mode 为黑屏、USB `04DA:2370`）；开机后松开按键。
- **打开服务菜单**：按 `MENU/SET`（第一屏是信息页，不是菜单）；翻到扳手（设置）页最后一页（4/4），
  选 `ROM BACKUP`：备份选 **`DSC→SD`**，写回选 **`SDALL→DSC(FORCE)`**
  （不要选只校验、不写入的 `SDALL→DSC(ID CHECK)`；其他项不要点）。
- **进入刷机 / 固件更新**：关机、满电插卡；**只按住回放键（▶）不放**，再拨电源开关开机 → 屏幕提示
  Ver. 1.6 更新 → 确认。**不要**用 service mode 的按键组合来触发刷机。
- 旧记录中的 `AF/AE LOCK + MENU/SET + 左方向键` 是 service mode 的循环切页（诊断）组合，不是打开服务菜单的必需步骤。
