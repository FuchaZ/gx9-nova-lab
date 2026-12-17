# 外部参考：xwx-maker/nova 的 GX9 分支（NOVA GX9 v14.1 / v12.0 / v9.0）

> 2026-12-15 调研（用户提供链接）：只读分析 + 下载核对（调研时未安装、未刷写）；
> **当日已采用为现行基座并完成真机迁移**（见 [`../operations/install.md`](../operations/install.md)、[`迁移记录`](../../archive/docs/operations/nova-gx9-migration-2026-12-15.md)、
> [`../status.md`](../status.md) §0）。
> 来源：https://github.com/xwx-maker/nova → 分支 **`nova-gx9`**（`main` 的 README 还是 GX80 的，
> GX9 的 README 在该分支，31 KB）。

## 1. 适用与来源

- Releases：`nova-gx9-v12.0`（2026-12-14，3:2 HUD / 实时直方图 / 水印等）与 `nova-gx9-v9.0`
  （2026-12-13，Real-Time 3D LUT & Film OS）。
- 适用：**DC-GX9 / GX7 Mark III（MC282），官方底包 v1.5 / 0x0151**（与我们的机器对得上）。
- 来源：frxncyyy/nova（GX80/GX85）+ **hoangphi01/novax9**（DC-GX9 持久化引导 loader）。
- 许可：MIT + Commons Clause（禁售）。

## 2. 加载模型（`gx9-studio/src/novax9_ldr.ld`）

- `hoangphi01/novax9` 的 flashed SD loader 在 **`0x047e0000`**：读 `A:\GX9LDR.BIN` 到
  **`0x04758000`**，校验 **12 字节 GXLD 头** `{ "GXLD", file_size, entry_offset }`，跳
  `0x04758000 + entry_offset`（`0x0475800c | 1`，Thumb）。
  - 实测下载的 v12 `GX9LDR.BIN`：105,868 B，头状态 `0x444c5847 / 0x19d8c / 0xd`。
- payload 固定链接 `0x04758000`：**无自搬运、无 boot.S**；硬约束 `__image_end - __image_start
  ≤ 0x38000`（224 KiB cap）、`__bss_end ≤ 0x047df000`（不碰 loader `0x047e0000` 与 postboot1
  `0x047f0000`）。GX9LDR.BIN v12 = 105,868 B、0 VFP/NEON、BSS 距 `0x047e0000` 实测余 10,336 B（距 `0x047df000` 6,240 B；本机 GCC 14.2 重建口径）。
- 资源放卡上另读：`NOVAUI.BIN` 321,924 B、`NOVALUTS.BIN` 721,120 B（SD 包
  `NOVAX9-Studio-v12.0-SDCard.zip`，sha256 `d4c1d909…`，内含空 `LUTS/` 目录）。

## 3. 首次安装（他们的流程，有刷机风险）

1. 服务模式备份本机 EEPROM（`GX9F.TXT`/`GX9A.TXT`/`GX9U.TXT`，DSC→SD）。
2. `gx9_setpolicy.py` 把 `GX9F.TXT` 的 policy word `0xc00d` 改 1 字节为 `0x0001`，写回卡。
3. 刷修改版持久化引导固件 `GX9__V15.bin`（按住回放键 ▶ 开机，提示 Ver 1.6 更新；完成后菜单
   仍显示 1.5）。
4. 之后升级只是覆盖 SD 卡文件（GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN），拔电池 30 s 冷启。
5. 回滚：还原自己备份的原厂 `GX9F.TXT` + 刷官方 v1.5。

## 3.1 底包来源的 hash 核对（2026-12-15）

| 文件 | 本地 SHA-256 | 来源核对 |
|---|---|---|
| `out/packages/nova-gx9/GX9__V15.bin`（102,538,240 B，`0x0160`/Ver 1.6） | `e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918` | 与 `hoangphi01/novax9` v0.1.0 release 的 `GX9__V15.bin` / `MC282.upd` **完全相同**；也与 `xwx-maker/nova` v9.0 release 的 `GX9__V15.bin` 相同 → **引导固件来自 novax9** |
| `out/packages/nova-gx9/gx9_setpolicy.py`（15,743 B） | `0b182759bd1b56296fb77695715e70f9758ee7815784e357d936162028ed7f72` | 与 `hoangphi01/novax9` v0.1.0 release 同名资产相同（xwx-maker/nova v12.0 release 同名资产亦同）→ **policy 解锁脚本来自 novax9** |
| `out/card-nova-gx9-v12/NOVALUTS.BIN`（721,120 B） | `bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8` | 与 `hoangphi01/novax9` v0.1.0 起各 release 同名资产相同 → **LUT 资产沿用 novax9** |
| `out/card-nova-gx9-v12/GX9LDR.BIN`（105,868 B） | `e3e71b60755095c5ef973d3c1f7265957f01b108436d02e90b148ecd9393b5fb` | `xwx-maker/nova` `nova-gx9-v12.0` release 资产 → **应用层来自 xwx，不是 novax9 自己的 payload**（novax9 v0.1.0 `d72fbdb1…` 206,688 B；v0.2.2 `29fb70f4…` 120,860 B） |
| `out/card-nova-gx9-v12/NOVAUI.BIN`（321,924 B） | `209808f15dab64291e34d51b4118f3987b35646f75873556fa4a70497a7849eb` | `xwx-maker/nova` `nova-gx9-v12.0` release 资产 → 应用层 |
| `out/card-lut-float-20261215/GX9LDR.BIN`（112,176 B） | `8448c9ae5fbaaa18958f1adc3b53d6cf4e6e8ace93f5620df5c33bdadd693060` | 我们的 `feat/lut-float` v2（基于 xwx `f99a3c0` + `a01ebb8` + `5570fce`） |

