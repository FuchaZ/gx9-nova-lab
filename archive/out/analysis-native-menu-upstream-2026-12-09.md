# 上游 NOVA 的 natmenu：设置写相机的正解（2026-12-09）

> 触发：对方 AI 指出上游 NOVA 有一套“原生菜单”通道，`nm_set` 不是写结构体，而是把固件自己的
> level-2 commit 排进 UI 任务队列。本文用本仓库 `.nova-src` 逐行核实，并给出 GX9 的移植缺口与顺序。
>
> 结论先说：**对方说的原则是对的，而且这正是我们 camset 线之前缺的那一半。**
> 但 `natmenu.c` 是 **GX80 v1.2 专用**（签名校验 + GX80 表），GX9 不能照搬地址/表；
> 能搬的是“UI 任务队列 + 固件自己的 commit”这个形状。

---

## 0. 一句话

设置不是“把值写进 `0x03EAF000` 那块结构”，而是：
**校验 item/value → 用 `p_ui_call` 把 job 排进固件 UI 任务 → job 填菜单全局量并调用固件自己的
level-2 handler → 读回确认。** 这样 setter 的副作用（传感器模式、AF 区域等）才会跟着发生。

---

## 1. 上游源码事实

### 1.1 API（`developer/src/natmenu.h`）

```c
int nm_get(int item);                 /* 读相机真实当前值 */
int nm_set(int item, u16 value);      /* 排队固件自己的 level-2 commit；ticket 或 NM_E_* */
int nm_open_native(int item);         /* 排队行自己的 MENU/SET handler（打开固件屏幕） */
int nm_action(int item);              /* 动作（Format/Reset…），固件自己弹确认 */
int nm_refresh(void);                 /* 排队 MenuRefreshStates 0x2152cc */
int nm_close_native(void);            /* 排队 0x3cf4e4：回录制屏 + 重放链 */
int nm_poll(int *item);               /* 0=进行中，1=已提交并读回，NM_E_SCREEN=交接屏幕 */
```

头文件明确写了上下文：

> `nm_get / nm_available / nm_value_* / nm_string` 是普通内存读或纯固件查表 → 任意任务。
> `nm_set / nm_open_native / nm_action / nm_refresh / nm_close_native` 把工作排进相机的 **UI task**
> （`p_ui_call`），返回 ticket 或 `NM_E_*`。UI 任务通常 ~30 ms 内跑掉。

### 1.2 `nm_set` 的链路（`developer/src/natmenu.c`）

```c
int nm_set(int i, u16 v)
{
    /* 1) 校验：item 范围、class（PLAIN/APPLY）、value 在值表里、page_table 存在 */
    /* 2) 校验：行 state == 4（enabled），value state == 4，非录像中，固件签名通过 */
    /* 3) pend = {seq, item, value, t0}; state = QUEUED */
    int t = p_ui_call((u32)nm__job | 1, JOB_SET | (opens ? 0x100 : 0), i, v, seq);
    /* 4) 调用方用 nm_poll() 等 UI 任务跑完；1 = 成功读回 */
}
```

`nm__job()`（UI 任务里）：

```c
u16 app0 = p_peek16(FW_APP_ID);
for (k < G_SAVE) save[k] = p_peek8(G_BLOCK + k);     /* 保存固件菜单上下文 */
p_poke8 (G_PAGE, pidx);
p_poke16(G_ITEM, it->id);
p_poke32(G_TBL, page_table(pidx));
if (op == JOB_SET) {
    p_poke16(G_VAL, v);
    p_poke8 (G_LEVEL, 2);
    r = p_call(l2_handler(pidx) | 1, 0, 0, 0, 0);   /* ★ 固件自己的 level-2 commit */
    /* 如果 commit 打开了固件屏幕（HDR SET / C1..C3），保留上下文给屏幕；否则恢复 G_BLOCK */
    got = nm_get(i);                                 /* 读回 */
    reason = ...;                                    /* 读回不一致 = NM_R_NOTAKE */
}
```

### 1.3 `p_ui_call` 是什么（`developer/src/fw.c:289`）

```c
int p_ui_call(u32 fn, u32 a0, u32 a1, u32 a2, u32 a3)
{
    if (ui_hook_enable() < 0) return -1;
    return ui_call(fn, a0, a1, a2, a3);
}
```

