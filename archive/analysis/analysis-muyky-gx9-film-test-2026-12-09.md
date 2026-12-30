# Muyky/gx9-film-test 只读分析：GX9 纯 RAM 路线的 3D LUT 实现（2026-12-09）

> 对象：<https://github.com/Muyky/gx9-film-test>（本地只读克隆 `tmp/gx9-film-test-recon/`，
> 单提交 `540a42a`，GX9LDR v4.6）。只读代码，未运行仓库内脚本，未连相机。
>
> **一句话结论**：这是一个独立于本项目的 GX9 v1.5 **纯 RAM** 实现，其 3D LUT 写法与本项目
> F2B3b 的核心配方一致（`0x05`、每次无条件写、mode 7、不写 unit）；README 声称
> Live View + JPEG 双生效，但仓库内**没有真机日志/JPEG 证据**，证据等级为作者自述。

---

## 1. 代码事实

| 项 | 实现 | 证据 |
|---|---|---|
| 注入 | USB Service Mode（`0x9b/0x9c`）写 RAM，载荷 `0x04780000`，安全空洞 `0x04757800..0x047F0000` | `README.md` §一/§二；`tools/gx9_ram_poc.py` |
| 冷启动 | `0x041B5CA0` 一次性引导，首次按键自恢复原指令并起后台任务 | `poc/gx9_tramp.S` 的 `gx9_cold_bootstrap` |
| LUT 钩点 | **单点** `0x0403F31E`（原字 `0xFB37F7FF` = `bl 0x0403E990`），不是函数入口 | `sdk/gx9.h` 的 `GX9_LUT_SITE`；`poc/gx9_tramp.S` |
| trampoline | `push {r4,lr}; mov r4,r0; bl gx9_lut_before; mov r0,r4; blx 0x0403E991; pop {r4,pc}` | `poc/gx9_tramp.S` 的 `gx9_lut_tramp` |
| section | `r0 = image + 0x14E4`；`sec[4]=0x05`、`u16@6=0`、`mode=7`、729 节点在 `+0xC`、8 字节签名在 `+0xB70` | `poc/gx9_ldr.c:1236-1257` |
| unit | **不写 `sec+0`、不按 unit 过滤** | 同上 |
| 写入时机 | 每次调用无条件写；关闭时清 `sec[4]`/mode | 同上 |
| 签名 | `sig_lo=(ser&0xFFFFFF)|('L'<<24)`；`sig_hi=0x5800|(ser>>24)`；`u16@0xB76=0x4C33`；比较器忽略 byte 3 | `poc/gx9_ldr.c:500-505`；`sdk/gx9.h` 的 `GX9_LUT3D_SIG_CMP` |
| 缓存同步 | `DCCMVAC + ICIALLUIS + ICIALLU + BPIALLIS + BPIALL + DSB + ISB` | `poc/gx9_tramp.S` 的 `gx9_icache_sync_smp` |
| 其它钩子 | ISP `0x0403F042`（WB/Tone/Chroma）、HUD `0x047F9E0C`、按键 `0x041B5C2C`/`0x041B4EE4` | `README.md` §三；`poc/gx9_tramp.S` |

关键代码（`poc/gx9_ldr.c:1236-1257`）：

```c
void gx9_lut_before(u8 *sec)
{
    ...
    sec[0x004u]            = 0x05u;   /* Hardware 3D LUT enable flags (bit0 + bit2) */
    *(u16 *)(sec + 0x006u) = 0u;
    *(u32 *)(sec + 0x008u) = 7u;      /* Mode 7 = custom 9x9x9 3D LUT */
    fw_memcpy(sec + 0x00cu, b->nodes, 729u * 4u);
    *(u32 *)(sec + 0xb70u) = b->sig_lo;
    *(u16 *)(sec + 0xb74u) = (u16)(b->sig_hi & 0xffffu);
    *(u16 *)(sec + 0xb76u) = 0x4c33u; /* "3L" magic */
}
```

---

## 2. 与本项目的关系

| 项 | F2B2（0x07） | F2B3b（0x05） | Muyky |
|---|---|---|---|
| 钩点 | 入口 `0x8403E990` | 入口 `0x8403E990` | 单点 `0x0403F31E` |
| flags | `0x07` | `0x05` | `0x05` |
| 写入 | 签名变化时写 | 每次无条件写 | 每次无条件写 |
| unit | 不写 | 不写 | 不写 |
| 签名 | 固定 8 字节（'N'/'L'/'T'） | 固定 8 字节 | serial + 'L' + `0x4C33` |
| 真机证据 | 蓝色 JPEG（本机） | 待测 | README 自述，无日志 |

核心配方一致，说明 F2B3b 不是孤证；差异给了两条可直接试的 fallback：

1. **单点 `0x0403F31E`**：只覆盖 dispatcher，避免入口钩对备用路径（`0x8403F7B6`）的影响；
2. **serial + `0x4C33` 签名**：若 `apwsig == apsh0/1` 被“签名已存在”跳过，用它强制变化。

---

## 3. 可采纳 / 不采纳

**可采纳**

- 单点钩 + 原字校验 + Thumb-2 BL 编码（与本项目 `nav_lut_img.c` 的 `bl_encode` 同构）。
- SMP 广播缓存同步序列（与本项目 `gx9_icache_sync_smp` 一致；可作为逐字节对拍材料）。
- 签名“变更检测”语义：serial 放在被比较字节上，byte 3 可放常量并被忽略。
- 关闭时清 `sec[4]`/mode 的“恢复原状”行为。

**不采纳 / 需谨慎**

- USB Service Mode 注入路线（与本项目卡载荷路线不同；`0x9c` 写 RAM 的可靠性已有本项目的教训）。
- README 的“已实机验证”作为证据：仓库没有日志/JPEG，不能替代本机测试。
- 它没有展开的边界：菜单退出后的钩子生命周期、拔电池清除、JPEG 双路径时序；
  本项目的 `LUTKEEP`/`apu0/apu1` 记录更细。

---

## 4. 开放问题

1. 单点 `0x0403F31E` 与入口 `0x8403E990` 在 GX9 上是否完全等价？Flight 2A/2B/2B2 的
   `aplr=0x0403F323` 说明当前只走 dispatcher；入口钩多覆盖 `0x8403F7B6` 备用路径，
   后者是否需要保护？
2. 它的 serial 签名是否只在编辑时变化？若是，为什么固定签名在 F2B3b 上可能被跳过？
   需要对比日志里的 `apwsig` 与 `apsh0/1`。
3. `0x05` vs `0x07` 是否真的二选一，还是取决于 unit/签名/CFG 时序？需要同条件 A/B。
