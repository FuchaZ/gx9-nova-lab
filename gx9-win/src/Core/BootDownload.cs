using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;

namespace NovaGx9
{
    /// <summary>
    /// 修改版引导固件 GX9__V15.bin（来自 hoangphi01/novax9 v0.1.0，GPLv3，本仓库不重新托管）。
    /// 一键下载到程序旁「素材\引导固件-修改版\」（exe 目录不可写时回退到「文档\NOVA-GX9 备份\引导固件\」），
    /// 流式写 .part，完成后核对大小与 SHA-256；文件本来就在且校验通过则不重复下载。
    /// </summary>
    static class BootDownload
    {
        public const string DirectUrl = "https://github.com/hoangphi01/novax9/releases/download/v0.1.0/GX9__V15.bin";
        public const string ApiTagUrl = "https://api.github.com/repos/hoangphi01/novax9/releases/tags/v0.1.0";
        public const string ReleasePage = "https://github.com/hoangphi01/novax9/releases/tag/v0.1.0";

        public static string TargetDir
        {
            get { return Path.Combine(Fs.ExeDir, "素材", "引导固件-修改版"); }
        }

        public static string TargetPath
        {
            get { return Path.Combine(TargetDir, Consts.BootName); }
        }

        public static string FallbackDir
        {
            get { return Path.Combine(Fs.DocumentsNew, "引导固件"); }
        }

        /// <summary>同步下载并校验，返回落盘路径；progress(百分比 0..100, 已下载字节)。</summary>
        public static string Download(Action<int, long> progress)
        {
            if (File.Exists(TargetPath))
            {
                try { if (Locator.Classify(TargetPath) == "boot") return TargetPath; }
                catch { }
            }

            string dest;
            try
            {
                Directory.CreateDirectory(TargetDir);
                dest = TargetPath;
            }
            catch
            {
                Directory.CreateDirectory(FallbackDir);
                dest = Path.Combine(FallbackDir, Consts.BootName);
            }
            string part = dest + ".part";
            Exception last = null;
            foreach (string url in CandidateUrls())
            {
                try
                {
                    if (File.Exists(part)) File.Delete(part);
                    string curl = FindCurl();
                    if (curl != "")
                    {
                        string cerr;
                        if (!CurlDownload(curl, url, part, progress, out cerr))
                            throw new ToolException("下载失败（curl）：" + cerr);
                    }
                    else
                    {
                        DownloadTo(url, part, progress);
                    }
                    VerifyPart(part);
                    if (File.Exists(dest)) File.Delete(dest);
                    File.Move(part, dest);
                    Locator.Forget();
                    return dest;
                }
                catch (Exception ex)
                {
                    last = ex;
                    try { if (File.Exists(part)) File.Delete(part); } catch { }
                }
            }
            throw new ToolException(
                "下载修改版引导固件失败：" + (last == null ? "未知错误" : last.Message) + "\r\n\r\n" +
                "也可以手动下载（" + ReleasePage + "）：\r\n" +
                "把 GX9__V15.bin（102,538,240 字节，SHA-256 " + Fs.ShortHash(Consts.BootSha) + "…）放到程序旁边的「素材\\引导固件-修改版」文件夹，或点「手动选择引导固件…」。");
        }

        static IEnumerable<string> CandidateUrls()
        {
            yield return DirectUrl;
            string api = "";
            try { api = ResolveApiAssetUrl(); } catch { }
            if (!string.IsNullOrEmpty(api) && !string.Equals(api, DirectUrl, StringComparison.OrdinalIgnoreCase))
                yield return api;
        }

        static string ResolveApiAssetUrl()
        {
            string json = HttpGetText(ApiTagUrl);
            int idx = json.IndexOf("\"name\":\"" + Consts.BootName + "\"", StringComparison.OrdinalIgnoreCase);
            if (idx < 0)
            {
                Match nm = Regex.Match(json, "\"name\"\\s*:\\s*\"" + Regex.Escape(Consts.BootName) + "\"", RegexOptions.IgnoreCase);
                if (!nm.Success) return "";
                idx = nm.Index;
            }
            Match u = Regex.Match(json.Substring(idx), "\"browser_download_url\"\\s*:\\s*\"([^\"]+)\"", RegexOptions.IgnoreCase);
            return u.Success ? u.Groups[1].Value.Replace("\\/", "/") : "";
        }

        static void EnableTls()
        {
            try { ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; } // TLS 1.2
            catch { }
        }

