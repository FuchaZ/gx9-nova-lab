# GX9 官方固件包 · 获取路径与解密路径研究

> 2026-12-05 · 纯静态 + 纯网络 · **全程未连接相机、未写 flash / SD 卡 / RAM**
>
> 上游参照：`github.com/flickering-star/lumix-firmware-research`（下称"上游"）；
> 本项目本地参照：`.nova-src/`（NOVA v1.0.0，`installer/gx80inst/` 与 `installer/project/`）。
>
> 本文每条结论都标注**证据来源**。事实（evidence）与推测（inference）严格分节，
> 拿不到的、需要真机操作的单列一节。

---

## 0. 一句话结论

> **官方固件包拿到了，而且逐字节可验证；GX9 1.5 的 AES key 也解出来了——
> 就在我们已有的 `out/mem/main_83e80000_00980000.bin` 里面，偏移 `0x8d02c4`。**
>
> 用这个 key 解 `GX9__V15.bin` 的**全部 35 个非空组件，SHA-256 逐个对得上，0 失败**。
> 顺带把 GX9 的**验签公钥**（`program+0x7a2baa`）和**验签描述符**（`0x04622c40`）也定位了，
> 于是 `gx80_sign.py` 不用改一行就能验证官方包签名——**结果为 True**。
>
> 也就是说：**"解密 → 改 → 重签"这条链上，GX9 已经没有任何密码学缺口。**
> 剩下的唯一硬阻断仍然是那一个：**program 区写坏之后，loader3 还能不能启动**（本文不解决，也无从静态解决）。

| 问题 | 答案 | 证据 |
|---|---|---|
| GX9 1.5 官方包还能下吗 | ✅ **能**，直链无授权门槛 | §1 |
| 文件名 / 大小 | `GX9__V15.zip` 100,196,752 B → `GX9__V15.bin` 102,538,240 B | §1.1 |
| 是否可验证真伪 | ✅ SHA-256 与上游独立记录**完全一致** | §1.2 |
| 1.5 的 AES key 在哪 | `27e7c02234c61867935861fe5fb823d0` @ **program+`0x8d02c4`** | §3.2 |
| 用**我们自己的 dump** 能恢复 key 吗 | ✅ **能，不需要碰相机** | §3.3 |
| 能解开全部组件吗 | ✅ **35/35 通过** | §3.4 |
| 公钥在哪（NOVA 的"闸门"） | `program+0x7a2baa`（64 B，LE X‖Y） | §4.2 |
| 能重签吗 | ✅ `gx80_sign.py` **原样可用** | §4.3 |

---

## 1. A1 · 官方固件包的获取路径

### 1.1 事实：文件名、大小、URL

**证据来源：直接抓取松下官方页面与直链（`curl`，2026-12-05）。**

松下固件下载总入口的路由结构（实测）：

```
https://panasonic.jp/support/global/cs/dsc/download/index.html
   └ 页面里 GX9 行 → javascript: OpenWin53() →
     window.open("fts/dl/gx9.html", ...)
       └ https://panasonic.jp/support/global/cs/dsc/download/fts/dl/gx9.html
           └ 表单 POST → /support/cgi-bin/global_cs/dsc/download_g.cgi  (MODEL=GX9__V15.zip)
               └ 302 → https://av.jpn.support.panasonic.com/support/share2/eww/com/dsc/fts/zip/GX9__V15.zip
```

`gx9.html` 页面原文（节选，逐字）：

```
Downloaded File Name : GX9__V15.zip
File Size            : 100,196,752 bytes
Compression Format   : ZIP
Extracted File Name  : GX9__V15.bin
...
Jul. 21, 2020  Ver.1.5
  Improved operational stability with Panasonic digital interchangeable lens
  - ... LUMIX G VARIO 12-32mm / F3.5-5.6 ASPH. /MEGA O.I.S.(H-FS12032).
```

| 项 | 值 |
|---|---|
| 文件名（下载） | `GX9__V15.zip` |
| 文件名（解压） | `GX9__V15.bin` ← **不是 `.exe` 自解压**，是纯 ZIP |
| ZIP 大小 | 100,196,752 B |
| BIN 大小 | 102,538,240 B |
| 版本 / 日期 | Ver.1.5 / 2020-07-21 |
| 直链 | `https://av.jpn.support.panasonic.com/support/share2/eww/com/dsc/fts/zip/GX9__V15.zip` |
| 授权 | `application/zip`，`Accept-Ranges: bytes`，**无 Cookie / 无注册 / 无地域限制** |
| 上游文档记录的旧路 | `GX9__V14.zip` 的松下原 URL 已 404（1.4 只能从第三方镜像取） |

> 与 GX80 对照：GX80 是 `GX80_V12.bin`（75,681,792 B）。GX9 的包**大 26.8 MB**，
> 因为多了 `focus_selec`（33.5 MB）和 `osddata`（9.7 MB）这两个大组件（见 §3.1）。

### 1.2 事实：下载实测与逐字节验证

**证据来源：本机 `curl` 16 路并行 Range 下载 + `sha256sum` + `zipfile.testzip()`。**

