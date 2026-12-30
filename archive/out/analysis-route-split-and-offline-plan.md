# 路线对照与离线研究计划（2026-12-08）

> **文档状态：历史（2026-12-08）**。文中的“对方/我们”分工与 LUT 优先级已被
> [`analysis-route-review-2026-12-09.md`](analysis-route-review-2026-12-09.md) 重排；
> 保留本文用于追溯当时的路线判断。
>
> 背景：一位未公开的 GX9 NOVA 移植作者（小红书）展示了真机进展：载荷从卡上跑起来、冻结交换（接管显示）、
> 画 NOVA 页面（中文、864×480）、按键选行、热插拔 1 分钟/轮、`verify_all.sh` 15 道门禁。
> 他目前**没有公开 GitHub**，走的是**热插拔**路线，和本项目“刷入式 + 安装/恢复底座”不同。
> 他答应 2026-12-09 早上回复。
>
> 本文只记录：① 对方项目与 `hoangphi01/GX9-nova` 的区分；② 两条路线怎么互补；
> ③ 我们这条路**不需要真机、且与对方不重叠**的离线工作清单。

---

## 0. 一句话

**对方解决“运行/迭代层”，我们解决“安装/恢复层”。** 两条路可以合流成
“一次刷底座 + 之后 SD 插件热插拔 + 显示接管”，不需要二选一。

---

## 1. 对方项目不是 `hoangphi01/GX9-nova` 的公开 main

判断依据（可复现）：

| # | 证据 | 结论 |
|---|---|---|
| 1 | `hoangphi01/GX9-nova` 公开仓库 501 个文件里，`verify_all`、`idxflips`、`864`、`oracle`、`redraw`、`keys=`、`compositor`、`osd`、`present` **全部 0 命中**；`verify_all.sh` 在根目录和 `developer/gx9/` 下都是 404；只有 `main` 一个分支 | 截图指纹不在公开仓库 |
| 2 | GX9-nova 的 `GX9-MVP.md` 明确写：`Key-scan hook`、`UI present/compositor`、`custom NOVA OSD menu` 都 **defer 到 v2**；MVP 走**原生 Photo Style / Quick Menu**，不做自定义 OSD | 截图做的正是被 defer 的“自绘 UI/接管显示/按键选行” |
| 3 | GX9-nova 的 `STATUS.md`（12-07）写：**build done，blocker is DELIVERY**；没有安全、USB 可达的持久化路径 | 截图第一条“载荷从卡上跑起来 真机×10 次”已经跨过 delivery |

**结论**：截图项目至少不是 GX9-nova 的公开 `main`；可能是：

- 另一位中文开发者的独立 GX9 NOVA 移植/私有项目（最可能）；
- GX9-nova 作者未公开的 v2/后续版本（需要本人确认）；
- 其他闭源方案（但截图用“NOVA 页面/中文帮助”，更像 NOVA 移植）。

**不要**根据截图安装任何产物；等作者公开代码/方法。

---

## 2. 两条路线对照

| 维度 | 对方：热插拔 | 我们：刷入式 + 安装/恢复底座 |
|---|---|---|
| 核心 | RAM/SD 载荷 + 显示接管；改插件不刷机 | 一次刷 `program`（换公钥 + auto 桩/loader）；之后 SD 插件 |
| 迭代 | 1 分钟/轮 | 目前改插件仍需重刷；两段式 loader 做成后可热插拔 |
| 显示/UI | 已做“冻结交换/864×480/按键选行” | **未打通**，只有 B 级 `ui_hook`/`fn_hook` 候选 |
| 安装 | 未公开；可能不碰 flash 或自有 bootstrap | ✅ 回放模式刷机、项目签名、回滚链已验证 |
| 恢复 | 未公开 | ✅ 三键入口已恢复；`PLAYBACK + Q.MENU` 黑屏救砖；回滚包 |
| 签名/公钥 | 未公开 | ✅ `0x84622BAA` 项目公钥；官方包拒、项目包可刷 |
| 最强项 | 运行/迭代/UI | 安装/恢复/可逆 |
| 缺口 | 持久化/恢复方案 | 显示接管/自绘 UI/热插拔 |

