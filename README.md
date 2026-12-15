<p align="center">
  <img alt="NOVA GX9 v12.0 — Custom 3:2 Minimalist HUD, Real-Time 3D LUT & Zero-Stretch M43 Watermarks for Panasonic LUMIX DC-GX9" src="docs/gx9-studio/images/novax9_v12_features_poster.jpg" width="900">
</p>

<h1 align="center">NOVA GX9 v12.0 — Panasonic LUMIX DC-GX9 实时 3D LUT、3:2 极简 HUD 与胶片创作系统</h1>

<p align="center">
  <b>基于 <a href="https://github.com/frxncyyy/nova">frxncyyy/nova</a>（GX80/GX85）与 <a href="https://github.com/hoangphi01/novax9">hoangphi01/novax9</a>（DC-GX9 持久化引导）深度融合重构</b><br/>
  <sub>全新 3:2 极简取景 HUD · 苹果风格 1% 实时电量环 · 实时 48-Bin 直方图 · Fn 抽屉自动避让 · 零拉伸 M43 直出水印 · 56 款精选胶卷 + 自定义 .cube</sub>
</p>

<p align="center">
  <img alt="Model: DC-GX9 / GX7 Mark III (MC282)" src="https://img.shields.io/badge/机型-DC--GX9%20%2F%20GX7%20Mark%20III%20(MC282)-d2ab52?style=flat-square">
  <img alt="Firmware: v1.5 (0x0151)" src="https://img.shields.io/badge/底包固件-v1.5%20(0x0151)-3fb950?style=flat-square">
  <img alt="Release: NOVA GX9 v12.0" src="https://img.shields.io/badge/版本-NOVA%20GX9%20v12.0-f47e2c?style=flat-square">
  <img alt="UI: 简体中文 / English" src="https://img.shields.io/badge/界面-简体中文%20%2F%20English-8b72c4?style=flat-square">
  <img alt="License: AGPL-3.0" src="https://img.shields.io/badge/许可-AGPL--3.0-c8625c?style=flat-square">
</p>

<p align="center">
  <a href="#v120-更新说明与当前已知问题">v12.0 更新与已知 Bug</a> ·
  <a href="#实机效果与-v120-hud-界面展示">实机与 HUD 展示</a> ·
  <a href="#核心功能亮点">核心功能</a> ·
  <a href="#文件下载与校验">文件下载与校验</a> ·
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

<a id="v120-更新说明与当前已知问题"></a>
## 一、v12.0 更新说明与当前已知问题（Release Notes & Known Bugs）

完整版变更记录另见 [gx9-studio/RELEASE_NOTES_v12.0.md](gx9-studio/RELEASE_NOTES_v12.0.md)。

### ✨ v12.0 新增功能与核心修复（相比 v9.0）

1. **全新 3:2 极简风格实时取景 HUD（`显示 → 极简取景 HUD` 自由开关）**
   - 充分利用 GX9 3:2 液晶屏左右黑边放置精简参数，**中间 4:3 实时取景画面 100% 零裁切**，取消杂乱半透明底框。
   - **哈苏橙圆形曝光档位标**：比例修正真圆显示 `A / S / M / P / iA / C1~C3 / MOV`，并与底部黄色激活下划线联动（`A` 档下划线在光圈、`S` 档在快门、`M` 档两者同时高亮）。
   - **苹果风格圆形 1% 实时电量环**：直读实机电池 10mV 实时电压（`0x05ec4b66`，经新旧电池实机换电校验），`> 20%` 显示苹果绿进度环，`≤ 20%` 自动转为苹果红低电警示。
   - **实时硬件参数全面绑定**：
     - **实时 48-Bin 亮度直方图**：直连 GX9 LCD 显示对象（`0x05ec4648 -> +0x30` 非缓存 Y 平面 `768×480`），经 `loader3.bin` MMU 页表验证与 `ATS1CPR` 读前安全检查。
     - **实时对焦模式（`AFS / AFF / AFC / MF`）**：接入相机有效对焦模式字节（`0x0613b8db` / `0x0613c1f5`）及实体三档对焦拨杆回退，切换 `MF` 时自动高亮黄色。
     - **实时 ISO / 快门 / 光圈 / 焦段 / 剩余张数 / 画质（`JPG · RAW · R+J`） / 白平衡与实时开尔文（支持 `K1~K4` 直接显示如 `5700K`） / 物理 EV 补偿拨盘（`-5.0 ~ +5.0 EV`）**。
