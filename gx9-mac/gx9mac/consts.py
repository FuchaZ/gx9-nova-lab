# -*- coding: utf-8 -*-
"""版本、文件名、SHA-256 锚点与免责声明（与 gx9-win 1.2.0 保持一致）。"""

APP_NAME = "NOVA GX9 固件刷入助手"
APP_VERSION = "1.2.0"
EMBEDDED_RELEASE_TAG = "gx9-nova-v14.1"
NOVA_VERSION = "NOVA GX9 v14.1 + LUT 浮窗 v2"
PROJECT_URL = "https://github.com/FuchaZ/gx9-nova-lab"

LDR_NAME = "GX9LDR.BIN"
UI_NAME = "NOVAUI.BIN"
BOOT_NAME = "GX9__V15.bin"
BAKE_SCRIPT_NAME = "bake_s5l_gx9.py"

LDR_SHA = "355bb137cf51589a68ec117d344a132dc36b2bb1b8147436dadae279d38f2a45"
UI_SHA = "fbc83da59640c3ea04a3b99011102b31090c277ae18793c301a2a39fe6277427"
BOOT_SHA = "e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918"
OFFICIAL_SHA = "c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801"

LDR_SIZE = 109884
UI_SIZE = 254326
BOOT_SIZE = 102538240
S5L17_SIZE = 22660

EEPROM_F_FILE = "GX9F.TXT"
EEPROM_A_FILE = "GX9A.TXT"
EEPROM_U_FILE = "GX9U.TXT"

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
    "GX9__V15.bin（来自 hoangphi01/novax9，GPLv3）。这些操作存在风险，可能导致：\n"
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
