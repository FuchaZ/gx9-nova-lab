# LUT 菜单界面（navv6 页 11）交付报告

> 2026-12-09 · 菜单侧实现 · 未提交 commit（改动留在工作树）
> 只做菜单侧，**未实现 `nav_lut_apply`**（图像侧，按分工归主会话）

---

## 1. 一句话结论

`nav_lut.c` + LUT 页（页 10，1 行 `Live LUT`，16 值 = `Off` + 15 名字）+ `LUT_IDX` 持久化已完成，
**五套门禁 1427 项全部 0 失败**，产物 **212596 B / sha256 `9bae49faae5dab534ab3d0d8362aa4706cd5baac9946f0201a0c7d95a07943d8`**。

构建脚本退出码仍为 1，原因是 `test_navv4_osdoff.py` 缺少 `out/ramdump/A1-liveview.BIN`
（**改动前就缺**，基线同样卡在这里），与本次改动无关。

---

## 2. 改动的文件

| 文件 | 性质 | 内容 |
|---|---|---|
| `port/gx9/navv4/nav_lut.c` | **新建** | 文件读取 + 选择 + 持久化（`nav_lut_apply` 未实现） |
| `port/gx9/navv4/nav_pages_v4.c` | 改 | 新增 `R_LUT` / `lut_values()` / 动态取值分支 |
| `port/gx9/navv4/nav_pages_v4.h` | 改 | `NAV_MAX_PAGES` 10→11，新增 `NAV_LUT_PAGE` |
| `port/gx9/navv4/navanav.c` | 改 | `MAX_PAGE` 9→10，`NAV_LUT_PAGE_IDX`，确认时提交 LUT |
| `port/gx9/navlib/nav_store.h` | 改 | `NAV_STORE_N` 4→5，`NAV_STORE_LUT 4` |
| `port/gx9/navlib/nav_store.c` | 改 | 键表加 `LUT_IDX`（max 32，def 0） |
| `port/gx9/navv4/build_navv4.sh` | 改 | 编译 + **两处**链接加 `nav_lut.o` |
| `port/gx9/cjk/lang/en.txt` / `zh.txt` | 改 | `LUT` / `Live LUT` / help |
| `port/gx9/navv4/v4-edits.patch` | 重算 | `nav_pages_v4.c` 5→6 hunk；`navanav.c` 22 hunk |
| `port/gx9/navv4/check_navv4.py` | 改 | `PAGE_STRINGS_V6`、hunk pin 6、`NAV_STORE_C_SHA` |
| `port/gx9/navv4/test_navv4_pages.py` | 改 | 页数、`SAME_BY_DESIGN`、标题带反转 |
| `port/gx9/navv4/test_navv4_edit.py` | 改 | `pages=10`→`11` |
| `port/gx9/navv4/test_navv5_pages.py` | 改 | `LAST_V5`/`V5_PAGES` 范围、探针加 `nav_lut.c` |
| `port/gx9/navv4/build_navv4_local.sh` | 改 | echo 页数说明 |

**未触碰**：`keyswallow.c`、`code_patch.c`、`nav_camset.c`、任何 IP/图像代码。

---

## 3. 页面 / 行 / 值

| 项 | 值 |
|---|---|
| 新页索引 | **10**（第 11 个内容页，`NAV_LUT_PAGE`） |
| 页标题 | `LUT` |
| 行数 | **1** |
| 行标签 | `Live LUT` |
| 值数 | **16**（`Off` + 15 个记录名），上限 `UI_MAX_CHOICES` 20 |
| help | `3D LUT in the camera's own colour stage; SET applies it live` |
| 全局模型 | 11 页 / 47 行 / 417 值 |

15 个名字按文件顺序：Flashback Gold、Fuji C200、GL200、GOLD200、HASSELBLAD Blue、
Kodak 2383、Kodak 5203、Kodak 5207、Kodak 5219、Leica M9、Polaroid 600、Portra400、
PT400、RetroCINE、Ultramax 400。

> 无卡文件时该行显示单个值 `No NOVALUTS.BIN`（不是空列表），页面仍可打开、可解释自己。

---

## 4. `nav_lut.c` 的实现要点

### 4.1 用流式 API 而不是 `p_file_read`

`p_file_read()` 从文件**开头**读进调用者的缓冲，用它读第 i 条记录就要读 `8 + i*2212` 字节
（最后一条要 32 KiB），而 payload 没有 32 KiB 栈。`p_fopen`/`p_fseek`/`p_fread`/`p_fclose`
（`fw.c:129-133`，`plat_gx9.h:47-48`）支持定位，正是任务要求的"按需 seek 读"。

### 4.2 只存名字，表按需读

- `.bss`：32 个名字（`32*20 B`）+ 一个 2187 B 表缓冲 ≈ **2.5 KiB**
- 不缓存 15 张表（那要 32 KiB）
- `nav_lut_table(i)` 每次重新 open/seek/read/close，**非重入**（头文件已声明无堆、单缓冲）

