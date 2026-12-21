using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;

namespace NovaGx9
{
    /// <summary>可写 SD 卡身份（卷序列号 / 文件系统 / 容量）与只读护栏。</summary>
    class VolumeIdentity
    {
        public string Root = "";
        public string Label = "";
        public string Format = "";
        public uint Serial;
        public long Total;
        public bool Removable;
        public bool AllowFixed;

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern bool GetVolumeInformationW(string rootPathName,
            StringBuilder volumeNameBuffer, int volumeNameSize,
            out uint volumeSerialNumber, out uint maximumComponentLength,
            out uint fileSystemFlags,
            StringBuilder fileSystemNameBuffer, int fileSystemNameSize);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
        static extern uint GetDriveTypeW(string rootPathName);

        public static string DriveRoot(string path)
        {
            try { return Path.GetPathRoot(Path.GetFullPath(path)); }
            catch { return ""; }
        }

        /// <summary>只读读取卷身份；普通运行只接受 FAT32/exFAT 可移动盘（测试可 allowFixed）。</summary>
        public static VolumeIdentity Read(string path, bool allowFixed)
        {
            string root = DriveRoot(path);
            if (string.IsNullOrEmpty(root) || root.Length < 3) return null;
            uint dt = GetDriveTypeW(root);
            bool removable = (dt == 2); // DRIVE_REMOVABLE
            if (!removable && !(allowFixed && dt == 3)) return null;
            StringBuilder label = new StringBuilder(261);
            StringBuilder fs = new StringBuilder(64);
            uint serial, maxComp, flags;
            if (!GetVolumeInformationW(root, label, label.Capacity, out serial, out maxComp,
                    out flags, fs, fs.Capacity)) return null;
            string fmt = fs.ToString();
            string upper = fmt.ToUpperInvariant();
            if (removable && upper != "FAT32" && upper != "EXFAT") return null;
            long total = 0;
            try { total = new DriveInfo(root).TotalSize; } catch { }
            VolumeIdentity v = new VolumeIdentity();
            v.Root = root;
            v.Label = label.ToString();
            v.Format = fmt;
            v.Serial = serial;
            v.Total = total;
            v.Removable = removable;
            v.AllowFixed = allowFixed;
            return v;
        }

        public bool Matches(VolumeIdentity other)
        {
            if (other == null) return false;
            if (Serial != 0 && other.Serial != 0 && Serial != other.Serial) return false;
            if (!string.Equals(Format, other.Format, StringComparison.OrdinalIgnoreCase)) return false;
            if (Total != 0 && other.Total != 0 && Total != other.Total) return false;
            if (Removable != other.Removable) return false;
            return true;
        }

        public void AssertStill(string path)
        {
            VolumeIdentity cur = VolumeIdentity.Read(path, AllowFixed);
            if (cur == null || !Matches(cur))
                throw new ToolException("SD 卡身份发生变化（盘符/卷序列号/格式/容量不一致），已停止写卡。");
        }
    }

    static class CardGuard
    {
        /// <summary>完全只读的写卡前检查：不向 SD 卡写任何探测文件。</summary>
        public static bool CanWrite(string root, out string error)
        {
            error = "";
            try
            {
                if (!Directory.Exists(root)) { error = "读不到 SD 卡根目录。"; return false; }
                VolumeIdentity v = VolumeIdentity.Read(root, false);
                if (v == null)
                {
                    error = "只接受 FAT32/exFAT 的可移动 SD 卡（拒绝固定硬盘、系统盘或其他格式）。";
                    return false;
                }
                DriveInfo di = new DriveInfo(v.Root);
                if (di.AvailableFreeSpace < 5L * 1024L * 1024L)
                {
                    error = "SD 卡剩余空间不足 5 MB。";
                    return false;
                }
                return true;
            }
            catch (Exception ex)
            {
                error = ex.Message;
                return false;
            }
        }
    }

    class TxEntry
    {
        public string Rel = "";
        public bool Existed;
        public long Size;
        public string Sha = "";
        public string BackupFile = "";
    }

