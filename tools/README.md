# tools · 造包 / 验签 / 审计 / 解包（纯离线）

> 状态：**现行**。这些工具**不连接相机、不写卡**；需要连相机的在 [`usb/`](usb/README.md)。

| 工具 | 作用 |
|---|---|
| `lumix_unpack.py` | 任意机型 UPD 解包（按机型字选密钥，逐项验 sha256）；`test_lumix_unpack.py` 自检 |
| `fw15_extract.py` | GX9 1.5 官方包解包 + 逐组件校验 |
| `gx9_patch.py` / `gx9_build.py` / `gx9_cbuild.py` | 造包链：patch → 重建 → 验签/审计 |
| `gx9_audit_pkg.py` / `gx9_pkgdiff.py` | 包审计与逐字节 diff |
| `gx9_bumpver.py` / `gx9_mksigzero.py` / `gx9_make_minimal.py` | 版本字、全零签名、最小包 |
| `gx9_chain.py` / `gx9_tramp.py` / `gx9_loader_blob.py` | 加载链、跳板、loader blob 生成 |
| `cube2novaluts.py` / `test_lut_pack_order.py` | `.cube` 转换与 LUT 打包顺序对拍 |
| `bake_s5l_gx9.py` | `.cube/.vlt` → S5L1（17³/33³ Direct-YCbCr，GX9 delta）；GX9 载荷按 17³ 子集取 9³；统一 S5L 模型：`--nova-slots` 输出 `N.S5L`（1..64 槽，`--start 57` 追加新 LUT），`--gx9-slots` 旧路线 `LUT00..03.S5L` |
| `nova_builtin_to_s5l.py` | 从 `NOVALUTS.BIN` + `gx9_ldr.c` 的 `g_curated_films[]` 导出 56 个自带 S5L（`A:\LUTS\1..56.S5L`，17³；9³ 节点 bit-exact，逐条回读校验）；LUT 总数上限 64 |
| `repack_novaui.py` | `NOVAUI.BIN` v4 离线重打包（A 去 12 个胶卷罐 / B + 字体 4→2-bit AA / C + 按固件源码字符串裁未用非 ASCII 字形）；纯 Python stdlib、写后重新解析自检；`test_repack_novaui.py` 自测 |
| `rebuild_novaui_misans.py` | 在 C 版 `NOVAUI.BIN` 上把汉字改用 MiSans-Medium 重渲染，并按 `out/novaui-opt/misans_extra_chars.txt` 新增常用汉字（生成 NOVAUI_M）；默认输出**单一大字库**（F0=F1=F2，适配 NOVAUI_MAX_SZ 221,184 B；`--multi-font` 仅旧实验）；`--lut-dir <路径>` 递归扫描 `.S5L/.cube/.CUB` 标题的 CJK 字、`--update-extra-file` 重建成功后把新增字自动追加到 extra chars 文件（`--font` 缺省探测 `%APPDATA%` / `%LOCALAPPDATA%` 的 `misyrup/fonts/MiSans-Medium.ttf`）；依赖 Pillow + fontTools + MiSans TTF，写后自检；`test_rebuild_novaui_misans.py` 自测 |
| `lzo1x.py` / `sqfs_read.py` | 压缩与 squashfs 读取 |
| `check_usb*.ps1` | Windows 侧 USB 枚举检查（只读） |
| `check_docs_links.py` | Markdown 相对链接检查（`python tools/check_docs_links.py`） |

> 旧 navv 路线的源码/补丁/探针和早期研究脚本（原 `archive/legacy/`）已在 [`docs-archive`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive) 分支（`main` 不含 `archive/`）；
> 本目录中引用旧源码的脚本（`gx9_cbuild.py`、`gx9_cube_test.py`、`gx9_minbuild.py`、`gx9_swapprobe_build.py`、`gx9_gate_trace_build.py`）的路径仍指向 `archive/legacy/port/`，需先检出 `docs-archive` 分支的文件再运行。
> 现行构建见 [`../docs/operations/build.md`](../docs/operations/build.md)。

约定：**固件镜像、密钥、dump 一律不放在仓库里**（`.gitignore` 已排除 `fw/`、`secrets/`、`out/`）。
