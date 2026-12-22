using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Text;
using System.Windows.Forms;

namespace NovaGx9
{
    class TextViewDialog : Form
    {
        public static void Show(IWin32Window owner, string title, string text)
        {
            using (TextViewDialog d = new TextViewDialog(title, text))
            {
                d.ShowDialog(owner);
            }
        }

        /// <summary>把任意来源的换行统一成 CRLF，避免 TextBox/RichTextBox 把 LF 文本显示成一整段。</summary>
        public static string Normalize(string text)
        {
            if (string.IsNullOrEmpty(text)) return "";
            string s = text.TrimStart('\uFEFF');
            return s.Replace("\r\n", "\n").Replace('\r', '\n').Replace("\n", "\r\n");
        }

        static bool IsSectionHeading(string line)
        {
            string t = line.Trim();
            if (t.Length < 3 || t.Length > 44) return false;
            if ("一二三四五六七八九十".IndexOf(t[0]) < 0) return false;
            int comma = t.IndexOf('、');
            if (comma < 0 || comma > 4) return false;
            return t.IndexOf('。') < 0;
        }

        // 复用静态字体，避免每次打开帮助窗口新建 Font 句柄。
        static readonly Font HelpBody = T.F(10.5f, FontStyle.Regular);
        static readonly Font HelpTitle = T.F(15f, FontStyle.Bold);
        static readonly Font HelpHead = T.F(12f, FontStyle.Bold);
        static readonly Font HelpBold = T.F(10.5f, FontStyle.Bold);

        internal static void FillBox(RichTextBox box, string raw)
        {
            box.Clear();
            string[] lines = Normalize(raw).Split(new string[] { "\r\n" }, StringSplitOptions.None);
            Font bodyFont = HelpBody;
            Font titleFont = HelpTitle;
            Font headFont = HelpHead;
            Font boldFont = HelpBold;
            bool firstNonEmpty = true;
            for (int i = 0; i < lines.Length; i++)
            {
                string line = lines[i];
                string trim = line.Trim();
                Font f = bodyFont;
                Color c = T.Text;
                if (trim.Length > 0)
                {
                    if (firstNonEmpty && trim.Length <= 36 && trim.IndexOf('。') < 0)
                    {
                        f = titleFont;
                        c = T.HeaderTop;
                    }
                    else if (IsSectionHeading(trim))
                    {
                        f = headFont;
                        c = T.Accent;
                    }
                    else if (trim.StartsWith("Q：") || trim.StartsWith("Q:"))
                    {
                        f = boldFont;
                    }
                    firstNonEmpty = false;
                }
                if (i > 0)
                {
                    box.Select(box.TextLength, 0);
                    box.SelectionFont = bodyFont;
                    box.SelectionColor = T.Text;
                    box.AppendText("\n");
                }
                box.Select(box.TextLength, 0);
                box.SelectionFont = f;
                box.SelectionColor = c;
                box.AppendText(line);
            }
            box.Select(0, 0);
            box.SelectionLength = 0;
        }

