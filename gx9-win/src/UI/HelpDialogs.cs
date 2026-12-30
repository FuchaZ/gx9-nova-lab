using System;
using System.Collections.Generic;
using System.Drawing;
using System.Text;
using System.Windows.Forms;

namespace NovaGx9
{
    /// <summary>使用说明窗口：按路线分标签显示独立说明，默认选中程序当前固件路线，并可打开更新日志。</summary>
    /// <summary>使用说明窗口：单固件说明 + 更新日志入口。</summary>
    class HelpDialog : Form
    {
        Label topLabel;
        Label tip;
        Panel bottom;
        RButton closeButton;
        RButton changelogButton;
        RButton guideButton;
        RichTextBox box;

        public HelpDialog()
        {
            Text = "使用说明 · NOVA GX9";
            ClientSize = new Size(T.Px(940), T.Px(720));
            FormBorderStyle = FormBorderStyle.Sizable;
            StartPosition = FormStartPosition.CenterParent;
            MinimizeBox = false;
            MaximizeBox = true;
            ShowInTaskbar = false;
            MinimumSize = new Size(T.Px(700), T.Px(520));
            Font = T.FBody;
            BackColor = Color.White;
            AutoScaleMode = AutoScaleMode.None;

            Panel top = new Panel();
            top.Dock = DockStyle.Top;
            top.Height = T.Px(64);
            top.BackColor = Color.White;
            topLabel = new Label();
            topLabel.Font = T.FBody;
            topLabel.ForeColor = T.Text;
            topLabel.AutoSize = false;
            topLabel.UseMnemonic = false;
            topLabel.BackColor = Color.White;
            topLabel.SetBounds(T.Px(24), T.Px(12), Math.Max(100, ClientSize.Width - T.Px(48)), T.Px(42));
            topLabel.Text = VersionLine() + "\r\n单一固件：GX9LDR.BIN + NOVAUI.BIN；可选内置胶卷库 NOVALUTS.BIN（56 款）。";
            top.Controls.Add(topLabel);
            top.Resize += delegate
            {
                topLabel.Width = Math.Max(100, top.ClientSize.Width - T.Px(48));
            };

            Panel center = new Panel();
            center.Dock = DockStyle.Fill;
            center.BackColor = Color.White;
            center.Padding = new Padding(T.Px(18), T.Px(4), T.Px(18), T.Px(6));
            center.Controls.Add(BuildHelpPage("使用说明", LoadHelp(Assets.ResHelp, "NOVA GX9 使用说明")));

            bottom = new Panel();
            bottom.Dock = DockStyle.Bottom;
            bottom.Height = T.Px(58);
            bottom.BackColor = Color.White;

            changelogButton = new RButton();
            changelogButton.Text = "查看更新日志…";
            changelogButton.Font = T.FBodyBold;
            changelogButton.Normal = Color.White;
            changelogButton.Hover = Color.FromArgb(241, 245, 249);
            changelogButton.Down = Color.FromArgb(226, 232, 240);
            changelogButton.Border = Color.FromArgb(203, 213, 225);
            changelogButton.ForeColor = Color.FromArgb(51, 65, 85);
            changelogButton.Size = new Size(T.Px(160), T.Px(38));
            changelogButton.Click += delegate
            {
                using (ChangelogDialog d = new ChangelogDialog())
                {
                    d.ShowDialog(this);
                }
            };
            bottom.Controls.Add(changelogButton);

            guideButton = new RButton();
            guideButton.Text = "打开图文部署教程";
            guideButton.Font = T.FBodyBold;
            guideButton.Normal = Color.White;
            guideButton.Hover = Color.FromArgb(241, 245, 249);
            guideButton.Down = Color.FromArgb(226, 232, 240);
            guideButton.Border = Color.FromArgb(203, 213, 225);
            guideButton.ForeColor = Color.FromArgb(51, 65, 85);
            guideButton.Size = new Size(T.Px(150), T.Px(38));
            guideButton.Click += delegate { OpenGuide(); };
            bottom.Controls.Add(guideButton);

            closeButton = new RButton();
            closeButton.Text = "关闭";
            closeButton.Size = new Size(T.Px(120), T.Px(38));
            closeButton.Click += delegate { Close(); };
            bottom.Controls.Add(closeButton);

            tip = new Label();
            tip.Text = "F1 打开本说明 · Ctrl+C 复制全文 · 可开图文教程与更新日志";
            tip.Font = T.FSmall;
            tip.ForeColor = T.Muted;
            tip.AutoSize = false;
            tip.AutoEllipsis = true;
            tip.UseMnemonic = false;
            bottom.Controls.Add(tip);

            EventHandler layoutBottom = delegate
            {
                int margin = T.Px(20);
                int y = T.Px(10);
                closeButton.Location = new Point(Math.Max(margin, bottom.ClientSize.Width - margin - closeButton.Width), y);
                changelogButton.Location = new Point(margin, y);
                guideButton.Location = new Point(changelogButton.Right + T.Px(10), y);
                int tipLeft = guideButton.Right + T.Px(12);
                tip.SetBounds(tipLeft, T.Px(18),
                    Math.Max(0, closeButton.Left - T.Px(10) - tipLeft), T.Px(22));
            };
            bottom.Resize += layoutBottom;
            CancelButton = closeButton;

            Controls.Add(center);
            Controls.Add(top);
            Controls.Add(bottom);
            layoutBottom(this, EventArgs.Empty);
        }