**合流后的目标形态**（参考 Luminol 的产品结构）：

```
一次刷“最小底座”（项目公钥 + 无条件返回的 loader）
→ 之后所有功能是 SD 卡插件（`GX9.PLG` / `GX9V15.PLG`）
→ 改插件不刷机；拔卡回原厂
→ 显示接管/UI 用对方或 GX80 NOVA 的方案
```

---

## 3. 离线可做、且与对方不重叠的清单

筛选标准：**不连相机、不刷写、不需要新的真机 dump**；只用仓库里已有的固件、包、dump、文档。

| # | 项目 | 做什么 | 现有基础 | 产出/验收 | 工作量 | 真机 |
|---|---|---|---|---|---|---|
| **A** | **两段式 loader 离线设计** | 启动早期只装 hook/记录；启动完成后再读卡；补 `dma_sync`/`code_sync`/`close` 顺序/失败必返回/栈预算 | `port/gx9_min_loader.c`、`tools/gx9_minbuild.py`、`out/analysis-native-loader.md`、`out/analysis-auto-trigger.md` | 新 loader 反汇编 + `check` 全过 + 栈/寄存器/大小报告 | 低–中 | 否 |
| **B** | **插件格式与 API 语义离线验证** | 对照 24 B `GX9P` 与 64 B `GX9SD001`；用自写 Thumb 解释器/Unicorn 跑 `parse_path/open/read/close/dma_sync`，确认 flags、read 的 a3/a4/count | `out/analysis-native-loader.md`、上游 `gx9_plugin_fixed.c`、`out/analysis-gate-crosscheck.md` 的自写解释器 | API 语义表 + 失败路径；决定 loader 能否真跑 | 中 | 否 |
| **C** | **v6 死因的离线内存布局分析** | 查 `0x84758000..0x8475AB51` 是否与 program 启动早期栈/堆/工作区重叠；对比 8 B 桩 vs 11 KB blob | `out/analysis-boot-recovery.md`、`GX9-地址表-v0.md`、`out/fw15/program.bin`、v6 包 | H4（blob 被覆盖）加分/减分报告 | 低–中 | 否 |
| **D** | **安装/签名/回滚链离线自检** | 对 `GX9_auto_stage1_3key.bin`、回滚包、官方原样包做 CRC/签名/组件/版本/差异复验；固化成一条命令 | `tools/gx9_build.py verify`、`gx9_pkgdiff.py`、`gx9_chain.py check`、`gx9_tramp.py check` | 一份“包体检报告” + 可复现命令 | 低 | 否 |
| **E** | **36 分区/地址表交叉校验** | 用 `iampaulc/partitions.json` 的偏移/IV/flash 地址/明文 digest 对 `out/fw15` 逐项核对 | `out/fw15/`、`tools/fw15_extract.py`、`partitions.json` | 差异清单；确认造包链无偏差 | 低 | 否 |
| **F** | **LUT/Photo Style 离线等价性** | 补全 `gx9_cube_test.py` 用例（17³/N=2/对比度/边界），核对 Photo Style 59 行表与 cube 表 | `tools/gx9_cube_test.py`、`port/gx9_cube.c`、`.nova-src` 的 `cube.c` | wasm 逐字节一致报告；不涉及 UI | 低 | 否 |
| **G** | **静态 UI/按键站点定位（只做地址）** | 继续 `ui_hook 0x8419EDEC`、`msg_recv 0x8421AE16`、`0x9e` 置位点、`fn_hook 0x841715A2` 的静态确认 | `out/analysis-ui-sites.md`、`gx9_analyze.py dasm` | 站点/调用链报告；不做 present/compositor 实现 | 中 | 否 |
| **H** | **交换材料整理** | 把我们能给对方的东西整理成一页：地址表、造包/回滚链、三键恢复、493 B loader、v6 排除项 | 现有文档 | 一份可发的“可交换资产清单” | 低 | 否 |

---

## 4. 明确排除 / 暂缓

