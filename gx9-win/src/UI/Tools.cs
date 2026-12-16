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

        public TextViewDialog(string title, string text)
        {
            Text = title;
            ClientSize = new Size(T.Px(760), T.Px(560));
            FormBorderStyle = FormBorderStyle.Sizable;
            StartPosition = FormStartPosition.CenterParent;
            MinimizeBox = false;
            Font = T.FBody;
            BackColor = T.Bg;
            AutoScaleMode = AutoScaleMode.None;

            TextBox box = new TextBox();
            box.Multiline = true;
            box.ReadOnly = true;
            box.ScrollBars = ScrollBars.Both;
            box.WordWrap = true;
            box.Font = T.FBody;
            box.BackColor = Color.White;
            box.ForeColor = T.Text;
            box.BorderStyle = BorderStyle.FixedSingle;
            box.Text = text;
            box.Dock = DockStyle.Fill;

            Panel bottom = new Panel();
            bottom.Dock = DockStyle.Bottom;
            bottom.Height = T.Px(58);
            bottom.BackColor = Color.White;
            RButton close = new RButton();
            close.Text = "关闭";
            close.Size = new Size(T.Px(120), T.Px(38));
            close.Location = new Point(ClientSize.Width - T.Px(140), T.Px(10));
            close.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            close.Click += delegate { Close(); };
            bottom.Controls.Add(close);

            Panel pad = new Panel();
            pad.Dock = DockStyle.Fill;
            pad.Padding = new Padding(T.Px(16));
            pad.BackColor = T.Bg;
            pad.Controls.Add(box);

            Controls.Add(pad);
            Controls.Add(bottom);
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

        public ToolsDialog(MainForm m)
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

            tabs.TabPages.Add(BuildLutTab());
            tabs.TabPages.Add(BuildPolicyTab());
            tabs.TabPages.Add(BuildHashTab());
            tabs.TabPages.Add(BuildScriptTab());
            tabs.TabPages.Add(BuildRecoveryTab());
            tabs.TabPages.Add(BuildUpdateTab());
            tabs.TabPages.Add(BuildAboutTab());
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

        TabPage BuildLutTab()
        {
            TabPage p = NewTab("LUT 烘焙");
            int m = S(20);
            int browseW = S(104);
            int fieldW = S(w) - m * 2 - browseW - S(10);

            p.Controls.Add(Lbl("把 .cube 文件夹烘焙成相机用的 .S5L（17³，22,660 字节）", m, S(18), fieldW + browseW, true));
            p.Controls.Add(Lbl("来源文件夹", m, S(58), fieldW, false));
            TextBox src = Txt("", m, S(84), fieldW);
            p.Controls.Add(src);
            RButton bs = Btn("浏览…", m + fieldW + S(10), S(84), browseW, false);
            p.Controls.Add(bs);

            p.Controls.Add(Lbl("输出文件夹", m, S(128), fieldW, false));
            TextBox dst = Txt(main.S.Card == null ? "" : Path.Combine(main.S.CardRoot, "LUTS"), m, S(154), fieldW);
            p.Controls.Add(dst);
            RButton bd = Btn("浏览…", m + fieldW + S(10), S(154), browseW, false);
            p.Controls.Add(bd);

            p.Controls.Add(Lbl("起始槽位（自动跳过已占用）", m, S(198), fieldW, false));
            NumericUpDown start = new NumericUpDown();
            start.Minimum = 1;
            start.Maximum = 64;
            start.Value = 1;
            start.Font = T.FBody;
            start.SetBounds(m, S(224), S(90), S(30));
            p.Controls.Add(start);

            TextBox log = new TextBox();
            log.Multiline = true;
            log.ReadOnly = true;
            log.ScrollBars = ScrollBars.Vertical;
            log.Font = T.FMono;
            log.BackColor = Color.White;
            log.SetBounds(m, S(276), S(w) - m * 2, S(310));
            p.Controls.Add(log);

            RButton bake = Btn("开始烘焙", m + S(110), S(220), S(160), true);
            bake.Click += delegate
            {
                log.Text = "";
                try
                {
                    if (!Directory.Exists(src.Text)) { log.Text = "来源文件夹不存在。"; return; }
                    if (dst.Text.Length == 0) { log.Text = "请选择输出文件夹。"; return; }
                    Directory.CreateDirectory(dst.Text);
                    List<string> files = new List<string>(Directory.GetFiles(src.Text, "*.cube"));
                    files.Sort(StringComparer.OrdinalIgnoreCase);
                    if (files.Count == 0) { log.Text = "文件夹里没有 .cube 文件。"; return; }
                    int slot = (int)start.Value;
                    int ok = 0;
                    foreach (string f in files)
                    {
                        if (slot > 64) { log.AppendText("槽位已满，剩余文件跳过。\r\n"); break; }
                        try
                        {
                            LutBaker.Cube cube = LutBaker.ReadCube(f);
                            byte[] blob = LutBaker.MakeS5L(cube, null, 17, cube.PhotoStyle);
                            string outPath = Path.Combine(dst.Text, slot + ".S5L");
                            File.WriteAllBytes(outPath, blob);
                            LutBaker.InspectResult info = LutBaker.Inspect(outPath);
                            log.AppendText(Path.GetFileName(f) + "  →  " + slot + ".S5L  " + blob.Length + " B  " +
                                (info.Ok ? "OK" : "检查失败") + "\r\n");
                            slot++;
                            ok++;
                        }
                        catch (Exception ex)
                        {
                            log.AppendText(Path.GetFileName(f) + "  → 失败：" + ex.Message + "\r\n");
                        }
                    }
                    log.AppendText("\r\n完成：成功 " + ok + " 个，输出目录 " + dst.Text + "\r\n");
                }
                catch (Exception ex)
                {
                    log.Text = "出错：" + ex.Message;
                }
            };
            p.Controls.Add(bake);

            bs.Click += delegate
            {
                using (FolderBrowserDialog d = new FolderBrowserDialog())
                {
                    if (d.ShowDialog(this) == DialogResult.OK) src.Text = d.SelectedPath;
                }
            };
            bd.Click += delegate
            {
                using (FolderBrowserDialog d = new FolderBrowserDialog())
                {
                    if (d.ShowDialog(this) == DialogResult.OK) dst.Text = d.SelectedPath;
                }
            };
            return p;
        }

        TabPage BuildPolicyTab()
        {
            TabPage p = NewTab("EEPROM 解锁");
            int m = S(20);
            int browseW = S(104);
            int fieldW = S(w) - m * 2 - browseW - S(10);

            p.Controls.Add(Lbl("检查 GX9F.TXT，并把 policy 0x0000 改成 0x0001（只改磁盘上的副本）", m, S(18), S(w) - m * 2, true));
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
                    if (Fs.EqualsHash(sha, Consts.LdrSha)) info += "✓ 这是 GX9LDR.BIN 运行引导。";
                    else if (Fs.EqualsHash(sha, Consts.UiSha)) info += "✓ 这是 NOVAUI.BIN 界面文件。";
                    else if (Fs.EqualsHash(sha, Consts.BootSha)) info += "✓ 这是修改版引导固件 GX9__V15.bin。";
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

            ComboBox pick = new ComboBox();
            pick.DropDownStyle = ComboBoxStyle.DropDownList;
            pick.Font = T.FBody;
            pick.Items.Add("gx9_setpolicy.py（EEPROM 解锁脚本）");
            pick.Items.Add("bake_s5l_gx9.py（LUT 烘焙脚本）");
            pick.SelectedIndex = 0;
            pick.SetBounds(m, S(58), S(380), S(30));

            TextBox view = new TextBox();
            view.Multiline = true;
            view.ReadOnly = true;
            view.ScrollBars = ScrollBars.Both;
            view.WordWrap = false;
            view.Font = T.FMono;
            view.BackColor = Color.White;
            view.SetBounds(m, S(102), S(w) - m * 2, S(452));
            view.Text = Encoding.UTF8.GetString(Assets.Get(Assets.ResPolicy));

            pick.SelectedIndexChanged += delegate
            {
                view.Text = Encoding.UTF8.GetString(Assets.Get(pick.SelectedIndex == 0 ? Assets.ResPolicy : Assets.ResBake));
            };

            RButton export = Btn("导出为 .py 文件…", m + S(396), S(54), S(190), false);
            export.Click += delegate
            {
                using (SaveFileDialog d = new SaveFileDialog())
                {
                    d.FileName = pick.SelectedIndex == 0 ? "gx9_setpolicy.py" : "bake_s5l_gx9.py";
                    d.Filter = "Python 脚本 (*.py)|*.py|所有文件 (*.*)|*.*";
                    if (d.ShowDialog(this) != DialogResult.OK) return;
                    File.WriteAllBytes(d.FileName, Assets.Get(pick.SelectedIndex == 0 ? Assets.ResPolicy : Assets.ResBake));
                    MessageBox.Show(this, "已导出：" + d.FileName, "完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
                }
            };

            p.Controls.Add(Lbl("两个小程序已集成在 exe 中；这里可以查看和导出原始脚本。", m, S(20), S(w) - m * 2, true));
            p.Controls.Add(pick);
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
            Label tip = Lbl("每次写入/删除 SD 卡文件前，工具都会自动把旧文件备份到「文档\\NOVA-GX9 备份\\自动备份」。选择一条记录可恢复到该次写卡前状态；只能恢复到同一张卷身份的 SD 卡。", m, S(44), width, false);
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
            Label current = Lbl("", m, S(14), width, true);
            current.Height = S(46);
            p.Controls.Add(current);
            MethodInvoker refreshCurrent = delegate
            {
                try
                {
                    PayloadInfo ldr = Payload.GetLdrInfo();
                    PayloadInfo ui = Payload.GetUiInfo();
                    current.Text = "当前载荷：" + ldr.Source + " · " + ldr.Tag +
                        "\r\nGX9LDR.BIN  " + Fs.ShortHash(ldr.Sha) + "  " + Fs.FormatSize(ldr.Size) +
                        "　NOVAUI.BIN  " + Fs.ShortHash(ui.Sha) + "  " + Fs.FormatSize(ui.Size);
                }
                catch (Exception ex) { current.Text = "读取当前载荷失败：" + ex.Message; }
            };
            refreshCurrent();

            CheckBox auto = new CheckBox();
            auto.Text = "启动时自动检查并下载最新运行卡载荷（需要联网）";
            auto.Font = T.FBody;
            auto.AutoSize = false;
            auto.Checked = UpdateService.AutoCheckEnabled;
            auto.SetBounds(m, S(74), width, S(26));
            auto.CheckedChanged += delegate { UpdateService.AutoCheckEnabled = auto.Checked; };
            p.Controls.Add(auto);

            Label hint = Lbl("更新来源：GitHub 仓库 FuchaZ/gx9-nova-lab 的最新 Release。只下载 GX9LDR.BIN / NOVAUI.BIN 并用 Release SHA-256 校验，校验不过不会启用；不会替换本 exe，也不会自动下载 102 MB 引导固件。", m, S(106), width, false);
            hint.Height = S(48);
            p.Controls.Add(hint);

            RButton check = Btn("检查最新 Release", m, S(162), S(180), true);
            RButton dl = Btn("下载并校验最新运行文件", m + S(192), S(162), S(240), false);
            RButton open = Btn("打开更新目录", m + S(444), S(162), S(160), false);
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
            log.SetBounds(m, S(212), width, S(360));
            log.Text = "点击「检查最新 Release」开始。当前程序 v" + Consts.AppVersion + "，内置载荷 " + Consts.EmbeddedReleaseTag + "。";
            p.Controls.Add(log);

            ReleaseInfo latest = null;
            check.Click += delegate
            {
                check.Enabled = false;
                Cursor = Cursors.WaitCursor;
                Application.DoEvents();
                try
                {
                    latest = UpdateService.CheckLatest();
                    string detail;
                    bool avail = UpdateService.IsUpdateAvailable(latest, out detail);
                    StringBuilder sb = new StringBuilder();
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
                    dl.Enabled = avail && latest.Find(Consts.LdrName) != null && latest.Find(Consts.UiName) != null;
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
                    string res = UpdateService.DownloadPayload(latest, delegate (string s)
                    {
                        log.AppendText(s + "\r\n");
                        Application.DoEvents();
                    });
                    log.AppendText("\r\n" + res + "\r\n");
                    refreshCurrent();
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
                "安装内容：" + Consts.NovaVersion + "\r\n" +
                "适用机型：Panasonic Lumix DC-GX9 / GX7 Mark III（MC282），官方固件 Ver. 1.5\r\n\r\n" +
                "本工具把 gx9-nova-lab 的安装流程做成了向导，并集成：\r\n" +
                "· GX9LDR.BIN / NOVAUI.BIN（AGPL-3.0，来自 xwx-maker/nova nova-gx9 v14.1 与本项目修改）\r\n" +
                "· gx9_setpolicy.py（GPLv3，来自 hoangphi01/novax9 v0.1.0）\r\n" +
                "· bake_s5l_gx9.py（AGPL-3.0，gx9-nova-lab）\r\n\r\n" +
                "首次安装涉及 EEPROM 修改和修改版引导固件刷写，风险由使用者自行承担。";
            p.Controls.Add(l);

            LinkLabel link = new LinkLabel();
            link.Text = Consts.ProjectUrl;
            link.Font = T.FBody;
            link.SetBounds(m, S(466), S(500), S(26));
            link.LinkClicked += delegate
            {
                try { System.Diagnostics.Process.Start(Consts.ProjectUrl); }
                catch { }
            };
            p.Controls.Add(link);
            return p;
        }
    }
}
