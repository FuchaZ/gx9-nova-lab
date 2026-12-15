# 当前状态

> 状态：**现行**（2026-12-16 更新：水印中文回退 + NOVAUI_M 601 汉字/自动补字工具，均已真机验证通过）。本文是“现在是什么状态”的唯一事实源。
> 未解问题见 [`open-issues.md`](open-issues.md)，下一步见 [`roadmap.md`](roadmap.md)，
> 变更经过见 [`../CHANGELOG.md`](../CHANGELOG.md)。

## 0. 当前路线（2026-12-15 深夜）

- **现行基座 = `xwx-maker/nova` 的 `nova-gx9` 分支 v12.0**（NOVA GX9 v12.0）：真机菜单出现，
  功能测试无 bug（`out/hwlogs/20261215-nova-gx9-migration/`）。
- **后续路线**：不再走自研 navv 载荷（旧线已归档）；**在 nova-gx9 基座上结合 luminol**
  （先做我们的 LUT 浮窗）。代码工作区：worktree `../gx9-nova-gx9`（现行分支 `feat/custom-lut-only`，
  基于 `feat/lut-float` @ `3365315`；`feat/lut-float` 基于 `nova/nova-gx9` @ `f99a3c0`）。
- **LUT 浮窗 v2 真机验证通过（2026-12-15，用户：完全符合预期）**：v1（`10230b64…`）首测发现 Fn2 退出无效；
  v2 加 `DELETE/Q_MENU/PLAY`（`btn_del`）与命令键 group D（`evt+0x44`）退出并吞键到松开，`SET` 应用后
  自动收起 → `GX9LDR.BIN` `8448c9ae…`（112,176 B，`__bss_end=0x047ded68`，距 `0x047df000` 余 664 B）
  真机复核**完全符合预期**。代码 `a01ebb8` + `5570fce`；详见
  [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) §7.6。
- **LUT 上限 64 + 统一 SD 卡 S5L 文件（2026-12-15 真机复测通过）**：`feat/lut-float` 提交 `3365315` 改为
  所有 LUT（含自带 56 条）统一为 SD 卡 `A:\LUTS\1..64.S5L`（总数上限 **64**）；自带 56 条由
  `tools/nova_builtin_to_s5l.py` 从 `NOVALUTS.BIN` 的 9³ 表无损导出为 `1.S5L..56.S5L`（22,660 B/张，
  title=精选名）；`NOVALUTS.BIN`/`.cube` 仅作无 S5L 文件时的兼容回退；UI 统一归入“我的 LUT / SD LUT”
  （类别改为 ★收藏 + 我的 LUT 两个虚拟标签）。S5L 读取（`gx9_s5l.c/.h`，729 点子集 + CRC）替代每次全量
  解析 `.cube`（33³ 文本 ~970 KB；host CPU 6.4 ms vs 0.28 ms，maxdiff=1）。构建 PASS：`GX9LDR.BIN`
  **113,404 B / `1c1fb91e…`**；`__bss_end=0x047de3a8`（距 `0x047df000` 余 **3,160 B**）；
  host 测试 PASS、56 个 S5L 经 C 读取器逐条校验 `ok=56 fail=0`。首测（`0989925c…`）发现浮窗切表后自隐藏，
  已改 S5L 17³ 大块读取并重写卡（`1c1fb91e…`，备份 `_card_pre_s5l_fastread_20261215/`）；
  **真机复测通过（2026-12-15 用户：本轮完全正常）**。
  详见 [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) §7.7。
- **纯自定义 LUT 构建（2026-12-15，`feat/custom-lut-only` 分支，未上机）**：在 `feat/lut-float`（`3365315`）之上
  移除内置 56 款/7 分类与 `NOVALUTS.BIN`/`GX9LUTS.BIN` 回退（删 `g_curated_films[]`、`gx9_load_nlut_pack()`、
  `g_pack_lut_count`）；LUT 全部来自 `A:\LUTS\1..64.S5L/.CUB` 与卡根 `CUSTOM1..8.S5L/.CUB`，上限 64；CFG 升为
  `CFG_VER 11`（旧 v9/v10 只保留 prefs/wm，清空旧槽位 favs/recipes 并写回）。UI（`gx9_ui.c`）改为纯自定义 LUT：
  HOME 卡片 / LUT 列表（`我的 LUT` + `★ 收藏`）用代码绘制的 3×3 网格+S 曲线 LUT 图标替代 `NOVAUI.BIN` 的 13 个胶卷罐
  精灵（无需重打包 `NOVAUI.BIN`）；文案避开旧字库缺字（列/表/总 等）。浮窗行标签 `S5L`/`CUB`，水印/HUD 文案改为 LUT。
  构建 PASS：`GX9LDR.BIN` **105,108 B / `b8af53c4…`**，`__bss_end=0x047dc134`（距 `0x047df000` 余 **16,076 B**，
  0 FPU）；`test_host` / `test_float` / `sim_ui` PASS（UI 预览已核对）。（后已写卡测试；其浮窗/HUD 2-bit+UTF-8 缺陷由 2026-12-16 `985690ae…` 修复版取代，见下。）
  详见 [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) §7.7 及后续记录（待补）。
