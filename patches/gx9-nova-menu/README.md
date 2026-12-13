# gx9-nova-menu · 本地改动补丁集（2026-12-09）

> ⚠️ **状态（2026-12-13 晚，已核对）**：本目录到 **`0028`**。
> `0028` = Fn2 退出泄漏修复 + 首次冷启动排障（4 文件 / +300 −45；keyfilter 退出时缩窄为 Fn2
> 并保持到键松开 +150 ms；`nav_reopen` 3 s 看门狗；显示就绪 gate + `pkh_*` / `when=*` 面包屑；
> 产物 `00a8b62f…`，**已写卡**；真机 Fn2 ✅、首次冷启动 ❌；见 `PROGRESS.md` §37）；
> `0027` = LUT 切换卡顿 → S5L 17³ + 4 槽缓存（6 文件 / +430 −38，3 新增；产物 `545e603f…`，
> 已写卡后被 0028 替换；真机用户确认“一切生效”；见 `PROGRESS.md` §37）；
> `0026` = LUT 持久化 + LUT 页 A/B 两态（9 文件 / +395 −83；`LUTSEL=` 写 `NOVAUI.LUT`、
> apply 钩子即使 prepare 失败也装、entry 重试；产物 `94814b0a…`，已写卡后被替换；见 §37）；
> `0025` = 唤起诊断（navv10：开机面包屑、残留钩子收、`AFLHOLD=`、真实计数器、`MAGENTA=1`）；
> `0024` = QUIET 静默加载 + AFL 长按唤起、`SETTLE` 默认 1000（见 §35）；
> `0023` = 真 L2 行分组 + Luminol 激活模型（见 §34）；
> `0022` = `3b04341..ab2931e`（**色彩调节组**：叠加/风格/色调调节/色彩混合/分色色相 收进一个
> L1 项；L2 是子页，三级是子页的行与值；`NOVALANG` 新增 `Colour = 色彩调节` 与 F_ROW 子页字形，
> 62,256 → 63,860 B；静态 503 / store 38 / rail order 16；产物 `1edb5d58…`，**已写卡**；
> 见 `PROGRESS.md` §33）；
> `0021` = `c5daa68..3b04341`（**LUT 页第一 + 导轨逻辑**：LUT 成为第 0 页、菜单打开就在它上面，
> Interface 移到第 1 页（store 四个设置仍归它）；导轨两端夹紧、L1 滚动条、页眉显示当前页标题、
> L2 加到 200 px；新增 `test_navv4_order.py`；FAST+`SKIP_NOVAHOLD=1`，产物 `699c5d06…`，
> **未写卡**；见 `PROGRESS.md` §32）；
> `0020` = `9f22210..c5daa68`（**864 全宽 + 三级焦点**：`gfx_wide.c` 把受保护的 `gfx.c` 以
> `SCR_W=864` 编译，`nav_focus` = L1/L2/LIST，UP/DOWN 在 L1 切页、在 L2/列表移行，LEFT/RIGHT
> 换焦点；FAST+`SKIP_NOVAHOLD=1`，产物 `03b9d428…`，**已写卡**；
> 见 `docs/analysis/Luminol-UI-2026-12-13.md` §8）；
> `0019` = `f636fe3..9f22210`（**Luminol 风 UI 第一版**：720×480 的 L1/L2 轨 + 7 行列表，
> 纯黑 + accent 焦点，无 `UISTYLE` 开关；FAST+`SKIP_NOVAHOLD=1`，产物 `617b78c9…`；
> 旧像素/band oracle 未更新）；
> `0018` = `e9b861f..f636fe3`（LUT 静态加固 + 运行时 `.cube` 4 槽：失败关闭 + 表缓存 + 重试 +
> 页面 generation + rec 上限 + `.cube` 解析/集成；全量离线 PASS，产物 `fd2d2b8f…`；
> 见 `docs/analysis/LUT-静态加固-2026-12-13.md`）；
> `0017` = `882e638..e9b861f`（新开机守卫：菜单开着关机后不再白屏；已闭环，flight 18 捕到守卫触发）；
> `0016` = `4c6b9c1..882e638`（rbad 误报 + CFG 超长守卫）；
> `0015` = `6ef711e..4c6b9c1` 的**一次提交**（23 文件 / +796 −211）：真机三次飞行驱动的修复集
> （遗留钩子恢复、LUT 选择、keyfilter 组 B、fuse/闸门加固，见下节）。
> 源码工作树 @ **`26ae31f`**（navv10）**+ 工作树未提交的 `0026`–`0028`**（12 个修改文件；
> `nav_lut_s5l.c/.h`、`test_nav_lut_s5l.c` 新增）；61 个提交仍未 push（远端 `angelevil-code` 无写权限，
> 本目录记录我们相对该参考树的差异，用于重建与重放；**不是交付给对方**）。
> 当前卡 **`00a8b62f…`（244,528 B，`0028`）+ `NOVALANG d9b59638…`（67,536 B）+ GR-HI `b80f55fa…`
> + `LUT00..03.S5L`（各 22,660 B）**（2026-12-13 晚写卡）；CFG `QUIET=1 SETTLE=1000 PERSIST=1
> KEYFILTER=1 PIXGUARD=1 OSDOFF=1 SWALLOW=0 LUTAPPLY=2 LUTKEEP=1`；`NOVAUI.LUT` = `LUTSTR=3` +
> `LUTSEL=5`；`NOVAUI.CFG` 仍 `LUT_IDX=1`（O17）。
> 回滚：本机 `_backups/_card_pre_cold2_20261213/` = `1c3d2bc6…` + 4 个 S5L + 旧 `NOVAUI.LUT`；
> 更早 `_card_pre_fn2wd_20261213/`（`545e603f…`）、`_card_pre_s5l_20261213/`（`94814b0a…`）。
> 真机：Fn2 退出 ✅（`0028`）；S5L 切换 / LUT 选择持久化 ✅（用户确认）；首次插卡冷启动 ❌（O16）。
> **上游 `origin/main` 已到 `d7ad69a`（navv51 / stage 2）**：真机菜单可用、reset loop 由 boot guard
> + RAM fuse 解决、864 三栏 + Fn2、OSD 平面整场关闭（`osd0=0x10001C40`）；**据其报告，未在本机复验**。
> 自 fork 点 `18e93af` 起，本线 **61** 个提交、上游 **68** 个提交、零共享。
> 重建仍用兄弟工作树；`0011` 起为普通 diff（`git apply`），本目录不保存完整源码树。

