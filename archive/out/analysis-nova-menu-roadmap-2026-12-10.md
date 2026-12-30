# NOVA 菜单推进路线（2026-12-10 三方核查）

> **范围**：只看“推进 GX9 上的 NOVA 菜单”这件事。核对三处实现：
> 上游 NOVA（GX80，`<repo>\.nova-src`，commit `a9cc1b0`）、
> 兄弟项目 `angelevil-code/gx9-nova-menu`（本地工作树 `<兄弟工作树>`，
> 分支 `f2b-lut-apply-hook` @ `5442577`；`origin/main` = navv10 @ `f78a2ad`）、
> 以及本仓库（证据/文档/卡包）。
>
> **边界**：本轮只读；没有改载荷源码、没有构建、没有上机。所有“真机”结论都引用已有日志/照片。
> 证据等级：**A** = 字节/指令级或真机日志；**B** = 强推断；**C/未证** = 明确缺证据。
>
> **独立复核**：本报告的关键断言经过一次独立 critic 逐项复核（读文件/复算字节）。确认了
> 5 个合并冲突文件、23 个 f2b 独有提交、`0x041B5C12`/`0x041B58A6` 站点、417/418/432 值口径；
> 并判定旧文档的“KEY_SITE 未定位”和“3 个冲突”为**错误/过时**。
>
> **2026-12-10 晚补记**：§0 的下一步 ①（常驻按键钩子 / P0-1）已由 N12 实现并上机通过
> （`reopen=4`，见 §10）；当前 SD 卡已换为 N12+LUT 组合卡 `88bac8f7…`（**待上机**）。
> 下文 §0/§1.1 的“当前卡 `1cda2a30…`”是当日午前快照；后续从 ② UI N1 / ③ navv11 继续。

---

## 0. 一页纸结论

1. **菜单 UI 已经真机跑通，但“菜单值真正写进相机”还没有上过真机。**
   当日上午的卡（安全闸门 + LUT `1cda2a30…`）的 11 页 / 47 行 / 417 静态值中，只有 Interface 4 个值持久化到
   `NOVAUI.CFG`；其余页面是预览/占位，不改相机设置。LUT 页是例外：它通过 apply 钩子真的改变了预览与 JPEG。
2. **“值写相机”的实现已经在兄弟项目 origin/main（navv10）里离线完成**：相机第 0 页 32 行中
   24 行真读、22 行真写（走固件自己的 level-2 commit `0x04270043`），466 条断言，**但从未上真机**。
   它和我们的真机线（f2b）是两个分叉：merge-base `18e93af`，f2b 领先 23 个提交、origin/main 领先 16 个。
3. **下一步的正确顺序不是继续加页面，而是三件事**：
   **① 常驻按键钩子**（解决 Fn2 退出后不能再呼出；地址已齐：`0x041B5C12 → 0x041B58A6`，键结构 `0x062191A8`）；
   **② `p_ui_call` 真机验证**（UI 任务钩子 `0x03F6D5B4` 已实现但从未上机，是安全写设置的上下文）；
   **③ navv11 = f2b + navv10 的 Camera 页**（保留 LUT/守卫/闸门；Camera 追加为 0-based 页 11，
   即屏幕角标第 12 页；写操作放进 UI 任务）。
4. **可复现性有一个 P0 缺口**：当前唯一能通过本机 IDGATE 的载荷 `1cda2a30` 是用**未提交**的
   `idgate.c/h`（白名单补 0x0152/0x0153）构建的；按 `5442577` HEAD 重建会再次被 `why=0x33` 拒绝。
   在继续开发前应先把这份修改提交/导出补丁。

---

## 1. 当前项目区最新情况（事实）

### 1.1 当前卡与最新产物

> 2026-12-10 晚：当前 SD 卡已换为 N12+LUT 组合卡 `88bac8f7…`（231,248 B，
> `PERSIST=1 / LUTAPPLY=2 / LUTKEEP=1`，GR-HI 单表，**待上机**）。下表是午前快照。

| 项 | 值 | 证据 |
|---|---|---|
| 载荷 | **229,776 B / `1cda2a307f86042b05016edfbb05ef48e62e96a4fc1f4b11dd910f93f86a3d42`** | `out/GX9LDR_NAVV4.BIN`、卡包、兄弟 `out/`、SD 卡 `<卡>/GX9LDR.BIN` 四处同 hash |
| 语言包 | 53,360 B / `72400a95…` | 卡包与 SD 卡 |
| LUT 表 | 2,220 B / `b80f55fa…`（单表 GR-HI） | 卡包与 SD 卡 |
| `NOVAHOLD.CFG` | 372 B；`SWALLOW=3 LUTAPPLY=2 LUTKEEP=1 LUTSEL=1 LUTFLAGS=0x07 FUSE=1 SAFE=1 IDGATE=1 LUT3D_HOOK=0 AWAY=0` | SD 卡 |
| `NOVAUI.CFG` | `LANG_IDX=1 MENU_STYLE=0 S9_GUIDE=1 ACCENT=1 LUT_IDX=1` | SD 卡 |

