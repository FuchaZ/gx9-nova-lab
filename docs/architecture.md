# 架构：固件、加载链与卡载荷

> 状态：**现行**（2026-12-15 修订：迁移 nova-gx9 后更新）。本文只描述结构；当前值见
> [`status.md`](status.md)，地址的字节级证据见 [`analysis/addresses.md`](analysis/addresses.md)。
> 旧 navv 路线（`0x0154` 固件 + `0x8407D030` 卡钩子 + `0x00A13000` 载荷）已归档，见 §8。

## 1. 三层结构（现行：nova-gx9 基座）

```
┌─────────────────────────────────────────────────────────────┐
│ 相机固件（flash，一次性刷入）                                  │
│  官方 GX9 1.5 明文 → nova-gx9 持久化引导固件 GX9__V15.bin    │
│  包头 0x0160 / Ver 1.6（e74d9bc9…；源自 hoangphi01/novax9）    │
│  EEPROM policy 0x0001（gx9_setpolicy.py 解锁 1 字节）         │
├─────────────────────────────────────────────────────────────┤
│ 加载链（loader @ 0x047e0000，352 B）                          │
│  读 A:\GX9LDR.BIN → RAM 0x04758000                            │
│  校验 12 B GXLD 头 { "GXLD", file_size, entry_offset }        │
│  跳 0x04758000 + entry_offset（0x0475800c | 1，Thumb）         │
│  无自搬运、无 boot.S；每次冷启动直载                            │
├─────────────────────────────────────────────────────────────┤
│ 卡载荷（RAM only；固定链接 0x04758000）                        │
│  gx9-studio：gx9_ldr.c / gx9_ui.c / gx9_hud.c / gx9_float.c …  │
│  GX9_HUD_SITE 0x047f9e0c（eglSwapBuffers 内 present 前）       │
│  → gx9_hud_before() 写 incoming OSD0/OSD1（0xRRGGBBAA + α）    │
│  资源：NOVAUI.BIN / LUTS/ / GX9CFG.BIN（NOVALUTS.BIN legacy）      │
└─────────────────────────────────────────────────────────────┘
```

载荷**只改 RAM，不改固件**；拔卡或开机按住 `DISP` 1 秒 = 100% 原厂 GX9；卡上 `GX9BOOT.RUN`
3 次启动崩塌自动熔断（见 [`operations/nova-gx9-migration.md`](operations/nova-gx9-migration.md) §3）。
需要持久化的只有 SD 卡根目录的配置与数据文件（`GX9CFG.BIN`）。

## 2. 加载链（现行）

| 阶段 | 位置 | 行为 |
|---|---|---|
| 官方底包 | `firmware/GX9__V15.bin` | 官方 1.5（`c08354c9…`）；解密后逐组件验 SHA-256 |
| EEPROM policy | `GX9F.TXT`（`ROM BACKUP` 导出） | `gx9_setpolicy.py` 把 `0xc00d` policy word 1 字节改 `0x0000→0x0001`；卡根三件套 `GX9F/GX9A/GX9U.TXT` 齐全才可 `SD→DSC` 写回（2026-12-15 实测） |
| 引导固件 | `GX9__V15.bin`（Ver 1.6 / `0x0160`，`e74d9bc9…`） | 按住回放键 ▶ 开机触发更新（约 2 分钟）；菜单版本仍显示 1.5；与 `hoangphi01/novax9` v0.1.0 同名资产**逐字节同 hash** |
| loader | `0x047e0000`（352 B） | 读 `A:\GX9LDR.BIN` → `0x04758000`；校验 12 B `GXLD` 头；跳 `0x0475800c | 1`（Thumb） |
| 卡载荷 | `GX9LDR.BIN`（固定链接 `0x04758000`） | `novax9_entry.S` → `gx9_ldr.c` 主循环；**无自搬运** |
| 资源 | 卡根 `NOVAUI.BIN` / `LUTS/` | UI 资源与字体 / SD LUT 文件（`1..64.S5L`，含自带 56 条；`.cube` 与 `NOVALUTS.BIN` 仅无 S5L 文件时回退） |
| 持久化 | `GX9CFG.BIN` | 运行时写卡（`gx_cfg_dirty` debounce 自动存） |

