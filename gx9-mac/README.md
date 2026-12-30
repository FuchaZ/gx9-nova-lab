# NOVA GX9 固件刷入助手 · macOS 版（`gx9-mac/`）

版本：**1.6.1**（与 `gx9-win/` 1.6.1 功能对齐）
适用：macOS 12 及以上（PyInstaller `--target-arch universal2` 通用包，Intel `x64` 与 Apple Silicon `arm64` 共用）
产物：`NOVA GX9 固件刷入助手.app`（PyInstaller 打包，内置 Python 3.12 + Tcl/Tk 8.6，无外部运行时依赖）

> 之前归档的 v1.3.1 已重新取回并按当前 Windows 1.6.1 功能重做：单固件 **NOVA GX9 v15.4** 移植版（96 槽）、
> 可选写入内置胶卷库 `NOVALUTS.BIN`（56 款）、本地目录/在线 Release 动态更新、直接 `.cube`（不再烘焙 S5L）、
> 恢复原厂、预览模式、单页使用说明、更新日志与关于页。

---

## 0. 功能（与 `gx9-win` 1.6.1 对齐）

- **单一固件 + 可选内置胶卷库**（开始页不再分路线）：
  - 始终写入 `GX9LDR.BIN`（149,492 B / `ce195dbf…`，v15.4 移植版）+ `NOVAUI.BIN`（219,808 B / `c6ecfb51…`）。
  - 开始页只有一个勾选项：「同时写入内置胶卷库 NOVALUTS.BIN（56 款内置 LUT）」（默认不勾选）：
    不勾选写 2 个文件并清理旧 `NOVALUTS.BIN`（自定义 LUT 最多 96，槽位 1–96）；勾选写 3 个文件（56 内置 + 最多 40 自定义，槽位 57–96）。
  - `NOVALUTS.BIN`（721,120 B / `bd14acf9…`）已内置于 `.app` 的 `res/`，与运行文件一起校验。
- **动态载荷解析**（`gx9mac/payload.py`，对齐 `PayloadResolver.cs`）：
  - 在 `.app` 所在文件夹（向下 2 层）、上级目录（向下 1 层）、当前目录（向下 1 层）与额外搜索根查找含 `GX9LDR.BIN` + `NOVAUI.BIN` 的文件夹；同目录有 `NOVALUTS.BIN` 时一并采用，否则回退内置；
  - 结构校验（GXLD / NVUI / NLUT 头与大小），可选 `SHA256SUMS.txt` 完整哈希校验，可选 `version.txt` / `manifest.txt`（`version=` / `tag=` / `lut_limit=`）；
  - 版本号从 manifest / tag / 目录名 / 二进制文本解析（忽略机身固件 v1.5）；选最高有效版本，同样版本按「非内置 > 哈希已校验 > 名称提示 > 修改时间」排序；
  - 名称带 `max`/`xwx`/`upstream` 的旧上游路线目录被忽略，避免未移植版本覆盖本项目固件。
- **在线更新**（`gx9mac/update.py`）：查询本项目 `FuchaZ/gx9-nova-lab` 最新 Release，动态读取 tag 与资产 SHA-256（asset digest 或 `SHA256SUMS.txt`），下载校验后缓存到 `更新/payload/` + `更新/active.txt`；Release 若附带 `NOVALUTS.BIN` 也会校验更新；不替换 App，不下载引导固件。启动时自动更新（可选）也会检查。
- **按机型自动写入/改名引导固件**：首次安装页与恢复原厂页选择机型后，DC-GX9 写 `GX9__V15.bin`，日版 DC-GX7MK3 写 `GX7M3V15.bin`；写入后再切换机型，`cardops.rename_boot_file` 通过 `CardTx` 自动改名（保留内容、读回校验、自动备份）。
- **引导固件**（`gx9mac/bootdownload.py`）：从 `hoangphi01/novax9` v0.1.0 下载 `GX9__V15.bin`（102,538,240 B）到 `.app` 旁「素材/引导固件-修改版/」，大小 + SHA-256 校验，支持断点重试；也支持手动选择与自动查找。
- **macOS 原生 SD 卡探测**（`gx9mac/volumes.py`）：`/Volumes` + `diskutil info -plist` 只读查询可移动 FAT32/exFAT 卡；拒绝内置盘、系统盘、只读挂载和其他文件系统；写前检查不向卡写探测文件。
- **写卡安全事务**（`gx9mac/safety.py`）：写入/删除前自动备份到「文稿/NOVA-GX9 备份/自动备份」，逐项读回 SHA-256 校验，失败自动回滚；路径白名单支持任意合法 `.cube`/`.CUB`（≤55 字节、非隐藏）与旧 `.S5L`（1–64）备份恢复。
- **向导流程**：
  - 开始（安装选项/安装方式/风险告知/预览）→ 选卡 → 检查文件 →（已解锁升级：备份旧文件；首次安装：备份 EEPROM → 解锁安全策略 → 刷写引导固件）→ 写入运行卡 → 自定义 LUT → 相机验收 → 完成；恢复原厂单独流程。
  - 首次安装/恢复原厂页含相机屏幕样图（`res/demo-rom-backup-*.png`）与完整按键步骤、`读取错误，请检查此卡` 排查提示。
