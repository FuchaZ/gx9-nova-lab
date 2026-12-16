# gx9工具（v0.1.0 初版）

> **状态：实验性 / 未完善，暂不纳入现行刷入与部署方式。** 本工具尚未在真实 SD 卡上写卡、未连接真实相机验证；
> 当前推荐安装/升级流程见根目录 [`README.md`](../README.md) 与 [`docs/operations/install.md`](../docs/operations/install.md)，
> 只使用手动步骤 + AI 部署提示词；请勿在主力卡上依赖本工具。

**gx9工具** 是 DC-GX9 / GX7 Mark III（`MC282`，官方固件 v1.5 / `0x0151`）NOVA GX9 部署链的
一站式 Windows 程序：图形界面 + 同源命令行，只依赖 Python 3.10+ 标准库（tkinter 仅 GUI 需要）。

它把原本需要手工分步的流程做成一个可运行的整体：

**只读扫卡与状态分流 → 资产哈希校验 → 写前预览与用户确认 → 电脑端备份 → 事务写卡 → 写后读回 →
失败自动回滚 → 首次安装 6 步向导（含 EEPROM 母版备份、解锁版三件套准备）→ 回滚/恢复 →
LUT 烘焙（S5L）→ Windows service 模式 USB（`04DA:2370`）驱动检测与 Zadig 安装编排。**

> 初版状态：**离线实现 + 110 项单元测试（含 6 项 GUI 冒烟）+ 17 项离线自检全部通过**；**未在真实 SD 卡上写卡、未连接真实相机、
> 未执行真实 Zadig 安装**。首次真机使用请先用备用卡按第 10 节验证。

## 1. 适用范围与安全边界

- 仅适用于 **Panasonic Lumix DC-GX9 / GX7 Mark III（`MC282`）官方固件 v1.5（`0x0151`）**；
  切勿用于 GX80 / GX85 / GX7 Mark II（`MC262`）或其他机型。
- 本工具**不做**：不格式化 SD 卡；不删除用户照片；不自动刷写固件/NAND/EEPROM；不连相机发送 USB 命令；
  不复制/执行 S5 助手里的任何程序；不把第三方二进制、固件、LUT 或样张打包进仓库。
- 本工具**不随附二进制**（`GX9__V15.bin`、`GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`、`gx9_setpolicy.py`、
  Zadig 等均由用户自备或从本仓库本地 `out/` 取用）；只记录 SHA-256 锚点。
- 三件套 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT` 是每台机身唯一的 EEPROM 校准数据：工具只在本机电脑与 SD 卡之间
  复制、只记录文件名/大小/SHA-256，**日志与界面绝不显示其内容**，不会上传，**绝不能外传或使用别人的备份**。
- 危险相机操作（工程菜单 `ROM BACKUP → SD→DSC` 写回 EEPROM、按住回放键 ▶ 刷写引导固件）**只给步骤与完成判据**，
  必须由用户在相机上手动完成；工具没有任何自动刷写路径。

## 2. 快速开始

要求：Windows 10/11 + Python 3.10+（GUI 需标准库 tkinter，通常自带）。无需 pip 安装任何包。

```bash
# 图形界面（无子命令默认 GUI；标题为“gx9工具”）
python gx9-tool/gx9_tool.py

# 离线自检（不会碰真实 SD 卡、相机、驱动安装或网络）
python gx9-tool/gx9_tool.py selftest

