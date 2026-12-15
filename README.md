# gx9-nova-lab

> Panasonic Lumix DC-GX9（国行，固件 1.5）固件研究 · 刷机/救回链 · NOVA 卡载荷移植。
>
> 仅用于自有设备的固件研究、互操作性与个人备份。不提供官方固件、签名密钥或一键刷机工具。
> 与 Panasonic 无关联；刷机有风险，动手前先读[安全与救回](#5-安全与救回)。

## 1. 项目定位

本仓库把 GX9 固件逆向、刷机/救回、卡载荷开发三条线放在一起，重点是**可复验的地址、
可回滚的刷写、可重复的真机证据**。

| 本仓库提供 | 本仓库不提供 |
|---|---|
| GX9 1.5 地址表（字节级证据 + 可信度分级） | 官方固件镜像 / 下载站 |
| 造包、验签、审计、反汇编工具（纯离线） | 签名私钥 / 厂商密钥 |
| 刷机路径、变砖诊断、救回步骤（真机记录） | 一键刷机工具 |
| 卡载荷源码与真机日志（菜单 / LUT / 输入隔离） | 对其他机型或固件版本的兼容性承诺 |
| 与独立路线的交叉验证记录 | 商业用途授权 |

相关项目（本体 / 现行基座 / 引导层 / 上游父项目 / 参考套件 / 早期参考实现）的关系、底包分层与引用规则见
[`docs/project-map.md`](docs/project-map.md)。**本仓库是文档/工具/知识库基线**（历史 navv
载荷源码、构建脚本、门禁、真机实验与文档都在这里）；2026-12-15 起现行基座是
`xwx-maker/nova` 的 `nova-gx9` 分支（应用层）+ `hoangphi01/novax9` 的持久化引导固件/loader（引导层），
代码工作在 worktree `../gx9-nova-gx9`（见 §2）。

## 2. 当前状态（2026-12-15 深夜）

| 项 | 值 |
|---|---|
| 基座 | **`xwx-maker/nova` 的 `nova-gx9` 分支 v12.0**（NOVA GX9 v12.0，真机已用，功能测试无 bug） |
| flash | nova-gx9 持久化引导固件 `GX9__V15.bin`（`0x0160`/Ver 1.6，`e74d9bc9…`；与 `hoangphi01/novax9` v0.1.0 同名资产**逐字节同 hash**）；loader `0x047e0000` → `0x04758000`（12 B GXLD 头） |
| 卡 | `GX9LDR.BIN` `8448c9ae…`（112,176 B，LUT 浮窗 v2：Fn2/DEL/Q.MENU 退出 + SET 收起）+ `NOVAUI.BIN` `209808f1…` + `NOVALUTS.BIN` `bd14acf9…` + `LUTS/` |
| 代码工作区 | worktree `../gx9-nova-gx9`（分支 `feat/lut-float`，基于 `nova/nova-gx9` @ `f99a3c0`；提交 `a01ebb8` + `5570fce`）；本仓库保留为文档/工具/知识库 |
| Git 远端 | `origin` = `FuchaZ/gx9-nova-lab`（**保留原地址**，文档与代码特性分支都推这里）；`nova` = `xwx-maker/nova`（**只读上游**，`pushurl` 已禁用）；分支/远端约定见 [`docs/operations/git-remotes.md`](docs/operations/git-remotes.md) |
| LUT 浮窗 | ✅ **v2 真机验证通过**（2026-12-15，用户：完全符合预期）：长按 AF/AE 唤起、8 行×34 px 卡片、选择即生效、±10% 强度、Fn2/DEL/Q.MENU 退出、SET 应用并收起；详见 [`docs/analysis/lut-float-nova-gx9.md`](docs/analysis/lut-float-nova-gx9.md) §7.6 |
| 后续路线 | **在 nova-gx9 基础上结合 luminol**（LUT 浮窗已完成） |

- 迁移记录：[`docs/operations/nova-gx9-migration.md`](docs/operations/nova-gx9-migration.md)、
  [`out/hwlogs/20261215-nova-gx9-migration/`](out/hwlogs/20261215-nova-gx9-migration/)。
- 旧 navv 路线（自研 payload `navv29`–`navv35`、O18/O19）已归档（见 `docs/status.md` 历史段）。
- 底包分层：**引导层**（flash 固件 + loader + `gx9_setpolicy.py` + `NOVALUTS.BIN`）来自 `hoangphi01/novax9`；
  **应用层**（`gx9-studio` 源码 / `NOVAUI.BIN` 资产）来自 `xwx-maker/nova` 的 `nova-gx9` v12.0；
  **我们的增量**是 LUT 浮窗 v2（`feat/lut-float`）。逐项 hash 对照见
  [`docs/analysis/nova-gx9.md`](docs/analysis/nova-gx9.md) §3.1。

完整状态见 [`docs/status.md`](docs/status.md)；后续路线见 [`docs/roadmap.md`](docs/roadmap.md)；
未解问题见 [`docs/open-issues.md`](docs/open-issues.md)。

## 3. 快速开始（只读，不碰相机）

```bash
# 自备官方 1.5 包放到 firmware/GX9__V15.bin
# SHA-256: c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801

python tools/fw15_extract.py                 # 解包 + 逐组件校验
python tools/lumix_unpack.py --list firmware/GX9__V15.bin
python gx9_analyze.py verify                 # 地址表复验（离线）
python tools/gx9_build.py selftest           # 造包链自检
python -I tools/test_novaluts_cbcr.py        # LUT Cb/Cr 回归
```

`usb/` 下的脚本会连接相机并可能写 RAM；不熟悉时只跑上面的离线命令。

### 构建卡载荷（现行：nova-gx9 基座）

代码在 worktree `../gx9-nova-gx9`（分支 `feat/lut-float`）：

```bash
cd ../gx9-nova-gx9/gx9-studio
./build.sh                     # arm-none-eabi-gcc → out/GX9LDR.BIN
# 构建末尾自动运行 tools/verify_gxld.py（GXLD 头 / 内存上限 / 零 FPU）
```

- 约束：image ≤ 224 KiB（`0x38000`）、`__bss_end ≤ 0x047df000`（当前 v2 余 664 B，很紧）。
- 接入点与实现：[`docs/analysis/lut-float-nova-gx9.md`](docs/analysis/lut-float-nova-gx9.md)；
  底包与迁移：[`docs/analysis/nova-gx9.md`](docs/analysis/nova-gx9.md)、
  [`docs/operations/nova-gx9-migration.md`](docs/operations/nova-gx9-migration.md)。

旧 navv 路线（已归档）的构建说明保留在 [`docs/operations/build.md`](docs/operations/build.md)（§4 历史）。

### 用卡（现行：nova-gx9 v12.0）

卡根放 `GX9LDR.BIN` + `NOVAUI.BIN` + `NOVALUTS.BIN` + `LUTS/`（`GX9CFG.BIN` 运行期生成）。
插卡后**拔电池约 30 秒**冷启动；取景画面约 1 秒后**长按 `MENU/SET` ≥ 0.5 秒**进入 NOVA GX9 菜单；
**长按 `AF/AE` 约 0.6 秒**唤出 LUT 浮窗（`Fn2/DEL/Q.MENU` 退出，`SET` 应用并收起）。
完整步骤与回滚见 [`docs/operations/nova-gx9-migration.md`](docs/operations/nova-gx9-migration.md) §2–§3；
旧 navv 路线的配置键说明（`NOVAHOLD.CFG` 等，已归档）保留在 [`docs/operations/card.md`](docs/operations/card.md)。

## 4. 已验证能力 / 已知限制

**已验证（本机真机，现行 nova-gx9 基座）**：

- **NOVA GX9 v12.0**：菜单出现，用户测试多款功能无 bug。
- **LUT 浮窗 v2**：长按 AF/AE 唤起；8 行 × 34 px（320×368 @ (52,56)）玻璃卡片（alpha 148）；
  当前类别 + OFF；选择即生效；强度 ±10%；AF/AE 开关；长按连续 450/250 ms；
  `Fn2 / DEL / Q.MENU` 退出（含命令键 group D + 吞键到松开）；`SET` 应用并自动收起；
  半按快门退出；兼容 custom HUD 开/关、无残留、不弹相机 Q.MENU；`GX9CFG.BIN` 持久化生效。
- 证据：[`docs/analysis/lut-float-nova-gx9.md`](docs/analysis/lut-float-nova-gx9.md) §7.6、
  `out/hwlogs/20261215-lut-float-test1/README.md`、`out/hwlogs/20261215-nova-gx9-migration/README.md`。

**已知限制（现行）**：`__bss_end` 距 `0x047df000` 仅余 664 B（后续加功能需评估）；
LUT 浮窗在 EVF/HDMI 非 1:1 不显示；单台国行 GX9，不保证其他区域/批次；
现行路线未解问题见 [`docs/open-issues.md`](docs/open-issues.md) 的“现行路线（nova-gx9）”。

**历史（旧 navv 路线，已归档，2026-12-15）**：卡载荷启动；7 L1 / 48 行 / 409 值中文菜单与三级焦点；
LUT 冷启动生效；强度 11 档；S5L 四槽；A 路线浮窗；Fn2 退出不弹 Q.MENU；菜单内重启白屏修复；
FUSE/SAFE/IDGATE 安全闸门；冷启动长按唤起。旧限制（O18 / O19 / O17 / O2 / B1 / B2 / B4 / B7 / O7 / O4 等）
见 [`docs/status.md`](docs/status.md) 历史段与 [`docs/open-issues.md`](docs/open-issues.md)。

## 5. 安全与救回

- **刷机有黑屏风险。** 本仓库记录过一次真实事故（v6）：黑屏、USB 不枚举、按键无效。
- **唯一可靠救回**：拔电池 ≥ 2 分钟 → 卡根放回滚包 → **先插卡** → 按住
  `PLAYBACK + Q.MENU` → 上电 → 进回放模式 → 更新确认。
- **三键在事故态无效**：键扫描任务没有启动，不要指望三键兜底。
- 卡载荷只改 RAM；异常时拔卡/拔电池。现行 nova-gx9 基座：拔卡或开机按住 `DISP` 1 秒 = 100% 原厂 GX9；
  彻底回滚 = 原厂母版 `GX9F.TXT` 写回 + 刷回官方 v1.5（见 `docs/operations/nova-gx9-migration.md` §3）。
- 旧 navv 路线的 `LUTKEEP=1` / AWAY 钩子需拔电池 ≥10 s 才清除（已归档）。
- 决策树、两条只读核对清单与硬规则：[`docs/operations/rescue.md`](docs/operations/rescue.md)。
- 刷机路径与版本机制：[`docs/operations/flash.md`](docs/operations/flash.md)。
- 事故完整复盘：[`docs/operations/postmortem-2026-12-11.md`](docs/operations/postmortem-2026-12-11.md)。

## 6. 仓库结构

```
README.md                项目门面（本文件）
CHANGELOG.md             里程碑级变更
docs/                    全部文档；入口 docs/README.md
  README.md              文档索引与维护规范
  project-map.md         相关项目地图、底包分层与引用规则
  architecture.md        现行 nova-gx9 三层架构（旧 navv 见历史附录）
  status.md              当前状态（唯一事实源）
  open-issues.md         未解问题（唯一清单）
  roadmap.md             路线与下一步
  analysis/              现行总览 + 地址/接口 + 实现证据
  operations/            构建、用卡、刷机、救回、复盘
tools/                   造包 / 验签 / 审计 / 反汇编
port/gx9/                旧 navv 路线载荷源码（已归档，历史参考）
usb/                     service mode 工具（慎用）
patches/                 历史补丁集（重放用）
out/                     卡包、真机日志、实验产物（索引见 out/README.md）
archive/                 历史文档、逐日开发记录、已闭环事故
firmware/                官方固件包（本地，不入库）
repo/ .nova-src/         上游 NOVA 残留快照 / frxncyyy/nova 克隆（本地只读，不入库）
../gx9-nova-gx9/         现行代码 worktree（分支 feat/lut-float；gx9-studio/，共享 .git）
```

## 7. 文档入口

**只从 [`docs/README.md`](docs/README.md) 进入。** 阅读顺序：

1. [`docs/project-map.md`](docs/project-map.md) —— 谁是谁、引用规则
2. [`docs/architecture.md`](docs/architecture.md) —— 三层架构与目录职责
3. [`docs/status.md`](docs/status.md) —— 现在是什么状态
4. [`docs/open-issues.md`](docs/open-issues.md) · [`docs/roadmap.md`](docs/roadmap.md) —— 卡在哪、下一步
5. 现行基座与浮窗：[`nova-gx9`](docs/analysis/nova-gx9.md) ·
   [`LUT 浮窗（nova-gx9）`](docs/analysis/lut-float-nova-gx9.md)；
   下一路线参考 [`Luminol`](docs/analysis/luminol.md)
6. [`docs/operations/`](docs/operations/build.md) —— 构建、用卡、刷机、救回

> 旧 navv 路线总览（`luminol.md` 中的旧 A/B 路线、OpenVG 等）见 [`docs/status.md`](docs/status.md)
> 历史段与 [`archive/`](archive/README.md)。

## 8. 许可证与免责

- **NOVA / frxncyyy/nova**（上游父项目）：MIT + Commons Clause License Condition v1.0（禁止销售）。
  `.nova-src/` 是本地上游克隆，**不纳入本仓库**。
- **xwx-maker/nova**（现行基座，`frxncyyy/nova` 的 fork，`nova-gx9` 分支 v12.0）：MIT + Commons Clause；
  外部 worktree `../gx9-nova-gx9` 的修改沿用同一许可并保留出处。
- **hoangphi01/novax9**（引导层）：2026-12-14 起 **GPLv3**；其 `GX9__V15.bin`、`gx9_setpolicy.py`、
  `NOVALUTS.BIN` 只在本地 `out/` 使用/留存，**不随本仓库分发**。
- **LumiMod/Luminol**（参考套件）：MIT（S5L1 容器布局参考）；**angelevil-code/gx9-nova-menu**
  （旧参考实现）：MIT + Commons Clause（`port/gx9/` 旧参考来源）。
- 本仓库原创代码与文档：**MIT**（见 [`LICENSE`](LICENSE)）。
- 派生自 NOVA 的文件保留上游许可与出处（见 [`NOTICE`](NOTICE)）。
- 本仓库**不包含**官方固件、厂商密钥、签名包、EEPROM 数据。

本项目仅用于**固件研究、互操作性与个人备份**。刷机可能损坏设备、失去保修，甚至导致相机
无法恢复。作者不对任何直接或间接损失负责。在动手之前，请确认你能接受最坏结果，并准备好
回滚路径。如果只是想给 GX9 增加功能，请优先使用官方固件与官方更新流程。
