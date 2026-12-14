# gx9-nova-lab

> **Panasonic Lumix DC-GX9（国行，固件 1.5）固件研究 · 刷机/救回链 · NOVA 卡载荷移植**
>
> 仅用于自有设备的固件研究、互操作性与个人备份。不提供官方固件、签名密钥或一键刷机工具。

---

## 1. 项目定位

本仓库把 GX9 固件逆向、刷机/救回、卡载荷开发三条线放在一起，重点是**可复验的地址、可回滚的刷写、可重复的真机证据**。

四个项目（本体 / 参考实现 / 同类型 / 上游父项目）的关系与引用规则见
[`docs/PROJECT-MAP.md`](docs/PROJECT-MAP.md)：**本仓库是唯一的开发基线** —— 载荷源码、构建脚本、
门禁、真机实验与文档全部在这里；`gx9-nova-menu`、`novax9`、`frxncyyy/nova` 都是**参考项目（只读）**。
代码迁入过程见 [`docs/analysis/代码迁入与仓库关系-2026-12-13.md`](docs/analysis/代码迁入与仓库关系-2026-12-13.md)。

| 本仓库提供 | 本仓库不提供 |
|---|---|
| GX9 1.5 地址表（字节级证据 + 可信度分级） | 官方固件镜像 / 下载站 |
| 造包、验签、审计、反汇编工具（纯离线） | 签名私钥 / 厂商密钥 |
| 刷机路径、变砖诊断、救回步骤（真机记录） | 一键刷机工具 |
| 卡载荷源码与真机日志（菜单 / LUT / 输入隔离） | 对其他机型或固件版本的兼容性承诺 |
| 与独立路线的交叉验证记录 | 商业用途授权 |

> 与 Panasonic 无关联。刷机有风险，动手前先读 §4。

---

## 2. 当前状态

卡载荷是一套 **NOVA 菜单 + 实时 3D LUT**：从 SD 卡启动，不改固件；菜单为 Luminol 风格三级焦点，
7 个 L1 项 / 48 行 / 409 值，中文界面；LUT 支持 4 个 S5L 17³ 槽位、强度 0–100%，选择与强度写卡持久化。

| 项 | 当前值 |
|---|---|
| 固件基线 | `GX9_minimal_v154_signed`（`0x0154`）：`0x8407D030` 卡钩子 + `0x03E9F000` 152 B stub |
| 卡载荷（卡上） | `09e691bd…`（256,336 B：**A 路线 LUT 浮窗真机可用**，8×34 版式 + `FGLASS` + 10% 强度档 + 长按重复）+ `NOVALANG d9b59638…` + `NOVALUTS.BIN d036450f…`（8 条）+ `LUT00..03.S5L`（2026-12-14 写卡，`QUIET=1 FLOAT=1 FTARGET=1`） |
| 仓库镜像 / 卡上（2026-12-14 21:08 已写卡） | 卡上 **navv29 `9bac30be…`：259,008 B**——navv28b（静默载荷 RAM 常驻 + tick 无关闸门 + 常驻唤回修订）+ **`when=badseal` 后重读镜像一次**（修冷启动首读丢 trailer：`when=badseal v=1 av=258996 sz=258956 t=1`）；`NOVAHOLD.CFG` = `LUTAPPLY=2 LUTKEEP=1`（189 B，修 LUT 不生效）；`NOVALANG.BIN` 70,832 B（wght 450）/ LUT 未动。12-14 晚：冷启动唤不起抓到真因 `when=badseal v=1`（冷启动首读 trailer 不在 RAM）→ navv29 在 entry 里重读一次；**payload 未运行时 Wi-Fi 仍重启 → O18 与 entry/常驻钩子无关**（待脱载荷对照） |
| 构建/测试（2026-12-14） | 完整构建 **EXIT=0**（navv29）：静态 562/0 + pages 198/0 + navv5 114/0 + A3 71/0 + FDL 55/0 + edit 19/0 + store 37/0 + order 28/0 + quiet 19/0 + **gate 37/0** + fhook 20/0 + novahold 2/2；OSDOFF 缺 ramdump SKIP；镜像 `9bac30be…` |
| 启动方式 | `QUIET=1` 静默加载；长按 `AF/AE` 约 0.6 s 唤出 LUT 浮窗，`Fn2` 退出 |
| 真机状态 | 菜单 / LUT / S5L 切换 / Fn2 退出 ✅；**A 路线浮窗 ✅（不闪、切换/烧录、长按连续）**；**冷启动唤起 ✅（navv29 真机确认，O16 闭环）**；**Wi-Fi 连接卡死/重启 ❌（O18；payload 未运行时仍复现 → 与 entry/常驻钩子无关，剩 loader 1 MiB 读 / 固件 / Wi-Fi 栈，待脱载荷对照）**；B 路线未收口（P1/P2/P3） |

