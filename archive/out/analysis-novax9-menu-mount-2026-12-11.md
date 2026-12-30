# novax9 菜单挂载逆向（v0.1.0 / v0.1.3-beta，2026-12-11）

> 对象：`<项目区>\novax9`（v0.1.0 发布物）与 GitHub `hoangphi01/novax9`
> v0.1.3-beta 的 `GX9LDR.BIN`。**只读二进制分析，未上机、未运行其 payload。**
> 本文回答“novax9 的菜单挂载是怎么实现的、有哪些线索、能不能借”。

---

## 0. 一句话

novax9 的菜单不是走我们 N12 的 **swap funnel `0x0480A442`**，而是：

- **key site `0x041B5C12`** → 自己的 key hook（菜单状态机）；
- **UI/显示函数 `0x041D82C8`** 和 **`0x041D82C8+0x80`（`0x041D8348`）** → 自己的显示 wrapper / trampoline；
- **LUT callsite `0x0403F31E`** → 自己的 LUT hook；
- 每个站点都**校验原字 + `0x043268E0` cache clean**；
- **没有** `0x0480A442`，也**没有看到 `acre_tsk`/任务创建**。

它直接在现有 key/显示任务里跑 hook，所以菜单挂载很直接；代价是没有任务隔离，UI/显示/LUT 路径被一起改，正是它 AF 拉伸、保存照片用旧 film 这些 bug 的来源。

---

## 1. 本地文件夹与上游版本

`<项目区>\novax9` 只有 5 个发布文件，**没有源码、没有 `.git`、没有隐藏目录**：

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | 206,688 B / `d72fbdb1e3c503ff39f42454c093a5917367fd36d06b69988962044d831a87af`（v0.1.0） |
| `NOVALUTS.BIN` | 721,120 B / `bd14acf9…`（326 表 NLUT） |
| `MC282.upd` / `MC282e.upd` | 102,538,240 B / `e74d9bc9…`（同 hash） |
| `gx9_setpolicy.py` | 15,743 B / `0b182759…` |

GitHub Releases 还有：

| tag | GX9LDR.BIN | 说明 |
|---|---|---|
| v0.1.0 | 206,688 B / `d72fbdb1…` | 首个可用版；菜单 + 96 films；AF 半按拉伸、LUT/保存照片问题 |
| v0.1.1 | 206,760 B / `4d98f326…` | card-only；修 AF 半按拉伸；但 LUT 回归 |
| v0.1.2 | 206,752 B / `b3f623ba…` | card-only；回退 0.1.1，恢复 LUT；AF 问题回来 |
| v0.1.3-beta | 206,812 B / `99d454a9…` | card-only；修“保存照片用旧 film”；AF 问题仍记为 known issue |

**v0.1.3 与 v0.1.0 的菜单 hook 站点完全相同**（扫描 `movw/movt` 得到同一组地址），只是重链接后函数地址平移。也就是说：**菜单挂载架构从 0.1.0 到 0.1.3 没变；变的是 LUT/几何/保存照片。**

> v0.1.3 是 card-only，但它仍依赖 novax9 1.6 固件里的 loader（`0x8407D06A`）。
> 本机现在是 1.5 / program 0x0153、`0x8407D06A` 是官方 `8d f1 87 fb`，**不能直接拿 v0.1.3 卡上跑**；
> 只作为逆向参考。

---

## 2. 启动链

固件侧（novax9 1.6）只有两处相关：

- `0x8407D06A` 官方 `bl 0x8420A77C` 被改成 `bl 0x847E0000`（novax9 loader）；
- `0x847E0000` 的 loader：读 `a:\GX9LDR.BIN` 到 `0x04758000`，校验 `GXLD`、size、entry，
  clean/invalidate，`bx base+entry`；完成后尾调原 `0x8420A77C`。

Payload 头：

```
47 58 4c 44  "GXLD"
60 27 03 00  size = 0x32760 (206,688)
0d 00 00 00  entry = 0x0d  (Thumb 指针；代码实际从 0x0475800c 开始)
```

入口 `0x0475800c`：

1. 清 BSS：`0x0478A760..0x047B1DD8`；
2. `b.w 0x0475BCB2`（startup）。

---

## 3. startup 装了哪些 hook（v0.1.0 地址）

`0x0475BCB2` 先检查显示/UI 状态，然后逐个装 hook。每个都是：

- 读站点原字（两个 16-bit），拼成 32-bit；
- 与预期原字比较；
- 计算 Thumb BL 到 payload 函数；
- 写回两个 16-bit；
- `blx 0x043268E0`（cache clean）。

| 站点 | 原字 | v0.1.0 目标 | 作用 |
|---|---|---|---|
| `0x0403F31E` | `0xFB37F7FF`（`ff f7 37 fb`） | `0x0475C398` | LUT apply callsite |
| `0x041B5C12` | `0xFE48F7FF`（`ff f7 48 fe`） | `0x0475CA58` | key scan site → 菜单输入 |
| `0x041D82C8` | `0x6AC04889` | `0x0475C1E4` | UI/显示函数 → 菜单状态 trampoline |
| `0x041D8348`（`0x041D82C8+0x80`） | `0xB85EF689` | `0x0475C208` | 显示函数 wrapper → 画菜单 |

> `0x041D82C8` 官方函数开头是 `ldr r0,[pc,#0x224]; ldr r0,[r0,#0x2c]; cbnz ...`，
> 读 `0x041D84F0` 结构并走 UI/显示状态机；`0x041D8348` 官方是 `b.w 0x84061408`。
> 两者都是 UI/显示路径，不是 swap funnel。

