# navv4 — GX9 NOVA 载荷（现行基线）

> 状态：**现行**（2026-12-14，navv29）。构建命令、产物与门禁见
> [`docs/operations/build.md`](../../../../docs/operations/build-navv-legacy.md)；
> 当前镜像见 [`docs/status.md`](../../../../../docs/status.md)。

## 1. 定位

`port/gx9/navv4/` 是本仓库的**唯一载荷开发基线**（2026-12-13 从参考实现整体迁入）。
`navv2/`、`navv3/`、`novahold/`、`novanav/`、`hookdraw/`、`repo/` 都是**只读输入**；
构建脚本在前后各校验一次保护清单（`out/protected-before.txt`）与已发布 BIN 的 sha256，
任一变化即拒绝出包。

- 产物：`out/GX9LDR_NAVV4.BIN`（GXLD + 40 B `GX9S` trailer）。
- 结构：裸包 + `GX9S`（fmt/abi/fw_ver/len/crc32/flags）；`entry()` 第一件事验 CRC/长度/魔数。
- 历史：本文件旧版（含 navv15–29 的逐版本记录）已归档到
  [`archive/docs/navv4-readme-2026-12-14-full.md`](../../../../docs/navv4-readme-2026-12-14-full.md)；
  当前版本的变更见 [`CHANGELOG.md`](../../../../../CHANGELOG.md)。

## 2. 构建

```bash
FAST=1 PY=py NOVA_CJK_FONT="$PWD/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
  sh port/gx9/navv4/build_navv4_local.sh
```

出卡前去掉 `FAST=1` 跑全量。完整说明（环境、套件、常见坑）见
[`docs/operations/build.md`](../../../../docs/operations/build-navv-legacy.md)。

## 3. 当前能力

| 层 | 能力 |
|---|---|
| 菜单 | 12 数据页 / 7 条 L1 rail / 48 行 / 409 值；L2 真分组、L3 行；Luminol 确认模型（SET=+1、AF/AE=-1、Fn2 退出） |
| 中文 | `NOVALANG.BIN`，wght 450；字体子集见 `../cjk/` |
| LUT | `NOVALUTS.BIN`（8 条）+ 4 个 S5L 17³ 槽；强度 0–100%（10% 一档）；apply 钩子 + `LUTKEEP` |
| 浮窗（A） | `nav_float.c` + `nav_float_geom.c`：8 行 × 34 px、玻璃 alpha、长按连续、`return 0` 不冻结交换 |
| OpenVG（B） | `nav_vg_state.c`、`stubp.S`（FHOOK）、`s5_fw_fdl_gx9.c`（FDL 草案）；待飞 |
| 输入 | keyhook / keyfilter / keyswallow；长按 AF/AE 唤出 |
| 安全 | FUSE / SAFE / IDGATE、`GX9S` 自校验、新开机守卫、pix_guard |

## 4. 配置

安全闸门（默认全开；全 `0` 回到旧行为）：

| CFG | 默认 | 作用 | 拒绝码 |
|---|---|---|---|
| `FUSE=1` | 1 | 卡根 `GX9BOOT.RUN` 记录 boot/fail/stage；连续 3 次“ARMED 未到 READY”后不装钩 | `why=0x31 refuse=fuse` |
| `SAFE=1` | 1 | 卡根存在 `GX9SAFE.TXT` → 零钩子 | `why=0x32 refuse=safefile` |
| `IDGATE=1` | 1 | 版本字 ∈ {`0x0151..0x0154`}、机型 `DC-GX9`、loader 钩字、站点原值 | `0x33..0x36 refuse=idgate` |

常用运行键（`QUIET` / `LUTAPPLY` / `LUTKEEP` / `FLOAT` / `FTARGET` / `FGLASS` /
`WAKEKEY` / `AFLHOLD` / `MUTE_MASK` / `FHOOK` / `FHDRAW` / `FDLPROBE` 等）见
[`docs/operations/card.md`](../../../../docs/operations/card-navv-legacy.md)；完整解析以 `navanav.c` 为准。

## 5. 模块与差异

- 入口/闸门：`navanav.c`、`loader_gx9.S`、`loader_pass.S`
- 菜单/UI：`nav_pages_v4.c`、`ui.c`、`ui_i18n.c`、`theme2.c`、`gfx_wide.c`
- LUT：`lut3d.c`、`lutc.c`、`nav_lut*.c`、`lutgroups.h`
- 浮窗：`nav_float.c`、`nav_float_geom.c`
- OpenVG/FDL：`nav_vg_state.c`、`stubp.S`、`s5_fw_fdl_gx9.c`
- 输入：keyhook / keyfilter / keyswallow 相关文件
- 与 navv3 的差异由 `v4-edits.patch` 记录；构建前校验补丁与工作树一致。

## 6. 约束与测试

- **显示钩子里不做卡 I/O**：这是插卡即重启的已知根因。
- `OSDOFF` 默认 0，不安装任何东西。
- 同镜像 + 同 CFG 的软关机重启不再重跑 entry（静默常驻语义）；换 `NOVALUTS.BIN` / S5L /
  `NOVAUI.CFG` 需同时改 CFG 或拔电池。
- 门禁：静态 562/0、pages 198/0、navv5 114/0、A3 71/0、FDL 55/0、edit 19/0、store 37/0、
  order 28/0、quiet 19/0、gate 37/0、FHOOK 20/0、novahold 非像素 2/2；完整构建 EXIT=0。
- 闸门相关：`docs/analysis/navv28-resident-payload.md`；
  白屏守卫与 UI：`docs/analysis/luminol-ui.md`。
