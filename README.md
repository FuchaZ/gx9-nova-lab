<p align="center">
  <img alt="NOVA GX9 (NOVAX9 Studio) — Real-Time 3D LUT & Film OS for Panasonic LUMIX DC-GX9" src="docs/gx9-studio/images/novax9_studio_poster.jpg" width="900">
</p>

<h1 align="center">NOVA GX9 — Panasonic LUMIX DC-GX9 实时 3D LUT 与胶片创作系统</h1>

<p align="center">
  <b>基于 <a href="https://github.com/frxncyyy/nova">frxncyyy/nova</a>（GX80/GX85）与 <a href="https://github.com/hoangphi01/novax9">hoangphi01/novax9</a>（DC-GX9 持久化引导）深度融合重构</b><br/>
  <sub>全屏触控中英双语 Studio UI · 56 款精选胶卷 + 自定义 .cube · 8 色段 HSL 与广播级矢量图 · 机内直出无裁切 EXIF 水印画框 · 有机胶片颗粒</sub>
</p>

<p align="center">
  <img alt="Model: DC-GX9 / GX7 Mark III (MC282)" src="https://img.shields.io/badge/机型-DC--GX9%20%2F%20GX7%20Mark%20III%20(MC282)-d2ab52?style=flat-square">
  <img alt="Firmware: v1.5 (0x0151)" src="https://img.shields.io/badge/底包固件-v1.5%20(0x0151)-3fb950?style=flat-square">
  <img alt="Release: NOVA GX9 v9.0" src="https://img.shields.io/badge/版本-NOVA%20GX9%20v9.0-5c8ec4?style=flat-square">
  <img alt="UI: 简体中文 / English" src="https://img.shields.io/badge/界面-简体中文%20%2F%20English-8b72c4?style=flat-square">
  <img alt="License: MIT + Commons Clause" src="https://img.shields.io/badge/许可-MIT%20%2B%20Commons%20Clause%20(禁止商用)-c8625c?style=flat-square">
</p>

<p align="center">
  <a href="#实机效果展示">实机效果</a> ·
  <a href="#v90-模拟器-11-界面总览">界面总览</a> ·
  <a href="#核心功能亮点">核心功能</a> ·
  <a href="#releases-下载清单与校验">文件下载与校验</a> ·
  <a href="#完整安装与操作指南">安装指南</a> ·
  <a href="#按键与触摸操作速查">操作速查</a> ·
  <a href="#重要注意事项与故障恢复">注意事项</a> ·
  <a href="#免责声明与开源许可">免责声明</a> ·
  <a href="#english-overview">English</a>
</p>

---

