using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;
using System.Text;

namespace NovaGx9
{
    class ToolException : Exception
    {
        public ToolException(string message) : base(message) { }
    }

    static class Fs
    {
        public static string ExeDir
        {
            get
            {
                try
                {
                    return Path.GetDirectoryName(System.Reflection.Assembly.GetExecutingAssembly().Location);
                }
                catch
                {
                    return Environment.CurrentDirectory;
                }
            }
        }

        public static string WorkDir
        {
            get
            {
                string d = Path.Combine(Path.GetTempPath(), "NovaGx9Assistant");
                Directory.CreateDirectory(d);
                return d;
            }
        }

        public static string ExtractDir
        {
            get
            {
                string d = Path.Combine(WorkDir, "assets");
                Directory.CreateDirectory(d);
                return d;
            }
        }

        public static string DocumentsNew
        {
            get
            {
                string d = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
                return Path.Combine(d, "NOVA-GX9 备份");
            }
        }

        public static string FormatSize(long bytes)
        {
            if (bytes < 1024) return bytes + " B";
            if (bytes < 1024L * 1024L) return (bytes / 1024.0).ToString("0.0") + " KB";
            if (bytes < 1024L * 1024L * 1024L) return (bytes / (1024.0 * 1024.0)).ToString("0.0") + " MB";
            return (bytes / (1024.0 * 1024.0 * 1024.0)).ToString("0.00") + " GB";
        }

        public static string Sha256File(string path)
        {
            using (FileStream fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
            using (SHA256 sha = SHA256.Create())
            {
                byte[] hash = sha.ComputeHash(fs);
                return Hex(hash);
            }
        }

        public static string Sha256Bytes(byte[] data)
        {
            using (SHA256 sha = SHA256.Create())
            {
                return Hex(sha.ComputeHash(data));
            }
        }

        public static string Hex(byte[] data)
        {
            StringBuilder sb = new StringBuilder(data.Length * 2);
            for (int i = 0; i < data.Length; i++)
            {
                sb.Append(data[i].ToString("x2"));
            }
            return sb.ToString();
        }

        public static string ShortHash(string sha)
        {
            if (string.IsNullOrEmpty(sha)) return "";
            if (sha.Length <= 16) return sha.ToUpperInvariant();
            return sha.Substring(0, 16).ToUpperInvariant() + "…";
        }

        public static string ShortPath(string path)
        {
            if (string.IsNullOrEmpty(path)) return "";
            if (path.Length <= 52) return path;
            return "…" + path.Substring(path.Length - 50);
        }

        public static bool EqualsHash(string a, string b)
        {
            return string.Equals(a ?? "", b ?? "", StringComparison.OrdinalIgnoreCase);
        }

        public static void EnsureDir(string dir)
        {
            if (!Directory.Exists(dir)) Directory.CreateDirectory(dir);
        }

        public static string SafeName(string name)
        {
            foreach (char c in Path.GetInvalidFileNameChars())
            {
                name = name.Replace(c, '_');
            }
            return name;
        }

        /// <summary>Copy with progress callback (0..100) and read-back SHA-256 verification.</summary>
        public static string CopyVerify(string src, string dst, Action<int> progress)
        {
            string dir = Path.GetDirectoryName(dst);
            if (!string.IsNullOrEmpty(dir)) EnsureDir(dir);
            long total = new FileInfo(src).Length;
            long done = 0;
            using (FileStream input = new FileStream(src, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
            using (FileStream output = new FileStream(dst, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20))
            {
                byte[] buffer = new byte[1 << 20];
                int n;
                while ((n = input.Read(buffer, 0, buffer.Length)) > 0)
                {
                    output.Write(buffer, 0, n);
                    done += n;
                    if (progress != null && total > 0)
                    {
                        int pct = (int)Math.Min(99, done * 100 / total);
                        progress(pct);
                    }
                }
            }
            if (progress != null) progress(100);
            string a = Sha256File(src);
            string b = Sha256File(dst);
            if (!EqualsHash(a, b))
            {
                throw new ToolException("写入后校验不一致：\r\n" + dst + "\r\n源文件 " + a + "\r\n目标文件 " + b);
            }
            return b;
        }

        public static void CopyVerifyBytes(byte[] data, string dst)
        {
            string dir = Path.GetDirectoryName(dst);
            if (!string.IsNullOrEmpty(dir)) EnsureDir(dir);
            File.WriteAllBytes(dst, data);
            string a = Sha256Bytes(data);
            string b = Sha256File(dst);
            if (!EqualsHash(a, b))
            {
                throw new ToolException("写入后校验不一致：" + dst);
            }
        }

        public static string Stamp()
        {
            return DateTime.Now.ToString("yyyyMMdd-HHmmss");
        }

        public static void OpenFolder(string path)
        {
            if (Directory.Exists(path))
            {
                Process.Start("explorer.exe", "\"" + path + "\"");
            }
            else if (File.Exists(path))
            {
                Process.Start("explorer.exe", "/select,\"" + path + "\"");
            }
        }

        public static string Root(string driveRoot)
        {
            if (string.IsNullOrEmpty(driveRoot)) return "";
            if (!driveRoot.EndsWith("\\")) driveRoot += "\\";
            return driveRoot;
        }

        public static bool FileExistsLoose(string dir, string name)
        {
            if (!Directory.Exists(dir)) return false;
            string exact = Path.Combine(dir, name);
            if (File.Exists(exact)) return true;
            try
            {
                foreach (string p in Directory.GetFiles(dir))
                {
                    if (string.Equals(Path.GetFileName(p), name, StringComparison.OrdinalIgnoreCase)) return true;
                }
            }
            catch { }
            return false;
        }

        public static string ResolveLoose(string dir, string name)
        {
            string exact = Path.Combine(dir, name);
            if (File.Exists(exact)) return exact;
            try
            {
                foreach (string p in Directory.GetFiles(dir))
                {
                    if (string.Equals(Path.GetFileName(p), name, StringComparison.OrdinalIgnoreCase)) return p;
                }
            }
            catch { }
            return exact;
        }
    }
}
