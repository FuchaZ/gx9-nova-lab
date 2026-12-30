using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;

namespace NovaGx9
{
    enum InstallMode
    {
        Unset = 0,
        Upgrade = 1,
        FirstInstall = 2,
        Probe = 3,
        Restore = 4
    }

    class CardInfo
    {
        public string Root;
        public string Letter;
        public string Label;
        public string Format;
        public long Total;
        public long Free;
        public bool Removable;

        public override string ToString()
        {
            return string.Format("{0}  {1}  {2}  可用 {3}", Letter, string.IsNullOrEmpty(Label) ? "（无卷标）" : Label,
                Fs.FormatSize(Total), Fs.FormatSize(Free));
        }
    }

    class WrittenFile
    {
        public string Name;
        public long Size;
        public string Sha;
        public string Path;
    }

    class AppState
    {
        public InstallMode Mode = InstallMode.Unset;
        /// <summary>是否同时写入内置胶卷库 NOVALUTS.BIN（56 款）；默认不写入，自定义 LUT 最多 96 个。</summary>
        public bool IncludeLuts = false;
        public bool Disclaimer;
        /// <summary>预览/演示模式：只展示界面与模拟状态，不读写 SD 卡、不下载、不刷写。</summary>
        public bool Preview;

        public CardInfo Card;
        public string BackupDir = "";
        public string LastTxDir = "";
        public string MasterDir = "";
        public bool BackupDone;
        public bool BackupSkipped;

        public bool RuntimeWritten;
        public List<WrittenFile> Written = new List<WrittenFile>();

        public bool EepromCopied;
        public bool PolicyVerified;
        public bool PolicyEmitted;
        public bool PolicyOnCard;
        public bool PolicyRemoved;

        public bool FirmwareCopied;
        public bool FirmwareFlashed;
        public string BootFirmwarePath = "";
        public bool JapanModel;
        public string FirmwareTargetName = "";

        public List<LutRecord> Luts = new List<LutRecord>();

        public bool VerifyMenu;
        public bool VerifyLut;
        public bool VerifyHud;

        public string ReportPath = "";

        public string CardRoot
        {
            get { return Fs.Root(Card == null ? "" : Card.Root); }
        }

        public void AddWritten(string path, string sha)
        {
            WrittenFile w = new WrittenFile();
            w.Name = Path.GetFileName(path);
            w.Path = path;
            w.Size = new FileInfo(path).Length;
            w.Sha = sha;
            for (int i = 0; i < Written.Count; i++)
            {
                if (string.Equals(Written[i].Path, path, StringComparison.OrdinalIgnoreCase))
                {
                    Written[i] = w;
                    return;
                }
            }
            Written.Add(w);
        }
    }

    /// <summary>Files embedded in the exe (card payload + upstream scripts + help).</summary>
    static class Assets
    {
        public const string ResLdr = "res.GX9LDR.BIN";
        public const string ResUi = "res.NOVAUI.BIN";
        public const string ResLuts = "res.NOVALUTS.BIN";
        public const string ResPolicy = "res.gx9_setpolicy.py";
        public const string ResHelp = "res.usage.txt";
        public const string ResChangelog = "res.changelog.txt";
        public const string ResDemoMenu = "res.demo-rom-backup-menu.jpg";
        public const string ResDemoSubmenu = "res.demo-rom-backup-submenu.jpg";

        static Dictionary<string, byte[]> cache = new Dictionary<string, byte[]>();

        public static byte[] Get(string name)
        {
            byte[] data;
            if (cache.TryGetValue(name, out data)) return data;
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream s = asm.GetManifestResourceStream(name))
            {
                if (s == null) throw new ToolException("程序内置文件缺失：" + name + "\r\n请重新下载完整的 exe，不要单独复制或修改它。");
                using (MemoryStream ms = new MemoryStream())
                {
                    s.CopyTo(ms);
                    data = ms.ToArray();
                }
            }
            cache[name] = data;
            return data;
        }

        public static bool Has(string name)
        {
            return Assembly.GetExecutingAssembly().GetManifestResourceStream(name) != null;
        }

        public static string Extract(string name, string fileName)
        {
            byte[] data = Get(name);
            string path = Path.Combine(Fs.ExtractDir, fileName);
            bool needWrite = true;
            if (File.Exists(path) && new FileInfo(path).Length == data.Length)
            {
                if (Fs.EqualsHash(Fs.Sha256File(path), Fs.Sha256Bytes(data))) needWrite = false;
            }
            if (needWrite) File.WriteAllBytes(path, data);
            return path;
        }

