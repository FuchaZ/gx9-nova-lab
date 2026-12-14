# 2026-12-11 card-only task 模型实验（上游 NOVA 的 entry→task 结构）

> 目标：照上游 NOVA 的 `nova_entry → acre_tsk → nova_task` 结构，把“入口”和“慢活”分开。
> **只改卡上的 `GX9LDR.BIN`，不刷固件、不碰 EEPROM。** 本机仍是 1.5 / program 0x0153。

---

## 0. 一句话

`entry()` 现在只做 `payload_verify + init_mem()`，然后 `acre_tsk` 创建任务后立刻返回；
`entry_after_init()` 在任务里跑原来的 `cfg_load / gates / SETTLE / rec_load / install / compose`。
这样卡挂载回调不再被 `dly_tsk(8000)` 或 `rec_load` 轮询占住，UI 有机会先起来；任务稍后安装。
**这不是固件 auto loader**，事件源（插卡/开机是否产生 `0x8407D030` 消息）仍未改变。

---

## 1. 实现

源码副本：`out/task-model-2026-12-11/navanav.c.taskmodel`
（原 `port/gx9/navv4/navanav.c` 的 diff；原文件在兄弟工作树未改）

```c
static int entry_pre(u32 status)          /* loader 上下文 */
{
    ... payload_verify(gx, gx[1], avail) ...
    init_mem();                           /* 清 .bss，包括任务栈 */
    nav_seal_rc = (u32)vrc;
    return 1;
}

static int entry_after_init(u32 status)   /* 任务上下文 */
{
    fuse_reset(); ui_init(); cfg_load();
    ... gate_eval ... key_setup ... dly_tsk(SETTLE) ... rec_load ...
    ... install() ... compose() ...
}

static u8 nav_task_stack[0x6000] __attribute__((aligned(8)));
static T_CTSK nav_task_ck;
static void nav_task(u32 exinf) { (void)entry_after_init(exinf); }

int entry(u32 status)                     /* 只创建任务 */
{
    if (!entry_pre(status)) return 0;
    nav_task_ck.tskatr = TA_ACT;
    nav_task_ck.exinf  = status;
    nav_task_ck.task   = nav_task;
    nav_task_ck.itskpri = 150;
    nav_task_ck.stksz  = sizeof nav_task_stack;
    nav_task_ck.stk    = nav_task_stack;
    int id = acre_tsk(&nav_task_ck);
    if (id <= 0) return entry_after_init(status);   /* fallback */
    return id;
}
```

为什么拆成 `entry_pre` + `entry_after_init`：

- `init_mem()` 会**拷贝 .data、清零 .bss**；任务栈放在 `.bss`，如果先建任务再 `init_mem()`，
  任务会清掉自己的栈。上游也是先清 BSS、再 `acre_tsk`。
- `entry_pre` 只做校验/初始化，很快；任务里才做 `SETTLE`/轮询/`install`/`compose`。

地址/符号（构建产物）：

```
entry           0x00A13008  (.text.entry; ELF entry 0x00A13009)
entry_pre       0x00A14010
nav_task        0x00A14054
entry_after_init 0x00A14058
nav_task_stack  0x00A4C818  (0x6000 B, .bss)
acre_tsk        0x03FC2821  (movw/movt + blx)
```

---

## 2. 构建与离线验证

构建（临时副本 `tmp/gx9-task/`，已清理）：

```
SKIP_TASKMODEL_PROVENANCE=1 FAST=1 PY=py \
NOVA_CJK_FONT=".../NotoSansSC-VF.ttf" sh build_navv4_task.sh
```

- `check_navv4.py` **只跳过 `navanav.c` 的 provenance**（它不再等于 `navv3 + v4-edits.patch`）；
  其余静态检查保留：**440 / 0**。
- `test_navv4_store.py`：**38 / 0**。
- novahold 三套回归：**PASS**（`KEYADDR=0`，同一 binary）。
- FAST=1 跳过了 `test_navv4_edit/pages/navv5` 与 OSDOFF（与载荷改动无关的重型套件）。
- 产物：**232,492 B / `2292603db8def57394d4b9f28a24fa5d7fa7d97a5f3cc82a729b012a6c1a7ab7`**
  （GXLD 232,452 + GX9S 40 B；loader cap 1 MiB，余量 816,084 B）。
- GX9S 封尾：`fmt=1 abi=1 fw_ver=0x0151 flags=0`，CRC32 `0xEF761CDB`，`verify PASS`。
- 栈/BSS：`_end=0xA8BC80`，`bss=259,784 B`，`margin_to_slot_end=684,928 B`。