```bash
# 直链支持 Range（206 Partial Content, Content-Range: bytes 0-1023/100196752）
# 单线程 ≈ 48 KB/s；16 路并行 ≈ 4.5 MB/s（100 MB 约 22 秒）
```

| 校验项 | 结果 |
|---|---|
| 合并后 ZIP 大小 | 100,196,752 B ✅ 与页面一致 |
| ZIP CRC（`zipfile.testzip()`） | `None` ✅ 无损坏 |
| ZIP 内成员 | 仅 `GX9__V15.bin`，102,538,240 B |
| `GX9__V15.zip` SHA-256 | `6e26fb0086a2be3f5e5c36e91fdec3794f50585dcecf618f8977312f0a367ee6` |
| **`GX9__V15.bin` SHA-256** | **`c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801`** |
| 上游独立记录的同一值 | `c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801` ✅ **完全一致** |
| 包头 magic / 型号 | `UPD\0` / `MC282` ✅ |

> **这条一致性是本报告最重要的信任锚点。** 我们下载的文件与一个独立研究者
> 在 2026-11 从相机端与下载端双向核对过的字节完全相同，说明：
> ①下载没有出错；②我们面对的确实是那份被上游解通过的 1.5 官方包。
>
> 注：上游 `docs/gx9-firmware-decryption.md` 里 `GX9__V14.zip` 的大小写作 100,196,757 B
> （比 1.5 的 100,196,752 多 5 字节），而两个 `.bin` 都是 102,538,240 B。
> 这是 1.4 的 ZIP 容器本身不同所致，与本报告无关，仅记录以免将来混淆。

### 1.3 事实：获取难度评估

| 维度 | 评估 |
|---|---|
| 是否需要注册 / 登录 | **不需要** |
| 是否有地域限制 | **无**（从本机直接 GET 成功，未设 Referer 也能下） |
| 是否需要 JS / Cookie 会话 | **不需要**——拿到直链后可裸 `curl` |
| 下载速度 | 单线程慢（~48 KB/s），**必须并行分片**，否则要 35 分钟 |
| 速度是否稳定 | 分片体积不均（最大 6.2 MB / 最小 0.7 MB），说明服务端限速策略是逐连接而非全局 |

> **建议：把 `GX9__V15.zip` 归档进项目 `firmware/`，并在文档里钉死 SHA-256。**
> 上游已经出现过"1.4 的官方 URL 失效、只能靠第三方镜像"的先例，
> **1.5 是 GX9 的最终版，松下随时可能下架。**

---

## 2. A2 · 包结构（UPD 容器）

### 2.1 事实：外层结构（全部实测偏移）

**证据来源：对下载到的 `GX9__V15.bin` 直接解析。**

```
0x000  "UPD\0"
0x004  u32 = 512          头长度
0x008  u32 = 512          格式修订
0x00c  "MC282" + 填充      机型码（GX9 的内部型号；GX80 是 "MC262"）
0x01c  u16 = 0x0151       头版本 ← 注意：这是 "1.5+1" 的记号，不是固件版本号
0x03c  u32 = 102,537,728  正文长度（= 文件长度 - 512）  ✅ 实测吻合
0x040  u32 = 0xaf368de2   正文 CRC32（对 file[0x200:]）  ✅ 实测吻合
0x200  "panasonic\0\0\0"  厂商标记
0x220  64 B               ECDSA P-256 签名（r‖s，各 32 B 小端）
0x2a0  .. 0x2e0            头部完整副本（file[:0x40] == file[0x2a0:0x2e0]）✅
0x2bc  u16 = 0x0151       副本里的头版本
0x2e8  u32 = 36           目录项数
0x2ec  36 × 0x5c = 3,324  目录
0x1000 起                  组件数据（首个组件 rel=0xe00 → file 0x1000）
```

**签名的覆盖范围**（关键，决定了"改哪里要重签"）：

```
signed extent = file[0x2a0 : 0x2a0 + 0x4c + 36*0x5c] = file[0x2a0:0xfdc]，共 3,388 字节
```

实测 `sha256(extent) = 7862f96f377432bc84b1d0aec3686ced7556a6939e15afdf6495a711fb009079`，
与上游文档记录的 1.5 值**完全一致**。

> **含义**：签名只保护**目录**（组件名、偏移、大小、flags、明文 SHA-256、CBC IV），
> **不直接保护组件内容**。组件内容是被"明文 SHA-256 也在签名范围内"间接保护的。
> 所以改一个组件后必须同时改目录里的明文哈希，然后重签 —— 这正是 NOVA 的做法。

### 2.2 事实：目录项格式（92 字节）

```c
struct entry {              // 全部小端
  char  name[12];           // 组件名，NUL 填充
  u32   rel;                // 相对偏移 → 实际文件偏移 = rel + 512
  u32   bytes;              // 组件长度（必为 16 的倍数；可为 0）
  u32   dest;               // ★ flash 目的地址（升级时写到哪）
  u32   flags;              // 3 = 加密（5 轮 AES-128-CBC）；2 = 明文
  u8    field32[32];        // ★ 明文 SHA-256（加密组件是"解密后"的哈希）
  u8    field16[16];        // ★ CBC IV
  u8    reserved[16];       // 全 0
};
```

