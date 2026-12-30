# 当前未解问题（唯一清单）

> 状态：**现行**（2026-12-23 更新）。现状见 [`status.md`](status.md)，下一步见 [`roadmap.md`](roadmap.md)。

| ID | 问题 | 现状 | 下一步 / 判据 |
|---|---|---|---|
| **N1** | **BSS / 镜像余量** | 当前 v15.4 构建 `GX9LDR.BIN` 149,492 B：`__image=0x04758000..0x0477c7f4`，`__bss=0x0477c7f8..0x047db660`；距 `0x047df000` 14,752 B、距 `0x047e0000` 18,848 B。约束：image ≤ 224 KiB、`__bss_end < 0x047df000`、0 FPU | 加功能前先评估预算；保持 `verify_gxld.py` 通过 |
| **N2** | **EVF / HDMI 非 1:1 不显示浮窗** | 非 1:1 视口下不绘制浮窗（仍可按键/退出） | 需要时按卡片矩形做缩放 blit |
| **N3** | **v15.4 真机复测** | 卡已写入 v15.4（`ce195dbf…` / `c6ecfb51…`，33 个 LUT，无 `NOVALUTS.BIN`），尚未相机冷启动验证 | 冷启动后确认菜单、LUT 转换/应用、96 槽扫描与设置保存 |
| **N4** | **NOVALUTS 热移除边界** | 已修复删除 `NOVALUTS.BIN` 后热唤醒/重扫仍残留内置槽位并无法选中的问题；需真机验证删除/恢复 `NOVALUTS.BIN` 后的槽位与配方映射 | 真机确认无残留内置分类；恢复 `NOVALUTS.BIN` 后 56 内置重新出现 |
| **N5** | **自动亮度下菜单微闪（外部反馈）** | 外部 issue 参考，未在本机复验 | 如复现：固定亮度对照后定位背光/亮度例程 |
| **N6** | **原生叠加层清理（外部分享）** | 外部参考，未复验 | 需要时本机复验后再纳入 |
| **N7** | **LUT 容量与性能** | 自定义 LUT 上限 96；纯 3D `.cube`（2–65）均可直接放；相机「系统 → LUT 管理」按 DISP 可把 `LUTS/` 里的 `.cube` 原地一键转 17 位（快 8x）或 9 位（快 50x），无需电脑转换；单槽缓存仍在 | 真机验证 96 个目录枚举/加载与机内一键转换结果 |
| **N8** | **日版 DC-GX7MK3** | 机型白名单与安装文件名（`GX7M3V15.bin`）已支持 | 日版真机冷启动确认 |
| **N9** | **安装工具** | `gx9-win/` 与 `gx9-mac/` 均 v1.6.1：单一固件 + 可选写入内置胶卷库 NOVALUTS.BIN（56 款）、本地目录/在线 Release 动态更新、单页说明、更新日志、About 链接与 @JQK 致谢；按机型自动写入/改名引导固件；1.6.1 按 v15.4 实际功能修正教程与描述（按键绑定、胶卷预览/控制中心、机内 LUT 一键转换）；Windows `/selftest`+`/uitest` 通过，macOS `--selftest`+`--uitest` 通过（Windows 上离线验证）；macOS universal2 `.app` 由 GitHub Actions 构建（1.6.0 产物 `097ac63b36467188…`，1.6.1 待 CI 重建） | 真机走一次写卡验收；macOS 需在真实 Mac 上实测 `/Volumes`+`diskutil` 卷探测、打开与写卡 |
| **N10** | **引导固件固定哈希** | 仍只识别修改版 `e74d9bc9…`（102,538,240 B）与官方 `c08354c9…` | 上游发布新引导固件时更新常量并重编助手 |
| **N11** | **在线更新同版本哈希变化** | `IsUpdateAvailable` 对 release tag 版本 ≤ 当前版本视为无需更新；同版本不同哈希不会自动替换 | 如需同版本热修可改为按哈希比较 |
| **N12** | **本地无 manifest 校验** | 本地目录无 `SHA256SUMS.txt` 时仅做 GXLD/NVUI/NLUT 结构校验，界面标记“结构检查” | 发布包附带 `SHA256SUMS.txt` 或 `version.txt` 即可标记“已校验” |

## 历史（已归档）

旧 navv 路线条目与历史安装工具问题随工作区整理归档，见
[`../archive/README.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/README.md) 与 [`../CHANGELOG.md`](../CHANGELOG.md)。
