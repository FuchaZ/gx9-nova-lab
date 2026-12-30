/* gx9_plat.c — NOVA plat.h 在 GX9 上的实现（只实现 cube.c 需要的子集）
 *
 * cube.c 需要：p_fopen / p_fread / p_fclose / p_fsize / p_fseek
 * 另外提供 memcpy / memset / memmove —— 不是给 cube.c 用的，而是**编译器**
 * 会为结构体整体赋值和零初始化自动生成对它们的调用（-fno-builtin 只挡住内建
 * 识别，挡不住 ABI 层面的 libcall）。链接时若缺这两个符号会直接报未定义。
 *
 * ★ 为什么 p_fsize 用 0x84209C64 而不是 0x84209CE8（地址表把后者记成 fs_seek）：
 *   0x84209CE8 根本不接受 whence —— 反汇编里 `push {r2,r3,r4,lr}` 之后只把
 *   s64 off 交给底层 0x8417988A，而 0x8417988A 的第一件事是 `strd r0,r0,[r5]`
 *   把输出清零，再回填当前值。**它是 size/tell，不是 seek。**
 *   真正带 whence 的是 0x84209C64（vtable+3）：`ldr r0,[sp,#0x28]` 取第 4 个
 *   参数，然后 `cmp r0,#1` / `cmp r0,#2` 分派，0=SET 1=CUR 2=END，最后调
 *   0x84178B0A 做实际定位。固件自己的「定位后写」包装（0x840E594A）走的就是
 *   这条 vtable 项 —— 是固件在用的路径，不是我的猜测。
 *
 * 这一条很重要：cube.c 靠 p_fsize 拿到文件长度，才不会读到 EOF 触发
 * 「fs_read 返回 0x8000xxxx」那个坑（NOVA 注释 b25）。拿不到长度它也能退化
 * 工作（把「已有数据之后再出错」当 EOF），但会丢掉文件尾部不足一个 chunk 的
 * 内容 —— .cube 文件的最后几行恰恰是数据行，丢了就 CUBE_E_COUNT。所以
 * p_fsize 必须真的能工作。
 */
#include "gx9_plat.h"

/* ---------------------------------------------------------------- 固件函数绑定
 * 用 `| 1` 标注 Thumb 位；clang 对常量函数指针生成 `blx rN`（已由探针确认），
 * 而不是 `bl` —— 后者不会置 EPSR.T，进 Thumb 函数会跑飞。 */
static int (* const f_open)(gx9_fs_file *, const char *, int, int) =
    (int (*)(gx9_fs_file *, const char *, int, int))GX9_THUMB(GX9_FS_OPEN);
static int (* const f_read)(gx9_fs_file *, void *, u32) =
    (int (*)(gx9_fs_file *, void *, u32))GX9_THUMB(GX9_FS_READ);
static int (* const f_close)(gx9_fs_file *) =
    (int (*)(gx9_fs_file *))GX9_THUMB(GX9_FS_CLOSE);
static s64 (* const f_seek)(gx9_fs_file *, int, s64, int) =
    (s64 (*)(gx9_fs_file *, int, s64, int))GX9_THUMB(GX9_FS_SEEK);

/* ---------------------------------------------------------------- 单流状态
 * plat.h 的契约就是「同时只有一个顺序读流」，与 NOVA 在 GX80 上一致。 */
static gx9_fs_file g_file;
static int g_open;

/* 错误判定：失败时固件返回 0x8000xxxx 族。s64 高位非零也视为失败。 */
static int seek_bad(s64 r) { return ((u64)r >> 32) != 0; }

int p_fopen(const char *path)
{
    if (g_open) { f_close(&g_file); g_open = 0; }
    if (f_open(&g_file, path, 2, 0) != 0) return -1;   /* mode=2 access=0 → 只读 */
    g_open = 1;
    return 0;
}

int p_fread(void *dst, u32 len)
{
    if (!g_open) return -1;
    return f_read(&g_file, dst, len);      /* 字节数，或 0x8000xxxx（负） */
}

void p_fclose(void)
{
    if (g_open) { f_close(&g_file); g_open = 0; }
}

int p_fseek(u32 off)
{
    if (!g_open) return -1;
    s64 r = f_seek(&g_file, 0, (s64)off, 0);      /* whence 0 = SET */
    return (seek_bad(r) || (u32)r != off) ? -1 : 0;
}

int p_fsize(void)
{
    s64 end, back;
    if (!g_open) return -1;
    end = f_seek(&g_file, 0, 0, 2);               /* whence 2 = END */
    if (seek_bad(end) || (u32)end >= 0x80000000u) return -1;
    back = f_seek(&g_file, 0, 0, 0);              /* 回到开头 */
    if (seek_bad(back) || (u32)back != 0) return -1;
    return (int)(u32)end;
}

/* p_file_read —— 一次性读完（cube.c 不用，但 plat.h 有契约；保持可用）。 */
int p_file_read(const char *path, void *dst, u32 max)
{
    int n;
    if (p_fopen(path)) return -1;
    n = p_fread(dst, max);
    p_fclose();
    return n;
}

/* ---------------------------------------------------------------- 内存原语
 *
 * 固件有 memcpy 0x841B4D0C / memset 0x841B4CB8，但它们是 **ARM 态**。
 * 从 C 里调用要靠函数指针 + `blx` 才能切换状态；一旦编译器把它优化成
 * `bl`（常量折叠是合法的），就会以 Thumb 态跳进 ARM 指令 —— 静默跑飞。
 * 这条 payload 在开机路径上、又在图像管线里，跑飞的代价太大。
 * 所以这里自己实现：纯 Thumb、无外部依赖、可被 capstone 逐条校验。
 * 代价是比 NEON 版慢，但 cube 的一次性转换和每次 2.9 KB 的拷贝都不在乎。 */

void *memcpy(void *dst, const void *src, u32 n)
{
    u8 *d = (u8 *)dst; const u8 *s = (const u8 *)src;
    while (n >= 4) { *(u32 *)d = *(u32 *)s; d += 4; s += 4; n -= 4; }
    while (n--) *d++ = *s++;
    return dst;
}

void *memset(void *dst, int c, u32 n)
{
    u8 *d = (u8 *)dst;
    u32 w = (u32)(u8)c;
    w |= w << 8; w |= w << 16;
    while (n >= 4) { *(u32 *)d = w; d += 4; n -= 4; }
    while (n--) *d++ = (u8)c;
    return dst;
}

void *memmove(void *dst, const void *src, u32 n)
{
    u8 *d = (u8 *)dst; const u8 *s = (const u8 *)src;
    if (d == s || n == 0) return dst;
    if (d < s) return memcpy(dst, src, n);
    d += n; s += n;
    while (n--) *--d = *--s;
    return dst;
}
