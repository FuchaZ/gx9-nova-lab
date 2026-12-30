# 回 novax9 issue #6（中文稿，待审后译英）

> 状态：**草稿，未发出**。审阅通过后翻成英文回帖。
> 对应上游评论：<https://github.com/hoangphi01/novax9/issues/6#issuecomment-7625150449>
> 上游 spec：`docs/CAPTURE-LUT-SPEC.md`（已抓取核对，6458 B）

---

## 0. 先回应你的 spec

`CAPTURE-LUT-SPEC.md` 已逐条对照我们的实现。**四处逐字节吻合，一处需要真机 A/B**：

| spec | 我们的实现 | 结果 |
|---|---|---|
| `sec+0x00` unit：0=live、1=stills，不要动 | 我们的 apply 从不写这一字段 | ✅ |
| `sec+0x04` flags：`0x07` = Y+Cb+Cr，`0x05` 丢 Y | CFG `LUTFLAGS` 默认 `0x07`；旧路径静态默认 `0x05` | ⚠️ 我们马上做纯 luma A/B（见 §5） |
| `sec+0x08` mode = 7 | 7 | ✅ |
| `sec+0x0C` 729 节点 `y \| cr<<16 \| cb<<22` | 同构打包 | ✅ |
| `sec+0xB70`：byte0-2 serial、byte3 `'L'` 不比较、`u16@4 = 0x5800\|serial[31:24]`、`u16@6 = 0x4c33`、比较器 `0x0423c628`、缓存 `0x06359738[unit]` | `sig_write()` **一字不差** | ✅ |
| HOT：硬禁 `0x04230a02`(~1236/s)、`0x041c7e80`；20–30 Hz 属 borderline | 我们的 `0x041B4F6C` 正是此例 | ✅ 我们的按码过滤方案被你的规则背书 |

**3.2 补充一个实测**：你说第二条是 `0x0403F7B6`（`b.w`，`LR = 0x0403E07A`），回放/自动回看。
我们在真机上是从**另一个方向**测到的：在 apply hook 里按 `LR` 分流后，回放期间
`LR = 0x0403E07A` 的调用数从 2 涨到 22（`apbw` 字段），且这条路径的图像 slot 与取景不同
（`apsec`：slot 0 → slot 6）。我们在这条路径上把 `flags/value/mode` 恢复原厂（**不碰 `sec+0x00`**），
真机 `apfix=92`，回放预览恢复原色、取景仍有 LUT。所以你的 spec §2 与我们实测是同一件事，
只是我们从 LR 侧确认了它。

**3.5 我们有一个反例支持你的 `dsb sy` 结论**：我们原来只调固件的 `dcache_clean`（结尾 `dmb sy`），
关机再开机会花屏；补了一条显式 `dsb sy` 后花屏消失——但**变成了绿屏**（见 §2）。所以
DMB 不足不只是理论问题，它在我们这边有可复现的后果。

**3.6 你的诊断与我们的实测一致**：我们的菜单是"冻结当前帧"设计，不在每帧 overlay，
所以从来没有半按拉伸；你确认浮窗走独立 display-layer（VD/vsync 尾部）、并且缓存了
`stride/w/h`——这正好解释了 #5。你们 re-latch geometry 的方向我们完全同意。

---

## 1. Give-back 1：`0x062191A8` 键结构位表

完整链路（全部字节级，官方 1.5 program dump）：

```
GPIO/ADC 原始值
  ├─ +0x1E → 解码器 0x841B57A2 → PLAY (0x100)
  ├─ +0x20 → 解码器 0x841B57E2 → Fn1(0x80000) / DISP(0x800) / AE(0x400) / 0x4000(未记录)
  ├─ +0x22 → 解码器 0x841B5830 → UP(0x08) / DOWN(0x10) / RIGHT(0x20) / LEFT(0x40)
  └─ +0x1B / +0x1C → GPIO 状态位（0x7F094040 / 0x7F091000，不经 record）
参考值表：flash 0x83F19000 + 0x1AE..0x1B4，命中窗口 (adc - ref + 0x38) <= 0x70
```

