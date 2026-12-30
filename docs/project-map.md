# 项目地图：本体 / 基座 / 引导层 / 上游 / 参考

> 状态：**现行**（2026-12-23 更新）。当前数值见 [`status.md`](status.md)。

## 0. 一句话

本仓库 `gx9-nova-lab` 是 DC-GX9 / DC-GX7MK3 的 NOVA GX9 卡载荷项目：基于 `xwx-maker/nova` 的
`nova-gx9-v15.4`，叠加 96 个自定义 LUT 槽位、内置包热移除修复与 Windows / macOS 安装助手；转换路线之前的分析文档与旧工具/旧包归档在 [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive) 分支（不在 `main`）。

## 1. 相关项目

| 角色 | 仓库 | 关系 |
|---|---|---|
| **本体** | <https://github.com/FuchaZ/gx9-nova-lab> | 文档、固件源码、Windows/macOS 安装助手、工具与归档；当前分支 `main` |
| **应用层基座** | <https://github.com/xwx-maker/nova>（`nova-gx9` 分支 / tag `nova-gx9-v15.4`） | 上游固件源码与卡资源；本项目在其上做 96 槽扩展与修复 |
| **引导层** | <https://github.com/hoangphi01/novax9> | 修改版持久化引导固件 `GX9__V15.bin` / `GX7M3V15.bin`、`gx9_setpolicy.py` |
| **上游父项目** | <https://github.com/frxncyyy/nova> | GX80/GX85 NOVA 界面层与 3D LUT（MIT + Commons Clause） |
| **参考** | <https://github.com/LumiMod/Luminol> | 软件层模式参考（未移植） |

## 2. 代码与资产在哪里

| 位置 | 内容 |
|---|---|
| `gx9-studio/` | 现行固件源码（v15.4 移植 + 96 槽 + 包状态修复）、`build.sh`、测试工具、`dist/` 当前产物 |
| `gx9-win/` | 官方 Windows 安装助手 v1.6.1（单一固件 + 可选内置胶卷库、本地目录/在线 Release 动态更新、引导固件下载、恢复原厂） |
| `gx9-mac/` | 官方 macOS 安装助手 v1.6.1（Python/Tkinter，PyInstaller `.app`，功能与 `gx9-win` 对齐） |
| `tools/` | 离线开发工具（造包/验签/解包/字库/文档检查） |
| `tools/usb/` | service-mode 工具（会连相机，慎用；原根 `usb/` 整合到此） |
| `out/` | 本地产物、备份与日志（大文件不入库） |

> 历史归档在 [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive) 分支的 `archive/`：`legacy-tools/`（旧 `gx9-tool/`、`lut-tool/`、旧 `gx9-mac.zip` v1.3.1）、`gx9-studio-dist/`（旧版 SD 卡升级包 v12.0–v15.3）、`legacy/`（旧 navv 载荷源码、补丁与研究脚本）；`docs/analysis/` 的转换路线前专题分析同在该分支。

## 3. 引用与安全规则

1. 外部项目结论只写“参考/据称”，未本机复验前不进“已验证”。
2. 官方固件、密钥、EEPROM/RAM dump、私钥不入库。
3. 引导层资产不随本仓库重新分发；用户从 `hoangphi01/novax9` v0.1.0 release 下载并核对哈希。
4. 应用层 `xwx-maker/nova` 与本项目为 AGPL-3.0；上游父项目 `frxncyyy/nova` 为 MIT + Commons Clause（禁止销售）。
5. 地址类结论需原始字节证据，见 [`analysis/addresses.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/docs/analysis/addresses.md)。

## 4. 找东西的入口

| 想知道 | 去哪 |
|---|---|
| 当前状态/卡上内容 | [`status.md`](status.md) |
| 未解问题 | [`open-issues.md`](open-issues.md) |
| 下一步 | [`roadmap.md`](roadmap.md) |
| 系统结构与目录职责 | [`architecture.md`](architecture.md) |
| 安装/升级 | [`operations/install.md`](operations/install.md) |
| 构建 | [`operations/build.md`](operations/build.md) |
| 回滚/救砖 | [`operations/recovery.md`](operations/recovery.md) |
| 变更经过 | [`../CHANGELOG.md`](../CHANGELOG.md) |
| 历史归档 | [`../archive/README.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/README.md) |