        static string VersionLine()
        {
            string v = RouteSpec.Current.Version ?? "";
            return v.StartsWith(RouteSpec.Label, StringComparison.Ordinal) ? v : RouteSpec.Label + " · " + v;
        }

        void OpenGuide()
        {
            string path = Locator.FindGuide();
            if (path == "")
            {
                MessageBox.Show(this,
                    "没有在程序目录或上一级文件夹找到「图文部署教程.html / .md」。\r\n\r\n" +
                    "分享包里的图文教程与程序位于同一级文件夹时会自动找到（例如「01-安装工具」的上一级）。\r\n" +
                    "完整文字说明可直接使用本窗口；或点主界面底部/工具箱里的项目主页查看在线文档。",
                    "图文部署教程", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            try
            {
                System.Diagnostics.Process.Start(path);
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "无法打开教程：" + ex.Message + "\r\n\r\n路径：" + path,
                    "图文部署教程", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        Panel BuildHelpPage(string title, string text)
        {
            box = new RichTextBox();
            box.ReadOnly = true;
            box.BorderStyle = BorderStyle.None;
            box.ScrollBars = RichTextBoxScrollBars.Vertical;
            box.WordWrap = true;
            box.DetectUrls = false;
            box.Font = T.F(10.5f, FontStyle.Regular);
            box.BackColor = Color.White;
            box.ForeColor = T.Text;
            box.TabStop = false;
            box.Dock = DockStyle.Fill;
            TextViewDialog.FillBox(box, text);
            box.Select(0, 0);
            box.SelectionLength = 0;

            Panel pad = new Panel();
            pad.Dock = DockStyle.Fill;
            pad.Padding = new Padding(T.Px(24), T.Px(16), T.Px(12), T.Px(10));
            pad.BackColor = Color.White;
            pad.Controls.Add(box);
            pad.Tag = box;
            return pad;
        }

        static string LoadHelp(string res, string title)
        {
            try
            {
                return Encoding.UTF8.GetString(Assets.Get(res));
            }
            catch
            {
                return title + "\r\n\r\n内置说明文件缺失，请重新下载完整的 exe。";
            }
        }

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            if (keyData == (Keys.Control | Keys.C) && box != null && box.SelectionLength == 0)
            {
                try
                {
                    box.SelectAll();
                    box.Copy();
                }
                catch { }
                box.Select(0, 0);
                box.SelectionLength = 0;
                return true;
            }
            return base.ProcessCmdKey(ref msg, keyData);
        }
    }

    /// <summary>更新日志窗口：左侧选择版本，右侧显示该版本更新说明。</summary>
    class ChangelogDialog : Form
    {
        List<ReleaseNoteEntry> entries;
        ListBox list;
        RichTextBox view;
        Label header;
        Panel top;
        Panel bottom;
        RButton closeButton;
        Label tip;

        public ChangelogDialog()
        {
            Text = "NOVA GX9 更新日志";
            ClientSize = new Size(T.Px(940), T.Px(660));
            FormBorderStyle = FormBorderStyle.Sizable;
            StartPosition = FormStartPosition.CenterParent;
            MinimizeBox = false;
            MaximizeBox = true;
            ShowInTaskbar = false;
            MinimumSize = new Size(T.Px(700), T.Px(480));
            Font = T.FBody;
            BackColor = Color.White;
            AutoScaleMode = AutoScaleMode.None;

            top = new Panel();
            top.Dock = DockStyle.Top;
            top.Height = T.Px(64);
            top.BackColor = Color.White;
            header = new Label();
            header.Font = T.FSmall;
            header.ForeColor = T.Text2;
            header.AutoSize = false;
            header.UseMnemonic = false;
            header.BackColor = Color.White;
            header.SetBounds(T.Px(24), T.Px(12), Math.Max(100, ClientSize.Width - T.Px(48)), T.Px(44));
            top.Controls.Add(header);
            top.Resize += delegate
            {
                header.Width = Math.Max(100, top.ClientSize.Width - T.Px(48));
            };

            Panel center = new Panel();
            center.Dock = DockStyle.Fill;
            center.BackColor = Color.White;

            Panel left = new Panel();
            left.Dock = DockStyle.Left;
            left.Width = T.Px(250);
            left.Padding = new Padding(T.Px(20), T.Px(6), T.Px(8), T.Px(8));
            left.BackColor = Color.White;

            list = new ListBox();
            list.Dock = DockStyle.Fill;
            list.Font = T.FBody;
            list.BorderStyle = BorderStyle.FixedSingle;
            list.IntegralHeight = false;
            list.BackColor = Color.White;
            list.ForeColor = T.Text;
            list.SelectedIndexChanged += delegate (object s, EventArgs e) { ShowSelected(); };
            left.Controls.Add(list);

            Panel right = new Panel();
            right.Dock = DockStyle.Fill;
            right.Padding = new Padding(T.Px(10), T.Px(6), T.Px(18), T.Px(8));
            right.BackColor = Color.White;

            view = new RichTextBox();
            view.Dock = DockStyle.Fill;
            view.ReadOnly = true;
            view.BorderStyle = BorderStyle.None;
            view.ScrollBars = RichTextBoxScrollBars.Vertical;
            view.WordWrap = true;
            view.DetectUrls = false;
            view.Font = T.F(10.5f, FontStyle.Regular);
            view.BackColor = Color.White;
            view.ForeColor = T.Text;
            view.TabStop = false;
            right.Controls.Add(view);

            center.Controls.Add(right);
            center.Controls.Add(left);

            bottom = new Panel();
            bottom.Dock = DockStyle.Bottom;
            bottom.Height = T.Px(58);
            bottom.BackColor = Color.White;

            closeButton = new RButton();
            closeButton.Text = "关闭";
            closeButton.Size = new Size(T.Px(120), T.Px(38));
            closeButton.Click += delegate { Close(); };
            bottom.Controls.Add(closeButton);

            tip = new Label();
            tip.Text = "选择左侧版本查看对应更新说明；Ctrl+C 可复制整段文字。";
            tip.Font = T.FSmall;
            tip.ForeColor = T.Muted;
            tip.AutoSize = false;
            tip.AutoEllipsis = true;
            tip.UseMnemonic = false;
            bottom.Controls.Add(tip);

            EventHandler layoutBottom = delegate
            {
                int margin = T.Px(20);
                closeButton.Location = new Point(Math.Max(margin, bottom.ClientSize.Width - margin - closeButton.Width), T.Px(10));
                tip.SetBounds(margin, T.Px(18), Math.Max(0, closeButton.Left - T.Px(10) - margin), T.Px(22));
            };
            bottom.Resize += layoutBottom;
            CancelButton = closeButton;

            Controls.Add(center);
            Controls.Add(top);
            Controls.Add(bottom);
            layoutBottom(this, EventArgs.Empty);

            List<ReleaseNoteEntry> loaded;
            string intro = ReleaseNotes.ReadIntro(out loaded);
            entries = loaded;
            string lines = intro == "" ? "" : intro.Replace("\r\n", " ");
            header.Text = lines.Length > 0 ? lines : "选择左侧版本查看更新说明。";
            foreach (ReleaseNoteEntry e in entries) list.Items.Add(e.Heading);
            if (entries.Count > 0) list.SelectedIndex = 0;
        }

        void ShowSelected()
        {
            int i = list.SelectedIndex;
            if (i < 0 || i >= entries.Count) return;
            TextViewDialog.FillBox(view, entries[i].Text);
            view.Select(0, 0);
            view.SelectionLength = 0;
        }

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            if (keyData == (Keys.Control | Keys.C) && view.SelectionLength == 0)
            {
                try
                {
                    view.SelectAll();
                    view.Copy();
                }
                catch { }
                view.Select(0, 0);
                view.SelectionLength = 0;
                return true;
            }
            return base.ProcessCmdKey(ref msg, keyData);
        }
    }
}
