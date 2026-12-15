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

四个项目（本体 / 参考实现 / 同类型 / 上游父项目）的关系与引用规则见
[`docs/project-map.md`](docs/project-map.md)。**本仓库是文档/工具/知识库基线**（历史 navv
载荷源码、构建脚本、门禁、真机实验与文档都在这里）；2026-12-15 起现行基座是
`xwx-maker/nova` 的 `nova-gx9` 分支，代码工作在 worktree `../gx9-nova-gx9`（见 §2）。

## 2. 当前状态（2026-12-15 深夜）

| 项 | 值 |
|---|---|
| 基座 | **`xwx-maker/nova` 的 `nova-gx9` 分支 v12.0**（NOVA GX9 v12.0，真机已用，功能测试无 bug） |
| flash | nova-gx9 持久化引导固件 `GX9__V15.bin`（`0x0160`/Ver 1.6，`e74d9bc9…`）；loader `0x047e0000` → `0x04758000` |
| 卡 | `GX9LDR.BIN` `8448c9ae…`（112,176 B，LUT 浮窗 v2：Fn2/DEL/Q.MENU 退出 + SET 收起）+ `NOVAUI.BIN` `209808f1…` + `NOVALUTS.BIN` `bd14acf9…` + `LUTS/` |
| 代码工作区 | worktree `../gx9-nova-gx9`（分支 `feat/lut-float`，基于 `nova/nova-gx9` @ `f99a3c0`；提交 `a01ebb8` + `5570fce`）；本仓库保留为文档/工具/知识库 |
| Git 远端 | `origin` = `FuchaZ/gx9-nova-lab`（**保留原地址**，文档与代码特性分支都推这里）；`nova` = `xwx-maker/nova`（**只读上游**，`pushurl` 已禁用）；分支/远端约定见 [`docs/operations/git-remotes.md`](docs/operations/git-remotes.md) |
| LUT 浮窗 | ✅ **v2 真机验证通过**（2026-12-15，用户：完全符合预期）：长按 AF/AE 唤起、8 行×34 px 卡片、选择即生效、±10% 强度、Fn2/DEL/Q.MENU 退出、SET 应用并收起；详见 [`docs/analysis/lut-float-nova-gx9.md`](docs/analysis/lut-float-nova-gx9.md) §7.6 |
| 后续路线 | **在 nova-gx9 基础上结合 luminol**（LUT 浮窗已完成） |

- 迁移记录：[`docs/operations/nova-gx9-migration.md`](docs/operations/nova-gx9-migration.md)、
  [`out/hwlogs/20261215-nova-gx9-migration/`](out/hwlogs/20261215-nova-gx9-migration/)。
- 旧 navv 路线（自研 payload `navv29`–`navv35`、O18/O19）已归档（见 `docs/status.md` 历史段）。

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

### 构建卡载荷

```bash
FAST=1 PY=py NOVA_CJK_FONT="$PWD/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
  sh port/gx9/navv4/build_navv4_local.sh
```

- `FAST=1` 约 32 秒，产物与全量逐字节一致；**出卡前去掉 `FAST=1` 跑全量**。
- 必须显式 `PY=py`；否则镜像可能没有重建，hash 看起来“对”其实是旧文件。
- 完整说明（环境、套件、常见坑）：[`docs/operations/build.md`](docs/operations/build.md)。

### 用卡

卡根最少放 `GX9LDR.BIN` + `NOVALANG.BIN` + `NOVAHOLD.CFG`。插卡后等 3–10 秒；
`QUIET=1` 下不弹菜单，长按 `AF/AE` 约 0.6 s 唤出浮窗，`Fn2` 退出。
配置键、回滚与注意事项见 [`docs/operations/card.md`](docs/operations/card.md)。

## 4. 已验证能力 / 已知限制

**已验证（本机真机）**：卡载荷启动；7 L1 / 48 行 / 409 值中文菜单与三级焦点；LUT 冷启动生效；
强度 11 档；S5L 四槽；A 路线浮窗；Fn2 退出不弹 Q.MENU；菜单内重启白屏修复；
FUSE/SAFE/IDGATE 安全闸门；冷启动长按唤起。