### 4.3 失败关闭

文件缺失 / 头不是 `NLUT` / 记录长度 < 2211 / 名字为空 → 该条不计入，`nav_lut_count()` 返回 0。
所有路径都 `p_fclose()`（`fw.c:129` 只允许一条流同时打开）。

### 4.4 组号过滤

只收 `+20 == 11`（`LUT_GROUP_CARD`）的记录，与 `feat.c` 的语义一致。

---

## 5. 门禁结果

```
393 checks, 0 failed          ← check_navv4.py
406 checks, 0 failed  (52.0s) ← test_navv4_edit.py
 38 checks, 0 failed          ← test_navv4_store.py
423 checks, 0 failed  (78.8s) ← test_navv4_pages.py
167 checks, 0 failed  (55.5s) ← test_navv5_pages.py
```

合计 **1427 项，0 失败**。

产物：

```
port/gx9/navv4/out/navv4.bin   212596 B
sha256 9bae49faae5dab534ab3d0d8362aa4706cd5baac9946f0201a0c7d95a07943d8
```

> `out/GX9LDR_NAVV4.BIN` 我已手动从中间产物拷入（脚本第 164 行的 `cp` 被 osdoff 崩溃挡住），
> 两者 sha256 相同。

---

## 6. 遇到的坑（按发现顺序）

### 6.1 `key_match` 是纯前缀匹配 → 配置项要按长度倒序

（这是上一轮 AWAY 的教训，本轮 `LUT_IDX` 不涉及 CFG，但 `nav_store` 的键是**整行匹配**，
`LUT_IDX` 与 `LANG_IDX` 不冲突，无需排序。）

### 6.2 构建脚本有**两处**链接命令

我一开始只改了主链接，第二次"确定性检查"的独立链接仍缺 `nav_lut.o`，
报 `undefined symbol: nav_lut_count`。**两处都要加。**

### 6.3 `navanav.c` 不 include `nav_pages_v4.h`

它通过 `ui.c` 间接使用页面模型，所以 `NAV_LUT_PAGE` 在那里不可见。
改用 `navanav.c` 自己的 `NAV_LUT_PAGE_IDX`，并在注释里说明原因。

### 6.4 主机探针要单独编译 `nav_lut.c`

`test_navv5_pages.py` 的 V1 用主机 clang 编译 `nav_pages_v4.c` 做模型转储，
新增的 `nav_lut_count/name` 调用让它链接失败。加了 `-DNAV_LUT_HOST` 分支：
主机侧用桩函数（无卡 → `count 0` → 显示 `No NOVALUTS.BIN`），payload 侧走真实平台。

### 6.5 **我改错了 LUT 的中文译名**（用户指出）

一开始 `zh.txt` 写 `LUT = LUT`，被 `test_navv4_pages.py` / `test_navv5_pages.py` 的
"标题必须被翻译"检查判失败。我当时的处理是把它译成「色彩查找」让测试通过——**这是本末倒置**。

用户指出后已改回 `= LUT`，并改为在测试里加白名单：

```python
# Titles that ARE the translation: technical abbreviations the pack keeps verbatim.
SAME_BY_DESIGN = {"LUT"}
```

同时把像素检查也反过来：标题中英同形的页面，**不该**因语言包而重画标题带。

### 6.6 `NPAGES - 1` 的语义漂移

`test_navv5_pages.py` 里有三处用 `NPAGES - 1` 表示"最后一页 = About"。
新增 LUT 页后 `NPAGES - 1` 变成 10（LUT 页），三处断言全错。
引入 `LAST_V5 = 9` / `V5_PAGES`，把 navv5 的约束限定在 4..9，LUT 页归 navv6。

### 6.7 navv5 的"值不许自创"规则不适用于 LUT 页

`unknown = [... for p in range(FIRST_V5, NPAGES)]` 会把 LUT 页的
`No NOVALUTS.BIN` 当成"自创词"。LUT 的值来自卡文件，本就不该受 navv5 的规则约束，
改为 `V5_PAGES` 范围后解决。

---

## 7. 需要主会话知道的事

| # | 事 | 说明 |
|---|---|---|
| 1 | **`out/ramdump/A1-liveview.BIN` 缺失** | `test_navv4_osdoff.py` 因此崩溃，构建退出码 1。**改动前就缺**，需补该夹具才能跑全绿 |
| 2 | `nav_lut_apply` **未实现** | 按分工归图像侧；`nav_lut_table()` 已可用 |
| 3 | 产物已手动拷到 `out/GX9LDR_NAVV4.BIN` | 因上述崩溃跳过了脚本的 `cp` |
| 4 | `nav_store` 从 4 槽变 5 槽 | `NAV_STORE_N` 变了，`NAV_STORE_C_SHA` 已同步 |
| 5 | 页数 10→11 影响面 | 任何硬编码 `pages=10` / `NPAGES - 1` 的地方都已扫过 |
| 6 | **未提交 commit** | 改动全在工作树 |