### 2.3 事实：36 个组件全表（实测）

| 名称 | 文件偏移 | 大小 | dest（flash 目的地址） | flags |
|---|---|---|---|---|
| `loader1` | `0x001000` | 4,096 | `0x000000` | 3 |
| `loader2` | `0x002000` | 32,768 | `0x001000` | 3 |
| `loader3` | `0x00a000` | 40,960 | `0x009000` | 3 |
| **`program`** | `0x014000` | **9,895,936** | `0x080000` | 3 |
| `storage` | — | **0** | `0xc40000` | 2 |
| `postboot1` | `0x984000` | 4,456,448 | `0xc40000` | 3 |
| `postboot2` | `0xdc4000` | 7,602,176 | `0x1080000` | 3 |
| `postboot3` | `0x1504000` | 131,072 | `0x17c0000` | 3 |
| `postboot4` | `0x1524000` | 131,072 | `0x17e0000` | 3 |
| `postboot5` | `0x1544000` | 1,835,008 | `0x1800000` | 3 |
| `dram_sleep` | `0x1704000` | 6,144 | `0x19c0000` | 3 |
| `eep_ow_a` | `0x1705800` | 131,072 | `0x19e0000` | 3 |
| `eep_ow_b` | `0x1725800` | 131,072 | `0x1a00000` | 3 |
| `eep_adj` | `0x1745800` | 131,072 | `0x1a20000` | 3 |
| **`eep_fix`** | `0x1765800` | 131,072 | `0x1a40000` | 3 |
| `history` | `0x1785800` | 262,144 | `0x1a60000` | 2 |
| `music` | `0x17c5800` | 3,538,944 | `0x1aa0000` | 3 |
| `osdover` | `0x1b25800` | 8,781,824 | `0x1e00000` | 3 |
| `osddata` | `0x2385800` | 9,699,328 | `0x2660000` | 3 |
| `fileinfo` | `0x2cc5800` | 917,504 | `0x2fa0000` | 2 |
| `ninsho_db` | `0x2da5800` | 655,360 | `0x3080000` | 2 |
| `koutei_kao` | `0x2e45800` | 114,688 | `0x3120000` | 3 |
| `avchd_info` | `0x2e61800` | 16,384 | `0x3140000` | 2 |
| `eep_net_a` | `0x2e65800` | 131,072 | `0x3160000` | 2 |
| `eep_net_b` | `0x2e85800` | 131,072 | `0x3180000` | 2 |
| `wifi_info` | `0x2ea5800` | 131,072 | `0x31a0000` | 2 |
| `nfc_info` | `0x2ec5800` | 131,072 | `0x31c0000` | 2 |
| `zboot` | `0x2ee5800` | 2,048 | `0x31e0000` | 3 |
| `dtb` | `0x2ee6000` | 4,096 | `0x31e0800` | 3 |
| `zimage` | `0x2ee7000` | 2,621,440 | `0x3200000` | 3 |
| `rootfs1` | `0x3167000` | 4,194,304 | `0x3480000` | 3 |
| `rootfs2` | `0x3567000` | 12,582,912 | `0x3880000` | 3 |
| `apu_boot` | `0x4167000` | 262,144 | `0x4480000` | 3 |
| `apu_inst` | `0x41a7000` | 11,264 | `0x44c0000` | 3 |
| `usbcharge` | `0x41a9c00` | 131,072 | `0x44e0000` | 3 |
| `focus_selec` | `0x41c9c00` | **33,554,432** | `0x4500000` | 3 |

> 组件总字节 102,534,144，加 512 头 + 3,584 目录 = 102,538,240 ✅ 与文件长度严丝合缝。
>
> **`dest` 列是造包时最有价值的一列**：它就是"这个组件被写到 flash 的哪个位置"。
> `program` → `0x080000`，与我们已知的 program 运行时基址 `0x83e80000` 是两套坐标
> （flash 线性地址 vs RAM 服务地址），不要混用。

### 2.4 事实：encMode 3 的实现

**证据来源：`.nova-src/installer/gx80inst/aes5.py` 逐行阅读 + 对 GX9 实测解密成功。**

| 项 | 内容 |
|---|---|
| 算法 | **AES-128-CBC，只跑 5 轮**（不是标准 10 轮） |
| 轮数含义 | `AES5`：`_Codec(key, rounds=5)`，密钥扩展只到 5 轮 |
| 密钥 | 16 B 固定（**1.4 与 1.5 共用同一把**，见 §3.2） |
| IV | **每个组件不同**，来自目录项的 `field16` |
| 链式 | 整段 CBC 连续链；跨 8 MB 以上的分块调用时要用"前一块密文"续链 |
| 自检 | `aes5.selftest()` 含 NIST AES-128(10 轮) 与一个物理 5 轮向量，两者都过 |

`aes5.py` 是 **纯 Python T-table 实现**，与维护者的 C 工具逐字节一致
（NOVA 用"重建已知候选包、比对已发布 SHA-256"来证明这一点）。

> **本项目已经跑通**：`from gx80inst import aes5` 直接拿来用，不需要编译任何东西。

### 2.5 事实：NOVA 的打包/重签 recipe 机制

