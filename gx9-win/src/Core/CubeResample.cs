using System;
using System.Collections.Generic;
using System.Text;

namespace NovaGx9
{
    /// <summary>
    /// 工具内的 .cube 重采样器：与固件 gx9_cube.c 的 gx9_cube_resample_file() 逐位一致。
    /// 把 N 点 3D .cube（N=2..65，工作区内）重采样为 17 或 9 点 .cube：
    ///   - 输入数值用与固件相同的 parse_num() Q14 定点解析；
    ///   - 输出网格用同一套 Q16 三线性插值（先 R 后 G 后 B，同一取整方向）；
    ///   - 输出文本格式（TITLE / LUT_3D_SIZE / DOMAIN_MIN/MAX / 每行 6 位小数）与机内转换完全一致。
    /// 这样在「自定义 LUT」页选择“工具转 17/9 位”后写入的文件，和相机「系统 → LUT 管理」按 DISP
    /// 一键转换出的文件在数值与文本上一致；原 N ≤ 目标时不改写（返回 null，对应固件 GX9_CUBE_SKIP）。
    /// </summary>
    static class CubeResample
    {
        public const int ResultOk = 0;
        public const int ResultSkip = 1;
        const int LineMax = 256;
        const int WorkSize = 55296;

        public sealed class ResampleException : Exception
        {
            public ResampleException(string message) : base(message) { }
        }

        static int At(byte[] s, int len, int i)
        {
            return (i >= 0 && i < len) ? s[i] : 0;
        }

        static bool IsSp(int c)
        {
            return c == ' ' || c == '\t' || c == '\r' || c == '\f' || c == '\v';
        }

        static int Clamp(int v, int lo, int hi)
        {
            return v < lo ? lo : (v > hi ? hi : v);
        }

        static int LerpQ16(int a, int b, uint f)
        {
            return a + (int)(((long)(b - a) * (long)f) >> 16);
        }

        /// <summary>移植 gx9_cube.c 的 parse_num(pp, q, ok)：返回 Q 格式定点数。</summary>
        static int ParseNum(byte[] s, int len, ref int pos, int q, out bool ok)
        {
            int p = pos;
            bool neg = false;
            int exp10 = 0, nd = 0, sig = 0;
            uint mant = 0;
            while (IsSp(At(s, len, p))) p++;
            if (At(s, len, p) == '+' || At(s, len, p) == '-')
            {
                neg = At(s, len, p) == '-';
                p++;
            }
            while (At(s, len, p) >= '0' && At(s, len, p) <= '9')
            {
                int d = At(s, len, p) - '0';
                nd++;
                if (sig < 9)
                {
                    if (mant != 0 || d != 0) { mant = mant * 10u + (uint)d; sig++; }
                }
                else exp10++;
                p++;
            }
            if (At(s, len, p) == '.')
            {
                p++;
                while (At(s, len, p) >= '0' && At(s, len, p) <= '9')
                {
                    int d = At(s, len, p) - '0';
                    nd++;
                    if (sig < 9)
                    {
                        if (mant != 0 || d != 0) { mant = mant * 10u + (uint)d; sig++; }
                        exp10--;
                    }
                    p++;
                }
            }
            ok = nd > 0;
            if (nd > 0 && (At(s, len, p) == 'e' || At(s, len, p) == 'E'))
            {
                int sp = p + 1;
                bool en = false;
                int e = 0, ed = 0;
                if (At(s, len, sp) == '+' || At(s, len, sp) == '-')
                {
                    en = At(s, len, sp) == '-';
                    sp++;
                }
                while (At(s, len, sp) >= '0' && At(s, len, sp) <= '9')
                {
                    if (e < 1000) e = e * 10 + (At(s, len, sp) - '0');
                    ed++;
                    sp++;
                }
                if (ed > 0) { exp10 += en ? -e : e; p = sp; }
            }
            while (At(s, len, p) != 0 && !IsSp(At(s, len, p))) p++;
            pos = p;
            uint lim = 0x7fffffffu >> q, ip, v;
            if (mant == 0) return 0;
            if (exp10 >= 0)
            {
                while (exp10-- > 0)
                {
                    if (mant > lim / 10u) { mant = lim + 1u; break; }
                    mant *= 10u;
                }
                v = mant > lim ? 0x7fffffffu : (mant << q);
            }
            else
            {
                int k = -exp10;
                while (k > 9 && mant != 0) { mant /= 10u; k--; }
                if (mant == 0) return 0;
                uint d = P10(k), r;
                ip = mant / d;
                r = mant % d;
                if (ip > lim) v = 0x7fffffffu;
                else
                {
                    uint f = 0;
                    for (int j = 0; j <= q; j++)
                    {
                        r <<= 1;
                        f <<= 1;
                        if (r >= d) { r -= d; f |= 1u; }
                    }
                    f = (f + 1u) >> 1;
                    v = (ip << q) + f;
                    if (v > 0x7fffffffu) v = 0x7fffffffu;
                }
            }
            return neg ? -(int)v : (int)v;
        }

