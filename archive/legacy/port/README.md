# port · 自制载荷源码（我们这侧）

> 状态：**现行参考**。这里是**我们自己的**小载荷/实验代码；产品线的菜单载荷源码**不在这里**
> （在兄弟工作树 `<兄弟工作树>/port/gx9/navv4/`，见 [`../docs/PROJECT-MAP.md`](../../../docs/project-map.md)）。

| 文件 | 是什么 |
|---|---|
| `gx9_loader_blob.s` / `gx9_min_loader.c` | 卡加载点 stub（152 B）与最小 loader |
| `gx9_plat.c` / `gx9_plat.h` | 平台层（fs / tick / dmem 访问），载荷共用 |
| `gx9_lut.h` | 3D LUT section 的布局与打包（派生自上游 NOVA，见 [`../NOTICE`](../../../NOTICE)） |
| `gx9_cube.c` | `.cube` → NOVA LUT 的转换 |
| `gx9_ip_trampoline.s` / `gx9_swapprobe.c` | IP/交换路径的探针与跳板（研究用） |
| `gx9_gate_trace.c` | 更新/签名门闸追踪 |
| `*.ld` | 各实验载荷的链接脚本 |

构建/验证入口在 [`../tools/`](../../../tools)；构建前的气象与产物约定见 [`../README.md`](../../../README.md)
§5「快速开始」与 §5.1「构建卡载荷」。
