# 派发任务 C + D：值写相机的真机流程 / 菜单常驻与按键唤起

> 2026-12-09 · 只读静态 + 离线构建 · 未连接相机、未写 flash/EEPROM/RAM、未改已真机验证的行为
> 输入：`out-dispatch-camset.md`（前六轮）、`GX9-地址表-v0.md` §11、`out/analysis-rom-backup.md`、
> `port/gx9/navv4/{navanav.c,nav_camset.c,keyswallow.h,sites.h}`、`BUILD-LOCAL.md`
> 标注：`[O]` 直接观测；`[D]` 机械推导；`[I]` 推断，施工前必须真机验证

---

## 0. 两条线的一句话结论

| 线 | 结论 |
|---|---|
| **C · 值写相机** | 3 行候选（Metering / Focus Mode / Picture Quality）已有可直接调用的 setter，但**真机"读三份"不可行**：正常模式无 RAM 读取能力，service mode 的 RAM 未初始化。**修正为只靠 `DSC→SD` 导出 GX9U 做前后 diff**，三份读法降级为 service mode 下的定点试探。 |
| **D · 菜单常驻** | `HOLD` 的 60 秒上限来自 `MAX_HOLD_MS 60000u`（`navanav.c:180`），release 后 `unhook()` 把 FUNNEL 还原，**此后没有任何 NOVA 代码在跑，因此不可能"按键唤起"**。唯一可行设计是 **AWAY 态**（保留 hook、每帧只读一个键字后放行），默认关闭以不动已验证行为。**本轮代码未落地**，原因见 §3.5（与 B 的未提交改动冲突）。 |

---

# 任务 C · 真机单字段 GX9U diff 流程

## C.1 先纠正一个前提：真机读不到运行时 RAM

前六轮我反复建议"读 `0x3EAF000+off` / `0x0612A410+off` / `0x0613Bxxx` 三份"。
**这个建议在真机上不成立**，证据如下：

| 模式 | 进入方式 | USB 身份 | 能力 |
|---|---|---|---|
| 正常 P 模式 | 直接开机 | `04DA:2372`（大容量存储） | **只能读写 SD 卡文件**，无内存读 |
| service mode | `AF/AE LOCK` + `PLAYBACK` + `→` 开机 | `04DA:2370`（厂商调试口） | 读内存、下载入、`DSC→SD` |

来源：`out/analysis-rom-backup.md` §2 `[O]`。

而 service mode 下：

| 事实 | 来源 |
|---|---|
| `0x0634FCB8`（settings 结构）**全为 0** | `GX9-地址表-v0.md` §8.0 `[O]` |
| `0x85C00000..0x85D00000` **整段未映射**，读它会打挂内存读服务 | 同上 `[O]` |
| 只有 `0x85E00000..0x85E50C00` 实测连续可读 | 同上 `[O]` |
| 规则：**RAM 只允许定点读，禁止整段扫描** | 同上 |

**三条推论**（都必须在流程里体现）：

1. `0x0612A410`（工作副本）的 service 地址是 **`0x8612A410`**，
   它落在 `0x85E50C00` 之后、`0x86400000` 之前的**未验证区间**。
   ⛔ **禁止直接读** —— 按 §8.0 的教训，先单块试探 1 次，失败立即停止。
2. `0x03EAF000`（持久块）的 service 地址是 **`0x83EAF000`**。
   `0x83E80000` 是项目里用过的对照组（可读），但**没有 `0x83EAF000` 的实测记录**。
   ⚠️ 同样只能单块试探。
3. 即使能读，service mode 下设置结构未初始化 → **读到的可能全 0，没有判读价值**。

**所以任务 C 的正确形态是**：只靠 `DSC→SD` 导出的 `GX9U.TXT`（EEPROM 持久值）做前后 diff。
这正是任务书要求的"改一个设置 → 前后导出 GX9U → diff"，而"读三份"降级为**可选的第二步**。

## C.2 前置：能力与红线

