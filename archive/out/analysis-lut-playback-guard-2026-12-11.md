# LUT 回放门控（2026-12-11）：回放预览不再套用实时 LUT

> **状态：已上机验证（2026-12-11 晚）**。载荷 `d0b69c04…`（231,348 B）。
> 取景有 LUT、回放预览恢复原色；日志 `apfix=92` 证明门控路径生效。

---

## 1. 现象

打开实时 LUT（GR-HI）后进入回放模式，**未套 LUT 的照片预览也被套上 LUT**；
在 NOVA 里把 LUT 选 Off 后恢复正常。

## 2. 诊断（两次对照运行，不改代码）

用现有日志字段 `apcalls / apbl / apbw / apu0 / apu1 / apsec` 做 A/B 对比：

| 字段 | A 纯取景 10 s | B 取景 + 回放 10 s | 差值 |
|---|---|---|---|
| `apcalls` | 586 | 956 | +370 |
| `apbl`（dispatcher `0x0403F322`） | 584 | 934 | +350 |
| **`apbw`（固定图像 `0x0403E07A`）** | **2** | **22** | **+20** |
| `apu0` | 583 | 947 | +364 |
| `apu1` | 3 | 9 | +6 |
| `apsec` | `0x0738E50C`（slot 0） | `0x0739AB54`（slot 6） | 不同 |

**结论**：回放预览走 **`0x0403E07A`（alternate fixed image）** 这条 apply 路径，
与取景的 `0x0403F322`（dispatcher）是两条不同调用。之前 `nav_lut_apply_write()`
对所有调用者无差别写 `mode=7`，所以回放也被套 LUT。

日志文件：`out/card-lut-playback-probe-2026-12-11/run-A-live-only.NOVAHOLD.LOG`
与 `run-B-live-playback.NOVAHOLD.LOG`（本地，不入库）。

## 3. 修法

在 `nav_lut_apply_probe()` 里按调用者 LR 分流（`lrc = lr & ~1`）：

```c
if (g_apply_write) {
    if (lrc == 0x0403E07Au || lrc == 0x8403E07Au) {
        /* 固定图像 = 回放/自动回看预览：把该 image 的 section 恢复原厂 */
        sec[0x04u] = 0u;                              /* flags  */
        *(volatile u16 *)(sec + 0x06u) = 0u;          /* value  */
        *(volatile u32 *)(sec + LUT_MODE_OFF) = 0u;   /* mode 0 */
        dcache_clean(sec, 0xC20u);
        g_apply_fixed++;
    } else {
        nav_lut_apply_write(sec);                     /* 取景/拍照：正常写 LUT */
    }
}
```

要点：

- **不新增局部变量**：apply hook 的栈很小（2026-12-11 一次诊断载荷在此处加局部变量导致菜单卡死）；
- 只清 `flags/value/mode`，**不写 `sec+0x000`**（firmware 已在那里放 unit 0/1）；
- 写后 `dcache_clean(sec, 0xC20)`；
- 新增日志字段 `apfix=` 记录固定图像路径的调用次数。

## 4. 上机结果

| 项 | 结果 |
|---|---|
| 取景 LUT | ✅ 正常（`apbl` 路径照常写 `mode=7`） |
| 回放预览 | ✅ **恢复原色，不再套 LUT** |
| 菜单 / 触发 | ✅ 正常（插卡即出菜单，本轮已确认） |
| 日志 | `apcalls=1645 apbl=1553 apbw=92 apfix=92 apu0=1633 apu1=12` |
| 用户判定 | ✅ 符合预期，可正常拍摄写卡 |

## 5. 限制与未验证

- **拍照 JPEG 直出**：本轮未单独在电脑上核对新拍 JPEG 是否仍带 LUT；
  若发现直出也丢 LUT，说明静态路径同样经过固定图像，需要再加“拍照 vs 回放”的二级判别。
- **`apbw` 在纯取景也会出现 2 次**：这两次会临时清空固定图像 section，但下一帧
  dispatcher 路径会写回，实测无可感知影响。
- **回放中的触摸/缩放等子模式**未逐一验证。

## 6. 相关提交

**仓库关系**：本项目远端是 `FuchaZ/gx9-nova-lab`（本文所在仓库）。
`gx9-nova-menu` 是**兄弟工作树**（本地 `<兄弟工作树>`，上游
`angelevil-code/gx9-nova-menu`），**不是本项目的远端，也不从本项目推送**；
本仓库只提交文档与分析，源码提交留在兄弟工作树。

| 位置 | 提交 | 内容 |
|---|---|---|
| 兄弟工作树 `gx9-nova-menu`（本地） | `611587e` | 固定图像路径清空 section（本修法） |
| 兄弟工作树 `gx9-nova-menu`（本地） | `59e0db1` | 字体字重固定 300 |
| 兄弟工作树 `gx9-nova-menu`（本地） | `9cb667e` | LUT 页 help 打包进 F_SM（修 `?` 缺字） |
| 兄弟工作树 `gx9-nova-menu`（本地） | `6a5020e` | F_SM ink 阈值随字符集调整 |

## 7. 卡包

`out/card-lut-playback-guard-2026-12-11/`（本地，`out/card-*` 不入库）：

| 文件 | sha256 |
|---|---|
| `GX9LDR.BIN` | `d0b69c0477fb668cee9296d086339cd00ed9b4c6c4d956e9f2b0f47108929d5c` |
| `NOVALANG.BIN` | `adbf9eac8094db94986c536ba62bcb2896c865176c5201d9215a31b1fc4c520e` |