2. **原厂 `Fn` 快捷键抽屉自动避让（Auto-Yield）**
   - 在自定义 HUD 下保留原厂右侧 `色彩滤镜 / < / Fn` 三枚原生触控标签；
   - 当点击 `Fn` 或 `<` 弹出右侧整列 `Fn4~Fn8` 快捷键菜单时，自动识别原生弹窗并**实时让出 `x = 708..863` 全高区域**，同时将底部 ISO 与直方图左移，彻底杜绝自定义 HUD 遮挡原厂 `Fn` 抽屉的问题。
3. **零拉伸（0.000% 畸变）M43 画框直出水印**
   - **彻底修复 20MP 双条带横拍照片下半部纵向压扁/拉伸问题**：改为以画面中线为锚点的 1:1 严格等比缩放映射（横纵缩放比完全一致、无中缝折痕、圆形物体 100% 保持正圆）。
   - 保持 **左 = 右 = 上 等距窄边框**、居中厚白框更换为 **Micro Four Thirds（M43）标识**、采用哈苏风格 **Futura-Medium 抗锯齿字库（全预设增大一号）**，并支持基于机身重力传感器的**横/竖拍自适应水印**。
4. **零闪烁渲染引擎与界面细节优化**
   - 同步渲染 `eglSwapBuffers` 即将翻转的后端缓冲，配合菜单开启时自动屏蔽原厂硬件叠加层（原厂水平仪/对焦框/曝光标），消除大菜单闪烁与半截取景串屏。
   - 精简菜单：移除此前实机不可靠的软件水平仪与无实效的 MF 对焦风格选项，工具页保持简洁 5 项；胶卷微调与专业调整彻底独立，主题色微调提亮，强效 Q16 光学暗角生效。
   - 发行版默认关闭阶段性调试日志写入（不再向 SD 卡刷写 `GX9DIAG*` / `GX9DIFF*`），进一步降低 SD 卡 I/O 占用并留出 `10.9 KiB` BSS 安全裕量。
5. **README 安装指南两处勘误修正**
   - 修正刷写引导固件 `GX9__V15.bin` 的触发按键为：**关机状态下按住回放键（▶）开机**；
   - 明确说明：开机后屏幕显示 **1.6 版本更新**，**更新完成后机身版本信息里仍会显示 1.5**（正常现象，并非升级失败）。

### ⚠️ 当前已知问题与局限（Known Bugs & Limitations）

> [!NOTE]
> 以下为当前 v12.0 版本的真实状态，透明列出便于社区了解与后续迭代：
> 1. **闪光灯图标未接入实时状态（本版暂缓）**：自定义 HUD 左侧闪光灯图标固定显示默认样式，不会随内闪弹起或闪光灯模式切换变化。
> 2. **测光模式图标未接入实时状态**：自定义 HUD 左侧测光模式图标目前固定显示多重测光（Multi），待后续实机采点验证后再接入动态切换。
> 3. **实时直方图 / 对焦模式 / 实体 EV 拨盘 / `Fn` 抽屉自动避让**：以上 4 项基于 DC-GX9 v1.5 完整反汇编、MMU 页表及实机日志精准接通，并已通过主机单元测试与 1:1 渲染校验；如在特殊档位（如 iA / 创意滤镜 / 视频档）或外接镜头下遇到边界异常，欢迎提交 Issue 反馈。
> 4. **画框水印构图说明**：为在 GX9 20MP 双条带硬件管线内实现 **0% 拉伸变形** 并保留上左右等距窄边框，横拍画框会保留完整水平视角并对底部区域留白给水印栏（轻微上下裁切，无任何压扁拉伸）；如需绝对零裁切，可切换为「角标文字」或「复古日期」样式。所有模式均**不修改 RAW 原始文件**。
> 5. **EVF 电子取景器模式**：切换至 EVF 时，自定义 HUD 自动按 EVF 视口等比缩放；原生 `Fn` 触控抽屉避让仅在 3:2 背面液晶屏生效。