- **自定义 LUT 直接写 `.cube`**（`gx9mac/lut.py`）：
  - 只接受纯 3D `.cube`（`LUT_3D_SIZE` 2..65、数据行数 = N³、拒绝 `LUT_1D_SIZE`/`.vlt`）；
  - 统一槽位写入（不写入内置库槽位 1–96 / 写入内置库槽位 57–96），副本最前面写入 `TITLE "机内名称"`（UTF-8 ≤25 字节，重名 `-2/-3`），移除原 TITLE/BOM，其余字节原样保留；
  - 旧的 `.S5L` 文件仍可读取/统计；已移除 LUT 烘焙脚本与批量转换窗口。
- **使用说明 / 更新日志 / 关于**：
  - 顶栏「使用说明」打开独立窗口，单页 `res/usage.txt`（不再有路线标签）；
  - 工具箱「更新日志」标签（左侧版本列表，右侧说明）+ 独立窗口，内容来自 `res/changelog.txt`；
  - 「关于」页含本项目与上游 GitHub 地址，并特别感谢 **@JQK** 的工具源码贡献。
- **预览模式**：开始页按钮或 `--preview` 启动，解锁全部步骤并填充演示状态，不读写 SD 卡、不联网、不刷写。

## 1.6.1 更新

- 与 `gx9-win` 1.6.1 一起按 v15.4 实际功能修正教程与描述：验收页、`res/usage.txt` 与 `MACOS-使用说明.txt` 改为「长按 DISP ≥ 0.5 秒默认同时打开胶卷预览 + 控制中心」「系统 → 按键绑定」「系统 → 显示 → 极简取景 HUD」；自定义 LUT 页不再推荐 9³，改为说明相机「系统 → LUT 管理」按 DISP 一键转 17/9 位；完成页与摘要文案同步（“胶卷预览/控制中心正常”）。
- `res/usage.txt`、`res/changelog.txt` 与 Windows 同步；版本 1.6.0 → 1.6.1。

## 与 Windows 版的差异

- 没有原生拖拽（Tkinter 限制）：LUT 用「添加 .cube 文件… / 从文件夹导入…」选择。
- 没有 App 自替换更新：自动更新只更新运行卡载荷，不替换 `.app`；引导固件仍需点击下载。
- 未做 Apple 开发者公证：首次打开需右键 → 打开，或执行 `xattr -dr com.apple.quarantine`；
  若被 App Translocation 放到临时只读路径，应用顶部会提示处理方式。
- 写入时第一次访问「文稿」会触发 macOS 文件夹权限弹窗，请点「允许」。

## 目录结构

