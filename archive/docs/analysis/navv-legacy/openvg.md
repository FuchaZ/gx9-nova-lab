# OpenVG 路线 · 总览（2026-12-14）

> **本文件是 OpenVG（B 路线）的现行入口。** 合并了可行性、差距表、结论与下一步、像素不可见、
> 可见性突破、present 挂点五篇；`OpenVG-GX9地址表-2026-12-13.md` 仍作为独立地址参考保留。
> 旧篇保留为证据与时间线（见 §8）。
>
> **状态更新（2026-12-15）**：旧 navv 路线已归档（迁到 `nova-gx9` 基座）；本文的 OpenVG B 路线 /
> FHOOK / FDL 结论保留为历史证据与模式参考。现行基座见 [`nova-gx9.md`](../../../../docs/analysis/nova-gx9.md)，
> 现行 LUT 浮窗见 [`lut-float-nova-gx9.md`](../../../../docs/analysis/lut-float-nova-gx9.md)。

---

## 0. 一句话

**可行、已经可见、还差「稳」。** VG 能在 GX9 上调通并画出像素，但必须由 CPU 把结果从 back 搬到
front；闪烁的根因是这台机器**不交换缓冲区**，正解是**在 present 之前写 front**（`FHOOK`），
不是把拷贝做得更快。文字（FDL）是唯一真实缺口。

---

## 1. 证据链（为什么不是猜测）

| 证据 | 内容 | 等级 |
|---|---|---|
| 三家同源 | GX9 / GX80 / S5 共用 KCSPEC GUI 栈；swap funnel、swap caller、`eglWaitClient` 逐字节相同 | A |
| EGL 在手 | GX9 `0x847F7000..0x847FA000` 有 36 个函数序言；`eglQueryAPI` 真机返回 `0x30A1` | A |
| VG 完整 | 26/26 VG 入口按同一 delta 命中合法 Thumb 序言 | A |
| 固件自己画 | `0x847F344C` 在 present 前调用 `0x847F2F3E`（VG 绘图层） | A |
| 真机像素 | `gpxb0=0 -> gpxa0=0xF0AD14FF`（逐字节吻合），`VGMIX` 后操作者看到色带 | A |

---

## 2. 地址摘要（细节见地址表）

| 层 | 数量 | 现状 |
|---|---:|---|
| EGL 前置门 | 4 | `query_api 0x847F8392`、`get_current_ctx 0x847F99E8`、`get_current_surf 0x847F995E`、`query_surface 0x847F8104` |
| OpenVG | 26 | 全部定位；浮窗最小子集 14 个；`vg_draw_path_dmp 0x848D5580` |
| FDL | 6 | 引擎定位（`0x847FD316` layout / `0x847FD962` draw / `0x848018FA` 槽 / `0x848018EE` 指针 / `0x848019EA` 遍历 / `0x848017B6` 魔数） |
| FDL 全局 | 3 | `0x07DF2A74` 槽表、`0x07DF29FC` 缓冲池、`0x07DF2A64` 度量；相邻 `0x07DF2A58/0x07DF2A00` |
| 挂点 A | 1 | funnel `0x0480A442`（A 路线/FLOAT 在用） |
| 挂点 B | 2 | present `0x047F3314` / `0x047F3454`（`FHOOK` 在用） |

---

## 3. 已确认的事实

### 3.1 VG 调用与像素

- `vgGeti(VG_MATRIX_MODE)` 返回 `0x1400`，`vgGetError()==0`，`vgstep=2`；
- `vgClear(0,480,864,240)` 的像素落在内存行 0..239，**Y 映射是 `y_mem = 719 - y_VG`**；
- 请求的琥珀色 `0xF0AD14FF` 在 back 里逐字节吻合 → 格式 `0xRRGGBBAA`（alpha=255 已验）。

### 3.2 GX9 不交换缓冲区

