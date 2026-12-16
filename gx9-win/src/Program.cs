using System;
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
            if (cmd == "/bake" && args.Length > 2)
            {
                try
                {
                    LutBaker.Cube cube = LutBaker.ReadCube(args[1]);
                    string title = args.Length > 3 ? args[3] : null;
                    byte[] blob = LutBaker.MakeS5L(cube, title, 17, cube.PhotoStyle);
                    File.WriteAllBytes(args[2], blob);
                    Console.WriteLine("OK " + blob.Length);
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

            if (cmd == "/updatecheck" || cmd == "--updatecheck")
            {
                try
                {
                    ReleaseInfo rel = UpdateService.CheckLatest();
                    string detail;
                    bool avail = UpdateService.IsUpdateAvailable(rel, out detail);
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
                    ReleaseInfo rel = UpdateService.CheckLatest();
                    string msg = UpdateService.DownloadPayload(rel, delegate (string s) { Console.WriteLine(s); });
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
            Application.Run(new MainForm());
            return 0;
        }
    }
}
