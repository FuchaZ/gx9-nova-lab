# GX9 最小原生插件 loader（A 方向原型）

> 2026-12-06 · **纯离线，未连接相机、未刷写**
>
> 产物：`out/GX9MIN.bin`（493 B loader）、`out/GX9MINPLUGIN.bin`（26 B dummy 插件）
>
> 关联：`out/analysis-github-recon.md` §4A、`out/analysis-auto-trigger.md` §7

---

## 0. 一句话

用上游 `flickering-star` 文档里的 GX9 **原生文件 API**，做出了一个 **493 B** 的 flash loader：
从 `a:\GX9.PLG` 读插件 → 校验 `GX9P` 头 + CRC32 → 跳到 `0x84770000` 的插件入口；
任何一步失败就调原函数返回。**这不是可刷包，只是证明“1–2 KB loader + SD 插件”这条路能成立。**

---

## 1. 为什么值得做

| 现状 | 目标 |
|---|---|
| `GX9_auto.bin` 的 blob 是 **10,705 B**，包含 `cube.c` / `lut3d.c` / fs 包装 / trampoline | flash 里只放 **<1 KB** 的 loader |
| 每次改 LUT 代码都要重新造包、刷机 | LUT 代码作为 `.PLG` 放 SD 卡，换卡即换代码 |
| hook 挂在 `0x83F7901E`（四条维护路径总入口） | loader 可以更小、更快、更容易证明“失败必返回” |

上游文档 `docs/gx9-lumimod-reference.md` 明确说他们已经有一个 **1,316 B** 的 GX9 原生插件加载器
（1,286 B resident integration + 44 B post-UPD wrapper），使用 ThreadX 原生 path/open/read/close。
但 `gx9-sd-boot.md` / `gx9-plugin-resident.md` / `research/gx9_native_plugin_loader.c` 在公开仓库和 3 个 fork 里都 404，
所以只能按文档里的 API 地址自己复现。

---

## 2. 四个原生文件 API（1.5 反汇编确认）

上游给的是 **Thumb 指针（奇数）**，反汇编/调用要按 `& ~1` 取偶数入口。

| 操作 | linked | 运行时 | 签名（由 1.5 调用点推出） |
|---|---|---|---|
| `parse_path` | `0x040ebb49` | `0x840ebb48` | `int (const char *path, void **drive, const char **relpath, u16 *index)` |
| `open` | `0x0409a0a5` | `0x8409a0a4` | `int (void *drive, void **file, const char *relpath, u32 flags)` |
| `read` | `0x03fef621` | `0x83fef620` | `int (void *file, void *buf, u32 len, u32 a3, u32 a4, u32 *count)` |
| `close` | `0x04098137` | `0x84098136` | `int (void *file, u32 flags)` |

- `parse_path`：返回 0 成功、`0xA402` 失败；写 `*drive`（drive 对象指针）、`*relpath`（相对路径指针）、`*index`（u16）。
- `open`：返回 0 成功、`0xA401`/`0xA301` 失败；写 `*file`。
- `read`：返回 0 成功，`*count` 单独返回字节数；上游文档写“status return separate from byte count”。
- `close`：flags 传 0。

调用点参考：
- `parse_path` 有 9 个调用者（包括 `0x847F3F70/0x847F4048/0x847F4332`，postboot1 侧）。
- `open` 有 4 个调用者；`read` 1 个；`close` 4 个。
- `0x840B5B34` 这一组调用点展示了 `parse_path → open(flags 0x800 / 0x200) → read → close` 的完整用法。

### 尚未确认的参数

| 项 | 目前用的 | 依据 | 风险 |
|---|---|---|---|
| `open` flags | `0x0401` | 上游文档“Existing/read-only flags 0x0401” | 1.5 自己的调用点用 `0x800` / `0x200`；可能需要按错误码 `0xA405` 重试 |
| `read` 的 `a3` / `a4` | `0` / `0` | 调用点把 `r3` 设为 `sl`、栈上放 `r7`/`&count`；未逐项确认 | 如果 `a3` 是 offset，传 0 可能只读到文件头 |
| `read` 的 count 位置 | 第 6 个参数 | 上游文档“second output word is count” | 需要真机/模拟确认 |

> 这三项是“能不能真跑”的关键，当前原型只证明**代码形态和大小**，不证明 API 语义。

---

## 3. loader 行为

```
gx9_min_entry():
  parse_path("a:\GX9.PLG", &drive, &rel, &idx)
  open(drive, &file, rel, 0x0401)
  read(file, 0x84770000, 0x80000, 0, 0, &count)
  close(file, 0)
  if 头合法 && crc32(payload) == hdr.crc:
      cache_sync(0x84770000, hdr.size)
      jump(0x84770000 + hdr.entry | 1)
  最后调原函数（auto: 0x841B5DBC；cube: 0x83F7BF94）
```