**2026-12-10 12:13 真机日志**（`out/hwlogs/20261210/SAFETY-GATES-1cda2a30.NOVAHOLD.LOG`，与 SD 卡
`NOVAHOLD.LOG` 同 hash）：

```
seal=0 when=final verdict=HOOKED-THEN-RELEASED why=0
fuse=1 boot=1 fail=0 stage=2 refuse=-
stub=48 kswinst=3 kswst=0 composed=1 frames=116 suppressed=115
ui=LUT page=10 pages=11 edits=1 keyreads=116
luton=1 lutsel=1 lutflags=7 apcalls=295 apwrite=295 apwmode=7 apwflags=7
apu0=295 apu1=0 awayreq=0 uihook=0
```

判读：安全闸门通过；菜单 + LUT 页正常；**LUT `0x07` 路径已真机**；**AWAY 未启用**；**UI 钩子未启用**。
**Fn2 退出后 AF/AE 不能再呼出**是当前唯一复现的功能缺口（用户 2026-12-10 确认）。

### 1.2 源码、分支与构建

- **载荷源码不在本仓库**：真实工作树是 `<兄弟工作树>`（`port/gx9/navv4/`）。
  本仓库 `patches/gx9-nova-menu/` 只是早期补丁快照（只到 `0008`，基线 `18e93af`），
  **不包含** `f047e30`（SMP）、`eeb7c03`（AWAY v7/v8）、`5442577`（安全闸门/LUT 静态/UI 原型）。
- 兄弟仓库当前分支 `f2b-lut-apply-hook` @ `5442577`；**工作树不干净**：`idgate.c/h` 有未提交的
  0x0152/0x0153 白名单修改（真实语义 +7/−2；其余是 CRLF 噪声）。
- `origin/main` @ `f78a2ad` 是另一条线（navv10：9 页 + Camera 页、level-2 真读写、466 断言），
  **没有** LUT/守卫/安全闸门，也**从未上真机**。
- 构建入口：只能 `build_navv4_local.sh`（`build_navv4.sh` 缺 fuse/idgate/payload_verify/lut3d 对象，
  链接会失败）。
- `lut3d-static` worktree（`<兄弟工作树>-lut3d`）停在 `eeb7c03`，
  其 8 个 `lut3d_exp` intent-to-add 文件与 `5442577` 已提交内容逐 blob 相同；是重复工作树，可清理。

### 1.3 已验证 / 未验证（菜单相关）

| 能力 | 状态 | 证据 |
|---|---|---|
| 11 页菜单、翻页/编辑、中文 | ✅ 真机 | `page=10 pages=11`、`edits=1` |
| 按键/触摸隔离 `SWALLOW=3` | ✅ 真机 | `kswinst=3 kswst=0` |
| LUT 页 + apply（预览 + JPEG） | ✅ 真机 | `apwrite=295`、`apwflags=7`；PANA4258/4263/4272 |
| 安全闸门 FUSE/SAFE/IDGATE + GX9S | ✅ 真机（FUSE/IDGATE） | `stage=2 fail=0 refuse=-`；SAFE/连续 fail 路径未测 |
| 主动呼出（退出后再进） | ✅ 真机（N12，2026-12-10；见 §10） | Fn2 退出后长按 AF/AE 0.5–0.8 s 可重开；`reopen=4`、`reopenf=0` |
| 相机设置真读/真写 | ❌ 真机；✅ 离线 | navv10 24 读/22 写，从未上机 |
| `p_ui_call` / UI 任务 | ❌ 真机；✅ 离线 | `uihook=0`；`out/card-ui-n1` 基于旧载荷 |
| 多表实时切换 | ❌ 真机；✅ 静态 | 2 表包 `out/NOVALUTS_2lut.bin` |
| `0x05` vs `0x07` 纯亮度 A/B | ❌ | 当前只有 0x07 单表真机 |
| LUT3D_HOOK | ❌ 真机；✅ 静态 95/0 | 默认 0，与 LUTAPPLY 互斥 |

---

## 2. 上游 NOVA 的实现（GX80，作为“正确形状”的参照）

### 2.1 按键与菜单开关：常驻 `key_after`

- 站点：`KEY_SITE 0x1651da`（`bl key_scan 0x164f82`）；bring-up 时
  `install_key_hook()` 用 B.W 换成常驻 `key_tramp`（`.nova-src/developer/src/fw.c:25,445-459`；
  `tramp.S: key_tramp`）。
- `key_after(u32 *ks)` 在固件按键任务里、每次扫描后运行：
  - 菜单关闭时：长按 `COMBO_KEY = {MENU, DISP, Fn1}` 约 `HOLD_SCANS=55`（≈0.55 s）→
    `q_push(0x80000000)` → 菜单任务 `menu_open()`；短按在松手后回放给相机 8 个扫描周期。
  - 菜单打开时：方向键边沿入队、按住重复、拨盘 `ks+0x26/+0x2a` 滚动并清零；
    `ks[0]=ks[1]=0`，相机收不到按键。
  - **心跳**：`S.heartbeat` 1.5 s 不更新就停止碰按键并交还屏幕（`fw.c:195-255`）。
