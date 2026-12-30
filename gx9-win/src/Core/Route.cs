using System;
using System.Collections.Generic;

namespace NovaGx9
{
    class RouteFileSpec
    {
        public string Name = "";
        public long Size;
        public string Sha = "";
        public string Desc = "";
    }

    /// <summary>单一固件规格：NOVA GX9 v15.4 移植版；可选内置胶卷库 NOVALUTS.BIN（56 款）。</summary>
    class RouteSpec
    {
        public const string Id = "nova-gx9";
        public const string Label = "NOVA GX9";
        public const string ShortName = "NOVA";
        public const string Tag = Consts.EmbeddedReleaseTag;
        public const string ProjectUrl = Consts.ProjectUrl;
        public const string UpstreamUrl = "https://github.com/xwx-maker/nova/tree/nova-gx9";

        public const long LutsSize = Consts.LutsSize;
        public const string LutsSha = Consts.LutsSha;
        public const int LutLimit = 96;
        public const int LutLimitWithBuiltin = 40;
        public const int BuiltinLutCount = 56;
        public const int SlotBaseWithBuiltin = BuiltinLutCount + 1;
        public const int MaxSlot = 96;

        public string Version = Consts.NovaVersion;
        public string EffectiveTag = Tag;
        public string Summary = "NOVA GX9 v15.4 移植版：96 槽自定义 LUT、胶卷预览 + 控制中心、按键绑定、机内 17/9 位 LUT 一键转换、直接读取 .cube；可选内置 56 款胶卷库。";

        public static readonly RouteFileSpec LdrFile = new RouteFileSpec
        {
            Name = Consts.LdrName, Size = Consts.LdrSize, Sha = Consts.LdrSha, Desc = "运行引导（v15.4 移植版 + 96 槽自定义 LUT）"
        };
        public static readonly RouteFileSpec UiFile = new RouteFileSpec
        {
            Name = Consts.UiName, Size = Consts.UiSize, Sha = Consts.UiSha, Desc = "界面与中文字库（4-bit，519 字形）"
        };
        public static readonly RouteFileSpec LutsFile = new RouteFileSpec
        {
            Name = Consts.LutsName, Size = LutsSize, Sha = LutsSha, Desc = "内置胶卷 3D LUT 库（56 款，可选）"
        };
        public static readonly RouteFileSpec[] BaseFiles = new RouteFileSpec[] { LdrFile, UiFile };

        static readonly RouteSpec current = new RouteSpec();

        public static RouteSpec Current { get { return current; } }

        public static RouteFileSpec FindFile(string name)
        {
            if (string.Equals(name, LdrFile.Name, StringComparison.OrdinalIgnoreCase)) return LdrFile;
            if (string.Equals(name, UiFile.Name, StringComparison.OrdinalIgnoreCase)) return UiFile;
            if (string.Equals(name, LutsFile.Name, StringComparison.OrdinalIgnoreCase)) return LutsFile;
            return null;
        }

        public static RouteFileSpec[] RequiredFiles { get { return BaseFiles; } }

        public static string[] RequiredNames
        {
            get { return new string[] { LdrFile.Name, UiFile.Name }; }
        }

        public static string[] OptionalNames
        {
            get { return new string[] { LutsFile.Name }; }
        }

        public static void ResetDefaults()
        {
            current.Version = Consts.NovaVersion;
            current.EffectiveTag = Tag;
        }

        public static void SetEffective(string version, string tag, int lutLimit)
        {
            if (!string.IsNullOrEmpty(version)) current.Version = version;
            if (!string.IsNullOrEmpty(tag)) current.EffectiveTag = tag;
        }

        public static int EffectiveLutLimit(bool includeLuts)
        {
            return includeLuts ? LutLimitWithBuiltin : LutLimit;
        }

        public static int SlotBase(bool includeLuts)
        {
            return includeLuts ? SlotBaseWithBuiltin : 1;
        }

        /// <summary>把已知 SHA-256 识别成文件名说明；未知返回空串。</summary>
        public static string DescribeHash(string sha)
        {
            if (string.IsNullOrEmpty(sha)) return "";
            foreach (RouteFileSpec f in new RouteFileSpec[] { LdrFile, UiFile, LutsFile })
            {
                if (Fs.EqualsHash(sha, f.Sha))
                {
                    if (f == LutsFile) return Label + " 的 " + f.Name + "（" + f.Desc + "，可选内置胶卷库）";
                    return Label + " 的 " + f.Name + "（" + f.Desc + "，" + Tag + "）";
                }
            }
            try
            {
                foreach (RouteFileSpec f in new RouteFileSpec[] { LdrFile, UiFile, LutsFile })
                {
                    PayloadInfo pi = Payload.GetInfo(f.Name);
                    if (pi != null && pi.Data != null && Fs.EqualsHash(sha, pi.Sha))
                        return Label + " 的 " + f.Name + "（" + f.Desc + "，" + pi.Tag + "）";
                }
            }
            catch { }
            return "";
        }
    }
}
