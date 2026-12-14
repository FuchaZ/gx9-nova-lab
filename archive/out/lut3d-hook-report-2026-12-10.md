# LUT3D_HOOK 静态实验分支报告（2026-12-10）

> **任务**：为本地 v8 载荷准备一个**默认关闭**的 `LUT3D_HOOK=1` 实验分支，参照兄弟项目 navv13 的
> “调用点钩 + 8 B 跳板 + relay”，并补齐 LUT packer/hook 的静态测试。
>
> **边界（已遵守）**：只读/静态；**不真机、不刷写、不出卡**；**未改主工作树**
> `<兄弟工作树>`；**未改现有 `LUTAPPLY` 默认路径**；许可证保留出处。
>
> **产物**：
> - worktree：`<兄弟工作树>-lut3d`，分支 `lut3d-static`（基于 `eeb7c03`）
> - 新目录：`port/gx9/navv4/lut3d_exp/`（8 个文件）
> - 接线 diff：`out/lut3d-hook.patch`（87,296 B，8 个新增文件）
> - 本报告

---

## 0. 一句话

**实验分支已经可以独立编译、独立测试，且默认不参与主树**：`port/gx9/navv4/lut3d_exp/` 是新增目录，
主树不接线时 `LUT3D_HOOK=0` 与当前 BIN **平凡等价**（新目录不进编译）；一旦按 §6 接线，
`LUT3D_HOOK=0` 仍不装钩、`LUT3D_HOOK=1` 才写 `0x0403F31E` 的 BL、8 B 跳板 `0x03E9F0EC` 和 relay。

两条测试：**pack 39/39 PASS**、**hook 95/95 PASS**（全程 unicorn，未真机）。

---

## 1. 交付物与文件清单

```
port/gx9/navv4/lut3d_exp/
  lut3d_lite.c / .h        从 navv13 复制（packer + section 写 + disable），加本地出处头
  lut_hook.c / .h          从 navv13 复制后适配（gx9_code_write -> 本地原语），加出处头
  test_lut_stubs.c         测试用平台桩（cp_patch / gx9_icache_sync_smp 改成内存操作）
  test_lut3d_hook_local.py 91 条兄弟断言 + 4 条本地 BIN 身份断言（95）
  test_lut3d_pack_local.py 39 条（packer 对 NOVA 逐字节 + section/serials + gen_lut_bin）
  gen_lut_bin.py           兄弟缺失文件的最小替代（identity/pack/build/read_cube/cube_to_table）
```

`out/lut3d-hook.patch` 包含上述 8 个文件的完整新增 diff；**不包含 navanav.c 的接线**（见 §6.2，
接线留给主会话按方案合入，避免本会话在未验证 `LUT3D_HOOK=0` 等价前改动主树）。

---

## 2. 关键适配点（与兄弟 navv13 的差异）

| 项 | 兄弟 navv13 | 本地 lut3d_exp | 为什么 |
|---|---|---|---|
| 代码写原语 | `gx9_code_write()`（`smp_sync.c`） | `lut3d_code_write()`：逐 4 字节 `cp_patch()`（`code_patch.h`）+ `gx9_icache_sync_smp()`（`smp_cache.h`） | 本地没有 `smp_sync.c`，且**不能引入 `smp_sync` 符号**（会与本地 `code_patch`/`smp_cache` 冲突） |
| 跳板槽 | `0x03E9F0EC`（STUB_SLOT+84） | **同为 `0x03E9F0EC`** | 本地该槽空闲：`OSD_STUBV 0x03E9F0C8 + 28 = 0x03E9F0E4 < 0x03E9F0EC < OSD_SLOT_END 0x03E9F100`（见 `osd_off.c:22-25`） |
| 站点 | `0x0403F31E`（`bl 0x0403E990`，原字 `ff f7 37 fb`） | 同 | GX9 v1.5 的同一调用点，邻居字节已用真实镜像验证（见 §4 A 组） |
| relay 返回 | `LR = 0x0403F322\|1` → 调 `0x0403E990` → 回到 `0x0403F322` | 同 | 本地 `LUTAPPLY` 走的是**入口钩 `0x0403E990` + relay `0x04758010`**，与实验分支的**调用点钩 `0x0403F31E`** 是两条独立路径 |
| 卡文件 | `a:\NOVALUT.BIN`（32 B 头 + 2916 B） | 同（实验分支独立格式） | 与本地 `LUTAPPLY` 的 `a:\NOVALUTS.BIN`（NLUT 头 + 2212 B 记录）**并存不冲突** |
| `gx9_code_write` 调用 | 3 处（跳板 8 B、站点 4 B、恢复 4 B） | 全部换成 `lut3d_code_write` | 编译已过（§4） |