---

<a id="实机效果与-v120-hud-界面展示"></a>
## 二、实机效果与 v12.0 HUD / 水印 1:1 渲染展示

### 1. 全新 3:2 极简 HUD（档位联动下划线 + 苹果电量环 + 实时直方图 + Fn 抽屉自动避让）
<p align="center">
  <img alt="NOVA GX9 v12.0 3:2 HUD：A档光圈黄线 + 86%苹果绿电量环 + 实时直方图" src="docs/gx9-studio/images/v12_hud_A_86pct.png" width="48%">
  <img alt="NOVA GX9 v12.0 3:2 HUD：Fn快捷键抽屉弹出时自动避让右侧整栏" src="docs/gx9-studio/images/v12_hud_fn_open.png" width="48%">
</p>
<p align="center">
  <img alt="NOVA GX9 v12.0 3:2 HUD：S档快门黄线 + AFC + RAW + 5200K" src="docs/gx9-studio/images/v12_hud_S_afc.png" width="48%">
  <img alt="NOVA GX9 v12.0 3:2 HUD：M档双黄线 + MF高亮 + 16%苹果红低电环" src="docs/gx9-studio/images/v12_hud_M_low16.png" width="48%">
</p>

### 2. v12.0 零拉伸 M43 画框几何校验（20MP 双条带 0.000% 畸变证明）与实机屏摄
<p align="center">
  <img alt="v12.0 2-Band 几何网格正圆校验：0.000% 拉伸、无接缝折痕、等距三边窄白框 + M43 标识" src="docs/gx9-studio/images/v12_wm_2band_circle.png" width="68%">
</p>
<p align="center">
  <sub><b>20MP 双条带水印几何校验图</b>：同心圆与 45° 对角线跨越中线完全保持正圆与笔直，彻底解决旧版下半图纵向压扁拉伸。</sub>
</p>

<p align="center">
  <img alt="DC-GX9 实机主菜单界面" src="docs/gx9-studio/images/real_gx9_home_ui.jpg" width="48%">
  <img alt="DC-GX9 实机专业调整页与硬件透明实时取景窗" src="docs/gx9-studio/images/real_gx9_adjust_liveview.jpg" width="48%">
</p>
<p align="center">
  <img alt="DC-GX9 实机直出水印设置界面" src="docs/gx9-studio/images/real_gx9_watermark_ui.jpg" width="48%">
  <img alt="DC-GX9 机内直出实拍原片：极简白框 + 自动 EXIF" src="docs/gx9-studio/images/real_sooc_slim_frame.jpg" width="48%">
</p>

### 3. NOVA Studio 菜单 1:1 界面总览（中文 / English）
<p align="center">
  <img alt="NOVA GX9 中文主菜单" src="docs/gx9-studio/images/sim_home_cn.png" width="48%">
  <img alt="NOVA GX9 English Home" src="docs/gx9-studio/images/sim_home_en.png" width="48%">
</p>
<p align="center">
  <img alt="NOVA GX9 双栏胶卷架（收藏 + 4x3 胶卷罐）" src="docs/gx9-studio/images/sim_shelf_cats.png" width="48%">
  <img alt="NOVA GX9 我的 LUT 自定义 .cube 扫描" src="docs/gx9-studio/images/sim_shelf_mylut.png" width="48%">