```
gx9-mac/
  gx9_mac.py                 入口（GUI / --preview / --selftest / --uitest / --hash / --policy / --payloadinfo / --updatecheck / --updatedl / --bootdl）
  gx9mac/
    consts.py                版本、哈希锚点、文件名、免责声明
    route.py                 单固件规格（必选 LDR/UI + 可选 NOVALUTS）+ 哈希识别
    payload.py               载荷结构/版本规则、本地目录/缓存解析、Payload 门面
    assets.py                内置资源、更新目录/设置、引导固件与 LUT 文件夹定位
    update.py                GitHub Release 检查/下载/校验（单一固件）
    bootdownload.py          修改版引导固件一键下载
    lut.py                   .cube 读取/校验、TITLE 写入、机内名称规划
    releasenotes.py          更新日志解析
    fsutil.py                路径/哈希/复制校验/资源定位/Translocation 检测
    volumes.py               macOS /Volumes + diskutil 卷探测（含 FakeVolumeBackend）
    safety.py                VolumeIdentity / CardGuard / CardTx（备份/回滚/恢复）
    policy.py                EEPROM 解锁（PolicyTool.cs 移植）
    cardops.py               卡上文件扫描/电脑备份/数量统计/运行文件写入
    state.py                 向导状态（含 include_luts / 预览）
    theme.py / base.py       Tkinter 主题、圆角控件、页面基类、文本对话框
    pages.py                 向导页面（开始/选卡/检查/备份/写入/EEPROM/策略/固件/LUT/验收/完成/恢复原厂）
    dialogs.py               工具箱（EEPROM 解锁/文件校验/原始脚本/备份恢复/自动更新/更新日志/关于）
    helpdialogs.py           单页使用说明窗口 + 更新日志窗口
    ui.py                    主窗口（固件标题、步骤侧栏、底部导航、启动自动更新）
    selftest.py              离线自测（不碰真实 SD 卡/网络）
    uitest.py                界面冒烟测试（假 SD 卡全流程 + 工具箱/说明/日志 + 首次安装/恢复/预览截图）
  res/                       内置资源（v15.4 BIN、NOVALUTS.BIN、gx9_setpolicy.py、usage.txt、changelog、相机屏幕样图 PNG）
  app-256.png                图标源图
  build-mac.sh               macOS 构建脚本（PyInstaller + 图标 + ad-hoc 签名 + 自测 + zip）
  MACOS-使用说明.txt          随 zip 分发的 macOS 用户说明
```

## 构建（在 macOS 上）

需要带 Tkinter 的 Python 3.9+；推荐 python.org 官方 Python 3.12（自带 Tcl/Tk 8.6）：

```bash
# 安装官方 Python 3.12（已装可跳过）
curl -fsSL -o /tmp/python.pkg https://www.python.org/ftp/python/3.12.8/python-3.12.8-macos11.pkg
sudo installer -pkg /tmp/python.pkg -target /

PY="/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
"$PY" -m pip install --upgrade pyinstaller certifi
PYTHON="$PY" bash gx9-mac/build-mac.sh
```

输出：

- `gx9-mac/dist/NOVA GX9 固件刷入助手.app`
- `gx9-mac/dist/NOVA-GX9-Assistant-macOS-universal2.zip`（含通用 App 与 `MACOS-使用说明.txt`）

GitHub Actions 工作流 [`.github/workflows/build-mac.yml`](../.github/workflows/build-mac.yml) 在 `macos-15-intel` runner 上以
`TARGET_ARCH=universal2` 构建通用 App（x86_64 + arm64），对产物运行 `--selftest`、`--uitest` 并上传 artifact。
> 注：2026-12-23 构建时 GitHub macOS arm64 runner 持续排队超时，因此改为在 x64 runner 上生成 universal2 通用包。

## 离线验证

在任意平台（包括 Windows/Linux）都可以运行核心自测与假卡 UI 冒烟测试：

```bash
python gx9-mac/gx9_mac.py --selftest gx9-mac/test-out
python gx9-mac/gx9_mac.py --uitest   gx9-mac/test-ui   # 需要图形界面 + Pillow 截图
```

命令行诊断：

```bash
python gx9-mac/gx9_mac.py --payloadinfo        # 当前单固件 + 可选 NOVALUTS
python gx9-mac/gx9_mac.py --updatecheck        # 检查本项目最新 Release
python gx9-mac/gx9_mac.py --updatedl           # 下载并校验到更新缓存
python gx9-mac/gx9_mac.py --hash 文件
python gx9-mac/gx9_mac.py --policy GX9F.TXT
python gx9-mac/gx9_mac.py --bootdl             # 下载引导固件（约 98 MB）
```

- 核心自测覆盖：v15.4 内置载荷与 NOVALUTS 哈希、单固件规格、.cube 解析/TITLE/命名/截断、载荷结构校验与版本解析、
  本地新版本目录（含可选 NOVALUTS）发现、旧 Max 目录忽略、缓存 active 校验、假 SD 卡备份/事务/回滚/恢复、只读 guard、白名单、
  更新解析（必选 LDR+UI）、macOS 卷探测解析（假 diskutil）、更新日志解析。
- 状态：**离线自测 ALL CHECKS PASSED、UI 冒烟测试 OK（Windows Python 3.13 + Tk 8.6 + Pillow 验证）**。
  尚未在真实 Mac 与真实 SD 卡/相机上实测；首次使用请先备份卡并用备用卡验证。
  `gx9-mac` 构建脚本与 CI 工作流已更新，需在 macOS 或 GitHub Actions 上生成 `.app` 与 zip。
