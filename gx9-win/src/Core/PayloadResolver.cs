using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace NovaGx9
{
    /// <summary>一条路线实际解析出来的运行载荷（内置 / 已下载缓存 / 邻近目录）。</summary>
    class PayloadCandidate
    {
        public NovaRoute Route;
        public string Dir = "";
        public string Source = "";
        public string Tag = "";
        public string VersionLabel = "";
        public int[] Version;
        public int LutLimit = 64;
        public bool Verified;
        public bool Embedded;
        public int OriginRank;
        public DateTime ModifiedUtc;
        public Dictionary<string, byte[]> Files = new Dictionary<string, byte[]>(StringComparer.OrdinalIgnoreCase);
    }

    /// <summary>运行载荷的结构校验、版本解析与通用规则（不绑定具体固件版本哈希）。</summary>
    static class PayloadRules
    {
        static uint ReadU32(byte[] b, int off)
        {
            return (uint)b[off] | ((uint)b[off + 1] << 8) | ((uint)b[off + 2] << 16) | ((uint)b[off + 3] << 24);
        }

        static ushort ReadU16(byte[] b, int off)
        {
            return (ushort)((ushort)b[off] | ((ushort)b[off + 1] << 8));
        }

        public static string[] RequiredNames(NovaRoute route)
        {
            RouteFileSpec[] files = RouteSpec.For(route).Files;
            string[] names = new string[files.Length];
            for (int i = 0; i < files.Length; i++) names[i] = files[i].Name;
            return names;
        }

        public static string FileKey(string name)
        {
            if (string.Equals(name, Consts.LdrName, StringComparison.OrdinalIgnoreCase)) return "ldr";
            if (string.Equals(name, Consts.UiName, StringComparison.OrdinalIgnoreCase)) return "ui";
            if (string.Equals(name, Consts.LutsName, StringComparison.OrdinalIgnoreCase)) return "luts";
            return name.ToLowerInvariant();
        }

        /// <summary>只做结构/边界检查，允许后续版本使用新的哈希。</summary>
        public static bool ValidateFile(string name, byte[] data, out string error)
        {
            error = "";
            if (data == null) { error = "文件不存在或读取失败"; return false; }
            if (data.Length < 12) { error = "文件过短"; return false; }

            if (string.Equals(name, Consts.LdrName, StringComparison.OrdinalIgnoreCase))
            {
                if (data[0] != (byte)'G' || data[1] != (byte)'X' || data[2] != (byte)'L' || data[3] != (byte)'D')
                { error = "GX9LDR.BIN 不是 GXLD 格式"; return false; }
                if (ReadU32(data, 4) != (uint)data.Length)
                { error = "GX9LDR.BIN 头部声明大小与文件大小不一致"; return false; }
                if (ReadU32(data, 8) != 0x0000000du)
                { error = "GX9LDR.BIN 入口不是 GXLD +0x0C Thumb"; return false; }
                if (data.Length > 512 * 1024) { error = "GX9LDR.BIN 超过 512 KiB 限制"; return false; }
                return true;
            }
            if (string.Equals(name, Consts.UiName, StringComparison.OrdinalIgnoreCase))
            {
                if (data[0] != (byte)'N' || data[1] != (byte)'V' || data[2] != (byte)'U' || data[3] != (byte)'I')
                { error = "NOVAUI.BIN 不是 NVUI 格式"; return false; }
                uint ver = ReadU32(data, 4);
                uint total = ReadU32(data, 8);
                if (ver < 3u || ver > 16u) { error = "NOVAUI.BIN 版本号不受支持（" + ver + "）"; return false; }
                if (total < 100u || total > (uint)data.Length) { error = "NOVAUI.BIN 声明长度超出文件"; return false; }
                if (data.Length > 4 * 1024 * 1024) { error = "NOVAUI.BIN 超过 4 MiB 限制"; return false; }
                return true;
            }
            if (string.Equals(name, Consts.LutsName, StringComparison.OrdinalIgnoreCase))
            {
                if (data[0] != (byte)'N' || data[1] != (byte)'L' || data[2] != (byte)'U' || data[3] != (byte)'T')
                { error = "NOVALUTS.BIN 不是 NLUT 格式"; return false; }
                ushort count = ReadU16(data, 4);
                ushort stride = ReadU16(data, 6);
                if (count == 0) { error = "NOVALUTS.BIN 记录数为 0"; return false; }
                if (stride == 2212 && data.Length != 8 + count * stride)
                { error = "NOVALUTS.BIN 长度与记录数不一致"; return false; }
                if (data.Length > 16 * 1024 * 1024) { error = "NOVALUTS.BIN 超过 16 MiB 限制"; return false; }
                return true;
            }
            error = "未知运行文件类型：" + name;
            return false;
        }

        public static int CompareVersion(int[] a, int[] b)
        {
            int len = Math.Max(a == null ? 0 : a.Length, b == null ? 0 : b.Length);
            for (int i = 0; i < len; i++)
            {
                int x = (a != null && i < a.Length) ? a[i] : 0;
                int y = (b != null && i < b.Length) ? b[i] : 0;
                if (x != y) return x < y ? -1 : 1;
            }
            return 0;
        }

        /// <summary>从版本字符串、tag、目录名或二进制文本中提取 NOVA 版本（忽略相机固件 v1.5）。</summary>
        public static bool TryParseVersion(string text, out int[] version)
        {
            version = null;
            if (string.IsNullOrEmpty(text)) return false;
            MatchCollection ms = Regex.Matches(text, @"(?i)(?<![0-9A-Za-z])v?(\d{1,2})\.(\d{1,2})(?:\.(\d{1,2}))?");
            int[] best = null;
            foreach (Match m in ms)
            {
                int major, minor, patch = 0;
                if (!int.TryParse(m.Groups[1].Value, out major)) continue;
                if (!int.TryParse(m.Groups[2].Value, out minor)) continue;
                if (m.Groups[3].Success) int.TryParse(m.Groups[3].Value, out patch);
                if (major < 9) continue; // 忽略机身固件版本 v1.5 等
                int[] v = new int[] { major, minor, patch };
                if (best == null || CompareVersion(v, best) > 0) best = v;
            }
            version = best;
            return best != null;
        }

        public static string VersionText(int[] v)
        {
            if (v == null || v.Length < 2) return "";
            string s = "v" + v[0] + "." + v[1];
            if (v.Length > 2 && v[2] > 0) s += "." + v[2];
            return s;
        }

        public static int DefaultLutLimit(NovaRoute route, int[] version)
        {
            if (route == NovaRoute.Max) return 24;
            if (version != null && CompareVersion(version, new int[] { 15, 4 }) >= 0) return 96;
            return 64;
        }
    }

    /// <summary>按路线解析载荷：优先邻近目录/已下载缓存中的有效新版本，Lite 最终回退到内置载荷。</summary>
    static class PayloadResolver
    {
        public static readonly List<string> ExtraSearchRoots = new List<string>();

        static string DisplayDir(string dir)
        {
            try
            {
                string exe = Fs.ExeDir.TrimEnd('\\');
                if (dir.Equals(exe, StringComparison.OrdinalIgnoreCase)) return "本目录";
                if (dir.StartsWith(exe + "\\", StringComparison.OrdinalIgnoreCase)) return "本目录\\" + dir.Substring(exe.Length + 1);
                string parent = Path.GetDirectoryName(exe);
                if (!string.IsNullOrEmpty(parent))
                {
                    if (dir.Equals(parent, StringComparison.OrdinalIgnoreCase)) return "上级目录";
                    if (dir.StartsWith(parent + "\\", StringComparison.OrdinalIgnoreCase)) return "上级目录\\" + dir.Substring(parent.Length + 1);
                }
            }
            catch { }
            return Fs.ShortPath(dir);
        }

        static bool TryRead(string path, out byte[] data)
        {
            data = null;
            try
            {
                if (string.IsNullOrEmpty(path) || !File.Exists(path)) return false;
                FileInfo fi = new FileInfo(path);
                if (fi.Length <= 0 || fi.Length > 16L * 1024L * 1024L) return false;
                data = File.ReadAllBytes(path);
                return true;
            }
            catch { data = null; return false; }
        }

        static Dictionary<string, string> ReadSums(string dir)
        {
            Dictionary<string, string> map = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            string path = null;
            foreach (string n in new string[] { "SHA256SUMS.txt", "SHA256SUMS", "sha256sums.txt" })
            {
                string p = Fs.ResolveLoose(dir, n);
                if (File.Exists(p)) { path = p; break; }
            }
            if (path == null) return map;
            try
            {
                foreach (string raw in File.ReadAllLines(path, Encoding.UTF8))
                {
                    string line = raw.Trim();
                    int idx = line.IndexOf(" *");
                    if (idx < 0) idx = line.IndexOf("  ");
                    if (idx <= 0) continue;
                    string hash = line.Substring(0, idx).Trim();
                    string name = line.Substring(idx + 2).Trim();
                    if (name.StartsWith("./")) name = name.Substring(2);
                    if (Regex.IsMatch(hash, "^[0-9a-fA-F]{64}$"))
                        map[Path.GetFileName(name)] = hash.ToLowerInvariant();
                }
            }
            catch { }
            return map;
        }

        static void ReadMeta(string dir, out string version, out string tag, out int lutLimit)
        {
            version = "";
            tag = "";
            lutLimit = 0;
            foreach (string n in new string[] { "version.txt", "manifest.txt", "VERSION", "version", "NOVA.txt" })
            {
                string p = Fs.ResolveLoose(dir, n);
                if (!File.Exists(p)) continue;
                try
                {
                    string text = Encoding.UTF8.GetString(File.ReadAllBytes(p));
                    if (text.Length > 8192) text = text.Substring(0, 8192);
                    foreach (string raw in text.Replace("\r\n", "\n").Replace('\r', '\n').Split('\n'))
                    {
                        string line = raw.Trim();
                        if (line.Length == 0) continue;
                        int eq = line.IndexOf('=');
                        if (eq > 0)
                        {
                            string k = line.Substring(0, eq).Trim().ToLowerInvariant();
                            string v = line.Substring(eq + 1).Trim();
                            if ((k == "version" || k == "nova_version") && version == "") version = v;
                            else if ((k == "tag" || k == "release" || k == "release_tag") && tag == "") tag = v;
                            else if (k == "lut_limit" || k == "lutlimit" || k == "max_luts")
                            {
                                int n2;
                                if (int.TryParse(v, out n2) && n2 > 0 && n2 <= 512) lutLimit = n2;
                            }
                        }
                        else if (version == "" && line.Length <= 64)
                        {
                            int[] tmp;
                            if (PayloadRules.TryParseVersion(line, out tmp)) version = line;
                        }
                    }
                }
                catch { }
                if (version != "" || tag != "" || lutLimit > 0) break;
            }
        }

        static string MakeVersionLabel(NovaRoute route, string manifestVersion, int[] ver)
        {
            if (!string.IsNullOrEmpty(manifestVersion)) return manifestVersion;
            if (ver != null)
            {
                string vt = PayloadRules.VersionText(ver);
                if (route == NovaRoute.Max) return "NOVA GX9 " + vt + "（xwx-maker/nova 上游版）";
                return "NOVA GX9 " + vt + " 移植版";
            }
            return route == NovaRoute.Max ? "NOVA GX9 本地版本（NOVA Max）" : "NOVA GX9 本地版本（NOVA Lite）";
        }

        static PayloadCandidate TryLoadDir(NovaRoute route, string dir)
        {
            string[] names = PayloadRules.RequiredNames(route);
            string leafName = Path.GetFileName(dir.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
            string lowLeafName = (leafName ?? "").ToLowerInvariant();
            // 路线隔离：Lite 不采用 Max 三件套目录（含 NOVALUTS.BIN 或名称带 max/xwx/upstream）；
            // Max 不采用明显是 Lite 的目录。
            if (route == NovaRoute.Lite)
            {
                if (lowLeafName.IndexOf("max", StringComparison.Ordinal) >= 0 ||
                    lowLeafName.IndexOf("xwx", StringComparison.Ordinal) >= 0 ||
                    lowLeafName.IndexOf("upstream", StringComparison.Ordinal) >= 0) return null;
                if (File.Exists(Fs.ResolveLoose(dir, Consts.LutsName))) return null;
            }
            else
            {
                if (lowLeafName.IndexOf("lite", StringComparison.Ordinal) >= 0 &&
                    lowLeafName.IndexOf("max", StringComparison.Ordinal) < 0) return null;
            }
            PayloadCandidate c = new PayloadCandidate();
            c.Route = route;
            c.Dir = dir;
            DateTime newest = DateTime.MinValue;
            foreach (string name in names)
            {
                string p = Fs.ResolveLoose(dir, name);
                byte[] data;
                if (!TryRead(p, out data)) return null;
                string err;
                if (!PayloadRules.ValidateFile(name, data, out err)) return null;
                c.Files[name] = data;
                try { DateTime t = File.GetLastWriteTimeUtc(p); if (t > newest) newest = t; } catch { }
            }
            c.ModifiedUtc = newest;

            Dictionary<string, string> sums = ReadSums(dir);
            bool sumsUsed = false;
            if (sums.Count > 0)
            {
                bool any = false;
                foreach (string name in names) if (sums.ContainsKey(name)) any = true;
                if (any)
                {
                    foreach (string name in names)
                    {
                        string sha;
                        if (!sums.TryGetValue(name, out sha)) return null;
                        if (!Fs.EqualsHash(sha, Fs.Sha256Bytes(c.Files[name]))) return null;
                    }
                    sumsUsed = true;
                }
            }

            string mver, mtag;
            int mlut;
            ReadMeta(dir, out mver, out mtag, out mlut);
            string leaf = leafName;
            int[] ver = null;
            if (!PayloadRules.TryParseVersion(mver, out ver) &&
                !PayloadRules.TryParseVersion(mtag, out ver) &&
                !PayloadRules.TryParseVersion(leaf, out ver))
            {
                try
                {
                    string latin = Encoding.GetEncoding(28591).GetString(c.Files[names[0]]);
                    PayloadRules.TryParseVersion(latin, out ver);
                }
                catch { }
            }
            c.Version = ver;
            c.Tag = !string.IsNullOrEmpty(mtag) ? mtag : (ver != null ? PayloadRules.VersionText(ver) : leaf);
            c.VersionLabel = MakeVersionLabel(route, mver, ver);
            c.LutLimit = mlut > 0 ? mlut : PayloadRules.DefaultLutLimit(route, ver);
            c.Verified = sumsUsed;
            c.Embedded = false;
            c.OriginRank = sumsUsed ? 21 : 20;
            string lowLeaf = leaf.ToLowerInvariant();
            if (route == NovaRoute.Lite)
            {
                if (lowLeaf.IndexOf("lite", StringComparison.Ordinal) >= 0 ||
                    lowLeaf.IndexOf("gx9-nova", StringComparison.Ordinal) >= 0) c.OriginRank += 4;
                if (lowLeaf.IndexOf("max", StringComparison.Ordinal) >= 0) c.OriginRank -= 3;
            }
            else
            {
                if (lowLeaf.IndexOf("max", StringComparison.Ordinal) >= 0 ||
                    lowLeaf.IndexOf("xwx", StringComparison.Ordinal) >= 0 ||
                    lowLeaf.IndexOf("upstream", StringComparison.Ordinal) >= 0) c.OriginRank += 4;
                if (lowLeaf.IndexOf("lite", StringComparison.Ordinal) >= 0) c.OriginRank -= 3;
            }
            c.Source = "邻近目录（" + DisplayDir(dir) + "）" + (sumsUsed ? " · SHA256 已校验" : " · 结构校验");
            return c;
        }

        static PayloadCandidate TryLoadCache(NovaRoute route)
        {
            string cacheDir = route == NovaRoute.Max
                ? Path.Combine(UpdateService.UpdateRoot, "nova-max")
                : Path.Combine(UpdateService.UpdateRoot, "payload");
            if (!Directory.Exists(cacheDir)) return null;
            string activePath = route == NovaRoute.Max
                ? Path.Combine(cacheDir, "active.txt")
                : Path.Combine(UpdateService.UpdateRoot, "active.txt");
            Dictionary<string, string> active = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            if (File.Exists(activePath))
            {
                try
                {
                    foreach (string raw in File.ReadAllLines(activePath, Encoding.UTF8))
                    {
                        int eq = raw.IndexOf('=');
                        if (eq > 0) active[raw.Substring(0, eq).Trim()] = raw.Substring(eq + 1).Trim();
                    }
                }
                catch { }
            }
            bool hasActive = active.Count > 0;
            string[] names = PayloadRules.RequiredNames(route);
            PayloadCandidate c = new PayloadCandidate();
            c.Route = route;
            c.Dir = cacheDir;
            DateTime newest = DateTime.MinValue;
            foreach (string name in names)
            {
                string p = Fs.ResolveLoose(cacheDir, name);
                byte[] data;
                if (!TryRead(p, out data)) return null;
                string err;
                if (!PayloadRules.ValidateFile(name, data, out err)) return null;
                string key = PayloadRules.FileKey(name);
                if (hasActive)
                {
                    string expSha, expSize;
                    long sz;
                    if (!active.TryGetValue(key + "_sha", out expSha) || expSha.Length != 64 ||
                        !active.TryGetValue(key + "_size", out expSize) ||
                        !long.TryParse(expSize, out sz) || sz != data.Length ||
                        !Fs.EqualsHash(expSha, Fs.Sha256Bytes(data))) return null;
                }
                c.Files[name] = data;
                try { DateTime t = File.GetLastWriteTimeUtc(p); if (t > newest) newest = t; } catch { }
            }
            c.ModifiedUtc = newest;
            string tag = active.ContainsKey("tag") ? active["tag"] : "";
            string nameMeta = active.ContainsKey("name") ? active["name"] : "";
            string mver, mtag;
            int mlut;
            ReadMeta(cacheDir, out mver, out mtag, out mlut);
            int[] ver = null;
            if (!PayloadRules.TryParseVersion(tag, out ver) &&
                !PayloadRules.TryParseVersion(nameMeta, out ver) &&
                !PayloadRules.TryParseVersion(mver, out ver) &&
                !PayloadRules.TryParseVersion(mtag, out ver) &&
                !PayloadRules.TryParseVersion(Path.GetFileName(cacheDir), out ver))
            {
                try
                {
                    string latin = Encoding.GetEncoding(28591).GetString(c.Files[names[0]]);
                    PayloadRules.TryParseVersion(latin, out ver);
                }
                catch { }
            }
            c.Version = ver;
            c.Tag = !string.IsNullOrEmpty(tag) ? tag : (!string.IsNullOrEmpty(mtag) ? mtag : (ver != null ? PayloadRules.VersionText(ver) : "cache"));
            c.VersionLabel = MakeVersionLabel(route, mver, ver);
            int activeLut;
            if (active.ContainsKey("lut_limit") && int.TryParse(active["lut_limit"], out activeLut) && activeLut > 0)
                c.LutLimit = activeLut;
            else if (mlut > 0) c.LutLimit = mlut;
            else c.LutLimit = PayloadRules.DefaultLutLimit(route, ver);
            c.Verified = hasActive;
            if (!hasActive)
            {
                // 旧版 Max 缓存没有 active.txt：匹配旧固定规格时视为已校验。
                bool matchesOld = true;
                RouteSpec baseSpec = RouteSpec.For(route);
                foreach (RouteFileSpec f in baseSpec.Files)
                {
                    byte[] data;
                    if (!c.Files.TryGetValue(f.Name, out data) ||
                        !Fs.EqualsHash(Fs.Sha256Bytes(data), f.Sha)) { matchesOld = false; break; }
                }
                c.Verified = matchesOld;
            }
            c.Embedded = false;
            c.OriginRank = 30;
            c.Source = "已下载（缓存）";
            return c;
        }

        static PayloadCandidate LoadEmbeddedLite()
        {
            PayloadCandidate c = new PayloadCandidate();
            c.Route = NovaRoute.Lite;
            c.Dir = "";
            c.Source = "内置";
            c.Tag = Consts.EmbeddedReleaseTag;
            c.VersionLabel = Consts.NovaVersion;
            int[] ver;
            PayloadRules.TryParseVersion(Consts.EmbeddedReleaseTag, out ver);
            c.Version = ver;
            c.LutLimit = PayloadRules.DefaultLutLimit(NovaRoute.Lite, ver);
            c.Verified = true;
            c.Embedded = true;
            c.OriginRank = 0;
            c.Files[Consts.LdrName] = Assets.Get(Assets.ResLdr);
            c.Files[Consts.UiName] = Assets.Get(Assets.ResUi);
            return c;
        }

        static int CompareCandidates(PayloadCandidate a, PayloadCandidate b)
        {
            if (a == null) return b == null ? 0 : -1;
            if (b == null) return 1;
            bool av = a.Version != null, bv = b.Version != null;
            if (av && bv)
            {
                int c = PayloadRules.CompareVersion(a.Version, b.Version);
                if (c != 0) return c;
            }
            else if (av != bv)
            {
                // 未识别出版本号的本地/缓存文件，视为用户新放的文件，优先于旧内置载荷。
                if (!av && !a.Embedded && b.Embedded) return 1;
                if (!bv && !b.Embedded && a.Embedded) return -1;
                return av ? 1 : -1;
            }
            if (a.Embedded != b.Embedded) return a.Embedded ? -1 : 1;
            if (a.Verified != b.Verified) return a.Verified ? 1 : -1;
            if (a.OriginRank != b.OriginRank) return a.OriginRank > b.OriginRank ? 1 : -1;
            if (a.ModifiedUtc != b.ModifiedUtc) return a.ModifiedUtc > b.ModifiedUtc ? 1 : -1;
            return string.Compare(a.Dir ?? "", b.Dir ?? "", StringComparison.OrdinalIgnoreCase);
        }

        static void AddRoot(List<string> roots, string dir)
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

        static bool SkipDir(string name)
        {
            if (string.IsNullOrEmpty(name)) return true;
            if (name.StartsWith(".") || name.StartsWith("$")) return true;
            string low = name.ToLowerInvariant();
            return low == "node_modules" || low == "system volume information" ||
                   low == "res" || low == "obj" || low == "bin" || low == "out" ||
                   low == "更新" || low == "gx9-studio" || low == "archive" ||
                   low == "docs" || low == "site" || low == "webcam" ||
                   low == "test-selftest" || low == "test-selftest-new" ||
                   low.StartsWith("test-uitest");
        }

        static void CollectPayloadDirs(string root, int depth, string[] names, List<string> list, ref int budget, HashSet<string> seen)
        {
            if (budget <= 0 || string.IsNullOrEmpty(root) || !Directory.Exists(root)) return;
            budget--;
            try
            {
                bool all = true;
                foreach (string name in names)
                {
                    if (!File.Exists(Fs.ResolveLoose(root, name))) { all = false; break; }
                }
                if (all)
                {
                    string full = Path.GetFullPath(root);
                    if (seen.Add(full)) list.Add(full);
                }
                if (depth <= 0) return;
                foreach (string dir in Directory.GetDirectories(root))
                {
                    if (budget <= 0) break;
                    string dn = Path.GetFileName(dir);
                    if (SkipDir(dn)) continue;
                    CollectPayloadDirs(dir, depth - 1, names, list, ref budget, seen);
                }
            }
            catch { }
        }

        public static List<string> FindPayloadDirs(NovaRoute route)
        {
            List<string> list = new List<string>();
            string[] names = PayloadRules.RequiredNames(route);
            HashSet<string> seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            string exeDir = Fs.ExeDir;
            int budget = 250;
            CollectPayloadDirs(exeDir, 2, names, list, ref budget, seen);
            try
            {
                string parent = Path.GetDirectoryName(exeDir.TrimEnd('\\'));
                if (!string.IsNullOrEmpty(parent) && parent.Length > 3)
                {
                    int pb = 150;
                    CollectPayloadDirs(parent, 1, names, list, ref pb, seen);
                }
            }
            catch { }
            string cwd = Environment.CurrentDirectory;
            if (!string.IsNullOrEmpty(cwd) &&
                !string.Equals(cwd, exeDir, StringComparison.OrdinalIgnoreCase))
            {
                int cb = 100;
                CollectPayloadDirs(cwd, 1, names, list, ref cb, seen);
            }
            foreach (string extra in ExtraSearchRoots)
            {
                int eb = 200;
                CollectPayloadDirs(extra, 3, names, list, ref eb, seen);
            }
            return list;
        }

        public static PayloadCandidate Resolve(NovaRoute route)
        {
            RouteSpec.ResetDefaults(route);
            List<PayloadCandidate> list = new List<PayloadCandidate>();
            if (route == NovaRoute.Lite)
            {
                try { list.Add(LoadEmbeddedLite()); } catch { }
            }
            PayloadCandidate cache = TryLoadCache(route);
            if (cache != null) list.Add(cache);
            foreach (string dir in FindPayloadDirs(route))
            {
                PayloadCandidate c = TryLoadDir(route, dir);
                if (c != null) list.Add(c);
            }
            PayloadCandidate best = null;
            foreach (PayloadCandidate c in list)
                if (CompareCandidates(c, best) > 0) best = c;
            if (best != null)
                RouteSpec.SetEffective(route, best.VersionLabel, best.Tag, best.LutLimit);
            return best;
        }
    }
}