# 查看帮助 / 各子命令
python gx9-tool/gx9_tool.py --help
```

在 `gx9-tool/` 目录下运行也可以（`cd gx9-tool && python gx9_tool.py ...`）。

### 界面布局（v0.1.0 卡片式）

- 顶部：大标题「gx9工具」+ 版本副标题；一行主导航按钮：**电脑端自检 / 更新 SD 卡 / 首次安装准备 / 回滚与恢复 / USB 驱动 / 使用说明**。
- 导航下方固定一行「目标存储卡」：长下拉框 + 「查找存储卡」按钮，显示盘符、卷标、文件系统、剩余容量与序列号，选卡后自动只读检查 SD 卡。
- 页面采用卡片式流程布局：状态卡（程序版本 / 文件检查 / 目标 SD 卡 / 最近备份）、全宽主按钮、5 个写卡步骤卡（读取 SD 卡 → 检查文件 → 确认改动 → 备份并写入 → 核对结果）、首次安装 6 步卡片与详细步骤说明。
- 底部常驻「操作日志」面板（可拖动上方分隔条调整高度），带「打开备份 / 查看日志 / 复制日志」按钮、目标卡状态行，最底为状态栏与进度条。
- 文案面向普通用户：不显示“哈希锚点/事务/槽位/冻结运行”等内部术语；主界面文件列表只显示“已核对 / 未找到 / 不是已知版本”等状态，完整路径与校验值放在「修改文件…」对话框里。

### 单文件 exe

已构建两个单文件 Windows exe（x64，无 Python 环境也可运行；本地产物不入库）：

- **`gx9-tool/dist/gx9工具.exe`** —— **无控制台 GUI 版**（PE 子系统 Windows GUI）：双击只打开界面，没有黑色命令行窗口；
- **`gx9-tool/dist/gx9工具-cli.exe`** —— **控制台 CLI 版**：命令行使用（与源码 `gx9_tool.py` 等价）。

- 内嵌 Python 运行时、tkinter 与 `tools/bake_s5l_gx9.py`，LUT 烘焙无需外部 Python；
- **不内嵌**固件/UI/LUT/驱动等资产：exe 位于仓库 `gx9-tool/dist/` 时会向上自动找到仓库 `out/`
  （或 `--assets-dir` / `--ui` / `--luts-dir` 指定；移动 exe 到别处可设 `GX9TOOL_REPO_ROOT`）；
  policy 脚本与 Zadig 仍由用户自备；
- `gx9工具.exe` 双击无参数启动 GUI（无控制台黑框）；带参数调用也能运行命令行，但命令行请优先使用 `gx9工具-cli.exe`；
- 命令行：`gx9工具-cli.exe --help`、`gx9工具-cli.exe selftest`、`gx9工具-cli.exe scan`；
- 修改源码后重建：`python gx9-tool/build_exe.py`（同时产出以上两个 exe；加 `--no-cli` 只构建无控制台 GUI 版；需要 `python -m pip install pyinstaller`）。

```bash
python gx9-tool/build_exe.py      # → dist/gx9工具.exe（无控制台 GUI）+ dist/gx9工具-cli.exe（控制台 CLI）
```

当前构建（2026-12-15）：
- `gx9工具.exe`（无控制台 GUI，PE 子系统 Windows GUI）：13,282,992 B / SHA-256 `a2afa0819cdd602bd785777e9a78583f87c7c0738286de2836e63009a892a29b`
- `gx9工具-cli.exe`（控制台 CLI）：13,286,244 B / SHA-256 `d09abe84a5da686d45728dc43e9aea70f58b3efd754b52a62941a89fd04de68d`

### 常用命令行（与 GUI 同源）

所有会写卡的子命令**默认只做只读预览**；确认清单后加 `--apply --confirm-word GX9` 才会真正写卡：

```bash
# 只读：列出可移动磁盘 / 扫描某张卡（只读）
python gx9-tool/gx9_tool.py scan
python gx9-tool/gx9_tool.py scan --drive F:

# 只读体检：扫卡 + 校验资产（默认自动探测仓库本地 out/ 下的资产，可显式指定）
python gx9-tool/gx9_tool.py check --drive F:
python gx9-tool/gx9_tool.py verify-assets --json

# 升级 / 写运行卡：先预览，再写卡
python gx9-tool/gx9_tool.py upgrade --drive F:
python gx9-tool/gx9_tool.py upgrade --drive F: --apply --confirm-word GX9

# 指定统一资产目录（GX9LDR.BIN / NOVAUI.BIN / 可选 NOVALUTS.BIN / 可选 LUTS/）
python gx9-tool/gx9_tool.py upgrade --drive F: \
  --assets-dir out/card-s5l-unified-20261215 \
  --ui out/card-nova-gx9-v12/NOVAUI.BIN

# 只清理旧 navv 文件（GX9CFG.BIN、LUTS/ 保留）
python gx9-tool/gx9_tool.py clean-legacy --drive F: --apply --confirm-word GX9

# LUT：烘到本地目录（不写卡）/ 烘到卡 LUTS/1..64.S5L
python gx9-tool/gx9_tool.py bake-lut --input cubes/ --out out-luts/
python gx9-tool/gx9_tool.py write-luts --drive F: --input cubes/ --apply --confirm-word GX9
python gx9-tool/gx9_tool.py write-luts --drive F: --luts-dir out/card-s5l-unified-20261215/LUTS

# 从电脑备份恢复（默认最近一次；先预览）
python gx9-tool/gx9_tool.py restore-last --drive F:
python gx9-tool/gx9_tool.py restore-last --drive F: --apply --confirm-word GX9

# 首次安装 6 步交互向导（文件准备 + 校验 + 检查点）
python gx9-tool/gx9_tool.py first-install --drive F:
python gx9-tool/gx9_tool.py first-install --status

# 回滚指引 / 准备原厂写回三件套 / 准备官方固件回滚包（都不自动刷写）
python gx9-tool/gx9_tool.py rollback
python gx9-tool/gx9_tool.py rollback --action prepare-trio --drive F: --master-dir <你的母版目录>

