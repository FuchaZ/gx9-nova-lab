# 当前状态

> 状态：**现行**（2026-12-23 更新）。当前分支 `main`（已合并 v15.4 移植并推送）；固件基于上游 `nova-gx9-v15.4`，
> 叠加本项目 96 个自定义 LUT 容量与内置包热移除修复；Windows 安装助手 `gx9-win/` 与 macOS 安装助手 `gx9-mac/` 均为 v1.6.1（单一固件 + 可选内置胶卷库 NOVALUTS.BIN，动态更新；1.6.1 按 v15.4 实际功能修正教程与描述）。
> 未解问题见 [`open-issues.md`](open-issues.md)，下一步见 [`roadmap.md`](roadmap.md)，变更经过见 [`../CHANGELOG.md`](../CHANGELOG.md)。

## 0. 当前版本

| 项 | 值 |
|---|---|
| 上游基座 | `xwx-maker/nova` 的 `nova-gx9-v15.4`（tag `nova-gx9-v15.4`，commit `98b67d0`） |
| 固件源码 | `gx9-studio/`（`feat/v15.4-port`），`sh build.sh` 可重建 |
| `GX9LDR.BIN` | **149,492 B** / `ce195dbfcc83fecc52087f97daa2a879199d902271b8d97200f5ea8227991c3f` |
| `NOVAUI.BIN` | **219,808 B** / `c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7`（v15.4，519 字形） |
| `NOVALUTS.BIN` | **721,120 B** / `bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8`（可选，56 款内置） |
| SD 卡升级包 | `gx9-studio/dist/NOVAX9-Studio-v15.4-SDCard.zip`（650,413 B / `e4822ca9…`） |
| 内存布局 | `__image=0x04758000..0x0477c7f4`，`__bss=0x0477c7f8..0x047db660`；距 `0x047df000` 14,752 B、距 `0x047e0000` 18,848 B；0 FPU/NEON，11 跳板通过 |
| 引导层 | `hoangphi01/novax9` v0.1.0：`GX9__V15.bin` / 日版 `GX7M3V15.bin`（102,538,240 B / `e74d9bc9…`） |

### 本项目相对上游 v15.4 的固件差异

1. **96 槽自定义 LUT 容量**：上游 `MAX_SD_CUBES=24` / `GX9_DIR_CAP=24` / 单个 `u32` 启用掩码；
   本项目 `MAX_SD_CUBES=96` / `GX9_DIR_CAP=96` / 3×`u32` 掩码，LUT 管理列表 96 项。
   - 有 `NOVALUTS.BIN`：56 内置 + 40 自定义 = 96；
   - 无 `NOVALUTS.BIN`：最多 96 个自定义 `.cube`，自定义从槽位 0 开始。
2. **内置包状态修复**：`gx9_scan_custom_cubes()` 每次重扫都重新读取 `NOVALUTS.BIN`/`GX9LUTS.BIN` 元数据；
   删除 `NOVALUTS.BIN` 后热唤醒/软开机/打开菜单/重扫会清理内置槽位、重映射自定义槽位、收藏与配方，并重新加载当前 LUT。
3. 构建/测试适配：`build.sh` 支持 Python/工具链回退并默认开启 `GX9_EXPERIMENT`；`test_host` 支持 Windows 二进制模式与 `out/` 路径。

## 1. 固件与加载

- 相机：Panasonic Lumix DC-GX9 / 日版 DC-GX7MK3（`MC282`），官方固件 v1.5（`0x0151`）。
- 加载链：`hoangphi01/novax9` 持久化引导固件（Ver 1.6 包头 `0x0160`）→ `0x047e0000` loader →
  `A:\GX9LDR.BIN` → `0x04758000`（12 B GXLD 头，入口 `+0x0C | 1`，无自搬运）。