> 上游：<https://github.com/angelevil-code/gx9-nova-menu>，基线 **`18e93af`**。
> 本目录是我们在该基线上做的工作，以 `git format-patch` 形式保存；作者仓库无我们的写权限，
> 因此这些改动只存在于本地副本与这里。

## 0001–0008（按顺序应用）

| 补丁 | 内容 | 本地 commit |
|---|---|---|
| `0001-build-restore-link-scripts-portable-LLVM-env-for-cle.patch` | 补 4 个链接脚本、可移植 `tools/env.sh`、`fontlib` 字体路径、`BUILD-LOCAL.md` | `cbb8dc5` |
| `0002-feat-navv5-pages-SWALLOW-input-isolation-default-off.patch` | navv5：6 页 → **12 页 / 61 行 / 473 值**；`SWALLOW=0..3` 输入隔离（默认 0）；camset 骨架；测试与门禁 | `d018718` |
| `0003-camset-record-the-3-located-camera-row-writers-all-u.patch` | camset 候选表（Metering / Focus / Quality，全部 `verified=0`） | `3dc3969` |
| `0004-p1-add-the-p_code_patch-port-cp_patch-camset-round-6.patch` | `p_code_patch` 移植（入口名 `cp_patch`）+ camset 第六轮表 | `f19ea05` |
| `0005-feat-GX9-trim-drop-the-pages-the-GX9-already-has.patch` | **GX9 裁剪**：删 Exposure/Focus 两页与 GX9 原生已有的行 → **10 页 / 46 行 / 416 值**；`v4-edits.patch` 重算 | `aa4b31d` |
| `0006-fix-touch-site-signature-the-bl-bearing-word-is-not-an.patch` | **触摸签名修复**：改用入口+邻接+身份字扫描（`0x0102EBA9`），`SIG3` 只进日志；加只读 32 字节探针与 `kswtsig/kswt0..7` | `1b601a9` |
| `0007-feat-navv4-AWAY-1-keeps-the-hook-installed-and-hidden.patch` | **`AWAY=1` 常驻**：到期不 unhook 而隐藏，`AWAYKEY` 唤起、`AWAYMAX` 兜底；默认 0 行为不变 | `6d18f51` |
| `0008-feat-avprobe-read-avio-slot-table.patch` | **AVPROBE + LUTWRITE**：只读 AVIO `0x86357328+0x13c/+0x140`、8 槽状态表 `0x86357f08`/`0x86357f28`、两个 image 基址的 mode/签名、全局表 `0x85EEE9FC`；`LUTWRITE=1/2` 写 kind=0 / kind=1 槽 0 的 LUT section（写前备份、退出恢复或保留）。**普通 diff，用 `git apply`，不是 `git am`** | 工作树（未提交） |

`build_navv4_local.sh` 是本地构建脚本（相对上游 `build_navv4.sh` 的差异）：

- `GUARD_BINS` 去掉 3 个从未发布的 BIN（`NOVAHOLD_PIN_ZH` / `NOVANAV` / `NOVAHOLD`，后者本地已能构建）；
- `OSDOFF` 测试在缺 `out/ramdump/A1-liveview.BIN` 或 `out/loader_gx9.bin` 时明确 SKIP（这两份是真实硬件 dump，公开仓库没有）；
- 加入 `keyswallow.c` / `code_patch.c` 的编译与链接、`test_navv5_pages.py`。

## 0009 / 0010（2026-12-11）：CJK 字重修复

| 补丁 | 内容 | 必需 |
|---|---|---|
| `0009-cjk-font-weight.patch` | `port/gx9/cjk/fontlib.py` 新增 `cjk_font()`，把 CJK 面固定到 `NOVA_CJK_WGHT`（默认 **300**）；`verify_glyphs.py` 同步 + `en.txt` 重复行放宽 | **是**（修中文缺笔根因） |
| `0010-cjk-regression-test.patch` | 新增 `port/gx9/navv4/test_navv4_cjk.py`（C1–C5，含字重 ink 下限）；两个 `build_navv4*.sh` 在打完语言包后调用它 | 建议 |
## 0011（2026-12-11 晚）：本轮代码改动全量快照

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0011-our-line-2026-12-11.patch` | **普通 diff**（`git apply`）：字体 wght=300、LUT 页 help 分组、LUT 回放门控（LR `0x0403E07A` 清空 section）、EDIT 焦点（`st.repaint` 整页 recompose）、`nav_reopen` 补装 OSDOFF、相关测试与 `v4-edits.patch` | `2a6a941` |

**已知**：`edit` 套件仍有 4 项断言待随 `st.repaint` 更新（cancel 残留、整页 compose 的像素范围、compose 次数）；
不影响真机行为，详见 `out/analysis-ui-focus-osdoff-swallow-2026-12-11.md`。

**根因**：`NotoSansSC-VF.ttf` 的 `fvar` `wght` 默认是 100（Thin），`fontlib.py` 不设变体轴，
汉字全部按 Thin 出图，4-bit 量化后整条笔画归零。**未改** `i18n_pack.c` / `LANG_MAX` / 任何载荷逻辑。

产物与说明见 `out/font-w300/`（`NOVALANG.BIN` 61,540 B / `2a81ba20…`；载荷仍 `88bac8f7…`），
分析见 `out/analysis-nova-menu-cjk-2026-12-11.md`。

## 应用

```bash
git clone https://github.com/angelevil-code/gx9-nova-menu.git
cd gx9-nova-menu
git checkout -b gx9-work 18e93af
git am ../patches/gx9-nova-menu/000[1-7]*.patch
git apply ../patches/gx9-nova-menu/0008-feat-avprobe-read-avio-slot-table.patch
```

## 构建前置

1. 上游 NOVA 源码放进 `repo/developer`（仓库不含；`BUILD-LOCAL.md` 有哈希锚点）；
2. 字体放进 `port/gx9/cjk/fonts/`（Barlow ×3、NotoSans-Medium、NotoSansSymbols2、NotoSansSC-VF）；
3. LLVM-MinGW 或 `LD`/`clang` 的 armv7a 目标（`tools/env.sh` 会找，或设 `LLVM_MINGW_BIN`）；
4. `pip install unicorn`。

```bash
cd port/gx9/navv4
NOVA_CJK_FONT="<...>/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" sh build_navv4_local.sh
```

产物：`out/GX9LDR_NAVV4.BIN` **217,800 B / sha256 `086a1c62fc719b3ed7ef55ec6e538030743cfabbe1cb73133d32d30c0175c3cf`**（含 AVPROBE + LUTWRITE），
语言包 `port/gx9/navv4/out/NOVALANG.BIN` 55,200 B。

## 许可证

上游 NOVA 为 **MIT + Commons Clause**（禁止销售）。本补丁集是其派生作品，沿用上游许可并保留出处；
本仓库不包含上游完整源码树，也不含官方固件、密钥、EEPROM 数据。

## 0012（2026-12-11 深夜）：navv19 五项复用落地

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0012-navv19-transplant-2026-12-11.patch` | **普通 diff**（`git apply`）：pix_guard（花屏正解）、keyfilter（按码过滤）、idgate 收养（免拔电池）、周期 final 日志、cardgate fail-safe、cancel 残留修复、edit/v5 套件时序断言更新 | `f2b-lut-apply-hook` @ `aef61b9`（= `4982318` + 0012） |

