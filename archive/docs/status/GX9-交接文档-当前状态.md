# GX9 · NOVA 移植交接文档

> 给接手工作的会话：读完这一份就能开工。
> 2026-12-06 ～ 12-08 的完整历史原文已归档到
> [`../../archive/handoff-legacy-2026-12-06.md`](../../handoff-legacy-2026-12-06.md)。

---

> ⚠️ **2026-12-14 指针**：本文件的“当前状态”停在 12-12 凌晨。**现行状态**以
> [`README.md`](../../README.md) §2、[`../PROJECT-MAP.md`](../../../docs/project-map.md) §4 与三篇总览为准：
> - 卡上是 `09e691bd…`（256,336 B：A 路线 LUT 浮窗真机可用 + 10% 强度档）+ `NOVALANG d9b59638…` + `NOVALUTS.BIN d036450f…`（8 条）+ `LUT00..03.S5L`；
> - 仓库镜像同为 `09e691bd…`（256,336 B；含 A2/FHOOK/FDLPROBE，默认全关）；
> - 2026-12-14：页面测试债清零（pages 198/0、navv5 114/0），A3 几何与 FDL 草案 host 通过；完整构建 EXIT=0；
> - 路线总览：[`../analysis/Luminol移植-总览-2026-12-14.md`](../../../docs/analysis/luminol.md)、
>   [`../analysis/OpenVG路线-总览-2026-12-14.md`](../../../docs/analysis/openvg.md)、
>   [`../analysis/LUT浮窗-总览-2026-12-14.md`](../../../docs/analysis/lut-float.md)。
> 本文件保留作交接背景，不再逐日更新。

## 1. 当前状态（2026-12-12 凌晨）

| 项 | 值 |
|---|---|
| flash | `GX9_minimal_v154_signed`（`0x0154`，`669ca9d4…`）：`0x8407D030 = 21f6e6ff`（卡钩子）+ `0x03E9F000` 152 B stub |
| 无事故 hook | `0x8407CF9A = 40f155fa`、`0x84758000` 全 FF、`0x83F79020 = 3cf2ccfe` |
| 公钥 | 官方（`0x84622BAA = 5457292f…`）；policy `0x0000` |
| 卡载荷 | **`f6efe704…`**（234,352 B：pix_guard 修复 + 统一释放回读 + LUT 强度 + 首页语言行一项）+ `NOVALANG ff9575e7…`（62,256 B，`Chinese = 中文` + `LUT strength`）+ GR-HI |
| 真机 | 上一张 `c810662e`：菜单呼出/隐藏 ✅、**AF/AE 重开 ✅（前四步正常）**、**首页语言行只剩「中文」✅**；当前 `f6efe704` 离线全过、**未上机**（LUT 强度 0/25/50/75/100、统一释放 `rbad=`）；**菜单内重启：第一次正常（`SETTLE=10s`），第二次白屏、OSD 正常、回放也白屏 ⚠️（§55–§56）** |
| 触发 | `0x8407D030` 只在媒体 type 0/2 → **插卡后拍照一张**才出菜单（落点行为，非失败） |

已关闭的事故：hookmsg（`0x8407CF9A`）插卡必崩 → 已救回 → 已恢复基线。
复盘见 [`../rescue/POSTMORTEM-2026-12-11.md`](../../../docs/operations/postmortem-2026-12-11.md)。

---

## 2. 必读文档

| 顺序 | 文档 | 为什么 |
|---|---|---|
| 1 | [`../../README.md`](../../README.md) | 项目是什么、当前状态 |
| 2 | [`../../PROGRESS.md`](../../progress/PROGRESS-2026-12-14-full.md) | 事实版进度（§20–§21 最近） |
| 3 | [`../rescue/POSTMORTEM-2026-12-11.md`](../../../docs/operations/postmortem-2026-12-11.md) | 最近事故的完整复盘与决策树 |
| 4 | [`../analysis/GX9-地址表-v0.md`](../../../docs/analysis/addresses.md) | 所有地址的字节级证据 |
| 5 | [`../flash/RESTORE-DEV-ENV.md`](../../../docs/operations/restore-dev-env.md) | 从官方固件恢复开发基线 |