        public TextViewDialog(string title, string text)
        {
            Text = title;
            ClientSize = new Size(T.Px(900), T.Px(690));
            FormBorderStyle = FormBorderStyle.Sizable;
            StartPosition = FormStartPosition.CenterParent;
            MinimizeBox = false;
            MaximizeBox = true;
            ShowInTaskbar = false;
            MinimumSize = new Size(T.Px(620), T.Px(460));
            Font = T.FBody;
            BackColor = Color.White;
            AutoScaleMode = AutoScaleMode.None;

            RichTextBox box = new RichTextBox();
            box.ReadOnly = true;
            box.BorderStyle = BorderStyle.None;
            box.ScrollBars = RichTextBoxScrollBars.Vertical;
            box.WordWrap = true;
            box.DetectUrls = false;
            box.Font = HelpBody;
            box.BackColor = Color.White;
            box.ForeColor = T.Text;
            box.TabStop = false;
            box.Dock = DockStyle.Fill;
            FillBox(box, text);

            Panel pad = new Panel();
            pad.Dock = DockStyle.Fill;
            pad.Padding = new Padding(T.Px(26), T.Px(18), T.Px(14), T.Px(10));
            pad.BackColor = Color.White;
            pad.Controls.Add(box);

            Panel bottom = new Panel();
            bottom.Dock = DockStyle.Bottom;
            bottom.Height = T.Px(58);
            bottom.BackColor = Color.White;

            RButton close = new RButton();
            close.Text = "关闭";
            close.Size = new Size(T.Px(120), T.Px(38));
            close.Click += delegate { Close(); };
            bottom.Controls.Add(close);

            Label tip = new Label();
            tip.Text = "可以拉伸或最大化窗口；Ctrl+C 可复制整段文字。";
            tip.Font = T.FSmall;
            tip.ForeColor = T.Muted;
            tip.AutoSize = false;
            tip.AutoEllipsis = true;
            tip.UseMnemonic = false;
            bottom.Controls.Add(tip);

            // 底栏构造时还没 Dock 到位（默认 200 宽），不能用 Anchor.Top|Right 定位，
            // 否则锚点偏移会变成负值把按钮推出窗口外；统一在 bottom.Resize 时按实际宽度重排。
            EventHandler layoutBottom = delegate
            {
                int margin = T.Px(20);
                close.Location = new Point(Math.Max(margin, bottom.ClientSize.Width - margin - close.Width), T.Px(10));
                tip.SetBounds(margin, T.Px(18), Math.Max(0, close.Left - T.Px(10) - margin), T.Px(22));
            };
            bottom.Resize += layoutBottom;
            CancelButton = close;

            // 无选区时按 Ctrl+C 复制整段说明文字；有选区时保留默认的复制选区行为。
            KeyEventHandler copyAll = delegate (object s, KeyEventArgs e)
            {
                if (!e.Control || e.KeyCode != Keys.C || box.SelectionLength > 0) return;
                try
                {
                    box.SelectAll();
                    box.Copy();
                }
                catch { }
                box.Select(0, 0);
                box.SelectionLength = 0;
                e.Handled = true;
                e.SuppressKeyPress = true;
            };
            KeyPreview = true;
            KeyDown += copyAll;
            box.KeyDown += copyAll;

            Controls.Add(pad);
            Controls.Add(bottom);
            layoutBottom(this, EventArgs.Empty);
        }
    }

    class ToolsDialog : Form
    {
        MainForm main;
        int w = 800;

        static int S(int v)
        {
            return T.Px(v);
        }

        public ToolsDialog(MainForm m, int initialTab = 0)
        {
            main = m;
            Text = "工具箱 · NOVA GX9";
            ClientSize = new Size(S(840), S(640));
            FormBorderStyle = FormBorderStyle.FixedDialog;
            StartPosition = FormStartPosition.CenterParent;
            MaximizeBox = false;
            MinimizeBox = false;
            Font = T.FBody;
            BackColor = T.Bg;
            AutoScaleMode = AutoScaleMode.None;

            TabControl tabs = new TabControl();
            tabs.Dock = DockStyle.Fill;
            tabs.Font = T.FBody;
            tabs.Padding = new Point(S(20), S(6));

            tabs.TabPages.Add(BuildPolicyTab());
            tabs.TabPages.Add(BuildHashTab());
            tabs.TabPages.Add(BuildScriptTab());
            tabs.TabPages.Add(BuildRecoveryTab());
            tabs.TabPages.Add(BuildUpdateTab());
            tabs.TabPages.Add(BuildChangelogTab());
            tabs.TabPages.Add(BuildAboutTab());
            if (initialTab >= 0 && initialTab < tabs.TabPages.Count) tabs.SelectedIndex = initialTab;
            Controls.Add(tabs);
        }

        static TabPage NewTab(string title)
        {
            TabPage p = new TabPage(title);
            p.BackColor = T.Bg;
            return p;
        }

        static Label Lbl(string text, int x, int y, int width, bool bold)
        {
            Label l = new Label();
            l.Text = text;
            l.Font = bold ? T.FBodyBold : T.FBody;
            l.ForeColor = T.Text;
            l.AutoSize = false;
            l.SetBounds(x, y, width, S(24));
            return l;
        }

        static TextBox Txt(string text, int x, int y, int width)
        {
            TextBox t = new TextBox();
            t.Text = text;
            t.Font = T.FBody;
            t.SetBounds(x, y, width, S(30));
            return t;
        }

