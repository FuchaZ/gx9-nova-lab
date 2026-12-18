# gx9-nova-lab

<p align="center">
  <img alt="机型：DC-GX9 / GX7 Mark III (MC282)" src="https://img.shields.io/badge/机型-DC--GX9%20%2F%20GX7%20Mark%20III%20(MC282)-d2ab52?style=flat-square">
  <img alt="官方固件：v1.5 (0x0151)" src="https://img.shields.io/badge/官方固件-v1.5%20(0x0151)-3fb950?style=flat-square">
  <img alt="基座：NOVA GX9 v15.0" src="https://img.shields.io/badge/基座-NOVA%20GX9%20v15.0-f47e2c?style=flat-square">
  <img alt="增强：LUT 浮窗 v2" src="https://img.shields.io/badge/增强-LUT%20浮窗%20v2-8b72c4?style=flat-square">
  <img alt="许可：AGPL-3.0" src="https://img.shields.io/badge/许可-AGPL--3.0-c8625c?style=flat-square">
</p>

<p align="center">
  <a href="#quick-start"><b>快速开始</b></a> ·
  <a href="#deploy-overview"><b>部署方式</b></a> ·
  <a href="#ai-deploy"><b>AI 提示词</b></a> ·
  <a href="#first-install"><b>首次安装</b></a> ·
  <a href="#usage"><b>使用说明</b></a> ·
  <a href="#lut-float"><b>LUT 浮窗</b></a> ·
  <a href="#update-rollback"><b>更新与回滚</b></a> ·
  <a href="#faq"><b>常见问题</b></a> ·
  <a href="#disclaimer"><b>免责声明</b></a> ·
  <a href="#developers"><b>开发者</b></a>
</p>

---

