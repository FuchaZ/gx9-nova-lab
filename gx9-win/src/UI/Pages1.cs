using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;

namespace NovaGx9
{
    class StartPage : WizardPage
    {
        OptionCard routeLite;
        OptionCard routeMax;
        OptionCard upgrade;
        OptionCard first;
        OptionCard probe;
        OptionCard restore;
        CheckBox agree;
        RButton previewBtn;

        public StartPage(MainForm m) : base(m)
        {
            PageTitle = "把 NOVA 装进你的相机";
            PageSubtitle = "适用 DC-GX9 / GX7 Mark III（MC282）· 官方固件必须为 Ver. 1.5";
            Hint = "先选固件路线：NOVA Lite（本项目）或 NOVA Max（xwx-maker/nova 上游）；两条路线底包相同，只互换卡根运行文件。";
            Build();
        }

        void Build()
        {
            H2("选择固件路线");
            routeLite = new OptionCard("NOVA Lite（本项目 · 默认）",
                "NOVA Lite 移植版 + LUT 浮窗 v2；.cube 放 LUTS\\；运行文件已内置，可自动识别本地/在线新版本。", 82);
            routeMax = new OptionCard("NOVA Max（xwx-maker/nova 上游）",
                "上游 NOVA Max：控制中心/双面板/三边手势/构图线 + NOVALUTS.BIN；自动检测附近文件或联网获取最新版。", 82);
            Add(routeLite, 82);
            Add(routeMax, 82);
            routeLite.SelectedChanged += delegate { PickRoute(NovaRoute.Lite); };
            routeMax.SelectedChanged += delegate { PickRoute(NovaRoute.Max); };
            if (S.Route == NovaRoute.Max) routeMax.SetSelectedNoEvent(true); else routeLite.SetSelectedNoEvent(true);
            Muted("两条路线底包相同（引导固件 / EEPROM 步骤完全一致），只互换 SD 卡根的运行文件；以后也可以直接互换卡根文件切换。");

            previewBtn = Secondary("预览全部界面（演示模式 · 不写卡）", 340);
            previewBtn.Click += delegate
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
                M.EnterPreview();
            };
            AddRaw(previewBtn, 44, 6);
            Muted("预览模式只模拟界面：不会访问 SD 卡、不会下载固件、不会刷写相机。");

            H2("你的相机之前安装过 NOVA 吗？");
            first = new OptionCard("从来没有装过（首次安装）",
                "从来没装过（原厂机身）。需要改相机设置并刷一次固件，有风险，约 30 分钟。", 82);
            upgrade = new OptionCard("已经装过 NOVA",
                "开机长按 MENU/SET 能看到 NOVA GX9 菜单（以前装过）。只需写入 SD 卡，约 5 分钟。", 82);
            probe = new OptionCard("我不确定",
                "先写入 SD 卡插回相机试一下：能进 NOVA 菜单说明装过；不能就从头安装。", 76);
            restore = new OptionCard("恢复原厂（卸载 NOVA）",
                "把相机恢复成原厂，并刷回松下官方 v1.5 固件。需要电脑里还留着自己相机的原厂备份。", 82);

            Add(first, 82);
            Add(upgrade, 82);
            Add(probe, 76);
            Add(restore, 82);

            upgrade.SelectedChanged += delegate { Pick(InstallMode.Upgrade); };
            first.SelectedChanged += delegate { Pick(InstallMode.FirstInstall); };
            probe.SelectedChanged += delegate { Pick(InstallMode.Probe); };
            restore.SelectedChanged += delegate { Pick(InstallMode.Restore); };

            if (S.Mode == InstallMode.Upgrade) upgrade.SetSelectedNoEvent(true);
            if (S.Mode == InstallMode.FirstInstall) first.SetSelectedNoEvent(true);
            if (S.Mode == InstallMode.Probe) probe.SetSelectedNoEvent(true);
            if (S.Mode == InstallMode.Restore) restore.SetSelectedNoEvent(true);

            H2("开始前请确认");
            Bullet("相机「设置 → 版本显示」显示 DC-GX9 / GX7 Mark III 和 Ver. 1.5；不是就先别继续。");
            Bullet("电池满电；刷写时绝对不能断电、拔卡或按键。");
            Bullet("把相机的 SD 卡用读卡器接到电脑；卡里的照片先备份。");

            Warn("首次安装会修改相机并刷入修改版固件，属非官方操作，有变砖风险。请自行决定是否继续。");

            agree = Check("我已经阅读并理解风险告知，自愿承担一切后果。", S.Disclaimer);
            agree.CheckedChanged += delegate { S.Disclaimer = agree.Checked; UpdateNav(); };

            Link("查看完整风险告知与回滚方法", delegate { TextViewDialog.Show(this, "风险告知与回滚方法", Consts.Disclaimer); });
            Link("关于本工具与致谢", delegate
            {
                using (ToolsDialog d = new ToolsDialog(M, 6))
                {
                    d.ShowDialog(this);
                }
            });

            Info("如果相机固件低于 1.5：先用官方 v1.5 升级后再使用本工具。");
        }

        void PickRoute(NovaRoute route)
        {
            routeLite.SetSelectedNoEvent(route == NovaRoute.Lite);
            routeMax.SetSelectedNoEvent(route == NovaRoute.Max);
            M.SetRoute(route);
            UpdateNav();
        }

        void Pick(InstallMode mode)
        {
            S.Mode = mode;
            upgrade.SetSelectedNoEvent(mode == InstallMode.Upgrade);
            first.SetSelectedNoEvent(mode == InstallMode.FirstInstall);
            probe.SetSelectedNoEvent(mode == InstallMode.Probe);
            restore.SetSelectedNoEvent(mode == InstallMode.Restore);
            M.RefreshFlowPreview();
            UpdateNav();
        }

        public override void OnEnter()
        {
            routeLite.SetSelectedNoEvent(S.Route == NovaRoute.Lite);
            routeMax.SetSelectedNoEvent(S.Route == NovaRoute.Max);
            upgrade.SetSelectedNoEvent(S.Mode == InstallMode.Upgrade);
            first.SetSelectedNoEvent(S.Mode == InstallMode.FirstInstall);
            probe.SetSelectedNoEvent(S.Mode == InstallMode.Probe);
            restore.SetSelectedNoEvent(S.Mode == InstallMode.Restore);
            agree.Checked = S.Disclaimer;
            if (previewBtn != null)
            {
                previewBtn.Text = S.Preview ? "当前已是预览模式（自由查看全部步骤）" : "预览全部界面（演示模式 · 不写卡）";
            }
            UpdateNav();
        }