        static RButton Btn(string text, int x, int y, int width, bool primary)
        {
            RButton b = new RButton();
            b.Text = text;
            b.SetBounds(x, y, width, S(38));
            if (!primary)
            {
                b.Normal = Color.White;
                b.Hover = Color.FromArgb(241, 245, 249);
                b.Down = Color.FromArgb(226, 232, 240);
                b.Border = Color.FromArgb(203, 213, 225);
                b.ForeColor = Color.FromArgb(51, 65, 85);
            }
            return b;
        }

        TabPage BuildPolicyTab()
        {
            TabPage p = NewTab("EEPROM 解锁");
            int m = S(20);
            int browseW = S(104);
            int fieldW = S(w) - m * 2 - browseW - S(10);

            p.Controls.Add(Lbl("检查 GX9F.TXT 并生成解锁版（只改磁盘上的副本）", m, S(18), S(w) - m * 2, true));
            p.Controls.Add(Lbl("GX9F.TXT", m, S(58), fieldW, false));
            TextBox src = Txt("", m, S(84), fieldW);
            p.Controls.Add(src);
            RButton browse = Btn("浏览…", m + fieldW + S(10), S(84), browseW, false);
            p.Controls.Add(browse);
            browse.Click += delegate
            {
                using (OpenFileDialog d = new OpenFileDialog())
                {
                    d.Filter = "EEPROM 备份 (*.txt;*.TXT)|*.txt;*.TXT|所有文件 (*.*)|*.*";
                    if (d.ShowDialog(this) == DialogResult.OK) src.Text = d.FileName;
                }
            };

            RButton verify = Btn("校验", m, S(128), S(120), false);
            RButton emit = Btn("生成解锁版…", m + S(134), S(128), S(180), true);
            p.Controls.Add(verify);
            p.Controls.Add(emit);

            TextBox log = new TextBox();
            log.Multiline = true;
            log.ReadOnly = true;
            log.ScrollBars = ScrollBars.Vertical;
            log.Font = T.FMono;
            log.BackColor = Color.White;
            log.SetBounds(m, S(186), S(w) - m * 2, S(390));
            p.Controls.Add(log);

            verify.Click += delegate
            {
                try
                {
                    PolicyTool.VerifyResult v = PolicyTool.Verify(src.Text);
                    PolicyTool.LocateResult loc = PolicyTool.Locate(src.Text);
                    StringBuilder sb = new StringBuilder();
                    sb.AppendLine(string.Join("\r\n", v.Lines.ToArray()));
                    sb.AppendLine();
                    sb.AppendLine(string.Join("\r\n", loc.Lines.ToArray()));
                    if (!loc.Found) sb.AppendLine(loc.Verdict);
                    log.Text = sb.ToString();
                }
                catch (Exception ex)
                {
                    log.Text = "出错：" + ex.Message;
                }
            };
            emit.Click += delegate
            {
                if (!File.Exists(src.Text)) { log.Text = "请先选择 GX9F.TXT。"; return; }
                using (SaveFileDialog d = new SaveFileDialog())
                {
                    d.Title = "保存解锁版 GX9F.TXT";
                    d.FileName = "GX9F_解锁版.txt";
                    d.Filter = "文本文件 (*.txt)|*.txt|所有文件 (*.*)|*.*";
                    if (d.ShowDialog(this) != DialogResult.OK) return;
                    try
                    {
                        PolicyTool.EmitResult r = PolicyTool.EmitEdited(src.Text, d.FileName);
                        PolicyTool.VerifyResult v = PolicyTool.Verify(d.FileName);
                        log.Text = string.Join("\r\n", r.Lines.ToArray()) + "\r\n\r\n" + string.Join("\r\n", v.Lines.ToArray());
                    }
                    catch (Exception ex)
                    {
                        log.Text = "出错：" + ex.Message;
                    }
                }
            };
            return p;
        }

