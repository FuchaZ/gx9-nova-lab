# 当前状态

> 状态：**现行**（2026-12-17 更新：基座已移植到 NOVA GX9 v15.0 + 第二批特性（HUD 升级 / 直方图压缩 / 胶卷架无感浏览 / 浮窗 DISP 微调快捷入口），
> v15.0 移植构建已真机验证通过并发布）。本文是“现在是什么状态”的唯一事实源。
> 未解问题见 [`open-issues.md`](open-issues.md)，下一步见 [`roadmap.md`](roadmap.md)，
> 变更经过见 [`../CHANGELOG.md`](../CHANGELOG.md)。

## 0. 当前路线

- **现行基座**：`xwx-maker/nova` 的 `nova-gx9` v15.0（tag `nova-gx9-v15.0`）；加载链来自
  `hoangphi01/novax9`（`0x047e0000` loader → `A:\GX9LDR.BIN` → `0x04758000`，无自搬运）。
- **项目增量**：
  - LUT 浮窗 v2（长按 `AF/AE` 唤出）+ 纯自定义 SD LUT（上限 64、`A:\LUTS\1..64.S5L`）+ 水印中文回退；
  - v15.0 移植第一批：胶片光晕 0–9、屏显校色（24 色卡/15 轴/LCD-RAM 实时）、个性化页面（主题/水印/徽标）、
    LUMIX 红色 L 徽标、水印 EXIF/焦距/中文回退优化、NOVAUI_M 补字；
  - v15.0 移植第二批：新版极简 HUD（2-bit+UTF-8、两行 A/WB、去焦段、10000K 修复、原厂直方图图层）、
    原厂直方图压缩 RAM 补丁、胶卷架无感浏览（主页 DISP/Fn1）、浮窗内 DISP 进入 LUT 微调页（DEL 返回浮窗）。
  - 不移植：上游 v15.0 的 Fn1 首页全屏预览入口；不启用 DISP 全屏预览菜单（已移除原 peek 入口）。
- **代码工作区**：分支 `feat/custom-lut-only`（`d182622` 第一批 + `ce16a4f` 第二批）；当前构建
  `GX9LDR.BIN` **120,676 B / `2658e807c7f693f24a2848e600a213887c5042953af9b40665bf82c95eb3debd`**
  （**真机验证通过 2026-12-17**，用户：测试完毕符合预期；上一版 v14.1 移植版 `355bb137…` / 109,884 B）。
  本地卡快照：`out/card-v15.0-port-20261217/`（`GX9LDR.BIN` + `NOVAUI.BIN` + `gx9-nova-card.zip` + `SHA256SUMS.txt`）。
- **配套 UI**：`NOVAUI_M.BIN`（MiSans 中文字库 **621 汉字**；卡片改名 `NOVAUI.BIN`）
  `1d4d341d181baa0858f38bcbb45fad20a5e00b6798ea575d2c3502f84a5c02d6` / 261,146 B；已随 v15.0 真机验证。
