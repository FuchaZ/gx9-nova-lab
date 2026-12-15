/* gx9_min_plugin.c — 最小插件占位（原型）
 *
 * 真正的 LUT 插件以后单独构建；这里只验证：
 *   1. 插件代码能链接到 0x84770020；
 *   2. loader 的头/CRC/入口偏移能被 Python 构建脚本正确打包；
 *   3. 插件入口返回后，loader 仍会调原函数。
 */
typedef unsigned int u32;

__attribute__((section(".text.plugin"), noinline))
void gx9_min_plugin_entry(void)
{
    /* 占位：真插件在这里装 B 站点 hook / 读 LUT / 写 image。 */
}
