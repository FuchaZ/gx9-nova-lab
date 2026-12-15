# 外部参考：xwx-maker/nova 的 GX9 分支（NOVA GX9 v12.0 / v9.0）

> 2026-12-15 调研（用户提供链接）。只读分析 + 下载核对，未安装、未刷写。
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