        public static string EnsurePayloadExtracted()
        {
            Extract(ResLdr, Consts.LdrName);
            Extract(ResUi, Consts.UiName);
            Extract(ResLuts, Consts.LutsName);
            return Fs.ExtractDir;
        }
    }

    /// <summary>Find the (large, non-embedded) boot firmware next to the exe or in a payload folder.</summary>
    static class Locator
    {
        static Dictionary<string, string> classified = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        public static string FindBootFirmware(out string note)
        {
            note = "";
            List<string> candidates = new List<string>();
            CollectCandidates(Fs.ExeDir, 3, candidates);
            string parent = Path.GetDirectoryName(Fs.ExeDir.TrimEnd('\\'));
            if (!string.IsNullOrEmpty(parent)) CollectCandidates(parent, 3, candidates);
            CollectCandidates(Environment.CurrentDirectory, 3, candidates);

            HashSet<string> seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            bool sawOfficial = false;
            foreach (string path in candidates)
            {
                if (!seen.Add(path)) continue;
                string kind = Classify(path);
                if (kind == "boot") { note = "已自动找到修改版引导固件：" + path; return path; }
                if (kind == "official") sawOfficial = true;
            }
            if (sawOfficial)
            {
                note = "找到的是官方原厂 v1.5 固件（哈希 " + Fs.ShortHash(Consts.OfficialSha) + "），它不能当作引导固件使用。";
            }
            else
            {
                note = "未找到 GX9__V15.bin 或 GX7M3V15.bin（修改版引导固件，内容相同，按机型选用文件名）。";
            }
            return "";
        }

        static void CollectCandidates(string root, int depth, List<string> list)
        {
            if (string.IsNullOrEmpty(root) || !Directory.Exists(root)) return;
            try
            {
                foreach (string file in Directory.GetFiles(root))
                {
                    string name = Path.GetFileName(file);
                    if (Consts.IsBootFilename(name))
                    {
                        list.Add(file);
                    }
                }
                if (depth <= 0) return;
                foreach (string dir in Directory.GetDirectories(root))
                {
                    string dn = Path.GetFileName(dir);
                    if (dn == ".git" || dn == "node_modules" || dn.StartsWith("$")) continue;
                    CollectCandidates(dir, depth - 1, list);
                }
            }
            catch { }
        }

        public static string Classify(string path)
        {
            string cached;
            if (classified.TryGetValue(path, out cached)) return cached;
            string kind = "other";
            try
            {
                FileInfo fi = new FileInfo(path);
                if (fi.Length == Consts.BootSize)
                {
                    string sha = Fs.Sha256File(path);
                    if (Fs.EqualsHash(sha, Consts.BootSha)) kind = "boot";
                    else if (Fs.EqualsHash(sha, Consts.OfficialSha)) kind = "official";
                }
            }
            catch { }
            classified[path] = kind;
            return kind;
        }

        /// <summary>在 exe 同目录及上级目录附近递归查找分享包里的 .cube 文件夹（取 .cube 最多的目录，最多向下一层）。</summary>
        public static string FindLutFolder()
        {
            string best = "";
            int bestCount = 0;
            List<string> roots = new List<string>();
            roots.Add(Fs.ExeDir);
            try
            {
                string parent = Path.GetDirectoryName(Fs.ExeDir.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
                if (!string.IsNullOrEmpty(parent) && parent.Length > 3) roots.Add(parent);
            }
            catch { }
            foreach (string root in roots)
            {
                if (string.IsNullOrEmpty(root) || !Directory.Exists(root)) continue;
                int budget = 200;
                ScanLutDirs(root, 2, ref best, ref bestCount, ref budget);
            }
            return best;
        }

        static void ScanLutDirs(string root, int depth, ref string best, ref int bestCount, ref int budget)
        {
            if (string.IsNullOrEmpty(root) || !Directory.Exists(root) || budget <= 0) return;
            try
            {
                foreach (string dir in Directory.GetDirectories(root))
                {
                    if (budget <= 0) break;
                    string name = Path.GetFileName(dir);
                    if (string.IsNullOrEmpty(name) || name.StartsWith(".") ||
                        name.Equals("out", StringComparison.OrdinalIgnoreCase) ||
                        name.Equals("更新", StringComparison.OrdinalIgnoreCase) ||
                        name.Equals("node_modules", StringComparison.OrdinalIgnoreCase) ||
                        name.Equals("build", StringComparison.OrdinalIgnoreCase) ||
                        name.Equals("dist", StringComparison.OrdinalIgnoreCase) ||
                        name.Equals("res", StringComparison.OrdinalIgnoreCase) ||
                        name.Equals("images", StringComparison.OrdinalIgnoreCase)) continue;
                    budget--;
                    int count = 0;
                    try { count = Directory.GetFiles(dir, "*.cube").Length; } catch { count = 0; }
                    if (count > bestCount)
                    {
                        bestCount = count;
                        best = dir;
                    }
                    if (depth > 0) ScanLutDirs(dir, depth - 1, ref best, ref bestCount, ref budget);
                }
            }
            catch { }
        }

        /// <summary>查找分享包里的图文部署教程（程序目录、上级目录、当前目录）。</summary>
        public static string FindGuide()
        {
            string[] names = new string[] { "图文部署教程.html", "图文部署教程.md" };
            List<string> roots = new List<string>();
            roots.Add(Fs.ExeDir);
            try
            {
                string parent = Path.GetDirectoryName(Fs.ExeDir.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
                if (!string.IsNullOrEmpty(parent) && parent.Length > 3) roots.Add(parent);
            }
            catch { }
            roots.Add(Environment.CurrentDirectory);
            foreach (string root in roots)
            {
                if (string.IsNullOrEmpty(root) || !Directory.Exists(root)) continue;
                foreach (string name in names)
                {
                    try
                    {
                        string p = Path.Combine(root, name);
                        if (File.Exists(p)) return p;
                    }
                    catch { }
                }
            }
            return "";
        }

        public static string FindOfficialFirmware(out string path)
        {
            path = "";
            List<string> candidates = new List<string>();
            CollectCandidates(Fs.ExeDir, 3, candidates);
            string parent = Path.GetDirectoryName(Fs.ExeDir.TrimEnd('\\'));
            if (!string.IsNullOrEmpty(parent)) CollectCandidates(parent, 2, candidates);
            foreach (string p in candidates)
            {
                if (Classify(p) == "official") { path = p; return p; }
            }
            return "";
        }

        public static void Forget()
        {
            classified.Clear();
        }
    }
}