- 插件区 `0x84770000..0x847F0000`（512 KiB），在 loader 自己的 `.work`（~0x8476907c 结束）之后。
- 失败路径：parse/open/read/close/头/CRC 任一失败 → 不跳插件 → 调原函数；不会阻塞开机。
- 插件入口返回后，loader 继续调原函数；如果插件不返回，原函数不会执行（插件自己负责）。

### 插件格式（小端，24 字节头）

| 偏移 | 字段 | 值 |
|---|---|---|
| 0 | magic | `0x50395847`（`GX9P`） |
| 4 | version | 1 |
| 8 | load | `0x84770000` |
| 12 | entry | `0x20`（代码从 `0x84770020` 开始） |
| 16 | size | 头 + payload 总长 |
| 20 | crc | payload 的 CRC32（zlib 一致） |

dummy 插件的 payload 只有 2 B（`bx lr`），用于证明头和入口偏移正确；真正的 LUT 插件以后单独构建到 `0x84770020`。

---

## 4. 构建/校验结果

```bash
python tools/gx9_minbuild.py check    # 编译 + 校验，不写文件
python tools/gx9_minbuild.py emit     # 写 out/GX9MIN.bin + out/GX9MINPLUGIN.bin
python tools/gx9_minbuild.py dasm     # 打印 loader 反汇编
python tools/gx9_minbuild.py check --cube   # 原函数切 0x83F7BF94
python tools/gx9_minbuild.py check --flags 0x800  # 改 open flags
```

| 项 | 结果 |
|---|---|
| loader 大小 | **493 B**（`0x1ED`），远低于 2 KB 上限 |
| loader 入口 | `0x84758000`（`gx9_min_entry`） |
| dummy 插件 | 26 B（24 B 头 + 2 B `bx lr`），入口 `0x84770020` |
| 未定义符号 | 无 |
| 反汇编调用链 | `parse_path` / `open` / `read` / `close` / 插件 `blx` / 原函数 `blx` 全部存在 |
| 分支/常量白名单 | 全部通过（只允许四个 API、原函数、插件区、自身 blob） |
| CRC32 | loader 与 zlib 一致的反射 CRC32；dummy 头 crc `0x865ebf3a` |
| stack usage | 未单独量化；loader 只有几个局部指针 + count，远小于 cube loader |

产物：

```
out/GX9MIN.bin        493 B  sha256 1bc1c6847bff84585a30d474e4e49dc5831aef082e6ab982aa1efadb5f851213
out/GX9MINPLUGIN.bin   26 B  sha256 835eef8d188334af4d99c8f423b07a42bc9ed1cba48e8e8b32db9daf2ff9eacc
```

---

## 5. 未完成 / 风险

| # | 项 | 级别 | 说明 |
|---|---|---|---|
| 1 | `open` flags / `read` a3/a4/count 语义 | **B** | 目前按上游文档 + 调用点推断；必须真机或 Unicorn 确认 |
| 2 | 真实 LUT 插件 | **未做** | 目前只是 dummy `bx lr`；真正的 cube 解析/LUT 打包要单独链接到 0x84770020 |
| 3 | 插件 ABI / BSS / relocation | **未定** | 当前插件是扁平 blob、无 `.bss`/relocation；真插件要定义 BSS 清零、数据段、cache 顺序 |
| 4 | 把它接到 `0x83F79020` 并造包 | **未做** | 本原型没有改 `gx9_patch.py`、没有造可刷包 |
| 5 | 四条维护路径总入口风险 | **A** | 如果最终仍挂 `0x83F79020`，blob 跑飞会让 SD 更新/service/降级/回放一起失效；`analysis-boot-recovery.md` §3.6 |
| 6 | 恢复手段 | **未定** | `program` 是 Linux bootloader；没有已知的硬砖恢复 |

**结论：493 B 证明“loader 可以做小”，但还不能替代 `GX9_auto.bin` 去刷。**
下一步必须先把 1 和 3 验证掉，再谈把 LUT 插件放上 SD。

---

## 6. 下一步

1. **验证 API 语义**：用上游 `gx9_sd_update_route_verify.py` 的 Unicorn 方法，或写一个最小 Unicorn 脚本，
   用真实 `program.bin` 调 `parse_path/open/read/close`，确认 flags 和 read 参数。
2. **构建真实 LUT 插件**：把现有 `gx9_cube.c` 的 cube/lut3d 层链接到 `0x84770020`，
   加 `GX9P` 头 + CRC；loader 只负责读/校验/跳转。
3. **离线对拍**：用 `gx9_cube_test.py` / `gx9_pkgdiff.py` 验证插件内容；先不刷。
4. **再决定 hook 点**：如果 B 的三键门能解，优先保留三键（更安全）；如果解不了，再考虑 auto + 小 loader。
