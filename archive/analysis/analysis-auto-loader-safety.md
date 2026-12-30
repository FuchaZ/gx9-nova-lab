# GX9 auto loader（10,705 B）离线安全评估

> 2026-12-06 · **纯离线，未连接相机、未刷写**
>
> 对象：`out/GX9AUTO.bin`（sha256 `9ce8a9898b179d09f6a83ad58ab3cf91e9a61a223a89ea950c35a26c5f7c3980`）
>
> 目的：刷 `GX9_auto.bin`（整段 loader）之前的「无条件返回 / 寄存器保全 / 幂等」评估，
> 也就是 `GX9-刷机路径与更正.md` §10 第 1 条要求的检查。
>
> 关联：`out/analysis-auto-trigger.md`（行为设计）、`port/gx9_cube.c`（源码）、
> `port/gx9_auto.ld`（布局）

---

## 0. 一句话

**入口 `0x84758000` 是「清一次 .bss → 首次开机读卡装 hook → 无条件尾调原函数」，
函数体 209 条指令、201 B 栈帧、寄存器只动 r4/r5/r7 且全部保存恢复；
末尾用 `bx r0`（r0 = `0x841B5DBD`）尾调原函数，返回即落 `0x83F79024`。**
静态层面没有发现会阻止开机或改变原行为的构造。

---

## 1. 入口尾部的真实形状（反汇编证据）

```asm
0x84758246  movs r0, #0
0x84758248  str  r0, [r5, #0x1c]      ; gx9_status[ST_HOOK] = 0
...
0x84758254  str  r2, [r0]             ; 装 B 站点 hook：写新指令
0x84758256  str  r1, [r5, #0x1c]
0x84758258  dmb  sy                   ; ┐ 自修改代码 cache 序列
0x8475825c  mcr  p15,#0,r0,c7,c14,1   ; │ DCCIMVAC（clean D-cache 到 PoU）
0x84758260  movs r0, #0               ; │
0x84758262  dsb  sy                   ; │ ← clean 与 inval 之间必须有 dsb
0x84758266  mcr  p15,#0,r0,c7,c1,0    ; │ ICIALLUIS（广播版）
0x8475826a  mcr  p15,#0,r0,c7,c1,6    ; │ BPIALLIS（广播版）
0x8475826e  dsb  sy                   ; │
0x84758272  isb  sy                   ; ┘
0x84758276  movw r0, #0x5dbd
0x8475827a  movt r0, #0x841b          ; r0 = 0x841B5DBD = 0x841B5DBC | 1
0x8475827e  add  sp, #8               ; 撤自己的栈帧
0x84758280  pop.w {r4, r5, r7, lr}    ; 恢复 callee-saved 与 lr（= 0x83F79024）
0x84758284  bx   r0                   ; 尾调原函数；原函数返回即落 0x83F79024
```

**为什么这条比 `bl 0x841B5DBC; bx lr` 更干净**：`lr` 在 `bx` 之前已经被
`pop.w` 恢复成 `0x83F79024`，所以原函数的 `bx lr` 直接回到调用点，
**不多留一层返回地址**，与原站点 `0x83F79020 bl 0x841B5DBC` 的栈形状等价。

---

## 2. 逐项结论

