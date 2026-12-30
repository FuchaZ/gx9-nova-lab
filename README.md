# gx9-nova-lab

Panasonic Lumix DC-GX9 / DC-GX7MK3（`MC282`，官方固件 v1.5 / `0x0151`）的 NOVA GX9 卡载荷项目。

当前固件基于 [`xwx-maker/nova`](https://github.com/xwx-maker/nova) 的 `nova-gx9-v15.4` 移植，并在其之上加入本项目改动：

- **96 个自定义 LUT 槽位**（上游默认 24；`NOVALUTS.BIN` 存在时 56 内置 + 40 自定义，删除 `NOVALUTS.BIN` 后最多 96 个自定义 `.cube`，并修复热唤醒后内置槽位残留问题）。
- **v15.4 固件功能**：新增「系统 → 按键绑定」（长按 DISP / Fn1 / AF/AE LOCK 可分别设为 关闭、控制中心、胶卷预览、同时打开；默认长按 DISP 同时打开，Fn1 与 AF/AE LOCK 关闭）；「系统 → LUT 管理」按 `DISP` 可把 `LUTS/` 里的 `.cube` 原地一键转为 17 位或 9 位（无需电脑转换）；另有胶卷预览 + 控制中心双面板、三边手势、极简取景 HUD、构图线与质感/HDF 等。
- **Windows 安装助手 `gx9-win/`**：单一固件 NOVA GX9 v15.4；开始页只提供一个选项——是否同时写入内置胶卷库 `NOVALUTS.BIN`（56 款）。支持从本地目录或本项目 GitHub 最新 Release 动态识别/下载更新，不写死固件版本。
- **macOS 安装助手 `gx9-mac/`**：与 Windows 1.6.1 功能对齐（PyInstaller `.app`、Tkinter），含原生 `/Volumes` + `diskutil` SD 卡探测、单固件动态更新、可选内置胶卷库、直接 `.cube` LUT、恢复原厂与预览模式。
- 工作区已整理：转换路线之前的分析文档与整个历史归档（`docs/analysis/`、`archive/`）已迁到 [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive) 分支；`main` 只保留需要分发、构建的内容与工具（`gx9-studio/`、`gx9-win/`、`gx9-mac/`、`docs/`、`tools/`）。

> 仅限 DC-GX9 / 日版 DC-GX7MK3（`MC282`）官方固件 v1.5。首次安装需要修改 EEPROM policy 并刷写一次修改版引导固件，有变砖/保修失效风险；详见 [`docs/operations/install.md`](docs/operations/install.md) 与 [`gx9-win/res/usage.txt`](gx9-win/res/usage.txt)。

## 当前版本与文件

| 文件 | 大小 | SHA-256 | 说明 |
|---|---:|---|---|
| [`gx9-studio/dist/GX9LDR.BIN`](gx9-studio/dist/GX9LDR.BIN) | 149,492 B | `ce195dbfcc83fecc52087f97daa2a879199d902271b8d97200f5ea8227991c3f` | NOVA GX9 v15.4 移植 + 96 自定义 LUT + 内置包热移除修复 |
| [`gx9-studio/dist/NOVAUI.BIN`](gx9-studio/dist/NOVAUI.BIN) | 219,808 B | `c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7` | v15.4 UI 资源与字库（4-bit AA，519 字形） |
| [`gx9-studio/dist/NOVALUTS.BIN`](gx9-studio/dist/NOVALUTS.BIN) | 721,120 B | `bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8` | 可选内置胶卷库（56 款，和上游 v15.3/v15.4 相同） |
| [`gx9-studio/dist/NOVAX9-Studio-v15.4-SDCard.zip`](gx9-studio/dist/NOVAX9-Studio-v15.4-SDCard.zip) | 650,413 B | `e4822ca97c635845d32fe663363070a36677d6939d37c8ba80e1b9feddd5ad04` | 以上三个 BIN 的 SD 卡升级包 |

SD 卡根目录布局：

```
<SD 卡根>/
├─ GX9LDR.BIN      # 主程序（固定链接 0x04758000）
├─ NOVAUI.BIN      # UI 资源/字库
├─ NOVALUTS.BIN    # 可选：内置 56 款胶卷库；删除后释放槽位给自定义 LUT（最多 96 个）
├─ LUTS/           # 自定义 .cube / .CUB（最多 96 个；大尺寸可在相机「系统 → LUT 管理」按 DISP 一键转 17/9 位）
└─ GX9CFG.BIN      # 运行时自动生成，升级时保留
```

换卡根文件后需**拔电池约 30 秒冷启动**；拔卡或开机时按住 `DISP` 1 秒可临时回到原厂。

## Windows 安装助手（`gx9-win/`）

源码与构建：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File gx9-win\build.ps1
# → gx9-win\out\NOVA GX9 固件刷入助手.exe
```

- 单一固件 NOVA GX9 v15.4 移植版；开始页只有一个安装选项：「同时写入内置胶卷库 NOVALUTS.BIN（56 款内置 LUT）」（默认不勾选）。
  - 不勾选：只写 `GX9LDR.BIN` + `NOVAUI.BIN`，旧 `NOVALUTS.BIN` 自动清理；自定义 LUT 最多 96 个。
  - 勾选：写 `GX9LDR.BIN` + `NOVAUI.BIN` + `NOVALUTS.BIN`（已内置在 exe 中）；56 款内置 + 最多 40 个自定义 LUT（槽位 57–96）。
- **动态更新**：
  - 本地目录：把新版本 `GX9LDR.BIN` / `NOVAUI.BIN`（可选同时放 `NOVALUTS.BIN`）放到程序旁或上级目录的文件夹，程序自动识别最高有效版本；支持可选 `SHA256SUMS.txt` 与 `version.txt`（`version=` / `tag=` / `lut_limit=`）。旧命名带 `max` / `xwx` / `upstream` 的上游路线目录会被忽略。
  - 在线更新：工具箱「自动更新」检查/下载本项目 GitHub 最新 Release；启动时自动更新也会检查。
  - 不再需要为每次固件更新重新发布助手（除非工具本身有特殊更新）。
- 支持首次安装（EEPROM 备份/解锁、引导固件下载/探测/刷写）、升级写入、恢复原厂、LUT 直接写入（`.cube`）、写前备份与写后读回校验。
- 首次安装/恢复原厂页按相机机型自动写入正确引导固件文件名（DC-GX9 → `GX9__V15.bin`；日版 DC-GX7MK3 → `GX7M3V15.bin`）；写入后再切换机型，助手自动重命名卡根引导固件并自动备份。
- 「关于」页包含本项目与上游 GitHub 地址，并特别感谢 **@JQK** 的工具源码贡献。

详细使用说明：[`gx9-win/res/usage.txt`](gx9-win/res/usage.txt) · 工具开发说明：[`gx9-win/README.md`](gx9-win/README.md)。

## macOS 安装助手（`gx9-mac/`）

macOS 版已升级到 **1.6.1**，与 Windows 版功能对齐；在 macOS 上打包：

```bash
PYTHON=/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 TARGET_ARCH=universal2 bash gx9-mac/build-mac.sh
# → gx9-mac/dist/NOVA-GX9-Assistant-macOS-universal2.zip（x86_64 + arm64 通用）
```

- 与 Windows 版相同的单一固件、是否写入内置胶卷库选项、本地目录自动识别与在线 Release 更新、直接 `.cube` LUT（未启用内置库 96 / 启用后 56 内置 + 40 自定义）、引导固件下载、恢复原厂、更新日志与「关于」（含两个 GitHub 地址与 @JQK 致谢）。
- 首次安装/恢复原厂页选择日版 DC-GX7MK3 后自动以 `GX7M3V15.bin` 写入；写入后再切换机型也会自动改名并备份。
- 原生 macOS SD 卡探测（`/Volumes` + `diskutil info -plist` 只读查询）；无 Apple 公证，首次打开见 [`gx9-mac/MACOS-使用说明.txt`](gx9-mac/MACOS-使用说明.txt)。
- 离线验证（任意平台）：`python gx9-mac/gx9_mac.py --selftest out/mac-selftest`、`python gx9-mac/gx9_mac.py --uitest out/mac-uitest`（当前已通过）；`.app` 与 zip 由 macOS 或 [`.github/workflows/build-mac.yml`](.github/workflows/build-mac.yml) 构建。
- 详细说明：[`gx9-mac/README.md`](gx9-mac/README.md)。

## 固件构建与测试（`gx9-studio/`）

```bash
cd gx9-studio
sh build.sh        # 编译 GX9LDR.BIN 并运行 verify_gxld.py（GXLD 头 / 内存边界 / 零 FPU / 跳板）
```

需要 `arm-none-eabi-gcc` 工具链与 Python 3（Linux / macOS / WSL / Git Bash / MSYS2 均可）。当前镜像布局：`__image=0x04758000..0x0477c7f4`，`__bss=0x0477c7f8..0x047db660`，距 `0x047e0000` 余 18,848 B，0 FPU。

常用验证：

```bash
# 在 gx9-studio/ 下（clang 可用）
clang -O2 -DGX9_EXPERIMENT -fsanitize=address -Isdk -Isrc tools/test_host.c -o out/test_host && out/test_host out/NOVALUTS.BIN
clang -O2 -DGX9_HOST_TEST -DGX9_EXPERIMENT -fsanitize=address -Isdk -Isrc tools/sim_ui.c -o out/sim && out/sim out/NOVAUI.BIN out/NOVALUTS.BIN
python tools/rc_config.py && clang -O2 -fsanitize=address -DGX9_EXPERIMENT -Isdk -Isrc out/config.c -o out/testcfg && out/testcfg
python tools/route_rc2.py && clang -O2 -fsanitize=address,undefined -Isdk -Isrc out/route.c -o out/route && out/route
python tools/check_keys154.py && clang -O2 -Isdk -Isrc out/keytest.c -o out/keytest && out/keytest

# 在 gx9-win/ 下（Windows）
MSYS_NO_PATHCONV=1 "./out/NOVA GX9 固件刷入助手.exe" /selftest
MSYS_NO_PATHCONV=1 "./out/NOVA GX9 固件刷入助手.exe" /uitest
```

## 仓库结构

| 路径 | 内容 |
|---|---|
| `gx9-studio/` | **现行固件源码**（v15.4 移植 + 96 槽容量 + 内置包状态修复）、`build.sh`、测试工具与当前 `dist/` |
| `gx9-win/` | **现行 Windows 安装助手**（C# WinForms，单固件 + 可选内置胶卷库，本地/在线动态更新） |
| `gx9-mac/` | **现行 macOS 安装助手**（Python/Tkinter + PyInstaller 打包，功能与 `gx9-win` 1.6.1 对齐） |
| `docs/` | 现行文档索引、状态、路线图、操作手册与专题分析（入口 [`docs/README.md`](docs/README.md)） |
| `tools/` | 离线开发工具与 `tools/usb/` service-mode 工具（慎用） |
| `developer/`、`site/`、`app/`、`webcam/`、`installer/` | 上游/周边开发资源 |
| `out/` | 本地实验产物、备份与日志（大文件不入库） |

> 转换路线之前的大量分析文档与整个历史归档（`docs/analysis/`、`archive/`：旧工具 `gx9-tool`/`lut-tool`/旧 `gx9-mac.zip`、旧 SD 卡升级包 v12.0–v15.3、旧 navv 源码、历史分析/进度/协作记录）已迁到
> [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive) 分支（入口 [`docs-archive/README.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/README.md)），不在 `main` 上。

