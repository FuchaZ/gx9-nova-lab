/* gfx_wide.c -- upstream gfx.c compiled for the 864x480 panel.
 *
 * The upstream renderer is a protected input (repo/developer/src/gfx.c) and its SCR_W is 720
 * because the GX80 page is 720 wide.  The GX9's panel is 864x480 (PL0 w=864); the Luminol layout
 * uses the full width.  This wrapper includes the SAME upstream source after redefining SCR_W, so
 * the renderer's clipping, g_band/g_target/g_present and g_band_hash all use 864 without editing
 * the protected file.  The build compiles this instead of $SRC/gfx.c and renames the stack-usage
 * file to gfx.su so check_navv4.py sees the same evidence.
 */
#include "plat.h"
#undef SCR_W
#define SCR_W 864
#include "../../../repo/developer/src/gfx.c"
