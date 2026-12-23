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
            int cubes, s5l;
            LutCounts(root, out cubes, out s5l);
            return cubes + s5l;
        }

        /// <summary>LUTS\ 下的 .cube/.CUB 与旧 .S5L 数量（固件两者都读）。</summary>
        public static void LutCounts(string root, out int cubes, out int s5l)
        {
            cubes = 0;
            s5l = 0;
            string dir = Path.Combine(root, "LUTS");
            if (!Directory.Exists(dir)) return;
            foreach (string p in Directory.GetFiles(dir, "*", SearchOption.TopDirectoryOnly))
            {
                string name = Path.GetFileName(p);
                if (name.StartsWith(".")) continue;
                if (CubeFile.HasCubeExt(name)) cubes++;
                else if (name.EndsWith(".s5l", StringComparison.OrdinalIgnoreCase)) s5l++;
            }
        }

        /// <summary>LUTS\ 下数字编号 1..96 的槽位（.cube/.CUB 与旧 .S5L 共用编号空间）。</summary>
        public static List<int> OccupiedSlots(string root)
        {
            List<int> slots = new List<int>();
            string dir = Path.Combine(root, "LUTS");
            if (!Directory.Exists(dir)) return slots;
            foreach (string p in Directory.GetFiles(dir, "*", SearchOption.TopDirectoryOnly))
            {
                string name = Path.GetFileName(p);
                if (!CubeFile.HasCubeExt(name) &&
                    !name.EndsWith(".s5l", StringComparison.OrdinalIgnoreCase)) continue;
                int n;
                if (int.TryParse(Path.GetFileNameWithoutExtension(p), out n) && n >= 1 && n <= 96 && !slots.Contains(n)) slots.Add(n);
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

        public static List<WrittenFile> WriteRuntime(string root, bool includeLuts = false)
        {
            List<WrittenFile> result = new List<WrittenFile>();
            List<RouteFileSpec> files = new List<RouteFileSpec>(RouteSpec.RequiredFiles);
            if (includeLuts) files.Add(RouteSpec.LutsFile);
            foreach (RouteFileSpec f in files)
            {
                PayloadInfo info = Payload.GetInfo(f.Name);
                if (info == null || info.Data == null || info.Data.Length == 0)
                    throw new ToolException("找不到运行文件 " + f.Name + "，无法写入。");
                string dst = Path.Combine(root, f.Name);
                Fs.CopyVerifyBytes(info.Data, dst);
                WrittenFile w = new WrittenFile();
                w.Name = f.Name;
                w.Size = info.Data.Length;
                w.Sha = Fs.Sha256Bytes(info.Data);
                w.Path = dst;
                result.Add(w);
            }
            if (!includeLuts)
            {
                try
                {
                    string stale = Fs.ResolveLoose(root, Consts.LutsName);
                    if (File.Exists(stale)) File.Delete(stale);
                }
                catch { }
            }
            return result;
        }

        /// <summary>按相机机型把卡根已写入的引导固件改名为正确文件名（GX9__V15.bin ↔ GX7M3V15.bin），保留内容并自动备份。</summary>
        public static string RenameBootFile(string root, string oldName, string newName, bool allowFixed = false)
        {
            if (string.IsNullOrEmpty(root)) throw new ToolException("还没有选择 SD 卡。");
            if (string.IsNullOrEmpty(oldName) || string.IsNullOrEmpty(newName))
                throw new ToolException("引导固件文件名无效。");
            if (string.Equals(oldName, newName, StringComparison.OrdinalIgnoreCase)) return "";
            string oldPath = Fs.ResolveLoose(root, oldName);
            if (!File.Exists(oldPath))
                throw new ToolException("卡根找不到待改名的引导固件：" + oldName);
            byte[] data = File.ReadAllBytes(oldPath);
            CardTx tx = CardTx.Begin(root, "按机型重命名引导固件", allowFixed);
            try
            {
                tx.WriteBytes(newName, data);
                if (!tx.Delete(oldName))
                    throw new ToolException("删除旧文件名失败：" + oldName);
                tx.Commit();
                return tx.Dir;
            }
            catch (Exception ex)
            {
                List<string> errs = tx.Rollback();
                throw new ToolException("改名失败：" + ex.Message +
                    (errs.Count == 0 ? "（已自动回滚）" : "（回滚问题：" + string.Join("；", errs.ToArray()) + "）"));
            }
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
