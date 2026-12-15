/* gx9_min_loader.c — GX9 最小原生插件加载器（原型，未真机验证）
 *
 * 目的：用上游 flickering-star 文档里的 GX9 原生文件 API，做一个 1–2 KB 的
 * flash loader：从 SD 卡读 `a:\GX9.PLG`，校验 `GX9P` 头 + CRC32，跳到
 * 0x84770000 的插件入口；任何一步失败都直接调原函数返回，绝不阻塞开机。
 *
 * 这不是可刷包，只是 A 方向的离线原型。四个原生 API 的签名来自 1.5 反汇编：
 *
 *   parse_path(r0=path, r1=&drive, r2=&relpath, r3=&u16 index) -> 0 / 0xA402
 *   open(r0=drive, r1=&file, r2=relpath, r3=flags)             -> 0 / 0xA401
 *   read(r0=file, r1=buf, r2=len, r3=arg3, [sp]=arg4, [sp+4]=&count)
 *                                                              -> 0，count 单独返回
 *   close(r0=file, r1=flags)                                   -> 0
 *
 * 不确定项（必须先真机/模拟确认，不能直接刷）：
 *   - open 的 flags：上游文档写 0x0401；1.5 自己的调用点用 0x800 / 0x200。
 *   - read 的 arg3/arg4：这里按 0/0 传；调用点里 r3 来自 sl，可能是 offset。
 *
 * 插件格式（小端，24 字节头）：
 *   magic=0x50395847 ('GX9P')  version=1  load=0x84770000
 *   entry=0x20                 size=总长      crc=payload 的 CRC32
 * 插件代码链接在 0x84770020，loader 读整个文件到 0x84770000。
 */
typedef unsigned char  u8;
typedef unsigned short u16;
typedef unsigned int   u32;

#define GX9_PARSE        0x840EBB48u
#define GX9_OPEN         0x8409A0A4u
#define GX9_READ         0x83FEF620u
#define GX9_CLOSE        0x84098136u

#ifdef GX9_AUTO_ENTRY
#define GX9_ORIG         0x841B5DBCu
#else
#define GX9_ORIG         0x83F7BF94u
#endif

#define GX9_PLUGIN_BASE  0x84770000u
#define GX9_PLUGIN_MAX   0x00080000u     /* 0x84770000..0x847F0000，512 KiB */
#ifndef GX9_OPEN_FLAGS
#define GX9_OPEN_FLAGS   0x00000401u
#endif
#define GX9_MAGIC        0x50395847u     /* 'GX9P' */
#define GX9_VERSION      1u

struct gx9_plugin_hdr {
    u32 magic, version, load, entry, size, crc;
};

typedef int (*parse_fn)(const char *path, void **drive,
                        const char **rel, u16 *idx);
typedef int (*open_fn)(void *drive, void **file,
                       const char *rel, u32 flags);
typedef int (*read_fn)(void *file, void *buf, u32 len,
                       u32 a3, u32 a4, u32 *count);
typedef int (*close_fn)(void *file, u32 flags);

/* 标准反射 CRC32（与 zlib.crc32 一致） */
static u32 crc32(const u8 *p, u32 n)
{
    u32 c = 0xFFFFFFFFu;
    while (n--) {
        u32 k;
        c ^= *p++;
        for (k = 0; k < 8; k++)
            c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}

/* D-cache clean + I-cache/BP invalidate（全核广播） */
static void cache_sync(u32 addr, u32 n)
{
    u32 a = addr & ~63u;
    u32 end = addr + n;
    for (; a < end; a += 64)
        __asm__ volatile("mcr p15, 0, %0, c7, c14, 1" :: "r"(a) : "memory");
    __asm__ volatile("dsb sy" ::: "memory");
    __asm__ volatile("mcr p15, 0, %0, c7, c1, 0" :: "r"(0) : "memory");
    __asm__ volatile("mcr p15, 0, %0, c7, c1, 6" :: "r"(0) : "memory");
    __asm__ volatile("dsb sy" ::: "memory");
    __asm__ volatile("isb sy" ::: "memory");
}

__attribute__((section(".text.entry"), noinline))
void gx9_min_entry(void)
{
    void *drive = 0;
    void *file = 0;
    const char *rel = 0;
    u16 idx = 0;
    u32 count = 0;
    int rc;

    rc = ((parse_fn)(GX9_PARSE | 1u))("a:\\GX9.PLG", &drive, &rel, &idx);
    if (rc == 0) {
        rc = ((open_fn)(GX9_OPEN | 1u))(drive, &file, rel, GX9_OPEN_FLAGS);
        if (rc == 0 && file) {
            rc = ((read_fn)(GX9_READ | 1u))(
                    file, (void *)GX9_PLUGIN_BASE, GX9_PLUGIN_MAX,
                    0u, 0u, &count);
            ((close_fn)(GX9_CLOSE | 1u))(file, 0u);

            if (rc == 0 && count >= sizeof(struct gx9_plugin_hdr)) {
                struct gx9_plugin_hdr *h =
                    (struct gx9_plugin_hdr *)GX9_PLUGIN_BASE;
                if (h->magic == GX9_MAGIC &&
                    h->version == GX9_VERSION &&
                    h->load == GX9_PLUGIN_BASE &&
                    h->size >= sizeof(*h) &&
                    h->size <= count &&
                    h->entry >= sizeof(*h) &&
                    h->entry < h->size) {
                    u32 crc = crc32(
                        (const u8 *)(GX9_PLUGIN_BASE + sizeof(*h)),
                        h->size - sizeof(*h));
                    if (crc == h->crc) {
                        cache_sync(GX9_PLUGIN_BASE, h->size);
                        ((void (*)(void))(
                            GX9_PLUGIN_BASE + h->entry | 1u))();
                    }
                }
            }
        }
    }

    /* 无论插件是否运行、是否失败，都回到原函数，保持固件行为 */
    ((void (*)(void))(GX9_ORIG | 1u))();
}