        static uint P10(int k)
        {
            // k 只会落在 0..9（>9 的情况在 while 里把 mant 除成 0 并提前返回）
            if (k < 0) k = 0;
            if (k > 9) k = 9;
            uint v = 1;
            for (int i = 0; i < k; i++) v *= 10u;
            return v;
        }

        static bool KwIs(byte[] s, int len, int p, string kw)
        {
            for (int j = 0; j < kw.Length; j++)
            {
                int a = At(s, len, p + j);
                if (a >= 'a' && a <= 'z') a -= 32;
                if (a != (int)kw[j]) return false;
            }
            int nc = At(s, len, p + kw.Length);
            return nc == 0 || IsSp(nc);
        }

        /// <summary>移植固件 cube_put_q()：Q 格式定点数 → 十进制文本（整数不补零 + 6 位小数）。</summary>
        static string PutQ(int val, int q)
        {
            StringBuilder sb = new StringBuilder(14);
            uint uv;
            if (val < 0) { sb.Append('-'); uv = (uint)(-val); }
            else uv = (uint)val;
            uint mask = (1u << q) - 1u;
            uint half = 1u << (q - 1);
            uint ip = uv >> q;
            uint frac = (uint)(((ulong)(uv & mask) * 1000000u + half) >> q);
            if (frac >= 1000000u) { ip++; frac -= 1000000u; }
            char[] dig = new char[12];
            int nd = 0;
            if (ip == 0u) dig[nd++] = '0';
            while (ip > 0u && nd < 10) { dig[nd++] = (char)('0' + (int)(ip % 10u)); ip /= 10u; }
            while (nd > 0) sb.Append(dig[--nd]);
            sb.Append('.');
            uint div = 100000u;
            for (int i = 0; i < 6; i++)
            {
                sb.Append((char)('0' + (int)((frac / div) % 10u)));
                div /= 10u;
            }
            return sb.ToString();
        }

        static int OutTableBytes(int outN)
        {
            uint cnt = (uint)(outN * outN * outN);
            return (int)(((cnt * 6u) + 3u) & ~3u);
        }

        static uint PlaneOffset(int outN)
        {
            return (uint)(LineMax + 1024) + (uint)OutTableBytes(outN);
        }

        /// <summary>机内/工具转换能接受的最大入点 N（受 55,296 B 工作区限制）：17 位 45 点，9 位 64 点。</summary>
        public static int MaxInputPoints(int outN)
        {
            uint plOff = PlaneOffset(outN);
            int max = 0;
            for (int n = 2; n <= 65; n++)
                if (plOff + 12u * (uint)n * (uint)n <= (uint)WorkSize) max = n;
            return max;
        }