- **NOVAUI.BIN 精简 A/B/C（2026-12-15）**：新工具 `tools/repack_novaui.py`（Windows 纯 Python，无 macOS 依赖）
  从原版 `209808f1…`（321,924 B）重打包：A 去 12 个胶卷罐保留 1 个 → **268,448 B / `a99444c8…`**；B + 字体
  f0/f1/f2 4→2-bit AA → **162,125 B / `c510ca44…`**；C + 按 `src/*.c`+`*.h`（24 文件，字符串字面量 296 个非 ASCII
  字符）裁未用字形 → **137,190 B / `6b6ae414…`**（较原版 −184,734 B，−57%）。`sim_ui` 验证：原版/A/B/C 均 exit 0
  且各生成 14 个 PPM；A 与原版逐文件 md5 一致（逐像素相同）；B 与 C 渲染逐文件一致（相对原版仅 5 个 UI/HUD 页面
  有 2-bit 灰阶差异）。C 覆盖 `build.sh` 实际编译源 + 头文件的 288 个非 ASCII 字符串字符（f0/f1 直含全部 288；
  f2 直含 201/288，其余 87 走既有 fallback）；全 `src/` 口径下 296 个字符中 6 个（`之双奥心约轴`，仅见未编译的
  `gx9_ovl.c`）原版即无字形。快照 `out/card-custom-lut-only-20261215/NOVAUI.BIN` 已换 C（`out/novaui-opt/` 保留
  A/B/C 变体与 `MANIFEST.txt`）；`gx9-tool` UI 锚点表新增 C 版（保留原版）。C 版已上机测试（用户：未发现问题）。
- **NOVAUI.BIN 精简版 M（MiSans 中文字库扩充，2026-12-15 深夜）**：新工具 `tools/rebuild_novaui_misans.py`
  （Pillow + fontTools）以 C 版为底重建：f0/f1/f2 全部汉字改为 MiSans-Medium（本机 `MiSans-Medium.ttf`，字号 =
  原 CJK 步进 17/21/25，baseline 20/25/32），ASCII Barlow 与 13 个符号保留（MiSans 缺 ▶◀）；新增 320 个汉字
  （`out/novaui-opt/misans_extra_chars.txt`：本地 LUT 名/标题用字 25 + 原版缺的源码字 6 + 文档/源码高频常用字 289），
  三字体各 597 个 CJK。**NOVAUI_M.BIN = 252,979 B / `c0cd1728…`**（较 C +115,789 B；`NOVAUI_MAX_SZ` 323,584
  余 **70,605 B**）。`sim_ui` 验证：M exit 0 / 14 PPM，相对 C 仅 5 个 UI/HUD 页面字形不同（水印/HUD 英文页一致）；
  字形预览确认 理光负片/理光正片 三套字体均可完整显示。卡上 `NOVAUI.BIN` 已换 M；卡包快照
  `out/card-custom-lut-only-20261215/` 同步（`LUTS` 含 `16.S5L` 理光负片、`17.S5L` 理光正片，共 17 个 LUT）；
  `gx9-tool` UI 锚点表新增 M 版（保留 C 与原版）。LUT 上限 64（`MAX_LUTS`/`MAX_SD_CUBES`）与 NOVAUI 大小上限
  （`NOVAUI_MAX_SZ`）互相独立，扩字不影响 LUT 槽位。**M 版真机验证通过（2026-12-16 用户：浮窗与菜单都能显示）**。