**五项改动的要点**：

1. **pix_guard**（`pix_guard.c/h`，新增）：采样 front buffer 8 个点，判全 0 / 全 FF / alpha 不合法 / 全同色；未就绪则放行一帧重试，300 帧超时后 unhook。集成在 `hook_swap` 首次 compose 前；CFG `PIXGUARD=`/`PIXRETRY=`；日志 `pix=/pixz=/pixo=/pixa=/pixu=`。
2. **keyfilter**（`keyfilter.c/h/.S`，新增）：patch `record_writer` 入口 `0x041B4F6C` → thunk `0x03E9F0E4` → `kf_entry`；在掩码层过滤且**只清组 A**（组 B/C/D 放行，避免位空间不同构误伤）；CFG `KEYFILTER=`/`MUTE_MASK=`；日志 `kf=/kfmask=/kffired=/kfcleared=`。
3. **idgate 收养**：`idgate_check` 加 `mute2_patch`/`key_patch`，接受"原值或本飞行自己的字"；`keyhook` 导出 `keyhook_patch()`。
4. **写日志单出口 + 周期 final**：`log_emit(2)` 每 200 个被抑制 exchange 重写 `when=final`，不锁 `logged_final`。
5. **cardgate fail-safe**：`fuse_card_file_present` 改为只有 `-1`（open 失败）才算不存在。

**验证**：全量构建 1596 条断言全过（442 + 406 + 38 + 419 + 167 + 124）。
中间构建 `233504 B / d80601d5…` 已被后续 `nav_flush` 补 DSB 取代；**最终产物
`233,880 B / 2f4ed003…`**，与兄弟 `out/GX9LDR_NAVV4.BIN` 和 `out/card-transplant-2026-12-11/` 一致。

**未上机**：SD 未换、固件未刷、EEPROM 未写。

## 0013（2026-12-12 凌晨）：pix_guard 重开修复 / 一项语言行 / 统一释放回读 / LUT 强度

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0013-our-line-2026-12-12.patch` | **普通 diff**（`git apply`）：`883c970..cdc35f5` 全量快照 | `f2b-lut-apply-hook` @ `aef61b9`..`cdc35f5` |

**四组改动**：

1. **pix_guard 重开修复**（`883c970`）：`PIX_SAMPLES` 8→64、`PG_FORCE_AFTER=8`（8 帧后强制接受）、
   `nav_reopen()` 里 `pix_guard_reset()+latch()`；修掉“AF/AE 重开但菜单被 guard 挡住”。
2. **首页语言行一项**（`1ba607d`/`37d8c92`/`87509aa`）：`V_LANG={"Chinese"}`，`zh.txt` 翻成「中文」；
   `v_lang/cur=0`；`TW` 表、`ui_oracle`、页面/编辑/store 测试同步；语言包 59,860→62,256 B。
3. **统一释放 + 逐站点回读**（`5dc4ae4`，navv22 式）：`nav_release_all()` 释放 keyfilter /
   keyswallow / OSDOFF / LUT / keyhook，回读漏斗、OSD applier、两个键站点、thunk、OSD 使能位，
   最后恢复漏斗；日志新增 `rbad=`。
4. **LUT 强度**（`beac004`/`cdc35f5`，navv21 式）：LUT 页第 2 行 `LUT strength`，五档
   0/25/50/75/100；`nav_lut_img.c` 按 `lutc.c:53-61` 混合（100% = 卡表字节复制、签名带 rung）；
   日志 `lutstr=`。**当前只在 RAM，重启回 100%**。

**验证**：全量构建 442 + 348 + 38 + **405** + **168** + 124 checks、0 failed；
产物 sealed **234,352 B / `f6efe704…`**。

**未上机**：SD 已写 `f6efe704`，但**尚未真机测试**；固件未刷、EEPROM 未写。

## 0014（2026-12-12 下午）：LUT 强度真正生效 / 持久化 / 页面同步 / apply 收养 / 签名强制 / 长按连发

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0014-our-line-2026-12-12-lut-fixes.patch` | **普通 diff**（`git apply`）：`cdc35f5..6ef711e` 的 5 个提交 | `f2b-lut-apply-hook` @ `cdc35f5`..`6ef711e` |

**五个提交**：

1. **`04f7059` 唤回 + 强度路径 + 键边沿 latch**
   `nav_release_all()` 仅在 `!PERSIST` 释放 keyhook；`nav_lut_apply_prepare()` 调用
   `lut_effective()`；`nav_lut_set_strength()` 改档触发 repack；键钩子每次键扫描 latch
   0→1 边沿，交换钩子合并消费。
2. **`a44b849` 强度持久化**
   `a:\NOVAUI.LUT` = `LUTSTR=0..4`；`entry()` 在 LUT section 打包前读入；`nav_persist()`
   在释放时写出（不在显示钩子里写卡）。