**已验证要点**：菜单与三级导航；LUT 冷启动生效；LUT 强度（10% 一档）实时落盘；S5L 四槽切换；选择持久化；
**A 路线 LUT 浮窗（不闪、切换/烧录、长按连续）**；Fn2 退出不再弹 Q.MENU；菜单内重启白屏已修复；FUSE / SAFE / IDGATE 安全闸门；VG 可调、像素上屏。

**A 路线（CPU raster）LUT 浮窗已真机可用**：8 行 × 34 px、玻璃 alpha（`FGLASS`）、强度 0–100%（10% 一档）、
`↑/↓` 与强度键长按连续、`Fn2` 退出；触发为 `QUIET=1` + 长按 `AF/AE`（`WAKEKEY=0x400`）。

**B 路线（OpenVG）作为可选升级，暂缓**：VG 可调、像素上屏已证；静态分析已把 P3 定位到
`0x847F818C`（真 `eglQuerySurface`，`dpy` 必须 1/2），并确认 present 在 flip 后有两次二次 blit、
AF 框不走 VG（是浮点 2D 引擎）。闪烁（P1）、对焦框（P2）、alpha（P4）未收口。详见
[`docs/analysis/OpenVG路线-总览-2026-12-14.md`](docs/analysis/OpenVG路线-总览-2026-12-14.md)。

**已知问题**：Wi-Fi 连接卡死/自动重启（O18；payload 根本没运行的状态下仍复现 → 与 entry/常驻钩子无关，待脱载荷对照）；`NOVAUI.CFG` 的 store 写入失败（O17）；串键待复核（O2）；
页面测试债已于 2026-12-14 清零（pages 198/0、navv5 114/0），完整构建 EXIT=0。完整清单与判据见
[`docs/OPEN-ISSUES.md`](docs/OPEN-ISSUES.md)。

> 逐次构建、真机日志与时间线在 [`PROGRESS.md`](PROGRESS.md)（开发记录），不在本页展开。

---

## 3. 已验证能力 / 已知限制

### 已验证（本机真机）

- 卡载荷从 SD 卡启动；**7 个 L1 项**（LUT / 界面 / 图像质量 / 视频 / 色彩调节 / 工具 / 关于）、48 行、409 值；
  中文界面；两级分组（L2 组 / 子页、L3 行）与 Luminol 式激活（列表 SET = +1、AF/AE = -1）。
- **实时 3D LUT 冷启动即生效**：dispatcher 路径写 section，回放/固定图被跳过，签名与固件 shadow 一致。
- **LUT 强度 0–100%（10% 一档，2026-12-14）实时重打包并落盘**；选择持久化（`NOVAUI.LUT` 的 `LUTSEL=`），强度写 `LUTPCT=`。
- **S5L 17³ 四槽切换**：GL200 / Kodak 2383 / HASSELBLAD Blue / Polaroid 600，切回已用过的表无读卡。
- 按键：↑ ↓ ← → / MENU-SET / Fn2 / AF-AE / PLAY；`PERSIST` 常驻键钩子唤回。
- **Fn2 退出不再弹相机 Q.MENU**；菜单内重启白屏已修复（新开机守卫）。
- 安全闸门：`FUSE` / `SAFE` / `IDGATE` + `GX9S` 自校验；救回：三键 `PLAYBACK + Q.MENU` + 官方包。

### 已知限制

- **首次插卡冷启动无法唤起**：热启动后才行；显示就绪 gate、重试与 3 s 看门狗均未闭环（O16）。
- **不含相机页 0/9 的真读真写**：那是参考实现的特性，本仓库**未复验**。
- **唤回后不再重装 OSDOFF**：水平仪/直方图会回来，直到下次插卡（在按键任务里装 OSD builder 有死锁风险）。
- **`0x05` vs `0x07`**：纯亮度 LUT 的 A/B 未做；GR-HI 黑白只能作旁证。
- **`apu1` 不是 still/JPEG 判据**：`apu1=0` 时 JPEG 仍可能带 LUT，以 PC 上的文件为准。
- **串键**：已定位到默认 `MUTE_MASK` 与组 B 拨盘位（`0x8` 既是 `K_UP` 又是转盘 2 负方向）的冲突并修，
  **待真机复核**。
- 触摸后 AF 框、AWAY 日常化、`0x8407D030` 刷写、camset、EEPROM 等仍未验证；单台国行 GX9，
  不保证其他区域/批次。
