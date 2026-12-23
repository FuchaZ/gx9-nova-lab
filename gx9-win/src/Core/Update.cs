using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;

namespace NovaGx9
{
    class PayloadInfo
    {
        public string Name = "";
        public long Size;
        public string Sha = "";
        public byte[] Data;
        public string Source = "内置";
        public string Tag = "";
        public bool Verified;
    }

    /// <summary>运行卡载荷：解析本地目录/已下载缓存中的新版本，最后回退内置单一固件载荷。</summary>
    static class Payload
    {
        static readonly Dictionary<string, PayloadCandidate> resolved = new Dictionary<string, PayloadCandidate>();
        static bool resolvedOnce;

        public static string UpdateRoot
        {
            get { return UpdateService.UpdateRoot; }
        }

        static void Ensure()
        {
            if (resolvedOnce) return;
            resolvedOnce = true;
            resolved["current"] = PayloadResolver.Resolve();
        }

        public static PayloadInfo GetInfo(string fileName)
        {
            RouteFileSpec file = RouteSpec.FindFile(fileName);
            if (file == null) return null;
            Ensure();
            PayloadCandidate c;
            resolved.TryGetValue("current", out c);
            byte[] data = null;
            string source = "未找到";
            string tag = RouteSpec.Current.EffectiveTag;
            bool verified = false;
            if (c != null && c.Files.TryGetValue(fileName, out data))
            {
                source = c.Source;
                tag = c.Tag;
                verified = c.Verified;
            }
            if (data == null && string.Equals(fileName, Consts.LutsName, StringComparison.OrdinalIgnoreCase))
            {
                try
                {
                    data = Assets.Get(Assets.ResLuts);
                    source = "内置";
                    tag = Consts.EmbeddedReleaseTag;
                    verified = true;
                }
                catch { data = null; }
            }
            PayloadInfo info = new PayloadInfo();
            info.Name = file.Name;
            if (data != null && data.Length > 0)
            {
                info.Data = data;
                info.Size = data.Length;
                info.Sha = Fs.Sha256Bytes(data);
                info.Source = source;
                info.Tag = tag;
                info.Verified = verified;
            }
            else
            {
                info.Data = null;
                info.Size = file.Size;
                info.Sha = file.Sha;
                info.Source = source;
                info.Tag = tag;
                info.Verified = false;
            }
            return info;
        }

        public static List<PayloadInfo> GetRouteInfos()
        {
            List<PayloadInfo> list = new List<PayloadInfo>();
            foreach (RouteFileSpec f in RouteSpec.RequiredFiles) list.Add(GetInfo(f.Name));
            list.Add(GetInfo(Consts.LutsName));
            return list;
        }

        public static PayloadInfo GetLdrInfo() { return GetInfo(Consts.LdrName); }
        public static PayloadInfo GetUiInfo() { return GetInfo(Consts.UiName); }
        public static PayloadInfo GetLutsInfo() { return GetInfo(Consts.LutsName); }
        public static byte[] LdrBytes() { return GetLdrInfo().Data; }
        public static byte[] UiBytes() { return GetUiInfo().Data; }

        public static void Refresh()
        {
            resolved.Clear();
            resolvedOnce = false;
            RouteSpec.ResetDefaults();
            Locator.Forget();
        }
    }

    class ReleaseAssetInfo
    {
        public string Name = "";
        public long Size;
        public string Url = "";
        public string Sha = "";
    }

    class ReleaseInfo
    {
        public string Tag = "";
        public string Name = "";
        public string HtmlUrl = "";
        public string PublishedAt = "";
        public List<ReleaseAssetInfo> Assets = new List<ReleaseAssetInfo>();

        public ReleaseAssetInfo Find(string name)
        {
            foreach (ReleaseAssetInfo a in Assets)
                if (string.Equals(a.Name, name, StringComparison.OrdinalIgnoreCase)) return a;
            return null;
        }
    }

