/* gx9_hostsim.c — 在 PC（wasm32）上跑与相机**完全相同**的 cube.c + lut3d.c
 *
 * 为什么需要它：
 *   out/GX9CUBE.bin 里真正带逻辑的只有两段 —— cube_convert()（解析 .cube）
 *   和 lut3d_pack()（表 → 硬件节点表）。相机上没有串口、不能调试，所以这里把
 *   同一份源文件编到 wasm32 跑起来，与上游 tools/cube2gx3.py（numpy 浮点参考）
 *   逐字节比对。由 tools/gx9_cube_test.py 驱动。
 *
 * plat 层用内存里的假文件，不碰真文件系统：
 *   harness_set_file(ptr, len) 把 .cube 文本塞进来，p_fopen 就"打开"它。
 *
 * 不参与相机侧构建（tools/gx9_cbuild.py 的 SOURCES 里没有它）。
 */
#include "plat.h"

/* ---------------------------------------------------------------- 假文件系统 */
static unsigned char *g_data;
static unsigned g_len;
static unsigned g_pos;

int p_fopen(const char *path) { (void)path; g_pos = 0; return 0; }

int p_fread(void *dst, u32 n)
{
    unsigned left = g_len - g_pos, k = n < left ? n : left;
    unsigned char *d = (unsigned char *)dst;
    unsigned i;
    for (i = 0; i < k; i++) d[i] = g_data[g_pos + i];
    g_pos += k;
    return (int)k;
}

void p_fclose(void) { }

int p_fseek(u32 off) { if (off > g_len) return -1; g_pos = off; return 0; }

int p_fsize(void) { return (int)g_len; }

int p_file_read(const char *path, void *dst, u32 max)
{
    (void)path; (void)dst; (void)max; return -1;
}

void *p_memcpy(void *d, const void *s, u32 n)
{
    unsigned char *a = (unsigned char *)d;
    const unsigned char *b = (const unsigned char *)s;
    u32 i;
    for (i = 0; i < n; i++) a[i] = b[i];
    return d;
}

void *p_memset(void *d, int c, u32 n)
{
    unsigned char *a = (unsigned char *)d;
    u32 i;
    for (i = 0; i < n; i++) a[i] = (unsigned char)c;
    return d;
}

u32 p_ticks(void) { return 0; }

/* ---------------------------------------------------------------- 探针 */
#include "cube.h"
#include "lut3d.h"

static unsigned char g_table[CUBE_TABLE_BYTES];
static unsigned short g_packed[LUT3D_PACKED_U16];
static unsigned char g_work[CUBE_WORK_SIZE];
static unsigned char g_image[0x210C];

void harness_set_file(unsigned char *p, unsigned n) { g_data = p; g_len = n; g_pos = 0; }
int harness_convert(int clip) { return cube_convert("x", g_table, clip, g_work, sizeof g_work, 0); }
unsigned char *harness_table(void) { return g_table; }
unsigned short *harness_packed(void) { lut3d_pack(g_packed, g_table); return g_packed; }
unsigned char *harness_image(void) { return g_image; }
void harness_apply(unsigned serial) { lut3d_apply_packed(g_image, g_packed, serial); }
