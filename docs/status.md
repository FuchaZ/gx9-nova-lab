# 当前状态

> 状态：**现行**（2026-12-15 更新 O18 定位）。本文是“现在是什么状态”的唯一事实源。
> 未解问题见 [`open-issues.md`](open-issues.md)，下一步见 [`roadmap.md`](roadmap.md)，
> 变更经过见 [`../CHANGELOG.md`](../CHANGELOG.md)。

## 1. 固件与加载

| 项 | 值 |
|---|---|
| 相机 | Panasonic Lumix DC-GX9（国行，单台） |
| 官方固件 | 1.5（`firmware/GX9__V15.bin`；SHA-256 `c08354c9…`） |
| 项目固件 | `GX9_minimal_v154_signed`（`0x0154`） |
| 卡钩子 | `0x8407D030`（原指令 `bl 0x8407C8EE`，改为卡加载调用） |
| stub | `0x03E9F000`，152 B |
| 触发 | 介质写事件 type 0/2（插卡后拍照/写卡才触发） |
| 载荷落点 | `0x00A13000`（≤1 MiB，`GX9S` trailer：size + CRC）；`0x84758000` 是尾部 relay/跳板区 |

## 2. 卡上状态（2026-12-15 诊断）

当前卡上是 **O18 诊断镜像**，不是发布卡：

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **KHSTUB16 诊断镜像 `6bb3d819…`，259,252 B**（站点→relay→`0x04758040` 尾部汇编 stub→原厂 `key_scan`；Wi-Fi 正常，菜单不会唤出） |
| `NOVAHOLD.CFG` | 106 B / `b420d484…`（`QUIET=1 HOOK=1 PERSIST=1 LDRONCE=1`，其余常驻功能全 0） |
| `NOVALANG.BIN` / `NOVALUTS.BIN` / `LUT00..03.S5L` / `NOVAUI.*` | 当前测试卡未放（已备份在 `_backups/_card_pre_o18-*_20261215/`） |

正常发布基线仍是 navv29 `9bac30be…`（259,008 B）+ 189 B CFG（`LUTAPPLY=2 LUTKEEP=1`），
现场见 `out/hwlogs/20261214-navv29-flight/`。诊断镜像与试飞备份只放在仓库外
`../_backups/_o18-diag_20261215/`；O18 结论见 [`analysis/o18-payload-region.md`](analysis/o18-payload-region.md)。

当前诊断卡启动方式：`QUIET=1` 静默加载，但 stub 不执行 payload，**菜单不会唤出**（预期）。

> 2026-12-15 深夜：**navv32 自搬运镜像 `3f31938d…`（261,372 B）已离线构建**（完整 EXIT=0、
> 静态 570/0、pages 198/0、navv5 114/0）；待飞卡包 `out/card-reloc-20261215/`（镜像 + navv29
> 正常卡 CFG + 语言包 + README）。body VMA `0x04770000`、`boot.S` 110 B 在 `0x00A13008` 搬到
> VMA，**不刷机、不改 loader**；真机未验。设计/压缩见
> [`analysis/self-relocation.md`](analysis/self-relocation.md)。

> 2026-12-15 晚：**navv31 O18 canary 镜像 `4280ed97…`（260,940 B）已离线构建**（完整
> EXIT=0、静态 569/0），卡上仍是 KHSTUB16 诊断镜像；canary 只需在卡上 CFG 写 `CANARY=1`，
> **不刷机、不改 loader**。记录与判据见 `analysis/o18-payload-region.md` §3.C。

## 3. 构建与测试基线（navv32 自搬运，2026-12-15）

- 完整构建 **EXIT=0**（navv32）：静态 **570/0**、pages 198/0、navv5 114/0、edit 19/0、
  gate 37/0、order 28/0、quiet 19/0、store 37/0、FHOOK 20/0、novahold 非像素 2/2。
- OSDOFF 套件缺 `out/ramdump/A1-liveview.BIN` 与 `out/loader_gx9.bin` 时明确 SKIP。
- 仓库发布镜像：**navv29 `9bac30be…`**（发布基线）；**navv32 自搬运镜像
  `3f31938d…`，261,372 B**（VMA `0x04770000`，`_end=0x047E10C8`，余 61,240 B；待真机）；
  navv31 canary 镜像 `4280ed97…`（260,940 B，`CANARY` 默认 0）。

## 4. 已验证能力（本机真机）