关键约束：

- `__image_end - __image_start ≤ 0x38000`（224 KiB）；`__bss_end ≤ 0x047df000`（不碰 loader
  `0x047e0000` 与 postboot1 `0x047f0000`）。v12.0 基线距 `0x047df000` 6,240 B；加 LUT 浮窗 v2 后
  `__bss_end=0x047ded68`（余 664 B）；2026-12-15 统一 S5L 模型（`MAX_LUTS 64`、`g_cube_paths` 64 槽）后
  `__bss_end=0x047de3a8`（**余 3,160 B**），后续加功能仍要重新评估预算。
- 显示钩子里**不做卡 I/O**；0 VFP/NEON（`-mfloat-abi=soft`）。
- 冷启动：换 `GX9LDR.BIN` / `NOVAUI.BIN` 后必须拔电池约 30 s（电源开关不断 DRAM 供电）；
  进 NOVA 菜单长按 `MENU/SET` ≥ 0.5 s。

## 3. 载荷模块（现行 `gx9-studio/src/`）

代码在 worktree `../gx9-nova-gx9`（分支 `feat/lut-float` = `nova/nova-gx9` @ `f99a3c0`
+ `a01ebb8` + `5570fce` + `3365315` 统一 S5L LUT）：

| 层 | 文件 | 职责 |
|---|---|---|
| 入口 / 链接 | `novax9_entry.S`、`novax9_ldr.ld`、`gx9_tramp.S`、`gx9_ldr.c` | 12 B GXLD 头、入口、钩子 trampoline、主循环（`gx9_ldr_step` 20 ms）、键扫描（`gx9_key_after` 100 Hz） |
| UI / HUD | `gx9_ui.c`、`gx9_hud.c`、`gx9_ovl.c`、`gx9_font.h` | 全屏菜单、3:2 custom HUD、OSD 叠加（`gx9_hud_before`）、字体（`NOVAUI.BIN`） |
| 调色 / LUT | `gx9_cube.c`、`gx9_s5l.c/.h`、`gx9_grade.c`、`gx9_isp.c`、`gx9_post.c`、`gx9_grain.c`、`gx9_shelf.c` | `.cube` / S5L LUT 解析与子集、LUT 应用、色调曝光白平衡、后处理、颗粒、片架 |
| LUT 浮窗（我们的增量） | `gx9_float.c/.h` + `gx9_ldr.c` 接入 | 8 行 × 34 px 玻璃卡片（alpha 148）、长按 AF/AE 唤起、选择即生效、±10% 强度、Fn2/DEL/Q.MENU 退出、SET 应用并收起（v2 真机通过） |
| 构建 / 测试 | `build.sh`、`tools/verify_gxld.py`、`tools/test_float.c`、`tools/test_host.c`、`tools/sim_ui.c` | ARMv7-A Zero-FPU 构建、GXLD 头 / 内存 / 零 FPU 校验、host 测试与模拟器 |

> 构建与验证见 [`operations/build.md`](operations/build.md)（§1–§3 现行；旧 navv 构建见 §4 历史）；
> 浮窗接入点与证据见 [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)。

## 4. 目录职责

