# LUT flags A/B：`0x07` vs `0x05`（纯 luma 负片）

> **目的**：验证上游 spec 的结论——`sec+0x04` 的 bit1 是否真的控制"Y 通道是否过 LUT"。
> 判据是**电脑上看到的 JPEG**，不是屏幕观感。
> 依据：`docs/CAPTURE-LUT-SPEC.md` §3（novax9，2026-12-11）。

---

## 1. 表是什么

`NOVALUTS.BIN`（2,220 B，单表，name `LUMA-NEG`，group 11）：

| 通道 | 映射 |
|---|---|
| Y | **反转**（黑→白、白→黑） |
| Cb / Cr | **恒等**（不变） |

因为色度恒等，两种 flags 的结果应当截然不同：

| `LUTFLAGS` | 预期 |
|---|---|
| `0x07`（Y+Cb+Cr 全过） | JPEG 是**负片**（亮暗反转，颜色不变） |
| `0x05`（只过 Cb/Cr，丢 Y） | JPEG **与不开 LUT 一样**（色度恒等 = 无变化） |

这就是 spec 说的"决定性 A/B"：一个不可能看错的变化。

## 2. 文件

| 文件 | 大小 | 说明 |
|---|---:|---|
| `NOVALUTS.BIN` | 2,220 B | 单表 `LUMA-NEG`，group 11，`(iy*9+icb)*9+icr`，字节 `[Y, Cr, Cb]` |

生成工具：`tools/make_luma_neg_lut.py`（可复跑，自校验黑/白/中灰/色度四角）。

## 3. 上机步骤

### 3.0 准备

1. 卡根备份现有 `NOVALUTS.BIN`（当前是 GR-HI，`b80f55fa…`），改名 `NOVALUTS.GRHI.BAK`。
2. 把本目录的 `NOVALUTS.BIN` 复制到卡根。
3. `NOVAHOLD.CFG` 确认这几行存在（当前 CFG 已有）：
   ```
   LUT=0
   LUTSEL=1
   LUTIDX=0
   LUTKEEP=1
   LUTAPPLY=2
   ```

### 3.1 Run A：`LUTFLAGS=0x07`

1. 在 `NOVAHOLD.CFG` 里加/改：`LUTFLAGS=0x07`
2. 相机 P 档，插卡，**拍照一张**（`0x8407D030` 落点需要媒体 type 0/2）。
3. 等菜单出现（约 3–10 s），确认 LUT 选中 `LUMA-NEG`（`LUTSEL=1 LUTIDX=0`）。
4. 对**同一场景**（有明暗层次的静物）拍一张 JPEG。
5. 关机，拔卡，把 JPEG 拷到电脑。

**判据 A**：电脑上的 JPEG 是负片（白墙变黑、黑物体变白）。

### 3.2 Run B：`LUTFLAGS=0x05`

1. 卡插回电脑，把 CFG 改成 `LUTFLAGS=0x05`。
2. 插卡、拍照（同场景、同构图）。
3. 拷 JPEG 到电脑。

**判据 B**：JPEG 恢复正常（与不开 LUT 基本一致）。

### 3.3 结论表

| Run A (`0x07`) | Run B (`0x05`) | 结论 |
|---|---|---|
| 负片 | 正常 | ✅ spec 成立：bit1 = Y through LUT |
| 负片 | 负片 | ❌ `0x05` 在 GX9 上不丢 Y（版本差异），把数据发回上游 |
| 正常 | 正常 | ❌ LUT 根本没生效（先查 `apwrite/apwflags` 日志） |

## 4. 要留的日志

每次拍照后，卡根会有 `NOVAHOLD.LOG`。把两次的日志都留下（改名 `run-A-0x07.LOG` /
`run-B-0x05.LOG`），关键字段：

| 字段 | 期望 |
|---|---|
| `lutflags=` | 本次 CFG 的值（7 / 5） |
| `apwrite=` / `apwflags=` | `apwflags` 应等于 `lutflags` |
| `apcalls=` | 远大于 0 |
| `apfix=` | 回放路径计数（本次不关心） |

## 5. 回滚

把 `NOVALUTS.GRHI.BAK` 改回 `NOVALUTS.BIN`，CFG 删掉 `LUTFLAGS` 行（默认 0x07）即可。
本 A/B **不写 flash、不写 EEPROM**。