    class TxInfo
    {
        public string Dir = "";
        public string Purpose = "";
        public string State = "";
        public string Root = "";
        public string Created = "";
        public string Format = "";
        public uint Serial;
        public long Total;
        public bool AllowFixed;
        public int EntryCount;
    }

    /// <summary>写卡事务：写前自动备份旧文件、逐项读回校验、失败自动回滚；保留可恢复清单。</summary>
    class CardTx
    {
        public string Root = "";
        public string Dir = "";
        public string Purpose = "";
        public VolumeIdentity Volume;
        public List<TxEntry> Entries = new List<TxEntry>();
        public bool Committed;
        public bool RolledBack;

        public static string TxRootOverride = "";

        public static string TxRoot
        {
            get
            {
                if (!string.IsNullOrEmpty(TxRootOverride)) return TxRootOverride;
                return Path.Combine(Fs.DocumentsNew, "自动备份");
            }
        }

        string ManifestPath
        {
            get { return Path.Combine(Dir, "tx.txt"); }
        }

        public static bool IsWhitelisted(string rel)
        {
            if (string.IsNullOrEmpty(rel)) return false;
            string r = rel.Replace('\\', '/').Trim();
            if (r.StartsWith("/") || r.Contains("..") || r.IndexOf(':') >= 0) return false;
            string[] parts = r.Split('/');
            if (parts.Length == 1)
            {
                string u = parts[0].ToUpperInvariant();
                if (u == "GX9LDR.BIN" || u == "NOVAUI.BIN" || u == "NOVALUTS.BIN" ||
                    u == "GX9__V15.BIN" || u == "GX7M3V15.BIN" || u == "GX9F.TXT" || u == "GX9A.TXT" || u == "GX9U.TXT" ||
                    u == "GX9CFG.BIN") return true;
                foreach (string legacy in Consts.LegacyFiles)
                    if (u == legacy.ToUpperInvariant()) return true;
                return false;
            }
            if (parts.Length == 2 && parts[0].Equals("LUTS", StringComparison.OrdinalIgnoreCase))
            {
                string name = parts[1];
                if (name.Equals("S5L.TXT", StringComparison.OrdinalIgnoreCase)) return true;
                // 旧 .S5L 仅用于历史自动备份的恢复（固件仍兼容读取，但新写入只生成 .cube）。
                if (Regex.IsMatch(name, @"^([1-9]|[1-5][0-9]|6[0-4])\.S5L$", RegexOptions.IgnoreCase)) return true;
                // 直接 .cube：任意文件名（固件规则：最长 55 字节、非隐藏、以 .cube/.CUB 结尾）。
                return CubeFile.IsValidCardName(name);
            }
            return false;
        }

        static string NormalizeRel(string rel)
        {
            string r = (rel ?? "").Replace('\\', '/').Trim();
            while (r.StartsWith("/")) r = r.Substring(1);
            return r;
        }

        string Resolve(string rel)
        {
            string norm = NormalizeRel(rel);
            if (!IsWhitelisted(norm)) throw new ToolException("拒绝写入不在白名单内的路径：" + rel);
            string dest = Path.GetFullPath(Path.Combine(Root, norm.Replace('/', '\\')));
            string rootFull = Path.GetFullPath(Root);
            if (!rootFull.EndsWith("\\")) rootFull += "\\";
            if (!dest.StartsWith(rootFull, StringComparison.OrdinalIgnoreCase))
                throw new ToolException("拒绝写入 SD 卡根目录之外的路径：" + rel);
            return dest;
        }

        public static CardTx Begin(string root, string purpose, bool allowFixed)
        {
            if (!Directory.Exists(root)) throw new ToolException("读不到 SD 卡根目录：" + root);
            VolumeIdentity vol = VolumeIdentity.Read(root, allowFixed);
            if (vol == null)
                throw new ToolException("只接受 FAT32/exFAT 的可移动 SD 卡（拒绝固定硬盘、系统盘或其他格式）。");
            string dir = Path.Combine(TxRoot, Fs.Stamp() + "-" + Guid.NewGuid().ToString("N").Substring(0, 4) + " " + Fs.SafeName(purpose));
            Directory.CreateDirectory(dir);
            CardTx tx = new CardTx();
            tx.Root = root;
            tx.Dir = dir;
            tx.Purpose = purpose;
            tx.Volume = vol;
            tx.Save("open");
            return tx;
        }

