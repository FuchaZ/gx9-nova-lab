# 项目地图：本体 / 兄弟 / 同类型 / 上游父项目

> 状态：**现行**（2026-12-13 凌晨）。这份文件是"谁是谁、谁能改、哪条结论能进验收"的**唯一口径**；
> 其它文档如果与它冲突，以它为准，并把冲突处标注日期后修正。

---

## 0. 一句话

我们（**本仓库**）负责**全部交付物**：刷机 / 救回 / 卡包组装 / 工具 / 文档 / 真机实验。
载荷源码在**参考实现**（兄弟项目）的一个克隆里开发 —— 它和我们**同一起点 `18e93af`**，
结构同源，所以那部分代码可以直接比对/移植；我们相对它的差异用 `patches/gx9-nova-menu/00NN`
记录（用于重建、重放到更新的参考版本，**不是交付给对方**）。**同类型项目**只作参考，
**上游父项目**提供 UI 层与许可。

---

## 1. 四个项目

| 角色 | 仓库 | 是什么 | 我们与它的关系 | 写权限 |
|---|---|---|---|---|
| **本体** | <https://github.com/FuchaZ/gx9-nova-lab>（本仓库） | 固件逆向、刷机/救回链、地址表、造包/验签工具、卡包组装、全部真机实验与文档 | 我们自己的唯一写通道；**所有我们的结论在这里落账** | ✅ |
| **兄弟（参考实现）** | <https://github.com/angelevil-code/gx9-nova-menu> | NOVA 载荷源码 + 构建门禁 + 装机报告（`port/gx9/`） | **参考**：与我们同一起点 `18e93af`，同源部分可直接移植/对照；我们的差异记在 `patches/gx9-nova-menu/`（当前到 `0016`）。**无写权限**，也**不需要**往里交付 | ❌ |
| **同类型** | <https://github.com/hoangphi01/novax9> | GX9 独立预发布：EEPROM policy + 固件 + 326 表 LUT 包 | **只作参考/对照**，从未安装；调研见 [`../out/analysis-novax9-2026-12-10.md`](../out/analysis-novax9-2026-12-10.md) | ❌ 不适用 |
| **上游父项目** | <https://github.com/frxncyyy/nova> | GX80 的 NOVA 界面层与 3D LUT 实现（MIT + Commons Clause，**禁止销售**） | `repo/developer/src/` 是它的本地快照、`.nova-src/` 是本地克隆（**都不入库**）；`port/gx9/` 派生并保留许可（见 [`../NOTICE`](../NOTICE)） | ❌ |

旁证（归入"参考"，不是第四个角色）：

- <https://github.com/Muyky/gx9-film-test> —— 第三方 GX9 纯 RAM 实现；只用作 JPEG/颜色层面的旁证。
- `iampaulc/*-firmware-tools`、`williamwu1234/S5-reverse-engineering-core` 等：只在
  [`../out/analysis-sibling-models-2026-12-12.md`](../out/analysis-sibling-models-2026-12-12.md) 里做横向对照。

---

### 1.1 为什么载荷源码没有搬进本仓库

不是"懒得搬"，是**搬不动**：`port/gx9/navv4/` 的构建输入是参考树里的其他目录 ——

- `navv3/`（本目录的 diff 基线：`v4-edits.patch` 就是"navv3 + 补丁 = navv4"，逐字节验证）；
- `navv2/ novahold/ novanav/ hookdraw/`（只读输入，回归套件跑在它们上面）；
- `repo/developer/src/`（上游 NOVA 快照，**开源许可但不在任何仓库里**，本地克隆）；
- `out/protected-before.txt`（642 文件的保护清单，构建前后各校验一次）。

也就是说，"我们的载荷"在物理上是一个**参考树的派生**，而不是一个独立源码树。
硬搬要连上面四类输入一起搬，会把一个 5 MB 的仓库变成 40 MB 的源码副本，
还要重新做一遍许可标注 —— 收益只是"目录在自家"，不划算。

