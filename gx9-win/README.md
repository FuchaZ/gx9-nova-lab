# NOVA GX9 固件刷入助手 · 源码工程（Windows）

> **项目官方 Windows 安装工具**（`gx9-win/`），取代旧版工具（已归档到 [`../archive/legacy-tools/`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/legacy-tools/README.md)）。

版本：1.6.1
适用：Windows 10 / 11（x64）
产物：单文件 `NOVA GX9 固件刷入助手.exe`（.NET Framework 4.x WinForms，无 Python / Node 运行时依赖）

这个文件夹是完整可修改工程：新电脑解压后即可编译，不需要联网安装 SDK。

---

## 0. 单一固件 + 可选内置胶卷库 / 动态载荷更新（免重编助手）

- **统一固件（不再分 NOVA Lite / NOVA Max 路线）**：NOVA GX9 v15.4 移植版；开始页只有一个安装选项：
  「同时写入内置胶卷库 NOVALUTS.BIN（56 款内置 LUT）」（默认不勾选）。
  - 不勾选：写入 `GX9LDR.BIN` + `NOVAUI.BIN`（2 个文件），不写入 `NOVALUTS.BIN` 并清理卡根旧文件；自定义 LUT 最多 96 个（槽位 1–96）。
  - 勾选：写入 `GX9LDR.BIN` + `NOVAUI.BIN` + `NOVALUTS.BIN`（3 个文件）；56 款内置 + 最多 40 个自定义 LUT（自定义槽位 57–96）。
  - `NOVALUTS.BIN` 已内置于 exe（`res\NOVALUTS.BIN`，721,120 B / `bd14acf9…`），与运行文件一起校验，无需另外下载。