**证据来源：`installer/gx80inst/{package,rebuild,targets}.py` 与 `installer/data/targets.json`。**

`targets.json` 的 `firmware[0].packages` 定义了三类包，**recipe 只用两种 step**：

```jsonc
// GX80 1.2 的 "key" 包：只改 public key
"recipe": [
  { "kind": "pubkey", "component": "program", "offset": "0x63b8d2" }
]

// GX80 1.2 的 "loader6" 包：先放 loader blob + 打 hook 补丁，再改 public key
"recipe": [
  { "kind": "loader_json", "path": "loader/loader_v6_final.json",
    "component": "program", "link_base": "0x20000" },
  { "kind": "pubkey", "component": "program", "offset": "0x63b8d2" }
]

// "identical" 包：不动任何东西，只重签（= 恢复包）
"recipe": []
```

recipe 如何变成补丁（`package.recipe_patches`）：

```python
kind == "pubkey"       → [ (offset, project_public_key_64B) ]
kind == "loader_json"  → [ (blob_addr - link_base, blob_bytes) ]         # 放 blob
                       + [ (hook_addr  - link_base, hook_bytes) ] × N     # 打每条 hook
```

`link_base` 的作用就是把"链接地址"换算成"组件内偏移"——GX80 的 `link_base` 是 `0x20000`。

然后是 `rebuild.rebuild()` 的四步（**这是重签的全部实质**）：

1. `flags==3` 的组件用 `aes5` 解密得到明文
2. 在明文上打补丁
3. **把新明文的 SHA-256 写回目录项 `record + 0x1C`**（32 B）
4. **只从第一个被改动的 16 B 块起重加密**（CBC 特性：前面块不变），
   最后重算 `file[0x40]` 的正文 CRC32

再由 `package.build_package` 补两步：

5. `bump_header`：把头版本两处 +1（GX80 是 `0x1c` 与 `0x2bc`，`0x20→0x21`）
6. `gx80_sign._sign_in_process`：重算 extent 的 ECDSA P-256 签名写 `file[0x220:0x260]`

> **这套流程对 GX9 的适用性**：第 1–5 步**零改动**（只把 `MODEL` 从 `MC262` 换成 `MC282`、
> 把 recipe 的 offset 换成 GX9 的值）；第 6 步**也零改动**（§4.3 实测）。

---

## 3. 关键问题：GX9 1.5 的 AES key 在哪里

> 这一节是全报告的核心。总纲与 `NOVA移植研究.md` 都写着"1.5 该位置已失效"。
> **这个结论是错的——导致它的是一个偏移量没对齐的问题。**

### 3.1 事实：上游的说法（作为起点）

**来源：上游 `docs/gx9-firmware-decryption.md`。**

> A raw 16-byte key at image offset **`0x8d0284`**, service address **`0x84750284`**,
> passed the existing scanner's complete DTB, both rootfs and zboot checks using
> **five-round AES-128-CBC**. Its SHA-256 fingerprint is
> `527bb069f7940900d77f3878a71e9c8bc9a4ac39145a505a4b6fda83c331ac9b`.
> That key subsequently decoded every nonempty component in both update versions.

注意这里同时给了 **1.4 与 1.5 两件事**：上游文档标题是 "decryption and **1.4 comparison**"，
它 explicilty 说 "Both the official GX9 **1.4 and 1.5 packages now decode completely**"。
但 key 的**偏移**是对着**相机运行时 RAM（1.4 固件）**报的。

### 3.2 事实：我们 dump 里的真实偏移是 `0x8d02c4`

**证据来源：对本项目 `out/mem/main_83e80000_00980000.bin` 做全镜像滑窗 SHA-256 扫描。**

```python
# 用上游给出的 key 指纹做 16 字节滑窗搜索
for i in range(len(dump)-16):
    if sha256(dump[i:i+16]) == "527bb069...ac9b": ...
```

**结果：唯一命中 `i = 0x8d02c4`。**

| 偏移（镜像内） | 服务地址 | 16 字节内容 | SHA-256 |
|---|---|---|---|
| `0x8d0284`（上游对 1.4 报的） | `0x84750284` | `00000000000000000000000000000000` | `374708ff…ec37bb`（全零）❌ |
| **`0x8d02c4`（实测命中）** | **`0x847502c4`** | **`27e7c02234c61867935861fe5fb823d0`** | **`527bb069…31ac9b`** ✅ |

> **两处正好差 `0x40`。** 这就是"1.4 在 `0x84750284`、1.5 看起来失效"的全部原因：
> **不是 key 没了，是整个数据块在 1.5 里后移了 0x40 字节。**

### 3.3 事实：`0x40` 位移的具体形态

**证据来源：1.5 官方 `program` 明文的三处交叉比对。**

1.4 → 1.5 有三处独立的"指针/数据"整体移动了 `+0x40`，互相印证：

| 对象 | 1.4 位置（上游） | 1.5 位置（实测） | 位移 |
|---|---|---|---|
| AES key（16 B） | `0x8d0284` | `0x8d02c4` | `+0x40` |
| 验签公钥（64 B） | `0x7a2b6a` | `0x7a2baa` | `+0x40` |
| 验签描述符（len + ptr） | `0x04622bac + 0x54/0x58` | `0x04622c40` / `0x04622c44` | `+0x40` |

