using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Text;
using System.Windows.Forms;

namespace NovaGx9
{
    /// <summary>独立 LUT 转换工具的集成版：拖拽、改名、重名 -2/-3、照片格调、批次文件夹 + S5L.TXT + MAP.TXT。</summary>
    class LutBatchForm : Form
    {
        ListView grid;
        TextBox editTitle;
        ComboBox editStyle;
        TextBox outRoot;
        NumericUpDown startSlot;
        TextBox log;
        Label status;
        bool syncing;
        List<LutEntry> entries = new List<LutEntry>();

        static int S(int v) { return T.Px(v); }

        public LutBatchForm()
        {
            Text = "LUT 转换工具 · cube → S5L（集成版）";
            ClientSize = new Size(S(920), S(720));
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            ShowInTaskbar = false;
            Font = T.FBody;
            BackColor = T.Bg;
            AutoScaleMode = AutoScaleMode.None;
            Build();
            EnableDrop(this);
        }

        void Build()
        {
            Label intro = new Label();
            intro.Text = "把 .cube 文件或文件夹拖进窗口，批量转换成相机可用的 17³ S5L 文件。\r\n" +
                "只做本地转换，不读写 SD 卡；支持机内名称、重名自动 -2/-3、照片格调与 MAP.TXT 对照表。";
            intro.Font = T.FSmall;
            intro.ForeColor = T.Text2;
            intro.SetBounds(S(18), S(12), S(884), S(40));
            Controls.Add(intro);

            RButton addFiles = MakeButton("添加 .cube 文件…", S(18), S(58), S(150), false);
            addFiles.Click += delegate { PickFiles(); };
            Controls.Add(addFiles);
            RButton addFolder = MakeButton("从文件夹导入…", S(178), S(58), S(150), false);
            addFolder.Click += delegate { PickFolder(); };
            Controls.Add(addFolder);
            RButton clear = MakeButton("清空列表", S(338), S(58), S(100), false);
            clear.Click += delegate { entries.Clear(); RefreshGrid(); };
            Controls.Add(clear);
            Label dropHint = new Label();
            dropHint.Text = "← 也可以把 .cube 文件 / 文件夹直接拖到本窗口任意位置";
            dropHint.Font = T.FSmall;
            dropHint.ForeColor = T.Muted;
            dropHint.SetBounds(S(456), S(69), S(430), S(22));
            Controls.Add(dropHint);

            grid = new ListView();
            grid.View = View.Details;
            grid.FullRowSelect = true;
            grid.GridLines = false;
            grid.HideSelection = false;
            grid.HeaderStyle = ColumnHeaderStyle.Nonclickable;
            grid.Font = T.FBody;
            grid.BackColor = Color.White;
            grid.ForeColor = T.Text;
            grid.Columns.Add("文件", S(230));
            grid.Columns.Add("机内名称", S(210));
            grid.Columns.Add("照片格调", S(150));
            grid.Columns.Add("状态", S(220));
            grid.SetBounds(S(18), S(104), S(884), S(228));
            grid.SelectedIndexChanged += delegate { LoadSelectedEditor(); };
            grid.DoubleClick += delegate { if (editTitle != null) { editTitle.Focus(); editTitle.SelectAll(); } };
            Controls.Add(grid);

            Panel editRow = new Panel();
            editRow.BackColor = Color.Transparent;
            editRow.SetBounds(S(18), S(342), S(884), S(42));
            Label lTitle = SmallLabel("选中项名称", S(0), S(11), S(78));
            editRow.Controls.Add(lTitle);
            editTitle = new TextBox();
            editTitle.Font = T.FBody;
            editTitle.SetBounds(S(80), S(7), S(210), S(28));
            editRow.Controls.Add(editTitle);
            Label lStyle = SmallLabel("照片格调", S(304), S(11), S(60));
            editRow.Controls.Add(lStyle);
            editStyle = new ComboBox();
            editStyle.DropDownStyle = ComboBoxStyle.DropDownList;
            editStyle.Font = T.FSmall;
            editStyle.SetBounds(S(370), S(7), S(180), S(28));
            for (int i = 0; i < LutNaming.ChoiceLabels.Length; i++) editStyle.Items.Add(LutNaming.ChoiceLabels[i]);
            editStyle.SelectedIndex = 0;
            editRow.Controls.Add(editStyle);
            RButton apply = MakeButton("应用到选中", S(560), S(3), S(100), false);
            apply.Height = S(34);
            apply.Click += delegate { ApplyEditor(); };
            editRow.Controls.Add(apply);
            RButton reset = MakeButton("恢复默认", S(670), S(3), S(92), false);
            reset.Height = S(34);
            reset.Click += delegate { ResetEditor(); };
            editRow.Controls.Add(reset);
            Controls.Add(editRow);

            Panel outRow = new Panel();
            outRow.BackColor = Color.Transparent;
            outRow.SetBounds(S(18), S(390), S(884), S(42));
            Label lOut = SmallLabel("输出根目录", S(0), S(11), S(78));
            outRow.Controls.Add(lOut);
            outRoot = new TextBox();
            outRoot.Font = T.FBody;
            outRoot.Text = Path.Combine(Fs.DocumentsNew, "LUT 输出");
            outRoot.SetBounds(S(80), S(7), S(500), S(28));
            outRow.Controls.Add(outRoot);
            RButton browseOut = MakeButton("浏览…", S(588), S(3), S(76), false);
            browseOut.Height = S(34);
            browseOut.Click += delegate
            {
                using (FolderBrowserDialog d = new FolderBrowserDialog())
                {
                    d.Description = "选择 LUT 输出根目录（每批会自动新建 S5L_日期_时间 子文件夹）";
                    if (d.ShowDialog(this) == DialogResult.OK) outRoot.Text = d.SelectedPath;
                }
            };
            outRow.Controls.Add(browseOut);
            Label lStart = SmallLabel("起始槽位", S(682), S(11), S(62));
            outRow.Controls.Add(lStart);
            startSlot = new NumericUpDown();
            startSlot.Minimum = 1;
            startSlot.Maximum = 64;
            startSlot.Value = 1;
            startSlot.Font = T.FBody;
            startSlot.SetBounds(S(748), S(7), S(70), S(28));
            outRow.Controls.Add(startSlot);
            Controls.Add(outRow);

            Label note = new Label();
            note.Text = "每批转换会在输出根目录下新建 S5L_日期_时间 子文件夹，内含 N.S5L、S5L.TXT 和 MAP.TXT；最多 64 个。";
            note.Font = T.FTiny;
            note.ForeColor = T.Muted;
            note.SetBounds(S(18), S(432), S(884), S(20));
            Controls.Add(note);

            RButton convert = MakeButton("开始转换（生成 S5L + S5L.TXT + MAP.TXT）", S(18), S(458), S(360), true);
            convert.Click += delegate { ConvertAll(); };
            Controls.Add(convert);
            status = new Label();
            status.Font = T.FSmall;
            status.ForeColor = T.Text2;
            status.SetBounds(S(392), S(470), S(510), S(22));
            Controls.Add(status);

            log = new TextBox();
            log.Multiline = true;
            log.ReadOnly = true;
            log.ScrollBars = ScrollBars.Vertical;
            log.Font = T.FMono;
            log.BackColor = Color.White;
            log.SetBounds(S(18), S(500), S(884), S(202));
            log.Text = "把 .cube 文件或文件夹拖进窗口，或点「添加 .cube 文件…」。\r\n";
            Controls.Add(log);
        }

