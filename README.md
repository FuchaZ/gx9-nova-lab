# gx9-nova-lab

> **Panasonic Lumix DC-GX9（国行，固件 1.5）固件研究 · 刷机/救回链 · NOVA 卡载荷移植**
>
> 仅用于自有设备的固件研究、互操作性与个人备份。不提供官方固件、签名密钥或一键刷机工具。

---

## 1. 项目定位

本仓库把 GX9 固件逆向、刷机/救回、卡载荷开发三条线放在一起，重点是**可复验的地址、可回滚的刷写、可重复的真机证据**。

> 四个项目的关系（本体 / 兄弟 / 同类型 / 上游父项目）与引用规则见 **[`docs/PROJECT-MAP.md`](docs/PROJECT-MAP.md)**：
> 本仓库是**本体**（唯一写通道）；载荷源码在**参考实现** `angelevil-code/gx9-nova-menu` 的克隆里开发
> （与我们**同一起点 `18e93af`**，同源部分可直接移植；我们的差异记在 `patches/`，不是交付给对方）；
> `hoangphi01/novax9` 只作参考；UI 层来自**上游父项目** `frxncyyy/nova`。

| 本仓库提供 | 本仓库不提供 |
|---|---|
| GX9 1.5 地址表（字节级证据 + 可信度分级） | 官方固件镜像 / 下载站 |
| 造包、验签、审计、反汇编工具（纯离线） | 签名私钥 / 厂商密钥 |
| 刷机路径、变砖诊断、救回步骤（真机记录） | 一键刷机工具 |
| 卡载荷源码与真机日志（菜单 / LUT / 输入隔离） | 对其他机型或固件版本的兼容性承诺 |
| 与独立路线的交叉验证记录 | 商业用途授权 |

> 与 Panasonic 无关联。刷机有风险，动手前先读 §4。

---

## 2. 当前状态（2026-12-13 晚）

> **工作方式（2026-12-13 用户指示，覆盖同日早间"构建完直接写卡"）**：**默认不写卡**——构建产物只落
> `out/` 并报告 sha；只有用户当轮明确说"可以上卡"才写。写卡流程：回滚备份**存本机**
> `<项目区>/_backups/_card_pre_*`（卡上不留备份文件夹）、复制后逐文件核对 sha256、`Write-VolumeCache`，
> 弹出拔卡由用户自己来。卡根只放 nova 现役文件与 `DCIM/PRIVATE`，测试残留不上卡。

> **2026-12-13 晚：Fn2 退出泄漏修复 + 首次冷启动排障（`0028`），产物 `00a8b62f…`
> （244,528 B），已写卡（2026-12-13 晚；回滚 `_backups/_card_pre_cold2_20261213/`）。**
> **真机结论：Fn2 退出不再弹 Q.MENU ✅；首次插卡冷启动仍无法唤起（热启动后才行）❌**——
> arming / 显示就绪 gate / 3 s 看门狗均未解决；需读首次冷启动后热启动日志的 `pkh_*` 与 `when=*`。Fn2 退出时 keyfilter 原来在 `nav_release_all()` 里立即恢复，相机
> 的 Q.MENU 会看到同一次 Fn2；现在退出时把 keyfilter 缩窄为 **只清 Fn2** 并保持到键松开
> 后 150 ms，由驻留键钩释放；group D 也只清 Fn2（功率/快门不动）。排障措施（未闭环）：`nav_reopen`
> 后 **3 秒仍未 compose** 就看门狗交还相机（`rwd=1`），避免 `st.done=0` 的隐形会话吞掉后续
> AF/AE；首次冷启动：干净 entry 直接武装键钩，AFL 阈值到达先检查显示记录，未就绪则挂起并在 100 ms×10 / 2.5 s 内重试；上一趟的 `pkh_*` 在下次开机进日志。新增 `when=boot-lut` / `when=boot-key` 面包屑，用于定位偶发冷启动死机停在哪一步。
> 门禁：静态 541/0、store 37/0、order 28/0、quiet 19/0。详见 [`PROGRESS.md`](PROGRESS.md)
> 顶部与 [`docs/OPEN-ISSUES.md`](docs/OPEN-ISSUES.md) O15/O16。

> **2026-12-13 晚：LUT 切换卡顿修复（`0027`，S5L 17³ + 4 槽缓存），产物 `545e603f…`（243,716 B），
> 已写卡（后被 `0028` 替换）。** 上机反馈“能切换但很卡”：每次切到 `.cube` 都在菜单/显示钩子里同步读 1 MB、解析
> 35,937 行，而且只有一个 9³ 缓存槽，A→B→A 会重读 A。改为 S5L1 容器：64 B 头 + 19,652 B
> Direct-YCbCr 17³ 表，取 9³ 子集（22,660 B/张），加 4 槽缓存后切回瞬时。采样按 GX9 delta 烘焙；
> S5 助手默认 clip 会让超范围节点最多差 29 个 6-bit 码，delta 版与现行表 maxdiff=1。
> 工具 `tools/bake_s5l_gx9.py`；详见 [`docs/analysis/S5L-17x17x17-2026-12-13.md`](docs/analysis/S5L-17x17x17-2026-12-13.md)。

