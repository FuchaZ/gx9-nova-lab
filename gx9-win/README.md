# NOVA GX9 固件刷入助手 · 源码工程（迁移与构建说明）

> **项目官方安装工具**：面向小白 / 普通用户的 Windows 安装向导（`gx9-win/`），取代旧版 `gx9-tool/`。

版本：1.3.1（支持 DC-GX9 / 日版 DC-GX7MK3；集成写卡安全事务、自动更新与独立 LUT 转换工具功能）
适用：Windows 10 / 11（x64）
产物：单文件 `NOVA GX9 固件刷入助手.exe`（原生 .NET Framework WinForms，无 Python/Node 运行时依赖）

这个文件夹是完整的可修改工程：新电脑解压后即可编译，不需要联网安装 SDK。

---

## 0. 1.3.1 新增（支持日版 DC-GX7MK3 + 界面文案优化）

- **日版机型支持**：
  - 内置 `GX9LDR.BIN` 加载器机型校验改为精确白名单：只接受 `DC-GX9` 与 `DC-GX7MK3`（同为 `MC282`），拒绝其他 GX 机型；新载荷 **120,736 B / `97a8f208…`**。
  - 首次安装刷写引导固件页新增「相机机型」选择：DC-GX9 写入卡根 `GX9__V15.bin`，日版 DC-GX7MK3 写入 `GX7M3V15.bin`（无下划线，内容与哈希相同、由工具自动改名）；`素材` 目录中的文件可以是 `GX9__V15.bin` 或 `GX7M3V15.bin`。
  - 写卡白名单、自动定位与卡根其他固件检查均支持这两个引导固件文件名。
- **更醒目的 LUT 转换入口**：顶栏新增独立「LUT 转换」按钮，任意页面一键打开本地批量转换工具（仍可从工具箱进入）。
- **引导文案与交互优化**：选卡显示「写入前检查（只读）」不再误称写入测试；首次安装第 3 步未找到引导固件时不能继续；首次安装子步骤改为 `首次安装 1/3` 等避免与全局 STEP 冲突；LUT 起始槽位不再在有文件后被禁用；备份/恢复/完成页状态与空备份提示更清晰。
- **自动更新防降级**：只接受比当前载荷标签更新的 Release，避免旧标签载荷覆盖新版内置载荷。
- **自测**：新增机型文件名/白名单检查；`/selftest` 与 `/uitest` 全通过。

---


## 0. 1.2.0 新增（集成独立 LUT 转换工具功能）

独立 `lut-tool` 里的功能已并入本工程，不再需要单独打开 `LUT转换工具.exe`：

- `src/Core/LutNaming.cs`：机内名称与照片格调规则（23 UTF-8 字节截断、重名自动 `-2/-3`、从 `TITLE` 括号标签/#LUMIXPHOTOSTYLE 自动识别格调、选择不标注时清除标题末尾格调标签、16 种指定格调）。
- 向导「自定义 LUT」页：
  - 支持把 `.cube` 文件 / 文件夹直接拖进窗口；添加文件、从文件夹导入；
  - 表格显示 文件 / 机内名称 / 照片格调 / 槽位 / 状态；
  - 选中任意行后可修改机内名称、选择保留原标注 / 不标注 / 16 种格调，并可一键恢复默认；
  - 写入 SD 卡仍走 `CardTx` 自动备份 + 读回校验 + 失败回滚，`LUTS/S5L.TXT` 清单带上机内名称。
- 工具箱「LUT 烘焙」页：打开集成的本地批量转换窗口（`src/UI/LutBatchForm.cs`）：
  - 拖拽 .cube 文件/文件夹、逐项改名/格调、起始槽位；
  - 每批自动新建 `S5L_日期_时间` 输出目录，生成 `N.S5L` + `S5L.TXT` + `MAP.TXT` 对照表；
  - 只做本地转换，不读写 SD 卡。

## 0. 1.1.0 新增（合并 gx9-tool 安全能力 + 自动更新）

> 复用 1.0.1 的原生 WinForms 向导与界面；以下为本次新增。

### 写卡安全层（`src/Core/Safety.cs`）