合并掩码位表（`key+0x00`）：

| 键 | 位 | 证据 |
|---|---|---|
| 半按快门 | `0x01` | 上游 `plat.h` `K_HALF` |
| UP / DOWN / RIGHT / LEFT | `0x08` / `0x10` / `0x20` / `0x40` | `0x841B5830` 解码 |
| Fn2 | `0x80` | 上游 `plat.h` |
| PLAY | `0x100` | `0x841B57A2` 解码 |
| AF/AE | `0x400` | `0x841B57E2` + 范围映射 `0x841B60F8` |
| DISP | `0x800` | `0x841B57E2` 解码 |
| MENU/SET | `0x1000` | `0x841B541A`（`r6` bit24 → `movw r0,#0x1000`） |
| MOVIE | `0x2000` | 上游 `plat.h` |
| DIAL | `0x8000` | 上游 `plat.h`（GX9 可能移到 bit26，未核） |
| Fn1 | `0x80000` | `0x841B57E2` 解码 |

AE 的独立范围映射（`0x841B60F8`，不是 ADC 梯）：

```
r1 = adc - 0x14B
if (r1 <= 0x70) return 0x400    // AE
return 0
```

**电源拨杆不走 record**：`key+0x1B`（`0x7F094040` bit4）与 `key+0x1C`（`0x7F091000+0x10` bit2）。
这就是为什么"整体 mute 按键发布"会让开关机失效，而"按掩码清位"不会。

---

## 2. Give-back 2：`record_writer 0x041B4F6C` 调用图

record 在 `0x062191F8`（= `key+0x50`，`0x54` B），4 组 × 4 字段：

| 偏移 | 组 | 字段 |
|---|---|---|
| `+0x00` | A | 当前合并掩码 |
| `+0x04 / +0x08 / +0x0C` | A | 新按下 / 按住 / 释放 |
| `+0x10 / +0x14 / +0x18 / +0x1C` | B | 当前 / 新按下 / 按住 / 释放（转盘 + `0x200` + `0x1000`） |
| `+0x20 / +0x24 / +0x28 / +0x2C` | C | 当前 / 新按下 / 按住 / 释放（`key+0x08` 映射表） |
| `+0x30 / +0x34 / +0x3C` | — | 状态字 1 / 状态字 2 / 命令键掩码副本 |
| `+0x44 / +0x48 / +0x4C / +0x50` | D | 当前 / 新按下 / 按住 / 释放（命令键） |

`should_publish 0x841B4F22` 只看 4 组的"新按下/按住/释放"共 12 个字段，**不含 `+0x00`**：

```
+0x04 +0x08 +0x0C   +0x14 +0x18 +0x1C
+0x24 +0x28 +0x2C   +0x48 +0x4C +0x50
```

**写码点只有两条 `strd`**（`0x841B4FEC`）：

```asm
841b4fec: strd r1, r7, [r0]       ; [rec+0x00]=mask  [rec+0x04]=new_press
841b4ff0: strd r4, ip, [r0, #8]   ; [rec+0x08]=held  [rec+0x0C]=released
841b4ff4: pop.w {r4,r5,r6,r7,r8,pc}
```

5 个调用点（A 级，全部在同一函数体内）：

| 调用点 | 组 | 掩码来源 | 表 |
|---|---|---|---|
| `0x841B5438` | A | `r6` 原始掩码 | `mgr+0x140`（`0x05ECADA0`） |
| `0x841B544A` | A | `r6` | `mgr+0x50`（`0x05ECACB0`） |
| `0x841B5458` | C | `key+0x08` 映射 | `mgr+0x280`（`0x05ECAEE0`） |
| `0x841B5468` | B | 转盘 + `0x200` + `0x1000` | `mgr+0x230`（`0x05ECAE90`） |
| `0x841B5478` | D | `[key+0x3C]` | `mgr+0x3E0`（`0x05ECB040`） |