| 项 | 原因 |
|---|---|
| 显示接管 / present / compositor 实现 | 对方已做“冻结交换/864×480”；等回复，不要重做 |
| 自绘 NOVA UI / 中文帮助 | 对方已有逐像素 oracle；等代码/方法 |
| 热插拔载荷 / 1 分钟迭代 | 对方已实测；我们先做“一次刷底座 + SD 插件”，不追热插拔 |
| 按键真机 dump | 对方有 8 份；我们只做静态键名表/区域差异 |
| 刷任何新包 / 三键冷启动 / service mode 读写 | 需要真机；不在本轮离线范围 |
| 重刷 v6 复现死因 | 风险高；先做 C 的离线内存布局分析 |

---

## 5. 建议顺序

1. **A（两段式 loader）**：最接近“能跑”，且能变成“改 SD 插件不刷机”的形态。
2. **B（API 语义）**：决定 A 能不能真跑；不做 B，A 只是代码形态。
3. **C（v6 内存布局）**：补上唯一没验证的 H4，纯离线、价值高。
4. **D/E/F/H** 穿插做，都是低风险收尾。
5. **G** 适度：给未来 UI 接管留静态底子，但不要投入太多，等对方回复再决定。

---

## 6. 待对方回复的问题（2026-12-09 早）

1. “载荷从卡上跑起来”是 SD loader + 启动 hook，还是运行时注入？挂在哪个阶段/地址？失败怎么保证必返回？
2. “冻结交换（接管显示）”接管的是 GX9 的哪个 present/compositor？双缓冲/`idxflips` 怎么做的？
3. 864×480 画布怎么映射到 GX9 屏幕？NOVA 页面是复用 GX80 的 C 代码，还是重写？
4. 按键输入（地址 + 上/下/SET/AE-LOCK 位）怎么拿到的？轮询还是 hook？8 份 dump 怎么对齐？
5. 安装/delivery 是换公钥、policy1，还是别的？有没有安全回滚？
6. `verify_all.sh` 的 15 道门禁大概覆盖什么？给目录/思路即可。
7. 是否开源/有仓库/分支？如果是 GX9-nova 的后续，对应哪个 commit？

---

## 7. 现有资产 / 命令

```bash
# loader / 插件
python tools/gx9_minbuild.py check          # 493 B loader + 24 B GX9P
python tools/gx9_minbuild.py dasm           # 反汇编
python tools/gx9_minbuild.py emit           # 产出 out/GX9MIN*.bin

# LUT / cube
python tools/gx9_cube_test.py               # wasm 等价性测试
python tools/gx9_pkgdiff.py --auto-stub out/packages/GX9_auto_stage1.bin

# 包体检
python tools/gx9_build.py verify out/packages/GX9_auto_stage1_3key.bin
python tools/gx9_chain.py check
python tools/gx9_tramp.py check
python gx9_analyze.py verify

# 地址/UI 静态
python gx9_analyze.py dasm 0x8419EDEC 0x8419EE20
python gx9_analyze.py dasm 0x841715A2 0x84171600
```

关键文档：

- `out/analysis-native-loader.md`（493 B loader / 四个原生 API）
- `out/analysis-auto-trigger.md`（`0x83F79020` auto 触发）
- `out/analysis-auto-loader-safety.md`（10,705 B loader 离线安全评估）
- `out/analysis-boot-recovery.md`（启动链 / v6 风险）
- `out/analysis-ui-sites.md`（`ui_hook`/`fn_hook`/`setup_hook`/`touch_hook`）
- `out/analysis-cube-loader.md`（LUT 载荷）
- `out/analysis-github-recon-2.md`（GX9-nova / 上游 / 区域差异）

---

## 8. 风险

- 不要根据小红书截图安装任何产物；对方未公开代码/方法。
- 对方热插拔的具体机制未知，不能假设可复用。
- v6 真实死因仍未定位；C 只是离线加分/减分，不是最终证明。
- 三键只在**真冷启动**下可用；待机唤醒/黑屏事故态不可靠。
- 两段式 loader 的核心仍未真机验证；A/B 是降低风险，不是消除风险。