---

## 3. 工作区地图

```
README.md / PROGRESS.md     入口与事实进度
docs/                       分类文档（rescue / flash / analysis / status）
out/                        现行分析（历史已归档到 archive/analysis/）
out/card-*/                 真机卡包（本地，不入库）
tools/                      造包 / 验签 / 审计 / 反汇编
port/                       自制载荷源码
usb/                        service mode 工具（慎用）
archive/                    历史归档
.nova-src/                  上游 NOVA（本地，不入库）
```

---

## 4. 硬规则（绝对不要做）

| 禁止 | 原因 |
|---|---|
| 读 `0x40000000` | 冻结相机（MN103 基址） |
| 读 `0x70000000..0x80000000` | 冻结相机（外设寄存器区），已实测踩过 |
| 按 Fn1 + Fn2 开机 | 写 EEPROM 校准数据，产线治具专用 |
| `ROM BACKUP` → `SDALL→DSC(FORCE)` | ⛔ 永久关闭更新入口（2026-12-06 事故） |
| `ROM BACKUP` → `SDUSER→DSC` / `ADJFLAG` / `WBADJ` | 破坏校准数据 |
| hook `0x8407CF9A` | **已事故**：FS 未就绪，插卡必崩 |
| hook `0x83F79020` | 四条维护入口首条 `bl`，跑飞会断所有恢复通道 |
| 手算 PC 相对字面量 | 用 `python gx9_analyze.py lit 0xADDR`，不要手算（已错过一次） |

**service mode 要点**：`AF/AE LOCK + PLAYBACK + →`；约 4 分钟自动关机；
写公钥/policy 后**不关机直接拔线**，否则 RAM 复位。

**白名单**：只有 `0x80000000..0x84800000` 与 `0x90000000..0x94000000` 可读。

---

## 5. 用户偏好

- 要**完整 NOVA**，不是只做 LUT；GX9 已有功能跳过。
- 自己用，不需要再提许可证。
- 要**结论和下一步**，不要反复问「要不要做」。
- 说话直接，承认错误（项目已有多处旧结论被推翻，用户会质疑）。

---

## 6. 可复跑命令

```bash
python gx9_analyze.py dasm 0xADDR [N] [--follow]  # 反汇编
python gx9_analyze.py lit 0xADDR [N]              # PC 相对字面量解引用（★ 别手算）
python gx9_analyze.py x 0xADDR [LEN]              # 十六进制查看
python gx9_analyze.py hot [LO HI] [N]             # BL 目标热度
python gx9_analyze.py verify                      # 地址表复验
python tools/gx9_build.py selftest                # 造包链自检
python usb/gx9_pubkey.py --inspect                # 当前公钥（service mode）
python usb/gx9_postflash_check.py --send          # 刷后只读核对（service mode）
python usb/gx9_gate_diag.py --send                # 三键路径只读诊断（service mode）
```

---

## 7. 历史里程碑（索引）

| 日期 | 事件 | 文档 |
|---|---|---|
| 2026-12-06 | v6 黑屏事故与 `PLAYBACK + Q.MENU` 救回 | [`../../archive/v6-black-screen-2026-12-06/`](../../v6-black-screen-2026-12-06/) |
| 2026-12-08 | NOVA 中文菜单真机成功；`policy=1` + 不重启 | [`../flash/GX9-刷机成功记录-2026-12-08.md`](../flash/GX9-刷机成功记录-2026-12-08.md) |
| 2026-12-09 | LUT 页 + JPEG apply 闭环；SMP 修复 | `out/analysis-menu-lut-success-2026-12-09.md` |
| 2026-12-10 | N12 常驻键钩子（`reopen=4`）；安全闸门 | `out/card-n12-lut-2026-12-10/README.md` |
| 2026-12-11 上午 | hookmsg 事故（插卡必崩） | [`../rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md`](../rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md) |
| 2026-12-11 下午 | 救回官方；傍晚恢复开发基线 | [`../rescue/POSTMORTEM-2026-12-11.md`](../../../docs/operations/postmortem-2026-12-11.md) |