**与现有 `LUTAPPLY` 的关系**：`LUTAPPLY` 的 `nav_lut_apply_install()` 校验 `0x0403E990` 原字
`B088B510`、写 relay `0x04758010`；实验分支只碰 `0x0403F31E` 和 `0x03E9F0EC`，**两套可同时安装、
互不覆盖**（但建议按 A/B 分开测，避免同一飞行两个 writer）。

---

## 3. 测试环境

| 项 | 值 |
|---|---|
| Python | `py` 3.13.14（`/c/Windows/py`） |
| unicorn | 2.1.4 |
| clang / ld.lld / llvm-nm / llvm-objcopy | PATH 上的 llvm-mingw（`tools/env.sh` 同源） |
| 固件站点来源 | `<repo>/out/fw15/program.bin`（GX9 v1.5，base `0x03E80000`） |
| NOVA 原版（pack 对比） | `<兄弟工作树>/repo/developer/src/lut3d.c`（只读） |
| 本地 v8 BIN | `<兄弟工作树>/out/GX9LDR_NAVV4.BIN`（226,924 B，sha256 `faf23504…`） |
| 载荷链接基址 | `0x00A13000`（与 `nova_payload_gx9.ld` 一致） |

测试全部用**真实模块代码**（`lut3d_lite.c` + `lut_hook.c`）编译成 `armv7a-none-eabi` 后在 unicorn 里执行，
不是 Python 重写逻辑。

---

## 4. 测试结果

### 4.1 pack：39/39 PASS

```
PASS navv13 pack == NOVA pack, identity / asymmetric gradient / random / flat 32 / all 63 / sparse
PASS axis-major order differs from NOVA on the gradient: 727/729 nodes
PASS axis-major order differs from NOVA on the IDENTITY table too: 727/729 nodes
PASS apply writes flags 0x07 / value 0 / mode 7 / 2916 node bytes / 8-byte signature
PASS signature byte 3 = 'L' / u16@6 = 0x4C33 / u16@4 = 0x5800 | serial>>24
PASS sig: 12 distinct serials -> 12 distinct compared field sets
PASS disable writes flags 0 / mode 0 / value 0
PASS packed_valid rejects 0x40 / 0x1000, accepts a real table
PASS node_ijk 729 distinct points; sub-lattice counts [125,100,100,80,100,80,80,64]
PASS gen_lut_bin --identity file is 2948 B / identity nodes == C packer / serial / CRC32
PASS 33^3 cube -> gen pack == navv13 pack == NOVA pack
PASS 17^3 cube -> gen pack == navv13 pack == NOVA pack
SUMMARY passes=39 fails=0
```

### 4.2 hook：95/95 PASS

| 组 | 覆盖 | 条数 |
|---|---|---|
| A | fail-closed 安装门（邻居字节、跳板槽、外来站点字、adopt、release 不擦跳板、second release=NONE、外来站点 release=NOTOURS） | 32 |
| B | relay（apply 调用一次、r0=section、LR 在 relay 内、返回 `0x0403F322`、r0 不变、r4-r11 保留、OFF 直通零写、未对齐指针直通） | 24 |
| C | LUTPROBE 四槽快照、卡文件（合法/缺失/CRC/越界/短文件）、identity↔card 切换、release 还原 | 34 |
| Z | **本地 v8 BIN 身份**（存在、GXLD、>192 KiB、LMA extent 合理、sha256） | 4 |

