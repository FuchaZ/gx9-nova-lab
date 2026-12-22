using System;
using System.Collections.Generic;

namespace NovaGx9
{
    /// <summary>固件路线：nova-lite（本项目分支）或 nova-max（上游 xwx-maker/nova）。</summary>
    enum NovaRoute
    {
        Lite = 0,
        Max = 1
    }

    class RouteFileSpec
    {
        public string Name = "";
        public long Size;
        public string Sha = "";
        public string Desc = "";
    }

    /// <summary>一条路线的卡根运行文件规格、LUT 规则与来源信息。两条路线底包/引导固件/EEPROM 步骤相同，只互换卡根运行文件。</summary>
    class RouteSpec
    {
        public const string MaxTag = "nova-gx9-v15.3";
        public const string MaxDefaultVersion = "NOVA GX9 v15.3（xwx-maker/nova 上游版）";
        public const string MaxProjectUrl = "https://github.com/xwx-maker/nova/tree/nova-gx9";
        public const string MaxReleaseUrl = "https://github.com/xwx-maker/nova/releases/tag/nova-gx9-v15.3";

        public const long MaxLdrSize = 147248;
        public const long MaxUiSize = 218020;
        public const long MaxLutsSize = 721120;
        public const string MaxLdrSha = "ad4f4226fb5ad1b9f0cf07fbfe1c98e49400dad5a68716bfc55de405c31fb960";
        public const string MaxUiSha = "74d6229a4e230efc5721dc2df0a1253f33384c4de22be455e71805a9bf9d9f23";
        public const string MaxLutsSha = "bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8";

        public NovaRoute Route;
        public string Id = "";
        public string Label = "";
        public string ShortName = "";
        public string Version = "";
        public string Tag = "";
        public string ProjectUrl = "";
        public string Summary = "";
        public RouteFileSpec[] Files = new RouteFileSpec[0];
        public int LutLimit = 64;
        public bool EmbeddedPayload = true;

        static readonly RouteSpec liteSpec = BuildLite();
        static readonly RouteSpec maxSpec = BuildMax();

        public static RouteSpec Lite { get { return liteSpec; } }
        public static RouteSpec Max { get { return maxSpec; } }

        public static RouteSpec For(NovaRoute route)
        {
            return route == NovaRoute.Max ? maxSpec : liteSpec;
        }

        /// <summary>恢复内置默认版本信息（刷新载荷解析前调用）。</summary>
        public static void ResetDefaults(NovaRoute route)
        {
            RouteSpec s = For(route);
            if (route == NovaRoute.Max)
            {
                s.Version = MaxDefaultVersion;
                s.Tag = MaxTag;
                s.LutLimit = 24;
            }
            else
            {
                s.Version = Consts.NovaVersion;
                s.Tag = Consts.EmbeddedReleaseTag;
                s.LutLimit = 96;
            }
        }

        public static void ResetDefaults()
        {
            ResetDefaults(NovaRoute.Lite);
            ResetDefaults(NovaRoute.Max);
        }

        /// <summary>把实际解析到的运行载荷版本/标签/LUT 上限同步给界面与写卡流程。</summary>
        public static void SetEffective(NovaRoute route, string version, string tag, int lutLimit)
        {
            RouteSpec s = For(route);
            if (!string.IsNullOrEmpty(version)) s.Version = version;
            if (!string.IsNullOrEmpty(tag)) s.Tag = tag;
            if (lutLimit > 0) s.LutLimit = lutLimit;
        }

        public RouteFileSpec FindFile(string name)
        {
            foreach (RouteFileSpec f in Files)
                if (string.Equals(f.Name, name, StringComparison.OrdinalIgnoreCase)) return f;
            return null;
        }

        /// <summary>把已知 SHA-256 识别成路线/文件名说明；未知返回空串。</summary>
        public static string DescribeHash(string sha)
        {
            foreach (RouteSpec spec in new RouteSpec[] { liteSpec, maxSpec })
            {
                foreach (RouteFileSpec f in spec.Files)
                {
                    if (Fs.EqualsHash(sha, f.Sha))
                        return spec.Label + " 的 " + f.Name + "（" + f.Desc + "，" + spec.Tag + "）";
                }
            }
            foreach (NovaRoute route in new NovaRoute[] { NovaRoute.Lite, NovaRoute.Max })
            {
                try
                {
                    RouteSpec spec = For(route);
                    foreach (RouteFileSpec f in spec.Files)
                    {
                        PayloadInfo pi = Payload.GetInfo(route, f.Name);
                        if (pi != null && pi.Data != null && Fs.EqualsHash(sha, pi.Sha))
                            return spec.Label + " 的 " + f.Name + "（" + f.Desc + "，" + pi.Tag + "）";
                    }
                }
                catch { }
            }
            return "";
        }

        public static string MaxDownloadUrl(string fileName)
        {
            return "https://github.com/xwx-maker/nova/releases/download/" + MaxTag + "/" + fileName;
        }

        static RouteSpec BuildLite()
        {
            RouteSpec s = new RouteSpec();
            s.Route = NovaRoute.Lite;
            s.Id = "nova-lite";
            s.Label = "NOVA Lite";
            s.ShortName = "Lite";
            s.Version = Consts.NovaVersion;
            s.Tag = Consts.EmbeddedReleaseTag;
            s.ProjectUrl = Consts.ProjectUrl;
            s.Summary = "本项目分支：NOVA GX9 移植版 + LUT 浮窗 v2 + 直接 .cube 自定义 LUT；运行文件支持本地/在线更新。";
            s.LutLimit = 96;
            s.EmbeddedPayload = true;
            RouteFileSpec ldr = new RouteFileSpec();
            ldr.Name = Consts.LdrName;
            ldr.Size = Consts.LdrSize;
            ldr.Sha = Consts.LdrSha;
            ldr.Desc = "运行引导";
            RouteFileSpec ui = new RouteFileSpec();
            ui.Name = Consts.UiName;
            ui.Size = Consts.UiSize;
            ui.Sha = Consts.UiSha;
            ui.Desc = "界面与中文字库（2-bit 大字库 M）";
            s.Files = new RouteFileSpec[] { ldr, ui };
            return s;
        }

        static RouteSpec BuildMax()
        {
            RouteSpec s = new RouteSpec();
            s.Route = NovaRoute.Max;
            s.Id = "nova-max";
            s.Label = "NOVA Max";
            s.ShortName = "Max";
            s.Version = MaxDefaultVersion;
            s.Tag = MaxTag;
            s.ProjectUrl = MaxProjectUrl;
            s.Summary = "上游 nova-gx9：控制中心/双面板/三边手势/构图线，附带 NOVALUTS.BIN；支持本地目录/上游 Release 更新。";
            s.LutLimit = 24;
            s.EmbeddedPayload = false;
            RouteFileSpec ldr = new RouteFileSpec();
            ldr.Name = Consts.LdrName;
            ldr.Size = MaxLdrSize;
            ldr.Sha = MaxLdrSha;
            ldr.Desc = "运行引导";
            RouteFileSpec ui = new RouteFileSpec();
            ui.Name = Consts.UiName;
            ui.Size = MaxUiSize;
            ui.Sha = MaxUiSha;
            ui.Desc = "界面与中文字库（4-bit，含图标包）";
            RouteFileSpec luts = new RouteFileSpec();
            luts.Name = Consts.LutsName;
            luts.Size = MaxLutsSize;
            luts.Sha = MaxLutsSha;
            luts.Desc = "内置胶卷 3D LUT 库";
            s.Files = new RouteFileSpec[] { ldr, ui, luts };
            return s;
        }
    }
}
