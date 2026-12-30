# S5L 17³ → GX9 9³：LUT 切换卡顿的修复（2026-12-13）

> **状态（2026-12-14）：现行细节证据；摘要见 [`LUT浮窗-总览-2026-12-14.md`](../../archive/docs/analysis/navv-legacy/lut-float.md) §4。**
> 本文保留烘焙、子集与切换细节。
> **2026-12-15 迁移更新**：已移植到 nova-gx9 基座并统一为 SD 卡 S5L 模型（LUT 上限 64；所有 LUT 含自带
> 56 条均为 `A:\LUTS\1..64.S5L`；`.cube`/`NOVALUTS.BIN` 仅回退）；实现、基准与限制见
> [`lut-float-nova-gx9.md`](lut-float-nova-gx9.md) §7.7。

> 状态：**真机已确认（用户 2026-12-13 反馈“一切生效”）；该卡已被 `0028` 替换**。本文记录格式依据、
> 实测差异、载荷/工具改动与上机判据。所有真机结论以 [`status.md`](../status.md) / [`CHANGELOG.md`](../../CHANGELOG.md) 为准。

---

## 0. 一句话

LUT 切换卡顿的根因是：每次切到一张 `.cube`，菜单/显示钩子里同步读 **1 MB**、解析 35,937 行，
而且只有一个 9³ 缓存槽（A→B→A 会重读 A）。改为 **S5L 17³ 容器**后，切换只读 **64 B 头 + 19,652 B
Direct-YCbCr 表**，取 729 个 9³ 子集点；再加 **4 槽缓存**，切回已用过的 LUT 是纯内存返回。
按 GX9 的 delta 采样烘焙时，得到的 9³ 表与现行 `.cube` 路径最大只差 **1 个 6-bit 码**。

---

## 1. 为什么 S5L 能用

S5L1（LumiMod/Luminol，MIT）布局：

| 偏移 | 大小 | 内容 |
|---|---|---|
| `0x000` | 64 B | magic `S5L1`、version 1、flags（bit0 BEEF9 / bit1 YCBCR17 / bit2 YCBCR33）、CRC32、标题[24]、style(+0x3F) |
| `0x040` | 2,944 B | `0xBEEF` 9³ 6-bit RGB（S5 Live View ISP；GX9 不用） |
| `0xBC0` | 19,652 B | Direct-YCbCr **17³**：`Y \| Cb<<8 \| Cr<<16`，索引 `[cr*289+cb*17+y]` |
| 或 | 143,748 B | Direct-YCbCr **33³**：索引 `[cr*1089+cb*33+y]` |

17³ 节点在 `0,16,32,…,240,255`；GX9 9³ 节点在 `0,32,…,224,255`，**正好是 17³ 的子集**
（`idx*2`，`255` 用 16）。33³ 同样包含（`idx*4`，`255` 用 32）。因此不需要插值，直接取 729 个点，
8-bit → 6-bit（`(v+2)>>2`，夹 0..63）。

---

## 2. 采样约定差异（关键）

S5 助手 `bake_s5l.py` 对超范围 RGB 做 **clip**；GX9 现行 `.cube` 路径用 **delta**：

```
rgb  = YCbCr→RGB（不裁）
rgbc = clamp(rgb, 0..255)
out  = rgb + (cube(rgbc/255)*255 - rgbc)       # GX9 / 上游 cube.c 默认
```

GL200 实测（17³ 子集 → 9³，与机内 33³ cube 表比较）：

| 来源 | maxdiff | 差值分布 |
|---|---|---|
| S5 助手（clip=True）17³ / 33³ | **29** | 1,773/2,187 不同；>8 的 483 个；色域内节点仅 ±1 |
| 本工具（GX9 delta）17³ | **1** | 253/2,187 差 1；无一 >1 |
| 本工具（GX9 delta）33³ | **1** | 同上 |
| Kodak 2383 delta 17³ | **1** | 260/2,187 差 1；无一 >1 |
| HASSELBLAD Blue delta 17³ | **1** | 288/2,187 差 1；无一 >1 |
| Polaroid 600 delta 17³ | **1** | 228/2,187 差 1；无一 >1 |

结论：**直接用 S5 助手烘的 S5L 会改变饱和/边界颜色；要用 GX9 delta 烘焙**。1 个 6-bit 码的差
来自 8-bit 中间表的二次舍入，视觉上不可见。

---

## 3. 载荷改动