> **2026-12-13 18:05：LUT 持久化 + LUT 页两态交互修复（`0026`），产物 `94814b0a…`（242,788 B），
> 已写卡（后被 `0027` 替换）。** 上机日志（navv10 `339ff6ed`）显示 `lutn=5`、`lutsel=2`，但 `apst=-5 apcalls=0
> apwrite=0`：安装时 prepare 判成 0，apply 钩子根本没装，菜单里 9 次切换只改内存；同时
> `NOVAUI.CFG` 的 `LUT_IDX` 没更新（`NOVAUI.LUT` 的强度写入成功）。修复：钩子即使没表也先装、
> entry 对 store/pack 各加一次延迟重试、选择在包暂时读不到时也写 store、并把选择写进已验证可写的
> `NOVAUI.LUT`（`LUTSEL=`，启动优先读它）；LUT 页改为 A/B 两态（A=选中行；B=调节值：页眉 EDIT、
> 值块 `< >`、SET/AF-AE 提示），只影响 LUT 页。门禁：静态 541/0、store 37/0、order 28/0、
> quiet 19/0、host LUT/cube 全过（`FAST=1 SKIP_NOVAHOLD=1`）。详见
> [`PROGRESS.md`](PROGRESS.md) §37 与 [`docs/OPEN-ISSUES.md`](docs/OPEN-ISSUES.md) O6/O13。

> **2026-12-13 晚：静默唤起排障中（navv10 `339ff6ed…`，241,536 B，已写卡）。** navv9（QUIET 首版）
> 真机故障"开机不弹 ✓、AFL 不唤起 ✗"，且从未写日志——**载荷没跑完 entry**（一次误读已纠正：
> 卡上 14:39 日志是 navv8 的会话）。navv10 加了开机面包屑（`when=boot`）、入场第一行收残留钩子
> （键钩恢复原字 + LUT apply 蹦床重指）、`AFLHOLD=`（默认 500 ms）、真实诊断计数器、`MAGENTA=1`
> 洋红开关。真机最新：**冷启动 AFL 无法唤起、热重启（不拔电）一次即正常**——残留钩子理论反转，
> 新主嫌是"冷启动时显示层未就绪 + 隐形会话吞掉后续按键"。详见 [`PROGRESS.md`](PROGRESS.md) §36。

> **2026-12-13 16:00：触发方式改为「静默加载 + AF/AE 长按唤起」（`0024`，源码 navv9），产物
> `bf64cd22…`（241,212 B），未写卡。** `QUIET=1`（需 `PERSIST=1`）：开机完全不碰显示、不自动弹菜单，
> 只做门禁/store/图像侧/驻留键钩的静默加载（`verdict=QUIET-READY`）；长按 AF/AE 约 0.6 秒唤起菜单
> （与 Fn2 关闭后的重呼同一条路径）。另 `SETTLE` 默认 3000→**1000 ms**（就绪由 WAIT 轮询 + PIXGUARD
> 判定，睡眠只是垫场；当时卡上显式 `SETTLE=3000` 需改，现已改为 1000）。门禁：静态 529/0、store 37/0、order 23/0、
> quiet 16/0。上机需改卡 `NOVAHOLD.CFG`：`SETTLE=1000` + `QUIET=1`。详见 [`PROGRESS.md`](PROGRESS.md) §35。