- **只读选卡检查**：`CardGuard.CanWrite()` 只读读取卷信息，不再写入 `NOVA_WRITE_TEST.TMP`；只接受 FAT32/exFAT 可移动盘，拒绝固定硬盘/系统盘。
- **卷身份绑定**：`VolumeIdentity` 读取卷序列号、文件系统、容量；写前/写后/恢复前均复核，拔卡或换卡立即中止。
- **事务自动备份/回滚**：`CardTx` 在任何写入或删除前把旧文件备份到 `文档\NOVA-GX9 备份\自动备份\<时间戳> 用途`，逐文件读回校验；失败自动回滚，成功保留 `tx.txt` 清单。
- **白名单**：只允许写/删卡根 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`、`GX9__V15.bin` / `GX7M3V15.bin`、`GX9F/A/U.TXT`、`GX9CFG.BIN`、旧版遗留清单以及 `LUTS/1..64.S5L`、`LUTS/S5L.TXT`。
- **接入范围**：写入运行卡、清理旧版遗留、解锁三件套写入/删除、引导固件写入/删除、LUT 写入与清单、以及自动备份清理。
- **恢复入口**：工具箱新增「备份 / 恢复」页，可一键把 SD 卡恢复到任意一次写卡前；恢复前会再次自动备份当前卡内容，并核对卷身份。

### 自动更新（`src/Core/Update.cs`）

- 工具箱新增「自动更新」页，可检查 `FuchaZ/gx9-nova-lab` 的最新 GitHub Release。
- **已核实**：GitHub Release API（`/releases/latest`）提供资产名、大小、`digest`（SHA-256）和下载地址；当前最新 `gx9-nova-v15.0` 含 `GX9LDR.BIN`、`NOVAUI.BIN`、`gx9-nova-card.zip`、`SHA256SUMS.txt` 等，**不包含** 102 MB 引导固件（上游 GPLv3，需自备）。
- 点击「下载并校验最新运行文件」会下载 `GX9LDR.BIN` 与 `NOVAUI.BIN`，用 Release `digest`（或 `SHA256SUMS.txt`）核对 SHA-256；校验通过后保存到 exe 同目录 `更新\payload\` 并写入 `active.txt`，之后写卡自动使用新载荷（`Payload` 优先外置更新，失败/不匹配自动回退内置资源）。
- 可勾选「启动时自动检查并下载最新运行卡载荷」；只更新运行卡载荷，不替换本程序 exe，也不修改 102 MB 引导固件。
- 更新状态/当前载荷会同步显示在「检查安装文件」页和「写入运行文件」页。
- 命令行：`NOVA GX9 固件刷入助手.exe /updatecheck`、`/updatedl`（测试用）。

### 构建与验证命令

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
$exe = ".\out\NOVA GX9 固件刷入助手.exe"
New-Item -ItemType Directory -Force .\test-selftest | Out-Null
Start-Process $exe -ArgumentList '/selftest', '"' + (Resolve-Path .\test-selftest) + '"' -Wait
```

- 自测新增：只读 guard 不写探测文件、事务写卡/失败回滚/恢复到写卡前、白名单拒绝越界路径。
- UI 测试仍覆盖所有页面截图；工具箱新增「备份 / 恢复」「自动更新」两页。

---

## 一、工程结构

```
NOVA GX9 源码工程\
  README.md                 本文件
  build.ps1                 编译脚本（csc 直接编译，无 .sln/.csproj）
  app.manifest              DPI 感知 / asInvoker 清单
  app.ico / app-256.png     程序图标
  src\                      C# 源码
    Program.cs              入口；/selftest、/uitest、/hash、/bake、/policy 命令行
    Consts.cs               版本号、文件名、SHA-256、免责声明等常量
    AssemblyInfo.cs         文件属性/版本
    SelfTest.cs             自测与界面截图测试
    Core\
      Fs.cs                 哈希、复制校验、目录工具
      PolicyTool.cs         gx9_setpolicy.py 的 C# 移植（EEPROM policy）
      LutBaker.cs           bake_s5l_gx9.py 的 C# 移植（.cube → .S5L）
      CardDrive.cs          磁盘检测、备份/清理/写卡、LUT 槽位
      AppState.cs           向导状态、内置资源、大文件定位
    UI\
      Theme.cs              配色、字体、圆角按钮/卡片/侧边栏/顶栏/底栏
      PageBase.cs           页面基类与通用控件构造
      MainForm.cs           主窗口：页面缓存 + 全局 DPI 缩放 + 导航
      Pages1.cs             开始、选卡、检查文件、备份、写入运行卡
      Pages2.cs             LUT、验收、完成、EEPROM、policy、引导固件
      Tools.cs              工具箱（LUT/EEPROM/哈希/原始脚本/关于）、文本对话框
  res\                      编译时嵌入 exe 的资源
    GX9LDR.BIN
    NOVAUI.BIN
    gx9_setpolicy.py
    bake_s5l_gx9.py
    usage.txt               帮助内容（来自 assets\使用说明.txt）
  assets\
    使用说明.txt            发布包里的用户说明（改完记得同步 res\usage.txt）
  tools\
    package-dist.ps1        从原始素材 zip 组装发布包（含校验.txt）
    make_icon.py            可选：重新生成图标（需要 Python 3 + Pillow）
```

