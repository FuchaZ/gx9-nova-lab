# 2026-12-15 · navv32 / navv33 + LUT 文件 → 开机重启（未解）

与 `../20261215-navv32-flight/` 的区别只有**卡上多了一组 LUT 文件**：`NOVALUTS.BIN`(17,704 B)、
`LUT00..03.S5L`(22,660 B ×4)、`NOVAUI.LUT`(`LUTSTR=4 LUTSEL=5`)、`NOVAUI.CFG`(54 B)。

| 文件 | 对应 |
|---|---|
| `NOVAHOLD.LOG.lutapply2` | navv32 + LUT 文件 + `LUTAPPLY=2`：entry 完成（`when=install verdict=QUIET-READY … lutsel=5 lutn=12 apst=0 apprep=0 apcalls=2 apwrite=2`）→ 重启 |
| `NOVAHOLD.LOG.lutapply0` | navv32 + LUT 文件 + `LUTAPPLY=0`（不装 apply 钩子）：entry 完成（`lutapply=0 apcalls=0 apwrite=0`）→ 重启 |
| `NOVAHOLD.LOG.navv33` | navv33（entry 栈帧 176→160 B）+ LUT 文件 + `LUTAPPLY=2`：entry 完成（`apcalls=2 apwrite=2`）→ 重启 |
| `NOVAHOLD.CFG` | 189 B 目标配置（`LUTAPPLY=2 LUTKEEP=1 FLOAT=1 …`） |

## 对照与排除

| 试验 | 结果 |
|---|---|
| **navv29 `9bac30be…` + 同一套卡文件（含 LUT）** | ✅ 正常：`when=final verdict=HOOKED-THEN-RELEASED frames=156 lutn=12 lutsel=5→8 apcalls=689 apwrite=684 fframes=155`；操作者确认 LUT 生效、菜单正常（该趟日志已被下一趟覆盖，未存档，字段为现场读取） |
| 不插卡开机 | ✅ 正常 |
| exFAT：`chkdsk F:` 报“**检查卷位图时发现损坏**”（O11 类环境问题）→ 相机内格式化 → `chkdsk` 干净 | 格式化后 + navv32 + LUT 文件 → **仍重启**（与文件系统无关） |
| `LUTAPPLY=0`（无 apply 钩子） | ❌ 仍重启 → **apply 写 section 路径不是原因** |
| navv33：`entry` 栈帧 176→160 B（去 canary 局部变量） | ❌ 仍重启 → **不是 entry 栈深** |
| 语言包：navv29 对照用的是同一个 `NOVALANG.BIN` 67,536 B | 排除语言包差异 |
| Unicorn 计数：entry 期间 `nav_s5l_to_9x9x9` **0 次调用** | 真机 entry 同样不会走流式 S5L（`lutsel=5` 是 pack 记录） |

## 现状

- 结论：**navv32/navv33 的自搬运（LMA `0x00A13000` → VMA `0x04770000` + `boot.S`）在无 LUT 文件时
  真机可用；一旦卡上有 LUT 文件（`lutsel=5`，entry 内会读 NOVALUTS/S5L 标题 + 浮窗预读）就开机重启。根因未定位。**
- 未测的二分项：`FLOAT=0`（跳过浮窗预读）；把 S5L 流式/band 压缩还原（需换 576–608 KiB 的 VMA 窗）；
  把 VMA 换到 `0x04758000..` 看是否与具体地址段有关。
- 卡已格式化并重写（备份在仓库外 `../_backups/_card_pre_format_20261215/`）。