        /// <summary>
        /// 重采样一个 .cube 字节：N &gt; outN 时返回与固件 gx9_cube_resample_file() 一致的改写结果；
        /// 原 N ≤ outN 时返回 null（不改写，对应 GX9_CUBE_SKIP，origN 仍写回原 N）。
        /// </summary>
        public static byte[] Resample(byte[] src, int outN, out int origN)
        {
            origN = 0;
            if (src == null || src.Length == 0) throw new ResampleException("LUT 文件是空的。");
            if (outN != 9 && outN != 17) throw new ResampleException("目标位深只能是 9 或 17。");

            int inN = 0;
            int[] dmin = new int[] { 0, 0, 0 };
            int[] dmax = new int[] { 1 << 16, 1 << 16, 1 << 16 };
            bool hasDom = false;
            byte[] title = new byte[48];
            int titleLen = 0;

            int outCnt = outN * outN * outN;
            short[] outTbl = new short[outCnt * 3];
            short[] planes = null;
            int planeVals = 0, total = 0;
            int ri = 0, gi = 0, bi = 0;
            bool started = false;
            int count = 0;

            byte[] line = new byte[LineMax];
            int ll = 0;
            int n = src.Length;
            for (int pos = 0; pos <= n; pos++)
            {
                int ch = pos < n ? (int)src[pos] : (int)'\n';   // 与固件一致：EOF 补一个换行处理最后一行
                if (ch != '\n' && ch != '\r')
                {
                    if (ll < LineMax - 1) line[ll++] = (byte)ch;
                    continue;
                }
                line[ll] = 0;
                int len = ll;
                ll = 0;
                int p = 0;
                while (IsSp(At(line, len, p))) p++;
                int first = At(line, len, p);
                if (first == 0 || first == '#') continue;

                if ((first >= '0' && first <= '9') || first == '-' || first == '+' || first == '.')
                {
                    int[] v = new int[3];
                    bool okAll = true;
                    for (int c = 0; c < 3; c++)
                    {
                        bool okc;
                        v[c] = ParseNum(line, len, ref p, 14, out okc);
                        if (!okc) { okAll = false; break; }
                    }
                    if (!okAll) continue;
                    if (!started)
                    {
                        if (inN == 0) throw new ResampleException("文件里没有 LUT_3D_SIZE。");
                        uint need = PlaneOffset(outN) + 12u * (uint)inN * (uint)inN;
                        if (need > (uint)WorkSize)
                            throw new ResampleException("LUT_3D_SIZE=" + inN + " 点超出可转换范围（" + outN + " 位最多 " + MaxInputPoints(outN) + " 点）。");
                        planeVals = inN * inN * 3;
                        total = inN * inN * inN;
                        planes = new short[2 * planeVals];
                        started = true;
                    }
                    if (count >= total) throw new ResampleException("数据行数超过 " + inN + "³。");
                    int po = (bi & 1) * planeVals + (gi * inN + ri) * 3;
                    for (int c = 0; c < 3; c++) planes[po + c] = (short)Clamp(v[c], -32768, 32767);
                    count++;
                    if (++ri == inN)
                    {
                        ri = 0;
                        if (++gi == inN)
                        {
                            gi = 0;
                            if (bi >= 1) InterpolateLayer(planes, planeVals, inN, outN, outTbl, bi);
                            bi++;
                        }
                    }
                    continue;
                }
                if (started) continue;

                if (KwIs(line, len, p, "LUT_3D_SIZE"))
                {
                    p += 11;
                    bool okc;
                    int nn = ParseNum(line, len, ref p, 0, out okc);
                    if (!okc || nn < 2 || nn > 65) throw new ResampleException("LUT_3D_SIZE 无效（需要 2..65）。");
                    inN = nn;
                    origN = inN;
                    if (inN <= outN) return null;   // GX9_CUBE_SKIP
                }
                else if (KwIs(line, len, p, "LUT_1D_SIZE"))
                {
                    throw new ResampleException("这是带 1D shaper 的 LUT（含 LUT_1D_SIZE），相机不支持。");
                }
                else if (KwIs(line, len, p, "DOMAIN_MIN") || KwIs(line, len, p, "DOMAIN_MAX"))
                {
                    int[] d = (At(line, len, p + 8) == 'I' || At(line, len, p + 8) == 'i') ? dmin : dmax;
                    p += 10;
                    int[] t = new int[3];
                    bool okAll = true;
                    for (int c = 0; c < 3; c++)
                    {
                        bool okc;
                        t[c] = ParseNum(line, len, ref p, 16, out okc);
                        if (!okc) { okAll = false; break; }
                    }
                    if (okAll) { for (int c = 0; c < 3; c++) d[c] = t[c]; hasDom = true; }
                }
                else if (KwIs(line, len, p, "LUT_3D_INPUT_RANGE"))
                {
                    p += 18;
                    bool okA, okB = false;
                    int lo = ParseNum(line, len, ref p, 16, out okA);
                    int hi = 0;
                    if (okA) hi = ParseNum(line, len, ref p, 16, out okB);
                    if (okA && okB)
                    {
                        for (int c = 0; c < 3; c++) { dmin[c] = lo; dmax[c] = hi; }
                        hasDom = true;
                    }
                }
                else if (KwIs(line, len, p, "TITLE"))
                {
                    p += 5;
                    while (IsSp(At(line, len, p))) p++;
                    if (At(line, len, p) == '"') p++;
                    int j = 0;
                    while (At(line, len, p) != 0 && At(line, len, p) != '"' && j < 47)
                    {
                        int cc = At(line, len, p);
                        if (cc >= 0x20 && cc <= 0x7e) title[j++] = (byte)cc;
                        p++;
                    }
                    while (j > 0 && IsSp(title[j - 1])) j--;
                    title[j] = 0;
                    titleLen = j;
                }
            }

            if (inN == 0) throw new ResampleException("文件里没有 LUT_3D_SIZE。");
            if (!started) throw new ResampleException("文件里没有数据行。");
            if (count != total) throw new ResampleException("数据行数不对：读到 " + count + " 行，应为 " + total + " 行。");

            StringBuilder sb = new StringBuilder(outCnt * 20 + 128);
            if (titleLen > 0)
            {
                sb.Append("TITLE \"");
                for (int i = 0; i < titleLen; i++) sb.Append((char)title[i]);
                sb.Append("\"\n");
            }
            sb.Append(outN == 9 ? "LUT_3D_SIZE 9\n" : "LUT_3D_SIZE 17\n");
            if (hasDom)
            {
                sb.Append("DOMAIN_MIN ").Append(PutQ(dmin[0], 16)).Append(' ').Append(PutQ(dmin[1], 16)).Append(' ').Append(PutQ(dmin[2], 16)).Append('\n');
                sb.Append("DOMAIN_MAX ").Append(PutQ(dmax[0], 16)).Append(' ').Append(PutQ(dmax[1], 16)).Append(' ').Append(PutQ(dmax[2], 16)).Append('\n');
            }
            for (int idx = 0; idx < outCnt; idx++)
            {
                sb.Append(PutQ(outTbl[idx * 3], 14)).Append(' ');
                sb.Append(PutQ(outTbl[idx * 3 + 1], 14)).Append(' ');
                sb.Append(PutQ(outTbl[idx * 3 + 2], 14)).Append('\n');
            }
            return Encoding.ASCII.GetBytes(sb.ToString());
        }

