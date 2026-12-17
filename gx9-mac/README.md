# NOVA GX9 固件刷入助手 · macOS 版（`gx9-mac/`）

版本：1.3.1（与 `gx9-win/` 1.3.1 功能对齐；内置 NOVA GX9 v15.0 载荷并支持日版 DC-GX7MK3）
适用：macOS 12 及以上（Apple Silicon `arm64` / Intel `x64` 分别构建）
产物：`NOVA GX9 固件刷入助手.app`（PyInstaller 打包，内置 Python 3.12 + Tcl/Tk 8.6，无外部依赖）

面向小白 / 普通用户的 macOS 安装向导：与 Windows 版同样的分步流水线、写卡安全事务、自动更新和 LUT 转换。

---

## 功能（与 `gx9-win` 1.3.1 对齐）

- **分步向导**：开始 → 选择 SD 卡 → 检查文件 →（已解锁升级：备份旧文件 / 首次安装：备份 EEPROM → 解锁安全策略 → 刷写引导固件）→ 写入运行卡 → 自定义 LUT → 相机验收 → 完成。
- **macOS 原生 SD 卡探测**（`gx9mac/volumes.py`）：
  - 列出 `/Volumes` 下可移动 FAT32 / exFAT 卡（调用 `diskutil info -plist` 只读查询）；
  - 只读写入前检查（`CardGuard`）不向卡写任何探测文件；拒绝内置盘、系统盘、只读挂载和其它文件系统；
  - 卷身份绑定（`VolumeUUID`/`DiskUUID` + 文件系统 + 容量 + 可移动标记）。
- **写卡安全事务**（`gx9mac/safety.py`）：写入/删除前自动备份到 `文稿/NOVA-GX9 备份/自动备份/<时间戳>-用途/`，逐文件读回 SHA-256 校验，失败自动回滚；路径白名单；工具箱「备份 / 恢复」可恢复到某次写卡前（只能恢复到同一张卷身份的卡，恢复前再自动备份）。
- **内置载荷与自动更新**（`gx9mac/assets.py` / `update.py`）：内置 v15.0 `GX9LDR.BIN`（120,736 B / `97a8f208…`）、`NOVAUI.BIN`（261,146 B / `1d4d341d…`）、EEPROM 解锁脚本、`bake_s5l_gx9.py`；支持从 GitHub Release 下载并校验最新载荷（Release `digest` 或 `SHA256SUMS.txt`，校验不过不启用）；启动时自动检查可在工具箱开关。更新目录格式与 Windows 版一致（App 放在分享包文件夹时共用其中的 `更新/`）。
- **EEPROM 解锁与引导固件**：`policy.py` / `gx9mac/pages.py` 完整移植 GX9F.TXT 结构校验、policy word 定位、只改 4 个 ASCII 字符生成解锁版、三件套事务写入/删除、引导固件复制/清理与 2 分钟计时。
- **日版 DC-GX7MK3 支持**：内置 `GX9LDR.BIN` 加载器按精确白名单接受 `DC-GX9` 与 `DC-GX7MK3`；首次安装页可选择相机机型，DC-GX9 写入 `GX9__V15.bin`、日版写入 `GX7M3V15.bin`（内容相同、自动改名）；自动定位与写卡白名单同时支持两个文件名。
- **醒目的 LUT 转换入口**：顶栏新增独立「LUT 转换」按钮，一键打开本地批量转换工具。
- **自动更新防降级**：只接受比当前载荷标签更新的 Release，避免旧标签载荷覆盖新版内置载荷。
- **LUT 转换**（`gx9mac/lut.py` / `pages.py` / `dialogs.py`）：`.cube` → 17³ S5L（22,660 B）；机内名称 23 UTF-8 字节截断、重名 `-2/-3`、清除/指定 16 种照片格调；向导内写卡 + 工具箱独立批量转换（`S5L_日期_时间/N.S5L` + `S5L.TXT` + `MAP.TXT`）。
- **自动发现分享包**：把 `.app` 放在「gx9nova所需文件分享」文件夹里时，自动定位 `首次安装-引导层/GX9__V15.bin` 或 `GX7M3V15.bin`（SHA-256 校验，区分官方原厂 v1.5），并自动把分享包 `.cube` 文件夹加入 LUT 列表；也可手动选择。

## 与 Windows 版的差异