---

## 二、新电脑需要什么

必需：

1. **Windows 10/11 x64**。
2. **.NET Framework 4.x**：Win10/11 自带，编译器在
   `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`。
   不需要安装 Visual Studio、.NET SDK、Node.js。
3. **Windows PowerShell 5.1**（系统自带）。

可选：

- Python 3.10+（只用于重新生成图标或和原版 Python 脚本做对比测试，编译本身不需要）。
- Git（建议 `git init` 管理源码，但工程不依赖它）。

> 目标电脑离线也可以：所有依赖都在系统里。

---

## 三、第一次编译

在新电脑解压后，打开 PowerShell，执行：

```powershell
cd "NOVA GX9 源码工程"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

产物：`out\NOVA GX9 固件刷入助手.exe`

说明：

- `build.ps1` 里含中文，文件必须是 **UTF-8 with BOM** 保存；
  如果编辑后运行报“编码/乱码”错误，用记事本另存为 UTF-8 BOM。
- 系统禁止脚本时，必须像上面这样用 `-ExecutionPolicy Bypass` 调用。
- 不要直接双击 `build.ps1`（PowerShell 窗口会一闪而过）。

---

## 四、自测（改完必跑）

```powershell
$exe = ".\out\NOVA GX9 固件刷入助手.exe"
New-Item -ItemType Directory -Force .\test-selftest | Out-Null
Start-Process $exe -ArgumentList '/selftest', '"' + (Resolve-Path .\test-selftest) + '"' -Wait
Get-Content .\test-selftest\selftest.log -Encoding UTF8
```

应看到 `ALL CHECKS PASSED`，覆盖：内置资源哈希、policy 解析/解锁、LUT 烘焙、
S5L 完整性、模拟 SD 卡的备份/清理/写卡/LUT 槽位/清单。

界面截图测试（会在桌面上短暂弹窗并生成 18 张 PNG + 工具箱截图）：

```powershell
Start-Process $exe -ArgumentList '/uitest', '"' + (Resolve-Path .\test-uitest) + '"' -Wait
```

打开 `test-uitest\upgrade-0.png` 等检查布局；`layout-detail.txt` 会打印页面/内容区坐标，
`*-exception*.txt` 表示有异常。

命令行工具：

```powershell
& $exe /hash  .\res\GX9LDR.BIN
& $exe /bake  .\film.cube .\1.S5L
& $exe /policy .\GX9F.TXT
```

与原 Python 脚本对比（可选，需要 Python 3）：

```powershell
python .\res\gx9_setpolicy.py --verify    .\GX9F.TXT
python .\res\bake_s5l_gx9.py --input .\film.cube --out .\py.S5L --size 17
```

同输入下 C# 输出应与 Python 逐字节一致。

---

## 五、改哪里（修改地图）

| 想改什么 | 文件 |
|---|---|
| 版本号（标题/报告/zip 名） | `src\Consts.cs` 的 `AppVersion`，`src\AssemblyInfo.cs` |
| 页面标题、说明文字、步骤文案 | `src\UI\Pages1.cs`、`src\UI\Pages2.cs` |
| 新增/调整步骤顺序 | `src\UI\MainForm.cs` 的 `BuildFlow()`、`LabelOf()`、`CreatePage()`，再补页面类 |
| 配色、字体、按钮/卡片样式 | `src\UI\Theme.cs`（`T` 类里的颜色和字号；`RButton`/`CardPanel`/`LinkButton`/`HeaderBar`） |
| 顶栏“工具箱/使用说明”按钮 | `src\UI\Theme.cs` 的 `HeaderBar` + `LinkButton` |
| 底栏按钮/提示 | `src\UI\Theme.cs` 的 `FooterBar` |
| 检查项与校验值 | `src\Consts.cs` 的 SHA-256 常量；`src\Core\AppState.cs` 的资源名 |
| policy 解析规则 | `src\Core\PolicyTool.cs` |
| LUT 烘焙算法/容器 | `src\Core\LutBaker.cs` |
| 写卡、备份、清理、槽位 | `src\Core\CardDrive.cs` |
| 自测项 | `src\SelfTest.cs` |
| 帮助窗口内容 | `assets\使用说明.txt`，改完复制到 `res\usage.txt` 再编译 |
| 图标 | `tools\make_icon.py` 重新生成 `app.ico` |

注意：

- `Pages*` 里的坐标是 **96 DPI 设计单位**；程序启动时会按真实 DPI 整体缩放。
  新增控件直接用设计坐标即可，不要自己乘 DPI。
- 运行时动态改尺寸（`OnEnter` 里设置高度）要用 `T.U(...)`；构建期用设计值。
- 自定义绘制控件请先填充背景再画文字，避免悬停残影。
- `MainForm` 在启动时一次性创建全部页面并整体 `Scale`，新增页面要加进 `kinds` 数组。

---

## 六、打包发布（含 102 MB 固件与 LUT）

工程本身不含大文件。发布包需要原始素材 zip（`gx9nova所需文件分享.zip`），
用脚本自动组装并重新计算哈希：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\package-dist.ps1 `
  -PackageZip "D:\下载\gx9nova所需文件分享.zip" `
  -OutRoot    "D:\发布"
```

