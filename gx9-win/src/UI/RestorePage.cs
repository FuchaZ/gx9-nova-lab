using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace NovaGx9
{
    /// <summary>
    /// 恢复原厂（卸载 NOVA）：把 EEPROM policy 写回用户自己的原厂母版（0x0000），
    /// 再刷回松下官方 v1.5 固件。步骤与 README「彻底恢复原厂」+ docs/operations/recovery.md 一致。
    /// </summary>
    class RestorePage : WizardPage
    {
        Label masterPathLabel;
        Label masterState;
        RButton writeBtn;
        Label writeState;
        RButton removeThreeBtn;
        Label officialPathLabel;
        Label officialState;
        RButton copyOfficialBtn;
        RButton removeOfficialBtn;
        ComboBox modelBox;
        bool syncModel;
        Label finishState;

        string masterDir = "";
        bool masterOk;
        bool threeOnCard;
        bool threeRemoved;
        string officialPath = "";
        bool officialOk;
        bool officialOnCard;
        bool officialDone;
        string officialTarget = "";

        public RestorePage(MainForm m) : base(m)
        {
            PageTitle = "恢复原厂（卸载 NOVA）";
            PageSubtitle = "把相机恢复成原厂，并刷回松下官方 v1.5 固件。";
            Hint = "只能用自己的原厂备份；全程满电、不可中断。";
            Build();
        }

        void Build()
        {
            Warn("恢复原厂会修改相机并刷写官方固件，和首次安装一样有断电/变砖风险。请满电、按顺序操作；只能使用你自己相机导出的备份。");

            H2("第 1 步：选择你电脑上的原厂备份");
            P("首次安装时导出的原厂备份在「文档\\NOVA-GX9 备份\\EEPROM母版-时间」文件夹（含 GX9F.TXT、GX9A.TXT、GX9U.TXT）。");
            masterPathLabel = Label("尚未选择备份文件夹。", T.FSmall, T.Text2);
            AddRaw(masterPathLabel, 22, 4);
            Panel mrow = new Panel();
            mrow.BackColor = Color.Transparent;
            RButton browseMaster = Secondary("选择备份文件夹…", 170);
            browseMaster.Location = new Point(0, 0);
            browseMaster.Click += delegate { PickMaster(); };
            mrow.Controls.Add(browseMaster);
            RButton autoMaster = Secondary("自动查找备份", 150);
            autoMaster.Location = new Point(180, 0);
            autoMaster.Click += delegate { AutoFindMaster(); };
            mrow.Controls.Add(autoMaster);
            AddRaw(mrow, 44, 6);
            masterState = Label("等待选择原厂备份。", T.FSmall, T.Text2);
            AddRaw(masterState, 46, 4);

            H2("第 2 步：在相机上把原厂备份写回");
            writeBtn = Primary("把原厂三个文件写入 SD 卡根", 270);
            writeBtn.Click += delegate { WriteThree(); };
            AddRaw(writeBtn, 44, 6);
            writeState = Label("", T.FSmall, T.Text2);
            AddRaw(writeState, 46, 4);
            Info("在电脑上：点“把原厂三个文件写入 SD 卡根” → 点“安全弹出”再拔卡。\r\n" +
                 "在相机上：关机插卡（转盘拨到 P）→ 按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机（黑屏正常）→ 松手后按 MENU/SET 打开服务菜单 → 扳手（设置）页最后一页（4/4）→ ROM BACKUP → SDALL→DSC(FORCE) → 等完成 → 关机取卡（出现“请关闭相机，然后重新打开”属正常）。\r\n" +
                 "回到电脑：插卡后点下面的“我已完成写回，删除卡上三个文件”。");
            Muted("样图（相机屏幕）：左＝扳手页最后一页的 ROM BACKUP；右＝打开后的菜单（写回选 SDALL→DSC(FORCE)）。");
            DemoPair(Assets.ResDemoMenu, Assets.ResDemoSubmenu, 230);
            Warn("不要用“只按住回放键（▶）开机”（那是第 3 步刷官方固件）。相机写回完成前不要删除三个文件。若提示“读取错误，请检查此卡”，确认三件套都在卡根且已安全弹出。");
            removeThreeBtn = Secondary("我已完成写回，删除卡上三个文件", 300);
            removeThreeBtn.Enabled = false;
            removeThreeBtn.Click += delegate { RemoveThree(); };
            AddRaw(removeThreeBtn, 44, 8);

            H2("第 3 步：刷回松下官方 v1.5 固件");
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
                if (officialOnCard && !officialDone && S.Card != null) RenameOfficialForModel();
                UpdateNav();
            };
            modelRow.Controls.Add(modelBox);
            AddRaw(modelRow, 40, 6);

            P("需要松下官方原厂 v1.5 固件（不是修改版）。从松下官网下载后点「选择官方固件文件…」，或放到程序旁「素材\\官方固件-v1.5-原厂」后点「自动查找官方固件」。");
            officialPathLabel = Label("尚未找到官方固件。", T.FSmall, T.Text2);
            AddRaw(officialPathLabel, 22, 4);
            Panel frow = new Panel();
            frow.BackColor = Color.Transparent;
            RButton autoOfficial = Secondary("自动查找官方固件", 170);
            autoOfficial.Location = new Point(0, 0);
            autoOfficial.Click += delegate { AutoFindOfficial(); };
            frow.Controls.Add(autoOfficial);
            RButton pickOfficial = Secondary("选择官方固件文件…", 190);
            pickOfficial.Location = new Point(180, 0);
            pickOfficial.Click += delegate { PickOfficial(); };
            frow.Controls.Add(pickOfficial);
            AddRaw(frow, 44, 6);
            officialState = Label("等待选择官方固件。", T.FSmall, T.Text2);
            AddRaw(officialState, 46, 4);

            copyOfficialBtn = Primary("复制官方固件到 SD 卡根", 270);
            copyOfficialBtn.Enabled = false;
            copyOfficialBtn.Click += delegate { CopyOfficial(); };
            AddRaw(copyOfficialBtn, 44, 6);
            Info("刷写官方固件：关机满电插卡 → 只按住 回放键（▶）不放再拨电源开关开机 → 提示更新时按确认 → 等约 2 分钟（约 25% 弹“请关闭相机，然后重新打开”属正常，照做）→ 自动重启后版本显示 Ver. 1.5。");
            removeOfficialBtn = Secondary("我已完成刷写，删除卡根固件", 300);
            removeOfficialBtn.Enabled = false;
            removeOfficialBtn.Click += delegate { RemoveOfficial(); };
            AddRaw(removeOfficialBtn, 44, 8);

            finishState = Label("", T.FSmall, T.Text2);
            AddRaw(finishState, 60, 4);
        }

        public override void OnEnter()
        {
            syncModel = true;
            modelBox.SelectedIndex = S.JapanModel ? 1 : 0;
            syncModel = false;
            if (S.Preview)
            {
                PreviewSetMaster();
                PreviewSetOfficial();
                threeOnCard = false;
                threeRemoved = false;
                officialOnCard = false;
                officialDone = false;
                officialTarget = "";
                writeBtn.Enabled = true;
                writeState.ForeColor = T.Text2;
                writeState.Text = "预览模式：点第 2 步按钮可模拟写入（不会访问真实 SD 卡）。";
                finishState.ForeColor = T.Text2;
                finishState.Text = "";
                SyncButtons();
                return;
            }
            if (masterDir != "") masterPathLabel.Text = "母版文件夹：" + masterDir;
            if (officialPath != "") officialPathLabel.Text = "官方固件：" + officialPath;
            SyncButtons();
        }

        void PreviewSetMaster()
        {
            masterDir = Path.Combine(Fs.DocumentsNew, "NOVA-GX9 备份", "EEPROM母版-预览");
            masterPathLabel.Text = "备份文件夹：" + masterDir;
            masterOk = true;
            masterState.ForeColor = T.Success;
            masterState.Text = "✓ 原厂备份校验通过（预览模式：模拟）。";
        }

        void PreviewSetOfficial()
        {
            officialPath = Path.Combine("素材", "官方固件-v1.5-原厂", Consts.BootName);
            officialPathLabel.Text = "官方固件：" + officialPath;
            officialOk = true;
            officialOnCard = false;
            officialDone = false;
            officialTarget = "";
            officialState.ForeColor = T.Success;
            officialState.Text = "✓ 官方原厂 v1.5 固件校验通过（预览模式：模拟）。";
            SyncButtons();
        }

        void SyncButtons()
        {
            removeThreeBtn.Enabled = threeOnCard && !threeRemoved;
            copyOfficialBtn.Enabled = officialOk && !officialOnCard;
            removeOfficialBtn.Enabled = officialOnCard && !officialDone;
            UpdateNav();
        }

        public override bool CanNext
        {
            get { return threeRemoved && officialDone; }
        }

        public override string NextText
        {
            get { return (threeRemoved && officialDone) ? "完成并退出" : "请先完成恢复原厂"; }
        }

        // ------------------------------------------------------------ 第 1 步：原厂母版

        static List<string> FindMasterDirs()
        {
            List<string> list = new List<string>();
            try
            {
                string root = Fs.DocumentsNew;
                if (!Directory.Exists(root)) return list;
                foreach (string d in Directory.GetDirectories(root, "EEPROM母版-*"))
                {
                    if (File.Exists(Path.Combine(d, Consts.EepromFFile)) &&
                        File.Exists(Path.Combine(d, Consts.EepromAFile)) &&
                        File.Exists(Path.Combine(d, Consts.EepromUFile))) list.Add(d);
                }
                list.Sort(delegate (string a, string b)
                {
                    return Directory.GetLastWriteTimeUtc(b).CompareTo(Directory.GetLastWriteTimeUtc(a));
                });
            }
            catch { }
            return list;
        }

        bool ValidateMaster(string dir, out string msg)
        {
            msg = "";
            string f = Path.Combine(dir, Consts.EepromFFile);
            if (!File.Exists(f)) { msg = "缺少 GX9F.TXT。"; return false; }
            if (!File.Exists(Path.Combine(dir, Consts.EepromAFile)) || !File.Exists(Path.Combine(dir, Consts.EepromUFile)))
            {
                msg = "缺少 GX9A.TXT 或 GX9U.TXT（三个文件缺一不可）。";
                return false;
            }
            try
            {
                PolicyTool.VerifyResult v = PolicyTool.Verify(f);
                if (!v.Ok)
                {
                    msg = "文件检查没通过：" + (v.Lines.Count > 0 ? v.Lines[v.Lines.Count - 1] : "格式不对");
                    return false;
                }
                PolicyTool.LocateResult loc = PolicyTool.Locate(f);
                if (!loc.Found) { msg = "文件检查没通过：" + loc.Verdict; return false; }
                if (loc.PolicyByte != 0)
                {
                    msg = "这份备份不是原厂状态（是解锁版）。请选择最初导出的原厂备份。";
                    return false;
                }
                msg = "原厂备份校验通过。";
                return true;
            }
            catch (Exception ex)
            {
                msg = "校验失败：" + ex.Message;
                return false;
            }
        }

        void PickMaster()
        {
            if (S.Preview)
            {
                PreviewSetMaster();
                SyncButtons();
                return;
            }
            using (FolderBrowserDialog d = new FolderBrowserDialog())
            {
                d.Description = "选择存放原厂备份（GX9F/GX9A/GX9U.TXT）的文件夹";
                if (d.ShowDialog(this) != DialogResult.OK) return;
                SetMaster(d.SelectedPath, true);
            }
        }

        void AutoFindMaster()
        {
            if (S.Preview)
            {
                PreviewSetMaster();
                SyncButtons();
                return;
            }
            List<string> dirs = FindMasterDirs();
            if (dirs.Count == 0)
            {
                masterOk = false;
                masterDir = "";
                masterPathLabel.Text = "尚未选择备份文件夹。";
                masterState.ForeColor = T.Danger;
                masterState.Text = "在「" + Fs.DocumentsNew + "」下没有找到完整的原厂备份文件夹（需含 GX9F/GX9A/GX9U.TXT）。请点「选择备份文件夹…」手动选择。";
                SyncButtons();
                return;
            }
            foreach (string d in dirs)
            {
                string msg;
                if (ValidateMaster(d, out msg)) { SetMaster(d, false); return; }
            }
            SetMaster(dirs[0], false);
        }

        void SetMaster(string dir, bool showMessage)
        {
            masterDir = dir;
            masterPathLabel.Text = "备份文件夹：" + dir;
            string msg;
            masterOk = ValidateMaster(dir, out msg);
            masterState.ForeColor = masterOk ? T.Success : T.Danger;
            masterState.Text = (masterOk ? "✓ " : "✗ ") + msg;
            if (!masterOk && showMessage)
                MessageBox.Show(this, msg, "原厂备份校验", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            SyncButtons();
        }

        // ------------------------------------------------------------ 第 2 步：三件套写回

        void WriteThree()
        {
            if (S.Preview)
            {
                threeOnCard = true;
                threeRemoved = false;
                writeState.ForeColor = T.Success;
                writeState.Text = "✓ 已写入 SD 卡根并核对（预览模式：模拟结果，未写卡）";
                MessageBox.Show(this,
                    "预览模式：已模拟写入原厂三个文件。\r\n\r\n" +
                    "接下来在相机上的真实步骤（仅作说明）：\r\n" +
                    "关机插卡（转盘拨到 P）→ 三键开机进 service mode → 按 MENU/SET 打开服务菜单 → 扳手（设置）页最后一页 → ROM BACKUP → SDALL→DSC(FORCE) → 等完成 → 关机取卡。\r\n\r\n" +
                    "已模拟完成写回，可点「我已完成写回，删除卡上三个文件」。",
                    "下一步在相机上写回（预览）", MessageBoxButtons.OK, MessageBoxIcon.Information);
                SyncButtons();
                return;
            }
            if (!masterOk || masterDir == "")
            {
                MessageBox.Show(this, "请先在第 1 步选择原厂备份文件夹。", "缺少原厂备份",
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (S.Card == null)
            {
                MessageBox.Show(this, "没有选择 SD 卡。", "缺少 SD 卡", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            Cursor = Cursors.WaitCursor;
            writeBtn.Enabled = false;
            CardTx tx = null;
            try
            {
                tx = CardTx.Begin(S.CardRoot, "恢复原厂：写入原厂 EEPROM 三件套", false);
                string shaF = tx.WriteFile(Consts.EepromFFile, Path.Combine(masterDir, Consts.EepromFFile), null);
                string shaA = tx.WriteFile(Consts.EepromAFile, Path.Combine(masterDir, Consts.EepromAFile), null);
                string shaU = tx.WriteFile(Consts.EepromUFile, Path.Combine(masterDir, Consts.EepromUFile), null);
                tx.Commit();
                S.LastTxDir = tx.Dir;
                threeOnCard = true;
                threeRemoved = false;
                writeState.ForeColor = T.Success;
                writeState.Text = "✓ 已写入 SD 卡根并核对（自动备份：" + tx.Dir + "）";
                MessageBox.Show(this,
                    "已写入 SD 卡根。现在去相机写回：\r\n" +
                    "1) 关机插卡，转盘拨到 P；\r\n" +
                    "2) 按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机；松开后按 AF/AE LOCK + MENU/SET + 左方向键；\r\n" +
                    "3) 按 MENU/SET 打开服务菜单，翻到扳手（设置）页最后一页，选 ROM BACKUP；\r\n" +
                    "4) 选 SDALL→DSC(FORCE)，等完成（不要选 SDALL→DSC(ID CHECK)，它只校验、不写入）；\r\n" +
                    "5) 提示“请关闭相机，然后重新打开”属正常，照做；\r\n" +
                    "6) 关机取卡，插回电脑，点「我已完成写回，删除卡上三个文件」。",
                    "下一步在相机上写回", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            catch (Exception ex)
            {
                string rb = "";
                if (tx != null)
                {
                    List<string> errs = tx.Rollback();
                    rb = errs.Count == 0 ? "\r\n已自动回滚写入前的卡内容。" : "\r\n回滚存在问题：" + string.Join("；", errs.ToArray());
                }
                writeState.ForeColor = T.Danger;
                writeState.Text = "写入失败：" + ex.Message + rb;
                MessageBox.Show(this, "写入失败：" + ex.Message + rb, "错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                Cursor = Cursors.Default;
                writeBtn.Enabled = true;
                SyncButtons();
            }
        }

        void RemoveThree()
        {
            if (!threeOnCard || S.Card == null) return;
            if (S.Preview)
            {
                threeRemoved = true;
                removeThreeBtn.Enabled = false;
                writeState.ForeColor = T.Success;
                writeState.Text = "✓ 已删除卡上三个文件（电脑母版保留在 " + masterDir + "）（预览模式：模拟）";
                MessageBox.Show(this, "预览模式：已模拟删除卡上三个文件。继续第 3 步刷回官方 v1.5 固件。", "完成（预览）", MessageBoxButtons.OK, MessageBoxIcon.Information);
                SyncButtons();
                return;
            }
            if (MessageBox.Show(this,
                "请确认相机已完成 ROM BACKUP → SDALL→DSC(FORCE) 写回并已关机取卡（出现“请关闭相机，然后重新打开”属正常）。\r\n\r\n" +
                "现在删除卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT（电脑母版不受影响）。继续吗？",
                "确认删除卡上三个文件", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            CardTx tx = null;
            try
            {
                tx = CardTx.Begin(S.CardRoot, "恢复原厂：删除 EEPROM 三件套", false);
                foreach (string n in new string[] { Consts.EepromFFile, Consts.EepromAFile, Consts.EepromUFile }) tx.Delete(n);
                tx.Commit();
                S.LastTxDir = tx.Dir;
                threeRemoved = true;
                removeThreeBtn.Enabled = false;
                writeState.ForeColor = T.Success;
                writeState.Text = "✓ 已删除卡上三个文件（电脑母版保留在 " + masterDir + "）";
                MessageBox.Show(this, "卡上三个文件已删除。继续第 3 步：刷回官方 v1.5 固件。", "完成",
                    MessageBoxButtons.OK, MessageBoxIcon.Information);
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
            finally
            {
                SyncButtons();
            }
        }

        // ------------------------------------------------------------ 第 3 步：官方固件

        void AutoFindOfficial()
        {
            if (S.Preview)
            {
                PreviewSetOfficial();
                SyncButtons();
                return;
            }
            string p;
            string found = Locator.FindOfficialFirmware(out p);
            if (string.IsNullOrEmpty(found))
            {
                officialOk = false;
                officialPath = "";
                officialPathLabel.Text = "尚未找到官方固件。";
                officialState.ForeColor = T.Danger;
                officialState.Text = "没有在程序旁找到官方原厂 v1.5 固件。请从松下官网下载后点「选择官方固件文件…」。";
                SyncButtons();
                return;
            }
            SetOfficial(found, false);
        }

        void PickOfficial()
        {
            if (S.Preview)
            {
                PreviewSetOfficial();
                SyncButtons();
                return;
            }
            using (OpenFileDialog d = new OpenFileDialog())
            {
                d.Title = "选择松下官方原厂 v1.5 固件（非修改版）";
                d.Filter = "固件文件 (*.bin)|*.bin|所有文件 (*.*)|*.*";
                if (d.ShowDialog(this) != DialogResult.OK) return;
                SetOfficial(d.FileName, true);
            }
        }

        void SetOfficial(string path, bool showMessage)
        {
            officialPath = path;
            officialPathLabel.Text = "官方固件：" + path;
            string kind = Locator.Classify(path);
            if (kind == "official")
            {
                officialOk = true;
                officialState.ForeColor = T.Success;
                officialState.Text = "✓ 官方原厂 v1.5 固件校验通过。";
            }
            else
            {
                officialOk = false;
                officialState.ForeColor = T.Danger;
                if (kind == "boot")
                    officialState.Text = "✗ 这是修改版引导固件，不是官方固件；恢复原厂请选松下官方 v1.5 固件。";
                else
                    officialState.Text = "✗ 这个文件不是官方原厂 v1.5 固件。";
                if (showMessage)
                    MessageBox.Show(this, officialState.Text, "官方固件校验", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
            SyncButtons();
        }

        void RenameOfficialForModel()
        {
            if (!officialOnCard || officialDone || S.Card == null) return;
            string oldTarget = string.IsNullOrEmpty(officialTarget) ? Consts.BootNameFor(!S.JapanModel) : officialTarget;
            string newTarget = Consts.BootNameFor(S.JapanModel);
            if (string.Equals(oldTarget, newTarget, StringComparison.OrdinalIgnoreCase)) return;
            try
            {
                string txDir = CardOps.RenameBootFile(S.CardRoot, oldTarget, newTarget);
                officialTarget = newTarget;
                officialState.ForeColor = T.Success;
                officialState.Text = "✓ 官方固件已按相机机型自动改名：" + oldTarget + " → " + newTarget +
                    "（已核对；自动备份：" + txDir + "）";
            }
            catch (Exception ex)
            {
                officialState.ForeColor = T.Danger;
                officialState.Text = "按机型自动改名失败：" + ex.Message;
            }
            SyncButtons();
        }

        void CopyOfficial()
        {
            if (S.Preview)
            {
                officialOnCard = true;
                officialState.ForeColor = T.Success;
                officialState.Text = "✓ 官方固件已写入卡根：" + Consts.BootNameFor(S.JapanModel) + "（预览模式：模拟，未写卡）";
                MessageBox.Show(this,
                    "预览模式：已模拟把官方 v1.5 固件写入卡根。\r\n\r\n" +
                    "相机上实际步骤说明：关机满电插卡 → 只按住回放键（▶）开机 → 提示更新时确认 → 约 2 分钟（约 25% 弹“请关闭相机，然后重新打开”属正常）→ 自动重启。\r\n\r\n" +
                    "已模拟完成刷写，可点「我已完成刷写，删除卡根固件」。",
                    "下一步在相机上刷回（预览）", MessageBoxButtons.OK, MessageBoxIcon.Information);
                SyncButtons();
                return;
            }
            if (!officialOk || officialPath == "")
            {
                MessageBox.Show(this, "请先在第 3 步找到官方原厂 v1.5 固件。", "缺少官方固件",
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (S.Card == null) return;
            Cursor = Cursors.WaitCursor;
            copyOfficialBtn.Enabled = false;
            CardTx tx = null;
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
                if (Locator.Classify(officialPath) != "official")
                    throw new ToolException("官方固件校验未通过，已停止。");
                tx = CardTx.Begin(S.CardRoot, "恢复原厂：写入官方 v1.5 固件", false);
                tx.WriteFile(target, officialPath, null);
                tx.Commit();
                S.LastTxDir = tx.Dir;
                officialOnCard = true;
                officialTarget = target;
                officialState.ForeColor = T.Success;
                officialState.Text = "✓ 官方固件已写入卡根：" + target + "（已核对；自动备份：" + tx.Dir + "）";
                MessageBox.Show(this,
                    "已写入卡根（" + target + "）。现在在相机上刷回：\r\n" +
                    "1) 关机（电池满电），插回 SD 卡；\r\n" +
                    "2) 只按住 回放键（▶）不放，再拨电源开关开机（不要用工程菜单的按键组合）；\r\n" +
                    "3) 提示更新时按确认；\r\n" +
                    "4) 等约 2 分钟；若约 25% 弹“请关闭相机，然后重新打开”，属正常，照做；\r\n" +
                    "5) 全程不要断电、关机、拔卡或按键。重启后「版本显示」应为 Ver. 1.5；\r\n" +
                    "6) 关机取卡，插回电脑，点「我已完成刷写，删除卡根固件」。",
                    "下一步在相机上刷回官方固件", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            catch (Exception ex)
            {
                string rb = "";
                if (tx != null)
                {
                    List<string> errs = tx.Rollback();
                    rb = errs.Count == 0 ? "\r\n已自动回滚。" : "\r\n回滚存在问题：" + string.Join("；", errs.ToArray());
                }
                officialState.ForeColor = T.Danger;
                officialState.Text = "复制失败：" + ex.Message + rb;
                MessageBox.Show(this, "复制失败：" + ex.Message + rb, "错误", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                Cursor = Cursors.Default;
                SyncButtons();
            }
        }

        void RemoveOfficial()
        {
            if (!officialOnCard || S.Card == null) return;
            string removeTarget = string.IsNullOrEmpty(officialTarget) ? Consts.BootNameFor(S.JapanModel) : officialTarget;
            if (S.Preview)
            {
                officialDone = true;
                removeOfficialBtn.Enabled = false;
                officialState.ForeColor = T.Success;
                officialState.Text = "✓ 已删除卡根 " + Consts.BootNameFor(S.JapanModel) + "（预览模式：模拟）";
                finishState.ForeColor = T.Success;
                finishState.Text = "✓ 恢复原厂完成。请拔掉 SD 卡重新开机，确认「设置 → 版本显示」为 Ver. 1.5。（预览模式：以上为模拟结果）";
                MessageBox.Show(this, "预览模式：已模拟完成恢复原厂。", "完成（预览）", MessageBoxButtons.OK, MessageBoxIcon.Information);
                SyncButtons();
                return;
            }
            string target = removeTarget;
            if (MessageBox.Show(this,
                "请确认相机已完成刷写并自动重启（「版本显示」应为 Ver. 1.5），并已关机取卡。\r\n\r\n" +
                "现在删除卡根 " + target + "，避免下次开机重复触发更新。继续吗？",
                "确认刷写完成", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            CardTx tx = null;
            try
            {
                tx = CardTx.Begin(S.CardRoot, "恢复原厂：删除官方固件", false);
                tx.Delete(target);
                tx.Commit();
                S.LastTxDir = tx.Dir;
                officialDone = true;
                removeOfficialBtn.Enabled = false;
                officialState.ForeColor = T.Success;
                officialState.Text = "✓ 已删除卡根 " + target + "（自动备份：" + tx.Dir + "）";
                finishState.ForeColor = T.Success;
                finishState.Text = "✓ 恢复原厂完成。请拔掉 SD 卡重新开机，确认「设置 → 版本显示」为 Ver. 1.5。卡上残留的 GX9LDR.BIN / NOVAUI.BIN 已不会被加载，可手动删除。";
                MessageBox.Show(this, "恢复原厂完成。", "完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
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
            finally
            {
                SyncButtons();
            }
        }
    }
}
