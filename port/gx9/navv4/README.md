# navv4 — NOVA-GX9 载荷（v3 + 两个缺陷修复 + 两页新菜单 + OSDOFF）

本目录是**纯新增**产物：`port/gx9/navv3/` 的完整副本作为起点，只改本目录内的文件。
`navv2/`、`navv3/`、`novahold/`、`novanav/`、`hookdraw/`、`repo/` 全部是只读输入；
`build_navv4.sh` 在构建前后各校验一次受保护目录清单（`out/protected-before.txt`，642 个文件的
路径/大小/mtime）和已发布 BIN 的 sha256，任一变化即拒绝出包。

- 产物：`out/GX9LDR_NAVV4.BIN`（GXLD + 40 B `GX9S` 尾，入口 `0x00A13009`，Thumb）
  **229,776 B / sha256 `1cda2a307f86042b05016edfbb05ef48e62e96a4fc1f4b11dd910f93f86a3d42`**
  （裸包 229,736 B / `ee55392f…`；封尾 fmt=1、abi=1、fw_ver=0x0151、flags=0；2026-12-10 12:06 重建）
- 构建：`sh port/gx9/navv4/build_navv4_local.sh`（本机；`NOVA_CJK_FONT` 指到 Noto Sans SC）
- 证据：`port/gx9/navv4/out/build-info.txt`、`navanav.disasm.txt`、`navanav.readelf.txt`

