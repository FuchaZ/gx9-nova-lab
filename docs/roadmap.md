# 路线与下一步

> 状态：**现行**（2026-12-23 更新）。问题细节见 [`open-issues.md`](open-issues.md)，现状见 [`status.md`](status.md)。

## 1. 已完成

| 里程碑 | 结果 |
|---|---|
| 上游 v15.4 移植 | 快捷键绑定、Fn/Q 菜单修复、构图线变淡、HDF +40%、唤醒日志缓冲；构建/测试通过 |
| 本项目 96 槽扩展 | `MAX_SD_CUBES=96`、`GX9_DIR_CAP=96`、3×u32 掩码、LUT 管理器 96 项；无 `NOVALUTS.BIN` 时最多 96 自定义 |
| NOVALUTS 热移除修复 | 扫描/热唤醒/软开机/菜单打开重校验内置包，清理残留内置槽位并重映射自定义槽位/收藏/配方 |
| Windows 助手 `gx9-win/` v1.6.1 | 单一固件 + 是否写入内置胶卷库 NOVALUTS.BIN（56 款）；本地目录自动识别 + 本项目最新 Release 动态更新；单页说明/更新日志/About 与 @JQK 致谢；按机型自动写入/改名引导固件；1.6.1 按 v15.4 实际功能修正教程（按键绑定、机内 LUT 转换）；`/selftest`、`/uitest` 通过 |
| macOS 助手 `gx9-mac/` v1.6.1 | 与 Windows 功能对齐（单固件 + 可选内置胶卷库/动态更新/直接 `.cube`/恢复原厂/预览/单页说明/更新日志/关于），原生 `/Volumes`+`diskutil` 探测；`--selftest`、`--uitest` 离线通过；universal2 `.app` 由 GitHub Actions 构建（1.6.0 产物 `097ac63b36467188…`，1.6.1 待 CI 重建） |
| 卡写入模拟 | 卡根已写入 v15.4（149,492 B / `ce195dbf…` + 219,808 B / `c6ecfb51…`），保留 `GX9CFG.BIN`/`GX9LMGR.BIN`/33 个 LUT；备份 `out/card-backup-20261223-before-v154-tool-sim/` |
| 工作区整理 | 旧工具 `gx9-tool`/`lut-tool`/旧 `gx9-mac.zip` → `archive/legacy-tools/`；旧 SD 包 → `archive/gx9-studio-dist/`；`usb/` → `tools/usb/`；`gx9-mac/` 重做取回顶层；根 README/docs 同步；2026-12-31 起 `archive/` 与 `docs/analysis/` 迁入 `docs-archive` 分支 |

## 2. 下一步

1. **真机验证 v15.4 卡**：相机冷启动 → 长按 MENU/SET 进菜单；检查 33 个自定义 LUT、96 槽 LUT 管理、按键绑定、构图线/HDF；确认删除 `NOVALUTS.BIN` 后无内置槽位残留。
2. **安装助手真机验收**：用 `gx9-win` / `gx9-mac` 实际写卡（含/不含内置胶卷库）与恢复原厂/首次安装流程走查；确认本地目录新版本识别和在线更新在真实目录布局下正常。
   macOS universal2 `.app` 已构建（`NOVA-GX9-Assistant-macOS-universal2.zip`），还需在真实 Mac 上用真实读卡器验证 `/Volumes` + `diskutil` 卷探测、打开与写卡。
3. **维护构建**：后续固件更新同步 `gx9-studio/dist`、`gx9-win` 内置 Lite 载荷（可选）与文档锚点；保持 `verify_gxld.py` 和 host 测试通过。
4. **可选扩展**：如上游继续更新 Max，助手已可自动获取最新 Release；引导固件/工具自身特殊更新仍需更新常量并重编 exe / `.app`。

## 3. 明确不做

| 不做 | 原因 |
|---|---|
| 写 NAND / `0x0F000000+` | 禁区，可能变砖 |
| 一键自动刷机/EEPROM 写回 | 相机侧操作风险不可控，只提供可复验步骤 |
| 把外部项目结论当“已验证” | 只作参考，必须用本机门禁复验 |
| 商业分发 | 上游 `frxncyyy/nova` 为 MIT + Commons Clause；本仓库与 `nova-gx9` 为 AGPL-3.0 |

## 4. 决策原则

1. 先备份、可回滚；改卡载荷只影响 RAM，拔卡/按住 DISP 即回原厂。
2. 显示钩子里不做卡 I/O。
3. 失败关闭：站点原字校验、写后读回、失败自动回滚。
4. 结论分级：A（逐字节/真机）、B（结构吻合）、C（推断）；C 不进 `status.md` 已验证表。