3. **`9c0bd5a` 页面同步 + 内容哈希签名**
   `ui_value_set_page()` + `nav_lut_ui_sync()`：LUT 页第 0/1 行跟随
   `nav_lut_sel()`/`nav_lut_strength()`；签名 serial = `FNV-1a(有效表 2187 B) + 计数`。
4. **`b01fd19` apply 站点收养**
   上一轮未释放留下的本构建 B.W 被收养（`apst=0`），不再 `-1` 拒绝。
5. **`6ef711e` 签名强制换新 + EDIT 长按连发**
   签名按固件规则与两个 unit shadow 比较，相同就递增 serial 重算；EDIT 按住 UP/DOWN
   400 ms 后每 100 ms 重复值切换，NAV 只移动一次。

**产物 / 上机**：`GX9LDR` **235,720 B / `8ddeecb3…`** + `NOVALANG ff9575e7…` + GR-HI +
`NOVAUI.LUT`；已上机验证 LUT 强度/持久化/页面同步/apply 收养/唤回；签名强制与长按已上机，
**用户报告疑似串键，未定位**；白屏未解。离线全量 458/348/38/405/… 全过。

## 0015（2026-12-12 深夜）：真机三次飞行驱动的修复集

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0015-our-line-2026-12-12-fix-set.patch` | **普通 diff**（`git apply`）：23 文件 / +796 −211，`6ef711e..4c6b9c1` | `f2b-lut-apply-hook` @ `6ef711e` |

**两类"上机后回退"（有真机证据，不是判断）**：

1. **FUSE READY 不能在 swap 钩子里写**。`896881c1` 插卡即重启：日志 `when=install`（死在释放前）、
   `GX9BOOT.RUN stage=ARMED`、`boot=3 fail=0`（前两趟都写到过 READY 才崩）。钩子内做卡 I/O 违反
   `hook_swap` 的契约；READY 回到 entry。
2. **pix_guard 的逐点 clean+inv 撤掉**。它让守卫在挂载后约 50 ms 就接受 `0x010101FF` 空画面
   （旧包靠旧缓存重试到约 3 s 才有真画面），菜单被合成到显示层还在初始化的帧上。

**LUT 的两件事**：

3. `nav_lut_apply_prepare()` 不再把 `Off` 强改成表 1（那也会经 store 落盘，导致 Off 永远回不去）。
4. 选择逻辑：`lut_want` 记住显式请求（CFG `LUTSEL`/菜单），包读失败就地重试，**被 clamp 的值不落盘**；
   `nav_lut_table()` 记录读 3 次重试；新增 `lutn=`/`lutld=`/`luterr=`/`lutsig` 类诊断字段。
   主机夹具 + 卡上真实 `NOVALUTS.BIN`（ASan/UBSan）10 组全过：open/seek/read 三类瞬时失败都能恢复。

**安全与加固**：

5. `nav_lut_lookup_install()` 永久拒绝（`-6`，该站点真机切断过相机电源），并把错了两月的释放字
   `30 d2` → `18 d2`（= `bhs 0x840505A2`，与跳板一致）。
6. `leftover_recover()`：上一趟未释放的漏斗 / 键发布口 / keyfilter / OSD / lookup 在闸门之前按
   "精确字"恢复（日志 `left=`）。以前只有 keyhook 有收尸路径，一次掉电后就是"拒绝 + 键全死 + 拔电池"。
7. 默认 `MUTE_MASK` 与组 B 的转盘位冲突（`0x8` 既是 `K_UP` 又是转盘 2 的负方向）→ 组 B 不再清拨盘 nibble；
   `kf_filter()` 里那条错误注释一并改正。
8. `GX9BOOT.RUN` 读错误不再当"新卡"（`n == -1` 才算不存在）；`rbad=` 补审键发布口/触摸/UI recv；
   `nav_reopen()` 不再在按键任务里调 OSD builder；`LOGPERIOD=`（默认 0）。

**门禁**：静态 466 + EDIT 348 + 持久化 38 + 页模型 405 + navv5 168 + novahold 124，全 0 failed；
两次独立链接同哈希；0 编译告警；`v4-edits.patch` 49 hunk，`base + patch == 源` 逐字节。

## 0016（2026-12-13 凌晨）：rbad 误报 + CFG 超长守卫

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0016-our-line-2026-12-13-rbad-cfgover.patch` | **普通 diff**（`git apply`）：`4c6b9c1..882e638` | `f2b-lut-apply-hook` @ `4c6b9c1` |

- **`rbad=` 误报**：`a5a1f433` 首次上机通过，但 `rbad=1` —— 它审计了本趟 `kswreq=0 / kswinst=0 /
  uihook=0` 的键发布口 / 触摸 / UI recv（那些站点的固件原字并不是我们钉的常量）。
  改成"只审计这趟真装过的站点"：分不清"没还原"和"根本没装"的数字比没有更糟。
- **CFG 超长**（兄弟 navv41 的 P0）：文件长于 `cfgbuf[1024]` 时静默截断，被切掉的键等于不存在
  （他们 616 B 卡丢掉了第 529 字节的 `AWAY=1`，整趟 LUT 没开）。现在只在"读满"时才追问文件大小
  （放得下的卡不多付一次 fs 调用），超长则 `why=0x37 refuse=cfgover`，日志新增 `cfgover=`。
- 产物 **`119daf95…`（236,912 B）**；门禁 466 静态 + 38 持久化 + 124 novahold（FAST），全量套件复验中。

