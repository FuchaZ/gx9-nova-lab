# 2026-12-15 · LUT 浮窗 v1 真机首测 + v2 修复与复核通过记录

## 1. v1 首测（用户反馈，2026-12-15）

- 镜像：`GX9LDR.BIN` `10230b64…`（112,064 B）；卡根 `F:\`，`NOVAUI.BIN` / `NOVALUTS.BIN` 不变。
- 结果（用户）：**整体符合预期**；但**按 Fn2 无法退出浮窗**，目前仅能通过半按快门/半按对焦退出；
  追加需求：**按 SET 确认后浮窗自动隐藏**。
- 卡上副作用：`GX9CFG.BIN` 被更新（测试后 `da8f8495…`，说明持久化路径在走）；`GX9BOOT.RUN` 已重建。

## 2. 根因（静态）

- 实体 Fn2/Q.MENU 除 group A（`evt+0x00`）`GX9_K_FN2=0x00100000` 外，还可能：
  1. 映射为 `GX9_K_DELETE(0x80) / GX9_K_Q_MENU(0x2000) / GX9_K_PLAY(0x20)`（v12 菜单的 `btn_del` 组），
     v1 浮窗把 `btn_del` 吞掉但状态机里忽略了它；
  2. 出现在命令键 **group D**（0x54 字节按键记录 `evt+0x44..0x53`，由 `record_writer` 写入；掩码来自
     `[raw+0x3C]` 命令键状态）——raw 布局 `0x80`（旧 navv `K_FN2`）或 logical `0x00100000`；
     v1 只读/清 group A 的四字，没有处理 group D，因此既不关闭、也可能漏给相机 Q.MENU。
- SET 原来只重应用当前行，不关闭浮窗。

## 3. v2 修复（`gx9_ldr.c`）

- `gx9_key_after` 浮窗分支新增 group D 读取/吞键：`FLT_GD_FN2_MASK = GX9_K_FN2 | GX9_K_DELETE`（覆盖 raw `0x80`
  与 logical `0x00100000`）；读到即 `q_push(EV_CLOSE_FLOAT)`，并清 `evt+0x44/+0x48/+0x4c/+0x50` 对应位。
- 浮窗关闭条件增加 `btn_del`（`DELETE/Q_MENU/PLAY`）：三者任一与 `Fn2` 同样关闭浮窗；
  `swallow_fn2_until_release` 扩到 group A + group D，持续吞到物理松开（防相机 Q.MENU）。
- `SET`（`GX9_K_MENU`）在浮窗内先 `gx9_float_apply_row()` 应用当前行，再 `gx9_close_float_cleanly()` 自动收起。
- 半按快门仍关闭浮窗；长按 AF/AE 唤起、方向键/拨盘、强度 ±10%、AF/AE 开关、其余行为不变。

## 4. 构建与写卡

- v2 构建（`build.sh` + `verify_gxld.py` PASS）：`GX9LDR.BIN` **112,176 B**，
  `sha256 8448c9ae5fbaaa18958f1adc3b53d6cf4e6e8ace93f5620df5c33bdadd693060`；
  `__image=0x04758000..0x04773630`，`__bss=0x04773630..0x047ded68`
  （距 `0x047df000` 余 0x298=664 B，距 `0x047e0000` 余 4,760 B）；host `test_float` / `test_host` PASS。
- 已写卡：`F:\GX9LDR.BIN` = 上述 112,176 B（`cmp` 一致）；写前备份 v1 测试后状态
  `_backups/_card_pre_lut-float-fix1_20261215/`；保留 `GX9CFG.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`；
  清 `GX9BOOT.RUN`。卡包快照 `out/card-lut-float-20261215/` 已更新为 v2。

## 5. v2 复核清单（已通过，见 §6）

1. 长按 AF/AE 唤出浮窗；按 **Fn2**（以及 `DEL / Q.MENU`）应立即关闭浮窗，无残留、不弹相机 Q.MENU；再唤出正常。
2. 按 **SET**：应用当前行并自动收起浮窗（无残留、不弹相机菜单）。
3. 半按快门仍关闭；短按 AF/AE 不唤出；UP/DOWN/拨盘/长按连续、LEFT/RIGHT ±10%、AF/AE 开关正常。
4. 选择/强度改变后 `GX9CFG.BIN` 继续持久化。
5. （历史）若 Fn2 仍不关，反馈“按键后相机是否弹 Q.MENU / 浮窗有没有任何闪动”，便于继续定位按键位。

## 6. v2 真机复核（用户，2026-12-15）—— ✅ 通过

- 用户反馈：**“测试完毕，完全符合预期”**（Fn2/DEL/Q.MENU 退出、SET 应用并自动收起、半按快门退出、其余交互均正常；无残留、不弹相机 Q.MENU）。
- 复核后卡上：`F:\GX9LDR.BIN` = `8448c9ae…`（112,176 B，未变）；`GX9CFG.BIN` 更新为
  `28fa6607480d9880af6e811fd69197ad4f1d36d31bc7ec51352a66a21e2676ec`（持久化生效）；`GX9BOOT.RUN` 已重建。
- 结论：**LUT 浮窗（nova-gx9 v2）真机验证通过，任务收口**；代码提交 `a01ebb8`（初版）+ `5570fce`（Fn2/SET 修复）；
  下一路线：在 nova-gx9 上结合 luminol。