> **2026-12-13 14:30：L2 真分组 + Luminol 确认态（`0023`，源码 navv8），已写卡并真机测试通过：
> `d200fac7…`（241,124 B）+ `NOVALANG d9b59638…`（67,536 B）。**
> 三级菜单真分级：普通页的 L2 是行分组（视频=录制/画质/传感器/特效，组内行可跳号），L3 只显示
> 该组的设置行；色彩调节组页维持 0022 语义。确认态改为 LumiMod/Luminol 模型：列表里 SET = 值 +1
> 环绕并**立即生效提交**（无编辑/确认两段式），AF/AE = -1 回退；页眉 LED 绿/琥珀显示未保存；
> 页脚提示随焦点列切换（进入/改值）并中文化。静态 520/0、store 37/0、order 23/0。
> 回滚：本机 `_backups/_card_pre_colourgroup_20261213/`（= `1edb5d58…` + 旧语言包）。
> 卡根已清理测试残留与 S5 材料。详见 [`PROGRESS.md`](PROGRESS.md) §34。
>
> **2026-12-13 12:40：颜色类页面已合并为「色彩调节」组（`0022`，源码 `ab2931e`），已写卡：
> `1edb5d58…`（240,376 B）+ `NOVALANG d303dbf6…`（63,860 B）。**
> L1 收成 7 项：LUT / 界面 / 图像质量 / 视频 / 色彩调节 / 工具 / 关于；色彩调节的 L2 是
> 叠加 / 风格 / 色调调节 / 色彩混合 / 分色色相，三级是该子页的行与值。静态 503/0、
> store 38/0、rail order 16/0。回滚：卡 `_pre_colourgroup_20261213/` = `03b9d428…` +
> `NOVALANG ff9575e7…`。详见 [`PROGRESS.md`](PROGRESS.md) §33。
> **卡已于 12:50 从电脑安全弹出，等待真机验证；写入时 F: 已核对两个 sha256 并刷卷缓存。**
>
> **2026-12-13 12:05：LUT 页已提到最前（`0021`，源码 `3b04341`），产物 `699c5d06…`（239,512 B），
> 未写卡。** LUT 是第 0 页、菜单打开就在它上面；Interface 移到第 1 页（四个持久设置仍归它）。
> 导轨两端夹紧（不再回卷）、L1 加滚动条、页眉显示当前页标题、L2 加宽到 200 px；新增
> `test_navv4_order.py` 10/0。卡上仍是 `03b9d428…`，要上机把 `gx9-nova-menu/out/GX9LDR_NAVV4.BIN`
> 复制为 `a:\GX9LDR.BIN` 即可（`NOVALANG` 不变）。详见 [`PROGRESS.md`](PROGRESS.md) §32。
>
> **2026-12-13 11:40：UI 已升级为 864 全宽 + 三级焦点（`0020`），卡上 `03b9d428…`（239,308 B）。**
> 864×480 铺满；L1/L2/列表三级焦点：L1 的 UP/DOWN 切页（LUT→关于按 UP），LEFT/RIGHT 换焦点，
> SET 下探/EDIT，BACK 退出；**没有 `UISTYLE` 开关**。旧像素/band oracle 未更新，构建用
> `FAST=1 SKIP_NOVAHOLD=1`。回滚：卡 `_pre_wideui_20261213\` = `617b78c9…`（720 第一版 UI），
> `_pre_luminol_ui_20261213\` = `fd2d2b8f…`（LUT 版）。预览：
> `<项目区>/_tmp/ui-preview/ui_actual_864x480@2x.png`；
> 详见 [`docs/analysis/Luminol-UI-2026-12-13.md`](docs/analysis/Luminol-UI-2026-12-13.md) §8。
>
> **2026-12-13 凌晨（离线）：LUT 静态加固 `0018`，全量离线 PASS，产物 `fd2d2b8f…`（240,748 B），
> 尚未写卡。** 内容：读包失败关闭、2187 B 表按记录缓存（builder 路径不再反复读卡）、瞬时失败有界重试、
> pending 选择、`rec>4096` 拒绝、LUT 页同数量换包刷新；新增 `.cube` 4 槽（`LUT00.cub`..`LUT03.cub`，N=12 前导零修复，与 `cube2gx3.py` 对照通过）；host 测试 34 + 14 checks。
> 全量门禁 PASS，静态 477 / 0；未刷机、未碰相机。详见
> [`docs/analysis/LUT-静态加固-2026-12-13.md`](docs/analysis/LUT-静态加固-2026-12-13.md)。
> `.cube` 运行时解析器实验因 N=12 中性轴失败**未集成**（停在 `<项目区>/_tmp/lut-cube-experiment/`）。
>
> **此前（2026-12-13 02:07）：菜单内重启白屏已修复并闭环 —— `f741f9e0…`（237,096 B）。**
> 根因：菜单开着关机后 GX9 不清 RAM，上一趟的 OSD 钩子留到下一次开机，并在载荷重新进入之前动了显示路径。
> 证据：十份异常日志九份 `apst=-1`；只把 `OSDOFF` 改成 0 后 4/4 不白屏、原版 1/1 白屏；白屏时拍的照片正常。
> 修复 = 新开机守卫（`0017`）：交换钩子在下一次开机的第一次交换只恢复站点；OSD 过滤器发现 tick 倒退就自行放行。
> 全量门禁 477 + 375 + 38 + 405 + 168 + 124，0 失败。**上机八趟不白屏，flight 18 捕到守卫触发**：
> `when=install stale=1 prevopen=1 left=0 fail=0`，同一趟取景正常。详见
> [`out/analysis-white-screen-osd-leftover-2026-12-13.md`](out/analysis-white-screen-osd-leftover-2026-12-13.md)。
> 本线源码 @ `e9b861f`，回滚点 `119daf95`（卡上 `_pre_staleguard_20261213/`）。
>
> **此前（2026-12-13 凌晨）：本线源码 @ `882e638`，产物 `119daf95…`（236,912 B）。**
> 今晚的三次真机飞行：① `896881c1` **插卡即重启** —— 已定位是我把 FUSE READY 搬进 `hook_swap`
> （显示钩子里做卡 I/O），**已回退**；② `47a5e32a` 不重启但 LUT 不生效 —— 根因是装表那一刻"选择"=0
> （`apst=-5`、`luterr=0`，释放时 `lutsel=1` 来自菜单按 SET），已改成"显式请求不被丢 + 读失败重试 +
> 被 clamp 的值不落盘"；③ **`a5a1f433` 上机通过（2026-12-12 23:45）**：LUT 冷启动（先插卡后开机）就生效 ——
`apst=0 apsel=1 apcalls=1008 apwrite=1003 apwmode=7 apwflags=7 lutn=1 lutld=0 luterr=0`；
LUT 页调强度实时重打包（`lutstr` 2→3，`NOVAUI.LUT` 落盘）、AF/AE 唤回 2 次（`reopen=2`）。
同一条日志暴露一个**误报**：`rbad=1` 其实是审计了本趟没装的站点（`kswreq=0 kswinst=0 uihook=0`），
已改成"只审计这趟真的装过的站点"，并补上兄弟 navv41 的 **CFG 超长守卫**（`why=0x37 refuse=cfgover`）。
当时的产物 **`119daf95…`（236,912 B）**；它已随 `f741f9e0` 上机（`rbad=0 cfgover=0`）。
> 默认 `MUTE_MASK` 与组 B 转盘位的冲突已修（`0x8` 既是 `K_UP` 又是转盘 2 负方向）—— 串键的具体嫌疑。
> 兄弟工作树（`angelevil-code/gx9-nova-menu`，我们无写权限）的 `origin/main` 当时已到 `521a8b5`(navv41)
>（2026-12-13 晚已到 `d7ad69a` navv51/stage 2，见 §6），
> 他们的 P0 是 **CFG 截断**（616 B 卡被 511 B 缓冲截断，丢掉 `AWAY=1`，整趟 LUT 没开）；我们的缓冲是
> 1024（可用 1023），卡上 370 B 安全，但这条教训要补（超长记 `cfgtrunc=1` 并拒绝）。
> **未解问题与判据统一记在 [`docs/OPEN-ISSUES.md`](docs/OPEN-ISSUES.md)**（O2 串键 / O4 唤回后 OSDOFF / O6 多表；O1、O3 已闭环）。
>
> | 项 | 当前值 |
> |---|---|
> | flash program | 不变：`GX9_minimal_v154_signed`（`0x0154`）：`0x8407D030 = 21f6e6ff`（卡钩子）+ `0x03E9F000` 152 B stub；`0x8407CF9A`、`0x84758000`、`0x83F79020` 均为官方 |
> | 卡载荷 | **`00a8b62f…`（244,528 B，Fn2/冷启动修复，`0028`）+ `NOVALANG d9b59638…`（67,536 B）+ GR-HI `b80f55fa…` + `LUT00..03.S5L`（各 22,660 B）**（2026-12-13 晚写卡）；回滚：本机 `_backups/_card_pre_cold2_20261213/` = `1c3d2bc6…` + 4 个 S5L + 旧 `NOVAUI.LUT`；更早 `_card_pre_fn2wd_20261213/`、`_card_pre_s5l_20261213/` |
> | CFG | `SETTLE=1000`、`QUIET=1 PERSIST=1 KEYFILTER=1 PIXGUARD=1 OSDOFF=1 SWALLOW=0 LUTAPPLY=2 LUTKEEP=1`（`AFLHOLD` 默认 500 ms）；`NOVAUI.LUT` = 当前 `LUTSTR=3`（75%）+ `LUTSEL=5`（LUT03 / Polaroid 600）；`NOVAUI.CFG` 的 `LUT_IDX` 仍为 1（store 写失败，O17） |
> | 真机状态 | 菜单呼出/隐藏 ✅ · **AF/AE 重开 ✅（`reopen=3/0`，后续 `reopen=5`）** · **LUT 强度 ✅** · **LUT 选择持久化 ✅（`NOVAUI.LUT` 的 `LUTSEL=5`；`NOVAUI.CFG` 仍失败，O17）** · **apply 站点收养 ✅** · **遗留钩子让位 ✅（flight 18：`stale=1 prevopen=1 left=0`）** · **LUT 首次开机生效 ✅（`a5a1f433`，`apcalls=1008 apwrite=1003`）** · **串键：已定位到组 B 的 `0x8` 冲突并修，待复核** · **菜单内重启白屏 ✅ 已修复（`f741f9e0`，八趟不白屏，含守卫触发的 flight 18）** · **S5L 切换 ✅（用户确认“一切生效”）** · **Fn2 退出 ✅（`0028`，用户确认不再弹 Q.MENU）** · **首次插卡冷启动 ❌（`0028` 未解决，热启动后才行）** |
>
> **事故一句话**：读卡 hook 被前移到 `0x8407CF9A`（媒体循环第一轮、FS 未就绪）→ 插卡必崩。
> 解法 = 三键 **↑** + 官方 `MC282.upd` 让卡在 program 启动前挂载（崩溃前提消失）+ 回放刷高版本包；
> 25% 的“请关闭相机然后重新打开”是**重启提示，不是失败**。
>
> - 完整复盘（精确到分钟的时间线、决策根因、恢复决策树）：
>   [`docs/rescue/POSTMORTEM-2026-12-11.md`](docs/rescue/POSTMORTEM-2026-12-11.md)
> - 原始事故记录：[`docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md`](docs/rescue/INCIDENT-2026-12-11-hookmsg-boot-loop.md)
> - 刷机流程：[`docs/rescue/SERVICE-MODE-FLASH-PROCEDURE.md`](docs/rescue/SERVICE-MODE-FLASH-PROCEDURE.md)
> - 历史包材料：[`docs/rescue/RESCUE-PLAN-2026-12-11.md`](docs/rescue/RESCUE-PLAN-2026-12-11.md)、
>   [`out/analysis-hookmsg-2026-12-11.md`](out/analysis-hookmsg-2026-12-11.md)

| 模块 | 状态 | 摘要 |
|---|---|---|
| 相机 / 刷机 / 救回 | ✅ | **开发基线（2026-12-11 傍晚恢复）**：卡加载点固件 `0x0154`（`0x8407D030` + 152 B stub）；无事故 hook；插卡正常 |
| 卡载荷菜单 | ✅ | 11 页 / 48 行 / 403 值（语言行一项 + LUT 页两行）；**`8ddeecb3…` 上机**：呼出/隐藏、Fn2 退出、AF/AE 重开均正常；**疑似串键待定位** |
| LUT 页 + apply | ✅ | 菜单选 LUT，预览与 JPEG 均生效；Cb/Cr 修正表已验证 |
| LUT 强度 | ✅ | 0/25/50/75/100，`LUTAPPLY=2` 路径实测写 section（`apwrite>0`）；25% 不再等于 0；EDIT 长按 UP/DOWN 连发（400 ms 后 100 ms/步）；**疑似串键待定位** |
| LUT 持久化 / 页面同步 | ✅ | `a:\NOVAUI.LUT` = `LUTSTR=0..4`；重启读回（`lutstr=1` 实测）；菜单第 0/1 行跟随真实 `nav_lut_sel()`/`nav_lut_strength()`，不再显示 Off/旧档位 |
| apply 站点收养 | ✅ | 上一轮未释放留下的本构建 B.W 被收养（`apst=0`），不再 `-1` 拒绝；签名按 unit shadow 强制换新，重启后无需再点一次 LUT |
| 菜单守卫 | ✅ | alpha 90%→50%；`pixres=0`、`composed=1`，菜单与 LUT 页真机 |
| 载荷安全闸门 | ✅ | 最近一轮日志 `stage=2 fail=0 refuse=-`、`verdict=HOOKED-THEN-RELEASED`；FUSE/SAFE/IDGATE 正常 |
| LUT 静态收口 | ✅ | `LUTFLAGS=0x07` 路径 2026-12-10 上机通过（`lutflags=7`、`apwrite=295/apwflags=7`）；`0x05` A/B、`LUTPROBE`、多表 UI、`LUT3D_HOOK` 仍未上机；见 `out/lut-static-report-2026-12-10.md` |
| SMP 跨核缓存 | ✅ | 五条代码补丁路径 IRQ 锁 + `ICIALLUIS/BPIALLIS`；跨核实测待补 |
| 主动呼出 | ✅ | N12 常驻键钩子（`PERSIST=1`）：Fn2 退出后 AF/AE 半秒长按可呼出；**`8ddeecb3` 实测 `reopen=3/0`，后续 `reopen=5`**。`nav_release_all()` 仅在 `!PERSIST` 时释放 keyhook |
| 菜单内重启 | ✅ | **已修复（`f741f9e0`，`0017` 新开机守卫）。** 根因 = 菜单开着关机后上一趟的 OSD 钩子留到下一次开机并提前动作（`out/analysis-white-screen-osd-leftover-2026-12-13.md`）。上机八趟不白屏；flight 18 `prevopen=1 stale=1 left=0 fail=0` + 取景正常 |
| 多表实时切换 | 🟡 | 单表 GR-HI 已验证；2 表包已备，未上机 |
| 值写相机 | 🟡 | navv10 页 0：24 读 / 22 写，仅离线；从未上机 |
| 触摸隔离 | 🟡 | 构造器 patch 已应用；点屏 AF 框待复验 |
| 新卡加载点 `0x8407D030` | ✅ | 当前 hybrid 固件已刷入；canary 在挂载成功时写出 `GX9TRIG.TXT`；菜单载荷仍待复测 |

**相机固件基线（2026-12-12 15:55 核对；之后未变）**：**开发基线**。
flash 仍是 `GX9_minimal_v154_signed`（`669ca9d4…`），service mode 只读 8 项全部符合：
`0x8407D030 = 21 f6 e6 ff`（卡钩子）、`0x8407CF9A = 40 f1 55 fa`（官方）、`0x84758000` 全 `FF`、
`0x83F79020 = 3c f2 cc fe`（官方）、`0x83F7905E = 02 f0 99 ff`（官方）、
`0x83F60000 = 51 01 54 01`（program `0x0154`）、`0x03E9F000 = 7f b5 88 b0…`（152 B stub）、
公钥块 `0x84622BAA = 5457292f…`（官方）。
卡上 6 件套 = `out/card-lut-immediate-repeat-2026-12-12/`
（`GX9LDR 8ddeecb3…` 235,720 B + `NOVALANG ff9575e7…` 62,256 B + `NOVALUTS b80f55fa…` GR-HI
+ `NOVAUI.LUT` 当前 `LUTSTR=4`；CFG `SETTLE=3000`、`SWALLOW=0 KEYFILTER=1 PIXGUARD=1
PERSIST=1 OSDOFF=1 LUTAPPLY=2`）。
**2026-12-12 15:5x**：离线全量 458/348/38/405/… 全过；上机已证 **LUT 强度 / 持久化 /
页面同步 / apply 站点收养 / AF-AE 唤回**；**签名强制换新 + EDIT 长按连发**已上机，
**用户报告疑似串键，未定位**；白屏已修复并闭环（`f741f9e0`，flight 18 的守卫触发日志见 OPEN-ISSUES O3）。
旧 `c810662e` 基线备份仍在 `_card_backup_2026-12-12/`，可随时回滚。
**注意（2026-12-12 更正）**：`0x8407D030` 位于**事件回调**（`0x8407CF78`）内，
**不是启动早期路径**——「不插卡开机 → 进正常界面 → 热插卡」实测会再次进入该回调
（[地址表 §3.2](docs/analysis/GX9-地址表-v0.md)），所以**插卡读完即出菜单，无需拍照**。
旧文档"必须拍照一张"的说法不准确，已更正。恢复步骤见 [`docs/flash/`](docs/flash/README.md)。

**历史卡包（不再代表当前状态）**：`1cda2a30`（旧基线）、`2292603d`（task 模型）、
`88bac8f7`（N12+LUT）、`57c73978`（UI 焦点中间版）均保留在 `out/card-*`；逐次实验日志与判据见 [`PROGRESS.md`](PROGRESS.md)
§16–§19 与各卡包 README。**当前卡只以上表为准。**
**完整状态与逐次日志**：[`PROGRESS.md`](PROGRESS.md) ·
[`out/analysis-project-status-2026-12-10.md`](archive/analysis/analysis-project-status-2026-12-10.md)。

---

## 3. 已验证能力 / 已知限制

### 已验证（**本机真机**，2026-12-13 晚；`0028` 飞行 + 用户确认）

- 卡载荷从 SD 卡启动；**7 个 L1 项**（LUT / 界面 / 图像质量 / 视频 / 色彩调节 / 工具 / 关于）、48 行、403 值；
  中文界面；两级分组（L2 组 / 子页、L3 行）与 Luminol 式激活（列表 SET = +1、AF/AE = -1）实测。
- **实时 3D LUT 冷启动即生效**：`apst=0 apsel=1 apcalls=1008 apwrite=1003 apwmode=7 apwflags=7`，
  dispatcher 路径写 section，回放/固定图被跳过（`apfix=2`），签名与固件 shadow 一致。
- **LUT 强度 0/25/50/75/100% 实时重打包并落盘**（`NOVAUI.LUT`，`lutstr` 2→3 实测）。
- **LUT 选择持久化**：`NOVAUI.LUT` 的 `LUTSEL=5` 保持（`NOVAUI.CFG` 的 `LUT_IDX` 仍写不进，O17）。
- **S5L 17³ 四槽切换**：用户确认“一切生效”；菜单显示 GL200 / Kodak 2383 / HASSELBLAD Blue / Polaroid 600，
  切回已用过的表无读卡。
- **Fn2 退出不再弹相机 Q.MENU**（`0028`，用户确认）。
- 按键：↑ ↓ ← → / MENU-SET / Fn2 / AF-AE / PLAY 实测；`PERSIST` 常驻键钩子唤回（`reopen=3/5`）。
- 安全闸门：`FUSE` / `SAFE` / `IDGATE` + `GX9S` 自校验；`rbad=0`（只审计本趟装过的站点）。
- 救回：三键 `PLAYBACK + Q.MENU` + 官方包；service mode 刷机（见 `docs/flash/`、`docs/rescue/`）。

### 已知限制（按线标注；**兄弟线**的结论未在本机复验就不算我们的）

**本线（`navv4`，本仓库直接出卡）**

- **不含相机页 0/9 的真读真写**：那是兄弟线 navv10/11 起的特性，本仓库**未复验**。
- **首次插卡冷启动无法唤起（`0028` 未解决）**：热启动后才行；`0028` 加了显示就绪 gate、
  100 ms×10 / 2.5 s 重试、3 s 看门狗（`rwd=1`）与 `pkh_*` / `when=*` 诊断，均未闭环（O16）。
- **`0x05` vs `0x07`**：纯亮度 LUT 的 A/B 未做；GR-HI 黑白只能作旁证。
- **`apu1` 不是 still/JPEG 判据**：`apu1=0` 时 JPEG 仍可能带 LUT，以 PC 上的文件为准。
- **唤回后不再重装 OSDOFF**（`osdst=255`）：水平仪/直方图会回来，直到下次插卡
  （在按键任务里装 OSD builder 有死锁风险，故意不做）。
- **菜单内重启白屏**：**已修复（`f741f9e0`，`0017`）**。根因是菜单开着关机后上一趟的 OSD 钩子留到
  下一次开机并提前动作；上机八趟不白屏，flight 18 的 `prevopen=1 stale=1 left=0 fail=0` 就是守卫
  起作用的现场。"把 READY 写进 `hook_swap`（显示钩子里做卡 I/O）"会独立造成**插卡即重启**，该改动保持回退。
- **串键**：已定位到默认 `MUTE_MASK` 与组 B 拨盘位（`0x8` 既是 `K_UP` 又是转盘 2 负方向）的冲突并修，
  **待真机复核**。
- 触摸后 AF 框、AWAY 日常化、`0x8407D030` 刷写、camset、EEPROM 等仍未验证。
- 单台国行 GX9，不能保证其他区域/批次。

**兄弟线（`angelevil-code/gx9-nova-menu` → `d7ad69a` navv51 / stage 2；以下均据其报告，未在本机复验）**

- 2026-12-13 晚已推进到 **navv51（stage 2）**：真机 GX9 菜单可用，reset loop 由 boot guard + RAM fuse
  解决；864 三栏 UI + Fn2；OSD 平面整场关闭（`osd0=0x10001C40`）消除了 AF 叠加框。film 页 SET 仍在
  显示回调里读卡（`filmpend=0`），是他们的下一步。以上均未在本机复验，只作参考。
- 我们的 `navv4` 与它**零共享**（自 fork 点 `18e93af` 起本线 61 / 上游 68 个提交），只做特性级互移
  （见 `docs/PROJECT-MAP.md` §3）。

---

## 4. 安全与救回（先读）

- **刷机有黑屏风险。** 本仓库记录过一次真实事故（v6）：黑屏、USB 不枚举、按键无效。
- **唯一可靠救回**：拔电池 ≥ 2 分钟 → 卡根放回滚包 → **先插卡** → 按住
  `PLAYBACK + Q.MENU` → 上电 → 进回放模式 → 更新确认。
- **三键在事故态无效**：键扫描任务没有启动，不要指望三键兜底。
- ⛔ 不要 hook `0x8405056C` 函数入口、`0x841BAFC0`，或盲写 image 槽；旧路径已被真机否决，
  详见 [`out/analysis-route-review-2026-12-09.md`](out/analysis-route-review-2026-12-09.md)。
- 卡载荷只改 RAM；异常时拔卡/拔电池。`LUTKEEP=1`、AWAY 钩子需要**拔电池 ≥10 秒**才清除。

---

## 5. 快速开始（只读，不碰相机）

```bash
# 自备官方 1.5 包放到 firmware/GX9__V15.bin
# SHA-256: c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801