</p>
<p align="center">
  <img alt="NOVA GX9 胶卷微调：真实胶片 LUT 曲线 + 矢量图" src="docs/gx9-studio/images/sim_finetune_cn.png" width="48%">
  <img alt="NOVA GX9 HSL 调整：矢量图 + 24色标准色卡联动" src="docs/gx9-studio/images/sim_hsl_adjust.png" width="48%">
</p>

---

<a id="核心功能亮点"></a>
## 三、核心功能亮点（NOVA GX9 v12.0）

| 模块 | 详细特性 |
|---|---|
| **3:2 极简实时取景 HUD** | 适配 GX9 3:2 屏幕左右黑边、中心 4:3 零裁切；哈苏橙真圆档位标 + 档位联动黄线 + 苹果 1% 实时电压电量环 + 实时 48-Bin 亮度直方图 + 实时对焦模式（`AFS/AFF/AFC/MF`）+ 实时 ISO/WB 开尔文/EV 拨盘 + 原厂 `Fn` 抽屉自动避让。 |
| **实时 9×9×9 硬件 3D LUT** | 单点挂钩 Venus Engine `0x0403F31E`（`flags=0x07` 全通道 `Y+Cb+Cr`），**实时取景（LCD/EVF）与机内直出 JPEG 同步生效**；支持 0~100% 浓度波轮混合与 96 个独立胶卷配方记忆（自动防抖保存至 `GX9CFG.BIN`）。 |
| **56 款精选经典胶片 + 自定义 `.cube`** | **Classic Chrome** 置顶首位；内置富士 X-Trans、柯达负片、电影胶片、反转片、黑白传奇、拍立得、创意风格 7 大类；胶卷架常驻 **`★ 收藏`** 与 **`我的 LUT`**，机内零浮点直接解析标准 Adobe / DaVinci `.cube`（最多 24 个，自动提取 `TITLE`）。 |
| **独立胶卷微调 + 专业调色与 8 色段 HSL** | 胶卷微调与大菜单专业调整完全解耦独立；硬件 ISP 13-bit 线性 RGB 白平衡 + 8 套 28 段 Tone Curve 预设 + 曝光/对比度/阴影/高光/黑白色阶/饱和度/强效光学暗角；8 色段连续 HSL 联动 **24 色标准色卡** 与 **广播级颜色矢量图**。 |
| **零拉伸 M43 直出水印画框** | 20MP 双条带 1:1 零拉伸映射（0.000% 畸变、零接缝、RAW 原片 100% 不动）；上左右等距窄边框 + M43 标识 + 哈苏风格 Futura 抗锯齿字体 + 横/竖拍重力自适应 + 实时自动读取光圈、快门、ISO 与镜头焦段。 |
| **G9 级有机胶片颗粒** | Zero-FPU 零浮点颗粒混合器，精准旁路 4 处多余软焦模糊，支持细/粗颗粒共 6 档，在画框模式下自动限定于照片内框区域，绝不污染白边。 |
| **全屏触控 + 中英双语 + 零闪烁 & 免拔电池唤醒** | 硬件触控（Task-14 `0x03F79462`）；中英双语实时切换 + 8 套明亮哑光主题 + 3 档界面缩放；同步双缓冲绘制 + 硬件叠加层隔离；4 层自动睡眠恢复机制解决经济睡眠后长按 `SET` 失效问题。 |

---

<a id="文件下载与校验"></a>
## 四、文件下载与 SHA-256 校验

轻量级 SD 卡运行时文件已同步打包在仓库 [gx9-studio/dist/](gx9-studio/dist/) 目录，完整发行文件（含首次刷机引导底包 `GX9__V15.bin`）发布于 **GitHub Releases**，完整可复现源码位于 [gx9-studio/](gx9-studio/) 目录（校验清单见 [gx9-studio/SHA256SUMS.txt](gx9-studio/SHA256SUMS.txt)）：