- `menu_close()` 只清 `g_open/picker/...`，**不卸载钩子**（`menu.c:211-218`）。
- 结论：上游“退出后仍可呼出”不是交换钩子常驻，而是**按键钩子常驻 + 菜单开关只改状态**。

### 2.2 设置通道：`p_ui_call` + 固件 level-2 commit

- `p_ui_call` = `ui_hook_enable()` + `ui_call()`（`fw.c:289`）。UI 钩子在 UI 任务
  `msg_recv` 调用点（`native.c:36-120`），把 job 排进 UI 任务，在两次 `msg_recv` 之间执行。
- `nm_set`：校验 item/value/行 state/value state/非录制/签名 → `p_ui_call(nm__job, JOB_SET, i, v, seq)`
  → job 填 `G_BLOCK`、`p_call(l2_handler)` → 读回（`natmenu.c:207-300`）。
- 上游文档：S9 菜单 145 个原生设置（158 placements），**84 个直接**经 level-2 commit，
  **61 个交接**给固件自己的屏幕（`DEVELOPERS.md §5.4`）。
- 关键纪律：写必须在 UI 任务里；直接写设置结构体只会改数据，不触发 setter 副作用。
- 两套菜单：NOVA 自有 `menu.c/pages.c` 与 S9 风格 `s9menu.c + natmenu.c`；`menu_open()` 在
  S9 开启时走 `s9_open()`（`menu.c:212-219`）。

### 2.3 上游安全模型（与 GX9 的差异）

- bring-up 时 `fwid_detect()` 读 4 个 program 字；固件不符只建 inert 任务，不钩/不补丁/不读文件
  （`fwid.h:1-36`、`fw.c:426-489`）。
- 按键钩子是“按需安装”规则的**例外**：`ENGINEERING-NOTES.md:386-404` 标为 always，
  `fw.c:458` 在 bring-up 无条件安装。
- `unhook.h` 有**运行时 journal + 静态站点表**，热重启（关机不清 RAM）时逐字节还原固件补丁；
  `p_code_patch` 先 journal、IRQ 锁、全核 I-cache 同步。
- **兄弟/GX9 没有移植这个 journal**：`code_patch.c:19-27` 明写 `JOURNAL NOT PORTED`，
  原字节由各调用者保存、release 时恢复；断电/换卡后不会像上游那样自动回滚。
  这是当前安全模型的真实缺口（详见 §5 P2）。

### 2.4 其它与菜单相关的上游能力

- 显示所有权：冻结交换漏斗 `0x964408` + 可见性 applier（`disp.c`）。
- HUD/状态条/构图框（`hud.c/ovl.c`）：GX9 未定位 present 钩子。
- 菜单主题（`theme2.c`）：GX9 只定位到调色板（B 级），widget/布局表未定位。
- 文件层：评级 XMP、MP4 容器后处理、`NOVA.CFG` 原子写（`NOVA.NEW` → 读回 → 改名）。
- 视频：29:59、4K 24p、码率、隐藏画质、open gate、Synchro Scan——GX9 多数地址未定位，非当前主线。

---

## 3. 兄弟 gx9-nova-menu 的两条线

### 3.1 `f2b-lut-apply-hook`（真机线，我们的当前卡）

- 11 页 / 47 行 / **417 静态值**（`build-info.txt` 与 `test_navv5_pages.py` 的口径）。
  兄弟 README 仍写“6 页/28 行/121 值”（过期）；主项目文档写“432 值”，那是 LUT 行
  展开为 `Off + 15 张表` 后的运行时口径（15 表包 `NOVALUTS_fixed.bin` 33,188 B）。
  **当前单表卡（`NOVALUTS.BIN` 2,220 B，count=1）实际是 418 值**（417−1+2）；
  真机日志只证明 `pages=11`。LUT 页的值由 `lut_values()` 运行时填，不在 417 里。
- 菜单值持久化：只有 `nav_store_v4` 的 4 个 Interface 值（`LANG_IDX/MENU_STYLE/S9_GUIDE/ACCENT`）
  写 `NOVAUI.CFG`；**没有相机设置写路径**。
- 按键：交换钩子冻结期间每帧读一次 `0x062191A8`；退出 `unhook()`；无 0x041B5C12 钩子。
- LUT：apply 入口钩 `0x0403E990` → relay `0x04758010`，每次 apply 写 `image+0x14E4`；
  `LUTFLAGS=0x07`、签名 serial、多表 repack、`LUTPROBE` 零写、`LUT3D_HOOK=0` 调用点钩。
- UI：`native_gx9.c` 已实现 `nv_ui_recv`/`ui_call`/`ui_wait`/`ui_wake`/`p_ui_call`，
  `UIHOOK=0` 默认，**未上真机**。