> [!WARNING]
> **本分支（`nova-gx9`）仅限 Panasonic LUMIX DC-GX9（日版 GX7 Mark III，内部代号 `MC282`，官方固件 v1.5 / `0x0151`）！**
> - **绝对禁止**用于 GX80 / GX85 / GX7 Mark II（`MC262`）或其他松下机型，刷错机型将直接导致变砖！
> - GX80 / GX85 用户请切换回本仓库的 `main` 分支（原版 [frxncyyy/nova](https://github.com/frxncyyy/nova)）。
> - 首次全新安装需解锁 EEPROM 签名策略并刷写一次修改版引导固件 `GX9__V15.bin`（**两道下划线**），刷机前请务必完整阅读[重要注意事项与故障恢复](#重要注意事项与故障恢复)。

---

<a id="实机效果展示"></a>
## 一、DC-GX9 实机运行与直出样张

以下均为 **Panasonic LUMIX DC-GX9（MC282）实机屏摄与相机直出 JPEG 原片**，3D LUT 色彩、胶片颗粒、无裁切画框及真实曝光参数（光圈 / 快门 / ISO / 焦段）全部在机内实时生成，**RAW 原始文件保持 100% 未修改**。

<p align="center">
  <img alt="DC-GX9 实机主菜单界面" src="docs/gx9-studio/images/real_gx9_home_ui.jpg" width="48%">
  <img alt="DC-GX9 实机专业调整页与硬件透明实时取景窗" src="docs/gx9-studio/images/real_gx9_adjust_liveview.jpg" width="48%">
</p>
<p align="center">
  <img alt="DC-GX9 实机直出水印设置界面" src="docs/gx9-studio/images/real_gx9_watermark_ui.jpg" width="48%">
  <img alt="DC-GX9 实机回放居中画框直出照片" src="docs/gx9-studio/images/real_gx9_playback_center_frame.jpg" width="48%">
</p>

<p align="center">
  <img alt="DC-GX9 机内直出实拍原片：极简白框 + 自动读取 f/1.7 1/50s ISO 400 Classic Chrome" src="docs/gx9-studio/images/real_sooc_slim_frame.jpg" width="84%">
</p>
<p align="center">
  <sub><b>DC-GX9 实机机内直出 JPEG 样张</b>：Classic Chrome 3D LUT + 无裁切极简白框 + 实时自动读取光圈/快门/ISO/胶卷信息（零后期、原图无裁切）。</sub>
</p>

---

<a id="v90-模拟器-11-界面总览"></a>
## 二、v9.0 模拟器 1:1 界面总览（中文 / English）

由项目自带的 864×480 原生渲染代码模拟器（[gx9-studio/tools/sim_ui.c](gx9-studio/tools/sim_ui.c)）1:1 渲染，使用实机同款 4-bit 抗锯齿字库与 13 款定制 35mm 胶卷罐素材（`NOVAUI.BIN` v3）。

### 1. 主菜单与中英双语显示设置（柔和哑光 8 主题）
<p align="center">
  <img alt="NOVA GX9 v9.0 中文主菜单" src="docs/gx9-studio/images/sim_home_cn.png" width="48%">
  <img alt="NOVA GX9 v9.0 English Home" src="docs/gx9-studio/images/sim_home_en.png" width="48%">
</p>
<p align="center">
  <img alt="NOVA GX9 v9.0 Display 显示设置（首行中英双语切换 + 8 套柔和哑光主题色）" src="docs/gx9-studio/images/sim_display_en.png" width="48%">
  <img alt="NOVA GX9 v9.0 实用工具箱与硬件自检" src="docs/gx9-studio/images/sim_tools_cn.png" width="48%">
</p>

### 2. 双栏胶卷架（常驻「★ 收藏」与「我的 LUT」+ 4×3 大图标平铺）
<p align="center">
  <img alt="NOVA GX9 v9.0 胶卷架：左侧常驻收藏与分类滚动条 + 右侧 4x3 胶卷罐" src="docs/gx9-studio/images/sim_shelf_cats.png" width="48%">
  <img alt="NOVA GX9 v9.0 我的 LUT 自定义 .cube 一键扫描页面" src="docs/gx9-studio/images/sim_shelf_mylut.png" width="48%">
</p>

### 3. 胶卷微调、专业调色（含实时取景窗）与 8 色段 HSL 调整
<p align="center">
  <img alt="NOVA GX9 v9.0 胶卷微调：真实胶片 LUT 纯白曲线 + 广播级矢量图" src="docs/gx9-studio/images/sim_finetune_cn.png" width="48%">
  <img alt="NOVA GX9 v9.0 专业调整：8 项调色滑块 + 左下角 1/4 硬件实时取景" src="docs/gx9-studio/images/sim_adjust_cn.png" width="48%">
</p>
<p align="center">
  <img alt="NOVA GX9 v9.0 HSL 调整：广播级颜色矢量图 + 24 色标准色卡实时色段联动" src="docs/gx9-studio/images/sim_hsl_adjust.png" width="48%">
  <img alt="NOVA GX9 v9.0 直出水印编辑器与实时自动 EXIF 预览" src="docs/gx9-studio/images/sim_watermark_cn.png" width="48%">
</p>

<p align="center">
  <img alt="NOVA GX9 v9.0 实时水平仪（奥之心风格）" src="docs/gx9-studio/images/sim_level_om_ok.png" width="56%">
</p>

---

<a id="核心功能亮点"></a>
## 三、核心功能亮点（NOVA GX9 v9.0）

| 模块 | 详细特性 |
|---|---|
| **实时 9×9×9 硬件 3D LUT** | 单点挂钩 Venus Engine `0x0403F31E`（`flags=0x07` 全通道 `Y+Cb+Cr`），**实时取景（LCD/EVF）与机内直出 JPEG 同步生效**；支持 0~100% 浓度波轮混合与 96 个独立胶卷配方记忆（自动防抖保存至 `GX9CFG.BIN`）。 |
| **56 款精选经典胶片 + 自定义 `.cube`** | 精简冗余测试 LUT，将 **Classic Chrome** 置顶首位；内置富士 X-Trans、柯达负片、电影胶片、反转片、黑白传奇、拍立得、创意风格 7 大类；胶卷架左侧顶部常驻 **`★ 收藏`**、底部常驻 **`我的 LUT`**，机内零浮点直接解析标准 Adobe / DaVinci `.cube`（最多 24 个，自动提取 `TITLE` 名称）。 |
| **专业级调色与 8 色段 HSL 调整** | 硬件 ISP 13-bit 线性 RGB 白平衡 + 8 套硬件 28 段 Tone Curve 预设 + 曝光 / 对比度 / 阴影 / 高光 / 黑白色阶 / 饱和度 / 径向暗角；8 色段（红/橙/黄/绿/青/蓝/紫/洋红）无稀释圆周分段线性 HSL，搭配 **实时 24 色标准色卡** 与 **广播级颜色矢量图**（原圈/偏移环/偏移射线/`R·M·B·C·G·Y` 目标框/肤色 I 轴/白平衡中心点）。 |
| **无裁切机内直出 EXIF 水印画框** | 完美适配 GX9 20MP 硬件双条带编码（NV16 有符号色度，零色偏、零接缝、保留完整原图无裁切、RAW 原片不动）；提供 **极简白框（上左右 3 边窄边框 + 底部橙点参数栏）**、**经典居中白框**、**影院深灰框**、**角标文字**、**复古日期** 5 种样式，并**实机实时自动读取光圈、快门、ISO 与镜头焦段**（如 `f/1.7 1/50s ISO 400 20mm`）。 |
| **G9 级有机胶片颗粒** | Zero-FPU 零浮点颗粒混合器，精准旁路 4 处多余软焦模糊，支持细颗粒（`S-弱/中/强`）与粗颗粒（`L-弱/中/强`）6 档，在画框模式下自动限制在照片内框区域，绝不污染白边。 |
| **全屏触控 + 中英双语 + 丝滑 UI** | 挂钩 GX9 硬件触控（Task-14 `0x03F79462`），全 8 页支持点按与滑块拖动；4-bit 16 级平滑抗锯齿字库（标准 / 放大 / 超大 3 档界面缩放）；8 套低饱和柔和哑光主题；12 步 ~200ms 向上渐进幕帘进场动画；12 点非缓存 DRAM 哨兵彻底消灭菜单闪烁；绝不拦截电源开关/快门。 |
| **自动睡眠 4 层免拔电池恢复** | 仅在纯取景态写 SD 卡、200ms 有界锁、屏幕/时钟跳变自动恢复挂钩并刷新 3D LUT 签名、以及看门狗检测到任务休眠异常时的后台任务热重启，解决自动经济睡眠后长按 `SET` 失效问题。 |
| **实用工具箱与保护机制** | 水平仪（简约单轴 / 精密双轴 / 奥之心风格）、曝光拍摄辅助（伪色彩 / 过曝剪裁警告 / 暗红夜视）、配置备份/恢复（`GX9CFG.BAK`）、开机按住 `DISP` 1 秒进入安全模式、3 次崩溃自动熔断（`GX9BOOT.RUN`）。 |

---

<a id="releases-下载清单与校验"></a>
## 四、Releases 下载清单与 SHA-256 校验

所有二进制固件与 SD 卡安装包均发布在 **GitHub Releases（`nova-gx9-v9.0`）** 页面，完整可复现源码位于本分支 [gx9-studio/](gx9-studio/) 目录（完整校验文件见 [gx9-studio/SHA256SUMS.txt](gx9-studio/SHA256SUMS.txt)）：

| Release 附件 | 大小 | 用途 | SHA-256（前 16 位） |
|---|---:|---|---|
| **`GX9__V15.bin`** | 97.8 MiB | **修改版 DC-GX9 v1.5 引导固件**（注意两道下划线 `GX9__V15.bin`，仅需刷写一次，刷完机身显示 Ver 1.6） | `e74d9bc906cd3903…` |
| **`gx9_setpolicy.py`** | 15 KB | EEPROM `FIX` 区签名策略解锁脚本（将你自己备份的 `GX9F.TXT` 的 policy word `0xc00d` 改为 `0x0001`） | `0b182759bd1b5629…` |
| **`NOVAX9-Studio-v9.0-SDCard.zip`** | 654 KiB | **SD 卡一键整合包**（解压后将 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN` 与 `LUTS/` 放到卡根目录即可） | `bfa4efd112826e98…` |
| **`GX9LDR.BIN`** | 87.4 KiB | **NOVA GX9 v9.0 主程序**（ARMv7-A Zero-FPU，距 `0x047e0000` 安全余量 26.3 KiB，0 闪存写入） | `dece0140d572643f…` |
| **`NOVAUI.BIN`** | 309.0 KiB | v9.0 双语 4-bit 抗锯齿字库 + 13 款胶卷罐 + Lumix LUT 取景图标 + 菜单图标 | `00c6449e84fd9628…` |
| **`NOVALUTS.BIN`** | 704.2 KiB | 内置 326 款胶片 3D LUT 库（v9.0 精选展示 56 款经典胶片，Classic Chrome 置顶） | `bd14acf9eec5be24…` |
| **`SHA256SUMS.txt`** | <1 KB | 全部发行文件的完整 SHA-256 校验值 | — |

> [!CAUTION]
> **切勿向他人索取或使用别人的 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`！**  
> 每台 GX9 的 EEPROM 备份都包含本机独一无二的传感器坏点、快门与出厂校准数据。本仓库与 Releases **绝对不包含**任何单机 EEPROM 转储文件，你**必须**从自己的相机备份并用 `gx9_setpolicy.py` 生成属于你自己机身的解锁文件。

### 下载后校验命令（macOS / Linux）
```bash
shasum -a 256 -c SHA256SUMS.txt
```

---

<a id="完整安装与操作指南"></a>
## 五、完整安装与操作指南

### 情况 A：你已经刷过 `novax9` 引导固件（无需再刷机，30 秒升级！）

1. 从 **Releases** 下载 `NOVAX9-Studio-v9.0-SDCard.zip`（或单独下载 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`），将这 **3 个文件**复制到 SD 卡根目录（覆盖旧版，原有 `GX9CFG.BIN` 100% 兼容）。
2. *(macOS 用户强烈建议)* 清理隐藏文件并安全弹出：
   ```bash
   rm -f /Volumes/你的卡名/._* /Volumes/你的卡名/GX9BOOT.RUN && sync
   ```
3. **关键：冷启动一次！** GX9 的电源开关属于软关机，内存不会清空。更换 `GX9LDR.BIN` 后，请**拔掉相机电池等待约 30 秒**，再装回电池与 SD 卡开机，新版 **NOVA GX9 v9.0** 即会自动加载。

---

### 情况 B：原厂 DC-GX9 v1.5 全新首次安装（共 6 步，务必按顺序执行！）

```mermaid
flowchart TD
    S1["1. 核对机型与电量<br/>DC-GX9 (MC282) · 官方 FW v1.5 · 满电"] --> S2["2. 机内格式化 SD 卡<br/>进入工程模式 ROM BACKUP (DSC→SD)"]
    S2 --> S3["3. 电脑备份原厂母版 + 解锁策略<br/>python3 gx9_setpolicy.py --emit-edited"]
    S3 --> S4["4. 写回解锁后的 GX9F.TXT<br/>工程模式 ROM BACKUP (SD→DSC)"]
    S4 --> S5["5. 刷入修改版引导固件 GX9__V15.bin<br/>按回放键开始升级 (完成后显示 Ver 1.6)"]
    S5 --> S6["6. 拷贝 SD 卡运行时文件并冷启动<br/>GX9LDR.BIN + NOVAUI.BIN + NOVALUTS.BIN"]
    S6 --> OK(["开机 1 秒后长按 MENU/SET 呼出 NOVA GX9"])
    S4:::risk
    S5:::risk
    classDef risk fill:#3a261b,stroke:#d2ab52,color:#fff;
```

#### 第 1 步：核对机型、固件版本与电量
- 进入相机菜单 **设置 → 版本显示**，确认机身固件严格为 **Ver. 1.5**（如低于 1.5，请先去松下官网升级官方 v1.5）。
- 确认机身电池**满电（3 格满）**，准备一张稳定的 SD 卡（建议先在 **GX9 机内格式化**）。

#### 第 2 步：进入 GX9 服务模式并备份出厂 EEPROM（`DSC → SD`）
1. 相机关机，插入已机内格式化的 SD 卡，将顶部模式转盘拨至 **`P` 档**。
2. **同时按住**：`右方向键（WB）` + `回放键（▶）` + `AF/AE LOCK` 键不放，拨动电源开关 **开机**。
3. 开机后松开上述按键，立即**同时按下**：`AF/AE LOCK` + `MENU/SET` + `左方向键`，进入工程菜单（如未进入，关机重试按键时机）。
4. 在工程菜单中找到 **`ROM BACKUP`** → 选择 **`DSC → SD`**，将本机原厂 EEPROM 备份到 SD 卡根目录（生成 `GX9F.TXT`、`GX9A.TXT`、`GX9U.TXT`）。
5. 完成后关机，取出 SD 卡插到电脑。

#### 第 3 步：永久保存原厂母版并生成解锁版 `GX9F.TXT`
1. **立刻将 SD 卡根目录下的 `GX9F.TXT`、`GX9A.TXT`、`GX9U.TXT` 完整复制到电脑安全位置永久备份！**（这是你未来恢复原厂策略的唯一母版）。
2. 在电脑终端运行 `gx9_setpolicy.py`，将 policy word `0xc00d` 由 `0x0000` 改为 `0x0001`（仅改 1 个字节）：
   ```bash
   python3 gx9_setpolicy.py --verify 你的备份目录/GX9F.TXT
   python3 gx9_setpolicy.py --emit-edited 你的备份目录/GX9F.TXT 你的备份目录/GX9F_policy1.txt
   python3 gx9_setpolicy.py --verify 你的备份目录/GX9F_policy1.txt
   python3 gx9_setpolicy.py --locate-policy 你的备份目录/GX9F_policy1.txt
   # 确认输出包含 policy byte 0x01 后，将其重命名为 GX9F.TXT 覆盖到 SD 卡根目录
   ```

#### 第 4 步：写回解锁策略（`SD → DSC`，仅需一次）
1. 将放有解锁版 `GX9F.TXT` 的 SD 卡插回 GX9，保持满电。
2. 再次按第 2 步的方法进入工程菜单 → **`ROM BACKUP`** → 选择 **`SD → DSC`**，等待写回完成并安全退出关机。
3. 取出 SD 卡，删除卡根目录上的 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`（电脑母版永久保留）。

#### 第 5 步：刷写修改版引导固件 `GX9__V15.bin`（仅需一次）
> [!CAUTION]
> **必须先完成第 4 步策略解锁，才能执行本步骤！刷机全程约 2 分钟，绝对禁止断电、关机、拔卡或碰任何按键！**
1. 从 **Releases** 下载 `GX9__V15.bin`，先核对 SHA-256 严格为 `e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918`。
2. 确认文件名严格为 **`GX9__V15.bin`**（注意 `GX9` 与 `V15` 之间是**两条英文下划线**），复制到 SD 卡根目录。
3. 满电插入 SD 卡并开机，按下 **回放键（▶）**，屏幕会提示升级固件至 **Ver 1.6**（为跳过版本拦截的内部版本号）。
4. 确认升级，静待进度条走完且相机自动重启恢复正常取景画面。
5. 关机取卡，**立刻删除 SD 卡根目录下的 `GX9__V15.bin`**（避免每次按回放都弹出升级提示）。

#### 第 6 步：拷入 SD 卡运行时文件并冷启动
1. 将 **Releases** 中的 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`（或解压 `NOVAX9-Studio-v9.0-SDCard.zip`）复制到 SD 卡根目录。
2. 插回 SD 卡，**拔掉电池等 30 秒再装回电池开机**（彻底冷启动）。
3. 进入正常取景界面约 1 秒后，**长按 `MENU/SET` 键约 0.5 秒**，即可以丝滑幕帘动画进入 **NOVA GX9**！

---

### 自定义 `.cube` 3D LUT 导入教程

支持任意标准 Adobe / DaVinci Resolve `.cube` 文件（`17×17×17`、`33×33×33`、`65×65×65` 等均可，机内零浮点自动重采样至硬件 9×9×9 格点）：
1. 在 SD 卡根目录新建 `LUTS` 文件夹，将 `.cube` 文件命名为 **`1.CUB` ~ `16.CUB`**（例如 `A:\LUTS\1.CUB`、`A:\LUTS\2.CUB`）；或直接放在根目录命名为 `CUSTOM1.CUB` ~ `CUSTOM8.CUB`（最多共 24 个）。
2. 如 `.cube` 文件头部包含 `TITLE "你的风格名"`，机内会自动读取并显示该名称。
3. 在 GX9 上打开 NOVA GX9 菜单 → 按 `DISP` 进 **胶卷架** → 左侧分类移至最底部的 **`我的 LUT`** → 按 **`SET`** 或直接点击屏幕按钮即可立即扫描装载！

---

<a id="按键与触摸操作速查"></a>
## 六、按键、波轮与全屏触摸操作速查

| 场景 | 实体按键 / 波轮 | 全屏触摸 |
|---|---|---|
| **呼出 NOVA GX9 主菜单** | 取景页长按 **`MENU/SET`**（~0.5 秒）；短按仍打开松下原厂菜单 | — |
| **紧急退出 / 立即抓拍** | **半按快门**或按 **`DEL / Q.MENU`** 瞬间关闭菜单，绝不耽误拍摄与关机 | 点击左上角 **`◀ 返回`** |
| **主菜单（Home）** | `↑↓←→` 移动焦点；焦在胶卷时 **波轮切换胶卷**；焦在浓度时 **波轮调浓度（0~100%）**；**`DISP`** 进胶卷架；**`AF/AE LOCK`** 收藏/取消收藏；**`SET`** 进入子菜单或开关 LUT | 点击胶卷两侧 `◀ ▶` 切胶卷、点胶卷图标开关 LUT、点左上角分类标签进胶卷架、点 `★` 收藏、拖动浓度条、点击下方 3 大入口卡片 |
| **胶卷架（双栏）** | 左侧分类栏：`↑↓` 或波轮切分类（含顶部的 `★ 收藏` 与底部的 `我的 LUT`），`→ / SET` 进入右侧网格（在空「我的 LUT」按 `SET` 自动扫描）；右侧 4×3 网格：`↑↓←→` 选胶卷（第 1 列按 `←` 无缝返回左侧分类栏），`SET` 装载并返回，`AF/AE LOCK` 收藏 | 点击左侧分类直接切换、点击胶卷预览（再次点击确认装载）、点击翻页箭头 |
| **胶卷微调 / 专业调整 / HSL 调整** | `↑↓` 选参数行，`←→` 或波轮调节，**`DISP`** 隐藏菜单全屏对比实时取景，**`AF/AE LOCK`** 归零/重置，`DEL` 返回 | 直接拖动任意滑块、点击 8 色段色块切换 HSL 通道、点击「调整」页左下角取景窗切换全屏预览 |
| **显示设置（原「界面」）** | 第 1 行 **`语言 / Language`** 切换简体中文 / English；可调 8 套柔和哑光主题、标准/放大/超大界面缩放、导航栏样式、取景角标、进场动画、直出水印开关与编辑入口 | 直接点按左侧 8 颗主题色圆点即时换肤，或点击右侧任意设置行 |

---

<a id="重要注意事项与故障恢复"></a>
## 七、重要注意事项、安全保护与故障恢复

1. **严禁跨机型刷写**：`GX9__V15.bin` 与 `GX9LDR.BIN` 均硬编码验证 `DC-GX9`（`MC282`）与 `0x0151`（v1.5），请勿尝试在其他机型或非 v1.5 固件上操作。
2. **发现异响重启循环请立刻拔电池+拔卡！**：若任何异常导致相机反复重启且机身内部发出连续“咔哒”声（IBIS 机身防抖马达重复通电），**请立刻同时拔出电池与 SD 卡**，静置 20 秒后仅插电池开机检查。
3. **随时一键回归原厂**：**拔出 SD 卡（或删掉卡上 `GX9LDR.BIN`）即 100% 恢复原厂 GX9**；开机时**按住 `DISP` 键 1 秒**也会跳过加载直接进入原厂安全模式。
4. **3 次启动崩溃自动熔断**：程序内置 `GX9BOOT.RUN` 熔断器，若连续 3 次冷启动未完成初始化，会自动锁定跳过加载以保护机身；排除问题后删除卡上的 `GX9BOOT.RUN` 即可恢复。
5. **换卡 / 更新必须冷启动**：GX9 电源开关不会断掉 DRAM 供电；每次替换 `GX9LDR.BIN` 或 `NOVAUI.BIN` 后，请**拔电池等待约 30 秒**再装回开机，否则相机可能仍在运行内存中的旧版。
6. **关于机内回放与真实直出文件**：相机拍摄瞬间的快速预览与实际写入 SD 卡的 JPEG 走独立管线，评估胶片色彩、颗粒度与画框效果请以**SD 卡里保存的实拍 JPEG** 为准。
7. **关于水平仪实时倾角与开源构建**：当前版本已内置简约/双轴/奥之心 3 种水平仪样式（实机静态基准已生效，同时开机生成的只读 `GX9DIAG8.LOG` 用于社区继续完善 3 轴加速度计动态倾角驱动）。如需自行二次编译修改，源码与编译脚本均在 [gx9-studio/](gx9-studio/) 目录（依赖 `arm-none-eabi-gcc`、`python3` 及 macOS `swiftc`）。
8. **彻底恢复原厂未解锁状态（回滚）**：将你在第 3 步永久保存的**原厂母版 `GX9F.TXT`** 拷回 SD 卡根目录，进服务模式执行 `ROM BACKUP → SD → DSC`，再刷回松下官方原版 v1.5 固件即可。

---

<a id="免责声明与开源许可"></a>
## 八、免责声明与开源许可

### 免责声明（Disclaimer）
本项目属于**非官方社区技术研究与开源移植作品**，与松下公司（Panasonic Corporation）无任何关联，亦未获得其任何授权或背书。修改相机固件、进入工程模式及运行第三方运行时均存在潜在硬件风险（包括但不限于数据丢失、失去官方保修或设备变砖）。本仓库与 Releases 提供的所有代码、工具、固件及文档均按“**现状（AS-IS）**”提供，**不附带任何明示或暗示的担保**。使用本项目所产生的一切后果与风险均由使用者本人自行承担。

### 开源许可与致谢（License & Credits）
- **许可证**：严格遵循上游项目的 **[MIT + Commons Clause（禁止任何形式的商业售卖、付费代刷或捆绑销售）](LICENSE)**。严禁任何个人或商业机构将本免费开源项目用于收费售卖！
- **致谢**：
  - **[frxncyyy/nova](https://github.com/frxncyyy/nova)** — 原版 GX80 / GX85 NOVA 胶片模拟、9×9×9 硬件 3D LUT 与 `.cube` 架构；
  - **[hoangphi01/novax9](https://github.com/hoangphi01/novax9)** — 开创性的 DC-GX9（MC282）持久化引导加载器、`gx9_setpolicy.py` 解锁方案与安全架构；
  - 松下 Lumix 开源固件研究社区（`flickering-star/lumix-firmware-research`、`@Muyky`、`@FuchaZ`、`iampaulc/open-camera-firmware`）在 3D LUT 采集漏斗、SMP 缓存同步与底层逆向上的共享成果。

---

<a id="english-overview"></a>
## English Overview

**NOVA GX9 (Studio v9.0)** brings the full GX80/GX85 [NOVA](https://github.com/frxncyyy/nova) film-simulation workflow plus a ground-up bilingual touch Studio UI to the **Panasonic LUMIX DC-GX9 / GX7 Mark III (MC282, firmware v1.5 / `0x0151`)**, compatible with the persistent SD loader from [hoangphi01/novax9](https://github.com/hoangphi01/novax9).

### Highlights
- **Full-Screen Touch + Bilingual UI (简体中文 / English)** switchable live from `Display → Language`, with 3 UI scales (`Standard / Large / XL`), 8 refined low-saturation matte themes, 4-bit smooth anti-aliased fonts (`NOVAUI.BIN`), and a silky 12-step (~200 ms) upward curtain entry animation.
- **56 Curated Film Stocks + Custom `.cube` Support**: Classic Chrome front-and-center, 13 film-matched 35 mm canister sprites, split Film Shelf with always-visible **★ Favorites** and **My LUTs** (`A:\LUTS\1.CUB..16.CUB` & `A:\CUSTOM1..8.CUB`, zero-FPU on-camera trilinear resampling with `TITLE` extraction).
- **Live Grading, 8-Band HSL & Broadcast Vectorscope**: Hardware ISP 13-bit linear WB + 28-segment Tone Curves + continuous 8-band HSL that visibly shifts the live **24-Patch ColorChecker** and **Broadcast Vectorscope** (`R/M/B/C/G/Y` targets, skin-tone I-line, baseline vs live 12-gon, live WB neutral dot).
- **Direct-Out Uncropped EXIF Photo Frames & G9-Class Organic Film Grain**: Real-time camera-native JPEG framing (`Slim White`, `Centered Classic`, `Cinema Dark`, `Corner Text`, `Retro Date`) with live auto-read **Aperture / Shutter / ISO / Focal Length** (`RAW` stays 100% untouched).
- **4-Layer Eco-Sleep Recovery**: Keeps `Hold MENU/SET` responsive after Auto Eco-Sleep without pulling the battery.

### Quick Install
- Download binaries from the **Releases (`nova-gx9-v9.0`)** page and verify against `SHA256SUMS.txt`.
- **Already running NOVAX9?** Extract `NOVAX9-Studio-v9.0-SDCard.zip` (`GX9LDR.BIN`, `NOVAUI.BIN`, `NOVALUTS.BIN`) to your SD card root, pull the battery for ~30 s (cold boot), power on, and **hold `MENU/SET` (~0.5 s)**.
- **Fresh install from stock GX9 v1.5?** Follow Steps 1–6 above (Service Mode `DSC→SD` backup → `gx9_setpolicy.py` on **your own** `GX9F.TXT` → `SD→DSC` → flash `GX9__V15.bin` showing Ver 1.6 → copy SD card files → 30 s cold boot).
- **Safety:** DC-GX9 (`MC282`, v1.5) ONLY. Never use someone else's `GX9F.TXT`. Card out = 100% stock GX9. Licensed under **MIT + Commons Clause** (free to use and modify; **not for commercial sale**).
