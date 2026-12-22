using System;
using System.Collections.Generic;
using System.IO;
using System.Windows.Forms;

namespace NovaGx9
{
    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            try
            {
                using (System.Drawing.Graphics g = System.Drawing.Graphics.FromHwnd(IntPtr.Zero))
                {
                    T.DpiScale = g.DpiX / 96f;
                }
            }
            catch { T.DpiScale = 1f; }
            if (T.DpiScale < 1f) T.DpiScale = 1f;

            string cmd = args.Length > 0 ? args[0].ToLowerInvariant() : "";
            if (cmd == "/selftest" || cmd == "--selftest")
            {
                return SelfTest.Run(args);
            }
            if (cmd == "/uitest" || cmd == "--uitest")
            {
                return UiTest.Run(args);
            }
            if (cmd == "/hash" && args.Length > 1)
            {
                try
                {
                    Console.WriteLine(Fs.Sha256File(args[1]));
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.WriteLine("ERROR " + ex.Message);
                    return 1;
                }
            }
            if (cmd == "/bootdl" || cmd == "--bootdl")
            {
                try
                {
                    string path = BootDownload.Download(delegate (int pct, long bytes)
                    {
                        if (pct % 10 == 0) Console.WriteLine("bootdl " + pct + "%");
                    });
                    Console.WriteLine("OK " + path + " " + Fs.Sha256File(path));
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.WriteLine("ERROR " + ex.Message);
                    return 1;
                }
            }
            if (cmd == "/policy" && args.Length > 1)
            {
                try
                {
                    PolicyTool.VerifyResult v = PolicyTool.Verify(args[1]);
                    PolicyTool.LocateResult l = PolicyTool.Locate(args[1]);
                    foreach (string s in v.Lines) Console.WriteLine(s);
                    Console.WriteLine();
                    foreach (string s in l.Lines) Console.WriteLine(s);
                    return v.Ok ? 0 : 1;
                }
                catch (Exception ex)
                {
                    Console.WriteLine("ERROR " + ex.Message);
                    return 1;
                }
            }

            if (cmd == "/payloadinfo" || cmd == "--payloadinfo")
            {
                try
                {
                    NovaRoute route = (args.Length > 1 && args[1].ToLowerInvariant().Contains("max")) ? NovaRoute.Max : NovaRoute.Lite;
                    RouteSpec spec = RouteSpec.For(route);
                    List<PayloadInfo> infos = Payload.GetRouteInfos(route);
                    Console.WriteLine("route=" + spec.Label + " version=" + spec.Version + " tag=" + spec.Tag + " lut_limit=" + spec.LutLimit);
                    foreach (PayloadInfo pi in infos)
                    {
                        Console.WriteLine(pi.Name + "|" + pi.Source + "|" + pi.Tag + "|" + pi.Size + "|" + pi.Sha + "|" + (pi.Data != null ? "ready" : "missing") + "|" + (pi.Verified ? "verified" : "unverified"));
                    }
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.WriteLine("ERROR " + ex.Message);
                    return 1;
                }
            }
            if (cmd == "/updatecheck" || cmd == "--updatecheck")
            {
                try
                {
                    NovaRoute route = (args.Length > 1 && args[1].ToLowerInvariant().Contains("max")) ? NovaRoute.Max : NovaRoute.Lite;
                    ReleaseInfo rel = UpdateService.CheckLatest(route);
                    string detail;
                    bool avail = UpdateService.IsUpdateAvailable(route, rel, out detail);
                    Console.WriteLine("route=" + RouteSpec.For(route).Label);
                    Console.WriteLine("tag=" + rel.Tag);
                    Console.WriteLine("name=" + rel.Name);
                    Console.WriteLine("published=" + rel.PublishedAt);
                    foreach (ReleaseAssetInfo a in rel.Assets)
                        Console.WriteLine("asset=" + a.Name + "|" + a.Size + "|" + a.Sha);
                    Console.WriteLine("available=" + (avail ? "1" : "0"));
                    Console.WriteLine("detail=" + detail);
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.WriteLine("ERROR " + ex.Message);
                    return 1;
                }
            }
            if (cmd == "/updatedl" || cmd == "--updatedl")
            {
                try
                {
                    NovaRoute route = (args.Length > 1 && args[1].ToLowerInvariant().Contains("max")) ? NovaRoute.Max : NovaRoute.Lite;
                    ReleaseInfo rel = UpdateService.CheckLatest(route);
                    string msg = UpdateService.DownloadPayload(route, rel, delegate (string s) { Console.WriteLine(s); });
                    Console.WriteLine(msg);
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.WriteLine("ERROR " + ex.Message);
                    return 1;
                }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            MainForm form = new MainForm();
            if (cmd == "/preview" || cmd == "--preview") form.EnterPreview();
            Application.Run(form);
            return 0;
        }
    }
}