表项 0x10 B：`[u32 mask][u32 suppress][u16 delay][u16 repeat][u16 count][u16 state]`，
在 `mgr 0x05ECAC60` 内运行时构建（**我们也没找到初始化数据块**，这是唯一未闭合的环节）。

**一个重要更正，可能对你们有用**：如果你们像 navv19 那样只清 `record+0x00`，
`should_publish` 根本看不到——它检查的是 `+0x04` 起的 12 个字段。更糟的是 `+0x00` 是
`record_writer` 的输入（`r4 = [r0]`，`new = r1 & ~r4`），清它会**让下一帧所有按住的键变成新按下**。
按码过滤应该清 `+0x04/+0x08/+0x0C`（以及对应组），或者直接改 `r1`（掩码层）。

---

## 3. Give-back 3：`pix_guard` 与 `OSDOFF`

### 3.1 `pix_guard`（front-buffer 就绪门）

我们的花屏根因：GX9 软关机**不清 RAM**，载荷与 swap hook 残留；下次开机钩子先于显示初始化
接管，用旧的 `front/back/stride` 去 compose。

`pix_guard` 在 paint 之前采样 front buffer：

```c
static u32 front_looks_like_pixels(u32 base, u32 stride)
{
    u32 extent = (SCR_H - 1) * stride + SCR_W * BYTES_PX;
    u32 step = (extent / SAMPLES) & ~3;
    u32 first = p_peek32(base);
    u32 alpha_ok = 0, zero = 0, ones = 0, uniform = 0;
    for (i = 0; i < SAMPLES; i++) {
        u32 v = p_peek32(base + i * step);
        u32 alpha = v & 0xFF;
        if (alpha == 0 || alpha == 0xFF) alpha_ok++;
        if (v == 0) zero++;
        if (v == 0xFFFFFFFF) ones++;
        if (v == first) uniform++;
    }
    if (zero == SAMPLES || ones == SAMPLES) return WHY_PIX;
    if (alpha_ok * 100 < SAMPLES * ALPHA_PCT) return WHY_PIX;
    if (uniform == SAMPLES) return WHY_PIX;
    return 0;
}
```

重试 200 ms × 最多 15 s，超时 fail-closed（`unhook()` + 恢复 OSD），不画花屏。

真机数据：本轮移植后 `pix=0` **首次通过**（run4/5/7），花屏不再出现（但关机再开机仍有
绿屏，见 §4）。日志字段 `pix_zero/pix_ones/pix_alpha/pix_uniform/pix_tries`，与上游命名一致。

一个**必须注意的坑**：我们的实现里 `pixz` 曾记录成 `1214`，而 `pix_guard_zero()` 只可能返回
0..8 —— 这指向 `.bss` 越界写。如果你们的实现有类似字段，建议加断言。

### 3.2 `OSDOFF` 硬件数据

| 项 | 值 |
|---|---|
| 写的是 OSD0 **cached** 别名 | `0x09A2C800`（uncached `0x19A2C800`） |
| 状态字段 | `osd0 = 0x10001`（bit0=1，OSD 在位） |
| 效果 | 菜单内水准仪/直方图消失；菜单外 OSD 正常 |
| 副作用 | `nav_release()` 恢复 OSD；`nav_reopen()` 必须**重装** OSDOFF，否则呼出后又被覆盖（我们踩过） |
| 我们从不写 video 平面 | — |

---

## 4. Give-back 4：一次"插卡必崩"事故的完整复盘（含三个 flash 路线 bug）

这一节是我们最想和你们交换的——**我们走过 flash 路线，踩了三个坑**。

### 4.1 我们的架构（与你们不同）

```
flash 0x8407D030 = bl 0x03E9F000 (152 B stub)
  └─ stub → blob 0x84758000 → payload 0x00A13000
```