| 能力 | 证据 |
|---|---|
| 卡载荷从 SD 卡启动 | 多趟真机；`entry` 日志 |
| 7 个 L1 项 / 48 行 / 409 值；中文界面 | 真机菜单 |
| 三级焦点（L2 分组 / L3 行）；SET=+1、AF/AE=-1 | 真机 |
| LUT 冷启动生效；apply 钩子 + `LUTKEEP` | 真机 + `LUTAPPLY=2` |
| LUT 强度 0–100%（10% 一档）实时落盘 | 真机；`LUTPCT=` |
| S5L 17³ 四槽切换（A→B→A 无读卡） | 真机；`lutsel` |
| A 路线 LUT 浮窗：8 行 × 34 px、玻璃 alpha、长按连续、`Fn2` 退出 | 真机 2026-12-14 |
| Fn2 退出不再弹相机 Q.MENU | 真机；`kfg=` |
| 菜单内重启白屏已修复 | 八趟不白屏；`stale=1 prevopen=1 left=0` |
| FUSE / SAFE / IDGATE 安全闸门 | 真机 + host |
| 冷启动长按唤起（O16） | navv29 真机：`when=install verdict=QUIET-READY` |
| OpenVG 可调、像素上屏（B 路线） | `F0AD14FF` 逐字节吻合；`VGMIX` 可见 |

## 5. 已知限制

| 限制 | 说明 | 跟踪 |
|---|---|---|
| Wi-Fi 连接卡死/自动重启 | **根因已定位（2026-12-15）：payload 运行区 `0x00A13000` 在 Wi-Fi 启动后不可安全执行；尾区同代码正常。** 不是 loader/keyhook 写法/栈/relay 地址。canary 探针已实现（navv31，`CANARY=1`，只改卡），待 1 趟把“覆盖 vs 读 fault”坐实。**搬迁窗口已修正：`0x04758000..0x04770000` 只有 96 KiB；`0x04770000..0x047F0000` 是 loader 插件区（512 KiB，可能被 `GX9.PLG` 覆盖）**，自搬运设计见 [`analysis/self-relocation.md`](analysis/self-relocation.md)。 | **O18** |
| `NOVAUI.CFG` store 读写失败 | 界面四个设置暂无可靠持久化；LUT 选择靠 `NOVAUI.LUT` 保持 | **O17** |
| 串键待复核 | 已修默认 `MUTE_MASK` 与组 B 拨盘位冲突；真机未复核 | **O2** |
| B 路线闪烁（P1） | present 后有两次二次 blit；FHOOK 站点可能被覆盖 | **B1** |
| B 路线对焦框消失（P2） | 静态否证 VG 状态假设；新嫌疑 `OSDOFF` / `VGMIX` | **B2** |
| B 路线 alpha<255（P4） | 只在 alpha=255 验证 | **B4** |
| FHOOK 与 KEYFILTER 槽位重叠 | `0x03E9F0E4` 被两者占用，B2 飞行前必须互斥 | **B7** |
| 不含相机页 0/9 真读真写 | 参考实现的特性，本仓库未复验 | **O7** |
| 唤回后不重装 OSDOFF | 水平仪/直方图会回来，直到下次插卡（死锁风险下的取舍） | **O4** |
| 纯亮度 LUT 的 `0x05` vs `0x07` | A/B 未做 | `analysis/lut-float.md` |
| 触摸 AF 框、AWAY 日常化、camset、EEPROM | 未验证 | — |
| 单台国行 GX9 | 不保证其他区域/批次 | — |

## 6. 路线状态

| 路线 | 状态 |
|---|---|
| **A 路线**（CPU raster LUT 浮窗） | ✅ **现行可用**，真机验证；8 行 × 34 px + `FGLASS` + 10% 强度档 + 长按连续 |
| **B 路线**（OpenVG / present 前 HUD） | 可调、可见、静态定位完成；**P1 闪烁 / P2 对焦框 / P4 alpha 未收口**；FHOOK 待飞；B7 槽位冲突待修 |
| **Luminol 移植** | 混合路线：保留 GX9 loader/门禁，移植软件层模式；真正缺口只剩 FDL 文字接口。**地基（O18）：navv32 自搬运已离线实现，待真机** |
| **参考实现** | `angelevil-code/gx9-nova-menu` `origin/main` @ `d7ad69a`（navv51/stage 2），只读参考，未在本机复验 |

## 7. 证据在哪里

- 地址与字节：[`analysis/addresses.md`](analysis/addresses.md)、
  [`analysis/openvg-addresses.md`](analysis/openvg-addresses.md)
- 真机日志：`out/hwlogs/<日期>-<批次>/`（`NOVAHOLD.LOG`、CFG、`GX9BOOT.RUN`）
- 卡包与实验产物：[`../out/README.md`](../out/README.md)
- 历史状态与逐趟记录：[`../archive/progress/PROGRESS-2026-12-14-full.md`](../archive/progress/PROGRESS-2026-12-14-full.md)
