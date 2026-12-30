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
        public int Slot;
        public bool Done;
        public string Status = "待写入";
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
        bool syncing;
        List<LutEntry> entries = new List<LutEntry>();
        List<int> occupied = new List<int>();
        RButton bakeButton;
        bool autoLutTried;
        Panel slotRow;
        Panel convertRow;
        ComboBox convertBox;
        Label convertTip;
        Panel editRow;
        Label mutedLine;
        bool? lastInclude;

        public LutPage(MainForm m) : base(m)
        {
            PageTitle = "自定义 LUT（可选）";
            PageSubtitle = "把 .cube 文件复制到 SD 卡的 LUTS\\ 文件夹；没有可直接跳过。";
            Hint = "这一步可以跳过；已写入的 LUT 不会被覆盖。";
            Build();
        }

        int LutLimit { get { return RouteSpec.EffectiveLutLimit(S.IncludeLuts); } }
        int SlotBase { get { return RouteSpec.SlotBase(S.IncludeLuts); } }

        void ApplyIncludeUi()
        {
            bool include = S.IncludeLuts;
            int limit = LutLimit;
            PageSubtitle = "把 .cube 文件复制到 SD 卡的 LUTS\\ 文件夹（最多 " + limit + " 个自定义 LUT" +
                (include ? "；已启用内置胶卷库 56 款" : "；未启用内置胶卷库") + "）；没有可直接跳过。";
            Hint = "这一步可以跳过；已写入的 LUT 不会被覆盖。";
            ApplyTexts();
            slotRow.Visible = true;
            convertRow.Visible = true;
            editRow.Visible = true;
            LimitSync();
            if (mutedLine != null)
            {
                mutedLine.Text = include
                    ? "已启用内置胶卷库 56 款：自定义最多 40 个（槽位 57–96）。机内名称最多 8 个汉字（约 25 字节），重名会自动加 -2/-3。旧的 .S5L 文件仍可读取。"
                    : "未启用内置胶卷库：自定义最多 96 个（槽位 1–96）。机内名称最多 8 个汉字（约 25 字节），重名会自动加 -2/-3。旧的 .S5L 文件仍可读取。";
            }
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

            slotRow = new Panel();
            slotRow.BackColor = Color.Transparent;
            Label lbl = Label("起始槽位", T.FSmall, T.Text2);
            lbl.SetBounds(0, 12, 66, 20);
            slotRow.Controls.Add(lbl);
            startSlot = new NumericUpDown();
            startSlot.Minimum = 1;
            startSlot.Maximum = RouteSpec.MaxSlot;
            startSlot.Value = 1;
            startSlot.Font = T.FBody;
            startSlot.SetBounds(70, 8, 70, 26);
            startSlot.ValueChanged += delegate { AssignSlots(); };
            slotRow.Controls.Add(startSlot);
            Label tip = Label("（会自动跳过已占用的槽位）", T.FSmall, T.Muted);
            tip.SetBounds(152, 12, 300, 20);
            slotRow.Controls.Add(tip);
            AddRaw(slotRow, 40, 6);

            convertRow = new Panel();
            convertRow.BackColor = Color.Transparent;
            Label lConv = Label("写入时转换", T.FSmall, T.Text2);
            lConv.SetBounds(0, 9, 96, 20);
            convertRow.Controls.Add(lConv);
            convertBox = new ComboBox();
            convertBox.DropDownStyle = ComboBoxStyle.DropDownList;
            convertBox.Font = T.FSmall;
            convertBox.Items.Add("原样写入（不转换，可在相机内转）");
            convertBox.Items.Add("工具转 17 位（高精无损 · 快 8x）");
            convertBox.Items.Add("工具转 9 位（极快切换 · 快 50x）");
            convertBox.SelectedIndex = 0;
            convertBox.SetBounds(100, 5, 300, 24);
            convertBox.SelectedIndexChanged += delegate { UpdateConvertHint(); RefreshGrid(); };
            convertRow.Controls.Add(convertBox);
            convertTip = Label("", T.FSmall, T.Muted);
            convertTip.SetBounds(410, 9, W - 410, 20);
            convertRow.Controls.Add(convertTip);
            AddRaw(convertRow, 34, 6);

            editRow = new Panel();
            editRow.BackColor = Color.Transparent;
            Label lTitle = Label("选中项机内名称", T.FSmall, T.Text2);
            lTitle.SetBounds(0, 11, 96, 20);
            editRow.Controls.Add(lTitle);
            editTitle = new TextBox();
            editTitle.Font = T.FBody;
            editTitle.SetBounds(100, 7, 250, 28);
            editRow.Controls.Add(editTitle);
            RButton apply = Secondary("应用到选中", 92);
            apply.Location = new Point(362, 3);
            apply.Height = 34;
            apply.Click += delegate { ApplyEditor(); };
            editRow.Controls.Add(apply);
            RButton reset = Secondary("恢复默认", 82);
            reset.Location = new Point(462, 3);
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
            grid.Columns.Add("文件", 160);
            grid.Columns.Add("机内名称", 190);
            grid.Columns.Add("槽位", 60);
            grid.Columns.Add("状态", 220);
            grid.Resize += delegate { LayoutGridColumns(); };
            grid.SelectedIndexChanged += delegate { LoadSelectedEditor(); };
            grid.DoubleClick += delegate { if (editTitle != null) { editTitle.Focus(); editTitle.SelectAll(); } };
            AddRaw(grid, 150, 8);

            bakeButton = Primary("写入 SD 卡（直接复制 .cube）", 260);
            bakeButton.Click += delegate { WriteAll(); };
            AddRaw(bakeButton, 44, 6);

            status = Label("", T.FSmall, T.Text2);
            AddRaw(status, 38, 6);

            Info("支持纯 3D .cube（LUT_3D_SIZE 2–65）；不支持 .vlt 或带 LUT_1D_SIZE 的文件。写入时可选：保持原样（之后在相机「系统 → LUT 管理」按 DISP 一键转 17/9 位），或用工具转为 17 位（高精无损·快 8x）/ 9 位（极快切换·快 50x）——与机内转换结果一致。");
            mutedLine = Muted("机内名称最多 8 个汉字（约 25 字节），重名会自动加 -2/-3。旧的 .S5L 文件仍可读取。");
            UpdateConvertHint();
            EnableDrop(this);
        }

        /// <summary>0 = 原样写入（不转换，可机内转）；17 / 9 = 写入前由工具重采样到该位深（与机内转换一致）。</summary>
        int SelectedConvertTarget()
        {
            if (convertBox == null) return 0;
            if (convertBox.SelectedIndex == 1) return 17;
            if (convertBox.SelectedIndex == 2) return 9;
            return 0;
        }

        void UpdateConvertHint()
        {
            int tgt = SelectedConvertTarget();
            if (bakeButton != null)
                bakeButton.Text = tgt == 0 ? "写入 SD 卡（直接复制 .cube）" : "写入 SD 卡（工具转为 " + tgt + " 位 .cube）";
            if (convertTip != null)
            {
                if (tgt == 0) convertTip.Text = "原样写入；可在机内「LUT 管理」转";
                else convertTip.Text = "写入时转 " + tgt + " 位（与机内转换一致，≤" + CubeResample.MaxInputPoints(tgt) + " 点）";
            }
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
            bool include = S.IncludeLuts;
            if (lastInclude == null || lastInclude.Value != include)
            {
                lastInclude = include;
                entries.Clear();
                occupied.Clear();
                status.Text = "";
            }
            ApplyIncludeUi();
            UpdateConvertHint();
            LayoutGridColumns();
            if (S.Preview)
            {
                if (entries.Count == 0)
                {
                    int b = SlotBase;
                    AddPreviewEntry("Kodak 2383.cube", "Kodak 2383", b);
                    AddPreviewEntry("Portra 400.cube", "Portra 400", b + 1);
                    status.Text = "预览模式：已放入 2 个示例 LUT（不会读取或写入真实文件）。";
                    status.ForeColor = T.Text2;
                }
                ReloadOccupancy();
                UpdateNav();
                return;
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
                        status.Text = "已找到程序旁分享包里的 " + entries.Count + " 个 .cube，已加入列表；不需要可点「清空列表」。";
                        status.ForeColor = T.Text2;
                    }
                }
            }
            ReloadOccupancy();
        }

        void AddPreviewEntry(string file, string title, int slot)
        {
            LutEntry e = new LutEntry();
            e.Source = "preview\\" + file;
            e.FileName = file;
            e.CubeSize = 9;
            e.Title = title;
            e.Slot = slot;
            e.Done = true;
            e.Status = "✓ 已写入 " + slot + ".cube（预览）";
            e.OutputSize = 4096;
            e.Sha = "preview";
            entries.Add(e);
        }

        void ReloadOccupancyPreview()
        {
            LimitSync();
            occupied = new List<int>();
            foreach (LutEntry e in entries) if (e.Slot > 0) occupied.Add(e.Slot);
            int first = SlotBase;
            while (occupied.Contains(first) && first <= RouteSpec.MaxSlot) first++;
            if (first > RouteSpec.MaxSlot) first = RouteSpec.MaxSlot;
            startSlot.Value = first;
            occupancy.Text = "卡上已有 " + entries.Count + " / " + LutLimit + " 个自定义 LUT（预览示例）" +
                (S.IncludeLuts ? "；另含内置 56 款" : "");
            occupancy.ForeColor = T.Text2;
            AssignSlots();
            RefreshGrid();
        }

        void ReloadOccupancy()
        {
            if (S.Preview) { ReloadOccupancyPreview(); return; }
            if (S.Card == null)
            {
                occupancy.Text = "尚未选择 SD 卡。";
                return;
            }
            int cubes, s5l;
            CardOps.LutCounts(S.CardRoot, out cubes, out s5l);
            occupied = CardOps.OccupiedSlots(S.CardRoot);
            int total = cubes + s5l;
            string extra = S.IncludeLuts ? "；另含内置 56 款" : "";
            if (total == 0)
            {
                occupancy.Text = "卡上 LUTS\\ 目录为空（自定义 0 / " + LutLimit + "）" + extra;
            }
            else
            {
                occupancy.Text = "卡上已有 " + total + " / " + LutLimit + " 个自定义 LUT" +
                    (occupied.Count > 0 ? "（已占用编号：" + string.Join(",", occupied.ConvertAll(delegate (int i) { return i.ToString(); }).ToArray()) + "）" : "") +
                    extra + (total > LutLimit ? " ⚠ 超过上限，请减少或删除部分 LUT" : "");
            }
            int first = SlotBase;
            while (occupied.Contains(first) && first <= RouteSpec.MaxSlot) first++;
            if (first > RouteSpec.MaxSlot) first = RouteSpec.MaxSlot;
            startSlot.Value = first;
            occupancy.ForeColor = T.Text2;
            AssignSlots();
            RefreshGrid();
        }

        void LimitSync()
        {
            int baseSlot = SlotBase;
            if (startSlot.Maximum != RouteSpec.MaxSlot) startSlot.Maximum = RouteSpec.MaxSlot;
            if (startSlot.Minimum != baseSlot) startSlot.Minimum = baseSlot;
            if (startSlot.Value < baseSlot) startSlot.Value = baseSlot;
            if (startSlot.Value > RouteSpec.MaxSlot) startSlot.Value = baseSlot;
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
            int limit = LutLimit;
            foreach (string p in paths)
            {
                if (entries.Count >= limit)
                {
                    errors.Add("最多 " + limit + " 个自定义 LUT，其余文件已忽略。");
                    break;
                }
                try
                {
                    CubeInfo cube = CubeFile.Read(p);
                    string fn = Path.GetFileName(p);
                    LutEntry e = new LutEntry();
                    e.Source = p;
                    e.FileName = fn;
                    e.CubeSize = cube.Size;
                    e.TitleOverride = "";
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
            if (S.Preview)
            {
                foreach (LutEntry e in entries)
                {
                    e.Title = string.IsNullOrEmpty(e.TitleOverride)
                        ? Path.GetFileNameWithoutExtension(e.FileName).Replace("_", " ")
                        : e.TitleOverride;
                }
                return;
            }
            if (entries.Count == 0) return;
            List<string> paths = new List<string>();
            Dictionary<string, string> titles = new Dictionary<string, string>();
            foreach (LutEntry e in entries)
            {
                paths.Add(e.Source);
                string key = LutNaming.Key(e.Source);
                if (!string.IsNullOrEmpty(e.TitleOverride)) titles[key] = e.TitleOverride;
            }
            List<LutTitlePlan> plans = LutNaming.BuildPlans(paths, titles);
            for (int i = 0; i < entries.Count && i < plans.Count; i++)
            {
                entries[i].Title = plans[i].Title;
            }
        }

        void AssignSlots()
        {
            int slot = (int)startSlot.Value;
            if (slot < SlotBase) slot = SlotBase;
            foreach (LutEntry e in entries)
            {
                if (e.Done) continue;
                while (occupied.Contains(slot)) slot++;
                if (slot > RouteSpec.MaxSlot) { e.Slot = 0; continue; }
                e.Slot = slot;
                slot++;
            }
            RefreshGrid();
        }

        void LayoutGridColumns()
        {
            if (grid == null || grid.Columns.Count != 4 || grid.Width <= 0) return;
            int w = grid.Width;
            int c0 = w * 160 / 736;
            int c1 = w * 190 / 736;
            int c2 = w * 60 / 736;
            int c3 = w - c0 - c1 - c2 - Math.Max(12, T.U(22));
            if (c3 < T.U(140)) c3 = T.U(140);
            grid.Columns[0].Width = Math.Max(T.U(80), c0);
            grid.Columns[1].Width = Math.Max(T.U(90), c1);
            grid.Columns[2].Width = Math.Max(T.U(50), c2);
            grid.Columns[3].Width = c3;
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
            if (syncing || grid == null || editTitle == null) return;
            int idx = grid.SelectedIndices.Count > 0 ? grid.SelectedIndices[0] : -1;
            syncing = true;
            if (idx >= 0 && idx < entries.Count)
            {
                LutEntry e = entries[idx];
                editTitle.Text = string.IsNullOrEmpty(e.TitleOverride) ? e.Title : e.TitleOverride;
                editTitle.Enabled = true;
            }
            else
            {
                editTitle.Text = "";
                editTitle.Enabled = false;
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
            string oldTitle = e.TitleOverride;
            e.TitleOverride = title;
            try
            {
                RebuildPlans();
                status.Text = "已更新：" + e.FileName + " → 机内名称「" + e.Title + "」";
                status.ForeColor = T.Success;
            }
            catch (Exception ex)
            {
                e.TitleOverride = oldTitle;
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
            RebuildPlansSafe();
            RefreshGrid();
            if (idx < grid.Items.Count) grid.Items[idx].Selected = true;
            LoadSelectedEditor();
        }

        void WriteAll()
        {
            if (S.Preview)
            {
                int previewOk = 0;
                int previewTgt = SelectedConvertTarget();
                foreach (LutEntry e in entries)
                {
                    if (e.Slot <= 0) { e.Status = "失败：无空位（预览）"; continue; }
                    e.Done = true;
                    e.Status = "✓ 已写入 " + e.Slot + ".cube（预览" +
                        (previewTgt > 0 && e.CubeSize > previewTgt ? "，转 " + previewTgt + " 位" : "") + "）";
                    e.OutputSize = 4096;
                    e.Sha = "preview";
                    previewOk++;
                }
                status.Text = "完成：成功 " + previewOk + " 个（预览模式：模拟结果，未向 SD 卡写入）。";
                status.ForeColor = T.Success;
                RefreshGrid();
                UpdateNav();
                return;
            }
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
                MessageBox.Show(this, ex.Message, "名称错误", MessageBoxButtons.OK, MessageBoxIcon.Warning);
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
                MessageBox.Show(this, "有 " + invalid + " 个文件没有位置（可用槽位范围 " + SlotBase + "–" + RouteSpec.MaxSlot + "），请减少文件或调整起始编号。",
                    "位置不足", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            int cubes, s5l;
            CardOps.LutCounts(S.CardRoot, out cubes, out s5l);
            int existingTotal = cubes + s5l;
            if (existingTotal + todo.Count > LutLimit)
            {
                MessageBox.Show(this, "LUTS\\ 最多 " + LutLimit + " 个自定义 LUT" +
                    (S.IncludeLuts ? "（已启用内置 56 款）" : "") + "（现有 " + existingTotal + " 个 + 待写入 " + todo.Count +
                    " 个 = " + (existingTotal + todo.Count) + " 个）。\r\n请减少文件或先删除卡上部分 LUT。",
                    "数量超过上限", MessageBoxButtons.OK, MessageBoxIcon.Warning);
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
                    try
                    {
                        byte[] srcData = File.ReadAllBytes(e.Source);
                        int targetN = SelectedConvertTarget();
                        status.Text = "正在" + (targetN > 0 ? "转换并" : "") + "写入 " + e.FileName + " → " + e.Slot + ".cube …";
                        Application.DoEvents();
                        int fromN = 0, toN = 0;
                        byte[] cubeBytes = srcData;
                        if (targetN > 0)
                        {
                            byte[] converted = CubeResample.Resample(srcData, targetN, out fromN);
                            if (converted != null) { cubeBytes = converted; toN = targetN; }
                        }
                        byte[] data = CubeFile.WithTitle(cubeBytes, e.Title);
                        string fn = e.Slot + ".cube";
                        tx.WriteBytes("LUTS/" + fn, data);
                        string cardPath = Path.Combine(Path.Combine(S.CardRoot, "LUTS"), fn);
                        CubeInfo info = CubeFile.Read(cardPath);
                        string wantTitle = CubeFile.ExpectedTitle(e.Title);
                        if (!string.Equals(info.Title, wantTitle, StringComparison.Ordinal))
                            throw new ToolException("写入后读回的名称不一致：\"" + info.Title + "\"（应为 \"" + wantTitle + "\"）");
                        e.Done = true;
                        e.Status = toN > 0 ? "✓ 已写入 " + fn + "（" + fromN + "→" + toN + " 位）" : "✓ 已写入 " + fn;
                        if (toN > 0) e.CubeSize = toN;
                        e.OutputSize = data.Length;
                        e.Sha = Fs.Sha256Bytes(data);
                        LutRecord lr = new LutRecord();
                        lr.Name = e.FileName;
                        lr.Slot = e.Slot;
                        lr.Title = e.Title;
                        lr.OutputPath = cardPath;
                        lr.Sha = e.Sha;
                        lr.Size = data.Length;
                        S.Luts.RemoveAll(delegate (LutRecord x) { return string.Equals(x.OutputPath, cardPath, StringComparison.OrdinalIgnoreCase); });
                        S.Luts.Add(lr);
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
                    tx.Commit();
                    S.LastTxDir = tx.Dir;
                }
                else
                {
                    tx.Rollback();
                }
                status.Text = "完成：成功 " + ok + " 个，失败 " + (todo.Count - ok) + " 个。" +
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
                status.Text = "写入异常：" + ex.Message + rb;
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
        const string K1_TITLE = "长按 MENU/SET 0.5 秒以上";
        const string K1_DESC = "屏幕应出现 NOVA GX9 菜单（不是原厂菜单）。";
        const string K2_TITLE = "长按 DISP 0.5 秒以上";
        const string K2_DESC = "默认应同时打开「胶卷预览 + 控制中心」。可在「系统 → 按键绑定」把长按 DISP / Fn1 / AF/AE LOCK 设为关闭、控制中心、胶卷预览或同时打开。";
        const string K3_TITLE = "打开「系统 → 显示 → 极简取景 HUD」";
        const string K3_DESC = "极简 HUD 可以正常开关。";

        CheckBox menuCheck;
        CheckBox lutCheck;
        CheckBox hudCheck;
        RButton switchButton;
        Label k1t, k1d, k2t, k2d, k3t, k3d;

        public VerifyPage(MainForm m) : base(m)
        {
            PageTitle = "在相机上验收";
            PageSubtitle = "写卡完成后，按下面的顺序在相机上确认。";
            Hint = "长按 MENU/SET 约 0.5 秒进菜单；长按 DISP 约 0.5 秒唤出胶卷预览 + 控制中心（可在「系统 → 按键绑定」自定义）。";
            Build();
        }

        void Build()
        {
            P("1. 安全弹出 SD 卡并插回相机。");
            P("2. 拔掉电池约 30 秒再装回开机。");
            P("3. 画面出现约 1 秒后，做下面三个测试：");

            // 三张按键卡片统一高度：按最长的说明文字测高并换行，避免长句被单行截断。
            int descW = W - 40;
            int keyDescH = Math.Max(20, Math.Max(
                T.MeasureHeight(K1_DESC, T.FSmall, descW),
                Math.Max(T.MeasureHeight(K2_DESC, T.FSmall, descW), T.MeasureHeight(K3_DESC, T.FSmall, descW))));
            AddKeyCard(K1_TITLE, K1_DESC, keyDescH, out k1t, out k1d);
            AddKeyCard(K2_TITLE, K2_DESC, keyDescH, out k2t, out k2d);
            AddKeyCard(K3_TITLE, K3_DESC, keyDescH, out k3t, out k3d);

            H2("核对结果");
            menuCheck = Check("我能进入 NOVA GX9 菜单", S.VerifyMenu);
            lutCheck = Check("长按 DISP 能唤出胶卷预览/控制中心", S.VerifyLut);
            hudCheck = Check("极简 HUD 开关正常", S.VerifyHud);
            menuCheck.CheckedChanged += delegate { S.VerifyMenu = menuCheck.Checked; UpdateNav(); };
            lutCheck.CheckedChanged += delegate { S.VerifyLut = lutCheck.Checked; UpdateNav(); };
            hudCheck.CheckedChanged += delegate { S.VerifyHud = hudCheck.Checked; UpdateNav(); };

            if (S.Mode != InstallMode.FirstInstall)
            {
                H2("没有出现 NOVA 菜单？");
                P("如果长按 MENU/SET 仍是原厂菜单，说明这台相机还没装过 NOVA：需要先做一次首次安装。");
                switchButton = Primary("没进入 NOVA 菜单 → 转到首次安装", 300);
                switchButton.Click += delegate
                {
                    if (MessageBox.Show(this,
                        "没看到 NOVA 菜单？\r\n\r\n" +
                        "接下来会进入首次安装流程（需要备份 EEPROM、解锁并刷写引导固件）。已写入的运行文件会保留在卡上。\r\n\r\n" +
                        "要转到首次安装吗？",
                        "转到首次安装", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes)
                    {
                        M.SwitchToFirstInstall();
                        return;
                    }
                };
                AddRaw(switchButton, 44, 8);
            }

            Link("菜单或界面没出现，先排查这些", delegate
            {
                string need = "1. 卡根有 GX9LDR.BIN 和 NOVAUI.BIN" +
                    (S.IncludeLuts ? "，以及 NOVALUTS.BIN（已勾选内置胶卷库）" : "") +
                    "（不是套在文件夹里）。\r\n";
                TextViewDialog.Show(this, "排查清单",
                    "按顺序检查，不要急着重刷：\r\n\r\n" + need +
                    "2. 真的冷启动了：拔电池约 30 秒，不是只关电源开关。\r\n" +
                    "3. 卡根没有旧版文件（NOVAHOLD.CFG、NOVAUI.CFG、GX9BOOT.RUN 等）。\r\n" +
                    "4. 开机时没有按住 DISP（按住会跳过 NOVA）。\r\n" +
                    "5. 换一张卡，或在相机里格式化卡（先备份照片）后只放这套运行文件。");
            });

            Info("如果卡上已经装好并验收通过，点「下一步」查看完成清单。");
        }

        void ApplyRouteUi()
        {
            Hint = "长按 MENU/SET 约 0.5 秒进菜单；长按 DISP 约 0.5 秒唤出胶卷预览 + 控制中心（可在「系统 → 按键绑定」自定义）。";
            k1t.Text = K1_TITLE;
            k1d.Text = K1_DESC;
            k2t.Text = K2_TITLE;
            k2d.Text = K2_DESC;
            k3t.Text = K3_TITLE;
            k3d.Text = K3_DESC;
            menuCheck.Text = "我能进入 NOVA GX9 菜单";
            lutCheck.Text = "长按 DISP 能唤出胶卷预览/控制中心";
            hudCheck.Text = "极简 HUD 开关正常";
        }

        public override void OnEnter()
        {
            ApplyRouteUi();
            menuCheck.Checked = S.VerifyMenu;
            lutCheck.Checked = S.VerifyLut;
            hudCheck.Checked = S.VerifyHud;
            if (switchButton != null) switchButton.Visible = S.Mode != InstallMode.FirstInstall;
            UpdateNav();
        }

        void AddKeyCard(string title, string desc, int descHeight, out Label titleLabel, out Label descLabel)
        {
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            card.Radius = 8;
            Label t = Label(title, T.FBodyBold, T.Text);
            t.SetBounds(16, 10, W - 40, 20);
            Label d = Label(desc, T.FSmall, T.Text2);
            d.SetBounds(16, 32, W - 40, descHeight);
            card.Controls.Add(t);
            card.Controls.Add(d);
            AddRaw(card, 32 + descHeight + 8, 6);
            titleLabel = t;
            descLabel = d;
        }
    }

    class DonePage : WizardPage
    {
        Label summary;
        CardPanel summaryCard;
        Panel actionRow;
        CardPanel tipCard;
        Label tipLabel;

        public DonePage(MainForm m) : base(m)
        {
            PageTitle = "安装完成";
            PageSubtitle = "核对写入结果和相机状态，然后保存报告。";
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
            openCard.Click += delegate
            {
                if (S.Preview) { MessageBox.Show(this, "预览模式：不打开真实 SD 卡文件夹。", "预览模式", MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
                if (S.Card != null) Fs.OpenFolder(S.CardRoot);
            };
            row.Controls.Add(openCard);
            RButton openBackup = Secondary("打开备份文件夹", 160);
            openBackup.Location = new Point(324, 0);
            openBackup.Click += delegate
            {
                if (S.Preview) { MessageBox.Show(this, "预览模式：不打开真实备份文件夹。", "预览模式", MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
                if (S.BackupDir != "") Fs.OpenFolder(S.BackupDir);
                else MessageBox.Show(this, "这次没有备份旧文件（卡上没有旧版 NOVA 文件）。", "没有备份文件夹", MessageBoxButtons.OK, MessageBoxIcon.Information);
            };
            row.Controls.Add(openBackup);
            RButton rollback = Secondary("回滚方法", 110);
            rollback.Location = new Point(496, 0);
            rollback.Click += delegate { TextViewDialog.Show(this, "回滚与救砖", RollbackText()); };
            row.Controls.Add(rollback);
            AddRaw(row, 44, 10);

            tipCard = Neutral("");
            tipLabel = (Label)tipCard.Controls[0];
        }

        void ApplyRouteUi()
        {
            if (tipLabel != null)
            {
                tipLabel.Text = S.IncludeLuts
                    ? "已启用内置胶卷库 56 款：后续自定义 LUT 写入 LUTS\\（最多 40 个，槽位 57–96），或用本工具「自定义 LUT」页写入；无需电脑转换，大尺寸 .cube 可在相机「系统 → LUT 管理」按 DISP 一键转 17/9 位。换 LUT 不需要重新刷机。"
                    : "后续添加 LUT：把新的 .cube 放进卡根 LUTS\\ 目录（任意文件名，最多 96 个），或用本工具「自定义 LUT」页写入；无需电脑转换，大尺寸 .cube 可在相机「系统 → LUT 管理」按 DISP 一键转 17/9 位。换 LUT 不需要重新刷机。";
                tipLabel.Height = T.U(T.MeasureHeight(tipLabel.Text, T.FBody, W - 40) + 2);
                tipCard.Height = tipLabel.Height + T.U(20);
            }
        }

        public override void OnEnter()
        {
            ApplyRouteUi();
            summary.Text = SummaryText();
            int h = T.U(T.MeasureHeight(summary.Text, T.FSmall, W - 40) + 8);
            summary.Height = h;
            summaryCard.Height = h + T.U(24);
            actionRow.Top = summaryCard.Top + summaryCard.Height + T.U(8);
            tipCard.Top = actionRow.Top + T.U(54);
        }

        /// <summary>固件版本文案：Version 已带 "NOVA GX9" 前缀时不再重复拼接。</summary>
        static string VersionLine(RouteSpec spec)
        {
            string v = spec.Version ?? "";
            return v.StartsWith(RouteSpec.Label, StringComparison.Ordinal) ? v : RouteSpec.Label + " · " + v;
        }

        string SummaryText()
        {
            List<string> lines = new List<string>();
            RouteSpec spec = RouteSpec.Current;
            lines.Add("安装方式：" + (S.Mode == InstallMode.FirstInstall ? "首次安装（原厂未解锁机身）" : (S.Mode == InstallMode.Probe ? "安全探测（按已解锁处理）" : "已解锁机身升级")));
            lines.Add("固件版本：" + VersionLine(spec));
            lines.Add("内置胶卷库：" + (S.IncludeLuts ? "已写入 NOVALUTS.BIN（56 款，自定义最多 40 个）" : "未写入（自定义最多 96 个）"));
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
            if (S.VerifyLut) verifyText += "胶卷预览/控制中心正常  ";
            if (S.VerifyHud) verifyText += "HUD 正常";
            lines.Add("相机验收：" + (verifyText.Trim() == "" ? "未标记（可回到验收页勾选）" : verifyText.Trim()));
            lines.Add("备份位置：" + (S.BackupDir == "" ? "无（卡上没有旧文件）" : S.BackupDir));
            if (S.Preview) lines.Add("（当前为预览模式：以上内容均为演示数据）");
            return string.Join("\r\n", lines.ToArray());
        }

        int entriesDone()
        {
            int n = 0;
            foreach (LutRecord l in S.Luts) n++;
            return n;
        }

        void SaveReport()
        {
            if (S.Preview)
            {
                MessageBox.Show(this, "预览模式不会保存报告文件。", "预览模式", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            try
            {
                string dir = S.BackupDir != "" ? S.BackupDir : Fs.DocumentsNew;
                Fs.EnsureDir(dir);
                string path = Path.Combine(dir, "NOVA-GX9-安装报告-" + Fs.Stamp() + ".txt");
                RouteSpec spec = RouteSpec.Current;
                string text = "NOVA GX9 固件刷入助手 · 完成报告\r\n" +
                    "时间：" + DateTime.Now + "\r\n工具版本：" + Consts.AppVersion + "\r\n" +
                    "固件：" + VersionLine(spec) + "  " + RouteSpec.ProjectUrl + "\r\n\r\n" +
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
                "· 临时回原厂：拔掉 SD 卡，或开机时按住 DISP 约 1 秒。\r\n" +
                "· 恢复旧卡文件：把备份的旧运行文件（GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN / GX9CFG.BIN）复制回卡根，拔电池约 30 秒后开机。\r\n" +
                "· 彻底恢复原厂：用你自己电脑里的原厂 EEPROM 备份写回，并刷回官方 v1.5 固件（可用开始页「恢复原厂」）。\r\n" +
                "· 出现黑屏、反复重启或连续咔哒异响：立刻同时拔出电池和 SD 卡，停止操作后再排查。\r\n" +
                "· 不要使用别人的 EEPROM 备份。";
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
            PageSubtitle = "在相机上导出你自己这台相机的原厂备份；只读取，不会修改相机。";
            Hint = "只能使用你自己相机导出的备份，绝对不能用别人的。";
            Build();
        }

        void Build()
        {
            Warn("这一步要在相机上手动做。请确认：机身 DC-GX9 / DC-GX7MK3、固件 Ver. 1.5、电池满电；SD 卡已在相机内格式化（会清空卡，请先备份照片）。");

            AddStepCard("1", "关机，插卡，模式转盘拨到 P。");
            AddStepCard("2", "按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放开机进入 service mode（黑屏正常）；松开后按 MENU/SET 打开服务菜单（第一屏不是菜单），翻到扳手（设置）页最后一页（4/4），选 ROM BACKUP → DSC→SD，等写入完成。");
            AddStepCard("3", "关机取出 SD 卡，插回电脑，点下面的按钮。");
            Muted("样图（相机屏幕）：扳手（设置）页最后一页（4/4）的 ROM BACKUP 位置。本步备份只选第一项 DSC→SD，不要选 SDALL→DSC(FORCE)（那是第 2 步写回用的）。");
            DemoSingle(Assets.ResDemoMenu, 230);

            detect = Primary("检测并复制备份到电脑", 280);
            detect.Click += delegate { Detect(); };
            AddRaw(detect, 44, 8);

            resultCard = new CardPanel();
            resultCard.FillColor = Color.FromArgb(248, 250, 252);
            resultCard.BorderColor = T.CardBorder;
            result = Label("等待检测…", T.FSmall, T.Text2);
            result.SetBounds(18, 12, W - 40, 120);
            resultCard.Controls.Add(result);
            AddRaw(resultCard, 140, 8);

            confirm = Check("我确认 GX9F.TXT、GX9A.TXT、GX9U.TXT 已保存到电脑（以后恢复原厂只用这份）。", false);
            confirm.CheckedChanged += delegate { UpdateNav(); };

            Info("工具会自动把这三个文件复制到「文档\\NOVA-GX9 备份\\EEPROM母版-时间」。请永久保留，以后恢复原厂只用它。");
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
            if (S.Preview)
            {
                if (S.MasterDir == "") S.MasterDir = Path.Combine(Fs.DocumentsNew, "EEPROM母版-预览");
                copied = true;
                S.EepromCopied = true;
                confirm.Checked = true;
                resultCard.FillColor = T.SuccessBg;
                resultCard.BorderColor = Color.FromArgb(178, 227, 216);
                result.ForeColor = T.Success;
                result.Height = T.U(120);
                resultCard.Height = result.Height + T.U(24);
                result.Text = "已复制到：" + S.MasterDir + "\r\n\r\n" +
                    "GX9F.TXT   ✓ 正常\r\nGX9A.TXT   ✓ 正常\r\nGX9U.TXT   ✓ 正常\r\n\r\n" +
                    "原厂备份状态：正常（原厂）\r\n（预览模式：以上为模拟结果，未读取或写入真实文件）";
                detect.Enabled = true;
                UpdateNav();
                return;
            }
            confirm.Checked = S.EepromCopied;
            copied = S.EepromCopied;
            UpdateNav();
        }

        void Detect()
        {
            if (S.Preview)
            {
                OnEnter();
                return;
            }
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
                        "请确认已在服务菜单 ROM BACKUP 里选过 DSC→SD，且卡根能看到这三个文件。\r\n" +
                        "若相机提示“读取错误请检查此卡”，检查卡是否正常，别反复尝试。";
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
                    Fs.CopyVerify(p, dst, null);
                    PolicyTool.VerifyResult v = PolicyTool.Verify(dst);
                    if (!v.Ok) allOk = false;
                    lines.Add(Path.GetFileName(p) + "   " + Fs.FormatSize(new FileInfo(dst).Length) + "   " +
                        (v.Ok ? "✓ 正常" : "✗ 需要检查"));
                }
                PolicyTool.LocateResult loc = PolicyTool.Locate(Path.Combine(S.MasterDir, Consts.EepromFFile));
                lines.Add("");
                lines.Add(loc.Found ? ("原厂备份状态：" + (loc.PolicyByte == 0 ? "正常（原厂）" : (loc.PolicyByte == 1 ? "已解锁过（0x0001）" : "0x" + loc.PolicyByte.ToString("x2")))) : "未找到备份标记");
                if (!loc.Found) lines.Add(loc.Verdict);

                if (!loc.Found || !allOk)
                {
                    resultCard.FillColor = T.DangerBg;
                    resultCard.BorderColor = Color.FromArgb(244, 189, 184);
                    result.ForeColor = T.Danger;
                    result.Text = "已复制到：" + S.MasterDir + "\r\n\r\n" + string.Join("\r\n", lines.ToArray()) +
                        "\r\n\r\n这个备份看起来不完整，先不要继续。请确认相机导出的是完整备份。";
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
        Label prepLabel, cleanLabel;
        RButton prepButton, cleanButton;
        CardPanel resultCard;
        Label result;
        bool verified;
        bool emitted;
        bool onCard;
        bool removed;

        public PolicyPage(MainForm m) : base(m)
        {
            PageTitle = "首次安装 2/3：解锁安全策略";
            PageSubtitle = "先点 ① 自动准备解锁版并写入 SD 卡，再去相机写回一次，回来点 ②。";
            Hint = "三个文件必须同时在卡根，缺一不可。";
            Build();
        }

        void Build()
        {
            Warn("只改备份文件里的 1 处，其他内容不变。文件不完整会导致失败，请严格按顺序操作。");

            prepLabel = Label("", T.FSmall, T.Text2);
            prepButton = Primary("① 检查、生成解锁版并写入 SD 卡根", 340);
            prepButton.Click += delegate { PrepareAndWrite(); };
            AddBlock("准备解锁文件", "依次完成：检查 GX9F.TXT → 生成解锁版 → 写入卡根三个文件。", prepButton, prepLabel);

            Info("在电脑上：点 ① 写入解锁版三件套 → 点“安全弹出”再拔卡。\r\n" +
                 "在相机上：关机插卡（转盘拨到 P）→ 按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机（黑屏正常）→ 松手后按 MENU/SET 打开服务菜单 → 扳手（设置）页最后一页（4/4）→ ROM BACKUP → SDALL→DSC(FORCE) → 等完成 → 关机取卡（出现“请关闭相机，然后重新打开”属正常）。\r\n" +
                 "回到电脑：插卡后点 ② 删除卡上三个文件。不要选 SDALL→DSC(ID CHECK)；其他菜单不要点；相机写回完成前不要点 ②。");
            Muted("样图（相机屏幕）：左＝扳手页最后一页的 ROM BACKUP；右＝打开后的菜单（写回选 SDALL→DSC(FORCE)）。");
            DemoPair(Assets.ResDemoMenu, Assets.ResDemoSubmenu, 230);

            cleanLabel = Label("", T.FSmall, T.Text2);
            cleanButton = Secondary("② 我已写回，删除卡上的三个文件", 300);
            cleanButton.Click += delegate { DeleteThree(); };
            AddBlock("清理卡根", "相机写回完成并关机取卡后，再删卡根这三个文件（电脑母版保留）。", cleanButton, cleanLabel);

            resultCard = new CardPanel();
            resultCard.FillColor = T.InfoBg;
            resultCard.BorderColor = T.InfoBorder;
            result = Label("按顺序完成 ① ②。", T.FSmall, T.InfoText);
            result.SetBounds(18, 12, W - 40, 80);
            resultCard.Controls.Add(result);
            AddRaw(resultCard, 100, 8);

            Danger("写回时不要断电或拔卡；不要改用“只按住回放键（▶）开机”（那是下一步刷固件）。若相机提示“读取错误，请检查此卡”：确认 GX9F.TXT / GX9A.TXT / GX9U.TXT 三件套都在卡根、已点过 ①、写卡后已安全弹出，且没有提前点 ②。");
        }

        void AddBlock(string title, string desc, RButton button, Label status)
        {
            CardPanel card = new CardPanel();
            card.FillColor = Color.White;
            card.BorderColor = T.CardBorder;
            card.Radius = 8;
            Label t = Label(title, T.FBodyBold, T.Text);
            t.SetBounds(16, 10, 520, 20);
            Label d = Label(desc, T.FSmall, T.Text2);
            d.SetBounds(16, 31, W - 40, 18);
            button.Location = new Point(16, 54);
            status.AutoEllipsis = true;
            status.SetBounds(16, 102, W - 40, 20);
            card.Controls.Add(t);
            card.Controls.Add(d);
            card.Controls.Add(button);
            card.Controls.Add(status);
            AddRaw(card, 130, 8);
        }

        void PrepareAndWrite()
        {
            if (S.MasterDir == "") { Show("请先完成上一页「备份相机 EEPROM」。", false); return; }
            string src = Path.Combine(S.MasterDir, Consts.EepromFFile);
            if (!File.Exists(src)) { Show("找不到母版目录里的 GX9F.TXT。", false); return; }
            if (S.Card == null) { Show("没有选择 SD 卡。", false); return; }

            Cursor = Cursors.WaitCursor;
            prepButton.Enabled = false;
            CardTx tx = null;
            try
            {
                PolicyTool.VerifyResult v = PolicyTool.Verify(src);
                PolicyTool.LocateResult loc = PolicyTool.Locate(src);
                if (!v.Ok)
                {
                    Show("结构校验没有通过：\r\n" + string.Join("\r\n", v.Lines.ToArray()), false);
                    prepButton.Enabled = true;
                    return;
                }
                if (!loc.Found)
                {
                    Show("备份检查没通过，请重新导出备份。\r\n\r\n" + loc.Verdict, false);
                    prepButton.Enabled = true;
                    return;
                }
                verified = true;
                S.PolicyVerified = true;
                bool alreadyUnlocked = loc.PolicyByte == 1;

                string dstDir = Path.Combine(S.MasterDir, "解锁版");
                Fs.EnsureDir(dstDir);
                string dst = Path.Combine(dstDir, Consts.EepromFFile);
                PolicyTool.EmitResult r = PolicyTool.EmitEdited(src, dst);
                PolicyTool.VerifyResult v2 = PolicyTool.Verify(dst);
                if (!v2.Ok)
                {
                    Show("解锁版校验没有通过，已停止写卡：\r\n" + string.Join("\r\n", v2.Lines.ToArray()), false);
                    prepButton.Enabled = true;
                    return;
                }
                emitted = true;
                S.PolicyEmitted = true;

                string origA = Path.Combine(S.MasterDir, Consts.EepromAFile);
                string origU = Path.Combine(S.MasterDir, Consts.EepromUFile);
                tx = CardTx.Begin(S.CardRoot, "写入解锁三件套", false);
                tx.WriteFile(Consts.EepromFFile, dst, null);
                tx.WriteFile(Consts.EepromAFile, origA, null);
                tx.WriteFile(Consts.EepromUFile, origU, null);
                tx.Commit();
                S.LastTxDir = tx.Dir;
                onCard = true;
                S.PolicyOnCard = true;

                string changeText = r.ChangedBytes == 0 ? "（无需改动）" : "（已修改 " + r.ChangedBytes + " 字节）";
                prepLabel.Text = (alreadyUnlocked ? "✓ 备份之前已解锁过" : "✓ 已检查并生成解锁版") + changeText +
                    "，三个文件已写入 SD 卡根并核对（自动备份：" + tx.Dir + "）";
                prepLabel.ForeColor = T.Success;
                prepButton.Enabled = false;
                cleanButton.Enabled = !removed;
                Show("✓ 已生成解锁版并写入卡根三个文件（自动备份：" + tx.Dir + "）。\r\n请点“安全弹出”拔卡，按上方步骤去相机写回；相机完成后关机取卡，回电脑插卡再点 ②。", true);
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
                prepButton.Enabled = true;
                Show("准备失败：\r\n" + ex.Message + rb, false);
            }
            finally { Cursor = Cursors.Default; }
        }

        void DeleteThree()
        {
            if (!onCard) { Show("还没有把三件套写入 SD 卡。请先点 ①。", false); return; }
            if (MessageBox.Show(this,
                "请确认：相机已完成 ROM BACKUP → SDALL→DSC(FORCE) 写回，并已关机取卡。\r\n" +
                "如果还没在相机上执行写回，请不要删除！\r\n\r\n" +
                "现在删除卡根 GX9F.TXT、GX9A.TXT、GX9U.TXT（电脑母版不受影响）。继续吗？",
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
                cleanLabel.Text = "✓ 已删除卡上三个文件（电脑母版保留在 " + S.MasterDir + "）";
                cleanLabel.ForeColor = T.Success;
                cleanButton.Enabled = false;
                Show("卡上三个文件已删除。可以继续下一步刷写引导固件。", true);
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
            prepLabel.Text = "";
            prepLabel.ForeColor = T.Text2;
            cleanLabel.Text = "";
            cleanLabel.ForeColor = T.Text2;
            if (S.Preview)
            {
                verified = true;
                emitted = true;
                onCard = true;
                removed = true;
                S.PolicyVerified = true;
                S.PolicyEmitted = true;
                S.PolicyOnCard = true;
                S.PolicyRemoved = true;
                if (S.MasterDir == "") S.MasterDir = Path.Combine(Fs.DocumentsNew, "EEPROM母版-预览");
                prepButton.Enabled = false;
                cleanButton.Enabled = false;
                prepLabel.Text = "✓ 已检查、生成解锁版并写入 SD 卡根（预览）";
                prepLabel.ForeColor = T.Success;
                cleanLabel.Text = "✓ 已删除卡上三个文件（预览）";
                cleanLabel.ForeColor = T.Success;
                resultCard.FillColor = T.SuccessBg;
                resultCard.BorderColor = Color.FromArgb(178, 227, 216);
                result.ForeColor = T.Success;
                result.Text = "预览模式：以上为演示状态，未读写真实文件。";
                result.Height = T.U(40);
                resultCard.Height = result.Height + T.U(24);
                UpdateNav();
                return;
            }
            if (S.PolicyVerified) verified = true;
            if (S.PolicyEmitted) emitted = true;
            if (S.PolicyOnCard) onCard = true;
            if (S.PolicyRemoved) removed = true;

            prepButton.Enabled = !(onCard && emitted);
            cleanButton.Enabled = onCard && !removed;
            if (onCard && emitted)
            {
                prepLabel.Text = removed ? "✓ 解锁版已生成，卡上三件套已清理" : "✓ 解锁版已生成，卡根三件套已就绪";
                prepLabel.ForeColor = T.Success;
            }
            else if (verified)
            {
                prepLabel.Text = "✓ 备份检查通过，可以点 ① 继续";
                prepLabel.ForeColor = T.Success;
            }
            if (removed)
            {
                cleanLabel.Text = "✓ 已删除卡上三个文件";
                cleanLabel.ForeColor = T.Success;
                cleanButton.Enabled = false;
            }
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
        RButton dlButton;
        RButton pickButton;
        RButton doneButton;
        CheckBox fullBattery;
        CheckBox noOther;
        ComboBox modelBox;
        bool syncModel;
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
            Danger("刷写时断电或拔卡可能变砖。请确认电池满电，并已接受这个风险。");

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
                if (!done)
                {
                    FindFirmware(false);
                    RenameCopiedForModel();
                }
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
            dlButton = Secondary("下载引导固件（约 98 MB）", 214);
            dlButton.Location = new Point(392, 0);
            dlButton.Click += delegate { DownloadFirmware(); };
            row.Controls.Add(dlButton);
            pickButton = Secondary("选择文件…", 110);
            pickButton.Location = new Point(614, 0);
            pickButton.Click += delegate { PickFirmware(); };
            row.Controls.Add(pickButton);
            AddRaw(row, 44, 8);

            fullBattery = Check("电池已经满电，并且明白刷写期间不能断电。", false);
            noOther = Check("我确认卡根没有其他固件文件（运行文件 GX9LDR.BIN、NOVAUI.BIN 和 GX9CFG.BIN 除外）。", false);
            fullBattery.CheckedChanged += delegate { UpdateNav(); };
            noOther.CheckedChanged += delegate { UpdateNav(); };

            Info("复制完成后按下面 3 步在相机上刷写。刷完后「版本显示」仍显示 Ver. 1.5 是正常的。若进度约 25% 弹出“请关闭相机，然后重新打开”，照做重启即可（不是失败）。");

            AddStepCard("1", "确认电池满电；卡根只保留本工具写入的固件（GX9LDR.BIN、NOVAUI.BIN、GX9CFG.BIN 可以保留）。安全弹出 SD 卡，插回相机，关机。");
            AddStepCard("2", "只按住 回放键（▶）不放，再拨电源开关开机；出现 Ver. 1.6 更新提示时按确认，等约 2 分钟（期间不要断电、关机、拔卡或按键），相机会自动重启。");
            AddStepCard("3", "相机重启回到取景界面后，关机取卡插回电脑，点下面「我已完成刷写，删除卡根固件」。");

            doneButton = Primary("我已完成刷写，删除卡根固件", 290);
            doneButton.Click += delegate { FinishFirmware(); };
            AddRaw(doneButton, 44, 8);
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
            if (S.Preview)
            {
                done = true;
                copied = true;
                fullBattery.Checked = true;
                noOther.Checked = true;
                syncModel = true;
                modelBox.SelectedIndex = S.JapanModel ? 1 : 0;
                syncModel = false;
                modelBox.Enabled = false;
                firmwareState.ForeColor = T.Success;
                firmwareState.Height = T.U(56);
                firmwareState.Text = "✓ 引导固件已刷写，卡根已清理。（预览模式：以上为模拟状态）";
                copyButton.Enabled = false;
                dlButton.Enabled = false;
                pickButton.Enabled = false;
                doneButton.Enabled = false;
                UpdateNav();
                return;
            }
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

        void RenameCopiedForModel()
        {
            if (!copied || done || S.Card == null) return;
            string oldTarget = string.IsNullOrEmpty(S.FirmwareTargetName) ? Consts.BootNameFor(!S.JapanModel) : S.FirmwareTargetName;
            string newTarget = Consts.BootNameFor(S.JapanModel);
            if (string.Equals(oldTarget, newTarget, StringComparison.OrdinalIgnoreCase)) return;
            try
            {
                string txDir = CardOps.RenameBootFile(S.CardRoot, oldTarget, newTarget);
                S.FirmwareTargetName = newTarget;
                S.FirmwareCopied = true;
                copied = true;
                firmwareState.ForeColor = T.Success;
                firmwareState.Height = T.U(56);
                firmwareState.Text = "✓ 已按相机机型自动改名：" + oldTarget + " → " + newTarget +
                    "\r\n（已读回校验；自动备份：" + txDir + "）";
            }
            catch (Exception ex)
            {
                copied = false;
                S.FirmwareCopied = false;
                firmwareState.ForeColor = T.Danger;
                firmwareState.Height = T.U(56);
                firmwareState.Text = "按机型自动改名失败：" + ex.Message;
            }
            UpdateNav();
        }

        void FindFirmware(bool showMessage)
        {
            if (S.Preview) return;
            if (string.IsNullOrEmpty(S.BootFirmwarePath) || !File.Exists(S.BootFirmwarePath))
            {
                string note;
                string p = Locator.FindBootFirmware(out note);
                if (p != "") S.BootFirmwarePath = p;
                else if (showMessage)
                {
                    MessageBox.Show(this, note + "\r\n\r\n请把它放到程序旁的「素材\\引导固件-修改版」文件夹，或点「下载引导固件」「选择文件…」。",
                        "没有找到引导固件", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
            }
            if (!string.IsNullOrEmpty(S.BootFirmwarePath) && File.Exists(S.BootFirmwarePath))
            {
                string target = Consts.BootNameFor(S.JapanModel);
                firmwareState.Text = "引导固件：" + S.BootFirmwarePath + "\r\n写入卡根文件名：" + target +
                    (S.JapanModel ? "（日版机型，自动改名）" : "") + "\r\n已校验";
                firmwareState.ForeColor = T.Text2;
                firmwareState.Height = T.U(56);
                copyButton.Enabled = true;
            }
            else
            {
                firmwareState.Text = "没有找到修改版引导固件。";
                firmwareState.ForeColor = T.Danger;
                copyButton.Enabled = false;
            }
        }

        void PickFirmware()
        {
            if (S.Preview) return;
            string picked = AssetsPage.PickBootFile(this);
            if (picked == "") return;
            S.BootFirmwarePath = picked;
            copied = false;
            S.FirmwareCopied = false;
            FindFirmware(false);
            UpdateNav();
        }

        void DownloadFirmware()
        {
            if (S.Preview) return;
            AssetsPage.DownloadBootWithUi(this, firmwareState, delegate (bool busy)
            {
                dlButton.Enabled = !busy;
                pickButton.Enabled = !busy;
                Cursor = busy ? Cursors.WaitCursor : Cursors.Default;
            }, delegate (string path)
            {
                S.BootFirmwarePath = path;
                copied = false;
                S.FirmwareCopied = false;
                FindFirmware(false);
                firmwareState.ForeColor = T.Success;
                firmwareState.Text = "✓ 已下载并通过校验。\r\n" + firmwareState.Text;
                firmwareState.Height = T.U(76);
                UpdateNav();
            });
        }

        void CopyFirmware()
        {
            if (S.Preview)
            {
                MessageBox.Show(this, "预览模式：不会向 SD 卡写入任何文件。", "预览模式", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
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
                    MessageBox.Show(this, "这个文件不是修改版引导固件，已停止。", "文件不对",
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
                firmwareState.Text = "✓ 已写入卡根：" + target + "（已核对；自动备份：" + tx.Dir + "）";
                firmwareState.ForeColor = T.Success;
                firmwareState.Height = T.U(56);
                MessageBox.Show(this,
                    "已写入卡根（" + target + "）。\r\n\r\n" +
                    "现在：安全弹出 SD 卡 → 插回相机 → 关机 → 只按住回放键（▶）再拨电源开关开机 → 出现 Ver.1.6 更新提示时按确认 → 等约 2 分钟。",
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

        void FinishFirmware()
        {
            if (S.Preview)
            {
                MessageBox.Show(this, "预览模式：不会修改卡根文件或刷写相机。", "预览模式", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            if (!copied)
            {
                MessageBox.Show(this, "还没有把引导固件复制到卡根。", "请先复制", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            string target = string.IsNullOrEmpty(S.FirmwareTargetName) ? Consts.BootNameFor(S.JapanModel) : S.FirmwareTargetName;
            if (MessageBox.Show(this,
                "请确认：相机已自动重启回到取景界面，并把 SD 卡插回电脑。\r\n\r\n" +
                "现在删除卡根 " + target + "，避免下次开机重复刷写。确定已完成吗？",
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
                firmwareState.Text = "✓ 刷写完成，已删除卡根 " + target + "（版本显示仍为 1.5 是正常的）。";
                firmwareState.ForeColor = T.Success;
                doneButton.Enabled = false;
                modelBox.Enabled = false;
                MessageBox.Show(this, "完成。接下来继续写运行文件。", "刷写完成",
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