**gx9-nova-lab 是 Panasonic Lumix DC-GX9 / GX7 Mark III（`MC282`，官方固件 1.5）的 NOVA 卡载荷项目。**
它在 [`xwx-maker/nova`](https://github.com/xwx-maker/nova) 的 `nova-gx9` v15.0（NOVA GX9）基座上，
加入了本项目的 **LUT 浮窗 v2**，并提供从安装、使用到源码构建与逆向研究的一整套文档。

它住在 SD 卡上：插卡开机，相机在 RAM 里加载 NOVA GX9，带来胶片模拟、实时 3D LUT、3:2 极简取景 HUD、
零拉伸 M43 水印和 LUT 浮窗；**拔掉卡（或开机时按住 `DISP` 1 秒），相机就是完全原厂。**

- **机型**：DC-GX9 / 日版 DC-GX7MK3（GX7 Mark III，内部代号 `MC282`）——仅此机型
- **官方固件**：v1.5 / `0x0151`（本地单台国行 GX9 验证；不保证其他区域或批次）
- **引导层**：`hoangphi01/novax9` 的 `GX9__V15.bin`（Ver 1.6 / `0x0160`）+ `0x047e0000` loader
- **应用层基座**：`xwx-maker/nova` 的 `nova-gx9` v15.0
- **本项目增强**：LUT 浮窗 v2（长按 `AF/AE` 唤出）

> [!WARNING]
> **仅限 DC-GX9 / GX7 Mark III（`MC282`）官方固件 v1.5（`0x0151`）！** 切勿用于 GX80 / GX85 / GX7 Mark II（`MC262`）或其他机型。
> 首次安装需要解锁 EEPROM 签名策略并刷写一次修改版引导固件：DC-GX9 用 `GX9__V15.bin`（**两道下划线**），日版 DC-GX7MK3 用同内容改名的 `GX7M3V15.bin`（无下划线）。刷写第三方引导固件有变砖、保修失效和数据丢失风险。动手前请读完[首次安装](#first-install)、[安全与恢复](#safety)与[免责声明与风险告知](#disclaimer)。

<a id="look"></a>
## 界面一瞥

<p align="center">
  <img alt="NOVA GX9 实机主菜单" src="https://raw.githubusercontent.com/xwx-maker/nova/nova-gx9/docs/gx9-studio/images/real_gx9_home_ui.jpg" width="48%">
  <img alt="NOVA GX9 胶卷架" src="https://raw.githubusercontent.com/xwx-maker/nova/nova-gx9/docs/gx9-studio/images/sim_shelf_cats.png" width="48%">
</p>
<p align="center">
  <img alt="NOVA GX9 3:2 极简 HUD" src="https://raw.githubusercontent.com/xwx-maker/nova/nova-gx9/docs/gx9-studio/images/v12_hud_A_86pct.png" width="48%">
  <img alt="NOVA GX9 中文主菜单" src="https://raw.githubusercontent.com/xwx-maker/nova/nova-gx9/docs/gx9-studio/images/sim_home_cn.png" width="48%">
</p>
<p align="center"><sub>基座 NOVA GX9 v15.0 的界面截图（来自 <a href="https://github.com/xwx-maker/nova">xwx-maker/nova</a>，AGPL-3.0）。LUT 浮窗 v2 为本项目在取景画面上的叠加卡片。</sub></p>

<a id="what-you-get"></a>
## 你能得到什么

### LUT 浮窗 v2（本项目的增强）

在实时取景画面上叠加一张 **8 行 × 34 px 的烟熏玻璃卡片**（320×368，alpha 148），不用离开取景就能切换 LUT 与调强度：

- **长按 `AF/AE` 约 0.6 秒**唤出；卡片列出当前类别的 LUT + `OFF`；**选择即生效**
- **浮窗内按 `DISP`**：进入当前 LUT 的「LUT 微调」页（8 行）；微调页按 `DEL` / 触摸左上返回回到浮窗
- `↑/↓` 或拨盘移动（长按连续 450 / 250 ms）；`←/→` 调整强度 ±10%
- `SET` 应用当前行并自动收起；`AF/AE` 开关 LUT
- `Fn2` / `DEL` / `Q.MENU` 退出（并吞键到松开，不弹相机 Q.MENU）；半按快门也可退出
- 兼容「显示 → 极简取景 HUD」开 / 关；无残留；修改持久化到 `GX9CFG.BIN`
- 非 1:1 的 EVF / HDMI 视图下不绘制浮窗（仍可唤起 / 按键 / 退出）

### 移植的 NOVA GX9 v15.0 能力与本项目自定义功能

- **预览条**：微调 / 调整 / HSL 页按 `DISP` 的全屏预览底部卡片扩为 720×52，浓度只显示百分比与进度条（上游 v15.0 的 Fn1 首页全屏预览入口**不移植**，本项目保留自己的 LUT 浮窗 v2）。
- **极简实时取景 HUD（v15.0 升级）**（`显示 → 极简取景 HUD`）：中央 4:3 画面无裁切、3:2 双黑边布局，新排版与抗锯齿字体，
  HUD 与浮窗共用 2-bit 字库与 UTF-8 中文 LUT 名；两行 A / WB 显示、10000K 白平衡显示修复、焦段已移除；
  保留 EV 刻度 / 读数 / 时钟与剩余张数（0 张不再误显示 9999+）；原厂 `Fn` 抽屉弹出时自动避让。
  直方图不再由 HUD 自绘，改用原厂直方图图层并配合下面的 RAM 压缩补丁。
- **原厂直方图压缩补丁（RAM）**：只读 RAM 补丁把原厂直方图调矮，减少对画面的遮挡；20 处半字站点、指纹不匹配时自动回退原厂行为。
  极简 HUD 需要直方图时，请在相机原厂菜单开启直方图显示。
- **胶片光晕（Halation）0–9 档**：JPEG 直出高光周围的暖红橙光晕，位于颗粒之前的 JPEG 后处理带；0 为关闭。
- **屏显校色**（工具 → 屏显校色）：24 色 sRGB 色卡、15 轴微调，`SET` 原色对比、`DISP` 放大色块、`AE` 重置、
  `Fn1` 切换 LCD / RAM 实时；参数仅本次会话有效，重启复原。
- **个性化页面**（主页 → 个性化）：8 套主题色板、直出水印开关、水印编辑器；居中白框样式下第 3 行可在
  `M43` 与 `LUMIX` 红色 L 徽标间切换；水印含 EXIF / 焦距处理优化与中文素材回退。
- **胶卷架无感浏览**：主页 `DISP` 或 `Fn1` 进入胶卷架；浏览、切分类、翻页**都不改变当前 LUT**，
  按 `SET`（或再次点选已选中卡片）才应用；`DEL` / 触摸返回退出。
- **LUT 微调页 8 行**：应用浓度 / 对比 / 饱和 / 颗粒 / 光晕 / 白平衡 / 保存 / 重置；可由 LUT 浮窗内按 `DISP` 进入。
- **原厂取景修复（v15.0）**：水平仪改为在 RAM 中跳过原厂深色弧框与短柱生成（保留白色刻度与黄绿指示线，代码指纹不匹配时保留原厂行为）；
  移除屏幕暗角模拟（JPEG 直出暗角仍有效）；LUT 角标只在极简 HUD 显示；调整 Q.MENU 识别，减少调光圈 / 快门 / ISO / EV 时误切原厂界面及菜单内拨轮误改参数。
- **实时 9×9×9 硬件 3D LUT**：实时取景（LCD/EVF）与机内直出 JPEG 同步生效；支持 0–100% 强度与
  96 个独立胶卷配方记忆（自动保存到 `GX9CFG.BIN`）。
- **最多 64 个自定义 LUT（纯自定义 LUT 构建）**：`feat/custom-lut-only` 分支构建（v15.0 移植版 + GX7MK3 兼容修复 `97a8f208…`，120,736 B，浮窗/HUD 2-bit+UTF-8 + 水印中文回退；基座真机验证通过 2026-12-17，GX7MK3 兼容修复 host 测试通过、待日版真机复测；上一版 v14.1 移植版 `355bb137…`，109,884 B）
  不再内置 56 款胶卷与 7 大分类；`A:\LUTS\1..64.S5L`（22.6 KB/张；`.cube` 兼容回退）全部是你自己的 LUT，
  UI 只剩 `★ 收藏` 与 `我的 LUT`，使用代码绘制的 LUT 图标（不依赖 `NOVAUI.BIN` 胶卷罐精灵）。
- **独立胶卷微调 + 专业调整 + 8 色段 HSL**：13-bit 线性 RGB 白平衡、8 套 28 段 Tone Curve、
  曝光 / 对比度 / 阴影 / 高光 / 黑白色阶 / 饱和度 / 光学暗角、24 色标准色卡与矢量图。
- **零拉伸 M43 直出水印画框**：20MP 双条带 1:1 映射（0.000% 畸变、无接缝），等距窄边框 + M43 标识 +
  Futura 抗锯齿字体 + 横 / 竖拍重力自适应；自动读取光圈、快门、ISO 与焦段；**RAW 原片 100% 不动**。
- **G9 级有机胶片颗粒**：Zero-FPU 颗粒混合器，细 / 粗共 6 档；画框模式下限定于照片内框。
- **全屏触控 + 中英双语 + 8 套主题 + 3 档界面缩放**；同步双缓冲零闪烁渲染；
  `GX9BOOT.RUN` 3 次启动崩溃自动熔断。
- **NOVAUI_M 字库已补到 621 汉字**（MiSans-Medium；含 v15 新增文案与 `他`），`261,146 B / 1d4d341d…`。

<a id="how-it-works"></a>
## 工作原理

```
插卡开机 ──▶ 引导固件里的 loader（0x047e0000）
         ──▶ 读取卡根 A:\GX9LDR.BIN 到 RAM 0x04758000（校验 12 B GXLD 头）
         ──▶ 运行 NOVA GX9（RAM 内） ──▶ 长按 MENU/SET 进菜单；长按 AF/AE 唤出 LUT 浮窗

拔卡 / 开机时按住 DISP 1 秒 ──▶ 相机按原厂方式启动
```

1. **一次性准备**：首次安装时给相机写 1 字节的 EEPROM policy，并刷入修改版持久化引导固件 `GX9__V15.bin`。
   从此每次开机，引导固件里的 loader 都会去 SD 卡根目录找 `GX9LDR.BIN`。
2. **卡载荷只改 RAM**：`GX9LDR.BIN` 在内存里运行，不改相机固件或校准数据；关机 / 拔电池即清空。
3. **设置存在卡上**：界面、LUT 选择与强度等保存在卡根的 `GX9CFG.BIN`；`NOVAUI.BIN` / `LUTS/` 提供 UI 与 LUT 数据。纯自定义 LUT 构建（`feat/custom-lut-only`）不使用 `NOVALUTS.BIN`；从旧版升级时旧配置只保留界面/水印设置（收藏与 LUT 配方槽重置）。
4. **没卡就回原厂**：没有卡或没有 `GX9LDR.BIN`，相机就按原厂方式启动；`GX9BOOT.RUN` 连续 3 次启动失败会自动熔断跳过加载。

<a id="files"></a>
## 文件清单与下载

| 文件 | 大小 | 用途 | SHA-256（前 16 位） | 获取方式 |
|---|---:|---|---|---|
| `GX9__V15.bin` | 97.8 MiB | 修改版持久化引导固件（`0x0160` / Ver 1.6，仅首次刷写一次）；DC-GX9 用此名，日版 DC-GX7MK3 用同内容改名的 `GX7M3V15.bin`（无下划线） | `e74d9bc906cd3903…` | [`hoangphi01/novax9` v0.1.0 release](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0) |
| `gx9_setpolicy.py` | 15 KB | EEPROM policy 解锁脚本 | `0b182759bd1b5629…` | 同上（novax9 v0.1.0 release） |
| **`GX9LDR.BIN`** | 117.9 KiB | **NOVA GX9 v15.0 + LUT 浮窗 v2 + 纯自定义 SD LUT**（上限 64；支持 DC-GX9 / 日版 DC-GX7MK3；基座真机验证 2026-12-17，GX7MK3 兼容修复 host 测试通过） | `97a8f208774b23c1…` | [GitHub Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/tag/gx9-nova-v15.0.1) 的 `gx9-nova-card.zip` / `GX9LDR.BIN`；或[从源码构建](#build-from-source) |
| **`NOVAUI.BIN`** | 255 KiB | 双语字库 / UI 资源（精简版 M：MiSans-Medium 621 汉字；261,146 B） | `1d4d341d181baa08…` | Release 的 `NOVAUI.BIN`，或 `main` 分支 `out/novaui-opt/NOVAUI_M.BIN` 改名；备选 C `6b6ae414…` / 原版 `209808f1…` |
| `LUTS/1..64.S5L` | 22,660 B/个 | 你自己的自定义 LUT（最多 64 个；`.cube` 可放 `LUTS/1..64.CUB` 或卡根 `CUSTOM1..8.CUB`） | — | `python tools/bake_s5l_gx9.py --batch your_cubes/ --out-dir <卡>/LUTS --nova-slots --size 17` |

- 纯自定义构建卡根只需要 `GX9LDR.BIN` + `NOVAUI.BIN` + `LUTS/`（可选）；不需要 `NOVALUTS.BIN`；`GX9CFG.BIN` 运行时自动生成。
- 完整 SHA-256 与来源核对见 [`docs/analysis/nova-gx9.md`](docs/analysis/nova-gx9.md) §3.1；旧构建与历史卡包见 [`docs/status.md`](docs/status.md)、[`CHANGELOG.md`](CHANGELOG.md)。
- 本仓库源码树不随附固件 / 引导层 / EXE 等大二进制（`out/` 中大部分产物不入库）；卡文件 `GX9LDR.BIN` 与 M 版 `NOVAUI.BIN` 通过 [GitHub Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/latest) 的 `gx9-nova-card.zip` 提供（也可按[从源码构建](#build-from-source)生成）；`main` 分支同时包含 `NOVAUI` 字库变体 `out/novaui-opt/NOVAUI_A/B/C/M.BIN`。
- 引导层资产（`GX9__V15.bin` / `gx9_setpolicy.py` / `NOVALUTS.BIN`）来自 `hoangphi01/novax9` v0.1.0 release（同名资产逐字节同 hash），许可为 GPLv3；上游目前未公开完整 loader/固件源码，本仓库不重新托管，请直接从上游 release 下载：
  - `gh release download v0.1.0 -R hoangphi01/novax9 -p GX9__V15.bin -p 'gx9_setpolicy.py'`
  - 或访问 <https://github.com/hoangphi01/novax9/releases/tag/v0.1.0>
  - 核对：`GX9__V15.bin` 102,538,240 B / `e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918`；`gx9_setpolicy.py` 15,743 B / `0b182759bd1b56296fb77695715e70f9758ee7815784e357d936162028ed7f72`。
- 应用层资产（`NOVAUI.BIN`、基础 `GX9LDR.BIN` 源码）来自 `xwx-maker/nova` 的 `nova-gx9` v15.0。

<a id="quick-start"></a>
## 快速开始

按你现在的情况选一条路：

| 你的情况 | 走哪条路 |
|---|---|
| **已经刷过 novax9 引导固件**（用过 novax9 0.1.x / 0.2.x 或已经装过 NOVA GX9） | [升级 / 更新（已解锁机身）](#upgrade)：换卡根文件 + 冷启动，约 30 秒 |
| **原厂 GX9 v1.5，从未安装过** | [首次安装（全新 NOVA GX9 用户）](#first-install)：6 步，需备份 EEPROM 并刷一次引导固件 |
| **想自己构建 / 研究源码** | [从源码构建](#build-from-source) |

> **推荐给小白 / 普通用户的安装工具**：使用 [`gx9-win/`](gx9-win/README.md) 的 Windows 原生向导 **「NOVA GX9 固件刷入助手」v1.3.1**（分享包位于 `01-安装工具/`，内置本版载荷，支持 DC-GX9 / 日版 DC-GX7MK3）：
> 自动校验内置文件、只读选卡检查、写前自动备份/失败自动回滚、恢复任意一次写卡前、集成 LUT 转换（拖拽/改名/格调/MAP.TXT）、
> 以及从 GitHub Release 自动更新运行卡载荷。构建：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File gx9-win\build.ps1`
> → `gx9-win\out\NOVA GX9 固件刷入助手.exe`（已支持递归定位分享包中的 `03-首次安装/1-修改版引导层` 引导固件与 `04-自定义LUT` 目录，也可手动选择）。
> **macOS 用户**：使用 [`gx9-mac/`](gx9-mac/README.md) 的 **「NOVA GX9 固件刷入助手」macOS 版 v1.3.1**（Tkinter 分步向导，功能对齐 Windows 版，同样内置 v15.0.1 载荷并支持 DC-GX9 / 日版 DC-GX7MK3：
> 只读选卡、事务备份/回滚/恢复、顶栏独立「LUT 转换」入口、自动更新；由 GitHub Actions 在 macOS 上构建 `.app`，Release 附 `arm64` / `x64` zip）。
> 旧版 `gx9-tool/`（Python/tkinter 实验性工具）已被 `gx9-win/` / `gx9-mac/` 取代，仅保留作参考；下面的手动步骤与 AI 提示词继续作为备用方案。

> **最省事**：到本仓库 [GitHub Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/latest) 下载 `gx9-nova-card.zip`（已包含已核验的 `GX9LDR.BIN` 与 `NOVAUI.BIN`），解压到 SD 卡根目录即可；已解锁机身不需要编译，也不需要再刷机。首次安装还需要从 [`hoangphi01/novax9` v0.1.0 release](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0) 取 `GX9__V15.bin` 与 `gx9_setpolicy.py`，按[首次安装](#first-install)操作。

<a id="deploy-overview"></a>
### 当前部署方式（先看这里）

本项目的部署分成两层：

| 层 | 做什么 | 什么时候需要 | 可逆性 |
|---|---|---|---|
| **相机端（一次性）** | 备份本机 EEPROM 三件套 → 用 `gx9_setpolicy.py` 解锁 policy（只改 1 字节）→ 刷修改版持久化引导固件 `GX9__V15.bin` | 仅**原厂未解锁**机身（从未刷过 novax9 / NOVA GX9） | 唯一有风险的阶段；可用自己电脑里的 EEPROM 母版写回 + 官方 v1.5 固件恢复原厂 |
| **SD 卡端（运行时）** | 卡根放 `GX9LDR.BIN` + `NOVAUI.BIN`（可选 `LUTS/1..64.S5L`）→ 冷启动 | 所有用户；后续升级只换卡文件 | 只改 RAM；拔卡 / 开机按住 `DISP` 1 秒即回原厂 |

- **已经刷过 novax9 引导固件** → 只走 SD 卡端（[升级 / 更新](#upgrade)），不需要再刷机。
- **原厂 GX9 v1.5 / 从未安装过** → 先做相机端 6 步再写运行卡（[首次安装](#first-install)）。
- **不确定是否已解锁** → 先在备用卡（或先备份整卡）上只写卡运行时文件，插卡冷启动后长按 `MENU/SET`：能进 NOVA 菜单就是已解锁；不能进就是原厂机，按首次安装处理，**不要重复刷写 EEPROM/固件**。

**文件从哪来（源码树不随附大二进制；卡文件通过 Releases 提供）**

| 需要的文件 | 从哪来 | 校验（大小 / SHA-256 前 16 位） |
|---|---|---|
| `GX9LDR.BIN` | **优先**：从本仓库 [Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/tag/gx9-nova-v15.0.1) 下载 `GX9LDR.BIN` 或 `gx9-nova-card.zip`；也可按[从源码构建](#build-from-source)从 `feat/custom-lut-only` 分支的 `gx9-studio/build.sh` 构建 | 120,736 B / `97a8f208…` |
| `NOVAUI.BIN` | **优先**：本仓库 [Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/latest) 的 `NOVAUI.BIN`（M 版）；或同 `main` 分支 `out/novaui-opt/NOVAUI_M.BIN` 复制到卡根并改名为 `NOVAUI.BIN`；备选同目录 `NOVAUI_C.BIN`（137,190 B / `6b6ae414…`）或上游原版 `NOVAUI.BIN`（321,924 B / `209808f1…`） | M 版：261,146 B / `1d4d341d…` |
| `GX9__V15.bin`（修改版引导固件，仅首次安装；DC-GX9 用此名，日版 DC-GX7MK3 改名 `GX7M3V15.bin`） | [`hoangphi01/novax9` v0.1.0 release](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0) | 102,538,240 B / `e74d9bc9…` |
| `gx9_setpolicy.py`（policy 解锁脚本，仅首次安装） | 同一 release，或 `feat/custom-lut-only` 分支 `gx9-studio/` | 15,743 B / `0b182759…` |
| `LUTS/1..64.S5L`（可选） | 用 `tools/bake_s5l_gx9.py` 从自己的 `.cube` 烘焙；最多 64 个；纯自定义 LUT 构建不需要 `NOVALUTS.BIN` | 22,660 B/张（17³） |

**卡根最终布局**

```
<SD 卡根>/
├─ GX9LDR.BIN
├─ NOVAUI.BIN
├─ LUTS/            # 可选：1.S5L .. 64.S5L（总数 ≤ 64）
└─ GX9CFG.BIN       # 相机首次运行自动生成，不要手工创建
```

**写卡方式**

- **推荐：图形化安装向导（小白 / 普通用户）**：Windows 10/11 使用 [`gx9-win/`](gx9-win/README.md) 的 **NOVA GX9 固件刷入助手**（v1.3.1），macOS 12+（Apple Silicon / Intel）使用 [`gx9-mac/`](gx9-mac/README.md) 的同名 `.app`（v1.3.1，可自动更新载荷）。两者都把首次安装 10 步和已解锁升级流程做成向导：只读选卡、写卡前自动备份、写后读回校验、失败自动回滚、支持恢复到写卡前，并内置 LUT 转换与 GitHub Release 自动更新；macOS 版通过 GitHub Actions 构建并随 Release 提供 `arm64` / `x64` zip。首次真机使用建议先备份卡并用备用卡验证。
- **手动（所有系统 / 备用与高级用户）**：备份卡内将被覆盖/删除的旧文件 → 把上述文件复制到卡根（不能套在文件夹里）→ 安全弹出 → 插回相机 → 拔掉电池约 30 秒再装回开机（冷启动）；也可继续使用下方 AI 提示词。
- 旧版 `gx9-tool/`（Python/tkinter 实验性工具）已被 `gx9-win/` / `gx9-mac/` 取代，不再作为推荐安装入口。

<a id="ai-deploy"></a>
### AI Agent 部署提示词（复制这段提示词）

> 不需要懂代码或命令行：先按下面清单准备好东西，然后把代码块里的**整段提示词**原样复制给你的 AI Agent（能读写本地文件、执行命令的编程助手效果最好）。不要只发一个仓库链接，把提示词一起发给它。

**开始前自己准备：**

1. **相机**：Panasonic Lumix DC-GX9 / GX7 Mark III（内部型号 `MC282`），官方固件必须严格为 **Ver. 1.5（`0x0151`）**——在相机菜单「设置 → 版本显示」确认。GX80 / GX85 / GX7 Mark II（`MC262`）或其他机型**不要装**。
2. **电池与 SD 卡**：电池满电（首次安装全程不能断电/拔卡/拔卡仓）；一张 SD 卡（建议先在相机内格式化；卡上如有照片请先自行备份）；读卡器。
3. **电脑与网络**：能上网；Git（克隆仓库/获取工具用）；Python 3.10+（可选，仅 LUT 烘焙需要）。**正常安装不需要自己编译**：Release 已提供已核验的卡文件；只有想自行构建或 Release 不可用时，才需要 `arm-none-eabi-gcc` 工具链和一个能运行 `build.sh` 的 shell（Linux/macOS 原生；Windows 可用 WSL 或 Git Bash/MSYS2）。
4. **首次安装（仅原厂机）额外需要**：能访问 [`hoangphi01/novax9` v0.1.0 release](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0) 下载 `GX9__V15.bin` 与 `gx9_setpolicy.py`（提示词会让 AI 核对哈希；本仓库 Release 不重新托管这两个 GPLv3 上游文件）；电脑上一个长期保存 EEPROM 母版的文件夹。
5. **可选**：你想用的 `.cube` LUT 文件（3D LUT；`.vlt` 需先自己用 Resolve 等工具导出为 `.cube`，烘焙脚本不支持 `.vlt`；没有 LUT 也能装，界面会显示空列表）。

**安全提醒：**首次安装会向相机 EEPROM 写入 1 字节 policy 并刷写一次修改版引导固件，这是唯一有风险的阶段。只能用**你自己相机**导出的 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`，**绝不能使用别人的备份**。已解锁机身升级只需写卡，不碰 EEPROM / 固件。

```text
你是我的 gx9-nova-lab 部署助手。请一步一步帮我在 Panasonic Lumix DC-GX9 / GX7 Mark III（内部型号 MC282，官方固件必须为 Ver. 1.5 / 0x0151）上安装本项目（NOVA GX9 v15.0 + LUT 浮窗 v2，纯自定义 LUT 构建）。

【固定入口（提示词可独立使用；以下 GitHub 链接已包含全部所需入口）】
- 主仓库（main 分支）：https://github.com/FuchaZ/gx9-nova-lab
- 主分支文件：https://github.com/FuchaZ/gx9-nova-lab/tree/main
- 可构建源码分支（feat/custom-lut-only）：https://github.com/FuchaZ/gx9-nova-lab/tree/feat/custom-lut-only
- 克隆主仓库：`git clone https://github.com/FuchaZ/gx9-nova-lab.git`
- 克隆源码分支：`git clone -b feat/custom-lut-only https://github.com/FuchaZ/gx9-nova-lab.git gx9-nova-gx9`
- 当前 Release 页面：https://github.com/FuchaZ/gx9-nova-lab/releases/tag/gx9-nova-v15.0.1
- 最新 Release 页面：https://github.com/FuchaZ/gx9-nova-lab/releases/latest
- 卡包直链：https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/gx9-nova-card.zip
- GX9LDR.BIN 直链：https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/GX9LDR.BIN
- NOVAUI.BIN 直链：https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/NOVAUI.BIN
- SHA256SUMS.txt 直链：https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/SHA256SUMS.txt
- LICENSE 直链：https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/LICENSE
- NOTICE 直链：https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/NOTICE
- README 在线版：https://github.com/FuchaZ/gx9-nova-lab/blob/main/README.md
- 部署概览：https://github.com/FuchaZ/gx9-nova-lab/blob/main/README.md#deploy-overview
- 首次安装：https://github.com/FuchaZ/gx9-nova-lab/blob/main/README.md#first-install
- AI 提示词：https://github.com/FuchaZ/gx9-nova-lab/blob/main/README.md#ai-deploy
- 安装文档：https://github.com/FuchaZ/gx9-nova-lab/blob/main/docs/operations/install.md
- 回滚/救砖：https://github.com/FuchaZ/gx9-nova-lab/blob/main/docs/operations/recovery.md
- 构建文档：https://github.com/FuchaZ/gx9-nova-lab/blob/main/docs/operations/build.md
- 工具文档：https://github.com/FuchaZ/gx9-nova-lab/blob/main/tools/README.md
- LUT 烘焙脚本：https://github.com/FuchaZ/gx9-nova-lab/blob/main/tools/bake_s5l_gx9.py
- NOVAUI_M 原文件：https://raw.githubusercontent.com/FuchaZ/gx9-nova-lab/main/out/novaui-opt/NOVAUI_M.BIN
- 上游引导层（GX9__V15.bin 与 gx9_setpolicy.py，首次安装需要）Release：https://github.com/hoangphi01/novax9/releases/tag/v0.1.0
- 上游基座 NOVA GX9 v15.0 Release（对照/参考）：https://github.com/xwx-maker/nova/releases/tag/nova-gx9-v15.0

【总原则（必须遵守）】
1. 先检测我的真实环境，再决定命令和步骤。不要假设操作系统、目录、SD 卡盘符、Python 命令名（python/python3/py）或工具链位置；每个路径都用占位符或以实际探测结果为准。所有命令都要适配我的系统（Windows / macOS / Linux）。
2. 先读仓库文档再动手：至少读 README.md、docs/operations/install.md、docs/operations/recovery.md、docs/operations/build.md。以仓库文档为准；不要编造文件名、下载 URL、SHA-256、命令输出或成功结果。
3. 一次只推进一个阶段/检查点：先说明目的、要我在相机或电脑上做什么、预期现象和完成判据，等我确认后再继续。任何写 SD 卡、写 EEPROM、刷固件的操作前，先明确说明风险和将要改动什么，并问我是否继续。
4. 相机上的工程菜单操作（ROM BACKUP → DSC→SD / SD→DSC）和固件刷写（按住回放键开机）只能由我手动完成；你负责给出准确步骤、预期现象和完成判据，并在每步后等我反馈。不要尝试自动执行这些步骤。
5. 绝不使用别人的 GX9F.TXT / GX9A.TXT / GX9U.TXT；只能用我这台相机自己导出的备份。不要在任何日志或回复里输出这些文件的内容。
6. 写卡前先备份将被覆盖或删除的旧文件到电脑固定目录，写后逐文件读回或核对哈希；不要自动格式化 SD 卡；不要删除我的照片。
7. 任何校验失败、机型/固件不符、现象与预期不符时立刻停止，不要“再试试”或改用未知来源的二进制；把当前现象、文件列表和报错原文告诉我，并按 docs/operations/recovery.md 判断下一步。
8. 如果你没有终端/文件访问/网络能力，不要假装执行；改成一步一步给我可复制粘贴的命令，让我把输出贴给你。
9. 回复用简洁中文，编号步骤，别贴大段原始日志；命令写清预期输出；每阶段结束给我一句结论和下一步。

【阶段 0：先问我并检查前提】
先复述你的理解，然后确认以下事项（缺失的依赖先告诉我怎么检查/安装，等我同意再装）：
- 我的操作系统、可用的 shell、是否已装 git、Python 3.10+、`arm-none-eabi-gcc`（仅从源码构建 GX9LDR.BIN 需要）。
- 我是否已备份 SD 卡内容、是否可以在相机里格式化卡；确认相机菜单「设置 → 版本显示」显示的是 DC-GX9 / GX7 Mark III（MC282）和 Ver 1.5。只要不是这个机型和版本，立刻停止，不要继续。
- 电池是否满电；是否使用读卡器把 SD 卡接到电脑。
- 我是否以前刷过 novax9 持久化引导固件 / 装过 NOVA GX9（即“已解锁机身”）；不确定也没关系，后面会用安全方法判断。
- 是否需要自定义 LUT；如果需要，让我提供 .cube 文件夹路径（没有也可以先装）。

【阶段 1：获取或构建并核验资产】
1. 定位我的 gx9-nova-lab 仓库（我给你的目录或 clone 来的目录；不要假设固定路径）。如果还没有主仓库，请克隆 `https://github.com/FuchaZ/gx9-nova-lab.git`；需要源码构建时，请克隆分支 `feat/custom-lut-only`：`git clone -b feat/custom-lut-only https://github.com/FuchaZ/gx9-nova-lab.git gx9-nova-gx9`。
2. 获取当前版本的 GX9LDR.BIN（优先下载 Release，失败再源码构建）：
   - **优先**：从本仓库的 GitHub Releases（当前页面 https://github.com/FuchaZ/gx9-nova-lab/releases/tag/gx9-nova-v15.0.1 ，最新页 https://github.com/FuchaZ/gx9-nova-lab/releases/latest ，当前 tag `gx9-nova-v15.0.1`）下载 `gx9-nova-card.zip`（直链 https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/gx9-nova-card.zip ）和/或 `GX9LDR.BIN`（直链 https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/GX9LDR.BIN ）、`NOVAUI.BIN`（直链 https://github.com/FuchaZ/gx9-nova-lab/releases/download/gx9-nova-v15.0.1/NOVAUI.BIN ）。有 `gh` CLI 时可用 `gh release download gx9-nova-v15.0.1 -R FuchaZ/gx9-nova-lab`；否则用浏览器或 curl 从 release 页面下载。
   - 下载后核对：`GX9LDR.BIN` 必须为 120,736 B，SHA-256 = 97a8f208774b23c13a290039b6d8ae869a5d6f3bf4daebaba960efadcaf49aff。若 release 不可用、下载失败或哈希不符，再改用下面的源码构建：
     - clone 分支 `feat/custom-lut-only` 到单独的代码目录（例如与主仓库同级的 `gx9-nova-gx9`，但以实际探测为准）：`git clone -b feat/custom-lut-only https://github.com/FuchaZ/gx9-nova-lab.git gx9-nova-gx9`（在线分支页：https://github.com/FuchaZ/gx9-nova-lab/tree/feat/custom-lut-only ）。
     - 在它的 `gx9-studio/` 目录运行 `sh ./build.sh`。如果当前系统不能直接运行，根据我的系统选择 WSL / Git Bash / MSYS2 或说明如何安装 `arm-none-eabi-gcc` 后在可用的类 Unix shell 里构建；不要伪造二进制。
     - 产物应在 `gx9-studio/out/GX9LDR.BIN`。预期：120,736 B，SHA-256 = 97a8f208774b23c13a290039b6d8ae869a5d6f3bf4daebaba960efadcaf49aff。若构建失败或哈希不符：停下来报告完整报错，不要继续。
3. 准备 NOVAUI.BIN：
   - **优先**使用 Release 中的 `NOVAUI.BIN`，或主仓库 `out/novaui-opt/NOVAUI_M.BIN` 复制到资产目录时改名为 `NOVAUI.BIN`（261,146 B，SHA-256 = 1d4d341d181baa0858f38bcbb45fad20a5e00b6798ea575d2c3502f84a5c02d6）。
   - 如果该文件不存在，备选：`feat/custom-lut-only` 分支的 `gx9-studio/dist/NOVAUI.BIN`（321,924 B，SHA-256 = 209808f15dab64291e34d51b4118f3987b35646f75873556fa4a70497a7849eb）或 `out/novaui-opt/NOVAUI_C.BIN`（137,190 B，SHA-256 = 6b6ae4149633706681987ae6697e17cd16f44bc750451806a50c2af6d2c58e23）；在线获取 NOVAUI_M 可用 https://raw.githubusercontent.com/FuchaZ/gx9-nova-lab/main/out/novaui-opt/NOVAUI_M.BIN ；选备选时告诉我中文显示可能不如 M 版完整。
4. 仅首次安装（原厂机）需要准备（这两个上游文件不随本仓库 Release 分发，需从上游下载并核对）：
   - 修改版引导固件 `GX9__V15.bin`（文件名两条下划线）：从 https://github.com/hoangphi01/novax9/releases/tag/v0.1.0 下载，或执行 `gh release download v0.1.0 -R hoangphi01/novax9 -p GX9__V15.bin`。预期 102,538,240 B，SHA-256 = e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918。不要从其他来源拿。
   - 解锁脚本 `gx9_setpolicy.py`：从同一 release 页面 https://github.com/hoangphi01/novax9/releases/tag/v0.1.0 下载（`gh release download v0.1.0 -R hoangphi01/novax9 -p 'gx9_setpolicy.py'`，或用浏览器/curl 从 release 页面下载）。预期 15,743 B，SHA-256 = 0b182759bd1b56296fb77695715e70f9758ee7815784e357d936162028ed7f72。
5. 把我系统上实际存在的哈希工具（sha256sum / shasum / PowerShell Get-FileHash / Python hashlib）用于以上每个文件，逐项报告实际大小和 SHA-256 前 16 位；任何一项不符就停止。
6. 把核验过的文件整理到一个明确的临时资产目录（例如 `<工作目录>/assets/`），里面放齐 `GX9LDR.BIN`、`NOVAUI.BIN`；如果首次安装，再放 `GX9__V15.bin` 和 `gx9_setpolicy.py`；有 LUT 的话放 `LUTS/`（见阶段 4）。告诉我这个目录的实际绝对路径。

【阶段 2：判断部署路径（已解锁 vs 首次安装）】
- 如果我已经明确说过以前刷过 novax9 / 装过 NOVA GX9 → 直接进入阶段 4“写运行卡（升级）”，不需要刷机/EEPROM。
- 如果我不能确定：采用安全探测。先确认我卡上的数据已备份，然后按阶段 4 只把 `GX9LDR.BIN`、`NOVAUI.BIN`（和可选 `LUTS/`）写到 SD 卡根，插卡冷启动（拔电池约 30 秒）并长按 MENU/SET ≥ 0.5 秒：
  - 能进入 NOVA GX9 菜单 → 机身已解锁，探测同时就是升级完成，跳到阶段 5 验收。
  - 仍是原厂界面、不能进入 → 是未解锁机身，转到阶段 3 首次安装（探测写卡无副作用，不会改相机）。
- 注意：这一步仍然遵守“写前备份”，且不能动我卡上的照片。

【阶段 3：首次安装（仅未解锁的原厂 GX9 v1.5）】
严格按顺序，每一步先说明再等我确认：
1. 确认机型 MC282、官方固件 Ver 1.5、电池满电；SD 卡在相机内格式化（先确认我已备份卡上数据）。
2. 备份本机 EEPROM：关机插卡，模式转盘拨到 P。同时按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机（这是进入 service mode 的组合）；开机后松开；立即同时按 AF/AE LOCK + MENU/SET + 左方向键进入工程菜单。选择 ROM BACKUP → DSC→SD。关机取卡，卡根应出现 GX9F.TXT、GX9A.TXT、GX9U.TXT；把这三个文件复制到电脑上的永久母版目录，并记录大小和 SHA-256（不要显示文件内容）。
3. 生成解锁版三件套：用 `gx9_setpolicy.py` 对我备份的原始 GX9F.TXT 依次执行：`--verify`（应为 policy 0x0000）→ `--emit-edited` 生成候选 GX9F_policy1.txt → 对候选 `--verify`（应为 policy 0x0001）→ `--locate-policy`（确认只改 1 字节且定位为 0x01）。把解锁版重命名为 `GX9F.TXT`，和我原版的 `GX9A.TXT`、`GX9U.TXT` 一起复制到 SD 卡根目录；三个文件必须同时存在、缺一不可。写卡前先备份卡根已有文件。
4. 写回解锁状态：满电插卡，再次进入工程菜单（同第 2 步按键），选择 ROM BACKUP → SD→DSC；等待写回完成，关机取卡。确认完成后，删除 SD 卡根的三件套（电脑母版永久保留）。如果相机提示“读取错误请检查此卡”，先检查三件套是否齐全、文件名是否正确，不要反复尝试。
5. 刷写修改版引导固件：确认 `GX9__V15.bin` 已核对哈希并放在 SD 卡根（DC-GX9 文件名两条下划线；日版 DC-GX7MK3 须把同一文件原样改名为 `GX7M3V15.bin`（无下划线），二进制与哈希不变；卡根不要有其他固件文件）。关机、满电插卡，只按住回放键（▶）不放再拨电源开关开机（刷机不是 service mode 的按键组合）；出现 Ver. 1.6 更新提示时按确认。等待约 2 分钟，期间严禁断电、关机、拔卡或按键；相机会自动重启。明确告诉我：更新完成后菜单「版本显示」仍显示 Ver. 1.5 是正常现象，不是失败。之后关机取卡，立刻删除卡根对应的引导固件文件（`GX9__V15.bin` 或日版 `GX7M3V15.bin`）。
6. 继续到阶段 4 写运行卡。

【阶段 4：写运行卡（升级 / 首次安装第 6 步）】
1. 先确认目标 SD 卡：列出卷标、文件系统、剩余空间，让我确认盘符/挂载点就是我这张卡（不要凭猜测操作）。
2. 备份卡根现有的 GX9LDR.BIN、NOVAUI.BIN、NOVALUTS.BIN（如有）、GX9CFG.BIN（如有）和整个 LUTS/ 到电脑固定目录。
3. 清理旧版遗留（先备份再删）：NOVAHOLD.CFG、NOVAHOLD.LOG、NOVALANG.BIN、NOVAUI.CFG、NOVAUI.LUT、GX9BOOT.RUN、NOVADBG.TXT；保留 GX9CFG.BIN 和我的 LUTS/。
4. 把核验过的 `GX9LDR.BIN`、`NOVAUI.BIN` 复制到 SD 卡**根目录**；可选把 `LUTS/1..64.S5L` 放在卡根 `LUTS/`（总数不超过 64；纯自定义构建不需要 NOVALUTS.BIN）。写前把新增/替换/删除清单（文件、大小、SHA-256 前 16 位）给我看，我确认后再写；写后逐文件读回核对。macOS 上注意安全弹出前清理 `._*` 资源文件。
5. 安全弹出 SD 卡，插回相机，拔掉电池约 30 秒再装回电池开机（冷启动；GX9 电源开关是软关机，不拔电池不生效）。

【阶段 5：验收、LUT 与收尾】
1. 相机取景约 1 秒后，长按 MENU/SET ≥ 0.5 秒：应进入 NOVA GX9 菜单；长按 AF/AE ≥ 0.6 秒：应唤出 LUT 浮窗。可到「显示 → 极简取景 HUD」打开 HUD 检查。若菜单/浮窗没出现，按 README 的排查清单逐项检查（卡根文件、冷启动、SHA-256、旧文件残留），不要盲目重刷。
2. 可选 LUT（只有我提供 LUT 文件时做；没有或转换失败就跳过，不影响主安装）：
   - **格式**：只支持 3D `.cube`（`LUT_3D_SIZE` 2–65；含 `LUT_1D_SIZE` 的 shaper LUT 不支持）。`.vlt` 烘焙脚本未实现，必须先让我用 Resolve/其他 LUT 工具导出为 `.cube`（不要直接改扩展名）；转换不了就跳过 LUT。
   - **准备输入目录**：建一个临时目录（如 `<工作目录>/cubes/`），只放要装的 `.cube` 文件（不要放 `.vlt`、子目录或无关文件；`--batch` 只扫描目录第一层，遇到 `.vlt` 会报错退出）。确认文件数 1..64，且不超过卡上 LUT 总槽位 64。
   - **烘焙到 S5L**：卡根 `LUTS/` 为空时运行 `python tools/bake_s5l_gx9.py --batch <cubes目录> --out-dir <SD卡>/LUTS --nova-slots --start 1 --size 17`。如果卡上已有 LUT：先列出 `LUTS/*.S5L` 占用情况，找连续空闲槽号，备份原文件后用 `--start <第一个空闲槽号>`；不要覆盖已有槽位，剩余槽位不足就停止并告诉我。`S5L.TXT` 是辅助清单（相机按 `LUTS\1..64.S5L` 文件名扫描，不依赖它），可备份并在需要时手工合并。
   - **校验**：每个输出 `N.S5L` 应为 22,660 B（17³），`LUTS/` 总数 ≤ 64，脚本会写 `LUTS/S5L.TXT`；运行前把“输入文件 → 输出槽位/文件名”清单给我确认，写前备份、写后核对数量/大小/SHA-256，并可用 `python tools/bake_s5l_gx9.py --info <文件>` 检查。
   - **中文标题**：标题取 `.cube` 的 `TITLE`（≤23 UTF-8 字节）或文件名；NOVAUI_M 621 汉字未覆盖的字会缺字，先告诉我并记下，不要假装显示正常；需要时用 `tools/rebuild_novaui_misans.py --lut-dir <cubes目录> --update-extra-file ...` 重建 NOVAUI（见 docs/operations/build.md）并重新核对哈希。
3. 给我一份最终完成清单：卡根文件列表与实际 SHA-256、是否执行过首次安装（机身是否已解锁）、相机验收结果、后续如何添加/替换 LUT。
4. 告诉我回滚方式：拔卡，或开机时按住 DISP 1 秒，可让本次启动回到原厂；临时停用可删/改名 GX9LDR.BIN；彻底恢复原厂需要用我电脑里的 EEPROM 母版 GX9F/A/U.TXT 写回并刷回官方 v1.5 固件（详见 docs/operations/recovery.md）。异常（黑屏、反复重启、连续咔哒异响）时立刻同时拔电池和 SD 卡并停止操作。

现在先不要执行任何写卡/刷机操作。请先用中文复述你对任务的理解，向我提出阶段 0 需要确认的问题，并说明你接下来准备按什么顺序做。
```
<a id="upgrade"></a>
### 升级 / 更新（已解锁机身）

适用于已经刷过 `GX9__V15.bin`（novax9 持久化引导固件）的相机——**不需要再刷机**。

1. 备份卡根现有的 `GX9LDR.BIN`、`NOVAUI.BIN`、`GX9CFG.BIN` 与 `LUTS/`（旧 `NOVALUTS.BIN` 如有也一并备份）。
2. 把以下文件复制到 **SD 卡根目录**（不要放进文件夹）：
   - `GX9LDR.BIN`：当前 v15.0 移植构建（`97a8f208…`，120,736 B，**真机验证通过 2026-12-17**）；上一版 `c55b8ddd…`（106,592 B）；旧构建见 [`docs/status.md`](docs/status.md) / [`CHANGELOG.md`](CHANGELOG.md)
   - `NOVAUI.BIN`：精简版 M（`1d4d341d…`，261,146 B，MiSans 621 汉字）；备选 C（`6b6ae414…`，137,190 B）或原版（`209808f1…`，321,924 B）
   - `LUTS/`：放你自己的自定义 LUT（`1.S5L..64.S5L`，最多 **64** 个；`.cube` 放 `1.CUB..64.CUB` 或卡根 `CUSTOM1..8.CUB` 也可直接识别）；不需要 `NOVALUTS.BIN`；以前的 56 个内置 S5L 不用再拷，拷了也会当作普通自定义 LUT 显示
   - **配置兼容**：旧 `GX9CFG.BIN` 升级到纯自定义构建时只保留界面/水印设置；旧内置槽位的收藏与 LUT 配方会被重置（新版本会自动写回 `GX9CFG.BIN`）
3. 如果之前用过旧的 navv 路线，清理卡根旧文件：`NOVAHOLD.CFG`、`NOVAHOLD.LOG`、`NOVALANG.BIN`、
   `NOVAUI.CFG`、`NOVAUI.LUT`、`GX9BOOT.RUN`。`GX9CFG.BIN` 可保留。
4. 安全弹出 SD 卡，插回相机；**拔掉电池等约 30 秒**，再装回电池开机（GX9 的电源开关是软关机，必须冷启动）。
5. 进入取景约 1 秒后，**长按 `MENU/SET` ≥ 0.5 秒**进入 NOVA GX9 菜单；**长按 `AF/AE` ≥ 0.6 秒**唤出 LUT 浮窗。

<a id="first-install"></a>
### 首次安装（全新 NOVA GX9 用户）

适用于**原厂 DC-GX9 / 日版 DC-GX7MK3（`MC282`）官方固件 v1.5**。需要：满电电池、SD 卡（建议先在相机内格式化）、一台电脑。

> [!CAUTION]
> 首次安装会写入 EEPROM policy（1 字节）并刷写一次修改版引导固件——这是整个流程中**唯一有风险**的阶段。
> 每一步都要使用**你自己相机**备份的数据；**切勿使用别人的 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`**（内含本机校准数据）。

#### 第 1 步：核对机型、固件版本与电量

- 相机菜单 **设置 → 版本显示**：确认官方固件严格为 **Ver. 1.5**（低于 1.5 请先升级官方固件）。
- 电池满电（3 格）；准备一张稳定的 SD 卡，建议先在相机内格式化。

#### 第 2 步：备份原厂 EEPROM（`DSC → SD`）

1. 关机，插入 SD 卡，顶部模式转盘拨到 **`P`**。
2. **进入 service mode**：**同时按住** `右方向键（WB）` + `回放键（▶）` + `AF/AE LOCK` 不放，再拨动电源开关开机（service mode 下屏幕为黑屏，USB 枚举 `04DA:2370`）。
3. **进入工程菜单**：开机后松开按键，立即**同时按下** `AF/AE LOCK` + `MENU/SET` + `左方向键`。
4. 选择 **`ROM BACKUP` → `DSC → SD`**：卡根生成 `GX9F.TXT`、`GX9A.TXT`、`GX9U.TXT`。
5. 关机取卡，把这 3 个文件完整复制到电脑安全位置**永久备份**（恢复原厂的唯一母版）。

> **按键区分**：进入 service mode / 工程菜单用「右方向键（WB）+ 回放键（▶）+ AF/AE LOCK」开机，随后「AF/AE LOCK + MENU/SET + 左方向键」；刷写固件则是「**只按住回放键（▶）开机**」，两者不要混用。

#### 第 3 步：生成解锁版 `GX9F.TXT`

在电脑上运行 `gx9_setpolicy.py`，把 policy word `0xc00d` 由 `0x0000` 改为 `0x0001`（只改 1 个字节）：

```bash
python3 gx9_setpolicy.py --verify 你的备份/GX9F.TXT
python3 gx9_setpolicy.py --emit-edited 你的备份/GX9F.TXT 你的备份/GX9F_policy1.txt
python3 gx9_setpolicy.py --verify 你的备份/GX9F_policy1.txt
python3 gx9_setpolicy.py --locate-policy 你的备份/GX9F_policy1.txt
# 确认输出包含 policy byte 0x01 后，把 GX9F_policy1.txt 重命名为 GX9F.TXT
```

把解锁版 `GX9F.TXT`、原版 `GX9A.TXT`、原版 `GX9U.TXT` **三件套**一起放到 SD 卡根目录
（缺 `GX9A.TXT` / `GX9U.TXT` 会报“读取错误请检查此卡”）。

#### 第 4 步：写回解锁策略（`SD → DSC`，仅需一次）

1. 满电插入 SD 卡，按第 2 步的方法再次进入工程菜单。
2. 选择 **`ROM BACKUP` → `SD → DSC`**，等待写回完成，关机取卡。
3. 删除卡根的 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`（电脑母版永久保留）。

#### 第 5 步：刷写引导固件 `GX9__V15.bin`（日版改名 `GX7M3V15.bin`）（仅需一次）

> [!CAUTION]
> **必须先完成第 4 步策略解锁，才能执行本步骤！** 刷写约 2 分钟，全程禁止断电、关机、拔卡或碰任何按键。

1. 从 [`hoangphi01/novax9` v0.1.0 release](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0) 下载 `GX9__V15.bin`，
   核对 SHA-256：`e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918`。
2. 确认文件名按机型区分：DC-GX9 必须是 **`GX9__V15.bin`**（`GX9` 与 `V15` 之间是**两条下划线**）；日版 DC-GX7MK3 必须是 **`GX7M3V15.bin`**（无下划线，把同一个文件原样改名即可，内容与哈希不变）。复制到 SD 卡根目录。
3. **进入刷机（固件更新）**：关机、满电插卡，**只按住回放键（▶）不放，再拨动电源开关开机**（不是 service mode 的组合键）；屏幕提示 **Ver. 1.6 更新**，确认。
4. 等进度条走完、相机自动重启。**更新完成后，相机菜单「版本显示」仍然显示 `Ver. 1.5`——这是正常现象，不是刷机失败。**
5. 关机取卡，**立刻删除卡根对应的引导固件文件**（`GX9__V15.bin` 或 `GX7M3V15.bin`，避免以后误触发更新提示）。

#### 第 6 步：拷入卡运行时文件并冷启动

1. 把 `GX9LDR.BIN`（v15.0 移植版 `97a8f208…`，120,736 B，真机验证通过 2026-12-17）、`NOVAUI.BIN`（精简版 M `1d4d341d…`，261,146 B）复制到 SD 卡根目录，
   并把你的自定义 LUT（`1.S5L..64.S5L`，最多 64 个）放进卡根 `LUTS/`（不需要 `NOVALUTS.BIN`；旧版 v2 可回退使用 `8448c9ae…` + `NOVALUTS.BIN`）。
2. 插回 SD 卡，**拔掉电池等约 30 秒**再装回电池开机（彻底冷启动）。
3. 取景约 1 秒后，**长按 `MENU/SET` ≥ 0.5 秒**进入 NOVA GX9；如需极简 HUD，到 **显示 → 极简取景 HUD** 打开。
4. **长按 `AF/AE` ≥ 0.6 秒**唤出 LUT 浮窗。

<a id="build-from-source"></a>
### 从源码构建

> 只安装不需要自己构建：直接下载 [GitHub Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/latest) 的 `gx9-nova-card.zip` 即可。以下是自行构建 / 研究源码时使用。

不用发布二进制，也可以从 `feat/custom-lut-only` 分支（已合并上游 `nova-gx9-v15.0` 基座 + 统一 S5L 基础 + 纯自定义 LUT 改造：移除内置 56 款/7 分类与 NLUT/GX9L 回退，UI 改为纯自定义 LUT 卡片与代码绘制的 LUT 图标）自行构建：

```bash
git clone -b feat/custom-lut-only https://github.com/FuchaZ/gx9-nova-lab.git gx9-nova-gx9
cd gx9-nova-gx9/gx9-studio
./build.sh
# → out/GX9LDR.BIN（120,736 B，SHA-256 97a8f208…）
```

- 依赖：`arm-none-eabi-gcc`（本机或 `gx9-studio/toolchain/`）与 `python3` / `python`；
  构建末尾自动运行 `tools/verify_gxld.py`（GXLD 头 / 内存上限 / 零 FPU）。
- 约束：image ≤ 224 KiB（`0x38000`）；`__bss_end ≤ 0x047df000`（当前 v15.0 移植构建 `__image=0x04758000..0x047757a0`、`__bss=0x047757a0..0x047dc520`，距 `0x047df000` 余 10,976 B、距 `0x047e0000` 余 15,072 B）。详细步骤与 host 测试见 [`docs/operations/build.md`](docs/operations/build.md)。
- 只构建 `GX9LDR.BIN`；`NOVAUI.BIN` 用 Release 的 M 版（`1d4d341d…`，261,146 B）或 `main` 分支 `out/novaui-opt/NOVAUI_M.BIN` 改名即可；LUT 用 `tools/bake_s5l_gx9.py` 从 `.cube` 烘焙。

<a id="usage"></a>
## 使用说明

| 想做什么 | 操作 |
|---|---|
| 打开 NOVA GX9 菜单 | 取景页 **长按 `MENU/SET` ~0.5 秒**（短按仍是原厂菜单） |
| 退出菜单 / 立即抓拍 | **半按快门** 或 **`DEL` / `Q.MENU`**；触摸左上角 `◀ 返回` |
| 唤出 LUT 浮窗 | **长按 `AF/AE` ~0.6 秒** |
| 退出 LUT 浮窗 | `Fn2` / `DEL` / `Q.MENU`，或半按快门（v2 不再弹相机 Q.MENU） |
| 浮窗内进入 LUT 微调页 | 按 `DISP`；微调页按 `DEL` / 触摸左上返回回到浮窗 |
| 进入胶卷架 | 主页按 `DISP` 或 `Fn1`；浏览不改变当前 LUT，`SET` / 再次点选卡片才应用 |
| 本次开机跳过 NOVA | 开机时**按住 `DISP` 1 秒**；或直接拔卡 |

<a id="lut-float"></a>
### LUT 浮窗 v2 操作

| 操作 | 按键 |
|---|---|
| 移动行（LUT 列表） | `↑/↓` 或拨盘；长按连续（450 / 250 ms） |
| 选择并生效 | 移动即应用当前类别 LUT；选到 `OFF` 关闭 LUT |
| 调整强度 | `←/→`，每档 ±10% |
| LUT 开关 | `AF/AE` |
| 应用并收起 | `SET` |
| 进入 LUT 微调页 | `DISP`（微调页 8 行；`DEL` / 触摸左上返回回到浮窗） |
| 退出浮窗 | `Fn2` / `DEL` / `Q.MENU` 或半按快门 |
| 持久化 | 自动写入卡根 `GX9CFG.BIN` |

- 浮窗版式：320×368 @ (52,56)，8 行 × 34 px，烟熏玻璃 alpha 148，琥珀配色，字体复用 `NOVAUI.BIN`。
- 兼容「显示 → 极简取景 HUD」开 / 关；关闭浮窗后无残留。
- EVF / HDMI 非 1:1 视图不绘制浮窗（仍可唤起 / 按键 / 退出）。

### NOVA GX9 主菜单速查（v15.0 基座）

| 场景 | 实体按键 / 波轮 | 全屏触摸 |
|---|---|---|
| **主菜单（Home）** | `↑↓←→` 移动焦点；焦在 LUT 时波轮切换 LUT、焦在浓度时波轮调浓度（0–100%）；`DISP` / `Fn1` 进胶卷架；`AF/AE LOCK` 收藏；`SET` 进入子菜单或开关 LUT | 点 LUT 两侧 `◀ ▶` 切 LUT、点图标开关、点列表标签进胶卷架、点 `★` 收藏、拖动浓度条 |
| **胶卷架（双栏，无感浏览）** | 左侧 `↑↓` / 波轮切分类（`★ 收藏`、`我的 LUT` 等），`→` / `SET` 进入右侧网格；`↑↓←→` 浏览不改变当前 LUT，`SET` 或再次点选已选中卡片才应用；`AF/AE LOCK` 收藏；`DEL` 返回 | 点击分类、点击卡片浏览、再次点击确认应用 |
| **LUT 微调 / 专业调整 / HSL** | `↑↓` 选参数行，`←→` 或波轮调节；`DISP` 隐藏菜单全屏对比实时取景；`AF/AE LOCK` 归零 / 重置；`DEL` 返回 | 直接拖动滑块、点 8 色段色块切换 HSL 通道 |
| **显示设置 / 个性化** | 第 1 行 `语言 / Language` 切换中英；可调 8 套主题、界面缩放、导航栏、极简取景 HUD；个性化页含水印开关、水印编辑与 `M43` / `LUMIX` 徽标切换 | 点左侧主题色圆点换肤、点右侧设置行 |
| **工具 → 屏显校色** | 24 色 sRGB 色卡 + 15 轴微调；`SET` 原色对比、`DISP` 放大色块、`AE` 重置、`Fn1` 切换 LCD / RAM 实时（重启复原） | 点击色块、拖动/点按微调，触摸返回 |

完整菜单说明以基座文档为准：[`xwx-maker/nova` README](https://github.com/xwx-maker/nova/blob/nova-gx9/README.md)。

### 自定义 LUT（纯自定义构建，S5L / .cube，上限 64）

- **LUT 总数上限 64**；纯自定义构建（`feat/custom-lut-only`）不再内置 56 款胶卷与 7 大分类：
  SD 卡 `A:\LUTS\1.S5L .. 64.S5L`（`.cube` 可放 `1.CUB .. 64.CUB`，或卡根 `CUSTOM1..8.CUB`）全部是你自己的 LUT。
- 打开 NOVA GX9 菜单 → 主页 `DISP` 或 `Fn1` 进 **胶卷架** → 左侧选 **`我的 LUT`** → 浏览不改变当前 LUT，`SET` 或再次点选卡片才应用；
  侧栏为 `★ 收藏` 与 `我的 LUT` 两个标签，卡片图标是代码绘制的 LUT 图标（不依赖 `NOVAUI.BIN` 胶卷罐精灵）。
- 浮窗（长按 `AF/AE`）同样只显示当前列表（收藏 / 我的 LUT），行标签为 `S5L` / `CUB`；HUD 与水印显示自定义 LUT 名。
- 添加 `.cube` LUT：用 [`tools/bake_s5l_gx9.py`](tools/bake_s5l_gx9.py) 离线烘焙为 S5L（17³，22,660 B/张，
  比机内直接解析 `.cube` 快约 20×）；`.vlt` 不支持，需先用 Resolve 等工具导出为 `.cube`（不要直接改扩展名）。输入目录只放第一层 `.cube` 文件：
  ```bash
  python tools/bake_s5l_gx9.py --batch your_cubes/ --out-dir <SD卡>/LUTS --nova-slots --start 1 --size 17
  ```
  空卡/空 `LUTS/` 从 1 开始；已有 LUT 时先列出占用槽位、找连续空闲槽后用 `--start <空闲槽号>`，不要覆盖已有槽位。`LUTS` 总数 ≤ 64；`.cube` 直接放 `A:\LUTS\1..64.CUB` 仍可兜底（较慢，不推荐）。
- 旧卡根 `LUT00..03.S5L` 请改名/复制为 `A:\LUTS\1.S5L` 等编号。

<a id="update-rollback"></a>
## 更新与回滚

| 场景 | 做法 |
|---|---|
| **更新卡载荷** | 替换卡根 `GX9LDR.BIN`（+ `NOVAUI.BIN` 如需；`LUTS/1..64.S5L` 保留）→ **拔电池约 30 秒冷启动**；`GX9CFG.BIN` 与 `LUTS/` 保留 |
| **临时停用** | 拔卡，或删除 / 改名卡根 `GX9LDR.BIN`；开机时按住 `DISP` 1 秒可跳过本次加载 |
| **3 次启动失败自动熔断** | `GX9BOOT.RUN` 连续 3 次启动失败后自动跳过加载；排除问题后删除该文件即可恢复 |
| **彻底恢复原厂** | 把电脑里保存的原厂母版 `GX9F.TXT` 拷回卡根 → 工程菜单 `ROM BACKUP → SD → DSC` 写回 EEPROM → 刷回松下官方 v1.5 固件 |

<a id="safety"></a>
## 安全与恢复

- **仅限 DC-GX9 / GX7 Mark III（`MC282`）官方固件 v1.5（`0x0151`）**；引导固件与主程序均做硬编码校验，**切勿跨机型 / 跨版本**。
- **首次安装的唯一持久改动**是 EEPROM policy（1 字节）与引导固件刷写；务必满电、按顺序操作，刷写约 2 分钟不要断电 / 拔卡。
- **绝不要使用别人的 EEPROM 备份**（`GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`）：内含本机独一无二的校准数据。
- 若出现**反复重启或机身连续“咔哒”异响**（IBIS 反复通电）：**立刻同时拔出电池与 SD 卡**，静置 20 秒后仅装电池开机检查。
- **卡载荷只改 RAM**：异常时拔卡 / 拔电池即回到原厂；无卡时相机就是普通 GX9。
- 黑屏 / 变砖事故的唯一可靠救回流程：拔电池 ≥ 2 分钟 → 卡根放回滚包 → **先插卡** → 按住
  `PLAYBACK + Q.MENU` → 上电 → 进回放模式 → 更新确认（事故态下 service mode / 回放更新入口可能无效，不要只指望按键组合兜底）。
- 完整决策树、回滚与刷机规则：[`docs/operations/recovery.md`](docs/operations/recovery.md)；
  安装/升级/用卡速查：[`docs/operations/install.md`](docs/operations/install.md)；
  历史事故复盘：[`archive/docs/operations/postmortem-2026-12-11.md`](archive/docs/operations/postmortem-2026-12-11.md)。

<a id="faq"></a>
## 常见问题（FAQ）

<details>
<summary><b>我已经刷过 novax9 引导固件，还需要重新刷机吗？</b></summary>

不需要。只要把新的卡根文件（`GX9LDR.BIN`、`NOVAUI.BIN` 与 `LUTS/` 下的 S5L 文件）复制到 SD 卡根目录，拔电池约 30 秒冷启动即可。
详见[升级 / 更新](#upgrade)。
</details>

<details>
<summary><b>为什么刷完 Ver. 1.6 后，菜单「版本显示」还是 1.5？</b></summary>

这是完全正常的。`GX9__V15.bin` 用 `0x0160`（Ver 1.6）的包头通过原厂版本校验，但机身版本号仍显示 `Ver. 1.5`。
只要刷写过程完整结束、相机能正常启动取景，就是成功的。
</details>

<details>
<summary><b>会不会变砖？怎么救回？</b></summary>

卡载荷运行时只改 RAM，拔卡 / 按住 `DISP` 开机 / 拔电池都会回到原厂；风险集中在首次安装的 EEPROM policy 写回与引导固件刷写。
请严格按[首次安装](#first-install)步骤（满电、不要中断）执行；事故救回见[安全与恢复](#safety)与 [`docs/operations/recovery.md`](docs/operations/recovery.md)。
</details>

<details>
<summary><b>怎么彻底恢复原厂（卸载）？</b></summary>

1. 把电脑里永久保存的**原厂母版** `GX9F.TXT` 拷回 SD 卡根目录；
2. 进入工程菜单 → `ROM BACKUP → SD → DSC` 写回原厂 EEPROM；
3. 刷回松下官方 v1.5 固件。
只想到此为止的话，拔卡或删掉卡根 `GX9LDR.BIN` 就够了（相机按原厂方式启动）。
</details>

<details>
<summary><b>插卡后没有进入 NOVA / 长按 MENU/SET 没反应？</b></summary>

按顺序检查：
- 文件是否在 **SD 卡根目录**（不能套在文件夹里）；
- 是否清理了旧 navv 文件（`NOVAHOLD.CFG`、`NOVALANG.BIN` 等）或旧版的 `GX9BOOT.RUN`；
- 是否真的冷启动（拔电池约 30 秒）；
- 卡根是否同时有 `GX9LDR.BIN` + `NOVAUI.BIN` + `LUTS/1..64.S5L`（自定义，总数 ≤ 64；也可以没有 LUT，界面会显示空态），且校验与[文件清单](#files)一致；
- 若是把卡换到别的电脑上改过文件，先在相机内重新插卡 / 格式化后再试。
仍无法解决时，到 [Issues](https://github.com/FuchaZ/gx9-nova-lab/issues) 反馈（附相机型号、固件版本与卡根文件列表）。
</details>

<details>
<summary><b>LUT 浮窗怎么没显示？</b></summary>

- 确认卡上的 `GX9LDR.BIN` 是**当前 v15.0 移植构建**（`97a8f208…`，120,736 B），不是上游基础 v15.0（`4a424c4d…`）或旧版 v12.0（`e3e71b60…`）；
- 在取景页**长按 `AF/AE` 约 0.6 秒**才唤出（不是短按，短按仍是相机的 AE 锁）；
- 在 EVF / HDMI 非 1:1 视图下浮窗不绘制（回到 LCD 取景或 1:1 视图即可）。
</details>

<details>
<summary><b>会影响 RAW 或普通拍照吗？</b></summary>

- 不启用任何 NOVA 功能时，照片与视频与原厂一致。
- 胶片 LUT、颗粒、暗角、水印等只作用于实时取景与机内直出 JPEG；**RAW 原始文件不被修改**。
</details>

<details>
<summary><b>为什么菜单在自动亮度下会轻微闪烁？</b></summary>

这是社区（`novax9` 作者）报告的观察：自动亮度开启时用方向键 / 拨盘切菜单可能轻微闪烁，把屏幕亮度设为**固定预设**后不闪。
我们在本机尚未对这一现象做受控复验；遇到时可先把屏幕亮度改为手动固定值对照。记录见
[`docs/open-issues.md`](docs/open-issues.md) 的 N5。
</details>

<details>
<summary><b>支持什么 SD 卡？卡上需要哪些文件？</b></summary>

普通 SD 卡即可（建议相机内格式化；拔卡前安全弹出）。纯自定义 LUT 构建卡根需要
`GX9LDR.BIN` + `NOVAUI.BIN` + 你的 `LUTS/1..64.S5L`（合计 LUT 上限 **64**，可为空）；不需要 `NOVALUTS.BIN`；
`GX9CFG.BIN` 运行时自动生成。
</details>

<a id="known-limits"></a>
## 已知限制（v15.0 基座 + LUT 浮窗 v2）

- **基座 v15.0**：水平仪 RAM 补丁、M 档测光偏差、闪光灯 / 测光图标等新增功能经上游主机测试 / ARM 模拟（水平仪 240 组对照），仍需更多实机反馈；Fn1 首页预览未移植；自定义 HUD 实时直方图仍可能为空；横拍画框水印为实现 0% 拉伸会轻微裁切上下边缘（可用「角标文字」或「复古日期」，RAW 不动）；EVF 下自定义 HUD 按视口缩放，原生 Fn 抽屉避让仅 3:2 背屏生效。
- **LUT 浮窗 v2 / LUT**：EVF / HDMI 非 1:1 不显示；LUT 上限 **64**，自定义 LUT 单槽缓存（A→B→A 会重读约 22.6 KB）；v15.0 移植构建 `97a8f208…` 真机验证通过 2026-12-17；单台国行 GX9 验证。
- 完整清单与判据：[`docs/open-issues.md`](docs/open-issues.md)（现行路线 N1–N6）；历史构建与证据见 [`docs/status.md`](docs/status.md) / [`CHANGELOG.md`](CHANGELOG.md)。

<a id="developers"></a>
## 面向开发者与研究者

本仓库同时是 GX9 固件逆向、工具链与真机实验的知识库；文档唯一入口是 [`docs/README.md`](docs/README.md)。

| 想看 | 去哪 |
|---|---|
| 谁是谁、底包分层与引用规则 | [`docs/project-map.md`](docs/project-map.md) |
| 现行 nova-gx9 三层架构 | [`docs/architecture.md`](docs/architecture.md) |
| 当前状态、镜像与证据 | [`docs/status.md`](docs/status.md) |
| 未解问题 / 下一步 | [`docs/open-issues.md`](docs/open-issues.md) · [`docs/roadmap.md`](docs/roadmap.md) |
| 底包来源 hash 核对 | [`docs/analysis/nova-gx9.md`](docs/analysis/nova-gx9.md) §3.1 |
| LUT 浮窗接入点与验证记录 | [`docs/analysis/lut-float-nova-gx9.md`](docs/analysis/lut-float-nova-gx9.md) |
| 安装 / 升级 / 用卡速查 | [`docs/operations/install.md`](docs/operations/install.md) |
| 构建与 host 测试 | [`docs/operations/build.md`](docs/operations/build.md) |
| 刷机 / 回滚 / 救砖 | [`docs/operations/recovery.md`](docs/operations/recovery.md) |
| git 远端与分支约定 | [`docs/operations/git-remotes.md`](docs/operations/git-remotes.md) |
| 历史文档 / 旧构建 / 旧源码 | [`archive/README.md`](archive/README.md) · [`archive/legacy/README.md`](archive/legacy/README.md) |

**分支与目录**

| 位置 | 内容 |
|---|---|
| `main` | 文档 / 工具 / 知识库基线（本 README 所在分支）；2026-12-18 起也已合并 `feat/custom-lut-only` 的源码树（`gx9-studio/` 等，含 DC-GX7MK3 兼容修复） |
| `feat/custom-lut-only` | **现行可构建源码**（v15.0 基座 + 纯自定义 LUT + 浮窗 v2 + 中文修复 + GX7MK3 机型白名单；`97a8f208…`，120,736 B）；含 `gx9-studio/`、`build.sh` |
| `feat/lut-float` | 历史可构建源码（统一 S5L LUT 基础） |
| `../gx9-nova-gx9/` | 本地代码 worktree（`feat/custom-lut-only`，与 `gx9-studio/` 对应） |
| `docs/` · `archive/` | 现行文档（[`docs/README.md`](docs/README.md)）/ 历史文档与旧源码（[`archive/README.md`](archive/README.md)） |
| `gx9-win/` | **项目官方安装工具（Windows）**：C# WinForms「NOVA GX9 固件刷入助手」v1.3.1（内置 v15.0 + GX7MK3 兼容载荷、顶栏独立「LUT 转换」入口，递归定位新分享包目录；原生 Windows 向导；写卡安全事务/自动回滚/恢复写卡前/集成 LUT/自动更新；源码 + `build.ps1` + `tools/package-dist.ps1`） |
| `gx9-mac/` | **项目官方安装工具（macOS）**：同一助手的 macOS 版 v1.3.1（纯 Python 标准库 + Tkinter；`/Volumes` + `diskutil` 卷探测、同样的安全事务/恢复/LUT/自动更新；`build-mac.sh` + GitHub Actions `.github/workflows/build-mac.yml` 构建 `.app`） |
| `gx9-tool/` · `tools/` · `usb/` | 旧版实验性 Python 工具（已被 `gx9-win/` / `gx9-mac/` 取代，仅保留参考）/ 离线工具 / service-mode 工具（慎用） |
| `archive/legacy/` | 旧 navv 载荷源码、补丁、探针与早期研究脚本（历史参考） |
| `out/` | 卡包、真机日志、实验产物（索引 [`out/README.md`](out/README.md)；大二进制不入库） |
| `.nova-src/` | `frxncyyy/nova` 本地只读克隆（不入库） |

**开发验证**：`gx9-studio/build.sh` 末尾自动运行 `tools/verify_gxld.py`；host 测试在 `gx9-studio/tools/`
（`test_float.c`、`test_host.c`、`sim_ui.c`）；文档链接检查：`python tools/check_docs_links.py`。
LUT 浮窗 v2 的真机记录见 [`out/hwlogs/20261215-lut-float-test1/README.md`](out/hwlogs/20261215-lut-float-test1/README.md)；
迁移记录见 [`out/hwlogs/20261215-nova-gx9-migration/README.md`](out/hwlogs/20261215-nova-gx9-migration/README.md)。
下一步路线是“在 nova-gx9 基座上结合 luminol”，参考 [`docs/analysis/luminol.md`](docs/analysis/luminol.md)。

<a id="disclaimer"></a>
## 免责声明与风险告知

**请在使用前完整阅读本节。安装、刷写或继续使用即表示你已知悉并接受以下全部条款；如不同意，请立即停止操作并恢复官方固件。**

- **非官方社区项目**：本项目是第三方开源/社区项目，与 Panasonic Corporation 及其关联公司不存在任何隶属、合作、授权、赞助或背书关系；Panasonic、LUMIX 等名称和商标归其各自权利人所有。
- **高风险操作**：首次安装需要修改 EEPROM policy 并刷写修改版引导固件；写卡、运行卡载荷、刷入第三方固件、使用自定义 LUT 等操作均存在风险，可能导致相机无法开机、启动循环、黑屏、功能异常、硬件损坏、保修失效，以及拍摄数据、配置或校准数据丢失。文档中的步骤、校验与恢复方法仅为经验分享，不保证在任意机器、固件版本、地区/批次、SD 卡、电池或操作环境下都能成功或可恢复。
- **适用条件与用户责任**：本项目仅适用于 Panasonic Lumix DC-GX9 / GX7 Mark III（内部型号 MC282）且官方固件为 v1.5（0x0151）的相机。用户应自行确认机型与固件版本、自行备份本机 EEPROM（`GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`）和 SD 卡数据，绝不使用他人的 EEPROM 备份；是否安装、刷机或继续使用以及由此产生的一切后果，均由用户自行判断并承担。
- **按现状提供、不提供担保**：本项目及其代码、文档与二进制资产按「现状（AS-IS）」和「现有（AS-AVAILABLE）」提供，不作任何明示或默示的担保，包括但不限于适销性、特定用途适用性、所有权、不侵权、无缺陷、不中断、可恢复或设备/数据安全方面的担保。使用本项目不能替代官方固件与官方更新流程。
- **责任限制**：在法律允许的最大范围内，项目作者、维护者、贡献者、许可方及任何分发者均不对因使用、误用、无法使用或依赖本项目而产生的任何直接、间接、附带、特殊、惩罚性或后果性损害承担责任，包括但不限于设备损坏、变砖、维修或更换费用、保修失效、数据丢失、利润损失或第三方索赔。
- **合规与第三方许可**：使用者应遵守所在地区法律法规及本项目与上游项目的许可条款；引导层和第三方资产的权利义务以各自上游许可及 [`NOTICE`](NOTICE) 为准。若不同意本节任何内容，请勿安装、刷写或使用本项目。

<a id="credits"></a>
## 来源、致谢与许可

- **引导层：`hoangphi01/novax9`** — DC-GX9 持久化引导固件 `GX9__V15.bin`、`0x047e0000` loader、
  `gx9_setpolicy.py` 与 `NOVALUTS.BIN`。我们使用的引导层文件与其 v0.1.0 release 同名资产**逐字节同 hash**；
  其许可自 2026-12-14 起为 **GPLv3**，引导层资产只在本地 `out/` 使用，**不随本仓库分发**（上游完整源码未公开，详见 `NOTICE`）。
- **应用层基座：`xwx-maker/nova`**（`nova-gx9` 分支 v15.0）— NOVA GX9 源码与界面 / 资产，
  `frxncyyy/nova` 的 fork；`nova-gx9` 分支自 `16430e9` 起为 **AGPL-3.0**（`main` 分支与上游父项目仍为 MIT + Commons Clause）。
- **上游父项目：`frxncyyy/nova`** — GX80 / GX85 的 NOVA 原版（MIT + Commons Clause）。
- **参考套件：`LumiMod/Luminol`**（MIT）— S5L1 容器格式与软件层模式参考（下一路线）。
- **早期参考实现：`angelevil-code/gx9-nova-menu`**（MIT + Commons Clause）— 旧 navv 路线的对照来源。
- **旁证：`Muyky/gx9-film-test`** — GX9 纯 RAM 实现的 JPEG/颜色层面旁证。
- **本项目原创代码与文档**：**AGPL-3.0**（见 [`LICENSE`](LICENSE)）；派生自 NOVA 等上游的文件保留各自上游许可与出处（见 [`NOTICE`](NOTICE)）。

本项目是**非官方社区项目**，与 Panasonic Corporation 无任何关联，也未获其授权或背书；Panasonic、LUMIX 是其权利人的商标。
完整风险提示、担保排除与责任限制见[免责声明与风险告知](#disclaimer)。若只是想给 GX9 增加功能，建议优先使用官方固件与官方更新流程。
