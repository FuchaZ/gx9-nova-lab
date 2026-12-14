# 2026-12-14 晚 · navv28b 第二趟：cold boot `when=badseal v=1`（trailer 不在内存）

卡上 `GX9LDR.BIN` = navv28b `3f280ed2…`（258,996 B，**文件完好**，sha256 与 `out/GX9LDR_NAVV4.BIN`
一致、trailer 40 B 完好）；`NOVAHOLD.CFG` = 189 B（`LUTAPPLY=2 LUTKEEP=1`，本轮刚恢复 LUT）。

| 文件 | 内容 |
|---|---|
| `NOVAHOLD.LOG` | **50 B**：`NOVA-GX9 when=badseal v=1 av=258996 sz=258956 t=1` |
| `NOVAHOLD.CFG` | 189 B（LUT 已恢复版） |
| `GX9BOOT.RUN` | 64 B `GX9F boot=8 fail=0 stage=2`（未变） |

## 判读

- **冷启动唤不起的直接原因抓到了**：本轮 entry 走到 `payload_verify()` 返回 **1 = PV_NO_TRAILER**
  （`when=badseal v=1`），entry 写了这行就 `return 0`（原厂路径）→ **payload 没有运行**（无 keyhook）→ 唤不起。
  - `av=258996` = loader 读到的字节数 = 文件全长（`sz 258956 + 40`）；
  - `sz=258956` = GXLD size word（正确）；
  - `t=1` = 本次上电的第一次 loader 命中（`loader_status.tries` 从 0 起 → 冷启动/清过 RAM）。
  - 若内存完好，`base + sz` 处 4 字节应是 `"GX9S"`（文件里确实是）；`pv_get32(base, hdr)` 不符
    → **冷启动第一次读之后，trailer 40 字节不在 RAM 镜像里**（文件本身没坏）。
- **这就是 O16**：旧代码里 `payload_verify()` 失败是**静默 `return 0`**（`when=badseal` 是 navv28 才加的
  诊断），所以历史上「首次插卡冷启动无法唤起，热重启后才行」完全看不见原因。
- **“依旧重启”这一点很关键**：payload 本轮没有运行（verify 失败、什么钩子都没装），若此时连 Wi-Fi
  仍复位 → **Wi-Fi 复位与 entry 主体 / 常驻钩子无关**（只剩：loader 自身的 `fs_read` 1 MiB、
  刷的固件本身、或相机 Wi-Fi 栈）。下一轮用「脱载荷对照」（`GX9LDR.BIN` 改名 + 拔电池 ≥10 s →
  冷启动 → 连 Wi-Fi）可以一刀切开 loader 与相机/固件。

## navv29 修复（本轮实现）

`entry()` 在 `vrc == PV_NO_TRAILER && avail == gx[1] + 40`（正好是“文件全长读到了、trailer 不在”的
形状）时，用 `p_file_read("a:\\GX9LDR.BIN", gx, 0x100000)` **重读一次镜像并重新 verify**；CRC 仍要
通过整张镜像，所以只可能救“文件确实完好”的情况。过不了才照旧写 `when=badseal` 并 return 0。
`test_navv4_gate.py` 新增 **G7**：抹掉内存 trailer → 无卡文件时 control 写 `badseal v=1`；
卡文件在场时重读救回、走完整 quiet entry。