- **浮窗/HUD 字体渲染修复（2026-12-16）**：用户实测 2-bit 字库（C/M）下 LUT 浮窗看似只有 15 个 LUT——实为
  `gx9_float.c` 文本渲染只按 4-bit 读字形且逐字节 ASCII：浮窗所有 f0/f1 文本碎裂、`理光负片/理光正片` 两行空白
  （`sim_ui` 不含 `gx9_float.c` 故此前未暴露；宿主调用 `gx9_s5l_title` 已确认 15/16/17 均可读）。修 `gx9_float.c`
  （`flt_gl_t.flags`、`flt_gl_a` 4/2-bit 分支 `{0,96,188,255}`、`flt_utf8_next` UTF-8 解码）与 `gx9_hud.c`
  （同 2-bit/UTF-8；HUD 片名含非 ASCII 时改用 `f0` 按行高换算缩放）。`feat/custom-lut-only` 重建
  **GX9LDR.BIN = 106,256 B / `985690ae…`**（`__bss_end=0x047dc5b0`，距 `0x047df000` 余 10,832 B；`verify_gxld`
  PASS / 0 FPU）。宿主验证：`test_host` ALL PASS、`test_float` ALL PASS；浮窗宿主渲染 `NOVAUI_M.BIN` 确认
  理光负片/理光正片、英文行名、`1/17`、`S5L` 标签与强度值均正常；`sim_ui` 14 PPM 与修复前逐文件一致（ASCII 路径
  无回归）。卡上 `GX9LDR.BIN` 已换 `985690ae…`（`LUTS` 17 个、`NOVAUI.BIN`=M 不变）；`gx9-tool` 新增 GX9LDR 锚点
  （保留 `b8af53c4…` 等旧锚点）；卡包快照同步。**真机验证通过（2026-12-16 用户：浮窗与菜单都能显示）**。
