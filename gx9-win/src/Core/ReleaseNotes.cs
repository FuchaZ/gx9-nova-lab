using System;
using System.Collections.Generic;
using System.Text;

namespace NovaGx9
{
    class ReleaseNoteEntry
    {
        public string Version = "";
        public string Heading = "";
        public string Body = "";

        public string Text
        {
            get { return Heading + "\r\n" + Body; }
        }
    }

    /// <summary>内置更新日志资源：按 "## 版本 · 标题" 分块，供工具箱/说明窗口按版本查看。</summary>
    static class ReleaseNotes
    {
        public const string MissingText = "内置更新日志资源缺失，请重新下载完整的 exe。";

        public static string LoadRaw()
        {
            try
            {
                return Encoding.UTF8.GetString(Assets.Get(Assets.ResChangelog));
            }
            catch
            {
                return "";
            }
        }

        /// <summary>资源开头（第一个 ## 版本块之前）的说明文字。</summary>
        public static string ReadIntro(out List<ReleaseNoteEntry> entries)
        {
            entries = new List<ReleaseNoteEntry>();
            string raw = LoadRaw();
            if (raw == "")
            {
                entries.Add(MakeFallback());
                return "NOVA GX9 版本更新日志";
            }
            string[] lines = Normalize(raw).Split(new string[] { "\r\n" }, StringSplitOptions.None);
            StringBuilder intro = new StringBuilder();
            ReleaseNoteEntry current = null;
            StringBuilder body = null;
            foreach (string line in lines)
            {
                string trim = line.Trim();
                if (trim.StartsWith("## ", StringComparison.Ordinal))
                {
                    if (current != null)
                    {
                        current.Body = (body == null ? "" : body.ToString().Trim());
                        entries.Add(current);
                    }
                    current = new ReleaseNoteEntry();
                    current.Heading = trim.Substring(3).Trim();
                    int dot = current.Heading.IndexOf(" · ", StringComparison.Ordinal);
                    current.Version = dot > 0 ? current.Heading.Substring(0, dot) : current.Heading;
                    body = new StringBuilder();
                }
                else if (current == null)
                {
                    if (trim.Length > 0) intro.AppendLine(trim);
                }
                else
                {
                    if (body.Length > 0 || trim.Length > 0) body.AppendLine(line);
                }
            }
            if (current != null)
            {
                current.Body = (body == null ? "" : body.ToString().Trim());
                entries.Add(current);
            }
            if (entries.Count == 0) entries.Add(MakeFallback());
            return intro.ToString().Trim();
        }

        public static List<ReleaseNoteEntry> All()
        {
            List<ReleaseNoteEntry> entries;
            ReadIntro(out entries);
            return entries;
        }

        static string Normalize(string text)
        {
            if (string.IsNullOrEmpty(text)) return "";
            return text.TrimStart('\uFEFF').Replace("\r\n", "\n").Replace('\r', '\n').Replace("\n", "\r\n");
        }

        static ReleaseNoteEntry MakeFallback()
        {
            ReleaseNoteEntry e = new ReleaseNoteEntry();
            e.Version = "更新日志";
            e.Heading = "NOVA GX9 更新日志";
            e.Body = MissingText;
            return e;
        }
    }
}