# 解包 + 逐组件校验
python tools/fw15_extract.py

# 任意机型解包（姊妹机型对比用；密钥按机型字自动查表，逐项验 SHA-256）
python tools/lumix_unpack.py --list firmware/GX9__V15.bin
python tools/lumix_unpack.py <任意机型UPD.bin> out/unpacked
python -I tools/test_lumix_unpack.py        # 自检（含真实固件端到端解密）

# 地址表复验（离线）
python gx9_analyze.py verify

# 造包链自检（需要 .nova-src/）
python tools/gx9_build.py selftest

# LUT 打包器的 Cb/Cr 回归
python -I tools/test_novaluts_cbcr.py
```

> `usb/` 下的脚本会连接相机并可能写 RAM；不熟悉时只跑上面的离线命令。

### 5.1 构建卡载荷（迭代默认 `FAST=1`）

载荷源码在**兄弟工作树**的 `port/gx9/navv4/`（仓库 `angelevil-code/gx9-nova-menu`，
放在本机哪里都行 —— 下面用变量 `NOVA_SRC` 指它，**不写死盘符**）。
**日常迭代默认用 `FAST=1`**，不要每次跑全量：

```powershell
$env:NOVA_SRC="<兄弟工作树的绝对路径>"      # 例：X:\work\gx9-nova-menu
$env:FAST=1
$env:PY="py"
$env:NOVA_CJK_FONT="$env:NOVA_SRC/port/gx9/cjk/fonts/NotoSansSC-VF.ttf"
sh "$env:NOVA_SRC/port/gx9/navv4/build_navv4_local.sh"
```

```bash
# Git Bash 等价写法
NOVA_SRC=<兄弟工作树的绝对路径>
FAST=1 PY=py NOVA_CJK_FONT="$NOVA_SRC/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
  sh "$NOVA_SRC/port/gx9/navv4/build_navv4_local.sh"
