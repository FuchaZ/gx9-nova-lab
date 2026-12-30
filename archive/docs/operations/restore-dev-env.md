# 从官方固件恢复到开发基线（可复现）

> **适用**：相机是官方 1.5（`0x0151`），你要跑 NOVA 卡载荷。
> **前提**：已确认 `0x8407CF9A` 是官方（无事故 hook）、公钥为官方。
> **结果**：flash = 卡加载点固件（`0x8407D030` + 152 B stub），卡 = `88bac8f7` + w300 中文。
>
> **当前值指针**：本文的 `88bac8f7` 是 12-11 的开发基线；现行卡载荷、镜像与构建基线见
> [`../status.md`](../../../docs/status.md)。**恢复流程不变**，只把 `GX9LDR.BIN` 换成当前产物。
>
> 完整事故背景见 [`../rescue/POSTMORTEM-2026-12-11.md`](postmortem-2026-12-11.md)。

---

## 0. 为什么必须刷一次固件

官方 program 里**没有**读 `GX9LDR.BIN` 的加载点。卡载荷要跑，必须有一次"基础设施"刷写：

| 落点 | 触发条件 | 说明 |
|---|---|---|
| `0x8407D030` | 媒体 type 0/2（拍照写卡） | ✅ 唯一验证过的安全落点 |
| `0x83F79020` | 每次开机 | ❌ 在四条维护入口首条 `bl` 上，跑飞会断所有恢复通道 |
| `0x8407CF9A` | 媒体循环第一轮 | ❌ **已事故**：FS 未就绪，插卡必崩 |

> 刷完之后，所有迭代（载荷 / CFG / LUT / 语言包）都放卡上；flash 不再动。

---

## 1. 选包

| 包 | 版本 | 内容 | 用途 |
|---|---|---|---|
| `out/packages/GX9_minimal_v154_signed.bin` | `0x0154` | 项目签名；`0x8407D030=21f6e6ff`；stub 152 B；公钥块官方 | ✅ **推荐** |
| `out/packages/GX9_minimal_v153_v171_restore.bin` | `0x0171`/`0x0153` | 同上，版本低一档 | 备选 |
| `out/packages/GX9_hookmsg_v154_signed.bin` | `0x0154` | 含**事故 hook** `0x8407CF9A` | ❌ 绝对不要 |

**校验**：`GX9_minimal_v154_signed.bin` sha256 =
`669ca9d4daba9ad2af76af7cb14a34a6a7f3aec6baf4050f5fe40e523bed493e`

---

## 2. 步骤

### Step 1 · 备卡

1. 卡根**只放一个文件**：`GX9_minimal_v154_signed.bin` → 改名 **`GX9__V15.bin`**。
2. 删掉卡根其他 `.bin`/`.upd`（尤其 `MC282.upd`，否则每次开机触发三键更新）。
3. 保留 `DCIM`/`PRIVATE`。

验证：

```
sha256sum <卡>/GX9__V15.bin
# 669ca9d4daba9ad2af76af7cb14a34a6a7f3aec6baf4050f5fe40e523bed493e
```

### Step 2 · service mode 写项目公钥

1. 拔电池 ≥10 秒，**先不插卡**。
2. 按住 `AF/AE LOCK + PLAYBACK + →` 开机，USB 连电脑（`04DA:2370`）。
3. `usb/` 下执行：

```
py gx9_pubkey.py --inspect      # 期望：当前状态 official
py gx9_pubkey.py --apply        # 期望：读回一致，63 字节变化
```

4. 可选：`py gx80_policy_probe.py 0x83F1801A 1 --allow-any`（读回 `0x0001`）。
5. **不关机、不切模式，直接拔 USB**。

> Windows 上 libusb 报错时用 `out/incident-2026-12-11/run_pubkey_win.py --apply`。

### Step 3 · 插卡 → 回放 → 刷入

1. 插卡 → 按 `PLAYBACK` → 弹更新确认 → 按 **「是」**。
2. 进度到约 **25%** 可能弹 **"请关闭相机然后重新打开"** → **照做重启**（不是失败）。
3. 全程满电、不断电、不开卡仓。

### Step 4 · 只读核对（唯一可信判据）

拔电池 ≥10 秒 → 不插卡进 service mode → `py out/incident-2026-12-11/diag_hook.py`。

| 地址 | 期望 |
|---|---|
| `0x8407D030` | `21 f6 e6 ff` |
| `0x8407CF9A` | `40 f1 55 fa`（**必须官方**） |
| `0x84758000` | 全 `FF` |
| `0x83F79020` | `3c f2 cc fe` |
| `0x83F7905E` | `02 f0 99 ff` |
| `0x83F60000` | `51 01 54 01` |
| `0x03E9F000` | `7f b5 88 b0 21 4c 22 4e…` |
| `0x84622BAA` | `54 57 29 2f…`（官方公钥） |

**任一项不符 → 停止，不要放载荷。**

### Step 5 · 放开发卡包

1. 删卡根 `GX9__V15.bin`。
2. 拷入 `out/card-n12-lut-cjk-2026-12-11/` 5 件套：

| 文件 | sha256 |
|---|---|
| `GX9LDR.BIN` | `88bac8f7…` |
| `NOVALANG.BIN` | `2a81ba20…`（w300 中文） |
| `NOVALUTS.BIN` | `b80f55fa…`（GR-HI） |
| `NOVAHOLD.CFG` | `6b2cf5c8…`（`PERSIST=1`/`LUTAPPLY=2`/`LUTKEEP=1`/`SWALLOW=3`） |
| `NOVAUI.CFG` | `66597508…` |

3. 拔电池 ≥10 秒（清 `PERSIST`/`LUTKEEP` 残留）。

### Step 6 · 上机验证

1. P/取景插卡 → **拍照一张**（`0x8407D030` 只在媒体 type 0/2 触发）→ 等 3–10 秒 → 菜单。
2. 验证：

```
gxld=0x38C04    ← 载荷读入
composed=1      ← 菜单合成
persist=1 keyhook=0 kh_n>0 reopen>=1
lutapply=2 lutkeep=1 lutsel=1 apcalls>0 apwrite>0 apwflags=7
```

界面：`←/→` 翻页、`↑/↓` 选行、`MENU/SET` 编辑；LUT 页选 GR-HI → `Fn2` 退出 → 取景黑白；
长按 `AF/AE` 0.8 s → 菜单回来。

3. 收工：退出菜单 → 拔电池 ≥10 秒（清常驻钩子）。

---

## 3. 已知限制

- **触发要拍照**：`0x8407D030` 是媒体 type 0/2 落点；"插卡即出"没有安全落点（见事故复盘）。
- **flash 公钥仍是官方**：以后每次刷项目签名包都要重做 Step 2（写项目公钥）。
- **`PERSIST=1`/`LUTKEEP=1` 是测试模式**：钩子活过 `entry()`，换卡前必须拔电池 ≥10 s。
- **不要碰**：`0x8407CF9A`（事故）、`0x83F79020`（恢复入口首条 bl）。

---

## 4. 出问题怎么办

| 现象 | 处理 |
|---|---|
| 插卡崩、拔卡正常 | 坏 hook 在 flash → 走 [`../rescue/README.md`](rescue-legacy.md) 决策树 |
| 更新卡 30% 不动 | 公钥没写进 RAM → 重做 Step 2，不关机拔线 |
| 25% 弹"请关闭相机" | 重启提示 → 照做，然后只读核对 |
| 菜单不出 | 先拍照；再看 `NOVAHOLD.LOG` 是否有 `gxld=/composed=` |