| 文件 | 大小 | 用途 | SHA-256（前 16 位） |
|---|---:|---|---|
| **`GX9__V15.bin`** *(Releases)* | 97.8 MiB | **修改版 DC-GX9 v1.5 引导固件**（两道下划线 `GX9__V15.bin`，仅首次安装刷写一次：按住回放键开机显示 1.6 更新，完成后仍显示 1.5） | `e74d9bc906cd3903…` |
| [`gx9_setpolicy.py`](gx9-studio/gx9_setpolicy.py) | 15 KB | EEPROM `FIX` 区签名策略解锁脚本（将本人备份的 `GX9F.TXT` 的 policy word `0xc00d` 改为 `0x0001`） | `0b182759bd1b5629…` |
| [`NOVAX9-Studio-v12.0-SDCard.zip`](gx9-studio/dist/NOVAX9-Studio-v12.0-SDCard.zip) | 668 KiB | **v12.0 SD 卡一键整合包**（解压后将 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN` 与 `LUTS/` 复制到卡根目录） | `d4c1d909d68fc319…` |
| [`GX9LDR.BIN`](gx9-studio/dist/GX9LDR.BIN) | 103.4 KiB | **NOVA GX9 v12.0 主程序**（ARMv7-A Zero-FPU，距 `0x047e0000` 安全余量 10.9 KiB，0 闪存写入） | `e3e71b60755095c5…` |
| [`NOVAUI.BIN`](gx9-studio/dist/NOVAUI.BIN) | 314.4 KiB | v4 双语 4-bit 抗锯齿字库 + Futura-Medium 水印字库 + M43 矢量标识 + 13 款胶卷罐素材 | `209808f15dab6429…` |
| [`NOVALUTS.BIN`](gx9-studio/dist/NOVALUTS.BIN) | 704.2 KiB | 内置 326 款胶片 3D LUT 库（精选展示 56 款经典胶片，Classic Chrome 置顶） | `bd14acf9eec5be24…` |
| [`SHA256SUMS.txt`](gx9-studio/SHA256SUMS.txt) | <1 KB | 全部发行文件的完整 SHA-256 校验值 | — |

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

### 情况 A：你已经刷过 `novax9` 引导固件（无需再刷机，30 秒升级到 v12.0！）

1. 下载 [`NOVAX9-Studio-v12.0-SDCard.zip`](gx9-studio/dist/NOVAX9-Studio-v12.0-SDCard.zip)（或单独下载 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`），将这 **3 个文件**复制到 SD 卡根目录覆盖旧版（原有 `GX9CFG.BIN` 100% 兼容）。
2. *(macOS 用户强烈建议)* 清理隐藏文件并安全弹出：
   ```bash
   rm -f /Volumes/你的卡名/._* /Volumes/你的卡名/GX9BOOT.RUN && sync
   ```
3. **关键：冷启动一次！** GX9 电源开关属于软关机，内存不会清空。更换 `GX9LDR.BIN` 后，请**拔掉相机电池等待约 30 秒**，再装回电池与 SD 卡开机，新版 **NOVA GX9 v12.0** 即会自动加载。

---

### 情况 B：原厂 DC-GX9 v1.5 全新首次安装（共 6 步，务必按顺序执行！）

