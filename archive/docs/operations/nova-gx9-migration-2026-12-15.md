# 迁移到 nova-gx9 基座（GX9 / FW v1.5）

> 状态：**已完成（2026-12-15 深夜）**：NOVA GX9 v12.0 真机菜单出现，功能测试无 bug。
> 记录：[`out/hwlogs/20261215-nova-gx9-migration/`](../../../out/hwlogs/20261215-nova-gx9-migration)。

> 2026-12-15 · 用户决定：**直接采用 `xwx-maker/nova` 的 `nova-gx9` 分支（NOVA GX9 v12.0）**，
> 然后在其上再做我们的 LUT 浮窗。本文是可执行清单；来源 README 见
> [`../analysis/nova-gx9.md`](../../../docs/analysis/nova-gx9.md)。
>
> **底包来源核对（2026-12-15）**：引导层（`GX9__V15.bin`、`gx9_setpolicy.py`、`NOVALUTS.BIN`）
> 与 `hoangphi01/novax9` v0.1.0 release 同名资产逐字节同 hash；应用层（`GX9LDR.BIN` 源码、
> `NOVAUI.BIN`）来自 `xwx-maker/nova` `nova-gx9` v12.0。逐项 hash 见
> [`../analysis/nova-gx9.md`](../../../docs/analysis/nova-gx9.md) §3.1。

## 0. 现状 vs 目标

| 项 | 现在（我们的开发基线） | nova-gx9 v12.0 |
|---|---|---|
| flash 固件 | `GX9_minimal_v154_signed`（`0x0154`；卡钩子 `0x8407D030` + stub `0x03E9F000`；公钥块官方） | 修改版持久化引导固件 `GX9__V15.bin`（sha256 `e74d9bc9…`；源自 `hoangphi01/novax9` v0.1.0，同 hash） |
| 卡加载 | 卡钩子 → `0x00A13000`（自搬运到 VMA） | `hoangphi01/novax9` loader @ `0x047e0000` → `0x04758000`，12 B GXLD 头 |
| EEPROM | 工厂 `policy=0`（`GX9F.TXT` 见 `out/eep_dump/`，与官方零差异） | 需 `policy=0x0001`（`gx9_setpolicy.py`，1 字节） |
| 卡文件 | 我们的 navv* 载荷 / CFG / LUT | `GX9LDR.BIN` + `NOVAUI.BIN` + `NOVALUTS.BIN`（`out/card-nova-gx9-v12/`） |

要求：`DC-GX9 / GX7 Mark III`、`MC282`、官方底包 v1.5（`0x0151`）。我们这台匹配。
**当前 flash 不是官方原样**（nv154 项目固件，有卡钩子）；建议先回官方 v1.5 再照 nova 的“情况 B”走
（`firmware/GX9__V15.bin`，sha256 `c08354c9…`；回原厂见 `flash.md` §4.3；刷回官方后公钥恢复官方）。

## 1. 已备齐的本地文件（`out/` 下，gitignored）

| 文件 | sha256 | 用途 |
|---|---|---|
| `out/packages/nova-gx9/GX9__V15.bin` | `e74d9bc9…`（102,538,240 B） | 刷一次修改版引导固件 |
| `out/card-nova-gx9-v12/GX9LDR.BIN` | `e3e71b60…`（105,868 B） | 运行时主程序（放卡根） |
| `out/card-nova-gx9-v12/NOVAUI.BIN` | `209808f1…`（321,924 B） | UI 资源 |
| `out/card-nova-gx9-v12/NOVALUTS.BIN` | `bd14acf9…`（721,120 B） | LUT 资源 |
| `out/eep_dump/GX9F.TXT` | （12-06 ROM BACKUP 原厂备份） | EEPROM 原厂母版 |
| `out/eep_dump/GX9F_policy1.txt` | 由 12-06 备份 `--emit-edited` 生成，已验证 | **候选**解锁版（policy `0xc00d` 0x0000→0x0001） |
| `$TMPDIR/gx9_setpolicy.py` | `0b182759…` | 他们的解锁脚本（可复制到 `tools/`） |