    /// <summary>
    /// 自动检查本项目 GitHub Release：只查询公开 API；下载运行卡载荷（GX9LDR.BIN / NOVAUI.BIN，
    /// 若 Release 附带 NOVALUTS.BIN 也会校验更新），SHA-256 校验通过后才启用；不替换 exe、不下载引导固件。
    /// </summary>
    static class UpdateService
    {
        public const string ApiLatest = "https://api.github.com/repos/FuchaZ/gx9-nova-lab/releases/latest";
        public const string RepoUrl = "https://github.com/FuchaZ/gx9-nova-lab";
        static string cachedRoot;

        public static string UpdateRoot
        {
            get
            {
                if (!string.IsNullOrEmpty(cachedRoot)) return cachedRoot;
                string local = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NovaGx9");
                string candidate = Path.Combine(Fs.ExeDir, "更新");
                try
                {
                    Directory.CreateDirectory(candidate);
                    cachedRoot = candidate;
                }
                catch
                {
                    try { Directory.CreateDirectory(local); } catch { }
                    cachedRoot = Path.Combine(local, "更新");
                    try { Directory.CreateDirectory(cachedRoot); } catch { }
                }
                return cachedRoot;
            }
        }

        static string SettingsFile
        {
            get
            {
                string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NovaGx9");
                try { Directory.CreateDirectory(dir); } catch { }
                return Path.Combine(dir, "settings.txt");
            }
        }

        public static bool AutoCheckEnabled
        {
            get
            {
                try
                {
                    string f = SettingsFile;
                    if (!File.Exists(f)) return false;
                    foreach (string line in File.ReadAllLines(f))
                        if (line.Trim() == "auto_update=1") return true;
                }
                catch { }
                return false;
            }
            set
            {
                try
                {
                    string f = SettingsFile;
                    string other = "";
                    if (File.Exists(f))
                    {
                        foreach (string line in File.ReadAllLines(f))
                            if (!line.StartsWith("auto_update=")) other += line + "\r\n";
                    }
                    other += "auto_update=" + (value ? "1" : "0") + "\r\n";
                    File.WriteAllText(f, other, new UTF8Encoding(false));
                }
                catch { }
            }
        }

        static void EnableTls()
        {
            try { ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; }
            catch { }
        }

        static string HttpGet(string url)
        {
            EnableTls();
            HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
            req.UserAgent = "NovaGx9Assistant/" + Consts.AppVersion + " (+" + RepoUrl + ")";
            req.Accept = "application/vnd.github+json";
            req.Timeout = 25000;
            req.ReadWriteTimeout = 25000;
            req.AllowAutoRedirect = true;
            using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
            using (Stream s = resp.GetResponseStream())
            using (StreamReader r = new StreamReader(s, Encoding.UTF8))
                return r.ReadToEnd();
        }

        static byte[] HttpDownload(string url, Action<int> progress)
        {
            EnableTls();
            HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
            req.UserAgent = "NovaGx9Assistant/" + Consts.AppVersion + " (+" + RepoUrl + ")";
            req.Timeout = 30000;
            req.ReadWriteTimeout = 30000;
            req.AllowAutoRedirect = true;
            using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
            using (Stream s = resp.GetResponseStream())
            using (MemoryStream ms = new MemoryStream())
            {
                byte[] buf = new byte[65536];
                long total = resp.ContentLength;
                long done = 0;
                int n;
                while ((n = s.Read(buf, 0, buf.Length)) > 0)
                {
                    ms.Write(buf, 0, n);
                    done += n;
                    if (progress != null && total > 0)
                        progress((int)Math.Min(99, done * 100 / total));
                }
                if (progress != null) progress(100);
                return ms.ToArray();
            }
        }

        static string JsonString(string json, string key)
        {
            Match m = Regex.Match(json, "\"" + Regex.Escape(key) + "\"\\s*:\\s*\"((?:\\\\.|[^\"\\\\])*)\"");
            if (!m.Success) return "";
            try { return Regex.Unescape(m.Groups[1].Value); }
            catch { return m.Groups[1].Value; }
        }

        static long JsonLong(string json, string key)
        {
            Match m = Regex.Match(json, "\"" + Regex.Escape(key) + "\"\\s*:\\s*(\\d+)");
            long v;
            if (m.Success && long.TryParse(m.Groups[1].Value, out v)) return v;
            return 0;
        }