- 安全：FUSE/SAFE/IDGATE 默认全开 + GX9S 40 B 尾；`1cda2a30` 真机通过。
- 已知代码问题：`nav_lut_apply_prepare()` 在 `nav_lut_sel()<=0`（选 Off）时会强制 `nav_lut_set(1)`，
  即 `LUTAPPLY=2` 下 Off 可能不能真正关闭 LUT（`nav_lut_img.c:352-368`，未列为缺陷，需产品决定）。

### 3.2 `origin/main`（navv10，设置线）

- navv9（9 页 / 47 行 / 147 值，纯预览）+ 第 10 页 **Camera = 相机自己的第 0 页**（32 行）。
- 页 0：**24 行真读**（22 REAL + 2 GATE），**22 行真写**；
  写路径 = `G_BLOCK 0x0613B0E0` 填 `page/item/value/level=2/table=0x05EB08E0` →
  `p_call(0x04270043)` → 回读；位域由固件 `bfi` 读-改-写。
- 9 个 `sub==0` 行 + `0x1F` 走 level-1：`p_call(0x04270042)` + `level=1` →
  固件打开处理器 `0x0426F412`；`P0L1=1` 会解除冻结交出屏幕（交接时序未证实）。
- 离线证完 **19/22** 行的写→回读→还原；3 行写不进（`0x1A ISO Limit`、`0x36 Shading Comp.`、
  `0x07 Stabilizer`），失败时显示真值 +“未生效”。
- **未接 `p_ui_call`**：`plat_gx9.c:100` 仍是返回 `-1` 的空桩；写路径是载荷上下文里的同步 `p_call`。
- 466 断言；产物 `GX9LDR_NAVV10.BIN` 221,448 B / `8a390f05…`；**从未上真机**；无 LUT/守卫/闸门。

### 3.3 两条线的差异（菜单视角）

| 维度 | f2b（真机） | navv10（离线） |
|---|---|---|
| 页面 | 11 页 / 47 行 / 417 值（含 LUT 页） | 9 页 / 47 行 / 147 值 + Camera 32 行 |
| 相机设置写 | 无 | 22 行（离线） |
| LUT | 预览 + JPEG 真机 | 无 |
| 安全闸门 | FUSE/SAFE/IDGATE + GX9S 真机 | 仅 GX9S |
| UI 任务 | 原型（未上机） | 空桩 |
| 显示冻结/守卫 | alpha 50% + clean/invalidate + PL0 + retry（真机） | 无 |
| SMP 修复 | IRQ 锁 + 广播 I-cache（真机行为不变） | 自有 SMP 发布（离线） |
| 冲突面 | — | merge 5 文件：README、check_navv4.py、navanav.c、osd_off.c、v4-edits.patch |

---

## 4. 差距矩阵（“菜单”到底还缺什么）

| 能力 | 上游 NOVA | navv10 | f2b/当前卡 | 结论 |
|---|---|---|---|---|
| 菜单 UI/翻页/编辑 | ✅ | ✅ | ✅ 真机 | 已够用 |
| 退出后再呼出 | ✅ 常驻键钩子 | ❌ | ✅ 真机（N12；见 §10） | 已关闭 |
| 相机设置读 | ✅ | ✅ 离线 24 行 | ❌ | 先上 navv10 只读 |
| 相机设置写 | ✅ 84 行 | ✅ 离线 22 行 | ❌ | **P1 主目标** |
| 原生屏幕交接 | ✅ 61 行 | level-1 未证 | ❌ | 后置 |
| LUT 硬件 | ✅ | ❌ | ✅ 真机 | 已领先 |
| 安全闸门 | ✅ 安装器 | 仅自校验 | ✅ 真机 | 已领先 |
| 页面/值数量 | 145 设置 + 11 页 | +32 Camera | 11 页/417 值 | 合并即 79 行+ |
| 持久化原子写 | ✅ | — | 4 键，无原子写 | P2 |
| HUD/主题 | ✅ | ❌ | ❌ | 未定位，后置 |

---

## 5. 推荐路线（每一步都给“第一步 + 判据”）

### P0-0 收口可复现性（半天，先做）

1. 在兄弟仓库把 `idgate.c/h` 的 0x0152/0x0153 修改**提交**（只提交语义改动，避免 CRLF 噪声）；
   README 同步为 `1cda2a30… / 229,776 B`。
2. 把 `5442577` 之后的源码快照（或至少 f2b 分支）导出到本仓库 `patches/`，或明确记录
   “当前卡只能由兄弟工作树重建”。
3. 清理 `lut3d-static` 工作树的重复 intent-to-add（内容已在 `5442577`）。

**判据**：从干净 HEAD 构建出的 BIN 与本机 SD 卡一致，且能通过 IDGATE。

### P0-1 常驻按键钩子（N12）——解决“Fn2 退出后不能呼出”