        public void Save(string state)
        {
            try
            {
                Directory.CreateDirectory(Dir);
                StringBuilder sb = new StringBuilder();
                sb.AppendLine("version=1");
                sb.AppendLine("state=" + state);
                sb.AppendLine("purpose=" + Purpose.Replace("\r", " ").Replace("\n", " "));
                sb.AppendLine("created=" + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
                sb.AppendLine("root=" + Root);
                sb.AppendLine("serial=" + Volume.Serial.ToString("x8"));
                sb.AppendLine("label=" + (Volume.Label ?? ""));
                sb.AppendLine("format=" + (Volume.Format ?? ""));
                sb.AppendLine("total=" + Volume.Total);
                sb.AppendLine("removable=" + (Volume.Removable ? "1" : "0"));
                sb.AppendLine("allow_fixed=" + (Volume.AllowFixed ? "1" : "0"));
                foreach (TxEntry e in Entries)
                {
                    sb.AppendLine("entry=" + (e.Existed ? "1" : "0") + "|" + e.Size + "|" + e.Sha + "|" + e.BackupFile + "|" + e.Rel);
                }
                File.WriteAllText(ManifestPath, sb.ToString(), new UTF8Encoding(false));
            }
            catch { }
        }

        public void BackupFor(string rel)
        {
            string norm = NormalizeRel(rel);
            if (!IsWhitelisted(norm)) throw new ToolException("拒绝备份/写入不在白名单内的路径：" + rel);
            foreach (TxEntry old in Entries)
                if (string.Equals(old.Rel, norm, StringComparison.OrdinalIgnoreCase)) return;
            Volume.AssertStill(Root);
            string dest = Resolve(norm);
            TxEntry e = new TxEntry();
            e.Rel = norm;
            if (File.Exists(dest))
            {
                e.Existed = true;
                e.Size = new FileInfo(dest).Length;
                e.Sha = Fs.Sha256File(dest);
                e.BackupFile = Entries.Count.ToString("D3") + "_" + Path.GetFileName(dest);
                Fs.CopyVerify(dest, Path.Combine(Dir, e.BackupFile), null);
            }
            else
            {
                e.Existed = false;
            }
            Entries.Add(e);
            Save("open");
        }

        static void EnsureParentDir(string dest)
        {
            string dir = Path.GetDirectoryName(dest);
            if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir)) Directory.CreateDirectory(dir);
        }

        public bool WriteBytes(string rel, byte[] data)
        {
            string norm = NormalizeRel(rel);
            string dest = Resolve(norm);
            string sha = Fs.Sha256Bytes(data);
            if (File.Exists(dest) && new FileInfo(dest).Length == data.Length &&
                Fs.EqualsHash(Fs.Sha256File(dest), sha)) return false;
            BackupFor(norm);
            Volume.AssertStill(Root);
            EnsureParentDir(dest);
            File.WriteAllBytes(dest, data);
            Volume.AssertStill(Root);
            string back = Fs.Sha256File(dest);
            if (!Fs.EqualsHash(back, sha)) throw new ToolException("写入后校验不一致：" + norm);
            return true;
        }

        public string WriteFile(string rel, string sourcePath, Action<int> progress)
        {
            string norm = NormalizeRel(rel);
            if (!File.Exists(sourcePath)) throw new ToolException("找不到要写入的源文件：" + sourcePath);
            string dest = Resolve(norm);
            string srcSha = Fs.Sha256File(sourcePath);
            if (File.Exists(dest) && Fs.EqualsHash(Fs.Sha256File(dest), srcSha)) return srcSha;
            BackupFor(norm);
            Volume.AssertStill(Root);
            EnsureParentDir(dest);
            string sha = Fs.CopyVerify(sourcePath, dest, progress);
            Volume.AssertStill(Root);
            if (!Fs.EqualsHash(sha, srcSha)) throw new ToolException("写入后校验不一致：" + norm);
            return sha;
        }

