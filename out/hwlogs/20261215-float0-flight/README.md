# 2026-12-15 · FLOAT=0 趟（navv34b `1d7b2e50…` + CFG `FLOAT=0`）—— 仍重启；`NOVAHOLD.LOG` 0 字节

卡：`GX9LDR.BIN` = navv34b `1d7b2e50862b8a8d…`（261,420 B，未动）；`NOVAHOLD.CFG` 189 B
（`QUIET=1 … LUTAPPLY=2 LUTKEEP=1` + **`FLOAT=0`**、`FTARGET=1`）；LUT 全套 + `NOVALANG.BIN`。

| 文件 | 内容 |
|---|---|
| `NOVAHOLD.LOG` | **0 字节**（sha256 `e3b0c442…` 空文件；相机写，mtime 1970） |
| `NOVAHOLD.CFG` | 189 B（`FLOAT=0`） |

## 判读（操作者：仍重启）

- 此前 `FLOAT=1` 的每一趟 `NOVAHOLD.LOG` 都是 4871 B（`when=install verdict=QUIET-READY`）。
  这趟是 **0 字节**：`p_file_write(LOG_PATH, …)` 的 `fs_open(…,1,1)`（截断）成功、`fs_write`
  没写完 → **重启点落在 entry 的某次写 LOG 中途**。这是 FLOAT 开关带来的死点变化。
- entry 里写 `LOG_PATH` 的点只有三处：stage4 后的 `when=boot-lut`、stage5 后的 `when=boot-key`、
  quiet 分支的 `log_entry()`（整份 4871 B）。
- 结论：**`FLOAT=0` 仍重启，且不修好** → 8 次浮窗预读不是唯一触发；去掉后死点提前到写卡途中
  （时序变化）。`FLOAT` 这条线确认“有影响但不是解”。

## 下一步：navv34c（`a62f35e9…`，261,468 B，已写卡，`FLOAT=0` 保持）

navv34b + `dbg_stage()`：每个 stage 点把 1 字节 `'1'..'6'` 覆盖写到卡上 `a:\NOVADBG.TXT`
（entry 自己的 `p_file_write`，非钩子上下文；掉电保留）。飞一趟读该文件 = 死前到达的最后 stage：

| `NOVADBG.TXT` 内容 | 死点 |
|---|---|
| `'4'` | stage4 后（LUT load/install 后、写 `when=boot-lut` 附近） |
| `'5'` | stage5 后（keyhook 安装后、写 `when=boot-key` 附近） |
| `'6'` | quiet 分支 `log_entry()` 之后（写完整日志后 / `return V_QUIET` 前） |
| `'1'..'3'` | 更早（init_mem / cfg_load / float-FDL 预读 后） |