- **B 路线（OpenVG）暂缓**：闪烁（P1，present 内二次 blit）、对焦框（P2，静态表明不走 VG）、
  alpha<255（P4）未收口；`querySurface`（P3）已静态定位（`0x847F818C`，`dpy∈{1,2}`）。
- **浮窗的已知边界**：DISP 长按会先触发相机自己的显示切换（已换回 AF/AE）；浮窗打开期间
  `MUTE_MASK=0xFFFFFFFF` 会连快门半按一起屏蔽（`Fn2` 退出即恢复）；唤回路径不重装 OSDOFF（O4）。
- **novahold 的旧像素 oracle 不再作为 navv4 门禁**：`test_novahold_unicorn.py` 按 pre-Luminol
  720×480 页面断言 title/rows/像素，与当前 864 全宽 Luminol UI 不符；navv4 完整构建改为跑
  `test_navv4_novahold_nonpixel.py`（repair + idxflip，2/2 通过），旧 oracle 只作历史对照。

> 参考实现 `angelevil-code/gx9-nova-menu` 已推进到 navv51 / stage 2（boot guard + RAM fuse、864 三栏、
> OSD 平面整场关闭）；**据其报告，未在本机复验**，只作参考。

---

## 4. 安全与救回（先读）

- **刷机有黑屏风险。** 本仓库记录过一次真实事故（v6）：黑屏、USB 不枚举、按键无效。
- **唯一可靠救回**：拔电池 ≥ 2 分钟 → 卡根放回滚包 → **先插卡** → 按住
  `PLAYBACK + Q.MENU` → 上电 → 进回放模式 → 更新确认。
- **三键在事故态无效**：键扫描任务没有启动，不要指望三键兜底。
- ⛔ 不要 hook `0x8405056C` 函数入口、`0x841BAFC0`，或盲写 image 槽；旧路径已被真机否决，
  详见 [`out/analysis-route-review-2026-12-09.md`](out/analysis-route-review-2026-12-09.md)。
- 卡载荷只改 RAM；异常时拔卡/拔电池。`LUTKEEP=1`、AWAY 钩子需要**拔电池 ≥10 秒**才清除。
- 刷机与救回的完整复盘、流程：[`docs/rescue/`](docs/rescue/README.md)、[`docs/flash/`](docs/flash/README.md)。

---

## 5. 快速开始（只读，不碰相机）

```bash
# 自备官方 1.5 包放到 firmware/GX9__V15.bin
# SHA-256: c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801

# 解包 + 逐组件校验
python tools/fw15_extract.py

# 任意机型解包（姊妹机型对比用；密钥按机型字自动查表，逐项验 SHA-256）
python tools/lumix_unpack.py --list firmware/GX9__V15.bin
python tools/lumix_unpack.py <任意机型UPD.bin> out/unpacked
python -I tools/test_lumix_unpack.py        # 自检（含真实固件端到端解密）

# 地址表复验（离线）
python gx9_analyze.py verify

# 造包链自检（需要 .nova-src/）
python tools/gx9_build.py selftest

# LUT 打包器的 Cb/Cr 回归
python -I tools/test_novaluts_cbcr.py
```

> `usb/` 下的脚本会连接相机并可能写 RAM；不熟悉时只跑上面的离线命令。

### 5.1 构建卡载荷（迭代默认 `FAST=1`）

载荷源码在**本仓库**的 `port/gx9/navv4/`（2026-12-13 从 `gx9-nova-menu` 迁入，
见 [迁移记录](docs/analysis/代码迁入与仓库关系-2026-12-13.md)）。下面用变量 `NOVA_SRC` 指仓库根，**不写死盘符**。
**日常迭代默认用 `FAST=1`**，不要每次跑全量：

```powershell
$env:NOVA_SRC="<本仓库根的绝对路径>"        # 例：X:\work\gx9-nova-lab
$env:FAST=1
$env:PY="py"
$env:NOVA_CJK_FONT="$env:NOVA_SRC/port/gx9/cjk/fonts/NotoSansSC-VF.ttf"
sh "$env:NOVA_SRC/port/gx9/navv4/build_navv4_local.sh"
```

```bash
# Git Bash 等价写法
NOVA_SRC=<本仓库根的绝对路径>
FAST=1 PY=py NOVA_CJK_FONT="$NOVA_SRC/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
  sh "$NOVA_SRC/port/gx9/navv4/build_navv4_local.sh"
```

- `FAST=1` 跳过 `test_navv4_edit.py`、`test_navv4_pages.py`、`test_navv5_pages.py` 和 OSDOFF
  四个单线程 Unicorn 套件，保留静态检查、host 测试与 novahold 非像素回归；
  实测 **约 32 秒**（全量约 3–4 分钟），产物与全量**逐字节一致**。
