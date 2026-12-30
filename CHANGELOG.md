# 变更日志

> 记录**里程碑级**变更，按日期倒序。逐趟飞行、失败尝试与 issue 草稿不在这里；
> 完整原文见 [`archive/progress/PROGRESS-2026-12-14-full.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/progress/PROGRESS-2026-12-14-full.md)。
> 当前状态见 [`docs/status.md`](docs/status.md)，未解问题见 [`docs/open-issues.md`](docs/open-issues.md)。

## 2026-12-31

### 文档归档分支 `docs-archive`：分析文档与 `archive/` 迁出 main

- 新建 orphan 分支 `docs-archive`（单提交，与 `main` 无合并关系）：收纳转换路线之前的专题分析 `docs/analysis/`（16 篇）与整个 `archive/`（821 个文件：旧 navv 源码 `legacy/`、旧工具 `legacy-tools/`、旧 SD 卡包 `gx9-studio-dist/`、历史文档/进度/协作记录），并附分支根 `README.md` 说明。
- `main` 删除 `docs/analysis/` 与 `archive/`（837 个跟踪文件），只保留分发物与工具（`gx9-studio/`、`gx9-win/`、`gx9-mac/`、`tools/` 与 `docs/` 现行文档）；指向归档的相对链接改写为 `docs-archive` 分支的 GitHub 地址，`python tools/check_docs_links.py` 0 断链。
- 分支与工作区约定更新：`docs/operations/git-remotes.md` 登记 `docs-archive`；根 `README.md`、`docs/README.md`、`docs/architecture.md`、`docs/project-map.md`、`docs/status.md`、`docs/roadmap.md`、`tools/README.md`、`out/README.md` 同步。
- 本地 `archive/` 残留（未跟踪的旧工具构建产物与协作正文等 125 个文件）移到 `../_backups/archive-leftovers-20261231/`。

### 安装工具 1.6.1：按 v15.4 实际功能修正教程与功能描述

- **验收/长按键**：使用说明、验收页与 `MACOS-使用说明.txt` 由旧的「长按 AF/AE ≥ 0.6 秒唤出 LUT 浮窗」改为 v15.4 实际行为：长按 MENU/SET ≥ 0.5 秒进菜单；长按 DISP ≥ 0.5 秒默认同时打开「胶卷预览 + 控制中心」；「系统 → 按键绑定」可把长按 DISP / Fn1 / AF/AE LOCK 分别设为 关闭 / 控制中心 / 胶卷预览 / 同时打开（默认 DISP 同时打开，Fn1 与 AF/AE LOCK 关闭；后拨轮选键、前拨轮切换，绑定后短按补发原厂操作）。
- **机内 LUT 转换**：自定义 LUT 页与完成页不再写「推荐 9³ / 不需要转换」——任意纯 3D `.cube`（`LUT_3D_SIZE` 2–65）可直接写入；相机「系统 → LUT 管理」按 DISP 一键转 17 位（高精无损·快 8x）或 9 位（极快切换·快 50x），←→ 切目标、Fn1 扫描 LUTS、AE 锁 全部启停、SET 单项启用/关闭；使用说明补充该页教程与 FAQ。
- **同步范围**：`gx9-win/res/usage.txt`（= `assets/使用说明.txt`）、`gx9-win/src/UI/Pages2.cs`、`gx9-win/src/Consts.cs` / `Core/Route.cs`、`gx9-win/res/changelog.txt`（v15.4 段补 LUT 管理条目）、`gx9-mac/gx9mac/pages.py`、`consts.py` / `__init__.py` / `route.py`、`gx9-mac/res/usage.txt` / `res/changelog.txt`、`MACOS-使用说明.txt` 与两份工具 README；根 README、`docs/status.md`、`docs/open-issues.md`（N7/N9）、`docs/roadmap.md`、`docs/project-map.md`、`docs/README.md`、`docs/operations/install.md`、`docs/operations/build.md`、`docs/operations/git-remotes.md` 同步（去掉「推荐 9³」「Lite/Max」旧称与 `/payloadinfo [lite|max]` 旧诊断参数）。
- **版本/指引优化**：两平台 1.6.0 → 1.6.1；Windows 助手新增 `F1` 打开使用说明、说明窗口「打开图文部署教程」按钮（自动在程序目录/上一级目录找 `图文部署教程.html` / `.md`）、开始页「分享包自检」行（是否已找到修改版引导固件与自定义 LUT 文件夹，预览模式不检查）；首次安装 1/3 的示意图改为只展示「ROM BACKUP 位置」单图——原两张图右图高亮的是 `SDALL→DSC(FORCE)`（写回），只保留在解锁写回页与恢复原厂写回页，不再放在 EEPROM 备份页以免误导。Windows exe 1,597,440 B / `d9e7bb7f01bb1f30f02023f460e381b9b8a86d0b71c7ea5d17456ca2f6bafc2d`，`/selftest` ALL CHECKS PASSED、`/uitest` exit 0；macOS `--selftest` ALL CHECKS PASSED、`--uitest` UI TEST OK。
- **预览入口与界面优化**：移除开始页「预览全部界面（演示模式 · 不写卡）」卡片，改为在左上角 `NOVA GX9` logo 上连续点 5 下进入预览模式（每次间隔 ≤1.5 秒；仍支持 `/preview` 启动参数；预览模式内再次 5 连点给出提示）。布局修复：验收页三张按键卡片按说明文字测高并换行、三张统一高度（不再单行截断）；写入页「卡根没有旧版运行文件 / 尚未选择 SD 卡」时不再隐藏备份提示行（去掉中间空白）；完成页与使用说明窗口的版本行不再重复「NOVA GX9 · NOVA GX9」。视觉优化：顶栏版本胶囊（工具版本 + 固件标签）、侧边栏当前步骤浅色高亮与「x / n」步数、H2 小节色条、选项卡卡片悬停态与选中强调条/加粗边框、卡片轻投影、说明窗口底部按钮与提示重排（提示缩短不再省略）。
- **工具内 LUT 转换**：自定义 LUT 页新增「写入时转换」下拉框：原样写入（之后可在相机「系统 → LUT 管理」DISP 一键转）/ 工具转 17 位（高精无损·快 8x）/ 工具转 9 位（极快切换·快 50x）。`Core/CubeResample.cs` 逐位移植固件 `gx9_cube.c` 的 `gx9_cube_resample_file()`（同一 Q14 定点解析、Q16 三线性插值与输出文本格式），经 C 基准 30 项用例逐字节比对一致；写入状态显示 `N→17/9 位`，≤ 目标位深保持原样（同机内 SKIP）；`/selftest` 增加 20³→17/9 golden 哈希断言与 45/64 点上限断言。
- **分享包同步**：`gx9nova所需文件分享` Win 版 exe 更新为最终 1.6.1 构建；两平台使用说明/图文部署教程/AI 提示词/更新文档/LUT 说明同步为 v15.4 实际操作（长按 DISP 默认双面板、按键绑定、机内 LUT 管理转换、修正旧「AF/AE LOCK + MENU/SET + 左方向键」工程菜单口径），并补充预览模式隐藏入口与界面优化说明；新增全包 `BUNDLE_SHA256.txt` 校验清单；`Win版.zip` 重建。

## 2026-12-23

### 安装工具 1.6.0：取消 NOVA Lite / NOVA Max 路线，改为可选内置胶卷库

- **界面与流程**：开始页删除 NOVA Lite / NOVA Max 路线选择，改为单一固件 NOVA GX9 v15.4 移植版 + 一个勾选项「同时写入内置胶卷库 NOVALUTS.BIN（56 款内置 LUT）」：不勾选写 `GX9LDR.BIN`+`NOVAUI.BIN`（旧 `NOVALUTS.BIN` 清理，自定义 LUT 最多 96）；勾选写三件套（56 内置 + 最多 40 自定义，槽位 57–96）。
- **内置资源**：`gx9-win` 与 `gx9-mac` 均内置 `res/NOVALUTS.BIN`（721,120 B / `bd14acf9…`），与运行文件一起校验；Windows exe 为 1,581,568 B / `f278f4c4e50d2121e211ca3bc8529f766f0f32b3fe761d3f40ddaa62ea0b796f`。
- **代码简化**：`RouteSpec` / `route.py` 改为单一固件规格（必选 LDR/UI + 可选 LUTS）；`Payload` 本地/缓存识别支持可选 `NOVALUTS.BIN` 并忽略 `max`/`xwx`/`upstream` 旧路线目录；`UpdateService` 只查询本项目最新 Release（可选下载 Release 附带的 `NOVALUTS.BIN`）；LUT 页统一槽位/TITLE 规则，按勾选状态切换 96 / 40 上限与 1 / 57 起始槽位。
- **帮助与对话框**：使用说明改为单页 `res/usage.txt`（删除 `usage-lite.txt`/`usage-max.txt`）；工具箱自动更新去掉路线选择；关于页保留两个 GitHub 地址与 @JQK 致谢；更新日志同步单一固件说明。
- **版本/测试**：两平台 1.5.1 → 1.6.0；Windows `/selftest` ALL CHECKS PASSED、`/uitest` exit 0；macOS `--selftest` ALL CHECKS PASSED、`--uitest` UI TEST OK（新增写入内置库/不写入内置库、旧 Max 目录忽略等断言）。
- **按机型自动改名**：首次安装/恢复原厂页选择日版 DC-GX7MK3 后，助手自动以 `GX7M3V15.bin` 写入引导固件；写入后再切换机型也会自动把卡根文件改为目标机型文件名（保留内容、读回校验、自动备份；`CardOps.RenameBootFile` / `cardops.rename_boot_file`，自测覆盖双向改名）。
- **分享包同步**：`02-运行文件` 新增可选 `NOVALUTS.BIN`（`SHA256SUMS.txt` 更新），原 `02b` 上游路线目录移除；使用说明/更新公告/AI 提示词/图文教程/示意图全部改为单固件 + 内置胶卷库选项；macOS universal2 zip 重建回填：19,880,492 B / `097ac63b364671884e55677541bcf98c519f4084d30f21602f0cfc6b242896ce`。

### 分享包补齐上游 NOVA Max v15.4（助手 1.5.1）

- **分享包 02b 同步上游 v15.4**：`gx9nova所需文件分享/02b-运行文件-NOVA Max（可选，上游 v15.4）` 由上游 v15.3 更新为 `nova-gx9-v15.4` 三件套：`GX9LDR.BIN` 148,328 B / `56b8670f422eddf27c9f322bf298b7a2e85809fe6911912068a4d3d9f612a75f`、`NOVAUI.BIN` 219,808 B / `c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7`、`NOVALUTS.BIN` 721,120 B / `bd14acf9…`（与 v15.3 相同）；`version.txt` 改为 `tag=nova-gx9-v15.4`，旧 v15.3 目录归档到 `out/old-share-backup/`。
- **助手 1.5.1（Windows / macOS）**：`gx9-win/src/Core/Route.cs` 与 `gx9-mac/gx9mac/route.py` 的 NOVA Max 基线（tag/版本/大小/SHA/Release URL）同步到上游 v15.4；内置 `usage.txt` / `usage-max.txt` / `changelog.txt` 与 `MACOS-使用说明.txt` 同步；版本号 1.5.0 → 1.5.1。
- **测试修正**：`gx9-mac --uitest` 禁用工作区 LUT 自动导入，避免 `gx9-win/test-selftest/*.cube` 污染 LUT 页断言。
- **验证**：Windows exe 891,904 B / `00a4f769ee143196963f2b46cdae213b2a44eb6496e543ae637eb2f1c6b4cfea`，`/selftest` ALL CHECKS PASSED、`/uitest` exit 0；macOS `--selftest` ALL CHECKS PASSED、`--uitest` UI TEST OK；GitHub Actions 重新构建 universal2 zip：19,457,031 B / `bc60837aa0fc24fdbeecb68da19f0795e7fdcaabb3f61dfe44d3a1d7d4f32363`。
- **分享包产物/文档**：Windows exe 与 macOS zip 更新为 1.5.1；使用说明/图文教程/AI 提示词/更新公告/RELEASE_NOTES 同步上游 v15.4 与 02b 新哈希。

### macOS 安装助手 `gx9-mac/` 1.5.0：与 Windows 1.5.0 功能对齐

- **取回并重做归档的 v1.3.1**：`archive/legacy-tools/gx9-mac/` 移回顶层 `gx9-mac/`，升级为 Python/Tkinter + PyInstaller 的 macOS 安装助手 1.5.0；旧 `gx9-mac.zip`（v1.3.1）留在归档。
- **内置载荷升级 v15.4**：`res/GX9LDR.BIN`（149,492 B / `ce195dbfcc83fecc52087f97daa2a879199d902271b8d97200f5ea8227991c3f`）、`res/NOVAUI.BIN`（219,808 B / `c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7`）；NOVA Lite LUT 上限 96，NOVA Max 默认 24。
- **新增核心模块**：`route.py`（NOVA Lite / NOVA Max 路线规格与哈希识别）、`payload.py`（GXLD/NVUI/NLUT 结构校验、版本解析、本地目录/缓存解析、路线隔离）、`bootdownload.py`（引导固件一键下载校验）、`releasenotes.py`、`helpdialogs.py`（分路线说明 + 更新日志窗口）。
- **动态更新**：`update.py` 重写为双路线（Lite 查询 `FuchaZ/gx9-nova-lab`，Max 查询 `xwx-maker/nova` 最新 Release，资产 digest 或 `SHA256SUMS.txt` 校验，缓存到 `更新/payload` / `更新/nova-max` 并写 `active.txt`）；启动自动更新同时检查两条路线；CLI 新增 `--payloadinfo` / `--updatecheck` / `--updatedl [lite|max]`、`--bootdl`、`--preview`，移除 `--bake`。
- **直接 `.cube` LUT**：重写 `lut.py`（3D .cube 校验、TITLE 写入/移除旧 TITLE 与 BOM、25 字节 UTF-8 截断、重名 -2/-3、卡文件名规则）；`cardops.py` / `safety.py` 支持任意合法 `.cube`/`.CUB` 白名单与 96 槽统计；移除 S5L 烘焙脚本、LUT 转换按钮与批量转换窗口。
- **界面与流程**：开始页路线选择/预览模式；检查文件页 Max 运行文件下载与引导固件下载；写入页按路线写 2/3 个文件（Lite 清理旧 `NOVALUTS.BIN`）；`LutPage` 路线化；新增 `RestorePage` 恢复原厂；说明/更新日志/关于（含两个 GitHub 地址与 @JQK 致谢）；使用说明与 `MACOS-使用说明.txt` 改为 macOS 措辞（访达推出、文稿权限、App Translocation）。
- **构建/测试**：恢复 `.github/workflows/build-mac.yml`（`macos-15-intel` + `TARGET_ARCH=universal2` 构建 x86_64+arm64 通用 App + `--selftest`/`--uitest`；期间 GitHub arm64 runner 排队超时）；`build-mac.sh` 支持 `TARGET_ARCH` + PyInstaller + ad-hoc 签名 + zip。离线验证：`python gx9-mac/gx9_mac.py --selftest out/mac-selftest` → ALL CHECKS PASSED；`--uitest out/mac-uitest` → UI TEST OK（Windows Python 3.13 + Tk 8.6；含伪造 SD 卡全流程、工具/说明/日志窗口、首次安装与预览截图）。GitHub Actions 已成功生成 universal2 `.app` zip（自测通过，Mach-O 主程序/Tk/Tcl/Python 均为 x86_64+arm64）；真实 Mac 真机/真卡实测待做。
- **分享包同步（`gx9nova所需文件分享`，仓库外）**：Windows exe v1.5.0、NOVA Lite v15.4 运行文件与 `gx9-nova-card.zip`/`SHA256SUMS.txt`/`version.txt`、新增 `02b-运行文件-NOVA Max（可选，上游 v15.3）` 三件套、macOS `NOVA-GX9-Assistant-macOS-universal2.zip`（19,457,419 B / `a5b1f19d…`）；移除旧 LUT 烘焙工具（移入 `archive/legacy-tools/share-lut-bake/`）与旧 v1.3.1 macOS zip；使用说明/图文教程/AI 提示词/更新公告/示意图全部更新为 v15.4 + 双路线 + 直接 `.cube`。
- **同步修复 `gx9-win`**：`PayloadResolver.TryLoadDir` 增加路线隔离（Lite 不采用含 `NOVALUTS.BIN` 或名称带 max/xwx/upstream 的目录，Max 不采用明显 Lite 目录，避免本地同时存在两条路线时 Lite 误选高版本 Max 载荷）；Lite LUT 页/完成页文案由 64 改为 96，`CardOps.OccupiedSlots` 上限 64→96，`CubeFile.MaxLuts` 96；重建 exe 891,904 B，`/selftest` ALL CHECKS PASSED、`/uitest` exit 0。

### 移植上游 v15.4、96 槽自定义 LUT 与内置包热移除修复

- **上游 v15.4 移植**：`gx9-studio/` 对齐 `xwx-maker/nova` tag `nova-gx9-v15.4`（按键绑定、Fn 抽屉/Q 菜单修复、构图线变淡、HDF +40%、唤醒日志独立缓冲），保留本项目 96 槽自定义 LUT 容量（`MAX_SD_CUBES=96`、`GX9_DIR_CAP=96`、3×u32 掩码、LUT 管理器 96 项）。
- **删除 NOVALUTS 后残留内置槽位修复**：`gx9_scan_custom_cubes()` 每次重扫重新读取内置包元数据；新增热唤醒/软开机/打开菜单/重扫的包状态校验与槽位/收藏/配方重映射，删除 `NOVALUTS.BIN` 后无需拔电池即可释放内置槽位，恢复后同样自动重载。
- **产物**：`GX9LDR.BIN` 149,492 B / `ce195dbfcc83fecc52087f97daa2a879199d902271b8d97200f5ea8227991c3f`；`NOVAUI.BIN` 219,808 B / `c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7`；`NOVALUTS.BIN` 不变（`bd14acf9…`）；`NOVAX9-Studio-v15.4-SDCard.zip` 已重建。`verify_gxld.py`、host/sim/配置/路由/快捷键/缩略图等测试通过。
- **卡写入模拟**：按 `gx9-win` Lite 路线写入当前插着的卡并读回校验（`GX9LDR.BIN` / `NOVAUI.BIN` 为 v15.4；保留 `GX9CFG.BIN`、`GX9LMGR.BIN`、33 个 LUT），写入前备份在 `out/card-backup-20261223-before-v154-tool-sim/`。

### Windows 安装助手 `gx9-win/`：动态载荷更新、说明重写与关于页

- **动态载荷更新**：新增 `PayloadResolver.cs`；两条路线均支持本地目录自动识别（exe 目录 2 层、上级/当前目录 1 层；GXLD/NVUI/NLUT 结构校验 + 可选 `SHA256SUMS.txt` / `version.txt` / `lut_limit=`）与在线最新 Release 动态查询/校验下载（Lite：`FuchaZ/gx9-nova-lab`；Max：`xwx-maker/nova`）；启动自动更新可检查两条路线；工具箱「自动更新」可选择路线；CLI 增加 `/payloadinfo`、`/updatecheck`、`/updatedl` 路线参数。
- **内置 Lite 载荷升级**：`gx9-win/res/` 同步 v15.4（149,492 B / `ce195dbf…` + 219,808 B / `c6ecfb51…`），Lite LUT 上限 96。
- **使用说明重写**：`res/usage-lite.txt` / `usage-max.txt` / `usage.txt` / `assets/使用说明.txt` 改为分路线、按「电脑上 / 相机上」编号的精简步骤，并加入「读取错误，请检查此卡」排查清单；解锁/恢复页内提示同步。
- **关于入口与致谢**：开始页新增「关于本工具与致谢」入口；「关于」页加入本项目与上游 GitHub 地址（可点击）并特别感谢 **@JQK** 的工具源码贡献。
- **验证**：`build.ps1` 成功（891,904 B）；`/selftest` ALL CHECKS PASSED（含动态版本解析、结构校验、Lite/Max 本地 v15.4 识别、刷新回退）；`/uitest` exit 0；本地目录识别与上游 Max 最新 Release 在线下载校验实测通过。

### 工作区整理与归档

- 旧版工具归档到 `archive/legacy-tools/`：`gx9-tool/`、`gx9-mac/`、`lut-tool/`（`gx9-mac.zip` 本地保留）；旧 macOS workflow 归档到该目录。
- 旧版 SD 卡升级包 v12.0 / v14.1 / v15.0 / v15.2 / v15.3 归档到 `archive/gx9-studio-dist/`；当前 `gx9-studio/dist/` 只保留 v15.4 产物与三个 BIN。
- `usb/` 整合到 `tools/usb/`；根 README 与 `docs/` 索引/状态/路线图/架构/项目地图/操作手册全部同步到当前 v15.4 与动态工具状态；`tools/check_docs_links.py` 0 broken。

## 2026-12-22

### Windows 安装助手 `gx9-win/` 1.5.0：NOVA Lite / NOVA Max 双路线选择

- **路线选择**：开始页顶部新增两张路线卡（默认 **NOVA Lite**，可切换 **NOVA Max**）；两条路线底包相同（引导固件、EEPROM、解锁步骤一致），只互换 SD 卡根运行文件，可随时切换路线重新写入运行卡（自动备份旧文件，保留 `GX9CFG.BIN` 与 `LUTS`）。
- **NOVA Lite（本项目）**：沿用内置 `GX9LDR.BIN`（118,372 B / `26f1ac35…`）+ `NOVAUI.BIN`（135,022 B / `ea9d8d8e…`）；直接 `.cube` 最多 64 个（槽位 + TITLE 改名）；离线可用。
- **NOVA Max（[`xwx-maker/nova`](https://github.com/xwx-maker/nova/tree/nova-gx9) 上游 v15.3）**：不内嵌；`Locator.FindMaxPayloadDir` 在 exe 目录/上级目录/当前目录附近自动检测同名三件套 `GX9LDR.BIN`（147,248 B / `ad4f4226…`）、`NOVAUI.BIN`（218,020 B / `74d6229a…`）、`NOVALUTS.BIN`（721,120 B / `bd14acf9…`）（大小 + SHA-256 校验）；未找到时在「检查安装文件」页点「下载 NOVA Max 运行文件」，从上游 Release `nova-gx9-v15.3` 断点续传（HTTP Range + `.part`）下载并按固定 SHA-256 校验，缓存到 `更新\nova-max\`。
- **卡根互换 / LUT**：Lite 写 2 个文件并清理旧 `NOVALUTS.BIN`；Max 写 3 个文件；LUT 按上游规则保留原文件名直写 `LUTS\`（最多 24 个，不做 TITLE 改写，相机内 Fn1 重命名）；验收页/完成报告/哈希识别/自动更新页说明随路线切换（自动更新只针对 NOVA Lite）。
- **界面适配**：开始页选项改为「从来没有装过（首次安装）」排第一、「已经装过 NOVA」（去除“推荐”）；正文卡片/按钮/列表随窗口宽度自适应（最大化时按比例横向拉伸填满正文区，恢复窗口时还原；OptionCard、状态 Pill 靠右、LUT 列表列宽同步自适应）。
- **代码/测试**：新增 `Core/Route.cs`（`NovaRoute` / `RouteSpec`）；`Payload`、`CardOps.WriteRuntime`、`AssetsPage`、`WritePage`、`LutPage`、`VerifyPage`、`DonePage`、`MainForm`、`ToolsDialog` 路线化；`/selftest` 新增路线规格/哈希/附近探测/写卡断言；`/uitest` 新增 Max 路线 30 张预览走查；版本 1.5.0（`AssemblyInfo`、使用说明、README、`package-dist.ps1` 同步）。
- **验证**：`build.ps1` → 726,528 B（`/warn:4` 0 警告）；`/selftest` ALL CHECKS PASSED（含模拟分发目录检测与 Max 写卡）；`/uitest` exit=0（0 异常，Lite 30 + Max 30 预览截图，8 条走查全部 Next 可用）；写卡切换探针（Lite↔Max 互换卡根文件，Lite 清理 `NOVALUTS.BIN`）通过；上游 Release 下载探针通过（断点续传 + 固定 SHA-256 校验）；125% DPI 宽屏响应式探针（卡片 920→1307 px 随 Body 拉伸、恢复后还原）通过。

### 复审修复：解锁策略页按钮状态与帮助窗口交互（`gx9-win/`）

- **解锁策略页（`PolicyPage`）**：① 成功后立即启用 ②（修复此前需离开再进入本页才能点 ② 的阻塞）；② 完成后复查文案改为“卡上三件套已清理”（不再与“已删除”同时显示）；`OnEnter` 先同步 `S.*` 状态再计算按钮可用性；解锁版校验失败时在写卡前中止；恢复“（无需改动）/（已修改 N 字节）”实际差异提示；长状态标签超过一行时自动省略。
- **帮助窗口（`TextViewDialog`）**：底部“关闭”按钮按底栏实际宽度重排并随窗口缩放（修复 Anchor 偏移把按钮推到窗口外不可见）；提示文字宽度自适应不压住按钮；无选区时 Ctrl+C 复制整段说明、Esc 可关闭；标题/章节/Q 字体改为静态复用，不再每次打开新建 Font。
- **验证**：`build.ps1` → 697,856 B（`/warn:4` 0 警告）；`/selftest` ALL CHECKS PASSED；100%/125%/150% DPI 布局与最小窗口滚动探针、Policy ①→② 状态探针、TextViewDialog 关闭按钮/Ctrl+C/Esc 探针通过。

### Windows 安装助手 `gx9-win/` 1.4.0：v15.2 载荷、直接 `.cube`、恢复原厂向导与文案精简

- **窗口可调整大小**：主窗口由 `FixedSingle` 改为 `Sizable` + 可最大化，`OnLoad` 按 DPI 设定最小尺寸（1100x580 客户区）；页面布局从「按高度比例」改为固定 DPI 版心并随窗口伸缩（标题/步骤标签同步宽度，侧栏缩放上限不超过 DPI）。
- **合并解锁步骤按钮**：解锁安全策略页由 4 个顺序按钮合并为 2 个——①「检查、生成解锁版并写入 SD 卡根」一次完成校验/生成/写卡；②「我已写回，删除卡上的三个文件」负责清理；预览模式与状态恢复同步更新，使用说明第五节同步。
- **使用说明易读性**：`TextViewDialog` 改用 `RichTextBox` 并统一换行（LF→CRLF，修复说明挤成一整段/全选高亮的问题）；标题、章节（一、二…）、Q 行自动分级加粗着色；对话框 900x690、可拉伸/最大化，并加提示「可复制文字」。
- **验证**：`build.ps1` → 696,832 B；`/selftest` ALL CHECKS PASSED；`/uitest` exit=0（0 异常、60 PNG、预览走查 Upgrade 8 / FirstInstall 10 / Probe 8 / Restore 4 全部 Next 可用）。
- **相机操作步骤修正（2026-12-22 用户实拍核对）**：进入 service mode 后第一屏是信息页、不是菜单；按 `MENU/SET` 打开服务菜单，翻到扳手（设置）页最后一页（4/4）选 `ROM BACKUP`。备份选 `DSC→SD`，写回选 `SDALL→DSC(FORCE)`（`SDALL→DSC(ID CHECK)` 只校验不写入）。旧文案里的「`AF/AE LOCK + MENU/SET + 左方向键` 进工程菜单」实为循环切页（诊断）组合，已从 Windows 助手步骤页/弹窗、使用说明及现行文档移除，并补入两张相机屏幕样图。
- **预览模式（演示）**：开始页新增「预览全部界面（演示模式 · 不写卡）」入口，也支持 `/preview` 启动参数；解锁全部流程步骤并预填示例状态，所有操作仅模拟、不读写真实 SD 卡或文件；`/uitest` 增加预览走查（4 种流程全部步骤 Next 可用）。
- **预览反馈调整**：刷写引导固件页移除 2 分钟计时器（不再有计时读数/按钮）；备份 EEPROM 与刷写引导固件页的步骤卡由 5 条合并为 3 条；写入 LUT 时若卡上没有 `LUTS` 目录会自动创建，不再报错。
- **载荷升级**：内置 `GX9LDR.BIN` 118,372 B / `26f1ac35…`（NOVA GX9 v15.2 移植版）、`NOVAUI.BIN` 135,022 B / `ea9d8d8e…`（MiSans 单一大字库 M）；版本号 1.4.0、EmbeddedReleaseTag `gx9-nova-v15.2`；`AssemblyInfo`、顶栏版本、`package-dist.ps1` 校验清单同步。
- **自定义 LUT 改为直接 `.cube`**：移除 `LutBaker.cs`、`LutBatchForm.cs`、`res/bake_s5l_gx9.py`、顶栏「LUT 转换」按钮、工具箱「LUT 烘焙」页与 `/bake` 命令；新增 `CubeFile.cs`（校验 `LUT_3D_SIZE` 2..65、数据行数 = N³、拒绝 `LUT_1D_SIZE`/`.vlt`；`WithTitle` 在文件头写入 `TITLE "机内名称"`（≤25 字节 UTF-8）并移除原 TITLE/BOM，其余字节不变；卡上文件名规则 `.cube`/`.CUB` ≤55 字节）；`LutNaming.cs` 精简为标题规则（默认 TITLE/文件名、25 字节截断、重名 -2/-3）；`LutPage` 直接写 `LUTS\N.cube` 并读回校验 TITLE；`CardOps`/`Safety` 白名单支持 `.cube`/`.CUB`（保留旧 `.S5L`/`S5L.TXT` 仅历史备份恢复）。
- **引导固件**：新增 `BootDownload.cs` 一键下载 `hoangphi01/novax9` v0.1.0 的 `GX9__V15.bin` 到程序旁「素材\引导固件-修改版\」（`.part` + 大小/SHA-256 校验；优先系统 `curl.exe`，缺失回退 .NET；已存在且校验通过不重下）；`AssetsPage`/`FirmwarePage` 增加下载与选择入口；保留就近自动探测（递归深度 3）与手动选择。在线下载按用户指示本轮未做联网验收。
- **恢复原厂（卸载 NOVA）向导**：开始页新增第 4 个入口 → 选卡 → 备份旧文件 → `RestorePage`：校验/选择自己的原厂 EEPROM 母版三件套（policy 0x0000）→ 写卡 → 相机服务菜单 `ROM BACKUP → SDALL→DSC(FORCE)` → 删卡上三件套；查找/选择松下官方 v1.5 固件 → 写卡 → 回放键开机刷回 → 删卡根固件。
- **解锁安全策略页文案修复（用户反馈）**：补全相机端完整步骤（service mode 三键开机 → 按 MENU/SET 打开服务菜单 → 扳手页最后一页 → ROM BACKUP → SDALL→DSC(FORCE)），说明“请关闭相机，然后重新打开”属正常重启提示，提醒不要误用“只按住回放键开机”（那是刷固件）；`FirmwarePage`/`RestorePage` 同样补充约 25% 重启提示。
- **文案精简**：界面与使用说明改为面向普通用户，只保留“怎么做 + 会看到什么 + 出错怎么办”，去掉哈希、地址、字节等原理说明；全仓移除“小白”字样。
- **文档收敛**：删除 7 篇上游 GX80 英文残留文档（`docs/installation-first-time.md`、`troubleshooting.md`、`using-nova.md`、`features.md`、`webcam.md`、`languages.md`、`region-unlock.md`），修复 `developer/INSTALLER.md`、`installer/README.md`、`developer/DEVELOPERS.md` 的 3 处断链（`python tools/check_docs_links.py` 0 broken）；重写 `gx9-win/assets/使用说明.txt`（同步 `res/usage.txt`）与 `gx9-win/README.md`；根 `README.md`、`docs/operations/install.md`、`docs/architecture.md`、`docs/README.md` 同步 1.4.0 / `.cube` / macOS 仍 1.3.1 的状态。`gx9-mac/` 代码未改。
- **验证**：`gx9-win/build.ps1` → 504,320 B；`/selftest` ALL CHECKS PASSED；`/uitest` exit=0（30 张截图，新增 restore，无异常）；载荷哈希与 `gx9-studio/out` 一致；`package-dist.ps1` 语法解析 OK。真机复测（恢复原厂 → 首次安装 → v15.2 验收）待做。

## 2026-12-20

### 移植 NOVA GX9 v15.2 + 自定义 LUT 直接 `.cube` 化（P1–P11）

- **上游 v15.2 移植**：调色盘 + 三向色彩分级色轮（`gx9_color.h`）；质感光学引擎（高光滚降/色彩密度/HDF 柔化/EV-ISO 动态颗粒/自动胶片白平衡/仅色度降噪，`gx9_diffuse.h`）；HUD 边缘双轴水平仪（`gx9_edge.h`，四向自适应 + 显示页开关）；原厂水平仪 0 缝隙 11 处精修（`gx9_level.h`）；连拍防重入（`gx9_burst.h`）；原厂 slot-90 视频格式双图标隐藏（`gx9_vfmt.h` + trampoline）；M 档实时场景 EV（`gx9_scene_ev`）。
- **保留项目自有功能**：胶片光晕 0–9 作为质感页第 8 行保留并继续作用于 JPEG 后处理带；LUT 浮窗 v2；纯自定义 LUT；中文 LUT 名/水印回退；DC-GX7MK3 白名单。
- **单一大字库/内存重构**：`NOVAUI_M` 改为单一大字库（F0=F1=F2，MiSans-Medium **629 汉字 / 737 字形**，2-bit AA，**135,022 B** / `ea9d8d8e…`）；`rebuild_novaui_misans.py` 默认单字库；`UI_CLEAR_CHUNK=72`、`NOVAUI_MAX_SZ=221184`；任务栈 16 KiB + 复活栈 12 KiB 放入 `.stacks`；移除「界面大小」锁定最大字号。
- **自定义 LUT 直接 `.cube`**：`A:\LUTS\` 下任意 `.cube`/`.CUB` 直接识别（`gx9_catalog.h` 目录枚举 + 64 槽；`gx9_index.h` 可选清单；编号 `1..64.CUB` 回退）；`.cube` `TITLE` 支持 UTF-8（25 字节安全截断）；旧 `N.S5L` 兼容读取；移除废弃 `gx9_ovl.c/.h`。
- **验证**：`verify_gxld`（118,372 B / `26f1ac35…`，`__bss=0x04774e68..0x047c86f0`，距 `0x047df000` 92,432 B，0 FPU，11 跳板）、`test_host`、`test_float`、`test_color`、`test_edge`、`test_effects`、`test_level`、`test_vfmt`、`test_catalog`、`test_lcd`、`sim_ui`（v15.2 新页 + HUD 水平仪预览）、`emu_vfmt`、`emu_edge`（240 组）、`check_v14`（20 站点 + 0 缺字）、Python repack/rebuild 测试全部通过；**待真机复测**。
- **范围说明**：安装工具 `gx9-win/` / `gx9-mac/` 本轮按指示未修改（旧助手仍烘焙旧 S5L，固件兼容）；v15.2 新卡文件通过源码构建获得，尚未发布新 Release。

## 2026-12-18

### 安装助手文案与交互优化

- 选卡页 Windows 文案由「写入测试」改为「写入前检查（只读检查，未向卡写入任何文件）」，并修正帮助中不存在的“显示硬盘分区”开关说明；空间不足 5 MB 时明确提示。
- 首次安装第 3 步（检查文件）未找到修改版引导固件时禁用“下一步”，避免先做完 EEPROM/解锁才发现缺文件。
- 首次安装三个子步骤标题改为 `首次安装 1/3 / 2/3 / 3/3`，消除与全局 STEP 编号冲突；跨页引用改用页面名。
- 修正“首次安装（已解锁机身）”错误标签为“原厂未解锁机身”；完成页空验收显示“未标记”；空备份文件夹点击给出说明；备份完成后隐藏重复的备份按钮。
- LUT 起始槽位在有文件后仍可调整；格式化提示明确“会清空整张卡、先备份照片”；排查清单补充同类提醒。
- 顶栏新增醒目的独立「LUT 转换」按钮（Windows / macOS），可直接打开本地批量转换工具。

### 支持日版 DC-GX7MK3（issue #4）

- 固件：`gx9-studio/src/gx9_model.h` 精确白名单只接受 `DC-GX9` 与 `DC-GX7MK3`（同为 MC282），拒绝 GX85/GX80/GX7MK2 等其他机型；`gx9_fw_identity_ok()` 改用该判断。
- 重建 `GX9LDR.BIN`：**120,736 B / `97a8f208774b23c13a290039b6d8ae869a5d6f3bf4daebaba960efadcaf49aff`**（`__bss_end=0x047dc520`，距上限 10,976 B）；host `test_host` 新增 15 个机型串断言全部通过，`sim_ui` PASS。
- 助手 v1.3.1（Windows `gx9-win` + macOS `gx9-mac` 对齐 v15.0 载荷）：首次安装刷写页可选择相机机型，DC-GX9 写 `GX9__V15.bin`，日版 DC-GX7MK3 写 `GX7M3V15.bin`（无下划线，内容/哈希不变）；定位、白名单、卡根检查均同时支持两个文件名；macOS 助手升级为 v15.0 载荷（`GX9LDR.BIN 97a8f208…`、`NOVAUI.BIN 1d4d341d…`）。
- 自动更新增加标签版本比较，避免旧标签（v15.0）载荷覆盖新版内置载荷。
- 自测：Windows `/selftest`、`/uitest` 与 macOS `--selftest`、`--uitest` 全通过。
- 文档/使用说明更新：首次安装按机型列引导固件文件名，根 README / `docs/operations/{install,build,recovery}.md` / `docs/status.md` / 助手使用说明同步新 hash 与下载说明。已发布 GitHub Release `gx9-nova-v15.0.1`（含卡包、Windows v1.3.1 exe、macOS arm64/x64 v1.3.1 zip）。

## 2026-12-17

### 移植上游 NOVA GX9 v15.0（第一批 + 第二批）并发布 v15.0

- **第一批（基座/画质/界面）**：移植胶片光晕 0–9（JPEG 后处理带、颗粒前，复用配方 pad 字节）、
  屏显校色（24 色 sRGB 色卡 + 15 轴 + LCD/RAM 实时，会话级）、个性化页面（8 主题、水印开关、水印编辑）、
  LUMIX 红色 L 徽标（白框中可切换 M43 / LUMIX）、水印 EXIF/焦距处理与中文回退优化；
  NOVAUI_M 字库扩充到 621 汉字（`261,146 B / 1d4d341d…`）。
- **第二批（HUD/直方图/浏览/快捷入口）**：升级 v15 HUD（2-bit+UTF-8、两行 A/WB、去焦段、10000K 修复、
  原厂直方图图层，HUD 不再自绘直方图）；原厂直方图压缩 RAM 补丁（20 处半字站点，指纹不匹配回退）；
  胶卷架无感浏览（主页 `DISP` / `Fn1` 进入，浏览/切分类/翻页不改当前 LUT，`SET` 或再次点选才应用）；
  AF/AE 浮窗内按 `DISP` 进入当前 LUT 的微调页，微调页 `DEL` / 触摸返回回到浮窗。
- **删除 DISP peek 菜单**：移除长按 DISP 拦截、`EV_OPEN_PEEK`、peek 按键分支与 `g_peek_*` 状态；
  DISP 在取景页交还原厂相机；渲染器保留但不再启用。
- **构建与验证**：`GX9LDR.BIN` **120,676 B / `2658e807…`**（`feat/custom-lut-only`：`d182622` + `ce16a4f`）；
  `__image=0x04758000..0x04775764`、`__bss=0x04775764..0x047dc4e4`（距上限 11,036 B）；
  `test_host` / `test_float` / `sim_ui` / `test_lcd` / `test_catalog` / `test_index` / `test_hist` 全 PASS；
  分阶段真机验证通过 2026-12-17（最终版：测试完毕符合预期）。
- **发布 [`gx9-nova-v15.0`](https://github.com/FuchaZ/gx9-nova-lab/releases/tag/gx9-nova-v15.0)**：
  附 `GX9LDR.BIN`、`NOVAUI.BIN`、`gx9-nova-card.zip`、`SHA256SUMS.txt`、`LICENSE`、`NOTICE`、
  Windows 助手 v1.3.0（647,680 B / `f098050a…`，内置本版载荷）、`gx9-lut-converter.exe` 与未改动的 macOS 助手 v1.2.0 zip。
- **分享包目录优化**：`gx9nova所需文件分享` 重组为 `01-安装工具/`、`02-运行文件（复制到SD卡根目录）/`、
  `03-首次安装（仅未解锁机身）/`、`04-自定义LUT（可选）/`；Windows 助手支持递归定位引导固件与 LUT，
  文档/教程/使用说明同步更新。

## 2026-12-16

### macOS 安装助手（gx9-mac v1.2.0）

- **新增 `gx9-mac/`**：与 `gx9-win/` 1.2.0 功能对齐的 macOS 版「NOVA GX9 固件刷入助手」，
  纯 Python 标准库 + Tkinter 实现（`gx9mac/` 包，11 个向导页面 + 7 页工具箱 + LUT 批量转换窗口），
  路线与界面沿用同样的开始 / 选卡 / 检查文件 / 首次安装三步 / 写卡 / LUT / 验收 / 完成流水线。
- **macOS 卷与写卡安全**：`volumes.py` 用 `/Volumes` + `diskutil info -plist` 只读探测 FAT32/exFAT 可移动卡
  （不写探测文件、拒绝内置盘/只读挂载）；`safety.py` 移植 `VolumeIdentity` / `CardGuard` / `CardTx`
  （`VolumeUUID`/`DiskUUID` + 格式 + 容量绑定、写前自动备份、读回校验、失败回滚、白名单、恢复写卡前）。
- **逻辑移植**：`policy.py`（EEPROM 解锁）、`lut.py`（17³ S5L 烘焙 + 23 字节命名/重名/格调规则）、
  `update.py`（GitHub Release 下载校验，更新目录格式与 Windows 版共用）、`assets.py`（内置载荷、
  分享包 `GX9__V15.bin` / `.cube` 文件夹自动定位）。
- **构建与验证**：`build-mac.sh`（PyInstaller + python.org 3.12 + 图标 + ad-hoc 签名 + 自测 + zip），
  `.github/workflows/build-mac.yml` 在 `macos-15`（arm64）与 `macos-15-intel`（x64）构建 `.app`、跑 `--selftest` 与 `--uitest` 并上传 zip；
  Release `gx9-nova-v14.1` 已附 `NOVA-GX9-Assistant-macOS-arm64.zip` / `-x64.zip` 与更新后的 `SHA256SUMS.txt`；
  Windows 上 `--selftest` 全 PASS，`--uitest` 在假 SD 卡上走完升级流程并生成全部页面截图；
  5³ 测试 LUT 与分享包真实 `.cube` 烘焙结果和 C# 版逐字节一致。

### 官方安装工具切换为 gx9-win（C# WinForms 向导 v1.2.0）

- **项目官方安装工具**：新增 `gx9-win/`（复用 `NOVA GX9 源码工程 1.0.1` 原生 WinForms 前端），
  取代旧版实验性 Python `gx9-tool/` 作为面向普通用户的推荐安装入口；`gx9-tool/` 保留作参考。
- **写卡安全层**：`CardGuard` 只读选卡（不写探测文件，仅 FAT32/exFAT 可移动盘）；`VolumeIdentity`
  卷序列号/格式/容量绑定；`CardTx` 自动备份、逐文件读回校验、失败自动回滚、白名单；工具箱「备份 / 恢复」
  可恢复到任意一次写卡前（恢复前再次自动备份）。
- **集成 LUT 转换工具**：`LutNaming` + `LutBatchForm` + 升级后的「自定义 LUT」页，支持拖拽 `.cube`、
  机内名称（23 UTF-8 字节、重名 `-2/-3`）、照片格调（保留/不标注/16 种）、`LUTS/S5L.TXT` 带标题，
  工具箱本地批量转换生成 `S5L_日期_时间/N.S5L + S5L.TXT + MAP.TXT`。
- **自动更新**：工具箱「自动更新」从 GitHub Release API 查询 `FuchaZ/gx9-nova-lab` 最新 Release，
  下载 `GX9LDR.BIN` / `NOVAUI.BIN` 并按 Release `digest` 或 `SHA256SUMS.txt` 校验 SHA-256；
  通过后写 `更新\active.txt` 并由 `Payload` 优先使用，损坏/不匹配自动回退内置资源；支持启动自动检查与
  `/updatecheck`、`/updatedl` 命令行。
- **验证**：C# `/selftest` 31 项全部 PASS（含事务提交/回滚/恢复、命名/格调规则）、`/uitest` 无异常；
  Git tag `gx9-win-v1.1.0`、`gx9-win-v1.2.0`。

### gx9-tool 同步当前 v14.1 部署流程（移除 USB/Zadig 驱动编排）

- **移除驱动子系统**：删除 `gx9tool/usb_driver.py`、`zadig_sources.example.json` 与 `test_usb_driver.py`；
  CLI 移除 `usb-status` / `driver-download` / `driver-install`，GUI 移除「USB 驱动」页（主页面 6→5），
  自检移除 USB 分类项。当前部署流程只读写 SD 卡 + 相机按键操作，不需要 USB 驱动或 Zadig。
- **资产探测对齐 v14.1**：`service.guess_default_assets` 优先 `out/card-v14.1-port-20261216/`
  （`GX9LDR.BIN 355bb137…` + `NOVAUI.BIN fbc83da5…` + `LUTS/`），不再默认附带 `NOVALUTS.BIN`；
  README 默认路径/命令示例与第 7 节同步更新，`.gitignore` 移除 Zadig 清单条目。
- **测试与产物**：`python -m unittest` 94 项 OK（1 跳过）、`selftest` 16 项 PASS；
  `python gx9-tool/build_exe.py` 重建 exe（`gx9工具.exe` 13,255,573 B / `a85bbf1c…`、
  `gx9工具-cli.exe` 13,259,199 B / `f4851890…`）；根 README / docs 中的 gx9-tool 描述同步更新。

### 合并上游 NOVA GX9 v14.1 基座（移植到 `feat/custom-lut-only`）

- **合并**：`nova-gx9-v14.1`（tag `15f6a64`）合入 `feat/custom-lut-only`；保留本项目全部增量
  （LUT 浮窗 v2、统一 S5L / 纯自定义 LUT、浮窗/HUD 2-bit + UTF-8 字库、水印 f0/f1 中文回退）。
- **冲突/集成修复**：
  - 浮窗事件码避开 v14.1 新拨轮事件：`EV_OPEN_FLOAT=0x01000000`、`EV_CLOSE_FLOAT=0x00800000`
    （原值与 `EV_RDIAL_INC/DEC` 撞车）；浮窗键滤波改用 v14.1 `gx9_read_dials()` + 分前后拨轮事件。
  - 不移植上游 v14.1 的 `Fn1` 首页全屏预览（真机反馈保留本项目 LUT 浮窗 v2 即可），`Fn2` 仍用于浮窗退出；`do_open` 同时关闭浮窗并设置 `g_ldr.open`。
  - stock 取景改为只叠加浮窗卡片（v14.1 已移除原厂水平仪擦除 / 暗角模拟 / LUT 角标；水平仪改 RAM 补丁），
    补齐 `gx9_paint_lv_stock_target_locked()` 浮窗分支与 `gx9_hud_before()` 放行条件。
  - 修正自动合并误放进 `gx9_paint_peek_locked()` 的浮窗绘制块；`gx9_s5l.c` 静态 `rd32` 改名
    `s5l_rd32`，避免与 `gx9_ui.c` 同翻译单元重定义；`sim_ui.c` 预览片名改为自定义 `"My LUT 01"`。
- **构建**：`GX9LDR.BIN` **109,884 B**，SHA-256 `355bb137cf51589a68ec117d344a132dc36b2bb1b8147436dadae279d38f2a45`；
  `__image=0x04758000..0x04772d3c`、`__bss=0x04772d3c..0x047d9b44`（距 `0x047df000` 余 **21,692 B**）；
  `verify_gxld` PASS（0 FPU / 10 trampolines / 无 `__aeabi_*`）。
- **验证**：host 全 PASS — `test_host`（`ALL v14.1 HOST TESTS PASSED`，含 S5L、水印中文回退、
  v14.1 720×52 预览条 / 测光 / 闪光灯 / HUD 用例）、`test_float`、`sim_ui`（v14.1 14 PPM）、
  `test_level`（1151 失配 / 6 跳转 / 部分唤醒恢复）、`check_v14`（19 个原始站点字匹配、NOVAUI_M 无缺字）。
  首轮机反馈移除了上游 `Fn1` 首页全屏预览（保留本项目 LUT 浮窗 v2）；第二轮真机验证通过（2026-12-16，用户：没问题）。
  已发布 Release `gx9-nova-v14.1`（`GX9LDR.BIN` 109,884 B / `355bb137…`、`NOVAUI.BIN`、`gx9-nova-card.zip`、
  `SHA256SUMS.txt`、`LICENSE`、`NOTICE`）；卡上 `GX9LDR.BIN` 已写为 `355bb137…`。
  本地快照：`out/card-v14.1-port-20261216/`。
- **版本口径**：README / status / architecture / project-map / build / install 同步改为 v14.1；
  Release Notes 来自上游 `gx9-studio/RELEASE_NOTES_v14.1.md`。

### 仓库结构与文档整理

- **旧 navv 源码归档**：`port/`、`patches/`、`p1-touch/`、`p2/` 与根目录早期研究脚本
  `gx9_analyze.py`、`gx9_probe.py`、`gx9_recovery_probe.py` 迁入 `archive/legacy/`
  （脚本默认 `out/` 路径已按新位置修正；`tools/` 中引用旧源码的路径同步更新）。
- **文档分类与合并**：`docs/` 只保留现行文档（`status/open-issues/roadmap/architecture/project-map`、
  `analysis/` 现行分析、`operations/` 的 `install/build/recovery/git-remotes`）；
  旧 navv 分析与操作文档移入 `archive/docs/analysis/navv-legacy/` 与 `archive/docs/operations/`；
  原 `rescue.md` + `flash.md` 合并精简为 `docs/operations/recovery.md`，新增现行
  `docs/operations/install.md` 与重写 `docs/operations/build.md`。
- **精简**：`README.md` 文件清单移除过期构建行；`docs/status.md`、`open-issues.md`、`roadmap.md`
  删去旧 navv 流水/旧表（历史保留在 `archive/`、`CHANGELOG.md` 与 git 历史）；
  `docs/README.md` 与 `archive/README.md` 更新为新目录口径；`python tools/check_docs_links.py` 0 断链，
  `gx9-tool` 110 项单元测试 OK（1 跳过）。

### 中文 LUT 名全链路补齐：浮窗/HUD 修复 + 水印中文回退 + NOVAUI_M 601 汉字/自动补字

- **浮窗/HUD 2-bit + UTF-8 修复（`985690ae…`，106,256 B）**：`gx9_float.c` 按 glyph flags 读 2-bit
  (`{0,96,188,255}`) 并按 UTF-8 解码；`gx9_hud.c` 同 2-bit/UTF-8，HUD 非 ASCII 片名改用 `f0` 按行高缩放。
  真机验证通过（2026-12-16：浮窗与菜单都能显示中文 LUT 名）。
- **水印中文回退（`c55b8ddd…`，106,592 B）**：`gx9_post.c` 的水印文字（`wm_measure_aa_tracked` /
  `wm_draw_aa_tracked`）改为 `wm_utf8_next` 按码点解码；Futura `wm` 优先（纯 ASCII 路径不变），
  缺字时依次查 NOVAUI `f1`(20pt) / `f0`(16pt)（`gx9_post_set_cjk_fonts`，`gx9_ldr.c` / `sim_ui.c` 绑定），
  2-bit 字形 LUT `{0,96,188,255}`。`test_host.c` 新增中文水印断言（`理光负片` 宽度 169 vs 无回退 109）；
  `verify_gxld` PASS（`__bss_end=0x047dc708`，距 `0x047df000` 余 10,488 B），`test_host` / `test_float` /
  `sim_ui` 全部 PASS（原版与旧 M 的 14 个 PPM md5 与改动前一致）。
- **中文 LUT 名称缺字自动补字 + NOVAUI_M 601 汉字（`fbc83da5…`，254,326 B）**：
  `tools/rebuild_novaui_misans.py` 新增 `--lut-dir <PATH>`（递归扫描 `.S5L/.cube/.CUB` 标题 CJK 字）与
  `--update-extra-file`（重建成功后自动追加新字到 `out/novaui-opt/misans_extra_chars.txt`），`--font`
  缺省探测 `%APPDATA%` / `%LOCALAPPDATA%`；`gx9-tool` 的 `build_upgrade_plan` / `build_lut_plan` 新增
  NOVAUI 字库缺字警告（`lut.ui_font_chars` / `missing_title_chars`）。扫描卡包 + 本地
  `D:/LUMIXs5/已转换lut` 共 337 个 LUT 文件，补出缺字 `丽塔宝炮`（extra 320→324）；`NOVAUI_M.BIN`
  三套字体各 601 CJK，自检 PASS，`sim_ui` exit 0 且 14 个 PPM md5 与旧 M 逐文件一致；余量 69,258 B。
  新增 `tools/test_rebuild_novaui_misans.py`（4 项 OK）、`gx9-tool/gx9tool/tests/test_lut_glyphs.py`
  （4 项 OK）；`gx9-tool` 全套 110 项 OK（1 跳过）。
- **产物/锚点/文档**：卡包快照 `out/card-custom-lut-only-20261215/` 同步 `GX9LDR.BIN c55b8ddd…` +
  `NOVAUI.BIN fbc83da5…`（`SHA256SUMS.txt` 重算）；`gx9-tool/gx9tool/assets.py` 新增
  `GX9LDR.BIN c55b8ddd…` 与 `NOVAUI.BIN fbc83da5…` 锚点（保留旧锚点）；README/`docs/status.md`/
  `gx9-tool/README.md`/`tools/README.md`/`out/novaui-opt/MANIFEST.txt` 同步。**F: 卡已写入（2026-12-16 用户确认）**：
  先备份 `../_backups/_card_pre_watermark_cjk_20261216/`（21 文件哈希校验），再经 `gx9-tool` 事务
  （tx `20261215T173425Z_…`）只替换 `GX9LDR.BIN` 与 `NOVAUI.BIN`；读回 `c55b8ddd…`（106,592 B）/
  `fbc83da5…`（254,326 B）一致，`GX9CFG.BIN` `eb3dbb12…` 与 `LUTS/` 19 文件未变、无事务残留；
  **真机验证通过（2026-12-16 用户：测试通过；水印中文 LUT 名、浮窗与菜单正常）**。

## 2026-12-15

### 上机复测通过：统一 SD 卡 S5L LUT（上限 64，自带 56 条 S5L）（2026-12-15）

- **用户复测（2026-12-15）**：首测修复版 `GX9LDR.BIN 1c1fb91e…`（113,404 B）写卡后真机复测，反馈
  **“本轮完全正常”**——自带 56 个 S5L、浮窗上下/拨盘切表、强度/开关均正常；**open-issues N7 闭环**。
- **代码提交**：worktree `../gx9-nova-gx9` `feat/lut-float` 提交 **`3365315`**
  （统一 SD 卡 S5L LUT：上限 64、自带 56 条 S5L、`gx9_s5l.c/.h`、17³ 大块读取修复、`gx9_ldr.c` 统一扫描/UI）。
- **卡上现值**：`F:\GX9LDR.BIN` `1c1fb91e…`（113,404 B）、`F:\LUTS\1..56.S5L` + `S5L.TXT`、`GX9CFG.BIN`
  `28fa6607…`（保留）；`NOVALUTS.BIN`/`GX9BOOT.RUN` 在备份目录。快照 `out/card-s5l-unified-20261215/`。
- 文档同步：`docs/status.md`、`docs/open-issues.md`（N7 ✅）、`docs/roadmap.md`、`docs/architecture.md`、
  `README.md`、`docs/analysis/lut-float-nova-gx9.md` §7.7 标为真机通过。

### 上机首测修复：切 LUT 后浮窗自隐藏 → S5L 17³ 大块读取（2026-12-15）

- **上机现象（用户，2026-12-15）**：统一 S5L 版本首测，浮窗内无法正常上下切 LUT，切换一个后浮窗自动隐藏。
- **定位（静态）**：旧 S5L 读取器 17³ 路径每槽 3 次 `fw_fopen` + pass1 256 B 块 CRC + pass2 逐行 68 B
  `fw_fread`（约 380 次小读）。同步切表耗时若超过 `HEARTBEAT_MAX=300`（3 s），100 Hz 键扫描钩子
  `gx9_key_after` 会判定 step 任务失联并清 `g_ldr.flt`（`g_flt_clear_pending=1`），表现即“切一个后浮窗自己隐藏”。
- **修复（worktree `../gx9-nova-gx9` `feat/lut-float`，提交 `3365315`）**：
  - `gx9_s5l.c/.h`：17³ 改为 1 次 open + 一次读取 body（22,596 B）到调用方 scratch（`g_band_buf`，55 KB），
    在 RAM 校验 CRC 并取 729 点；`GX9_S5L_SCRATCH` 400→22,660。33³ 改为大块 CRC + `fw_fseek`/只读 81 个网格行（132 B/行）。
  - `gx9_ldr.c`：S5L 扫描不再先额外 `fw_fopen` 再调 `gx9_s5l_title`（每槽少 1 次 open）；读取完成后重置
    `g_ldr.heartbeat` 再 `gx9_build_graded_lut()`。
  - `tools/test_host.c`：新增 `fw_fseek` host 桩；scratch 改 static。
- **验证/写卡**：构建 `GX9LDR.BIN` **113,404 B / `1c1fb91e…`**；`__bss_end=0x047de3a8`（距 `0x047df000`
  余 **3,160 B**）；`tools/test_host.c`（含 S5L 用例）与 `test_float.c` PASS；56 个 S5L 经新 C 读取器
  `ok=56 fail=0`。备份 `../_backups/_card_pre_s5l_fastread_20261215/`（首测构建 `GX9LDR.BIN 0989925c…`）
  后写 `F:\GX9LDR.BIN`（`1c1fb91e…`），读回一致；`LUTS/` 未动。**真机复测通过（2026-12-15 用户：本轮完全正常）**。

### LUT 上限 64 + 统一 SD 卡 S5L 文件（自带 56 条也转 S5L）+ S5L 加速（2026-12-15）

- **路线**：LUT 统一为 SD 卡文件 `A:\LUTS\1..64.S5L`（总数上限 **64**）；自带 56 条也以 S5L 文件放在 SD 卡中，
  不再依赖 `NOVALUTS.BIN` 的 NLUT 记录（`NOVALUTS.BIN` / `.cube` 仅作无 S5L 文件时的兼容回退）。
  `NOVALUTS.BIN` 的 56 条精选（`g_curated_films[]` 顺序）导出为 `1.S5L..56.S5L`（每张 22,660 B，title=精选名）。
- **代码（worktree `../gx9-nova-gx9` `feat/lut-float`，提交 `3365315`）**：
  - `MAX_LUTS 64`、`MAX_SD_CUBES 64`；`CFG_MAX_LUTS 96` 仅用于保持 `gx9_cfg_t` 卡上布局兼容
    （旧 `GX9CFG.BIN` 仍可读取）。
  - 新增 `gx9_s5l.c/.h`（旧 `nav_lut_s5l.c` 移植：magic/version/flags/CRC 失败关闭，17³/33³ → 9³ 729 点子集）。
  - `gx9_ldr.c`：启动先扫描 `A:\LUTS\1..64.S5L`（优先 `.S5L`，`.cube` 回退），再扫 `A:\CUSTOM1..8.S5L/.CUB`；
    全部归入“我的 LUT / SD LUT”统一列表；内置类别为 0 时 UI 仍显示 ★收藏 + 我的 LUT 两个虚拟标签；
    无 S5L/CUB 文件时才回退旧 GX9LUTS/NLUT 包。
  - `gx9_cube.c/.h`：`gx9_cube_load_hw()` 改为调用方传 2,187 B 临时表（复用 `g_nlut_raw_buf`，删 `g_cube_tmp_table` 省 BSS）；
    `build.sh` 链接 `gx9_s5l.c`；`tools/test_host.c` 新增合成 S5L 测试并修正 Windows host 二进制读。
- **工具（本仓库）**：
  - 新增 `tools/nova_builtin_to_s5l.py`：从 `NOVALUTS.BIN` + `g_curated_films[]` 生成 56 个自带 S5L
    （9³ 节点 bit-exact 映射到 17³ 网格偶节点，奇节点线性插值；逐条回读校验）。
  - `tools/bake_s5l_gx9.py`：`--nova-slots` 支持 64 槽并新增 `--start N`（新 LUT 建议 `--start 57`）。
- **验证**：
  - 构建 PASS：`GX9LDR.BIN` **113,404 B** / `1c1fb91e96f6589a3238755a425dfd054aa41f35eb98621ba63625ce8b048d5b`；
    `__image=0x04758000..0x04773afc`，`__bss=0x04773afc..0x047de3a8`（距 `0x047df000` 余 **3,160 B**、
    距 `0x047e0000` 余 7,256 B）；0 VFP/NEON、无 `__aeabi_*`。
  - `tools/test_host.c`（含 S5L 用例）/`tools/test_float.c` PASS；生成 56 个 S5L 经实际 C 读取器逐条校验
    `ok=56 fail=0`（与原 9³ 表逐字节一致）；真实 33³ cube ↔ 17³ S5L 对拍 maxdiff=1。
- **写卡（2026-12-15，首版）**：备份 `../_backups/_card_pre_s5l_unified_20261215/`（旧 `GX9LDR.BIN`
  `8448c9ae…`、`NOVALUTS.BIN`、`NOVAUI.BIN`、`GX9CFG.BIN` 等）→ 写首版 `F:\GX9LDR.BIN`（`0989925c…`，
  113,372 B）+ `F:\LUTS\1..56.S5L` + `S5L.TXT`；移走 `NOVALUTS.BIN` 与 `GX9BOOT.RUN`（备份内）；读回一致。
  首测后按“S5L 大块读取”修复重建并重写（见本节最上方，`1c1fb91e…`，113,404 B，备份
  `../_backups/_card_pre_s5l_fastread_20261215/`）；卡包快照 `out/card-s5l-unified-20261215/` 已更新为修复版。
- **限制**：仍为单槽缓存（`g_loaded_slot`）；旧 navv 4 槽缓存需再腾 BSS，暂缓。`.cube` 仍作为兜底（较慢）。
  详见 [`docs/analysis/lut-float-nova-gx9.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/lut-float-nova-gx9.md) §7.7。

### 文档与口径同步：底包来源分层、现行架构/项目地图/许可、issue #3 参考（2026-12-15）

- **主页 README 改写为面向用户的说明**：参考 `frxncyyy/nova` 的用户文档结构，按“是什么与亮点 →
  工作原理 → 文件清单与下载 → 快速开始（升级 / 首次安装 / 源码构建）→ 使用说明（LUT 浮窗 / 菜单 /
  自定义 `.cube`）→ 更新与回滚 → 安全与恢复 → FAQ / 已知限制 → 开发者入口 → 致谢与许可”组织；
  加入界面截图（注明来自 xwx v12.0）、下载来源与 SHA-256、完整首次安装 6 步与按键速查；不再以维护者
  状态表 / 日记口吻开头。GitHub 仓库描述同步为 nova-gx9 基座 + LUT 浮窗。
- **底包来源 hash 核对**：`out/packages/nova-gx9/GX9__V15.bin`（`e74d9bc9…`）、`gx9_setpolicy.py`
  （`0b182759…`）、`out/card-nova-gx9-v12/NOVALUTS.BIN`（`bd14acf9…`）与 `hoangphi01/novax9` v0.1.0
  release 同名资产逐字节同 hash（**引导层来自 novax9**）；`GX9LDR.BIN`（`e3e71b60…`，105,868 B）与
  `NOVAUI.BIN`（`209808f1…`）来自 `xwx-maker/nova` `nova-gx9-v12.0`（**应用层**）。写入
  `docs/analysis/nova-gx9.md` §3.1；`docs/status.md`、`docs/operations/nova-gx9-migration.md` 同步。
- **项目地图重写**（`docs/project-map.md`）：收录 6 个相关项目（本体 / 现行基座 `xwx-maker/nova` /
  引导层 `hoangphi01/novax9` / 上游 `frxncyyy/nova` / 参考套件 `LumiMod/Luminol` / 早期参考实现
  `gx9-nova-menu`）；更正 novax9 “从未安装”旧口径；补底包分层、GPLv3 与引用规则；`docs/README.md`、
  `docs/analysis/README.md` 索引同步。
- **架构文档重写**（`docs/architecture.md`）：现行 nova-gx9 三层结构（`GX9__V15.bin` 0x0160 / loader
  `0x047e0000` → `0x04758000` / 12 B GXLD 头 / `gx9-studio` 模块 / `GX9_HUD_SITE 0x047f9e0c` /
  `__bss_end ≤ 0x047df000`）；旧 navv 加载链收进 §8 历史附录。
- **README**：§1 项目关系、§2 底包分层、§3 现行构建/用卡（`../gx9-nova-gx9/gx9-studio/build.sh`；
  卡根 `GX9LDR.BIN`+`NOVAUI.BIN`+`NOVALUTS.BIN`+`LUTS/`，拔电池 30 s，长按 MENU/SET；LUT 浮窗长按
  AF/AE）、§4 已验证能力与已知限制（现行 + 旧线归档）、§6 仓库结构、§7 文档入口与 §8 许可同步。
- **NOTICE**：新增现行基座 `xwx-maker/nova`（MIT + Commons Clause，fork 自 frxncyyy/nova，worktree
  基于 `f99a3c0` + `a01ebb8`/`5570fce`）、引导层 `hoangphi01/novax9`（2026-12-14 起 GPLv3；引导资产
  仅本地 `out/` 留存不随仓库分发）、`angelevil-code/gx9-nova-menu` 出处；Luminol 补下一路线定位。
- **open-issues**：新增“现行路线（nova-gx9 基座）”N1–N6（BSS 余量 664 B、EVF/HDMI 非 1:1 不显示、
  stock LV 退出清理边角、结合 luminol、自动亮度微闪、过缓冲屏 replay 叠加层）；旧 navv 表加归档标题；
  文末记入 novax9 issue #3 外部参考（`https://github.com/FuchaZ/gx9-nova-lab/issues/3`）。
- **旧页归档标注**：`docs/operations/card.md`、`docs/operations/build.md` 与 `docs/analysis/luminol.md`、
  `openvg.md`、`lut-float.md` 顶部加“旧 navv 路线（2026-12-15 归档）/ 状态更新”横幅，指向现行文档。
- **链接与引用修复**：`docs/roadmap.md`、`docs/analysis/lut-float-nova-gx9.md` 指向
  `out/hwlogs/20261215-lut-float-test1/README.md` 的相对路径补足 `../`；`docs/analysis/openvg-gap.md`
  的旧上游引用改为 `.nova-src/developer/src/assets.c`；`python tools/check_docs_links.py` 0 断链。

### navv34 DIAG / navv34b：尾部 stage + 心跳（O19 定位到 `entry` 返回后）

- **navv34 DIAG**（`c582e594…`，261,420 B）：entry 在尾部 RAM `0x047580C0..` 写 stage（1–6）与心跳
  （`+0x30` keyhook wrap、`+0x34` apply probe），下次 entry 的 `canary_prev()` 读进日志
  `cnryc/cnryg/cnryst`。首趟日志 `out/hwlogs/20261215-navv34-diag/`：`when=install
  verdict=QUIET-READY`，`cnryc=1` 为自污染假值（写记录在 `canary_prev()` 之前，读到本趟自己的
  `stage=1`）。本趟实际把 stage 写到 5、`F0=3`、`F4=2`。日志由本趟 quiet 分支写出 → **entry 已完整
  返回 V_QUIET 之前所有步骤**，O19 重启点在 `entry` 返回之后。
- **navv34b**（`1d7b2e50…`，261,420 B，已写卡，`out/card-navv34-diag-20261215/`）：读/写顺序修正
  + quiet 分支 `log_entry()` 后补 `stage=6`；`v4-edits.patch` 重生成（44/18/4/8/3）；FAST=1 构建
  EXIT=0、门禁 0 failed。
- **navv34b 首趟真机**（`out/hwlogs/20261215-navv34b-flight/`）：仍重启（entry 再次到 quiet 分支
  `log_entry()` 后 `return V_QUIET`）；`cnry*` 全零 = **dead record**（`canary_prev()` magic 不符 →
  全零）。原因：上轮流程要求拔电池 ≥ 10 s，尾部 RAM 记录被清（不是"走到 stage0"）。navv34b 自己的
  `stage=6` 与 `F0/F4` 心跳已留在 RAM → 下一步**不拔电池**（软关机/重开机）再飞一趟读取。
  分析见 [`docs/analysis/lut-boot-reboot-2026-12-15.md`] §6。
- **navv34b 第二趟（不拔电池/软关机）**（`out/hwlogs/20261215-navv34b-soft/`）：仍重启
  （`apcalls=4 apwrite=4 apbl=4`、`cnry*` 仍全零）。说明尾部 RAM 记录不跨这次重启/软关机保留
  （RAM 记录方案作废）。下一步：卡上 `NOVAHOLD.CFG` 的 `FLOAT=1`→`FLOAT=0`（O19 二分①，不改镜像），
  待飞：不重启 → 浮窗预读嫌疑；仍重启 → 排除。分析见 §8。
- **FLOAT=0 趟**（`out/hwlogs/20261215-float0-flight/`）：仍重启，`NOVAHOLD.LOG` **0 字节**（之前
  FLOAT=1 都写完 4871 B）→ 死点移到写 LOG 中途，`FLOAT` 改变时序但不修好。写卡 **navv34c
  `a62f35e9…`（261,468 B）**：每个 stage `dbg_stage()` 覆盖写 1 字节到 `a:\NOVADBG.TXT`（卡上
  breadcrumb，跨重启保留）→ 下一趟定位 stage（'4'/'5'/'6'）。分析见 §9。
- **navv34c 趟**（`out/hwlogs/20261215-navv34c-flight/`）：`NOVADBG.TXT = '6'`（1 B）、日志 4871 B
  （`fl=0`、`lutn=12 lutsel=5`、`apcalls=3`）→ entry 走完 stage 1→6 后重启；同一 FLOAT=0 上趟
  0 字节 vs 这趟 4871 B → 死点是**时序竞态**（异步触发）；排除浮窗预读。**navv35 `8b251539…`
  （261,468 B）**：body VMA 从 `0x04770000` 移到 `0x04759000`（`0x04758000..0x04759000` 留给 DIAG；
  CFG 回 `FLOAT=1`），已写卡待飞：不重启 → 地址段假设成立；仍重启 → 排除该段。分析见 §10。
- **navv35 趟**（`out/hwlogs/20261215-navv35-flight/`）：仍重启；`NOVADBG.TXT='4'`、`NOVAHOLD.LOG`
  0 字节 → VMA 移位（`0x04770000→0x04759000`）**不修好**：地址段假说削弱。仍为 entry 中段被异步
  重启（时序竞态）。下一步待用户决定。分析见 §11。
- **外部参考发现**：`xwx-maker/nova` 的 `nova-gx9` 分支（v9.0/v12.0）是 GX9 v1.5 的现成 NOVA 菜单，
  用 hoangphi01/novax9 的持久化 loader（`0x047e0000`）直载 `GX9LDR.BIN` 到 `0x04758000`（12 B GXLD
  头，无自搬运）；O19 很可能是自搬运特有。笔记 [`docs/analysis/nova-gx9.md`]。
- **决定：迁到 nova-gx9 基座**（2026-12-15，用户）：采用现成 `nova-gx9` v12.0 实现，再在其上做
  我们的 LUT 浮窗。已下载并核对 `GX9__V15.bin`（`e74d9bc9…`）、SD 包（`out/card-nova-gx9-v12/`）、
  `gx9_setpolicy.py`；由 12-06 原厂 `GX9F.TXT` 生成 `GX9F_policy1.txt`（policy 0xc00d→0x0001，verify PASS）。
  清单见 [`docs/operations/nova-gx9-migration.md`]。
- **回滚官方 1.5 完成**（`out/hwlogs/20261215-rollback-official/`）：`GX9_official_v155_pver.bin`
  （官方 program 原样 + 包头 `0x0155` + 项目签名，`23001222…`）经 service mode 写项目公钥 → 回放更新；
  只读核对：版本 `0x0151`、`0x8407D030`/`0x03E9F000` 回官方、公钥官方、站点全官方、EEPROM 未变
  （policy `0x0000`）。下一步 nova-gx9 Step B–F。
- **nova-gx9 迁移完成**（2026-12-15 深夜）：官方 1.5 → EEPROM policy 解锁（`ROM BACKUP → SDALL→DSC(FORCE)`；
  卡根三件套 `GX9F/GX9A/GX9U.TXT` 缺 GX9A/GX9U 会报“读取错误请检查此卡”）→ 刷 nova 引导固件
  `GX9__V15.bin`（`0x0160` / Ver 1.6，`e74d9bc9…`）→ 卡根 `GX9LDR.BIN` + `NOVAUI.BIN` + `NOVALUTS.BIN`
  → 拔电池 30 s → 长按 MENU/SET → **NOVA GX9 v12.0 菜单出现、功能测试无 bug**。
  基座 = `xwx-maker/nova` `nova-gx9` 分支 v12.0（loader `0x047e0000` → `0x04758000`）。
- **状态刷新（2026-12-15 深夜）**：`status.md` 加 §0 当前路线（现行基座 nova-gx9 v12.0；后续路线 =
  在其上结合 luminol）；`roadmap.md` 新路线置于 §2（旧 navv 待办标为 §2b 已归档）；`open-issues.md`
  注记旧线归档；`README.md` §2 当前状态改为 nova-gx9。
- **代码工作区**：本仓库加 remote `nova`（`xwx-maker/nova`），fetch `nova/nova-gx9`（`f99a3c0`，v12.0）
  后开 worktree `../gx9-nova-gx9`（分支 `feat/lut-float`，tracking `nova/nova-gx9`）——浮窗改动在那边做，
  本仓库继续做文档/工具/知识库；两边共享同一个 `.git`。
- **LUT 浮窗接入点已定（nova-gx9）**：读完 `gx9_ldr.c`/`gx9_hud.c`/`gx9_ui.c`（@ `f99a3c0`）。
  结论：nova-gx9 不用旧 navv 的 swap 漏斗——`gx9_hud_before()`（`GX9_HUD_SITE`，present 前）写
  `incoming` OSD0/OSD1 叠加层（`0xRRGGBBAA` 带 alpha；半透明 HUD 元素真机已验证）→ 浮窗在 Live View
  分支把卡片带画进 `g_band_buf` 后只 blit 卡片矩形即可，不冻结取景、无需软件混合；custom HUD 开走
  `gx9_paint_custom_hud_target_locked` 带内叠加，stock 走 `gx9_paint_lv_stock_target_locked`
  局部 blit。键位在 `gx9_key_after`（长按唤起、`Fn2` 退出、swallow 到松开）+ `gx9_ldr_step`
  （队列动作、450/250 ms 长按连续）；LUT 数据走 `gx9_apply_lut_slot` / `g_cur_rec.strength`(±10) +
  `gx9_mark_recipe_edited` / `g_ldr.lut_enabled` + `gx9_sync_isp_state`。新增 `gx9_float.c/.h`
  （字体复用 NOVAUI.BIN；不改 hook；状态只占极小 BSS）。全文
  [`docs/analysis/lut-float-nova-gx9.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/lut-float-nova-gx9.md)。
- **LUT 浮窗离线实现（nova-gx9，2026-12-15）**：worktree `../gx9-nova-gx9` `feat/lut-float` 新增
  `gx9_float.c/.h`（8 行×34 px、320×368 @ (52,56)、玻璃 alpha 148、琥珀配色、NOVAUI 字体、0xRRGGBBAA
  波段画布）并接入 `gx9_ldr.c`：custom HUD 带内叠加 + stock LV 仅卡片矩形 blit；长按 AF/AE 唤起
  （短按 replay）、UP/DOWN/拨盘移动（选择即 `gx9_apply_lut_slot`）、LEFT/RIGHT 强度 ±10%、SET 重应用、
  AF/AE 开关、`Fn2` 退出并吞到松开；长按连续 450/250 ms；wake/离屏/watchdog/重入全清理。
  `build.sh` 加 `gx9_float.c`（`-Os`，本机工具链/Python 回退）；新增 `tools/test_float.c` host 测试。
  **构建 PASS**：`GX9LDR.BIN` 112,064 B / `10230b64…`；`__image=0x04758000..0x047735c0`，
  `__bss=0x047735c0..0x047decf8`（距 `0x047df000` 余 776 B / 距 `0x047e0000` 余 4,872 B）；
  0 VFP/NEON、无 `__aeabi_*div`；`test_float` 全 PASS、既有 v12 `test_host` 全 PASS。并行静态审计已核对
  接入点/基线构建/字体，并修正 `flt` 字段追加末尾（保 warm-DRAM 偏移）与 stock 静止取景 12 Hz 重绘兜底。
  **未上机/未写卡**。
  接入点/实现全文 [`docs/analysis/lut-float-nova-gx9.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/lut-float-nova-gx9.md) §7。
- **写卡待飞（2026-12-15）**：用户授权后，卡根 `GX9LDR.BIN` 写入 `10230b64…`（112,064 B）；写前备份
  `../_backups/_card_pre_lut-float_20261215/`；清 `GX9BOOT.RUN`；`NOVAUI.BIN`/`NOVALUTS.BIN`/`GX9CFG.BIN`
  未改；`cmp` 逐字节一致。卡包快照 `out/card-lut-float-20261215/`；写卡记录与上机测试清单
  [`out/hwlogs/20261215-lut-float-cardwrite/README.md`](out/hwlogs/20261215-lut-float-cardwrite/README.md)。
- **LUT 浮窗真机首测 + v2 修复（2026-12-15）**：用户首测 v1（`10230b64…`）：整体符合预期，但 `Fn2` 退出无效
  （仅半按对焦可退出）。分析：实体 Fn2/Q.MENU 还会出现在命令键 group D（`evt+0x44`，raw 布局 `0x80` /
  logical `0x00100000`）或映射为 `GX9_K_DELETE/Q_MENU/PLAY`，旧实现只查 group A `GX9_K_FN2` 并忽略 `btn_del`。
  修复：浮窗内 `btn_del` 与 group D Fn2 候选位均触发关闭并吞四字到松开（`swallow_fn2_until_release` 扩到
  group D）；`SET` 改为应用当前行后 `gx9_close_float_cleanly()` 自动收起。**v2 构建 PASS**：`GX9LDR.BIN`
  112,176 B / `8448c9ae…`；`__image=0x04758000..0x04773630`，`__bss=0x04773630..0x047ded68`
  （距 `0x047df000` 余 664 B / 距 `0x047e0000` 余 4,760 B）；test_float/test_host PASS。已写卡（写前备份 v1
  测试后状态 `_backups/_card_pre_lut-float-fix1_20261215/`；保留 `GX9CFG.BIN`，清 `GX9BOOT.RUN`）；后经真机复核通过（见下条）。
- **LUT 浮窗 v2 真机复核通过（2026-12-15）**：用户确认“测试完毕，完全符合预期”（Fn2/DEL/Q.MENU 退出、
  SET 应用后自动收起、半按快门/唤起/选择/强度/开关/持久化均正常；无残留、不弹相机 Q.MENU）。卡上
  `GX9LDR.BIN` 保持 `8448c9ae…`（112,176 B），测试后 `GX9CFG.BIN` = `28fa6607…`。**LUT 浮窗任务收口**；
  代码提交 `a01ebb8` + `5570fce`；下一路线：在 nova-gx9 上结合 luminol。
  记录 [`out/hwlogs/20261215-lut-float-test1/README.md`](out/hwlogs/20261215-lut-float-test1/README.md) §6。

### navv32/navv33 真机：自搬运无 LUT 通过；加 LUT 文件开机重启（O19，未解）

- **navv32 自搬运（VMA `0x04770000`）+ 无 LUT 文件**：真机通过 —— `when=final
  verdict=HOOKED-THEN-RELEASED frames=29 fframes=28 kh_n=1064`（`out/hwlogs/20261215-navv32-flight/`）。
- **加 LUT 文件**（`NOVALUTS.BIN` / `LUT00..03.S5L` / `NOVAUI.LUT` / `NOVAUI.CFG`）后**开机未按键即重启**：
  navv32 `LUTAPPLY=2`、`LUTAPPLY=0`、navv33 均如此；日志停在 `when=install verdict=QUIET-READY
  lutn=12 lutsel=5`。**navv29 `9bac30be…` + 同一套卡文件正常**（`frames=156 apcalls=689`）。
  已排除：apply 写路径、entry 栈深、语言包、S5L 流式（Unicorn entry 0 次调用）、exFAT。
  证据 `out/hwlogs/20261215-lut-reboot/`；分析 [`docs/analysis/lut-boot-reboot-2026-12-15.md`]。
- **navv33**：`entry` 栈帧 176→160 B（canary 的 5 个局部变量改为 `init_mem()` 后写 `st.cn_*`）；
  镜像 `cda844d5…`（261,372 B）；完整构建 EXIT=0、静态 570/0。仍重启（栈假说否定）。
- **exFAT**：一次 `chkdsk F:` 报“检查卷位图时发现损坏”（O11 类）→ 相机内格式化、重写卡；
  整卡备份 `../_backups/_card_pre_format_20261215/`。

### navv32：自搬运实现（LMA `0x00A13000` → VMA `0x04770000`，待真机）

- 链接脚本 `nova_payload_gx9.ld` 改 LMA/VMA 分离：`.hdr` `0x00A13000`、`.boot` `0x00A13008`
  （110 B）、body VMA `0x04770000`。
- `boot.S`：保存 r0、按 `__body_len`（260,952 B）把 body 拷到 VMA、清 `.bss`、
  `dcache_clean` + `icache_invalidate_all`、恢复 r0 后 `bx entry|1`。
- BSS 压缩：`BAND_H 48→16`（`band_buf` 55,296 B）、`s_s5l_body` 33³ 整表→流式（388 B）；
  `_end=0x047E10C8`，余 61,240 B。
- `check_navv4.py`：LMA/VMA 双基址（phdr 两段 LMA≠VMA、raw 偏移带 body_off、entry 唯一性、
  band_buf 55,296 B）；`v4-edits.patch` 44 hunks。
- Unicorn 测试 shim `test_navv4_reloc.py`：拆 FW 区 code hook 排除 VMA、预拷 body（按
  `__body_len` 截断）、重拍 snap_fw、entry 跳 VMA、cache stub 的 ARM `bx lr` 兜底；11 个测试接入。
- 完整构建 **EXIT=0**：静态 570/0、pages 198/0、navv5 114/0、edit 19/0、gate 37/0 …；
  镜像 **261,372 B / `3f31938d…`**；卡包 `out/card-reloc-20261215/`（navv29 正常卡 CFG）。
- 并行分析新增 `analysis/ram-holes-2026-12-15.md`、`analysis/luminol-gaps-2026-12-15.md`：
  无第二个 ≥512 KiB 独立洞；“插件区会被 GX9.PLG 覆盖”非官方行为（条件可用 C）；
  `addresses.md` §6.0 的 64 KiB 对齐说法已更正（`0x84758000` 是 32 KiB 对齐）。

### 挂载点总表 + 窗口修正 + 自搬运设计（离线）

- 新增 [`docs/analysis/firmware-hooks.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/firmware-hooks.md)：显示/合成、输入、LUT、
  loader、尾部 relay 五类挂载点总表（地址、原始字、模块、触发上下文、证据等级），并给出
  搬到新址后的 BL 距离（全部 <16 MiB，relay 可去）。
- **修正 O18 的搬迁窗口**：`0x04758000..0x04770000` 只有 **96 KiB**（全 FF + 零引用 + Wi-Fi 下
  stub 已验证）；`0x04770000..0x047F0000` 是原生 loader 的**插件预留区**（512 KiB，
  `a:\GX9.PLG` 会覆盖）。原报告的 `0x04758000..0x047E0000`（557 KB）不成立。
- 新增 [`docs/analysis/self-relocation.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/self-relocation.md)：LMA `0x00A13000` /
  VMA 分离、boot 段四步（memcpy → 清 BSS → dcache/icache → 跳 entry）、BSS 压缩账
  （若用插件区需压 ≈195.2 KB 且无余量）、relay 去留与验收判据。
- 新增 `port/gx9/navv4/boot.S`（108 B，LMA `0x00A13008`，已单独汇编验证）；`$TMPDIR` 实验链接
  （VMA `0x04770000`）布局成立，`_end=0x0481FAA8`，超插件区 195,240 B。
- 并行会话 `luminol-groundwork` 正在做洞分析与 luminol 缺口盘点；目标 VMA 待定。

### navv31：O18 canary 探针（`CANARY=1`，只改卡）

- 新增尾部诊断 stub `canary_stub.S`（116 B @ `0x04758040`）：每次 key scan 先调原厂
  `key_scan`，再读 payload 区的四个字（`0x00A13000`、`+8`、`0x00A20000`、`0x00A40000`），
  与 entry 在 Wi-Fi 前记录的 base 比较；读前写 `state=1`、读后清 0，让“读操作本身 fault”
  与“读到被改写的值”可区分。
- 记录在 `0x047580C0`（尾部 FF 区，不在 `.bss`，软关机保留）；下次开机 entry 在
  `init_mem()` 前读，`NOVAHOLD.LOG` 新增 `cnry=/cnryc=/cnryg=/cnryst=/cnryb0=/cnryu0=`。
- **只改卡**：`CANARY=1` 由卡上 CFG 打开，镜像仍由现有 loader 读入；不刷固件、不改 loader、
  不碰 EEPROM。KHSTUB16 旧诊断 stub 留在同一槽时，站点已指向该槽即可安全刷新。
- 判据：`cnryg>0` = 区被数据重写（机制升 A）；`cnryc>0 && cnryg=0` = 区未被覆盖；
  `cnryst=1` = 读本身出错（比覆盖更强）。
- navv31b：bootgate 在 `CANARY=1` 时不再判 repeat——repeat 明确“不写卡”，会把探针记录
  永远挡在 RAM 里；现在每次媒体事件都完整 entry，`canary_prev()` 才能把记录写进日志。
- 离线：完整构建 **EXIT=0**，静态 **569/0**，镜像 **260,940 B / `4280ed97…`**；未上机。

### O18 根因定位：payload 运行区 `0x00A13000` 在 Wi-Fi 后不可安全执行

- 受控真机对照（12 组）把变量收敛到唯一一个：同一条 keyhook 调用链放在 `0x04758040`
  尾部汇编 stub 完全正常；放在 payload C 代码（即使禁用回调、去掉 BSS 访问、保持同栈）
  就卡死/重启。
- 排除：卡/文件系统、loader 读卡、entry 首次运行、keyhook 回调、payload 静态变量、
  relay 地址（`0x04758030` / `0x03E9F0E4`）、额外 16 B 栈与嵌套调用。
- 机制（B 级）：`0x00A13000` 按 UPD 段表选为空洞，只在 service mode 验过；正常/
  Wi-Fi/APU 运行期归属未验证（`memplan.py` U1/U3、`addresses.md` §6.0）。很可能是
  program 运行时 BSS/堆被 Wi-Fi 启动占用/覆盖。
- 修复未实施；路线 A（搬 payload 到 `0x04758000` 尾区，需压 ≈161 KB + 改 loader/重刷）、
  B（Wi-Fi 安全模式）、C（canary 验证）、D（外部 novax9/0x04758000 路线）见
  [`docs/analysis/o18-payload-region.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/o18-payload-region.md)。
- 正常 navv30 镜像 `4e6fd5e9…`；诊断镜像均只作本地证据，不随仓库提交。

### navv30：LDRONCE 诊断

- `entry()` 成功后把 `0x0407D030` 恢复原厂 `bl 0x0407C8EE`（日志 `ldrdis=`）。
  该实验**没有**解决 O18，但排除了“loader 重入”：`ldrdis=1` 后 Wi-Fi 仍崩。

## 2026-12-14

### navv29：冷启动 trailer 重读，O16 闭环

- 现象：冷启动首读后 40 B `GX9S` trailer 不在 RAM（`when=badseal v=1 av=258996 sz=258956`），
  旧代码静默 `return 0`，所以“冷启动唤不起、热重启后才行”。
- 修复：`entry()` 在 `PV_NO_TRAILER && avail == gx[1]+40` 时用 `p_file_read` 重读一次镜像；
  CRC 仍校验整图，仍失败才写 `badseal`。
- 结果：镜像 **259,008 B / `9bac30be…`**，已写卡；真机冷启动长按 AF/AE 即可唤起；
  `test_navv4_gate.py` 加 G7 → 37/0；静态 562/0；完整构建 EXIT=0。
- 证据：[`docs/analysis/navv28-resident-payload.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/navv28-resident-payload.md) ·
  [`out/hwlogs/20261214-navv29-flight/`](out/hwlogs/20261214-navv29-flight)

### navv28 / navv28b：静默载荷常驻 + tick 无关闸门

- 旧闸门把 `p_ticks()` 没倒退当作“同一次上电”，但 tick 字 `0x05ED1BF4` 是可写的普通 RAM 字；
  tick 倒退时闸门 fail-open，在 Wi-Fi 握手中跑完整 entry。
- 新判据：`user[3]` = build id（GXLD size ^ GX9S CRC）+ 存活的静默 `.bss` + 卡上 CFG 未变
  → repeat（不写卡、不 `init_mem`、不碰补丁）；改 CFG / 换镜像 / 拔电池 → 完整 entry。
- navv28b：`nav_reopen()` 在 `install()` 前刷新 tick 派生状态，修“软重启后唤回被 later-boot
  guard 取消”；按住计时在 tick 回退时重定基准。
- 结果：navv28b **258,996 B / `3f280ed2…`**，已写卡；冷启动唤起 ✅，Wi-Fi 复位仍 ❌（O18）。
- 证据：[`docs/analysis/navv28-resident-payload.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/navv28-resident-payload.md) ·
  [`out/hwlogs/20261214-navv28b-flight/`](out/hwlogs/20261214-navv28b-flight)

### A 路线 LUT 浮窗：8 行版式 + 强度档 + 长按

- 浮窗改为 320×368 @ (20,56)，**8 行 × 34 px**；`FGLASS` 调玻璃 alpha（默认 148）。
- 触发键换回 **AF/AE**（`WAKEKEY=0x400`）；修 3 秒自动关闭（看门狗不再作用于 FLOAT/FPROBE）。
- 强度改为 **0–100%、10% 一档（11 档）**，实时重打包；`↑/↓` 与强度键支持长按连续。
- 结果：镜像 **256,336 B / `09e691bd…`**（navv25 代际），真机确认不闪、切换/烧录正常。
- 证据：[`docs/analysis/lut-float.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/lut-float.md)

### B 路线 OpenVG：从“能画”到“可见 + 静态定位”

- `VGCLEAR` 证明 VG 像素到达面板；`VGRECT` 画出第一个 VG 矩形；`VGMIX` 由 CPU 把 back
  搬到 front 后操作者看到色带 → **GX9 不交换缓冲区，back 是死缓冲**。
- 全 VG 状态括号（13 标量 + 4 矩阵 + 2 paint）保存/恢复；`FHOOK` present 前 28 B 跳板 +
  `FDLPROBE` 只读探针（unicorn 20/0）。
- 静态复核：真 `eglQuerySurface` = **`0x847F818C`**（`dpy ∈ {1,2}`）；present 在 flip 后还有
  两次 `0x847F2ED6` blit；AF 框走浮点 2D 引擎，**不是 VG**。
- 证据：[`docs/analysis/openvg.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/openvg.md) ·
  [`docs/analysis/present-hook.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/present-hook.md) ·
  [`docs/analysis/static-analysis.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/static-analysis.md) ·
  [`docs/analysis/flight-fhook.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/flight-fhook.md)

### 测试与文档

- 页面测试债清零：`test_navv4_pages.py` 198/0、`test_navv5_pages.py` 114/0；完整构建 EXIT=0。
- 文档规范化：`docs/` 改为单一入口 + 事实源分层；旧总览与已闭环文档归档；
  `PROGRESS.md` 换成 CHANGELOG + 全文归档；现行文档文件名统一 kebab-case。

## 2026-12-13

### 补丁 0019–0028：UI、LUT、S5L、Fn2

- `0019` Luminol 风 UI；`0020` 864 全宽 + 三级焦点；`0021` LUT 页第一 + 导轨逻辑；
  `0022` 色彩调节组；`0023` 真 L2 行分组 + Luminol 激活。
- `0024` `QUIET` 静默加载 + AFL 长按唤起；`0025` 唤起诊断；`0026` LUT 持久化 + LUT 页两态；
  `0027` S5L 17³ + 4 槽缓存（修切换卡顿）；`0028` Fn2 退出泄漏修复 + 冷启动排障。
- 证据：[`docs/analysis/luminol.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/luminol.md) ·
  [`docs/analysis/lut-float.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/analysis/navv-legacy/lut-float.md) ·
  [`patches/gx9-nova-menu/README.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/legacy/patches/gx9-nova-menu/README.md)

### 菜单内重启白屏闭环（0017）

- 根因：菜单开着关机后，上一趟的 OSD 钩子留到下一次开机，在载荷重新进入前动了显示路径。
- 修复 `f741f9e0`（237,096 B）：`hook_swap` 第一条语句识别新开机并让位；`osd_vis_filter`
  读 tick 字，发现倒退即 disarm。八趟不白屏；flight 18 捕到
  `stale=1 prevopen=1 left=0`。
- 证据：[`docs/analysis/luminol-ui.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/luminol-ui.md)

### 工程与仓库

- 载荷源码从参考实现整体迁入 `port/gx9/`；本仓库成为唯一开发基线。
- `gx9-main` 工作树退休；仓库改名 `gx9-nova-lab`；统一占位符、去掉写死盘符。
- 参考实现降为只读；补丁集 `0001..0028` 保留为历史差异记录。
- 事故复盘定稿：[`docs/operations/postmortem-2026-12-11.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/postmortem-2026-12-11.md)

## 2026-12-12

- 补丁 `0015`：真机三次飞行驱动的修复集（遗留钩子恢复、LUT 选择、keyfilter 组 B、闸门加固）。
- 补丁 `0016`：`rbad` 误报修正 + CFG 超长守卫。
- LUT 可调强度（`f6efe704`）：0/25/50/75/100，实时重打包；`NOVAUI.LUT` 持久化。
- 菜单内重启白屏/花屏：`SETTLE` 对照、显示路径与 buffer 竞争分析；白屏边界收敛。
- 首页语言行只留中文（`c810662e`）；语言包 `??` 根因（字体 `@font` 行）。
- 证据：[`docs/status.md`](docs/status.md) · 归档原文 §54–§69。

## 2026-12-11

- **hookmsg 事故**：把读卡 hook 从 `0x8407D030` 前移到 `0x8407CF9A`，FS 未就绪时读卡 →
  插卡必崩并循环重启。用 `PLAYBACK + Q.MENU` + 官方包救回；恢复开发基线。
  复盘：[`docs/operations/postmortem-2026-12-11.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/postmortem-2026-12-11.md)
- 中文菜单缺笔/方块根因：可变字体字重，不是编码；w300 修复。
- LUT 回放门控；UI 焦点 + `OSDOFF` 真机结果；SMP 跨核 I-cache 修复（12-09 深夜延续）。
- 证据：归档原文 §16–§39。

## 2026-12-10

- 安全闸门 `FUSE` / `SAFE` / `IDGATE` + `GX9S` 自校验移植，默认全开。
- N12 常驻按键钩子：Fn2 退出后 AF/AE 半秒长按可呼出（`reopen=4`）。
- LUT 静态收口：`LUTFLAGS=0x05/0x07`（默认 0x07）、`LUTPROBE`、多表重打包。
- novax9 调研与一次未成功的实机尝试；结论只作参考。
- 证据：归档原文 §7–§15。

## 2026-12-09

- 菜单 + LUT 页闭环；JPEG apply 成功。
- LUT 变蓝根因：`tmp/cube2novaluts.py` 的 Cb/Cr 轴写反。
- AVIO 路径定位；LUTWRITE 实验；SMP 跨核 I-cache 修复（v6）。
- 主动呼出 v7/v8：auto-hide 成功，Fn2 语义有已知问题。
- 证据：归档原文 §1–§26。

## 2026-12-08

- 中文菜单真机成功；`policy=1` + 不重启的操作顺序成立。
- 造包 / 验签链验证；官方更新路径与三键路径的差异确认。
- 证据：[`docs/operations/flash.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/flash-legacy.md) ·
  [`docs/operations/firmware-identity.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/firmware-identity.md)

## 2026-12-06

- 确认两条更新路径：官方回放模式可用；三键维修路径受开机门限制。
- v6 黑屏事故：`PLAYBACK + Q.MENU` + 插卡救回。
- `GX9_stage1` / `auto_stage1` 系列实验：卡钩子、公钥、镜像尾部桩。
- 证据：[`archive/docs/flash/GX9-刷机路径与更正-2026-12-06-full.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/flash/GX9-%E5%88%B7%E6%9C%BA%E8%B7%AF%E5%BE%84%E4%B8%8E%E6%9B%B4%E6%AD%A3-2026-12-06-full.md) ·
  [`archive/v6-black-screen-2026-12-06/`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive/archive/v6-black-screen-2026-12-06)