**为什么现在能做**：GX9 的键扫描站点已经定位，且 `LUTKEEP=1` 已证明载荷代码在菜单退出后仍能
常驻执行（apply 钩子在退出后继续写）。

- **站点**：`0x041B5C12`，原字 `ff f7 48 fe`（`bl 0x041B58A6`）；这是上游 `KEY_SITE` 的 GX9 等价物
  （兄弟 `reports/key-input-gx9.md` §0/§2：唯一调用点、7 份 dump、CERTAIN）。
- **键结构**：`0x062191A8`，`+0` 是 u32 合并掩码；`+0x2e/+0x32/+0x36` 是 GX9 的转盘差值对
  （**不是**上游的 `+0x26/+0x2a`，移植时要改）。
- **跳板**：站点到 `0x04758030` 的距离 `0x5A241A`（约 5.6 MiB，B.W 可达）；新 BL 字节
  `a2 f1 0d f2`（半字 `f1A2 F20D`，已用 `llvm-objdump` 对 `bl #0x5A241A` 独立复核，
  并用 `out/fw15/program.bin` 确认站点原字 `0xFE48F7FF`）。`0x04758030` 在 FF 尾部/安全区，
  与现有 relay `0x04758000/10/20` 同区。
- **C 形状**（照上游 `key_tramp`）：
  ```
  wrap(ks):
      r = ((int(*)(u32))0x041B58A6|1)(ks);   // 先跑固件自己的扫描
      gx9_key_after(ks);                      // 再跑我们的状态机
      return r;
  ```
- **状态机（建议最小版）**：
  - 菜单关闭：先等 `ks[0]==0`（松手）再重新武装；长按 **AF/AE（0x400）** ≥ 约 0.6 s → 置 `want_open`。
    AF/AE 是当前 AWAY 已验证的呼出键（v7/v8 用户确认）。注意它本身会触发 AE/AF 锁定：
    keyswallow 在菜单打开期间静音发布者，松手时相机可能看不到释放；`keyswallow_release()`
    会等 mask=0 再恢复，恢复后第一条记录应是释放——**真机必须确认锁定状态会解除**；
    若不会，改用 DISP 或 Fn1 并补“按住隐藏/短按回放”（需要解决 GX9 记录不读 mask 的问题）。
  - **避免退出/呼出同键打架**：当前卡 `KEY_BACK=0x480` 含 AF/AE，按 AF/AE 也会退出菜单；
    常驻钩子卡应把 `KEY_BACK` 改为 **`0x80`（仅 Fn2）**，并保留“退出后必须先松手再武装”的
    `wait_release` 门，防止同一次长按退出后立刻又弹回。
  - 菜单打开：不碰 `ks[0]`（我们的 `hook_swap` 仍靠它导航）；相机侧静音继续用 `keyswallow`
    的发布者补丁 `0x041B4EE4`。
  - 退出（Fn2）：`unhook()` 只拆交换钩子，**键钩子常驻**；下一次长按 AF/AE → 重装交换钩子 +
    keyswallow + osd_off，置 `st.repaint=1`，下一次交换 `compose()`。
  - **心跳**：键钩子每次扫描检查载荷心跳（由 `hook_swap`/菜单任务递增）；>1.5 s 不更新则
    停止动作并恢复键站点（上游 `fw.c:195-255` 的安全模型）。
  - 后续可选：照上游用 MENU/DISP/Fn1 + “按住隐藏、短按回放”；这需要解决 GX9 上
    `ks[0]=0` 并不能瞒过相机（相机读 `key+0x50` 记录）的问题，**不是第一版必须**。
  - 另一个按键处理站点是 `0x041B5C2C`（`bl 0x041B5150`，本机字节 `ff f7 90 fa`，
    已复核为 `-0xAE0` → `0x041B5150`）。它来自第三方 Muyky/gx9-film-test 的 README
    （不是 issue #1 正文；`PROGRESS.md` §1.13 有记录），属于**第三方自述、非硬证据**；
    可作为“选择性吞键/组合键”的后续钩点，第一版不需要。
  - **载荷生命周期/失效路径**（critic 重点）：`navanav.c` 明写 `LUTKEEP` 不得默认 1，
    因为钩子越过载荷生命期可能跳进“已被下一个载荷替换”的代码。键钩子同样必须：
    扫描心跳 >1.5 s 就停止动作并恢复站点；安装前校验原字 + 邻字；`PERSIST` 默认 0；
    异常时拔电池 ≥10 s。不要把它做成默认常驻。
- **不要**继续给 AWAY 打补丁：AWAY 的 `blank_osd` 会清掉相机 OSD 信息，且离开 AWAY 后仍无钩子。
  常驻键钩子上线后，AWAY 可以退役（`AWAY=0`）。

**卡与判据**：
- 新 CFG 例如 `PERSIST=1`（默认 0 保持旧行为）；IDGATE 增加键站点原字检查（`0xFE48F7FF`），
  并按项目规则核对邻字 `+4 = 0x225449BB`、`+8 = 0xF1013150`（本机镜像实测）。
