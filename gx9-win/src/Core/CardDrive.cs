using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace NovaGx9
{
    static class CardDrives
    {
        public static List<CardInfo> List(bool includeFixed)
        {
            List<CardInfo> result = new List<CardInfo>();
            foreach (DriveInfo d in DriveInfo.GetDrives())
            {
                try
                {
                    if (!d.IsReady) continue;
                    if (d.DriveType != DriveType.Removable && !(includeFixed && d.DriveType == DriveType.Fixed)) continue;
                    if (d.DriveType == DriveType.Network || d.DriveType == DriveType.CDRom) continue;
                    CardInfo c = new CardInfo();
                    c.Root = d.RootDirectory.FullName;
                    c.Letter = d.Name.TrimEnd('\\');
                    try { c.Label = d.VolumeLabel; } catch { c.Label = ""; }
                    try { c.Format = d.DriveFormat; } catch { c.Format = ""; }
                    try { c.Total = d.TotalSize; } catch { c.Total = 0; }
                    try { c.Free = d.AvailableFreeSpace; } catch { c.Free = 0; }
                    c.Removable = d.DriveType == DriveType.Removable;
                    result.Add(c);
                }
                catch
                {
                }
            }
            result.Sort(delegate (CardInfo a, CardInfo b) { return string.Compare(a.Letter, b.Letter); });
            return result;
        }

        public static bool CanWrite(string root, out string error)
        {
            // 只读检查：不再向 SD 卡写入任何探测文件（固定盘/FAT32/exFAT/剩余空间）。
            return CardGuard.CanWrite(root, out error);
        }
    }

    static class CardOps
    {
        public class Existing
        {
            public string Name;
            public long Size;
        }

        public static readonly string[] PayloadNames = new string[] { "GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN", "GX9CFG.BIN" };

        public static List<Existing> ScanPayload(string root)
        {
            List<Existing> list = new List<Existing>();
            foreach (string name in PayloadNames)
            {
                string p = Fs.ResolveLoose(root, name);
                if (File.Exists(p))
                {
                    Existing e = new Existing();
                    e.Name = name;
                    e.Size = new FileInfo(p).Length;
                    list.Add(e);
                }
            }
            return list;
        }

        public static List<Existing> ScanLegacy(string root)
        {
            List<Existing> list = new List<Existing>();
            foreach (string name in Consts.LegacyFiles)
            {
                string p = Fs.ResolveLoose(root, name);
                if (File.Exists(p))
                {
                    Existing e = new Existing();
                    e.Name = name;
                    e.Size = new FileInfo(p).Length;
                    list.Add(e);
                }
            }
            return list;
        }

        public static int CountLuts(string root)
        {
            string dir = Path.Combine(root, "LUTS");
            if (!Directory.Exists(dir)) return 0;
            return Directory.GetFiles(dir, "*.S5L", SearchOption.TopDirectoryOnly).Length;
        }

        public static List<int> OccupiedSlots(string root)
        {
            List<int> slots = new List<int>();
            string dir = Path.Combine(root, "LUTS");
            if (!Directory.Exists(dir)) return slots;
            foreach (string p in Directory.GetFiles(dir, "*.S5L", SearchOption.TopDirectoryOnly))
            {
                int n;
                if (int.TryParse(Path.GetFileNameWithoutExtension(p), out n) && n >= 1 && n <= 64) slots.Add(n);
            }
            slots.Sort();
            return slots;
        }

        public static List<string> Backup(string root, string backupDir, bool withLuts, out List<string> manifest)
        {
            manifest = new List<string>();
            Fs.EnsureDir(backupDir);
            List<string> copied = new List<string>();
            List<Existing> payload = ScanPayload(root);
            foreach (Existing e in payload)
            {
                string src = Fs.ResolveLoose(root, e.Name);
                string dst = Path.Combine(backupDir, e.Name);
                string sha = Fs.CopyVerify(src, dst, null);
                manifest.Add(sha + "  " + e.Name + "  (" + e.Size + " B)");
                copied.Add(e.Name);
            }
            if (withLuts)
            {
                string luts = Path.Combine(root, "LUTS");
                if (Directory.Exists(luts))
                {
                    string dstDir = Path.Combine(backupDir, "LUTS");
                    Fs.EnsureDir(dstDir);
                    int n = 0;
                    foreach (string p in Directory.GetFiles(luts))
                    {
                        string dst = Path.Combine(dstDir, Path.GetFileName(p));
                        string sha = Fs.CopyVerify(p, dst, null);
                        manifest.Add(sha + "  LUTS\\" + Path.GetFileName(p));
                        n++;
                    }
                    copied.Add("LUTS\\ (" + n + " 个文件)");
                }
            }
            File.WriteAllText(Path.Combine(backupDir, "备份清单.txt"),
                "NOVA GX9 安装助手备份\r\n时间：" + DateTime.Now + "\r\n来源：" + root + "\r\n\r\n" + string.Join("\r\n", manifest.ToArray()));
            return copied;
        }

        public static List<string> CleanLegacy(string root)
        {
            List<string> removed = new List<string>();
            foreach (Existing e in ScanLegacy(root))
            {
                string p = Fs.ResolveLoose(root, e.Name);
                try
                {
                    File.Delete(p);
                    removed.Add(e.Name);
                }
                catch
                {
                }
            }
            return removed;
        }

        public static List<WrittenFile> WriteRuntime(string root)
        {
            List<WrittenFile> result = new List<WrittenFile>();
            byte[] ldr = Assets.Get(Assets.ResLdr);
            byte[] ui = Assets.Get(Assets.ResUi);
            string dstLdr = Path.Combine(root, Consts.LdrName);
            string dstUi = Path.Combine(root, Consts.UiName);
            Fs.CopyVerifyBytes(ldr, dstLdr);
            Fs.CopyVerifyBytes(ui, dstUi);
            WrittenFile a = new WrittenFile();
            a.Name = Consts.LdrName; a.Size = ldr.Length; a.Sha = Fs.Sha256Bytes(ldr); a.Path = dstLdr;
            WrittenFile b = new WrittenFile();
            b.Name = Consts.UiName; b.Size = ui.Length; b.Sha = Fs.Sha256Bytes(ui); b.Path = dstUi;
            result.Add(a);
            result.Add(b);
            return result;
        }

        public static void WriteS5L(string root, int slot, byte[] blob)
        {
            string dir = Path.Combine(root, "LUTS");
            Fs.EnsureDir(dir);
            string dst = Path.Combine(dir, slot + ".S5L");
            Fs.CopyVerifyBytes(blob, dst);
        }

        public static string LutManifestText(string root)
        {
            List<string> lines = new List<string>();
            lines.Add("# GX9-delta S5L manifest");
            string dir = Path.Combine(root, "LUTS");
            foreach (int n in OccupiedSlots(root))
            {
                string line = n + ".S5L";
                try
                {
                    string p = Path.Combine(dir, n + ".S5L");
                    byte[] raw = File.ReadAllBytes(p);
                    if (raw.Length >= 40)
                    {
                        int len = 0;
                        while (len < 24 && raw[16 + len] != 0) len++;
                        string title = Encoding.UTF8.GetString(raw, 16, len);
                        title = title.Replace((char)9, ' ').Replace((char)13, ' ').Replace((char)10, ' ').Trim();
                        if (title.Length > 0) line += ((char)9) + title;
                    }
                }
                catch { }
                lines.Add(line);
            }
            return string.Join(Environment.NewLine, lines.ToArray()) + Environment.NewLine;
        }

        public static void WriteLutManifest(string root)
        {
            string dir = Path.Combine(root, "LUTS");
            Fs.EnsureDir(dir);
            File.WriteAllText(Path.Combine(dir, "S5L.TXT"), LutManifestText(root));
        }

        public static List<string> FindEepromFiles(string root)
        {
            List<string> found = new List<string>();
            foreach (string name in new string[] { Consts.EepromFFile, Consts.EepromAFile, Consts.EepromUFile })
            {
                string p = Fs.ResolveLoose(root, name);
                if (File.Exists(p)) found.Add(p);
            }
            return found;
        }
    }
}