# USB service 模式驱动：只读检测 / 启动本地 Zadig 编排（默认只预览）
python gx9-tool/gx9_tool.py usb-status
python gx9-tool/gx9_tool.py driver-install --zadig tools/zadig/zadig.exe
python gx9-tool/gx9_tool.py driver-install --zadig tools/zadig/zadig.exe --apply --confirm-word GX9
```

日志默认写入 `%LOCALAPPDATA%\gx9tool\logs\`，备份默认写入 `%LOCALAPPDATA%\gx9tool\backups\`
（可用 `--backup-root` / `--log-dir` 或环境变量 `GX9TOOL_BACKUP_ROOT`、`GX9TOOL_DATA_DIR` 覆盖），不写进仓库。

## 3. 覆盖的流程

| 流程 | 工具做什么 | 用户要做什么 |
|---|---|---|
| **状态检测/分流** | 只读扫描卡根与 `LUTS/`，识别：已安装（升级）、空卡/首次安装、EEPROM 步骤卡（三件套齐全/不完整）、固件包残留（引导/官方/未知哈希）、旧 navv 残留、未完成事务标记、未知 `GX9LDR.BIN` 构建 | 选卡、看结论 |
| **资产校验** | 按锚点表校验 `GX9LDR.BIN`（多构建）、`NOVAUI.BIN`、`NOVALUTS.BIN`、`GX9__V15.bin`、policy 脚本；显示实际大小/SHA-256；未知哈希默认拒绝写卡，需显式二次确认 | 提供资产路径，核对结果 |
| **升级 / 写运行卡** | 预览每个文件的新增/替换/删除、大小、哈希与旧文件哈希；备份将被覆盖/删除的卡文件与 `GX9CFG.BIN`；事务写入；全量读回校验；失败自动回滚 | 核对清单、输入确认词 `GX9`；写后拔电池约 30 秒冷启动 |
| **清理旧 navv** | 备份并删除 `NOVAHOLD.CFG`、`NOVAHOLD.LOG`、`NOVALANG.BIN`、`NOVAUI.CFG`、`NOVAUI.LUT`、`GX9BOOT.RUN`、`NOVADBG.TXT`；保留 `GX9CFG.BIN`、`LUTS/` | 确认清理 |
| **自定义 LUT（S5L）** | 调用 `tools/bake_s5l_gx9.py --nova-slots --size 17/33`（自动探测 `--start` 与 1..64 槽）；校验 S5L1 头/版本/flags/CRC32；自动选连续空闲槽（槽位 1..64 全部给自定义 LUT，从 1 起找空位）；冲突需显式允许覆盖；重建 `LUTS/S5L.TXT` 清单；事务写卡 | 选 `.cube` 目录或预烘焙 `LUTS/` 目录、确认 |
| **预烘焙 LUTS 写入** | 升级时可选写入预烘焙的 `LUTS/1..64.S5L` + 清单（`--luts-dir` / GUI 自动探测；纯自定义构建没有自带 56 条，需自己准备/烘焙）；内容一致的槽位自动跳过；内容不同需显式允许覆盖 | 确认清单 |
| **首次安装 6 步向导** | 第 2 步把卡根三件套备份到电脑母版目录（记录哈希）；第 3 步调用你的 policy 脚本校验原厂 policy=0 → 生成解锁版候选（policy→1，只改 1 字节）→ 事务写卡根三件套；第 4/5 步给步骤与判据，用户确认后工具可代删三件套/固件包；第 5 步校验引导固件 `e74d9bc9…` 并写卡；第 6 步写运行卡；全程保存检查点 | **相机上**：备份 EEPROM、工程菜单 SD→DSC 写回、按住回放键 ▶ 刷写 Ver. 1.6（约 2 分钟）、拔电池冷启动、长按 `MENU/SET` / `AF/AE` 验证 |
| **回滚 / 恢复** | 从最近/指定事务备份恢复（校验备份清单 SHA-256、卷身份、卡当前状态；不允许覆盖后续改动）；准备原厂写回三件套（可核对 policy=0x00，拒绝解锁版母版）；准备官方 v1.5 固件回滚包（校验 `c08354c9…`）；给出 A/B/C 分级回滚指引 | 相机工程菜单 SD→DSC 写回原厂、回放键刷官方固件；异常时按 `docs/operations/recovery.md` 操作 |
| **USB 驱动编排** | 只读 PnP 检测 `04DA:2370` 与 WinUSB 绑定（8 类状态 + 人话下一步）；查找/校验本地 Zadig（路径+来源+SHA-256）；可选从 https 来源按 SHA-256 下载到用户缓存；确认后启动本地 Zadig 并轮询 PnP 直到 `ready` 或超时 | 在 Zadig 窗口里选 `04DA:2370` → `WinUSB` → Install/Replace Driver |

> 主流程（升级/首次安装/写运行卡）**不需要** USB 驱动或连接相机；只有仓库 `usb/` 的 service mode 只读核对工具需要 `04DA:2370`。

## 4. 目录结构

```
gx9-tool/
├─ README.md                    # 本文件（显示名称：gx9工具）
├─ gx9_tool.py                  # 入口：无子命令启动 GUI，有子命令走 CLI
├─ zadig_sources.example.json   # 可选的 Zadig 下载来源清单模板（不含真实 URL/哈希）
├─ .gitignore
└─ gx9tool/
   ├─ __init__.py               # 名称/版本/目标机型固件常量
   ├─ errors.py                 # Gx9ToolError / SafetyError / ConfirmationError / ExternalToolError
   ├─ logutil.py                # 脱敏日志、默认目录、日志器
   ├─ assets.py                 # 资产锚点表 + SHA-256 / 大小校验
   ├─ winvol.py                 # Windows 卷探测（可移动盘 / FAT32|exFAT / 本地固定盘检查）
   ├─ card.py                   # 白名单/路径安全、卷身份、预览计划、事务写卡、回滚、恢复
   ├─ scan.py                   # 只读扫卡 + 状态分流 + 推荐动作
   ├─ policy.py                 # 包装外部 gx9_setpolicy.py（只调用、只输出摘要）
   ├─ lut.py                    # 调用 tools/bake_s5l_gx9.py + S5L1 校验 + 槽位/清单
   ├─ usb_driver.py             # 04DA:2370 PnP 检测 + Zadig 发现/下载校验/安装编排
   ├─ guide.py                  # 首次安装 6 步状态机、母版备份、三件套/固件准备、回滚指引
   ├─ service.py                # 高层编排（CLI/GUI 共用）
   ├─ cli.py                    # argparse 子命令
   ├─ gui.py                    # tkinter 卡片式界面（6 个主页面 + 3 个次级标签）
   ├─ selftest.py               # 离线自检（临时目录假卷）
   └─ tests/                    # 单元测试（unittest；110 项）
