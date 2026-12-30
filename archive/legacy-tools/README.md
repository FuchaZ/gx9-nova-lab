# legacy-tools · 已归档的旧版工具

> 状态：**已归档（2026-12-23）**。当前推荐安装工具是
> [`../../gx9-win/`](../../gx9-win/README.md)（Windows）与 [`../../gx9-mac/`](../../gx9-mac/README.md)（macOS，1.5.0 重做版），
> 均支持 NOVA Lite / NOVA Max 双路线、本地目录/在线 Release 动态更新、引导固件下载、恢复原厂与致谢。
> 这里仅保留旧版工具源码与历史构建，**不要再用它们作为新安装流程的入口**。

| 目录 | 旧用途 | 取代原因 / 当前替代 |
|---|---|---|
| `gx9-tool/` | 旧版 Python/tkinter 实验工具（GUI + CLI） | 已被 `gx9-win/` 取代；保留作历史参考 |
| `gx9-mac.zip` | 旧 macOS 应用打包（v1.3.1，S5L 烘焙 / 旧载荷） | 源码已重做为 `../../gx9-mac/` v1.5.0 并取回顶层；旧 zip 仅作历史保留（本地保留，未入库） |
| `lut-tool/` | 旧 LUT 转换工具（`.cube/.vlt` → S5L） | 固件已支持机内 `.cube` 转换与直接读取，不再需要 |
| `share-lut-bake/` | 分享包旧「LUT 烘焙工具」（`bake_s5l_gx9.py` + 说明） | v15.4（Lite）/v15.3（Max）固件直接读取 `LUTS/*.cube`，2026-12-23 从分享包移入归档 |

当前工具与文档入口：

- 根目录 [`../../README.md`](../../README.md)
- 文档索引 [`../../docs/README.md`](../../docs/README.md)
- 当前状态 [`../../docs/status.md`](../../docs/status.md)
