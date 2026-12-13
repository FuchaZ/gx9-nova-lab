# FHOOK / FDLPROBE · 下一次飞行说明（2026-12-14）

> 承接 `OpenVG-present挂点-静态确认-2026-12-14.md`（跳板方案）、
> `FDL-GX9接口逆向-2026-12-14.md`（三个全局）、`PROGRESS.md` §45（A2 状态括号）。
> **本文只准备飞行，不写卡**。镜像已生成；写卡需要用户明确点头。

---

## 0. 镜像与状态

| 项 | 值 |
|---|---|
| 镜像 | `out/GX9LDR_NAVV4.BIN`，**255,592 B**，sha256 `fd9b44a9655b6e070b9e302c31003eee9daa098210231718e5093f0bf7f9ef87` |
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

## 1. 配置 A：验证 A2 状态括号（P2 对焦框）＋ FDL 只读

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

**操作者判据**：

1. **屏幕顶部 48 行是否出现一条稳定的琥珀带**（`0xF0AD14FF`）。
   - 稳定显示、不闪 → **present 前写 front 是正确的窗口**，P1 的正解成立；
   - 仍然闪烁 → present 内部还有一次 front 写，需要走第二 OSD 平面；
   - 完全不出现 → present 钩子没有执行（看日志 `fhf=`），或 front 地址不对（看 `fhp=`）。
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
