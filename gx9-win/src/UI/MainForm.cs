using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;

namespace NovaGx9
{
    enum PageKind
    {
        Start, Card, Assets, Backup, Write, Lut, Verify, Done, Eeprom, Policy, Firmware, Restore
    }

    class MainForm : Form
    {
        public AppState S = new AppState();

        HeaderBar header;
        StepSidebar sidebar;
        FooterBar footer;
        Panel content;
        WizardPage page;
        List<PageKind> flow = new List<PageKind>();
        Dictionary<PageKind, WizardPage> pages = new Dictionary<PageKind, WizardPage>();
        int index;

        public MainForm()
        {
            Text = Consts.AppName + " v" + Consts.AppVersion;
            ClientSize = new Size(1120, 648);
            FormBorderStyle = FormBorderStyle.Sizable;
            MaximizeBox = true;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = T.Bg;
            Font = T.FBody;
            DoubleBuffered = true;
            AutoScaleMode = AutoScaleMode.None;
            try
            {
                using (Stream s = typeof(MainForm).Assembly.GetManifestResourceStream("res.app.ico"))
                {
                    if (s != null) Icon = new Icon(s);
                }
            }
            catch { }

            header = new HeaderBar();
            header.Dock = DockStyle.Top;
            header.Height = 66;
            header.Version = "v" + Consts.AppVersion + " · NOVA GX9";

            Panel side = new Panel();
            side.Dock = DockStyle.Left;
            side.Width = 272;
            side.BackColor = Color.White;
            sidebar = new StepSidebar();
            sidebar.Dock = DockStyle.Fill;
            side.Controls.Add(sidebar);

            footer = new FooterBar();
            footer.Dock = DockStyle.Bottom;
            footer.Height = 64;

            content = new Panel();
            content.Dock = DockStyle.Fill;
            content.BackColor = T.Bg;

            Controls.Add(content);
            Controls.Add(side);
            Controls.Add(footer);
            Controls.Add(header);

            header.HelpButton.Click += delegate { ShowHelp(); };
            header.LogoFiveClicks += delegate
            {
                if (S.Preview)
                {
                    MessageBox.Show(this,
                        "当前已经是预览模式：\r\n\r\n" +
                        "· 点「下一步」按顺序看完整流程\r\n" +
                        "· 也可以直接点左侧任意步骤\r\n" +
                        "· 在开始页可以切换 4 种安装流程\r\n\r\n" +
                        "本模式不会读写 SD 卡或刷写相机。关闭并重新打开程序可回到正常模式。",
                        "预览模式", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return;
                }
                EnterPreview();
            };
            header.ToolsButton.Click += delegate { using (ToolsDialog d = new ToolsDialog(this)) d.ShowDialog(this); };

            footer.Prev.Click += delegate { Go(index - 1); };
            footer.Next.Click += delegate { NextClicked(); };
            sidebar.MouseClick += SidebarClick;

            // Build every page once in 96-DPI design units, then scale the whole form
            // to the real display DPI. Fonts are already DPI-scaled by GDI, so this
            // keeps text pixel-sharp while geometry matches it exactly.
            PageKind[] kinds = new PageKind[]
            {
                PageKind.Start, PageKind.Card, PageKind.Assets, PageKind.Backup, PageKind.Write,
                PageKind.Lut, PageKind.Verify, PageKind.Done, PageKind.Eeprom, PageKind.Policy, PageKind.Firmware,
                PageKind.Restore
            };
            foreach (PageKind k in kinds)
            {
                WizardPage p = CreatePage(k);
                p.Dock = DockStyle.Fill;
                p.Visible = false;
                pages[k] = p;
                content.Controls.Add(p);
            }
            content.PerformLayout();
            if (T.DpiScale > 1.001f || T.DpiScale < 0.999f)
            {
                header.LockLayout(true);
                footer.LockLayout(true);
                foreach (WizardPage wp in pages.Values) wp.LockLayout(true);
                Scale(new SizeF(T.DpiScale, T.DpiScale));
                foreach (WizardPage wp in pages.Values) wp.LockLayout(false);
                header.LockLayout(false);
                footer.LockLayout(false);
            }
            T.Scaled = true;
            header.PositionButtons();
            footer.PositionButtons();
            content.PerformLayout();
            foreach (WizardPage wp in pages.Values) wp.InitResponsiveLayout();

            BuildFlow();
            UpdateHeaderVersion();
            Go(0);
        }

        void ShowHelp()
        {
            using (HelpDialog d = new HelpDialog())
            {
                d.ShowDialog(this);
            }
        }

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            if (keyData == Keys.F1)
            {
                ShowHelp();
                return true;
            }
            return base.ProcessCmdKey(ref msg, keyData);
        }