> ⚠ 保险起见：迁移前用相机**重新** `ROM BACKUP DSC→SD` 一份新的 `GX9F/A/U.TXT` 并永久备份；
> 再用**这次新 dump** 重新 `gx9_setpolicy.py --emit-edited`（不要用旧候选直接写）。

## 2. 步骤（nova-gx9 README “情况 B” + 我们的 ops 纪律）

### Step A · 回官方 v1.5（建议）—— 版本闸门与回滚包

- 现状 flash：`GX9_minimal_v154_signed`（`0x0154`；官方 program + `0x8407D030` 钩子 +
  `0x03E9F000` stub；公钥官方；EEPROM policy `0x0000`）。
- 版本闸门：updater 要「包头版本 > 当前程序版本」（12-11 实测：官方 `0x0151` 包 < 机身 `0x0154` 被拒）。
  - 官方原包 `firmware/GX9__V15.bin`（`0x0151`）刷不动。
  - `out/packages/GX9_official_v175_pver.bin`（`0x0175`）能刷回官方 program，但会把版本抬到
    `0x0175`，**挡住后面的 nova `GX9__V15.bin`（`0x0160`，Ver 1.6）** → 不要再拿它上 nova。
- 用现造的 **`out/packages/GX9_official_v155_pver.bin`**（`0x0155`，官方 program 原样、pkgdiff
  0 字节差异，项目签名；sha256 `23001222d430…`，验签/CRC 通过）：`0x0154 < 0x0155 < 0x0160`，
  刷完 program 回官方、之后 nova 的 1.6 包仍能过闸门。
- 步骤（12-11 验证过：service mode 写项目公钥进 RAM → 回放刷包）：
  1. 卡根只放 `GX9_official_v155_pver.bin` → 改名 `GX9__V15.bin`；删卡根其它 `.bin`/`.upd`。
  2. 关机拔电池 ≥10 s；按住 `AF/AE LOCK + PLAYBACK + →` 开机；USB 连电脑（`04DA:2370`）。
  3. `cd usb`；`py gx9_pubkey.py --inspect`（期望 official）→ `py gx9_pubkey.py --apply`
     （读回一致）；**不关机直接拔 USB**。
  4. 插卡 → 按 `PLAYBACK` → 弹更新确认 → 按「是」→ 约 25% 如弹「请关闭相机然后重新打开」
     照做重启 → 等跑完（约 3 分钟，满电，别断电/开卡仓）。
  5. 关机取卡，删掉卡上 `GX9__V15.bin`。
  6. 只读核对（service mode + `py out/incident-2026-12-11/diag_hook.py`）：
     `0x8407CF9A=40 f1 55 fa`、`0x8407D030=ff f7 5d fc`、`0x84758000=全 FF`、`0x03E9F000=官方`、
     `0x83F60000=51 01 51 01`、公钥 `5457292f…` → 官方 1.5、菜单版本显示 1.5。
- 回滚这一步**不写 EEPROM**（policy 仍是 `0x0000`）。

### Step B · service mode 备份 EEPROM
1. 关机，插卡，顶部模式转盘到 `P`；**同时按住 `→ + PLAYBACK + AF/AE LOCK`** 开机，松开后再同时
   按 `AF/AE LOCK + MENU/SET + ←` 进工程菜单。
2. `ROM BACKUP → DSC→SD`：卡根生成 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`。
3. 关机取卡，把这 3 个文件复制到电脑永久备份（母版）。

### Step C · 解锁 policy（1 字节）
```bash
python gx9_setpolicy.py --verify       你的备份/GX9F.TXT        # 期望 policy 0x0000
python gx9_setpolicy.py --emit-edited  你的备份/GX9F.TXT  GX9F_policy1.txt
python gx9_setpolicy.py --verify       GX9F_policy1.txt        # 期望 policy 0x0001
python gx9_setpolicy.py --locate-policy GX9F_policy1.txt       # 确认显示 0x01
```
把 `GX9F_policy1.txt` 改名 `GX9F.TXT` 覆盖到卡根（`GX9A/GX9U` 可删）。

### Step D · 写回 EEPROM
插回 GX9 → 同 Step B 进工程菜单 → `ROM BACKUP → SD→DSC`（⚠ 会写 EEPROM；按 README 原文操作；
我们 12-06 的 `SDALL→DSC(FORCE)` 记录是「三键入口失效，官方回放路径不受影响」）→ 完成后关机取卡，
删除卡根 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`（电脑母版永久保留）。