关键断言（对应任务验收点）：

```
PASS site 0x0403F31E holds the analysed BL (ff f7 37 fb)
PASS neighbour -6 is movw r0,#0x14E4 / -2 is add r0,r4 / +4 is mov r0,fp
PASS the trampoline literal is exactly lut3d_relay
PASS the patch is a Thumb-2 BL (second halfword 0xDxxx)
PASS relay returned to 0x0403F322 exactly (the BL continuation)
PASS apply's LR lies inside lut3d_relay
PASS release restored the original BL (ff f7 37 fb)
PASS release KEPT the trampoline (P0: never wipe)
SUMMARY passes=95 fails=0
```

---

## 5. 未证 / 边界（明确列出，不藏）

| # | 项 | 状态 |
|---|---|---|
| 1 | **真机行为** | 未证：全部结论来自 unicorn + 固件镜像；未上机、未出卡 |
| 2 | **`LUT3D_HOOK=0` 与当前 BIN 逐字节等价** | **当前 patch 未接 navanav，新目录不进编译 → 平凡成立**；接线后需按 §6.4 复验（重新构建 + 逐字节对比） |
| 3 | **navanav.c 接线** | 未做（有意）：见 §6.2 的方案，留给主会话验收后合入 |
| 4 | **`LUT3D_HOOK=1` 的 CFG 解析/日志字段** | 未做：方案见 §6.2；当前只能通过直接调用模块函数测试 |
| 5 | **两套 hook 同时安装**（`LUTAPPLY` 入口钩 + `LUT3D_HOOK` 调用点钩） | 未测；建议 A/B 分开，报告 §2 已说明两条路径独立 |
| 6 | **跳板槽 0x03E9F0EC 在真机上的可写性** | 未证：本地镜像/布局推断为空闲（`osd_off.c` 常量 + 槽尾 `0x03E9F100`），未真机写 |
| 7 | **`lut3d_code_write` 的逐 4 字节写** | 编译与 unicorn 已过；真实 SMP 时序未证（`cp_patch` 自带 IRQ 锁与全核 I-cache，但 8 B 跳板是两次 4 B 写，理论上有取指窗口） |

---

## 6. 如何接线到主树（建议，未应用）

### 6.1 build 脚本

在 `port/gx9/navv4/build_navv4_local.sh`（或 `build_navv4.sh`）的源文件列表里加入：

```sh
SRCS="$SRCS port/gx9/navv4/lut3d_exp/lut3d_lite.c port/gx9/navv4/lut3d_exp/lut_hook.c"
```

`lut3d_exp/` 的 `-I` 需要 `port/gx9/navv4`（`code_patch.h`/`plat_gx9.h`）与 `port/gx9/sdk`，与现有 navv4 相同。

### 6.2 navanav.c 最小接线

**（a）CFG 键**（`cfg` 结构体加字段 + `key_match` 链）：

```c
/* 结构体 */
u32 l3dhook;                         /* LUT3D_HOOK: 0 = off (default), 1 = call-site hook */

/* key_match 链（放在 LUTAPPLY 之后） */
} else if ((k = key_match(cfgbuf, i, "LUT3D_HOOK")) != 0) {
    if (cfg_num(cfgbuf, i, k, 0u, 1u, &cfg.l3dhook)) { cfg.keys++; got = 1; }
}
```

**（b）安装**（在现有安装段、`LUTAPPLY` 之后）：

```c
#include "lut3d_exp/lut_hook.h"      /* or -I path + "lut_hook.h" */

/* 安装：只在显式打开时 */
if (cfg.l3dhook) {
    st.l3d_why = lut3d_hook_install();   /* 0 = OK; 0x6x = why */
} else {
    st.l3d_why = 0xFFu;                  /* "not asked" */
}
```

**（c）释放**（在现有释放路径、`LUTKEEP` 分支之后）：

```c
if (cfg.l3dhook) {
    st.l3d_rel = lut3d_hook_release();   /* 0 = OK; 0x7x = why */
}
```