- 真机：插卡 → 菜单出现 → Fn2 退出 → 相机边缘信息（曝光/直方图）正常 → 长按 AF/AE ≥0.6 s →
  菜单回来；连续 3 次；日志 `reopen=1/2/3`、`keyhook=0`（安装成功）、`awayn=0`。

### P1-1 `p_ui_call` 真机（N1）

- 用当前 `f2b` 树重建 UI 测试卡（**不要**再用旧的 `9f20d762` 卡），`UIHOOK=1 UITEST=1 LUT=0`，
  保留 FUSE/SAFE/IDGATE。
- 判据（来自 `out/card-ui-n1/README.md`）：`uihook=1 uist=0 uiok=0 uirecv>0 uijobs>=1 uitk>0
  uiself=1 uiq=0`；菜单/显示不崩；`apcalls=0`。
- 失败处理：`uist=-1 站点字节不符 / -2 BL 不可达 / -3 relay 回读失败 / -4 写入回读失败`；
  `uirecv=0` 且 `uiwk=0` 时不要重复测，先看唤醒消息。
- **这是 navv11 写设置的前置**：写必须排进 UI 任务，不能沿用 navv10 的同步 `p_call`。

### P1-2 navv11：f2b + navv10 的 Camera 页

**合并**（不是把 f2b 改写成 navv10）：
- 新 worktree/分支（如 `feat/navv11-camera`），从 f2b `5442577` 起，`--no-ff` 合并 `origin/main`；
- 解决 5 个冲突：`navv4/README.md`、`check_navv4.py`、`navanav.c`、`osd_off.c`、`v4-edits.patch`；
- 采纳 origin 的 **P0 hook-safety**（trampoline 不擦、install 收养 OUR_PATCH、restore 回读），
  保留 f2b 的 LUT/AWAY/闸门/SMP/UI；
- 重新生成 `v4-edits.patch`，更新 `check_navv4.py` 的 hunk 钉子与 pin。

**页面索引**：f2b 的 **0-based 页 10** 是 LUT（真机日志 `page=10 ui=LUT`，角标第 11 页），**不要动**；
Camera 追加为 **0-based 页 11**（角标第 12 页；`MAX_PAGE 10→11`），保持 `PAGE=/SEL=` 与旧日志语义不变。

**数据/写路径**：
- 直接用 navv10 的 `page0_fields.h`（`items.json` sha256 钉死）、`page0_page.c`、`page0_live.c`；
- 在 f2b 的 `nav_page_t`/`ui.c` 里做成**动态页**（LUT 页已有 `lut_values()` 动态值的先例）；
- REAL 行：SET 确认 → **排 UI job**：设置 `G_BLOCK` → `p_call(0x04270043)` → 回读字段 →
  结果回传菜单显示“已生效/未生效”；UIHOOK 未启用时只读，不假装写成功；
- GATE/NONE 行：标 `*`，暂显示“需原生屏幕”；level-1 交接后置（需要先解决“释放冻结 →
  相机画屏 → 重新冻结”的时序）。

**上机分期**（每步单独卡）：
1. `REAL=0`：与当前 f2b 卡逐字节/行为等价（菜单/LUT 不变）；
2. `REAL=1 P0W=0`：Camera 页出现，24 行只读；与相机自己的菜单逐行对照；
3. `P0W=1`：先只开 1 行（Aspect Ratio `0x0C`，A 级字段 `mirror+0x48C`），SET → 回读 → 相机菜单同步变化；
4. 再开 22 行；3 行写不进的保持“未生效”；
5. level-1 原生屏幕最后做。

**判据**：`p0rd n=24 map=21 unk=3 none=8`；`p0wr ok=1`；屏幕 3:2 且相机自己的菜单也变 3:2；
写后回读一致；失败行显示真实回读值。

**快速验证分支（不改代码）**：如果只想先确认“GX9 能不能真读/真写”，可以直接用
origin/main 的 `GX9LDR_NAVV10.BIN` 按 `analysis-navv10-integration-2026-12-09.md` §2 的三卡顺序
（探针v3-安全 → 设置读取 → navv10-真读写）上机。代价：navv10 没有 FUSE/SAFE/IDGATE，
只有 GX9S 尾；只读前两张卡风险低，第三张写卡要单独评估。这条分支验证的是“字段映射”，
不是最终产品卡。

### P1-3 菜单内容：从“预览页”到“真设置页”

- 近期只做 Camera 页（页 0），它是 A 级字段最完整的一页。
- 下一步再扩到 **页 9（录像菜单）**：与页 0 共用 commit `0x0426E066`；兄弟报告称 22 行里
  18 行进 case、17 行有字段，但 `Rec Quality 0x08` 的 `sub==0` 被闸门拒；需要先找回复核
  `page-map-others-2026-12-09.md`（本地没有）。
- Photo Style 行注入：GX9 表 `0x844CB6B4`（59 行）、tone `0x844CAEFE`、请求 `settings+0xFBC`
  已 A 级；先做只读映射，再决定是否写。
