# 刷机

> 状态：**现行操作手册**。2026-12-06 的完整实测推导已归档到
> [`archive/docs/flash/GX9-刷机路径与更正-2026-12-06-full.md`](../../archive/docs/flash/GX9-刷机路径与更正-2026-12-06-full.md)；
> 本文只保留可复跑的步骤与判据。固件身份见
> [`firmware-identity.md`](firmware-identity.md)，事故救回见 [`rescue.md`](rescue.md)。

## 1. 适用范围与风险

- 适用：GX9（DC-GX9，国行）刷入项目签名固件 / 项目最小改动固件。
- **风险**：program 写坏后没有安全的 recovery（`loader3` 直接跳 `0x03E80004` 不是安全网）。
  刷前必须准备好回滚包和 `PLAYBACK + Q.MENU` 救回路径。
- 三键在 program 已死 / 待机唤醒时**不可靠**；唯一可靠救回见 [`rescue.md`](rescue.md)。

## 2. 两条更新路径

| | 官方路径（回放模式） | 三键路径（维修） |
|---|---|---|
| 触发 | 卡根放固件文件，正常开机，进回放模式，确认 | 冷启动时按住 `AF/AE LOCK + PLAYBACK + ↑` |
| 读文件 | 按机型前缀匹配的 `.bin`（本机 `GX9__V15.bin`） | 只读 `a:\MC282e.upd`、`a:\MC282.upd` |
| 放行条件 | 无告警 + 找到文件 + 版本不同 | `0x7F093080` bit5=0、按键 `0x508`、`0x7F088010` bit2=0 |
| 本机状态 | ✅ 已验证 | ⚠️ 仅在**真冷启动**下有效；待机唤醒不走完整开机入口 |
| 键位 | — | 国行/日版：`Playback + AF/AE LOCK + ↑`；全球版可能不同，不要混用 |

> 三键入口曾被 stage1 的 `bx lr` 空桩替换，表现为“AF 灯不亮/只闪一下”；
> 恢复官方入口后真冷启动可通过。历史细节见归档原文 §7.2。

## 3. 版本机制与成功判据

- 相机比较的“当前版本”是 **program 镜像里的常量**（`program+0xE0000`，CPU 地址 `0x03F60000`），
  不是会随刷写更新的存储记录。
- 包头版本字在 `0x1C` / `0x2BC`；签名覆盖从 `0x2A0` 的重复读头开始。
- 因此：
  1. 只改包头版本、不改程序的包，刷完还会一直弹确认；**“同一个包不再弹”不是成功判据**。
  2. 成功判据是刷后只读核对内存（见 [`firmware-identity.md`](firmware-identity.md)）。
  3. 刷完删掉卡上的固件文件。
  4. 程序版本常量不动时，项目签名包（包头 `0x0152` 起）都会触发确认。
- **EEPROM**：刷固件不会清掉 OW 区的事故残留；更新器对各 EEPROM 区的净效果是“没变”
  （历史实测见归档原文 §3）。

## 4. 已验证流程

### 4.1 相机已信任项目公钥（当前开发机）

1. 包必须是**项目签名**；卡根只放一个固件文件，命名 `GX9__V15.bin`。
2. 不插线正常开机，进回放模式，确认更新。
3. 等进度条跑完（约 3 分钟），相机会自动重启；期间不要按键、不要开卡仓。
4. 删掉卡上的固件文件。
5. 进 service mode，插 USB，只读核对改动（不要用“是否还弹”判断）。

### 4.2 相机仍是官方公钥

多做一步，把项目公钥写进 RAM：

1. 进 service mode，插 USB，运行 `python usb/gx9_pubkey.py --apply`；
   它会先核对块内容、写入 64 B、再整块回读。
2. **马上手动关机**（不要等 4 分钟自动关机；自动关机是否等于断电未验证）。
3. 拔线、开机、进回放模式、确认。

> 更新确认画面下相机不枚举 USB，不能在那里写公钥。

### 4.3 回到全原厂

1. 造“官方原样 + 版本号”包（项目签名，内容与官方只差版本字/校验/签名）：
   ```bash
   python tools/gx9_build.py identical
   ```
2. 产物改名 `GX9__V15.bin`，按 4.1 刷入。
3. 刷完相机重新只信任官方签名；再想刷项目包需重新写项目公钥（4.2）。

> 历史产物 `out/packages/GX9__V15_identical_bump.bin` 若已不存在，按上述命令重建；
> 重建后核对 SHA-256。

## 5. 造包链与验签

```bash
python tools/gx9_build.py selftest        # 造包链自检
python tools/gx9_build.py verify <pkg>    # 验签 / CRC / 组件
python tools/gx9_pkgdiff.py <pkg>         # 与官方明文的逐块差异
python tools/lumix_unpack.py --list firmware/GX9__V15.bin
```

- 包必须是项目签名；官方签名包会被当前 flash 里的项目公钥拒绝。
- 负向跳转的 `bl` 编码曾出过 bug（绝对值取 I1/I2）；造包自检会拦下，正负边界都要过。
- 产物默认在 `out/packages/`（不入库）。

## 6. 刷后核对

| 状态 | 核对项 |
|---|---|
| 救回官方后 | `0x8407CF9A=40f155fa`、`0x8407D030=fff75dfc`、`0x84758000=全 FF`、`0x83F60000=51015101`、公钥块 `5457292f…` |
| 恢复开发基线后 | `0x8407D030=21f6e6ff`、`0x8407CF9A=40f155fa`、`0x83F60000=51015401`、`0x03E9F000` stub |

只读核对方法见 [`firmware-identity.md`](firmware-identity.md) 与
[`postmortem-2026-12-11.md`](postmortem-2026-12-11.md) §5.3。

## 7. 延伸

- service mode 操作：[`service-mode-flash.md`](service-mode-flash.md)
- 从官方固件恢复到开发基线：[`restore-dev-env.md`](restore-dev-env.md)
- 救砖决策树：[`rescue.md`](rescue.md)
- 12-06 完整实测（stage1/auto v1–v4、USB 协议、三键门）：
  [`archive/docs/flash/GX9-刷机路径与更正-2026-12-06-full.md`](../../archive/docs/flash/GX9-刷机路径与更正-2026-12-06-full.md)

## 8. 绝对不要做

| 禁止 | 原因 |
|---|---|
| 刷官方签名包（当前 flash 是项目公钥） | updater 会拒绝，卡 30% |
| 写 EEPROM 校准区 / `ADJFLAG` / `WBADJ` | 破坏校准数据 |
| `ROM BACKUP → SDALL→DSC(FORCE)` | 永久关闭更新入口（2026-12-06 事故） |
| 三键 + `MC282.upd` 放**项目签名包** | 可能真刷；验证门控时只用官方包改名 |
| 更新中途断电 / 拔卡 | program 写坏后无安全 recovery |
