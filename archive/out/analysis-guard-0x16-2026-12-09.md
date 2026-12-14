# `why=0x16` 守卫诊断：像素采样与缓存（2026-12-09 深夜）

> 目标：让菜单稳定弹出。最近几次插卡都是 `verdict=REFUSE why=0x16`，但 LUT 已由
> `LUTKEEP=1` 留下的 apply 钩子生效。本文件记录两版诊断载荷与判读。

## v1：计数 + 5 秒重试（payload `7c700f2b…`）

真机日志（22:44）：

```
when=install verdict=REFUSE why=0x16 cfg=25
held_ms=5079 pixt=20 pixres=0x16
pixz=1211 pixo=0 pixa=1366 pixu=1211 pixf=0x00000000
frames=115 suppressed=115 passed=0
```

- 2048 个采样里 **1211 个是 0**，且 1211 个等于首采样（`pixf=0`）。
- alpha 合法数 **1366**，低于阈值 1844（`alpha_ok*100 < 2048*90`）。
- 重试 20 次（5 秒）计数不变：swap 钩子一直在压帧，前缓冲不会自己刷新。
- 结论：守卫看到的不是正常取景帧。两种可能：
  1. **CPU 缓存旧数据**：GPU/固件写的是 uncached 别名（`0x19DB0800`），守卫读 cached
     别名（`0x09DB0800`）；`hash_fb_band()` 在采样前会 `plat_dcache_clean_inv`，守卫没有。
  2. **前缓冲确实没画好**：卡挂载/显示过渡期间前缓冲还是空的，swap 钩子又把它冻住。

## v2：采样前 clean+invalidate（payload `2ca4a09e…`）

- 在 `front_looks_like_pixels()` 读取前加 `plat_dcache_clean_inv((void *)base, extent)`，
  与 `hash_fb_band()` 的采样纪律一致。
- 载荷 **222,808 B / `2ca4a09e54273de47cdde2b0ab111f1a3eca52a0730b59a91f7578f4112c0182`**。
- 卡包：`out/card-lut-guard2/`，已写入 <SD卡>；`NOVALUTS` 修正表 `cef15d2a…`，PT400 第 13 张，
  CFG `LUTAPPLY=2 / LUTKEEP=1 / LUTSEL=13 / SWALLOW=3 / SETTLE=8000`。

### v2 结果（2026-12-09 23:01，GR-HI 单表）

- 计数与 v1 完全一样：`pixz=1211`、`pixa=1357`、`pixu=1211`、`pixf=0`、`pixt=20`、`pixres=0x16`。
  **缓存 clean+invalidate 没有改变结果**，不是缓存旧数据。
- 关键不一致：`PL0=0x19DB0800`（= `back`），而 `front=0x09A2C800`。F2B2 成功、2B3b、v1 都是
  `PL0 == front`；v2 中 `rec_load` 的 `idx` 在插卡/压帧瞬间是 stale 的，守卫检查了**下一帧还没画的
  缓冲**。GR-HI 黑白 LUT 已生效（PANA4269/4270 的 R=G=B），所以 LUT/apply 路径没问题，纯粹是菜单
  守卫选错了缓冲。

## v3：用 PL0 校正 front/back（payload `1cd58eac…`）

- 在 `rec_load()` 末尾读 `RO_PLANE_TAB + 0x0C` 的实际扫描输出地址；如果它等于 `back`，交换
  `front/back`，让守卫和 compose 都用当前显示的那块。
- 日志新增 `pshown=0x…`（PL0 掩码后的地址）与 `pfix=`（1=交换，2=一致，3=不匹配）。
- 载荷 **222,976 B / `1cd58eac9bfca304b91f5cf58309f6ad02c835fa692b3afbbc144303ea205c05`**。
- 卡包：`out/card-lut-guard3-grhi/`，GR-HI 单表（2,220 B / `b80f55fa…`），`LUTSEL=1`/`LUT_IDX=1`。

### v3 结果（2026-12-09 23:08）

- `pshown=0x09A2C800`、`pfix=2`（记录与 PL0 一致），`front=0x09A2C800`。
- `pixz=1224`、`pixu=1224`、`pixf=0`、`pixa=1393`、`pixt=20`、`pixres=0x16`。
- 缓冲**不是全 0、不是常量**；唯一失败的是 alpha 合法率 **68% < 90%**。
- 相机的 OSD 文字/图标是**抗锯齿**的，alpha 本来就不只 0/0xFF；90% 阈值把有效帧拒了。
  这也不是回放态（`pfix=2`，PL0 与 front 一致）。

## v4：alpha 阈值 90% → 50%（payload `42da7011…`）

- `ALPHA_PCT` 从 90 降到 50；50% 仍能挡住 YUV/空白帧（它们接近 0%），但能接受抗锯齿 OSD。
- 载荷 **222,976 B / `42da70113e786f17c13b43a121721fdfad265190b6b9c00a83321333d3d3cddd`**。
- 卡包：`out/card-lut-guard4-grhi/`，GR-HI 单表，`LUTSEL=1`/`LUT_IDX=1`；已写入 <SD卡>。

### v4 结果（2026-12-09 23:14）——修复确认

```
when=final verdict=HOOKED-THEN-RELEASED why=0
composed=1 held_ms=6244 intact=18/18
pixres=0 pixt=0 pixa=1360 pfix=2
ui=LUT page=10 pages=11 edits=1
apst=0 apcalls=373 apwrite=373 apwflags=5 apsel=1
```

- 守卫第一次采样就通过（`pixt=0`），`pixa=1360/2048 = 66% > 50%`；菜单弹出，LUT 页可编辑。
- `PANA4272.JPG` 高对比黑白（R=G=B，中心 90/90/90）。
- **根因确认**：90% alpha 阈值对相机抗锯齿 OSD 太严；50% 有效。详见
  [`analysis-menu-lut-success-2026-12-09.md`](analysis-menu-lut-success-2026-12-09.md)。

## 判读

- **v2 菜单出现**：缓存旧数据是根因；保留 clean+invalidate，收工。
- **v2 仍 REFUSE，但 `pixa` 接近 2048、`pixz` 接近 0**：帧本身有效，问题在判据/阈值或
  采样时机；下一步查 `pixu`、`pixf` 与阈值。
- **v2 仍 REFUSE，`pixz`/`pixu` 仍大**：前缓冲确实没画好；下一步改安装顺序/冻结时机
  （例如守卫通过前允许 swap，或守卫前先等一帧真正绘制完成）。
- 记录插卡时屏幕状态（P/取景 / 回放 / 菜单）——issue 评论认为 `0x16` 是回放态的正常拒绝，
  但本次用户是在 P/取景插卡，计数也不像照片帧。