因此采用**参考克隆 + 补丁**的结构：源码在克隆里演进，差异在 `patches/` 版本化，
任何一台机器上的重建步骤见 [`../README.md`](../README.md) §5.1（`NOVA_SRC` 指克隆位置）。

---

## 2. 为什么文档里的说法会"打架"（读文档前先看日期）

| 时期 | 我们（本体） | 兄弟 | 结果 |
|---|---|---|---|
| 2026-12-08 前 | **刷机线**：换公钥、自建签名包、启动早期 hook（`0x03F79020`） | **卡载荷线**：热插卡 + 显示接管 | 两条独立路线，靠 `collab-*.md` / `回信*.md` 交换证据 |
| 2026-12-08 → 12-10 | 打通刷机、救回（`PLAYBACK + Q.MENU`）、地址表、造包链 | 打通卡载荷、菜单、LUT | 交叉验证：地址/字节级结论一致 |
| 2026-12-10 起 | **合流**：我们保留刷机/救回/硬件实验，**从兄弟的 `navv4` 源码出卡** | 上游 `main` 继续自己的 `navv2x`（navv33 → navv41） | 本仓库同时含"刷机线"和"卡载荷线"两套结论 |

因此：

- `docs/flash/`、`docs/rescue/`、根目录 `回信*.md`、`collab-*.md` 属于**刷机线**的历史与现行结论；
- `port/`、`out/analysis-*`（12-10 之后）、`patches/gx9-nova-menu/` 属于**卡载荷线**；
- 两边共享的只有：固件身份、地址表、救回手段。

---

## 3. 引用规则（硬性）

1. **外部项目的结论只能写"参考 / 旁证 / 据称"，不得进"已验证"表。** 例如 novax9 的
   EEPROM policy、第三方 LUT 的颜色表现，未经本机复验就只能标注来源。
2. **参考实现只做特性级移植/对照**：自 fork 点 `18e93af` 起双方零共享，读它的报告/代码 →
   移植到我们的结构 → 用我们的门禁证明。它只是参考，我们不欠它结构一致，也不往里交付。
3. 引用上游 NOVA 必须给 `repo/developer/src/<file>:<line>`，派生文件保留 `NOTICE` 与
   许可（禁止销售）。
4. **官方固件、密钥、EEPROM/RAM dump 一律不入库**（`.gitignore` 已排除 `fw/`、`secrets/`、
   `out/`、`repo/`、`.nova-src/`）。
5. 地址类结论的最低门槛：字节级原始数据 + 可信度分级（见 [`analysis/GX9-地址表-v0.md`](analysis/GX9-地址表-v0.md)）。

---

## 4. 当前值快照（2026-12-13 12:45）