```

## 5. 资产锚点表（只记录哈希，不随工具分发二进制）

以 `gx9tool/assets.py` 为准；已知构建更新时在此增补锚点。**不在表内的 `GX9LDR.BIN` 默认拒绝写卡**，
需显式允许（CLI `--allow-unknown-runtime`；GUI 二次确认）并展示实际 SHA-256。

| 资产 | 大小 | SHA-256 | 说明 |
|---|---:|---|---|
| `GX9LDR.BIN` | 109,884 B | `355bb137cf51589a68ec117d344a132dc36b2bb1b8147436dadae279d38f2a45` | v14.1 基座移植构建（`feat/custom-lut-only`，**真机验证通过 2026-12-16**）：合并上游 v14.1（极简 HUD / 测光 / 水平仪补丁 / Q.MENU；Fn1 首页预览不移植），保留 LUT 浮窗 v2 + 纯自定义 LUT + 2-bit/UTF-8 + 水印中文回退；**不需要** `NOVALUTS.BIN` |
| `GX9LDR.BIN` | 106,592 B | `c55b8ddddd818b2f3c76a21e5336bb358c28ebf5f9655ee42515703ad2f6cbcd` | 纯自定义 LUT + 浮窗/HUD 2-bit 字库与 UTF-8 修复 + 水印中文回退构建（`feat/custom-lut-only`，真机验证通过 2026-12-16；v12.0 基座）；**不需要** `NOVALUTS.BIN`；`LUTS/1..64` 全为自定义 LUT；配 `NOVAUI_M.BIN`（601 汉字） |
| `GX9LDR.BIN` | 106,256 B | `985690ae27bf4546babb3e89494f17abd5cba535c0859610ef4973fdd5bb2248` | 纯自定义 LUT + 浮窗/HUD 2-bit 字库与 UTF-8 修复构建（`feat/custom-lut-only`，真机验证通过 2026-12-16；水印仍为 Futura ASCII，已被 `c55b8ddd…` 取代） |
| `GX9LDR.BIN` | 105,108 B | `b8af53c414840fe10f7188165b772b36e76b7b661d5c15b9babb31e1ec192b2c` | 纯自定义 LUT 模型构建（旧；浮窗不支持 2-bit/UTF-8，已被 `985690ae…` 取代） |
| `GX9LDR.BIN` | 113,404 B | `1c1fb91e96f6589a3238755a425dfd054aa41f35eb98621ba63625ce8b048d5b` | 统一 S5L LUT 模型 + 17³ 大块读取修复（已真机验证 2026-12-15；已被纯自定义构建取代）；**不需要** `NOVALUTS.BIN` |
| `GX9LDR.BIN` | 113,372 B | `0989925cc38fd0a49a804d6e03707c51fa7f9c52ffe009cc57ceb8ccb239d261` | 统一 S5L 初版（首测浮窗切表后自隐藏，已被 `1c1fb91e…` 取代）；不需要 `NOVALUTS.BIN` |
| `GX9LDR.BIN` | 112,176 B | `8448c9ae5fbaaa18958f1adc3b53d6cf4e6e8ace93f5620df5c33bdadd693060` | LUT 浮窗 v2（真机验证通过）；需要 `NOVALUTS.BIN` |
| `GX9LDR.BIN` | 113,356 B | `0092f0b0282bbe1996c80d94b70fd7e86a0fa000e77bf57305b21ad59ec6bd53` | LUT 浮窗 v2 + 旧 16 槽 S5L 离线构建；需要 `NOVALUTS.BIN` |
| `GX9LDR.BIN` | 105,868 B | `e3e71b60755095c5ef973d3c1f7265957f01b108436d02e90b148ecd9393b5fb` | NOVA GX9 v12.0 基础版；需要 `NOVALUTS.BIN` |
| `NOVAUI.BIN` | 254,326 B | `fbc83da59640c3ea04a3b99011102b31090c277ae18793c301a2a39fe6277427` | UI 资源精简版 M（C + 全部汉字改 MiSans-Medium + 324 常用字，三套字体各 601 汉字；含 LUT 标题缺字 丽塔宝炮；纯自定义 LUT 构建用，配 `c55b8ddd…`，真机验证通过 2026-12-16） |
| `NOVAUI.BIN` | 252,979 B | `c0cd1728ea083137044ced63075be521732214fa564fc4ddf40c9a4a051dc89e` | UI 资源精简版 M（597 汉字，旧；真机验证通过 2026-12-16，已被 `fbc83da5…` 取代，保留回退） |
| `NOVAUI.BIN` | 137,190 B | `6b6ae4149633706681987ae6697e17cd16f44bc750451806a50c2af6d2c58e23` | UI 资源精简版 C（A/B/C 三级中间版：A 去 12 罐 268,448 B、B +2-bit 字体 162,125 B、C +裁未用字形 137,190 B；保留回退） |
| `NOVAUI.BIN` | 321,924 B | `209808f15dab64291e34d51b4118f3987b35646f75873556fa4a70497a7849eb` | UI 资源原版（13 罐 + 4-bit 字体；仍可用） |
| `NOVALUTS.BIN` | 721,120 B | `bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8` | 内置 LUT 库；统一 S5L 模型下仅回退（可省略） |
| `GX9__V15.bin` | 102,538,240 B | `e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918` | 修改版持久化引导固件（Ver 1.6 / `0x0160`），首次安装步骤 5 |
| `GX9__V15.bin` | 102,538,240 B | `c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801` | 松下官方固件 v1.5（回滚原厂用） |
| `gx9_setpolicy.py` | 15,743 B | `0b182759bd1b56296fb77695715e70f9758ee7815784e357d936162028ed7f72` | novax9 v0.1.0 release 参考哈希；用户自备其他版本时只显示实际 SHA-256 |

默认资产探测（GUI 启动时自动填入存在的路径）：统一卡包 `out/card-s5l-unified-20261215/`（`GX9LDR.BIN` + `LUTS/`）、
`out/card-nova-gx9-v12/NOVAUI.BIN` / `NOVALUTS.BIN`、`out/packages/nova-gx9/GX9__V15.bin`、
`firmware/GX9__V15.bin`、兄弟工作树 `../gx9-nova-gx9/gx9-studio/gx9_setpolicy.py`。

## 6. 写卡事务与安全护栏

- **卷护栏**：只接受 D:–Z: 的可移动磁盘（`GetDriveTypeW == DRIVE_REMOVABLE`）且 FAT32/exFAT；拒绝固定盘/系统盘/网络盘。
- **卷身份绑定**：盘符/卷标/文件系统/卷序列号/总容量在写前、每次替换或删除前、读回前复核；变化即中止并回滚。
- **白名单路径**：只允许 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`、`GX9__V15.bin`、`GX9F/A/U.TXT`、
  `LUTS/1..64.S5L`、`LUTS/S5L.TXT`；删除仅限旧 navv 名单、三件套、`GX9__V15.bin`、LUT 槽位/清单；拒绝 `..`、绝对路径、
  Windows 保留名、非法字符、符号链接/junction/重解析点。