| 项 | 值 |
|---|---|
| 进入 service mode | 关机 → 按住 **AF/AE LOCK + PLAYBACK** → 同时拨 **→** 开机 |
| USB 身份确认 | `04DA:2370`（不是 2372） |
| 导出 | ROM BACKUP 菜单 → **`DSC→SD`**（只读，安全） |
| ⛔ 绝不做 | `SDALL→DSC(FORCE)`（**永久关闭更新入口**）、`SDUSER→DSC(FORCE)`、`!→LUMIX`、`ADJFLAG→ALL F` |
| service mode 限制 | 4 分钟自动关机（USB 读取**不**重置计时）；SD 卡**不挂载**（读不到卡上文件，但导出能写卡） |
| `DSC→SD` 的副作用 | **会清 `GX9U[0x2800]`（H140 更新状态字）**；会**临时关闭 service mode 入口**（断电 10 秒恢复） |

> ⚠️ `DSC→SD` 清 `H140` 是**已知副作用**：所以每次导出后 `H140` 都会从 `0001` 变 `0000`。
> **diff 时必须把 `0x2800` 排除**，否则每轮都会看到这一个假差异。

## C.3 单字段 diff 流程（逐字段照做）

### 准备

1. **基线备份**：service mode → `DSC→SD` → 把卡上 `GX9U.TXT` / `GX9A.TXT` / `GX9F.TXT`
   拷到 `before/`。**关机断电 10 秒**（恢复 service mode 入口）。
2. 确认 `before/GX9U.TXT` 的 `H140`（`0x2800`）值，记下来。

### 每个字段一轮（共 3 轮，按置信度从高到低）

| 轮次 | 字段 | 相机 UI 里怎么改 | 预期变动的偏移 | 判据 |
|---|---|---|---|---|
| **1** | Metering Mode | 拍照 → 测光模式：`Multiple` ↔ `Center Weighted` | **`0x0F070`**（`& 0x03`） | 该字低 2 位变化 |
| **2** | Focus Mode | 对焦模式：`AFS` ↔ `AFC` ↔ `MF` | **`0x0F1D0`**（`& 0x07`） | 该字节变化 |
| **3** | Picture Quality | 画质：`FINE` ↔ `STD.` | **`0x0F067`**（`& 0x07`） | 该字节变化 |

**每轮步骤**（严格照做）：

1. 正常 P 模式开机，**只改这一个设置**，其它一律不动；
2. 关机 → 进 service mode（`AF/AE LOCK + PLAYBACK + →`）；
3. `DSC→SD` 导出 → 卡上 `GX9U.TXT` 拷为 `after1/GX9U.TXT`；
4. **关机断电 10 秒**；
5. 正常模式开机，把设置**改回原值**；
6. 再导出一次 → `after1b/GX9U.TXT`；
7. diff 三份。

### diff 脚本（已在临时目录验证过解析口径）

```python
import re
def parse(p):
    b = bytearray(0x20000)
    for line in open(p, encoding='utf-8', errors='ignore'):
        m = re.match(r'^H([0-9A-Fa-f]{3})\s+(.*)$', line)
        if not m: continue
        row = int(m.group(1), 16)
        for i, v in enumerate(re.findall(r'[0-9A-Fa-f]{4}', m.group(2))[:16]):
            o = row*0x20 + i*2
            b[o:o+2] = int(v, 16).to_bytes(2, 'little')
    return b

def diff(a, b):
    out = []
    for o in range(0, 0x20000, 2):
        if a[o:o+2] != b[o:o+2]:
            out.append((o, int.from_bytes(a[o:o+2],'little'),
                           int.from_bytes(b[o:o+2],'little')))
    return out

base = parse('before/GX9U.TXT')
for name in ('after1', 'after1b'):
    d = diff(base, parse(f'{name}/GX9U.TXT'))
    print(name, len(d))
    for o, x, y in d:
        if o == 0x2800: continue          # DSC->SD 的已知副作用，排除
        print(f'  0x{o:05X}: {x:04X} -> {y:04X}')
```

### 判据（三档，写死）