```mermaid
flowchart TD
    S1["1. 核对机型与电量<br/>DC-GX9 (MC282) · 官方 FW v1.5 · 满电"] --> S2["2. 机内格式化 SD 卡<br/>进入工程模式 ROM BACKUP (DSC→SD)"]
    S2 --> S3["3. 电脑备份原厂母版 + 解锁策略<br/>python3 gx9_setpolicy.py --emit-edited"]
    S3 --> S4["4. 写回解锁后的 GX9F.TXT<br/>工程模式 ROM BACKUP (SD→DSC)"]
    S4 --> S5["5. 刷入修改版引导固件 GX9__V15.bin<br/>按住回放键(▶)开机触发 1.6 更新，完成后仍显示 1.5"]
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
3. **相机关机状态下满电插入 SD 卡，按住 回放键（▶）不放，再拨动电源开关开机**；此时屏幕会自动弹出固件升级提示，显示 **升级至 1.6 版本（Ver. 1.6）**（用于通过原厂版本号校验的引导包头）。
4. 确认升级，静待进度条走完且相机自动重启恢复正常取景画面。
5. **重要说明**：**更新完成后，进入相机菜单「版本显示」看到的机身版本仍然会显示为 `Ver. 1.5`——这是完全正常的现象，并非刷机失败！**
6. 关机取卡，**立刻删除 SD 卡根目录下的 `GX9__V15.bin`**（避免日后误触发升级提示）。

#### 第 6 步：拷入 SD 卡运行时文件并冷启动
1. 将 [`GX9LDR.BIN`](gx9-studio/dist/GX9LDR.BIN)、[`NOVAUI.BIN`](gx9-studio/dist/NOVAUI.BIN)、[`NOVALUTS.BIN`](gx9-studio/dist/NOVALUTS.BIN)（或解压 `NOVAX9-Studio-v12.0-SDCard.zip`）复制到 SD 卡根目录。
2. 插回 SD 卡，**拔掉电池等 30 秒再装回电池开机**（彻底冷启动）。
3. 进入正常取景界面约 1 秒后，**长按 `MENU/SET` 键约 0.5 秒**，即可以丝滑幕帘动画进入 **NOVA GX9 v12.0**！如需启用 3:2 极简 HUD，进入 **显示 → 极简取景 HUD** 打开即可。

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
| **3:2 极简 HUD（取景态）** | 原厂快门 / 拨盘 / 对焦拨杆 / EV 拨盘完全正常联动 | 右侧原厂 `滤镜 / < / Fn` 三枚按钮正常可点，展开 `Fn4~Fn8` 抽屉时 HUD 自动避让 |
| **主菜单（Home）** | `↑↓←→` 移动焦点；焦在胶卷时 **波轮切换胶卷**；焦在浓度时 **波轮调浓度（0~100%）**；**`DISP`** 进胶卷架；**`AF/AE LOCK`** 收藏；**`SET`** 进入子菜单或开关 LUT | 点击胶卷两侧 `◀ ▶` 切胶卷、点胶卷图标开关 LUT、点分类标签进胶卷架、点 `★` 收藏、拖动浓度条、点击下方 3 大入口卡片 |
| **胶卷架（双栏）** | 左侧分类栏：`↑↓` 或波轮切分类（含 `★ 收藏` 与 `我的 LUT`），`→ / SET` 进入右侧网格；右侧 4×3 网格：`↑↓←→` 选胶卷（第 1 列按 `←` 返回分类栏），`SET` 装载并返回，`AF/AE LOCK` 收藏 | 点击左侧分类切换、点击胶卷预览（再点确认装载）、点击翻页箭头 |
| **胶卷微调 / 专业调整 / HSL 调整** | `↑↓` 选参数行，`←→` 或波轮调节，**`DISP`** 隐藏菜单全屏对比实时取景，**`AF/AE LOCK`** 归零/重置，`DEL` 返回 | 直接拖动滑块、点击 8 色段色块切换 HSL 通道、点击「调整」页左下角取景窗切换全屏预览 |
| **显示设置** | 第 1 行 **`语言 / Language`** 切换中英双语；可调 8 套明亮哑光主题、界面缩放、导航栏、**极简取景 HUD 开关**、直出水印开关与编辑入口 | 点按左侧 8 颗主题色圆点即时换肤，或点按右侧任意设置行 |

---

<a id="重要注意事项与故障恢复"></a>
## 七、重要注意事项、安全保护与故障恢复

1. **严禁跨机型刷写**：`GX9__V15.bin` 与 `GX9LDR.BIN` 均硬编码验证 `DC-GX9`（`MC282`）与 `0x0151`（v1.5），请勿尝试在其他机型或非 v1.5 固件上操作。
2. **发现异响重启循环请立刻拔电池+拔卡！**：若任何异常导致相机反复重启且机身内部发出连续“咔哒”声（IBIS 机身防抖马达重复通电），**请立刻同时拔出电池与 SD 卡**，静置 20 秒后仅插电池开机检查。
3. **随时一键回归原厂**：**拔出 SD 卡（或删掉卡上 `GX9LDR.BIN`）即 100% 恢复原厂 GX9**；开机时**按住 `DISP` 键 1 秒**也会跳过加载直接进入原厂安全模式。
4. **3 次启动崩溃自动熔断**：程序内置 `GX9BOOT.RUN` 熔断器，若连续 3 次冷启动未完成初始化，会自动锁定跳过加载以保护机身；排除问题后删除卡上的 `GX9BOOT.RUN` 即可恢复。
5. **换卡 / 更新必须冷启动**：GX9 电源开关不会断掉 DRAM 供电；每次替换 `GX9LDR.BIN` 或 `NOVAUI.BIN` 后，请**拔电池等待约 30 秒**再装回开机，否则相机可能仍在运行内存中的旧版。
6. **关于机内回放与真实直出文件**：相机拍摄瞬间的快速预览与实际写入 SD 卡的 JPEG 走独立管线，评估胶片色彩、颗粒度、暗角与画框效果请以**SD 卡里保存的实拍 JPEG** 为准。
7. **从源码自行编译**：完整源码与构建脚本均在 [gx9-studio/](gx9-studio/) 目录（依赖 `arm-none-eabi-gcc`、`python3`，资源打包依赖 macOS `swiftc`）。
8. **彻底恢复原厂未解锁状态（回滚）**：将你在第 3 步永久保存的**原厂母版 `GX9F.TXT`** 拷回 SD 卡根目录，进服务模式执行 `ROM BACKUP → SD → DSC`，再刷回松下官方原版 v1.5 固件即可。

---

<a id="免责声明与开源许可"></a>
## 八、免责声明与开源许可

### 免责声明（Disclaimer）
本项目属于**非官方社区技术研究与开源移植作品**，与松下公司（Panasonic Corporation）无任何关联，亦未获得其任何授权或背书。修改相机固件、进入工程模式及运行第三方运行时均存在潜在硬件风险（包括但不限于数据丢失、失去官方保修或设备变砖）。本仓库与 Releases 提供的所有代码、工具、固件及文档均按“**现状（AS-IS）**”提供，**不附带任何明示或暗示的担保**。使用本项目所产生的一切后果与风险均由使用者本人自行承担。

### 开源许可与致谢（License & Credits）
- **许可证**：本分支（`nova-gx9` / NOVA GX9）采用 **[GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)** 开源协议发布（任何修改或衍生版本若对外分发或提供网络服务，均须以 AGPL-3.0 协议同步公开完整源码；仓库内原有第三方字体/LUT 素材保留各自原协议，上游 `frxncyyy/nova` 原有部分遵循其原仓库协议说明）。
- **致谢**：
  - **[frxncyyy/nova](https://github.com/frxncyyy/nova)** — 原版 GX80 / GX85 NOVA 胶片模拟、9×9×9 硬件 3D LUT 与 `.cube` 架构；
  - **[hoangphi01/novax9](https://github.com/hoangphi01/novax9)** — 开创性的 DC-GX9（MC282）持久化引导加载器、`gx9_setpolicy.py` 解锁方案与安全架构；
  - 松下 Lumix 开源固件研究社区（`flickering-star/lumix-firmware-research`、`@Muyky`、`@FuchaZ`、`iampaulc/open-camera-firmware`）在 3D LUT 采集漏斗、SMP 缓存同步与底层逆向上的共享成果。

---

<a id="english-overview"></a>
## English Overview

**NOVA GX9 v12.0** brings the full [frxncyyy/nova](https://github.com/frxncyyy/nova) film-simulation workflow, a ground-up bilingual touch Studio UI, a custom **3:2 Minimalist Live View HUD**, and **Zero-Stretch M43 EXIF Watermarks** to the **Panasonic LUMIX DC-GX9 / GX7 Mark III (MC282, firmware v1.5 / `0x0151`)**, compatible with the persistent SD loader from [hoangphi01/novax9](https://github.com/hoangphi01/novax9).

### What's New in v12.0
- **Custom 3:2 Minimalist Live View HUD** (`Display → Minimal HUD`): Uncropped 4:3 viewfinder flanked by pure-black 3:2 pillarboxes, circular Hasselblad-orange mode badge (`A/S/M/P/iA/C1–C3/MOV`), mode-aware active yellow underline (`A`=Aperture, `S`=Shutter, `M`=Both), Apple-style 1% live circular battery ring driven by real 10 mV voltage (`0x05ec4b66`, Green `>20%`, Red `≤20%`), **real-time 48-bin live Y-plane luminance histogram** (`0x05ec4648 -> +0x30`), live Focus Mode (`AFS/AFF/AFC/MF`), live ISO (`0x05f800b0`), live WB + Kelvin (`K1–K4`), live Quality (`JPG/RAW/R+J`), live remaining shots, and physical EV dial readout.
- **Native `Fn` Drawer Auto-Yield**: Preserves Panasonic's 3 right-edge native touch tabs and automatically yields the entire `x = 708..863` panel whenever the `Fn4–Fn8` or `<` drawer slides open, shifting the histogram left with zero overlap.
- **Zero-Stretch (0.000% Distortion) M43 Gallery Watermarks**: Fixed vertical squish in 20MP 2-band landscape captures using uniform 1:1 scale anchored at `half_h`; equal narrow 3-side borders, Micro Four Thirds emblem, larger Futura-Medium AA typography, and accelerometer-driven adaptive Portrait/Landscape framing (`RAW` untouched).
- **Zero-Flicker Engine & Cleaner Tools**: Synchronous back-buffer rendering with hardware OSD plane isolation; decoupled Fine-Tune & Adjust pipelines; removed unreliable software spirit level and MF style stubs; disabled temporary Stage-15 SD diagnostic logging.

### Known Bugs & Limitations (v12.0)
- **Flash icon** is intentionally deferred in v12.0 and stays at its default indicator state.
- **Metering mode icon** currently displays Multi-metering by default pending on-camera address verification.
- **Live histogram, Focus Mode, EV dial, and native `Fn` drawer auto-yield** were implemented from full GX9 v1.5 disassembly, MMU proof, and hardware logs and verified via host unit/visual suites; please report any edge-case findings on specific modes or lenses.
- **Landscape framed watermarks** keep full horizontal width with 0.000% stretch by slightly trimming top/bottom framing for the gallery chin (use Corner Text / Retro Date for zero framing trim; `RAW` is always untouched).

### Quick Install
- **Already running NOVAX9?** Download [`NOVAX9-Studio-v12.0-SDCard.zip`](gx9-studio/dist/NOVAX9-Studio-v12.0-SDCard.zip) (`GX9LDR.BIN`, `NOVAUI.BIN`, `NOVALUTS.BIN`), extract to your SD card root, pull the battery for ~30 s (cold boot), power on, and **hold `MENU/SET` (~0.5 s)**.
- **Fresh install from stock GX9 v1.5?** Follow Steps 1–6 above:
  1. Service Mode `DSC→SD` backup → run `gx9_setpolicy.py` on **your own** `GX9F.TXT` → `SD→DSC`.
  2. Copy `GX9__V15.bin` (two underscores) to SD root, **hold the Playback (`▶`) button while powering on** to trigger the **Ver. 1.6** update prompt; **after the update completes, the camera version screen still shows `Ver. 1.5` (this is completely normal!)**.
  3. Delete `GX9__V15.bin`, copy `GX9LDR.BIN` + `NOVAUI.BIN` + `NOVALUTS.BIN` to SD root, pull battery for 30 s, and power on.
- **Safety:** DC-GX9 (`MC282`, v1.5) ONLY. Never use someone else's `GX9F.TXT`. Card out = 100% stock GX9. Licensed under **[AGPL-3.0](LICENSE)** (third-party bundled fonts/LUTs and upstream portions retain their respective original notices).