- **电脑端备份**：写前把将被覆盖/删除的卡文件与 `GX9CFG.BIN` 复制到本地固定磁盘（默认 `%LOCALAPPDATA%\gx9tool\backups\<UTC>_<卷序列号>\`），
  写 `transaction.json` + `transaction.sha256`（逐项记录 before 哈希）；备份目录不允许放在目标卡内或与卡同盘符。
- **事务过程**：卡根标记 `GX9TOOL.TMP` → 暂存目录 `GX9TMP`（逐文件 SHA-256 校验）→ 逐项替换/删除（每次前复核卷身份）→
  全量读回（写入文件哈希、删除项不存在、未计划改动的卡根/`LUTS` 文件未变）→ 成功后清理标记与暂存。
- **失败处理**：任何一步失败自动从电脑备份回滚（先暂存再替换，校验回滚后快照与写前一致）；回滚成功则清理标记并记录
  `result.json`；回滚失败则保留标记、暂存与备份，提示“不要插回相机，使用恢复功能”。
- **恢复**：校验备份 `transaction.json` 的 SHA-256、卷身份；无未完成标记时要求卡当前内容等于那次事务完成后状态（防止覆盖后续改动）；
  已是写卡前状态则幂等返回 noop；恢复本身也走完整事务（先备份当前卡、写后读回、失败回滚）。
- **未知构建**：`GX9LDR.BIN` 不在锚点表时默认拒绝；显式允许后才写入并显示实际 SHA-256。`NOVAUI.BIN` 必须命中锚点。
- **确认**：CLI 写卡需 `--apply --confirm-word GX9`（交互终端也可手输）；GUI 弹预览对话框，必须勾选核对项并输入 `GX9`。
- **日志脱敏**：只记文件名/大小/哈希/阶段/结果；Windows 用户名路径替换为 `<user>`；任何 EEPROM `Hxxxx` 数据行替换为
  `[EEPROM 数据行已脱敏]`；policy 脚本输出只保留 `policy` / `verify` / `VERDICT` 等摘要行，不记录原文件内容或完整路径。
- **不做的事**：不格式化卡；不删除用户照片；不自动写 EEPROM/刷固件；不联网（除非用户显式触发驱动下载）；不执行 S5 助手程序。

## 7. Windows service 模式 USB 驱动自动化（`04DA:2370`）

相关文件：`gx9tool/usb_driver.py`、GUI“USB 驱动”页、CLI `usb-status` / `driver-install` / `driver-download`。

- **检测（只读）**：用 Windows PowerShell `Get-PnpDevice -PresentOnly` 查询 `VID_04DA&PID_2370` 的 `Status` /
  `ProblemCode` / `Service`（不返回/不记录 InstanceId 或序列号），归为：
  `ready`（WinUSB 已绑定且 Status OK）、`missing_driver`（如 ProblemCode 28 / 无驱动服务）、`other_driver`（如 `usbccgp` 复合驱动，提示不要盲目替换）、
  `device_error`、`absent`、`multiple`、`unknown`、`unsupported`。每类给出人话说明与下一步。
- **设备进入方式（service mode）**：关机拔电池 ≥10 秒 → 装回电池，按住 **右方向键（WB/→）+ 回放键（▶）+ AF/AE LOCK** 不放，再拨电源开关开机（service mode，约 4 分钟自动关机）；
  正常 P 模式枚举为 `04DA:2372`。本工具不发送任何 USB 命令/不猜造 S5 地址或 opcode。
- **Zadig 来源（不纳入仓库）**：优先级 = 显式 `--zadig`/界面路径 → 环境变量 `GX9TOOL_ZADIG` → 项目本地
  `tools/zadig/zadig.exe`（已被 `.gitignore` 排除）→ 用户缓存 `%LOCALAPPDATA%\gx9tool\drivers\zadig.exe`。
  启动前必须展示路径、来源、大小与 **实际 SHA-256**，并由用户确认（可选 `--expected-sha256` 强制匹配）。
- **下载（可选、可校验）**：`driver-download --manifest zadig_sources.json` 或 `--url https://... --sha256 <64 hex>`；
  只接受 https、流式计算 SHA-256、校验大小上限与期望哈希，**不匹配即丢弃**；下载到用户缓存，不写仓库。仓库只提供
  `zadig_sources.example.json` 模板，**不内置任何未核实的 URL 或哈希**。
