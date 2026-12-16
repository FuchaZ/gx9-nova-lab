using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace NovaGx9
{
    /// <summary>
    /// C# port of bake_s5l_gx9.py (gx9-nova-lab, AGPL-3.0): converts a 3D .cube into the
    /// S5L1 container the GX9 reads (64 B header + 0xBEEF block + 17^3 Direct-YCbCr table).
    /// The math mirrors the Python script (double precision, same sampling / delta rule).
    /// </summary>
    static class LutBaker
    {
        public const uint S5LMagic = 0x314C3553; // "S5L1"
        public const int S5LVersion = 1;
        public const int FlagBeef9 = 0x01;
        public const int FlagYcbcr17 = 0x02;
        public const int FlagYcbcr33 = 0x04;
        public const int HeaderSize = 64;
        public const int BeefSize = 2944;
        public const int BodyOffset = HeaderSize + BeefSize;
        public const int Grid17 = 17;
        public const int Grid33 = 33;
        public const int Size17 = HeaderSize + BeefSize + Grid17 * Grid17 * Grid17 * 4;
        public const int Size33 = HeaderSize + BeefSize + Grid33 * Grid33 * Grid33 * 4;

        public static readonly string[] StyleTags = new string[]
        {
            "", "VLOG", "STD", "NAT", "VIVD", "LCLASN", "FLAT", "LAND", "PORT",
            "MONO", "LMONO", "LMONOD", "LMONOS", "CNED2", "CNEV2", "709L", "2100HLG"
        };

        public class Cube
        {
            public int Size;
            public List<double[]> Rows = new List<double[]>();
            public double[] DomainMin = new double[] { 0, 0, 0 };
            public double[] DomainMax = new double[] { 1, 1, 1 };
            public string Title;
            public int PhotoStyle;
        }

        public static string StyleName(int style)
        {
            if (style >= 0 && style < StyleTags.Length)
            {
                string t = StyleTags[style];
                return t.Length == 0 ? "none" : t.ToLowerInvariant();
            }
            return style.ToString(CultureInfo.InvariantCulture);
        }

        public static int StyleFromToken(string token)
        {
            string t = (token ?? "").Trim().ToUpperInvariant();
            switch (t)
            {
                case "V-LOG": t = "VLOG"; break;
                case "V_LOG": t = "VLOG"; break;
                case "STANDARD": t = "STD"; break;
                case "NATURAL": t = "NAT"; break;
                case "VIVID": t = "VIVD"; break;
                case "SCENERY": t = "LAND"; break;
                case "LANDSCAPE": t = "LAND"; break;
                case "PORTRAIT": t = "PORT"; break;
                case "LIKE709": t = "709L"; break;
                case "HLG": t = "2100HLG"; break;
                case "2100HLGF": t = "2100HLG"; break;
            }
            for (int i = 0; i < StyleTags.Length; i++)
            {
                if (StyleTags[i] == t) return i;
            }
            return 0;
        }

        public static int ReadPhotoStyle(string cubePath)
        {
            try
            {
                using (StreamReader sr = new StreamReader(cubePath, Encoding.UTF8, true))
                {
                    string raw;
                    while ((raw = sr.ReadLine()) != null)
                    {
                        string s = raw.TrimStart('\uFEFF').Trim();
                        if (s.Length == 0) continue;
                        char c = s[0];
                        if ("0123456789.-+".IndexOf(c) >= 0) break;
                        Match m = Regex.Match(s, @"#\s*LUMIXPHOTOSTYLE\s+(\S+)", RegexOptions.IgnoreCase);
                        if (m.Success) return StyleFromToken(m.Groups[1].Value);
                    }
                }
            }
            catch (IOException) { }
            return 0;
        }

        public static byte[] TruncateUtf8(string text, int limit)
        {
            byte[] b = Encoding.UTF8.GetBytes(text ?? "");
            if (b.Length <= limit) return b;
            int len = limit;
            while (len > 0)
            {
                try
                {
                    new UTF8Encoding(false, true).GetString(b, 0, len);
                    break;
                }
                catch (DecoderFallbackException)
                {
                    len--;
                }
            }
            byte[] r = new byte[len];
            Array.Copy(b, r, len);
            return r;
        }

        public static Cube ReadCube(string path)
        {
            Cube cube = new Cube();
            cube.Title = Path.GetFileNameWithoutExtension(path);
            int? size = null;
            double[] dmin = new double[] { 0, 0, 0 };
            double[] dmax = new double[] { 1, 1, 1 };
            string[] lines = File.ReadAllLines(path, Encoding.UTF8);
            foreach (string raw in lines)
            {
                string s = raw.Trim();
                if (s.Length == 0 || s.StartsWith("#")) continue;
                string[] parts = s.Split(new char[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length == 0) continue;
                string key = parts[0].ToUpperInvariant();
                if (key == "TITLE")
                {
                    cube.Title = s.Length > 5 ? s.Substring(5).Trim().Trim('"') : "";
                    continue;
                }
                if (key == "LUT_3D_SIZE")
                {
                    int v;
                    if (parts.Length > 1 && int.TryParse(parts[1], NumberStyles.Integer, CultureInfo.InvariantCulture, out v))
                    {
                        size = v;
                    }
                    continue;
                }
                if (key == "LUT_1D_SIZE")
                {
                    throw new ToolException(Path.GetFileName(path) + "：这是带 1D shaper 的 LUT，相机不支持。请用 Resolve 等工具导出为纯 3D .cube。");
                }
                if (key == "DOMAIN_MIN")
                {
                    dmin = Parse3(parts, dmin);
                    continue;
                }
                if (key == "DOMAIN_MAX")
                {
                    dmax = Parse3(parts, dmax);
                    continue;
                }
                if (key == "LUT_3D_INPUT_RANGE")
                {
                    if (parts.Length >= 3)
                    {
                        double lo = ParseD(parts[1]);
                        double hi = ParseD(parts[2]);
                        dmin = new double[] { lo, lo, lo };
                        dmax = new double[] { hi, hi, hi };
                    }
                    continue;
                }
                if (key == "LUT_1D_INPUT_RANGE") continue;
                double r, g, b;
                if (parts.Length >= 3 && TryD(parts[0], out r) && TryD(parts[1], out g) && TryD(parts[2], out b))
                {
                    cube.Rows.Add(new double[] { r, g, b });
                }
            }
            if (size == null) throw new ToolException(Path.GetFileName(path) + "：文件里没有 LUT_3D_SIZE，不是有效的 3D LUT。");
            if (size.Value < 2 || size.Value > 65) throw new ToolException(Path.GetFileName(path) + "：LUT_3D_SIZE=" + size.Value + "，超出 2..65 的范围。");
            int expected = size.Value * size.Value * size.Value;
            if (cube.Rows.Count != expected)
            {
                throw new ToolException(string.Format(CultureInfo.InvariantCulture,
                    "{0}：读到 {1} 行数据，但 {2}³ 应该是 {3} 行。文件可能被截断或格式不对。",
                    Path.GetFileName(path), cube.Rows.Count, size.Value, expected));
            }
            cube.Size = size.Value;
            cube.DomainMin = dmin;
            cube.DomainMax = dmax;
            cube.PhotoStyle = ReadPhotoStyle(path);
            return cube;
        }

        static double[] Parse3(string[] parts, double[] fallback)
        {
            if (parts.Length < 4) return fallback;
            double a, b, c;
            if (!TryD(parts[1], out a) || !TryD(parts[2], out b) || !TryD(parts[3], out c)) return fallback;
            return new double[] { a, b, c };
        }

        static bool TryD(string s, out double v)
        {
            return double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out v);
        }

        static double ParseD(string s)
        {
            double v;
            return TryD(s, out v) ? v : 0;
        }

        static void SamplePos(double v, double dmin, double dmax, int size, out int idx, out double frac)
        {
            double x = (v - dmin) / (dmax - dmin);
            if (x < 0) x = 0;
            if (x > 1) x = 1;
            x *= (size - 1);
            int i = (int)x; // truncation, like Python int()
            if (i >= size - 1)
            {
                idx = size - 2;
                frac = 1.0;
                return;
            }
            idx = i;
            frac = x - i;
        }

        static double[] At(Cube cube, int i, int j, int k)
        {
            return cube.Rows[(k * cube.Size + j) * cube.Size + i];
        }

        static double[] SampleCube(Cube cube, double r, double g, double b)
        {
            int ri, gi, bi;
            double rf, gf, bf;
            SamplePos(r, cube.DomainMin[0], cube.DomainMax[0], cube.Size, out ri, out rf);
            SamplePos(g, cube.DomainMin[1], cube.DomainMax[1], cube.Size, out gi, out gf);
            SamplePos(b, cube.DomainMin[2], cube.DomainMax[2], cube.Size, out bi, out bf);
            double[] o = new double[3];
            for (int c = 0; c < 3; c++)
            {
                double c000 = At(cube, ri, gi, bi)[c];
                double c100 = At(cube, ri + 1, gi, bi)[c];
                double c010 = At(cube, ri, gi + 1, bi)[c];
                double c110 = At(cube, ri + 1, gi + 1, bi)[c];
                double c001 = At(cube, ri, gi, bi + 1)[c];
                double c101 = At(cube, ri + 1, gi, bi + 1)[c];
                double c011 = At(cube, ri, gi + 1, bi + 1)[c];
                double c111 = At(cube, ri + 1, gi + 1, bi + 1)[c];
                double c00 = c000 + (c100 - c000) * rf;
                double c01 = c010 + (c110 - c010) * rf;
                double c10 = c001 + (c101 - c001) * rf;
                double c11 = c011 + (c111 - c011) * rf;
                double c0 = c00 + (c01 - c00) * gf;
                double c1 = c10 + (c11 - c10) * gf;
                o[c] = c0 + (c1 - c0) * bf;
            }
            return o;
        }

        static double[] YccToRgbUnclipped(double y, double cb, double cr)
        {
            cb -= 128.0;
            cr -= 128.0;
            return new double[]
            {
                y + 1.402 * cr,
                y - 0.344136 * cb - 0.714136 * cr,
                y + 1.772 * cb
            };
        }

        static double[] RgbToYcc(double r, double g, double b)
        {
            double y = 0.299 * r + 0.587 * g + 0.114 * b;
            double cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b;
            double cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b;
            return new double[] { Clamp(y), Clamp(cb), Clamp(cr) };
        }

        static double Clamp(double v)
        {
            return v < 0 ? 0 : (v > 255 ? 255 : v);
        }

        static int U8(double v)
        {
            int x = (int)Math.Floor(v + 0.5);
            if (x < 0) return 0;
            if (x > 255) return 255;
            return x;
        }

        static byte[] BakeTable(int n, Cube cube)
        {
            int step = n == 17 ? 16 : 8;
            byte[] output = new byte[n * n * n * 4];
            int o = 0;
            for (int crI = 0; crI < n; crI++)
            {
                double cr = Math.Min(crI * step, 255);
                for (int cbI = 0; cbI < n; cbI++)
                {
                    double cb = Math.Min(cbI * step, 255);
                    for (int yI = 0; yI < n; yI++)
                    {
                        double y = Math.Min(yI * step, 255);
                        double[] rgb = YccToRgbUnclipped(y, cb, cr);
                        double[] rgbc = new double[3];
                        for (int c = 0; c < 3; c++) rgbc[c] = Clamp(rgb[c]);
                        double[] sampled = SampleCube(cube, rgbc[0] / 255.0, rgbc[1] / 255.0, rgbc[2] / 255.0);
                        double[] outRgb = new double[3];
                        for (int c = 0; c < 3; c++) outRgb[c] = rgb[c] + (sampled[c] * 255.0 - rgbc[c]);
                        double[] ycc = RgbToYcc(outRgb[0], outRgb[1], outRgb[2]);
                        int v = U8(ycc[0]) | (U8(ycc[1]) << 8) | (U8(ycc[2]) << 16);
                        output[o] = (byte)(v & 0xFF);
                        output[o + 1] = (byte)((v >> 8) & 0xFF);
                        output[o + 2] = (byte)((v >> 16) & 0xFF);
                        output[o + 3] = (byte)((v >> 24) & 0xFF);
                        o += 4;
                    }
                }
            }
            return output;
        }

        static byte[] BeefZeroBlock()
        {
            byte[] b = new byte[BeefSize];
            b[0] = 0xEF; b[1] = 0xBE; // 0xBEEF little-endian
            b[2] = 1; b[3] = 0;
            return b;
        }

        public static byte[] MakeS5L(Cube cube, string title, int size, int style)
        {
            if (size != 17 && size != 33) throw new ToolException("输出网格只能是 17 或 33。");
            string t = title;
            if (string.IsNullOrEmpty(t)) t = cube.Title;
            if (string.IsNullOrEmpty(t)) t = "LUT";
            byte[] titleBytes = TruncateUtf8(t, 23);

            byte[] table = BakeTable(size, cube);
            byte[] body = new byte[BeefSize + table.Length];
            byte[] beef = BeefZeroBlock();
            Array.Copy(beef, 0, body, 0, beef.Length);
            Array.Copy(table, 0, body, beef.Length, table.Length);

            uint crc = Crc32(body);
            int flags = FlagBeef9 | (size == 17 ? FlagYcbcr17 : FlagYcbcr33);
            byte[] header = new byte[HeaderSize];
            WriteU32(header, 0, S5LMagic);
            WriteU32(header, 4, (uint)S5LVersion);
            WriteU32(header, 8, (uint)flags);
            WriteU32(header, 12, crc);
            Array.Copy(titleBytes, 0, header, 16, titleBytes.Length);
            header[63] = (byte)(style & 0xFF);

            byte[] blob = new byte[HeaderSize + body.Length];
            Array.Copy(header, 0, blob, 0, HeaderSize);
            Array.Copy(body, 0, blob, HeaderSize, body.Length);
            int want = size == 17 ? Size17 : Size33;
            if (blob.Length != want) throw new ToolException("内部错误：S5L 长度不正确。");
            return blob;
        }

        static void WriteU32(byte[] b, int offset, uint v)
        {
            b[offset] = (byte)(v & 0xFF);
            b[offset + 1] = (byte)((v >> 8) & 0xFF);
            b[offset + 2] = (byte)((v >> 16) & 0xFF);
            b[offset + 3] = (byte)((v >> 24) & 0xFF);
        }

        static uint ReadU32(byte[] b, int offset)
        {
            return (uint)(b[offset] | (b[offset + 1] << 8) | (b[offset + 2] << 16) | (b[offset + 3] << 24));
        }

        static uint[] crcTable;

        public static uint Crc32(byte[] data)
        {
            if (crcTable == null)
            {
                crcTable = new uint[256];
                for (uint i = 0; i < 256; i++)
                {
                    uint c = i;
                    for (int k = 0; k < 8; k++)
                    {
                        c = ((c & 1) != 0) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
                    }
                    crcTable[i] = c;
                }
            }
            uint crc = 0xFFFFFFFFu;
            foreach (byte b in data)
            {
                crc = (crc >> 8) ^ crcTable[(crc ^ b) & 0xFF];
            }
            return ~crc;
        }

        public class InspectResult
        {
            public bool Ok;
            public long Size;
            public int Grid;
            public bool MagicOk;
            public int Version;
            public int Flags;
            public bool CrcOk;
            public string Title;
            public int Style;
            public string Text;
        }

        public static InspectResult Inspect(string path)
        {
            byte[] raw = File.ReadAllBytes(path);
            InspectResult r = new InspectResult();
            r.Size = raw.Length;
            if (raw.Length != Size17 && raw.Length != Size33)
            {
                r.Text = string.Format("文件大小 {0} 不对（应为 {1} 或 {2} 字节）。", raw.Length, Size17, Size33);
                return r;
            }
            r.Grid = raw.Length == Size17 ? 17 : 33;
            uint magic = ReadU32(raw, 0);
            uint ver = ReadU32(raw, 4);
            uint flags = ReadU32(raw, 8);
            uint crc = ReadU32(raw, 12);
            r.MagicOk = magic == S5LMagic;
            r.Version = (int)ver;
            r.Flags = (int)flags;
            uint wantFlag = (uint)(r.Grid == 17 ? FlagYcbcr17 : FlagYcbcr33);
            bool flagOk = ((uint)r.Flags & (FlagBeef9 | wantFlag)) == (FlagBeef9 | wantFlag);
            uint calc = Crc32(Slice(raw, HeaderSize, raw.Length - HeaderSize));
            r.CrcOk = calc == crc;
            int titleLen = 0;
            while (titleLen < 24 && raw[16 + titleLen] != 0) titleLen++;
            r.Title = Encoding.UTF8.GetString(raw, 16, titleLen);
            r.Style = raw[63];
            r.Ok = r.MagicOk && r.Version == S5LVersion && flagOk && r.CrcOk;
            r.Text = string.Format("{0}：{1} 字节，{2}³，magic={3}，ver={4}，flags=0x{5:X}，crc={6}，标题=\"{7}\"，样式={8}",
                Path.GetFileName(path), raw.Length, r.Grid,
                r.MagicOk ? "正常" : "错误", r.Version, r.Flags,
                r.CrcOk ? "正常" : "错误", r.Title, StyleName(r.Style));
            return r;
        }

        static byte[] Slice(byte[] data, int offset, int count)
        {
            byte[] r = new byte[count];
            Array.Copy(data, offset, r, 0, count);
            return r;
        }

        public class LutFile
        {
            public string Source;
            public string Name;
            public int CubeSize;
            public string Title;
            public int Slot;
            public byte[] Blob;
            public string OutputPath;
            public string Sha;
        }

        /// <summary>Bake one .cube and return the S5L bytes (17³ by default).</summary>
        public static LutFile BakeFile(string cubePath, string titleOverride, int size, int style)
        {
            Cube cube = ReadCube(cubePath);
            string title = titleOverride;
            if (string.IsNullOrEmpty(title)) title = cube.Title;
            byte[] blob = MakeS5L(cube, title, size, style);
            LutFile f = new LutFile();
            f.Source = cubePath;
            f.Name = Path.GetFileName(cubePath);
            f.CubeSize = cube.Size;
            f.Title = title;
            f.Blob = blob;
            f.Sha = Fs.Sha256Bytes(blob);
            return f;
        }
    }
}