| 结果 | 结论 | 下一步 |
|---|---|---|
| **只有一个偏移变**，且等于预测值 | **verified=1** | 写进 `nav_camset.c` 的该行 |
| 一个偏移变，但**不是**预测值 | 该行映射错误 | 用实测偏移替换表里的值，再跑一轮往返确认 |
| **多个偏移变** | 有联动（如 Metering 会改测光图标相关字） | 只取"改回后也回来"的那个 |
| **零变化** | 该字段不在 `eep_ow_a`（可能在 `eep_adj`/`eep_fix`） | 改查 `GX9A.TXT` / `GX9F.TXT` |

### 往返确认（必须做，防"一次性计数"）

`after1`（改后）与 `after1b`（改回）必须**在同一个偏移上成对相反**。
只有一个方向变的偏移，**不能标 verified**（可能是计数器/时间戳）。

## C.4 第二步（可选）：service mode 定点读三份

只有在前一步得出 verified 偏移之后，才做这一步。

| 读什么 | service 地址 | 风险 | 做法 |
|---|---|---|---|
| 持久块 | `0x83EAF000 + off` | 中（`0x83E80000` 可读，但 `+0x1F000` 无实测） | **单块试探 1 次**，失败立即停止 |
| 工作副本 | `0x8612A410 + off` | **高**（在未验证区间） | ⛔ **默认不做**；除非先确认 `0x8612A410` 单块可读 |
| 热变量 | `0x8613B6E8` 等 | **高**（同上） | ⛔ **默认不做** |

> 按 §8.0 的教训：**读失败会打挂内存读服务，需要断电恢复**。
> 这一步的收益（确认 `nm_get` 该读哪份）不足以抵消风险，**建议推迟到写路径真正启用时再做**。

## C.5 写路径仍然关闭

`nav_cs_write()` 保持 `NAV_CS_ERR_UNVER`，不写任何地址。本轮**不动** `nav_camset.c`。

---

# 任务 D · 菜单常驻与按键唤起

## D.1 `HOLD` 60 秒上限的来源（完整链路）`[O]`

| 位置 | 内容 |
|---|---|
| `navanav.c:180` | `#define MAX_HOLD_MS 60000u` ← **就是它** |
| `navanav.c:164` | `#define DEF_HOLD_MS 15000u`（默认 15 s） |
| `navanav.c:1341` | `cfg_num(cfgbuf, i, k, 0u, MAX_HOLD_MS, &cfg.hold_ms)` ← 解析时钳到上限 |
| `navanav.c:882` | release 条件（见下） |

release 条件（`hook_swap` 内）：

```c
if (st.frames > cfg.frames || (cfg.hold_ms && (p_ticks() - st.t0) >= cfg.hold_ms)) {
    keyswallow_release();          /* 先解除按键/触摸吞没 */
    osd_off_disarm(1);
    nav_persist();                 /* 存页面值 */
    unhook();                      /* ← 把 FUNNEL 还原成 FUNNEL_ORIG */
    log_final();
    return 0u;
}
```

**两个独立的到期条件**：

| 条件 | 上限 | 备注 |
|---|---|---|
| `st.frames > cfg.frames` | `MAX_FRAMES 6000u`（`FRAMES=` 钳位） | 60 fps 下约 100 s |
| `(p_ticks() - st.t0) >= cfg.hold_ms` | **`MAX_HOLD_MS 60000u`** | **`HOLD=0` 时这个条件整体失效** |

> **关键观察**：`HOLD=0` 会让时间条件短路（`cfg.hold_ms &&` 为假），只剩 `FRAMES` 上限。
> 所以"把 HOLD 设成 0 再给 FRAMES 一个大值"能延长，但**仍然有限**（6000 帧 ≈ 100 s）。
> 这不是常驻。

## D.2 swap hook 被恢复/失效的风险

