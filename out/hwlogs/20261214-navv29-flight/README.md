# 2026-12-14 晚 · navv29 上机：冷启动即可唤起 ✅ / Wi-Fi 连接仍重启 ❌

卡上 `GX9LDR.BIN` = navv29 `9bac30be…`（259,008 B）；`NOVAHOLD.CFG` = 189 B
（`QUIET=1 SETTLE=1000 PERSIST=1 KEYFILTER=1 MUTE_MASK=0xFFFFFFFF PIXGUARD=1 OSDOFF=0
LUTAPPLY=2 LUTKEEP=1 FLOAT=1 FTARGET=1 FGLASS=148 FKEY_PREV=0x40 FKEY_NEXT=0x20 WAKEKEY=0x400
AFLHOLD=600`，16 键）；`GX9BOOT.RUN` = 64 B。

| 文件 | 内容 |
|---|---|
| `NOVAHOLD.LOG` | **4,537 B**，`NOVA-GX9 NOVANAV-ACTIVATE v2 … when=install verdict=QUIET-READY …`（entry 日志） |
| `NOVAHOLD.CFG` | 189 B（16 键，与写卡前一致） |
| `GX9BOOT.RUN` | 64 B |

日志读数（节选）：`cfg=16 cfgfile=1 cfgover=0 … fuse=1 boot=9 fail=0 stage=2 refuse=-`、
`bprev=0 btries=1`、`keyhook=0 kh_n=3 quiet=1`、`luton=1 lutsel=5 lutn=12 lutld=0 luterr=0
lutkeep=1`、`lutapply=2 lutflags=7 lutstr=10 apcalls=1 apwrite=1 apwmode=7 apwflags=7`、
`fl=1 fp=0 ftgt=1 fblend=1 falpha=128 fglass=148 fwait=1 fframes=0 fpx=0`、
`reopen=0 reopenf=0 rwd=0`、`fl=1 … fhook=0`、`pkh_n=2611 pdone=1`。

## 判读

- **冷启动即可唤起（O16 闭环）**：entry 完整执行，`verdict=QUIET-READY`：`keyhook=0`（常驻按键钩
  装上）、`quiet=1`、`luton=1 lutsel=5 lutapply=2 apwrite=1`（LUT 生效）、`fl=1 ftgt=1`（浮窗）。
  navv29 的 trailer 重读救回了冷启动首读（本轮没有 `when=badseal`）；操作者确认冷启动后长按
  AF/AE 即可唤出 LUT 浮窗与菜单 → **O16 修复在真机确认**。
- **Wi-Fi 连接依旧重启（O18 未闭环）**：操作者确认手机点 Wi-Fi 连接后相机重启。日志停在
  `when=install`（`reopen=0 fframes=0`）→ 还没走到 `log_final`（`when=final`）就复位：重启发生在
  菜单关闭写 final 日志之前（菜单开着 / 唤回尚未释放时）。
- `bprev=0 btries=1`：RAM 是凉的（拔电池冷启动），本趟 loader 只命中 1 次（即 entry 那一次）。
- 与 navv28b badseal 趟（payload 根本没运行、Wi-Fi 仍重启）合并看：**O18 与 entry 主体 / 常驻钩子
  无关**。剩余嫌疑：loader 在每次媒体写卡事件上的 `fs_read` 1 MiB（`0x0407D030` → `0x03E9F000`）、
  刷入的 1.54 固件本身、相机 Wi-Fi 栈。
- **下一趟：navv30 `LDRONCE=1`** —— entry 成功后把 `0x0407D030` 恢复 stock `bl 0x0407C8EE`
  （`0xFC5DF7FF`）：媒体回调不再走 loader（无 1 MiB 读、无 entry 调用），载荷仍 RAM 常驻。
  日志 `ldrdis=`：0 未尝试 / 1 已恢复并回读 / 2 回读失败 / 3 已是 stock / 4 不是我们的字。
  仍重启 → 与 loader 无关（固件 / Wi-Fi 栈，配脱载荷对照 `GX9LDR.BIN` 改名 + 拔电池）；不重启 →
  loader 的媒体事件回调是本因。