- **安装编排**：仅当状态为 `missing_driver` 且用户确认后，工具启动上面校验过的本地 Zadig（不猜用未经验证的命令行开关，
  不做静默安装），提示用户在 Zadig 窗口：`Options → List All Devices` → 选择 `04DA:2370`（不要选错设备）→ 目标驱动 `WinUSB`
  → `Install/Replace Driver`；工具每 2 秒轮询 PnP 状态直到 `ready` 或超时（默认 180 秒）。
- **`gx9service.inf`**：仓库本地 `tools/zadig/gx9service.inf`（inbox WinUSB INF）只做存在性提示；初版**不自动**调用
  `pnputil`/`devcon` 安装（未验证、且签名/权限行为因系统而异），留待用户拍板与真机验证。

## 8. 测试与自检

```bash
# 单元测试（110 项；约 32 秒；只用系统临时目录 + 假卷，不碰真实 SD 卡/相机/驱动）
cd gx9-tool
python -m unittest discover -s gx9tool/tests -t . -v

# 离线自检（临时目录假卷：扫描 → 护栏 → 升级 → 备份/读回 → 恢复 → LUT 烘焙写卡 → USB 分类 → 向导状态）
python gx9_tool.py selftest
```

本机结果（2026-12-15）：

- `Ran 110 tests ... OK (skipped=1)`：跳过项为“环境无法创建符号链接”的重解析点用例（其余用例覆盖白名单、卷护栏、
  预览/提交/读回、模拟中途失败回滚、读回失败回滚、卷身份变化中止、恢复幂等/外卡拒绝/清单篡改拒绝、扫描分流、
  S5L 烘焙与 CRC 校验、槽位冲突与覆盖、真实 policy 脚本（合成 dump 0x0000→0x0001，只改 ≤4 字节）、
  驱动状态分类/下载哈希/启动轮询编排、向导母版备份与三件套/固件准备、CLI 子进程测试）。