**离线边界**：Unicorn 没有 ThreadX 调度；`acre_tsk` 的**真实任务执行只能上机验证**。
离线 store/novahold 通过主要证明旧逻辑没有回归（失败时 `entry` 会回退同步路径）。

---

## 3. 测试卡

`out/card-task-model-2026-12-11/`：

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | 232,492 B / `2292603d…` |
| `NOVALANG.BIN` | 55,200 B / `2a48a366…`（旧语言包，未换 w300） |
| `NOVALUTS.BIN` | 2,220 B / `b80f55fa…` |
| `NOVAUI.CFG` | 54 B / `66597508…` |
| `NOVAHOLD.CFG` | 550 B / `ad4b5d1c…`：`SETTLE=3000`、`FUSE=0 SAFE=0 IDGATE=0`、`PERSIST=0`、`LUTAPPLY=0` |

测试矩阵：

| # | 动作 | 目的 |
|---|---|---|
| A | 相机开机取景 → 插卡 → 等 10 s | task 是否让第一次插卡就 install |
| B | 插着卡冷启动 → 等 10 s | task 是否让开机路径 install |
| C | 拍一张照片（写卡）→ 等 10 s | 区分“事件源”是否仍只在写卡时来 |

判读：`composed=1`/`when=final`/`waited=`/`stub=48`。

- A/B 成功：task 模型解决了 entry 过早/回调被占住；下一步逐个加 `LUTAPPLY=2`、`PERSIST=1`、gates、w300。
- 只有 C 成功：task 模型只解决“来了之后”的时序；事件源仍未解决，下一步才考虑固件 auto loader。
- 完全无日志：先查卡根/CFG；payload 崩就拔卡/拔电池，不刷固件。

---

## 4. 风险

- **card-only：不刷固件，不变砖**。最坏是菜单不装/黑屏/卡死；拔卡、拔电池恢复；
  firmware 的 `0x8407D030` + 152 B stub 原样保留。
- 与 v6 的区别：v6 是固件 hook 在 image 路径读卡；本实验根本不改固件。
- 与 auto-boot loader 的区别：auto loader 要刷 `0x83F79020` 固件包，运行时可能更稳，
  但救回路径的 blast radius 更大；本卡没有这个风险。

---

## 5. 证据

| 路径 | 内容 |
|---|---|
| `out/card-task-model-2026-12-11/` | 测试卡包（payload/lang/LUT/UI/CFG/README） |
| `out/task-model-2026-12-11/navanav.c.taskmodel` | 改动后的 navanav.c |
| `out/task-model-2026-12-11/check_navv4.py.taskmodel` | 只跳过 navanav.c provenance 的 check 脚本 |
| `out/task-model-2026-12-11/build-info.txt` | 构建记录/hash |
| `out/analysis-nova-trigger-after-novax9-2026-12-11.md` | 触发/EEPROM/卡侧排查背景 |

## 6. 2026-12-11 02:45 上机结果：行为仍一致，事件源未解决

卡上 `NOVAHOLD.LOG`（3,454 B）：

```text
gxld=0x00038C04  seal=0  when=final  verdict=HOOKED-THEN-RELEASED  why=0
fuse=0  boot=0  fail=0  stage=0  refuse=-  cfg=33  cfgfile=1
composed=1  frames=135  suppressed=134  held_ms=5366  waited=0
persist=0  keyhook=255  kh_n=0  reopen=0
```

- `gxld=0x38C04` = 232,452 = 新 task payload 的 GXLD size（不是旧 1cda2a30）。
- `composed=1`、`held_ms=5366`、`waited=0`：事件到达时 UI 已就绪，菜单正常合成。
- 用户观察：仍然是“第二次开机的第一次拍照写卡”才触发；插卡/冷启动不出菜单。

**结论**：

- task 模型确实把 entry 与慢活分开了，但 **`0x8407D030` 的媒体事件本身只在写卡时来**；
  task 不能创造缺失的事件。
- 即使日志不能区分“task 真正执行”与“acre_tsk 失败回退”，两者的结果都表明：
  **entry 侧不是瓶颈，事件源才是。**
- card-only 的 entry/task 实验到此为止；下一步只有两条真正有意义的路：
  1. 固件 auto-boot loader（`0x83F79020`，任务重试 `fs_open(a:\GX9LDR.BIN)`）；
  2. 继续静态定位“卡插入/挂载完成”对应的消息类型/站点，寻找比 `0x8407D030` 更早/更合适的 hook。
- 不建议再在卡 payload 的 entry/task/SETTLE 上继续试；这次已经证明不是那里。

---

> 2026-12-11 02:44 已写入 `F:`；旧卡根（旧 payload/CFG/lang/log）备份在
> `<卡>/_pre_task_model_20261211/`。本文只记录 card-only 实验；未刷固件/EEPROM。
