# FHOOK / FDLPROBE · 下一次飞行说明（2026-12-14）

> 承接 `OpenVG-present挂点-静态确认-2026-12-14.md`（跳板方案）、
> `FDL-GX9接口逆向-2026-12-14.md`（三个全局）、[归档开发记录](../../archive/progress/PROGRESS-2026-12-14-full.md) §45（A2 状态括号）。
> **本文只准备飞行，不写卡**。镜像已生成；写卡需要用户明确点头。

---

## 0. 镜像与状态

| 项 | 值 |
|---|---|
| 镜像 | `out/GX9LDR_NAVV4.BIN`，**255,592 B**，sha256 `fd9b44a9655b6e070b9e302c31003eee9daa098210231718e5093f0bf7f9ef87` |
| 现行（2026-12-14 晚） | **A 路线镜像 `09e691bd…`（256,336 B）**：浮窗真机可用。本说明保留为 B 路线首轮证据，配置 A/B/C 是 B 路线的排障步骤 |
| 原始载荷 | `port/gx9/navv4/out/navv4.bin` 255,552 B，sha256 `ef593c9e13edd74f2b91522eecfc0fb84f2d206fb9c42136c107af7b52a505d2` |
| 构建 | `FAST=1 SKIP_NOVAHOLD=1`（镜像内容与完整构建相同；测试不改镜像） |
| 门禁 | 静态 **541/0**；store 37/0、order 28/0、quiet 19/0、FHOOK **20/0**；两次链接字节一致 |
| 默认开关 | `FHOOK=0`、`FHDRAW=0`、`FDLPROBE=0` —— 不配置就是原行为 |
| 未打完整构建的原因 | `test_navv4_pages.py` 仍基于旧的 11 页平面模型（page 0 = Interface / 4 行），与当前 7-rail + Colour 子页模型不符（**既有遗留**，与本轮三个功能无关；重写该测试应另开任务） |

本轮新增的三个开关：

| CFG | 作用 | 写字节？ |
|---|---|---|
| `FHOOK=1` | 安装 present 前共用跳板（两站点），C 钩子每帧计数 | **是**（两站点 4 B + 槽 28 B） |
| `FHDRAW=N` | 前 N 次 present 在 front 顶部写 48 行琥珀带 | 是（像素） |
| `FDLPROBE=1` | entry 一次读 FDL 三个全局 + 相邻字 | **否**（只读） |

---

## 0. 2026-12-14 修订：现行飞行矩阵（取代下面的 A/B/C）

首轮 A 趟结果（`out/card-fhook-20261214/LOG-A-1214-1225.txt`）与并行静态分析
（`静态分析-并行-2026-12-14.md`）改变了三个前提，因此现行矩阵是：

| 趟 | CFG 文件 | 目的 | 关键判据 |
|---|---|---|---|
| **D** | `NOVAHOLD-D-menu.cfg` | 菜单回归（无探针） | `composed>0`、菜单/键位/LUT 正常；**同时看 AF 框是否在**（`OSDOFF=1` 下） |
| **E** | `NOVAHOLD-E-readonly.cfg` | **`OSDOFF=0`** + 纯读探针（`GAPIPROBE+GAPISURF`） | AF 框在 → 读取层无副作用；消失 → 读取/更底层 |
| **G** | `NOVAHOLD-G-draw-nocopy.cfg` | **`OSDOFF=0`** + `GAPIVG+VGCLEAR+VGSOLID`，**不 VGMIX** | 消失 → VG 绘制/状态（P2 真凶）；正常 → 之前是覆盖 |
| **G2** | `NOVAHOLD-G2-osdoff-readonly.cfg` | 纯读 + **`OSDOFF=1`** | 消失 → **OSDOFF 关掉了 AF 框**（配置使然，不是 bug） |
| **B2** | `NOVAHOLD-B2-menu-fhook.cfg` | 菜单 + `FHOOK=1 FHDRAW=180` | 带稳定 → `[surf+0x2c]` 不是 front；带消失/闪 → present 的二次 blit 覆盖，站点需后移 |

**两个已确认的事实**（写在这里，避免再按旧假设判读）：

1. `GAPIPROBE=1` 的 `hook_swap()` 分支每帧 `return 0` 放行、从不 compose —— **探针配置下菜单不会出现**，
   `composed=0` 是设计使然。要看菜单必须用 D/B2。
2. 静态确认 present 在 flip 等待之后还有两次 `bl 0x847F2ED6`（`0x847F3468`/`0x847F34B8`），
   写同一 surface 的 `[surf+0x2c]`。所以 B2 的带若闪/不出现，**先怀疑站点被覆盖，不要先怀疑钩子没执行**
   （`fhf>0` 仍成立）。

---

## 1. 配置 A（历史）：验证 A2 状态括号（P2 对焦框）＋ FDL 只读

`a:\NOVAHOLD.CFG`：

```ini
QUIET=0
SETTLE=1000
PERSIST=1
KEYFILTER=1
PIXGUARD=1
OSDOFF=1
LUTAPPLY=2
LUTKEEP=1
GAPIPROBE=1
GAPIVG=1
GAPISURF=1
VGCLEAR=1
VGSOLID=1
GPXPROBE=1
VGMIX=1
GAPDRAW=180
FHOOK=0
FDLPROBE=1
```

**操作者判据（按重要性）**：

1. **对焦框是否在探针运行期间消失**。A2 之前每轮都消失；这次应当是**不消失**（触摸对焦也正常）。
   这是 P2 的唯一硬判据。