- 完整构建（`FAST` 未设）现在包含：pages 198、navv5 114、A3 几何 71、FDL 草案 55、
  edit/store/order/quiet/FHOOK，以及 novahold 非像素回归（repair + idxflip）；
  OSDOFF 需要 `out/ramdump/A1-liveview.BIN` 与 `out/loader_gx9.bin`，缺失时明确 SKIP。
- **出卡前**去掉 `FAST=1` 跑一次全量——这是唯一需要全量的情况。
- **必须显式 `PY=py`**：本机没有 `python`，否则镜像 size-word/封尾步骤会失败，
  `out/GX9LDR_NAVV4.BIN` 可能还是上一次的旧文件（hash 看起来“对”，其实没重建）。
- 截图里的一行式（`env:FAST=1; env:PY="py"; ...`）是同一组变量；在 PowerShell 中
  `$env:` 的 `$` 不能省。

---

## 6. 卡载荷怎么用

卡根最少放：

```
GX9LDR.BIN
NOVALANG.BIN
NOVAHOLD.CFG
```

LUT 卡再加 `NOVALUTS.BIN`、`NOVAUI.CFG`（`LUT_IDX`）与 `LUT00..03.S5L`。

- **P/取景插卡**，等 3–10 秒接管显示；`QUIET=1` 下开机不弹菜单，长按 `AF/AE` 约 0.5 s 唤起；
  `←/→` 翻页、`↑/↓` 选行、`MENU/SET` 激活、`Fn2` 退出。
- 当前卡包、CFG 与回滚位置见 §2；实验卡在 `out/card-*`，不要日常使用（AWAY 卡会清相机 OSD 信息）。
- 源码基线：本仓库 `port/gx9/navv4/`（2026-12-13 迁入；`v4-edits.patch` 保证 `navv3 + 补丁 = navv4`）；
  当前工作树含 `0026`–`0028` + A2/FHOOK/FDLPROBE 改动；补丁 `0001..0028`。上游 `origin/main` @ `d7ad69a`，
  与我们零共享，只做特性级互移（见 `docs/PROJECT-MAP.md` §3）。

---

## 7. 关键地址速查

| 项 | 地址 |
|---|---|
| `program` 加载 | `0x83E80000`（9,895,936 B） |
| `postboot1` 加载 | `0x847F0000`（4,456,448 B） |
| 交换漏斗 `SWAP_SITE` | `0x8480A442`（调用者 `0x847F420A`） |
| 卡加载回调点 | `0x8407D030`（原指令 `bl 0x8407C8EE`） |
| blob 落点 | `0x84758000`（608 KiB） |
| 按键掩码字 | `0x062191A8`（`+0x00` 合并键掩码） |
| 按键扫描调用点 | `0x041B5C12`（`bl 0x041B58A6`）；N12 常驻键 relay `0x04758030` |
| `fs_open/read/write/close` | `0x84209A2C` / `0x84209BEA` / `0x84209C28` / `0x84209BC0` |
| 缓存原语 | clean+inv `0x84326778`；clean `0x8432688C` |

> 每条地址的原始字节与判据见 [`GX9-地址表-v0.md`](docs/analysis/GX9-地址表-v0.md)。

---

## 8. 仓库结构

```
README.md                            项目说明与当前状态
PROGRESS.md                          开发记录（逐次构建 / 真机日志，事实版）
docs/                                分类文档
  README.md                          文档分类导航
  INDEX.md                           全仓库 Markdown 地图与维护规则
  rescue/                            救砖 / 救回
  flash/                             刷机
  analysis/                          总纲 / 地址表 / 方案
  status/                            交接 / 当前状态
out/                                 分析、日志、卡包（大部分本地；README 是索引）
tools/                               造包 / 验签 / 审计 / 反汇编
port/                                自制载荷源码
usb/                                 service mode 工具（慎用）
archive/                             历史归档
.nova-src/                           上游 NOVA（本地，不入库）
```

---

## 9. 文档索引

**核心**

- [GX9-总纲.md](docs/analysis/GX9-总纲.md) · [GX9-地址表-v0.md](docs/analysis/GX9-地址表-v0.md) ·
  [GX9-刷机路径与更正.md](docs/flash/GX9-刷机路径与更正.md) ·
  [GX9-变砖诊断与挽回评估.md](archive/v6-black-screen-2026-12-06/GX9-变砖诊断与挽回评估.md) ·
  [GX9-交接文档-当前状态.md](docs/status/GX9-交接文档-当前状态.md)
