using System;
using System.Collections.Generic;
using System.Text;

namespace NovaGx9
{
    static class Consts
    {
        public const string AppName = "NOVA GX9 固件刷入助手";
        public const string AppVersion = "1.6.1";
        public const string EmbeddedReleaseTag = "gx9-nova-v15.4";
        public const string NovaVersion = "NOVA GX9 v15.4 移植版（GX7MK3 兼容） + 胶卷预览/控制中心 + 按键绑定 + 机内 LUT 转换";
        public const string ProjectUrl = "https://github.com/FuchaZ/gx9-nova-lab";

        public const string LdrName = "GX9LDR.BIN";
        public const string UiName = "NOVAUI.BIN";
        public const string LutsName = "NOVALUTS.BIN";
        public const string BootName = "GX9__V15.bin";
        public const string BootNameJapan = "GX7M3V15.bin";

        public const string LdrSha = "ce195dbfcc83fecc52087f97daa2a879199d902271b8d97200f5ea8227991c3f";
        public const string UiSha = "c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7";
        public const string LutsSha = "bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8";
        public const string BootSha = "e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918";
        public const string OfficialSha = "c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801";

        public const long LdrSize = 149492;
        public const long UiSize = 219808;
        public const long LutsSize = 721120;
        public const long BootSize = 102538240;

        public const string EepromFFile = "GX9F.TXT";
        public const string EepromAFile = "GX9A.TXT";
        public const string EepromUFile = "GX9U.TXT";

        /// <summary>DC-GX7MK3（日版 GX7 Mark III）刷写引导固件时卡根需使用无下划线的 GX7M3V15.bin；DC-GX9 用 GX9__V15.bin。</summary>
        public static string BootNameFor(bool japanModel)
        {
            return japanModel ? BootNameJapan : BootName;
        }

        public static bool IsBootFilename(string name)
        {
            if (string.IsNullOrEmpty(name)) return false;
            if (!name.EndsWith(".bin", StringComparison.OrdinalIgnoreCase)) return false;
            return name.IndexOf("GX9__V15", StringComparison.OrdinalIgnoreCase) >= 0 ||
                   name.IndexOf("GX7M3V15", StringComparison.OrdinalIgnoreCase) >= 0;
        }

        // Files that older builds left behind and that are safe to remove after a backup.
        public static readonly string[] LegacyFiles = new string[]
        {
            "NOVAHOLD.CFG", "NOVAHOLD.LOG", "NOVALANG.BIN",
            "NOVAUI.CFG", "NOVAUI.LUT", "GX9BOOT.RUN", "NOVADBG.TXT"
        };

        // Files that must survive a normal upgrade write.
        public static readonly string[] KeepFiles = new string[]
        {
            "GX9CFG.BIN"
        };

        public const string Disclaimer =
            "本项目是非官方社区项目，与 Panasonic Corporation 没有任何隶属、合作、授权或背书关系。\r\n" +
            "\r\n" +
            "首次安装会修改相机的 EEPROM 安全策略（policy 0x0000 → 0x0001），并刷写修改版引导固件 " +
            "GX9__V15.bin（日版 DC-GX7MK3 使用相同内容的 GX7M3V15.bin；来自 hoangphi01/novax9，GPLv3）。这些操作存在风险，可能导致：\r\n" +
            "  · 相机无法开机、启动循环、黑屏或反复重启；\r\n" +
            "  · 相机硬件损坏、保修失效；\r\n" +
            "  · SD 卡数据丢失。\r\n" +
            "\r\n" +
            "本程序只适用于 Panasonic Lumix DC-GX9 / GX7 Mark III（内部型号 MC282），且官方固件必须为 " +
            "Ver. 1.5（0x0151）。机型或版本不符时请立即停止。\r\n" +
            "\r\n" +
            "工具会尽量帮你做校验、备份和读回核对，但不对任何结果作出保证。是否安装、是否继续，完全由你决定，" +
            "一切后果由使用者自行承担。如果你不同意，请立即退出并保持相机原厂状态。\r\n" +
            "\r\n" +
            "回滚方式：\r\n" +
            "  · 临时回原厂：拔掉 SD 卡，或开机时按住 DISP 约 1 秒跳过本次加载。\r\n" +
            "  · 卡上恢复旧版：把备份的旧 GX9LDR.BIN / GX9CFG.BIN 复制回卡根，拔电池约 30 秒后冷启动。\r\n" +
            "  · 彻底恢复原厂：用你自己相机备份的 EEPROM 母版 GX9F/GX9A/GX9U.TXT 写回，并刷回官方 v1.5 固件。\r\n" +
            "  · 出现黑屏、反复重启或连续异响：立刻同时拔出电池和 SD 卡，停止操作后再排查。";
    }
}
