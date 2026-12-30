# LUT 静态加固 · 2026-12-13 凌晨

> **状态（2026-12-14）：现行细节证据；摘要见 [`LUT浮窗-总览-2026-12-14.md`](lut-float.md) §4。**
> 读包路径的失败关闭/缓存/重试与 host 测试仍以本文为准。

> **状态：离线完成，未写卡、未刷机、未上机。** 本报告只记录可以静态/离线复验的改动；
> 所有真机结论以 [`status.md`](../../../../docs/status.md) 与 [`CHANGELOG.md`](../../../../CHANGELOG.md) 为准。
> 证据等级：**A** = 构建/测试输出可复现；**B** = 由代码与测试推得；**C** = 推断。

---

## 0. 一句话

今晚把 LUT 的**读包路径**做了三项加固：失败关闭、按记录缓存、瞬时失败有界重试；把 LUT 页的
**同数量换包刷新**补上；给 `NOVALUTS.BIN` 的记录长度加了上限；并新增一个**不依赖相机**的
host 测试。全量离线门禁 PASS，产物 `237,440 B / ad8f6bcd…`。**没有写卡、没有刷机。**

`.cube` 运行时解析器已修复 N=12 的错位并**集成**：卡上 `a:\LUT00.cub`..`LUT03.cub` 四个槽，
pack 在前，15 + 4 + Off = 页面的 20 值预算；解析器与 `cube2gx3.py` 对照通过，见 §4。

---

## 1. 交付物与还原点

| 项 | 值 |
|---|---|
| 分支 | `<兄弟工作树>` `f2b-lut-apply-hook` |
| 提交 | `a941e2c` → `b3d9dd6` → `3d5bc31` → `f636fe3`（在 `e9b861f` 之上） |
| 补丁 | `patches/gx9-nova-menu/0018-lut-static-hardening-2026-12-13.patch`（普通 diff，1,832 行） |
| 产物 | `out/GX9LDR_NAVV4.BIN` **240,748 B**，sha256 `fd2d2b8f842287fb789f6347025d91e5c587f0d612187d7fcfb969630c2aa3e3` |
| 全量门禁 | `build_navv4_local.sh` **PASS**（未设 `FAST`；脚本在封包前退出即失败，PASS 表示全部套件通过） |
| 静态检查 | 477 checks / 0 failed |
| LUT host 测试 | pack **34** / cube **14** checks，0 failed |

> **还原点**：四个提交都在本地分支上；回滚到 `e9b861f` 即今晚之前的状态。
> 补丁 `0018` 是 `e9b861f..f636fe3` 的普通 diff，用 `git apply` 重放。

---

## 2. 改了什么

### 2.1 读包失败关闭 + 表缓存 + 有界重试（`a941e2c`）

`nav_lut.c`：

1. **失败关闭**：`lut_load()` 原来在记录循环中途 `break` 后保留已读到的名字，形成“半个目录”。
   现在任何 seek/read 错误都把 `lut_n` 置 0——文件坏了就整页显示 “No NOVALUTS.BIN”，
   不再给一个不可信的部分列表。与头文件里“missing/short/malformed → count 0”的承诺一致。
2. **表缓存**：`nav_lut_table(i)` 原来每次调用都重新 open/seek/read 2187 B。builder 侧的
   `nav_lut_apply()` 会按事件反复调用它，等于在图像路径里反复读卡。现在 `lut_tab` 同时是
   **按记录号的缓存**：同一记录再次请求直接返回指针；`nav_lut_reload()` 丢弃缓存，
   所以换卡/换包后仍能重新读。
3. **一次有界重试**：`nav_lut_count()` 在一次读失败后重试一次（`lut_retry_done` 防止对真没卡的
   情况反复打盘）。对应 2026-12-12 日志里 `apst=-5 / luterr=0`、同一趟稍后 `nav_lut_sel()==1`
   的瞬时读失败。
4. **挂起选择不再变成永久 Off**：`want > 0` 但包暂时读不到时，`nav_lut_sel()` 在最多 3 次调用内
   保持 pending，而不是立刻把 0 写死；包恢复后仍能落到原选择。
5. **`rec` 上限**（`3d5bc31`）：头里的记录长度 `rec > 4096` 直接判为不一致（error 4 / -3），
   不再先 seek 到一个巨大偏移再靠短读失败。

新增 `test_nav_lut_pack.c`（host，fake card + fake store）：