        static ReleaseAssetInfo ParseAsset(string obj)
        {
            ReleaseAssetInfo a = new ReleaseAssetInfo();
            a.Name = JsonString(obj, "name");
            a.Url = JsonString(obj, "browser_download_url");
            a.Size = JsonLong(obj, "size");
            string digest = JsonString(obj, "digest");
            if (digest.StartsWith("sha256:", StringComparison.OrdinalIgnoreCase))
                a.Sha = digest.Substring(7).Trim().ToLowerInvariant();
            return a;
        }

        static List<ReleaseAssetInfo> ParseAssets(string json)
        {
            List<ReleaseAssetInfo> list = new List<ReleaseAssetInfo>();
            int ai = json.IndexOf("\"assets\"", StringComparison.Ordinal);
            if (ai < 0) return list;
            int start = json.IndexOf('[', ai);
            if (start < 0) return list;
            int depth = 0;
            int objStart = -1;
            bool inStr = false;
            bool esc = false;
            for (int i = start; i < json.Length; i++)
            {
                char c = json[i];
                if (inStr)
                {
                    if (esc) esc = false;
                    else if (c == '\\') esc = true;
                    else if (c == '"') inStr = false;
                    continue;
                }
                if (c == '"') { inStr = true; continue; }
                if (c == '{')
                {
                    if (depth == 0) objStart = i;
                    depth++;
                }
                else if (c == '}')
                {
                    depth--;
                    if (depth == 0 && objStart >= 0)
                    {
                        string obj = json.Substring(objStart, i - objStart + 1);
                        ReleaseAssetInfo a = ParseAsset(obj);
                        if (a.Name != "" && a.Url != "") list.Add(a);
                        objStart = -1;
                    }
                }
                else if (c == ']' && depth == 0)
                {
                    break;
                }
            }
            return list;
        }

        public static ReleaseInfo CheckLatest()
        {
            string json = HttpGet(ApiLatest);
            ReleaseInfo rel = new ReleaseInfo();
            rel.Tag = JsonString(json, "tag_name");
            rel.Name = JsonString(json, "name");
            rel.HtmlUrl = JsonString(json, "html_url");
            rel.PublishedAt = JsonString(json, "published_at");
            rel.Assets = ParseAssets(json);
            if (string.IsNullOrEmpty(rel.Tag)) throw new ToolException("GitHub 返回的数据里没有 release 标签，请稍后重试。");
            return rel;
        }

