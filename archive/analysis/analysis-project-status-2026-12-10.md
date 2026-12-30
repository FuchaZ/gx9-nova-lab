# GX9 项目状态汇总（2026-12-10 凌晨）

> **2026-12-10 晚间补记**：本文 §1–§4 写于凌晨（当时 SD 卡为 v4 `42da7011…`）。
> 之后：安全闸门 `1cda2a30…` 上机通过（§9）；N12 常驻键钩子上机通过（`reopen=4`）；
> 当前 SD 卡为 N12+LUT 组合卡 `88bac8f7…`（**待上机**）。最新状态以 README §2 /
> PROGRESS §10–§13 为准。
>
> 历史快照：**当时 <SD卡> 已恢复为已知正常卡 v4 `42da7011…`**（菜单 + LUT，Fn2 正常退出，无 AWAY）。
> 实验卡在 `out/card-away1-bad/`、`out/card-away2/`、`out/card-away3/`，不要日常用。

## 1. 已真机跑通

| 项 | 证据 |
|---|---|
| 菜单 11 页、输入隔离、LUT 页 | v4 卡；`page=10 pages=11`、`edits=1`、`composed=1` |
| LUT apply + JPEG | F2B2 / 2B3b / v4；`apwrite>0`、`apwflags=5/7`、JPEG 文件实际带 LUT |
| LUT 颜色修正 | `tools/cube2novaluts.py` Cb/Cr 交换两行；新表 `cef15d2a…`；`PANA4263` 木桌暖橙 |
| 菜单守卫 | alpha 阈值 90%→50%；v4 `pixres=0`、`pixt=0`、`pixa=1360`；菜单恢复 |
| GR-HI 黑白 LUT | 单表 `b80f55fa…`；`PANA4272` 高对比黑白（R=G=B） |
| SMP 跨核修补 | v6 `96fa6fc5…`：五条补丁路径 IRQ 锁 + `gx9_icache_sync_smp`；393 静态检查 0 失败 |
| AWAY auto-hide + AF/AE 呼出 | v7/v8：15 秒自动隐藏后 AF/AE 能唤回（用户确认） |
| Fn2 隐藏 / 隐藏 Fn2 彻底退出 | v8：`awayn=2`、`awake=1`、`awayf=758`、`awaydead=0` |

## 2. v8 结果与已知问题

v8 载荷 **223,348 B / `6beb341f…`**，卡包 `out/card-away3/`，日志
`out/hwlogs/20261210/AWAY8-6beb341f.NOVAHOLD.LOG`。

行为：

| 状态 | 按键 | 结果 |
|---|---|---|
| 可见菜单 | Fn2 / AF-AE | 隐藏（`blank_osd` 清 OSD 平面） |
| 隐藏 | AF/AE | 呼出（重画 + 重装 SWALLOW/OSD） |
| 隐藏 | Fn2 | 彻底退出（`unhook()` + 最终日志） |
| 隐藏 | 等 `AWAYMAX=120000` | 自动彻底退出 + 最终日志 |

**已知问题**：

1. **相机边缘信息显示丢失**：`blank_osd` 清的是整块 OSD 平面，菜单消失的同时相机自己的
   曝光/直方图等信息也被清掉；隐藏态没有相机 OSD 重绘。按“隐藏 Fn2”彻底退出后信息恢复。
2. **彻底退出后不能再呼出**：隐藏 Fn2 走 `unhook()`，交换钩子被移除，AF/AE 没有钩子可唤；
   这与“Fn2 退出后仍可呼出”的期望不符。
3. **结论**：要同时满足“不丢相机信息 + 退出后仍可呼出”，正确路线是**常驻按键钩子**
   （上游 NOVA 的 `key_after` 模型：钩子常驻、菜单开关只改状态），而不是继续改交换钩子/AWAY。

## 3. 其他未决

- **多表实时切换**：当前单表 GR-HI；`nav_lut_set()` 只改索引，`nav_lut_apply_prepare()` 只在
  安装时打包。2 表包 `out/NOVALUTS_2lut.bin`（GR-HI + PT400）已备，未上机。
- **`0x05` vs `0x07` 纯亮度判据**：GR-HI 黑白高对比看起来 luma 已生效，但严格判据（Y 反相、
  Cb/Cr 恒等）未做。
- **`apu1=0` 但 JPEG 有 LUT**：`apu1` 只统计 unit==1 的 apply 调用，不是 still/JPEG 判据；
  看 PC 上的 JPEG 文件。