        public void UpdateHeaderVersion()
        {
            try
            {
                RouteSpec spec = RouteSpec.Current;
                string tag = string.IsNullOrEmpty(spec.EffectiveTag) ? "" : " · " + spec.EffectiveTag;
                string opt = S.IncludeLuts ? " · 含内置胶卷库" : "";
                header.Version = "v" + Consts.AppVersion + " · " + RouteSpec.Label + tag + opt;
            }
            catch
            {
                header.Version = "v" + Consts.AppVersion + " · NOVA GX9";
            }
        }

        protected override void OnLoad(EventArgs e)
        {
            base.OnLoad(e);
            // 以默认 1120x648 客户区为基准；允许缩小到 1100x580（正文宽度仍够），并可任意放大/最大化。
            int frameW = Math.Max(0, Width - ClientSize.Width);
            int frameH = Math.Max(0, Height - ClientSize.Height);
            MinimumSize = new Size(T.Px(1100) + frameW, T.Px(580) + frameH);
        }

        protected override void OnShown(EventArgs e)
        {
            base.OnShown(e);
            if (page != null) page.ScrollBodyToTop();
            if (S.Preview) return;
            if (!UpdateService.AutoCheckEnabled) return;
            ThreadPool.QueueUserWorkItem(delegate (object state)
            {
                List<string> msgs = new List<string>();
                try
                {
                    ReleaseInfo rel = UpdateService.CheckLatest();
                    string detail;
                    if (UpdateService.IsUpdateAvailable(rel, out detail))
                        msgs.Add(UpdateService.DownloadPayload(rel, null));
                }
                catch
                {
                    // 自动更新失败不打断当前流程，可到工具箱手动检查
                }
                if (msgs.Count == 0) return;
                this.BeginInvoke((MethodInvoker)delegate
                {
                    try { UpdateHeaderVersion(); } catch { }
                    MessageBox.Show(this, "已自动下载并校验最新运行卡载荷。\r\n\r\n" + string.Join("\r\n\r\n", msgs.ToArray()),
                        "自动更新完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
                });
            });
        }

        void BuildFlow()
        {
            flow = new List<PageKind>();
            flow.Add(PageKind.Start);
            flow.Add(PageKind.Card);
            if (S.Mode == InstallMode.Restore)
            {
                flow.Add(PageKind.Backup);
                flow.Add(PageKind.Restore);
                return;
            }
            flow.Add(PageKind.Assets);
            if (S.Mode == InstallMode.FirstInstall)
            {
                flow.Add(PageKind.Eeprom);
                flow.Add(PageKind.Policy);
                flow.Add(PageKind.Firmware);
            }
            else
            {
                flow.Add(PageKind.Backup);
            }
            flow.Add(PageKind.Write);
            flow.Add(PageKind.Lut);
            flow.Add(PageKind.Verify);
            flow.Add(PageKind.Done);
        }

        static string LabelOf(PageKind kind)
        {
            switch (kind)
            {
                case PageKind.Start: return "开始";
                case PageKind.Card: return "选择 SD 卡";
                case PageKind.Assets: return "检查文件";
                case PageKind.Backup: return "备份旧文件";
                case PageKind.Eeprom: return "备份 EEPROM";
                case PageKind.Policy: return "解锁安全策略";
                case PageKind.Firmware: return "刷写引导固件";
                case PageKind.Write: return "写入运行卡";
                case PageKind.Lut: return "自定义 LUT";
                case PageKind.Verify: return "相机验收";
                case PageKind.Done: return "完成";
                case PageKind.Restore: return "恢复原厂";
            }
            return "";
        }

        void SidebarClick(object sender, MouseEventArgs e)
        {
            float s = sidebar.ItemScale;
            int top = sidebar.ItemTop;
            int itemHeight = sidebar.ItemHeightNow;
            int i = (e.Y - top) / itemHeight;
            if (e.Y < top || i < 0 || i >= flow.Count) return;
            if (S.Preview || i <= index) Go(i);
        }

        WizardPage CreatePage(PageKind kind)
        {
            switch (kind)
            {
                case PageKind.Start: return new StartPage(this);
                case PageKind.Card: return new CardPage(this);
                case PageKind.Assets: return new AssetsPage(this);
                case PageKind.Backup: return new BackupPage(this);
                case PageKind.Write: return new WritePage(this);
                case PageKind.Lut: return new LutPage(this);
                case PageKind.Verify: return new VerifyPage(this);
                case PageKind.Done: return new DonePage(this);
                case PageKind.Eeprom: return new EepromPage(this);
                case PageKind.Policy: return new PolicyPage(this);
                case PageKind.Firmware: return new FirmwarePage(this);
                case PageKind.Restore: return new RestorePage(this);
            }
            return new StartPage(this);
        }

        public void Go(int i)
        {
            if (i < 0 || i >= flow.Count) return;
            index = i;
            PageKind kind = flow[i];
            WizardPage np;
            if (!pages.TryGetValue(kind, out np))
            {
                np = CreatePage(kind);
                np.Dock = DockStyle.Fill;
                pages[kind] = np;
                content.Controls.Add(np);
            }
            np.SetStepLabel("STEP " + (i + 1) + " / " + flow.Count + "   ·   " + LabelOf(kind));
            np.ApplyTexts();

            content.SuspendLayout();
            foreach (Control c in content.Controls) c.Visible = false;
            np.Visible = true;
            np.BringToFront();
            content.ResumeLayout();

            page = np;
            string[] labels = new string[flow.Count];
            for (int k = 0; k < flow.Count; k++) labels[k] = LabelOf(flow[k]);
            sidebar.SetItems(labels, i);

            UpdateNav();
            np.OnEnter();
            np.ScrollBodyToTop();
        }

        public void UpdateNav()
        {
            if (page == null) return;
            footer.Next.Enabled = S.Preview || page.CanNext || (flow[index] == PageKind.Done);
            string nextText = page.NextText;
            if (S.Preview && nextText.StartsWith("请")) nextText = "下一步（预览）";
            footer.Next.Text = nextText;
            footer.Prev.Enabled = index > 0;
            footer.Hint = S.Preview ? "预览模式：所有步骤可直接查看，不会读写 SD 卡或刷写相机" : page.Hint;
            footer.Invalidate();
        }

        void NextClicked()
        {
            if (page == null) return;
            if (!S.Preview && !page.CanNext && flow[index] != PageKind.Done) return;
            if (flow[index] == PageKind.Start)
            {
                BuildFlow();
                Go(1);
                return;
            }
            if (index == flow.Count - 1)
            {
                if (S.Preview)
                {
                    MessageBox.Show(this,
                        "预览到这里结束：这是流程的最后一步。\r\n\r\n" +
                        "可以点左侧任意步骤回看，或关闭窗口退出预览模式。",
                        "预览完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return;
                }
                Close();
                return;
            }
            Go(index + 1);
        }

        public void SwitchToFirstInstall()
        {
            S.Mode = InstallMode.FirstInstall;
            BuildFlow();
            int i = flow.IndexOf(PageKind.Eeprom);
            Go(i < 0 ? 0 : i);
        }

        public void RefreshFlowPreview()
        {
            BuildFlow();
            string[] labels = new string[flow.Count];
            for (int k = 0; k < flow.Count; k++) labels[k] = LabelOf(flow[k]);
            sidebar.SetItems(labels, 0);
            if (page != null) page.SetStepLabel("STEP 1 / " + flow.Count + "   ·   开始");
        }

        public void ShowTools()
        {
            using (ToolsDialog d = new ToolsDialog(this)) d.ShowDialog(this);
        }

        public void ScrollCurrentToBottom()
        {
            if (page != null) page.ScrollBodyToBottom();
        }

        public string DumpCurrentPage()
        {
            if (page == null) return "(no page)";
            return page.DebugLayout();
        }

        public int StepCount
        {
            get { return flow.Count; }
        }

        public HeaderBar Header
        {
            get { return header; }
        }

        /// <summary>按当前安装选项填充预览/测试用的已写文件列表（不读取真实载荷）。</summary>
        void SeedWritten(string root)
        {
            S.Written.Clear();
            List<RouteFileSpec> files = new List<RouteFileSpec>(RouteSpec.RequiredFiles);
            if (S.IncludeLuts) files.Add(RouteSpec.LutsFile);
            foreach (RouteFileSpec f in files)
            {
                WrittenFile w = new WrittenFile();
                w.Name = f.Name;
                w.Size = f.Size;
                w.Sha = f.Sha;
                w.Path = Path.Combine(root, f.Name);
                S.Written.Add(w);
            }
        }

        void SeedPreviewLuts()
        {
            S.Luts.Clear();
            int slot = RouteSpec.SlotBase(S.IncludeLuts);
            LutRecord l1 = new LutRecord();
            l1.Name = "Kodak 2383.cube"; l1.Slot = slot; l1.Title = "Kodak 2383";
            l1.OutputPath = "D:\\LUTS\\" + slot + ".cube"; l1.Sha = "preview"; l1.Size = 4096;
            LutRecord l2 = new LutRecord();
            l2.Name = "Portra400.cube"; l2.Slot = slot + 1; l2.Title = "Portra400";
            l2.OutputPath = "D:\\LUTS\\" + (slot + 1) + ".cube"; l2.Sha = "preview"; l2.Size = 4096;
            S.Luts.Add(l1);
            S.Luts.Add(l2);
        }

        /// <summary>切换是否写入内置胶卷库（NOVALUTS.BIN）；清掉写入状态，预览模式会重新填充演示状态。</summary>
        public void SetIncludeLuts(bool include)
        {
            if (S.IncludeLuts == include) return;
            S.IncludeLuts = include;
            S.RuntimeWritten = false;
            S.Written.Clear();
            S.Luts.Clear();
            S.VerifyMenu = false;
            S.VerifyLut = false;
            S.VerifyHud = false;
            if (S.Preview)
            {
                S.RuntimeWritten = true;
                SeedWritten(S.Card == null ? "D:\\" : S.Card.Root);
                SeedPreviewLuts();
                S.VerifyMenu = true;
                S.VerifyLut = true;
                S.VerifyHud = true;
            }
            UpdateHeaderVersion();
        }

        /// <summary>进入预览（演示）模式：解锁全部步骤并填充示例状态，不执行任何真实动作。</summary>
        public void EnterPreview()
        {
            S.Preview = true;
            S.Disclaimer = true;
            if (S.Mode == InstallMode.Unset) S.Mode = InstallMode.Upgrade;
            S.Card = MakePreviewCard();
            if (string.IsNullOrEmpty(S.BackupDir)) S.BackupDir = Path.Combine(Fs.DocumentsNew, "卡备份-预览");
            if (string.IsNullOrEmpty(S.MasterDir)) S.MasterDir = Path.Combine(Fs.DocumentsNew, "EEPROM母版-预览");
            S.BackupDone = true;
            S.BackupSkipped = false;
            S.EepromCopied = true;
            S.PolicyVerified = true;
            S.PolicyEmitted = true;
            S.PolicyOnCard = true;
            S.PolicyRemoved = true;
            S.FirmwareCopied = true;
            S.FirmwareFlashed = true;
            S.FirmwareTargetName = Consts.BootNameFor(S.JapanModel);
            S.RuntimeWritten = true;
            SeedWritten(S.Card.Root);
            SeedPreviewLuts();
            S.VerifyMenu = true;
            S.VerifyLut = true;
            S.VerifyHud = true;
            header.Subtitle = "相机固件刷入助手 · 预览模式（不写卡）";
            header.Invalidate();
            BuildFlow();
            Go(0);
        }

        public static CardInfo MakePreviewCard()
        {
            CardInfo c = new CardInfo();
            c.Root = "D:\\";
            c.Letter = "D:";
            c.Label = "LUMIX";
            c.Format = "exFAT";
            c.Total = 64L * 1024 * 1024 * 1024;
            c.Free = 30L * 1024 * 1024 * 1024;
            c.Removable = true;
            return c;
        }

        public void PreviewSelectMode(InstallMode mode)
        {
            S.Mode = mode;
            BuildFlow();
            Go(0);
        }

        /// <summary>供 /uitest 预览走查切换是否写入内置胶卷库。</summary>
        public void PreviewSelectIncludeLuts(bool include)
        {
            SetIncludeLuts(include);
            BuildFlow();
            Go(0);
        }

        public bool NextEnabled { get { return footer.Next.Enabled; } }
        public string NextButtonText { get { return footer.Next.Text; } }
        public string FooterHintText { get { return footer.Hint; } }

        /// <summary>Sets up deterministic state for the /uitest screenshot harness.</summary>
        public void PrepareForTest(InstallMode mode, CardInfo card, string bootPath)
        {
            S.Disclaimer = true;
            S.Mode = mode;
            if (card != null) S.Card = card;
            if (!string.IsNullOrEmpty(bootPath)) S.BootFirmwarePath = bootPath;
            S.RuntimeWritten = true;
            SeedWritten("D:\\");
            SeedPreviewLuts();
            S.VerifyMenu = true; S.VerifyLut = true; S.VerifyHud = true;
            if (mode == InstallMode.FirstInstall)
            {
                S.EepromCopied = true;
                S.PolicyVerified = true;
                S.PolicyEmitted = true;
                S.PolicyOnCard = true;
                S.PolicyRemoved = true;
                S.FirmwareCopied = true;
                S.FirmwareFlashed = true;
            }
            BuildFlow();
            Go(0);
        }
    }
}