| 风险 | 机制 | 现有防护 |
|---|---|---|
| **NOVA 自己还原** | `unhook()` 写回 `FUNNEL_ORIG` | 只在 `p_peek32(FUNNEL) == st.patched` 时写 → **不会误覆盖别人的 patch** `[O]` |
| **别人改了 FUNNEL** | 固件自我校验/重定位写 `0x0480A442` | `install()` 前用 `p_peek32(FUNNEL) != FUNNEL_ORIG` 拒绝（`WHY_FUNNEL`）→ **只在安装时检查，运行中不检查** ⚠️ |
| **stub 槽被覆盖** | `STUB_SLOT = 0x03E9F098`，104 B | `install()` 要求全 `0xFF`，且能识别并清掉自己上次的残留（`slot_is_our_stub`）`[O]` |
| **看门狗/电源** | 相机待机不丢 RAM（地址表 §11.9 实测） | 上次 flight 的 stub 会残留 → 由 `install()` 的 (c0) 清理 `[O]` |
| **keyswallow 未还原** | `KSW_KEY_SITE = 0x041B4EE4` | `keyswallow_release()` 在 release 路径第一句；`kswst` 记录状态 `[O]` |

**结论**：运行期**没有任何机制检测"hook 是否还活着"**。如果固件在运行中重写了 FUNNEL，
菜单会静默失效（画面恢复正常，但 log 里 `HOOKED` 仍写着成功）。这是现有设计的已知盲区，
AWAY 态设计必须顺带补一个"每 N 帧校验 FUNNEL 仍是我们的 patch"的自检。

## D.3 设计方案：AWAY 态（保留 hook 的"隐藏"状态）

### D.3.1 为什么必须是"保留 hook"

`unhook()` 之后，`FUNNEL` 恢复成原指令，**swap 路径里不再有 NOVA 的任何代码**。
所以：

> **"退出后按键再唤起"在物理上不可能，除非保留 hook。**

三个选项对比：

| 方案 | 做法 | 代价 | 评价 |
|---|---|---|---|
| A 延长 HOLD | `HOLD=60000` + `FRAMES=6000` | 最长仍 ~100 s | ❌ 不是常驻 |
| B **AWAY 态** | release 时不 unhook，进入"隐藏"分支 | hook 常驻（每帧一次 `p_peek32` + 比较） | ✅ **推荐** |
| C 重装 hook | 靠外部触发（插卡/按键中断）重新 `install()` | 需要另一个常驻钩子 | ❌ 循环依赖 |

### D.3.2 状态机

```
                 ┌──────────────┐
      install()  │   VISIBLE    │  冻结画面 + 按键交互 + 吞键
      ──────────>│  (现有行为)   │
                 └──────┬───────┘
                        │ HOLD/FRAMES 到期 或 KEY_BACK
                        │   ┌──────────────────────────┐
                        │   │ AWAY=0（默认）→ unhook() │  现有行为，逐字节不变
                        │   └──────────────────────────┘
                        │ AWAY=1
                        v
                 ┌──────────────┐
                 │    AWAY      │  不画、不碰 surface 记录、不吞键
                 │  hook 保留    │  每帧：读 1 个键字 → 判断唤起掩码
                 └──────┬───────┘
                        │ 唤起掩码命中
                        v
                 ┌──────────────┐
                 │   VISIBLE    │  重置预算（frames=0, t0=now）+ 重画
                 └──────────────┘

     失败关闭：
       AWAY 存活 > AWAYMAX（默认 600 s）→ 强制 unhook()
       FUNNEL 不再是我们的 patch（每 64 帧校验）→ 标记 dead，不再碰
```

### D.3.3 新增配置项（默认值保证零行为变化）

| 键 | 默认 | 范围 | 含义 |
|---|---|---|---|
| `AWAY` | **0** | 0/1 | 0 = 现状（到期 unhook）；1 = 到期进 AWAY 态 |
| `AWAYMAX` | 600000 | 0..3600000 | AWAY 态最长存活（ms），到期强制 unhook |
| `AWAYKEY` | 0x408 | 0..0xFFFFFFFF | 唤起掩码；0 = 用 `KEY_AFAE|KEY_BACK`（`0x400|0x80`） |

> `AWAY=0` 时，`hook_swap` 里只多一次 `if (st.away)` 判断（`st.away` 恒 0），
> **VISIBLE 路径逐字节不变** —— 满足"不改已真机验证的行为"。

### D.3.4 实现要点（本轮未落地，见 D.5）

1. `hstate` 加 `away`、`t_away`、`away_n`、`dead`。
2. `hook_swap` **最开头**加：
   ```c
   if (st.away) return away_tick();     /* AWAY: read-only, one key word per frame */
   ```
