# gx9-nova-lab

<p align="center">
  <img alt="机型：DC-GX9 / GX7 Mark III (MC282)" src="https://img.shields.io/badge/机型-DC--GX9%20%2F%20GX7%20Mark%20III%20(MC282)-d2ab52?style=flat-square">
  <img alt="官方固件：v1.5 (0x0151)" src="https://img.shields.io/badge/官方固件-v1.5%20(0x0151)-3fb950?style=flat-square">
  <img alt="基座：NOVA GX9 v12.0" src="https://img.shields.io/badge/基座-NOVA%20GX9%20v12.0-f47e2c?style=flat-square">
  <img alt="增强：LUT 浮窗 v2" src="https://img.shields.io/badge/增强-LUT%20浮窗%20v2-8b72c4?style=flat-square">
  <img alt="许可：AGPL-3.0" src="https://img.shields.io/badge/许可-AGPL--3.0-c8625c?style=flat-square">
</p>

<p align="center">
  <a href="#quick-start"><b>快速开始</b></a> ·
  <a href="#first-install"><b>首次安装</b></a> ·
  <a href="#usage"><b>使用说明</b></a> ·
  <a href="#lut-float"><b>LUT 浮窗</b></a> ·
  <a href="#update-rollback"><b>更新与回滚</b></a> ·
  <a href="#faq"><b>常见问题</b></a> ·
  <a href="#developers"><b>开发者</b></a>
</p>

---