**但这个位移不是全镜像的。** 我原本假设"1.4→1.5 多出 0x40 字节、其后整体平移"，
**实测证否**：

- 官方 1.5 `program[0xd0000:]` 与我们的 RAM dump `[0xd0000:]` **逐字节相同**
  （见 §3.5 的区域外差异 = 0）
- 拿 23 个上游 1.4 代码地址去 1.5 里找函数序言：**`+0` 命中 9 个，`+0x40` 只命中 1 个**

**结论（事实）：1.4→1.5 的代码区基本**没有**整体平移；只有 key/公钥/描述符
这片数据区局部后移了 0x40。因此**上游对 1.4 代码地址的分析，绝大多数可以直接用于 1.5。**

### 3.4 事实：从**我们自己的 dump** 就能恢复 key（不需要碰相机）

这一点很重要，因为它把总纲 §9 的 "GX9 1.5 的 AES key ❌ 未知" 直接翻成 ✅。

**证据链（三条，互相独立）：**

**(a) key 逐字节在 dump 内**：`dump[0x8d02c4 : 0x8d02c4+16] == 27e7c02234c61867935861fe5fb823d0`，
其 SHA-256 与上游指纹**完全相等**。

**(b) dump 就是 1.5 的 program**（这条是最硬的）：

```
dump[program+0x80000 : program+0x80000+0x20000]（128 KiB）
   SHA-256 = e1a6a8d65902cdc8755aa38562411e9b33e4c2234c028182881883e1b4bf3fa2
上游记录的 1.5 `eep_fix` 官方 plaintext
   SHA-256 = e1a6a8d65902cdc8755aa38562411e9b33e4c2234c028182881883e1b4bf3fa2   ✅ 完全相等
```

`eep_fix` 是随固件一起下发的 128 KiB EEPROM 默认镜像，**129 个块的整块哈希不可能误撞**。

**(c) dump 的读取是完整的**：`main_83e80000_00980000.okmap` 全文件都是 `0x01`
（即每个字节都标记为"读成功"），所以 `0x8d0284` 处的 0 **不是读失败**，是真值。

> **所以：`0x8d0284` 是 1.4 的位置；1.5 的位置是 `0x8d02c4`。
> 我们手上的 dump 是 1.5，用 1.4 的偏移去读当然读到 0——这不是"key 失效"。**
>
> ⚠️ **顺带一个交叉验证**：我们的 `out/mem/loader3.bin` 是 512 KiB 的原始窗口，
> 其中**前 40,960 字节与官方 1.5 `loader3` 逐字节相同（差异 0）**。
> 官方组件长度正好是 40,960，所以这 0 差异覆盖了整个官方 loader3 ——
> 即**我们的 loader3 dump 是完整的 1.5 版本**。
> （上游另记录"1.5 的 loader3 与 1.4 仅差 1 字节 @`0x157e`"；
> 我们手上没有 1.4 的 loader3，故**无法自行确认那 1 字节落在哪**，仅记录。）

### 3.5 事实：key 区域的完整结构

```
program+0x8d02b8  u32 = 1                     ; 计数器/标志
program+0x8d02bc  u32 = 1                     ; 计数器/标志
program+0x8d02c0  u32 = 0                     ;
program+0x8d02c4  16 B = 27e7c022…5fb823d0    ; ★ AES-128 内容密钥
program+0x8d02d4  64 B = "WZdHYAXgu7Cn691VML/k5tjCr9zKjRfR15/eP1oxdZEG/0sBU+Mch1C0DcrPnGk6"
                                              ; 64 字符可打印 ASCII（Base64 风格），
                                              ; 全镜像唯一出现，rootfs/postboot/eep_fix 中均 0 命中
program+0x8d0314  8 B = 00000000 ffffffff     ; 边界哨兵
```

> **推测（未验证）**：64 字符的可打印串紧跟在 16 B 密钥之后，形态像"密钥的文本化副本"
> 或"配对标识"。它**不出现在任何组件、rootfs、postboot 里**，只在 program 的这一处。
> 若它是密钥的另一种编码（如 Base64），那就能解释"为什么换地址也能找到 key"。
> **这一点没有证据，不采纳任何结论。**

### 3.6 事实：用这把 key 解开官方 1.5 的全部组件

**证据来源：`decode.py`（复用 NOVA `aes5.py`）对 `GX9__V15.bin` 全量解密。**

```
package 102538240 bytes sha=c08354c9…f5b801
  magic=UPD\0  model=MC282  hdrlen=512  fmt=512
  body_len@0x3c=102537728 (len-512=102537728)   crc@0x40=0xaf368de2 calc=0xaf368de2  ✅
  directory count = 36
  OK  loader1      …  OK  loader3   …  OK  program  …  OK  postboot1..5  …
  OK  eep_ow_a/b / eep_adj / eep_fix / music / osdover / osddata / koutei_kao
  OK  zboot / dtb / zimage / rootfs1 / rootfs2 / apu_boot / apu_inst
  OK  usbcharge / history / fileinfo / ninsho_db / avchd_info / eep_net_a/b
  OK  wifi_info / nfc_info / dram_sleep / focus_selec
VERIFIED 35 components, 0 mismatched
```