> ⚠ 卡根**三件套必须齐全**：`GX9F.TXT`（解锁版）+ `GX9A.TXT` + `GX9U.TXT`。只放 `GX9F.TXT`
> 会弹「**读取错误请检查此卡**」（2026-12-15 实测；`SD→DSC` 读三件套）。
> `GX9A.TXT` 与当前 `eep_adj` 逐字一致；`GX9U.TXT` 12-06 版与当前 `eep_ow_a` 差 127/65536 字（运行时字段）。

### Step E · 刷修改版引导固件 `GX9__V15.bin`（仅一次）
1. Releases 下载 / 用本地 `out/packages/nova-gx9/GX9__V15.bin`，核对 sha256 `e74d9bc9…`；
2. 复制到卡根，文件名必须是 `GX9__V15.bin`（**两道下划线**）；
3. **关机、满电插卡，按住 `回放键 ▶` 不放再拨电源开关开机** → 屏幕弹出 `Ver. 1.6` 更新 →
   确认，等 2 分钟（不能断电/拔卡/按键），完成后自动重启（菜单里仍显示 1.5，正常）；
4. 关机取卡，**立刻删掉卡上 `GX9__V15.bin`**。

### Step F · SD 卡运行时文件 + 冷启动
1. 卡根放：`GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`（= `out/card-nova-gx9-v12/` 的内容；
   **清掉卡上我们旧的** `NOVAUI.CFG`、`NOVAUI.LUT`、`NOVAHOLD.CFG`、`NOVAHOLD.LOG`、`NOVADBG.TXT`、
   `NOVALANG.BIN`、`NOVALUTS.BIN`(我们的) 等——同名 `GX9LDR.BIN`/`NOVALUTS.BIN` 会被覆盖）；
2. 卡插回相机，**拔掉电池等 ≥ 30 秒**再装回，开机；
3. 进入取景画面约 1 秒后，**长按 `MENU/SET` ≥ 0.5 秒** → 进入 NOVA GX9 v12.0。

## 3. 验证 / 回滚 / 保护

- 拔卡（或开机按住 `DISP` 1 秒）= 100% 原厂 GX9；3 次启动崩塌自动熔断（卡上 `GX9BOOT.RUN`）。
- 彻底回滚：原厂母版 `GX9F.TXT` 写回（`ROM BACKUP → SD→DSC`）+ 刷回官方 v1.5。
- 严禁跨机型（MC282 / 0x0151 硬编码校验）；不碰 EEPROM 校准区。

## 4. 之后：在 nova-gx9 上做我们的 LUT 浮窗

- 基座代码：`gx9-studio/src/`（`gx9_ldr.c`、`gx9_ui.c`、`gx9_hud.c`、`gx9_ovl.c`、`gx9_post.c`、
  `gx9_grade.c`、`gx9_isp.c`、`gx9_grain.c`）——C，链接 `0x04758000`，image ≤ 224 KiB、
  `__bss_end ≤ 0x047df000`。
- 我们现有的浮窗参考：`port/gx9/navv4/nav_float.c` 等（8 行 × 34 px、FGLASS、10% 强度档、
  长按连续、Fn2 退出）。
- 待做：读 nova-gx9 的绘制/钩子模型（`gx9_ldr.c` 的 hook 安装、`gx9_hud.c`/`gx9_post.c` 的
  overlay 通道）→ 设计把浮窗接到它的渲染/输入路径；注意 224 KiB 上限与 BSS 余量（v12 实测余 10,336 B 距 `0x047e0000` / 6,240 B 距 `0x047df000`）。
