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
    }

    /// <summary>当前实际使用的运行卡载荷：优先使用已下载并校验的外部更新，否则回退到内置资源。</summary>
    static class Payload
    {
        static PayloadInfo cachedLdr;
        static PayloadInfo cachedUi;

        public static string UpdateRoot
        {
            get { return UpdateService.UpdateRoot; }
        }

        static Dictionary<string, string> ReadActive()
        {
            Dictionary<string, string> map = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            string file = Path.Combine(UpdateRoot, "active.txt");
            if (!File.Exists(file)) return map;
            try
            {
                foreach (string raw in File.ReadAllLines(file, Encoding.UTF8))
                {
                    int idx = raw.IndexOf('=');
                    if (idx > 0) map[raw.Substring(0, idx)] = raw.Substring(idx + 1);
                }
            }
            catch { }
            return map;
        }

        static PayloadInfo Load(string embeddedRes, string name, string embeddedSha, long embeddedSize)
        {
            Dictionary<string, string> m = ReadActive();
            string tag = m.ContainsKey("tag") ? m["tag"] : "";
            string prefix = name.Equals("GX9LDR.BIN", StringComparison.OrdinalIgnoreCase) ? "ldr" : "ui";
            string sha = m.ContainsKey(prefix + "_sha") ? m[prefix + "_sha"] : "";
            long size = 0;
            if (m.ContainsKey(prefix + "_size")) long.TryParse(m[prefix + "_size"], out size);
            if (!string.IsNullOrEmpty(sha) && size > 0)
            {
                string ext = Path.Combine(UpdateRoot, "payload", name);
                try
                {
                    if (File.Exists(ext) && new FileInfo(ext).Length == size)
                    {
                        byte[] data = File.ReadAllBytes(ext);
                        if (Fs.EqualsHash(Fs.Sha256Bytes(data), sha))
                        {
                            PayloadInfo info = new PayloadInfo();
                            info.Name = name;
                            info.Size = data.Length;
                            info.Sha = sha;
                            info.Data = data;
                            info.Source = "已更新" + (tag == "" ? "" : "（" + tag + "）");
                            info.Tag = tag;
                            return info;
                        }
                    }
                }
                catch { }
            }
            byte[] emb = Assets.Get(embeddedRes);
            PayloadInfo fallback = new PayloadInfo();
            fallback.Name = name;
            fallback.Size = emb.Length;
            fallback.Sha = Fs.Sha256Bytes(emb);
            fallback.Data = emb;
            fallback.Source = "内置";
            fallback.Tag = Consts.EmbeddedReleaseTag;
            return fallback;
        }

        public static PayloadInfo GetLdrInfo()
        {
            if (cachedLdr == null) cachedLdr = Load(Assets.ResLdr, Consts.LdrName, Consts.LdrSha, Consts.LdrSize);
            return cachedLdr;
        }

        public static PayloadInfo GetUiInfo()
        {
            if (cachedUi == null) cachedUi = Load(Assets.ResUi, Consts.UiName, Consts.UiSha, Consts.UiSize);
            return cachedUi;
        }

        public static byte[] LdrBytes() { return GetLdrInfo().Data; }
        public static byte[] UiBytes() { return GetUiInfo().Data; }

        public static void Refresh()
        {
            cachedLdr = null;
            cachedUi = null;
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
    /// 自动检查 GitHub Release：只查询公开 API；下载运行卡载荷（GX9LDR.BIN / NOVAUI.BIN），
    /// 用 Release 提供的 SHA-256 校验通过后才启用；不自动覆盖本程序 exe，也不下载 102 MB 引导固件。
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
            try { ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; } // TLS 1.2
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

        static string ExpectedSha(ReleaseInfo rel, ReleaseAssetInfo asset, string sumsText)
        {
            if (!string.IsNullOrEmpty(asset.Sha) && asset.Sha.Length == 64) return asset.Sha.ToLowerInvariant();
            return ParseSumFile(sumsText, asset.Name);
        }

        public static bool IsUpdateAvailable(ReleaseInfo rel, out string detail)
        {
            detail = "";
            ReleaseAssetInfo ldr = rel.Find(Consts.LdrName);
            ReleaseAssetInfo ui = rel.Find(Consts.UiName);
            if (ldr == null || ui == null)
            {
                detail = "最新 Release 里没有同时找到 GX9LDR.BIN 和 NOVAUI.BIN，无法自动更新运行文件。";
                return false;
            }
            PayloadInfo curLdr = Payload.GetLdrInfo();
            PayloadInfo curUi = Payload.GetUiInfo();
            int[] relVer = ParseTagVersion(rel.Tag);
            int[] curVer = ParseTagVersion(curLdr.Tag);
            if (relVer != null && curVer != null && CompareVersion(relVer, curVer) <= 0)
            {
                detail = "当前运行文件已是最新标签 " + curLdr.Tag + "（" + curLdr.Source + "），无需更新。";
                return false;
            }
            bool ldrKnown = !string.IsNullOrEmpty(ldr.Sha);
            bool uiKnown = !string.IsNullOrEmpty(ui.Sha);
            bool different = false;
            if (ldrKnown && !Fs.EqualsHash(curLdr.Sha, ldr.Sha)) different = true;
            if (uiKnown && !Fs.EqualsHash(curUi.Sha, ui.Sha)) different = true;
            if (!ldrKnown && !uiKnown && rel.Tag != curLdr.Tag && rel.Tag != curUi.Tag) different = true;
            if (!different)
            {
                detail = "当前运行文件已经是 " + rel.Tag + " 的最新载荷（" + curLdr.Source + "）。";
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
            ReleaseAssetInfo ldr = rel.Find(Consts.LdrName);
            ReleaseAssetInfo ui = rel.Find(Consts.UiName);
            if (ldr == null || ui == null)
                throw new ToolException("Release 里没有同时找到 GX9LDR.BIN 和 NOVAUI.BIN，无法自动更新。");
            string sums = "";
            bool needSums = string.IsNullOrEmpty(ldr.Sha) || string.IsNullOrEmpty(ui.Sha);
            if (needSums)
            {
                ReleaseAssetInfo sumsAsset = rel.Find("SHA256SUMS.txt");
                if (sumsAsset == null) throw new ToolException("Release 没有提供资产校验值（digest 或 SHA256SUMS.txt），拒绝自动更新。");
                if (status != null) status("读取 SHA256SUMS.txt …");
                sums = Encoding.UTF8.GetString(HttpDownload(sumsAsset.Url, null));
            }
            string ldrSha = ExpectedSha(rel, ldr, sums);
            string uiSha = ExpectedSha(rel, ui, sums);
            if (ldrSha.Length != 64 || uiSha.Length != 64)
                throw new ToolException("无法取得最新载荷的 SHA-256 校验值，已停止自动更新。");

            if (status != null) status("下载 GX9LDR.BIN …");
            byte[] ldrData = HttpDownload(ldr.Url, null);
            if (!Fs.EqualsHash(Fs.Sha256Bytes(ldrData), ldrSha))
                throw new ToolException("GX9LDR.BIN 下载后 SHA-256 与 Release 不一致，已拒绝写入更新目录。");
            if (status != null) status("下载 NOVAUI.BIN …");
            byte[] uiData = HttpDownload(ui.Url, null);
            if (!Fs.EqualsHash(Fs.Sha256Bytes(uiData), uiSha))
                throw new ToolException("NOVAUI.BIN 下载后 SHA-256 与 Release 不一致，已拒绝写入更新目录。");

            string root = UpdateRoot;
            string payloadDir = Path.Combine(root, "payload");
            Directory.CreateDirectory(payloadDir);
            string ldrTmp = Path.Combine(payloadDir, "GX9LDR.BIN.tmp");
            string uiTmp = Path.Combine(payloadDir, "NOVAUI.BIN.tmp");
            File.WriteAllBytes(ldrTmp, ldrData);
            File.WriteAllBytes(uiTmp, uiData);
            string ldrDst = Path.Combine(payloadDir, "GX9LDR.BIN");
            string uiDst = Path.Combine(payloadDir, "NOVAUI.BIN");
            if (File.Exists(ldrDst)) File.Delete(ldrDst);
            if (File.Exists(uiDst)) File.Delete(uiDst);
            File.Move(ldrTmp, ldrDst);
            File.Move(uiTmp, uiDst);
            StringBuilder sb = new StringBuilder();
            sb.AppendLine("tag=" + rel.Tag);
            sb.AppendLine("name=" + rel.Name.Replace("\r", " ").Replace("\n", " "));
            sb.AppendLine("html_url=" + rel.HtmlUrl);
            sb.AppendLine("updated=" + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
            sb.AppendLine("ldr_sha=" + ldrSha);
            sb.AppendLine("ldr_size=" + ldrData.Length);
            sb.AppendLine("ui_sha=" + uiSha);
            sb.AppendLine("ui_size=" + uiData.Length);
            File.WriteAllText(Path.Combine(root, "active.txt"), sb.ToString(), new UTF8Encoding(false));
            Payload.Refresh();
            return "已下载并校验 " + rel.Tag + " 运行文件：\r\nGX9LDR.BIN  " + Fs.ShortHash(ldrSha) +
                "（" + Fs.FormatSize(ldrData.Length) + "）\r\nNOVAUI.BIN  " + Fs.ShortHash(uiSha) +
                "（" + Fs.FormatSize(uiData.Length) + "）\r\n保存位置：" + payloadDir +
                "\r\n后续写入 SD 卡会自动使用这套已校验的新载荷。";
        }

        public static string ActiveTag()
        {
            PayloadInfo ldr = Payload.GetLdrInfo();
            return ldr.Tag == "" ? Consts.EmbeddedReleaseTag : ldr.Tag;
        }
    }
}