## 0017（2026-12-13）：新开机守卫——菜单开着关机后不再白屏

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0017-our-line-2026-12-13-later-boot-guard.patch` | **普通 diff**（`git apply`）：`882e638..e9b861f`，3 个提交（`7bd23d9` 修复 + `7ea72b4`/`e9b861f` 模块文档），8 文件 / +387 −46 | `f2b-lut-apply-hook` @ `882e638` |

- **根因**（报告 `out/analysis-white-screen-osd-leftover-2026-12-13.md`）：GX9 软关机不清 RAM。
  菜单开着关机后，上一趟的钩子留到下一次开机，并在载荷重新进入之前走了上一趟的释放分支
  （重放旧的可见性记录，并从显示任务写卡）；armed 的 OSD 过滤器则从开机起就在改固件的记录。
  真机单变量对照：只把 `OSDOFF` 改成 0 后 4/4 不白屏，原版 1/1 白屏。
- **改动**：`hook_swap` 的第一条语句识别"tick 倒退 = 后来的开机"，只恢复站点
  （`leftover_recover` + `unhook`），不重放、不写卡、不 compose；`osd_vis_filter` 直读 tick 字
  `0x05ED1BF4`，倒退即 disarm；日志新增 `stale=` / `prevopen=`。门禁钉住这条路径不做 I/O 和重放。
- **门禁**：静态 466 → **477**；交互与编辑 348 → **375**（新增 E14 16 项、E15 11 项）；
  全量 477 + 375 + 38 + 405 + 168 + 124，0 failed。OSDOFF 套件在本机被跳过（缺 A1-liveview dump）。
- 产物 **`f741f9e0…`（237,096 B）**，全量构建 2026-12-13 01:48。

**上机**：2026-12-13 01:50–02:07 八趟不白屏；flight 18（关机时菜单开着）日志
`stale=1 prevopen=1 left=0 fail=0` 且取景正常 —— 守卫确认被触发并让位。**未刷固件、EEPROM 未写。**

## 0018（2026-12-13 凌晨）：LUT 静态加固

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0018-lut-static-hardening-2026-12-13.patch` | **普通 diff**（`git apply`）：`e9b861f..f636fe3`，4 个提交，10 文件 / +1305 −330 | `f2b-lut-apply-hook` @ `e9b861f` |

- **读包失败关闭**：`lut_load_pack()` 在记录循环中途遇到短读/短 seek 时把 `lut_n` 置 0，不再保留
  “半个目录”；与头文件 “missing/short/malformed → count 0” 的承诺一致。cube 槽是独立来源，
  pack 坏了仍能列出/应用。
- **表缓存**：`nav_lut_table(i)` 的 2187 B 缓冲区按记录号（pack）或槽号（cube）缓存；builder 侧的
  `nav_lut_apply()` 反复请求同一表时直接返回指针，不再在图像路径里反复 open/seek/read 卡。
- **有界重试 + pending 选择**：包读失败后 `nav_lut_count()` 重试一次；`want>0` 但包暂时不可读时，
  `nav_lut_sel()` 在最多 3 次调用内保持 pending，包恢复后仍落到原选择，不会把 0 写死。
- **`rec` 上限**：头里的记录长度 `> 4096` 直接判为不一致（error 4 / -3），不再先 seek 到巨大偏移。
- **LUT 页同数量换包刷新**：新增 `nav_lut_gen()`；`lut_values()` 缓存 `(count, generation)`，
  记录数相同但名字不同的 `NOVALUTS.BIN` 也会重建；`v4-edits.patch` 重新生成（8 hunks）。
- **运行时 `.cube` 4 槽**（S5 对齐第一步）：`nav_lut_cube.c/h` 流式 `.cube` → 9³（33³ 上限、
  16,104 B 静态工作区、无 libc/无堆、delta 模式）；`nav_lut.c` 在 pack 之后列出
  `a:\LUT00.cub`..`a:\LUT03.cub`，首次使用时解析并缓存。**N=12 的根因**是 `parse_num` 的分数
  前导零没有 `exp10--`，`0.0909` 被读成 `0.909`（10×）；N=12 是第一个 `1/(N-1)<0.1` 的网格。
  修复后 identity N³ 中性轴 N=2..33 全过，与 `cube2gx3.py` 对照：`id12/id33/warm33` 逐字节相同，
  `inv12/gam33` 各 1 字节 ±1（舍入 tie）。
- **host 测试**：`test_nav_lut_pack.c`（fake card + fake store，**34 checks**，含 pack+cube 目录、
  LUT00 identity/neutral/cache/select、cube-only 来源）与 `test_nav_lut_cube.c`（**14 checks**，
  identity N³/constant/错误码）。`build_navv4_local.sh` 在静态检查之后编译并运行两个测试。
- **门禁**：全量离线构建 **PASS**（未设 `FAST`）；静态 **477 / 0 failed**；LUT host **34 + 14 /
  0 failed**；产物 **`240,748 B / fd2d2b8f…`**（CRC32 `0x291558CD`，loader 余量 807,828 B）。
- **未上机**：未写卡、未刷机、未碰相机。下一步上机：pack 选表/强度/重启、同数量换包刷新、
  拔插卡失败关闭，以及 `LUT00.cub` 槽的选表/预览/JPEG/拔掉后消失。
  详见 `docs/analysis/LUT-静态加固-2026-12-13.md` §4。

## 0019（2026-12-13 上午）：Luminol 风 UI 切换

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0019-luminol-ui-2026-12-13.patch` | **普通 diff**（`git apply`）：`f636fe3..9f22210`，1 个提交，5 文件 / +576 −213 | `f2b-lut-apply-hook` @ `f636fe3` |

- **`ui.c` 直接换成 Luminol 布局**（没有 `UISTYLE` 开关）：720×480 页面，Header 60、L1 页轨
  180（`F_LG`，11 页，7 行可见）、L2 行轨 160（`F_ROW`）、右侧列表 344（`F_ROW`/`F_MDB`，
  7×52，斑马纹，accent 竖条/EDIT 整行填充，滚动条），footer 键帽；纯黑 + `ACC_RGB` 焦点。
- **没有预览卡**：`ui_draw_preview()` 为空、`ui_preview_box()` 返回 0；
  `ui_draw_row()`/`ui_row_box()` 改为整页重绘（L2 轨/滚动条随选择变化）。
- **`navanav.c`**：`U_BG_OSD` 改为 `0x000000FF`，右侧 144 px 面板条与纯黑页面无缝。
- **`v4-edits.patch`**：`navanav.c` 49 hunks / `ui.c` 15 hunks 重新生成；`check_navv4.py` 的
  `ui.c` 期望 15、`NEEDED_GFX/FONTS` 去掉新 UI 不再链接的 `g_textb_c/g_icon/g_upper/icons_M`。
- **构建**：`build_navv4_local.sh` 新增 `SKIP_NOVAHOLD=1`；`FAST=1 SKIP_NOVAHOLD=1` **PASS**：
  静态 477、LUT host 34+14、store 38；产物 **238,780 B / `617b78c9…`**。
- **已知**：novahold S1/S5/S10 与 pages/navv5/edit 的像素/band oracle 固定旧页面，**未更新**；
  这一版 UI 构建跳过它们。下一步按新页面重生成 oracle，或把冻结/交换功能断言与页面像素解耦。
- **卡**：`a:\GX9LDR.BIN` = `617b78c9…`（UI 版）；`a:\_pre_luminol_ui_20261213\` =
  `fd2d2b8f…`（LUT 版，回滚用）；`a:\_pre_lutcube_20261213\` = `f741f9e0…`。
- 预览（Unicorn 真实帧）：`<项目区>/_tmp/ui-preview/ui_actual_864x480@2x.png`；
  卡上 Accent=Leica red，所以焦点是红色，改成 Lumix yellow 即 mockup 的琥珀。
  详见 `docs/analysis/Luminol-UI-2026-12-13.md`。


## 0020（2026-12-13 11:45）：864 全宽 + 三级焦点

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0020-luminol-ui-wide-focus-2026-12-13.patch` | **普通 diff**（`git apply`）：`9f22210..c5daa68`，8 文件 / +372 −178 | `f2b-lut-apply-hook` @ `9f22210` |