- 没有原生拖拽（Tkinter 限制）：LUT 用「添加 .cube 文件… / 从文件夹导入…」选择。
- 没有 exe/应用自替换更新：自动更新只更新运行卡载荷（`GX9LDR.BIN` / `NOVAUI.BIN`），不替换 App，也不下载 102 MB 引导固件。
- 未做 Apple 开发者公证（社区项目）：首次打开需右键 → 打开，或执行 `xattr -dr com.apple.quarantine`；若被 macOS 放进 App Translocation 临时路径，应用会提示处理方式，且仍可手动选择引导固件与 LUT。
- 写入时第一次访问「文稿」会触发 macOS 的文件夹权限弹窗，请点「允许」。

## 目录结构

```
gx9-mac/
  gx9_mac.py                 入口（GUI / --selftest / --uitest / --hash / --bake / --policy / --updatecheck / --updatedl）
  gx9mac/
    consts.py                版本、哈希锚点、免责声明
    fsutil.py                路径/哈希/复制校验/资源定位/Translocation 检测
    volumes.py               macOS /Volumes + diskutil 卷探测（含测试用 FakeVolumeBackend）
    safety.py                VolumeIdentity / CardGuard / CardTx（备份/回滚/恢复）
    assets.py                内置资源、Payload、引导固件与 LUT 文件夹自动定位
    policy.py                EEPROM 解锁（PolicyTool.cs 移植）
    lut.py                   LUT 烘焙与命名/格调（LutBaker.cs + LutNaming.cs 移植）
    update.py                GitHub Release 自动更新
    cardops.py               卡上文件扫描/电脑备份/清单
    state.py                 向导状态
    theme.py / base.py       Tkinter 主题、圆角控件、页面基类、文本对话框
    pages.py                 11 个向导页面
    dialogs.py               工具箱（7 页）与 LUT 批量转换窗口
    ui.py                    主窗口（标题栏/步骤侧栏/底部导航/启动自动更新）
    selftest.py              离线自测（不碰真实 SD 卡/网络）
    uitest.py                UI 冒烟测试（假 SD 卡全流程 + 截图）
  res/                       内置资源（GX9LDR.BIN、NOVAUI.BIN、两个脚本、usage.txt）
  app-256.png                图标源图
  build-mac.sh               macOS 构建脚本（PyInstaller + 图标 + ad-hoc 签名 + 自测 + zip）
  MACOS-使用说明.txt          随 zip 分发的用户说明
```

## 构建（在 macOS 上）

需要带 Tkinter 的 Python 3.9+；推荐 python.org 官方 Python 3.12（自带 Tcl/Tk 8.6）：

```bash
# 安装官方 Python 3.12（已装可跳过）
curl -fsSL -o /tmp/python.pkg https://www.python.org/ftp/python/3.12.8/python-3.12.8-macos11.pkg
sudo installer -pkg /tmp/python.pkg -target /

PY="/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
"$PY" -m pip install --upgrade pyinstaller
PYTHON="$PY" bash gx9-mac/build-mac.sh
```

输出：

- `gx9-mac/dist/NOVA GX9 固件刷入助手.app`
- `gx9-mac/dist/NOVA-GX9-Assistant-macOS-<arm64|x64>.zip`（含 App 与 `MACOS-使用说明.txt`）

GitHub Actions 工作流 [`.github/workflows/build-mac.yml`](../.github/workflows/build-mac.yml) 会在 `macos-15`（arm64）与
`macos-15-intel`（x64）两个 runner 上分别构建、对产物运行 `--selftest`、`--uitest` GUI 冒烟测试并上传 artifact。

## 离线验证

在任意平台（包括 Windows/Linux）都可以运行核心自测与假卡 UI 冒烟测试：

```bash
python gx9-mac/gx9_mac.py --selftest gx9-mac/test-out
python gx9-mac/gx9_mac.py --uitest   gx9-mac/test-ui   # 需要图形界面 + Pillow 截图
```

- 核心自测覆盖：内置载荷哈希、EEPROM 合成 dump 校验/定位/解锁（只改 1 字节）、LUT 烘焙 17³ 22,660 B、
  假 SD 卡备份/事务提交/回滚/恢复、只读 guard 不写探测文件、卷身份不匹配拒绝恢复、白名单、LUT 命名/格调/截断、更新解析。
- 与 Windows C# 版交叉验证：同一 5³ 测试 `.cube` 与分享包真实 `.cube` 烘焙出的 S5L **逐字节一致**（SHA-256 相同）。
- 当前状态：**未在真实 SD 卡上写卡、未连接真实相机**；macOS 原生卷探测通过 GitHub Actions macOS runner 构建与
  `--selftest` 验证（`diskutil` 探测逻辑需在真 Mac 上插入 SD 卡实测）。首次使用请先备份卡并用备用卡验证。
