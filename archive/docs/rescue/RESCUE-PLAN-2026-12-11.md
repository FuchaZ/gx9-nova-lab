# 2026-12-11 拯救方案矩阵（A–G）

> **状态：方案 A 已执行成功，事故已关闭。** 本文保留为**备选方案参考**：
> 记录每条路的前提、风险与验证情况，供将来同类故障选择。
> 事故经过与最终解法见 [`POSTMORTEM-2026-12-11.md`](../../../docs/operations/postmortem-2026-12-11.md)；
> 故障原始记录见 [`INCIDENT-2026-12-11-hookmsg-boot-loop.md`](INCIDENT-2026-12-11-hookmsg-boot-loop.md)。

## 0. 背景

插卡必崩、拔卡正常；根因是 `0x8407CF9A` 的读卡 hook 在媒体任务循环第一轮执行时
文件系统尚未就绪。固件本身没坏，只是多了一个"有卡就崩"的 hook。

---

## 1. 方案矩阵

| # | 方案 | 成功率 | 风险 | 前提 | 验证状态 |
|---|---|---|---|---|---|
| **A** | 三键 ↑ + 官方 `MC282.upd` + 回放刷高版本项目签名包 | 高 | 低 | 三键门放行 | ✅ **12-11 实机成功** |
| **B** | 三键 ↓（`0x510`，跳过版本比较）+ 同一官方包 | 中高 | 低 | 三键门放行 | ⚠️ 本机从未跑通 |
| **C** | `PLAYBACK + Q.MENU` + **全零签名**高版本包 | 中 | 中 | unsigned gate 放行 | ⚠️ 有卡 30% 先例 |
| **D** | service mode 写 **uncached 别名**让幂等门存活 | 中低 | 中 | 找到别名且写后存活 | ❌ 未验证 |
| **E** | service mode 下插卡诊断 | 诊断 | 低 | — | ✅ 已用于定位 |
| **F** | 换小容量 FAT16 / 原生 SD 卡（改挂载时序） | 低 | 低 | 有旧卡 | ❌ 未验证 |
| **G** | 官方售后 / 授权维修点整体重刷 flash | 高 | 低（送修） | — | 兜底 |

---

## 2. 各方案要点

### A · 三键 ↑ + 官方包（已验证成功）

- **原理**：三键读包让卡在 program 启动前挂载 → 媒体任务第一轮时 FS 已就绪 →
  崩溃前提消失；随后回放 updater 读高版本包完成刷入。
- **卡根**：官方原包 `c08354c9…` 改名 `MC282.upd` + 高版本项目签名包 `GX9__V15.bin`。
- **完整步骤**：[POSTMORTEM §5.1](../../../docs/operations/postmortem-2026-12-11.md#51-从插卡必崩救回官方)。

### B · 三键 ↓（强制降级）

- `0x510` 置 `0x85ECB958`，更新器跳过版本比较。
- **本机从未跑通**（用户确认）；只在 A 的版本比较被拒时才考虑。

### C · `PLAYBACK + Q.MENU` + 全零签名包

- 组合来源：dpreview「Hidden Service Menus」；12-06 黑屏救回用过。
- 全零签名包能弹确认（12-08 真机），但按「是」后有**卡 30%** 先例；
  旁路只有 `policy==1` 或 unsigned gate（`sig[0]==0 && [sl+0x68]!=0`）。
- 包：`out/packages/GX9_sigzero_official_v175.bin`（`a3b71575…`，官方 program + 版本字 0x75）。
- **不如 A 稳**：优先 A。

### D · service mode + uncached 幂等门

- 思路：写 `status[0x14]` 的 uncached 别名，让 hook 直接尾调、不读卡。
- 探测脚本：[`../../out/incident-2026-12-11/probe_uncached_alias.py`](../../../out/incident-2026-12-11/probe_uncached_alias.py)
  （只读写 RAM，不碰 flash）。
- **未验证**：别名未知；service mode 下插卡是否崩也未知（方案 E）。

### E · service mode 插卡诊断

- `04DA:2370` 下插卡：不崩 → service mode 不跑媒体任务，D 的前提成立。
- 已用于本轮定位"崩点在媒体任务 + 卡"。

### F · 卡时序实验

- 小容量 FAT16/FAT32、原生 SD、不同速度等级，改变挂载时序。
- 零风险，但成功率低；只作为 A/B 都失败后的补充。

### G · 官方售后（兜底）

- 需整体重刷 flash（program 区），不需要换主板。
- 材料：`firmware/GX9__V15.bin`（官方 1.5）、[`../../archive/GX9-送修说明.md`](../../GX9-送修说明.md)。
- **不要**自行拆机 + 编程器（分区表未完整解析、组件加密、无完整 flash 镜像）。

---

## 3. 风险与回退

| 操作 | 最坏结果 | 回退 |
|---|---|---|
| A/B 三键刷官方包 | 门不过 → 秒开机；刷写中断电 → 砖 | 拔卡开机；满电操作 |
| C 全零包 | 卡 30% / 不弹 | 拔电池；拔卡开机 |
| D uncached 写入 | 写错地址可能影响其他 RAM | 只写 `status` 区；断电复位 |
| E service mode 插卡 | 崩溃重启 | 拔卡 |
| F 换卡 | 无 | 换回原卡 |
| G 送修 | 费用 | — |

---

## 4. 相关文件

| 路径 | 内容 |
|---|---|
| [`POSTMORTEM-2026-12-11.md`](../../../docs/operations/postmortem-2026-12-11.md) | 复盘：时间线、根因、最终解法、决策树 |
| [`INCIDENT-2026-12-11-hookmsg-boot-loop.md`](INCIDENT-2026-12-11-hookmsg-boot-loop.md) | 原始事故记录（8 种失败手段） |
| [`SERVICE-MODE-FLASH-PROCEDURE.md`](../../../docs/operations/service-mode-flash.md) | service mode 刷机流程 |
| `firmware/GX9__V15.bin` | 官方 1.5 原包（`c08354c9…`） |
| `out/packages/GX9_official_v175_pver.bin` | 项目签名 + 官方 program + 版本 0x75 |
| `out/packages/GX9_sigzero_official_v175.bin` | 全零签名 + 官方 program + 版本 0x75 |