        TabPage BuildHashTab()
        {
            TabPage p = NewTab("文件校验");
            int m = S(20);
            int browseW = S(104);
            int fieldW = S(w) - m * 2 - browseW - S(10);

            p.Controls.Add(Lbl("计算任意文件的 SHA-256，用来核对固件和备份。", m, S(18), S(w) - m * 2, true));
            TextBox src = Txt("", m, S(60), fieldW);
            p.Controls.Add(src);
            RButton browse = Btn("浏览…", m + fieldW + S(10), S(60), browseW, false);
            p.Controls.Add(browse);
            browse.Click += delegate
            {
                using (OpenFileDialog d = new OpenFileDialog())
                {
                    if (d.ShowDialog(this) == DialogResult.OK) src.Text = d.FileName;
                }
            };

            RButton calc = Btn("计算 SHA-256", m, S(110), S(170), true);
            p.Controls.Add(calc);
            Label result = Lbl("选择文件后点「计算 SHA-256」。", m, S(166), S(w) - m * 2, false);
            result.Height = S(240);
            p.Controls.Add(result);

            calc.Click += delegate
            {
                try
                {
                    if (!File.Exists(src.Text)) { result.Text = "文件不存在。"; return; }
                    Cursor = Cursors.WaitCursor;
                    string sha = Fs.Sha256File(src.Text);
                    long size = new FileInfo(src.Text).Length;
                    string info = "文件：" + src.Text + "\r\n大小：" + size + " 字节（" + Fs.FormatSize(size) + "）\r\n\r\nSHA-256：\r\n" + sha + "\r\n\r\n";
                    string routeKind = RouteSpec.DescribeHash(sha);
                    if (routeKind != "") info += "✓ " + routeKind + "。";
                    else if (Fs.EqualsHash(sha, Consts.BootSha)) info += "✓ 这是修改版引导固件（DC-GX9 用 GX9__V15.bin，日版 DC-GX7MK3 用 GX7M3V15.bin）。";
                    else if (Fs.EqualsHash(sha, Consts.OfficialSha)) info += "✓ 这是官方原厂 v1.5 固件（不能当引导固件用）。";
                    else info += "未匹配已知文件。";
                    result.Text = info;
                }
                catch (Exception ex)
                {
                    result.Text = "出错：" + ex.Message;
                }
                finally
                {
                    Cursor = Cursors.Default;
                }
            };
            return p;
        }