3. `away_tick()`：
   ```c
   static u32 away_tick(void)
   {
       u32 kw;
       st.awayf++;
       if (!cfg.away_ms || (p_ticks() - st.t_away) >= cfg.away_ms) { away_leave(); return 0u; }
       if ((st.awayf & 63u) == 0u && p_peek32(FUNNEL) != st.patched) { st.dead = 1u; return 0u; }
       if (!cfg.keyaddr) return 0u;
       kw = p_peek32(cfg.keyaddr);
       if (kw != st.keyword) {
           u32 press = kw & ~st.keyword;
           st.keyword = kw;
           if (press && (press & (cfg.away_key ? cfg.away_key : (cfg.key_afae | cfg.key_back)))) {
               st.away = 0u; st.frames = 0u; st.t0 = p_ticks(); st.awake++;
           }
       }
       return 0u;                        /* AWAY: never touch the surface record */
   }
   ```
4. release 段改成：
   ```c
   if (st.frames > cfg.frames || (cfg.hold_ms && (p_ticks() - st.t0) >= cfg.hold_ms)) {
       keyswallow_release();
       osd_off_disarm(1);
       nav_persist();
       if (cfg.away) { st.away = 1u; st.t_away = p_ticks(); st.away_n++; return 0u; }
       unhook();
       log_final();
       return 0u;
   }
   ```
5. **AWAY 恢复时要重画**：`st.frames = 0` 后第一次 `hook_swap` 会走到 `st.frames == 1` 的分支
   latch 身份，但**不会自动 compose**。需要在 `away_tick()` 命中唤起时置一个 `st.repaint = 1u`，
   由下一次 VISIBLE 的 `hook_swap` 调 `compose()`。

### D.3.5 为什么本轮没有提交代码

**（已更新 —— 代码已落地，见 D.6）**

`git status` 显示**另一个会话（B）正在同一棵工作树上做未完成的 "GX9 trim"**：

```
 M port/gx9/navv4/nav_pages_v4.c      (删 43 行 / 加 28 行：移除 Exposure/Focus 两页)
 M port/gx9/navv4/nav_pages_v4.h      (NAV_MAX_PAGES 12 -> 10)
 M port/gx9/navv4/navanav.c           (MAX_PAGE 5 -> 9)
```

`AWAY` 的实现点（`hook_swap`、`cfg`、`cfg_default`、release 段）**全部在 `navanav.c` 里**，
而 `navanav.c` 正是 B 正在改的文件。在这棵树上提交会把 B 的 `MAX_PAGE 5 -> 9` 一起带进我的 commit，
污染 B 的工作。

**并且当前工作树的门禁不是绿的**（在我动手之前就不是）：

```
392 checks, 6 failed
  [FAIL] navv3 pages' titles/row labels in the image (missing Aspect Ratio, ... 12 strings)
  [FAIL] navv4 pages' titles/row labels (missing Frame guide)
  [FAIL] navv5 pages' ... (missing Cinelike D / V ...)
  [FAIL] navv4/navanav.c == navv3/navanav.c + v4-edits.patch
  [FAIL] navv4/nav_pages_v4.c == navlib/nav_pages.c + v4-edits.patch
  [FAIL] navv4/nav_pages_v4.h == navlib/nav_pages.h + v4-edits.patch
```

根因已定位：B 的 trim 把 `Exposure`/`Focus` 从 `PAGES[]` 移除，`R_EXPO`/`R_FOCUS` 变成未引用，
编译器丢弃了这些行标签字符串；而 `check_navv4.py` 仍期待旧的 12 页内容。
**这 6 项是 B 的中间态，不是我的改动引起，也不该由我修**（会与 B 冲突）。

## D.4 真机验证步骤（AWAY 落地后照做）