2. 屏幕上半部分是否出现琥珀色带（VGMIX 的 240 行拷贝）——存在即可，闪烁与否本配置不评价。
3. 日志 `NOVAHOLD.LOG`：
   - `fhst=0` 不适用（FHOOK=0）；
   - `blitms=`：拷贝耗时（P1a/P1b 的区分）；
   - `fdlp=1 fg1=0x.. fg2=0x.. fg3=0x.. fa58=0x.. fa00=0x..`：
     `fg1/fg2/fg3` 应是 **RAM 指针**（`0x04..`/`0x07..`/`0x08..`，4 对齐）；
     `f1a/f1b`、`f2a/f2b/f2c`、`f3a/f3b` 是对应结构的前几个字。
   - 判读：`fg1/fg2/fg3` 任意一个为 0 或非指针 → 该全局的推断错；三个都像指针 →
     FDL 封装的第一块拼图成立。

---

## 2. 配置 B：验证 present 前写 front 是否无闪烁（FHOOK）

在配置 A 的基础上改两行：

```ini
FHOOK=1
FHDRAW=180
```

**操作者判据**（2026-12-14 修订：静态已确认 present 在 flip 后有两次 `0x847F2ED6` blit）：

1. **屏幕顶部 48 行是否出现一条稳定的琥珀带**（`0xF0AD14FF`）。
   - 稳定显示、不闪 → present 前写 front 有效，且 `[surf+0x2c]` 不是 front；
   - 仍然闪烁 / 不出现但 `fhf>0` → **优先怀疑被 present 内的二次 blit 覆盖**；
     下一步把站点移到 `0x847F34C8` 之后，或直接钩 `0x847F2ED6` 的调用点；
   - 完全不出现且 `fhf=0` → 钩子没执行（看 `fhst`/`fhp`）。
2. 取景/菜单是否正常（present 必须继续执行；钩子是尾跳原 present）。
3. 日志：
   - `fhook=1 fhst=0`（安装成功）；
   - `fhf=` 应随时间增长（present 调用次数）；
   - `fhr=` 应等于 `48 × min(fhf, FHDRAW)`（写行数）；
   - `fhp=1`（已从 record latch 到 front/stride）。

**注意**：FHOOK=1 需要 `QUIET=0`（swap hook 必须安装，才能每帧记录 front/stride）。
FHDRAW=0 时只计数、不写像素，可先做一次“钩子是否活着”的飞行。

---

## 3. 配置 C：FHOOK 只计数（最小风险）

```ini
FHOOK=1
FHDRAW=0
```

判据：`fhst=0`、`fhf>0`、`fhr=0`，画面**完全不变**。这是确认跳板不影响固件的基线。

---

## 4. 判读表（一页速查）

| 观察 | 结论 |
|---|---|
| A2：对焦框不再消失 | P2 修复成立，状态括号有效 |
| A2：`blitms` < 2 ms 但仍闪 | P1b（窗口不稳），不是拷贝慢 → 换挂点 |
| A2：`blitms` > 5 ms | P1a（拷贝慢）；先换挂点，再考虑 NEON |
| B：顶部琥珀带稳定 | present 前写 front 正确，FHOOK 路线成立 |
| B：带闪 | present 内部还有 front 写 → 第二 OSD 平面 |
| B：带不出现且 `fhf>0` | front 地址/时序问题；看 `fhp` 与 `fhf` |
| B：带不出现且 `fhf=0` | 跳板未执行；看 `fhst`（非 0 = 安装被拒） |
| FDL：`fg1/fg2/fg3` 都像指针 | FDL 封装第一块拼图成立 |
| FDL：任一为 0/非指针 | 该全局推断错，回静态 |

---

## 5. 回退

- `FHOOK=0`、`FHDRAW=0`、`FDLPROBE=0` 即原行为；不需要换镜像。
- 若 present 钩子导致画面异常：Fn2 退出（走普通 release，`fhook_remove()` 恢复两站点），
  或断电重启（默认 CFG 不装 FHOOK）。
- 两站点原字校验失败时 `fhst=0x29/0x2A`，安装拒绝，**一个字节都不写**。

---

## 6. 写卡前检查清单

- [ ] 用户明确点头写卡；
- [ ] 卡根备份（`_backups/` 的既有规则）；
- [ ] 卡上 `GX9LDR.BIN` = 本文镜像（sha256 对照）；
- [ ] `NOVALANG.BIN` = `port/gx9/navv4/out/NOVALANG.BIN`（67,536 B 量级）；
- [ ] `NOVAHOLD.CFG` 用配置 A 或 B（不要同时开 FHOOK 与 FLOAT/FPROBE 的旧探针；
      FHOOK 与 FLOAT 可以共存，但第一轮建议只开 FHOOK）；
- [ ] 读日志：`fhst=`、`fhf=`、`fhr=`、`fhp=`、`fdlp=`、`fg1..fg3`、`blitms=`。

---

## 7. 已知遗留（不阻塞本次飞行）

| 项 | 说明 |
|---|---|
| `test_navv4_pages.py` | 旧的 11 页平面模型；当前是 7 rail + Colour 子页（navv7/8）。完整构建会在 P2/oracle 处失败；与本轮三功能无关，建议另开任务重写该测试。 |
| FHOOK 槽余量 | 28 B 全被 stubp 占满，没有调试余量；若需要加计数器/分支，应先迁到新的 104 B 槽（`OpenVG-present挂点-静态确认` §3.3）。 |
| P4（alpha<255 合成） | 仍只在 alpha=255 下验证；FHOOK 的带用不透明色，不影响本轮判据。 |
| FDL 的 draw 颜色 | `0x847FD962` 没有 rgba 参数；颜色来源仍未验证（FDL 文档 §7）。 |