- **全宽 864**：`gfx_wide.c` 把受保护的上游 `gfx.c` 以 `SCR_W=864` 编译（同一文件，不改 `repo/`）；
  `navanav.c` 的 `SCR_W` 也是 864，`band_buf` = 864×48（165,888 B），`g_present`/`present_rect`/
  `hash_fb_band` 全按 864；720..864 的填充块删除。页面铺满 864×480。
- **三级焦点**：`nav_focus` = L1/L2/LIST。打开在 L1；UP/DOWN 在 L1 **切页**（LUT→关于按 UP），
  在 L2/列表移行；LEFT/RIGHT（`KEY_PREV/KEY_NEXT`）换焦点；SET 逐级下探并在列表进入 EDIT；
  BACK 退出/取消。旧的 LEFT/RIGHT 直接翻页删除。
- **焦点渲染**：L1 焦点 L1 accent 填充；L2 焦点 L1 父行 + accent 竖条、L2 accent 填充；
  列表焦点 **L1 折叠成 40 px 竖条**、L2 父行、列表整行 accent。
- `ui.h` 新增 `ui_set_focus()/ui_focus()`；`test_navv4_store.py` 的 SET 序列加 `focus_list()`
  （L1→L2→list 两次 SET），store 38 / 0。
- **门禁**：`FAST=1 SKIP_NOVAHOLD=1` PASS：静态、store 38、LUT host 34+14；产物
  **239,308 B / `03b9d428…`**。`v4-edits.patch` 的 navanav 49 / ui 15 / ui.h 2 hunks 重新生成；
  `band_buf` 期望 165,888 B。
- **卡**：`a:\GX9LDR.BIN` = `03b9d428…`；备份 `_pre_wideui_20261213\` = `617b78c9…`（720 第一版），
  `_pre_luminol_ui_20261213\` = `fd2d2b8f…`（LUT 版），`_pre_lutcube_20261213\` = `f741f9e0…`。
- **已知**：旧像素/band oracle（novahold/pages/navv5/edit）仍未更新，UI 版继续 `SKIP_NOVAHOLD=1` /
  `FAST=1`；真机待测。预览：`<项目区>/_tmp/ui-preview/ui_actual_864x480@2x.png`。


## 0021（2026-12-13 12:05）：LUT 页第一 + 导轨逻辑

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0021-lut-first-rail-2026-12-13.patch` | **普通 diff**（`git apply`）：`c5daa68..3b04341`，11 文件 / +712 −248 | `f2b-lut-apply-hook` @ `c5daa68` |

- **LUT 第一**：`nav_pages_v4.c` 的 `PAGES[]/INFO[]` 把 LUT 放到 0；Interface 移到 1，其余依次 +1
  （LUT / 界面 / 图像质量 / 视频 / 叠加 / 风格 / 色调调节 / 色彩混合 / 逐色色相 / 工具 / 关于）。
  `INFO` 里 LUT 的行数同时从 1 更正为 2。
- **入口页 = LUT**：`NAV_LUT_PAGE_IDX=0`；`PAGE=` 0=LUT（默认）、1=界面……`VAL0..3` 与
  `NOVAUI.CFG` 仍落在 Interface 页（`NAV_IFACE_PAGE=1`），store 提交/采纳、`value_slot()`、
  Interface 图标、Accent 行读取全部改钉 Interface 页。
- **导轨两端夹紧**：`nav_page_step()` 在首页 UP / 末页 DOWN 不动作，不再 11 页回卷。
- **L1 滚动条**：11 页 > 7 行窗口，导轨右侧 3 px 轨道 + 滑块。
- **页眉当前页标题**：`// nova | LUT`；列表焦点（L1 折叠成 40 px 条）时仍能看出在哪一页。
- **L2 160 → 200 px**：中文行名不再截断；列表相应窄 40 px。
- `v4-edits.patch` 重新生成：navanav 47 / ui 17 / ui.h 3 / nav_pages 7 / nav_pages_v4.h 3 hunks。
- **新测试** `test_navv4_order.py`（O1–O6，10 checks）：入口页、顶端夹紧、LUT↔界面、
  10×DOWN 到末页、第 11 次不动、逐页记住选中行、LUT 页两行可选；构建脚本已接入。
- **门禁**：`FAST=1 SKIP_NOVAHOLD=1` PASS：静态 **485 / 0**（新增第 20 组「LUT page first」）、
  store **38 / 0**、rail order **10 / 0**、LUT host **34 + 14**、CJK pack；`NOVALANG` 仍
  `ff9575e7…`。产物 **239,512 B / `699c5d06…`**，**未写卡**。
- 预览：`<项目区>/_tmp/ui-preview/ui_page0_864x480.png`（LUT 页）、`ui_page1_864x480.png`（界面页）。
- **已知**：旧像素/band oracle 仍未更新；「Leica red / Teal / Mono」暂无 zh 翻译（改了会动
  `NOVALANG` 的 sha）；真机未测。