**已知限制**：Wi-Fi 连接复位（O18，根因已定位到 payload 运行区，见 `docs/analysis/o18-payload-region.md`）；`NOVAUI.CFG` store 失败（O17）；串键待复核（O2）；
B 路线 P1/P2/P4 与 FHOOK/KEYFILTER 槽位冲突（B7）；不含相机页 0/9 真读真写；
唤回后不重装 OSDOFF；单台国行 GX9，不保证其他区域/批次。
完整清单与判据见 [`docs/open-issues.md`](docs/open-issues.md)。

## 5. 安全与救回

- **刷机有黑屏风险。** 本仓库记录过一次真实事故（v6）：黑屏、USB 不枚举、按键无效。
- **唯一可靠救回**：拔电池 ≥ 2 分钟 → 卡根放回滚包 → **先插卡** → 按住
  `PLAYBACK + Q.MENU` → 上电 → 进回放模式 → 更新确认。
- **三键在事故态无效**：键扫描任务没有启动，不要指望三键兜底。
- 卡载荷只改 RAM；异常时拔卡/拔电池。`LUTKEEP=1`、AWAY 钩子需拔电池 ≥10 s 才清除。
- 决策树、两条只读核对清单与硬规则：[`docs/operations/rescue.md`](docs/operations/rescue.md)。
- 刷机路径与版本机制：[`docs/operations/flash.md`](docs/operations/flash.md)。
- 事故完整复盘：[`docs/operations/postmortem-2026-12-11.md`](docs/operations/postmortem-2026-12-11.md)。

## 6. 仓库结构

```
README.md                项目门面（本文件）
CHANGELOG.md             里程碑级变更
docs/                    全部文档；入口 docs/README.md
  README.md              文档索引与维护规范
  project-map.md         四个项目的关系与引用规则
  architecture.md        固件 / 加载链 / 载荷三层架构
  status.md              当前状态（唯一事实源）
  open-issues.md         未解问题（唯一清单）
  roadmap.md             路线与下一步
  analysis/              现行总览 + 地址/接口 + 实现证据
  operations/            构建、用卡、刷机、救回、复盘
tools/                   造包 / 验签 / 审计 / 反汇编
port/gx9/                载荷源码（navv4/ 为现行基线）
usb/                     service mode 工具（慎用）
patches/                 历史补丁集（重放用）
out/                     卡包、真机日志、实验产物（索引见 out/README.md）
archive/                 历史文档、逐日开发记录、已闭环事故
firmware/                官方固件包（本地，不入库）
repo/ .nova-src/         上游 NOVA 快照/克隆（本地只读，不入库）
```

## 7. 文档入口

**只从 [`docs/README.md`](docs/README.md) 进入。** 阅读顺序：

1. [`docs/project-map.md`](docs/project-map.md) —— 谁是谁、引用规则
2. [`docs/architecture.md`](docs/architecture.md) —— 三层架构与目录职责
3. [`docs/status.md`](docs/status.md) —— 现在是什么状态
4. [`docs/open-issues.md`](docs/open-issues.md) · [`docs/roadmap.md`](docs/roadmap.md) —— 卡在哪、下一步
5. 三条现行路线总览：[`Luminol`](docs/analysis/luminol.md) ·
   [`OpenVG`](docs/analysis/openvg.md) · [`LUT 浮窗`](docs/analysis/lut-float.md)
6. [`docs/operations/`](docs/operations/build.md) —— 构建、用卡、刷机、救回

## 8. 许可证与免责

- **NOVA**（上游父项目）：MIT + Commons Clause License Condition v1.0（禁止销售）。
  `.nova-src/` 是本地上游克隆，**不纳入本仓库**。
- 本仓库原创代码与文档：**MIT**（见 [`LICENSE`](LICENSE)）。
- 派生自 NOVA 的文件保留上游许可与出处（见 [`NOTICE`](NOTICE)）。
- 本仓库**不包含**官方固件、厂商密钥、签名包、EEPROM 数据。

本项目仅用于**固件研究、互操作性与个人备份**。刷机可能损坏设备、失去保修，甚至导致相机
无法恢复。作者不对任何直接或间接损失负责。在动手之前，请确认你能接受最坏结果，并准备好
回滚路径。如果只是想给 GX9 增加功能，请优先使用官方固件与官方更新流程。