payload 链接在 `0x00A13000`，离 postboot1 约 62 MiB，**超出 Thumb-2 B.W 的 ±16 MiB**，
所以必须用 stub 中转。你们的 `0x04758000` 在可达区内，一条 `bl` 直接到 `0x847E0000`。

`0x8407D030` 所在函数 `0x8407CF78` 是事件回调：

```asm
0x8407D02A  bl 0x84179D06        ; 取事件 → r0 = 事件码
0x8407D02E  movs r1,#1
0x8407D030  bl 0x8407C8EE        ; ★ 我们改的这条
0x8407D034  mov sl,r0            ; 返回值进入状态机（0/0x4A/0xF/...）
```

**返回值是事件码，状态机依赖它** → loader 不能 `bx lr`，必须尾调用原函数。
你们的 `0x8407D06A` 应该也是同一类（`bl`，返回值被用）。

### 4.2 bug 1：hook 前移到 `0x8407CF9A` → 插卡必崩、循环重启

`0x8407CF9A` 在媒体任务循环**第一轮取消息之前**，插卡时文件系统尚未挂载：

```asm
0x8407cf9a  bl #0x841bd448     ; 原指令
            ↓
0x8407cf9a  bl #0x84758000     ; fs_open("a:\GX9LDR.BIN") → 崩
```

表现：不插卡一切正常；插卡（任何模式）必崩并循环重启；换卡、清卡根均无效。
**崩点锁定为"媒体任务 + 卡"**：PC 存储模式（`04DA:2372`）插卡不崩，因为不跑媒体任务。

救回：卡根放官方 `MC282.upd` → 拔电池 2 分钟 → 三键 **↑**（`AF/AE + PLAY + ↑`）冷启动
→ 卡在 program 启动前挂载 → "FS 未就绪"这个崩溃前提消失 → 回放 updater 刷高版本包。
（`↓` 在我们机上从未跑通。）

### 4.3 bug 2：RAM 层绕过全部失效

| 手段 | 结果 | 原因 |
|---|---|---|
| 改 loader 里的字面量 → 假 status | 被刷回原值 | loader 读的是 `&status` |
| 直写 `status[0x14] = 1` | 写入成功、回读 1，媒体任务启动后失效 | `0x9c` 只写 D-cache，媒体任务启动刷新 D-cache |
| gate patch（三键门字面量） | 生效 | 三键门在**开机早期**读取，早于 cache 刷新 |

结论：RAM 绕过只对"开机早期读取的数据"有效；媒体任务启动后才读的数据必须用 uncached 别名
（我们未验证）或改 flash。

### 4.4 bug 3：把加载从"事件回调"改到"任务创建"（task 模型）——事件源没变

我们试过在媒体任务创建处挂载，行为完全不变：仍然只有"拍照写卡"（媒体 type 0/2）触发。
`0x8407D030` 的触发条件是**媒体 type 0/2 分支**，不是"任务启动"。

### 4.5 五条教训（也许对你们的文档有用）

1. **hook 落点必须满足"文件系统已就绪"**，并且这个条件要写进落点清单。
2. **崩溃分析要双向**：除了"怎么不让它崩"，还要问"怎么让 FS 在 hook 之前就绪"。
3. **别把试验性代码写进不可逆介质**：flash 只放一次性基础设施，会迭代的放卡上。
4. **一次只改一个变量**：版本号、卡根、公钥、policy 分开测。
5. **过程态不是判据**：25%、弹窗、AF 灯都只是过程；重启后 service mode 只读核对才是结果。

---

## 5. 我们马上要做的 A/B（0x07 vs 0x05）

按你 spec §3 的方法：做一张**纯 luma 负片**表（Y' = 1 − Y，Cb/Cr 恒等），
`LUTFLAGS=0x07` 与 `0x05` 各拍一张，在电脑上看 JPEG。