```

- `FAST=1` 跳过 `test_navv4_edit.py`、`test_navv4_pages.py`、`test_navv5_pages.py` 和 OSDOFF
  四个单线程 Unicorn 套件，保留静态检查、`test_navv4_store.py` 与 novahold 回归；
  实测 **约 32 秒**（全量约 10 分钟），产物与全量**逐字节一致**。
- **出卡前**去掉 `FAST=1` 跑一次全量——这是唯一需要全量的情况。
- **必须显式 `PY=py`**：本机没有 `python`，否则镜像 size-word/封尾步骤会失败，
  `out/GX9LDR_NAVV4.BIN` 可能还是上一次的旧文件（hash 看起来“对”，其实没重建）。
- 截图里的一行式（`env:FAST=1; env:PY="py"; ...`）是同一组变量；在 PowerShell 中
  `$env:` 的 `$` 不能省。

---

## 6. 卡载荷怎么用

卡根最少放：

```
GX9LDR.BIN
NOVALANG.BIN
NOVAHOLD.CFG
```

LUT 卡再加 `NOVALUTS.BIN` + `NOVAUI.CFG`（`LUT_IDX`）。

- **P/取景插卡**，等 3–10 秒接管显示；静默模式（`QUIET=1`）下开机不弹菜单，长按 `AF/AE` 约 0.5 s 唤起；
  `←/→` 翻页、`↑/↓` 选行、`MENU/SET` 激活、`Fn2` 退出。
- 当前 SD 卡包：**`00a8b62f…`**（244,528 B，`0028` = Fn2 退出修复 + 冷启动排障）
  + `NOVALANG d9b59638…`（67,536 B）+ GR-HI `b80f55fa…` + `LUT00..03.S5L`（各 22,660 B）；
  `NOVAHOLD.CFG` = `QUIET=1 SETTLE=1000 PERSIST=1 KEYFILTER=1 PIXGUARD=1 OSDOFF=1 SWALLOW=0
  LUTAPPLY=2 LUTKEEP=1`；`NOVAUI.LUT` = `LUTSTR=3`（75%）+ `LUTSEL=5`（LUT03 / Polaroid 600）。
  回滚：本机 `_backups/_card_pre_cold2_20261213/`（`1c3d2bc6…` + 4 个 S5L + 旧 `NOVAUI.LUT`）。
  **真机：Fn2 退出 ✅、S5L 切换 ✅、LUT 选择持久化 ✅；首次插卡冷启动 ❌（热启动后才行，O16）。**
  稳定基线对照：`out/card-n12-lut-cjk-2026-12-11/`（`88bac8f7…` + w300 中文，兄弟 `@2a6a941`）；
  旧基线备份：`out/card-root-backup-2026-12-10/n12-pre/`（`1cda2a30…`）。
- 源码基线：兄弟工作树 `<兄弟工作树>` 分支 `f2b-lut-apply-hook` @ **`26ae31f`**（navv10）
  **+ 工作树未提交的 `0026`–`0028` 改动**（12 个修改文件 + `nav_lut_s5l.c/.h`、`test_nav_lut_s5l.c` 新增；
  61 个本地提交尚未 push——该仓 `angelevil-code/gx9-nova-menu` 本线无写权限，
  交付走 `patches/gx9-nova-menu/0001..0028`）。
  上游 `origin/main` 已到 **`d7ad69a`（navv51 / stage 2：boot guard + RAM fuse、864 三栏 + Fn2、
  OSD 平面整场关闭；据其报告，未在本机复验）**。
  自 fork 点 `18e93af` 起 **本线 61 / 上游 68，零共享**；`navv4/` 只在本分支演进，
  与上游 `navv2x/` 只能特性级互移（见 `docs/PROJECT-MAP.md` §3）。
- 实验卡（AWAY 呼出、多表等）在 `out/card-*`，不要日常使用；AWAY 卡会清相机 OSD 信息。

---

## 7. 关键地址速查

| 项 | 地址 |
|---|---|
| `program` 加载 | `0x83E80000`（9,895,936 B） |
| `postboot1` 加载 | `0x847F0000`（4,456,448 B） |
| 交换漏斗 `SWAP_SITE` | `0x8480A442`（调用者 `0x847F420A`） |
| 卡加载回调点 | `0x8407D030`（原指令 `bl 0x8407C8EE`） |
| blob 落点 | `0x84758000`（608 KiB） |
| 按键掩码字 | `0x062191A8`（`+0x00` 合并键掩码） |
| 按键扫描调用点 | `0x041B5C12`（`bl 0x041B58A6`）；N12 常驻键 relay `0x04758030` |
| `fs_open/read/write/close` | `0x84209A2C` / `0x84209BEA` / `0x84209C28` / `0x84209BC0` |
| 缓存原语 | clean+inv `0x84326778`；clean `0x8432688C` |

> 每条地址的原始字节与判据见 [`GX9-地址表-v0.md`](docs/analysis/GX9-地址表-v0.md)。

---

## 8. 仓库结构

```
README.md / PROGRESS.md              入口与事实进度
docs/                                分类文档
  README.md                          文档分类导航
  INDEX.md                           全仓库 Markdown 地图与维护规则
  rescue/                            救砖 / 救回
  flash/                             刷机
  analysis/                          总纲 / 地址表 / 方案
  status/                            交接 / 当前状态