- 上游非 LUT 的纯文件层 P0：**播放评级 XMP**（`g9_rating.c`）、**`NOVA.CFG` 原子写**；
  可作为 Tools 页的两个低风险动作行。注意评级不是“换个 fs_* 地址就行”：
  上游还依赖 DCF 状态 `0x03e213e0`（“最后一张”/后缀），GX9 的对应结构**未定位**，
  要先补这一条（`g9_rating.c:205-245,328-380`）。
- 视频规格（29:59/码率/隐藏画质/open gate）多数地址未定位，**不要先做**。
- 如果走旧的 N2 路线（Metering `0x04016008` / Focus `0x040265CC` / Quality `0x04026C78`
  三个 setter）：它们在 `patches/gx9-nova-menu/README.md` 0003 条里**全部 `verified=0`**，
  只是候选。先离线验证“值→raw→回读”，再排 UI job；不要直接上机写。

### P2 其它（可并行、非阻塞）

- **移植上游 `unhook.h` 的运行时 journal**：热重启（关机不清 RAM）时逐字节还原补丁；
  当前 `code_patch.c` 明写未移植，断电/换卡后 RAM 补丁不会自动回滚。对常驻键钩子尤其重要
  （钩子常驻后，异常路径必须能自己让出）。
- LUT 余项：`0x05 vs 0x07` 纯亮度 A/B、2 表实时切换、`LUT3D_HOOK=1`、`LUTPROBE` 上机、
  评估 `nav_lut_apply_prepare()` 的 Off 行为。
- 触摸后 AF 框复验、`0x8407D030` 刷写、SMP 跨核直接证明（MPIDR/ACTLR）。
- 10bit：只在“档位 enable 数据源”方向做静态研究，不作为菜单主线。

---

## 6. 文档更正清单（现状与文档不一致）

> 本表是当日午前的核查记录；其中 README/INDEX/out/README 的多数条目已在本轮
> （2026-12-10 晚文档刷新）修复。当前卡以 README §2 为准（组合卡 `88bac8f7…`，待上机）。

| 位置 | 现文 | 实际 |
|---|---|---|
| `README.md:46` | 修正版“待复测” | `1cda2a30` 已于 2026-12-10 上机通过 |
| `README.md:123-125` | 推荐 `card-lut-guard4-grhi`（v4） | 当前卡是安全闸门 `1cda2a30` |
| `docs/INDEX.md:61` | 安全闸门卡“待复测” | 已通过（LUT 0x07） |
| `out/README.md:28/30` | LUT 静态/安全闸门卡“未上机” | 0x07 路径与闸门已上机 |
| `out/analysis-project-status-2026-12-10.md:3` | 当前卡是 v4 `42da7011` | `1cda2a30`（§9 已写） |
| `GX9-地址表-v0.md:1671` | `KEY_SITE` 未定位 | GX9 `0x041B5C12`/`0x041B58A6`（兄弟 A 级 + 本机字节复算） |
| `patches/gx9-nova-menu/README.md` | 8 个补丁/217,800 B/`086a1c62` | 已到 `5442577`/229,776 B/`1cda2a30`，且 idgate 修正未提交 |
| 兄弟 `port/gx9/navv4/README.md:8-10,32,57` | 229,780 B/`bac6338b`；6 页/28 行/121 值；“未上真机” | 229,776 B/`1cda2a30`；11 页/47 行/417 值；已上机 |
| `out/analysis-project-status-2026-12-10.md:80`、`PROGRESS.md:697`、`out/lut-static-report-2026-12-10.md:52` | 旧产物 229,780 B / `bac6338b` | 修正版 229,776 B / `1cda2a30` |
| `out/lut3d-hook-report-2026-12-10.md:20` | “新目录不进编译/未接 navanav” | 已接线并包含在 `5442577` |
| `out/analysis-navv10-integration-2026-12-09.md` | 冲突 3 文件；20 个独有提交 | 当前 5 文件；23 个独有提交 |
| `nav_pages_v4.h:39` / `ui.h:48` | 12 页 / 6 页 | `nav_page_count()=11`（真机 `pages=11`） |

> 建议：先改 `PROGRESS.md`/`README.md` 两个事实源，再同步 `docs/INDEX.md`/`out/README.md`；
> 旧卡描述加“历史”横幅，避免下一次会话再次读错。

---

## 7. 风险与边界

### 7.1 不要做（本轮明确排除）

- **不要继续给 AWAY 打补丁**：`blank_osd` 清整块 OSD，且离开 AWAY 后仍无钩子；常驻键钩子是替代路线。
- **不要把 navv10 的同步 `p_call(0x04270043)` 直接搬进交换钩子**：上下文不同，先经 UI 任务。
- **不要照搬上游 `natmenu_table.inc`**：它是 GX80 v1.2 生成物，GX9 的 item/page 空间不同。
- **不要先做视频规格/10bit**：多数 GX9 地址未定位，收益/风险比差。
- **不要用 `build_navv4.sh` 构建当前树**：缺对象，会链接失败；只用 `build_navv4_local.sh`。

