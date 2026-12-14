# p1-touch · `code_patch` 移植与槽位所有权补丁（研究）

> 状态：**历史/参考**。这是"直接打代码补丁"那一路的早期原型，产品线现在走卡载荷。

| 文件 | 是什么 |
|---|---|
| `code_patch.c` / `code_patch.h` / `code_patch_test.c` | 跨核代码补丁助手（IRQ 锁 + I-cache 同步）的原型 |
| `navanav-slot-ownership.patch` | loader 槽位所有权判定的补丁 |
| `stubt.S` / `stubt.bin` | 早期 touch/槽位 stub 及其字节 |

结论沉淀在 [`../docs/analysis/GX9-总纲.md`](../archive/docs/analysis/GX9-总纲.md) 与
[`../out/analysis-route-review-2026-12-09.md`](../archive/out/analysis-route-review-2026-12-09.md)。