- 180 次交换 `idxflips=0`，`pshown` 恒指 front，`gpxnf0=0`；
- 固件直接渲染 front 并持续扫描，EGL 的 back 是**死缓冲**；
- 凡画进 back 的像素必须由 CPU 搬到 front 才可见（`VGMIX` 的由来）。

### 3.3 状态纪律

`nav_vg_state.c` 按上游 13 标量 + 4 矩阵 + 2 paint 保存/恢复（strict reverse）；
host 测试断言 save 35 / restore 22 次调用。这是 P2 的修复。

---

## 3.5 2026-12-14 静态复核（并行会话，A 级）

| 结论 | 证据 | 影响 |
|---|---|---|
| `0x847F8104` **不是** `eglQuerySurface`（2 参数、销毁类）；真地址 **`0x847F818C`**（4 参数） | 两处序言与参数寄存器逐字节；`0x3057`→`[surf+0x30]`、`0x3056`→`[surf+0x2c]` | P3 结案；两者都要求 `dpy∈{1,2}`，真机 `dpy=0` 必被拒 |
| present 在 flip 等待后有**两次** `bl 0x847F2ED6`（`0x847F3468`/`0x847F34B8`），写 `[surf+0x2c]` | 反汇编逐条 | FHOOK 站点可能被覆盖；B2 先验证这一点 |
| AF 框走 `0x847F2F3E` 浮点 2D 引擎 + `0x8480A3C6`，**无 EGL/VG 入口** | 函数体前 80 字节无 VG 调用 | P2 的“VG 状态括号不足”假设被静态否证；新嫌疑是 `OSDOFF`/`VGMIX` 覆盖 |
| fs 的 `0x84209BC0`/`0x84209BDC` 都是 close（核心/幂等包装）；`mode=1` 截断是已证行为；`read` 短读合法 | 序言 + mode 分支 | O17 的 `nofile=1` 需按“读不到文件”而非“写失败”解释（12-14 日志 `nsave=0 nfail=0`） |

> 详细推导见 [`静态分析-并行-2026-12-14.md`](../../../../docs/analysis/static-analysis.md)。

---

## 4. 四个遗留问题（P1–P4）

| ID | 问题 | 现状 | 判据/下一步 |
|---|---|---|---|
| **P1** | **闪烁** | 拷贝只存活于「funnel 返回 → 固件下次渲染 front」的窗口；`blitms=7` 已证拷贝慢；静态确认 present 在 flip 后有两次 `0x847F2ED6` blit | **`FHOOK` 在 present 前写 front**；B2 同时验证“站点是否被二次 blit 覆盖”；被覆盖则移到 `0x847F34C8` 之后或钩 `0x847F2ED6` |
| **P2** | **对焦框消失** | **静态否证 VG 状态假设**：AF 框走 `0x847F2F3E` 浮点 2D 引擎，无 EGL/VG 调用。新嫌疑：`OSDOFF=1` 关 OSD 平面、或 `VGMIX` 覆盖 240 行 | 先读 D 趟 `osdst/osdarm`；再看 E（OSDOFF=0 纯读）与 G2（OSDOFF=1 纯读）对照 |
| **P3** | `eglQuerySurface` 返回 0/0 | ✅ **已解**：`0x847F8104` 不是 querySurface；真地址 `0x847F818C`，且 `dpy` 必须 1/2 | 改用 `0x847F818C` + `dpy=1`；或继续用 record 的 `w/h/stride` |
| **P4** | alpha<255 合成 | 只在 alpha=255 验证过 | `VGSOLID=1` 对照；或接受不透明卡片 |

---

## 5. FHOOK：present 前的共用跳板

- 两站点 `0x047F3314` / `0x047F3454` 都是 `bl 0x047F420A`；原目标相同、返回值被下一条覆盖；
- 站点到 `0x03E9F0E4` 均 9.33 MiB（±16 MiB 内）；跳板 `stubp.S` 28 B，正好用完
  swap 48 B + OSDOFF 28 B 之后的槽尾；
