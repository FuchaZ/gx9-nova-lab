# 当前未解问题（唯一清单）

> 状态：**现行**（2026-12-22 更新）。这里是“现在还卡在哪”的唯一入口；
> 现状摘要见 [`status.md`](status.md)，下一步见 [`roadmap.md`](roadmap.md)。
> 外部项目/社区分享的结论只能写“参考”，未在本机复验前不得当作已验证。

## 现行路线（nova-gx9 基座）

| ID | 问题 | 现状 | 下一步 / 判据 |
|---|---|---|---|
| **N1** | **BSS 余量** | 当前 v15.2 移植构建 `26f1ac35…`（118,372 B）：`__image=0x04758000..0x04774e64`，`__bss=0x04774e68..0x047c86f0`，距 `0x047df000` 余 **92,432 B**（距 `0x047e0000` 余 96,528 B）。约束：image ≤ 224 KiB、`__bss_end ≤ 0x047df000`、0 FPU；单字库已释放 ~100 KiB | 加功能前先评估预算；保持 `verify_gxld.py` 通过 |
| **N2** | **EVF / HDMI 非 1:1 不显示浮窗** | `is_1to1 == 0` 时 gate 掉绘制：仍可长按唤起/按键/退出 | 需要时按卡片矩形做缩放 blit（不能整带缩放） |
| **N3** | **stock Live View 退出清理的边角** | 关闭时清两片 OSD 卡片矩形，会抹掉矩形内原生 OSD 等固件重绘；task 清 front 与 present 有理论竞态；真机“无残留”通过，未在 EVF/高速场景压测 | 若出现残影：评估退出后前几帧在 hook 内清；对照 custom HUD 开关 |
| **N4** | **结合 luminol 的软件层移植** | 下一路线，尚未开始；已有 M1–M6 缺口盘点（[`analysis/luminol-gaps-2026-12-15.md`](analysis/luminol-gaps-2026-12-15.md)） | 按 [`roadmap.md`](roadmap.md) §2 选模式在 nova-gx9 上做；真机结论进 `status.md` |
| **N5** | **自动亮度下菜单微闪（外部反馈）** | novax9 issue #3 报告：方向键/拨盘切菜单时轻微闪烁，固定手动亮度不闪；属外部参考、未在本机复验 | 如复现：先固定亮度对照，再定位背光/亮度例程（未验证前不写寄存器） |
| **N6** | **原生叠加层清理（外部分享）** | novax9 issue #3 分享“过缓冲屏 replay MENU/Q.Menu/Photo Style 借固件清 AF 框/水平仪/直方图”：零显示寄存器写、按 `screen-id` 闭环；外部参考、未复验。现行菜单已有原厂叠加层屏蔽，浮窗走 OSD 叠加 | 如后续需要更干净地清 AF 框，可在本机复验（未复验前只写“参考”） |
| **N8** | **日版 DC-GX7MK3 兼容（issue #4）** | 加载器原只接受 `DC-GX9`；已改为精确白名单 `DC-GX9` / `DC-GX7MK3`（同为 MC282）并同步助手按机型写 `GX9__V15.bin` / `GX7M3V15.bin`（2026-12-18）；host/selftest 通过，已发布 `gx9-nova-v15.0.1`（2026-12-18）；本仓库新载荷的日版真机复测待做 | 日版真机冷启动确认 NOVA 菜单与 LUT |
| **N7** | **SD 卡 LUT（上限 64，直接 `.cube`）** | 2026-12-20 固件改为直接读取 `A:\LUTS\*.cube`/`*.CUB`（任意文件名，目录枚举，UTF-8 TITLE），旧 `N.S5L` 兼容；host/模拟通过，待真机 | 真机验证任意文件名（exFAT/FAT32）、9³/17³ 加载耗时、中文 TITLE 显示；单槽缓存仍在 |
| **N9** | **安装工具专项优化（Windows 已完成，macOS 待同步）** | `gx9-win/` v1.4.0（2026-12-22）：内置 v15.2 载荷；自定义 LUT 直接写 `.cube`（`TITLE` ≤25 字节 UTF-8，移除 S5L 烘焙）；引导固件一键下载校验/就近探测/手动选择；恢复原厂（卸载 NOVA）向导；相机操作步骤按真机实拍更正为「三键开机 → 按 MENU/SET 打开服务菜单 → 扳手（设置）页最后一页（4/4）→ ROM BACKUP → SDALL→DSC(FORCE)」，并补充“请关闭相机，然后重新打开”正常重启提示；界面与使用说明精简；`/selftest` + `/uitest` 通过（详见 CHANGELOG）。`gx9-mac/` 仍 v1.3.1（S5L 烘焙）。在线下载按用户指示本机暂不验收 | Windows：真机走一次「恢复原厂（卸载）→ 首次安装 → v15.2 验收」；macOS 同步 1.4.0 另行安排 |

## 历史（已归档）

旧 navv 路线的 O1–O19、B1–B9、C1–C7 条目已随 2026-12-15 迁移归档，不再作为现行待办。
原始逐项记录见 git 历史（2026-12-16 前版本的 `docs/open-issues.md`）、
[`../CHANGELOG.md`](../CHANGELOG.md) 与 [`../archive/README.md`](../archive/README.md)；
相关分析与操作文档在 [`../archive/docs/`](../archive/docs/README.md)。

## 参考线索（外部项目，未复验）

- `angelevil-code/gx9-nova-menu`（navv51 / stage 2）：真机菜单、boot guard + RAM fuse、整场关闭 OSD 平面、
  CFG 截断与 film 页 SET 等记录，只作特性级参考。
- [`novax9 issue #3`](https://github.com/FuchaZ/gx9-nova-lab/issues/3)（2026-12-15）：
  过缓冲屏 replay 去叠加层与自动亮度微闪（对应 N6 / N5）。
