# 菜单恢复 + LUT 页闭环（2026-12-09 23:14）

> v4 守卫载荷 `42da7011…`（222,976 B）+ GR-HI 单表（`b80f55fa…`）。
> **菜单弹出；LUT 页选中 GR-HI；JPEG 高对比黑白。** 守卫的 alpha 阈值是根因。

## 1. 真机日志

```
when=final verdict=HOOKED-THEN-RELEASED why=0
composed=1 held_ms=6244 intact=18/18
pixres=0 pixt=0 pixa=1360 pixz=1211 pixu=1211 pixf=0
pshown=0x09DB0800 pfix=2 front=0x09DB0800
ui=LUT page=10 pages=11 edits=1 keyreads=148
apst=0 apcalls=373 apwrite=373 apwmode=7 apwflags=5 apsel=1 apu0=373 apu1=0
```

- 守卫第一次采样就通过（`pixt=0`）；`pixa=1360/2048 = 66%`，高于 50% 阈值。
- 菜单 11 页，LUT 页（第 10 页）进入编辑态（`edits=1`），按键 5 次、读键 148 次。
- apply 钩子写 section 373 次，`apwmode=7`、`apwflags=5`、`apsel=1`。
- **`apu1=0`，但 JPEG 仍是黑白**：`apu1` 只统计 unit==1 的 apply 调用，不能当 still/JPEG 的判据；
  真正的判据是 PC 上的 JPEG 文件。

## 2. 照片证据

- `PANA4272.JPG`（23:14:49）：R=G=B（中心 90/90/90，全图均值 114.3），高对比黑白。
- 证据图：`out/hwlogs/20261209/PANA4272-GRHI-MENU-evidence.jpg`。
- 日志/CFG：`out/hwlogs/20261209/MENU-LUT-OK-42da7011.NOVAHOLD.LOG` / `.CFG`。

## 3. 守卫根因（已闭环）

| 项 | F2B2（成功） | v3（失败） | v4（成功） |
|---|---|---|---|
| 载荷 | 76bc4bfe | 1cd58eac | 42da7011 |
| 插卡状态 | playback | P/取景 | P/取景 |
| `front/PL0` | front=PL0 | pfix=2 | pfix=2 |
| alpha 合法率 | ≥90%（guard 通过） | 68%（`pixa=1393`） | 66%（`pixa=1360`） |
| 阈值 | 90% | 90% | **50%** |
| 结果 | `composed=1` | `REFUSE 0x16` | `composed=1` |

**结论**：守卫代码没变，F2B2 的回放照片 alpha 基本是 0/FF（≥90%），P/取景的相机 OSD
文字/图标是抗锯齿的（~66%），旧 90% 阈值把有效帧拒了。50% 仍能挡住 YUV/空白帧（接近 0%）。

## 4. 还没证明 / 下一步

1. **多表实时切换**：这次是单表 GR-HI；`nav_lut_set()` 只改索引，`nav_lut_apply_prepare()`
   只在安装时打包。要证明“菜单里换 LUT 实时生效”，需要至少 2 张表（GR-HI + 彩色 LUT），
   在钩子安装后切换；若画面不变，需要实现双缓冲重打包 + 签名 serial。
2. **`0x05` vs `0x07` 的纯亮度判据**：GR-HI 黑白高对比看起来 luma 已生效，但严格判据仍是
   “Y 反相、Cb/Cr 恒等”的纯亮度表各测一次（issue #1 第 2 条）。
3. **守卫修复进 navv11/navv10**：alpha 50%、缓存 clean+invalidate、PL0 校正、5 秒重试都应
   带进 navv11；navv10 原版守卫仍是 90%。
