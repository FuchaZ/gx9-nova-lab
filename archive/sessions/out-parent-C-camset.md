# C · 让菜单值真正写进相机——离线进展与真机清单

> 2026-12-09 · 主会话 · 目标：`navv4` 页面上的值不再只改显示，而是写进相机设置。

## 结论先说

**C 不能只靠离线做完。** 离线部分已完成：接口骨架 `nav_camset.c/h`（编译通过），
候选偏移表（全部标 `verified=0`），以及真机 diff 流程。但 GX9 设置块字段没有可靠地址映射：

- `reports/settings-block.md`：43 条 `settings_ram` 只有 2 条 high；21 条 GX9 字段表中
  **没有一条**是 GX80 U 块（用户设置）的对应。
- `GX9U.TXT`（UPDATE / `eep_ow_a`，128 KB）与 `GX9U.reset.TXT`（恢复出厂后）有 **655 个 16 位字**不同，
  集中在以下块：

| 块 | 变化字 | 判读 |
|---|---|---|
| `0x0F000–0x0F5FF` | 153 | 最像用户设置（连续、成组、含 0x0000 默认值） |
| `0x0FC00–0x10AFF` | 274 | 用户设置 + 运行时混合 |
| `0x11A00–0x125FF` | 152 | 用户设置 + 运行时混合 |
| `0x03000 / 0x06D00 / 0x08000 / 0x09200 / 0x0A000 / 0x0B000 / 0x15A00 / 0x1F000` | 40 | 计数/时间/镜头等运行时数据，基本可排除 |

但“连续、成组”不等于“Aspect Ratio 在这个偏移”。**没有任何一条能标成 verified。**

## 已交付的代码（未接入）

`port/gx9/navv4/nav_camset.c` / `nav_camset.h`：

```c
int nav_cs_supported(int page, int row);
int nav_cs_read (int page, int row, int *idx);
int nav_cs_write(int page, int row, int idx);   /* 读旧值 → 范围检查 → 写一个字 → 回读 */
int nav_cs_last_status(void);
```

- 目标区：`EEP_OW_A = 0x03EA0000`（live `eep_ow_a` 镜像，`settings-block.md §2`）。
- 写路径：`p_peek16` → `p_poke16` → `plat_flush`（D-cache clean）→ 回读校验。
- **所有候选 `verified=0`**，`nav_cs_write()` 一律返回 `NAV_CS_ERR_UNVER`，不会写。
- 不修改 `navanav.c`；接入 patch 等真机字段确认后再给。

编译验证：

```
clang --target=armv7a-none-eabi ... -c nav_camset.c -o out/nav_camset.o
→ 330 B text, 4 B bss, 4 symbols
```

## 真机验证流程（必须做，约 10–15 分钟）

1. **先备份**：service 模式（`PLAYBACK + AF/AE LOCK + →` 开机）导出 `GX9U.TXT`（UPDATE 区）与
   `GX9A/F.TXT`，保存为 `before/`。用 `usb/gx9_usb_read.py` 或仓库的导出工具，只读。
2. **只改一个设置**：在相机 UI 里改一个明确字段，例如 `Aspect Ratio 4:3 → 16:9`，
   其它都不动；关机取卡/退出 service。
3. **再导出**：同样方式导出 `after/GX9U.TXT`。
4. **diff**：`python` 解析两份 `Hxxx` 表（每行 16 个 16 位字，偏移 = 行号×0x20 + 列×2），
   排除上表的运行时块，剩下的变化字就是候选字段。
5. **重复一次**：改回原值，再 diff，确认是**同一个偏移**在往返变化（排除一次性计数）。
6. **单字写验证**：优先用 USB `0x34`（写设置区一个字，`area`/`index=偏移/2`，格式需先小范围试），
   写前读原值、写后 `0x38` 回读；**不要整体回写**（地址表 §11.6/§11.7）。
   若 `0x34` 不可用，再评估 RAM 写 `0x3EA0000+off` + `dcache_clean`，但 RAM 写不持久，只能验证语义。
7. **把偏移写进 `nav_camset.c` 表并置 `verified=1`**，重跑构建与测试。

## 风险与红线

- `eep_ow_a` 是 Option Word 区，写错可能改到策略/校准关联字；**写前必须备份，写后回读**。
- 不碰 `0x70`、`0x40000000`、policy 半字 `0x3F1801A`。
- 不整体回写 EEPROM；只单字写候选偏移。
- 每个字段先在相机 UI 里确认“改前/改后”的语义，再决定 min/max。

## 离线为什么到此为止

没有一份“改设置前/后”的成对 dump，就无法把任何一个偏移与字段名绑定；
`GX9U.reset` 是“恢复出厂”，一次改动了 655 个字，只能给出候选块，不能给出字段。
所以 C 的完成条件是：**真机做一轮单字段 diff**，而不是再写更多离线代码。

## 移植路径修正（用户要求：移植优先，不重写）

上游 NOVA 本来就有“菜单值 → 相机设置”的完整实现，C 应优先移植它，而不是自创字段表：

- `repo/developer/src/natmenu.c`：`nm_set(i, v)` —— 检查 `NM_C_PLAIN/APPLY` 分类、`nm_value_info`、
  行状态 `NM_ST_ENABLED`、`nm_value_available`、`p_recording`、`fw_ok`，然后 `p_ui_call` 把 job
  排队到固件 UI task（GX80 hook `0xa355c`，见 `native.c:40 UI_SITE`），1.5 s 超时。
- `natmenu_table.inc`：GX80 v1.2 的字段表（`M:0x0xx`、值列表、行状态），由 `kit/mapgen` 一类工具生成。
- `g9_camset.c`：整块保存/恢复的 region 写模式（`cur_regions` + `write_regions`），可作为批量写参考。
- `feat.c` / `expo.c` / `g9_ae.c` / `g9_afscope.c`：真实相机写入（`p_poke8/16/32` 到具体地址、`p_ui_call` job）。

因此 C 的正确落地顺序是：

1. 用 `kit/mapgen` 等生成 **GX9 的 natmenu 字段表**；
2. 定位 **GX9 的 UI task hook**（GX80 `0xa355c` 的对应）与固件 level-2 handler；
3. 建立 **navv4 行 → natmenu item** 的映射（页面 1–5 的相机行）；
4. 用 EEPROM diff 只做**验证**，不是主设计；
5. 真机单字段确认后再把行标为可用。

`nav_camset.c` 的骨架保留为“未验证地址时的 fail-closed 兜底”，不作为主路径。
