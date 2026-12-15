# 2026-12-15 · navv35 趟（VMA `0x04759000` + `FLOAT=1`）—— 仍重启；`NOVADBG='4'`、LOG 0 字节

卡：`GX9LDR.BIN` = navv35 `8b25153978fd86ea…`（261,468 B；= navv34c + body VMA 移到 `0x04759000`）；
`NOVAHOLD.CFG` 189 B（`QUIET=1 … LUTAPPLY=2 LUTKEEP=1` + `FLOAT=1`）；LUT 全套 + `NOVALANG.BIN`。

| 文件 | 内容 |
|---|---|
| `NOVADBG.TXT` | 1 B = **`4`**（sha256 `4b227777…`） |
| `NOVAHOLD.LOG` | **0 字节**（sha256 `e3b0c442…` 空文件） |
| `NOVAHOLD.CFG` | 189 B（`FLOAT=1`） |

## 判读（操作者：仍重启）

- `NOVADBG='4'` → 过了 stage4（LUT load/install）后、stage5（keyhook install）前被重启。
  `NOVAHOLD.LOG` 0 字节 → 正好死在该窗口里写 LOG 的那次 `p_file_write(LOG_PATH,
  "NOVA-GX9 when=boot-lut\n", 23)`（stage4 poke / `dbg_stage(4)` 之后紧接的那次）。
- **VMA `0x04770000 → 0x04759000` 不修好**（地址段假说排除/削弱）。对比此前 VMA `0x04770000` +
  `FLOAT=1` 的 navv34b 趟（走到 stage6、日志 4871 B）：死点随趟变化 → 仍是**异步重启/时序竞态**。
- 累积证据：`FLOAT=0`（排除浮窗预读）、VMA 移位（排除地址段）、`LUTAPPLY=0`（排除 apply 写）都仍重启；
  无 LUT 文件 + 任意 VMA 都正常；navv29（不自搬运）+ 同卡正常 → 与“自搬运 ⇒ entry 在启动关键窗口里
  更慢/更久（读 LUT 全套）⇒ 撞上异步重启/超时”类假说一致，但未验证。

## 下一步

待用户选择：回退 navv29 可用基线 / 一次便宜的“最短 entry”CFG 验证（`FLOAT=0+LUTAPPLY=0+LUTSEL=0`）/
最后一项大改（还原 BSS 压缩）/ 暂停 O19 转 luminol 其它部分。