## 0022（2026-12-13 12:40）：色彩调节组（颜色类页面两级化）

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0022-colour-group-2026-12-13.patch` | **普通 diff**（`git apply`）：`3b04341..ab2931e`，10 文件 / +740 −272 | `f2b-lut-apply-hook` @ `3b04341` |

- **L1 7 项**：LUT / 界面 / 图像质量 / 视频 / **色彩调节** / 工具 / 关于。叠加/风格/色调调节/
  色彩混合/分色色相 不再单列。
- **组的数据结构**：`nav_page_t` 加 `subs/nsub`；`COLOUR_SUBS={4,5,6,7,8}`；组页追加为数据页 11
  （自身 0 行）。子页数据索引不变，行/值/帮助原样。
- **三级落地**：L2 = 五个子页标题；列表 = 选中子页的行与值；SET 进 EDIT、UP/DOWN 改值不变。
  每子页记住自己的行（`ui_sel_mem[子页]`），组记住上次子页（`ui_sub_mem[组]`）。
- **导航**：`ui_set_page()` 改收 L1 位置；`ui_page_next/prev()` 两端夹紧；`nav_step()` 在 L2
  且组页时调 `ui_sub_step()`（日志 `subsw=`）；`PAGE=` 范围 0..6。
- **语言包**：`zh.txt` 加 `Colour = 色彩调节`；Video/Overlays 与 Looks..About 的标题字体标注改为
  `@font F_LG F_ROW`（L2 子页标题用 F_ROW）。`NOVALANG` 62,256 → **63,860 B / `d303dbf6…`**。
- **修 0021 回归**：页眉标题在 0021 中用 F_ROW 画导致中文 `??`，现在改回 F_LG；C4 的字体标注
  也覆盖 L2 子页标题，避免同类问题。
- **门禁**：`FAST=1 SKIP_NOVAHOLD=1` PASS：静态 **503 / 0**（第 20 组改为「rail + groups」）、
  store **38 / 0**、rail order **16 / 0**（新增 O7 组页/子页/逐子页行记忆）、LUT host 34 + 14、CJK。
- 产物 **240,376 B / `1edb5d58…`**；**已写卡**（`GX9LDR.BIN` + `NOVALANG d303dbf6…`；
  回滚 `_pre_colourgroup_20261213/` = `03b9d428…` + `ff9575e7…`）。
- 预览：`<项目区>/_tmp/ui-preview/ui_page4_864x480.png`（色彩调节 / 叠加）、
  `ui_colour_looks_864x480.png`（风格 + 列表焦点，L1 收成竖条）。
- **已知**：旧像素/band oracle 未更新；「Leica red / Teal / Mono」仍无 zh 翻译；真机未测。

## 0023（2026-12-13 14:30）：真 L2 行分组 + Luminol 激活（navv8）

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0023-row-groups-activate-2026-12-13.patch` | **普通 diff**（`git apply`）；`d646082` | `f2b-lut-apply-hook` @ `ab2931e`（0022） |

- **真分级**：普通页的 L2 是语义分组（视频=录制/画质/传感器/特效，组内行可跳号），L3 只显示
  该组行；色彩调节组页维持 0022 的子页语义。
- **激活模型**（照 Luminol `s5_ui_mgr.c` 的 `ui_adjust_item`）：删三段式 EDIT；列表 **SET = +1
  环绕并立即提交**，**AF/AE = -1**；L1/L2 的 SET 仍是下探；页眉 LED 绿/琥珀（`ui_set_dirty`，
  日志 `dirty=`）；页脚提示随焦点列切换并中文化。
- **实现**：`nav_pages_v4.h/c` 的 `NAV_MAX_GROUPS=4` + GROUPS 表（行索引可跳号）+ 访问器；
  `ui.c` bucket 抽象 + `ui_grp_sel`；`navanav.c` 的 `nav_activate()`；`LANG_MAX` 64→**80 KiB**
  （zh 块 67,484 B）。`NOVALANG` **67,536 B / `d9b59638…`**。
- **门禁**：静态 520/0、store 37/0、order 23/0（新增 O8）、LUT host 34+14、CJK pack 97 词/388 字形。
  产物 **241,124 B / `d200fac7…`**；**已写卡并真机测试通过**（用户确认分组 / SET 即时改值 /
  AF/AE 回退 / dirty LED / 中文提示）。

## 0024（2026-12-13 16:00）：QUIET 静默加载 + AFL 长按唤起（navv9）

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0024-quiet-trigger-settle-2026-12-13.patch` | **普通 diff**（`git apply`）；953 行 | `0023` 之后的工作树 |

- **QUIET=1**（需 `PERSIST=1`）：boot 完全不碰显示——无 SETTLE、无取景等待、无 swap hook、无合成、
  不武装 FUSE；只做门禁/身份、store、LUT 查找/apply 钩子、驻留键钩，然后返回
  （`verdict=QUIET-READY`）。**唤起** = 既有重呼：长按 AF/AE ≥ `KH_HOLD_MS` → `nav_reopen()`。
- `DEF_SETTLE_MS` 3000→**1000**（就绪由 WAIT 轮询 + PIXGUARD 判定）；卡上显式 `SETTLE=3000`
  需改才生效（现已改 1000）。
- **门禁**：静态 529/0、store 37/0、order 23/0、quiet 16/0；产物 **241,212 B / `bf64cd22…`**。
- **真机**：开机不弹菜单 ✅；AF/AE 无法唤起 ❌（`when=` 面包屑指向载荷没跑完 entry，§36）。

## 0025（2026-12-13 17:30）：唤起诊断（navv10）

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0025-summon-diag-2026-12-13.patch` | **普通 diff**（`git apply`）；1357 行 | `0024` 之后的工作树 |

- **开机面包屑** `when=boot`；**入场第一行收残留钩子**（键钩恢复原字 + `nav_lut_apply_retarget()`
  重指 LUT apply 蹦床）；`AFLHOLD=`（200..5000，默认 **500** ms）；PROBE-2 计数器真正接线
  （`kh0/khkw/khaf/khhit/khrc/khmax`）；`MAGENTA=1` 合成诊断；日志 `scr=`。
- **门禁**：静态 541/0、store 37/0、order 23/0、quiet 19/0；产物 **241,536 B / `339ff6ed…`**。
- **真机**：冷启动 AFL 无法唤起、热重启一次即正常；残留钩子理论反转，主嫌改为冷启动显示层未就绪
  与隐形会话吞键（§36）。