- **签名缓存**：`apwsig == apsh0/1` 时固件会跳过重传；换表要换签名或拔电池。
- **SMP 跨核未直接证明**：`ACTLR.SMP` 是否置位、钩子是否在非安装核执行（MPIDR）未验证；
  FUNNEL/touch/OSD_APPLIER 半字对齐两次 store 之间仍有理论取指窗口。
- **navv10 / navv11**：navv10 三卡从未上机；navv11（navv10 + LUT）未开始；v4 守卫/SMP 修复
  尚未带进 navv11。
- **其他**：触摸后 AF 框复验、`0x8407D030` 刷写、camset、EEPROM 等仍按原计划待做。

## 4. 下一步（建议顺序）

1. **常驻按键钩子**（P0）：GX9 键扫描/发布站点常驻钩子 + 长按组合键 → 重新安装交换钩子并
   `compose()`；菜单关闭正常 `unhook()`，不再需要 `blank_osd`，相机信息显示不丢。
   → **已完成**：N12 于 2026-12-10 上机通过（`reopen=4`，PROGRESS §12）。
2. **多表实时切换**：2 表包上机；若菜单选择不改变画面，做双缓冲重打包 + 签名 serial。
3. **navv11**：navv10 + LUT apply + LUT 页 + v4 守卫/SMP 修复。
4. **`0x05`/`0x07` 纯亮度 LUT 对照**。
5. navv10 三卡、触摸 AF 框、`0x8407D030` 等。

## 5. 关键提交/证据

- 菜单源码（本地分支 `f2b-lut-apply-hook`）：`f047e30` SMP 修复、`eeb7c03` AWAY v7/v8；
  v6 `96fa6fc5…`、v8 `6beb341f…`。均未推上游。
- 本项目：`806731b`（SMP 文档）、`b2b9998`（AWAY 复盘）、`2f500f9`/`10b1ebe`（菜单+LUT 证据）。
- 日志：`out/hwlogs/20261209/MENU-LUT-OK-42da7011.NOVAHOLD.LOG`、
  `out/hwlogs/20261210/AWAY8-6beb341f.NOVAHOLD.LOG`。
- 照片：`PANA4272-GRHI-MENU-evidence.jpg`（黑白）；`PANA4263-LUT-FIX-evidence.jpg`（暖橙）。

---

## 6. 2026-12-10 补记：安全闸门已移植到本地 v8 分支

- 来源：兄弟项目 `navv15` 的 `fuse.c/h`、`idgate.c/h`、`payload_verify.c/h`、`payload_seal.py`。
- 新产物 `out/GX9LDR_NAVV4.BIN` **229,780 B / `bac6338b…`**（裸包 229,740 B + 40 B GX9S 尾；**首次上机被 IDGATE 以 `why=0x33` 拒绝，修正见 §8**）；
  卡包 `out/card-safety-gates-2026-12-10/`，功能仍是菜单 + GR-HI LUT。
- CFG 新键 `FUSE=1 / SAFE=1 / IDGATE=1`（默认全开）；拒绝码 `0x31` fuse、`0x32` safefile、
  `0x33` 版本、`0x34` 机型、`0x35` 站点、`0x36` loader；拒绝时 `stub=0`。
- 离线验证：静态 414/0、novahold 124/0、store 38/0、edit 406/0、pages 423/0、navv5 pages 167/0；
  GX9S 的坏 CRC/坏长度/多余字节/截尾四条路径均“无日志、无卡写、无补丁”。
- 当时仍**未上机**；后续 §8 修白名单、§9 已上机通过。FUSE 会写 64 B 卡状态，
  若要保持“只改 RAM”可 `FUSE=0`。


---

## 7. 2026-12-10 补记：LUT 静态收口

- `LUTFLAGS` 默认 0x07 / 0x05 可切；`LUTPROBE=1` 零写；多表重打包 + 签名 serial；`LUT3D_HOOK=1` 调用点钩默认关。
- 验证：check 426/0；edit 406/0；pages 423/0；navv5 167/0；LUT3D pack 39/0、hook 95/0；轴序 47/47；LUTPROBE 0 写。
- 主 BIN：`LUT3D_HOOK=0` 站点不动；`=1` 写 BL/跳板、释放恢复。
- 当时仍未上机：0x07/0x05 画面 A/B、LUTKEEP、多表 UI、hook 真机可写性。
  （后续：0x07 与 LUTKEEP 已由 §9 覆盖；0x05 A/B、多表 UI、LUT3D_HOOK 真机可写性仍未上机。）
- 早报：`out/lut-static-report-2026-12-10.md`。

---