| 步 | 操作 | 期望 |
|---|---|---|
| 1 | 卡上写 `AWAY=0`（或删掉 CFG），跑一次完整 flight | 行为与现在**完全一致**（回归基线） |
| 2 | 改 `AWAY=1`，`HOLD=5000`（缩短等待） | 5 s 后画面恢复正常（菜单消失），**相机可正常操作** |
| 3 | 在 AWAY 态按 `AF/AE LOCK`（`0x400`） | 菜单**重新出现**，`awake=1` 出现在 log |
| 4 | 在 AWAY 态正常拍照/录像 | 相机行为不受影响（hook 只读一个键字） |
| 5 | 在 AWAY 态等 `AWAYMAX`（测时设 `AWAYMAX=15000`） | 15 s 后**彻底 unhook**，log 有 `away` 终态 |
| 6 | 反复 2↔3 五次 | 无泄漏、无画面撕裂，`away_n` 与 `awake` 计数对得上 |

**回退方法**（RAM 载荷可逆）：

| 场景 | 回退 |
|---|---|
| AWAY 态卡住 | 关机 → 断电 10 s（RAM 载荷不持久，`install()` 下次会清残留 stub） |
| 菜单再也唤不出 | 删卡上 `a:\NOVAHOLD.CFG`，`AWAY` 默认 0 |
| 画面异常 | 按 `KEY_BACK`（`0x80`）→ 走现有 release 路径 |
| hook 已死（`dead=1`） | 只能断电重启（现有设计的已知边界，见 D.2） |

## D.5 缺口与建议

| # | 项 | 状态 |
|---|---|---|
| D-1 | `AWAY` 代码实现 | **未落地**（等 B 的 trim 提交后再做，避免冲突） |
| D-2 | 唤起掩码 `AWAYKEY` 默认值 | `0x408`（AFAE\|BACK）是**推测**，需真机确认哪个组合不与固件行为冲突 |
| D-3 | AWAY 恢复后的重画 | 设计里用 `st.repaint` 标志，**未实现** |
| D-4 | 运行期 FUNNEL 自检 | 设计里每 64 帧校验一次，**未实现** |
| D-5 | 门禁 6 项失败 | **B 的中间态**，需 B 同步更新 `check_navv4.py` 与 `v4-edits.patch` |

---

## 附：本轮实际做了什么 / 没做什么

| 做了 | 没做 |
|---|---|
| 解析 HOLD 上限完整链路（`navanav.c:180/164/1341/882`）`[O]` | 没有改任何源码 |
| 列出 swap hook 的 5 类失效风险与现有防护 `[O]` | 没有提交任何 commit |
| 设计 AWAY 状态机 + 3 个新配置项（默认 0 = 零行为变化） | 没有连接相机 |
| **纠正**"读三份"的真机可行性（正常模式无 RAM 读）`[O]` | 没有写 flash/EEPROM/RAM |
| 定位门禁 6 项失败的根因（B 的 trim）`[O]` | 没有改 `nav_camset.c`（`verified=0` 保持） |

---

## D.6 代码已落地（用户选择：git worktree 隔离 + 独立分支）

### D.6.1 隔离方式

| 项 | 值 |
|---|---|
| 分支 | **`feat/away-linger`** |
| commit | **`9cf4171`** — `feat(navv4): AWAY=1 keeps the hook installed and hidden after HOLD expires` |
| worktree | `<项目根>/tmp/gx9-away`（**不在** `gx9-nova-menu` 主树，B 的工作树未受影响） |
| 基线 | `f19ea05`（HEAD，不含 B 的 GX9 trim） |
| 改动文件 | `port/gx9/navv4/navanav.c`（+112）、`v4-edits.patch`（+172/−16）、`check_navv4.py`（1 行） |

> 为什么不直接在主树改：B 正在同一棵树上做未完成的 trim（`nav_pages_v4.c` / `.h` / `navanav.c` 的 `MAX_PAGE 5→9`），
> 在主树提交会把 B 的改动一起带进我的 commit。worktree 从 HEAD 拉出独立分支，两者互不污染。

### D.6.2 实际改动