## 0026（2026-12-13 18:05）：LUT 持久化 + LUT 页两态

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0026-lut-persist-two-step-2026-12-13.patch` | 普通 `git diff`（`git apply`）：9 文件 / +395 −83 | `f2b-lut-apply-hook` @ `26ae31f`（navv10） |

- **上机根因**（navv10 `339ff6ed`，日志）：`lutn=5`（1 条 GR-HI + 4 个 cube 槽）、`lutsel=2`，
  但 `apst=-5 apcalls=0 apwrite=0`——安装时 `nav_lut_sel()` 判成 0，apply 钩子没装，菜单 9 次
  切换只改内存；同趟 `NOVAUI.CFG` 的 `LUT_IDX` 仍 1（`NOVAUI.LUT` 的 `LUTSTR=4` 写入成功）。
- **安装**：`nav_lut_apply_install()` 即使 prepare 失败也装钩子（`g_apply_write=1`、select hook
  照设），`apprep=` 记录 prepare 结果；entry 对 store/pack 各加一次延迟重试（20 ms×3）。
- **选择**：包暂时读不到（`n==0`）时仍把请求写进 store；`NOVAUI.LUT` 增写 `LUTSEL=<n>`（与
  `LUTSTR=` 同一个已验证可写的小文件），启动优先读它；store 保存加一次重试并记
  `nsave/nfail/npend/nofile`。
- **交互**：仅 LUT 页改为 A/B 两态。A = 列表选中行（原样）；B = 调节值（页眉 `EDIT`、值块
  `< >`、页脚 `SET Next / AF/AE Prev / <> Leave / Fn2 Done`）。第一次 SET/AF-AE 进入 B，第二次
  才改值；BACK 先退出 B，再按才关菜单。其他页面保持原有“SET 立即改值”。
- **门禁**：`FAST=1 SKIP_NOVAHOLD=1` PASS：静态 **541/0**、store **37/0**、rail order **28/0**、
  quiet **19/0**、LUT/cube host 全过；`test_navv4_edit.py` 19/0。全量 `test_navv4_pages.py` 仍是
  navv6 前的页面表（page 0=Interface / page 10=LUT），已知过期，不是本次回归。
- 产物 **242,788 B / `94814b0a…`**；`NOVALANG` 仍 `d9b59638…`（未变）；**已写卡（后被 0027 替换）**。

## 0027（2026-12-13 18:50）：LUT 切换卡顿 → S5L 17³ + 4 槽缓存

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0027-s5l-17-lut-2026-12-13.patch` | 普通 diff（`git apply`）：6 文件（3 新增）/ +430 −38 | `0026` 之后的工作树 |

- **根因**：切换 `.cube` 在菜单/显示钩子里同步读 1 MB、解析 35,937 行；只有一个 9³ 缓存槽，
  A→B→A 重读 A。
- **格式**：S5L1（LumiMod/Luminol，MIT）：64 B 头 + 2,944 B 9³ 0xBEEF（GX9 不用）+ 19,652 B
  Direct-YCbCr 17³。17³ 节点 `0,16,…,255` 包含 GX9 9³ 节点 `0,32,…,224,255`，直接取子集。
- **载荷**：新增 `nav_lut_s5l.c/.h`；`nav_lut.c` 四槽优先 `LUT00.S5L..LUT03.S5L`（否则 `.cub`），
  每槽 2,187 B 缓存；S5L 标题进菜单；`luterr=8` 表示 S5L 头/CRC/读失败。
- **工具**：`tools/bake_s5l_gx9.py`（纯 Python，可被后续 GUI 复用）：cube → 17³/33³ GX9-delta
  表 → S5L1；标题/style/CRC/batch/info。
- **精度**：S5 助手默认 clip 与现行表超范围 maxdiff 29；GX9-delta 版 GL200/Kodak/HASSELBLAD/
  Polaroid 全部 maxdiff=1、无一 >1（4 张真实 S5L 经载荷 C 解析器复核）。
- **门禁**：静态 541/0、store 37/0、order 28/0、quiet 19/0、S5L host ALL PASS；BSS 453,596 B，
  槽尾余量 479,260 B。产物 **243,716 B / `545e603f…`**，**已写卡（18:48；回滚 `_backups/_card_pre_s5l_20261213/`）**。

## 0028（2026-12-13 19:10）：Fn2 退出泄漏修复 + 首次冷启动排障

| 补丁 | 内容 | 基线 |
|---|---|---|
| `0028-fn2-exit-coldboot-wd-2026-12-13.patch` | 普通 diff（`git apply`）：4 文件 / +300 −45 | `0027` 之后的工作树 |

- **Fn2 → Q.MENU**：`nav_release_all()` 不再立即 `keyfilter_release()`；退出时把 keyfilter
  缩窄为 `KF_K_FN2` 并保持到键松开 +150 ms，由驻留键钩释放（`kfg=` 可验）。
  `kf_filter` 对 group D 只清 Fn2（0x80），功率/快门位不动。
- **首次冷启动（真机后仍未解决）**：干净 entry（键字为 0）直接武装键钩；AFL 阈值到达先 `rec_load`，显示记录未就绪就挂起，并在 100 ms×10 / 2.5 s 内重试。上一趟的 `kh_n/kh0/armed/hits/rc/done` 在下次开机以 `pkh_*` 写日志。
- **冷启动第二次无法唤起**：`nav_reopen` 成功但 3 s 内没有 compose 时，`hook_swap` 看门狗
  `nav_release_all()+unhook()` 交还相机（`rwd=1`），避免 `st.done=0` 的隐形会话吞掉后续
  AF/AE；下一次长按 AF/AE 是新的 summon。
- **冷启动死机定位**：entry 新增 `when=boot-lut` / `when=boot-key` 面包屑；若偶发死机，
  卡上日志最后一行就是停点（`when=boot` 表示死在 store/LUT 之前）。
- **门禁**：`FAST=1 SKIP_NOVAHOLD=1` PASS：静态 541/0、store 37/0、order 28/0、quiet 19/0。
  产物 **244,528 B / `00a8b62f…`**；`NOVALANG` 未变；**已写卡（2026-12-13 晚；回滚 `_backups/_card_pre_cold2_20261213/`）**。
- **真机结论**：Fn2 退出 ✅（用户确认不再弹 Q.MENU）；**首次插卡冷启动仍无法唤起 ❌**（热启动后才行），看 `pkh_*`/`when=*`。