        RButton MakeButton(string text, int x, int y, int width, bool primary)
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

        Label SmallLabel(string text, int x, int y, int width)
        {
            Label l = new Label();
            l.Text = text;
            l.Font = T.FSmall;
            l.ForeColor = T.Text2;
            l.AutoSize = false;
            l.SetBounds(x, y, width, S(20));
            return l;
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

        void PickFiles()
        {
            using (OpenFileDialog d = new OpenFileDialog())
            {
                d.Title = "选择 .cube 文件（可多选）";
                d.Filter = "3D LUT (*.cube)|*.cube|所有文件 (*.*)|*.*";
                d.Multiselect = true;
                if (d.ShowDialog(this) == DialogResult.OK) AddPaths(d.FileNames);
            }
        }

        void PickFolder()
        {
            using (FolderBrowserDialog d = new FolderBrowserDialog())
            {
                d.Description = "选择包含 .cube 文件的文件夹";
                if (d.ShowDialog(this) == DialogResult.OK)
                {
                    List<string> files = new List<string>(Directory.GetFiles(d.SelectedPath, "*.cube"));
                    files.Sort(StringComparer.OrdinalIgnoreCase);
                    AddPaths(files.ToArray());
                }
            }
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
                string full = p;
                try { full = Path.GetFullPath(p); } catch { }
                bool dup = false;
                foreach (LutEntry en in entries)
                    if (string.Equals(en.Source, full, StringComparison.OrdinalIgnoreCase)) { dup = true; break; }
                if (dup) continue;
                try
                {
                    LutBaker.Cube cube = LutBaker.ReadCube(full);
                    LutEntry e = new LutEntry();
                    e.Source = full;
                    e.FileName = Path.GetFileName(full);
                    e.CubeSize = cube.Size;
                    e.TitleOverride = "";
                    e.StyleChoice = "AUTO";
                    entries.Add(e);
                    added++;
                }
                catch (Exception ex)
                {
                    errors.Add(Path.GetFileName(full) + "：" + ex.Message);
                }
            }
            RebuildPlansSafe();
            RefreshGrid();
            log.AppendText("已加入 " + added + " 个 .cube，共 " + entries.Count + " 个。\r\n");
            if (errors.Count > 0) log.AppendText(string.Join("\r\n", errors.ToArray()) + "\r\n");
        }