        static string HttpGetText(string url)
        {
            EnableTls();
            HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
            req.UserAgent = "NovaGx9Assistant/" + Consts.AppVersion + " (+" + Consts.ProjectUrl + ")";
            req.Accept = "application/vnd.github+json";
            req.Timeout = 20000;
            req.ReadWriteTimeout = 20000;
            req.AllowAutoRedirect = true;
            using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
            using (Stream s = resp.GetResponseStream())
            using (StreamReader r = new StreamReader(s, System.Text.Encoding.UTF8))
                return r.ReadToEnd();
        }

        static void DownloadTo(string url, string partPath, Action<int, long> progress)
        {
            EnableTls();
            HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
            req.UserAgent = "NovaGx9Assistant/" + Consts.AppVersion + " (+" + Consts.ProjectUrl + ")";
            req.Timeout = 30000;
            req.ReadWriteTimeout = 30000;
            req.AllowAutoRedirect = true;
            using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
            {
                long total = resp.ContentLength;
                using (Stream s = resp.GetResponseStream())
                using (FileStream fs = new FileStream(partPath, FileMode.Create, FileAccess.Write, FileShare.None, 65536))
                {
                    byte[] buf = new byte[65536];
                    long done = 0;
                    long last = 0;
                    int n;
                    while ((n = s.Read(buf, 0, buf.Length)) > 0)
                    {
                        fs.Write(buf, 0, n);
                        done += n;
                        if (progress != null && (done - last >= 524288 || done == total))
                        {
                            progress(total > 0 ? (int)Math.Min(99, done * 100 / total) : 0, done);
                            last = done;
                        }
                    }
                    fs.Flush(true);
                    if (progress != null) progress(100, done);
                }
            }
        }

        static string FindCurl()
        {
            try
            {
                string p = Path.Combine(Environment.SystemDirectory, "curl.exe");
                if (File.Exists(p)) return p;
            }
            catch { }
            return "";
        }

        /// <summary>用系统自带 curl.exe 下载（.NET HttpWebRequest 在部分网络环境会挂起/504）；轮询文件大小回报进度。</summary>
        static bool CurlDownload(string curl, string url, string partPath, Action<int, long> progress, out string err)
        {
            err = "";
            ProcessStartInfo psi = new ProcessStartInfo(curl);
            psi.Arguments = "-L --fail --silent --show-error --connect-timeout 20 --retry 2 -A \"NovaGx9Assistant/" +
                Consts.AppVersion + " (+" + Consts.ProjectUrl + ")\" -o \"" + partPath + "\" \"" + url + "\"";
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            psi.RedirectStandardError = true;
            StringBuilder errBuf = new StringBuilder();
            using (Process p = new Process())
            {
                p.StartInfo = psi;
                p.ErrorDataReceived += delegate (object s, DataReceivedEventArgs e)
                {
                    if (e.Data != null) { lock (errBuf) errBuf.AppendLine(e.Data); }
                };
                try { p.Start(); }
                catch (Exception ex) { err = ex.Message; return false; }
                p.BeginErrorReadLine();
                int lastPct = -1;
                while (!p.WaitForExit(400))
                {
                    if (progress != null)
                    {
                        long len = 0;
                        try { if (File.Exists(partPath)) len = new FileInfo(partPath).Length; } catch { }
                        int pct = (int)Math.Min(99, len * 100 / Consts.BootSize);
                        if (pct != lastPct) { progress(pct, len); lastPct = pct; }
                    }
                }
                p.WaitForExit();
                if (p.ExitCode != 0)
                {
                    lock (errBuf) err = errBuf.ToString().Trim();
                    if (err.Length > 400) err = err.Substring(0, 400);
                    if (err.Length == 0) err = "curl exit " + p.ExitCode;
                    return false;
                }
                try { if (progress != null) progress(100, new FileInfo(partPath).Length); } catch { }
                return true;
            }
        }

        static void VerifyPart(string part)
        {
            long size = new FileInfo(part).Length;
            if (size != Consts.BootSize)
                throw new ToolException("下载的文件大小不对：" + size + " 字节（应为 " + Fs.FormatSize(Consts.BootSize) + "）。");
            string sha = Fs.Sha256File(part);
            if (!Fs.EqualsHash(sha, Consts.BootSha))
                throw new ToolException("下载文件的 SHA-256 与预期不一致：" + Fs.ShortHash(sha) + "…（应为 " +
                    Fs.ShortHash(Consts.BootSha) + "…）。");
        }
    }
}