### 3.1 key hook（`0x0475CA58`）

- 先 `blx 0x041B58A7`（原 key scan `0x041B58A6`）；
- 计数 `0x047A FC90`；
- 调 `sub_040B8` / `sub_0441C`；
- 读 `0x062191A8`（键结构）到 `0x047A FD3C`，与旧掩码 OR 到 `0x047A FD40`；
- 处理 prev/next/back/SET/AF-AE 等 key bit，维护菜单状态；
- 文档明确：**hold DISP** 打开菜单，SET 应用。

### 3.2 显示 wrapper（`0x0475C208`）

- 调 `0x04061408`（`0x041D8348` 的原目标）；
- 读 `0x05F8D8A0`（显示结构）的 `+4/+8/+0xC/+0x10/+0x14`，校验 width/height/stride/几何；
- 读/存 `0x07F981A8/AC`（显示记录 `0x07F98198` 的 `+0x10/+0x14`）；
- 通过 `sub_03872`/`sub_03926` 画菜单/填充；
- `0x0475B2A2` 保存/恢复记录字段，设置菜单状态 `0x047A AAD0 = 3`。

### 3.3 LUT hook（`0x0475C398`）

- 计数 `0x047A C8BC`，设置 `0x047A C8B8 = 0x1E`；
- 若索引不在范围，`bx 0x0403E991` 原 LUT 函数；
- 否则选表、`sub_01832`、`0x0432688C` cache clean、`blx 0x0403E990`、恢复；
- 这是颜色/LUT 路径，不是菜单。

---

## 4. 为什么菜单挂载“感觉好”

- 它**直接包住 UI/显示函数**（`0x041D82C8` / `0x041D8348`），不依赖 swap funnel 的时序，
  所以菜单 overlay 只要显示函数跑就能画；key hook 也直接接在 key scan 上。
- 它**不创建任务**（没有找到 `0x03FC2820`/`acre_tsk` 的直接引用），所有工作都在现有
  key/显示任务里；没有任务调度/等待，所以“插上/冷启动后有菜单”很直接。
- 代价：
  - 改的是 UI/显示路径，AF 半按几何、OSD/显示状态容易受影响（v0.1.1 的 AF 拉伸 bug）；
  - LUT 签名/缓存更新不完整（v0.1.3 的“保存照片用旧 film”）；
  - 没有 `NOVA.RUN` 熔断/任务隔离，出错就是相机行为异常。
- 这与 release 记录一致：0.1.1–0.1.3 修的是 AF/LUT/保存照片，**菜单 hook 点没变**。

---

## 5. 与我们的 N12 / 上游 NOVA 对比

| 项 | 我们 N12（当前） | novax9 | 上游 NOVA（GX80） |
|---|---|---|---|
| 菜单显示 | **swap funnel `0x0480A442`** + OSD/守卫 | **UI/显示函数 `0x041D82C8`/`0x041D8348`** wrapper | 显示/OSD 自己的任务 + hooks |
| 菜单输入 | key hook `0x041B5C12` | key hook `0x041B5C12` | key_after/key hook |
| LUT | apply hook `0x0403E990` / callsite | callsite `0x0403F31E` | ip_tramp / builder |
| 任务模型 | entry 同步 `dly_tsk(SETTLE)` + install/compose | **无任务**，全在 hook 里 | **entry 只 `acre_tsk`，任务等 `fw_ready`** |
| 菜单打开 | 卡安装后显示；N12 可 AF/AE 重开 | **hold DISP** | hold DISP / 安全启动 |
| 崩溃隔离 | FUSE/IDGATE/SAFE | 无 | `NOVA.RUN` 熔断 + 任务 |

**结论**：

- novax9 的菜单挂载思路（显示函数 wrapper + key hook）可以借鉴，但它**直接把 UI/显示函数
  改写**，是它 bug 的来源；不建议直接替换我们已经真机验证的 N12 swap funnel 路径。
- 如果要做“hold DISP 打开菜单”，key hook 站点和键结构我们已经掌握，可以加一个
  DISP 长按分支；不需要搬 novax9 的显示 wrapper。
- 如果要做“卡一插就自动出菜单”，novax9 不是答案（它也是 hold DISP）；上游 NOVA 的
  **entry→task→fw_ready** 才是更干净的结构，和我们的 auto-boot loader 方向一致。

---

## 6. 证据与边界

| 路径 | 内容 |
|---|---|
| `<项目区>\novax9\GX9LDR.BIN` | v0.1.0 payload 206,688 B / `d72fbdb1…` |
| `<项目区>\_recon\novax9-v0.1.0\dec\program.bin` | 1.6 program（loader `0x847E0000`） |
| `<repo>\out\fw15\program.bin` | 官方 1.5（对照 `0x041D82C8`/`0x041D8348` 原函数） |
| GitHub `hoangphi01/novax9` releases | v0.1.1/0.1.2/0.1.3-beta card-only；release notes |
| v0.1.3 `GX9LDR.BIN` | 206,812 B / `99d454a9…`（本地临时下载，只做 diff） |

**边界**：novax9 源码未公开；以上是 payload/固件二进制静态分析，未上机运行。
`0x041D82C8`/`0x041D8348` 的精确函数语义（UI task 还是 OSD update）仍按“UI/显示函数”表述；
菜单具体 key bit（DISP）来自官方文档 “hold DISP”，未逐位验证。

---

> 本文不修改 novax9 发布物、不改相机、不刷固件；v0.1.3 只用于对比。
