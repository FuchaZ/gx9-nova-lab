using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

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
        public string StyleChoice = "AUTO";
        public int AutoStyle;
        public int StyleCode;
        public bool Shortened;
        public bool Disambiguated;
        public bool StyleCleared;
    }

    /// <summary>集成自独立 LUT 转换工具的命名/格调规则：23 字节截断、重名 -2/-3、清除/指定照片格调。</summary>
    static class LutNaming
    {
        public const int TitleBytes = 23;

        public static readonly string[] ChoiceLabels = new string[]
        {
            "保留原标注", "不标注", "V-Log", "标准", "自然", "鲜明", "L.经典", "平坦",
            "风景", "肖像", "单色", "L.单色", "L.单色D", "L.单色S", "电影D2", "电影V2",
            "Like709", "2100HLG"
        };

        public static readonly string[] ChoiceValues = new string[]
        {
            "AUTO", "NONE", "VLOG", "STD", "NAT", "VIVD", "LCLASN", "FLAT",
            "LAND", "PORT", "MONO", "LMONO", "LMONOD", "LMONOS", "CNED2", "CNEV2",
            "709L", "2100HLG"
        };

        public static string Key(string path)
        {
            try { return Path.GetFullPath(path).ToLowerInvariant(); }
            catch { return (path ?? "").ToLowerInvariant(); }
        }

        public static int ChoiceIndex(string value)
        {
            for (int i = 0; i < ChoiceValues.Length; i++)
                if (string.Equals(ChoiceValues[i], value, StringComparison.OrdinalIgnoreCase)) return i;
            return 0;
        }

        public static int StyleFromTitle(string title)
        {
            if (string.IsNullOrEmpty(title)) return 0;
            int opening = title.LastIndexOf('(');
            int closing = title.LastIndexOf(')');
            if (opening < 0 || closing <= opening + 1) return 0;
            string token = title.Substring(opening + 1, closing - opening - 1);
            if (token.EndsWith("?")) token = token.Substring(0, token.Length - 1);
            if (token != token.Trim()) return 0;
            return LutBaker.StyleFromToken(token);
        }

        public static string ClearTitleStyle(string title)
        {
            string t = title ?? "";
            while (StyleFromTitle(t) > 0)
            {
                int opening = t.LastIndexOf('(');
                int closing = t.LastIndexOf(')');
                if (opening < 0 || closing <= opening) break;
                t = (t.Substring(0, opening) + t.Substring(closing + 1)).TrimEnd();
            }
            return t.Length == 0 ? "LUT" : t;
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

        public static LutTitlePlan ReadCubeMeta(string path)
        {
            LutTitlePlan meta = new LutTitlePlan();
            meta.Source = path;
            meta.FileName = Path.GetFileName(path);
            string title = null;
            int style = 0;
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
                        Match m = Regex.Match(s, @"#\s*LUMIXPHOTOSTYLE\s+(\S+)", RegexOptions.IgnoreCase);
                        if (m.Success)
                        {
                            style = LutBaker.StyleFromToken(m.Groups[1].Value);
                            continue;
                        }
                        int sp = s.IndexOfAny(new char[] { ' ', '\t' });
                        string first = sp < 0 ? s : s.Substring(0, sp);
                        if (first.Equals("TITLE", StringComparison.OrdinalIgnoreCase))
                        {
                            string v = s.Length > 5 ? s.Substring(5).Trim() : "";
                            if (v.Length >= 2 && v[0] == '"' && v[v.Length - 1] == '"') v = v.Substring(1, v.Length - 2);
                            title = v;
                        }
                    }
                }
            }
            catch (IOException) { }
            if (style == 0 && !string.IsNullOrEmpty(title)) style = StyleFromTitle(title);
            string def = (title ?? "").Trim();
            if (def.Length == 0) def = Path.GetFileNameWithoutExtension(path);
            if (def.Length == 0) def = "LUT";
            meta.DefaultTitle = def;
            meta.SourceTitle = title ?? "";
            meta.AutoStyle = style;
            meta.SelectedTitle = def;
            meta.Title = TruncateTitle(def, TitleBytes);
            meta.StyleChoice = "AUTO";
            meta.StyleCode = style;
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

        public static List<LutTitlePlan> BuildPlans(List<string> paths,
            Dictionary<string, string> titleOverrides, Dictionary<string, string> styleChoices)
        {
            List<LutTitlePlan> plans = new List<LutTitlePlan>();
            HashSet<string> used = new HashSet<string>(StringComparer.Ordinal);
            titleOverrides = titleOverrides ?? new Dictionary<string, string>();
            styleChoices = styleChoices ?? new Dictionary<string, string>();
            foreach (string path in paths)
            {
                LutTitlePlan tp = ReadCubeMeta(path);
                string key = Key(path);
                string titleOv = "";
                string styleOv = "";
                titleOverrides.TryGetValue(key, out titleOv);
                styleChoices.TryGetValue(key, out styleOv);
                string styleChoice = string.IsNullOrEmpty(styleOv) ? "AUTO" : styleOv;
                styleChoice = (styleChoice ?? "AUTO").Trim().ToUpperInvariant();
                if (styleChoice != "AUTO" && styleChoice != "NONE" && LutBaker.StyleFromToken(styleChoice) == 0)
                    throw new ToolException(tp.FileName + "：照片格调无效：" + styleChoice);
                tp.StyleChoice = styleChoice;
                int styleCode;
                if (styleChoice == "AUTO") styleCode = tp.AutoStyle;
                else if (styleChoice == "NONE") styleCode = 0;
                else styleCode = LutBaker.StyleFromToken(styleChoice);
                tp.StyleCode = styleCode;

                string selected = string.IsNullOrEmpty(titleOv) ? tp.DefaultTitle : titleOv.Trim();
                if (string.IsNullOrEmpty(selected)) selected = tp.DefaultTitle;
                if (HasInvalidTitleChars(selected))
                    throw new ToolException(tp.FileName + "：机内名称含有换行或无效字符，请重新输入。");
                tp.SelectedTitle = selected;
                string clipped = TruncateTitle(selected, TitleBytes).TrimEnd();
                if (clipped.Length == 0) clipped = "LUT";
                string baseTitle = (styleChoice == "NONE") ? ClearTitleStyle(clipped) : clipped;
                if (string.IsNullOrEmpty(baseTitle)) baseTitle = "LUT";
                tp.StyleCleared = (styleChoice == "NONE" && baseTitle != clipped);
                tp.Shortened = (clipped != selected);

                string title = baseTitle;
                bool disambiguated = false;
                for (int number = 1; ; number++)
                {
                    string suffix = number == 1 ? "" : "-" + number;
                    string prefix = baseTitle;
                    if (suffix.Length > 0)
                    {
                        int limit = TitleBytes - Encoding.UTF8.GetByteCount(suffix);
                        prefix = TruncateTitle(baseTitle, Math.Max(1, limit)).TrimEnd();
                        if (styleChoice == "NONE") prefix = ClearTitleStyle(prefix);
                        if (prefix.Length == 0) prefix = "LUT";
                    }
                    string candidate = prefix + suffix;
                    string nkey = candidate.Normalize(NormalizationForm.FormC).ToLowerInvariant();
                    if (!used.Contains(nkey))
                    {
                        used.Add(nkey);
                        title = candidate;
                        disambiguated = suffix.Length > 0;
                        if (prefix != baseTitle) tp.Shortened = true;
                        break;
                    }
                }
                tp.Title = title;
                tp.Disambiguated = disambiguated;
                plans.Add(tp);
            }
            return plans;
        }

        public static string StyleDisplay(string styleChoice, int resolvedCode)
        {
            string choice = (styleChoice ?? "AUTO").Trim().ToUpperInvariant();
            if (choice == "AUTO")
                return "原标注" + (resolvedCode == 0 ? "（无）" : "（" + LutBaker.StyleName(resolvedCode) + "）");
            if (choice == "NONE") return "不标注";
            return ChoiceLabels[Math.Max(0, ChoiceIndex(choice))];
        }

        public static string StyleNameForMap(int code)
        {
            if (code <= 0 || code >= LutBaker.StyleTags.Length) return "未标注";
            string t = LutBaker.StyleTags[code];
            return t.Length == 0 ? "未标注" : t;
        }
    }
}
