# port/gx9/luminol -- the GX9 binding of Luminol's firmware graphics API

> 2026-12-13。路线 B（内核 OpenVG HUD）的第一块地基。
> 设计依据：`gx9-nova-lab/docs/analysis/OpenVG-GX9地址表-2026-12-13.md`、
> `Luminol迁移计划-2026-12-13.md`。

## 这是什么

Luminol 的 UI（panel / HUD / dialog / LUT picker）**不自己画像素**——它调用固件自己的
OpenVG 1.1 和 FDL 矢量字体引擎。这个目录把那套调用绑定到 GX9 的地址上。

**它只做一件事**：把 `s5_fw_vg_*` / `s5_fw_egl_*` 变成能在 GX9 上调用的薄封装。
不含 UI 框架、不含插件系统、不含 LUT 逻辑。

## 文件

| 文件 | 内容 |
|---|---|
| `s5_fw_api_gx9.h` | 22 个 VG + 6 个 EGL 的地址常量、声明、OpenVG/EGL 常量表 |
| `s5_fw_api_gx9.c` | 薄封装实现（device: 函数指针调用；host: 转发到 stub） |
| `test_fw_api_gx9.c` | host 测试：参数顺序、f32 位模式、前置门、地址常量 |
| `s5_fw_fdl_gx9.h` | GX9 FDL layout/draw + 5 个全局的草案绑定（[C]，未链接） |
| `s5_fw_fdl_gx9.c` | 草案实现：50 B 上限、RAM-only probe（拒绝 `0x0F000000+`） |
| `test_fdl_gx9.c` | host 测试：地址 / 参数 / 上限 / 只读 probe（55/0） |

## 为什么是函数指针而不是 BL

这些函数在 postboot1（`0x847F0000..0x84C30000`），payload 链接在 `0x00A13000`——
相距 130 MB，远超 Thumb-2 `BL` 的 ±16 MB。`BLX` 经寄存器没有范围限制，
`|1` 保留 Thumb 位（PAYLOAD-RULES 9）。

## 为什么 f32 参数是 u32

这些固件函数用 **SoftFP ABI**：`float` 通过**整数寄存器**传递。
所以 `vg_setf(u32 param, u32 val_f32)` 的第二个参数是 `0x3F800000` 这样的位模式，
**不是** C 的 `float`。让编译器自己传 `float` 会走 VFP 寄存器，参数就丢了。

## 前置门：画之前必须先问

```c
if (!s5_gx9_vg_context_ready()) return;   /* 没有 OpenVG context，什么都不画 */
```

Luminol 的三道门（`s5_ui_render.c:1958-1976`）在这里合成一个调用：
context 非空 + API id 是 `0x30A1`。API id 读 `[ctx+8]`（`eglBindAPI` 写、
`eglGetCurrentContext` 读，两处都已在地址表里核准），因为 `eglQueryAPI`
在 GX9 上没有严格形态。

**指针先做范围检查**（VG 绑定当前 `0x04000000..0x40000000`、4 字节对齐）：
一个失效的 context 指针不能变成渲染钩子里的一次未映射读。
FDL 草案把上界收紧到 `0x0F000000`：`0x0F000000+` 是 OSD/字体 NAND 映射，绝不解引用。

## 构建与测试

```bash
# host 测试（参数顺序 / f32 / 前置门 / 地址）
clang -O1 -DS5_FW_HOST -I. test_fw_api_gx9.c s5_fw_api_gx9.c -o test_fw && ./test_fw
# 期望：PASSED (0 failures)

# ARM 目标（栈占用应全为 0：纯薄封装）
clang --target=armv7a-none-eabi -march=armv7a -mthumb -O1 -ffreestanding -nostdlib \
      -fPIC -fno-builtin -mfloat-abi=soft -mno-unaligned-access -I. \
      -fstack-usage -c s5_fw_api_gx9.c -o fw.o
```

## 已绑定（22 VG + 6 EGL）

浮窗需要的最小 14 个 VG 全部在内，外加 `vg_clear` / `vg_draw_path` /
`vg_draw_subimg_dmp` / `vg_create_std_img_dmp` / `vg_get_error` / `vg_finish`。

EGL 6 个：`get_error` / `get_current_ctx` / `get_current_surf` / `query_surface` /
`bind_api` / `wait_client`。

## FDL 草案（2026-12-14，未链接）

S5 的 `text_create_path` / `text_draw_path` 在 GX9 上不存在：`0x847FD316` 是 layout、
`0x847FD962` 是 draw，参数形状不同。`s5_fw_fdl_gx9.{c,h}` 把这套形状写成草案，host 测试
**55/0**；文件头标注 **[C]**，参数形状要等 `FDLPROBE` 飞行确认。它**没有链接进镜像**，
也不改变已验证的 VG 路径。

## 还没做（下一步）

1. **在 unicorn 里跑通调用链**：用假 VG 实现验证参数、栈对齐、返回路径。
2. **挂点**：`0x847F3314`（present 前）——固件自己在 `0x847F344C` 就这么画。
3. **第一个可见成果**：半透明圆角矩形。
4. **FDL 文字**：草案封装与 host 测试已完成；剩下的唯一一步是 FDLPROBE 飞行确认三个全局/参数形状，再链接。

## 地址来源与复核

每个地址都来自 `OpenVG-GX9地址表-2026-12-13.md`，该文档逐条记录了：
- 从哪个 S5 地址映射（`registry/s5_v29.json`）
- GX9 地址与字节级证据（函数序言、参数寄存器、movw 常量）
- 本会话的独立复核结论

**两条必须记住的纠错**：
1. `0x848D4844` **不是** `vgDrawPath`（它是 image 类，8-9 参数）；
   正确的是 `0x848D4A4A`（2 参数）。
2. **EGL 不能用 VG 的 delta**（`0x7E2FACFC`）：8 个里只有 2 个吻合，必须单独定位。
