# 早八点汇报 · 第二轮：NOVA 菜单移植（2026-12-12）

> 你睡前让我"看当前项目区遇到的问题，做静态分析，尽量掌握能帮上后续 NOVA 菜单移植的信息"。
> 下面是结果。**全程只读**：未改代码、未构建、未写卡、未碰相机。

---

## 一、最重要的两件事

### 1. 菜单内重启白屏的根因，找到了，而且是一行修复

不是 pix_guard、不是页模型、不是 OSD，是 **`rec_load()` 的读取时机竞态（TOCTOU）**。

**证据（两份真机日志逐字段）**

```
rec=... idx=0 ... front=0x09A2C800 back=0x09DB0800 pshown=0x09A2C800 pfix=2   ← entry 时刻
probe=1 n=60 flips=11 dAB=0                                                  ← 之后 960ms 翻 11 次
PL0 out=0 sel=6 addr=0x19DB0800 w=864 h=480                                  ← probe 结束时真实上屏
```

- `0x19DB0800 & ~0x10000000 = 0x09DB0800 = **back**`（不是 front）
  ⇒ **我们画的是 FB_B，实际在屏上的是 FB_A**。
- `dAB=0` ⇒ front/back 像素**完全相同**，所以「比较内容判断哪个在上屏」这条路**走不通**。
- `composed=1`、`intact=17/17` ⇒ **我们画的 buffer 是干净的，只是不在屏幕上**。

**根因那行代码**（`navanav.c:2524`）：

```c
st.h_exp = compose(r.front, r.stride);   // 用 entry 时刻的 r.front 画一次
st.composed = 1u;                        // 然后就把"已画好"交出去
```

进主循环后，**只有 `st.repaint` 置位才会重画**，而第一次 swap 时它是 0
⇒ 整场停在那张按快照画的画面上。相机随后翻页（平均 87 ms 一次），画面就没了。

**修复：加一行**

```c
st.h_exp = compose(r.front, r.stride);
st.composed = 1u;
st.repaint = 1u;      // ← 让第一次真实 swap 用当帧新鲜的 r.front 重画
```

> 顺便解释了两个旧疑问：
> - **为什么 `SETTLE` 加深没用**：它只是把"读快照"的时刻往后推，不改变"读一次定死"的结构，
>   只换了个抽签时刻——所以"第一次正常、第三次白屏"。
> - **`osd0` 的 bit0 两次白屏取值不同**（0 和 1）⇒ **OSD 使能位不是白屏的决定因素**。

### 2. 移植的真正瓶颈只有一个：`nav_camset`（写相机）

菜单的显示/交互/持久化**都已经成型**，唯独"把菜单里的值写回相机"还是骨架。

| 层 | 状态 |
|---|---|
| 页面数据 `nav_pages_v4.c` | ✅ 纯数据，11 页 / 48 行 |
| 绘制/交互 `navanav.c` | ✅ 真机可用 |
| 持久化 `nav_store_v4.c` | ✅ ADOPT/COMMIT，写后回读 |
| **相机设置 `nav_camset.c`** | ⚠️ **SKELETON，12 行里只有 3 行有 setter，`verified` 全 0** |
| 崩溃保险 `fuse.c` | ✅ 64 B + CRC32，ARM→READY |

**三个已定位的 setter（表已补进 PROGRESS）**

| 页/行 | 块内偏移 | setter | 值寄存器 | 宽度 | 范围 |
|---|---|---|---|---|---|
| Metering Mode | `0x070` | `0x04016008` | **r1** | halfword | 0..2 |
| Focus Mode | `0x1D0` | `0x040265CC` | r0 | byte | 0..3 |
| Picture Quality | `0x067` | `0x04026C78` | r0 | byte | 0..6 |

顺带推算出 **`eep_ow_a` 的运行时基址 = `0x03EA0000`**（`0x03EAF000 - 0xF000`）。

---

## 二、三条"改判"，省掉以后白跑的时间