| 目录 | 职责 | 是否入库 |
|---|---|---|
| `docs/` | 全部现行文档（唯一入口 `docs/README.md`） | ✅ |
| `tools/` | 固件解包、造包、验签、审计、LUT 打包 | ✅ |
| `port/gx9/` | **旧 navv 路线**载荷源码（`navv4/` 为旧基线，2026-12-15 归档；`navv2/3/…` 只读输入与回归） | ✅ |
| `../gx9-nova-gx9/` | **现行代码 worktree**（分支 `feat/lut-float`，共享本仓库 `.git`）：`gx9-studio/` | 独立分支 |
| `usb/` | service mode 工具（会连相机，慎用） | ✅ |
| `patches/` | 从参考实现迁入前的历史补丁集（`0001..0028`） | ✅ |
| `p1-touch/`、`p2/` | 触摸/按键探针与回归 | ✅ |
| `out/` | 卡包、真机日志、实验产物（大二进制不入库） | 部分 |
| `archive/` | 历史过程、已闭环事故、旧文档 | ✅ |
| `repo/` | 旧上游 NOVA 残留快照（仅 `developer/tools/`；完整对照用 `.nova-src/`） | ❌ 本地只读 |
| `.nova-src/` | `frxncyyy/nova` 克隆（只读，`a9cc1b0`） | ❌ |
| `firmware/` | 官方固件包（102.5 MiB，SHA-256 锚定） | ❌ |

## 5. 构建与产物

**现行（nova-gx9，worktree `../gx9-nova-gx9/gx9-studio`）**

- 构建：在 `gx9-studio/` 运行 `./build.sh`（`arm-none-eabi-gcc`；缺本地 toolchain 时回退 PATH；
  `-mcpu=cortex-a7 -mthumb -mfloat-abi=soft`）→ `out/GX9LDR.BIN`；末尾自动跑
  `tools/verify_gxld.py`（GXLD 头 / 内存上限 / 零 FPU）。
- host 测试：`tools/test_float.c`、`tools/test_host.c`（含合成 S5L 17³/33³、标题、坏 magic/CRC/短读用例；均 PASS）。
- 当前产物（2026-12-15 统一 S5L 构建，真机复测通过）：`GX9LDR.BIN` 113,404 B / `1c1fb91e…`；
  `__image=0x04758000..0x04773afc`，`__bss=0x04773afc..0x047de3a8`（距 `0x047df000` 余 3,160 B）。
  已验证上机 v2：112,176 B / `8448c9ae…`（`__bss_end=0x047ded68`，余 664 B）。
- 卡根：`GX9LDR.BIN` + `NOVAUI.BIN` + `LUTS/1..56.S5L`（自带 56 条 S5L，总数上限 64）+ `GX9CFG.BIN`；
  `NOVALUTS.BIN` 仅作无 S5L 文件时的旧版回退（当前已从卡根移入备份）。

**历史（旧 navv 路线，已归档）**

- 构建脚本 `port/gx9/navv4/build_navv4_local.sh`（`FAST=1` 约 32 s；出卡前跑全量）；
  产物 `out/GX9LDR_NAVV4.BIN`（带 `GX9S` trailer）；卡根最少
  `GX9LDR.BIN` + `NOVALANG.BIN` + `NOVAHOLD.CFG`。说明保留在
  [`operations/build.md`](operations/build.md) 与 [`operations/card.md`](operations/card.md)。

## 6. 运行时数据流（现行）

```
SD 卡根（nova-gx9）
  GX9LDR.BIN      主程序（12 B GXLD 头 + 固定链接 0x04758000；统一 S5L 构建 113,404 B，真机复测通过）
  NOVAUI.BIN      UI 资源 / 字体（321,924 B）
  LUTS/           1..64.S5L（总数上限 64；自带 1..56.S5L）/ .CUB 回退；卡根 CUSTOM1..8.S5L / .CUB
  GX9CFG.BIN      运行时持久配置（gx_cfg_dirty debounce 自动存；格式保持 96 recipes 兼容）
  NOVALUTS.BIN    旧 NLUT 包（仅无 S5L/CUB 文件时回退；当前卡已移入备份）
        │
        ▼
loader 0x047e0000 → 0x04758000（GXLD 校验）→ entry
        │
        ├─ gx9_hud_before()（GX9_HUD_SITE 0x047f9e0c，present 前）：
        │    custom HUD 带内叠加 / stock Live View 卡片矩形局部 blit
        ├─ gx9_key_after()（100 Hz 键扫描）+ gx9_ldr_step()（20 ms）：
        │    长按 AF/AE 唤起浮窗、方向键/拨盘队列、SET/退出
        ├─ LUT：gx9_apply_lut_slot / gx9_step_film / g_cur_rec.strength（±10）
        │        + gx9_mark_recipe_edited / gx9_sync_isp_state
        └─ 全屏 UI：g_ldr.open（长按 MENU/SET ≥ 0.5 s）
```