- **中文 LUT 名全链路补齐：水印中文回退 + NOVAUI_M 601 汉字 + 自动补字（2026-12-16）**：
  - **水印中文回退**：在 `985690ae…` 之上给 `gx9_post.c` 的 `wm_measure_aa_tracked` / `wm_draw_aa_tracked`
    加 `wm_utf8_next`（按码点解码 UTF-8）与 `gx9_post_set_cjk_fonts(f0, f1)` 回退——Futura `wm` 优先
    （纯 ASCII/符号路径不变），缺字时依次查 NOVAUI `f1`(20pt) / `f0`(16pt) 并按其 `line_h` 换算缩放、
    2-bit 字形 `lut2={0,96,188,255}`；`gx9_ldr.c` 加载 NOVAUI 时绑定，`sim_ui.c` 同步。重建
    **GX9LDR.BIN = 106,592 B / `c55b8ddd…`**（`__bss_end=0x047dc708`，距 `0x047df000` 余 10,488 B；
    `verify_gxld` PASS / 0 FPU / 10 trampolines）。验证：`test_host` 新增中文水印断言（`理光负片` 宽度
    169 vs 无回退 109，839 暗像素）ALL PASS；`test_float` ALL PASS；`sim_ui` 原版与旧 M 的 14 个 PPM md5
    改动前后逐文件一致；宿主渲染 HASSY/FUJI/DARK/CORNER 四种样式确认 `理光负片` 与 ASCII 混排正常。
  - **自动补字工具**：`tools/rebuild_novaui_misans.py` 新增 `--lut-dir <PATH>`（递归扫描 `.S5L/.cube/.CUB`
    标题 CJK 字）与 `--update-extra-file`（重建成功后把新增字自动追加 `misans_extra_chars.txt`），`--font`
    缺省探测 `%APPDATA%` / `%LOCALAPPDATA%`；新增 `tools/test_rebuild_novaui_misans.py`（4 项 OK，含端到端
    自动补字重建）。`gx9-tool` 新增 `lut.ui_font_chars` / `lut.missing_title_chars` 与写卡计划缺字警告
    （`build_upgrade_plan` / `build_lut_plan`），新增 `tests/test_lut_glyphs.py`（4 项），全套 110 项 OK（1 跳过）。
  - **NOVAUI_M 重建**：用新工具扫描卡包 + 本地 `D:/LUMIXs5/已转换lut` 共 337 个 LUT 文件，补出缺字
    `丽塔宝炮`（extra 320→324）→ **NOVAUI_M.BIN = 254,326 B / `fbc83da5…`**（三套字体各 601 CJK，较 C
    +117,136 B，`NOVAUI_MAX_SZ` 323,584 余 **69,258 B**；self-check PASS；`sim_ui` exit 0，14 个 PPM md5
    与旧 M 逐文件一致）。
  - 卡包快照 `out/card-custom-lut-only-20261215/` 已同步 `GX9LDR.BIN c55b8ddd…` + `NOVAUI.BIN fbc83da5…`
    （`SHA256SUMS.txt` 重算）；`gx9-tool` 锚点表新增 `c55b8ddd…`（保留 `985690ae…`）与 `fbc83da5…`（保留旧 M
    `c0cd1728…` / C / 原版）。**F: 卡已写入（2026-12-16 用户确认）**：先备份
    `../_backups/_card_pre_watermark_cjk_20261216/`（21 文件哈希校验），再经 `gx9-tool` 写卡事务
    （tx `20261215T173425Z_…`，备份 `D:\1Agents\LUMIX\_backups\`）只替换 `GX9LDR.BIN` 与 `NOVAUI.BIN`；
    写后读回 `c55b8ddd…`（106,592 B）/ `fbc83da5…`（254,326 B）一致，`GX9CFG.BIN` `eb3dbb12…` 与 `LUTS/`
    19 文件未变、无事务残留。**真机验证通过（2026-12-16 用户：测试通过）。**
- 旧 navv 路线（navv29 可用版 / navv32–35 / O18 / O19）保留在本文 §2 以下及
  `out/hwlogs/20261215-*`，为历史记录。

## 1. 固件与加载

| 项 | 值 |
|---|---|
| 相机 | Panasonic Lumix DC-GX9（国行，单台） |
| 官方固件 | 1.5（`firmware/GX9__V15.bin`；SHA-256 `c08354c9…`） |
| 现行 flash | **nova-gx9 持久化引导固件**（`GX9__V15.bin`，包头 `0x0160`/Ver 1.6，sha256 `e74d9bc9…`；与 `hoangphi01/novax9` v0.1.0 release 同名资产**逐字节同 hash**；`hoangphi01/novax9` loader @ `0x047e0000`）——2026-12-15 深夜迁移完成 |
| 现行 EEPROM | policy `0x0001`（`ROM BACKUP → SD→DSC` 写回 1 字节；其余与 12-06 母版一致） |
| 运行载荷 | `a:\GX9LDR.BIN` → `0x04758000`（12 B GXLD 头，入口 `+0x0C|1`；无自搬运） |
| 现行卡运行时文件（2026-12-16 写卡，真机验证通过） | `GX9LDR.BIN` `c55b8ddd…`（106,592 B，水印中文回退 + 浮窗/HUD 2-bit UTF-8）/ `NOVAUI.BIN` `fbc83da5…`（254,326 B，MiSans 601 汉字）/ `LUTS\1..17.S5L`（17 个自定义 LUT）+ `S5L.TXT` / `GX9CFG.BIN` `eb3dbb12…`（保留）；**不需要** `NOVALUTS.BIN` |
| 上一版卡运行时文件（2026-12-15 修复版写卡，真机复测通过） | `GX9LDR.BIN` `1c1fb91e…`（113,404 B，统一 S5L LUT + 17³ 大块读取修复）/ `NOVAUI.BIN` `209808f1…` / `LUTS\1..56.S5L`（56 个自带，22,660 B/个）+ `S5L.TXT` / `GX9CFG.BIN` `28fa6607…`（保留兼容）；`NOVALUTS.BIN`、`GX9BOOT.RUN` 已移入备份 |
| 上一版（真机验证 v2，已备份） | `GX9LDR.BIN` `8448c9ae…`（112,176 B，LUT 浮窗 v2 真机通过，2026-12-15） |
| 旧路线（已下线） | 项目固件 `GX9_minimal_v154_signed`（`0x0154`）、卡钩子 `0x8407D030`、stub `0x03E9F000`、载荷 `0x00A13000` —— 已回滚 / 被覆盖 |

## 2. 卡上状态（2026-12-15 深夜 nova-gx9；下方为迁移前 navv 记录）

> **2026-12-16 01:34 写卡（水印中文回退 + NOVAUI_M 601 汉字）**：备份
> `../_backups/_card_pre_watermark_cjk_20261216/`（GX9LDR/NOVAUI/GX9CFG/LUTS/S5L.TXT + 17 个 S5L，共 21 文件，
> 哈希逐一核对）→ `gx9-tool` 事务（tx `20261215T173425Z_…`，backup `_backups/20261215T173425Z_…`）
> 只替换 `F:\GX9LDR.BIN`（`c55b8ddd…`，106,592 B）与 `F:\NOVAUI.BIN`（`fbc83da5…`，254,326 B）；
> 读回一致，`F:\GX9CFG.BIN` `eb3dbb12…`、`F:\LUTS\S5L.TXT` `e325cc0d…` 与 `1..17.S5L` 未变，
> 卡根无事务标记残留。**真机验证通过（2026-12-16 用户：测试通过）。**
>
> **2026-12-15 20:04 写卡（统一 S5L 模型）**：备份 `../_backups/_card_pre_s5l_unified_20261215/`
> （旧 `GX9LDR.BIN` `8448c9ae…`、`NOVALUTS.BIN`、`NOVAUI.BIN`、`GX9CFG.BIN`、`GX9BOOT.RUN` 等）；
> 写入首版 `F:\GX9LDR.BIN`（`0989925c…`，113,372 B）+ `F:\LUTS\1..56.S5L` + `S5L.TXT`；`NOVALUTS.BIN`
> 与 `GX9BOOT.RUN` 移出卡根（在备份目录内）；读回逐字节一致。卡包快照 `out/card-s5l-unified-20261215/`。
> **上机首测（用户）**：浮窗切一个 LUT 后自隐藏 → 改 S5L 17³ 大块读取（`gx9_s5l.c`）并重写卡：
> 备份 `../_backups/_card_pre_s5l_fastread_20261215/`（首测 `GX9LDR.BIN 0989925c…`）→ 写
> `F:\GX9LDR.BIN`（`1c1fb91e…`，113,404 B），`LUTS/` 未动；读回一致。**复测通过（2026-12-15 用户：本轮完全正常）**。

> **2026-12-15 深夜更新**：nova-gx9 迁移完成 —— 回滚官方 1.5 → policy 解锁（SD→DSC 写回）→ 刷
> `GX9__V15.bin`（Ver 1.6）→ SD 三件套 → **NOVA GX9 v12.0 菜单出现、功能测试无 bug**。现卡文件：
> `GX9LDR.BIN` / `NOVAUI.BIN` / `NOVALUTS.BIN` + `LUTS/`。以下为回滚前记录。

> **2026-12-15 写卡（LUT 浮窗）**：v1 `10230b64…`（112,064 B）真机首测功能符合预期但 Fn2 退出无效；
> v2 `8448c9ae…`（112,176 B）已写卡根 `GX9LDR.BIN`（`cmp` 一致）——修 `Fn2/DEL/Q.MENU` 退出（含 group D）+
> `SET` 确认后自动收起。写前备份 v12 原版 `../_backups/_card_pre_lut-float_20261215/` 与 v1 测试后状态
> `../_backups/_card_pre_lut-float-fix1_20261215/`；`GX9BOOT.RUN` 已清；`NOVAUI.BIN`/`NOVALUTS.BIN`/`GX9CFG.BIN`
> 未动（v1 测试后 CFG `da8f8495…`；v2 测试后为 `28fa6607…`）；卡包快照 `out/card-lut-float-20261215/`。
> 首测/修复/复核记录见 [`../out/hwlogs/20261215-lut-float-test1/README.md`](../out/hwlogs/20261215-lut-float-test1/README.md)。
> **v2 真机复核通过（2026-12-15 用户：完全符合预期）**。

卡已由相机格式化并重写（`out/card-reloc-lut-20261215/`）：

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | **navv35 VMA 实验镜像 `8b251539…`，261,468 B**（= navv34c + body VMA `0x04759000`；`0x04758000..0x04759000` 留给 DIAG）；body VMA **`0x04759000`** |
| `NOVAHOLD.CFG` | 189 B（navv29 正常卡配置：`QUIET=1 … LUTAPPLY=2 LUTKEEP=1` + **`FLOAT=1`**） |
| `NOVALANG.BIN` | 67,536 B / `d9b59638…` |
| `NOVALUTS.BIN` / `LUT00..03.S5L` / `NOVAUI.LUT` / `NOVAUI.CFG` | LUT 全套（`LUTSEL=5` = Kodak 5207） |

**当前状态**：navv32/33 自搬运在**无 LUT 文件**时真机通过（`out/hwlogs/20261215-navv32-flight/`）；
一旦卡上有 LUT 文件，**开机未按键即重启**（未解，见 `docs/analysis/lut-boot-reboot-2026-12-15.md`，
证据 `out/hwlogs/20261215-lut-reboot/`）。**navv29 `9bac30be…` + 同一套卡文件正常**（LUT 生效）。
**navv34 DIAG**（`out/hwlogs/20261215-navv34-diag/`）：日志表明 `entry` 已完整执行到 quiet 分支末尾
（`when=install verdict=QUIET-READY`），重启点在 `return V_QUIET` 之后；旧序构建 `cnryc=1` 是
自污染假值。**navv34b 已写卡并飞了一趟**（`out/hwlogs/20261215-navv34b-flight/`）：仍重启（entry 再次到 quiet
分支 log_entry 后 `return V_QUIET`）；`cnry*` 全零 = dead record（上轮流程拔电池 ≥ 10 s → RAM 记录
被清；`canary_prev()` magic 不符即全零）。
**第二趟（不拔电池/软关机）**（`out/hwlogs/20261215-navv34b-soft/`）：仍重启（`apcalls=4 apbl=4`），
`cnry*` **仍全零** → 尾部 RAM 记录不跨这次重启/软关机循环保留（RAM 记录方案作废）。
**FLOAT=0 趟**（`out/hwlogs/20261215-float0-flight/`）：仍重启；**`NOVAHOLD.LOG` = 0 字节**（被
`p_file_write(LOG_PATH,…)` 截断打开后没写完；此前 `FLOAT=1` 每次都写完 4871 B）→ `FLOAT` 改变了
死点时序（去掉 8 次预读不修好，反而挂在写日志中途）。
**navv34c 趟**（`out/hwlogs/20261215-navv34c-flight/`）：`NOVADBG.TXT = '6'` → entry 走完 stage 1→6
后重启；同一 `FLOAT=0` 上趟 0 字节日志、这趟 4871 B → 重启是**时序竞态**（异步触发）。已排除
浮窗预读。**navv35 趟**（`out/hwlogs/20261215-navv35-flight/`）：仍重启；`NOVADBG.TXT='4'`
（过 stage4 后、stage5 前）、`NOVAHOLD.LOG` 0 字节 → **VMA 移到 `0x04759000` 不修好**（地址段假说
削弱）；死点仍在 entry 中段且随趟变化（时序竞态）。下一步待定（回 navv29 基线 / 最短 entry CFG /
还原压缩项 / 转 luminol 其它部分）。

格式化前整卡备份：`../_backups/_card_pre_format_20261215/`；前一版（无 LUT 文件）成功趟的卡包是
`out/card-reloc-20261215/`（navv32 镜像 `3f31938d…`）。

> 2026-12-15 深夜：**navv33 自搬运镜像 `cda844d5…`（261,372 B）离线构建**（完整 EXIT=0，
> 静态 570/0、pages 198/0、navv5 114/0）；相对 navv32 仅把 `entry` 的 canary 栈局部变量
> （5×u32）改为 `init_mem()` 后直接写 `st.cn_*`（entry 栈帧 176→160 B）。
> navv31 canary 镜像 `4280ed97…`（260,940 B，`CANARY` 默认 0）；navv30 LDRONCE 已并入。

## 3. 构建与测试基线（历史：旧 navv 路线；现行 nova-gx9 见 worktree）

- **现行（nova-gx9）**：源码在 worktree `../gx9-nova-gx9/gx9-studio/`；`build.sh`
  （arm-none-eabi-gcc）→ `GX9LDR.BIN`（image ≤ 224 KiB、`__bss_end ≤ 0x047df000`）。
  2026-12-16 最新构建（纯自定义 LUT + 浮窗/HUD 2-bit+UTF-8 + 水印中文回退，真机验证通过）：`GX9LDR.BIN` **106,592 B** /
  `c55b8ddddd818b2f3c76a21e5336bb358c28ebf5f9655ee42515703ad2f6cbcd`；
  `__image=0x04758000..0x04772060`，`__bss=0x04772060..0x047dc708`（距 `0x047df000` 余 **10,488 B**，
  距 `0x047e0000` 余 14,584 B）；`verify_gxld.py` PASS（0 FPU / 10 trampolines）；`test_host` / `test_float` /
  `sim_ui` PASS（配合 `NOVAUI_M fbc83da5…` 601 汉字）。
  2026-12-15 构建（统一 S5L LUT 模型 + 17³ 大块读取修复，真机复测通过）：`GX9LDR.BIN` **113,404 B** /
  `1c1fb91e96f6589a3238755a425dfd054aa41f35eb98621ba63625ce8b048d5b`；
  `__image=0x04758000..0x04773afc`，`__bss=0x04773afc..0x047de3a8`（距 `0x047df000` 余 **3,160 B**，
  距 `0x047e0000` 余 7,256 B）；`verify_gxld.py` PASS；host `test_host.c`（含 S5L 用例）与
  `test_float.c` PASS；`tools/nova_builtin_to_s5l.py` 生成 56 个 S5L 经 C 读取器逐条校验 `ok=56 fail=0`。
  上一版 v2（真机通过）：112,176 B / `8448c9ae…`，`__bss_end=0x047ded68`（余 664 B）。
- 以下为旧 navv 路线（历史）：

- 完整构建 **EXIT=0**（navv33）：静态 **570/0**、pages 198/0、navv5 114/0、edit 19/0、
  gate 37/0、order 28/0、quiet 19/0、store 37/0、FHOOK 20/0、novahold 非像素 2/2。
- OSDOFF 套件缺 `out/ramdump/A1-liveview.BIN` 与 `out/loader_gx9.bin` 时明确 SKIP。
- 仓库发布镜像：**navv29 `9bac30be…`**（发布基线，当前唯一真机可用版本）；
  **navv34c DIAG 镜像 `a62f35e9…`，261,468 B**（卡上现行；= navv34b + 卡上 breadcrumb `NOVADBG.TXT`）；
  navv34b DIAG 镜像 `1d7b2e50…`，261,420 B（`stage`/心跳记录修序 + quiet `stage=6`）；
  navv34 DIAG 旧序 `c582e594…`（261,420 B；`cnryc=1` 自污染假值）；
  navv33 自搬运镜像 `cda844d5…`，261,372 B（VMA `0x04770000`，`_end=0x047E10C8`，余 61,240 B）；
  navv32 镜像 `3f31938d…`；navv31 canary 镜像 `4280ed97…`（260,940 B，`CANARY` 默认 0）。

## 4. 已验证能力（本机真机；历史：旧 navv 路线）

| 能力 | 证据 |
|---|---|
| **nova-gx9 v12.0（现行基座）** | 2026-12-15 真机：菜单出现；用户测试多款功能无 bug |
| **浮窗/HUD 2-bit + UTF-8 修复（`985690ae…` + `NOVAUI_M c0cd1728…`）** | 真机验证通过 2026-12-16（用户：浮窗与菜单都能显示中文 LUT 名） |
| **水印中文回退 + NOVAUI_M 601 汉字（`c55b8ddd…` + `NOVAUI_M fbc83da5…`）** | 真机验证通过 2026-12-16（用户：测试通过）；水印/浮窗/菜单中文 LUT 名正常，ASCII/符号不变 |
| **LUT 浮窗（nova-gx9 v2）** | 真机 2026-12-15：长按 AF/AE 唤起、8 行×34 px 玻璃卡片、选择即生效、强度 ±10%、Fn2/DEL/Q.MENU 退出、SET 应用并收起、持久化；用户“完全符合预期” |
| **统一 SD 卡 S5L LUT（上限 64）** | 真机 2026-12-15 复测：自带 56 个 S5L、浮窗上下/拨盘切表、强度/开关正常；用户“本轮完全正常”（首测自隐藏经 17³ 大块读取修复后通过） |
| 卡载荷从 SD 卡启动 | 多趟真机；`entry` 日志 |
| 7 个 L1 项 / 48 行 / 409 值；中文界面 | 真机菜单 |
| 三级焦点（L2 分组 / L3 行）；SET=+1、AF/AE=-1 | 真机 |
| LUT 冷启动生效；apply 钩子 + `LUTKEEP` | 真机 + `LUTAPPLY=2` |
| LUT 强度 0–100%（10% 一档）实时落盘 | 真机；`LUTPCT=` |
| S5L 17³ 四槽切换（A→B→A 无读卡） | 真机；`lutsel` |
| A 路线 LUT 浮窗：8 行 × 34 px、玻璃 alpha、长按连续、`Fn2` 退出 | 真机 2026-12-14 |
| Fn2 退出不再弹相机 Q.MENU | 真机；`kfg=` |
| 菜单内重启白屏已修复 | 八趟不白屏；`stale=1 prevopen=1 left=0` |
| FUSE / SAFE / IDGATE 安全闸门 | 真机 + host |
| 冷启动长按唤起（O16） | navv29 真机：`when=install verdict=QUIET-READY` |
| OpenVG 可调、像素上屏（B 路线） | `F0AD14FF` 逐字节吻合；`VGMIX` 可见 |

## 5. 已知限制

> **旧 navv 路线的限制（下表）已随迁移归档**；现行基座 nova-gx9 上暂未观察到问题。

| 限制 | 说明 | 跟踪 |
|---|---|---|
| **统一 SD 卡 S5L LUT 单槽缓存（nova-gx9）** | `LUTS\1..64.S5L`（含自带 56 条）读 22,660 B（含 CRC）+ 729 点子集；`g_loaded_slot` 只缓存最后槽，A→B→A 仍重读。旧 navv 的 4 槽缓存需再腾约 8.7 KiB BSS，当前余量 3,160 B，暂缓。 | N7（✅ 已闭环） |
| Wi-Fi 连接卡死/自动重启 | **根因已定位（2026-12-15）：payload 运行区 `0x00A13000` 在 Wi-Fi 启动后不可安全执行；尾区同代码正常。** **搬迁窗口已修正**：`0x04758000..0x04770000` 只有 96 KiB；`0x04770000..0x047F0000` 是 512 KiB FF 尾区（“会被 GX9.PLG 覆盖”不是官方行为，C 级）。**navv32/33 自搬运（VMA `0x04770000`）在无 LUT 文件时真机通过**；但**加 LUT 文件后开机未按键即重启（O19，未解）**。设计见 [`analysis/self-relocation.md`](analysis/self-relocation.md)；重启分析见 [`analysis/lut-boot-reboot-2026-12-15.md`](analysis/lut-boot-reboot-2026-12-15.md)。 | **O18 / O19** |
| `NOVAUI.CFG` store 读写失败 | 界面四个设置暂无可靠持久化；LUT 选择靠 `NOVAUI.LUT` 保持 | **O17** |
| 串键待复核 | 已修默认 `MUTE_MASK` 与组 B 拨盘位冲突；真机未复核 | **O2** |
| B 路线闪烁（P1） | present 后有两次二次 blit；FHOOK 站点可能被覆盖 | **B1** |
| B 路线对焦框消失（P2） | 静态否证 VG 状态假设；新嫌疑 `OSDOFF` / `VGMIX` | **B2** |
| B 路线 alpha<255（P4） | 只在 alpha=255 验证 | **B4** |
| FHOOK 与 KEYFILTER 槽位重叠 | `0x03E9F0E4` 被两者占用，B2 飞行前必须互斥 | **B7** |
| 不含相机页 0/9 真读真写 | 参考实现的特性，本仓库未复验 | **O7** |
| 唤回后不重装 OSDOFF | 水平仪/直方图会回来，直到下次插卡（死锁风险下的取舍） | **O4** |
| 纯亮度 LUT 的 `0x05` vs `0x07` | A/B 未做 | `analysis/lut-float.md` |
| 触摸 AF 框、AWAY 日常化、camset、EEPROM | 未验证 | — |
| 单台国行 GX9 | 不保证其他区域/批次 | — |

## 6. 路线状态

| 路线 | 状态 |
|---|---|
| **nova-gx9 基座（现行）** | ✅ 2026-12-15 真机运行（NOVA GX9 v12.0，功能测试无 bug）；代码工作区 `../gx9-nova-gx9` 分支 `feat/lut-float` |
| **在 nova-gx9 上结合 luminol（后续）** | **LUT 浮窗 v2 已完成并真机通过（2026-12-15）**；**统一 SD 卡 S5L 模型（LUT 上限 64，自带 56 条 S5L）已实现、写卡并真机复测通过（2026-12-15 用户：本轮完全正常）**；下一步接 luminol 软件层 |
| **A 路线**（CPU raster LUT 浮窗，旧 navv 线） | ✅（旧）真机验证；8 行 × 34 px + `FGLASS` + 10% 强度档 + 长按连续 |
| **B 路线**（OpenVG / present 前 HUD） | 可调、可见、静态定位完成；**P1 闪烁 / P2 对焦框 / P4 alpha 未收口**；FHOOK 待飞；B7 槽位冲突待修 |
| **Luminol 移植** | 混合路线：保留 GX9 loader/门禁，移植软件层模式；真正缺口只剩 FDL 文字接口。**地基（O18）：navv32 自搬运已离线实现，待真机**。**2026-12-15 决定：改走现成 `nova-gx9` 基座**（loader 直载 `0x04758000`、无自搬运），再在其上做我们的 LUT 浮窗；步骤见 [`operations/nova-gx9-migration.md`](operations/nova-gx9-migration.md)。**代码工作区**：同级 worktree `../gx9-nova-gx9`（分支 `feat/lut-float`，基于 remote `nova` 的 `nova/nova-gx9` @ `f99a3c0` = v12.0）|
| **参考实现** | `angelevil-code/gx9-nova-menu` `origin/main` @ `d7ad69a`（navv51/stage 2），只读参考，未在本机复验；**`xwx-maker/nova` `nova-gx9` 分支**（NOVA GX9 v12.0/v9.0，GX9 v1.5，loader 直载 `0x04758000` 无自搬运）—— 见 [`analysis/nova-gx9.md`](analysis/nova-gx9.md) |
| **底包来源（2026-12-15 核对）** | **引导层** = `hoangphi01/novax9`（`GX9__V15.bin` / `gx9_setpolicy.py` / `NOVALUTS.BIN` 与 novax9 v0.1.0 release 同 hash）；**应用层** = `xwx-maker/nova` `nova-gx9` v12.0（基于 `frxncyyy/nova`）；**我们的增量** = LUT 浮窗 v2 + 统一 SD 卡 S5L LUT（上限 64；`feat/lut-float`）。逐项 hash 见 [`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1 |

## 7. 证据在哪里

- 底包来源 hash 对照：[`analysis/nova-gx9.md`](analysis/nova-gx9.md) §3.1；项目地图：[`project-map.md`](project-map.md)
- 地址与字节：[`analysis/addresses.md`](analysis/addresses.md)、
  [`analysis/openvg-addresses.md`](analysis/openvg-addresses.md)
- 真机日志：`out/hwlogs/<日期>-<批次>/`（`NOVAHOLD.LOG`、CFG、`GX9BOOT.RUN`）
- 卡包与实验产物：[`../out/README.md`](../out/README.md)
- 历史状态与逐趟记录：[`../archive/progress/PROGRESS-2026-12-14-full.md`](../archive/progress/PROGRESS-2026-12-14-full.md)