| 原以为 | 实际 | 依据 |
|---|---|---|
| `0x0612A410`（工作副本）是"唯一剩余的**静态**缺口" | **它是纯 RAM**，不在任何镜像里，三个组件对它零引用 ⇒ **必须真机 dump** | 地址超出 `postboot5` 末尾 `0x05570000` |
| 可以用固件默认值验证那三个偏移 | **不行**：`eep_ow_a` 只有 **2%** 字节非零，三个字段处**全是 0** ⇒ "偏移对"与"偏移错但碰巧是 0"无法区分 | 实测 `3,862/131,072` 非零 |
| `mp4ed_50p_100mbps` 走"第三条生成路径" | **不是**：它的编号走循环变量 `r7`（`mov r2,r7`），映射表里**已正确收录** | `at=0x053e1124/113c/116e` |

---

## 三、把两条线接上了（这条最重要）

`nav_pages_v4.c` 里 Video 页的注释写得很直白：

> **"Touches no camera state ... selecting a value only changes what the row shows until a camera-state writer is wired"**

而这 8 行里有 4 行**正是规格主线要的东西**：

| 行 | 值表 |
|---|---|
| `Hidden quality` | `Camera menu` / `FHD 60p·30p·24p 200M ALL-I` / `FHD … 100M` / `FHD … 50M` |
| `4K bitrate (experimental)` | `Camera (100)` / `125` / `150` / `200 Mbps` |
| `Open gate` | `Off` / `4:3 24p` |
| `4K 24p` | `Off` / `24.00p (crop)` / `23.98p full width` / `24.00p full width` |

⇒ **菜单外壳已经现成，缺的只是"写相机"这一层。**
而那一层的靶子，昨晚已经定位到**表与函数级**（`table[0x08A97368]` + `sb` 分支）。
**菜单移植和规格解锁不是两条路，是同一条路的上下半段。**

---

## 四、本轮新增的可复用资产

| 文件 | 内容 |
|---|---|
| `out/analysis-restart-blank-rootcause-2026-12-12.md` | 白屏根因：TOCTOU 证据链、三个修复方案、一行修法 |
| `out/analysis-nova-port-interfaces-2026-12-12.md` | 移植接口盘点：分层表、camset 三个 setter、三条改判、Video 页真相 |
| **`out/gx9_menu_pages.json`** | **菜单地图**：11 页 / 48 行 / 32 个值表（纯数据，改菜单时不用再读 564 行源码） |
| `PROGRESS.md` §61/§62 | 上述两项的完整记录 |

**另外发现一处潜伏 bug**：`nav_pages_v4.c` 的 `INFO[]` 写 `{ "LUT", 1 }`，
但 `PAGES[]` 的 `NA(R_LUT)` = **2**（`Live LUT` + `LUT strength`）。
当前**零风险**（`nav_page_get()` 在 `ui.c`/`navanav.c` 里 0 次调用，`INFO[]` 很可能被链接器丢弃），
但以后谁用它取行数就会在 LUT 页少画一行。修法：改成 `{ "LUT", 2 }`。

---

## 五、建议的动作顺序

| 序 | 动作 | 代价 | 性质 |
|---|---|---|---|
| 1 | 加 `st.repaint = 1u`（白屏） | 一行 | 改代码 |
| 2 | 改 `INFO[]` 的 LUT 为 2（潜伏 bug） | 一行 | 改代码 |
| 3 | 真机单字段差分，把 camset 的 `verified` 变 1 | 需真机 | 需相机 |
| 4 | 真机 dump `0x0612A410` 找剩下 4 行 | 需真机 | 需相机 |
| 5 | 要让 Video 页 4 个规格行生效 → 接通 `table[0x08A97368]` | 见昨晚报告 | 主线 |

> 前两项都可以在**不碰相机**的情况下做完并跑离线全量构建验证。

---

## 六、诚实说明

- 本轮**没有改任何代码**，所有修复建议都**未实测**。
- `PL0 sel=6` / `out=0` 的语义**未确认**。
- camset 的三个偏移**静态无法验证**（§二 已说明原因），`verified` 必须保持 0。
- 上游 `test_nav_pages.c` 的 `NEW_ROWS_MIN 3` 与 navv4 现实不符（多页 < 3 行），
  **不要直接搬来跑**，会得到一堆假失败。