| 文件 | 改动 |
|---|---|
| `nav_lut_s5l.c/.h`（新） | 读 S5L1 头；校验 magic/version/flags/CRC；流式读 body；17³/33³ → 9³ 子集 → 6-bit YCbCr；读标题 |
| `nav_lut.c` | 4 个运行时槽优先 `a:\LUT00.S5L..LUT03.S5L`，否则旧 `.cub`；标题进菜单；每槽 2,187 B 缓存（`lut_slot_tab[4]`）；失败码 `luterr=8` |
| `build_navv4_local.sh` | 编译/链接 `nav_lut_s5l.o`；新增 host 测试 |
| `test_nav_lut_s5l.c`（新） | 合成 17³/33³ S5L：标题、每个 9³ 节点、坏 magic、坏 CRC、短文件 |

- body 缓冲 `146,692 B`（最大 33³）；BSS 从 ~298 KB 增到 **453,596 B**，`_end=0xABDFE4`，
  距槽尾余量 **479,260 B**。
- `p_fread` 分块循环，兼容固件短读；固定长度读取不触发 EOF。
- CRC 用 16 项 nibble 表（zlib 兼容），失败关闭。

---

## 4. 工具

`tools/bake_s5l_gx9.py`（纯 Python，可被后续 GUI 复用）：

```
python tools/bake_s5l_gx9.py --input film.cube --out LUT00.S5L --title "Kodak 2383"
python tools/bake_s5l_gx9.py --batch cubes/ --out-dir sd/LUT --size 17
python tools/bake_s5l_gx9.py --info LUT00.S5L
```

- 支持 `.cube` 2..65³、TITLE、DOMAIN_MIN/MAX、`#LUMIXPHOTOSTYLE`；
- 17³（默认）/33³；GX9 delta；
- S5L1 头/CRC/标题/style；8.3 文件名检查；
- `--batch` 输出 `001.S5L..` + `S5L.TXT`；
- BEEF 块默认写 `{0xBEEF,1}` + 0（GX9 不读；S5 Live View 请用 S5 助手原版）；
- 未实现 `.VLT`（先转 `.cube`）。

后续可把 `make_s5l()` 直接接到 GUI；若要 S5 兼容的 9³ BEEF，再加 Luminol 的 octant map（MIT）。

---

## 5. 卡与验证

卡上（替换后）：

```
LUT00.S5L  22,660 B  GL200
LUT01.S5L  22,660 B  Kodak 2383
LUT02.S5L  22,660 B  HASSELBLAD Blue
LUT03.S5L  22,660 B  Polaroid 600
NOVALUTS.BIN  GR-HI（1 条）
NOVAUI.LUT    LUTSTR=4 / LUTSEL=2
```

- 菜单顺序：`Off / GR-HI / GL200 / Kodak 2383 / HASSELBLAD Blue / Polaroid 600`；
  `LUTSEL=2` 仍是 GL200。
- 载荷扫描：每个槽先试 `.S5L`，不存在再试 `.cub`；标题（≤19 B）来自 S5L 头。
- 切换成本：17³ 22.6 KB 文件、读 19.6 KB 表、CRC + 729 点，无 float 解析；4 槽缓存后切回瞬时。
- 离线验证：4 张真实 S5L 经载荷 C 解析器 → 9³，与机内 `.cube` 表全部 **maxdiff 1、无一 >1**。
- 快速门禁：静态 **541/0**、store **37/0**、rail order **28/0**、quiet **19/0**、S5L host **ALL PASS**；
  产物 **243,716 B / `545e603f…`**。

---

## 6. 上机判据

日志 final：

```
lutn=5  lutsel=2  apsel=2  apprep=0
apcalls>0  apwrite>0  apwmode=7  apwflags=7
luterr=0      # 8 = S5L 头/CRC/读失败
```

- 菜单 LUT 页应显示真实标题（GL200 / Kodak 2383 / HASSELBLAD Blue / Polaroid 600）；
- 第一次切到某张 S5L 有短暂读卡（~20 KB），之后 A→B→A 应瞬时；
- 画面应与之前 `.cube` 路径基本一致（±1 个 6-bit 码）。

## 7. 未做 / 边界

- 未在真机测（本轮只构建/离线验证）。
- S5L 的 9³ BEEF 块为 0：GX9 不读；不要把这个文件当 S5 的 Live View LUT。
- 33³ S5L 已支持但读 143 KB；推荐 17³。
- 标题按 ASCII 设计；中文标题需要菜单值列的 CJK 字体支持（现有字体未覆盖值列中文）。
