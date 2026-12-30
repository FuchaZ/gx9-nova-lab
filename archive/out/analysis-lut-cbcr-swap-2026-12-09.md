# LUT 变蓝根因：`cube2novaluts.py` 把 Cb/Cr 轴写反（2026-12-09）

> **结论**：不是 GX9 硬件、不是源 `.cube`、不是 apply 钩子。离线生成 `NOVALUTS.BIN` 的脚本
> `tmp/cube2novaluts.py` 第 126–127 行把 9³ 晶格的 **Cb/Cr 输入对调**，导出的表在色度轴上整体转置；
> 相机按 `(iy*9+icb)*9+icr` 查表时，暖橙像素读到的是“蓝色输入”对应的节点，于是木桌变蓝。
>
> 状态：**已修复、重生成并真机验证（2026-12-09 22:20）**。新表 33,188 B / `cef15d2a…`；
> `tools/test_novaluts_cbcr.py` PASS；2B3b 卡包与 <SD卡> 已换新表；木桌恢复暖橙，见 §6。

---

## 1. Bug

```python
# tmp/cube2novaluts.py:126-127（当前，错）
cb = 128.0 + 32.0 * (icr - 4)
cr = 128.0 + 32.0 * (icb - 4)
```

正确（与 `.nova-src/developer/src/cube.c`、`cube2gx3.py`、`lut3d.c` 一致）：

```python
cb = 128.0 + 32.0 * (icb - 4)
cr = 128.0 + 32.0 * (icr - 4)
```

表的索引 `(iy*9+icb)*9+icr`、RGB↔YCbCr 系数、6-bit 量化、729→8 子格打包**都是对的**；
只有喂给立方体的 Cb/Cr 值反了。

---

## 2. 证据

| 项 | 结果 |
|---|---|
| 逐字节复现 | 用 `<LUT 源目录>/` 的 15 个 33³ 源 `.cube` 跑该脚本，15 条记录与 `out/card-lut-flight2b2/NOVALUTS.BIN` **全部逐字节相同** |
| 修正后 | 修正两行后，输出恰为卡上表的**色度轴转置**（`fixed == transpose(stored)`，GL200 单独验证） |
| 正表参考 | 与 `cube2gx3.build_table(clip=True)` 最大差 2 个 6-bit 码；bug 表最大差 39 |
| 表内签名 | GL200 `t[4][3][5]`（暖输入）实测 `(Y=36,Cb=41,Cr=22)`；`t[4][5][3]`（冷输入）实测 `(Y=36,Cb=17,Cr=43)`——整个色度平面被转置 |
| 真机 | `PANA4258`（F2B2）与 `PANA4261`（2B3b）木桌蓝；`PANA4260`（F2B3 无钩）橙；同机同 EXIF |
| 数值 | 输入 RGB(180,90,40)：卡上表输出约 `(74,132,201)` 蓝；修正表输出约 `(199,95,14)` 暖橙；源 `.cube` 直套约 `(203,96,0)` |

决定性反证：**15/15 张表都是同一个转置指纹**，且每张都能从各自的源 `.cube` 逐字节复现；
选错 LUT、R/B 交换、YCbCr 系数错、节点位偏移、网格顺序错都被逐项排除。

---

## 3. 为什么旧测试没拦住

- `tools/gx9_cube_test.py` 对拍的是 `port/gx9_cube.c`（NOVA `cube.c` + `lut3d.c`，相机上读
  `.cube` 的路径），**从不经过 `tmp/cube2novaluts.py`**。
- 恒等表在 Cb/Cr 交换下是**对称的**，简单 identity 测不出来；必须加非对称色度用例。

---

## 4. 修复与验证清单

1. 交换 `tmp/cube2novaluts.py:126-127` 两行；建议同时补 `DOMAIN_MIN/MAX` 映射
   （当前脚本忽略 domain；GL200 恰好 0..1，未引发本次故障）。
2. 重新生成 `NOVALUTS.BIN`（15 张表）。
3. 离线验证：
   - 恒等 33³：`t[i][j][k] == {8i, 8j, 8k}`（夹 63）；
   - 非对称：暖输入节点应 `Cb<32, Cr>32`，冷输入应 `Cb>32, Cr<32`；
   - 与 `cube2gx3.build_table(clip=True)` 对比 ≤2 LSB；
   - 输入 RGB(180,90,40) 输出应 R>B（暖），灰色保持中性。
4. 真机：用修好的表重复 F2B2/2B3b 配置，木桌应保持橙色/暖色；若仍蓝，再查
   `analysis-lut-section.md` 的 C 级轴序假设（`a=Y,b=Cr,c=Cb`）。

> 已完成 1–3（2026-12-09 深夜）：`tools/cube2novaluts.py` 已修，`tools/test_novaluts_cbcr.py`
> PASS，新表 `cef15d2a…` 已写入 2B3b 卡包与 <SD卡>。第 4 步真机复验待做。

---

## 5. 影响

- F2B2 的 `PANA4258` 蓝色、2B3b 的 `PANA4261` 蓝色，都是这张错表；**apply 路径本身是成功的**。
- 15 张表全部错，不是选错 LUT；S5 正常不矛盾（S5 用 RGB 表，不经过这个 YCbCr 转换）。
- 修复不需要改相机代码；只改离线生成器并重生成卡上的 `NOVALUTS.BIN`。

---

## 6. 真机验证（2026-12-09 22:20）

| 项 | 值 |
|---|---|
| 卡 | 2B3b；`NOVALUTS.BIN = cef15d2a…` |
| 日志 | `when=install verdict=REFUSE why=0x16 cfg=25`；`apst=0`、`apcalls=2`、`apbl=2`、`apwrite=2`、`apwmode=7`、`apwflags=5`、`apsel=3`、`apu0=2`、`apu1=0` |
| 签名 | `apwsig=0x00A3844D/0x574F811E`，`apsh0=0x00A3844D`——首次 apply 已装入新节点；之后签名相同会跳过重传（换表时需换签名或拔电池） |
| 照片 | `PANA4263.JPG`（22:19:28）木桌中心 `(204,124,9)`、底部 `(189,102,0)`，暖橙；旧表为蓝色 |
| 菜单 | 仍 `REFUSE why=0x16`；apply 钩子在守卫前安装并被 `LUTKEEP=1` 保留 |
| 证据 | `out/hwlogs/20261209/LUT-FIX-cef15d2a.NOVAHOLD.LOG`、`PANA4263-LUT-FIX-evidence.jpg` |

**结论**：Cb/Cr 修正表真机验证通过，LUT 颜色正常；菜单守卫是独立问题。