        public override bool CanNext
        {
            get { return S.Disclaimer && S.Mode != InstallMode.Unset; }
        }
    }

    class CardPage : WizardPage
    {
        ListBox list;
        Label detail;
        CheckBox confirm;
        Label hintLabel;
        List<CardInfo> cards = new List<CardInfo>();
        bool writable;
        string writeError = "";

        public CardPage(MainForm m) : base(m)
        {
            PageTitle = "选择相机的 SD 卡";
            PageSubtitle = "请用读卡器把相机里的 SD 卡接到电脑。不要选择电脑硬盘。";
            Hint = "本工具不会格式化 SD 卡，也不会删除你的照片。";
            Build();
        }

        void Build()
        {
            P("插好读卡器后点「刷新磁盘列表」，然后选择你的 SD 卡。");

            Panel btns = new Panel();
            btns.BackColor = Color.Transparent;
            RButton refresh = Secondary("刷新磁盘列表", 150);
            refresh.Location = new Point(0, 0);
            refresh.Click += delegate { RefreshDrives(); };
            btns.Controls.Add(refresh);
            AddRaw(btns, 44, 8);

            list = new ListBox();
            list.Font = T.FBody;
            list.BorderStyle = BorderStyle.FixedSingle;
            list.IntegralHeight = false;
            list.ItemHeight = 26;
            list.BackColor = Color.White;
            list.ForeColor = T.Text;
            list.SelectedIndexChanged += delegate { SelectDrive(); };
            AddRaw(list, 132, 10);

            hintLabel = Label("", T.FSmall, T.Muted);
            AddRaw(hintLabel, 20, 6);

            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            detail = Label("还没有选择磁盘。", T.FBody, T.Text2);
            detail.SetBounds(18, 14, W - 40, 90);
            card.Controls.Add(detail);
            AddRaw(card, 118, 12);

            confirm = Check("我确认这张卡就是相机里的存储卡，卡里的照片已经备份。", false);
            confirm.CheckedChanged += delegate { UpdateNav(); };

            Link("没有看到我的卡？", delegate
            {
                TextViewDialog.Show(this, "没有看到 SD 卡",
                    "可以按下面的顺序检查：\r\n\r\n" +
                    "1. 读卡器换一个 USB 口或换一个读卡器，再点「刷新磁盘列表」。\r\n" +
                    "2. 有些读卡器会被识别成固定盘，列表里不会出现，换一个读卡器试试。\r\n" +
                    "3. 换一台电脑试试。\r\n\r\n" +
                    "不要选择 C: 系统盘，也不要在资源管理器里格式化这张卡。");
            });
        }

        public override void OnEnter()
        {
            RefreshDrives();
        }

        void RefreshDrives()
        {
            if (S.Preview)
            {
                Cursor = Cursors.WaitCursor;
                try
                {
                    cards = new List<CardInfo>();
                    if (S.Card == null) S.Card = MainForm.MakePreviewCard();
                    cards.Add(S.Card);
                    list.Items.Clear();
                    list.Items.Add(cards[0]);
                    list.SelectedIndex = 0;
                    hintLabel.Text = "预览模式：已模拟插入 1 张 SD 卡（不会访问真实磁盘）。";
                    hintLabel.ForeColor = T.Text2;
                }
                finally
                {
                    Cursor = Cursors.Default;
                }
                SelectDrive();
                return;
            }
            Cursor = Cursors.WaitCursor;
            try
            {
                cards = CardDrives.List(false);
                list.Items.Clear();
                foreach (CardInfo c in cards)
                {
                    list.Items.Add(c);
                }
                if (cards.Count == 0)
                {
                    hintLabel.Text = "没有检测到可移动磁盘。请插好读卡器后点「刷新磁盘列表」。";
                    hintLabel.ForeColor = T.Danger;
                    S.Card = null;
                }
                else
                {
                    hintLabel.Text = "检测到 " + cards.Count + " 个磁盘，请选择相机 SD 卡。";
                    hintLabel.ForeColor = T.Muted;
                    int idx = 0;
                    if (S.Card != null)
                    {
                        for (int i = 0; i < cards.Count; i++)
                        {
                            if (cards[i].Root == S.Card.Root) { idx = i; break; }
                        }
                    }
                    list.SelectedIndex = idx;
                }
            }
            finally
            {
                Cursor = Cursors.Default;
            }
            SelectDrive();
        }

        void SelectDrive()
        {
            if (S.Preview)
            {
                if (cards.Count == 0)
                {
                    S.Card = null;
                    detail.Text = "还没有选择磁盘。";
                    if (confirm != null) confirm.Enabled = false;
                    UpdateNav();
                    return;
                }
                CardInfo pc = cards[0];
                S.Card = pc;
                writable = true;
                writeError = "";
                detail.ForeColor = T.Text2;
                string previewNames = "";
                foreach (RouteFileSpec f in RouteSpec.For(S.Route).Files)
                {
                    if (previewNames != "") previewNames += "、";
                    previewNames += f.Name;
                }
                detail.Text = "盘符：" + pc.Root + "      卷标：" + pc.Label + "\r\n" +
                    "文件系统：" + pc.Format + "      总容量：" + Fs.FormatSize(pc.Total) + "      可用：" + Fs.FormatSize(pc.Free) + "\r\n" +
                    "检查通过（预览模拟：未向卡写入任何文件）\r\n" +
                    "卡根已有：" + previewNames + "、GX9CFG.BIN，LUTS 2 个";
                confirm.Enabled = true;
                confirm.Checked = true;
                UpdateNav();
                return;
            }
            if (list.SelectedIndex < 0 || list.SelectedIndex >= cards.Count)
            {
                S.Card = null;
                detail.Text = "还没有选择磁盘。";
                if (confirm != null) confirm.Enabled = false;
                UpdateNav();
                return;
            }
            CardInfo c = cards[list.SelectedIndex];
            S.Card = c;
            string sysRoot = Path.GetPathRoot(Environment.SystemDirectory);
            if (string.Equals(c.Root, sysRoot, StringComparison.OrdinalIgnoreCase))
            {
                writable = false;
                writeError = "这是系统盘，不能写入";
                detail.Text = "不能选择系统盘（" + c.Root + "）。请选择相机的 SD 卡。";
                detail.ForeColor = T.Danger;
                confirm.Checked = false;
                confirm.Enabled = false;
                UpdateNav();
                return;
            }
            string err;
            writable = CardDrives.CanWrite(c.Root, out err);
            writeError = err;

            List<CardOps.Existing> old = CardOps.ScanPayload(c.Root);
            int luts = CardOps.CountLuts(c.Root);
            bool spaceOk = c.Free > 5L * 1024 * 1024;
            List<string> lines = new List<string>();
            lines.Add("盘符：" + c.Root + "      卷标：" + (string.IsNullOrEmpty(c.Label) ? "（无）" : c.Label));
            lines.Add("文件系统：" + (string.IsNullOrEmpty(c.Format) ? "未知" : c.Format) + "      总容量：" + Fs.FormatSize(c.Total) + "      可用：" + Fs.FormatSize(c.Free));
            lines.Add(writable ? "检查通过（未向卡写入任何文件）" : "检查未通过（" + writeError + "）");
            lines.Add(old.Count > 0 ? ("卡根已有：" + string.Join("、", Names(old)) + (luts > 0 ? "，LUTS " + luts + " 个" : "")) : "卡根尚未发现 NOVA 文件");
            if (writable && !spaceOk) lines.Add("可用空间不足 5 MB，无法继续。请先清理卡上文件或换一张卡。");
            detail.Text = string.Join("\r\n", lines.ToArray());
            detail.ForeColor = (writable && spaceOk) ? T.Text2 : T.Danger;

            confirm.Checked = false;
            confirm.Enabled = writable && spaceOk;
            UpdateNav();
        }

        static string[] Names(List<CardOps.Existing> list)
        {
            string[] a = new string[list.Count];
            for (int i = 0; i < list.Count; i++) a[i] = list[i].Name;
            return a;
        }

        public override bool CanNext
        {
            get
            {
                return S.Card != null && writable && confirm.Checked && S.Card.Free > 5L * 1024 * 1024;
            }
        }
    }

    class AssetRowUI
    {
        public CardPanel Card;
        public Label Name;
        public Label Desc;
        public Label Size;
        public Label Sha;
        public Pill Pill;
    }

    class AssetsPage : WizardPage
    {
        AssetRowUI ldrRow;
        AssetRowUI uiRow;
        AssetRowUI lutsRow;
        AssetRowUI policyRow;
        AssetRowUI bootRow;
        Label noteLabel;
        RButton downloadButton;
        Panel maxRow;
        RButton downloadMaxButton;
        bool downloadedBusy;
        bool maxBusy;
        bool embeddedOk;
        bool bootOk;

        public AssetsPage(MainForm m) : base(m)
        {
            PageTitle = "检查安装文件";
            PageSubtitle = "NOVA Lite 的运行文件已内置；引导固件（约 98 MB）需要下载或放到程序旁边。";
            Hint = "第 3 步只会检查，不会写卡。";
            Build();
        }

        void Build()
        {
            P("安装需要的文件：");
            ldrRow = Row(Consts.LdrName, "运行引导", Consts.LdrSize, "？");
            uiRow = Row(Consts.UiName, "界面与中文字库", Consts.UiSize, "？");
            lutsRow = Row(Consts.LutsName, "内置胶卷 LUT 库（NOVA Max 需要）", 0, "？");
            policyRow = Row("gx9_setpolicy.py", "EEPROM 解锁脚本 · 内置", 0, "—");
            bootRow = Row(Consts.BootName, "修改版引导固件 · 需自备（首次安装用）", 0, "？");

            Panel btns = new Panel();
            btns.BackColor = Color.Transparent;
            RButton recheck = Secondary("重新检查", 130);
            recheck.Location = new Point(0, 0);
            recheck.Click += delegate { CheckAll(); };
            btns.Controls.Add(recheck);
            RButton pick = Secondary("手动选择引导固件…", 190);
            pick.Location = new Point(144, 0);
            pick.Click += delegate { PickBoot(); };
            btns.Controls.Add(pick);
            downloadButton = Secondary("一键下载引导固件（约 98 MB）", 270);
            downloadButton.Location = new Point(344, 0);
            downloadButton.Click += delegate { DownloadBoot(); };
            btns.Controls.Add(downloadButton);
            AddRaw(btns, 44, 10);

            maxRow = new Panel();
            maxRow.BackColor = Color.Transparent;
            downloadMaxButton = Secondary("下载最新 NOVA Max 运行文件（约 1.1 MB）", 360);
            downloadMaxButton.Location = new Point(0, 0);
            downloadMaxButton.Click += delegate { DownloadMax(); };
            maxRow.Controls.Add(downloadMaxButton);
            maxRow.Visible = false;
            AddRaw(maxRow, 44, 8);

            noteLabel = Label("", T.FSmall, T.Text2);
            AddRaw(noteLabel, 72, 4);

            Info("首次安装需要修改版引导固件（约 98 MB）。点「一键下载引导固件」会自动下载并校验；也可以把下载好的文件放到程序旁的「素材\\引导固件-修改版」文件夹，或点「手动选择引导固件…」。日版机身文件名用 GX7M3V15.bin。");

            Link("打开项目主页（需要联网）", delegate
            {
                try { System.Diagnostics.Process.Start(Consts.ProjectUrl); }
                catch { }
            });
        }

        AssetRowUI Row(string name, string desc, long size, string sha)
        {
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            card.Radius = 8;

            AssetRowUI ui = new AssetRowUI();
            ui.Card = card;
            ui.Name = Label(name, T.FBodyBold, T.Text);
            ui.Name.SetBounds(16, 8, 260, 20);
            ui.Desc = Label(desc, T.FSmall, T.Text2);
            ui.Desc.SetBounds(16, 30, 360, 18);
            ui.Size = Label(size > 0 ? Fs.FormatSize(size) : "—", T.FSmall, T.Text2);
            ui.Size.SetBounds(380, 10, 150, 18);
            ui.Size.TextAlign = ContentAlignment.MiddleRight;
            ui.Sha = Label(sha, T.FTiny, T.Muted);
            ui.Sha.SetBounds(380, 30, 150, 18);
            ui.Sha.TextAlign = ContentAlignment.MiddleRight;
            ui.Pill = new Pill();
            ui.Pill.Set("检查中", Color.FromArgb(241, 245, 249), T.Text2);
            ui.Pill.Location = new Point(560, 17);
            card.Controls.Add(ui.Name);
            card.Controls.Add(ui.Desc);
            card.Controls.Add(ui.Size);
            card.Controls.Add(ui.Sha);
            card.Controls.Add(ui.Pill);
            AddRaw(card, 58, 8);
            return ui;
        }

        public override void OnEnter()
        {
            if (!S.Preview && S.BootFirmwarePath == "" && S.Mode == InstallMode.FirstInstall)
            {
                string note;
                string found = Locator.FindBootFirmware(out note);
                if (found != "") S.BootFirmwarePath = found;
            }
            CheckAll();
            M.UpdateHeaderVersion();
        }

        void CheckAll()
        {
            RouteSpec spec = RouteSpec.For(S.Route);
            bool max = S.Route == NovaRoute.Max;
            PageSubtitle = max
                ? "NOVA Max 需要 GX9LDR.BIN、NOVAUI.BIN、NOVALUTS.BIN：放到程序附近目录会自动识别最新版本，也可从上游最新 Release 下载。"
                : "NOVA Lite 的运行文件已内置；把新版本 GX9LDR.BIN / NOVAUI.BIN 放到程序附近目录会自动识别并使用。";
            ApplyTexts();
            maxRow.Visible = max;

            Cursor = Cursors.WaitCursor;
            try
            {
                if (S.Preview)
                {
                    embeddedOk = true;
                    SetPreviewPayloadRow(ldrRow, spec, Consts.LdrName, "运行引导");
                    SetPreviewPayloadRow(uiRow, spec, Consts.UiName, "界面与中文字库");
                    if (max) SetPreviewPayloadRow(lutsRow, spec, Consts.LutsName, "内置胶卷 LUT 库");
                    else SetLiteLutsRow();
                    SetEmbeddedScript(policyRow, Assets.ResPolicy);
                    bootOk = true;
                    bootRow.Size.Text = Fs.FormatSize(Consts.BootSize);
                    bootRow.Sha.Text = Fs.ShortHash(Consts.BootSha);
                    bootRow.Desc.Text = "修改版引导固件 · 预览示例（" + Consts.BootName + "）";
                    SetPill(bootRow, "✓ 已找到", true);
                    noteLabel.ForeColor = T.Success;
                    noteLabel.Text = "所需文件已校验，可以继续。（预览模式：以上为演示数据，不会访问真实文件）";
                    M.UpdateHeaderVersion();
                    UpdateNav();
                    return;
                }
                embeddedOk = true;
                embeddedOk &= CheckPayload(ldrRow, Payload.GetInfo(S.Route, Consts.LdrName), "运行引导");
                embeddedOk &= CheckPayload(uiRow, Payload.GetInfo(S.Route, Consts.UiName), "界面与中文字库");
                if (max) embeddedOk &= CheckPayload(lutsRow, Payload.GetInfo(S.Route, Consts.LutsName), "内置胶卷 LUT 库");
                else SetLiteLutsRow();
                bool payloadOk = embeddedOk;
                SetEmbeddedScript(policyRow, Assets.ResPolicy);

                bootOk = false;
                string path = S.BootFirmwarePath;
                if (!string.IsNullOrEmpty(path) && File.Exists(path))
                {
                    string kind = Locator.Classify(path);
                    if (kind == "boot")
                    {
                        bootOk = true;
                        bootRow.Size.Text = Fs.FormatSize(new FileInfo(path).Length);
                        bootRow.Sha.Text = Fs.ShortHash(Consts.BootSha);
                        bootRow.Desc.Text = "修改版引导固件 · " + ShortPath(path);
                        SetPill(bootRow, "✓ 已找到", true);
                    }
                    else if (kind == "official")
                    {
                        bootRow.Size.Text = Fs.FormatSize(new FileInfo(path).Length);
                        bootRow.Sha.Text = Fs.ShortHash(Consts.OfficialSha);
                        bootRow.Desc.Text = "这是官方原厂 v1.5 固件，不能当引导固件用";
                        SetPill(bootRow, "文件不对", false);
                    }
                    else
                    {
                        bootRow.Desc.Text = "文件大小或哈希不对：" + ShortPath(path);
                        SetPill(bootRow, "校验失败", false);
                    }
                }
                else
                {
                    string note;
                    string found = Locator.FindBootFirmware(out note);
                    if (found != "")
                    {
                        S.BootFirmwarePath = found;
                        bootOk = true;
                        bootRow.Size.Text = Fs.FormatSize(new FileInfo(found).Length);
                        bootRow.Sha.Text = Fs.ShortHash(Consts.BootSha);
                        bootRow.Desc.Text = "修改版引导固件 · " + ShortPath(found);
                        SetPill(bootRow, "✓ 已找到", true);
                    }
                    else
                    {
                        bootRow.Size.Text = "—";
                        bootRow.Sha.Text = "—";
                        bootRow.Desc.Text = "修改版引导固件 · 未找到（首次安装必需）";
                        SetPill(bootRow, "需要提供", false);
                        noteLabel.Text = note + " 请点「一键下载引导固件」，或把 GX9__V15.bin 放到程序旁「素材\\引导固件-修改版」文件夹，或点「手动选择引导固件…」。";
                        noteLabel.ForeColor = T.Danger;
                    }
                }
                if (!payloadOk)
                {
                    noteLabel.ForeColor = T.Danger;
                    noteLabel.Text = "还没找到 NOVA Max 运行文件（GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN）。点「下载最新 NOVA Max 运行文件」，或把三个文件放到程序旁/上级目录的文件夹（会自动识别最新版本）。";
                }
                else if (!bootOk && S.Mode != InstallMode.FirstInstall)
                {
                    SetPill(bootRow, "可选", true);
                    bootRow.Pill.Set("可选", Color.FromArgb(241, 245, 249), T.Text2);
                    noteLabel.Text = "已解锁机身升级不需要引导固件。";
                    noteLabel.ForeColor = T.Text2;
                }
                else if (bootOk)
                {
                    noteLabel.ForeColor = T.Success;
                    noteLabel.Text = "所需文件都已校验，可以继续。";
                }
                else if (noteLabel.Text == "")
                {
                    noteLabel.ForeColor = T.Danger;
                    noteLabel.Text = "首次安装还需要修改版引导固件（约 98 MB）。";
                }
                M.UpdateHeaderVersion();
                UpdateNav();
            }
            finally
            {
                Cursor = Cursors.Default;
            }
        }

        void SetLiteLutsRow()
        {
            lutsRow.Size.Text = "—";
            lutsRow.Sha.Text = "—";
            lutsRow.Desc.Text = "内置胶卷 LUT 库 · NOVA Lite 不需要（直接读取 LUTS\\*.cube）";
            SetPill(lutsRow, "不需要", true);
        }

        void SetPreviewPayloadRow(AssetRowUI row, RouteSpec spec, string name, string label)
        {
            RouteFileSpec f = spec.FindFile(name);
            if (f == null) return;
            row.Size.Text = Fs.FormatSize(f.Size);
            row.Sha.Text = Fs.ShortHash(f.Sha);
            row.Desc.Text = label + " · 预览（演示）";
            SetPill(row, "✓ 演示可用", true);
        }

        static string ShortPath(string path)
        {
            string exeDir = Fs.ExeDir.TrimEnd('\\');
            if (path.StartsWith(exeDir + "\\", StringComparison.OrdinalIgnoreCase))
            {
                return "本目录\\" + path.Substring(exeDir.Length + 1);
            }
            if (path.Length <= 48) return path;
            return "…" + path.Substring(path.Length - 32);
        }

        bool CheckPayload(AssetRowUI row, PayloadInfo info, string label)
        {
            try
            {
                if (info == null)
                    throw new ToolException("未知的运行文件");
                if (info.Data == null || info.Data.Length == 0)
                {
                    row.Size.Text = Fs.FormatSize(info.Size);
                    row.Sha.Text = Fs.ShortHash(info.Sha);
                    row.Desc.Text = label + " · 未找到（" + info.Source + "）";
                    SetPill(row, "未找到", false);
                    return false;
                }
                string actual = Fs.Sha256Bytes(info.Data);
                row.Size.Text = Fs.FormatSize(info.Size);
                row.Sha.Text = Fs.ShortHash(actual);
                bool ok = Fs.EqualsHash(actual, info.Sha);
                row.Desc.Text = label + " · " + info.Source + (info.Tag == "" ? "" : " · " + info.Tag);
                string pill = !ok ? "校验失败" :
                    (info.Source == "内置" ? "✓ 已内置" :
                    (info.Verified ? "✓ 已找到并校验" : "✓ 已找到（结构检查）"));
                SetPill(row, pill, ok);
                return ok;
            }
            catch (Exception ex)
            {
                row.Desc.Text = label + " · 读取失败";
                SetPill(row, "读取失败", false);
                noteLabel.Text = ex.Message;
                return false;
            }
        }

        void SetEmbeddedScript(AssetRowUI row, string res)
        {
            try
            {
                byte[] data = Assets.Get(res);
                row.Size.Text = Fs.FormatSize(data.Length);
                row.Sha.Text = Fs.ShortHash(Fs.Sha256Bytes(data));
                SetPill(row, "✓ 已内置", true);
            }
            catch
            {
                SetPill(row, "缺失", false);
                embeddedOk = false;
            }
        }

        void SetPill(AssetRowUI row, string text, bool ok)
        {
            row.Pill.Set(text, ok ? T.SuccessBg : T.DangerBg, ok ? T.Success : T.Danger);
            row.Pill.Location = new Point(Math.Max(0, row.Card.Width - row.Pill.Width - T.U(24)), T.U(17));
        }

        void PickBoot()
        {
            if (S.Preview)
            {
                noteLabel.ForeColor = T.Success;
                noteLabel.Text = "预览模式：已模拟选择引导固件并通过校验（不会打开文件选择器）。";
                UpdateNav();
                return;
            }
            string picked = PickBootFile(this);
            if (picked == "") return;
            S.BootFirmwarePath = picked;
            CheckAll();
        }

        /// <summary>弹出文件选择器并校验修改版引导固件；合格时返回路径，取消或不合格返回空串。</summary>
        public static string PickBootFile(IWin32Window owner)
        {
            using (OpenFileDialog d = new OpenFileDialog())
            {
                d.Title = "选择修改版引导固件（GX9__V15.bin / 日版 GX7M3V15.bin）";
                d.Filter = "固件文件 (*.bin)|*.bin|所有文件 (*.*)|*.*";
                if (d.ShowDialog(owner) != DialogResult.OK) return "";
                string kind = Locator.Classify(d.FileName);
                if (kind == "boot") return d.FileName;
                if (kind == "official")
                {
                    MessageBox.Show(owner,
                        "你选的是官方原厂 v1.5 固件，不是修改版引导固件，不能用于安装。\r\n" +
                        "请选择修改版引导固件（DC-GX9：GX9__V15.bin；日版：GX7M3V15.bin）。",
                        "文件不对", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
                else
                {
                    MessageBox.Show(owner,
                        "这个文件不是修改版引导固件（校验不符），不能使用。",
                        "校验失败", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
            }
            return "";
        }

        void DownloadBoot()
        {
            if (S.Preview)
            {
                noteLabel.ForeColor = T.Success;
                noteLabel.Text = "✓ 引导固件已下载并通过校验（预览模式：模拟结果，未联网）。";
                UpdateNav();
                return;
            }
            if (downloadedBusy) return;
            DownloadBootWithUi(this, noteLabel, delegate (bool busy)
            {
                downloadedBusy = busy;
                downloadButton.Enabled = !busy;
                Cursor = busy ? Cursors.WaitCursor : Cursors.Default;
            }, delegate (string path)
            {
                S.BootFirmwarePath = path;
                CheckAll();
                noteLabel.ForeColor = T.Success;
                noteLabel.Text = "✓ 引导固件已下载并通过校验：" + ShortPath(path);
                UpdateNav();
            });
        }

        void DownloadMax()
        {
            if (S.Preview)
            {
                noteLabel.ForeColor = T.Success;
                noteLabel.Text = "✓ 已模拟下载 NOVA Max 运行文件并通过校验（预览模式：不联网、不写文件）。";
                UpdateNav();
                return;
            }
            if (maxBusy) return;
            maxBusy = true;
            downloadMaxButton.Enabled = false;
            Cursor = Cursors.WaitCursor;
            noteLabel.ForeColor = T.Text2;
            noteLabel.Text = "正在从上游获取最新 NOVA Max 运行文件…";
            ThreadPool.QueueUserWorkItem(delegate (object st)
            {
                string msg = "";
                Exception err = null;
                try
                {
                    msg = UpdateService.DownloadMaxPayload(delegate (string s)
                    {
                        try
                        {
                            BeginInvoke((MethodInvoker)delegate
                            {
                                if (noteLabel != null && !IsDisposed)
                                {
                                    noteLabel.ForeColor = T.Text2;
                                    noteLabel.Text = s;
                                }
                            });
                        }
                        catch { }
                    });
                }
                catch (Exception ex) { err = ex; }
                try
                {
                    BeginInvoke((MethodInvoker)delegate
                    {
                        maxBusy = false;
                        downloadMaxButton.Enabled = true;
                        Cursor = Cursors.Default;
                        if (err == null)
                        {
                            CheckAll();
                            noteLabel.ForeColor = T.Success;
                            noteLabel.Text = "✓ " + msg.Replace("\r\n", " ");
                            UpdateNav();
                        }
                        else
                        {
                            noteLabel.ForeColor = T.Danger;
                            noteLabel.Text = err.Message.Replace("\r\n", " ");
                            MessageBox.Show(this, err.Message, "下载 NOVA Max 运行文件失败", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                            UpdateNav();
                        }
                    });
                }
                catch { }
            });
        }

        /// <summary>后台线程下载引导固件；setBusy 与 onSuccess 都在 UI 线程回调，失败时弹窗并显示原因。</summary>
        public static void DownloadBootWithUi(Control ui, Label status, Action<bool> setBusy, Action<string> onSuccess)
        {
            Control root = ui;
            while (root != null && root.Parent != null) root = root.Parent;
            if (root == null) root = ui;
            if (setBusy != null) setBusy(true);
            status.ForeColor = T.Text2;
            status.Text = "正在下载引导固件（约 98 MB），完成后会自动校验…";
            ThreadPool.QueueUserWorkItem(delegate (object st)
            {
                string path = "";
                Exception err = null;
                try
                {
                    path = BootDownload.Download(delegate (int pct, long bytes)
                    {
                        try
                        {
                            root.BeginInvoke((MethodInvoker)delegate
                            {
                                status.ForeColor = T.Text2;
                                status.Text = "正在下载引导固件… " + pct + "%（" + Fs.FormatSize(bytes) + "）";
                            });
                        }
                        catch { }
                    });
                }
                catch (Exception ex) { err = ex; }
                try
                {
                    root.BeginInvoke((MethodInvoker)delegate
                    {
                        if (setBusy != null) setBusy(false);
                        if (path != "")
                        {
                            if (onSuccess != null) onSuccess(path);
                        }
                        else
                        {
                            status.ForeColor = T.Danger;
                            string msg = err == null ? "下载失败。" : err.Message;
                            status.Text = msg.Replace("\r\n", " ");
                            MessageBox.Show(root, msg, "下载引导固件失败", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                        }
                    });
                }
                catch { }
            });
        }

        public override bool CanNext
        {
            get { return embeddedOk && (S.Mode != InstallMode.FirstInstall || bootOk); }
        }
    }

    class BackupPage : WizardPage
    {
        Label existingLabel;
        Label resultLabel;
        CheckBox cleanLegacy;
        CheckBox backupLuts;
        RButton backupButton;
        CardPanel resultCard;

        public BackupPage(MainForm m) : base(m)
        {
            PageTitle = "备份卡上的旧文件";
            PageSubtitle = "写卡前，先把会被替换或删除的文件备份到电脑。";
            Hint = "备份只读取 SD 卡，不会改动你的照片。";
            Build();
        }

        void Build()
        {
            P("下面的文件如果已经存在，会被本工具替换或清理。建议全部备份：");
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            existingLabel = Label("正在检查…", T.FBody, T.Text2);
            existingLabel.SetBounds(18, 14, W - 40, 84);
            card.Controls.Add(existingLabel);
            AddRaw(card, 112, 12);

            backupLuts = Check("同时备份卡上的 LUTS 文件夹（不会删除）", true);
            cleanLegacy = Check("备份完成后清理旧版遗留文件：" + string.Join("、", Consts.LegacyFiles), true);
            cleanLegacy.ForeColor = T.Text2;

            backupButton = Primary("备份到电脑", 190);
            backupButton.Click += delegate { RunBackup(); };
            AddRaw(backupButton, 44, 8);

            resultCard = new CardPanel();
            resultCard.FillColor = T.SuccessBg;
            resultCard.BorderColor = Color.FromArgb(178, 227, 216);
            resultLabel = Label("", T.FSmall, T.Success);
            resultLabel.SetBounds(18, 12, W - 40, 60);
            resultCard.Controls.Add(resultLabel);
            resultCard.Visible = false;
            AddRaw(resultCard, 84, 8);

            Neutral("备份会存到「文档\\NOVA-GX9 备份」下。GX9CFG.BIN 和 LUTS 会保留。");
        }

        public override void OnEnter()
        {
            ScanExisting();
        }

        void ScanExisting()
        {
            if (S.Preview)
            {
                existingLabel.ForeColor = T.Text2;
                existingLabel.Height = T.U(84);
                string filesLine = "";
                foreach (RouteFileSpec f in RouteSpec.For(S.Route).Files)
                {
                    if (filesLine != "") filesLine += "   ";
                    filesLine += f.Name + " " + Fs.FormatSize(f.Size);
                }
                existingLabel.Text = "检测到以下文件（预览示例）：\r\n" + filesLine +
                    "\r\nGX9CFG.BIN 12.0 KB   LUTS\\ 共 2 个 LUT 文件";
                backupButton.Enabled = true;
                cleanLegacy.Enabled = true;
                UpdateNav();
                return;
            }
            if (S.Card == null)
            {
                existingLabel.Text = "还没有选择 SD 卡，请回到第 2 步选择。";
                backupButton.Enabled = false;
                UpdateNav();
                return;
            }
            List<CardOps.Existing> files = CardOps.ScanPayload(S.CardRoot);
            List<CardOps.Existing> legacy = CardOps.ScanLegacy(S.CardRoot);
            int luts = CardOps.CountLuts(S.CardRoot);
            List<string> lines = new List<string>();
            foreach (CardOps.Existing e in files) lines.Add("· " + e.Name + "   " + Fs.FormatSize(e.Size));
            foreach (CardOps.Existing e in legacy) lines.Add("· " + e.Name + "（旧版遗留）");
            if (luts > 0) lines.Add("· LUTS\\  共 " + luts + " 个 LUT 文件");
            if (lines.Count == 0)
            {
                existingLabel.Text = "卡根没有旧版 NOVA 文件，不需要备份。";
                existingLabel.ForeColor = T.Success;
                S.BackupDone = true;
                S.BackupSkipped = true;
                backupButton.Enabled = false;
                cleanLegacy.Enabled = false;
                UpdateNav();
                return;
            }
            existingLabel.Text = "检测到以下文件：\r\n" + string.Join("\r\n", lines.ToArray());
            existingLabel.ForeColor = T.Text2;
            existingLabel.Height = T.U(Math.Min(150, 20 + lines.Count * 18));
            backupButton.Enabled = true;
            UpdateNav();
        }

        void RunBackup()
        {
            if (S.Preview)
            {
                if (S.BackupDir == "") S.BackupDir = Path.Combine(Fs.DocumentsNew, "卡备份-预览");
                S.BackupDone = true;
                S.BackupSkipped = false;
                resultCard.Visible = true;
                resultCard.FillColor = T.SuccessBg;
                resultCard.BorderColor = Color.FromArgb(178, 227, 216);
                resultLabel.ForeColor = T.Success;
                resultLabel.Height = 60;
                resultLabel.Text = "备份完成，共 4 项。\r\n已清理：NOVAHOLD.CFG、NOVAUI.CFG（预览模拟）\r\n备份位置：" + S.BackupDir + "（预览模式：未真正写盘）";
                UpdateNav();
                return;
            }
            if (S.Card == null) return;
            Cursor = Cursors.WaitCursor;
            backupButton.Enabled = false;
            try
            {
                if (S.BackupDir == "") S.BackupDir = Path.Combine(Fs.DocumentsNew, "卡备份-" + Fs.Stamp());
                List<string> manifest;
                List<string> copied = CardOps.Backup(S.CardRoot, S.BackupDir, backupLuts.Checked, out manifest);
                List<string> removed = new List<string>();
                if (cleanLegacy.Checked)
                {
                    List<CardOps.Existing> legacyList = CardOps.ScanLegacy(S.CardRoot);
                    if (legacyList.Count > 0)
                    {
                        CardTx legacyTx = CardTx.Begin(S.CardRoot, "清理旧版遗留文件", false);
                        try
                        {
                            foreach (CardOps.Existing le in legacyList)
                                if (legacyTx.Delete(le.Name)) removed.Add(le.Name);
                            legacyTx.Commit();
                            S.LastTxDir = legacyTx.Dir;
                        }
                        catch (Exception lex)
                        {
                            List<string> lerrs = legacyTx.Rollback();
                            throw new ToolException("清理旧版文件失败：" + lex.Message +
                                (lerrs.Count == 0 ? "（已自动回滚）" : "（回滚问题：" + string.Join("；", lerrs.ToArray()) + "）"));
                        }
                    }
                }
                S.BackupDone = true;
                S.BackupSkipped = false;

                resultCard.Visible = true;
                resultCard.FillColor = T.SuccessBg;
                resultCard.BorderColor = Color.FromArgb(178, 227, 216);
                resultLabel.ForeColor = T.Success;
                resultLabel.Text = "备份完成，共 " + copied.Count + " 项。" +
                    (removed.Count > 0 ? "\r\n已清理：" + string.Join("、", removed.ToArray()) : "") +
                    "\r\n备份位置：" + S.BackupDir;
                resultLabel.Height = 60;
            }
            catch (Exception ex)
            {
                resultCard.Visible = true;
                resultCard.FillColor = T.DangerBg;
                resultCard.BorderColor = Color.FromArgb(244, 189, 184);
                resultLabel.ForeColor = T.Danger;
                resultLabel.Text = "备份失败：" + ex.Message;
            }
            finally
            {
                Cursor = Cursors.Default;
                backupButton.Enabled = true;
                UpdateNav();
            }
        }

        public override bool CanNext
        {
            get { return S.BackupDone; }
        }

        public override string NextText
        {
            get
            {
                if (!S.BackupDone) return "请先备份";
                return S.Mode == InstallMode.Restore ? "下一步：恢复原厂" : "下一步：写入运行卡";
            }
        }
    }

    class WritePage : WizardPage
    {
        CheckBox confirm;
        RButton writeButton;
        ProgressBar bar;
        Label status;
        Label backupState;
        RButton backupButton;
        Label result;
        CardPanel resultCard;
        Panel backupRow;
        Label rootLabel;
        Label ldrSizeLabel, ldrShaLabel, uiSizeLabel, uiShaLabel, lutsSizeLabel, lutsShaLabel;
        Label ldrDescLabel, uiDescLabel, lutsDescLabel;

        public WritePage(MainForm m) : base(m)
        {
            PageTitle = "写入运行文件";
            PageSubtitle = "把运行文件复制到 SD 卡根目录并核对。";
            Hint = "不要套文件夹：直接放到 SD 卡根目录。";
            Build();
        }

        void Build()
        {
            rootLabel = P("即将写入 SD 卡根目录（尚未选择 SD 卡）：");

            AddFilePlan(Consts.LdrName, "运行引导", 0);
            AddFilePlan(Consts.UiName, "界面与中文字库", 1);
            AddFilePlan(Consts.LutsName, "内置胶卷 LUT 库", 2);

            Info("写入后会自动读回核对；失败会报错并自动回滚。");

            backupRow = new Panel();
            backupRow.BackColor = Color.Transparent;
            backupState = Label("", T.FSmall, T.WarnText);
            backupState.SetBounds(0, 12, 480, 40);
            backupRow.Controls.Add(backupState);
            backupButton = Secondary("先备份卡上旧文件", 160);
            backupButton.Location = new Point(500, 0);
            backupButton.Click += delegate { BackupInline(); };
            backupRow.Controls.Add(backupButton);
            AddRaw(backupRow, 44, 6);

            confirm = Check("我确认卡里的照片已经备份，现在把运行文件写入这张卡。", false);
            confirm.CheckedChanged += delegate { UpdateNav(); };

            writeButton = Primary("写入并校验", 190);
            writeButton.Click += delegate { RunWrite(); };
            AddRaw(writeButton, 44, 6);

            bar = new ProgressBar();
            bar.Minimum = 0;
            bar.Maximum = 100;
            bar.Style = ProgressBarStyle.Continuous;
            bar.Visible = false;
            AddRaw(bar, 10, 6);

            status = Label("", T.FSmall, T.Text2);
            AddRaw(status, 20, 4);

            resultCard = new CardPanel();
            resultCard.FillColor = T.SuccessBg;
            resultCard.BorderColor = Color.FromArgb(178, 227, 216);
            result = Label("", T.FBody, T.Success);
            result.SetBounds(18, 12, W - 40, 54);
            resultCard.Controls.Add(result);
            resultCard.Visible = false;
            AddRaw(resultCard, 78, 6);

            Warn("写完后：安全弹出 SD 卡 → 插回相机 → 拔掉电池约 30 秒再装回 → 开机。");
        }

        void AddFilePlan(string name, string desc, int kind)
        {
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            card.Radius = 8;
            Label n = Label(name, T.FBodyBold, T.Text);
            n.SetBounds(16, 10, 260, 20);
            Label d = Label(desc, T.FSmall, T.Text2);
            d.SetBounds(16, 32, 300, 16);
            Label s = Label("", T.FSmall, T.Text2);
            s.SetBounds(390, 16, 150, 18);
            s.TextAlign = ContentAlignment.MiddleRight;
            Label h = Label("", T.FTiny, T.Muted);
            h.SetBounds(552, 16, 170, 18);
            card.Controls.Add(n);
            card.Controls.Add(d);
            card.Controls.Add(s);
            card.Controls.Add(h);
            if (kind == 0) { ldrDescLabel = d; ldrSizeLabel = s; ldrShaLabel = h; }
            else if (kind == 1) { uiDescLabel = d; uiSizeLabel = s; uiShaLabel = h; }
            else { lutsDescLabel = d; lutsSizeLabel = s; lutsShaLabel = h; }
            AddRaw(card, 56, 8);
        }

        void RefreshPlan()
        {
            RouteSpec spec = RouteSpec.For(S.Route);
            bool max = S.Route == NovaRoute.Max;
            PageSubtitle = max
                ? "把 GX9LDR.BIN、NOVAUI.BIN、NOVALUTS.BIN 复制到 SD 卡根目录并核对。"
                : "把 GX9LDR.BIN 和 NOVAUI.BIN 复制到 SD 卡根目录并核对。";
            ApplyTexts();
            if (S.Preview)
            {
                SetPlanPreview(ldrDescLabel, ldrSizeLabel, ldrShaLabel, spec, Consts.LdrName, "运行引导");
                SetPlanPreview(uiDescLabel, uiSizeLabel, uiShaLabel, spec, Consts.UiName, "界面与中文字库");
                if (max) SetPlanPreview(lutsDescLabel, lutsSizeLabel, lutsShaLabel, spec, Consts.LutsName, "内置胶卷 LUT 库");
                else SetLiteLutsPlan();
                return;
            }
            PayloadInfo ldr = Payload.GetInfo(S.Route, Consts.LdrName);
            PayloadInfo ui = Payload.GetInfo(S.Route, Consts.UiName);
            if (ldrDescLabel != null) ldrDescLabel.Text = "运行引导 · " + ldr.Source + " · " + ldr.Tag;
            if (ldrSizeLabel != null) ldrSizeLabel.Text = Fs.FormatSize(ldr.Size);
            if (ldrShaLabel != null) ldrShaLabel.Text = "SHA " + Fs.ShortHash(ldr.Sha);
            if (uiDescLabel != null) uiDescLabel.Text = "界面与中文字库 · " + ui.Source + " · " + ui.Tag;
            if (uiSizeLabel != null) uiSizeLabel.Text = Fs.FormatSize(ui.Size);
            if (uiShaLabel != null) uiShaLabel.Text = "SHA " + Fs.ShortHash(ui.Sha);
            if (max)
            {
                PayloadInfo luts = Payload.GetInfo(S.Route, Consts.LutsName);
                if (lutsDescLabel != null) lutsDescLabel.Text = "内置胶卷 LUT 库 · " + luts.Source + " · " + luts.Tag;
                if (lutsSizeLabel != null) lutsSizeLabel.Text = Fs.FormatSize(luts.Size);
                if (lutsShaLabel != null) lutsShaLabel.Text = "SHA " + Fs.ShortHash(luts.Sha);
            }
            else SetLiteLutsPlan();
        }

        void SetLiteLutsPlan()
        {
            if (lutsDescLabel != null) lutsDescLabel.Text = "内置胶卷 LUT 库 · NOVA Lite 不需要";
            if (lutsSizeLabel != null) lutsSizeLabel.Text = "—";
            if (lutsShaLabel != null) lutsShaLabel.Text = "";
        }

        void SetPlanPreview(Label descLbl, Label sizeLbl, Label shaLbl, RouteSpec spec, string name, string label)
        {
            RouteFileSpec f = spec.FindFile(name);
            if (f == null) return;
            if (descLbl != null) descLbl.Text = label + " · 预览（演示）";
            if (sizeLbl != null) sizeLbl.Text = Fs.FormatSize(f.Size);
            if (shaLbl != null) shaLbl.Text = "SHA " + Fs.ShortHash(f.Sha);
        }

        string PreviewWriteText()
        {
            RouteSpec spec = RouteSpec.For(S.Route);
            string names = "";
            foreach (RouteFileSpec f in spec.Files)
            {
                if (names != "") names += "  ";
                names += f.Name;
            }
            return "写入完成，已逐个读回校验（预览模式：模拟结果，未写卡）：\r\n" + names;
        }

        bool RouteFilesStillThere()
        {
            RouteSpec spec = RouteSpec.For(S.Route);
            foreach (RouteFileSpec f in spec.Files)
            {
                string p = Fs.ResolveLoose(S.CardRoot, f.Name);
                if (!File.Exists(p)) return false;
                PayloadInfo info = Payload.GetInfo(S.Route, f.Name);
                string want = (info != null && info.Data != null) ? info.Sha : f.Sha;
                if (!Fs.EqualsHash(Fs.Sha256File(p), want)) return false;
            }
            return true;
        }

        public override void OnEnter()
        {
            RefreshPlan();
            if (S.Preview)
            {
                rootLabel.Text = "即将写入 SD 卡根目录（" + (S.Card == null ? "D:\\" : S.Card.Root) + " · 预览模式）：";
                backupState.ForeColor = T.Success;
                backupState.Text = "卡上旧文件已备份：" + (S.BackupDir == "" ? "（预览）" : S.BackupDir);
                backupRow.Visible = true;
                backupButton.Visible = false;
                confirm.Enabled = true;
                confirm.Checked = true;
                writeButton.Enabled = true;
                if (S.RuntimeWritten)
                {
                    resultCard.Visible = true;
                    resultCard.FillColor = T.SuccessBg;
                    resultCard.BorderColor = Color.FromArgb(178, 227, 216);
                    result.ForeColor = T.Success;
                    result.Height = T.U(86);
                    result.Text = PreviewWriteText();
                }
                else
                {
                    resultCard.Visible = false;
                }
                UpdateNav();
                return;
            }
            if (rootLabel != null)
            {
                rootLabel.Text = "即将写入 SD 卡根目录（" + (S.Card == null ? "尚未选卡" : S.CardRoot) + "）：";
            }
            if (S.Card == null)
            {
                rootLabel.Text = "即将写入 SD 卡根目录（尚未选择 SD 卡）：";
                backupState.Text = "还没有选择 SD 卡，请回到第 2 步选择。";
                backupState.ForeColor = T.Danger;
                backupRow.Visible = false;
                UpdateNav();
                return;
            }
            if (S.RuntimeWritten && !RouteFilesStillThere())
            {
                S.RuntimeWritten = false;
                S.Written.Clear();
            }
            List<CardOps.Existing> old = CardOps.ScanPayload(S.CardRoot);
            if (old.Count == 0)
            {
                backupState.Text = "卡根没有旧版运行文件，会直接写入。";
                backupState.ForeColor = T.Text2;
                backupRow.Visible = false;
                S.BackupDone = true;
            }
            else if (S.BackupDone)
            {
                backupState.Text = "卡上旧文件已备份：" + (S.BackupDir == "" ? "（已备份）" : S.BackupDir);
                backupState.ForeColor = T.Success;
                backupRow.Visible = true;
                backupButton.Visible = false;
            }
            else
            {
                backupState.Text = "卡根已有 " + old.Count + " 个旧文件，写入前建议先备份。";
                backupState.ForeColor = T.WarnText;
                backupRow.Visible = true;
                backupButton.Visible = true;
            }
            if (S.RuntimeWritten)
            {
                resultCard.Visible = true;
                result.Text = "这张卡已经写入过运行文件。如需重新写入，勾选确认后再次点击「写入并校验」。";
                result.ForeColor = T.Success;
            }
            UpdateNav();
        }

        void BackupInline()
        {
            if (S.Preview)
            {
                if (S.BackupDir == "") S.BackupDir = Path.Combine(Fs.DocumentsNew, "卡备份-预览");
                S.BackupDone = true;
                backupState.Text = "已备份到：" + S.BackupDir + "（预览模拟）";
                backupState.ForeColor = T.Success;
                backupButton.Visible = false;
                UpdateNav();
                return;
            }
            if (S.Card == null) return;
            Cursor = Cursors.WaitCursor;
            try
            {
                if (S.BackupDir == "") S.BackupDir = Path.Combine(Fs.DocumentsNew, "卡备份-" + Fs.Stamp());
                List<string> manifest;
                CardOps.Backup(S.CardRoot, S.BackupDir, true, out manifest);
                S.BackupDone = true;
                backupState.Text = "已备份到：" + S.BackupDir;
                backupState.ForeColor = T.Success;
                backupButton.Visible = false;
                UpdateNav();
            }
            catch (Exception ex)
            {
                backupState.Text = "备份失败：" + ex.Message;
                backupState.ForeColor = T.Danger;
            }
            finally
            {
                Cursor = Cursors.Default;
            }
        }

        void RunWrite()
        {
            if (S.Preview)
            {
                S.RuntimeWritten = true;
                resultCard.Visible = true;
                resultCard.FillColor = T.SuccessBg;
                resultCard.BorderColor = Color.FromArgb(178, 227, 216);
                result.ForeColor = T.Success;
                result.Height = T.U(86);
                result.Text = PreviewWriteText();
                status.Text = "完成（预览模式）。";
                UpdateNav();
                return;
            }
            if (S.Card == null) return;
            if (!confirm.Checked)
            {
                MessageBox.Show(this, "请先勾选确认。", "还没有确认", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            writeButton.Enabled = false;
            bar.Visible = true;
            bar.Value = 0;
            Cursor = Cursors.WaitCursor;
            CardTx tx = null;
            try
            {
                RouteSpec spec = RouteSpec.For(S.Route);
                List<PayloadInfo> infos = new List<PayloadInfo>();
                foreach (RouteFileSpec f in spec.Files)
                {
                    PayloadInfo info = Payload.GetInfo(S.Route, f.Name);
                    if (info == null || info.Data == null || info.Data.Length == 0)
                        throw new ToolException("找不到 " + f.Name + "（" + spec.Label + "），请回到「检查安装文件」页处理后再写入。");
                    infos.Add(info);
                }
                string root = S.CardRoot;
                tx = CardTx.Begin(root, "写入运行卡", false);
                int done = 0;
                foreach (PayloadInfo info in infos)
                {
                    status.Text = "正在写入 " + info.Name + "…";
                    Application.DoEvents();
                    tx.WriteBytes(info.Name, info.Data);
                    done++;
                    bar.Value = done * 100 / infos.Count;
                    Application.DoEvents();
                }
                bool removedForeign = false;
                if (S.Route == NovaRoute.Lite && tx.Delete(Consts.LutsName)) removedForeign = true;
                tx.Commit();
                S.LastTxDir = tx.Dir;
                S.BackupDone = true;

                S.Written.Clear();
                foreach (PayloadInfo info in infos)
                {
                    WrittenFile w = new WrittenFile();
                    w.Name = info.Name;
                    w.Path = Path.Combine(root, info.Name);
                    w.Size = info.Size;
                    w.Sha = info.Sha;
                    S.AddWritten(w.Path, w.Sha);
                }
                S.RuntimeWritten = true;
                resultCard.Visible = true;
                resultCard.FillColor = T.SuccessBg;
                resultCard.BorderColor = Color.FromArgb(178, 227, 216);
                result.ForeColor = T.Success;
                result.Height = T.U(86);
                result.Text = "写入完成，已读回校验 " + infos.Count + " 个文件（" + spec.Label + "）" +
                    (removedForeign ? "；已清理旧路线的 NOVALUTS.BIN" : "") +
                    "\r\n写入前自动备份：" + tx.Dir;
                status.Text = "完成。";
            }
            catch (Exception ex)
            {
                string rb = "";
                if (tx != null)
                {
                    List<string> errs = tx.Rollback();
                    rb = errs.Count == 0 ? "\r\n已自动回滚到写入前状态。" : "\r\n回滚存在问题：" + string.Join("；", errs.ToArray());
                }
                resultCard.Visible = true;
                resultCard.FillColor = T.DangerBg;
                resultCard.BorderColor = Color.FromArgb(244, 189, 184);
                result.ForeColor = T.Danger;
                result.Text = "写入失败：\r\n" + ex.Message + rb;
                status.Text = "失败。";
            }
            finally
            {
                Cursor = Cursors.Default;
                writeButton.Enabled = true;
                if (bar.Value < 100) bar.Value = 100;
                UpdateNav();
            }
        }

        void CopyWithProgress(string src, string dst, int startPct, int endPct)
        {
            Fs.CopyVerify(src, dst, delegate (int pct)
            {
                bar.Value = Math.Min(100, startPct + (endPct - startPct) * pct / 100);
                Application.DoEvents();
            });
        }

        public override bool CanNext
        {
            get { return S.RuntimeWritten; }
        }

        public override string NextText
        {
            get { return "下一步：LUT（可选）"; }
        }
    }
}
