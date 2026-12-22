# 当前状态

> 状态：**现行**（2026-12-22 更新：`feat/v15.2-port` 分支完成上游 NOVA GX9 **v15.2** 移植与自定义 LUT 直接 `.cube` 化；
> 本地构建 `GX9LDR.BIN` 118,372 B / `26f1ac35…`、`NOVAUI.BIN` 135,022 B / `ea9d8d8e…`；host / ARM 模拟 / 模拟器全部通过，**待真机复测**。
> **Windows 安装助手 `gx9-win/` 已升级 v1.5.0**（开始页可选 NOVA Lite（本项目，内置 v15.2 载荷）/ NOVA Max（xwx-maker/nova 上游 v15.3 三件套，附近文件自动检测或从上游 Release 下载校验）；底包相同，只互换卡根运行文件；直接 `.cube`、引导固件下载/探测、恢复原厂向导、文案精简）；`gx9-mac/` 暂未同步（仍 v1.3.1、S5L 烘焙）。下一步：真机端到端（恢复原厂 → 首次安装 → v15.2 / v15.3 验收）。
> 未解问题见 [`open-issues.md`](open-issues.md)，下一步见 [`roadmap.md`](roadmap.md)，变更经过见 [`../CHANGELOG.md`](../CHANGELOG.md)。

## 0. 当前路线

- **现行基座**：`xwx-maker/nova` 的 `nova-gx9` v15.2（tag `nova-gx9-v15.2`，2026-12-19）；
  加载链来自 `hoangphi01/novax9`（`0x047e0000` loader → `A:\GX9LDR.BIN` → `0x04758000`，无自搬运）。