- `python gx9_tool.py selftest`：17 项全部 PASS。
- GUI 冒烟（6 项）：withdraw 模式初始化 6 个主页面 / 3 个次级标签 / 6 张向导卡片 / 5 个步骤状态，验证页面与子标签切换、指引选择、状态更新与资产摘要；另用真实窗口截图逐页核对了排版与文案（未做自动化鼠标点击测试）。
- 只读实机检查：`usb-status` 在本机真实 PowerShell 下返回 `absent` 并正确列出本地 `tools/zadig/zadig.exe` 的路径/哈希；
  `scan` 无参数只读列出可移动盘。

## 9. 未覆盖 / 已知限制（初版）

- **未真机写卡**：没有对真实 SD 卡执行写卡/恢复，也没有在真实相机上验证冷启动后的菜单/浮窗（由用户执行，见第 10 节）。
- **未运行真实 Zadig 安装**：`install_driver_via_zadig` 的真实启动/轮询只在注入假 launcher/probe 下测试；
  真实相机 service mode 枚举与 WinUSB 绑定后的状态检测需真机验证。Zadig 无可验证 CLI 开关，故不做静默安装。
- **不内置下载源**：没有内置任何 Zadig URL/哈希；`zadig_sources.example.json` 需要用户填写自己核验过的来源。
- **不自动调用 `gx9service.inf` / `pnputil`**：只提示文件存在。
- **不做自动刷机/写 EEPROM**：首次安装步骤 4（SD→DSC 写回）与步骤 5（回放键刷写）只有步骤、检查点与完成判据；
  步骤 3 的解锁版候选与三件套写卡由工具完成（需确认、先备份、写后读回），但写回相机必须用户手动操作。
- **不连相机**：`usb/` 的只读核对工具未接入主流程；本工具不发送任何 USB 命令。
- **`.vlt` 不支持**：烘焙脚本当前只接受 `.cube`；目录含 `.vlt` 会明确报错，需要先转 `.cube`。
- **LUT 槽位**：`--nova-slots` 支持 1..64（自动探测脚本是否有 `--start`；旧脚本不支持追加槽）；槽位冲突必须显式
  `--overwrite`/`--overwrite-luts`；空卡/已有 LUT 时默认从空闲槽开始，不自动替换已有 LUT。
- **恢复后的空 `LUTS/` 目录**：若恢复删除了所有 LUT 文件，可能留下空 `LUTS/` 目录（无害，相机忽略空目录）；不自动删目录。
- **GUI**：已做 withdraw 冒烟测试与真实窗口截图核对；未做自动化鼠标点击测试（确认框、写卡等交互仍建议真机走一遍）。
- **打包**：支持 PyInstaller onefile 打包（`python gx9-tool/build_exe.py` → 无控制台 GUI 版 `dist/gx9工具.exe` + 控制台 CLI 版 `dist/gx9工具-cli.exe`；
  内嵌 Python/tkinter 与 `bake_s5l_gx9.py`，不内嵌固件/UI/LUT/驱动资产）。Windows 10/11 x64 本地构建验证
  `--help`/`scan`/`selftest` 通过；未在其它 Windows 版本或杀软环境验证。源码运行仍需 Python 3.10+。
- **未知构建判定**：未知 `GX9LDR.BIN` 无法判断是否需要 `NOVALUTS.BIN`，工具给警告而非强制；`NOVAUI.BIN` 始终必须命中锚点。
- **并行维护的锚点**：`docs/` 与 `out/` 正在其他会话更新；若出现新的构建哈希，需在 `gx9tool/assets.py` 增补锚点
  （否则默认拒绝写入，可显式允许未知构建）。

## 10. 需要用户拍板 / 真机验证的事项

1. **备用卡真机验收（优先）**：在备用 SD 卡上用 GUI 走一遍：选卡 → 只读扫描 → 预览升级（确认清单、备份目录、哈希）→
   输入 `GX9` 写卡 → 读回成功 → 插相机拔电池约 30 秒冷启动 → 长按 `MENU/SET` / `AF/AE` 验证；
   然后试一次“恢复到最近一次写卡前”，确认旧文件逐字节还原。确认无误后再用于日常卡。
