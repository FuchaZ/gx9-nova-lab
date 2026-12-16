using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace NovaGx9
{
    /// <summary>
    /// C# port of gx9_setpolicy.py (hoangphi01/novax9, GPLv3).
    /// Read-only analysis of a camera ROM-BACKUP EEPROM dump, plus a disk-only
    /// candidate writer that flips the signature-policy word 0x0000 -> 0x0001.
    /// </summary>
    static class PolicyTool
    {
        public const uint PolicyFlash = 0x03f1801a;
        public const string PolicyArea = "FIX";
        public const uint FixBase = 0x03f00000;

        static readonly Dictionary<int, string> AreaCodes = new Dictionary<int, string>
        {
            { 0x10, "UPDATE" }, { 0x20, "FIX ADJUST" }, { 0x21, "ADJUST" }, { 0x22, "FIX" }, { 0x40, "UNKNOWN" }
        };

        static readonly Dictionary<string, uint> AreaBase = new Dictionary<string, uint>
        {
            { "UPDATE", 0x03ea0000 }, { "FIX", 0x03f00000 }, { "FIX ADJUST", 0x03f00000 }, { "ADJUST", 0x03ee0000 }
        };

        static readonly Regex RowRe = new Regex(@"^H([0-9A-Fa-f]{1,4})\s+((?:[0-9A-Fa-f]{4},){1,16})\s*$", RegexOptions.Compiled);
        static readonly Regex WordRe = new Regex(@"[0-9A-Fa-f]{4}", RegexOptions.Compiled);

        public class Row
        {
            public int Index;
            public List<int> Words = new List<int>();
        }

        public class Dump
        {
            public string Path;
            public byte[] Raw;
            public string Text;
            public int AreaCode = -1;
            public string AreaName = "?";
            public string Type = "?";
            public int Start;
            public int Size = -1;
            public Dictionary<int, int> Words = new Dictionary<int, int>();
            public List<Row> Rows = new List<Row>();
            public bool StructuralOk = true;
            public List<string> Notes = new List<string>();

            public Dump(string path)
            {
                Path = path;
                Raw = File.ReadAllBytes(path);
                Text = Encoding.UTF8.GetString(ReplaceInvalidUtf8(Raw));
                Parse();
            }

            public Dump(byte[] raw, string label)
            {
                Path = label;
                Raw = raw;
                Text = Encoding.UTF8.GetString(ReplaceInvalidUtf8(raw));
                Parse();
            }

            static byte[] ReplaceInvalidUtf8(byte[] raw)
            {
                // Python opens with errors="replace"; the file is ASCII anyway.
                return raw;
            }

            void Parse()
            {
                string[] lines = Text.Replace("\r\n", "\n").Replace('\r', '\n').Split('\n');
                foreach (string ln in lines)
                {
                    string s = ln.Trim();
                    if (s.StartsWith("#"))
                    {
                        Match m = Regex.Match(s, @"#@1:([0-9A-Fa-f]{2}).*AREA\s*:\s*([A-Z ]+)");
                        if (m.Success)
                        {
                            AreaCode = Convert.ToInt32(m.Groups[1].Value, 16);
                            string name;
                            if (AreaCodes.TryGetValue(AreaCode, out name)) AreaName = name;
                            else AreaName = m.Groups[2].Value.Trim();
                        }
                        m = Regex.Match(s, @"#@2:.*TYPE\s*:\s*(\w+)");
                        if (m.Success) Type = m.Groups[1].Value;
                        m = Regex.Match(s, @"#@3:.*START ADDRESS\s*:\s*0x([0-9A-Fa-f]+)");
                        if (m.Success) Start = int.Parse(m.Groups[1].Value, NumberStyles.HexNumber);
                        m = Regex.Match(s, @"#@4:.*DATA\s+SIZE\s*:\s*0x([0-9A-Fa-f]+)");
                        if (m.Success) Size = int.Parse(m.Groups[1].Value, NumberStyles.HexNumber);
                        continue;
                    }
                    Match rm = RowRe.Match(ln.Trim());
                    if (rm.Success)
                    {
                        int rowIndex = int.Parse(rm.Groups[1].Value, NumberStyles.HexNumber);
                        Row row = new Row();
                        row.Index = rowIndex;
                        MatchCollection words = WordRe.Matches(rm.Groups[2].Value);
                        for (int c = 0; c < words.Count; c++)
                        {
                            int w = int.Parse(words[c].Value, NumberStyles.HexNumber);
                            row.Words.Add(w);
                            Words[rowIndex * 16 + c] = w;
                        }
                        Rows.Add(row);
                    }
                }
                if (Rows.Count == 0)
                {
                    StructuralOk = false;
                    Notes.Add("未找到 H<row> 格式的数据行，已改用连续 token 扫描（文件格式与预期不同）");
                    List<int> flat = new List<int>();
                    foreach (string ln in lines)
                    {
                        if (ln.Trim().StartsWith("#")) continue;
                        if (ln.Trim().StartsWith("L")) continue;
                        foreach (Match m in WordRe.Matches(ln))
                        {
                            flat.Add(int.Parse(m.Value, NumberStyles.HexNumber));
                        }
                    }
                    for (int i = 0; i < flat.Count; i++)
                    {
                        Words[Start + i] = flat[i];
                    }
                }
                if (Size >= 0 && Words.Count != Size)
                {
                    Notes.Add(string.Format(CultureInfo.InvariantCulture, "解析字数 {0} != 文件声明 DATA SIZE {1}", Words.Count, Size));
                }
            }

            public uint FlashBase
            {
                get
                {
                    uint b;
                    return AreaBase.TryGetValue(AreaName, out b) ? b : 0;
                }
            }

            public bool HasBase { get { return AreaBase.ContainsKey(AreaName); } }

            public int? MinIndex()
            {
                if (Words.Count == 0) return null;
                int min = int.MaxValue;
                foreach (int k in Words.Keys) if (k < min) min = k;
                return min;
            }

            public int? MaxIndex()
            {
                if (Words.Count == 0) return null;
                int max = int.MinValue;
                foreach (int k in Words.Keys) if (k > max) max = k;
                return max;
            }

            /// <summary>Returns wide-index + byte-selector, or null when the address is not covered.</summary>
            public int[] Covers(uint flashAddr)
            {
                if (!HasBase) return null;
                long off = (long)flashAddr - FlashBase;
                if (off < 0) return null;
                int widx = (int)(off >> 1);
                if (!Words.ContainsKey(widx)) return null;
                return new int[] { widx, (int)(off & 1) };
            }

            public int? ByteValue(uint flashAddr)
            {
                int[] hit = Covers(flashAddr);
                if (hit == null) return null;
                int w = Words[hit[0]];
                return hit[1] == 0 ? (w & 0xFF) : ((w >> 8) & 0xFF);
            }

            public int? PolicyWord()
            {
                int[] hit = Covers(PolicyFlash);
                if (hit == null) return null;
                return Words[hit[0]];
            }

            public string Summary()
            {
                StringBuilder sb = new StringBuilder();
                sb.AppendLine("文件：" + Path);
                sb.AppendLine("区域：" + AreaName + (AreaCode >= 0 ? string.Format("（代码 0x{0:x2}）", AreaCode) : ""));
                sb.AppendLine("类型：" + Type);
                if (Size >= 0)
                {
                    sb.AppendLine(string.Format("起始 / 大小：0x{0:x} / 0x{1:x} 字（声明）", Start, Size));
                }
                else
                {
                    sb.AppendLine(string.Format("起始：0x{0:x} 字", Start));
                }
                sb.AppendLine(string.Format("解析字数：{0}（= {1} 字节）", Words.Count, Words.Count * 2));
                return sb.ToString().TrimEnd();
            }

            public bool IsDense()
            {
                int? lo = MinIndex();
                int? hi = MaxIndex();
                if (lo == null || hi == null) return false;
                return (hi.Value - lo.Value + 1) == Words.Count;
            }

            public bool VerifyOk()
            {
                return StructuralOk && !NotesContains("!=");
            }

            public bool NotesContains(string token)
            {
                foreach (string n in Notes) if (n.Contains(token)) return true;
                return false;
            }
        }

        public class LocateResult
        {
            public bool Found;
            public string File;
            public string Area;
            public int WordIndex;
            public int WordValue;
            public int PolicyByte;
            public string Verdict = "";
            public List<string> Lines = new List<string>();
        }

        public static LocateResult Locate(string path)
        {
            Dump d = new Dump(path);
            LocateResult r = new LocateResult();
            r.File = path;
            int[] hit = d.Covers(PolicyFlash);
            if (hit != null)
            {
                r.Found = true;
                r.Area = d.AreaName;
                r.WordIndex = hit[0];
                r.WordValue = d.Words[hit[0]];
                r.PolicyByte = d.ByteValue(PolicyFlash).Value;
                r.Lines.Add("在 " + Path.GetFileName(path) + " 中找到 policy word");
                r.Lines.Add(string.Format("区域：{0}", d.AreaName));
                r.Lines.Add(string.Format("word 索引：0x{0:x}（值 0x{1:x4}）", r.WordIndex, r.WordValue));
                r.Lines.Add(string.Format("policy 字节：0x{0:x2} {1}", r.PolicyByte,
                    r.PolicyByte == 0 ? "（原厂，强制 ECDSA 签名）" :
                    (r.PolicyByte == 1 ? "（1 = 接受未签名固件）" : "（异常值）")));
                r.Verdict = "已定位 policy word。";
            }
            else
            {
                r.Lines.Add("没有在 " + Path.GetFileName(path) + " 中找到 policy word。");
                if (d.HasBase && d.MaxIndex() != null)
                {
                    uint end = d.FlashBase + (uint)(d.MaxIndex().Value * 2 + 2);
                    if (PolicyFlash >= end && (d.AreaName == "FIX" || d.AreaName == "FIX ADJUST"))
                    {
                        r.Lines.Add(string.Format("{0} 只覆盖到 0x{1:x8}，policy 0x{2:x8} 在它之后 0x{3:x} 字节处，未被覆盖。",
                            d.AreaName, end, PolicyFlash, PolicyFlash - end));
                    }
                }
                r.Verdict = "policy word 不在这些备份文件覆盖范围内，无法通过它们修改。请检查 GX9F.TXT 的 DATA SIZE（按「字」计）是否小于 0xc00e。";
            }
            return r;
        }

        public class VerifyResult
        {
            public bool Ok;
            public List<string> Lines = new List<string>();
        }

        public static VerifyResult Verify(string path)
        {
            Dump d = new Dump(path);
            VerifyResult r = new VerifyResult();
            r.Ok = d.VerifyOk();
            r.Lines.Add("文件：" + path);
            r.Lines.Add(string.Format("结构：{0}", d.Rows.Count > 0
                ? ("H<row> 格式，共 " + d.Rows.Count + " 行")
                : "非标准（连续扫描）"));
            r.Lines.Add(string.Format("解析字数：{0}{1}", d.Words.Count, d.Size >= 0 ? ("，声明 " + d.Size) : ""));
            r.Lines.Add("索引连续：" + (d.IsDense() ? "是" : "否（有空洞）"));
            foreach (string n in d.Notes) r.Lines.Add("提示：" + n);
            r.Lines.Add("此文件类型没有校验和，完整性只依赖结构。");
            r.Lines.Add("校验结果：" + (r.Ok ? "通过" : "需要检查（见上方提示）"));
            return r;
        }

        public class EmitResult
        {
            public int WordIndex;
            public int OldValue;
            public int Row;
            public int Col;
            public int ChangedBytes;
            public string OutputPath;
            public List<string> Lines = new List<string>();
        }

        /// <summary>
        /// Flip the policy word in a copy of the dump. Only edits the 4 ASCII characters of the
        /// one token, preserving CRLF and every other byte, then re-parses and re-checks.
        /// </summary>
        public static EmitResult EmitEdited(string src, string dst)
        {
            Dump d = new Dump(src);
            int[] hit = d.Covers(PolicyFlash);
            if (hit == null)
            {
                throw new ToolException(
                    "无法生成解锁版：policy word 不在这份文件的区域范围内。\r\n" +
                    "请确认 GX9F.TXT 是相机完整导出的 FIX 区域备份（DATA SIZE 至少 0xc00e 字）。");
            }
            int widx = hit[0];
            int oldValue = d.Words[widx];
            int row = widx / 16;
            int col = widx % 16;
            byte[] raw = d.Raw;
            byte[] tag3 = Encoding.ASCII.GetBytes(string.Format("H{0:x3} ", row));
            byte[] tag4 = Encoding.ASCII.GetBytes(string.Format("H{0:x4} ", row));
            int basePos = -1;
            int usedLen = 0;
            foreach (byte[] tag in new byte[][] { tag3, tag4 })
            {
                if (StartsWith(raw, tag))
                {
                    basePos = 0;
                    usedLen = tag.Length;
                    break;
                }
                int k = IndexOf(raw, Concat(Encoding.ASCII.GetBytes("\n"), tag));
                if (k >= 0)
                {
                    basePos = k + 1;
                    usedLen = tag.Length;
                    break;
                }
            }
            if (basePos < 0)
            {
                throw new ToolException(string.Format(
                    "无法生成解锁版：在文件中找不到 word 0x{0:x} 所在的数据行（第 {1:x} 行）。", widx, row));
            }
            int tokPos = basePos + usedLen + col * 5;
            if (tokPos + 4 > raw.Length)
            {
                throw new ToolException("无法生成解锁版：计算出的 token 位置超出文件范围。");
            }
            string token = Encoding.ASCII.GetString(raw, tokPos, 4);
            if (!Regex.IsMatch(token, "^[0-9A-Fa-f]{4}$"))
            {
                throw new ToolException(string.Format(
                    "无法生成解锁版：计算位置 0x{0:x} 处的 token 是 \"{1}\"，不是 4 位十六进制数，已中止。", tokPos, token));
            }
            int tokenValue = int.Parse(token, NumberStyles.HexNumber);
            if (tokenValue != oldValue)
            {
                throw new ToolException(string.Format(
                    "无法生成解锁版：token \"{0}\"（0x{1:x4}）与解析出的字 0x{2:x4} 不一致，文件布局可能异常，已中止。",
                    token, tokenValue, oldValue));
            }
            byte[] edited = new byte[raw.Length];
            Array.Copy(raw, edited, raw.Length);
            byte[] replace = Encoding.ASCII.GetBytes("0001");
            Array.Copy(replace, 0, edited, tokPos, 4);

            int changed = 0;
            for (int i = 0; i < raw.Length; i++) if (raw[i] != edited[i]) changed++;
            File.WriteAllBytes(dst, edited);

            Dump check = new Dump(dst);
            int? newPolicy = check.ByteValue(PolicyFlash);
            if (edited.Length != raw.Length) throw new ToolException("内部错误：生成长度发生变化。");
            if (newPolicy != 1) throw new ToolException("内部错误：修改后 policy 不是 0x0001。");
            if (changed > 4) throw new ToolException(string.Format("内部错误：改动字节过多（{0}）。", changed));

            EmitResult r = new EmitResult();
            r.WordIndex = widx;
            r.OldValue = oldValue;
            r.Row = row;
            r.Col = col;
            r.ChangedBytes = changed;
            r.OutputPath = dst;
            r.Lines.Add(string.Format("policy word[0x{0:x}]（第 H{1:03x} 行，第 {2} 列）：0x{3:x4} → 0x0001", widx, row, col, oldValue));
            r.Lines.Add(string.Format("已生成：{0}（只改了 {1} 个字节，CRLF 和其他字节全部保留）", dst, changed));
            r.Lines.Add("重新读取：policy = 0x0001（接受未签名固件）");
            return r;
        }

        static bool StartsWith(byte[] data, byte[] prefix)
        {
            if (data.Length < prefix.Length) return false;
            for (int i = 0; i < prefix.Length; i++) if (data[i] != prefix[i]) return false;
            return true;
        }

        static byte[] Concat(byte[] a, byte[] b)
        {
            byte[] r = new byte[a.Length + b.Length];
            Array.Copy(a, r, a.Length);
            Array.Copy(b, 0, r, a.Length, b.Length);
            return r;
        }

        static int IndexOf(byte[] haystack, byte[] needle)
        {
            for (int i = 0; i <= haystack.Length - needle.Length; i++)
            {
                bool ok = true;
                for (int j = 0; j < needle.Length; j++)
                {
                    if (haystack[i + j] != needle[j]) { ok = false; break; }
                }
                if (ok) return i;
            }
            return -1;
        }

        /// <summary>Build the synthetic FIX dump used by the upstream script's self-test.</summary>
        public static byte[] BuildSyntheticFixDump()
        {
            int nwords = 0x10000;
            int[] words = new int[nwords];
            for (int i = 0; i < nwords; i++) words[i] = i & 0xFFFF;
            words[0xc00d] = 0x0000;
            StringBuilder sb = new StringBuilder();
            sb.Append("###### EEPROM DATA INFORMATION ######\r\n");
            sb.Append("#@1:22     : AREA          : FIX ONLY \r\n");
            sb.Append("#@2:00     : TYPE          : ROM \r\n");
            sb.Append("#@3:0000   : START ADDRESS : 0x0000h \r\n");
            sb.Append(string.Format("#@4:{0:x5}  : DATA  SIZE    : 0x{0:x5}h \r\n", nwords));
            sb.Append("#####################################\r\n");
            sb.Append("     ");
            for (int i = 0; i < 16; i++) sb.Append(string.Format("L{0:x}  ", i));
            sb.Append("\r\n");
            for (int row = 0; row < nwords / 16; row++)
            {
                sb.Append(string.Format("H{0:x3} ", row));
                for (int c = 0; c < 16; c++) sb.Append(string.Format("{0:x4},", words[row * 16 + c]));
                sb.Append("\r\n");
            }
            return Encoding.ASCII.GetBytes(sb.ToString());
        }
    }
}
