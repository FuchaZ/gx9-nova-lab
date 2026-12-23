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
        /// <summary>固件路线：默认 NOVA Lite（本项目），可切换 NOVA Max（上游 xwx-maker/nova）。</summary>
        public NovaRoute Route = NovaRoute.Lite;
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
        public const string ResPolicy = "res.gx9_setpolicy.py";
        public const string ResHelp = "res.usage.txt";
        public const string ResHelpLite = "res.usage-lite.txt";
        public const string ResHelpMax = "res.usage-max.txt";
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

        static bool maxScanned;
        static string maxDir = "";

        /// <summary>在程序所在目录、上级目录与当前目录附近查找 NOVA Max 三件套（大小与 SHA-256 必须匹配上游当前基线 v15.4）。</summary>
        public static string FindMaxPayloadDir(out string note)
        {
            note = "";
            if (maxScanned) return maxDir;
            maxScanned = true;
            List<string> roots = new List<string>();
            AddSearchRoot(roots, Fs.ExeDir);
            try
            {
                string exe = Fs.ExeDir.TrimEnd('\\');
                AddSearchRoot(roots, Path.GetDirectoryName(exe));
            }
            catch { }
            AddSearchRoot(roots, Environment.CurrentDirectory);
            List<string> candidates = new List<string>();
            foreach (string root in roots)
            {
                int budget = 400;
                CollectMaxDirs(root, 4, candidates, ref budget);
            }
            candidates.Sort(delegate (string a, string b)
            {
                bool am = a.IndexOf("max", StringComparison.OrdinalIgnoreCase) >= 0;
                bool bm = b.IndexOf("max", StringComparison.OrdinalIgnoreCase) >= 0;
                if (am != bm) return am ? -1 : 1;
                return string.Compare(a, b, StringComparison.OrdinalIgnoreCase);
            });
            RouteSpec spec = RouteSpec.Max;
            foreach (string dir in candidates)
            {
                bool ok = true;
                foreach (RouteFileSpec f in spec.Files)
                {
                    string p = Fs.ResolveLoose(dir, f.Name);
                    try
                    {
                        if (string.IsNullOrEmpty(p) || !File.Exists(p) ||
                            new FileInfo(p).Length != f.Size ||
                            !Fs.EqualsHash(Fs.Sha256File(p), f.Sha))
                        {
                            ok = false;
                            break;
                        }
                    }
                    catch { ok = false; break; }
                }
                if (ok)
                {
                    maxDir = dir;
                    note = "已在附近找到 NOVA Max 运行文件：" + dir;
                    return maxDir;
                }
            }
            note = "附近没有找到 NOVA Max 运行文件（GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN，上游 " + RouteSpec.MaxTag + "）。";
            return "";
        }

        static void AddSearchRoot(List<string> roots, string dir)
        {
            if (string.IsNullOrEmpty(dir)) return;
            try { dir = Path.GetFullPath(dir); } catch { return; }
            if (dir.Length < 4) return;
            string low = dir.ToLowerInvariant();
            if (low == "c:\\windows" || low.StartsWith("c:\\windows\\") ||
                low == "c:\\program files" || low.StartsWith("c:\\program files\\") ||
                low == "c:\\program files (x86)" || low.StartsWith("c:\\program files (x86)\\")) return;
            foreach (string r in roots)
                if (string.Equals(r, dir, StringComparison.OrdinalIgnoreCase)) return;
            roots.Add(dir);
        }

        static void CollectMaxDirs(string root, int depth, List<string> list, ref int budget)
        {
            if (budget <= 0 || string.IsNullOrEmpty(root) || !Directory.Exists(root)) return;
            budget--;
            try
            {
                bool hasLdr = false, hasUi = false, hasLuts = false;
                foreach (string file in Directory.GetFiles(root))
                {
                    string n = Path.GetFileName(file);
                    if (n.Equals(Consts.LdrName, StringComparison.OrdinalIgnoreCase)) hasLdr = true;
                    else if (n.Equals(Consts.UiName, StringComparison.OrdinalIgnoreCase)) hasUi = true;
                    else if (n.Equals(Consts.LutsName, StringComparison.OrdinalIgnoreCase)) hasLuts = true;
                }
                if (hasLdr && hasUi && hasLuts) list.Add(root);
                if (depth <= 0) return;
                foreach (string dir in Directory.GetDirectories(root))
                {
                    if (budget <= 0) break;
                    string dn = Path.GetFileName(dir);
                    if (dn.StartsWith(".") || dn.StartsWith("$") ||
                        dn.Equals("node_modules", StringComparison.OrdinalIgnoreCase) ||
                        dn.Equals("System Volume Information", StringComparison.OrdinalIgnoreCase)) continue;
                    CollectMaxDirs(dir, depth - 1, list, ref budget);
                }
            }
            catch { }
        }

        public static void Forget()
        {
            classified.Clear();
            maxScanned = false;
            maxDir = "";
        }
    }
}
