using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;

namespace NovaGx9
{
    /// <summary>卡上 LUTS\ 下已写入的一条 .cube 记录（用于完成页/报告）。</summary>
    class LutRecord
    {
        public string Name;       // 源文件名
        public int Slot;
        public string Title;      // 写入 .cube TITLE 的机内名称
        public string OutputPath; // 卡上路径
        public string Sha;
        public long Size;
    }

    class CubeInfo
    {
        public int Size;
        public int Rows;
        public string Title = "";
    }

    /// <summary>
    /// NOVA GX9 v15.2 固件直接读取 A:\LUTS\*.cube / *.CUB：
    /// 任意文件名（最长 55 字节、不以 '.' 开头）、最多 64 个、按名称排序（忽略大小写）；
    /// 显示名取 TITLE "..."（UTF-8，最多 25 字节），没有 TITLE 时用文件名，纯数字文件名显示 MY LUT n。
    /// 这里负责读取/校验 .cube，并在写入 SD 卡的副本里写入/替换 TITLE 行（其余字节保持不变）。
    /// </summary>
    static class CubeFile
    {
        public const int TitleMaxBytes = 25;
        public const int MaxNameBytes = 55;
        public const int MaxLuts = 64;

        /// <summary>完整校验收货一个 .cube：有 LUT_3D_SIZE（2..65）、不含 1D shaper、数据行数 = N³。</summary>
        public static CubeInfo Read(string path)
        {
            CubeInfo info = new CubeInfo();
            int? size = null;
            int rows = 0;
            string title = "";
            using (StreamReader sr = new StreamReader(path, Encoding.UTF8, true))
            {
                string raw;
                while ((raw = sr.ReadLine()) != null)
                {
                    string s = raw.TrimStart('\uFEFF').Trim();
                    if (s.Length == 0 || s.StartsWith("#")) continue;
                    string[] parts = s.Split(new char[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries);
                    if (parts.Length == 0) continue;
                    string key = parts[0].ToUpperInvariant();
                    if (key == "TITLE")
                    {
                        title = s.Length > 5 ? s.Substring(5).Trim().Trim('"') : "";
                        continue;
                    }
                    if (key == "LUT_3D_SIZE")
                    {
                        int v;
                        if (parts.Length > 1 && int.TryParse(parts[1], NumberStyles.Integer, CultureInfo.InvariantCulture, out v))
                            size = v;
                        continue;
                    }
                    if (key == "LUT_1D_SIZE")
                    {
                        throw new ToolException(Path.GetFileName(path) +
                            "：这是带 1D shaper 的 LUT（含 LUT_1D_SIZE），相机不支持。请用 Resolve 等工具导出为纯 3D .cube。");
                    }
                    if (key == "DOMAIN_MIN" || key == "DOMAIN_MAX" ||
                        key == "LUT_3D_INPUT_RANGE" || key == "LUT_1D_INPUT_RANGE") continue;
                    double a, b, c;
                    if (parts.Length >= 3 && TryNum(parts[0], out a) && TryNum(parts[1], out b) && TryNum(parts[2], out c))
                        rows++;
                }
            }
            string fileName = Path.GetFileName(path);
            if (size == null) throw new ToolException(fileName + "：文件里没有 LUT_3D_SIZE，不是有效的 3D LUT。");
            if (size.Value < 2 || size.Value > 65)
                throw new ToolException(fileName + "：LUT_3D_SIZE=" + size.Value + "，超出 2..65 的范围。");
            int expected = size.Value * size.Value * size.Value;
            if (rows != expected)
            {
                throw new ToolException(string.Format(CultureInfo.InvariantCulture,
                    "{0}：读到 {1} 行数据，但 {2}³ 应该是 {3} 行。文件可能被截断或格式不对。",
                    fileName, rows, size.Value, expected));
            }
            info.Size = size.Value;
            info.Rows = rows;
            info.Title = title ?? "";
            return info;
        }

        static bool TryNum(string s, out double v)
        {
            return double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out v);
        }

        /// <summary>去掉标题里的控制字符与双引号，避免破坏 TITLE "..." 行。</summary>
        public static string CleanTitle(string title)
        {
            string s = title ?? "";
            StringBuilder sb = new StringBuilder();
            foreach (char ch in s)
            {
                if (ch < 0x20 || ch == 0x7F || ch == '"') continue;
                if (ch == '\u2028' || ch == '\u2029') continue;
                sb.Append(ch);
            }
            return sb.ToString().Trim();
        }

        public static byte[] TruncateUtf8(string text, int limit)
        {
            byte[] b = Encoding.UTF8.GetBytes(text ?? "");
            if (b.Length <= limit) return b;
            int len = limit;
            UTF8Encoding strict = new UTF8Encoding(false, true);
            while (len > 0)
            {
                try { strict.GetString(b, 0, len); break; }
                catch (DecoderFallbackException) { len--; }
            }
            byte[] r = new byte[len];
            Array.Copy(b, r, len);
            return r;
        }

