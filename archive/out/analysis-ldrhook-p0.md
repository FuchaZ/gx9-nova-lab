# ldrhook P0 · 离线包与审计（2026-12-08）

> 目标：用 **`0x8407D030`**（原指令 `bl 0x8407C8EE`）替代早期 hook，
> 让读卡不再依赖「启动完成后两段式」。
>
> 本轮**纯离线**：没有连接相机、没有刷写、没有写 SD 卡。
> 站点依据：`GX9-地址表-v0.md` §3.2；交叉验证：`out/analysis-collab-crosscheck-2026-12-08.md`。

---

## 0. 结论

| 项 | 状态 |
|---|---|
| 静态站点 | ✅ `0x8407D030` = `bl 0x8407C8EE`（逐字节），所在函数 `0x8407CF78` 是回调 |
| stage1 包（转发桩） | ✅ 已造 + 项目公钥验签通过 + 审计通过 |
| 完整包（读卡 loader） | ✅ 已造 + 项目公钥验签通过 + 审计通过 |
| 真机 | ⬜ **未做**（下一步） |
| 卡上 canary 载荷 | ⬜ 待确认 `fs_open` 的写模式（见 §7） |

**两个包只改三类字节**：公钥 64 B、`0x8407D030` 的 4 B、桩/blob 区。
其余 program 与官方明文**逐字节相同**（审计工具强制）。

---

## 1. 站点语义（为什么不能 `bx lr`）

```
0x8407CF78  push.w {r4-r8,sb,sl,fp,lr} ; sub sp,#0xdc
  ...
  0x8407D02A  bl 0x84179D06        ; 取事件 → r0 = 事件码
  0x8407D02E  movs r1,#1
  0x8407D030  bl 0x8407C8EE        ; ★ 我们改的就是这条
  0x8407D034  mov sl,r0            ; 返回值进入状态机（0/0x4A/0xF/...）
```

- `r0-r3` 是原调用的实参，**返回值是事件码**，状态机依赖它；
- 因此 loader 不能像旧 cube 站点那样 `bx lr` 跳过原函数，必须**尾调用 `0x8407C8EE`**。

---

## 2. 产物

| 包 | 用途 | 大小 | sha256 |
|---|---|---|---|
| `out/packages/GX9_ldrhook_stage1.bin` | 只把 hook 指向**等价转发桩**，不读卡 | 102,538,240 B | `14c249cf75f2e87f72f1a9ceff9e2f2c6d2d6a0533b53448b21fde7302849256` |
| `out/packages/GX9_ldrhook.bin` | hook → 204 B loader，读 `a:\GX9LDR.BIN` | 102,538,240 B | `97baac9936ab10edc1830598c889a9512c113096dc649c9d3bb1b48e82afe5aa` |
| `out/GX9LDR_ldrhook.bin` | 卡上 loader（204 B，`--orig 0x8407C8EE`） | 204 B | `42abd71241fdf555be8f887db021565b605e13fb5d40bb7d432b8d353a1f2bca` |

两个包的版本字均为 `0x0152`（官方 `0x0151` +1），组件数 36，CRC 自校验通过。

### 2.1 stage1 的转发桩（8 B）

```
0x84759000  10 b5        push {r4, lr}
0x84759002  bl 0x8407C8EE
0x84759006  10 bd        pop  {r4, pc}
```

语义与原 `bl` 完全等价（r0-r3 原样进、返回值原样出）。

### 2.2 loader（204 B）

行为：
1. 保存 `r0-r3`（原实参）；
2. `fs_open(a:\GX9LDR.BIN, mode=2)` → `fs_read`（≤64 KiB，落 `0x84760000`）→ `fs_close`；
3. 校验长度 ≥12 且前 4 字节 = `"GX9L"`；
4. `dcache clean` + `icache invalidate`；
5. `blx` 载荷入口（`0x84760008`），载荷返回值写入 `status+8`；
6. **无论成功失败**都尾调用原函数 `0x8407C8EE`。

尾调用序列（本轮修掉的三个编码陷阱）：

```
add  sp, #0x20
ldr.w r7, [sp, #0x1c]     ; 原 lr（Thumb pop 的 bit8 只能装 PC，不能装 LR）
pop  {r0,r1,r2,r3,r4,r5,r6}
add  sp, #4
ldr.w r12, =0x8407C8EE
mov  lr, r7
bx   r12
```

> 修掉的三个工具缺陷（都已沉淀进 `tools/gx9_loader_blob.py`）：
> 1. T1 `ldr` 的 Rn 只有 3 位，`ldr r7,[sp,#0x1c]` 会被编成 `[r5]` → 改用 T3 `F8D0`；
> 2. `bx/blx` 的 Rm 是 4 位，`_rm_lo` 会把 `r12` 编成 `r4`；
> 3. capstone 把 `r12` 显示为 `ip`，自校验需做别名归一化。

---

## 3. 审计结果（program 解密后 vs 官方明文）

工具：`tools/gx9_audit_pkg.py`（新增，可复跑）。

### 3.1 stage1

```
差异块 4 个
  program+0x1fd030      4 B   ✅ 允许   （hook）
  program+0x7a2baa     41 B   ✅ 允许   （公钥前半）
  program+0x7a2bd4     22 B   ✅ 允许   （公钥后半；中间有相同字节被拆块）
  program+0x8d9000      8 B   ✅ 允许   （转发桩）
```