2. **首次安装真机验收（高风险，可选）**：在已备份 EEPROM 母版的机身上走 6 步向导：备份三件套 → 生成解锁版并写卡 →
   相机工程菜单 SD→DSC 写回 → 删除三件套 → 写引导固件 → 相机回放键刷写 Ver. 1.6 → 写运行卡。
   每一步都以相机屏幕/菜单实际状态为准（不要仅凭“是否还弹更新”判断成功）。
3. **USB 驱动**：是否启用 Zadig 安装编排（先在真机 service mode 下确认 `04DA:2370` 检测与 Zadig 启动/轮询）；
   是否需要提供你信任的 Zadig 来源 URL + SHA-256 写入 `zadig_sources.json`；是否要尝试把 `gx9service.inf`
   做成 `pnputil` 自动安装（初版未实现，涉及驱动签名/管理员权限，需单独验证）。
4. **锚点策略**：当前锚点包含 v14.1 基座移植构建 `355bb137…`（109,884 B，真机验证通过）、纯自定义 LUT 构建 `c55b8ddd…`（106,592 B，浮窗/HUD 字体修复 + 水印中文回退，真机验证）、`985690ae…`（106,256 B，浮窗/HUD 字体修复）与旧 `b8af53c4…`（105,108 B）、统一 S5L 的 `1c1fb91e…`、`0989925c…`；
   是否保留旧构建锚点、是否把后续新构建纳入（以及是否要求列表之外的一律拒绝——当前已如此）。
5. **默认路径与打包**：是否接受 `%LOCALAPPDATA%\gx9tool\{logs,backups,drivers}` 默认目录；是否需要打包 exe 以便
   分发给没有 Python 的用户（初版按仓库风格只提供 Python 源码运行）。
6. **policy 脚本来源**：默认会尝试兄弟工作树 `../gx9-nova-gx9/gx9-studio/gx9_setpolicy.py`；是否需要固定使用
   novax9 v0.1.0 release 的 `0b182759…` 版本（当前只展示 SHA-256 并允许任意用户自备脚本）。

## 11. 设计取舍与文档缺口

- **为什么是 Python 标准库 + tkinter**：与仓库 `tools/` 同语言、零 pip 依赖、几十 KB 源码；无需 500 MB 运行时。
- **为什么写卡事务放一个模块**：CLI 与 GUI 共用 `card.py`/`service.py`，预览与提交同一进程、同一计划对象，
  避免 TOCTOU；测试可在临时目录注入假卷，不需要真实 SD 卡。
- **为什么驱动安装只做“启动 Zadig + 轮询”**：仓库文档与调研报告未给出 GX9 可用的 Zadig 命令行安装开关，
  不猜造开关；Zadig 二进制许可/来源由用户确认，仓库不打包；本地已有 `tools/zadig/zadig.exe` 只做候选并展示哈希。
  没有采用 S5 助手的任何代码、文案、地址、opcode 或 RAM 解锁逻辑。
- **文档缺口（明确列出，未猜造）**：
  - 文档没有 GX9 专用的 WinUSB INF 自动安装验证记录（`tools/zadig/gx9service.inf` 存在但未验证 `pnputil` 流程）；
  - 文档没有 Zadig 版本/官方下载 URL/哈希的权威锚点（因此不内置）；
  - 文档只给出 GX9 service mode `04DA:2370` 的设备号、正常模式 `04DA:2372`、只读工具在 `usb/`；本工具据此实现检测与指引，
    不涉及任何内存地址/协议。
- **未复制调研报告方案中的共享目录**：报告建议 `tools/gx9_deploy/` 与 `docs/operations/gx9-deployer.md`；
  本次并行开发约定只新增 `gx9-tool/`，故全部代码与说明都在本目录，不改动仓库现有 README/CHANGELOG/docs/tools 文件。

## 12. 参考文档

- 仓库总览与首次安装：[`../README.md`](../README.md)
- 当前状态：[`../docs/status.md`](../docs/status.md) · 架构：[`../docs/architecture.md`](../docs/architecture.md)
- 迁移清单：[`../docs/operations/install.md`](../docs/operations/install.md)
- 刷机/救砖：[`../docs/operations/recovery.md`](../docs/operations/recovery.md)
- 资产来源哈希对照：[`../docs/analysis/nova-gx9.md`](../docs/analysis/nova-gx9.md)
- LUT / 统一 S5L 模型：[`../docs/analysis/lut-float-nova-gx9.md`](../docs/analysis/lut-float-nova-gx9.md)
- 调研报告（只借鉴流程设计，未复制其代码/素材/地址）：[`../docs/analysis/s5-helper-research-2026-12-15.md`](../docs/analysis/s5-helper-research-2026-12-15.md)
- 烘焙工具与离线工具说明：[`../tools/bake_s5l_gx9.py`](../tools/bake_s5l_gx9.py) · [`../tools/README.md`](../tools/README.md)
- service mode 只读工具（会连相机，慎用）：[`../usb/README.md`](../usb/README.md)