- EEPROM：`gx9_setpolicy.py` 修改 1 字节（`0x0000 → 0x0001`）后，服务菜单
  `ROM BACKUP → SDALL→DSC(FORCE)` 写回；三件套 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT` 必须同时在卡根。
- 卡载荷只改 RAM：拔卡或开机按住 `DISP` 1 秒回到原厂；`GX9BOOT.RUN` 连续 3 次启动失败自动熔断。

### 当前卡上状态（2026-12-23 模拟写入后）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | `ce195dbf…` / 149,492 B（v15.4 + 96 槽 + 包状态修复） |
| `NOVAUI.BIN` | `c6ecfb51…` / 219,808 B（v15.4） |
| `NOVALUTS.BIN` | 当前无（未写入内置胶卷库，自定义 LUT 可用 96 槽） |
| `LUTS/` | 33 个 `.cube` |
| `GX9CFG.BIN` / `GX9LMGR.BIN` | 保留（5,408 B / 736 B） |
| 写入前备份 | `out/card-backup-20261223-before-v154-tool-sim/` |

待做：在真机上冷启动验证 v15.4 菜单、LUT 转换/应用与 33 个 LUT 显示。

## 2. 安装工具（`gx9-win/` 与 `gx9-mac/` v1.6.1）

- 产物：`gx9-win/out/NOVA GX9 固件刷入助手.exe`（1,597,440 B / `d9e7bb7f01bb1f30f02023f460e381b9b8a86d0b71c7ea5d17456ca2f6bafc2d`；源码工程 `gx9-win/`）。
- 单一固件 NOVA GX9 v15.4 移植版：
  - 必选 `GX9LDR.BIN` / `NOVAUI.BIN`；可选内置胶卷库 `NOVALUTS.BIN`（56 款，已内置于两平台助手）。
  - 开始页只有一个安装选项：「同时写入内置胶卷库 NOVALUTS.BIN（56 款内置 LUT）」。
    - 不勾选（默认）：写 2 个运行文件、清理旧 `NOVALUTS.BIN`；自定义 LUT 最多 96（槽位 1–96）。
    - 勾选：写 3 个文件；56 内置 + 最多 40 个自定义 LUT（自定义槽位 57–96）。
- 动态更新：
  - 本地目录自动识别（exe 目录向下 2 层、上级目录 1 层、当前目录 1 层；结构校验 + 可选 `SHA256SUMS.txt` / `version.txt`；可选 NOVALUTS.BIN 同目录识别）；名称带 `max`/`xwx`/`upstream` 的旧上游路线目录被忽略；
  - 在线查询本项目（`FuchaZ/gx9-nova-lab`）最新 GitHub Release，动态读取 tag 与 SHA-256 校验后缓存；不替换 exe，不下载引导固件。
- 引导固件仍固定识别修改版哈希 `e74d9bc9…`；首次安装/恢复原厂页按机型自动写入并支持写入后切换机型自动改名（`RenameBootFile` / `rename_boot_file`，保留内容、读回校验、自动备份）。
- 使用说明：`gx9-win/res/usage.txt` / `gx9-mac/res/usage.txt`（单页）；「关于」页含两个 GitHub 地址并特别感谢 **@JQK** 的工具源码贡献。
- 1.6.1 文案修正与指引优化（2026-12-31）：验收页与使用说明改为 v15.4 实际行为——长按 MENU/SET ≥ 0.5 秒进菜单；长按 DISP ≥ 0.5 秒默认同时打开「胶卷预览 + 控制中心」；「系统 → 按键绑定」可把 长按 DISP / Fn1 / AF/AE LOCK 分别设为 关闭 / 控制中心 / 胶卷预览 / 同时打开；「系统 → 显示 → 极简取景 HUD」。自定义 LUT 页/完成页改为说明机内「系统 → LUT 管理」DISP 一键转 17/9 位（不再写「推荐 9³ / 不需要转换」）。Windows 加 `F1` 使用说明、说明窗口「打开图文部署教程」按钮、开始页「分享包自检」行；首次安装 1/3 示意图改为只显示 ROM BACKUP 位置单图（原两张图的第二张高亮 SDALL→DSC(FORCE) 写回，只保留在写回页，避免备份时误导）。预览入口改为隐藏：移除开始页「预览全部界面」卡片，改为左上角 `NOVA GX9` logo 连续点 5 下进入（`/preview` 仍可用）。布局修正：验收页按键卡片按文字测高换行且三张统一高度、写入页隐藏备份行不再留白、完成页/说明页版本行不重复。视觉优化：顶栏版本胶囊、侧边栏当前步骤高亮与「x / n」步数、H2 色条、选项卡悬停/选中强调、卡片轻投影。自定义 LUT 页新增「写入时转换」：原样写入 / 工具转 17 位 / 工具转 9 位（`Core/CubeResample.cs` 逐位移植固件 `gx9_cube_resample_file`，与 C 基准 30 项用例逐字节一致；`/selftest` 含 20³→17/9 golden 哈希与 45/64 点上限断言）。
- 验证：Windows `build.ps1`、`/selftest`（ALL CHECKS PASSED）、`/uitest`（exit 0）；macOS `--selftest`（ALL CHECKS PASSED）、`--uitest`（UI TEST OK）。

### macOS 安装助手 `gx9-mac/` v1.6.1

- 由原归档 v1.3.1 重做并取回顶层：Python/Tkinter，PyInstaller 打包 `.app`；单固件 v15.4（含内置 NOVALUTS.BIN），支持是否写入内置胶卷库选项、载荷解析/更新/`.cube`/恢复原厂/预览/更新日志/关于与 `gx9-win` 1.6.1 对齐。
- 关键模块：`route.py`（单固件规格）、`payload.py`（必选 LDR/UI + 可选 LUTS；忽略旧 max/xwx/upstream 目录）、`update.py`（本项目最新 Release）、`lut.py`（直接 `.cube`）、`pages.py` / `dialogs.py` / `helpdialogs.py` / `ui.py`。
- 验证：`--selftest` ALL CHECKS PASSED；`--uitest` UI TEST OK（Windows Python 3.13 + Tk 8.6 离线验证，含写入/不写入内置库与预览截图）；GitHub Actions（`macos-15-intel` + `TARGET_ARCH=universal2`）构建产物：1.6.0 的 `NOVA-GX9-Assistant-macOS-universal2.zip` 19,880,492 B / `097ac63b364671884e55677541bcf98c519f4084d30f21602f0cfc6b242896ce`；1.6.1 的 `.app`/zip 待 CI 重新构建；真实 Mac/真卡实测待做。

## 3. 已验证与待验证

- 已通过：`build.sh` + `verify_gxld.py`；`test_host`、`test_catalog`、`sim_ui`、`test_rc`、`test_model`、`test_color`、`test_edge`、`test_card`、`test_thumb`；配置兼容、波轮路由、快捷键绑定、槽位迁移单元测试；`NOVAUI.BIN` 519 字形 0 缺字。
- 真机：上一版 v15.3 卡载荷已在相机验证；v15.4 卡已写入待相机冷启动复测。
- 待补：Windows/macOS 助手真机端到端走查（写卡/恢复原厂/首次安装）；macOS universal2 `.app`（1.6.0）已可分发，但真实 Mac 上的 `/Volumes`+`diskutil` 卷探测与真卡写入仍需实测，1.6.1 待 CI 重建。

## 4. 工作区整理（2026-12-23）

- 旧版工具已归档到 `archive/legacy-tools/`（2026-12-31 起位于 [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive) 分支，不在 `main`）：`gx9-tool/`、`lut-tool/` 与旧 `gx9-mac.zip`（v1.3.1 打包）；`gx9-mac/` 已重做为 v1.6.1 并取回顶层。
- 旧版 SD 卡升级包 v12.0 / v14.1 / v15.0 / v15.2 / v15.3 已归档到 `archive/gx9-studio-dist/`（同位于 `docs-archive` 分支）。
- `usb/` 已整合到 `tools/usb/`。
- 2026-12-31：转换路线前的专题分析 `docs/analysis/` 与整个 `archive/` 迁入 orphan 分支 [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive)，`main` 只保留分发/工具与现行文档。
- 当前入口：根 [`../README.md`](../README.md)、[`README.md`](README.md)、[`../gx9-win/README.md`](../gx9-win/README.md)、[`../gx9-mac/README.md`](../gx9-mac/README.md)、[`docs-archive` 的 archive README](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/README.md)。