out/                                 分析、日志、卡包（大部分本地；README 是索引）
tools/                               造包 / 验签 / 审计 / 反汇编
port/                                自制载荷源码
usb/                                 service mode 工具（慎用）
archive/                             历史归档
.nova-src/                           上游 NOVA（本地，不入库）
```

---

## 9. 文档索引

**核心**

- [GX9-总纲.md](docs/analysis/GX9-总纲.md) · [GX9-地址表-v0.md](docs/analysis/GX9-地址表-v0.md) ·
  [GX9-刷机路径与更正.md](docs/flash/GX9-刷机路径与更正.md) ·
  [GX9-变砖诊断与挽回评估.md](archive/v6-black-screen-2026-12-06/GX9-变砖诊断与挽回评估.md) ·
  [GX9-交接文档-当前状态.md](docs/status/GX9-交接文档-当前状态.md)
- [PROGRESS.md](PROGRESS.md) · [docs/README.md](docs/README.md) · [docs/INDEX.md](docs/INDEX.md) · [out/README.md](out/README.md)

**最近分析与证据**

- [Luminol 风 UI 切换（0019–0022）](docs/analysis/Luminol-UI-2026-12-13.md)
- [S5L 17³ → GX9 9³：LUT 切换卡顿修复（0027）](docs/analysis/S5L-17x17x17-2026-12-13.md)
- [LUT 静态加固（0018）](docs/analysis/LUT-静态加固-2026-12-13.md)
- [菜单内重启白屏：OSD 钩子残留 + 新开机守卫](out/analysis-white-screen-osd-leftover-2026-12-13.md)
- [项目状态汇总（2026-12-10）](archive/analysis/analysis-project-status-2026-12-10.md)
- [菜单恢复 + LUT 页闭环](out/analysis-menu-lut-success-2026-12-09.md)
- [LUT 变蓝根因（Cb/Cr 轴）](out/analysis-lut-cbcr-swap-2026-12-09.md)
- [SMP 跨核 I-cache 修复](out/analysis-smp-fix-2026-12-09.md)
- [主动呼出调研与 AWAY 复盘](archive/analysis/analysis-away-summon-2026-12-09.md)
- [navv10 三卡 / 合并 / navv11 移植](out/analysis-navv10-integration-2026-12-09.md)
- [LUT 路线复查](out/analysis-route-review-2026-12-09.md)
- 菜单补丁集：[patches/gx9-nova-menu/README.md](patches/gx9-nova-menu/README.md)

**外部**

**角色口径见 [`docs/PROJECT-MAP.md`](docs/PROJECT-MAP.md)**：

- **上游父项目** [frxncyyy/nova](https://github.com/frxncyyy/nova)（GX80 NOVA：UI 层 + 3D LUT，MIT + Commons Clause）
- **兄弟项目** [angelevil-code/gx9-nova-menu](https://github.com/angelevil-code/gx9-nova-menu)（GX9 载荷源码/构建/装机报告；我们无写权限，以 `patches/` 交付）
- **同类型项目** [hoangphi01/novax9](https://github.com/hoangphi01/novax9)（GX9 独立预发布：EEPROM policy + 固件 + 326 表 LUT 包；[只读调研](out/analysis-novax9-2026-12-10.md)，**未安装，仅参考**）
- 旁证 [Muyky/gx9-film-test](https://github.com/Muyky/gx9-film-test)（GX9 纯 RAM 实现对照）
- [iampaulc/open-camera-firmware](https://github.com/iampaulc/open-camera-firmware)（多品牌固件工具 + `keys.json`；
  姊妹机型对比的器材与密钥来源，见 [姊妹机型横向对比](out/analysis-sibling-models-2026-12-12.md)）
- `iampaulc/lumix-{g80,gx80,gx8,gx9}-firmware-tools`（各机型官方固件夹具 + 分区表；`flg=3` 项需自行用
  `py tools/lumix_unpack.py` 解密并验 SHA-256）
- [williamwu1234/S5-reverse-engineering-core](https://github.com/williamwu1234/S5-reverse-engineering-core)
  （DC-S5 研究：`videoformat` 容器门、`allmenu` 不可写、持久化判据；结论与本项目高度同构）

---

## 10. 上游与许可证

- **NOVA**：<https://github.com/frxncyyy/nova>
  许可证：**MIT + Commons Clause License Condition v1.0**（禁止销售）。
  `.nova-src/` 是本地上游克隆，**不纳入本仓库**。
- 本仓库原创代码与文档：**MIT**（见 [LICENSE](LICENSE)）。
- 派生自 NOVA 的文件（如 `port/gx9_lut.h`）保留上游许可与出处（见 [NOTICE](NOTICE)）。
- 本仓库**不包含**官方固件、厂商密钥、签名包、EEPROM 数据。

---

## 11. 免责声明

本项目仅用于**固件研究、互操作性与个人备份**。刷机可能损坏设备、失去保修，甚至导致相机
无法恢复。作者不对任何直接或间接损失负责。

在动手之前，请确认你能接受最坏结果，并准备好回滚路径。如果你只是想给 GX9 增加功能，
请优先使用官方固件与官方更新流程。