> **2026-12-14（navv29）**：当前产物 **259,008 B / sha256 `9bac30be…`**，12 数据页 /
> 7 条 L1 rail / 48 行 / 409 值；完整构建 EXIT=0（静态 562/0、pages 198/0、navv5 114/0、
> gate 37/0、A3 71/0、FDL 55/0）。本版把入口闸门改成 **tick 无关**（静默载荷 RAM 常驻；见下节
> [navv28](#navv28-静默载荷-ram-常驻tick-无关入口闸门2026-12-14)），并把 `payload_verify` 失败写成
> `when=badseal`；navv28b 补齐常驻后的唤回（`nav_reopen` 先刷新 tick 派生状态再 `install()` 等）。下方 256,336 B / `09e691bd…` 等数字是 2026-12-14 早先（navv25）的构建记录。

## navv15 安全闸门移植（2026-12-10）

以 `gx9-nova-menu` 的 `navv15` 为来源，把三道**装前闸门**和载荷自校验移植到本分支。
默认全开；`FUSE=0 SAFE=0 IDGATE=0` 时回到旧行为（载荷仍保留 `GX9S` 自校验）。

| CFG | 默认 | 作用 | 拒绝码 |
|---|---|---|---|
| `FUSE=1` | 1 | 卡根 `a:\GX9BOOT.RUN`（64 B）记录 boot/fail/stage；连续 3 次“ARMED 但未到 READY”后不再装钩；写后整份回读 | `why=0x31 refuse=fuse` |
| `SAFE=1` | 1 | 卡根存在 `a:\GX9SAFE.TXT`（内容不读）→ 零钩子 | `why=0x32 refuse=safefile` |
| `IDGATE=1` | 1 | 版本字 `0x03F60002 ∈ {0x0151,0x0152,0x0153,0x0154}`、机型串 `DC-GX9` @`0x03F1C020`、loader 钩字 `0x0407D030`、本飞要装站点的原值（swap `0x0480A442`；`SWALLOW!=0` 时 `0x041B4EE4`；`UIHOOK=1` 时 `0x03F6D5B4`） | `0x33` 版本 / `0x34` 机型 / `0x36` loader / `0x35` 站点，`refuse=idgate` |

- **`GX9S` 自校验**：`payload_seal.py` 在裸包后追加 40 B（fmt/abi/fw_ver/len/crc32/flags）。
  `entry()` 第一件事校验；`rc==0` 运行，`rc==1` 且文件恰好在 GXLD size word 结束（旧格式）也运行，
  CRC/长度/魔数/尾部任一不符 → `return 0` 到 stub 的 `.Ldone`，即原厂路径，**不写卡、不补丁**。
- 日志新增 `seal= fuse= boot= fail= stage= refuse=`；拒绝时 `stub=0` 且没有任何固件写。
- 已验证（离线，本机 unicorn）：novahold 回归 124/0、store 38/0、edit 406/0、pages 423/0、
  navv5 pages 167/0；闸门探针确认 SAFE/FUSE/IDGATE 六种拒绝码与正常飞行写 READY；
  GX9S 探针确认 sealed→`seal=0`、旧格式→`seal=1`、坏 CRC/坏长度/多余字节/截尾→无日志无卡写。
- **2026-12-10 上机通过**（`1cda2a30`）：`seal=0 stage=2 fail=0 refuse=-`、`GX9BOOT.RUN` 64 B。首版 `bac6338b` 曾因本机版本字 `0x0153` 不在白名单被 `why=0x33` 拒，已补 `0x0152/0x0153`。FUSE 是卡上持久状态（同一张卡才有连续计数）。

## navv26 同一次开机内的 entry 闸门（2026-12-14）

卡加载点 `0x0407D030` 在媒体事件回调里，只在媒体 type 0/2（相机写卡）分支执行；
每次命中都会 `fs_read` 1 MiB 并同步调用 `entry()`，没有幂等闸。Wi-Fi 连接（手机点连接）
会产生同样的写卡媒体事件，于是同一次开机内第二次进入 `entry()`：`init_mem()` 清零 `.bss`、
`leftover_recover()` 恢复刚装上的 funnel 钩子、第二次 install/compose 与仍在运行的
`hook_swap` 并发 —— 真机表现为卡死 + 自动重启。冷启动后再热重启一次才复现，是因为那一次
载荷才真正被媒体事件加载（菜单/LUT 才生效）。

- `entry()` 第一条：`bootgate_enter(status)`；同 boot 重复进入直接 `return 0`（原厂路径），
  不写日志、不读卡、不碰 `.bss`、不装钩子。
- 闸门状态在 `loader_status.user[0..3]`（`0x03E9F100+0x10`），**不在 `.bss`**；loader 只写
  `+0x00..+0x0C`，RAM 软关机不清，`sys_ticks` 每次开机从 0 开始。
- `payload_verify()` 通过后才 `bootgate_commit()`；坏镜像仍可在同一次开机内重试。
- 日志新增 `bprev=`（上一趟开机 `entry()` 次数；2+ = 媒体回调重入）与 `btries=`（loader 累计
  `0x0407D030` 命中数）。
- 门禁钉住顺序与存放位置（`check_navv4.py`）；反汇编确认闸门在 boot breadcrumb 之前。
- **navv27（诊断版）**：`bootgate_ls()` 同时接受 `0x03E9F100` 与 `0x83E9F100`；
  breadcrumb 写 `when=boot-lo/hi/other` 标出实际别名；repeat 分支写 21 B `when=repeat`。
- **实测（2026-12-14，三趟）**：navv25 现场 19 B `when=boot`；navv26 仍崩；
  navv27 + `LUTAPPLY=0 LUT=0 LUTKEEP=0` 仍崩，现场 **22 B `when=boot-lo`**。
  ⇒ status 低别名正确、闸门未误判 repeat、崩点在 boot breadcrumb 之后与 `when=boot-lut`
  之前（entry 中段 5 处卡 I/O 所在区间）。**entry 重入与 LUT apply 已排除。**
- 真机判据与风险：`docs/analysis/navv26-同boot-entry闸门-2026-12-14.md`。
- **边界**：闸门只挡 `entry()` 重入；loader 仍会先读 1 MiB。本次现场有 `when=boot-lo`
  说明 loader 读卡成功，崩点更可能在 entry 中段的卡 I/O 与 Wi-Fi 的 SD 并发，或
  `FLOAT`/`PERSIST` 两个常驻入口。

## navv28 静默载荷 RAM 常驻 + tick 无关入口闸门（2026-12-14）

navv26/27 的闸门把 `p_ticks()` 没倒退当作“同一次上电”；但 tick 字 `0x05ED1BF4` 是普通 RAM 字
（`0x03F6FDF4` 清零、`0x0428EAAC` 可写）→ tick 倒退时闸门 **fail-open**，在 Wi-Fi 握手里跑完整
entry。另有两条修正：QUIET 下 `when=boot-lo` → `when=boot-lut` 之间唯一静默 return 是
`payload_verify()` 失败（`avail=ls->bytes_read` 从未进日志）；navv27 的 `when=repeat` 写卡会在
每次拍照时截断日志。

- **新判据**（状态仍在 `loader_status.user[0..3]`）：`user[3]` = `image_build_id()`
  （GXLD size word ^ GX9S trailer CRC）。`user[0]==BG_MAGIC && user[3]==image_build_id() &&
  st.magic==NVNV && st.quiet==1 && cfg_probe_stamp()==cfg_stamp`（卡上 CFG 与这趟解析的 FNV 指纹
  相同）→ **repeat**：计数 +1、更新 `user[2]`、return 0；**不写卡、不 `init_mem`、不碰补丁**。
- **改 CFG / 换镜像 / 拔电池**（`user[3]` 不等或 `.bss` 死）→ 完整 entry。非 QUIET 流（`st.quiet!=1`）
  保留 navv26/27 的 tick 规则。
- `payload_verify()` 失败不再静默：写 75 B 级 `NOVA-GX9 when=badseal v=<vrc> av=<avail> sz=<gx[1]> t=<tries>`。
- 删除 navv27 的 `when=repeat` 21 B 写卡（`when=boot-lo/hi/other` 保留）。
- **慢读边界**：同镜像 + 同 CFG 的软关机重启不再重跑 entry（静默常驻；唤出走 keyhook→`nav_reopen`）；
  换 `NOVALUTS.BIN`/S5L/`NOVAUI.CFG` 不会自动重读（闸门只比 `NOVAHOLD.CFG`）。
- **navv28b（O16 同源修订）**：静默载荷常驻后，软关机热重启不再重跑 entry —— 所以常驻状态
  必须自己能唤起：`nav_reopen()` 在 `install()` **之前**刷新 `st.t0/st.open_t/frames/composed/
  repaint/away/dead`（否则软重启后 `hook_swap` 的 later-boot guard/3 s 看门狗会在 install 后的
  窗口命中 → `unhook()` → 唤不起）；`nav_keyhook_event()` 按住计时 tick 回退时重定基准；
  冷启动记录重试窗口 10 次/2.5 s → 100 次/10 s。
- **navv29（2026-12-14 晚）**：冷启动第二趟现场 `when=badseal v=1 av=258996 sz=258956 t=1`
  （卡文件完好、loader 读全长，但内存 trailer 不在）→ `vrc==PV_NO_TRAILER && avail==gx[1]+40`
  时用 `p_file_read("a:\GX9LDR.BIN", gx, 1 MiB)` 重读一次镜像再 verify（CRC 仍过整图），
  仍失败才写 badseal。
- **离线**：`test_navv4_gate.py` 37/0（G2 = tick 倒退仍 repeat 且不写卡；G4 改 CFG→完整 entry；
  G5 换 build id→完整 entry；**G6 = tick 回退 + repeat 后唤回仍装钩并画进前台**；
  **G7 = 内存 trailer 被抹 → 有卡文件时重读救回**）；静态 562/0；
  hunks 43/18/4/8/3 不变；栈 `entry` 帧 160 B。
- **上机判读**：不再复位 → 闭环；仍复位且 `when=badseal` → loader 短读；仍复位且停在
  `when=boot-lo` → 闸门后仍被完整执行，剩 keyhook/keyfilter/Wi-Fi 栈。
- 文档：`docs/analysis/navv28-常驻静默载荷-tick无关闸门-2026-12-14.md`。

## 新开机守卫（2026-12-13）

修"在 NOVA 菜单打开时关机，再开机取景白屏"。报告：本体仓库
`out/analysis-white-screen-osd-leftover-2026-12-13.md`。

- **事实**：GX9 软关机不清 RAM。菜单开着关机后，上一趟的钩子原样留到下一次开机，并在载荷
  重新进入**之前**动作：armed 的 `osd_vis_filter` 从开机起就在改固件的可见性记录；旧 `hook_swap`
  在第一次有效交换走进上一趟的释放分支（`osd_off_disarm(1)` 重放旧的 11 字记录，然后从显示
  任务写卡）。真机单变量对照：只把 `OSDOFF` 改成 0，4/4 次不白屏；原版 1/1 白屏。白屏时拍的
  照片正常，只坏显示输出。
- **`hook_swap` 第一条语句**：`st.t0` 非零且 `p_ticks()` 小于它，说明 tick 重新开始，这是后来的
  开机。此时只调 `leftover_recover()` 恢复站点并 `unhook()`，放行这一次交换。不重放、不写卡、
  不 compose。必须保持在 AWAY、LOGPERIOD、LUT push 和记录读取之前。
- **`osd_vis_filter`**：直接读 tick 字 `0x05ED1BF4`（`sys_ticks` 读的就是它），发现倒退就
  disarm，之后逐条放行。过滤器在关 IRQ、持锁 0x13 的上下文里运行，所以不调固件函数。
- **日志**：`stale=`（bit0 交换钩子、bit1 OSD 过滤器遇到过新开机）、`prevopen=`（上一趟关机时
  菜单还开着）。两者在 `init_mem()` 之前读取，且带 magic 判断。
- **门禁**：静态检查 466 → 477。新增的钉住：守卫是 `hook_swap` 的第一条语句；这条路径里不得
  出现 `log_final` / `osd_off_disarm` / `nav_persist` / `nav_release_all` / `compose`；tick 字进
  地址白名单；让位链的栈预算（168 B）。`test_navv4_edit.py` 新增 E14（16 项）与 E15（11 项）。
- **上机**：`f741f9e0…`（237,096 B）。2026-12-13 01:50–02:07 八趟都没有再白屏，其中 flight 18
  （关机时菜单开着）的日志是 `when=install verdict=HOOKED stale=1 prevopen=1 left=0 fail=0`，同一趟
  取景正常 —— 守卫确实被触发并让位。`stale=1` 只有 bit0：交换钩子先认出了新开机，过滤器在收到
  第一条记录之前就被 `leftover_recover` 恢复了站点。

## LUT 静态收口（2026-12-10）

在原有 LUT 路径上补了四件事，默认不改变已验证的行为：

- **`LUTFLAGS=0x05/0x07`**：默认 **0x07**（F2B2 真机用过 0x07；navv13 的 bit1 = Y-from-LUT）；
  `0x05` 保留给旧卡行为与上机 A/B。日志 `lutflags=` / `apwflags=`。
- **`LUTPROBE=1`**：只读读 kind0/kind1 的 slot 0/1 的 `unit/flags/value/mode/sig0/sig1`，零写。
- **多表重打包**：`nav_lut_set()` 通过 `nav_lut_select_hook` 触发 `nav_lut_apply_repack()`；
  serial 混入签名，选择 0 有显式 disable 路径。`NOVALUTS_2lut.bin`（2 条）结构已验。
- **`LUT3D_HOOK=1`**（默认 0）：`lut3d_exp/` 的调用点钩 `0x0403F31E` → 跳板 `0x03E9F0EC` →
  relay；与现有 `LUTAPPLY` 互斥，默认 0 时完全走原路径。`lut3d_exp/` 含 91 条 hook 测试与
  39 条 pack 测试（源自 navv13，MIT + Commons Clause）。

验证：`check_navv4` **468/0**；novahold 124/0、store 38/0、edit 348/0、pages 405/0、
navv5 pages 168/0；`lut3d_exp` pack 39/0、hook 95/0；`tools/test_lut_pack_order.py` 47/47；
LUTPROBE 对 LUT 区 **0 写**。**LUTFLAGS=0x07 路径已于 2026-12-10 上机通过**（`lutflags=7`、`apwrite=295`、`apwflags=7`）；`0x05` A/B、LUTPROBE、多表 UI、LUT3D_HOOK 仍未上机。

## 与 v3 的差异

| # | 差异 | 代码 | 测试 |
|---|---|---|---|
| A | `KEY_PREV`/`KEY_NEXT` 只在 NAV 生效；EDIT 下忽略并计数 `pageblocked=` | `navanav.c: nav_page_step()` | `test_navv4_edit.py` E13 |
| B | 空卡首次加载把页面当前值 adopt 成 store 基线；SET 确认 commit；空卡不改值不写盘、SET→SET 写出页面值 | `navanav.c` 入口/`nav_confirm_edit()`、`nav_store_v4.c/h` | `test_navv4_store.py` S1–S8 |
| C | 菜单 4 页 → 6 页、17 行 → 28 行、76 值 → 121 值（navv4 基线；navv5/navv6 追加后当前 **12 数据页 / 7 条 L1 rail / 48 行 / 409 值**；LUT 页第 0 行的值表按卡上 `NOVALUTS.BIN` 在运行时生成） | `nav_pages_v4.c/h`、`ui.c`、`ui.h` | `test_navv4_pages.py` P1–P7 |
| D | 新增 CFG `OSDOFF=0/1`（默认 0）：关掉相机 OSD 平面（AF 网格/四箭头），保留我们的画面 | `osd_off.c/h`、`stubv.S`、`osd_stub.ld`、`blobv.S`、`navanav.c` | `test_navv4_osdoff.py` O0–O4 |

键位、hook、卡片契约、日志文件名、帧缓冲策略与 v3 完全一致；`KEY_PREV/KEY_NEXT` 默认仍为 0
（GX9 左右键位未实测），`OSDOFF` 默认 0（不安装任何东西）。

## C. 新增的两页（全部有上游出处）

当前页面顺序（navv7/navv8）：0 LUT / 1 Interface / 2 Image Quality / 3 Video / 4 Overlays / 5 Looks / 6 Tone tuner / 7 Colour mixer / 8 Hue per colour / 9 Tools / 10 About / 11 Colour（组页，子页 4..8）；L1 rail 7 项：LUT / Interface / Image Quality / Video / Colour / Tools / About。下面保留 navv4 最初两页的说明。

### 页 4 `Video`（8 行）

上游 `repo/developer/src/pages.c:270  static const page pg_video = {"Video", ...};`，
行表 `pages.c:185-197 it_video[]`。

| 行 | 上游行 | 值列表 | 上游值列表 |
|---|---|---|---|
| Remove 29:59 limit | pages.c:186 | OFF / ON | pages.c:221 (ONOFF2) |
| Hidden quality | pages.c:187 | Camera menu, FHD 60p 200M ALL-I, …, FHD 30p 50M（9） | pages.c:178 (VQN) |
| 4K bitrate (experimental) | pages.c:188 | Camera (100), 125 Mbps, 150 Mbps, 200 Mbps | pages.c:174 (BR4K) |
| Open gate | pages.c:189 | Off, 4:3 24p | pages.c:175 (GATE) |
| 4K 24p | pages.c:190 | Off, 24.00p (crop), 23.98p full width, 24.00p full width | pages.c:179 (C24) |
| Ultraviolet | pages.c:191 | OFF / ON | pages.c:221 |
| Synchro Scan | pages.c:193 | OFF / ON | pages.c:221 |
| Auto level control off | pages.c:196 | OFF / ON | pages.c:221 |

### 页 5 `Overlays`（3 行）

上游 `pages.c:273  static const page pg_over = {"Overlays", ...};`，行表 `pages.c:201-204 it_over[]`。

| 行 | 上游行 | 值列表（上游行） |
|---|---|---|
| Frame guide | pages.c:202 | Off, 2.39:1, 2:1, 1.85:1, 16:9, 4:3, 1:1, 4:5, 9:16（pages.c:198） |
| Outside the frame | pages.c:203 | Off, 20%, 40%, 60%, 80%, Black（pages.c:199） |
| Safe area | pages.c:204 | Off, 90% (action), 80% (title)（pages.c:200） |

所有英文串必须与上游**逐字节相同**：语言包按 FNV-1a 哈希查表（`i18n.c:30`），改词即掉回英文。
中文词条追加在 `port/gx9/cjk/lang/zh.txt` 末尾（新增 13 条，未改动任何已有行）；
页面标题/行标签分别打包进 `F_LG` / `F_ROW F_XS`，`test_navv4_pages.py` P6 会验证
“每个标题/标签都有译文且每个码点在绘制字号里有字形”，P6 验证两页可达、可翻、越界被钳制。

## D. OSDOFF（相机 OSD 平面开关）

**结论来源**：`reports/osd-deep-2026-12-08.md`、`out/osd-deep/verify_osd_plane.py`（7/7 PASS）。

- 相机对焦点网格/四箭头画在**第 4 块平面（OSD 平面）**，由可见性 applier `0x0407F9AA` 的
  `v[8]` 控制：`v[8]=0` → 清 `0x05EE5DE4+0x1CC` 的 bit0；UI 平面 `+0x190` 和 UI 源 `+0x120`
  （我们的帧）不受影响。`v[7]` 是 UI 平面，**永不修改**。
- `OSDOFF=0`（默认）：不安装可见性 hook、不写 trampoline、不读影子块，显示路径与 v3 逐字节一致
  （O0 用同一份 A1 dump 对比 navv3/navv4 的 0x400 影子块 + applier 原始字节）。
- `OSDOFF=1`：在 `0x03E9F0C8`（交换 stub 之后的 28 B loader-slot padding）安装
  `stubv.S`，把 `0x0407F9AA` 前 4 字节改成 B.W；filter 只在 `v[0]==0`（LCD）时写 `v[8]=0`，
  其余 v[1..7]/v[9] 一律不动。
- **arm 时重放**：applier 只在固件缓存 mask 变化时执行。`osd_off_install()` 先以未 armed 状态
  调一次真实 builder `0x0406C2B2(out=0, force=1)` 捕获固件自己的 11 字记录（保存在
  `last_v[2][11]`），再 armed 后通过**已打补丁的入口**重放该记录，并回读 `+0x1CC` 验证 bit0=0、
  回读 `+0x190`/`+0x120` 验证未变。
- **退出/失败 disarm**：release/失败路径 `osd_off_disarm(1)` 先 replay 最后一次固件记录恢复 OSD 平面，
  再恢复 applier 原始 4 字节，最后把 28 B trampoline 擦回 0xFF。任何安装/回读失败一律不写/回滚，
  返回 `OSD_WHY_*` 码；失败不会影响菜单本身，只记录 `osdoff=0 osdst=<code>`。
- **日志**：`osdreq=`（CFG 请求）、`osdoff=`（本次安装成功过）、`osdarm=`（当前是否 armed）、
  `osdst=`（0=OK，其余为失败码）、`osd0=0x%08X`（日志时刻 `0x05EE5DE4+0x1CC` 的值；disarm 后
  就是恢复后的值）。

卡片开关：

```
OSDOFF=1
```

测试（`test_navv4_osdoff.py`，真实固件 builder/applier + A1-liveview 影子块）：
O0 OSDOFF=0 与 navv3 影子块逐字节相同；O1 LCD 下 `+0x1CC` bit0=0 且 `+0x190/+0x120` 不变；
O2 EVF/out!=0 时 filter 不改 `v[8]`，且与 stock applier 结果一致；O3 BACK 退出后 `+0x1CC`
恢复原值、applier/槽位还原；O4 槽位被污染时 install 一个字节都不写。

## 构建链与自洽性

`v4-edits.patch`（34 个 hunk / 5 个文件）是唯一的“差异来源”，`check_navv4.py` 用严格上下文
（无 fuzz）把每个文件重建后与 navv4 源码逐字节比较，并断言每个文件的 hunk 数：

```
navv3/navanav.c    --(18)--> navv4/navanav.c
navv3/ui.c         --( 6)--> navv4/ui.c
navv3/ui.h         --( 2)--> navv4/ui.h
navlib/nav_pages.c --( 5)--> navv4/nav_pages_v4.c
navlib/nav_pages.h --( 3)--> navv4/nav_pages_v4.h
```

`nav_store_v4.c` 不是复制：它 `#include "../navlib/nav_store.c"`，checker 固定该文件 sha256 并禁止
第二个 `nav_store_save()`/`build()` 实现。`stubv.S` 的 B.W 尾字节按最终地址 `0x03E9F0C8+0x12 →
0x0407F9AE` 写死（汇编器不知道链接地址），checker 用独立编码器复核 `e0 f1 68 bc`。

## 构建步骤（`build_navv4.sh`）

1. 受保护 BIN sha256 + 642 文件清单校验（前后各一次）
2. 汇编 swap stub（48 B）和 visibility trampoline（28 B，链接在 0x03E9F0C8）
3. 编译上游 `gfx.c/assets.c`（哈希不变）、平台层、i18n、`ui.c`、`navanav.c`、
   `nav_pages_v4.c`、`nav_store_v4.c`、`osd_off.c`、两个 blob
4. 链接 0x00A13000，GXLD 尺寸校验，第二次独立链接要求逐字节相同
5. `check_navv4.py`：541 条静态检查（ABI、可加载性、page/EDIT/OSDOFF 接口、地址政策、
   Thumb 位、red line、栈预算、卡片契约、CJK、provenance）
6. host 测试：OpenVG 状态括号 + A3 几何 71 + LUT pack / cube / S5L + FDL 草案 55
7. 重新生成 `NOVALANG.BIN`（`port/gx9/cjk/mklang.py`，当前 67,536 B，上限 81,920 B）
8. Unicorn 套件：`test_navv4_edit.py` 19 + `test_navv4_store.py` 37 + `test_navv4_pages.py` 198 +
   `test_navv5_pages.py` 114 + `test_navv4_order.py` 28 + `test_navv4_quiet.py` 19 +
   `test_navv4_fhook.py` 20；OSDOFF 需要 `out/ramdump/A1-liveview.BIN`，缺失时 SKIP
9. novahold 非像素回归：`test_navv4_novahold_nonpixel.py`（repair + idxflip，KEYADDR=0）
10. 复制到 `out/GX9LDR_NAVV4.BIN`，写 `out/build-info.txt`

当前（2026-12-14）完整构建 **EXIT=0**，镜像 **256,336 B / `09e691bd…`**。novahold 的
unicorn 像素 oracle 固定 pre-Luminol 720×480 页面，不在 navv4 门禁内。

## 真机前注意

- OSDOFF 的 `+0x1CC` bit0 硬件语义仍有报告 §5.4 的 B+ 级不确定性：真机先开 30 秒观察网格消失
  且我们的画面在；若画面变黑立即关机（说明假设错），上报后回退 `OSDOFF=0`。
- navv4 尚未真机验证；建议先以 `OSDOFF=0` 跑一遍 v3 的已验证动线（翻页/改值/强调色/退出），
  再单独开 `OSDOFF=1` 验证网格。
- 语言包必须使用本次生成的 `navv4/out/NOVALANG.BIN`（67,536 B）；旧包没有新增页面的译文。