- **按机型自动写入/改名引导固件**：首次安装页与恢复原厂页选择机型后，DC-GX9 写 `GX9__V15.bin`，日版 DC-GX7MK3 写 `GX7M3V15.bin`；写入后再切换机型，`CardOps.RenameBootFile` 会通过 `CardTx` 把卡根引导固件自动改为目标文件名（保留内容、读回校验、自动备份）。
- **自动识别本地新版本**：`PayloadResolver` 在程序所在目录（向下 2 层）、上级目录（向下 1 层）、当前目录（向下 1 层）查找含 `GX9LDR.BIN` + `NOVAUI.BIN` 的文件夹（同目录有 `NOVALUTS.BIN` 时一并采用，否则回退内置），按结构校验（GXLD/NVUI/NLUT 头与大小）+ 可选 `SHA256SUMS.txt` 校验，自动选择版本号最高的有效载荷；文件夹可放可选 `version.txt`（`version=` / `tag=` / `lut_limit=`）。名称带 `max`/`xwx`/`upstream` 的旧上游路线目录会被忽略。
- **在线更新**：工具箱「自动更新」查询本项目（`FuchaZ/gx9-nova-lab`）GitHub 最新 Release，动态读取 tag 与资产 SHA-256（asset digest 或 `SHA256SUMS.txt`），下载校验后缓存到 `更新\payload\`（`active.txt` 记录校验值）；Release 若附带 `NOVALUTS.BIN` 也会校验更新。启动时勾选自动更新会检查。不替换 exe，也不下载引导固件。
- **自定义 LUT**：统一槽位写入 `LUTS\N.cube` + TITLE 改名（25 UTF-8 字节截断、重名自动 -2/-3）；不写入内置库时槽位 1–96，写入内置库时自定义槽位 57–96（最多 40 个）。旧的 `.S5L` 仍可读取。
- **使用说明**：顶栏「使用说明」为单页 `res\usage.txt`（不再有 Lite/Max 两个标签）；`assets\使用说明.txt` 同步 `res\usage.txt` 后编译。
- **内置各版本更新日志**：工具箱「更新日志」标签（左侧版本列表 v12.0 / v14.1 / v15.0 / v15.0.1 / v15.2 / v15.3 / v15.4，右侧 RichTextBox），说明窗口底部和「关于」页也可打开独立窗口；内容来自 `res\changelog.txt`。
- **界面适配**：开始页选项与安装选项、正文卡片/按钮/列表随窗口宽度自适应；`/selftest` 与 `/uitest` 覆盖单固件、可选内置库、旧 Max 目录忽略与预览走查。

### 1.6.1 内容

- **按 v15.4 实际功能修正教程与描述**：验收页与使用说明改为「长按 DISP ≥ 0.5 秒默认同时打开胶卷预览 + 控制中心」「系统 → 按键绑定（长按 DISP / Fn1 / AF/AE LOCK 可设 关闭 / 控制中心 / 胶卷预览 / 同时打开）」「系统 → 显示 → 极简取景 HUD」。
- **机内 LUT 转换**：自定义 LUT 页与完成页不再推荐 9³ 或写「不需要转换」——任意纯 3D `.cube`（`LUT_3D_SIZE` 2–65）可直接写入，相机「系统 → LUT 管理」按 `DISP` 一键转 17 位（高精无损·快 8x）或 9 位（极快切换·快 50x）；使用说明补充 LUT 管理页按键（←→ 目标、Fn1 扫描、AE 锁 全部启停、SET 单项启用/关闭）。
- `res/usage.txt`、`assets/使用说明.txt`、`res/changelog.txt` 同步更新；版本 1.6.0 → 1.6.1。
- **预览入口改为隐藏**：移除开始页「预览全部界面（演示模式 · 不写卡）」卡片及说明；改为在左上角 `NOVA GX9` logo 上**连续点 5 下**进入预览模式（每次间隔 ≤1.5 秒；仍支持 `/preview` 启动参数）；预览模式中再次 5 连点会提示当前已是预览模式。
- **界面布局修正**：验收页三张按键卡片按说明文字测高并换行（不再单行截断），三张统一高度；写入页「卡根没有旧版运行文件 / 尚未选择 SD 卡」时不再隐藏备份提示行，去掉中间空白；完成页固件版本不再重复显示「NOVA GX9 · NOVA GX9 …」。
- **视觉优化**：顶栏绘制版本胶囊（工具版本 + 固件标签）；侧边栏当前步骤浅色高亮 + 「x / n」步数；H2 小节标题前加主题色条；选项卡卡片增加悬停态、选中加粗边框与左侧色条；卡片统一加轻微底部投影。
- **指引优化**：顶栏「使用说明」或 `F1` 打开说明窗口；说明窗口新增「打开图文部署教程」按钮（自动在程序目录/上一级目录找 `图文部署教程.html` / `.md`）；开始页新增「分享包自检」行（是否已找到修改版引导固件与自定义 LUT 文件夹，预览模式不检查）；首次安装 1/3 的示意图改为只展示「ROM BACKUP 位置」单图——原来两张图里右图高亮的是 `SDALL→DSC(FORCE)`（写回），只保留在解锁写回页与恢复原厂写回页，不再放在 EEPROM 备份页以免误导。
- **分享包同步**：`gx9nova所需文件分享` Win 版 exe 同步为最终 1.6.1 构建；`使用说明.txt`、`图文部署教程.md/.html`、`AI部署提示词.txt`、`更新文档.txt`、`04-自定义LUT/直接使用说明.txt`、`02-运行文件/RELEASE_NOTES.md`、`version.txt` 同步；新增根 `BUNDLE_SHA256.txt`；重建 `gx9novalab所需文件分享 Win版.zip`。

### 1.4.0 内容

- **内置载荷升级到 NOVA GX9 v15.2**：
  - `GX9LDR.BIN` 118,372 B / `26f1ac35…`（NOVA GX9 v15.2 移植版，支持 DC-GX9 / 日版 DC-GX7MK3，LUT 浮窗 v2）
  - `NOVAUI.BIN` 135,022 B / `ea9d8d8e…`（MiSans 单一大字库 M）
- **自定义 LUT 改为直接写 `.cube`**：移除 S5L 烘焙脚本与工具。
  - 写入卡根 `LUTS\N.cube`（1..64），副本最前面写入 `TITLE "机内名称"`（≤25 字节 UTF-8），其余字节保持原样；读回校验 TITLE。
  - 校验 `LUT_3D_SIZE` 2..65、数据行数 = N³、拒绝 `LUT_1D_SIZE` / `.vlt`；任意卡上 `.cube`/`.CUB` 文件名规则（≤55 字节、非隐藏）。
  - 旧卡上的 `.S5L` 仍可读取（固件兼容），工具不再生成。
- **引导固件一键下载 + 手动选择 + 就近探测**：
  - `BootDownload.cs`：从 `hoangphi01/novax9` v0.1.0 直链（失败时用 GitHub API 找 asset）流式下载 `GX9__V15.bin` 到 `素材\引导固件-修改版\`（exe 目录不可写时回退 `文档\NOVA-GX9 备份\引导固件\`），`.part` 临时文件，校验大小 102,538,240 B + SHA-256 后才落盘；已存在且校验通过不重下。
  - 启动/进入「检查文件」时仍自动在程序旁递归查找（支持 `GX9__V15.bin` / `GX7M3V15.bin`，按大小 + SHA-256 区分修改版 / 官方原厂）。
  - 保留「手动选择引导固件…」。
- **恢复原厂（卸载 NOVA）向导**：开始页新增入口 → 选卡 → 备份旧文件 → `RestorePage`：
  1. 选择 / 自动查找原厂 EEPROM 备份文件夹（校验三件套齐全且 policy = 0x0000）
  2. 写入卡根三件套 → 相机服务菜单 `ROM BACKUP → SDALL→DSC(FORCE)` → 删除卡上三件套
  3. 选择 / 自动查找松下官方 v1.5 固件 → 写入卡根 → 相机只按住回放键开机刷回 → 删除卡根固件
- **解除安全策略页修复**：补全相机端完整步骤（service mode 三键开机 → 按 `MENU/SET` 打开服务菜单 → 扳手（设置）页最后一页 → `ROM BACKUP` → `SDALL→DSC(FORCE)`），说明“请关闭相机，然后重新打开”属正常重启提示；提醒不要误用“只按住回放键开机”。
- **预览模式（演示）**：在左上角 `NOVA GX9` logo 上连续点 5 下进入（也支持 `/preview` 启动参数；1.6.1 起不再有开始页卡片入口）；解锁全部流程步骤并预填示例状态，所有操作仅模拟、不读写真实 SD 卡或文件；`/uitest` 增加预览走查。
- **界面文案精简**：面向普通用户，只保留“怎么做 + 会看到什么 + 出错怎么办”，删掉哈希、地址、policy 字节等原理说明。
- **移除**：顶栏「LUT 转换」按钮、工具箱「LUT 烘焙」页、`LutBatchForm.cs`、`LutBaker.cs`、`res/bake_s5l_gx9.py`、`/bake` 命令行。

---

## 一、工程结构

```
NOVA GX9 源码工程\
  README.md                 本文件
  build.ps1                 编译脚本（csc 直接编译，无 .sln/.csproj）
  app.manifest              DPI 感知 / asInvoker 清单
  app.ico / app-256.png     程序图标
  src\                      C# 源码
    Program.cs              入口；/selftest /uitest /hash /policy /updatecheck /updatedl /bootdl
    Consts.cs               版本号、文件名、SHA-256、免责声明等常量
    AssemblyInfo.cs         文件属性/版本
    SelfTest.cs             自测（/selftest）与界面截图测试（/uitest）
    Core\
      Fs.cs                 哈希、复制校验、目录工具
      PolicyTool.cs         gx9_setpolicy.py 的 C# 移植（EEPROM policy 解析/校验/解锁版生成）
      CubeFile.cs           .cube 读取校验、TITLE 写入（WithTitle）、卡片文件名规则、LutRecord
      LutNaming.cs          机内名称规则（默认 TITLE/文件名、25 字节截断、重名 -2/-3）
      Route.cs              单固件规格（必选 LDR/UI + 可选 NOVALUTS，哈希/LUT 上限/槽位）
      CardDrive.cs          磁盘检测、备份/清理、LUT 计数与编号槽位、EEPROM 文件查找
      AppState.cs           向导状态（含 IncludeLuts）、内置资源、引导固件 / LUT 文件夹定位
      Safety.cs             只读选卡检查、卷身份绑定、CardTx 事务（备份/校验/回滚/恢复）、白名单
      Update.cs             运行载荷（单固件动态解析）+ GitHub Release 更新
      BootDownload.cs       修改版引导固件一键下载 + 大小/SHA-256 校验
    UI\
      Theme.cs              配色、字体、圆角按钮/卡片/侧边栏/顶栏/底栏
      PageBase.cs           页面基类与通用控件构造
      MainForm.cs           主窗口：页面缓存 + 全局 DPI 缩放 + 导航 + 流程 BuildFlow
      Pages1.cs             开始、选卡、检查文件、备份、写入运行文件
      Pages2.cs             自定义 LUT、相机验收、完成、EEPROM 备份、解锁策略、刷写引导固件
      RestorePage.cs        恢复原厂（卸载 NOVA）
      HelpDialogs.cs        单页使用说明窗口（HelpDialog）+ 更新日志窗口（ChangelogDialog）
      Tools.cs              工具箱（EEPROM 解锁 / 文件校验 / 原始脚本 / 备份恢复 / 自动更新 / 更新日志 / 关于）与文本对话框
  res\                      编译时嵌入 exe 的资源
    GX9LDR.BIN              149,492 B / ce195dbf…（v15.4 移植版 + 96 槽）
    NOVAUI.BIN              219,808 B / c6ecfb51…（v15.4 UI/字库）
    NOVALUTS.BIN            721,120 B / bd14acf9…（可选内置胶卷库 56 款）
    gx9_setpolicy.py        EEPROM 解锁脚本
    usage.txt               单页使用说明（= assets\使用说明.txt）
    changelog.txt           各版本更新日志（v12.0–v15.4）
  assets\
    使用说明.txt            发布包里的用户说明（改完同步 res\usage.txt 再编译）
  tools\
    package-dist.ps1        从原始素材 zip 组装发布包（含 校验.txt）
    make_icon.py            可选：重新生成图标（需要 Python 3 + Pillow）
