# 路线与下一步

> 状态：**现行**（2026-12-22）。本文只排顺序；问题细节与判据见
> [`open-issues.md`](open-issues.md)，现状见 [`status.md`](status.md)。
> 旧 navv 路线（2026-12-15 前）的详细待办与飞行清单已归档，不再执行。

## 1. 已完成（当前路线）

| 里程碑 | 结果 |
|---|---|
| 迁移到 nova-gx9 v12.0 基座 | 真机菜单出现，功能测试无 bug（2026-12-15） |
| 合并 nova-gx9 v14.1 基座（极简 HUD / 水平仪 RAM 补丁 / Q.MENU；Fn1 预览不移植） | 源码合并 + host/模拟全部 PASS + 真机验证通过（2026-12-16） |
| LUT 浮窗 v2 | 长按 AF/AE 唤起、8×34 玻璃卡片、选择即生效、±10% 强度、Fn2/DEL/Q.MENU 退出、SET 收起；真机通过 2026-12-15 |
| 纯自定义 SD LUT | 移除内置 56 款/分类与 `NOVALUTS.BIN` 回退；`A:\LUTS\1..64.S5L` 上限 64；真机通过 2026-12-16 |
| 中文 LUT 名全链路 | 浮窗/HUD 2-bit + UTF-8 修复；水印 f0/f1 中文回退；NOVAUI_M 601 汉字；真机通过 2026-12-16 |
| 发布与部署方式 | GitHub Release `gx9-nova-v15.0`（2026-12-17，Windows 助手 v1.3.0）；**官方安装工具为 `gx9-win/` / `gx9-mac/`「NOVA GX9 固件刷入助手」v1.3.1**（安全写卡事务/恢复、顶栏独立 LUT 转换、GitHub Release 自动更新；支持 DC-GX9 / 日版 DC-GX7MK3）；旧 `gx9-tool/` 已被取代 |
| 日版 DC-GX7MK3 兼容（issue #4） | 加载器机型精确白名单 + 首次安装按机型写 `GX9__V15.bin` / `GX7M3V15.bin`；host 测试通过；已发布 `gx9-nova-v15.0.1`（2026-12-18），待日版真机复测 |

## 1b. 本轮完成（2026-12-20）

| 里程碑 | 结果 |
|---|---|
| 上游 NOVA GX9 v15.2 移植（P1–P11） | 调色盘/三向色轮、质感引擎、HUD 边缘水平仪、原厂水平仪精修、M 档 EV、连拍保护、vfmt 隐藏、单一大字库/内存重构、测试工具；host/ARM 模拟/模拟器 PASS，待真机复测 |
| 自定义 LUT 直接 `.cube` | `A:\LUTS\` 任意文件名 `.cube`/`.CUB`（64 槽，UTF-8 TITLE，9³ 推荐）；旧 S5L 兼容；`NOVAUI_M` 单字库 135,022 B |
| 安装工具 | 按用户指示暂停修改，留待专项优化（旧版仍可用 S5L） |

## 1c. 本轮完成（2026-12-22）

| 里程碑 | 结果 |
|---|---|
| Windows 安装助手 `gx9-win/` v1.4.0 | 内置 v15.2 载荷（`GX9LDR.BIN` 118,372 B / `26f1ac35…`、`NOVAUI.BIN` 135,022 B / `ea9d8d8e…`）；自定义 LUT 直接写 `.cube`（移除 S5L 烘焙）；引导固件一键下载校验/就近探测/手动选择；新增「恢复原厂（卸载 NOVA）」向导；相机操作步骤按真机实拍更正为「三键开机 → 按 MENU/SET 打开服务菜单 → 扳手（设置）页最后一页（4/4）→ ROM BACKUP → SDALL→DSC(FORCE)」并补充“请关闭相机，然后重新打开”正常提示；文案精简并移除“小白”字样；`/selftest` + `/uitest` 通过 |
| 文档收敛 | 删除 7 篇上游 GX80 英文残留文档；重写 `gx9-win/assets/使用说明.txt`（同步 `res/usage.txt`）与 `gx9-win/README.md`；根 `README.md` / `docs/operations/install.md` / `docs/architecture.md` / `docs/README.md` 同步；`tools/check_docs_links.py` 0 broken |
| 待办 | Windows 助手真机端到端：恢复原厂 → 首次安装 → v15.2 验收；`gx9-mac/` 仍 v1.3.1 未同步；在线下载本机未验收 |

## 2. 下一步

1. **维护当前构建**：任何新构建先过 `build.sh`、`verify_gxld.py`、host 测试与真机验证，再更新
   README、[`status.md`](status.md) 与 Release；`gx9-win/` 官方安装工具的载荷锚点随当前构建同步。预算维持 `__bss_end ≤ 0x047df000`。
   下一步优先：Windows 助手 v1.4.0 真机端到端验收（恢复原厂 → 首次安装 → v15.2 验收）；`gx9-mac/` 同步 1.4.0 另行安排。
2. **结合 luminol**：读 [`analysis/luminol.md`](analysis/luminol.md) 与缺口清单
   [`analysis/luminol-gaps-2026-12-15.md`](analysis/luminol-gaps-2026-12-15.md)，在 nova-gx9 基座上
   选择可移植的软件层模式；FDL 文字接口（M3）是已知真缺口。
3. **体验与边界项**：按 [`open-issues.md`](open-issues.md) 的 N2/N3/N5/N6 逐项处理（EVF/HDMI 浮窗、
   退出清理边角、自动亮度微闪、原生叠加层清理）。N5/N6 目前只是外部参考，需先在本机复验。
4. **工具与文档**：新 LUT 中文标题缺字时用 `tools/rebuild_novaui_misans.py --lut-dir` 补字重建并更新锚点；
   已发布文档保持 `docs/README.md` 的分类，历史内容只进 `archive/`。

## 3. 明确不做

| 不做 | 原因 |
|---|---|
| 相机页 0/9 真读真写 | 参考实现特性，本仓库未复验；需要时单独做特性级移植 |
| 写 NAND / `0x0F000000+` | 禁区，可能变砖 |
| 把外部项目结论当“已验证” | 只作参考/据称，必须用本机门禁复验 |
| 商业分发 | 上游 `frxncyyy/nova` 为 MIT + Commons Clause（禁止销售）；本仓库与 `nova-gx9` 分支为 AGPL-3.0 |
| 一键自动刷机 | 相机侧 EEPROM 写回/刷固件风险不可控，只提供可复验步骤 |

## 4. 决策原则

1. 一次只改一个维度，先切开变量再做修复。
2. 显示钩子里不做卡 I/O（已有插卡即重启事故教训）。
3. 失败关闭：站点原字校验、槽自检、写后读回。
4. 结论分级：A（逐字节/真机）、B（结构吻合）、C（推断）；C 不进 `status.md` 已验证表。
5. 先备份、可回滚；改卡载荷只影响 RAM，拔卡/按住 DISP 即回原厂。