| 项 | 值 |
|---|---|
| 本线源码 | `<兄弟工作树>`（**参考克隆**，`angelevil-code/gx9-nova-menu`），工作分支 `f2b-lut-apply-hook` @ **`ab2931e`**（59 个提交尚未 push） |
| 交付补丁 | `patches/gx9-nova-menu/0001..0022`（`0015` = 12-12 修复集，`0016` = rbad/cfgover，`0017` = 新开机守卫，`0018` = LUT 静态加固，`0019` = Luminol 风 UI，`0020` = 864 全宽 + 三级焦点，`0021` = LUT 页第一 + 导轨逻辑，`0022` = 色彩调节组） |
| 当前卡载荷 | **`1edb5d58…`（240,376 B，色彩调节组，`0022`）+ `NOVALANG d303dbf6…`（63,860 B）+ GR-HI `b80f55fa…`**（2026-12-13 12:45 写卡，12:50 安全弹出；待真机验证）；CFG `LUTSEL=1`；回滚 `_pre_colourgroup_20261213/` = `03b9d428…` + `NOVALANG ff9575e7…`，`_pre_wideui_20261213/` = `617b78c9…`（720 第一版 UI），`_pre_luminol_ui_20261213/` = `fd2d2b8f…`（LUT 版），`_pre_lutcube_20261213/` = `f741f9e0…` |
| 上一版（回滚） | `119daf95…`（236,912 B），备份在 `<卡>/_pre_staleguard_20261213/` |
| 兄弟上游 | `origin/main` @ **`521a8b5`（navv41）**；我们 fork 后 **本线 59 / 上游 58** 个提交，零共享 |
| 固件 | `GX9_minimal_v154_signed`（`0x0154`）：`0x8407D030` 卡钩子 + `0x03E9F000` 152 B stub |
| 分支 | **本体只有 `main`**（`origin/main` 同步）。兄弟工作树的工作分支是 `f2b-lut-apply-hook`；它的 `main` 是**上游、只读**，我们永远不在上面开发 |
| 归档 tag（兄弟工作树，本地） | `archive/away-linger-2026-12-09`、`archive/lut3d-static-2026-12-10`、`archive/main-stale-2026-12-09`（旧分支已删，提交可从这里取回） |

---

## 5. 找东西的入口

| 想知道 | 去哪 |
|---|---|
| 当前做到哪、卡上是什么 | [`../README.md`](../README.md) §2、[`../PROGRESS.md`](../PROGRESS.md) 最后一节 |
| **现在还卡在哪** | [`OPEN-ISSUES.md`](OPEN-ISSUES.md)（唯一清单：未解 + 判据 + 已关闭留档） |
| 地址与原始字节 | [`analysis/GX9-地址表-v0.md`](analysis/GX9-地址表-v0.md) |
| 刷机 / 回滚 / 救砖 | [`flash/`](flash/README.md)、[`rescue/`](rescue/README.md) |
| 我们的载荷改动交付了什么 | [`../patches/gx9-nova-menu/README.md`](../patches/gx9-nova-menu/README.md) |
| 全仓库 Markdown 地图 | [`INDEX.md`](INDEX.md) |

---

## 6. 路径约定（仓库里不写死盘符/个人目录）

本仓库**不出现任何本机盘符或个人目录**。面向使用者的路径统一用下面这组占位符：

| 占位符 | 含义 | 落到你的机器 |
|---|---|---|
| `<repo>` | 本仓库根 | clone 到哪就是哪 |
| `<兄弟工作树>` | `angelevil-code/gx9-nova-menu` 的本地克隆 | 建议与 `<repo>` 同级；构建脚本用环境变量 `NOVA_SRC` 指它 |
| `<卡>` | 相机的 SD 卡 | Windows 常见 `F:`，Linux `/media/$USER/<label>` |
| `<项目区>` | 放多个工作树的父目录（`_recon/`、`_card_backup_*` 在本仓库之外） | 任意 |
| `<用户目录>` / `<Python>` | 本机用户目录 / Python 安装目录 | 只在描述历史环境时出现 |
| `a:\NAME.EXT` | **固件自己的卡内路径**（协议的一部分，不是本机路径） | 原样保留，不要替换 |

规则：

1. 命令示例用变量（`$NOVA_SRC` 等），不写字面盘符；
2. 脚本里需要外部目录时，从 `__file__` 推导或读环境变量，不写死绝对路径；
3. 历史报告/日志里的绝对路径已换成上面的占位符，**语义不变**（当时就是那台机器、那张卡）；
4. `a:\` 开头的串是固件侧卡路径，**不是**本机盘符，不要动。

相关环境变量：

- `NOVA_SRC` —— 兄弟工作树的位置（`build_navv4_local.sh` 的输入）；
- `GX80_LIBUSB` —— 指定 `libusb-1.0.dll`（`usb/` 下 service mode 工具用；不设时按
  `%LOCALAPPDATA%` 与系统搜索路径找）。