        public bool Delete(string rel)
        {
            string norm = NormalizeRel(rel);
            string dest = Resolve(norm);
            if (!File.Exists(dest)) return false;
            BackupFor(norm);
            Volume.AssertStill(Root);
            File.Delete(dest);
            if (File.Exists(dest)) throw new ToolException("删除失败：" + norm);
            Volume.AssertStill(Root);
            return true;
        }

        public void Commit()
        {
            Volume.AssertStill(Root);
            Committed = true;
            Save("committed");
        }

        public List<string> Rollback()
        {
            List<string> errors = new List<string>();
            for (int i = Entries.Count - 1; i >= 0; i--)
            {
                TxEntry e = Entries[i];
                try
                {
                    string dest = Resolve(e.Rel);
                    if (e.Existed)
                    {
                        string bk = Path.Combine(Dir, e.BackupFile);
                        if (!File.Exists(bk)) throw new ToolException("找不到备份文件：" + e.BackupFile);
                        EnsureParentDir(dest);
                        Fs.CopyVerify(bk, dest, null);
                    }
                    else if (File.Exists(dest))
                    {
                        File.Delete(dest);
                    }
                }
                catch (Exception ex)
                {
                    errors.Add(e.Rel + "：" + ex.Message);
                }
            }
            try { Volume.AssertStill(Root); }
            catch (Exception ex) { errors.Add(ex.Message); }
            RolledBack = true;
            Save(errors.Count == 0 ? "rolledback" : "rollback_failed");
            return errors;
        }

        // ------------------------------------------------------------------ 读取 / 恢复

        static Dictionary<string, string> ReadKeyValues(string file, out List<string> entryLines)
        {
            entryLines = new List<string>();
            Dictionary<string, string> map = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            if (!File.Exists(file)) return map;
            foreach (string raw in File.ReadAllLines(file, Encoding.UTF8))
            {
                string line = raw;
                if (line.Length == 0) continue;
                if (line.StartsWith("entry="))
                {
                    entryLines.Add(line.Substring(6));
                    continue;
                }
                int idx = line.IndexOf('=');
                if (idx <= 0) continue;
                map[line.Substring(0, idx)] = line.Substring(idx + 1);
            }
            return map;
        }

        static uint ParseUInt(string s)
        {
            uint v;
            if (uint.TryParse((s ?? "").Trim(), System.Globalization.NumberStyles.HexNumber,
                    System.Globalization.CultureInfo.InvariantCulture, out v)) return v;
            return 0;
        }

        static long ParseLong(string s)
        {
            long v;
            if (long.TryParse(s ?? "", out v)) return v;
            return 0;
        }

        static TxInfo ReadInfo(string dir)
        {
            string mf = Path.Combine(dir, "tx.txt");
            if (!File.Exists(mf)) return null;
            List<string> entryLines;
            Dictionary<string, string> kv = ReadKeyValues(mf, out entryLines);
            if (!kv.ContainsKey("state")) return null;
            TxInfo info = new TxInfo();
            info.Dir = dir;
            info.Purpose = kv.ContainsKey("purpose") ? kv["purpose"] : "";
            info.State = kv["state"];
            info.Created = kv.ContainsKey("created") ? kv["created"] : "";
            info.Root = kv.ContainsKey("root") ? kv["root"] : "";
            info.Serial = ParseUInt(kv.ContainsKey("serial") ? kv["serial"] : "");
            info.Format = kv.ContainsKey("format") ? kv["format"] : "";
            info.Total = ParseLong(kv.ContainsKey("total") ? kv["total"] : "");
            info.AllowFixed = kv.ContainsKey("allow_fixed") && kv["allow_fixed"] == "1";
            info.EntryCount = entryLines.Count;
            return info;
        }

