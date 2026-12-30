# 安装、升级与用卡（现行）

> 状态：**现行**（2026-12-23 更新）。普通用户优先使用 [`gx9-win/`](../../gx9-win/README.md) 的 Windows 安装助手；
> 完整说明见 [`gx9-win/res/usage.txt`](../../gx9-win/res/usage.txt)。

## 1. 两层部署

| 层 | 做什么 | 什么时候需要 |
|---|---|---|
| 相机端（一次性） | 备份 EEPROM 三件套 → `gx9_setpolicy.py` 解锁 policy → 刷修改版引导固件 | 仅原厂未解锁机身 |
| SD 卡端（运行时） | 卡根放 `GX9LDR.BIN` + `NOVAUI.BIN`（可选 `NOVALUTS.BIN`、`LUTS/*.cube`）→ 拔电池约 30 秒冷启动 | 所有用户；后续升级只换卡文件 |

## 2. 当前文件

| 文件 | 来源 | 校验 |
|---|---|---|
| `GX9LDR.BIN` | [`../gx9-studio/dist/GX9LDR.BIN`](../../gx9-studio/dist/GX9LDR.BIN)（源码构建见 [`build.md`](build.md)） | 149,492 B / `ce195dbfcc83fecc52087f97daa2a879199d902271b8d97200f5ea8227991c3f` |
| `NOVAUI.BIN` | [`../gx9-studio/dist/NOVAUI.BIN`](../../gx9-studio/dist/NOVAUI.BIN) | 219,808 B / `c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7` |
| `NOVALUTS.BIN`（可选） | [`../gx9-studio/dist/NOVALUTS.BIN`](../../gx9-studio/dist/NOVALUTS.BIN) | 721,120 B / `bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8` |
| `GX9__V15.bin`（首次安装） | [`hoangphi01/novax9` v0.1.0](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0)（日版改名 `GX7M3V15.bin`） | 102,538,240 B / `e74d9bc9…` |
| `gx9_setpolicy.py`（首次安装） | 同上 | 15,743 B / `0b182759…` |
| `LUTS/*.cube`（可选） | 直接放卡根 `LUTS/`（任意文件名，纯 3D `.cube` 2–65 均可；大尺寸可在相机「系统 → LUT 管理」按 DISP 一键转 17/9 位；`.vlt`/`LUT_1D_SIZE` 不支持） | 原始 cube 大小 |

## 3. 卡根布局

```
<SD 卡根>/
├─ GX9LDR.BIN      # v15.4 主程序（149,492 B / ce195dbf…）
├─ NOVAUI.BIN      # v15.4 UI 资源/字库（219,808 B / c6ecfb51…）
├─ NOVALUTS.BIN    # 可选：56 款内置胶卷库；删除后自定义 LUT 可用 96 槽
├─ LUTS/           # 自定义 .cube（任意文件名，最多 96 个；大尺寸可在相机「系统 → LUT 管理」按 DISP 一键转 17/9 位）
└─ GX9CFG.BIN      # 相机首次运行自动生成；升级保留
```

- 升级时保留 `GX9CFG.BIN`、`GX9LMGR.BIN` 与 `LUTS/`；旧 navv 遗留文件先备份再清理。
- 换 `GX9LDR.BIN` / `NOVAUI.BIN` 后必须冷启动（拔电池约 30 秒）。
- 删除 `NOVALUTS.BIN` 后若相机仍在热待机，打开 NOVA 菜单或重扫会自动释放内置槽位；恢复 `NOVALUTS.BIN` 同理。

## 4. 安装助手（`gx9-win/`）

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File gx9-win\build.ps1
```

- 单一固件 NOVA GX9 v15.4 移植版；开始页可选是否同时写入内置胶卷库 NOVALUTS.BIN（56 款）：不勾选写 2 个运行文件（自定义 LUT 最多 96），勾选写 3 个文件（56 内置 + 最多 40 自定义，槽位 57–96）。
- 动态更新：本地目录自动识别最高有效版本（忽略旧 max/xwx/upstream 目录）；工具箱「自动更新」检查/下载本项目最新 Release；启动自动更新也会检查。
- 首次安装/升级/恢复原厂向导、引导固件一键下载/探测/手动选择、写前备份、写后读回校验、失败回滚。
- v15.4 固件日常操作：长按 MENU/SET ≥ 0.5 秒进 NOVA 菜单；长按 DISP ≥ 0.5 秒默认同时打开「胶卷预览 + 控制中心」；「系统 → 按键绑定」可把 长按 DISP / Fn1 / AF/AE LOCK 分别设为 关闭 / 控制中心 / 胶卷预览 / 同时打开；「系统 → LUT 管理」按 DISP 把 `LUTS/` 里的 `.cube` 原地一键转 17 位或 9 位（无需电脑转换）。
- 使用说明与「关于」（含两个 GitHub 地址与 @JQK 致谢）见 [`gx9-win/README.md`](../../gx9-win/README.md)。

macOS 版（与 Windows 1.6.1 对齐，单固件/可选内置胶卷库/动态更新/直接 `.cube`/恢复原厂/预览）见 [`../../gx9-mac/README.md`](../../gx9-mac/README.md) 与 [`../../gx9-mac/MACOS-使用说明.txt`](../../gx9-mac/MACOS-使用说明.txt)：

```bash
python gx9-mac/gx9_mac.py --selftest out/mac-selftest
python gx9-mac/gx9_mac.py --uitest   out/mac-uitest
PYTHON=/path/to/python3 bash gx9-mac/build-mac.sh   # 需在 macOS 上打包 .app
```

旧版 `gx9-tool/`、`lut-tool/` 与旧 `gx9-mac.zip`（v1.3.1）已归档到 [`archive/legacy-tools/`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/legacy-tools/README.md)，不再作为安装入口。

## 5. 按键区分

- **进服务菜单**：关机插卡，转盘 P；按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机（黑屏正常）→ 松手按 MENU/SET → 扳手（设置）页最后一页（4/4）→ ROM BACKUP。备份选 `DSC→SD`，写回选 `SDALL→DSC(FORCE)`。
- **刷固件**：只按住 回放键（▶）不放，再拨电源开关开机 → Ver 1.6 提示 → 确认。
- 两种按键不要混用；`SDALL→DSC(ID CHECK)` 只校验不写入。

## 6. 回滚/救砖

见 [`recovery.md`](recovery.md)。
