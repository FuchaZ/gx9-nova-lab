# navv10 整合调研：能力、三卡测试、合并与 navv11 移植（2026-12-09）

> 只读调研；未构建、未改卡。`origin/main` = `f78a2ad`（navv10）。
> **结论**：navv10 是已发布但**从未上真机**的产品线；测试不需要重建，直接用 `artifacts/`；
> 要把 LUT 带进 navv10 应新建 `navv11`（navv10 + LUT apply），不要改 navv10 本体。

---

## 1. navv10 状态

| 项 | 值 |
|---|---|
| 产物 | `artifacts/GX9LDR_NAVV10.BIN` **221,448 B / `8a390f051856c0ca82fc583b0532cc0a27e05126c04f9e4ab68fce185cb8f9ba`** |
| 语言包 | `artifacts/NOVALANG_NAVV9.BIN` 75,008 B / `7a5365dd…fc1f`（navv10 与 navv9 相同） |
| 页/行 | 9 页 + Camera 页；页 0 32 行，24 行真读（22 REAL + 2 GATE），22 行真写 |
| 新机制 | 页 0 走固件自己的 level-2 commit `p_call(0x04270043)` + 回读；SMP 跨核发布；选择性静音 `MUTEKEY=2`；`GX9S` 40 B 尾 + CRC32 自校验 |
| 真机 | **从未上真机**；24 读/22 写、level-1、SMP、OSDOFF、MUTEKEY 都只有离线证据；3 行（`0x1A` ISO Limit、`0x36` Shading Comp.、`0x07` Stabilizer）离线证不了写 |
| 构建 | 公共仓库缺 `repo/`、`out/`、链接脚本、`tools/env.sh`；**测试不需要重建**，用 artifacts 组卡即可 |

---

## 2. 三卡 + USB 测试计划（同一张 SD 卡依次替换）

| 顺序 | 卡包 | 测什么 | 判据 |
|---|---|---|---|
| 1 | `GX9卡-探针v3-安全` | 机器干净：四个补丁站点、My Menu 全空、页 0 行表 | `presitcode=...:0,...:0` 四个 0；`mylist=FFFF…`；`mybuild ok=1` |
| 2 | `GX9卡-设置读取` | 固件 level-0 读通道、页 0 行表形状 | `rdsum n=3 level1=3 valnz=0 ok=3`；`row i=0 id=000C…`；无 `l2write` |
| 3 | `GX9卡-navv10-真读写` | 页 0 真读 24 / 真写 22 + level-1 + 9 页 + 静音/OSDOFF/SMP | `real=1`、`p0rd n=24`、`p0wr … ok=1`、屏幕 3:2、相机自己的菜单也变 3:2 |
| 备选 | `GX9卡-navv10-对照`（`REAL=0`） | 隔离页 10/写/level-1 异常 | 与 navv9 逐字节等价 |

- 换包：正常电源关机即可清 RAM 钩子；只有探针 `presitcode=1` 或黑屏/卡死才拔电池 ≥10 s（15 s 更稳）。
- **一次 USB**：普通 PTP 的 `gphoto2 --list-all-config`，约 10 分钟，默认只读；**不是 service mode**。

---

## 3. f2b 与 origin/main 的合并

| 项 | 值 |
|---|---|
| merge-base | `18e93af` |
| 我方 | `f2b-lut-apply-hook`（20 个独有提交） |
| 上游 | `origin/main`（16 个独有提交） |
| 冲突 | 3 个文件：`navv4/navanav.c`（2 处语义）、`check_navv4.py`（hunk 数）、`v4-edits.patch`（16 块生成物） |
| LUT 文件 | `nav_lut*.c`、tramp、`smp_cache.*` 在 origin/main 不存在，**零冲突** |
| 策略 | integration 分支 `--no-ff` merge；`navanav.c` 同时保留 `st.done` 与 `st.away`、两段日志；`v4-edits.patch` 用 difflib 重新生成；更新 check pins/README；修 `build_navv4_local.sh` 的 novahold 回归 |
| 边界 | 这次 merge 只保住 navv4 的 LUT，**不会把 LUT 带进 navv10** |

---

## 4. navv11：navv10 + LUT apply

- 新建 worktree `<菜单源码树>-navv11`，分支 `feat/navv11-lut-apply`，
  目录 `port/gx9/navv11/`；不改 navv10 本体（它被 `test_navv10_guard.py` 和 README 钉死）。
- 关键适配：
  - 用 navv10 的 `gx9_code_write*` / `smp_sync`，不要链接 `smp_cache.S`（符号冲突）；
  - 中继 `0x04758010`（距 `0x0403E990` 7.44 MB，B.W 可达）；入口 b.w 编码 `0xB33EF319`；
  - 不移植 builder / lookup / swap 直写槽；
  - 不改 navv10 哈希钉死的 `sites.h` / `nav_pages_v8.c` / 语言包；
  - `log[2300]→4096`、`cfgbuf[512]→1024`；LUT 日志按需输出（LUT 关闭时与 navv10 逐字节等价）；
  - 释放只恢复本 build 写下的精确 site word；`LUTKEEP` 默认 0。
- 顺序：navv10 基线 466 断言 PASS → navv11 纯拷贝 `cmp` 相同 → 只读 LUT（`LUTAPPLY=1`）
  → 写 LUT（`LUTAPPLY=2`）→ 页 0 集成。

---

## 5. 2B3b 结果更正

- 2026-12-09 21:30 的 2B3b 测试：`when=install verdict=REFUSE why=0x16 cfg=25`，但
  `apst=0`、`apsel=3`、`luton=1`。
- 安装顺序是先装 apply 钩子、后做像素守卫；守卫失败只撤菜单钩子，`LUTKEEP=1` 跳过
  `nav_lut_apply_release()`，所以 **apply 钩子留在 RAM 继续写**。
- `apst=0` 证明安装时站点是原字（F2B2 残留会返回 `-1`）；`PANA4261`（21:30:11）木桌蓝、
  `PANA4260`（19:35，F2B3 无钩）橙，同机同 EXIF——蓝是 2B3b 自己的钩子写的。
- 结论：**2B3b 的 LUT 功能成功；菜单没弹是 why=0x16 守卫**。蓝是因为 NOVALUTS 表的
  Cb/Cr bug（见 `analysis-lut-cbcr-swap-2026-12-09.md`），不是钩子。
- 下次干净测试：拔电池 ≥10 s → 普通卡拍木桌基线（应橙）→ 优先 playback 插卡；
  P/取景则用明亮有纹理场景 + `SETTLE=12000–15000`。

---

## 6. 下一步

1. 修 Cb/Cr、重生成 `NOVALUTS.BIN`（离线，见 `analysis-lut-cbcr-swap-2026-12-09.md`）。
2. navv10 三卡真机验证（不需重建）。
3. 合并 f2b + origin/main（navv4 LUT 保住）。
4. 建 navv11、按 5 步移植 LUT。
5. 页 0 的 3 行写不进 / level-1 交接 / `0x16` 守卫，按真机结果再修。