**35/35，0 失败。** 每个组件的明文 SHA-256 都与**包内目录里签过名的** `field32` 精确相等。

顺手拿到的解压后 magic（可用作未来的快速校验）：

| 组件 | 明文前 4 字节 | 含义 |
|---|---|---|
| `loader1/2` | `110000ea` | ARM `b` 指令 |
| `loader3` | `1b0000ea` | ARM `b` |
| **`program`** | **`74f09fe5`** | `ldr pc, [pc, #0x74]` ← **与上游描述完全一致** |
| `postboot1..5` | `4c4f4144` | `"LOAD"` |
| `dtb` | `d00dfeed` | FDT magic |
| `rootfs1/2` | `68737173` | `"hsqs"` = SquashFS |
| `zboot` | `c0000cf1` | — |
| `usbcharge` | `55534243` | `"USBC"` |
| `koutei_kao` | `44594330` | `"DYC0"` |
| `osdover` | `46444c20` | `"FDL "` |

### 3.7 事实：官方 program 与我们的 RAM dump 差多少

| 项 | 值 |
|---|---|
| 长度 | 都是 9,895,936 B |
| 不同字节数 | **210,683** |
| 首个差异（组件内偏移） | `0x000160`（= link `0x03e80160` = 服务地址 `0x83e80160`） |
| 末个差异（组件内偏移） | `0x0cffff` |
| 偏移 `0xd0000` 之后的差异 | **0**（`program[0xd0000:] == RAM[0xd0000:]` 逐字节相同） |

上游对 1.4 报的是 211,636 字节、同样"全在 `0xd0000` 之前"。
我们实测 210,683，**量级与分布完全吻合**，差异只是 1.4 vs 1.5 的版本差。

> **含义**：`program` 的前 `0xd0000` 是**运行时会变的区域**
> （启动记账、scatter-copy 落地的初值、被填 0 或 ff 的区）。
> 这就是为什么"RAM 快照"算出的整镜像 SHA-256 永远对不上"更新包明文"。
> **以后不要用整镜像哈希去判断 dump 是否可信，要用区域哈希（如 `eep_fix`）。**

---

## 4. 附带解决：NOVA 的"闸门"——公钥位置

总纲把"找到 GX9 公钥位置"列为**闸门**（估 1–2 周）。**这一条也顺手解决了。**

### 4.1 事实：公钥的描述符（1.5）

`program` 里的验签参考描述符（`program+0x7a2c40` 起，实测 u32 逐项）：

```
link 0x04622c40  u32 = 64          ; 公钥长度
link 0x04622c44  u32 = 0x04622baa   ; ★ 公钥指针
```

与上游对 1.4 的描述 `0x04622bac + 0x54/0x58 → len=64, ptr=0x04622b6a` **结构完全同构**，
数值整体 `+0x40`。

### 4.2 事实：公钥本体

```
program+0x7a2baa  64 B = 5457292f06fd79bf e31382149189bfda 91c46a6835f60328
                         0c632239657e051e ac5ad377c683d244 717cc7b6d34fca34
                         7d9c981a2d14e29d b85c667020f58f51
```

| 校验 | 值 |
|---|---|
| 这 64 字节的 SHA-256 | `9f1c0f68e2bad2b265fae5b36d625bf9bc0a9e6c49302542fa4a1815730829d1` |
| 上游记录的公钥 SHA-256 | `9f1c0f68e2bad2b265fae5b36d625bf9bc0a9e6c49302542fa4a1815730829d1` ✅ |

格式：**X‖Y 各 32 字节小端**（与 GX80 的 `gx80_sign.py` 约定一致）。
全镜像只有这一处 64 字节块的哈希命中。

> **这就是"写进新公钥的地方"**：`program+0x7a2baa`。
> GX80 的 recipe 写的是 `{"kind":"pubkey","component":"program","offset":"0x63b8d2"}`，
> **GX9 对应的写法将是 `"offset": "0x7a2baa"`**（尚未真机验证，见 §7）。

### 4.3 事实：`gx80_sign.py` 原样验证 GX9 官方包 → True

**证据来源：直接 import NOVA 的 `gx80_sign`，用上面这把公钥验官方 1.5 包的签名。**

```python
ext  = gx80_sign.extent(fw)            # 0x2a0 + 0x4c + 36*0x5c = 3,388 B
sha256(ext) = 7862f96f377432bc84b1d0aec3686ced7556a6939e15afdf6495a711fb009079
                                        # ↑ 上游记录的 1.5 extent 哈希，完全一致
gx80_sign.verify(PUB, ext, fw[0x220:0x260])  →  True
```

> **含义（这是造包可行性的分水岭）**：
> GX9 的签名区间、字节序（`e` 当小端整数）、曲线（P-256）、`r‖s` 布局
> **与 GX80 完全相同**。`gx80_sign.py` 一行不改就能用。
>
> 所以"用项目私钥重签一个改过的 GX9 包"在**工具层面已经完全就绪**，
> 前提只剩"相机是否接受项目公钥"——而那又回到 §6 的真机问题。