## 7. 安全边界

- **可读**：`0x80000000..0x84800000`、`0x90000000..0x94000000`；
- **绝对不读**：`0x40000000`、`0x70000000..0x80000000`（会冻结相机）；
- **绝不写**：`0x0F000000+`（NAND/字体区）、`0x8405056C` 函数入口、`0x841BAFC0`、
  `0x8407CF9A`、`0x83F79020`、EEPROM 校准区；
- **现行回滚**：拔卡 / 开机按住 `DISP` 1 秒 = 原厂；彻底回滚 = 原厂母版 `GX9F.TXT` 写回
  （`ROM BACKUP → SD→DSC`）+ 刷回官方 v1.5，见
  [`operations/nova-gx9-migration.md`](operations/nova-gx9-migration.md) §3；
- **刷机风险**：三键在 program 已死时无效；唯一可靠救回是 `PLAYBACK + Q.MENU` + 回滚包，
  详见 [`operations/rescue.md`](operations/rescue.md)。

## 8. 历史附录：旧 navv 路线（已归档，2026-12-15）

2026-12-15 迁到 nova-gx9 之前的三层模型（仅供理解历史文档与 `port/gx9/` 源码）：

```
相机固件：官方 GX9 1.5 → 项目最小改动 0x0154（0x8407D030 卡钩子 + 0x03E9F000 152 B stub）
加载链：  介质写事件（type 0/2）触发 → loader 0x00A13000 读 a:\GX9LDR.BIN（GX9S trailer）→ entry
卡载荷：  navv4（entry → gate → install；keyhook / keyfilter / OSDOFF / LUT apply / FHOOK；
          A 路线浮窗、OpenVG B 路线）
数据流：  GX9LDR.BIN + NOVALANG.BIN + NOVAHOLD.CFG（QUIET / LUTAPPLY / FLOAT / WAKEKEY …）
          + NOVALUTS.BIN + LUT00..03.S5L + NOVAUI.CFG / NOVAUI.LUT
```

- 归档原因：O18（Wi-Fi 连接卡死/自动重启，payload 运行区 `0x00A13000` 在 Wi-Fi 启动后不可安全执行）；
  O19（自搬运 + LUT 文件 → 开机未按键即重启，未解）。
- 证据：[`analysis/o18-payload-region.md`](analysis/o18-payload-region.md)、
  [`analysis/lut-boot-reboot-2026-12-15.md`](analysis/lut-boot-reboot-2026-12-15.md)、
  [`status.md`](status.md) §2 历史段。

## 9. 延伸阅读

- 地址与字节：[`analysis/addresses.md`](analysis/addresses.md)
- 现行基座与底包：[`analysis/nova-gx9.md`](analysis/nova-gx9.md) ·
  [`operations/nova-gx9-migration.md`](operations/nova-gx9-migration.md)
- LUT 浮窗：[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)
- Luminol / OpenVG / FDL：[`analysis/luminol.md`](analysis/luminol.md) ·
  [`analysis/openvg-addresses.md`](analysis/openvg-addresses.md) · [`analysis/fdl.md`](analysis/fdl.md)
- 门禁与构建：[`operations/build.md`](operations/build.md)
- 变更时间线：[`../CHANGELOG.md`](../CHANGELOG.md)