## 文档入口

- 文档总索引：[`docs/README.md`](docs/README.md)
- 当前状态：[`docs/status.md`](docs/status.md)
- 未解问题：[`docs/open-issues.md`](docs/open-issues.md)
- 路线与下一步：[`docs/roadmap.md`](docs/roadmap.md)
- 安装/升级/恢复：[`docs/operations/install.md`](docs/operations/install.md) · [`recovery.md`](docs/operations/recovery.md)
- 构建说明：[`docs/operations/build.md`](docs/operations/build.md)（含 macOS 打包与离线验证）
- 变更日志：[`CHANGELOG.md`](CHANGELOG.md)

## 许可、来源与致谢

- 固件基于 [`xwx-maker/nova`](https://github.com/xwx-maker/nova) 的 `nova-gx9-v15.4`（AGPL-3.0）；引导层来自 [`hoangphi01/novax9`](https://github.com/hoangphi01/novax9)（GPLv3）。
- 本项目：[`https://github.com/FuchaZ/gx9-nova-lab`](https://github.com/FuchaZ/gx9-nova-lab)。
- 特别感谢 **@JQK** 对安装工具源码的贡献。
- 本项目为非官方社区项目，与 Panasonic Corporation 无隶属或背书关系；首次安装/刷机风险由使用者自行承担。