- [PROGRESS.md](PROGRESS.md)（开发记录） · [docs/README.md](docs/README.md) ·
  [docs/INDEX.md](docs/INDEX.md) · [out/README.md](out/README.md)

**现行总览**

- [Luminol 移植总览](docs/analysis/Luminol移植-总览-2026-12-14.md) ·
  [OpenVG 路线总览](docs/analysis/OpenVG路线-总览-2026-12-14.md) ·
  [LUT 浮窗总览](docs/analysis/LUT浮窗-总览-2026-12-14.md)
- [FHOOK / FDLPROBE 飞行说明](docs/analysis/FHOOK-FDLPROBE-飞行说明-2026-12-14.md) ·
  [OpenVG-GX9 地址表](docs/analysis/OpenVG-GX9地址表-2026-12-13.md)

**关键分析**

- [Luminol 风 UI 切换（0019–0022）](docs/analysis/Luminol-UI-2026-12-13.md)
- [S5L 17³ → GX9 9³：LUT 切换卡顿修复（0027）](docs/analysis/S5L-17x17x17-2026-12-13.md)
- [LUT 静态加固（0018）](docs/analysis/LUT-静态加固-2026-12-13.md)
- [菜单内重启白屏：OSD 钩子残留 + 新开机守卫](out/analysis-white-screen-osd-leftover-2026-12-13.md)
- [菜单恢复 + LUT 页闭环](out/analysis-menu-lut-success-2026-12-09.md)
- [LUT 变蓝根因（Cb/Cr 轴）](out/analysis-lut-cbcr-swap-2026-12-09.md)
- [SMP 跨核 I-cache 修复](out/analysis-smp-fix-2026-12-09.md)
- 菜单补丁集：[patches/gx9-nova-menu/README.md](patches/gx9-nova-menu/README.md)

**外部**

**角色口径见 [`docs/PROJECT-MAP.md`](docs/PROJECT-MAP.md)**：

- **上游父项目** [frxncyyy/nova](https://github.com/frxncyyy/nova)（GX80 NOVA：UI 层 + 3D LUT，MIT + Commons Clause）
- **参考项目（只读）** [angelevil-code/gx9-nova-menu](https://github.com/angelevil-code/gx9-nova-menu)（GX9 载荷源码/构建/装机报告；**2026-12-13 起本仓库为开发基线**，此项目仅作上游对照；
  合并前的历史差异仍记在 `patches/gx9-nova-menu/`）
- **同类型项目** [hoangphi01/novax9](https://github.com/hoangphi01/novax9)（GX9 独立预发布：EEPROM policy + 固件 + 326 表 LUT 包；[只读调研](out/analysis-novax9-2026-12-10.md)，**未安装，仅参考**）
- 旁证 [Muyky/gx9-film-test](https://github.com/Muyky/gx9-film-test)（GX9 纯 RAM 实现对照）
- [iampaulc/open-camera-firmware](https://github.com/iampaulc/open-camera-firmware)（多品牌固件工具 + `keys.json`；
  姊妹机型对比的器材与密钥来源，见 [姊妹机型横向对比](out/analysis-sibling-models-2026-12-12.md)）
- `iampaulc/lumix-{g80,gx80,gx8,gx9}-firmware-tools`（各机型官方固件夹具 + 分区表；`flg=3` 项需自行用
  `py tools/lumix_unpack.py` 解密并验 SHA-256）
- [williamwu1234/S5-reverse-engineering-core](https://github.com/williamwu1234/S5-reverse-engineering-core)
  （DC-S5 研究：`videoformat` 容器门、`allmenu` 不可写、持久化判据；结论与本项目高度同构）

---

## 10. 上游与许可证

- **NOVA**：<https://github.com/frxncyyy/nova>
  许可证：**MIT + Commons Clause License Condition v1.0**（禁止销售）。
  `.nova-src/` 是本地上游克隆，**不纳入本仓库**。
- 本仓库原创代码与文档：**MIT**（见 [LICENSE](LICENSE)）。
- 派生自 NOVA 的文件（如 `port/gx9_lut.h`）保留上游许可与出处（见 [NOTICE](NOTICE)）。
- 本仓库**不包含**官方固件、厂商密钥、签名包、EEPROM 数据。

---

## 11. 免责声明

本项目仅用于**固件研究、互操作性与个人备份**。刷机可能损坏设备、失去保修，甚至导致相机
无法恢复。作者不对任何直接或间接损失负责。

在动手之前，请确认你能接受最坏结果，并准备好回滚路径。如果你只是想给 GX9 增加功能，
请优先使用官方固件与官方更新流程。
