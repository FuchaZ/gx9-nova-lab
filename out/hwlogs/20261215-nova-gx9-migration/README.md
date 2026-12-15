# 2026-12-15 · 迁移到 nova-gx9（NOVA GX9 v12.0）完成

用户操作记录（照 `docs/operations/nova-gx9-migration.md` 走）：

1. 回滚官方 1.5：`GX9_official_v155_pver.bin`（官方 program 原样 + 包头 `0x0155` + 项目签名，
   `23001222…`）→ service mode 写项目公钥进 RAM（`gx9_pubkey.py --apply`，读回一致 63 字节变化）→
   回放更新（第一次电池不满失败，满电重试成功）。只读核对：版本 `0x0151`、`0x8407D030`/`0x03E9F000`
   回官方、公钥官方、站点全官方、EEPROM 未变（`out/hwlogs/20261215-rollback-official/`）。
2. Step D：卡根放解锁版 `GX9F.TXT`（policy `0xc00d` 0x0000→0x0001，1 字节）。
   第一次 `SD→DSC` 报“读取错误请检查此卡”（卡上只有 `GX9F.TXT`）；补 `GX9A.TXT` + `GX9U.TXT`
   三件套后成功写回 EEPROM（policy `0x0001`）。
3. Step E：卡根 `GX9__V15.bin`（nova-gx9 v12.0 引导固件，`0x0160`/Ver 1.6，`e74d9bc9…`）→ 按住
   回放键 ▶ 开机 → Ver 1.6 更新 → 成功（菜单仍显示 1.5 正常）。
4. Step F：卡根 `GX9LDR.BIN` `e3e71b60…` + `NOVAUI.BIN` `209808f1…` + `NOVALUTS.BIN` `bd14acf9…`
   + `LUTS/` → 拔电池 30 s 冷启动 → 长按 MENU/SET ≥0.5 s → **NOVA GX9 v12.0 菜单出现**。
5. 操作者：**测试了很多功能，目前没有遇到任何 bug**。

基座 = `xwx-maker/nova` 的 `nova-gx9` 分支 release v12.0（loader `0x047e0000` → `0x04758000`，
12 B GXLD 头，无自搬运）。下一步：在它的 C 源码（`gx9-studio/src/`）上加我们的 LUT 浮窗。