- NLUT 头/记录、group 过滤、空名过滤；
- **记录映射**：第 2 个可见名字必须读文件里的第 3 条记录（中间有一条 group=0 被跳过）；
- 缓存命中不读卡、`nav_lut_reload()` 后重新读；
- 短包 → count 0；`rec=65535` → count 0；
- 选择：store 值、显式 `set`、clamp、select hook；
- 挂起选择在包恢复后生效；
- `LUTSTR=0..4` 持久化，`LUTSTR=`/`LUTSTR=9` 保留 100%，save 越界 clamp；
- 包 generation 在缓存 count 下稳定、reload 后变化。

`build_navv4_local.sh` 在静态检查之后编译并运行这个 host 测试（`-DNAV_LUT_HOST_FS`，
不影响 `test_navv4_pages.py` / `test_navv5_pages.py` 的 no-card host 构建）。

### 2.2 LUT 页同数量换包刷新（`b3d9dd6`）

`nav_pages_v4.c` 的 `lut_values()` 原来只在**记录数量**变化时重建值列表。如果换了一张
`NOVALUTS.BIN`，记录数相同但名字不同，页面会继续显示旧名字。

- `nav_lut.c` 新增 `nav_lut_gen()`：每次 `lut_load()`（含失败）自增。
- `lut_values()` 缓存 `(count, generation)`，任一变化就重建。
- `v4-edits.patch` 按 `navlib/nav_pages.c` + 当前 `nav_pages_v4.c` **重新生成**（8 hunks），
  保证构建里 “base + patch == 文件” 的逐字节门禁仍然绿。
- host 测试加了两条：generation 在缓存 count 下稳定；reload 后变化。

### 2.3 记录长度上限（`3d5bc31`）

见 2.1 第 5 条；host 测试加 `rec=65535` 用例。

---

## 3. 验证

- **全量离线构建 PASS**：`build_navv4_local.sh`（未设 `FAST`）在封包前跑完全部套件；
  产物 `240,748 B / fd2d2b8f…`，CRC32 `0x291558CD`，loader 余量 807,828 B。
- **静态检查 477 / 0 failed**，包括 `v4-edits.patch` 的 8 hunks 与逐字节重建。
- **LUT host 测试**：pack **34 / 0 failed**（`out/test_nav_lut_pack.exe`）；cube **14 / 0 failed**
  （`out/test_nav_lut_cube.exe`）。
- **ASan/UBSan**：同一 host 测试在 `-fsanitize=address,undefined` 下通过（手动运行；
  未加入默认构建，避免依赖 sanitizer 运行时）。
- **未上机**：今晚没有写卡、没有刷机、没有碰相机。新产物的真机行为（选表、强度、重启保持、
  换卡同数量换包）仍需下一趟 flight 验证。

---

## 4. `.cube` 运行时解析器：已修复并集成

方向：向 S5 的 LUT 方案靠拢的第一步——**卡上直接放 `.cube`，机内转 9³ 表**，不再要求离线
`cube2novaluts.py`。9³ 硬件 section 不变；33³ 源只做降采样。

### 4.1 N=12 的根因

用 12³ identity 的最小数据逐行打印 `b0`、plane 写入索引和 `node_eval` 的四个角点，看到
`bi=1, gi=1, ri=1` 的输入是 `14895`（0.909），而文件里是 `0.090909`。根因在 `parse_num` 的
**小数部分**：前导 0 被跳过时没有 `exp10--`，于是 `0.0909` 被读成 `0.909`（10×）。
N=12 是第一个 `1/(N-1) < 0.1` 的网格，所以 N=2..11 都“碰巧”通过，N=12 起失败。

修复：把 `exp10--` 移出 `mant || digit != 0` 守卫，每个小数位都计入指数。

### 4.2 验证

- identity N³ 中性轴 N=2..33 全过；constant 12³ 中心节点；错误码（no size / 1D / size 1/34 /
  short data / bad domain / open）。
- **与 `cube2gx3.py` 对照**（同一 .cube，比较 2187 字节表）：
  - `id12` / `id33` / `warm33`：**逐字节相同**；
  - `inv12` / `gam33`：各 **1 字节 ±1**（浮点参考落在舍入 tie 上，和上游 `cube.c` 注释一致）。

### 4.3 集成到构建

- `nav_lut.c`：pack 行在前，然后 `a:\LUT00.cub`..`a:\LUT03.cub` 四个运行时槽；15 pack + 4 cube +
  Off = 页面的 20 值预算（`UI_MAX_CHOICES`）。
