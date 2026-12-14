# 项目地图：本体 / 参考实现 / 同类型 / 上游父项目

> 状态：**现行**（2026-12-14）。本文是“谁是谁、谁有写权限、哪条结论能进验收”的唯一口径。
> 当前值（固件、卡上镜像、hash）**不在这里维护**，见 [`status.md`](status.md)。

## 0. 一句话

本仓库（**本体**）负责全部交付物：固件逆向、刷机/救回、卡包组装、载荷源码、工具、文档与真机实验。
参考实现、同类型项目、上游父项目都只作**只读参考**，不在那里开发。

## 1. 四个项目

| 角色 | 仓库 | 是什么 | 我们与它的关系 | 写权限 |
|---|---|---|---|---|
| **本体** | <https://github.com/FuchaZ/gx9-nova-lab> | 固件逆向、刷机/救回链、地址表、造包/验签工具、卡包、载荷源码、全部真机实验与文档 | 唯一写通道；所有结论在这里落账 | ✅ |
| **参考实现** | <https://github.com/angelevil-code/gx9-nova-menu> | NOVA 载荷源码 + 构建门禁 + 装机报告 | 只读对照。`port/gx9/` 已于 2026-12-13 整体迁入本仓库；合并前的差异仍留在 `patches/gx9-nova-menu/`（`0001..0028`） | ❌ |
| **同类型** | <https://github.com/hoangphi01/novax9> | GX9 独立预发布：EEPROM policy + 固件 + 326 表 LUT 包 | 只作参考/对照，从未安装；早期调研已归档 | ❌ |
| **上游父项目** | <https://github.com/frxncyyy/nova> | GX80 的 NOVA 界面层与 3D LUT（MIT + Commons Clause，禁止销售） | `repo/developer/src/` 是本地快照、`.nova-src/` 是本地克隆（**都不入库**）；`port/gx9/` 派生并保留许可（见 [`../NOTICE`](../NOTICE)） | ❌ |

旁证（归入“参考”，不是角色）：

- <https://github.com/Muyky/gx9-film-test>：第三方 GX9 纯 RAM 实现；只作 JPEG/颜色层面旁证。
- `iampaulc/*-firmware-tools`、`williamwu1234/S5-reverse-engineering-core`：只在早期姊妹机型
  对照中使用；结论不进“已验证”。

## 2. 载荷源码在哪里

**载荷源码在本仓库**：`port/gx9/navv4/` 是现行基线（2026-12-13 从 `gx9-nova-menu` 整体迁入，
路径结构不变）。`navv2/`、`navv3/` 等旧目录是只读输入与回归基线。

构建输入也在本仓库：

- `repo/developer/src/`：上游 NOVA 快照（本地只读，不入库；按许可不公开）；
- `port/gx9/navv4/out/protected-before.txt`：保护清单，构建前后各校验一次。

迁移记录原文已归档：
[`../archive/docs/analysis/代码迁入与仓库关系-2026-12-13.md`](../archive/docs/analysis/代码迁入与仓库关系-2026-12-13.md)。

## 3. 引用规则（硬性）

1. **外部项目的结论只能写“参考 / 旁证 / 据称”，不得进“已验证”表。**
   例如 novax9 的 EEPROM policy、参考实现的 navv51 报告，未经本机复验只能标注来源。
2. **参考实现只做特性级移植/对照**：自 fork 点 `18e93af` 起双方零共享；读它的报告/代码 →
   移植到我们的结构 → 用我们的门禁证明。不欠它结构一致，也不往里交付。
3. 引用上游 NOVA 必须给 `repo/developer/src/<file>:<line>`；派生文件保留 `NOTICE` 与许可。
4. **官方固件、密钥、EEPROM/RAM dump 一律不入库**（`.gitignore` 已排除 `firmware/`、
   `repo/`、`.nova-src/`、`out/` 下的大二进制）。
5. 地址类结论的最低门槛：字节级原始数据 + 可信度分级（见
   [`analysis/addresses.md`](analysis/addresses.md)）。

## 4. 找东西的入口

| 想知道 | 去哪 |
|---|---|
| 当前做到哪、卡上是什么 | [`status.md`](status.md) |
| 现在还卡在哪 | [`open-issues.md`](open-issues.md) |
| 下一步做什么 | [`roadmap.md`](roadmap.md) |
| 系统分层与目录职责 | [`architecture.md`](architecture.md) |
| 地址与原始字节 | [`analysis/addresses.md`](analysis/addresses.md) |
| 刷机 / 回滚 / 救砖 | [`operations/rescue.md`](operations/rescue.md) |
| 变更经过 | [`../CHANGELOG.md`](../CHANGELOG.md) |
| 全部文档 | [`README.md`](README.md) |

## 5. 路径约定（仓库里不写死盘符/个人目录）

| 占位符 | 含义 | 落到你的机器 |
|---|---|---|
| `<repo>` | 本仓库根 | clone 到哪就是哪 |
| `<参考工作树>` | `gx9-nova-menu` 的本地克隆（只读） | 建议与 `<repo>` 同级 |
| `<卡>` | 相机的 SD 卡 | Windows 常见 `F:`，Linux `/media/$USER/<label>` |
| `<项目区>` | 放多个工作树的父目录（`_backups/` 在本仓库之外） | 任意 |
| `a:\NAME.EXT` | **固件自己的卡内路径**（协议的一部分） | 原样保留，不要替换 |

规则：

1. 命令示例用变量，不写字面盘符；
2. 脚本从 `__file__` 推导或读环境变量，不写死绝对路径；
3. 历史日志里的绝对路径已换成占位符，语义不变；
4. `a:\` 开头的串是固件侧卡路径，不是本机盘符。

相关环境变量：

- `NOVA_SRC`：构建脚本的输入根（现行指向本仓库根）；
- `GX80_LIBUSB`：service mode 工具用的 `libusb-1.0.dll`（`usb/`）。