```

白名单（`CardTx.IsWhitelisted`）：卡根 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`、`GX9__V15.bin`、`GX7M3V15.bin`、`GX9F.TXT`、`GX9A.TXT`、`GX9U.TXT`、`GX9CFG.BIN`、旧版遗留清单；`LUTS\` 下合法 `.cube` / `.CUB`（任意名，固件规则），并保留旧 `N.S5L` / `S5L.TXT`（仅用于历史自动备份恢复）。

---

## 二、新电脑需要什么

必需：

1. **Windows 10/11 x64**。
2. **.NET Framework 4.x**：Win10/11 自带，编译器在
   `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`。
   不需要安装 Visual Studio、.NET SDK、Node.js。
3. **Windows PowerShell 5.1**（系统自带）。

可选：Python 3.10+（仅重新生成图标时用）、Git。

---

## 三、第一次编译

```powershell
cd "NOVA GX9 源码工程"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

产物：`out\NOVA GX9 固件刷入助手.exe`

说明：

- `build.ps1` 含中文，必须以 **UTF-8 with BOM** 保存。
- 系统禁止脚本时必须用 `-ExecutionPolicy Bypass` 调用；不要直接双击 `build.ps1`。

---

## 四、自测（改完必跑）

```powershell
$exe = ".\out\NOVA GX9 固件刷入助手.exe"
New-Item -ItemType Directory -Force .\test-selftest | Out-Null
Start-Process $exe -ArgumentList '/selftest', '"' + (Resolve-Path .\test-selftest) + '"' -Wait
Get-Content .\test-selftest\selftest.log -Encoding UTF8
```