        /// <summary>WithTitle 实际写入文件的机内名称（清洗 + 25 字节 UTF-8 截断后）。</summary>
        public static string ExpectedTitle(string title)
        {
            byte[] tb = TruncateUtf8(CleanTitle(title), TitleMaxBytes);
            if (tb.Length == 0) tb = TruncateUtf8("LUT", TitleMaxBytes);
            return Encoding.UTF8.GetString(tb);
        }

        static string FirstToken(string line)
        {
            int sp = line.IndexOfAny(new char[] { ' ', '\t' });
            return sp < 0 ? line : line.Substring(0, sp);
        }

        static bool IsHeaderKey(string token)
        {
            switch (token)
            {
                case "LUT_3D_SIZE":
                case "DOMAIN_MIN":
                case "DOMAIN_MAX":
                case "LUT_3D_INPUT_RANGE":
                case "LUT_1D_INPUT_RANGE":
                    return true;
                default:
                    return false;
            }
        }

        /// <summary>
        /// 生成写入 SD 卡的 .cube 副本：在文件最前面写入 TITLE "机内名称"，
        /// 移除原头部里已有的 TITLE 行与 UTF-8 BOM；其余字节（注释、参数、数据行）原样保留。
        /// </summary>
        public static byte[] WithTitle(byte[] src, string title)
        {
            if (src == null || src.Length == 0) throw new ToolException("LUT 文件是空的。");
            byte[] titleLine = Encoding.UTF8.GetBytes("TITLE \"" + ExpectedTitle(title) + "\"");

            int start = 0;
            if (src.Length >= 3 && src[0] == 0xEF && src[1] == 0xBB && src[2] == 0xBF) start = 3;

            List<int[]> titleRanges = new List<int[]>();
            int pos = start;
            while (pos < src.Length)
            {
                int lineEnd = pos;
                while (lineEnd < src.Length && src[lineEnd] != (byte)'\r' && src[lineEnd] != (byte)'\n') lineEnd++;
                int next = lineEnd;
                if (next < src.Length && src[next] == (byte)'\r') next++;
                if (next < src.Length && src[next] == (byte)'\n') next++;

                string line = Encoding.UTF8.GetString(src, pos, lineEnd - pos).Trim().TrimStart('\uFEFF');
                if (line.Length > 0 && line[0] != '#')
                {
                    string token = FirstToken(line).ToUpperInvariant();
                    if (token == "TITLE")
                    {
                        titleRanges.Add(new int[] { pos, next });
                        pos = next;
                        continue;
                    }
                    if (IsHeaderKey(token))
                    {
                        pos = next;
                        continue;
                    }
                    // 数据行开始：头部结束
                    break;
                }
                pos = next;
            }

            using (MemoryStream ms = new MemoryStream())
            {
                ms.Write(titleLine, 0, titleLine.Length);
                ms.WriteByte((byte)'\n');
                int cursor = start;
                foreach (int[] rg in titleRanges)
                {
                    if (rg[1] <= cursor) continue;
                    if (rg[0] > cursor) ms.Write(src, cursor, rg[0] - cursor);
                    cursor = rg[1];
                }
                if (cursor < src.Length) ms.Write(src, cursor, src.Length - cursor);
                return ms.ToArray();
            }
        }

        /// <summary>扩展名是否为固件支持的 .cube 或 .CUB（忽略大小写；注意 .CUB 少一个 e）。</summary>
        public static bool HasCubeExt(string name)
        {
            if (string.IsNullOrEmpty(name)) return false;
            int dot = name.LastIndexOf('.');
            if (dot <= 0) return false;
            string ext = name.Substring(dot);
            return string.Equals(ext, ".cube", StringComparison.OrdinalIgnoreCase) ||
                   string.Equals(ext, ".CUB", StringComparison.OrdinalIgnoreCase);
        }

        /// <summary>卡上 LUTS\ 下 .cube / .CUB 文件名是否会被固件收录（任意名称、最长 55 字节、非隐藏）。</summary>
        public static bool IsValidCardName(string name)
        {
            if (string.IsNullOrEmpty(name)) return false;
            if (name[0] == '.') return false;
            int bytes = Encoding.UTF8.GetByteCount(name);
            if (bytes < 5 || bytes > MaxNameBytes) return false;
            for (int i = 0; i < name.Length; i++)
            {
                char ch = name[i];
                if (ch < 0x20 || ch == '/' || ch == '\\' || ch == ':') return false;
            }
            return HasCubeExt(name);
        }

        public static bool IsCubeOrS5l(string name)
        {
            if (string.IsNullOrEmpty(name)) return false;
            return HasCubeExt(name) || name.EndsWith(".s5l", StringComparison.OrdinalIgnoreCase);
        }
    }
}