        TabPage BuildScriptTab()
        {
            TabPage p = NewTab("原始脚本");
            int m = S(20);

            TextBox view = new TextBox();
            view.Multiline = true;
            view.ReadOnly = true;
            view.ScrollBars = ScrollBars.Both;
            view.WordWrap = false;
            view.Font = T.FMono;
            view.BackColor = Color.White;
            view.SetBounds(m, S(102), S(w) - m * 2, S(452));
            view.Text = Encoding.UTF8.GetString(Assets.Get(Assets.ResPolicy));

            RButton export = Btn("导出为 .py 文件…", m + S(396), S(54), S(190), false);
            export.Click += delegate
            {
                using (SaveFileDialog d = new SaveFileDialog())
                {
                    d.FileName = "gx9_setpolicy.py";
                    d.Filter = "Python 脚本 (*.py)|*.py|所有文件 (*.*)|*.*";
                    if (d.ShowDialog(this) != DialogResult.OK) return;
                    File.WriteAllBytes(d.FileName, Assets.Get(Assets.ResPolicy));
                    MessageBox.Show(this, "已导出：" + d.FileName, "完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
                }
            };

            p.Controls.Add(Lbl("gx9_setpolicy.py 已集成在 exe 中；这里可以查看和导出原始脚本。", m, S(20), S(w) - m * 2, true));
            p.Controls.Add(export);
            p.Controls.Add(view);
            return p;
        }

        TabPage BuildRecoveryTab()
        {
            TabPage p = NewTab("备份 / 恢复");
            int m = S(18);
            int width = S(w) - m * 2;
            p.Controls.Add(Lbl("写卡自动备份与恢复（恢复前会再次自动备份当前卡内容）", m, S(14), width, true));
            Label tip = Lbl("每次写卡前会自动把旧文件备份到「文档\\NOVA-GX9 备份\\自动备份」。选一条记录可恢复到那次写卡前（只能恢复到同一张卡）。", m, S(44), width, false);
            tip.Height = S(52);
            p.Controls.Add(tip);

            ListBox list = new ListBox();
            list.Font = T.FSmall;
            list.IntegralHeight = false;
            list.SetBounds(m, S(102), width, S(280));
            p.Controls.Add(list);

            Label detail = Lbl("", m, S(390), width, false);
            detail.Height = S(64);
            p.Controls.Add(detail);

            List<TxInfo> txs = new List<TxInfo>();
            MethodInvoker refreshList = delegate
            {
                txs = CardTx.ListAll();
                list.Items.Clear();
                foreach (TxInfo ti in txs)
                {
                    string state = ti.State == "committed" ? "已完成" : (ti.State == "rolledback" ? "已回滚" : (ti.State == "open" ? "未完成（可恢复）" : ti.State));
                    list.Items.Add((ti.Created == "" ? "" : ti.Created + "  ") + "[" + state + "]  " + ti.Purpose + "  ·  " + ti.EntryCount + " 项  ·  " + ti.Root);
                }
                detail.Text = txs.Count == 0 ? "还没有自动备份记录。" : "共 " + txs.Count + " 条记录。";
            };
            list.SelectedIndexChanged += delegate
            {
                if (list.SelectedIndex < 0 || list.SelectedIndex >= txs.Count) return;
                TxInfo ti = txs[list.SelectedIndex];
                detail.Text = "时间：" + ti.Created + "　用途：" + ti.Purpose + "　状态：" + ti.State +
                    "\r\n备份目录：" + ti.Dir + "\r\n卷：" + ti.Format + "  序列号 " + ti.Serial.ToString("x8") + "  " + Fs.FormatSize(ti.Total) +
                    "　改动项：" + ti.EntryCount;
            };

            RButton refresh = Btn("刷新列表", m, S(470), S(120), false);
            RButton restore = Btn("恢复选中备份到 SD 卡…", m + S(132), S(470), S(260), true);
            RButton open = Btn("打开备份文件夹", m + S(404), S(470), S(170), false);
            p.Controls.Add(refresh);
            p.Controls.Add(restore);
            p.Controls.Add(open);
            refresh.Click += delegate { refreshList(); };
            open.Click += delegate
            {
                try { Directory.CreateDirectory(CardTx.TxRoot); Fs.OpenFolder(CardTx.TxRoot); }
                catch (Exception ex) { MessageBox.Show(this, ex.Message, "打开失败", MessageBoxButtons.OK, MessageBoxIcon.Error); }
            };
            restore.Click += delegate
            {
                if (list.SelectedIndex < 0 || list.SelectedIndex >= txs.Count)
                {
                    MessageBox.Show(this, "请先在列表里选择一条备份记录。", "未选择", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return;
                }
                if (main.S.Preview)
                {
                    MessageBox.Show(this, "预览模式：不会向真实 SD 卡恢复备份。", "预览模式", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return;
                }
                if (main.S.Card == null)
                {
                    MessageBox.Show(this, "请先在主界面第 2 步选择相机 SD 卡。", "未选择 SD 卡", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
                TxInfo ti = txs[list.SelectedIndex];
                if (MessageBox.Show(this,
                    "将把 SD 卡恢复到这次写卡前：" + ti.Created + " · " + ti.Purpose +
                    "\r\n目标卡：" + main.S.CardRoot + "\r\n\r\n恢复前会先自动备份当前卡上的相关文件。确定继续吗？",
                    "确认恢复写卡前", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes) return;
                Cursor = Cursors.WaitCursor;
                try
                {
                    string msg;
                    bool ok = CardTx.Restore(ti.Dir, main.S.CardRoot, out msg);
                    MessageBox.Show(this, msg, ok ? "恢复完成" : "恢复未完成", MessageBoxButtons.OK,
                        ok ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
                    refreshList();
                }
                catch (Exception ex)
                {
                    MessageBox.Show(this, "恢复失败：" + ex.Message, "恢复失败", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
                finally { Cursor = Cursors.Default; }
            };
            refreshList();
            return p;
        }

        TabPage BuildUpdateTab()
        {
            TabPage p = NewTab("自动更新");
            int m = S(18);
            int width = S(w) - m * 2;
            Label current = Lbl("", m, S(8), width, true);
            current.Height = S(54);
            p.Controls.Add(current);
            MethodInvoker refreshCurrent = delegate
            {
                try
                {
                    PayloadInfo ldr = Payload.GetLdrInfo();
                    PayloadInfo ui = Payload.GetUiInfo();
                    RouteSpec lite = RouteSpec.For(NovaRoute.Lite);
                    RouteSpec max = RouteSpec.For(NovaRoute.Max);
                    current.Text = "NOVA Lite：" + ldr.Source + " · " + ldr.Tag +
                        "（LDR " + Fs.ShortHash(ldr.Sha) + " / UI " + Fs.ShortHash(ui.Sha) + "，LUT 上限 " + lite.LutLimit + "）" +
                        "\r\nNOVA Max：" + Payload.MaxStatusText() + "（LUT 上限 " + max.LutLimit + "）";
                }
                catch (Exception ex) { current.Text = "读取当前载荷失败：" + ex.Message; }
            };
            refreshCurrent();

            Label routeLbl = Lbl("更新路线：", m, S(68), S(86), false);
            p.Controls.Add(routeLbl);
            ComboBox routeBox = new ComboBox();
            routeBox.DropDownStyle = ComboBoxStyle.DropDownList;
            routeBox.Font = T.FBody;
            routeBox.Items.Add("NOVA Lite（本项目）");
            routeBox.Items.Add("NOVA Max（上游 xwx-maker/nova）");
            routeBox.SelectedIndex = main != null && main.S.Route == NovaRoute.Max ? 1 : 0;
            routeBox.SetBounds(m + S(90), S(64), S(300), S(26));
            p.Controls.Add(routeBox);

            CheckBox auto = new CheckBox();
            auto.Text = "启动时自动检查并下载两条路线的最新运行卡载荷（需要联网）";
            auto.Font = T.FBody;
            auto.AutoSize = false;
            auto.Checked = UpdateService.AutoCheckEnabled;
            auto.SetBounds(m, S(100), width, S(26));
            auto.CheckedChanged += delegate { UpdateService.AutoCheckEnabled = auto.Checked; };
            p.Controls.Add(auto);

            Label hint = Lbl("只更新运行卡载荷（Lite：GX9LDR.BIN / NOVAUI.BIN；Max：再加 NOVALUTS.BIN），不替换 exe，也不下载引导固件。也可以把新版本文件放到程序旁/上级目录的文件夹，工具会自动识别最高版本。", m, S(128), width, false);
            hint.Height = S(42);
            p.Controls.Add(hint);

            RButton check = Btn("检查最新 Release", m, S(176), S(180), true);
            RButton dl = Btn("下载并校验最新运行文件", m + S(192), S(176), S(240), false);
            RButton open = Btn("打开更新目录", m + S(444), S(176), S(160), false);
            dl.Enabled = false;
            p.Controls.Add(check);
            p.Controls.Add(dl);
            p.Controls.Add(open);

            TextBox log = new TextBox();
            log.Multiline = true;
            log.ReadOnly = true;
            log.ScrollBars = ScrollBars.Vertical;
            log.Font = T.FMono;
            log.BackColor = Color.White;
            log.SetBounds(m, S(226), width, S(340));
            log.Text = "选择路线后点击「检查最新 Release」；启动时自动更新可勾选上方选项。\r\n当前程序 v" + Consts.AppVersion + "，NOVA Lite 内置载荷 " + Consts.EmbeddedReleaseTag + "；NOVA Max 会自动检测附近文件或从上游最新 Release 获取。";
            p.Controls.Add(log);

            ReleaseInfo latest = null;
            NovaRoute latestRoute = NovaRoute.Lite;
            routeBox.SelectedIndexChanged += delegate
            {
                latest = null;
                dl.Enabled = false;
            };
            check.Click += delegate
            {
                NovaRoute route = routeBox.SelectedIndex == 1 ? NovaRoute.Max : NovaRoute.Lite;
                check.Enabled = false;
                Cursor = Cursors.WaitCursor;
                Application.DoEvents();
                try
                {
                    latest = UpdateService.CheckLatest(route);
                    latestRoute = route;
                    string detail;
                    bool avail = UpdateService.IsUpdateAvailable(route, latest, out detail);
                    StringBuilder sb = new StringBuilder();
                    sb.AppendLine("更新路线：" + RouteSpec.For(route).Label);
                    sb.AppendLine("最新 Release：" + latest.Tag);
                    sb.AppendLine("名称：" + latest.Name);
                    sb.AppendLine("发布：" + latest.PublishedAt);
                    sb.AppendLine("页面：" + latest.HtmlUrl);
                    sb.AppendLine();
                    foreach (ReleaseAssetInfo a in latest.Assets)
                        sb.AppendLine("  " + a.Name + "  " + Fs.FormatSize(a.Size) + (a.Sha == "" ? "" : "  " + Fs.ShortHash(a.Sha)));
                    sb.AppendLine();
                    sb.AppendLine(detail);
                    log.Text = sb.ToString();
                    bool hasAll = true;
                    foreach (RouteFileSpec f in RouteSpec.For(route).Files)
                        if (latest.Find(f.Name) == null) hasAll = false;
                    dl.Enabled = avail && hasAll;
                }
                catch (Exception ex)
                {
                    log.Text = "检查失败：" + ex.Message + "\r\n请检查网络连接（GitHub API 可能需要代理/重试）。";
                    dl.Enabled = false;
                }
                finally
                {
                    Cursor = Cursors.Default;
                    check.Enabled = true;
                }
            };
            dl.Click += delegate
            {
                if (latest == null) return;
                dl.Enabled = false;
                check.Enabled = false;
                Cursor = Cursors.WaitCursor;
                try
                {
                    log.AppendText("\r\n开始下载并校验…\r\n");
                    string res = UpdateService.DownloadPayload(latestRoute, latest, delegate (string s)
                    {
                        log.AppendText(s + "\r\n");
                        Application.DoEvents();
                    });
                    log.AppendText("\r\n" + res + "\r\n");
                    refreshCurrent();
                    if (main != null) main.UpdateHeaderVersion();
                }
                catch (Exception ex)
                {
                    log.AppendText("\r\n更新失败：" + ex.Message + "\r\n");
                }
                finally
                {
                    Cursor = Cursors.Default;
                    check.Enabled = true;
                }
            };
            open.Click += delegate
            {
                try { Directory.CreateDirectory(UpdateService.UpdateRoot); Fs.OpenFolder(UpdateService.UpdateRoot); }
                catch (Exception ex) { MessageBox.Show(this, ex.Message, "打开失败", MessageBoxButtons.OK, MessageBoxIcon.Error); }
            };
            return p;
        }

        TabPage BuildChangelogTab()
        {
            TabPage p = NewTab("更新日志");
            int m = S(18);
            int width = S(w) - m * 2;
            int listW = S(236);

            List<ReleaseNoteEntry> entries;
            string intro = ReleaseNotes.ReadIntro(out entries);
            Label introLabel = Lbl(string.IsNullOrEmpty(intro) ? "选择版本查看该版本的更新说明。" : intro,
                m, S(12), width, false);
            introLabel.Font = T.FSmall;
            introLabel.ForeColor = T.Text2;
            introLabel.Height = S(46);
            p.Controls.Add(introLabel);

            ListBox list = new ListBox();
            list.Font = T.FBody;
            list.BorderStyle = BorderStyle.FixedSingle;
            list.IntegralHeight = false;
            list.BackColor = Color.White;
            list.ForeColor = T.Text;
            list.SetBounds(m, S(64), listW, S(430));
            p.Controls.Add(list);

            RichTextBox view = new RichTextBox();
            view.ReadOnly = true;
            view.BorderStyle = BorderStyle.None;
            view.ScrollBars = RichTextBoxScrollBars.Vertical;
            view.WordWrap = true;
            view.DetectUrls = false;
            view.Font = T.F(10.5f, FontStyle.Regular);
            view.BackColor = Color.White;
            view.ForeColor = T.Text;
            view.TabStop = false;
            view.SetBounds(m + listW + S(14), S(64), Math.Max(100, width - listW - S(14)), S(430));
            p.Controls.Add(view);

            foreach (ReleaseNoteEntry e in entries) list.Items.Add(e.Heading);
            list.SelectedIndexChanged += delegate
            {
                int i = list.SelectedIndex;
                if (i < 0 || i >= entries.Count) return;
                TextViewDialog.FillBox(view, entries[i].Text);
                view.Select(0, 0);
                view.SelectionLength = 0;
            };
            if (entries.Count > 0) list.SelectedIndex = 0;

            RButton open = Btn("在独立窗口打开…", m, S(506), S(190), false);
            open.Click += delegate
            {
                using (ChangelogDialog d = new ChangelogDialog())
                {
                    d.ShowDialog(this);
                }
            };
            p.Controls.Add(open);

            Label tip = Lbl("NOVA Lite / NOVA Max 两条路线均可从本地目录或在线 Release 更新；内容来自仓库内各版本 RELEASE_NOTES 与 CHANGELOG。", m + S(204), S(514), Math.Max(100, width - S(204)), false);
            tip.Font = T.FSmall;
            tip.ForeColor = T.Muted;
            tip.Height = S(36);
            p.Controls.Add(tip);
            return p;
        }

        TabPage BuildAboutTab()
        {
            TabPage p = NewTab("关于");
            int m = S(20);

            Label l = new Label();
            l.Font = T.FBody;
            l.ForeColor = T.Text;
            l.AutoSize = false;
            l.SetBounds(m, S(22), S(w) - m * 2, S(430));
            l.Text =
                Consts.AppName + "  v" + Consts.AppVersion + "\r\n\r\n" +
                "可选两条固件路线（底包相同，只互换 SD 卡根运行文件）：\r\n" +
                "· NOVA Lite（本项目）：" + RouteSpec.For(NovaRoute.Lite).Version + "\r\n" +
                "  GX9LDR.BIN / NOVAUI.BIN（AGPL-3.0，内置并支持本地/在线更新）\r\n" +
                "· NOVA Max（上游 xwx-maker/nova）：" + RouteSpec.For(NovaRoute.Max).Version + "\r\n" +
                "  GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN（AGPL-3.0，支持本地目录自动检测或从上游最新 Release 下载）\r\n" +
                "适用机型：Panasonic Lumix DC-GX9 / GX7 Mark III（MC282），官方固件 Ver. 1.5\r\n\r\n" +
                "GitHub 项目地址：\r\n" +
                "· 本项目（FuchaZ）：" + Consts.ProjectUrl + "\r\n" +
                "· 上游项目（xwx-maker/nova）：https://github.com/xwx-maker/nova/tree/nova-gx9\r\n" +
                "特别感谢：@JQK 对本工具源码的贡献！\r\n\r\n" +
                "另集成：gx9_setpolicy.py（GPLv3，来自 hoangphi01/novax9 v0.1.0）\r\n" +
                "首次安装涉及 EEPROM 修改和修改版引导固件刷写，风险由使用者自行承担。";
            p.Controls.Add(l);

            LinkLabel link = new LinkLabel();
            link.Text = "本项目 GitHub：" + Consts.ProjectUrl;
            link.Font = T.FBody;
            link.SetBounds(m, S(466), S(700), S(24));
            link.LinkClicked += delegate
            {
                try { System.Diagnostics.Process.Start(Consts.ProjectUrl); }
                catch { }
            };
            p.Controls.Add(link);

            LinkLabel upLink = new LinkLabel();
            upLink.Text = "上游项目 GitHub：https://github.com/xwx-maker/nova/tree/nova-gx9";
            upLink.Font = T.FBody;
            upLink.SetBounds(m, S(492), S(700), S(24));
            upLink.LinkClicked += delegate
            {
                try { System.Diagnostics.Process.Start("https://github.com/xwx-maker/nova/tree/nova-gx9"); }
                catch { }
            };
            p.Controls.Add(upLink);

            Label thanks = new Label();
            thanks.Text = "特别感谢：@JQK 的工具源码贡献";
            thanks.Font = T.FBodyBold;
            thanks.ForeColor = T.Accent;
            thanks.AutoSize = false;
            thanks.SetBounds(m, S(522), S(500), S(24));
            p.Controls.Add(thanks);

            LinkButton notes = new LinkButton();
            notes.Text = "查看各版本更新日志";
            notes.Font = T.FBodyBold;
            notes.FillColor = T.Bg;
            notes.SetBounds(m, S(554), S(220), S(26));
            notes.Click += delegate
            {
                using (ChangelogDialog d = new ChangelogDialog())
                {
                    d.ShowDialog(this);
                }
            };
            p.Controls.Add(notes);
            return p;
        }
    }
}