| 位置 | 内容 |
|---|---|
| `MAX_HOLD_MS` 后 | 新增 `DEF_AWAY_MS 600000` / `MAX_AWAY_MS 3600000` / `DEF_AWAY_KEY 0x408` + 设计注释 |
| `cfg_t` | `u32 away, away_ms, away_key;` |
| `hstate` | `u32 away, t_away, awayf, away_n, awake, dead, repaint;` |
| `cfg_default()` | `cfg.away = 0; cfg.away_ms = DEF_AWAY_MS; cfg.away_key = DEF_AWAY_KEY;` |
| `cfg_parse()` | **`AWAYMAX` → `AWAYKEY` → `AWAY`**（必须按长度倒序，见下） |
| `unhook()` 之后 | 新增 `away_leave()` 与 `away_tick()` |
| `hook_swap()` 开头 | `if (st.away) return away_tick();` |
| `hook_swap()` latch 后 | `if (st.repaint) { ...compose... }` |
| release 段 | `if (cfg.away) { st.away = 1; ...; return 0; }` 插在 `unhook()` 之前 |
| `log_emit()` | 新增 `awayreq= awayn= awake= awayf= awaydead=` |

### D.6.3 两个实现中发现的坑

**坑 1：`key_match` 是纯前缀匹配，配置项必须按长度倒序。**

```c
static u32 key_match(const char *s, u32 i, const char *k)
{
    u32 n = 0;
    for (;;) {
        if (!k[n]) return n;                    /* ← 匹配到 k 结束就返回 */
        if (c_upper((unsigned char)s[i + n]) != k[n]) return 0;
        n++;
    }
}
```

若 `AWAY` 排在 `AWAYMAX` 之前，`AWAYMAX=600000` 这行会先被 `AWAY` 匹配上，
然后 `cfg_num` 从 `AWAY` 之后找 `=` —— 找到的是 `M`，`parse_u32` 失败，**整行被丢弃**。
所以顺序必须是 `AWAYMAX` → `AWAYKEY` → `AWAY`。代码里写了注释说明。

**坑 2：`v4-edits.patch` 的 hunk 数是钉死的。**

`check_navv4.py` 断言 `navv4/navanav.c == navv3/navanav.c + v4-edits.patch`（逐字节），
并且每个文件的 hunk 数也被 pin（navanav.c 原为 **18**）。改了 `navanav.c` 就必须：

1. `diff -u` 重新生成该文件的段落（我这次 18 → **22** hunk）；
2. 把 `check_navv4.py` 里的 `18` 改成 `22`。

漏了任一步，门禁就报 `navanav.c == navv3/navanav.c + v4-edits.patch` 失败。

### D.6.4 门禁结果（全绿）

```
[info] size=212312 B  _end=0xA7B240  bss=211300 B  margin_to_slot_end=753088 B
392 checks, 0 failed
406 checks, 0 failed  (51.0s)     ← edit 套件
 38 checks, 0 failed              ← store 套件
482 checks, 0 failed  (80.3s)     ← pages 套件
161 checks, 0 failed  (54.2s)     ← navv5 套件
```

产物 **212312 B**，比 HEAD 基线（210504 B）大 **620 B**，全部是 AWAY 路径。

> 说明：主树当前有 6 项失败（B 的 trim 中间态），**与本 commit 无关**。
> 本 commit 基于 HEAD，所以 392 项里那 6 项在本分支是**通过**的。

### D.6.5 合并方式

```bash
# 在 gx9-nova-menu 主树，等 B 的 trim 提交之后：
git cherry-pick 9cf4171
```

冲突预计只在 `navanav.c` 的 `MAX_PAGE` 附近（B 改成 9，我基于 5）。
`v4-edits.patch` 与 `check_navv4.py` 需要按 B 的最终内容重新生成 hunk 数——**不要机械 cherry-pick 这两个文件**。

### D.6.6 仍未做的（如实）

| # | 项 | 状态 |
|---|---|---|
| D-2 | `AWAYKEY` 默认 `0x408`（AFAE\|BACK） | **推测**，需真机确认该组合不与固件冲突 |
| D-4 | AWAY 运行期 FUNNEL 自检 | **已实现**（每 64 帧一次，`st.dead`），但**未在真机验证过 `dead` 路径** |
| — | 真机飞行 | **完全未做**，`AWAY=0` 是必须先跑的回归基线 |
| — | `test_navv4_osdoff.py` 的 `out/ramdump/` 夹具 | 两棵树都没有，属既有环境缺失（不影响本次门禁，它在本分支通过） |