- **发布**：[`gx9-nova-v15.0`](https://github.com/FuchaZ/gx9-nova-lab/releases/tag/gx9-nova-v15.0)
  （`GX9LDR.BIN`、`NOVAUI.BIN`、`gx9-nova-card.zip`、`SHA256SUMS.txt`、`LICENSE`、`NOTICE`、
  新版 Windows 助手 v1.3.0；`gx9-lut-converter.exe` 与 macOS 助手 v1.2.0 zip 未改动）；
  上一版 [`gx9-nova-v14.1`](https://github.com/FuchaZ/gx9-nova-lab/releases/tag/gx9-nova-v14.1)。
  首次安装所需引导层文件仍从上游 `hoangphi01/novax9` v0.1.0 release 下载。
- **本地分享包**：`D:\1Agents\LUMIX\gx9nova所需文件分享` 已按使用场景重组为
  `01-安装工具/`、`02-运行文件（复制到SD卡根目录）/`、`03-首次安装（仅未解锁机身）/`、`04-自定义LUT（可选）/`；
  Windows 助手 v1.3.0（647,680 B / `f098050a…`）已内置本版载荷并支持递归定位新目录结构。
- **已归档**：旧 navv 自研载荷路线（2026-12-15 迁移）；其分析与操作文档在
  [`../archive/docs/`](../archive/docs/README.md)，源码在 [`../archive/legacy/`](../archive/legacy/README.md)。

## 1. 固件与加载

| 项 | 值 |
|---|---|
| 相机 | Panasonic Lumix DC-GX9 / GX7 Mark III（`MC282`，国行单台验证） |
| 官方固件 | v1.5（`0x0151`；`firmware/GX9__V15.bin`，SHA-256 `c08354c9…`） |
| 现行 flash | 修改版持久化引导固件 `GX9__V15.bin`（Ver 1.6 包头 `0x0160` / `e74d9bc9…`，源自 `hoangphi01/novax9` v0.1.0；菜单版本仍显示 1.5） |
| EEPROM | policy `0x0001`（`gx9_setpolicy.py` 解锁 1 字节后 `ROM BACKUP → SD→DSC` 写回） |
| 运行载荷 | `A:\GX9LDR.BIN` → `0x04758000`（12 B GXLD 头，入口 `+0x0C \| 1`；无自搬运） |

### 卡上运行时文件（2026-12-17 写卡，v15.0 移植版真机验证通过）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | `2658e807…`，120,676 B（v15.0 基座 + 纯自定义 LUT + 浮窗/HUD 2-bit+UTF-8 + 光晕/校色/个性化/直方图补丁；**真机验证通过 2026-12-17**） |
| `NOVAUI.BIN` | `1d4d341d…`，261,146 B（精简版 M，MiSans 621 汉字） |
| `LUTS/` | 自定义 `1.S5L..64.S5L`（≤64 个，22,660 B/张，17³）；`.cube` 可放 `1..64.CUB` 或卡根 `CUSTOM1..8.CUB` |
| `GX9CFG.BIN` | 运行时自动生成/保存（界面、水印、LUT 选择与强度等） |
| `NOVALUTS.BIN` | **不需要**（纯自定义构建） |

## 2. 构建基线

- 源码：`feat/custom-lut-only` 的 `gx9-studio/`（基于上游 `nova-gx9` v15.0）；`./build.sh` 用
  `arm-none-eabi-gcc` 构建并自动跑 `tools/verify_gxld.py`（默认 `-DGX9_EXPERIMENT`）。构建说明：[`operations/build.md`](operations/build.md)。
- 当前 `GX9LDR.BIN`：**120,676 B / `2658e807…`**（v15.0 移植版，真机验证通过 2026-12-17）；
  `__image=0x04758000..0x04775764`（117.8 KiB）、`__bss=0x04775764..0x047dc4e4`；
  距 `0x047df000` 余 **11,036 B**（距 `0x047e0000` 余 15,132 B）；`verify_gxld` PASS（0 FPU/NEON / 10 trampolines）。
- host 验证：`test_host`（含 v15 HUD、浮窗纵向布局、Halation、水印/校色/分类/索引/直方图等）、
  `test_float`、`sim_ui`、`test_lcd`、`test_catalog` / `test_index` / `test_hist` 均 PASS；
  `NOVAUI_M` 无缺字（三字体 × 621 汉字）。
- 真机验证：三批改动分阶段上机；最终版（移除 DISP peek + 浮窗 DISP 进入微调页 + 胶卷架无感浏览）于 2026-12-17
  测试完毕符合预期。
- `NOVAUI_M.BIN` 重建工具：`tools/repack_novaui.py`（A/B/C）+ `tools/rebuild_novaui_misans.py`
  （M；`--lut-dir` / `--update-extra-file` 自动补 LUT 标题缺字）；当前 M 版 `out/novaui-opt/NOVAUI_M.BIN`
  随 `main` 分支提供。

## 3. 已验证能力

| 能力 | 证据 |
|---|---|
| NOVA GX9 v15.0 基座（菜单、HUD、LUT、水印、颗粒、触控） | 真机 2026-12-17 |
| LUT 浮窗 v2（长按 AF/AE、8×34 玻璃卡片、选择即生效、±10% 强度、Fn2/DEL/Q.MENU/半按退出、SET 收起） | 真机 2026-12-15 / 12-17 |
| 浮窗内 `DISP` → LUT 微调页；微调页 `DEL` / 触摸返回回到浮窗 | 真机 2026-12-17 |
| 胶卷架无感浏览（主页 `DISP` / `Fn1` 进入，浏览/切分类/翻页不改当前 LUT，`SET` / 再次点选才应用） | 真机 2026-12-17 |
| 纯自定义 SD LUT（上限 64、`.S5L` 17³ + `.CUB/.cube` 回退） | 真机 2026-12-16/17 |
| 浮窗 / HUD 2-bit 字库与 UTF-8；水印中文回退；NOVAUI_M 621 汉字 | 真机 2026-12-17 |
| 胶片光晕 0–9（JPEG 后处理带，颗粒之前） | 真机 2026-12-17 |
| 屏显校色（24 色 sRGB 色卡、15 轴、LCD/RAM 实时，重启复原） | 真机 2026-12-17 |
| 个性化页面（8 主题、水印开关/编辑、M43 / LUMIX 徽标切换） | 真机 2026-12-17 |
| 新版极简 HUD（2-bit+UTF-8、两行 A/WB、去焦段、10000K 修复、原厂直方图图层） | 真机 2026-12-17 |
| 原厂直方图压缩 RAM 补丁（指纹不匹配自动回退） | 真机 2026-12-17 + host |
| 原厂取景修复（水平仪 RAM 补丁、Q.MENU 识别、移除暗角模拟、LUT 角标仅极简 HUD） | 真机 2026-12-16/17 |
| 常见中英双语、8 套主题、零拉伸 M43 水印（RAW 不动） | 真机 + host 渲染 |
| 不移植：上游 Fn1 首页全屏预览入口；已移除 DISP peek 菜单 | 按真机反馈与需求决定 |

## 4. 当前已知限制（详见 [`open-issues.md`](open-issues.md)）

- BSS 余量 **11,036 B**（距 `0x047df000`）；后续加功能前先评估预算。
- 水平仪补丁只作用于原厂取景（关闭极简 HUD）并需开启原厂水平仪。
- EVF / HDMI 非 1:1 视图不绘制浮窗（仍可唤起/按键/退出）。
- 极简 HUD 不自行绘制直方图；需要时在相机原厂菜单开启直方图显示（补丁会调矮）。
- 屏显校色参数仅本次会话有效，重启后复原。
- 自定义 LUT 单槽缓存：A→B→A 会重读约 22.6 KB。
- 自动亮度下菜单微闪、过缓冲屏去叠加层属外部线索，未在本机受控复验。
- 任意中文 LUT 名字超出 621 汉字字库时会缺字：用 `rebuild_novaui_misans.py --lut-dir` 补字重建。
- 单台国行 GX9 / 官方 v1.5 验证；不保证其他区域或批次。

## 5. 证据与入口

- 底包来源 hash：[`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1；项目地图：[`project-map.md`](project-map.md)
- 架构与目录：[`architecture.md`](architecture.md)
- LUT 浮窗：[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)；S5L：[`analysis/s5l-lut.md`](analysis/s5l-lut.md)
- 安装/升级：[`operations/install.md`](operations/install.md)；回滚/救砖：[`operations/recovery.md`](operations/recovery.md)
- 真机日志与卡包索引：[`../out/README.md`](../out/README.md)；`out/hwlogs/`
- 旧 navv 路线细节（2026-12-15 前）：[`../archive/README.md`](../archive/README.md) · [`../CHANGELOG.md`](../CHANGELOG.md)