**（d）日志**（在 `log_emit` 的 LUT 段之后）：

```c
sb_s(&s, " l3dhook="); sb_d(&s, cfg.l3dhook);
sb_s(&s, " l3dst=");   sb_d(&s, st.l3d_why);
sb_s(&s, " l3drel=");  sb_d(&s, st.l3d_rel);
```

> 注意：`lut3d_hook_install()` 内部会**先校验**站点/邻居/跳板槽，失败不写；`lut3d_hook_release()`
> 只在站点仍是本次 BL 时恢复原字，且**不擦跳板**（P0 规则）。

### 6.3 卡文件

实验分支读 `a:\NOVALUT.BIN`（与 `NOVALUTS.BIN` 不冲突）。用 `gen_lut_bin.py` 生成：

```sh
py port/gx9/navv4/lut3d_exp/gen_lut_bin.py --out a:/NOVALUT.BIN
```

### 6.4 接线后的验收判据

| # | 判据 | 怎么做 |
|---|---|---|
| 1 | `LUT3D_HOOK=0` 与当前 BIN 逐字节等价 | 接线前后各构建一次，`cmp` / sha256 对比；日志里 `l3dhook=0 l3dst=255` |
| 2 | `LUT3D_HOOK=1` 站点被改 | 日志 `l3dst=0`；`0x0403F31E` 读回是 `Dxxx` 开头的 BL；`0x03E9F0EC` 读回 `DF F8 00 F0` + relay 字面量 |
| 3 | relay 看到的 LR | 真机上用只读探针在 `0x0403E990` 入口记录 LR，应为 `0x0403F322\|1`（或 relay 内地址，取决于进入方式） |
| 4 | release 恢复 | 日志 `l3drel=0`；`0x0403F31E` 读回 `ff f7 37 fb`；跳板仍在（P0） |
| 5 | 与 `LUTAPPLY` 共存 | 两者都开时，`apst=0` 且 `l3dst=0`；LUT 像素结果与只开一个时一致 |

---

## 7. 需要主会话验收/合并的文件

| 文件 | 动作 | 说明 |
|---|---|---|
| `port/gx9/navv4/lut3d_exp/`（8 个） | **合并**（新目录） | 已含在 `out/lut3d-hook.patch`；合并后先跑两条测试 |
| `port/gx9/navv4/navanav.c` | **按 §6.2 接线**（未在 patch 中） | 需主会话确认结构体/日志字段位置与行号 |
| `port/gx9/navv4/build_navv4_local.sh` | **按 §6.1 加源文件**（未在 patch 中） | 与 navanav 接线一起做 |
| 卡包 `NOVAHOLD.CFG` | 加 `LUT3D_HOOK=0`（默认） | 不改也能跑（默认 0） |

---

## 8. 许可证

- `lut3d_lite.c/.h`、`lut_hook.c/.h` 源自 `angelevil-code/gx9-nova-menu`（`port/gx9/navv13/`），
  **MIT + Commons Clause**（`LICENSE-NOVA.md`）：可自由使用/修改/分享，**不得销售**。
- LUT section 布局与 parity sub-lattice 打包顺序源自 `frxncyyy/nova`（`developer/src/lut3d.c`），
  同为 **MIT + Commons Clause**。
- 四个文件头部已写入出处与许可证说明；`gen_lut_bin.py` 与两个测试为本地新写（同样随项目许可证）。

---

## 9. 复现命令

```sh
# 在 worktree 根目录
cd <兄弟工作树>-lut3d
py port/gx9/navv4/lut3d_exp/test_lut3d_pack_local.py     # 39/39
py port/gx9/navv4/lut3d_exp/test_lut3d_hook_local.py     # 95/95
```

依赖：`py` 3.13 + `unicorn` 2.1，PATH 上有 clang/ld.lld/llvm-nm/llvm-objcopy。

---

**报告结束。** 本报告对应的分支与文件均未推送到主树；`out/lut3d-hook.patch` 可用
`git apply --check` 在主树验证（只新增目录，不触碰现有文件）。
