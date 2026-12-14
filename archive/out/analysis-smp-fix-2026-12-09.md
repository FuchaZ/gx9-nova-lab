# SMP 跨核 I-cache 修复（2026-12-09 深夜）

> 依据：GitHub issue #1 新评论（angelevil-code）与本地审计。结论：GX9 是 Cortex-A7 四核
> SMP，`0x043269A0` 只失效本核；写代码站点/relay 后必须关中断 + 广播
> `DCCMVAC + ICIALLUIS + ICIALLU + BPIALLIS + BPIALL + DSB + ISB`。

## 1. 审计结果

| 路径 | 修复前 | 修复后 |
|---|---|---|
| swap hook（stub 104 B / FUNNEL 4 B） | `dcache_clean + icache_invalidate_all`（本核），无 IRQ 锁 | `irq_lock` + `gx9_icache_sync_smp` |
| mute（key 站点 / touch 两 word） | 本核失效，无 IRQ 锁 | IRQ 锁 + 广播 |
| osd_off（stubv / applier） | 本核失效，无 IRQ 锁 | IRQ 锁 + 广播 |
| LUT apply（site / relay 12 B） | 广播，但无 IRQ 锁 | 广播 + IRQ 锁 |
| UI hook（site / relay 12 B） | 广播，但无 IRQ 锁 | 广播 + IRQ 锁 |

- 修复涉及 `navanav.c`、`keyswallow.c`、`osd_off.c`、`nav_lut_img.c`、`native_gx9.c`。
- 共 **19 处 `gx9_icache_sync_smp`**、**19 处 `irq_lock`**；五个文件里已无本核
  `icache_invalidate_all` 的代码补丁路径。
- `check_navv4.py` 的旧断言（必须能到达 `0x043269A0`）改为断言 `gx9_icache_sync_smp`
  已链接（Thumb）；393 项静态检查全过。

## 2. 构建与测试卡

| 项 | 值 |
|---|---|
| 载荷 | **223,260 B / `96fa6fc53ac6d8612f53c9bfaa59dbdb706e2708093052127d91989fa95ad820`** |
| 卡包 | `out/card-smp1/`，已写入 <SD卡> |
| CFG | v4 已知正常配置：`LUTAPPLY=2 / LUTKEEP=1 / LUTSEL=1`（GR-HI 单表），无 AWAY |
| 预期 | 行为与 v4 一致：菜单出现、LUT 页可选、Fn2 正常退出；反复插卡/开关机不崩 |

## 3. 真机行为（v8 包含 v6）

- v8 AWAY 卡 `6beb341f…` 包含 v6 的全部 SMP 修复；真机菜单 + LUT 页 + 拍照 + Fn2 正常，
  `composed=1`、`pixres=0`，没有因 SMP 改动出现掉电/死机。
- 这只是“行为不变”的证据，不代表跨核失效已经实测证明。

## 4. 还没验证的

- 跨核的实际执行：需要用 UI N1（`UIHOOK=1`）或 MPIDR 日志证明钩子在非安装核上运行；
- `ACTLR.SMP` 是否置位（`ICIALLUIS` 才广播）；只能在目标上读 ACTLR 验证；
- FUNNEL / touch / OSD_APPLIER 都是半字对齐 4 字节补丁，两次 store 之间仍有理论取指窗口；
  当前靠 IRQ 锁 + 广播 + 顺序（先 relay/stub，后站点）缓解，彻底消除需要停任务或换字对齐站点。