### 3.2 完整包

```
差异块 5 个
  program+0x1fd030      4 B   ✅ 允许
  program+0x7a2baa     41 B   ✅ 允许
  program+0x7a2bd4     22 B   ✅ 允许
  program+0x8d8000    110 B   ✅ 允许   （loader 前半）
  program+0x8d806f     93 B   ✅ 允许   （loader 后半；1 B 与官方 FF 相同被拆块）
```

结论：**没有未声明的差异**。

---

## 4. 复现命令

```bash
cd "<项目根>"

# 1) 生成 loader（尾调用原函数 0x8407C8EE）
python tools/gx9_loader_blob.py emit out/GX9LDR_ldrhook.bin --orig 0x8407C8EE

# 2) 造 stage1（等价转发桩）
python tools/gx9_patch.py build --ldrhook --stage1

# 3) 造完整包
python tools/gx9_patch.py build --ldrhook --blob out/GX9LDR_ldrhook.bin

# 4) 验签
python tools/gx9_build.py verify out/packages/GX9_ldrhook_stage1.bin
python tools/gx9_build.py verify out/packages/GX9_ldrhook.bin

# 5) 审计
python tools/gx9_audit_pkg.py out/packages/GX9_ldrhook_stage1.bin \
    --allow 0x84622BAA:64 --allow 0x8407D030:4 --allow 0x84759000:8
python tools/gx9_audit_pkg.py out/packages/GX9_ldrhook.bin \
    --allow 0x84622BAA:64 --allow 0x8407D030:4 --allow 0x84758000:204
```

回归：默认 loader（不带 `--orig`）仍与历史 `out/GX9LDR.bin` **逐字节相同**（184 B），
本轮的编码器改动不影响旧产物。

---

## 5. 真机步骤（**未执行**，供下次上机）

前置：
- 相机当前 flash = `GX9_auto_stage1_3key.bin`（可回滚）；
- 卡根目录放**回滚包**，并确认 `PLAYBACK + Q.MENU` + 插卡 路径可用；
- 拔电池 ≥2 分钟，真冷启动。

两阶段：

1. **stage1**（只验 hook 点安全，不读卡）
   - 把 `GX9_ldrhook_stage1.bin` 改名 `GX9__V15.bin` 放卡根目录 → 回放模式刷入；
   - 预期：正常开机、拍照/回放/菜单不变。
   - 刷后核对：读 `0x8407D030` 应为 `db f2 e6 f7`。
2. **完整包**（读卡 + 热插）
   - 把 `GX9_ldrhook.bin` 改名刷入；
   - 卡上放 `GX9LDR.BIN`（见 §7）；
   - **不插卡开机 → 进正常界面 → 插卡 → 等 5 s → 取卡**；
   - 预期：卡上出现 canary 输出 / 或 `status` 结构变化。
   - 刷后核对：读 `0x8407D030` 应为 `da f2 e6 f7`。

回滚：刷回 `GX9_auto_stage1_3key.bin`；黑屏时 `PLAYBACK + Q.MENU` + 插卡。

---

## 6. 风险与未验证项（如实记录）

| 项 | 状态 | 说明 |
|---|---|---|
| `0x8407D030` 真机 | ❌ 未验证 | 另一路线真机十几轮；我们只做了静态 |
| 回调里能否阻塞读卡 | ❌ 未验证 | 对方说可以；我们的 `fs_*` 与其 `parse_path/open/read` 不是同一套 API |
| `fs_open` 写模式 | ❌ 未知 | 影响 canary「写 TXT」载荷（见 §7） |
| 事件类型过滤 | ⚠️ 未做 | 目前**每次**该回调都读卡；若事件频率高，会拖慢。下一步可只在特定事件码读 |
| 版本号 | ✅ 0x0152 | 刷完要删卡上的包，否则可能反复提示 |
| 槽位 | — | 我们用自己的 `0x84758000`（608 KiB 空区），未用对方的 `0x03E9F098` |

---

## 7. 卡上载荷（下一步）

loader 期望的格式（24 B 头里的前 12 B）：

```
+0x00  "GX9L"            （magic，小端 0x4C395847）
+0x04  u32 任意           （loader 不校验）
+0x08  代码入口
```

canary 载荷想做「写 `a:\GX9TRIG.TXT`」，但 **`fs_open` 的写模式未确认**：
现有 loader 用 `mode=2`（读）；写模式可能是 `1`/`3`/`0x402`，需要一次真机读卡确认
（或从 `0x84209A2C` 的调用点反推）。

在确认之前，P0 的 canary 目标先降级为「**读卡成功 + 载荷被执行**」：
载荷可以是 4 字节 `bx lr`（立即返回），用 `status+8` 的返回值 / 读回 RAM 判断。
写 TXT 的可见证据等写模式确认后再补。

---

## 8. 下一步

1. （可离线）从 `fs_open` 调用点反推写模式；
2. （需真机）stage1 → 完整包 → 热插卡；
3. 事件过滤：先确认 `0x8407D030` 回调被哪些事件码触发，避免每帧读卡。