### 7.2 技术风险

- **写设置的上下文风险**：navv10 的同步 `p_call(0x04270043)` 从未在真机跑过；固件自己在
  UI/键任务里调它。我们的菜单在交换钩子（显示任务）里跑，直接调可能重入。**先做 N1，
  再把写排进 UI 任务**；不要因为 navv10 离线 466 断言就认为真机安全。
- **常驻键钩子的生命周期**：`LUTKEEP` 已证明载荷代码可在 `entry()` 返回后继续执行；
  但键钩子的心跳/自恢复必须做，否则载荷任务死亡后键钩子会一直吞键。
  安装前校验站点原字；IDGATE 增加该站点检查；异常时拔电池 ≥10 s 清除。
- **安全闸门**：FUSE 会写 64 B 卡文件，偏离“只改 RAM”；如要保持纯 RAM，`FUSE=0`。
  当前卡 `LUTKEEP=1` 是测试模式：它不仅让 apply 钩子在正常退出后继续写，**在 REFUSE/守卫
  失败时也会留在 RAM**（2B3b 的 `why=0x16` 就是这样）；日常使用前要改回 0 或拔电池。
- **签名缓存**：LUT 换表必须换签名 serial，否则固件按“已应用”跳过；拔电池才能清 shadow。
- **单台国行 GX9 / 固件 0x0153**：所有判据只对这一台负责；IDGATE 白名单要按实测版本扩展。

---

## 8. 依赖关系（谁阻塞谁）

```
P0-0 提交 idgate 修正
  └─> 所有重建（P0-1 / P1-1 / P1-2）

P0-1 常驻键钩子  ── 与 P1-2 都改 navanav.c：串行，不要并行改同一文件
P1-1 UI N1 卡    ──> P1-2 的“写”阶段（读阶段不依赖它）
P1-2 Camera 页   ── 读阶段（REAL=1 P0W=0）先于写阶段（P0W=1）
P1-3 页 9/Photo Style/评级 ── 依赖 P1-2 的字段映射工具链；评级额外依赖 GX9 DCF 状态
P2 LUT 余项 / journal ── 独立，可并行
```

---

## 9. 一句话行动建议

**先提交 idgate 修正（P0-0），再做常驻按键钩子卡（P0-1）；同时重建 UI N1 卡上机（P1-1）。
这三件事都不依赖 navv10。之后再合并 navv11，把 Camera 页的真读真写带进真机卡（P1-2）。**

---

## 10. 2026-12-10 执行记录（本轮）

- **P0-0 完成**：兄弟仓库 `f2b-lut-apply-hook` 提交 **`46741c6`**（idgate 白名单补 0x0152/0x0153 +
  navv4 README 同步）；从干净 HEAD 全量重建得到 **`1cda2a30…`**，与 SD 卡一致；
  `lut3d-static` 重复 worktree 已删除。
- **P0-1 实现**：兄弟仓库提交 **`2a6a941`**：新增 `keyhook.c/h`（站点 `0x041B5C12`、
  relay `0x04758030`、**半字对齐站点用两个 16-bit 存储**、BL `a2 f1 0d f2`）；
  `navanav.c` 增加 `PERSIST=1`、`nav_reopen()`、`nav_keyhook_event()`、`stub_tmp`
  （避免键任务栈上 104 B）；`idgate` 在 PERSIST 时检查键站点；`check_navv4` 增加第 19 组；
  日志新增 `persist/keyhook/kh_n/reopen/reopenf`。
- **构建**：全量 **442/0 + 406/0 + 38/0 + 423/0 + 167/0 + 124/0**；产物
  **231,248 B / `88bac8f77471b15a61b157efdabeb713e6899c34fc377f5b16236a4b13e4f41e`**；
  FAST 与全量逐字节一致。FAST=1 现在是默认迭代路径（见 `README.md` §5.1 / `PROGRESS.md` §11）。
- **卡包**：`out/card-n12-keyhook-2026-12-10/`；SD 卡已写入（GX9LDR + NOVALANG + CFG）。
- **2026-12-10 上机通过**：日志 `out/hwlogs/20261210/N12-KEYHOOK-88bac8f7.NOVAHOLD.LOG`
  `persist=1 keyhook=0 kh_n=3105 reopen=4 reopenf=0 awayn=0 kswinst=3 kswst=0`；
  用户确认 Fn2 退出后 AF/AE 半秒长按可呼出、可多次复现。**P0-1 闭环。**
- **LUT 未生效说明**：N12 测试卡 `LUTAPPLY=0` 是隔离设计，菜单能选表但没装 apply 钩子。
  组合卡 `out/card-n12-lut-2026-12-10/` 已备（同一载荷；`LUTAPPLY=2`、`LUTKEEP=1`、
  `LUTSEL=1`、GR-HI 单表），待上机验证“选表 → Fn2 退出 → 取景仍有 LUT”。