- 如果 `0x07` 出负片、`0x05` 无变化 → 你的 bit1 = luma 结论在我们机上成立；
- 如果两者都出负片 → GX9 的 flag 语义与 spec 有版本差异，我们把数据发回来。

结果会附在下一条评论里。

---

## 6. 我们想向你们请教的（flash / loader 路线）

按重要性排序。**不需要源码，只要行为描述或踩坑记录**：

1. **你们为什么选 `0x8407D06A` 而不是 `0x8407D030`？**
   它的触发条件是什么（也在媒体 type 0/2 分支里吗）？你们的卡载荷是否也需要
   "插卡后拍一张"才加载？如果不需要，触发点在哪？

2. **`0x8407D06A` 执行时文件系统是什么状态？** 你们的 352 B loader 有没有
   "FS not ready" 的检测或重试？有没有遇到过我们这种插卡即崩？

3. **loader 的返回路径**：`0x8407D06A` 的原指令是 `bl` 吗？返回值被状态机使用吗？
   你们是尾调用原函数，还是"跳走不回来"？失败时（读卡失败/校验失败/头不对）怎么回退？
   有没有"按住某键跳过 loader"的 safe mode？

4. **`GXLD` 头的字段**：magic、size、entry（+0x0C）、checksum/version 各是什么？
   上限 `0x80000` 是 RAM 约束还是别的？如果 payload 超过 512 KiB 怎么办？

5. **payload 地址太远（> ±16 MiB）你们怎么处理？** 有没有推荐的低地址落点？
   `0x04758000` 附近是否还有可复用的空洞？

6. **增量包**：你们的 `MC282.upd` 是 102 MB 全量。有没有做过"只改几百字节"的差异包？
   版本字、CRC、签名链有没有踩过坑？（我们造过 225 B 差异包，版本 `0x0154`。）

7. **policy `0x03F1801A` 的语义**：除了"接受 unsigned 包"，还影响哪些检查
   （版本门/region/rollback）？你们要求 `policy=1`，是因为签名链不同，还是另有原因？

8. **软唤醒**：你们的 loader 在 soft power cycle（关机不清 RAM 的唤醒）时是否重跑？
   如果重跑，重跑前是否 reset 显示/LUT 状态？**我们的绿屏就在这条路径上**：
   引擎重载了，但 RAM 里的 swap patch/显示状态是上一次飞行的残留。

9. **落点安全检查清单**：你们 hook 一个函数前，会检查哪些条件
   （FS ready / 栈余量 / 中断上下文 / cache / 返回值契约）？有没有成文的 checklist？

---

## 7. 关于绿屏（3.1）的补充

你建议"查 plane-enable 或 `sec`/image 字段在 wake 时停在半状态，并在 entry reset"。
我们的排除数据（真机日志）：

| 嫌疑 | 证据 |
|---|---|
| LUT | `apcalls=0`（apply 从未被调用） |
| OSDOFF | `osdarm=0`（从未 arm），`osd0=0x10001`（bit0=1，OSD 在位） |
| pix_guard | `pix=0`（首次通过） |
| UI 状态 | `page=0`、`mode=NAV`（entry reset 生效） |

现象：**只有 video/live-view 平面是均匀绿色**；相机自己的 OSD 与原生菜单完全正常。
我们只写 OSD0，从不写 video 平面。

如果你们的 entry reset 里有"video 平面重新 enable"或"image 结构清 unit/plane 位"的步骤，
能不能描述一下顺序？这是我们目前唯一没有方向的 P0。

---

## 8. 其他

- 我们同意分阶段开源。`CAPTURE-LUT-SPEC.md` 这种"契约先行"对我们帮助很大，
  比源码更直接可用。
- 你们的页面/文档结构我们暂时没有改动建议；如果之后整理 `contrib`，
  我们愿意把上面四项整理成可直接引用的章节。
- 我们这边所有结论都有真机日志或字节级证据，仓库是 `FuchaZ/gx9-nova-lab`。
  涉及地址的结论都标注了证据等级，欢迎对照。
