# 2026-12-15 · 回滚官方 v1.5 完成（GX9_official_v155_pver → 官方原样）

服务模式（04DA:2370）只读核对（`usb/gx9_postflash_check.py --send`，原始快照
`out/eep_ram/20261215-155553/`）：

| 项 | 读数 | 判定 |
|---|---|---|
| 版本区 `0x03F60000` | `0151 0151 …`（u16@0/u16@1 = `0x0151`） | 官方 1.5（项目 `0x0154` 已消失）✅ |
| `0x8407CF9A` | `0xf140`（`40 f1 55 fa`） | 官方 ✅ |
| `0x8407D030` | `0xf7ff`（`ff f7 5d fc` = 官方 `bl 0x8407C8EE`） | 卡钩子已消失 ✅ |
| `0x03E9F000` | `0xffff` | 项目 stub 已消失 ✅ |
| `0x83f79020` / `0x83f7905e` | `3cf2ccfe` / `02f099ff` | 官方 auto/cube 站点 ✅ |
| `0x84758000` / `0x84759000` | 全 `FF` | 没有任何转储桩 ✅ |
| 验签公钥 `0x84622BAA` | 官方公钥（`5457292f…`） | ✅ |
| `eep_fix` vs 官方 / `GX9F.TXT`(12-06) | 0 / 65536 字不同 | EEPROM 未变 ✅ |
| `eep_adj` vs `GX9A.TXT`(12-06) | 0 / 65536 字不同 | 校准原样 ✅ |
| `fix+0x1801A` policy | `0x0000` | 仍 factory（回滚未写 EEPROM）✅ |

→ **形态判定：全原厂 / 官方 ✅**。

过程：`GX9_official_v155_pver.bin`（官方 program 原样 + 包头版本 `0x0155` + 项目签名，
sha256 `23001222d430…`）改名 `GX9__V15.bin`，service mode 写项目公钥进 RAM（`gx9_pubkey.py --apply`）
→ 回放更新 → 约 25% 提示重启照做 → 完成。第一次因电池电量不足失败，换满电电池重走成功。

下一步：nova-gx9 迁移的 Step B–F（见 `docs/operations/nova-gx9-migration.md`）。
