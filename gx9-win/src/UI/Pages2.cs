using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace NovaGx9
{
    class LutEntry
    {
        public string Source;
        public string FileName;
        public int CubeSize;
        public string Title = "";
        public string TitleOverride = "";
        public string StyleChoice = "AUTO";
        public int StyleCode;
        public string StyleText = "保留原标注（无）";
        public int Slot;
        public bool Done;
        public string Status = "待烘焙";
        public long OutputSize;
        public string Sha;
    }

    class LutPage : WizardPage
    {
        ListView grid;
        NumericUpDown startSlot;
        Label occupancy;
        Label status;
        TextBox editTitle;
        ComboBox editStyle;
        bool syncing;
        List<LutEntry> entries = new List<LutEntry>();
        List<int> occupied = new List<int>();
        RButton bakeButton;
        bool autoLutTried;

        public LutPage(MainForm m) : base(m)
        {
            PageTitle = "自定义 LUT（可选）";
            PageSubtitle = "把 .cube 色彩文件转换成相机使用的 .S5L，最多 64 个。没有 LUT 可以直接跳过。";
            Hint = "这一步可以跳过。已有的 LUT 槽位不会被覆盖。";
            Build();
        }

        void Build()
        {
            occupancy = Label("正在读取卡上的 LUT…", T.FSmall, T.Text2);
            AddRaw(occupancy, 22, 6);

            Panel row = new Panel();
            row.BackColor = Color.Transparent;
            RButton add = Secondary("添加 .cube 文件…", 150);
            add.Location = new Point(0, 0);
            add.Click += delegate { AddFiles(); };
            row.Controls.Add(add);
            RButton folder = Secondary("从文件夹导入…", 150);
            folder.Location = new Point(160, 0);
            folder.Click += delegate { AddFolder(); };
            row.Controls.Add(folder);
            RButton clear = Secondary("清空列表", 100);
            clear.Location = new Point(320, 0);
            clear.Click += delegate { entries.Clear(); RefreshGrid(); UpdateNav(); };
            row.Controls.Add(clear);
            Label dropHint = Label("也可以把 .cube 文件 / 文件夹直接拖进窗口", T.FSmall, T.Muted);
            dropHint.SetBounds(432, 12, 300, 20);
            row.Controls.Add(dropHint);
            AddRaw(row, 44, 8);

            Panel slotRow = new Panel();
            slotRow.BackColor = Color.Transparent;
            Label lbl = Label("起始槽位", T.FSmall, T.Text2);
            lbl.SetBounds(0, 12, 66, 20);
            slotRow.Controls.Add(lbl);
            startSlot = new NumericUpDown();
            startSlot.Minimum = 1;
            startSlot.Maximum = 64;
            startSlot.Value = 1;
            startSlot.Font = T.FBody;
            startSlot.SetBounds(70, 8, 70, 26);
            startSlot.ValueChanged += delegate { AssignSlots(); };
            slotRow.Controls.Add(startSlot);
            Label tip = Label("（会自动跳过已占用的槽位）", T.FSmall, T.Muted);
            tip.SetBounds(152, 12, 300, 20);
            slotRow.Controls.Add(tip);
            AddRaw(slotRow, 40, 6);

            Panel editRow = new Panel();
            editRow.BackColor = Color.Transparent;
            Label lTitle = Label("选中项名称", T.FSmall, T.Text2);
            lTitle.SetBounds(0, 11, 78, 20);
            editRow.Controls.Add(lTitle);
            editTitle = new TextBox();
            editTitle.Font = T.FBody;
            editTitle.SetBounds(80, 7, 170, 28);
            editRow.Controls.Add(editTitle);
            Label lStyle = Label("照片格调", T.FSmall, T.Text2);
            lStyle.SetBounds(260, 11, 60, 20);
            editRow.Controls.Add(lStyle);
            editStyle = new ComboBox();
            editStyle.DropDownStyle = ComboBoxStyle.DropDownList;
            editStyle.Font = T.FSmall;
            editStyle.SetBounds(324, 7, 160, 28);
            for (int i = 0; i < LutNaming.ChoiceLabels.Length; i++) editStyle.Items.Add(LutNaming.ChoiceLabels[i]);
            editStyle.SelectedIndex = 0;
            editRow.Controls.Add(editStyle);
            RButton apply = Secondary("应用到选中", 92);
            apply.Location = new Point(494, 3);
            apply.Height = 34;
            apply.Click += delegate { ApplyEditor(); };
            editRow.Controls.Add(apply);
            RButton reset = Secondary("恢复默认", 82);
            reset.Location = new Point(594, 3);
            reset.Height = 34;
            reset.Click += delegate { ResetEditor(); };
            editRow.Controls.Add(reset);
            AddRaw(editRow, 42, 6);

            grid = new ListView();
            grid.View = View.Details;
            grid.FullRowSelect = true;
            grid.GridLines = false;
            grid.HideSelection = false;
            grid.HeaderStyle = ColumnHeaderStyle.Nonclickable;
            grid.Font = T.FBody;
            grid.BackColor = Color.White;
            grid.ForeColor = T.Text;
            grid.Columns.Add("文件", 150);
            grid.Columns.Add("机内名称", 170);
            grid.Columns.Add("照片格调", 120);
            grid.Columns.Add("槽位", 50);
            grid.Columns.Add("状态", 170);
            grid.SelectedIndexChanged += delegate { LoadSelectedEditor(); };
            grid.DoubleClick += delegate { if (editTitle != null) { editTitle.Focus(); editTitle.SelectAll(); } };
            AddRaw(grid, 150, 8);

            bakeButton = Primary("烘焙并写入 SD 卡", 210);
            bakeButton.Click += delegate { BakeAll(); };
            AddRaw(bakeButton, 44, 6);

            status = Label("", T.FSmall, T.Text2);
            AddRaw(status, 38, 6);

            Link("打开本地批量转换工具（拖拽 / 改名 / 格调 / MAP.TXT）…",
                delegate { using (LutBatchForm f = new LutBatchForm()) f.ShowDialog(this); });

            Info("只支持 3D .cube（LUT_3D_SIZE 2–65）。带 LUT_1D_SIZE 的 shaper LUT 和 .vlt 不支持，请先用 Resolve 等工具导出为 .cube。每个输出文件应为 22,660 字节。");
            Muted("机内名称最多 23 个 UTF-8 字节（约 7 个汉字），同批重名会自动加 -2/-3；照片格调可保留原标注、清除或手动指定。");
            EnableDrop(this);
        }

        void EnableDrop(Control c)
        {
            c.AllowDrop = true;
            c.DragEnter += delegate (object s, DragEventArgs e)
            {
                if (e.Data.GetDataPresent(DataFormats.FileDrop)) e.Effect = DragDropEffects.Copy;
                else e.Effect = DragDropEffects.None;
            };
            c.DragDrop += delegate (object s, DragEventArgs e)
            {
                string[] dropped = e.Data.GetData(DataFormats.FileDrop) as string[];
                if (dropped != null) AddDropped(dropped);
            };
            foreach (Control child in c.Controls) EnableDrop(child);
        }

        void AddDropped(string[] paths)
        {
            List<string> files = new List<string>();
            foreach (string p in paths)
            {
                if (Directory.Exists(p))
                {
                    List<string> dirFiles = new List<string>(Directory.GetFiles(p, "*.cube"));
                    dirFiles.Sort(StringComparer.OrdinalIgnoreCase);
                    files.AddRange(dirFiles);
                }
                else if (File.Exists(p) && p.EndsWith(".cube", StringComparison.OrdinalIgnoreCase))
                {
                    files.Add(p);
                }
            }
            AddPaths(files.ToArray());
        }

        public override void OnEnter()
        {
            if (grid != null && grid.Columns.Count == 5)
            {
                grid.Columns[0].Width = T.U(150);
                grid.Columns[1].Width = T.U(170);
                grid.Columns[2].Width = T.U(120);
                grid.Columns[3].Width = T.U(50);
                grid.Columns[4].Width = T.U(170);
            }
            if (!autoLutTried && entries.Count == 0)
            {
                autoLutTried = true;
                string folder = Locator.FindLutFolder();
                if (!string.IsNullOrEmpty(folder))
                {
                    List<string> files = new List<string>(Directory.GetFiles(folder, "*.cube"));
                    files.Sort(StringComparer.OrdinalIgnoreCase);
                    if (files.Count > 0)
                    {
                        AddPaths(files.ToArray());
                        status.Text = "已自动发现 exe 旁边分享包里的 " + entries.Count + " 个 .cube（" + folder + "），已加入列表；不需要可点「清空列表」。";
                        status.ForeColor = T.Text2;
                    }
                }
            }
            ReloadOccupancy();
        }

        void ReloadOccupancy()
        {
            if (S.Card == null)
            {
                occupancy.Text = "尚未选择 SD 卡。";
                return;
            }
            occupied = CardOps.OccupiedSlots(S.CardRoot);
            if (occupied.Count == 0)
            {
                occupancy.Text = "卡上 LUTS\\ 目录为空，共 0 / 64 个槽位。";
            }
            else
            {
                occupancy.Text = "卡上已占用 " + occupied.Count + " / 64 个槽位：" + string.Join(", ", occupied.ConvertAll(delegate (int i) { return i.ToString(); }).ToArray());
            }
            occupancy.ForeColor = T.Text2;
            int first = 1;
            while (occupied.Contains(first) && first <= 64) first++;
            if (first > 64) first = 64;
            startSlot.Value = first;
            AssignSlots();
            RefreshGrid();
        }

        void AddFiles()
        {
            using (OpenFileDialog d = new OpenFileDialog())
            {
                d.Title = "选择 .cube 文件（可多选）";
                d.Filter = "3D LUT (*.cube)|*.cube|所有文件 (*.*)|*.*";
                d.Multiselect = true;
                if (d.ShowDialog(this) != DialogResult.OK) return;
                AddPaths(d.FileNames);
            }
        }

        void AddFolder()
        {
            using (FolderBrowserDialog d = new FolderBrowserDialog())
            {
                d.Description = "选择包含 .cube 文件的文件夹";
                if (d.ShowDialog(this) != DialogResult.OK) return;
                List<string> files = new List<string>();
                foreach (string p in Directory.GetFiles(d.SelectedPath, "*.cube"))
                {
                    files.Add(p);
                }
                files.Sort(StringComparer.OrdinalIgnoreCase);
                AddPaths(files.ToArray());
            }
        }

        void AddPaths(string[] paths)
        {
            int added = 0;
            List<string> errors = new List<string>();
            foreach (string p in paths)
            {
                if (entries.Count >= 64)
                {
                    errors.Add("最多 64 个 LUT，其余文件已忽略。");
                    break;
                }
                try
                {
                    LutBaker.Cube cube = LutBaker.ReadCube(p);
                    LutEntry e = new LutEntry();
                    e.Source = p;
                    e.FileName = Path.GetFileName(p);
                    e.CubeSize = cube.Size;
                    e.TitleOverride = "";
                    e.StyleChoice = "AUTO";
                    entries.Add(e);
                    added++;
                }
                catch (Exception ex)
                {
                    errors.Add(Path.GetFileName(p) + "：" + ex.Message);
                }
            }
            RebuildPlansSafe();
            AssignSlots();
            RefreshGrid();
            if (errors.Count > 0)
            {
                MessageBox.Show(this, string.Join("\r\n", errors.ToArray()), "部分文件没有添加",
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
            if (added == 0 && errors.Count == 0) status.Text = "没有添加文件。";
        }

        void RebuildPlansSafe()
        {
            try
            {
                RebuildPlans();
            }
            catch (Exception ex)
            {
                status.Text = ex.Message;
                status.ForeColor = T.Danger;
            }
        }

        void RebuildPlans()
        {
            if (entries.Count == 0) return;
            List<string> paths = new List<string>();
            Dictionary<string, string> titles = new Dictionary<string, string>();
            Dictionary<string, string> styles = new Dictionary<string, string>();
            foreach (LutEntry e in entries)
            {
                paths.Add(e.Source);
                string key = LutNaming.Key(e.Source);
                if (!string.IsNullOrEmpty(e.TitleOverride)) titles[key] = e.TitleOverride;
                styles[key] = e.StyleChoice;
            }
            List<LutTitlePlan> plans = LutNaming.BuildPlans(paths, titles, styles);
            for (int i = 0; i < entries.Count && i < plans.Count; i++)
            {
                entries[i].Title = plans[i].Title;
                entries[i].StyleCode = plans[i].StyleCode;
                entries[i].StyleText = LutNaming.StyleDisplay(entries[i].StyleChoice, plans[i].StyleCode);
            }
        }

        void AssignSlots()
        {
            int slot = (int)startSlot.Value;
            foreach (LutEntry e in entries)
            {
                if (e.Done) continue;
                while (occupied.Contains(slot)) slot++;
                if (slot > 64) { e.Slot = 0; continue; }
                e.Slot = slot;
                slot++;
            }
            RefreshGrid();
        }

        void RefreshGrid()
        {
            if (grid == null) return;
            int sel = grid.SelectedIndices.Count > 0 ? grid.SelectedIndices[0] : -1;
            syncing = true;
            grid.BeginUpdate();
            grid.Items.Clear();
            foreach (LutEntry e in entries)
            {
                ListViewItem item = new ListViewItem(e.FileName);
                item.SubItems.Add(e.Title);
                item.SubItems.Add(e.StyleText);
                item.SubItems.Add(e.Slot > 0 ? e.Slot.ToString() : "无空位");
                item.SubItems.Add(e.Status);
                if (e.Done) item.ForeColor = T.Success;
                else if (e.Slot == 0) item.ForeColor = T.Danger;
                grid.Items.Add(item);
            }
            grid.EndUpdate();
            if (sel >= 0 && sel < grid.Items.Count) grid.Items[sel].Selected = true;
            syncing = false;
            occupancy.ForeColor = T.Text2;
            startSlot.Enabled = true;
            LoadSelectedEditor();
        }

        void LoadSelectedEditor()
        {
            if (syncing || grid == null || editTitle == null || editStyle == null) return;
            int idx = grid.SelectedIndices.Count > 0 ? grid.SelectedIndices[0] : -1;
            syncing = true;
            if (idx >= 0 && idx < entries.Count)
            {
                LutEntry e = entries[idx];
                editTitle.Text = string.IsNullOrEmpty(e.TitleOverride) ? e.Title : e.TitleOverride;
                editStyle.SelectedIndex = LutNaming.ChoiceIndex(e.StyleChoice);
                editTitle.Enabled = true;
                editStyle.Enabled = true;
            }
            else
            {
                editTitle.Text = "";
                editStyle.SelectedIndex = 0;
                editTitle.Enabled = false;
                editStyle.Enabled = false;
            }
            syncing = false;
        }

        void ApplyEditor()
        {
            int idx = grid.SelectedIndices.Count > 0 ? grid.SelectedIndices[0] : -1;
            if (idx < 0 || idx >= entries.Count)
            {
                status.Text = "请先在列表里选择一个 LUT。";
                status.ForeColor = T.WarnText;
                return;
            }
            LutEntry e = entries[idx];
            string title = editTitle.Text == null ? "" : editTitle.Text.Trim();
            string style = editStyle.SelectedIndex >= 0 ? LutNaming.ChoiceValues[editStyle.SelectedIndex] : "AUTO";
            string oldTitle = e.TitleOverride;
            string oldStyle = e.StyleChoice;
            e.TitleOverride = title;
            e.StyleChoice = style;
            try
            {
                RebuildPlans();
                status.Text = "已更新：" + e.FileName + " → 名称「" + e.Title + "」，格调 " + e.StyleText;
                status.ForeColor = T.Success;
            }
            catch (Exception ex)
            {
                e.TitleOverride = oldTitle;
                e.StyleChoice = oldStyle;
                status.Text = ex.Message;
                status.ForeColor = T.Danger;
            }
            RefreshGrid();
            if (idx < grid.Items.Count) grid.Items[idx].Selected = true;
            LoadSelectedEditor();
        }

        void ResetEditor()
        {
            int idx = grid.SelectedIndices.Count > 0 ? grid.SelectedIndices[0] : -1;
            if (idx < 0 || idx >= entries.Count) return;
            entries[idx].TitleOverride = "";
            entries[idx].StyleChoice = "AUTO";
            RebuildPlansSafe();
            RefreshGrid();
            if (idx < grid.Items.Count) grid.Items[idx].Selected = true;
            LoadSelectedEditor();
        }

        void BakeAll()
        {
            if (S.Card == null)
            {
                MessageBox.Show(this, "请先选择 SD 卡。", "缺少 SD 卡", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (entries.Count == 0)
            {
                MessageBox.Show(this, "列表是空的。点「添加 .cube 文件」选择 LUT，或直接点下一步跳过。", "没有 LUT",
                    MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            try { RebuildPlans(); }
            catch (Exception ex)
            {
                MessageBox.Show(this, ex.Message, "名称/格调错误", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            List<LutEntry> todo = entries.FindAll(delegate (LutEntry e) { return !e.Done; });
            if (todo.Count == 0)
            {
                status.Text = "所有 LUT 都已经写入。";
                return;
            }
            int invalid = entries.FindAll(delegate (LutEntry e) { return e.Slot == 0; }).Count;
            if (invalid > 0)
            {
                MessageBox.Show(this, "有 " + invalid + " 个文件没有可用槽位。64 个槽位已满，请先减少文件或调整起始槽位。",
                    "槽位不足", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            bakeButton.Enabled = false;
            Cursor = Cursors.WaitCursor;
            int ok = 0;
            CardTx tx = null;
            try
            {
                tx = CardTx.Begin(S.CardRoot, "写入自定义 LUT", false);
                foreach (LutEntry e in todo)
                {
                    status.Text = "正在烘焙 " + e.FileName + " → " + e.Slot + ".S5L …";
                    Application.DoEvents();
                    try
                    {
                        LutBaker.Cube cube = LutBaker.ReadCube(e.Source);
                        byte[] blob = LutBaker.MakeS5L(cube, e.Title, 17, e.StyleCode);
                        if (blob.Length != Consts.S5L17Size) throw new ToolException("输出大小异常：" + blob.Length);
                        tx.WriteBytes("LUTS/" + e.Slot + ".S5L", blob);
                        LutBaker.InspectResult info = LutBaker.Inspect(Path.Combine(Path.Combine(S.CardRoot, "LUTS"), e.Slot + ".S5L"));
                        if (!info.Ok) throw new ToolException("写入后检查失败：" + info.Text);
                        e.Done = true;
                        e.Status = "✓ 已写入 " + e.Slot + ".S5L";
                        e.OutputSize = blob.Length;
                        e.Sha = info.Text;
                        LutBaker.LutFile lf = new LutBaker.LutFile();
                        lf.Name = e.FileName;
                        lf.Slot = e.Slot;
                        lf.Title = e.Title;
                        lf.OutputPath = Path.Combine(Path.Combine(S.CardRoot, "LUTS"), e.Slot + ".S5L");
                        lf.Sha = Fs.Sha256Bytes(blob);
                        S.Luts.RemoveAll(delegate (LutBaker.LutFile x) { return x.Slot == e.Slot; });
                        S.Luts.Add(lf);
                        ok++;
                    }
                    catch (Exception ex)
                    {
                        e.Status = "失败：" + ex.Message;
                    }
                    RefreshGrid();
                }
                if (ok > 0)
                {
                    tx.WriteBytes("LUTS/S5L.TXT", System.Text.Encoding.UTF8.GetBytes(CardOps.LutManifestText(S.CardRoot)));
                    tx.Commit();
                    S.LastTxDir = tx.Dir;
                }
                else
                {
                    tx.Rollback();
                }
                status.Text = "完成：成功 " + ok + " 个，失败 " + (todo.Count - ok) + " 个。每个 22,660 字节。" +
                    (ok > 0 ? " 已自动备份到：" + tx.Dir : "");
                status.ForeColor = ok == todo.Count ? T.Success : T.Danger;
                ReloadOccupancy();
            }
            catch (Exception ex)
            {
                string rb = "";
                if (tx != null)
                {
                    List<string> errs = tx.Rollback();
                    rb = errs.Count == 0 ? "\r\n已自动回滚本次 LUT 写入。" : "\r\n回滚存在问题：" + string.Join("；", errs.ToArray());
                }
                status.Text = "烘焙/写入异常：" + ex.Message + rb;
                status.ForeColor = T.Danger;
                ReloadOccupancy();
            }
            finally
            {
                Cursor = Cursors.Default;
                bakeButton.Enabled = true;
                RefreshGrid();
            }
        }

        public override string NextText
        {
            get { return entries.Count > 0 ? "下一步：相机验收" : "跳过 LUT，下一步"; }
        }
    }

    class VerifyPage : WizardPage
    {
        CheckBox menuCheck;
        CheckBox lutCheck;
        CheckBox hudCheck;
        RButton switchButton;

        public VerifyPage(MainForm m) : base(m)
        {
            PageTitle = "在相机上验收";
            PageSubtitle = "写卡完成后，按下面的顺序在相机上确认。";
            Hint = "长按 MENU/SET 约 0.5 秒进菜单；长按 AF/AE 约 0.6 秒唤出 LUT 浮窗。";
            Build();
        }

        void Build()
        {
            P("1. 在电脑上安全弹出 SD 卡，插回相机。");
            P("2. 拔掉电池约 30 秒，再装回电池开机（冷启动，GX9 的电源开关是软关机）。");
            P("3. 取景画面出现约 1 秒后，做下面三个测试：");

            AddKeyCard("长按 MENU/SET 0.5 秒以上", "屏幕应出现 NOVA GX9 菜单（不是原厂菜单）。");
            AddKeyCard("长按 AF/AE 0.6 秒以上", "应唤出 LUT 浮窗：上下/拨盘选 LUT，左右调强度，SET 应用并收起。");
            AddKeyCard("打开「显示 → 极简取景 HUD」", "3:2 极简 HUD 可以正常开关；水平仪补丁只在关闭极简 HUD 的原厂取景下生效。");

            H2("核对结果");
            menuCheck = Check("我能进入 NOVA GX9 菜单", S.VerifyMenu);
            lutCheck = Check("我能唤出 LUT 浮窗", S.VerifyLut);
            hudCheck = Check("极简 HUD 开关正常", S.VerifyHud);
            menuCheck.CheckedChanged += delegate { S.VerifyMenu = menuCheck.Checked; UpdateNav(); };
            lutCheck.CheckedChanged += delegate { S.VerifyLut = lutCheck.Checked; UpdateNav(); };
            hudCheck.CheckedChanged += delegate { S.VerifyHud = hudCheck.Checked; UpdateNav(); };

            if (S.Mode != InstallMode.FirstInstall)
            {
                H2("没有出现 NOVA 菜单？");
                P("如果长按 MENU/SET 仍然是原厂菜单，说明这台相机还没有解锁：需要先做一次首次安装（备份 EEPROM → 解锁 policy → 刷写引导固件）。");
                switchButton = Primary("没进入 NOVA 菜单 → 转到首次安装", 300);
                switchButton.Click += delegate
                {
                    if (MessageBox.Show(this,
                        "如果刚才没有看到 NOVA GX9 菜单，说明机身未解锁。\r\n\r\n" +
                        "接下来会进入首次安装流程：需要相机工程菜单备份 EEPROM、修改 policy、刷写修改版引导固件。\r\n" +
                        "已经写入的运行文件不会浪费，会保留在卡上。\r\n\r\n要转到首次安装吗？",
                        "转到首次安装", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes)
                    {
                        M.SwitchToFirstInstall();
                        return;
                    }
                };
                AddRaw(switchButton, 44, 8);
            }

            Link("菜单/浮窗没出现，先排查这些", delegate
            {
                TextViewDialog.Show(this, "排查清单",
                    "按顺序检查，不要盲目重刷：\r\n\r\n" +
                    "1. 卡根是不是真的有 GX9LDR.BIN 和 NOVAUI.BIN（不是套在文件夹里）。\r\n" +
                    "2. 是否真的冷启动：拔电池约 30 秒，不是只关电源开关。\r\n" +
                    "3. 卡根是否残留旧版本文件（NOVAHOLD.CFG、NOVAUI.CFG、GX9BOOT.RUN 等）。\r\n" +
                    "4. 两个文件的 SHA-256 是否和本工具显示的一致。\r\n" +
                    "5. 换一张卡试试；或者在相机里重新格式化卡（会清空整张卡，请先备份照片）后只放这两个文件。\r\n" +
                    "6. 如果相机开机时按住 DISP 约 1 秒，本次会跳过 NOVA 加载，先确认没有按住 DISP。");
            });

            Info("如果卡上已经装好并验收通过，点「下一步」查看完成清单。");
        }

        public override void OnEnter()
        {
            menuCheck.Checked = S.VerifyMenu;
            lutCheck.Checked = S.VerifyLut;
            hudCheck.Checked = S.VerifyHud;
            if (switchButton != null) switchButton.Visible = S.Mode != InstallMode.FirstInstall;
            UpdateNav();
        }

        void AddKeyCard(string title, string desc)
        {
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            card.Radius = 8;
            Label t = Label(title, T.FBodyBold, T.Text);
            t.SetBounds(16, 10, W - 40, 20);
            Label d = Label(desc, T.FSmall, T.Text2);
            d.SetBounds(16, 32, W - 40, 20);
            card.Controls.Add(t);
            card.Controls.Add(d);
            AddRaw(card, 58, 6);
        }
    }

    class DonePage : WizardPage
    {
        Label summary;
        CardPanel summaryCard;
        Panel actionRow;
        CardPanel tipCard;

        public DonePage(MainForm m) : base(m)
        {
            PageTitle = "安装完成";
            PageSubtitle = "最后核对一遍写入内容和相机状态，然后保存报告。";
            Hint = "建议把完成报告和备份文件夹一起保存好。";
            Build();
        }

        void Build()
        {
            summaryCard = new CardPanel();
            summaryCard.FillColor = Color.White;
            summaryCard.BorderColor = T.CardBorder;
            summary = Label("", T.FSmall, T.Text2);
            summary.SetBounds(18, 14, W - 40, 300);
            summaryCard.Controls.Add(summary);
            AddRaw(summaryCard, 40, 10);

            Panel row = new Panel();
            row.BackColor = Color.Transparent;
            actionRow = row;
            RButton report = Primary("保存完成报告", 170);
            report.Location = new Point(0, 0);
            report.Click += delegate { SaveReport(); };
            row.Controls.Add(report);
            RButton openCard = Secondary("打开 SD 卡", 130);
            openCard.Location = new Point(182, 0);
            openCard.Click += delegate { if (S.Card != null) Fs.OpenFolder(S.CardRoot); };
            row.Controls.Add(openCard);
            RButton openBackup = Secondary("打开备份文件夹", 160);
            openBackup.Location = new Point(324, 0);
            openBackup.Click += delegate { if (S.BackupDir != "") Fs.OpenFolder(S.BackupDir); else MessageBox.Show(this, "这次没有备份旧文件（卡上没有旧版 NOVA 文件）。", "没有备份文件夹", MessageBoxButtons.OK, MessageBoxIcon.Information); };
            row.Controls.Add(openBackup);
            RButton rollback = Secondary("回滚方法", 110);
            rollback.Location = new Point(496, 0);
            rollback.Click += delegate { TextViewDialog.Show(this, "回滚与救砖", RollbackText()); };
            row.Controls.Add(rollback);
            AddRaw(row, 44, 10);

            tipCard = Neutral("后续添加 LUT：把新的 .cube 用本工具烘焙成 N.S5L，放进卡根 LUTS\\ 目录（1–64，不能重名）。换 LUT 不需要重新刷机。");
        }

        public override void OnEnter()
        {
            summary.Text = SummaryText();
            int h = T.U(T.MeasureHeight(summary.Text, T.FSmall, W - 40) + 8);
            summary.Height = h;
            summaryCard.Height = h + T.U(24);
            actionRow.Top = summaryCard.Top + summaryCard.Height + T.U(8);
            tipCard.Top = actionRow.Top + T.U(54);
        }

        string SummaryText()
        {
            List<string> lines = new List<string>();
            lines.Add("安装方式：" + (S.Mode == InstallMode.FirstInstall ? "首次安装（原厂未解锁机身）" : (S.Mode == InstallMode.Probe ? "安全探测（按已解锁处理）" : "已解锁机身升级")));
            lines.Add("SD 卡：" + (S.Card == null ? "未选择" : S.Card.Root + "  " + S.Card.Label));
            if (S.Written.Count > 0)
            {
                lines.Add("写入的运行文件：");
                foreach (WrittenFile w in S.Written)
                {
                    lines.Add("  · " + w.Name + "   " + Fs.FormatSize(w.Size) + "   " + w.Sha);
                }
            }
            else
            {
                lines.Add("写入的运行文件：未记录");
            }
            lines.Add("自定义 LUT：" + (entriesDone() > 0 ? entriesDone() + " 个已写入卡根 LUTS\\" : "未写入（可选）"));
            if (S.Mode == InstallMode.FirstInstall)
            {
                lines.Add("EEPROM 备份：" + (S.EepromCopied ? "已复制到电脑母版目录" : "未完成"));
                lines.Add("policy 解锁：" + (S.PolicyRemoved ? "已完成（0x0001）" : (S.PolicyOnCard ? "卡上三件套已写入，等待相机写回" : "未完成")));
                lines.Add("引导固件：" + (S.FirmwareFlashed ? "已刷写，卡根已清理" : "未完成"));
            }
            string verifyText = "";
            if (S.VerifyMenu) verifyText += "NOVA 菜单正常  ";
            if (S.VerifyLut) verifyText += "LUT 浮窗正常  ";
            if (S.VerifyHud) verifyText += "HUD 正常";
            lines.Add("相机验收：" + (verifyText.Trim() == "" ? "未标记（可回到验收页勾选）" : verifyText.Trim()));
            lines.Add("备份位置：" + (S.BackupDir == "" ? "无（卡上没有旧文件）" : S.BackupDir));
            return string.Join("\r\n", lines.ToArray());
        }

        int entriesDone()
        {
            int n = 0;
            foreach (LutBaker.LutFile l in S.Luts) n++;
            return n;
        }

        void SaveReport()
        {
            try
            {
                string dir = S.BackupDir != "" ? S.BackupDir : Fs.DocumentsNew;
                Fs.EnsureDir(dir);
                string path = Path.Combine(dir, "NOVA-GX9-安装报告-" + Fs.Stamp() + ".txt");
                string text = "NOVA GX9 固件刷入助手 · 完成报告\r\n" +
                    "时间：" + DateTime.Now + "\r\n工具版本：" + Consts.AppVersion + "\r\n" +
                    "项目：" + Consts.NovaVersion + "  " + Consts.ProjectUrl + "\r\n\r\n" +
                    SummaryText() + "\r\n\r\n" + RollbackText();
                File.WriteAllText(path, text, new System.Text.UTF8Encoding(true));
                S.ReportPath = path;
                MessageBox.Show(this, "报告已保存：\r\n" + path, "保存成功", MessageBoxButtons.OK, MessageBoxIcon.Information);
                Fs.OpenFolder(path);
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "保存失败：" + ex.Message, "错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        static string RollbackText()
        {
            return "回滚与救砖：\r\n\r\n" +
                "· 临时回原厂：拔掉 SD 卡，或开机时按住 DISP 约 1 秒，本次启动会跳过 NOVA。\r\n" +
                "· 卡上恢复旧版：把备份的旧 GX9LDR.BIN / GX9CFG.BIN 复制回卡根，拔电池约 30 秒冷启动。\r\n" +
                "· 彻底恢复原厂：用你自己相机备份的 EEPROM 母版 GX9F/GX9A/GX9U.TXT 写回，并刷回官方 v1.5 固件。\r\n" +
                "· 出现黑屏、反复重启或连续咔哒异响：立刻同时拔出电池和 SD 卡，停止操作后再排查。\r\n" +
                "· 不要使用别人的 EEPROM 备份，也不要从不明来源重新刷写。";
        }

        public override bool CanNext
        {
            get { return true; }
        }

        public override string NextText
        {
            get { return "完成并退出"; }
        }
    }

    class EepromPage : WizardPage
    {
        Label result;
        CardPanel resultCard;
        RButton detect;
        CheckBox confirm;
        bool copied;

        public EepromPage(MainForm m) : base(m)
        {
            PageTitle = "首次安装 1/3：备份相机 EEPROM";
            PageSubtitle = "在相机工程菜单里导出你自己这台相机的 EEPROM 母版。只会读取，不会修改相机。";
            Hint = "只能使用你自己相机导出的备份，绝对不能用别人的。";
            Build();
        }

        void Build()
        {
            Warn("这一步在相机上手动完成。请确保：机身是 DC-GX9 或 DC-GX7MK3（MC282）、固件 Ver. 1.5、电池满电、SD 卡已在相机里格式化（格式化会清空整张卡，请先把卡里的照片备份到电脑）。");

            AddStepCard("1", "关机，插卡，模式转盘拨到 P。");
            AddStepCard("2", "同时按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机。开机后松开按键。");
            AddStepCard("3", "立即同时按 AF/AE LOCK + MENU/SET + 左方向键，进入工程菜单。");
            AddStepCard("4", "选择 ROM BACKUP → DSC→SD，等待写入完成。");
            AddStepCard("5", "关机，取出 SD 卡，插回电脑，然后点下面的按钮。");

            detect = Primary("检测并复制 EEPROM 备份到电脑", 280);
            detect.Click += delegate { Detect(); };
            AddRaw(detect, 44, 8);

            resultCard = new CardPanel();
            resultCard.FillColor = Color.FromArgb(248, 250, 252);
            resultCard.BorderColor = T.CardBorder;
            result = Label("等待检测…", T.FSmall, T.Text2);
            result.SetBounds(18, 12, W - 40, 120);
            resultCard.Controls.Add(result);
            AddRaw(resultCard, 140, 8);

            confirm = Check("我确认 GX9F.TXT、GX9A.TXT、GX9U.TXT 已保存到电脑母版目录（以后恢复原厂只用这份）。", false);
            confirm.CheckedChanged += delegate { UpdateNav(); };

            Info("卡根的三个文件导出完成后，请先复制到电脑永久保存（工具会自动复制到「文档\\NOVA-GX9 备份\\EEPROM母版-时间」）。这三个文件是你以后恢复原厂的唯一依据。");
        }

        void AddStepCard(string num, string text)
        {
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            card.Radius = 8;
            Label n = Label(num, T.FH3, T.Accent);
            n.SetBounds(14, 10, 26, 22);
            Label t = Label(text, T.FBody, T.Text);
            t.SetBounds(40, 10, W - 60, T.MeasureHeight(text, T.FBody, W - 60) + 2);
            card.Controls.Add(n);
            card.Controls.Add(t);
            AddRaw(card, Math.Max(44, t.Height + 20), 6);
        }

        public override void OnEnter()
        {
            confirm.Checked = S.EepromCopied;
            copied = S.EepromCopied;
            UpdateNav();
        }

        void Detect()
        {
            if (S.Card == null) return;
            Cursor = Cursors.WaitCursor;
            detect.Enabled = false;
            try
            {
                List<string> found = CardOps.FindEepromFiles(S.CardRoot);
                List<string> names = new List<string>();
                foreach (string p in found) names.Add(Path.GetFileName(p));
                string[] required = new string[] { Consts.EepromFFile, Consts.EepromAFile, Consts.EepromUFile };
                List<string> missing = new List<string>();
                foreach (string r in required) if (!names.Contains(r)) missing.Add(r);
                if (missing.Count > 0)
                {
                    resultCard.FillColor = T.DangerBg;
                    resultCard.BorderColor = Color.FromArgb(244, 189, 184);
                    result.Text = "没有找到：" + string.Join("、", missing.ToArray()) + "\r\n\r\n" +
                        "请确认已按步骤在相机工程菜单里完成 ROM BACKUP → DSC→SD，并且 SD 卡根目录能看到这三个文件。\r\n" +
                        "如果相机提示“读取错误请检查此卡”，请检查卡是否正常，不要反复尝试。";
                    result.ForeColor = T.Danger;
                    result.Height = T.U(100);
                    return;
                }

                if (S.MasterDir == "") S.MasterDir = Path.Combine(Fs.DocumentsNew, "EEPROM母版-" + Fs.Stamp());
                Fs.EnsureDir(S.MasterDir);
                List<string> lines = new List<string>();
                bool allOk = true;
                foreach (string p in found)
                {
                    string dst = Path.Combine(S.MasterDir, Path.GetFileName(p));
                    string sha = Fs.CopyVerify(p, dst, null);
                    PolicyTool.VerifyResult v = PolicyTool.Verify(dst);
                    if (!v.Ok) allOk = false;
                    lines.Add(Path.GetFileName(p) + "   " + Fs.FormatSize(new FileInfo(dst).Length) + "   " + sha.Substring(0, 16) + "…   " +
                        (v.Ok ? "结构校验通过" : "需要检查"));
                }
                PolicyTool.LocateResult loc = PolicyTool.Locate(Path.Combine(S.MasterDir, Consts.EepromFFile));
                lines.Add("");
                lines.Add(loc.Found ? "policy word 已定位：0x" + loc.WordIndex.ToString("x") + "，当前值 0x" + loc.PolicyByte.ToString("x2") : "未定位到 policy word");
                if (!loc.Found) lines.Add(loc.Verdict);

                if (!loc.Found || !allOk)
                {
                    resultCard.FillColor = T.DangerBg;
                    resultCard.BorderColor = Color.FromArgb(244, 189, 184);
                    result.ForeColor = T.Danger;
                    result.Text = "已复制到：" + S.MasterDir + "\r\n\r\n" + string.Join("\r\n", lines.ToArray()) +
                        "\r\n\r\n这个备份看起来不完整，先不要继续解锁。请确认相机导出的是完整 EEPROM 备份。";
                    result.Height = T.U(Math.Min(190, 60 + lines.Count * 18));
                    resultCard.Height = result.Height + T.U(24);
                    confirmedCopy(false);
                    return;
                }
                resultCard.FillColor = T.SuccessBg;
                resultCard.BorderColor = Color.FromArgb(178, 227, 216);
                result.ForeColor = T.Success;
                result.Text = "已复制到：" + S.MasterDir + "\r\n\r\n" + string.Join("\r\n", lines.ToArray());
                result.Height = T.U(Math.Min(150, 40 + lines.Count * 18));
                resultCard.Height = result.Height + T.U(24);
                confirmedCopy(true);
            }
            finally
            {
                Cursor = Cursors.Default;
                detect.Enabled = true;
                UpdateNav();
            }
        }

        void confirmedCopy(bool ok)
        {
            copied = ok;
            S.EepromCopied = ok;
            confirm.Checked = ok;
        }

        public override bool CanNext
        {
            get { return copied && confirm.Checked; }
        }
    }

    class PolicyPage : WizardPage
    {
        Label step1, step2, step3, step4;
        RButton b1, b2, b3, b4;
        CardPanel resultCard;
        Label result;
        bool verified;
        bool emitted;
        bool onCard;
        bool removed;

        public PolicyPage(MainForm m) : base(m)
        {
            PageTitle = "首次安装 2/3：解锁安全策略";
            PageSubtitle = "把 policy 从 0x0000 改成 0x0001，让相机接受未签名的引导固件。只改 1 个字节。";
            Hint = "三件套必须同时存在，缺一不可。";
            Build();
        }

        void Build()
        {
            Warn("policy 只改 1 个 16 位字（0x0000 → 0x0001），其他字节全部保留。改错或文件不完整会让相机拒绝启动。请严格按顺序操作。");

            step1 = Label("", T.FSmall, T.Text2);
            b1 = Primary("① 校验相机导出的 GX9F.TXT", 280);
            b1.Click += delegate { VerifyOriginal(); };
            AddBlock("原始备份校验", "确认 policy 当前是 0x0000，并找到它所在的 word。", b1, step1);

            step2 = Label("", T.FSmall, T.Text2);
            b2 = Primary("② 生成解锁版 GX9F.TXT", 280);
            b2.Click += delegate { EmitUnlocked(); };
            AddBlock("生成解锁版", "只改 policy 这一个字，生成到电脑母版目录。", b2, step2);

            step3 = Label("", T.FSmall, T.Text2);
            b3 = Primary("③ 把三件套写入 SD 卡根", 280);
            b3.Click += delegate { WriteThree(); };
            AddBlock("写入卡根", "GX9F.TXT（解锁版）+ GX9A.TXT + GX9U.TXT，写后逐个读回校验。", b3, step3);

            Info("然后在相机上：关机插卡 → 再次进入工程菜单（和上一步相同的按键）→ ROM BACKUP → SD→DSC 写回 → 等待完成 → 关机取卡。完成后回到电脑点下面的按钮。");

            step4 = Label("", T.FSmall, T.Text2);
            b4 = Secondary("④ 我已写回，删除卡上的三件套", 300);
            b4.Click += delegate { DeleteThree(); };
            AddBlock("清理卡根", "三件套只用于这一次写回，用完后必须从卡上删除（电脑母版保留）。", b4, step4);

            resultCard = new CardPanel();
            resultCard.FillColor = T.InfoBg;
            resultCard.BorderColor = T.InfoBorder;
            result = Label("按顺序完成 ① ② ③ ④。", T.FSmall, T.InfoText);
            result.SetBounds(18, 12, W - 40, 80);
            resultCard.Controls.Add(result);
            AddRaw(resultCard, 100, 8);

            Danger("不要在相机写回过程中断电或拔卡。如果相机提示“读取错误请检查此卡”，先检查三件套是否齐全、文件名是否正确，不要反复尝试。");
        }

        void AddBlock(string title, string desc, RButton button, Label status)
        {
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            card.Radius = 8;
            Label t = Label(title, T.FBodyBold, T.Text);
            t.SetBounds(16, 10, 380, 20);
            Label d = Label(desc, T.FSmall, T.Text2);
            d.SetBounds(16, 31, W - 40, 18);
            button.Location = new Point(16, 54);
            status.SetBounds(16, 102, W - 40, 20);
            card.Controls.Add(t);
            card.Controls.Add(d);
            card.Controls.Add(button);
            card.Controls.Add(status);
            AddRaw(card, 130, 8);
        }

        void VerifyOriginal()
        {
            if (S.MasterDir == "") { Show("请先完成上一页「备份相机 EEPROM」。", false); return; }
            string src = Path.Combine(S.MasterDir, Consts.EepromFFile);
            if (!File.Exists(src)) { Show("找不到母版目录里的 GX9F.TXT。", false); return; }
            Cursor = Cursors.WaitCursor;
            try
            {
                PolicyTool.VerifyResult v = PolicyTool.Verify(src);
                PolicyTool.LocateResult loc = PolicyTool.Locate(src);
                if (!v.Ok) { Show("结构校验没有通过：\r\n" + string.Join("\r\n", v.Lines.ToArray()), false); return; }
                if (!loc.Found)
                {
                    Show("没有找到 policy word。\r\n\r\n" + loc.Verdict, false);
                    return;
                }
                verified = true;
                S.PolicyVerified = true;
                step1.Text = "✓ policy = 0x" + loc.PolicyByte.ToString("x2") + "，word 0x" + loc.WordIndex.ToString("x") + "，结构校验通过";
                step1.ForeColor = T.Success;
                b1.Enabled = false;
                if (loc.PolicyByte == 1)
                {
                    Show("这份备份的 policy 已经是 0x0001（机身之前解锁过）。点第 ② 步会原样生成解锁版（改动 0 字节），然后继续第 ③ 步写入卡根。", true);
                    step1.Text = "✓ policy 已经是 0x0001（机身之前解锁过）";
                }
                else
                {
                    Show("校验通过：policy = 0x0000（原厂，强制 ECDSA 签名），可以进行第 ② 步。", true);
                }
                UpdateNav();
            }
            finally { Cursor = Cursors.Default; }
        }

        void EmitUnlocked()
        {
            if (!verified) { Show("请先完成第 ① 步。", false); return; }
            string src = Path.Combine(S.MasterDir, Consts.EepromFFile);
            string dstDir = Path.Combine(S.MasterDir, "解锁版");
            Fs.EnsureDir(dstDir);
            string dst = Path.Combine(dstDir, Consts.EepromFFile);
            Cursor = Cursors.WaitCursor;
            try
            {
                PolicyTool.EmitResult r = PolicyTool.EmitEdited(src, dst);
                PolicyTool.VerifyResult v = PolicyTool.Verify(dst);
                emitted = true;
                S.PolicyEmitted = true;
                string changeText = r.ChangedBytes == 0 ? "policy 已是 0x0001（未改动）" : ("policy 0x" + r.OldValue.ToString("x4") + " → 0x0001，改动 " + r.ChangedBytes + " 字节");
                step2.Text = "✓ 已生成：" + Fs.FormatSize(new FileInfo(dst).Length) + "，" + changeText;
                step2.ForeColor = T.Success;
                b2.Enabled = false;
                Show("解锁版已生成：\r\n" + dst + "\r\n\r\npolicy word[0x" + r.WordIndex.ToString("x") + "]：0x" +
                    r.OldValue.ToString("x4") + " → 0x0001。结构校验" + (v.Ok ? "通过" : "需要检查") + "。", true);
                UpdateNav();
            }
            catch (Exception ex)
            {
                Show("生成失败：\r\n" + ex.Message, false);
            }
            finally { Cursor = Cursors.Default; }
        }

        void WriteThree()
        {
            if (!emitted) { Show("请先完成第 ② 步。", false); return; }
            if (S.Card == null) { Show("没有选择 SD 卡。", false); return; }
            Cursor = Cursors.WaitCursor;
            b3.Enabled = false;
            CardTx tx = null;
            try
            {
                string unlockedF = Path.Combine(S.MasterDir, "解锁版", Consts.EepromFFile);
                string origA = Path.Combine(S.MasterDir, Consts.EepromAFile);
                string origU = Path.Combine(S.MasterDir, Consts.EepromUFile);
                tx = CardTx.Begin(S.CardRoot, "写入解锁三件套", false);
                string shaF = tx.WriteFile(Consts.EepromFFile, unlockedF, null);
                string shaA = tx.WriteFile(Consts.EepromAFile, origA, null);
                string shaU = tx.WriteFile(Consts.EepromUFile, origU, null);
                tx.Commit();
                S.LastTxDir = tx.Dir;
                onCard = true;
                S.PolicyOnCard = true;
                step3.Text = "✓ 三件套已写入并读回校验：" + Consts.EepromFFile + " " + shaF.Substring(0, 12) + "… / " + Consts.EepromAFile + " " + shaA.Substring(0, 12) + "… / " + Consts.EepromUFile + " " + shaU.Substring(0, 12) + "…（已自动备份：" + tx.Dir + "）";
                step3.ForeColor = T.Success;
                Show("三件套已写入 SD 卡根目录。\r\n\r\n现在去相机：关机插卡 → 进入工程菜单 → ROM BACKUP → SD→DSC 写回。\r\n写回完成后，关机取卡，插回电脑，再点 ④ 删除卡上的三件套。", true);
                UpdateNav();
            }
            catch (Exception ex)
            {
                string rb = "";
                if (tx != null)
                {
                    List<string> errs = tx.Rollback();
                    rb = errs.Count == 0 ? "\r\n已自动回滚写入前的卡内容。" : "\r\n回滚存在问题：" + string.Join("；", errs.ToArray());
                }
                b3.Enabled = true;
                Show("写入失败：\r\n" + ex.Message + rb, false);
            }
            finally { Cursor = Cursors.Default; }
        }

        void DeleteThree()
        {
            if (!onCard) { Show("还没有把三件套写入 SD 卡。", false); return; }
            if (MessageBox.Show(this,
                "请确认：相机已经完成 ROM BACKUP → SD→DSC 写回，并且已经关机取卡。\r\n\r\n" +
                "现在从 SD 卡根目录删除 GX9F.TXT、GX9A.TXT、GX9U.TXT（电脑母版不受影响）。继续吗？",
                "确认删除卡上三件套", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            CardTx tx = null;
            try
            {
                string[] names = new string[] { Consts.EepromFFile, Consts.EepromAFile, Consts.EepromUFile };
                tx = CardTx.Begin(S.CardRoot, "删除 EEPROM 三件套", false);
                foreach (string n in names) tx.Delete(n);
                tx.Commit();
                S.LastTxDir = tx.Dir;
                removed = true;
                S.PolicyRemoved = true;
                step4.Text = "✓ 卡上三件套已删除，电脑母版保留在 " + S.MasterDir + "（自动备份：" + tx.Dir + "）";
                step4.ForeColor = T.Success;
                b4.Enabled = false;
                Show("卡上三件套已删除。可以继续下一步刷写引导固件。", true);
                UpdateNav();
            }
            catch (Exception ex)
            {
                string rb = "";
                if (tx != null)
                {
                    List<string> errs = tx.Rollback();
                    rb = errs.Count == 0 ? "\r\n已自动回滚。" : "\r\n回滚存在问题：" + string.Join("；", errs.ToArray());
                }
                Show("删除失败：" + ex.Message + rb, false);
            }
        }

        void Show(string text, bool ok)
        {
            resultCard.FillColor = ok ? T.SuccessBg : T.DangerBg;
            resultCard.BorderColor = ok ? Color.FromArgb(178, 227, 216) : Color.FromArgb(244, 189, 184);
            result.ForeColor = ok ? T.Success : T.Danger;
            result.Text = text;
            result.Height = T.U(Math.Min(120, T.MeasureHeight(text, T.FSmall, W - 40) + 4));
            resultCard.Height = result.Height + T.U(24);
        }

        public override void OnEnter()
        {
            if (S.PolicyVerified) { verified = true; b1.Enabled = false; step1.Text = "✓ 原始备份已校验"; step1.ForeColor = T.Success; }
            if (S.PolicyEmitted) { emitted = true; b2.Enabled = false; step2.Text = "✓ 解锁版已生成"; step2.ForeColor = T.Success; }
            if (S.PolicyOnCard) { onCard = true; step3.Text = "✓ 三件套已写入 SD 卡"; step3.ForeColor = T.Success; }
            if (S.PolicyRemoved) { removed = true; b4.Enabled = false; step4.Text = "✓ 卡上三件套已删除"; step4.ForeColor = T.Success; }
            UpdateNav();
        }

        public override bool CanNext
        {
            get { return removed; }
        }

        public override string NextText
        {
            get { return removed ? "下一步：刷写引导固件" : "请先完成写回与清理"; }
        }
    }

    class FirmwarePage : WizardPage
    {
        Label firmwareState;
        RButton copyButton;
        RButton doneButton;
        CheckBox fullBattery;
        CheckBox noOther;
        ComboBox modelBox;
        bool syncModel;
        Label timerLabel;
        Timer timer;
        int secondsLeft;
        bool copied;
        bool done;

        public FirmwarePage(MainForm m) : base(m)
        {
            PageTitle = "首次安装 3/3：刷写修改版引导固件";
            PageSubtitle = "这是风险最高的一步。满电、插卡、只按回放键开机，约 2 分钟不能断电。";
            Hint = "刷写期间严禁断电、关机、拔卡或按键。";
            Build();
        }

        void Build()
        {
            Danger("刷写修改版引导固件会让相机接受未签名固件。断电或拔卡可能导致相机变砖。确认电池满电，并且你已经接受这个风险。");

            Panel modelRow = new Panel();
            modelRow.BackColor = Color.Transparent;
            Label modelLabel = Label("相机机型（看「设置 → 版本显示」）", T.FSmall, T.Text2);
            modelLabel.SetBounds(0, 10, 220, 20);
            modelRow.Controls.Add(modelLabel);
            modelBox = new ComboBox();
            modelBox.DropDownStyle = ComboBoxStyle.DropDownList;
            modelBox.Font = T.FSmall;
            modelBox.Items.Add("DC-GX9（默认，非日版）");
            modelBox.Items.Add("DC-GX7MK3（日版 GX7 Mark III）");
            modelBox.SetBounds(224, 6, 320, 26);
            modelBox.SelectedIndexChanged += delegate
            {
                if (syncModel) return;
                S.JapanModel = modelBox.SelectedIndex == 1;
                if (!done) FindFirmware(false);
                UpdateNav();
            };
            modelRow.Controls.Add(modelBox);
            AddRaw(modelRow, 40, 6);

            firmwareState = Label("", T.FSmall, T.Text2);
            AddRaw(firmwareState, 56, 6);

            Panel row = new Panel();
            row.BackColor = Color.Transparent;
            copyButton = Primary("复制并校验到 SD 卡根", 220);
            copyButton.Location = new Point(0, 0);
            copyButton.Click += delegate { CopyFirmware(); };
            row.Controls.Add(copyButton);
            RButton scan = Secondary("重新查找文件", 150);
            scan.Location = new Point(232, 0);
            scan.Click += delegate { FindFirmware(true); };
            row.Controls.Add(scan);
            AddRaw(row, 44, 8);

            fullBattery = Check("电池已经满电，并且明白刷写期间不能断电。", false);
            noOther = Check("我确认卡根没有其他固件文件（运行文件 GX9LDR.BIN、NOVAUI.BIN 和 GX9CFG.BIN 除外）。", false);
            fullBattery.CheckedChanged += delegate { UpdateNav(); };
            noOther.CheckedChanged += delegate { UpdateNav(); };

            Info("复制完成后，按下面 5 步在相机上刷写。刷写完成后，相机菜单「设置 → 版本显示」仍然显示 Ver. 1.5 是正常现象，不是失败。");

            AddStepCard("1", "确认相机电池满电。本工具会按所选机型写入正确文件名（DC-GX9 → GX9__V15.bin，日版 DC-GX7MK3 → GX7M3V15.bin）。插回相机前，确认卡根没有其他 .bin 固件文件；运行文件 GX9LDR.BIN、NOVAUI.BIN 和 GX9CFG.BIN 可以保留。");
            AddStepCard("2", "安全弹出 SD 卡，插回相机，关机。");
            AddStepCard("3", "只按住 回放键（▶） 不放，再拨电源开关开机。出现 Ver. 1.6 更新提示时按确认。");
            AddStepCard("4", "等待约 2 分钟。期间不要碰任何按键，不要断电、关机或拔卡。相机会自动重启。");
            AddStepCard("5", "相机重启、回到取景界面后，关机取卡，插回电脑，点下面「我已完成刷写」删除卡根固件。");

            timerLabel = Label("计时器：02:00", T.FH2, T.Text);
            AddRaw(timerLabel, 28, 4);
            RButton startTimer = Secondary("开始 2 分钟计时", 170);
            startTimer.Click += delegate { StartTimer(); };
            AddRaw(startTimer, 42, 6);

            doneButton = Primary("我已完成刷写，删除卡根固件", 290);
            doneButton.Click += delegate { FinishFirmware(); };
            AddRaw(doneButton, 44, 8);

            timer = new Timer();
            timer.Interval = 1000;
            timer.Tick += delegate { TickTimer(); };
        }

        void AddStepCard(string num, string text)
        {
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            card.Radius = 8;
            Label n = Label(num, T.FH3, T.Accent);
            n.SetBounds(14, 10, 26, 22);
            Label t = Label(text, T.FBody, T.Text);
            t.SetBounds(40, 10, W - 60, T.MeasureHeight(text, T.FBody, W - 60) + 2);
            card.Controls.Add(n);
            card.Controls.Add(t);
            AddRaw(card, Math.Max(44, t.Height + 20), 6);
        }

        public override void OnEnter()
        {
            fullBattery.Checked = false;
            noOther.Checked = false;
            done = S.FirmwareFlashed;
            copied = S.FirmwareCopied;
            syncModel = true;
            modelBox.SelectedIndex = S.JapanModel ? 1 : 0;
            syncModel = false;
            modelBox.Enabled = !done;
            if (done)
            {
                firmwareState.Text = "✓ 引导固件已刷写，卡根已清理。";
                firmwareState.ForeColor = T.Success;
            }
            else
            {
                FindFirmware(false);
            }
            UpdateNav();
        }

        void FindFirmware(bool showMessage)
        {
            if (string.IsNullOrEmpty(S.BootFirmwarePath) || !File.Exists(S.BootFirmwarePath))
            {
                string note;
                string p = Locator.FindBootFirmware(out note);
                if (p != "") S.BootFirmwarePath = p;
                else if (showMessage)
                {
                    MessageBox.Show(this, note + "\r\n\r\n请把它放到程序旁边的「素材\\引导固件-修改版」目录（DC-GX9 用 GX9__V15.bin，日版 DC-GX7MK3 用 GX7M3V15.bin，内容相同），或在「检查文件」页手动选择。",
                        "没有找到引导固件", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
            }
            if (!string.IsNullOrEmpty(S.BootFirmwarePath) && File.Exists(S.BootFirmwarePath))
            {
                string target = Consts.BootNameFor(S.JapanModel);
                firmwareState.Text = "引导固件：" + S.BootFirmwarePath + "\r\n写入卡根文件名：" + target +
                    (S.JapanModel ? "（日版机型，由工具自动改名）" : "") + "\r\n大小 " +
                    Fs.FormatSize(new FileInfo(S.BootFirmwarePath).Length) + "，SHA-256 " + Fs.ShortHash(Consts.BootSha);
                firmwareState.ForeColor = T.Text2;
                firmwareState.Height = T.U(56);
                copyButton.Enabled = true;
            }
            else
            {
                firmwareState.Text = "没有找到修改版引导固件（GX9__V15.bin；日版 DC-GX7MK3 用 GX7M3V15.bin，内容相同）。";
                firmwareState.ForeColor = T.Danger;
                copyButton.Enabled = false;
            }
        }

        void CopyFirmware()
        {
            if (S.Card == null) return;
            if (!fullBattery.Checked || !noOther.Checked)
            {
                MessageBox.Show(this, "请先勾选上面的两个确认项。", "还没有确认", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            if (S.BootFirmwarePath == "" || !File.Exists(S.BootFirmwarePath)) return;
            Cursor = Cursors.WaitCursor;
            copyButton.Enabled = false;
            try
            {
                string target = Consts.BootNameFor(S.JapanModel);
                List<string> others = new List<string>();
                foreach (string p in Directory.GetFiles(S.CardRoot, "*.bin"))
                {
                    string name = Path.GetFileName(p);
                    if (string.Equals(name, target, StringComparison.OrdinalIgnoreCase)) continue;
                    if (string.Equals(name, Consts.LdrName, StringComparison.OrdinalIgnoreCase)) continue;
                    if (string.Equals(name, Consts.UiName, StringComparison.OrdinalIgnoreCase)) continue;
                    if (string.Equals(name, "NOVALUTS.BIN", StringComparison.OrdinalIgnoreCase)) continue;
                    if (string.Equals(name, "GX9CFG.BIN", StringComparison.OrdinalIgnoreCase)) continue;
                    others.Add(name);
                }
                if (others.Count > 0)
                {
                    MessageBox.Show(this, "卡根还有其他固件文件：\r\n" + string.Join("、", others.ToArray()) +
                        "\r\n\r\n请先备份并删除它们，卡根只能保留 " + target + " 一个固件文件。",
                        "卡根不干净", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
                string kind = Locator.Classify(S.BootFirmwarePath);
                if (kind != "boot")
                {
                    MessageBox.Show(this, "这个文件的哈希不是修改版引导固件，已停止。", "文件不对",
                        MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
                string dst = Path.Combine(S.CardRoot, target);
                CardTx tx = CardTx.Begin(S.CardRoot, "写入修改版引导固件", false);
                try
                {
                    tx.WriteFile(target, S.BootFirmwarePath, null);
                    tx.Commit();
                    S.LastTxDir = tx.Dir;
                }
                catch (Exception tex)
                {
                    List<string> errs = tx.Rollback();
                    throw new ToolException(tex.Message + (errs.Count == 0 ? "（已自动回滚）" : "（回滚问题：" + string.Join("；", errs.ToArray()) + "）"));
                }
                copied = true;
                S.FirmwareCopied = true;
                S.FirmwareTargetName = target;
                firmwareState.Text = "✓ 已复制到 " + dst + "\r\n文件名：" + target + "\r\nSHA-256 " + Fs.ShortHash(Fs.Sha256File(dst)) + "（读回校验通过）；写入前自动备份：" + tx.Dir;
                firmwareState.ForeColor = T.Success;
                firmwareState.Height = T.U(56);
                MessageBox.Show(this,
                    "引导固件已写入卡根（文件名：" + target + "）并校验通过。\r\n\r\n" +
                    "现在：安全弹出 SD 卡 → 插回相机 → 关机 → 只按住回放键（▶）再拨电源开关 → 出现 Ver.1.6 更新提示时按确认 → 等待约 2 分钟。",
                    "下一步在相机上操作", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "复制失败：" + ex.Message, "错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                Cursor = Cursors.Default;
                copyButton.Enabled = true;
                UpdateNav();
            }
        }

        void StartTimer()
        {
            secondsLeft = 120;
            timer.Stop();
            timer.Start();
            timerLabel.Text = "计时器：02:00";
            timerLabel.ForeColor = T.Accent;
        }

        void TickTimer()
        {
            secondsLeft--;
            if (secondsLeft <= 0)
            {
                timer.Stop();
                timerLabel.Text = "计时结束：现在可以检查相机是否自动重启。";
                timerLabel.ForeColor = T.Success;
                return;
            }
            timerLabel.Text = string.Format("计时器：{0:00}:{1:00}", secondsLeft / 60, secondsLeft % 60);
        }

        void FinishFirmware()
        {
            if (!copied)
            {
                MessageBox.Show(this, "还没有把引导固件复制到卡根。", "请先复制", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            string target = string.IsNullOrEmpty(S.FirmwareTargetName) ? Consts.BootNameFor(S.JapanModel) : S.FirmwareTargetName;
            if (MessageBox.Show(this,
                "请确认：相机已经自动重启，屏幕回到取景界面，并且你已经把 SD 卡插回电脑。\r\n\r\n" +
                "现在会删除卡根目录的 " + target + "，避免下次开机重复刷写。\r\n\r\n确定已完成刷写吗？",
                "确认刷写完成", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            CardTx tx = null;
            try
            {
                tx = CardTx.Begin(S.CardRoot, "删除引导固件", false);
                tx.Delete(target);
                tx.Commit();
                S.LastTxDir = tx.Dir;
                done = true;
                S.FirmwareFlashed = true;
                firmwareState.Text = "✓ 刷写完成，卡根固件 " + target + " 已删除。版本显示仍为 1.5 是正常的。";
                firmwareState.ForeColor = T.Success;
                timer.Stop();
                doneButton.Enabled = false;
                modelBox.Enabled = false;
                MessageBox.Show(this, "完成。接下来继续写运行卡（GX9LDR.BIN / NOVAUI.BIN）。", "刷写完成",
                    MessageBoxButtons.OK, MessageBoxIcon.Information);
                UpdateNav();
            }
            catch (Exception ex)
            {
                string rb = "";
                if (tx != null)
                {
                    List<string> errs = tx.Rollback();
                    rb = errs.Count == 0 ? "\r\n已自动回滚。" : "\r\n回滚存在问题：" + string.Join("；", errs.ToArray());
                }
                MessageBox.Show(this, "删除失败：" + ex.Message + rb, "错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        public override bool CanNext
        {
            get { return done; }
        }

        public override string NextText
        {
            get { return done ? "下一步：写入运行卡" : "请先完成刷写"; }
        }
    }
}