应看到 `ALL CHECKS PASSED`，当前覆盖：
- 内置 `GX9LDR.BIN` / `NOVAUI.BIN` 哈希与大小；
- 机型引导固件文件名（`GX9__V15.bin` / `GX7M3V15.bin`）与引导固件下载目标路径；
- 内置 `gx9_setpolicy.py` 与 `usage.txt`；
- 合成 EEPROM 的校验 / policy 定位 / 解锁版生成（只改 1 字节、长度不变）；
- `.cube` 解析（size/rows/title）、`WithTitle` 替换/插入/唯一性/其余字节不变、25 字节 UTF-8 截断、卡片文件名规则；
- 假 SD 卡的备份/清理/写运行文件、LUT 写入与计数/槽位、普通目录的只读拦截；
- `CardTx` 事务提交 / 回滚 / 恢复到写卡前、白名单（含 `.cube` / `.CUB`、拒绝越界与非法名）、日版引导文件名；
- 载荷回退（无更新时用内置）、LUT 名称规划（默认 TITLE、`-2` 去重、25 字节截断）、引导固件查找（存在于程序旁时）。

界面截图测试（会短暂弹窗，生成 upgrade / first / restore 三套 PNG、工具箱截图与 layout 文件）：

```powershell
Start-Process $exe -ArgumentList '/uitest', '"' + (Resolve-Path .\test-uitest) + '"' -Wait
```

打开 `test-uitest\upgrade-0.png` 等检查布局；`layout-detail.txt` 输出页面坐标；出现 `*-exception*.txt` 表示有异常。

命令行工具：

```powershell
& $exe /hash .\res\GX9LDR.BIN
& $exe /policy .\GX9F.TXT
& $exe /bootdl          # 下载引导固件到 exe 旁「素材\引导固件-修改版」（约 98 MB，校验后在 stdout 打印 OK）
& $exe /updatecheck     # 检查最新 Release
& $exe /updatedl        # 下载并校验最新运行载荷
```

---

## 五、改哪里（修改地图）

