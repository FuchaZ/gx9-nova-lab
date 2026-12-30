# archive/legacy · 旧 navv 路线源码与早期研究脚本

> 状态：**历史归档**（2026-12-16 从仓库根迁入）。旧 navv 自研载荷路线已于 2026-12-15
> 迁移到 `nova-gx9` 基座后停止开发；这里只作历史、回归与对比参考。
> 现行代码在 `feat/custom-lut-only` 分支的 `gx9-studio/`，构建见
> [`../../docs/operations/build.md`](../../docs/operations/build.md)。

## 目录

| 目录/文件 | 内容 |
|---|---|
| [`port/`](port/README.md) | 旧 navv 载荷源码（`gx9/navv4/` 为旧基线，`navv2/3/novahold/...` 为只读输入与回归；`gx9_*.c/.h/.ld` 为早期 loader/平台层原型） |
| [`patches/`](patches/README.md) | 旧 navv 路线相对参考实现 `angelevil-code/gx9-nova-menu` 的补丁集（`gx9-nova-menu/0001..`） |
| [`p1-touch/`](p1-touch/README.md) | 跨核代码补丁/槽位所有权早期原型 |
| [`p2/`](p2/README.md) | `keyswallow` 触摸探针 |
| [`tools/`](tools/) | 早期研究脚本：`gx9_analyze.py`（固件静态分析/地址表复验）、`gx9_probe.py`（相机 API 探测）、`gx9_recovery_probe.py`（更新/恢复通道逆向） |

## 使用说明

- 这些脚本/构建假设的默认 `out/` 路径已修正为仓库根下的 `out/`
  （`Path(__file__).resolve().parents[3] / "out"`），从仓库根运行即可，例如：
  `python archive/legacy/tools/gx9_analyze.py verify`。
- 历史文档中若出现旧路径 `port/...`、`patches/...`、`p1-touch/...`、`p2/...` 或
  `gx9_analyze.py`，对应的当前位置为 `archive/legacy/...`。
- 现行工具链（`tools/`）中引用了旧源码的脚本已同步更新路径。
