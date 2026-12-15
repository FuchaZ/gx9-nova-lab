# navv32/33 + LUT 文件 → 开机重启（2026-12-15，未解）

> 状态：**未解**。navv32 自搬运（`LMA 0x00A13000 → VMA 0x04770000`）在**无 LUT 文件**时真机通过；
> 同一镜像加上卡上 LUT 文件后，**开机未按键即重启**。navv29 同卡同文件正常 → 问题在 navv32 的搬迁构建。
>
> 证据：[`out/hwlogs/20261215-navv32-flight/`](../../../../out/hwlogs/20261215-navv32-flight) ·
> [`out/hwlogs/20261215-lut-reboot/`](../../../../out/hwlogs/20261215-lut-reboot) ·
> 设计与压缩见 [`self-relocation.md`](self-relocation.md)。

## 1. 现象矩阵

| # | 镜像 | 卡上 LUT 文件 | CFG 关键项 | 结果 |
|---|---|---|---|---|
| 1 | navv32 `3f31938d…` | 无 | `LUTAPPLY=2 FLOAT=1` | ✅ 正常：`when=final … frames=29 fframes=28 kh_n=1064 apcalls=389`（`lutn=0 lutld=1`） |
| 2 | navv32 | 有 | `LUTAPPLY=2` | ❌ 重启；日志 `when=install verdict=QUIET-READY lutn=12 lutsel=5 apst=0 apprep=0 apcalls=2 apwrite=2` |
| 3 | navv32 | 有 | `LUTAPPLY=0` | ❌ 重启；日志 `when=install verdict=QUIET-READY lutapply=0 apcalls=0 apwrite=0` |
| 4 | **navv29 `9bac30be…`** | 有 | `LUTAPPLY=2` | ✅ 正常：`when=final … frames=156 lutn=12 lutsel=5→8 apcalls=689 apwrite=684 fframes=155`；LUT 生效、菜单正常 |
| 5 | navv33 `cda844d5…`（entry 栈 176→160 B） | 有 | `LUTAPPLY=2` | ❌ 重启；日志同 #2 |
| 6 | 不插卡 | — | — | ✅ 正常 |
| 7 | navv32 某趟（卡文件系统损坏后） | 有 | — | `chkdsk F:` 报“检查卷位图时发现损坏”；**相机内格式化后仍重启** → FS 不是原因 |

navv29 对照（#4）用的就是同一套卡文件：`NOVALUTS.BIN`(17,704 B)、`LUT00..03.S5L`、`NOVAUI.LUT`
（`LUTSTR=4 LUTSEL=5`）、`NOVAUI.CFG`、`NOVALANG.BIN` 67,536 B（与 navv32 卡同一文件）→ 语言包差异排除。

## 2. 已排除

- **apply 钩子写 section 路径**：#3 `LUTAPPLY=0` 也重启（不装 apply 钩子、无 apply 调用）。
- **entry 栈深度**：#5 把 `entry` 栈帧 176→160 B（canary 的 5 个局部变量改为 `init_mem()` 后直接写
  `st.cn_*`）仍重启。
- **语言包**：#4 用同一 `NOVALANG.BIN` 正常。
- **S5L 流式代码**：Unicorn 计数 entry 期间 `nav_s5l_to_9x9x9` 0 次调用（`lutsel=5` 是 pack 记录）。
- **文件系统（exFAT）**：格式化为相机自己创建后仍重启。
- **VMA 区在运行期未被普遍破坏**：#1 的 `kh_n=1064`（VMA 中的 keyhook）、`fframes=28`（VMA 绘制）、
  `apcalls=389`（VMA 中的 apply probe）都正常。

## 3. 尚未测的二分

1. `FLOAT=0`（navv32/33 + LUT 文件）：跳过 `nav_float_enter()` 的 8 次 `nav_lut_table` 预读 →
   若变正常，嫌疑在预读路径（`nav_lut_table → lut_read_record → p_fopen/p_fseek`）。
2. 还原压缩项：S5L 流式（需 608 KiB 窗 `0x04758000..0x047F0000`）或 `BAND_H` 48（需 576 KiB 窗
   `0x04760000..0x047F0000`）——两者都在 navv29 里是旧形态。
3. 换 VMA 到 `0x04758000`（608 KiB）看是否与具体地址段有关。
4. 加 entry 内 breadcrumb（`p_file_write` 检查点）与尾部 RAM 心跳，定位 restart 前的最后一步。

## 4. 可能的方向（未验证）

- 搬迁后 payload 占 `0x04770000..0x047E10C8`（512 KiB 尾窗）。`postboot1 0x84A00518` 有一张描述表
  字段 = `0x04770000`（并行分析计入“非引用噪声”，C 级）——不能排除固件某路径会用到该段内存；
  不过 #1 里 VMA 代码被大量执行也正常，说明不是普遍冲突。
- 与 LUT 文件相关的差异只在 entry 内的读卡/表加载（`nav_lut_load`、浮窗预读、`nav_lut_strength_load`）
  及随后的 `lutsel=5` 状态；尚不知道它们在硬件上与什么交互导致重启。