脚本会：

1. 校验 exe 存在；
2. 解压原始素材到工程下的 `_payload`；
3. 按 SHA-256 区分修改版/官方版 `GX9__V15.bin`（日版可用 `GX7M3V15.bin`，内容相同）；
4. 复制 exe、使用说明、两个固件、全部 `.cube`、许可证/说明文档；
5. 生成 `校验.txt`；
6. 打印发布目录路径。

发布目录结构应为：

```
NOVA GX9 安装助手\
  NOVA GX9 固件刷入助手.exe
  使用说明.txt
  校验.txt
  素材\引导固件-修改版\GX9__V15.bin（日版刷写时自动改名为 GX7M3V15.bin）
  素材\官方固件-v1.5-原厂\GX9__V15.bin
  素材\精选LUT\*.cube
  文档\...
```

最后压缩发布目录即可分享（约 197 MB）。

> 注意：自带的 `csc` 不是确定性编译，每次重新编译生成的 exe **SHA-256 都会不同**。
> 因此每次重新发布都要重新运行 `package-dist.ps1`（它会重写 `校验.txt`），
> 不要把旧 `校验.txt` 复制给新 exe。

---

## 七、迁移与备份注意事项

- **最省事**：把整个 `NOVA GX9 源码工程` 文件夹拷到新电脑（约 2 MB），
  再带上原始素材 zip（约 200 MB）用于组装发布包。两者缺一不可。
- `src\res` 里已经包含卡文件（GX9LDR.BIN/NOVAUI.BIN）和两个脚本，编译不需要素材 zip。
- 不要只拷 exe：exe 需要同目录 `素材\` 里的引导固件才能首次安装。
- 工程没有外部 NuGet 包，`csc` 只引用 `System`、`System.Core`、`System.Drawing`、`System.Windows.Forms`。
- 如果以后安装 Visual Studio / .NET SDK，也建议继续用 `build.ps1`，
  这样发布产物和现有测试结果保持一致。
- 建议 `git init` 后提交：`src`、`res`、`assets`、`tools`、`build.ps1`、`app.*`。
  不要提交 `out`、`test-*`、`_payload`、`*.zip`（体积大）。
- 许可证：`GX9LDR.BIN`/`NOVAUI.BIN` 为 AGPL-3.0，引导层/脚本为 GPLv3；
  分发时保留发布包 `文档\LICENSE`、`NOTICE`。

---

## 八、常见问题

**Q：build.ps1 报“无法加载文件，因为在此系统上禁止运行脚本”**
A：用 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1`，不要直接运行。

**Q：csc 找不到**
A：确认是 64 位系统；路径固定为
`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`。
32 位系统把 `Framework64` 换成 `Framework`（本工具只支持 x64 环境开发，产物 AnyCPU）。

**Q：编译报中文乱码/CS1010**
A：`build.ps1` 存成 UTF-8 with BOM；源 `.cs` 文件保持 UTF-8（脚本已用 `/codepage:65001`）。

**Q：发布后界面大字重叠/模糊**
A：确认 `app.manifest` 里 `dpiAware` 为 `true`，并保留 `MainForm` 的整页缩放逻辑；
新加页面不要绕开 `Scale`。

**Q：selftest 提示找不到引导固件**
A：自测只检查 exe 同级/上级是否有 `GX9__V15.bin` 或 `GX7M3V15.bin`；不影响编译和主流程，
发布包放好 `素材` 即可。

**Q：杀毒软件误报**
A：exe 未签名，可能触发 SmartScreen；如介意可自行购买代码签名证书后重新签名。
