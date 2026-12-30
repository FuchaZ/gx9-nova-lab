# -*- coding: utf-8 -*-
"""版本、文件名、SHA-256 锚点与免责声明（与 gx9-win 1.6.1 保持一致）。"""

APP_NAME = "NOVA GX9 固件刷入助手"
APP_VERSION = "1.6.1"
EMBEDDED_RELEASE_TAG = "gx9-nova-v15.4"
NOVA_VERSION = "NOVA GX9 v15.4 移植版（GX7MK3 兼容） + 胶卷预览/控制中心 + 按键绑定 + 机内 LUT 转换"
PROJECT_URL = "https://github.com/FuchaZ/gx9-nova-lab"
MAX_PROJECT_URL = "https://github.com/xwx-maker/nova/tree/nova-gx9"

LDR_NAME = "GX9LDR.BIN"
UI_NAME = "NOVAUI.BIN"
LUTS_NAME = "NOVALUTS.BIN"
BOOT_NAME = "GX9__V15.bin"
BOOT_NAME_JAPAN = "GX7M3V15.bin"

LDR_SHA = "ce195dbfcc83fecc52087f97daa2a879199d902271b8d97200f5ea8227991c3f"
UI_SHA = "c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7"
LUTS_SHA = "bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8"
BOOT_SHA = "e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918"
OFFICIAL_SHA = "c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801"

LDR_SIZE = 149492
UI_SIZE = 219808
LUTS_SIZE = 721120
BUILTIN_LUT_COUNT = 56
BOOT_SIZE = 102538240

EEPROM_F_FILE = "GX9F.TXT"
EEPROM_A_FILE = "GX9A.TXT"
EEPROM_U_FILE = "GX9U.TXT"


def boot_name(japan_model: bool) -> str:
    """DC-GX7MK3（日版）刷写引导固件时卡根需使用无下划线的 GX7M3V15.bin；DC-GX9 用 GX9__V15.bin。"""
    return BOOT_NAME_JAPAN if japan_model else BOOT_NAME


def is_boot_filename(name: str) -> bool:
    nm = (name or "").lower()
    if not nm.endswith(".bin"):
        return False
    return "gx9__v15" in nm or "gx7m3v15" in nm


# 旧版遗留、备份后可安全清理的文件
LEGACY_FILES = [
    "NOVAHOLD.CFG", "NOVAHOLD.LOG", "NOVALANG.BIN",
    "NOVAUI.CFG", "NOVAUI.LUT", "GX9BOOT.RUN", "NOVADBG.TXT",
]

# 正常升级写入时必须保留的文件
KEEP_FILES = ["GX9CFG.BIN"]

DISCLAIMER = (
    "本项目是非官方社区项目，与 Panasonic Corporation 没有任何隶属、合作、授权或背书关系。\n"
    "\n"
    "首次安装会修改相机的 EEPROM 安全策略（policy 0x0000 → 0x0001），并刷写修改版引导固件 "
    "GX9__V15.bin（日版 DC-GX7MK3 使用相同内容的 GX7M3V15.bin；来自 hoangphi01/novax9，GPLv3）。这些操作存在风险，可能导致：\n"
    "  · 相机无法开机、启动循环、黑屏或反复重启；\n"
    "  · 相机硬件损坏、保修失效；\n"
    "  · SD 卡数据丢失。\n"
    "\n"
    "本程序只适用于 Panasonic Lumix DC-GX9 / GX7 Mark III（内部型号 MC282），且官方固件必须为 "
    "Ver. 1.5（0x0151）。机型或版本不符时请立即停止。\n"
    "\n"
    "工具会尽量帮你做校验、备份和读回核对，但不对任何结果作出保证。是否安装、是否继续，完全由你决定，"
    "一切后果由使用者自行承担。如果你不同意，请立即退出并保持相机原厂状态。\n"
    "\n"
    "回滚方式：\n"
    "  · 临时回原厂：拔掉 SD 卡，或开机时按住 DISP 约 1 秒跳过本次加载。\n"
    "  · 卡上恢复旧版：把备份的旧 GX9LDR.BIN / GX9CFG.BIN 复制回卡根，拔电池约 30 秒后冷启动。\n"
    "  · 彻底恢复原厂：用你自己相机备份的 EEPROM 母版 GX9F/GX9A/GX9U.TXT 写回，并刷回官方 v1.5 固件。\n"
    "  · 出现黑屏、反复重启或连续异响：立刻同时拔出电池和 SD 卡，停止操作后再排查。"
)