        void RebuildPlansSafe()
        {
            try { RebuildPlans(); }
            catch (Exception ex) { status.Text = ex.Message; status.ForeColor = T.Danger; }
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

        void RefreshGrid()
        {
            int sel = grid.SelectedIndices.Count > 0 ? grid.SelectedIndices[0] : -1;
            syncing = true;
            grid.BeginUpdate();
            grid.Items.Clear();
            foreach (LutEntry e in entries)
            {
                ListViewItem item = new ListViewItem(e.FileName);
                item.SubItems.Add(e.Title);
                item.SubItems.Add(e.StyleText);
                item.SubItems.Add(e.Status);
                if (e.Done) item.ForeColor = T.Success;
                grid.Items.Add(item);
            }
            grid.EndUpdate();
            if (sel >= 0 && sel < grid.Items.Count) grid.Items[sel].Selected = true;
            syncing = false;
            LoadSelectedEditor();
            status.Text = entries.Count == 0 ? "" : ("已选 " + entries.Count + " 个，点击下方「开始转换」。");
            status.ForeColor = T.Text2;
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
                log.AppendText("已更新：" + e.FileName + " → 机内名称「" + e.Title + "」，格调 " + e.StyleText + "\r\n");
                status.Text = "已更新 " + e.Title + " / " + e.StyleText;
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

        static string UniqueBatchDir(string root)
        {
            string stamp = "S5L_" + DateTime.Now.ToString("yyyyMMdd_HHmmss");
            string dir = Path.Combine(root, stamp);
            int n = 2;
            while (Directory.Exists(dir)) { dir = Path.Combine(root, stamp + "_" + n); n++; }
            return dir;
        }

        void ConvertAll()
        {
            if (entries.Count == 0)
            {
                MessageBox.Show(this, "请先添加 .cube 文件（拖进窗口或点「添加 .cube 文件…」）。", "没有文件",
                    MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            try
            {
                RebuildPlans();
                int start = (int)startSlot.Value;
                if (start < 1 || start + entries.Count - 1 > 64)
                    throw new ToolException("起始槽位 " + start + " 加 " + entries.Count + " 个文件超出 1..64 范围。");
                string root = (outRoot.Text ?? "").Trim();
                if (root.Length == 0) { root = Path.Combine(Fs.DocumentsNew, "LUT 输出"); outRoot.Text = root; }
                Directory.CreateDirectory(root);
                string batchDir = UniqueBatchDir(root);
                Directory.CreateDirectory(batchDir);
                try
                {
                    List<string> manifest = new List<string>();
                    manifest.Add("# LUTS manifest (1..64.S5L; generated by NOVA GX9 安装助手)");
                    List<string> mapLines = new List<string>();
                    mapLines.Add("S5L 文件\t机内名称\t照片格调\t源文件");
                    int slot = start;
                    int ok = 0;
                    foreach (LutEntry e in entries)
                    {
                        LutBaker.Cube cube = LutBaker.ReadCube(e.Source);
                        byte[] blob = LutBaker.MakeS5L(cube, e.Title, 17, e.StyleCode);
                        if (blob.Length != Consts.S5L17Size) throw new ToolException("输出大小异常：" + blob.Length);
                        string outFile = Path.Combine(batchDir, slot + ".S5L");
                        File.WriteAllBytes(outFile, blob);
                        LutBaker.InspectResult info = LutBaker.Inspect(outFile);
                        if (!info.Ok) throw new ToolException("写入后检查失败：" + info.Text);
                        string sha = Fs.Sha256Bytes(blob);
                        e.Slot = slot;
                        e.Done = true;
                        e.OutputSize = blob.Length;
                        e.Sha = sha;
                        e.Status = "✓ " + slot + ".S5L  " + Fs.ShortHash(sha);
                        manifest.Add(slot + ".S5L\t" + e.Title);
                        mapLines.Add(slot + ".S5L\t" + e.Title + "\t" + LutNaming.StyleNameForMap(e.StyleCode) + "\t" + e.Source);
                        log.AppendText(e.Source + "  →  " + slot + ".S5L  （17³，" + blob.Length + " B，名称：" + e.Title +
                            "，格调：" + LutNaming.StyleNameForMap(e.StyleCode) + "）\r\n");
                        slot++;
                        ok++;
                    }
                    File.WriteAllText(Path.Combine(batchDir, "S5L.TXT"),
                        string.Join("\r\n", manifest.ToArray()) + "\r\n", new UTF8Encoding(false));
                    File.WriteAllText(Path.Combine(batchDir, "MAP.TXT"),
                        string.Join("\r\n", mapLines.ToArray()) + "\r\n", new UTF8Encoding(false));
                    log.AppendText("\r\n完成：" + ok + " 个 LUT → " + batchDir + "\r\n包含 N.S5L、S5L.TXT、MAP.TXT。\r\n");
                    status.Text = "转换完成：" + ok + " 个 → " + batchDir;
                    status.ForeColor = T.Success;
                    RefreshGrid();
                }
                catch
                {
                    try { if (Directory.Exists(batchDir)) Directory.Delete(batchDir, true); } catch { }
                    throw;
                }
            }
            catch (Exception ex)
            {
                log.AppendText("\r\n出错：" + ex.Message + "\r\n");
                status.Text = "未完成：" + ex.Message;
                status.ForeColor = T.Danger;
            }
        }
    }
}