### 4.4 事实：更新器的 policy halfword

**来源：上游 `docs/gx9-flashing-research.md` + 我们实测。**

```
policy 位置：eep_fix + 0x1801a  =  program + 0x9801a  =  link 0x03f1801a
官方 1.5 值：00 00   ← 低字节 0 = 走官方 ECDSA 验签路径
```

实测三方一致：

| 检查 | 结果 |
|---|---|
| 官方包 `eep_fix[0x1801a:0x1801e]` | `00000000` |
| 官方包 `program[0x9801a:0x9801e]` | `00000000` |
| `eep_fix` 是否 == `program[0x80000:0x80000+128K]` | **True**（eep_fix 是 program 内的默认镜像副本） |

上游的额外结论（**未在本项目验证，仅记录**）：

- 把这一半字改成 `01 00` → 更新器**跳过 ECDSA**，直接进下一解析阶段
- 它属于**固定设置区（fixed bank）**，改 program 里的副本**不持久**：
  原生 bank loader（`0x0426ad4e`）会把 flash 里的存储版重新覆盖回来
- 持久化必须同时改 `eep_fix` 这个**组件**（`dest = 0x1a40000`）

> 换算核对（我们自己算了一遍，与上游吻合）：
> `dest 0x1a40000 - 存储边界 0xc40000 = 0xe00000`；`0xe00000 / 512 = sector 0x7000`；
> 虚拟 flash 地址 `0x40e00000 = 0xc000000 + 0xe00000`。三式自洽。

---

## 5. 推测区（明确与事实分开）

以下都是**推断**，没有证据支撑，写在这里是为了将来不重犯"用推测当结论"的错。

| 编号 | 推测 | 依据 | 风险 |
|---|---|---|---|
| I-1 | 64 字符 ASCII 串是 AES key 的文本编码或配对 ID | 紧邻 16 B 密钥、形态像 Base64、全镜像唯一 | 若真，则换 key 时要连它一起换；**没有任何证据** |
| I-2 | `+0x40` 位移源于版本结构表的增删 | 三处指针/数据一致后移 | 可能只是巧合的三处独立偏移 |
| I-3 | GX9 的 pubkey recipe offset = `0x7a2baa` | 公钥实测位置 | 可能相机另有校验（如另一处哈希） |
| I-4 | GX9 的 `header_bump` 也是两字节 `0x1c`/`0x2bc` | 结构同 GX80，且实测两处都是 `0x0151` | 升 1.5→1.6 的语义未验证 |
| I-5 | 1.4 的代码地址可整体用于 1.5 | 23 个地址中 9 个直接命中序言 | 未命中的 14 个可能是"真变了"或"本身不是函数首址" |

**明确不成立的旧假设（本轮已证否）**：

- ❌ "1.4→1.5 全域平移 0x40" → 实测 `program[0xd0000:]` 与 1.4 系内容一致，且 `+0x40` 序言命中率仅 1/23
- ❌ "GX9 1.5 的 AES key 位置已失效" → 只是偏移从 `0x8d0284` 变成 `0x8d02c4`

---

## 6. 明确**还拿不到** / 必须真机的东西

| 项 | 状态 | 为什么静态解决不了 |
|---|---|---|
| **program 写坏后 loader3 能否启动** | ❌ **仍未知（唯一硬阻断）** | 判定在加密 bootrom / loader 层，且需真实故障态 |
| UART 物理测试点 | ❌ 未找到 | 硬件图纸/拆机 |
| `MC282.upd` 的按键组合 | ❌ 未确认 | 上游只逆出"按键 predicate 要求 `0x508` 位"，**物理键名未建立** |
| 4 个 MTD 分区内容 | ❌ 未读 | 需 `0x94xxxxxx`（白名单外） |
| 项目公钥能否被 GX9 接受 | ❌ **零验证** | 必须真机刷一次 |
| policy 改 1 后能否持久 | ❌ 未验证（上游只在仿真里做过） | 需真机 + 断电测试 |
| 1.4 官方包 | ⚠️ 仅第三方镜像 | 松下原 URL 已 404 |
| `GX9__V14.bin` 的复用（对照用） | ⚠️ 未下载 | 非必需，仅作 1.4↔1.5 差异研究 |

---

## 7. 下一步动作清单（按可执行性排序）

### 第 0 步（立刻，零风险）· 归档官方包

```bash
mkdir -p firmware
cp GX9__V15.zip  firmware/           # 100,196,752 B
cp GX9__V15.bin  firmware/           # 102,538,240 B（已解压）
# 钉死：sha256(GX9__V15.bin) = c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801
```

**理由**：1.5 是 GX9 最终版；1.4 的官方 URL 已经 404，1.5 随时可能下架。
**这一步不需要任何新信息，今天就能做。**

### 第 1 步（纯离线，可全自动）· 把 GX9 接进 NOVA 的构建管线

在 `.nova-src/installer/data/targets.json` 之外**新建**一个 GX9 profile（不要改 GX80 的），填：