- 槽只在目录里做存在性检查；表在第一次 `nav_lut_table()` 时解析并缓存（`lut_tab_rec` 用
  `LUT_CUBE_MAGIC|slot` 标记），换包/重载丢弃缓存。
- pack 仍是失败关闭；cube 是独立来源——pack 坏了，cube 仍能列出/应用。
- `nav_lut_cube.o` 进链接；`build_navv4_local.sh` 跑两个 host 测试；`test_navv5_pages.py` 的
  host 模型也链接解析器。
- 下限：槽名固定 `LUT00`..`LUT03`（暂未读 `.cube` 的 `TITLE`）；选择按可见索引持久化，
  换 cube 集可能移位——下一步做名字/来源持久化。

---

## 5. 与 S5 的关系（保持上一轮结论）

- S5 的 Live View 是 **9³ `0xBEEF` 硬件表**；GX9 的 9³ `0x14E4` 是同一档，**不需要替换**。
- S5 的 JPEG 17³ 是 NEON CPU 烘焙，绑在 S5 的 CDU/DAG 上；GX9 的 JPEG 管线未测绘，
  **不在这条线里**。
- 可移植的是：`.cube`/`.VLT`/`.S5L` 解析、17³/33³ 源表、强度/格调标签/EXIF/UX。
  运行时 `.cube` 已集成（4 槽）；17³ JPEG 仍不在本线。

---

## 6. 未做 / 下一趟上机

- **未写卡**：卡上仍是 `f741f9e0…`（237,096 B）。新产物 `fd2d2b8f…`（240,748 B）只在
  `<兄弟工作树>/out/GX9LDR_NAVV4.BIN`。
- 上机步骤（用户决定后再做）：
  1. 写卡前全量构建已 PASS；把新 `GX9LDR.BIN` 放卡根（保留 `NOVAHOLD.CFG` / `NOVALANG.BIN`）；
  2. flight A：选表 → 预览变化 → 拍照 → PC 对比 JPEG → 重启 → 选择/强度保持；
  3. flight B：换一张**记录数相同、名字不同**的 `NOVALUTS.BIN`，LUT 页应显示新名字（本提交的
     直接判据）；
  4. flight C：拔插卡/重启，确认失败关闭与一次重试不会把 LUT 永久关掉；
  5. flight D：卡上放 `LUT00.cub`（12³/33³ identity 或一张真实 LUT），LUT 页应出现 `LUT00`，
     选中后预览/JPEG 生效；拔掉后该行消失、pack 行仍在。
- 浮窗 picker（LUT 好用）仍是下一阶段；今晚没有碰 UI/apply 路径，避免把未验证的改动叠在
  已经工作的 LUT 上。

---

## 7. 文件

| 文件 | 改动 |
|---|---|
| `<兄弟工作树>/port/gx9/navv4/nav_lut.c` | 失败关闭、表缓存、重试、pending 选择、generation、rec 上限、4 个 `.cub` 槽 |
| `<兄弟工作树>/port/gx9/navv4/nav_lut.h` | `nav_lut_gen()`、`.cub` 槽说明 |
| `<兄弟工作树>/port/gx9/navv4/nav_lut_cube.c` | 新增：流式 `.cube` → 9³（N=12 前导零修复、无 libc/无堆） |
| `<兄弟工作树>/port/gx9/navv4/nav_lut_cube.h` | 新增：解析器 API/错误码 |
| `<兄弟工作树>/port/gx9/navv4/nav_pages_v4.c` | LUT 值列表按 `(count, generation)` 重建 |
| `<兄弟工作树>/port/gx9/navv4/v4-edits.patch` | 重新生成（8 hunks） |
| `<兄弟工作树>/port/gx9/navv4/test_nav_lut_pack.c` | pack+cube host 测试（34 checks） |
| `<兄弟工作树>/port/gx9/navv4/test_nav_lut_cube.c` | 解析器 host 测试（14 checks） |
| `<兄弟工作树>/port/gx9/navv4/test_navv5_pages.py` | host 模型链接解析器 |
| `<兄弟工作树>/port/gx9/navv4/build_navv4_local.sh` | 编译/链接 `nav_lut_cube.o`，运行两个 host 测试 |
| `patches/gx9-nova-menu/0018-lut-static-hardening-2026-12-13.patch` | 上述改动的普通 diff（`e9b861f..f636fe3`） |