## 5. 现场与备份

- 卡已由相机格式化并重写为：navv33 `cda844d5…`（261,372 B）+ 189 B CFG + 全套 LUT/语言包（`out/card-reloc-lut-20261215/`）。
- 格式化前整卡备份：`../_backups/_card_pre_format_20261215/`（DCIM/PRIVATE/根文件）。
- 成功那趟（#1）镜像/CFG/LOG：`out/hwlogs/20261215-navv32-flight/`。

## 6. navv34 DIAG 趟（2026-12-15 下午，已飞）

- 第一版 navv34 DIAG（`c582e594…`，261,420 B）：entry 内在 `0x047580C0..` 写 stage（1=init 后、
  2=cfg 后、3=float/FDL 预读后、4=LUT 安装后、5=keyhook 后、6=entry 完成）与心跳
  （`+0x30` keyhook wrap 次数、`+0x34` apply probe 次数），下次 entry 的 `canary_prev()` 读出并记
  `cnryc/cnryg/cnryst`。
- 实测日志 `out/hwlogs/20261215-navv34-diag/`（4871 B）：`when=install verdict=QUIET-READY
  lutn=12 lutsel=5 apcalls=2 apwrite=2 kh_n=3`，`cnryc=1 cnryg=0 cnryst=0 cnryb0=FFFFFFFF`。
  **`cnryc=1` 是假读数**：该构建把清零/写 `stage=1` 放在 `canary_prev()` 之前，`canary_prev()`
  读到本趟自己刚写的值。本趟（旧序构建）随后继续写道 **stage 5 / 心跳 F0=3、F4=2**（RAM 留存），
  下次开机才是真读数。
- **已修（navv34b `1d7b2e50…`，261,420 B）**：记录写入挪到 `canary_prev()` 之后；quiet 分支
  `log_entry()` 后补 `stage=6`；`v4-edits.patch` 重生成（44/18/4/8/3）；FAST=1 构建 EXIT=0。
  已写卡（`out/card-navv34-diag-20261215/`）。下一趟预期 `cnryc=5 cnryg=3 cnryst=2`（旧序趟终值）；
  再一趟才读 navv34b 自身（预期 `cnryc=6` + 心跳累计）。
- 读数同时说明：**entry 已完整执行到 quiet 分支末尾并写出日志**，重启点应在 `return V_QUIET`
  之后（旧序趟也因为日志确实由该趟写出而成立）。

## 7. navv34b 首趟真机（2026-12-15 下午，`1d7b2e50…`）

- 日志 `out/hwlogs/20261215-navv34b-flight/`（4871 B，sha 与上一份不同）：`when=install
  verdict=QUIET-READY`、`lutn=12 lutsel=5 apcalls=2 apwrite=2 kh_n=4`、`apsig=…/0x721FDE16`
  → 确为 navv34b 写出；**仍重启**，entry 再次走到 quiet 分支 `log_entry()`。
- `cnryc=0 cnryg=0 cnryst=0 cnryb0=0 cnryu0=0` = **dead record**（`canary_prev()` 在
  `0x047580C0 != "CNRY"` 时全零，`canary.c:189` 注释 "after a battery pull"）。上轮流程要求
  **拔电池 ≥ 10 s** → RAM 记录被清；**不是** stage 0，也不是心跳为 0。
- navv34b 自己已写 `stage=6`（`log_entry()` 后、`return V_QUIET` 前）与 `F0/F4` 心跳（entry
  返回后 keyhook wrap / apply probe 调用累计）→ 留 RAM。**下一步：不改卡，不拔电池（软关机/
  重开机）再飞一趟**，`canary_prev()` 应读到 `cnryc=6`，`cnryg`/`cnryst` 为 entry 返回后到重启
  前的调用次数。若仍全零 → RAM 跨重启不保留，换卡上 breadcrumb 方案。

## 8. navv34b 第二趟（不拔电池 / 软关机，2026-12-15 下午）

- 日志 `out/hwlogs/20261215-navv34b-soft/`（4871 B，sha `3239587f…`）：`when=install
  verdict=QUIET-READY`、`lutn=12 lutsel=5 apcalls=4 apwrite=4 apbl=4 apu0=4
  apsig=0x0039DE4B/0x5949B591`、`kh_n=4`、`cnry*` **全零**。
- 这次**没有拔电池**（软关机重开）仍然 dead record（`canary_prev()` magic 不符 → 全零）→
  **`0x047580C0` 尾部记录不跨这次重启/软关机循环保留**。RAM 记录方案作废。
- 下一步（二分 ①，不改镜像）：卡上 `NOVAHOLD.CFG` `FLOAT=1→FLOAT=0`（跳过 `nav_float_enter()`
  的 8 次 `nav_lut_table` 预读；`FTARGET=1` 保留无影响）。不重启 → 浮窗预读路径嫌疑；仍重启
  → 排除该路径，转二分②（还原压缩项）/③（VMA 段）。