- UI 任务钩子在 GX80 `0xa355c`，位于 UI 任务消息循环顶部、两条消息之间；
- 不在菜单 handler 里执行，所以没有与固件菜单的重入；
- `nm_poll` 的超时是 1.5 s；`nm_diag` 记录 `NM_R_*` 原因码。

### 1.4 表与读回

- `natmenu_table.inc` 是从 **GX80 v1.2** 固件生成的 `nm_items[]`（item id、class、page、value 表、
  page table 行地址、`get_addr`/mask/shift、native_fn）。
- `nm_get` 读 `0x1f601b0 + U offset` 的设置镜像（`NM_G_FIELD`/`NM_G_MAP`）；
- `nm_available` 读 page table 行的 state byte（`entry+2`），只有 state 4 才允许提交；
- `nm_init` 校验固件函数首字和 page table 的**不可变**部分，失败后所有调用拒绝。

### 1.5 上游文档的原话

`developer/DEVELOPERS.md` §5.4：

> The S9 menu shows all 145 native camera settings (158 placements). **84 are set directly in NOVA's
> pop-up through the firmware's level-2 commit, run in the UI task (`natmenu.c`)**; 61 are handed over
> to the firmware's own screens.

这条我们之前读过，但没有把它和 camset 的“写设置块”路线连起来——这是本次漏点的核心。

---

## 2. 为什么它比“写结构体”对

| 做法 | 会发生什么 |
|---|---|
| 直接写 `0x03EAF000` / `0x0612A410` 的字段 | 只改数据；setter 的副作用（传感器模式、AF 区域、录像状态、镜像同步）不会发生；下一帧可能被固件覆盖 |
| 调 setter `0x04016008` 等 | 副作用会发生，但不在 UI 任务上下文，可能重入/踩 UI 状态；入参寄存器还不统一 |
| **`nm_set` 形状：`p_ui_call` 排队 + 固件 l2 commit** | 在 UI 任务里跑，固件自己校验/应用/读回；调用方只等 ticket |

GX9 的 `nav_camset.h` 现在写的是“GX9 没有 GX80 式中央 level-2 / G_BLOCK / page_table”，
所以它退回到“设置块 + 散落 setter”。上游发现说明：**没有中央 l2 不等于只能写结构体**；
可以找 GX9 自己的 commit 路径，或者把已知 setter 包成同样的 **UI 任务 job + 读回**。

---

## 3. GX9 的真实缺口（本仓库已有证据）

| 缺口 | 证据 |
|---|---|
| `p_ui_call` 在 GX9 曾是 `-1` 空桩；**2026-12-09 晚原型已补** | 旧桩：`port/gx9/navv4/plat_gx9.c:100`；原型：`native_gx9.c`（`UIHOOK=1`，站点 `0x03F6D5B4`，第三 relay `0x04758020`，`ui_wake` 发空闲 tick），未真机；见 `out/analysis-gx9-ui-task-p_ui_call-2026-12-09.md` |
| GX9 没有 GX80 式中央 level-2 / `G_BLOCK` / page_table | `port/gx9/navv4/nav_camset.h` 头注释；camset 线已确认 |
| 已定位可调 setter 只有 3 行 | Metering `0x04016008`（新值在 r1，halfword）、Focus `0x040265CC`（r0，b 链 `bx lr`）、Quality `0x04026C78`（r0，尾调 `0x41AFE5E`）；全部 `verified=0` |
| UI 任务站点候选是 B 级 | `ui_hook` `0x8419EDEC` / `0x842EC08C`（`GX9-地址表-v0.md` §6.8.4c）；`0x03F6D5B4` 是消息编组入口 |
| GX9 菜单模型是另一套 | `out/gx9_allmenu.xml`（menu model 2.0）；不能直接用 GX80 `natmenu_table.inc` |

---

## 4. GX9 移植顺序（建议）

### N1 · 先补 `p_ui_call`（最高优先）

目标不是“设置”，而是证明 **GX9 的 UI 任务可以被排队执行一个函数**：

1. 从 `0x03F6D5B4`（消息编组）和 `0x8419EDEC`/`0x842EC08C`（事件泵）定出 UI 任务的消息格式；
2. 实现 `p_ui_call(fn,a0..a3)`：分配一个 job 槽，把 `fn/a0..a3` 写进去，投递一条 UI 任务消息；
3. 先排队一个**只写日志/只读**的 no-op job，确认：
   - job 在 UI 任务里跑（`nm_diag`/日志能看到）；
   - 不崩、不重入、消息不丢；