        public static List<TxInfo> ListAll()
        {
            List<TxInfo> list = new List<TxInfo>();
            try
            {
                if (!Directory.Exists(TxRoot)) return list;
                List<string> dirs = new List<string>(Directory.GetDirectories(TxRoot));
                dirs.Sort(delegate (string a, string b) { return string.Compare(b, a, StringComparison.OrdinalIgnoreCase); });
                foreach (string d in dirs)
                {
                    TxInfo info = ReadInfo(d);
                    if (info != null) list.Add(info);
                }
            }
            catch { }
            return list;
        }

        public static bool Restore(string txDir, string cardRoot, out string message)
        {
            message = "";
            string mf = Path.Combine(txDir, "tx.txt");
            if (!File.Exists(mf)) throw new ToolException("备份清单不存在：" + mf);
            List<string> entryLines;
            Dictionary<string, string> kv = ReadKeyValues(mf, out entryLines);
            VolumeIdentity saved = new VolumeIdentity();
            saved.Root = kv.ContainsKey("root") ? kv["root"] : "";
            saved.Serial = ParseUInt(kv.ContainsKey("serial") ? kv["serial"] : "");
            saved.Format = kv.ContainsKey("format") ? kv["format"] : "";
            saved.Total = ParseLong(kv.ContainsKey("total") ? kv["total"] : "");
            saved.Removable = !kv.ContainsKey("removable") || kv["removable"] != "0";
            saved.AllowFixed = kv.ContainsKey("allow_fixed") && kv["allow_fixed"] == "1";
            VolumeIdentity cur = VolumeIdentity.Read(cardRoot, saved.AllowFixed);
            if (cur == null || !saved.Matches(cur))
                throw new ToolException("当前选择的 SD 卡不是这次备份时的同一张卡（卷序列号/格式/容量不一致），已拒绝恢复。");
            List<TxEntry> entries = new List<TxEntry>();
            foreach (string line in entryLines)
            {
                string[] p = line.Split(new char[] { '|' }, 5);
                if (p.Length < 5) continue;
                TxEntry e = new TxEntry();
                e.Existed = p[0] == "1";
                e.Size = ParseLong(p[1]);
                e.Sha = p[2];
                e.BackupFile = p[3];
                e.Rel = p[4];
                if (!IsWhitelisted(e.Rel)) throw new ToolException("备份清单包含不在白名单内的路径：" + e.Rel);
                entries.Add(e);
            }
            if (entries.Count == 0) { message = "这次备份没有文件改动，无需恢复。"; return true; }
            // 恢复前先自动备份当前内容，避免恢复操作本身不可逆
            CardTx safety = CardTx.Begin(cardRoot, "恢复前自动备份", saved.AllowFixed);
            try
            {
                foreach (TxEntry e in entries) safety.BackupFor(e.Rel);
                safety.Commit();
            }
            catch (Exception ex)
            {
                message = "恢复前自动备份失败，已停止：" + ex.Message;
                return false;
            }
            int restored = 0;
            for (int i = entries.Count - 1; i >= 0; i--)
            {
                TxEntry e = entries[i];
                string dest = Path.Combine(cardRoot, e.Rel.Replace('/', '\\'));
                try
                {
                    VolumeIdentity.Read(cardRoot, saved.AllowFixed).Matches(cur);
                    if (e.Existed)
                    {
                        string bk = Path.Combine(txDir, e.BackupFile);
                        if (!File.Exists(bk)) throw new ToolException("找不到备份文件：" + e.BackupFile);
                        EnsureParentDir(dest);
                        Fs.CopyVerify(bk, dest, null);
                        if (!Fs.EqualsHash(Fs.Sha256File(dest), e.Sha))
                            throw new ToolException("恢复后校验不一致：" + e.Rel);
                    }
                    else if (File.Exists(dest))
                    {
                        File.Delete(dest);
                    }
                    restored++;
                }
                catch (Exception ex)
                {
                    message = "恢复到第 " + (i + 1) + " 项失败（" + e.Rel + "）：" + ex.Message +
                        "\r\n已恢复 " + restored + " 项；恢复前内容已备份到：" + safety.Dir;
                    return false;
                }
            }
            message = "已恢复 " + restored + " 项到 SD 卡：" + cardRoot + "\r\n恢复前内容已备份到：" + safety.Dir;
            return true;
        }
    }
}