- 两站点改写为 B.W `0x9EE6F6AB` / `0x9E46F6AB`；`present_hook()` 每帧计数，
  `FHDRAW=N` 时在 front 顶部写 48 行琥珀带；
- fail-closed：原字校验、槽 0xFF/自认、B.W 编解码回验、逐字节读回；失败只记 `fhst`，不拒绝飞行；
- unicorn `test_navv4_fhook.py` **20/0**（安装 / release 恢复 / FHOOK=0 零写入 / 原字错误拒绝）。

**为什么它比 VGMIX 更接近正解**：funnel 返回后固件还会重绘 front；present 前写则在本帧最后一次
提交之前，窗口更宽。上游 `menu_bg` 正是在「合成之后、present 之前」写帧缓冲。

---

## 6. FDL：唯一真实缺口

| 入口 | 形状（推断） | 说明 |
|---|---|---|
| `0x847FD316` | `layout(ctx, utf8, len≤50, flags, out)` | 检查 `[ctx+0xc]==1`；调用 `0x8480E4D2/0x848112DE/0x847FC792/0x847FC8AC`；结果写 `out` |
| `0x847FD962` | `draw(ctx, fontA, type, fontB, fontC)` | 三次槽查找 + `0x848018EE` 取槽（`*(u32*)ctx + id*0x44`），尾跳 `0x847FD588` |
| `0x848018EE` | `ctx->[0] + id*0x44` | 槽指针 |
| `0x848018FA` | 按 `desc[0]/desc[1]` 匹配槽表 `+0x34/+0x38` | 找不到则分配 |
| `0x848019EA` | 表遍历（上限 0x20） | — |

**与 S5 的差异**：S5 是 `text_create_path(desc, utf8) -> path` + `text_draw_path(desc, path, rgba)`；
GX9 是「3 个字体槽 + type」，**没有 path、没有 rgba 参数**。所以 FDL 必须写 GX9 封装，
不能靠改地址。`FDLPROBE` 已能在 entry 一次读出三个全局，供封装定型。

---

## 7. 下一步与判据

| 配置 | CFG | 看什么 |
|---|---|---|
| A | `GAPIPROBE=1 GAPIVG=1 GAPISURF=1 VGCLEAR=1 VGSOLID=1 GPXPROBE=1 VGMIX=1 FDLPROBE=1 FHOOK=0` | 对焦框是否恢复；`blitms`；`fg1/fg2/fg3` |
| B | `FHOOK=1 FHDRAW=180`（其余同 A） | 顶部 48 行琥珀带是否稳定；`fhf/fhr/fhp` |
| C | `FHOOK=1 FHDRAW=0` | 钩子活着但画面不变（基线） |

判读表与回退见 `FHOOK-FDLPROBE-飞行说明-2026-12-14.md` §4/§5。

---

## 8. 旧篇索引（保留为证据）

| 旧篇 | 现在的作用 |
|---|---|
| `OpenVG-可行性-2026-12-13.md` | dump/解密、26/26 VG 的逐字节推导 |
| `OpenVG-移植差距表-2026-12-13.md` | Luminol 依赖 → GX9 缺口的逐条矩阵 |
| `OpenVG-结论与下一步-2026-12-13.md` | 2026-12-13 的探针计划与决策树（已被本文取代） |
| `OpenVG-像素不可见-问题描述-2026-12-14.md` | H1–H6 假设与采样方法（已被 §43 回答） |
| `OpenVG-可见性突破与遗留问题-2026-12-14.md` | 第一次可见、P1–P4 的原始记录 |
| `OpenVG-present挂点-静态确认-2026-12-14.md` | 两站点字节、可链式判据、槽余量 |
| `OpenVG-GX9地址表-2026-12-13.md` | **独立地址参考**（仍现行） |