- **本项目增量**：
  - LUT 浮窗 v2（长按 `AF/AE` 唤出、`DISP` 进微调、`DEL` 返回）+ 纯自定义 SD LUT（上限 64，**直接读取 `A:\LUTS\*.cube` / `*.CUB` 任意文件名**，推荐 9³；旧 `N.S5L` 兼容）+ 水印中文回退；
  - v15.2 移植全部：单一大字库（F0/F1/F2 缩放渲染，移除界面大小、锁定最大字号）、栈隔离 16 KiB + 12 KiB；
  - 调色盘 + 三向色彩分级色轮（阴影/中间调/高光 ±9）、质感页 8 行（浓度/高光滚降/色彩密度/HDF 柔化/胶片颗粒动态 EV·ISO/自动白平衡/仅色度降噪/**本项目保留的胶片光晕 0–9**）；
  - 极简 HUD 边缘双轴水平仪（四向自适应、±0.5° 变绿、显示设置开关）、原厂水平仪 0 缝隙精修（11 处补丁）、M 档实时 EV、连拍防重入、隐藏 slot-90 视频格式双图标；
  - 保留 v15.0 移植：胶片光晕、屏显校色、个性化/水印、LUMIX 红 L、胶卷架无感浏览、原厂直方图压缩补丁、原厂取景修复；不移植上游 Fn1 首页全屏预览入口与 DISP peek 菜单；
  - 日版 DC-GX7MK3 兼容白名单与安装文件名区分保持。
- **代码工作区**：分支 `feat/v15.2-port`（未提交）；当前 `GX9LDR.BIN` **118,372 B / `26f1ac3529943251f060b0502775925f7a260db5d84f678873acbc2e95f068b9`**；
  `__image=0x04758000..0x04774e64`（115.6 KiB），`__bss=0x04774e68..0x047c86f0`；
  距 `0x047df000` 余 **92,432 B**（距 `0x047e0000` 余 96,528 B）。
- **配套 UI**：`NOVAUI.BIN`（单一大字库 M：MiSans-Medium 629 汉字 / 737 字形，2-bit AA，F0=F1=F2）
  `ea9d8d8e05ec9a8ccd60bd49e055c980661c018a91cce4b1bc63d7ec1d13e976` / 135,022 B；`check_v14` 0 缺字。
- **安装工具**：**Windows `gx9-win/` 已升级到 1.5.0**（2026-12-22；`/selftest` + `/uitest` 通过）：开始页顶部可选 NOVA Lite（本项目，内置 v15.2 载荷）/ NOVA Max（xwx-maker/nova 上游 v15.3 的 GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN，自动检测 exe 附近分发目录或从上游 Release 下载并按固定 SHA-256 校验；Lite 写 2 文件并清理旧 NOVALUTS.BIN，Max 写 3 文件）；两条路线底包相同，只互换卡根运行文件；自定义 LUT 直接写 `.cube`（Lite 最多 64 个可改名，Max 最多 24 个保留原名）；引导固件一键下载校验/就近探测/手动选择；恢复原厂向导；解锁安全策略页按真机改用服务菜单步骤（三键开机 → 按 MENU/SET 打开服务菜单 → 扳手（设置）页最后一页（4/4）→ ROM BACKUP → SDALL→DSC(FORCE)）并补充“请关闭相机，然后重新打开”正常重启提示；文案精简。`gx9-mac/` 暂未同步（仍 v1.3.1、S5L 烘焙、旧 v15.0.1 载荷）。
- **发布**：尚未发布 v15.2 / v15.3 新 Release，Windows 助手 1.5.0 也未发新 Release；GitHub Release `gx9-nova-v15.0.1` 仍是 v15.0 移植版。

## 1. 固件与加载

| 项 | 值 |
|---|---|
| 相机 | Panasonic Lumix DC-GX9 / DC-GX7MK3（GX7 Mark III，`MC282`；基座在国行 DC-GX9 单台验证） |
| 官方固件 | v1.5（`0x0151`；`firmware/GX9__V15.bin`，SHA-256 `c08354c9…`） |
| 现行 flash | 修改版持久化引导固件：DC-GX9 用 `GX9__V15.bin`，日版 DC-GX7MK3 用同内容改名的 `GX7M3V15.bin`（无下划线；Ver 1.6 包头 `0x0160` / `e74d9bc9…`） |
| EEPROM | policy `0x0001`（`gx9_setpolicy.py` 解锁 1 字节后，服务菜单 `ROM BACKUP → SDALL→DSC(FORCE)` 写回） |
| 运行载荷 | `A:\GX9LDR.BIN` → `0x04758000`（12 B GXLD 头，入口 `+0x0C | 1`；无自搬运） |

### 卡上运行时文件（2026-12-20 本地构建，v15.2 移植版，待真机复测）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | `26f1ac35…`，118,372 B（NOVA GX9 v15.2 基座 + 浮窗 v2 + 直接 `.cube` + P1–P11 移植项；host/模拟通过，**待真机复测**） |
| `NOVAUI.BIN` | `ea9d8d8e…`，135,022 B（单一大字库 M，MiSans-Medium 629 汉字 / 737 字形，2-bit AA，F0=F1=F2） |
| `LUTS/` | 直接放任意 `.cube` / `.CUB`（≤64 个，按名排序；推荐 `LUT_3D_SIZE 9`）；`N.CUB` 与旧 `N.S5L` 兼容；旧 `CUSTOM1..8.CUB` 兼容 |
| `GX9CFG.BIN` | 运行时自动生成/保存（界面、水印、LUT 选择与强度/配方/质感 FX；`GX9CFG` 末尾追加 FX 块，旧版兼容） |
| `NOVALUTS.BIN` | **不需要**（纯自定义构建；旧 S5L 兼容读取但不再内置） |

## 2. 构建基线

- 源码：`feat/v15.2-port` 的 `gx9-studio/`（NOVA GX9 v15.2 移植 + 自定义项目改动）；`./build.sh`（`-Oz`，自动跑 `tools/verify_gxld.py`）。构建说明：[`operations/build.md`](operations/build.md)。
- 当前 `GX9LDR.BIN`：**118,372 B / `26f1ac35…`**；`__image=0x04758000..0x04774e64`（115.6 KiB）、`__bss=0x04774e68..0x047c86f0`；
  距 `0x047df000` 余 **92,432 B**（距 `0x047e0000` 余 96,528 B）；`verify_gxld` PASS（0 FPU/NEON / 11 trampolines）。
- host / 模拟验证：`test_host`（含机型白名单、cube UTF-8/9³、S5L、水印中文回退、HUD/浮窗）、`test_float`、`test_color`、`test_edge`、`test_effects`、`test_level`（`out/fw15/postboot1.bin`，1151 失配/6 跳转/部分唤醒）、`test_vfmt`、`test_catalog`、`test_lcd`、`sim_ui`（v15.2 新页渲染与触控）、`emu_vfmt`、`emu_edge`（240 组）、`check_v14`（20 站点 + 0 缺字）、Python `test_repack_novaui` / `test_rebuild_novaui_misans` 全部 PASS。
- 真机验证：**尚未进行 v15.2 移植版真机复测**（上一版 v15.0.1 `97a8f208…` / 120,736 B 于 2026-12-17 验证通过）。
- `NOVAUI_M.BIN` 重建：`tools/rebuild_novaui_misans.py --in out/novaui-opt/NOVAUI_C.BIN --extra-chars-file out/novaui-opt/misans_extra_chars.txt --out out/novaui-opt/NOVAUI_M.BIN`（默认单一大字库，`--lut-dir` / `--update-extra-file` 可补 LUT 标题缺字）。

## 3. 已验证能力（host / 模拟证据，待真机确认）

| 能力 | 证据 |
|---|---|
| NOVA GX9 v15.2 基座（调色盘/三向色轮、质感 8 行、四向 HUD 水平仪、11 处原厂水平仪精修、M 档 EV、连拍防重入、vfmt 双图标隐藏） | 2026-12-20 host + `sim_ui` + `emu_edge` / `emu_vfmt` + `test_level` / `test_vfmt` / `test_color` / `test_edge` / `test_effects` PASS；**待真机** |
| LUT 浮窗 v2 | `test_float` + `sim_ui` PASS；v15.0 版真机 2026-12-15/17 |
| 直接 `.cube` / 任意文件名（含 UTF-8 TITLE / 9³） | `test_host` 9³+UTF-8 TITLE、`test_catalog`（64 槽/LFN/exFAT raw）、模拟器/旧 S5L 兼容测试 PASS；**待真机** |
| 单一大字库 NOVAUI（F0=F1=F2 缩放） | `rebuild` + `check_v14` + `sim_ui` + `test_host` PASS；**待真机** |
| 浮窗/HUD 2-bit 与 UTF-8、水印中文回退、机型白名单、胶卷架无感浏览、光晕/校色/个性化/直方图补丁 | 2026-12-17 v15.0 真机 + 本分支 host/模拟回归 |

## 4. 当前已知限制（详见 [`open-issues.md`](open-issues.md)）

- BSS 余量 **92,432 B**（距 `0x047df000`，距 `0x047e0000` 96,528 B）。
- 任意原文件名 `.cube` 依赖 `gx9_read_directory()`（exFAT/FAT 低层路径）；不匹配/失败时回退编号 `1..64.CUB` 与旧 `.S5L`。
- 33³/65³ `.cube` 解析较慢（9³ 推荐、17³ 可用）；UI 已移除「界面大小」并固定最大字号。
- 水平仪 HUD 开关仅四向姿态有效；EVF/HDMI 非 1:1 不绘制浮窗。
- 屏显校色参数仅本次会话有效；极简 HUD 直方图需开启原厂直方图显示。
- 安装工具：Windows `gx9-win/` 1.5.0 支持 NOVA Lite / NOVA Max 双路线（同一底线，只互换卡根运行文件；Max 运行文件附近自动检测或从上游 Release 下载校验），并保留直接 `.cube` + 引导固件下载/探测 + 恢复原厂向导（`/selftest` + `/uitest` 通过，待真机端到端验收）；`gx9-mac/` 仍 v1.3.1（S5L 烘焙，未同步）。
- 单台国行 GX9 / 官方 v1.5 验证；不保证其他区域或批次。

## 5. 证据与入口

- 底包来源 hash：[`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1；项目地图：[`project-map.md`](project-map.md)
- 架构与目录：[`architecture.md`](architecture.md)
- LUT 浮窗：[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)；S5L：[`analysis/s5l-lut.md`](analysis/s5l-lut.md)
- 安装/升级：[`operations/install.md`](operations/install.md)；回滚/救砖：[`operations/recovery.md`](operations/recovery.md)
- 真机日志与卡包索引：[`../out/README.md`](../out/README.md)；`out/hwlogs/`
- 旧 navv 路线细节（2026-12-15 前）：[`../archive/README.md`](../archive/README.md) · [`../CHANGELOG.md`](../CHANGELOG.md)
