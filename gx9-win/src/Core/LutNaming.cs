using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace NovaGx9
{
    class LutTitlePlan
    {
        public string Source = "";
        public string FileName = "";
        public string DefaultTitle = "";
        public string SourceTitle = "";
        public string SelectedTitle = "";
        public string Title = "";
        public bool Shortened;
        public bool Disambiguated;
    }

    /// <summary>
    /// 直接 .cube 模式的机内名称规则：
    /// 默认取 .cube 的 TITLE（没有则取文件名），25 字节 UTF-8 截断，同批重名自动 -2/-3。
    /// 固件会把写入的 TITLE 作为显示名（最多 25 字节）。
    /// </summary>
    static class LutNaming
    {
        public const int TitleBytes = CubeFile.TitleMaxBytes;

        public static string Key(string path)
        {
            try { return Path.GetFullPath(path).ToLowerInvariant(); }
            catch { return (path ?? "").ToLowerInvariant(); }
        }

        public static string TruncateTitle(string text, int limit)
        {
            if (text == null) return "";
            byte[] b = Encoding.UTF8.GetBytes(text);
            if (b.Length <= limit) return text;
            int len = limit;
            UTF8Encoding strict = new UTF8Encoding(false, true);
            while (len > 0)
            {
                try { strict.GetString(b, 0, len); break; }
                catch (DecoderFallbackException) { len--; }
            }
            return Encoding.UTF8.GetString(b, 0, len);
        }

        /// <summary>只读 .cube 头部（注释/参数区）里的 TITLE，找不到返回空串。</summary>
        public static string ReadCubeTitle(string path)
        {
            try
            {
                using (StreamReader sr = new StreamReader(path, Encoding.UTF8, true))
                {
                    string raw;
                    while ((raw = sr.ReadLine()) != null)
                    {
                        string s = raw.TrimStart('\uFEFF').Trim();
                        if (s.Length == 0) continue;
                        char c = s[0];
                        if ("0123456789.-+".IndexOf(c) >= 0) break;
                        if (c == '#') continue;
                        int sp = s.IndexOfAny(new char[] { ' ', '\t' });
                        string first = sp < 0 ? s : s.Substring(0, sp);
                        if (first.Equals("TITLE", StringComparison.OrdinalIgnoreCase))
                        {
                            string v = s.Length > 5 ? s.Substring(5).Trim() : "";
                            if (v.Length >= 2 && v[0] == '"' && v[v.Length - 1] == '"') v = v.Substring(1, v.Length - 2);
                            return v.Trim();
                        }
                    }
                }
            }
            catch (IOException) { }
            return "";
        }

        public static LutTitlePlan ReadMeta(string path)
        {
            LutTitlePlan meta = new LutTitlePlan();
            meta.Source = path;
            meta.FileName = Path.GetFileName(path);
            string title = ReadCubeTitle(path);
            meta.SourceTitle = title ?? "";
            string def = (title ?? "").Trim();
            if (def.Length == 0) def = Path.GetFileNameWithoutExtension(path);
            if (def.Length == 0) def = "LUT";
            meta.DefaultTitle = def;
            meta.SelectedTitle = def;
            meta.Title = TruncateTitle(def, TitleBytes);
            return meta;
        }

        static bool HasInvalidTitleChars(string s)
        {
            foreach (char c in s ?? "")
            {
                if (c < 0x20 || (c >= 0x7F && c <= 0x9F) || c == '\u2028' || c == '\u2029')
                    return true;
            }
            return false;
        }

        public static List<LutTitlePlan> BuildPlans(List<string> paths, Dictionary<string, string> titleOverrides)
        {
            List<LutTitlePlan> plans = new List<LutTitlePlan>();
            HashSet<string> used = new HashSet<string>(StringComparer.Ordinal);
            titleOverrides = titleOverrides ?? new Dictionary<string, string>();
            foreach (string path in paths)
            {
                LutTitlePlan tp = ReadMeta(path);
                string key = Key(path);
                string titleOv = "";
                titleOverrides.TryGetValue(key, out titleOv);

                string selected = string.IsNullOrEmpty(titleOv) ? tp.DefaultTitle : titleOv.Trim();
                if (string.IsNullOrEmpty(selected)) selected = tp.DefaultTitle;
                if (HasInvalidTitleChars(selected))
                    throw new ToolException(tp.FileName + "：机内名称含有换行或无效字符，请重新输入。");
                tp.SelectedTitle = selected;
                string clipped = TruncateTitle(selected, TitleBytes).TrimEnd();
                if (clipped.Length == 0) clipped = "LUT";
                tp.Shortened = (clipped != selected);

                string title = clipped;
                bool disambiguated = false;
                for (int number = 1; ; number++)
                {
                    string suffix = number == 1 ? "" : "-" + number;
                    string prefix = clipped;
                    if (suffix.Length > 0)
                    {
                        int limit = TitleBytes - Encoding.UTF8.GetByteCount(suffix);
                        prefix = TruncateTitle(clipped, Math.Max(1, limit)).TrimEnd();
                        if (prefix.Length == 0) prefix = "LUT";
                    }
                    string candidate = prefix + suffix;
                    string nkey = candidate.Normalize(NormalizationForm.FormC).ToLowerInvariant();
                    if (!used.Contains(nkey))
                    {
                        used.Add(nkey);
                        title = candidate;
                        disambiguated = suffix.Length > 0;
                        if (prefix != clipped) tp.Shortened = true;
                        break;
                    }
                }
                tp.Title = title;
                tp.Disambiguated = disambiguated;
                plans.Add(tp);
            }
            return plans;
        }
    }
}