| 字段 | GX9 值 | 来源 |
|---|---|---|
| `official_package.name` | `GX9__V15.bin` | §1.1 |
| `official_package.size` | `102538240` | §1.2 |
| `official_package.sha256` | `c08354c9…f5b801` | §1.2 |
| 包型号 | `MC282` | §2.1 |
| `pubkey` recipe offset | `program+0x7a2baa` | §4.2 |
| AES key | `27e7c02234c61867935861fe5fb823d0` | §3.2 |

然后跑**"identical 包"自测**：recipe 为空、只重签、头版本 +1，
确认产物能被 `gx80_sign.verify` 验过、其它字节与官方只差签名+CRC+头版本。

**价值**：这一步**完全离线**，却能证明"GX9 的打包链是通的"。
一旦通过，就只剩下"相机认不认"这一个未知量。

### 第 2 步（离线）· 用 1.4 的上游结论给 1.5 做地址表

上游对 1.4 给出了一整套**验签/更新器**原生地址（§顶部引用表）。
拿 1.5 明文重跑一遍上游的 `tools/gx9_update_auth_verify.py` 与
`tools/gx9_sd_update_route_verify.py`（它们本来就是离线跑 Unicorn），
把 1.4 地址逐条映射到 1.5，产出**本项目的 GX9 1.5 地址表**。

**产出**：`archive/GX9-1.5-地址表.md`（与 GX80 的表并列）。

### 第 3 步（仍需真机，但只读）· 补最后一块静态证据

`loader3`（`0x80000000`）、`zboot`（`0x80120000`）已在我方 dump 内（前 40,960 与官方一致），
但**判定"program 坏后能否启动"的那层不在其中**。需要的是：

```bash
# 相机进 service mode（P + PLAYBACK + AF/AE LOCK + →）
python usb/gx9_loader_probe.py dump 0x80000000 0x80120000 --out loader3_full
```

**这是只读**（L0），但仍需连接相机——**本报告全程未执行**。

### 第 4 步（真机 + 写 flash）· **在 §6 第一项有答案之前不要做**

把"identical 包"（官方内容 + 项目签名）刷进去，验证：
①相机接受项目公钥；②能启动；③能刷回。

**这是 L3，不可逆。** 前置条件：§6 第一项有答案，或至少有一条验证过的恢复通道。

---

## 8. 本轮实际执行的命令（全部只读/纯网络，可重跑）

```bash
# —— A1：拿官方包 ——
curl -sL "https://panasonic.jp/support/global/cs/dsc/download/fts/dl/gx9.html"
#   → GX9__V15.zip / 100,196,752 B / GX9__V15.bin
# 直链（支持 Range，需 16 路并行）
curl -r <start>-<end> "https://av.jpn.support.panasonic.com/support/share2/eww/com/dsc/fts/zip/GX9__V15.zip"
sha256sum GX9__V15.bin   # c08354c9…f5b801

# —— A2：解密 ——
python decode.py GX9__V15.bin 27e7c02234c61867935861fe5fb823d0
#   → VERIFIED 35 components, 0 mismatched

# —— 交叉验证 ——
python x1.py   # RAM差异 210,683 B（全在 0xd0000 前）；key 位置；签名 True
python x7.py   # policy halfword = 0；eep_fix == program+0x80000
```

**未执行**：任何 `usb/` 脚本、任何 flash/SD/RAM 写、任何 Fn1+Fn2 组合。

---

## 9. 与既有文档的关系（需要改的口径）

| 文档 | 旧口径 | 本报告的新事实 |
|---|---|---|
| `GX9-总纲.md` §9 | "GX9 1.5 的 AES key ❌ 未知" | ✅ 已知：`0x8d02c4`，且**我方 dump 内就有** |
| `GX9-总纲.md` §9 | "公钥位置 ❌ 未知（闸门）" | ✅ 已知：`program+0x7a2baa` |
| `GX9-总纲.md` §5.4 | "从 RAM 恢复 1.5 的 AES key：1–2 天" | ✅ **已完成（0 天）** |
| `NOVA移植研究.md` §4 拦路石 3 | "1.5 该位置已失效（`00`）" | ⚠️ **勘误**：是偏移 `+0x40`，非失效 |
| `NOVA移植研究.md` §6.1 | "GX9 官方固件包 ❌ 没有" | ✅ 已有，含 SHA-256 |
| `NOVA移植研究.md` §6.1 | "上游 `lumix-firmware-research` ❌ 没有" | ✅ 已定位：`flickering-star/lumix-firmware-research` |

> ⚠️ `NOVA移植研究.md` 里写的仓库名 `lumix-firmware-research` **不是组织名而是仓库名**。
> 实际有效的是 `github.com/flickering-star/lumix-firmware-research`
> （另有 `wynnmod/`、`fyved24/` 两个同名仓库，但**都是空仓库**，size=0）。

---

## 10. 一句话

> **官方包拿到了（SHA-256 与独立记录逐字节一致），key 也解了（就在我们自己的 dump 里，偏移 `0x8d02c4`），
> 35/35 组件解密全过，公钥和验签描述符都定位了，`gx80_sign.py` 原样能验官方包签名。**
>
> **"解密 → 改 → 重签"这条链，GX9 这边已经没有任何密码学缺口。**
> **唯一没动的还是那个问题：program 写坏后 loader3 能不能启动。**