        static string ParseSumFile(string sumsText, string name)
        {
            foreach (string raw in (sumsText ?? "").Split(new char[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string line = raw.Trim();
                int idx = line.IndexOf(" *");
                if (idx < 0) idx = line.IndexOf("  ");
                if (idx <= 0) continue;
                string hash = line.Substring(0, idx).Trim();
                string file = line.Substring(idx + (line[idx] == '*' ? 1 : 2)).Trim();
                if (file.StartsWith("./")) file = file.Substring(2);
                if (file.Equals(name, StringComparison.OrdinalIgnoreCase) && Regex.IsMatch(hash, "^[0-9a-fA-F]{64}$"))
                    return hash.ToLowerInvariant();
            }
            return "";
        }

        static string ExpectedSha(ReleaseAssetInfo asset, string sumsText)
        {
            if (!string.IsNullOrEmpty(asset.Sha) && asset.Sha.Length == 64) return asset.Sha.ToLowerInvariant();
            return ParseSumFile(sumsText, asset.Name);
        }

        public static bool IsUpdateAvailable(ReleaseInfo rel, out string detail)
        {
            detail = "";
            foreach (RouteFileSpec f in RouteSpec.RequiredFiles)
            {
                if (rel.Find(f.Name) == null)
                {
                    detail = "最新 Release 里没有找到 " + f.Name + "，无法自动更新运行文件。";
                    return false;
                }
            }
            PayloadInfo curLdr = Payload.GetLdrInfo();
            string curTag = curLdr == null ? "" : curLdr.Tag;
            int[] relVer = ParseTagVersion(rel.Tag);
            int[] curVer = ParseTagVersion(curTag);
            if (relVer != null && curVer != null && CompareVersion(relVer, curVer) <= 0)
            {
                detail = "当前运行文件已是最新标签 " + curTag + "（" + (curLdr == null ? "" : curLdr.Source) + "），无需更新。";
                return false;
            }
            bool anyKnown = false;
            bool different = false;
            foreach (RouteFileSpec f in RouteSpec.RequiredFiles)
            {
                ReleaseAssetInfo a = rel.Find(f.Name);
                if (a != null && !string.IsNullOrEmpty(a.Sha))
                {
                    anyKnown = true;
                    PayloadInfo pi = Payload.GetInfo(f.Name);
                    if (pi == null || !Fs.EqualsHash(pi.Sha, a.Sha)) different = true;
                }
            }
            if (!anyKnown && rel.Tag != curTag) different = true;
            if (!different)
            {
                detail = "当前运行文件已经是 " + rel.Tag + " 的最新载荷（" + (curLdr == null ? "" : curLdr.Source) + "）。";
                return false;
            }
            detail = "发现新版本 " + rel.Tag + "：" + rel.Name;
            return true;
        }

        static int[] ParseTagVersion(string tag)
        {
            if (string.IsNullOrEmpty(tag)) return null;
            int i = tag.LastIndexOf('v');
            if (i < 0) i = tag.LastIndexOf('V');
            if (i < 0 || i + 1 >= tag.Length) return null;
            string rest = tag.Substring(i + 1);
            List<int> parts = new List<int>();
            int pos = 0;
            while (pos < rest.Length && char.IsDigit(rest[pos]))
            {
                int start = pos;
                while (pos < rest.Length && char.IsDigit(rest[pos])) pos++;
                int n;
                if (!int.TryParse(rest.Substring(start, pos - start), out n)) return null;
                parts.Add(n);
                if (pos < rest.Length && rest[pos] == '.') { pos++; continue; }
                break;
            }
            if (parts.Count == 0) return null;
            return parts.ToArray();
        }

        static int CompareVersion(int[] a, int[] b)
        {
            int len = Math.Max(a.Length, b.Length);
            for (int i = 0; i < len; i++)
            {
                int x = i < a.Length ? a[i] : 0;
                int y = i < b.Length ? b[i] : 0;
                if (x != y) return x < y ? -1 : 1;
            }
            return 0;
        }

        public static string DownloadPayload(ReleaseInfo rel, Action<string> status)
        {
            foreach (RouteFileSpec f in RouteSpec.RequiredFiles)
            {
                if (rel.Find(f.Name) == null)
                    throw new ToolException("Release 里没有找到 " + f.Name + "，无法自动更新。");
            }
            bool needSums = false;
            foreach (RouteFileSpec f in RouteSpec.RequiredFiles)
            {
                ReleaseAssetInfo a = rel.Find(f.Name);
                if (string.IsNullOrEmpty(a.Sha) || a.Sha.Length != 64) needSums = true;
            }
            ReleaseAssetInfo lutsAsset = rel.Find(Consts.LutsName);
            if (lutsAsset != null && (string.IsNullOrEmpty(lutsAsset.Sha) || lutsAsset.Sha.Length != 64)) needSums = true;
            string sums = "";
            if (needSums)
            {
                ReleaseAssetInfo sumsAsset = rel.Find("SHA256SUMS.txt");
                if (sumsAsset == null) throw new ToolException("Release 没有提供资产校验值（digest 或 SHA256SUMS.txt），拒绝自动更新。");
                if (status != null) status("读取 SHA256SUMS.txt …");
                sums = Encoding.UTF8.GetString(HttpDownload(sumsAsset.Url, null));
            }

            List<RouteFileSpec> targets = new List<RouteFileSpec>(RouteSpec.RequiredFiles);
            List<ReleaseAssetInfo> assets = new List<ReleaseAssetInfo>();
            foreach (RouteFileSpec f in RouteSpec.RequiredFiles)
                assets.Add(rel.Find(f.Name));
            if (lutsAsset != null)
            {
                targets.Add(RouteSpec.LutsFile);
                assets.Add(lutsAsset);
            }
            Dictionary<string, byte[]> datas = new Dictionary<string, byte[]>(StringComparer.OrdinalIgnoreCase);
            Dictionary<string, string> shas = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            for (int i = 0; i < targets.Count; i++)
            {
                RouteFileSpec f = targets[i];
                ReleaseAssetInfo a = assets[i];
                string sha = ExpectedSha(a, sums);
                if (sha.Length != 64)
                    throw new ToolException("无法取得 " + f.Name + " 的 SHA-256 校验值，已停止自动更新。");
                if (status != null) status("下载 " + f.Name + " …");
                byte[] data = HttpDownload(a.Url, null);
                if (!Fs.EqualsHash(Fs.Sha256Bytes(data), sha))
                    throw new ToolException(f.Name + " 下载后 SHA-256 与 Release 不一致，已拒绝写入更新目录。");
                string err;
                if (!PayloadRules.ValidateFile(f.Name, data, out err))
                    throw new ToolException(f.Name + " 下载后结构校验失败：" + err);
                datas[f.Name] = data;
                shas[f.Name] = sha;
            }

            string root = UpdateRoot;
            string payloadDir = Path.Combine(root, "payload");
            Directory.CreateDirectory(payloadDir);
            foreach (RouteFileSpec f in RouteSpec.RequiredFiles)
            {
                string tmp = Path.Combine(payloadDir, f.Name + ".tmp");
                string dst = Path.Combine(payloadDir, f.Name);
                File.WriteAllBytes(tmp, datas[f.Name]);
                if (File.Exists(dst)) File.Delete(dst);
                File.Move(tmp, dst);
            }
            if (lutsAsset != null)
            {
                string tmp = Path.Combine(payloadDir, Consts.LutsName + ".tmp");
                string dst = Path.Combine(payloadDir, Consts.LutsName);
                File.WriteAllBytes(tmp, datas[Consts.LutsName]);
                if (File.Exists(dst)) File.Delete(dst);
                File.Move(tmp, dst);
            }
            else
            {
                try
                {
                    string stale = Path.Combine(payloadDir, Consts.LutsName);
                    if (File.Exists(stale)) File.Delete(stale);
                }
                catch { }
            }
            int[] relVer = ParseTagVersion(rel.Tag);
            int lutLimit = PayloadRules.DefaultLutLimit(relVer);
            StringBuilder sb = new StringBuilder();
            sb.AppendLine("tag=" + rel.Tag);
            sb.AppendLine("name=" + rel.Name.Replace("\r", " ").Replace("\n", " "));
            sb.AppendLine("html_url=" + rel.HtmlUrl);
            sb.AppendLine("updated=" + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
            sb.AppendLine("lut_limit=" + lutLimit);
            foreach (RouteFileSpec f in targets)
            {
                string key = PayloadRules.FileKey(f.Name);
                sb.AppendLine(key + "_sha=" + shas[f.Name]);
                sb.AppendLine(key + "_size=" + datas[f.Name].Length);
            }
            string activePath = Path.Combine(root, "active.txt");
            File.WriteAllText(activePath, sb.ToString(), new UTF8Encoding(false));
            Payload.Refresh();
            StringBuilder msg = new StringBuilder();
            msg.Append("已下载并校验 " + rel.Tag + " 运行文件：\r\n");
            foreach (RouteFileSpec f in targets)
                msg.Append(f.Name + "  " + Fs.ShortHash(shas[f.Name]) + "（" + Fs.FormatSize(datas[f.Name].Length) + "）\r\n");
            msg.Append("保存位置：" + payloadDir + "\r\n后续写入 SD 卡会自动使用这套已校验的新载荷。");
            return msg.ToString();
        }

        public static string ActiveTag()
        {
            PayloadInfo ldr = Payload.GetLdrInfo();
            return ldr.Tag == "" ? Consts.EmbeddedReleaseTag : ldr.Tag;
        }
    }
}
