# 当前状态

> 状态：**现行**（2026-12-16 更新：纯自定义 LUT 构建 + LUT 浮窗 v2 + 水印中文回退 + NOVAUI_M 601 汉字，
> 真机验证通过）。本文是“现在是什么状态”的唯一事实源。
> 未解问题见 [`open-issues.md`](open-issues.md)，下一步见 [`roadmap.md`](roadmap.md)，
> 变更经过见 [`../CHANGELOG.md`](../CHANGELOG.md)。

## 0. 当前路线

- **现行基座**：`xwx-maker/nova` 的 `nova-gx9` 分支 v12.0（NOVA GX9 v12.0）；加载链来自
  `hoangphi01/novax9`（`0x047e0000` loader → `A:\GX9LDR.BIN` → `0x04758000`，无自搬运）。
- **项目增量**：LUT 浮窗 v2（长按 `AF/AE` 唤出）+ 纯自定义 SD LUT（上限 64、`A:\LUTS\1..64.S5L`）。
- **代码工作区**：分支 `feat/custom-lut-only`（基于 `feat/lut-float` @ `3365315` → `nova/nova-gx9` @ `f99a3c0`）；
  当前构建 `GX9LDR.BIN` **106,592 B / `c55b8ddd…`**。
- **配套 UI**：`NOVAUI_M.BIN`（MiSans 中文字库 601 汉字；卡片改名 `NOVAUI.BIN`）
  `fbc83da5…` / 254,326 B；2026-12-16 与 `c55b8ddd…` 一起真机验证通过。
- **发布**：[`card-20261216`](https://github.com/FuchaZ/gx9-nova-lab/releases/tag/card-20261216)
  （`GX9LDR.BIN`、`NOVAUI.BIN`、`gx9-nova-card.zip`、`SHA256SUMS.txt`、`LICENSE`、`NOTICE`）；
  首次安装所需引导层文件仍从上游 `hoangphi01/novax9` v0.1.0 release 下载。
- **已归档**：旧 navv 自研载荷路线（2026-12-15 迁移）；其分析与操作文档在
  [`../archive/docs/`](../archive/docs/README.md)，源码在 [`../archive/legacy/`](../archive/legacy/README.md)。

## 1. 固件与加载

| 项 | 值 |
|---|---|
| 相机 | Panasonic Lumix DC-GX9 / GX7 Mark III（`MC282`，国行单台验证） |
| 官方固件 | v1.5（`0x0151`；`firmware/GX9__V15.bin`，SHA-256 `c08354c9…`） |
| 现行 flash | 修改版持久化引导固件 `GX9__V15.bin`（Ver 1.6 包头 `0x0160` / `e74d9bc9…`，源自 `hoangphi01/novax9` v0.1.0；菜单版本仍显示 1.5） |
| EEPROM | policy `0x0001`（`gx9_setpolicy.py` 解锁 1 字节后 `ROM BACKUP → SD→DSC` 写回） |
| 运行载荷 | `A:\GX9LDR.BIN` → `0x04758000`（12 B GXLD 头，入口 `+0x0C \| 1`；无自搬运） |

### 卡上运行时文件（2026-12-16 写卡，真机验证通过）

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | `c55b8ddd…`，106,592 B（纯自定义 LUT + 浮窗/HUD 2-bit+UTF-8 + 水印中文回退） |
| `NOVAUI.BIN` | `fbc83da5…`，254,326 B（精简版 M，MiSans 601 汉字） |
| `LUTS/` | 自定义 `1.S5L..64.S5L`（≤64 个，22,660 B/张，17³）；本地卡当前 17 个 + `S5L.TXT` |
| `GX9CFG.BIN` | 运行时自动生成/保存（界面、水印、LUT 选择与强度） |
| `NOVALUTS.BIN` | **不需要**（纯自定义构建）；旧自定义/A-B 卡包已备份 |

## 2. 构建基线

- 源码：`feat/custom-lut-only` 的 `gx9-studio/`；`./build.sh` 用 `arm-none-eabi-gcc` 构建并自动跑
  `tools/verify_gxld.py`。构建说明：[`operations/build.md`](operations/build.md)。
- 当前 `GX9LDR.BIN`：**106,592 B / `c55b8ddd…`**；
  `__image=0x04758000..0x04772060`、`__bss=0x04772060..0x047dc708`；
  距 `0x047df000` 余 **10,488 B**；`verify_gxld` PASS（0 FPU / 10 trampolines）。
- host 验证：`test_host`（含水印中文回退断言）、`test_float`、`sim_ui`（14 PPM）均 PASS。
- `NOVAUI_M.BIN` 重建工具：`tools/repack_novaui.py`（A/B/C）+ `tools/rebuild_novaui_misans.py`
  （M；`--lut-dir`/`--update-extra-file` 自动补 LUT 标题缺字）。当前 M 版 `out/novaui-opt/NOVAUI_M.BIN`
  随 `main` 分支提供。

## 3. 已验证能力

| 能力 | 证据 |
|---|---|
| nova-gx9 v12.0 基座（菜单、HUD、LUT、水印、颗粒、触控） | 真机 2026-12-15（功能测试无 bug） |
| LUT 浮窗 v2（长按 AF/AE、8×34 玻璃卡片、选择即生效、±10% 强度、Fn2/DEL/Q.MENU 退出、SET 收起） | 真机 2026-12-15 |
| 纯自定义 SD LUT（上限 64、`.S5L` 17³ + `.CUB/.cube` 回退） | 真机 2026-12-16 |
| 浮窗 / HUD 2-bit 字库与 UTF-8；水印 f0/f1 中文回退；NOVAUI_M 601 汉字 | 真机 2026-12-16（含中文 LUT 名 理光负片/理光正片） |
| 常见中英双语、8 套主题、HUD、零拉伸 M43 水印（RAW 不动） | 真机 + host 渲染 |

## 4. 当前已知限制（详见 [`open-issues.md`](open-issues.md)）

- BSS 余量 10,488 B；后续加功能前先评估预算。
- EVF / HDMI 非 1:1 视图不绘制浮窗（仍可唤起/按键/退出）。
- 自定义 LUT 单槽缓存：A→B→A 会重读约 22.6 KB。
- 自动亮度下菜单微闪、过缓冲屏去叠加层属外部线索，未在本机受控复验。
- 任意中文 LUT 名字超出 601 汉字字库时会缺字：用 `rebuild_novaui_misans.py --lut-dir` 补字重建。
- 单台国行 GX9 / 官方 v1.5 验证；不保证其他区域或批次。

## 5. 证据与入口

- 底包来源 hash：[`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1；项目地图：[`project-map.md`](project-map.md)
- 架构与目录：[`architecture.md`](architecture.md)
- LUT 浮窗：[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)；S5L：[`analysis/s5l-lut.md`](analysis/s5l-lut.md)
- 安装/升级：[`operations/install.md`](operations/install.md)；回滚/救砖：[`operations/recovery.md`](operations/recovery.md)
- 真机日志与卡包索引：[`../out/README.md`](../out/README.md)；`out/hwlogs/`
- 旧 navv 路线细节（2026-12-15 前）：[`../archive/README.md`](../archive/README.md) · [`../CHANGELOG.md`](../CHANGELOG.md)