4. 再排队一个已知的无害 setter（如 Metering `0x04016008`），只改一个字段，读回确认。

### N2 · 写一个 GX9 版 `gx9_nm_set`

```c
int gx9_nm_set(int row, u16 value)
{
    /* 1) 校验行/值/可用状态（GX9 的 page table 或行表） */
    /* 2) 保存 GX9 UI 上下文（若找到） */
    /* 3) p_ui_call(setter_job, row, value, seq) */
    /* 4) poll → 读回 → 返回 0 / 错误码 */
}
```

**不要**照搬 GX80 的 `G_BLOCK 0x231660`、`l2_handler` 地址或 `natmenu_table.inc`；
GX9 的 job body 可以是：
- 如果找到 GX9 的中央 commit：填 GX9 的菜单全局量并调用它；
- 如果只有散落 setter：`p_call(setter, value)`，并在 UI 任务里做读回。

### N3 · 行 → setter 表

用 `out/gx9_allmenu.xml` 的 item/page/value 模型，把 navv4 的 12 行逐个映射到：
- 已知 setter（Metering/Focus/Quality 先做）；
- 需要原生编辑器的行（Bracketing 等）→ 交接给固件屏幕；
- 未定位的行 → 继续从 326 个 `bl` 调用点反推，禁止猜。

### N4 · 真机单字段 diff

沿用 camset 的纪律：一次只改一个字段，DSC→SD 导出 GX9U 前后 diff，确认
`offset + raw encoding + 读回`；`nav_cs_write()` 在此之前不写。

---

## 5. 这对现有路线的影响

- **不是推翻 camset 的一切**：设置块 `0x03EAF000` / 0x664、三行 setter、单字段 diff 协议仍然有用。
- **要改的是主路径**：从“写块”改为“UI 任务里跑固件自己的 commit/setter + 读回”。
- **`nav_camset.h` 的 STATUS 注释要改**：不是“GX9 没有中央 l2 所以只能写块”，而是
  “GX9 没有 GX80 式中央 l2；先补 `p_ui_call`，再用 setter job 形状”。
- **优先级**：`p_ui_call` 是解锁点；没有它，所有 `nm_set` 形状都只是纸面。

---

## 6. 仍然开放的问题

1. GX9 的 UI 任务消息格式/队列深度（`0x03F6D5B4` 的调用契约）；
2. GX9 是否存在一个“提交所有设置”的中央函数（camset 线说没有，但可能换了个名字/结构）；
3. 三个已知 setter 是否要求 UI 任务上下文；如果不需要，`p_ui_call` 仍应做，以保证副作用顺序；
4. GX9 `gx9_allmenu.xml` 的 item id 是否与固件内部 id 一致；
5. 录像中/回放中的可用性规则（GX9 的 page table state 语义）。

---

## 7. 关键源码位置（本仓库 `.nova-src`）

| 内容 | 位置 |
|---|---|
| API/枚举/结构 | `developer/src/natmenu.h` |
| `nm_set` / `nm__job` / `nm_poll` | `developer/src/natmenu.c:207-330` |
| `p_ui_call` | `developer/src/fw.c:289` |
| 84 个直接设置 / 61 个交接 | `developer/DEVELOPERS.md` §5.4 |
| GX9 `p_ui_call` 缺口 | `port/gx9/navv4/plat_gx9.h:56` / `plat_gx9.c:100` |
| GX9 camset 现状 | `port/gx9/navv4/nav_camset.h` |
| GX9 菜单模型 | `out/gx9_allmenu.xml`（menu model 2.0） |

---

## 8. 结论

- 对方 AI 找到的是**上游 NOVA 的真实正解**：设置由固件自己的 level-2 commit 完成，调用方只负责
  **排队 + 校验 + 读回**。
- 我们之前把 camset 做成“写设置块”，是因为 GX9 没有 GX80 式中央 l2；这是**证据不足时的退路**，
  不是正解。
- GX9 的下一步不是继续猜字段，而是 **先补 `p_ui_call`**（UI 任务消息编组），再把已知 setter
  包成 `gx9_nm_set` 形状。`0x03F6D5B4`/`0x8419EDEC` 已经在地址表里，这是可离线推进的。