## 8. 2026-12-10 上机：IDGATE 版本白名单缺口（why=0x33）

首版安全闸门卡（`bac6338b…`）上机后菜单/LUT 均未出现，读卡约 1–2 秒。卡根 `NOVAHOLD.LOG`
（相机写入）给出：

```
NOVA-GX9 NOVANAV-EDIT v1 gxld=0x0003816C seal=0 when=install verdict=REFUSE why=0x00000033
fuse=1 boot=1 fail=0 stage=0 refuse=idgate cfg=31 cfgfile=1 ... stub=0 cleaned=0
```

**不是卡根依赖被清理**：五件套齐全且 hash 与卡包一致；`seal=0` 也说明 GX9S 尾校验通过。
载荷确实运行了，是 `gate_eval()` 在 `install()` 前被 IDGATE 拒绝。

**根因**：`idgate_check()` 第 1 项读 `p_peek16(0x03F60002)`（`program+0xE0002`）。
本机刷入的 `out/card-flash-minimal/GX9__V15.bin` 在该处是 `51 01 53 01`，即 **0x0153**；
白名单只抄了兄弟项目的 `{0x0151, 0x0154}`。

解密对照（`program+0xE0000`）：

| 包 | 字节 | `0x03F60002` |
|---|---|---|
| 官方 1.51 | `51 01 51 01` | 0x0151 |
| GX9_minimal_v52 | `51 01 52 01` | 0x0152 |
| GX9__V15.bin（本机刷入） | `51 01 53 01` | **0x0153** |
| GX9_minimal_v54 | `51 01 54 01` | 0x0154 |

**修复**：`idgate.h` 增加 `IDG_FWVER_152/153`，`idgate.c` 接受 `0x0151..0x0154`；
重建产物 **229,776 B / `1cda2a30…`**（裸包 229,736 + 40 B GX9S，CRC `0x3ADF625C`）。
静态 426/0、novahold 回归、store、edit、pages、navv5、OSDOFF 全量 PASS；`NOVALANG.BIN`
重建后 hash 仍为 `72400a95…`。卡包与 SD 卡已换成修正版。

**教训**：从兄弟项目移植的常量白名单必须对照本机实际固件验证，不能假设同版本。

---

## 9. 2026-12-10 上机：安全闸门 + LUT 静态收口卡通过；Fn2 退出后不能呼出

日志：`out/hwlogs/20261210/SAFETY-GATES-1cda2a30.NOVAHOLD.LOG`
（同目录 `SAFETY-GATES-1cda2a30.GX9BOOT.RUN` 为 FUSE 状态备份）。

**闸门与安装**

| 字段 | 值 | 含义 |
|---|---|---|
| `seal` | 0 | GX9S 尾 CRC 通过 |
| `stage` / `fail` | 2 / 0 | FUSE READY、连续失败 0 |
| `fuse` / `boot` | 1 / 1 | FUSE 启用、开机路径 |
| `refuse` | `-` | 无拒绝（IDGATE 版本白名单已修） |
| `stub` / `kswinst` | 48 / 3 | 交换钩子 + 按键/OSD 钩子已装 |
| `composed` / `frames` | 1 / 116 | 菜单实际合成并运行 |

`GX9BOOT.RUN` 为 64 B：magic `GX9F`、stage=2、fail=0——FUSE 的正常终态。

**LUT**

`luton=1 lutsel=1 lutidx=0 lutflags=7`；`apcalls=295 apwrite=295 apwmode=7
apwflags=7 apu0=295 apu1=0`。用户确认菜单、LUT 页与拍照均符合预期。
这同时给出了 `LUTFLAGS=0x07` 的第一次真机证据（旧 `0x05` 的 A/B 仍未做）。

**已知问题复现：Fn2 退出后 AF/AE 不能再次呼出**

日志末态 `verdict=HOOKED-THEN-RELEASED`、`awayn=0 awake=0 awaydead=0`。
Fn2 走的是 `unhook()`：交换钩子被移除后没有常驻按键钩子，AF/AE LOCK 自然无法再唤回。
这不是本次闸门/LUT 改动引入的回归，而是状态汇总 §2 已知问题 #2 的复现；
本卡也没有启用 AWAY（`AWAY` 是 v8 的独立实验）。

**结论**：安全闸门、0x0153 白名单修复、`LUTFLAGS=0x07` 路径均通过真机。
下一步仍是 **P0 常驻按键钩子**（钩子常驻、菜单开关只改状态），不再沿 AWAY/交换钩子路线打补丁。
本轮到此收手，不改代码。