| # | 检查 | 结论 | 依据 |
|---|---|---|---|
| 1 | 无条件返回 | ✅ | 末尾 `bx r0`→`0x841B5DBC`；唯一的前置分支是「读卡成功才装 hook」，失败也落到同一条尾调用 |
| 2 | 寄存器保全 | ✅ | `push {r4,r5,r7,lr}` 与 `pop.w {r4,r5,r7,lr}` 配对；入口实际只写 r4/r5/r7，全部已保存 |
| 3 | 栈平衡 | ✅ | `add r7,sp,#8` / `sub sp,#8` 与末尾 `add sp,#8` 配对，净变化 0 |
| 4 | 无阻塞等待 | ✅ | 入口函数体内**没有** `dly_tsk`（`0x841B2F34`）调用；读卡失败立即 `return -1`，不重试 |
| 5 | 只在首次开机读卡 | ✅ | `g_ready` 为真时跳过读卡，只做 hook 幂等检查（源码 `gx9_auto_entry`） |
| 6 | 失败安全 | ✅ | `gx9_try_path` 三个候选路径全失败 → `gx9_cube_prepare` 返回 -1 → 不装 hook → 原厂行为 |
| 7 | 幂等 | ✅ | `gx9_install_hook` 三态：已是新值→跳过；还是原值→写+刷 cache；其它→不碰 |
| 8 | cache 维护正确 | ✅ | `dmb → DCCIMVAC → dsb → ICIALLUIS → BPIALLIS → dsb → isb`，顺序符合 ARM ARM 对自修改代码的要求 |
| 9 | 广播到四核 | ✅ | 用 `c7,c1,0/6`（ICIALLUIS/BPIALLIS），不是固件 `0x843269A0` 的 `c7,c5,0/6`（只本核） |
| 10 | 不写 flash/EEPROM | ✅ | 只写 RAM 里的 `0x841BAFC0` 与自维护状态；重开机即恢复 |

### 2.1 这条评估与今晚 I-cache 结论的关系（重要）

今晚已经实测到：`0x9c` 往 RAM 写**开机路径指令**时，写入可能被采纳，但**撤销不可靠**
（`--restore` 后开机仍执行 blob，慢 2 秒），收尾只能拔电池
（`out/analysis-gate-trace-result.md` §6）。

loader 这里做的是**正确的自修改代码流程**：写 → `dmb` → clean D-cache → `dsb` →
`ICIALLUIS/BPIALLIS` → `dsb` → `isb`，而且用广播版覆盖四核。
所以：

- 它**不依赖**固件帮忙清 cache，也**不依赖** USB 侧那个不可靠的 `0x9c` 路径；
- 但反过来也要注意：只要 hook 装上了，**撤销同样需要重刷/拔电池**——
  这正是「B 站点 hook 只在 RAM、拔电池即恢复」的边界。

---

## 3. 仍需真机确认的（离线定不了）

| # | 项 | 为什么离线定不了 | 怎么确认 |
|---|---|---|---|
| 1 | 首次开机读卡的耗时 | 依赖卡的容量/格式/坏块，`fs_open`/`fs_read` 的实现在固件里 | 刷后测开机时间；卡里不放 `.cube` 与放 `.cube` 各测一次 |
| 2 | `g_boot_state` 在待机唤醒后是否保持 | 待机是否重置 `.data` 取决于平台初始化 | 开一次机后再开关机，看 `gx9_status[ST_TRIED]` 是否累加 |
| 3 | B 站点 hook 装上后画面是否真变 | 需要 LUT 与图像管线实际运行 | 放一个非恒等 `.cube`，拍照对比 |
| 4 | `.bss` 清零与另一核 `ip_edit` 的竞态 | 源码已用 `g_boot_state` 规避，但没实测 | 连续开关机几次，观察是否有异常帧 |

---

## 4. 结论与建议

**静态层面没有拦路问题**，可以按 `GX9-刷机路径与更正.md` §8.2 的顺序推进：

```text
GX9_stage1（已刷）
  → GX9_auto_stage1（等价转发桩，待刷；验证「这条开机路径能改道」）
  → GX9_auto（整段 loader，待定；验证「读卡装 LUT」）
```

`GX9_auto_stage1` 通过之前**不建议**刷 `GX9_auto.bin`：两者对 `0x83F79020` 的改动
落在同一条指令上，先验证「改道本身安全」，再验证「改道之后要干的事」。

---

## 5. 复现

```bash
python tools/gx9_build.py verify out/packages/GX9_auto.bin
python tools/gx9_pkgdiff.py --auto out/packages/GX9_auto.bin
```

本文的反汇编结论由临时脚本得到（未入库）：
从 `0x84758000` 线性反汇编，按「连续 3 个 `0x0000`」判定函数尾，
再回溯 `movw/movt` 常量确认 `bx r0` 的目标为 `0x841B5DBC`。