**结论**：“底包来自 `hoangphi01/novax9`”只对**引导 / 安装层**成立（`GX9__V15.bin` + `0x047e0000`
loader + `gx9_setpolicy.py` + `NOVALUTS.BIN`）。卡上运行的 `GX9LDR.BIN` 主程序与 `NOVAUI.BIN` 资产来自
`xwx-maker/nova` 的 `nova-gx9` v12.0（基于 `frxncyyy/nova` 的 GX9 移植、复用 novax9 loader ABI）；
我们的 LUT 浮窗 v2 是在此之上的增量。

许可提示（2026-12-15 查询）：`hoangphi01/novax9` 于 2026-12-14 把许可改为 **GPLv3**；
`xwx-maker/nova` 沿用 `frxncyyy/nova` 的 **MIT + Commons Clause**。引导层资产只留在本地 `out/`，
不随仓库分发（见 [`../../NOTICE`](../../NOTICE)）。

## 4. 对我们的意义

- 它证明 GX9（v1.5）可以 **loader 直载 `0x04758000`、不自搬运** 运行（release 有实机屏摄）——
  正好是我们此前分析过的"loader blob 直载"路线（`addresses.md` §6.6.6b/c）；我们的 O19
  （自搬运 + LUT 文件 → entry 中段异步重启）**很可能就是自搬运特有**，可从这条绕开。
- 代价：需要刷它的持久化引导固件 + 解 EEPROM policy；会替换我们当前的项目固件
  （`GX9_minimal_v154_signed`），与我们的卡钩子/载荷契约（`GXLD` 8 字节 + `+8` entry）不兼容
  （它是 12 字节 GXLD 头 + `+0x0C` entry）。
- 借用方式：把我们的 payload 改 link 到 `0x04758000` + 12 B GXLD 头（去掉 boot.S），并换成
  `hoangphi01/novax9` 的 loader；我们的 payload 261 KB + BSS 200 KB 超过它的 224 KiB cap / 544 KiB
  窗，需要缩体或把 UI/LUT 资源挪到卡上（像它的 NOVAUI.BIN / NOVALUTS.BIN）。


## 5. 2026-12-16：合并 v14.1 到 `feat/custom-lut-only`

- 上游最新 tag：**`nova-gx9-v14.1`**（`15f6a64`，2026-12-15 发布；相较 v12.0 新增 Fn1 全屏预览 /
  720×52 预览条、极简 HUD（放大 EV/时钟、剩余张数移至直方图右侧、0 张修复）、M 档测光偏差、
  闪光灯/测光图标、水平仪 RAM 补丁、Q.MENU 识别优化、移除屏幕暗角模拟与按区域擦除逻辑）。
- 上游 release 资产（不作为本仓库发布）：`GX9LDR.BIN` 109,264 B / `4a424c4d…`；
  `NOVAUI.BIN` 与 `NOVALUTS.BIN` 与 v12.0 相同（`209808f1…` / `bd14acf9…`）；
  `NOVAX9-Studio-v14.1-SDCard.zip` `0707ece4…`；许可同步为 **AGPL-3.0**。
- 合并到 `feat/custom-lut-only` 并保留 LUT 浮窗 v2 / 纯自定义 SD LUT / 2-bit+UTF-8 字库 / 水印中文回退；
  （历史）v14.1 自建 `GX9LDR.BIN` 109,884 B / `355bb137…`；当前 v15.0 移植 + GX7MK3 兼容构建为 **120,736 B / `97a8f208…`**（基座真机 2026-12-17；上游 Fn1 首页全屏预览不移植，保留本项目 LUT 浮窗 v2）。