## 9. FLOAT=0 趟（2026-12-15 下午）

- 卡：navv34b 镜像 + `NOVAHOLD.CFG` 改 `FLOAT=0`（189 B）。
- 操作者：仍重启。`out/hwlogs/20261215-float0-flight/`：`NOVAHOLD.LOG` = **0 字节**（sha
  `e3b0c442…`，相机写），而此前 FLOAT=1 的每一趟都写完 4871 B 的 `when=install verdict=QUIET-READY`
  日志。
- 0 字节 = `p_file_write(LOG_PATH, …)` 的 `fs_open(…,1,1)` 截断成功、`fs_write` 未完成 → 重启点
  在 entry 的某次写 LOG 中途。entry 写 `LOG_PATH` 的点只有三处：stage4 后 `when=boot-lut`、
  stage5 后 `when=boot-key`、quiet 分支 `log_entry()`（整份 4871 B）。去掉 `nav_float_enter()`
  的 8 次预读改变了整个 entry 的时序。
- 结论：**`FLOAT=0` 仍重启、不修好**；浮窗预读不是唯一触发。RAM 记录不跨重启保留 → 加**卡上
  breadcrumb**：navv34c `a62f35e9…`（261,468 B，已写卡，CFG 保持 `FLOAT=0`）的 `dbg_stage(n)`
  在每个 stage 点 `p_file_write("a:\\NOVADBG.TXT", &'0'+n, 1)`（entry 自己的 p_file_write，非钩子
  上下文）。内容 = 死前到达的最后 stage：'4' → stage4 后（写 boot-lut 附近）；'5' → stage5 后
  （写 boot-key 前后）；'6' → quiet 分支 `log_entry()` 之后；'1'..'3' → 更早。

## 10. navv34c 趟（卡上 breadcrumb）与 navv35 VMA 实验（2026-12-15 下午）

- 卡：navv34c `a62f35e9…`（261,468 B）+ `FLOAT=0` CFG，已飞（`out/hwlogs/20261215-navv34c-flight/`）。
- `NOVADBG.TXT = '6'`（1 B）→ entry 走完 stage 1→6（含 quiet 分支 `log_entry()` 与 stage6 poke）
  → 重启。日志 4871 B 完整写出（`fl=0`、`lutn=12 lutsel=5 lutld=0`、`apst=0 apprep=0`、
  `apcalls=3 apbl=3 apwrite=3`、`kh_n=5`、`cnry*` 全零）。
- 与上一趟（同 `FLOAT=0`、navv34b、`NOVAHOLD.LOG` 0 字节）对比：**死点是时序竞态** —— 上一趟撞在
  写 LOG 中途，这一趟撞在 stage6 之后。**排除 FLOAT 浮窗预读**（FLOAT=0 一样走到 6 后重启）。
- 下一步（navv35 `8b251539…`，261,468 B，已写卡）：把 body VMA 从 `0x04770000` 移到
  `0x04759000`（窗 `0x04758000..0x047F0000`；`0x04758000..0x04759000` 留给 DIAG 记录/桩）；
  CFG 回 `FLOAT=1`。改动：`port/gx9/nova_payload_gx9.ld`、`check_navv4.py`（`VMA_BASE`）、
  `test_navv4_reloc.py`（FW hook 拆分改用 `VMA_BASE - 1`）。FAST=1 构建 EXIT=0、门禁 0 failed。
  不重启 → 地址段假设成立；仍重启 → 排除该段，转还原压缩项（S5L 流式 / `BAND_H` 48）。

## 11. navv35 趟（VMA 0x04759000，2026-12-15 下午）

- 卡：navv35 `8b251539…`（261,468 B，body VMA `0x04759000`）+ CFG `FLOAT=1`，已飞
  （`out/hwlogs/20261215-navv35-flight/`）。
- `NOVADBG.TXT = '4'`（1 B）、`NOVAHOLD.LOG` **0 字节**：过了 stage4（LUT load/install）后、stage5
  （keyhook install）前被重启 —— 落在 stage4 后紧接的 `p_file_write(LOG_PATH, "when=boot-lut")`。
- **VMA `0x04770000 → 0x04759000` 不修好**（地址段假说排除/削弱）。与 VMA `0x04770000` + FLOAT=1
  的 navv34b 趟（到 stage6、4871 B）对比：死点随趟变化 → 仍是**异步重启/时序竞态**。
- 累计排除：浮窗预读（FLOAT=0）、apply 写路径（LUTAPPLY=0）、entry 栈深（navv33）、语言包、
  exFAT、S5L 流式（Unicorn entry 0 调用）、VMA 段（`0x04770000` vs `0x04759000`）。
  无 LUT 文件 ⇒ 任意 VMA 都正常；navv29（不自搬运）+ 同卡正常。
- 剩余主假说：自搬运使 entry 在启动关键窗口内更慢/更久（读 LUT 全套 108 KB + apply/预读）⇒ 撞上
  异步重启/超时类事件。未验证。