**gx9-nova-lab 是 Panasonic Lumix DC-GX9 / GX7 Mark III（`MC282`，官方固件 1.5）的 NOVA 卡载荷项目。**
它在 [`xwx-maker/nova`](https://github.com/xwx-maker/nova) 的 `nova-gx9` v12.0（NOVA GX9）基座上，
加入了本项目的 **LUT 浮窗 v2**，并提供从安装、使用到源码构建与逆向研究的一整套文档。

它住在 SD 卡上：插卡开机，相机在 RAM 里加载 NOVA GX9，带来胶片模拟、实时 3D LUT、3:2 极简取景 HUD、
零拉伸 M43 水印和 LUT 浮窗；**拔掉卡（或开机时按住 `DISP` 1 秒），相机就是完全原厂。**

- **机型**：DC-GX9 / GX7 Mark III（内部代号 `MC282`）——仅此机型
- **官方固件**：v1.5 / `0x0151`（本地单台国行 GX9 验证；不保证其他区域或批次）
- **引导层**：`hoangphi01/novax9` 的 `GX9__V15.bin`（Ver 1.6 / `0x0160`）+ `0x047e0000` loader
- **应用层基座**：`xwx-maker/nova` 的 `nova-gx9` v12.0
- **本项目增强**：LUT 浮窗 v2（长按 `AF/AE` 唤出）

> [!WARNING]
> **仅限 DC-GX9 / GX7 Mark III（`MC282`）官方固件 v1.5（`0x0151`）！** 切勿用于 GX80 / GX85 / GX7 Mark II（`MC262`）或其他机型。
> 首次安装需要解锁 EEPROM 签名策略并刷写一次修改版引导固件 `GX9__V15.bin`（**两道下划线**）。刷机有风险，动手前请读完[首次安装](#first-install)与[安全与恢复](#safety)。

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
<p align="center"><sub>基座 NOVA GX9 v12.0 的界面截图（来自 <a href="https://github.com/xwx-maker/nova">xwx-maker/nova</a>，AGPL-3.0）。LUT 浮窗 v2 为本项目在取景画面上的叠加卡片。</sub></p>

<a id="what-you-get"></a>
## 你能得到什么

### LUT 浮窗 v2（本项目的增强）

在实时取景画面上叠加一张 **8 行 × 34 px 的烟熏玻璃卡片**（320×368，alpha 148），不用离开取景就能切换 LUT 与调强度：

- **长按 `AF/AE` 约 0.6 秒**唤出；卡片列出当前类别的 LUT + `OFF`；**选择即生效**
- `↑/↓` 或拨盘移动（长按连续 450 / 250 ms）；`←/→` 调整强度 ±10%
- `SET` 应用当前行并自动收起；`AF/AE` 开关 LUT
- `Fn2` / `DEL` / `Q.MENU` 退出（并吞键到松开，不弹相机 Q.MENU）；半按快门也可退出
- 兼容「显示 → 极简取景 HUD」开 / 关；无残留；修改持久化到 `GX9CFG.BIN`
- 非 1:1 的 EVF / HDMI 视图下不绘制浮窗（仍可唤起 / 按键 / 退出）

### NOVA GX9 v12.0 基座功能（来自 `xwx-maker/nova`）

- **3:2 极简实时取景 HUD**（`显示 → 极简取景 HUD`）：中央 4:3 画面无裁切，左右黑边显示档位标与黄色下划线、
  1% 实时电压电量环、48-Bin 实时亮度直方图、实时对焦模式（`AFS/AFF/AFC/MF`）、ISO、快门、光圈、焦段、
  剩余张数、画质、白平衡与开尔文、EV 补偿拨盘；原厂 `Fn` 抽屉弹出时自动避让。
- **实时 9×9×9 硬件 3D LUT**：实时取景（LCD/EVF）与机内直出 JPEG 同步生效；支持 0–100% 强度与
  96 个独立胶卷配方记忆（自动保存到 `GX9CFG.BIN`）。
- **最多 64 个自定义 LUT（纯自定义 LUT 构建）**：`feat/custom-lut-only` 分支构建（`c55b8ddd…`，106,592 B，浮窗/HUD 2-bit+UTF-8 修复 + 水印中文回退，真机验证通过 2026-12-16；上一版 `985690ae…`，106,256 B，真机验证通过 2026-12-16；旧 `b8af53c4…`）
  不再内置 56 款胶卷与 7 大分类；`A:\LUTS\1..64.S5L`（22.6 KB/张；`.cube` 兼容回退）全部是你自己的 LUT，
  UI 只剩 `★ 收藏` 与 `我的 LUT`，使用代码绘制的 LUT 图标（不依赖 `NOVAUI.BIN` 胶卷罐精灵）。
- **独立胶卷微调 + 专业调整 + 8 色段 HSL**：13-bit 线性 RGB 白平衡、8 套 28 段 Tone Curve、
  曝光 / 对比度 / 阴影 / 高光 / 黑白色阶 / 饱和度 / 光学暗角、24 色标准色卡与矢量图。
- **零拉伸 M43 直出水印画框**：20MP 双条带 1:1 映射（0.000% 畸变、无接缝），等距窄边框 + M43 标识 +
  Futura 抗锯齿字体 + 横 / 竖拍重力自适应；自动读取光圈、快门、ISO 与焦段；**RAW 原片 100% 不动**。
- **G9 级有机胶片颗粒**：Zero-FPU 颗粒混合器，细 / 粗共 6 档；画框模式下限定于照片内框。
- **全屏触控 + 中英双语 + 8 套主题 + 3 档界面缩放**；同步双缓冲零闪烁渲染；
  `GX9BOOT.RUN` 3 次启动崩溃自动熔断。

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
| `GX9__V15.bin` | 97.8 MiB | 修改版持久化引导固件（`0x0160` / Ver 1.6，仅首次刷写一次） | `e74d9bc906cd3903…` | [`hoangphi01/novax9` v0.1.0 release](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0) |
| `gx9_setpolicy.py` | 15 KB | EEPROM policy 解锁脚本 | `0b182759bd1b5629…` | 同上（novax9 v0.1.0 release） |
| **`GX9LDR.BIN`（纯自定义 LUT + 浮窗/HUD 字体修复 + 水印中文回退）** | 104.1 KiB | **NOVA GX9 + LUT 浮窗 v2 + 纯自定义 SD LUT（上限 64；浮窗/HUD 支持 2-bit 字库与 UTF-8 中文 LUT 名；水印文字新增 f0/f1 中文回退；真机验证通过 2026-12-16）** | **`c55b8ddddd818b2f…`** | [从源码构建](#build-from-source)（`feat/custom-lut-only` 分支，2026-12-16） |
| `GX9LDR.BIN`（纯自定义 LUT + 浮窗/HUD 字体修复） | 103.8 KiB | NOVA GX9 + LUT 浮窗 v2 + 纯自定义 SD LUT（上限 64；浮窗/HUD 支持 2-bit 字库与 UTF-8 中文 LUT 名；水印仍为 Futura ASCII；真机验证通过 2026-12-16） | `985690ae27bf4546…` | `feat/custom-lut-only` 分支（2026-12-16，已被 `c55b8ddd…` 取代） |
| `GX9LDR.BIN`（纯自定义 LUT 构建，旧） | 102.6 KiB | NOVA GX9 + LUT 浮窗 v2 + 纯自定义 SD LUT（无内置胶卷/7 分类；上限 64；浮窗不支持 2-bit/UTF-8，已被 `985690ae…` 取代） | `b8af53c414840fe1…` | `feat/custom-lut-only` 分支（2026-12-15） |
| `GX9LDR.BIN`（统一 S5L LUT，旧） | 110.7 KiB | NOVA GX9 + LUT 浮窗 v2 + 统一 SD 卡 S5L LUT（上限 64；真机通过 2026-12-15；已被纯自定义构建取代） | `1c1fb91e96f6589a…` | `feat/lut-float` 分支（历史构建） |
| `GX9LDR.BIN`（LUT 浮窗 v2） | 110 KiB | NOVA GX9 + LUT 浮窗 v2 主程序（需要 `NOVALUTS.BIN`） | `8448c9ae5fbaaa18…` | `feat/lut-float-card` / 历史构建 |
| `GX9LDR.BIN`（基础 v12.0） | 103 KiB | NOVA GX9 v12.0 主程序（无浮窗） | `e3e71b60755095c5…` | [`xwx-maker/nova` v12.0 release](https://github.com/xwx-maker/nova/releases/tag/nova-gx9-v12.0) |
| **`NOVAUI.BIN`（精简版 M）** | 248 KiB | 双语字库 / UI 资源（254,326 B；中文全部改 MiSans-Medium + 324 常用字，共 601 汉字，含 LUT 标题缺字 丽塔宝炮；ASCII Barlow / 符号不变） | **`fbc83da59640c3ea…`** | `python tools/rebuild_novaui_misans.py --in out/novaui-opt/NOVAUI_C.BIN --font <MiSans-Medium.ttf> --extra-chars-file out/novaui-opt/misans_extra_chars.txt --out <输出> [--lut-dir <LUT 文件夹>] [--update-extra-file]`（需 Pillow + fontTools） |
| `NOVAUI.BIN`（精简版 C） | 134 KiB | 双语字库 / UI 资源（137,190 B；去 12 胶卷罐 + 2-bit 字体 + 裁未用字形；不含扩充字） | `6b6ae41496337066…` | `python tools/repack_novaui.py --in <原版> --level C --out <输出>`（本仓库工具，Windows 可跑） |
| `NOVAUI.BIN`（原版） | 314 KiB | 双语字库 / UI 资源（13 胶卷罐 + 4-bit 字体） | `209808f15dab6429…` | 同上（xwx-maker/nova v12.0 release） |
| `LUTS/1..64.S5L` | 22,660 B/个 | 你自己的自定义 LUT（最多 64 个；`.cube` 可放 `LUTS/1..64.CUB` 或卡根 `CUSTOM1..8.CUB`） | — | `python tools/bake_s5l_gx9.py --batch your_cubes/ --out-dir <卡>/LUTS --nova-slots --size 17` |
| `NOVALUTS.BIN` | 704 KiB | 旧 NLUT 内置库（纯自定义构建不需要；仅旧构建回退） | `bd14acf9eec5be24…` | 同上（xwx-maker/nova v12.0 / novax9 release） |

- 完整 SHA-256 与来源核对见 [`docs/analysis/nova-gx9.md`](docs/analysis/nova-gx9.md) §3.1；本仓库**不随附**二进制（`out/` 不入库）。
- 引导层资产（`GX9__V15.bin` / `gx9_setpolicy.py` / `NOVALUTS.BIN`）与 `hoangphi01/novax9` v0.1.0 release 同名资产逐字节同 hash；其许可为 GPLv3，**不随本仓库分发**。
- 应用层资产（`NOVAUI.BIN`、基础 `GX9LDR.BIN` 源码）来自 `xwx-maker/nova` 的 `nova-gx9` v12.0。

<a id="quick-start"></a>
## 快速开始

按你现在的情况选一条路：

| 你的情况 | 走哪条路 |
|---|---|
| **已经刷过 novax9 引导固件**（用过 novax9 0.1.x / 0.2.x 或已经装过 NOVA GX9） | [升级 / 更新（已解锁机身）](#upgrade)：换卡根文件 + 冷启动，约 30 秒 |
| **原厂 GX9 v1.5，从未安装过** | [首次安装（全新 NOVA GX9 用户）](#first-install)：6 步，需备份 EEPROM 并刷一次引导固件 |
| **想自己构建 / 研究源码** | [从源码构建](#build-from-source) |

<a id="upgrade"></a>
### 升级 / 更新（已解锁机身）

适用于已经刷过 `GX9__V15.bin`（novax9 持久化引导固件）的相机——**不需要再刷机**。

1. 备份卡根现有的 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`、`GX9CFG.BIN`。
2. 把以下文件复制到 **SD 卡根目录**（不要放进文件夹）：
   - `GX9LDR.BIN`：纯自定义 LUT 构建（`c55b8ddd…`，106,592 B；`feat/custom-lut-only` 分支，含浮窗/HUD 2-bit+UTF-8 修复 + 水印中文回退，**真机验证通过 2026-12-16**）；回退可用上一版（`985690ae…`，106,256 B，浮窗/HUD 修复，**真机验证通过 2026-12-16**）、旧自定义构建（`b8af53c4…`，105,108 B）、统一 S5L 构建（`1c1fb91e…`，113,404 B，真机通过 2026-12-15）、已验证 v2（`8448c9ae…`，112,176 B，需配 `NOVALUTS.BIN`）或基础 v12.0（`e3e71b60…`）
   - `NOVAUI.BIN`：精简版 M（`fbc83da5…`，254,326 B，含 MiSans 中文扩充 601 汉字；或旧版 M `c0cd1728…`，252,979 B）、精简版 C（`6b6ae414…`，137,190 B）或原版（`209808f1…`，321,924 B）
   - `LUTS/`：放你自己的自定义 LUT（`1.S5L..64.S5L`，最多 **64** 个；`.cube` 放 `1.CUB..64.CUB` 或卡根 `CUSTOM1..8.CUB` 也可直接识别）；不需要 `NOVALUTS.BIN`；以前的 56 个内置 S5L 不用再拷，拷了也会当作普通自定义 LUT 显示
   - **配置兼容**：旧 `GX9CFG.BIN` 升级到纯自定义构建时只保留界面/水印设置；旧内置槽位的收藏与 LUT 配方会被重置（新版本会自动写回 `GX9CFG.BIN`）
3. 如果之前用过旧的 navv 路线，清理卡根旧文件：`NOVAHOLD.CFG`、`NOVAHOLD.LOG`、`NOVALANG.BIN`、
   `NOVAUI.CFG`、`NOVAUI.LUT`、`GX9BOOT.RUN`。`GX9CFG.BIN` 可保留。
4. 安全弹出 SD 卡，插回相机；**拔掉电池等约 30 秒**，再装回电池开机（GX9 的电源开关是软关机，必须冷启动）。
5. 进入取景约 1 秒后，**长按 `MENU/SET` ≥ 0.5 秒**进入 NOVA GX9 菜单；**长按 `AF/AE` ≥ 0.6 秒**唤出 LUT 浮窗。

<a id="first-install"></a>
### 首次安装（全新 NOVA GX9 用户）

适用于**原厂 DC-GX9（`MC282`）官方固件 v1.5**。需要：满电电池、SD 卡（建议先在相机内格式化）、一台电脑。

> [!CAUTION]
> 首次安装会写入 EEPROM policy（1 字节）并刷写一次修改版引导固件——这是整个流程中**唯一有风险**的阶段。
> 每一步都要使用**你自己相机**备份的数据；**切勿使用别人的 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`**（内含本机校准数据）。

#### 第 1 步：核对机型、固件版本与电量

- 相机菜单 **设置 → 版本显示**：确认官方固件严格为 **Ver. 1.5**（低于 1.5 请先升级官方固件）。
- 电池满电（3 格）；准备一张稳定的 SD 卡，建议先在相机内格式化。

#### 第 2 步：备份原厂 EEPROM（`DSC → SD`）

1. 关机，插入 SD 卡，顶部模式转盘拨到 **`P`**。
2. **同时按住** `右方向键（WB）` + `回放键（▶）` + `AF/AE LOCK` 不放，拨动电源开关开机。
3. 开机后松开，立即**同时按下** `AF/AE LOCK` + `MENU/SET` + `左方向键`，进入工程菜单。
4. 选择 **`ROM BACKUP` → `DSC → SD`**：卡根生成 `GX9F.TXT`、`GX9A.TXT`、`GX9U.TXT`。
5. 关机取卡，把这 3 个文件完整复制到电脑安全位置**永久备份**（恢复原厂的唯一母版）。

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

#### 第 5 步：刷写引导固件 `GX9__V15.bin`（仅需一次）

> [!CAUTION]
> **必须先完成第 4 步策略解锁，才能执行本步骤！** 刷写约 2 分钟，全程禁止断电、关机、拔卡或碰任何按键。

1. 从 [`hoangphi01/novax9` v0.1.0 release](https://github.com/hoangphi01/novax9/releases/tag/v0.1.0) 下载 `GX9__V15.bin`，
   核对 SHA-256：`e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918`。
2. 确认文件名严格为 **`GX9__V15.bin`**（`GX9` 与 `V15` 之间是**两条下划线**），复制到 SD 卡根目录。
3. 关机、满电插卡：**按住回放键（▶）不放，再拨动电源开关开机**；屏幕提示 **Ver. 1.6 更新**，确认。
4. 等进度条走完、相机自动重启。**更新完成后，相机菜单「版本显示」仍然显示 `Ver. 1.5`——这是正常现象，不是刷机失败。**
5. 关机取卡，**立刻删除卡根的 `GX9__V15.bin`**（避免以后误触发更新提示）。

#### 第 6 步：拷入卡运行时文件并冷启动

1. 把 `GX9LDR.BIN`（纯自定义 LUT 构建 + 浮窗/HUD 字体修复 + 水印中文回退 `c55b8ddd…`，106,592 B）、`NOVAUI.BIN`（精简版 M `fbc83da5…`，254,326 B）复制到 SD 卡根目录，
   并把你的自定义 LUT（`1.S5L..64.S5L`，最多 64 个）放进卡根 `LUTS/`（不需要 `NOVALUTS.BIN`；旧版 v2 可回退使用 `8448c9ae…` + `NOVALUTS.BIN`）。
2. 插回 SD 卡，**拔掉电池等约 30 秒**再装回电池开机（彻底冷启动）。
3. 取景约 1 秒后，**长按 `MENU/SET` ≥ 0.5 秒**进入 NOVA GX9；如需极简 HUD，到 **显示 → 极简取景 HUD** 打开。
4. **长按 `AF/AE` ≥ 0.6 秒**唤出 LUT 浮窗。

<a id="build-from-source"></a>
### 从源码构建

不用发布二进制，也可以从 `feat/custom-lut-only` 分支（= `feat/lut-float` 的统一 S5L 基础 + 纯自定义 LUT 改造：移除内置 56 款/7 分类与 NLUT/GX9L 回退，UI 改为纯自定义 LUT 卡片与代码绘制的 LUT 图标）自行构建：

```bash
git clone -b feat/custom-lut-only https://github.com/FuchaZ/gx9-nova-lab.git gx9-nova-gx9
cd gx9-nova-gx9/gx9-studio
./build.sh
# → out/GX9LDR.BIN（106,592 B，SHA-256 c55b8ddd…；上一版 985690ae…；统一 S5L 构建为 113,404 B / 1c1fb91e…；v2 为 112,176 B / 8448c9ae…）
```

- 依赖：`arm-none-eabi-gcc`（本机或 `gx9-studio/toolchain/`）与 `python3` / `python`；
  构建末尾自动运行 `tools/verify_gxld.py`（GXLD 头 / 内存上限 / 零 FPU）。
- 约束：image ≤ 224 KiB（`0x38000`）；`__bss_end ≤ 0x047df000`（2026-12-16 纯自定义构建（含水印中文回退）余 10,488 B；上一版 985690ae 余 10,832 B；旧自定义构建余 16,076 B；统一 S5L 构建余 3,160 B；v2 为 664 B）。
- 只构建 `GX9LDR.BIN`；`NOVAUI.BIN` 可用 `xwx-maker/nova` v12.0 release 的原版（`209808f1…`）、精简版 C（`6b6ae414…`，137,190 B）或精简版 M（`fbc83da5…`，254,326 B，MiSans 中文字库扩充 601 汉字；旧 `c0cd1728…`）；纯自定义 UI 由代码绘制 LUT 图标，无需 13 个胶卷罐精灵；LUT 用
  `tools/bake_s5l_gx9.py` 从 `.cube` 烘焙（旧统一 S5L 构建的 `1..56.S5L` 由 `tools/nova_builtin_to_s5l.py` 生成）。

<a id="usage"></a>
## 使用说明

| 想做什么 | 操作 |
|---|---|
| 打开 NOVA GX9 菜单 | 取景页 **长按 `MENU/SET` ~0.5 秒**（短按仍是原厂菜单） |
| 退出菜单 / 立即抓拍 | **半按快门** 或 **`DEL` / `Q.MENU`**；触摸左上角 `◀ 返回` |
| 唤出 LUT 浮窗 | **长按 `AF/AE` ~0.6 秒** |
| 退出 LUT 浮窗 | `Fn2` / `DEL` / `Q.MENU`，或半按快门（v2 不再弹相机 Q.MENU） |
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
| 退出浮窗 | `Fn2` / `DEL` / `Q.MENU` 或半按快门 |
| 持久化 | 自动写入卡根 `GX9CFG.BIN` |

- 浮窗版式：320×368 @ (52,56)，8 行 × 34 px，烟熏玻璃 alpha 148，琥珀配色，字体复用 `NOVAUI.BIN`。
- 兼容「显示 → 极简取景 HUD」开 / 关；关闭浮窗后无残留。
- EVF / HDMI 非 1:1 视图不绘制浮窗（仍可唤起 / 按键 / 退出）。

### NOVA GX9 主菜单速查（v12.0 基座）

| 场景 | 实体按键 / 波轮 | 全屏触摸 |
|---|---|---|
| **主菜单（Home）** | `↑↓←→` 移动焦点；焦在 LUT 时波轮切换 LUT、焦在浓度时波轮调浓度（0–100%）；`DISP` 进 LUT 列表；`AF/AE LOCK` 收藏；`SET` 进入子菜单或开关 LUT | 点 LUT 两侧 `◀ ▶` 切 LUT、点图标开关、点列表标签进 LUT 列表、点 `★` 收藏、拖动浓度条 |
| **LUT 列表（双栏）** | 左侧列表 `↑↓` / 波轮（`★ 收藏` 与 `我的 LUT`），`→` / `SET` 进入右侧 4×3 LUT 网格；`↑↓←→` 选 LUT，`SET` 装载并返回，`AF/AE LOCK` 收藏 | 点击列表、点击 LUT 预览（再点确认装载） |
| **LUT 微调 / 专业调整 / HSL** | `↑↓` 选参数行，`←→` 或波轮调节；`DISP` 隐藏菜单全屏对比实时取景；`AF/AE LOCK` 归零 / 重置；`DEL` 返回 | 直接拖动滑块、点 8 色段色块切换 HSL 通道 |
| **显示设置** | 第 1 行 `语言 / Language` 切换中英；可调 8 套主题、界面缩放、导航栏、极简取景 HUD、水印开关与编辑 | 点左侧主题色圆点换肤、点右侧设置行 |

完整菜单说明以基座文档为准：[`xwx-maker/nova` README](https://github.com/xwx-maker/nova/blob/nova-gx9/README.md)。

### 自定义 LUT（纯自定义构建，S5L / .cube，上限 64）

- **LUT 总数上限 64**；纯自定义构建（`feat/custom-lut-only`）不再内置 56 款胶卷与 7 大分类：
  SD 卡 `A:\LUTS\1.S5L .. 64.S5L`（`.cube` 可放 `1.CUB .. 64.CUB`，或卡根 `CUSTOM1..8.CUB`）全部是你自己的 LUT。
- 打开 NOVA GX9 菜单 → `DISP` 进 **LUT 列表** → 左侧选 **`我的 LUT`** → `SET` 或点击装载；
  侧栏为 `★ 收藏` 与 `我的 LUT` 两个标签，卡片图标是代码绘制的 LUT 图标（不依赖 `NOVAUI.BIN` 胶卷罐精灵）。
- 浮窗（长按 `AF/AE`）同样只显示当前列表（收藏 / 我的 LUT），行标签为 `S5L` / `CUB`；HUD 与水印显示自定义 LUT 名。
- 添加 `.cube` LUT：用 [`tools/bake_s5l_gx9.py`](tools/bake_s5l_gx9.py) 离线烘焙为 S5L（17³，22,660 B/张，
  比机内直接解析 `.cube` 快约 20×），槽位从 1 起自动找空位（也可以直接放 `.cube`）：
  ```bash
  python tools/bake_s5l_gx9.py --batch your_cubes/ --out-dir <SD卡>/LUTS --nova-slots --size 17
  ```
  放到 `A:\LUTS\1.S5L..` 即可；`LUTS` 里 S5L 文件总数不超过 64 个。`.cube` 直接放 `A:\LUTS\1..64.CUB`
  仍可兜底（较慢，不推荐）。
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
  `PLAYBACK + Q.MENU` → 上电 → 进回放模式 → 更新确认（事故态三键无效，不要指望三键兜底）。
- 完整决策树、只读核对清单与刷机路径：[`docs/operations/rescue.md`](docs/operations/rescue.md) ·
  [`docs/operations/flash.md`](docs/operations/flash.md) ·
  [`docs/operations/nova-gx9-migration.md`](docs/operations/nova-gx9-migration.md) ·
  事故复盘：[`docs/operations/postmortem-2026-12-11.md`](docs/operations/postmortem-2026-12-11.md)。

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
请严格按[首次安装](#first-install)步骤（满电、不要中断）执行；事故救回见[安全与恢复](#safety)与 [`docs/operations/rescue.md`](docs/operations/rescue.md)。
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

- 确认卡上的 `GX9LDR.BIN` 是**本仓库的 LUT 浮窗 v2**（`8448c9ae…`，112,176 B），不是基础 v12.0（`e3e71b60…`）；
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
## 已知限制（v12.0 基座 + LUT 浮窗 v2）

- **基座 v12.0**：HUD 闪光灯图标暂固定默认样式；测光模式图标固定多重测光；实时直方图 / 对焦模式 / 实体 EV 拨盘 / Fn 抽屉避让基于 v1.5 反汇编与主机测试，特殊档位或镜头下的边界情况欢迎反馈；横拍画框水印为实现 0% 拉伸会轻微裁切上下边缘（可用「角标文字」或「复古日期」，RAW 不动）；EVF 下自定义 HUD 按视口缩放，原生 Fn 抽屉避让仅 3:2 背屏生效。
- **LUT 浮窗 v2 / LUT**：EVF / HDMI 非 1:1 不显示；LUT 上限 **64**，统一为 SD 卡文件；纯自定义 LUT 构建（`c55b8ddd…`，106,592 B，含浮窗/HUD 2-bit+UTF-8 修复与**水印文字 f0/f1 中文回退**；`__bss_end` 距 `0x047df000` 余 10,488 B）**真机验证通过 2026-12-16（用户：测试通过；水印混排中文 LUT 名、LUT 浮窗与菜单均正常）**，host 测试（`test_host` 新增水印中文回退断言 / `test_float` / `sim_ui`）同过；上一版 `985690ae…`（106,256 B，真机验证通过 2026-12-16：浮窗与菜单都能显示中文）与旧 `b8af53c4…`（2-bit 字库下浮窗文本按 4-bit 误读、中文名空白）保留回退；旧统一 S5L 构建（`1c1fb91e…`）真机复测通过（2026-12-15）；单槽缓存，A→B→A 会重读约 22.6 KB；单台国行 GX9 验证。
- 完整清单与判据：[`docs/open-issues.md`](docs/open-issues.md)（现行路线 N1–N6 与历史表）。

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
| 迁移 / 安装清单 | [`docs/operations/nova-gx9-migration.md`](docs/operations/nova-gx9-migration.md) |
| 刷机 / 救砖 | [`docs/operations/flash.md`](docs/operations/flash.md) · [`docs/operations/rescue.md`](docs/operations/rescue.md) |
| git 远端与分支约定 | [`docs/operations/git-remotes.md`](docs/operations/git-remotes.md) |
| 旧 navv 构建说明（历史） | [`docs/operations/build.md`](docs/operations/build.md) |

**分支与目录**

| 位置 | 内容 |
|---|---|
| `main` / `feat/luminol-route` | 文档 / 工具 / 知识库基线（本 README 所在分支） |
| `feat/lut-float` | 可构建源码树（历史 / PR #2）：`xwx-maker/nova` 的 `nova-gx9` @ `f99a3c0` + `a01ebb8` + `5570fce` + `3365315`（统一 S5L LUT，上限 64、自带 56 条 S5L） |
| `feat/custom-lut-only` | 可构建源码树（**现行，纯自定义 LUT**）：在 `feat/lut-float` 之上移除内置 56 款/7 分类与 NLUT/GX9L 回退，UI 改为纯自定义 LUT（`c55b8ddd…`，106,592 B，2026-12-16 水印中文回退，**真机验证通过 2026-12-16**；上一版 `985690ae…`，106,256 B，浮窗/HUD 2-bit+UTF-8 修复，真机验证通过；更早 `b8af53c4…`）；含 `gx9_float.c/.h`、`gx9_s5l.c/.h`、`gx9_ldr.c`、`gx9_cube.c/.h`、`gx9_ui.c/.h`、`build.sh`、`tools/` |
| `../gx9-nova-gx9/` | 本地代码 worktree（分支 `feat/custom-lut-only`，与 `gx9-studio/` 对应） |
| `port/gx9/` | 旧 navv 路线载荷源码（2026-12-15 归档，仅历史参考） |
| `tools/` · `usb/` | 解包 / 造包 / 验签 / 审计 / 反汇编；service-mode 工具（慎用） |
| `out/` | 卡包、真机日志、实验产物（索引 [`out/README.md`](out/README.md)；大二进制不入库） |
| `.nova-src/` | `frxncyyy/nova` 本地只读克隆（不入库） |

**开发验证**：`gx9-studio/build.sh` 末尾自动运行 `tools/verify_gxld.py`；host 测试在 `gx9-studio/tools/`
（`test_float.c`、`test_host.c`、`sim_ui.c`）；文档链接检查：`python tools/check_docs_links.py`。
LUT 浮窗 v2 的真机记录见 [`out/hwlogs/20261215-lut-float-test1/README.md`](out/hwlogs/20261215-lut-float-test1/README.md)；
迁移记录见 [`out/hwlogs/20261215-nova-gx9-migration/README.md`](out/hwlogs/20261215-nova-gx9-migration/README.md)。
下一步路线是“在 nova-gx9 基座上结合 luminol”，参考 [`docs/analysis/luminol.md`](docs/analysis/luminol.md)。

<a id="credits"></a>
## 来源、致谢与许可

- **引导层：`hoangphi01/novax9`** — DC-GX9 持久化引导固件 `GX9__V15.bin`、`0x047e0000` loader、
  `gx9_setpolicy.py` 与 `NOVALUTS.BIN`。我们使用的引导层文件与其 v0.1.0 release 同名资产**逐字节同 hash**；
  其许可自 2026-12-14 起为 **GPLv3**，引导层资产只在本地 `out/` 使用，**不随本仓库分发**。
- **应用层基座：`xwx-maker/nova`**（`nova-gx9` 分支 v12.0）— NOVA GX9 源码与界面 / 资产，
  `frxncyyy/nova` 的 fork；`nova-gx9` 分支自 `16430e9` 起为 **AGPL-3.0**（`main` 分支与上游父项目仍为 MIT + Commons Clause）。
- **上游父项目：`frxncyyy/nova`** — GX80 / GX85 的 NOVA 原版（MIT + Commons Clause）。
- **参考套件：`LumiMod/Luminol`**（MIT）— S5L1 容器格式与软件层模式参考（下一路线）。
- **早期参考实现：`angelevil-code/gx9-nova-menu`**（MIT + Commons Clause）— 旧 navv 路线的对照来源。
- **旁证：`Muyky/gx9-film-test`** — GX9 纯 RAM 实现的 JPEG/颜色层面旁证。
- **本项目原创代码与文档**：**AGPL-3.0**（见 [`LICENSE`](LICENSE)）；派生自 NOVA 等上游的文件保留各自上游许可与出处（见 [`NOTICE`](NOTICE)）。

本项目是**非官方社区项目**，与 Panasonic Corporation 无任何关联，也未获其授权或背书；Panasonic、LUMIX 是
Panasonic Holdings Corporation 的商标。项目按「现状（AS-IS）」提供，不附带任何明示或暗示的担保；
刷机与使用风险由你自行承担。若只是想给 GX9 增加功能，请优先使用官方固件与官方更新流程。