| 想改什么 | 文件 |
|---|---|
| 版本号（标题/报告/zip 名） | `src\Consts.cs` 的 `AppVersion`，`src\AssemblyInfo.cs` |
| 载荷哈希/大小、引导固件 SHA、文件名 | `src\Consts.cs`（`LdrSha`/`UiSha`/`LdrSize`/`UiSize`/`BootName`/`BootSha`/`OfficialSha`）；替换 `res\GX9LDR.BIN`、`res\NOVAUI.BIN` |
| 页面标题、说明文字、步骤文案 | `src\UI\Pages1.cs`、`src\UI\Pages2.cs`、`src\UI\RestorePage.cs`、`src\UI\Tools.cs` |
| 新增/调整步骤顺序 | `src\UI\MainForm.cs` 的 `BuildFlow()`、`LabelOf()`、`CreatePage()`，再补页面类 |
| 恢复原厂流程 | `src\UI\RestorePage.cs` |
| 引导固件下载/定位 | `src\Core\BootDownload.cs`、`src\Core\AppState.cs` 的 `Locator` |
| `.cube` 读写与 TITLE | `src\Core\CubeFile.cs`、`src\Core\LutNaming.cs` |
| 写卡、备份、清理、LUT 槽位 | `src\Core\CardDrive.cs`、`src\Core\Safety.cs` |
| 自动更新 | `src\Core\Update.cs` |
| 自测项 | `src\SelfTest.cs` |
| 帮助窗口内容 | `res\usage.txt`（单页）；`assets\使用说明.txt` 同步 `res\usage.txt` 后编译 |
| 各版本更新日志 | `res\changelog.txt`（`## 版本 · 标题` 分块；`Core\ReleaseNotes.cs` 解析，工具箱「更新日志」标签 / 说明窗口 / 关于页查看） |
| 配色/按钮/顶栏 | `src\UI\Theme.cs` |

注意：

- `Pages*` / `RestorePage` 里的坐标是 **96 DPI 设计单位**；程序启动时会按真实 DPI 整体缩放。新增控件直接用设计坐标。
- 运行时动态改尺寸（`OnEnter`）用 `T.U(...)`；建页期用设计值。
- 新增页面要加进 `MainForm` 的 `kinds` 数组、`CreatePage()`，并在 `BuildFlow()` 里安排流程。

---

## 六、打包发布

发布包需要原始素材 zip（`gx9nova所需文件分享.zip`），用脚本组装并重算 `校验.txt`：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\package-dist.ps1 `
  -PackageZip "D:\下载\gx9nova所需文件分享.zip" `
  -OutRoot    "D:\发布"
```

脚本会：校验 exe 存在 → 解压素材到 `_payload` → 按 SHA-256 找到修改版/官方版引导固件 → 复制 exe、使用说明、固件、精选 `.cube`、文档 → 生成 `校验.txt` → 打印发布目录。

发布目录结构：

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

> `csc` 不是确定性编译，每次重编 exe 的 SHA-256 都会变；每次发布都要重跑 `package-dist.ps1` 重写 `校验.txt`。

---

## 七、迁移与注意

- 搬工程需两个东西：整个源码工程目录 + 原始素材 zip（约 200 MB，用于打包；编译本身不需要）。
- `res\` 里已含卡文件与解锁脚本，编译不需要素材 zip。
- 不要只拷 exe：首次安装还需要 `素材\引导固件-修改版\GX9__V15.bin`（可在程序内一键下载）。
- 无外部 NuGet 包；`csc` 只引用 `System`、`System.Core`、`System.Drawing`、`System.Windows.Forms`。
- 建议 `git init` 后提交 `src`、`res`、`assets`、`tools`、`build.ps1`、`app.*`；不要提交 `out`、`test-*`、`_payload`、`*.zip`。
- 许可证：`GX9LDR.BIN`/`NOVAUI.BIN` 为 AGPL-3.0，引导层/脚本为 GPLv3；分发保留 `文档\LICENSE`、`NOTICE`。

---

## 八、常见问题

**Q：build.ps1 报“无法加载文件，因为在此系统上禁止运行脚本”**
A：用 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1`。

**Q：`csc` 找不到**
A：确认是 64 位系统；路径固定为 `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`。

**Q：编译报中文乱码 / CS1010**
A：`build.ps1` 存成 UTF-8 with BOM；源 `.cs` 保持 UTF-8（脚本用 `/codepage:65001`）。

**Q：发布后界面大字重叠 / 模糊**
A：确认 `app.manifest` 的 `dpiAware` 为 `true`，并保留 `MainForm` 的整体缩放逻辑；新页面不要绕开 `Scale`。

**Q：selftest 提示找不到引导固件**
A：只是提示；不影响编译与主流程。发布包放好 `素材\` 或在程序内一键下载即可。

**Q：杀毒软件误报**
A：exe 未签名，可能触发 SmartScreen；可在购买代码签名证书后重新签名。