        /// <summary>移植固件 resample 内层：完成第 bi 层后，对 b0 == bi-1 的输出层做 Q16 三线性插值。</summary>
        static void InterpolateLayer(short[] planes, int planeVals, int inN, int outN, short[] outTbl, int bi)
        {
            int baseLo = ((bi - 1) & 1) * planeVals;
            int baseHi = (bi & 1) * planeVals;
            for (int ob = 0; ob < outN; ob++)
            {
                int b0;
                uint fb;
                if (ob == outN - 1) { b0 = inN - 2; fb = 65536u; }
                else
                {
                    uint pb = ((uint)ob * (uint)(inN - 1) << 16) / (uint)(outN - 1);
                    b0 = (int)(pb >> 16);
                    fb = pb & 0xffffu;
                    if (b0 > inN - 2) { b0 = inN - 2; fb = 65536u; }
                }
                if (b0 != bi - 1) continue;
                for (int og = 0; og < outN; og++)
                {
                    int g0;
                    uint fg;
                    if (og == outN - 1) { g0 = inN - 2; fg = 65536u; }
                    else
                    {
                        uint pg = ((uint)og * (uint)(inN - 1) << 16) / (uint)(outN - 1);
                        g0 = (int)(pg >> 16);
                        fg = pg & 0xffffu;
                        if (g0 > inN - 2) { g0 = inN - 2; fg = 65536u; }
                    }
                    int dstRow = (ob * outN + og) * outN * 3;
                    for (int orr = 0; orr < outN; orr++)
                    {
                        int r0;
                        uint fr;
                        if (orr == outN - 1) { r0 = inN - 2; fr = 65536u; }
                        else
                        {
                            uint pr = ((uint)orr * (uint)(inN - 1) << 16) / (uint)(outN - 1);
                            r0 = (int)(pr >> 16);
                            fr = pr & 0xffffu;
                            if (r0 > inN - 2) { r0 = inN - 2; fr = 65536u; }
                        }
                        int e00 = (g0 * inN + r0) * 3;
                        int e01 = e00 + 3;
                        int e10 = e00 + inN * 3;
                        int e11 = e10 + 3;
                        for (int c = 0; c < 3; c++)
                        {
                            int c00 = LerpQ16(planes[baseLo + e00 + c], planes[baseLo + e01 + c], fr);
                            int c01 = LerpQ16(planes[baseLo + e10 + c], planes[baseLo + e11 + c], fr);
                            int c10 = LerpQ16(planes[baseHi + e00 + c], planes[baseHi + e01 + c], fr);
                            int c11 = LerpQ16(planes[baseHi + e10 + c], planes[baseHi + e11 + c], fr);
                            int val = LerpQ16(LerpQ16(c00, c01, fg), LerpQ16(c10, c11, fg), fb);
                            outTbl[dstRow + orr * 3 + c] = (short)Clamp(val, -32768, 32767);
                        }
                    }
                }
            }
        }
    }
}
