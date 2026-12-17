using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace NovaGx9
{
    static class SelfTest
    {
        static List<string> log = new List<string>();
        static int fails;

        static void Check(string name, bool ok, string detail)
        {
            string line = (ok ? "[PASS] " : "[FAIL] ") + name + (string.IsNullOrEmpty(detail) ? "" : "  " + detail);
            log.Add(line);
            if (!ok) fails++;
            Console.WriteLine(line);
        }

        public static int Run(string[] args)
        {
            string outDir = args.Length > 1 ? args[1] : Path.Combine(Fs.WorkDir, "selftest");
            try
            {
                Fs.EnsureDir(outDir);
                Console.WriteLine("NOVA GX9 assistant self-test -> " + outDir);

                Check("embedded GX9LDR.BIN", Assets.Has(Assets.ResLdr) &&
                    Fs.EqualsHash(Fs.Sha256Bytes(Assets.Get(Assets.ResLdr)), Consts.LdrSha) &&
                    Assets.Get(Assets.ResLdr).Length == Consts.LdrSize, "");
                Check("embedded NOVAUI.BIN", Assets.Has(Assets.ResUi) &&
                    Fs.EqualsHash(Fs.Sha256Bytes(Assets.Get(Assets.ResUi)), Consts.UiSha) &&
                    Assets.Get(Assets.ResUi).Length == Consts.UiSize, "");
                Check("model boot filenames",
                    Consts.BootNameFor(false) == "GX9__V15.bin" &&
                    Consts.BootNameFor(true) == "GX7M3V15.bin" &&
                    Consts.IsBootFilename("GX9__V15.bin") &&
                    Consts.IsBootFilename("GX7M3V15.bin") &&
                    !Consts.IsBootFilename("GX9__V16.bin") &&
                    !Consts.IsBootFilename("GX9LDR.BIN"), "");
                Check("embedded policy script", Assets.Has(Assets.ResPolicy) && Assets.Get(Assets.ResPolicy).Length == 15743, "");
                Check("embedded bake script", Assets.Has(Assets.ResBake) && Assets.Get(Assets.ResBake).Length == 15388, "");
                Check("embedded usage text", Assets.Has(Assets.ResHelp), "");

                string extracted = Assets.EnsurePayloadExtracted();
                Check("extract payload", File.Exists(Path.Combine(extracted, Consts.LdrName)) &&
                    File.Exists(Path.Combine(extracted, Consts.UiName)), extracted);

                // ---- policy tool ----
                string fixPath = Path.Combine(outDir, "GX9F.TXT");
                File.WriteAllBytes(fixPath, PolicyTool.BuildSyntheticFixDump());
                PolicyTool.VerifyResult v = PolicyTool.Verify(fixPath);
                Check("policy verify synthetic", v.Ok, v.Lines.Count > 0 ? v.Lines[v.Lines.Count - 1] : "");
                PolicyTool.LocateResult loc = PolicyTool.Locate(fixPath);
                Check("policy locate", loc.Found && loc.WordIndex == 0xc00d && loc.PolicyByte == 0,
                    loc.Found ? ("word 0x" + loc.WordIndex.ToString("x") + " byte 0x" + loc.PolicyByte.ToString("x2")) : loc.Verdict);

                string unlocked = Path.Combine(outDir, "GX9F_unlocked.TXT");
                PolicyTool.EmitResult er = PolicyTool.EmitEdited(fixPath, unlocked);
                PolicyTool.LocateResult loc2 = PolicyTool.Locate(unlocked);
                Check("policy emit", loc2.Found && loc2.PolicyByte == 1, "changed bytes " + er.ChangedBytes);
                Check("policy byte diff count", er.ChangedBytes == 1, er.ChangedBytes + " byte(s)");
                Check("policy length preserved", new FileInfo(fixPath).Length == new FileInfo(unlocked).Length, "");

                // ---- LUT baker ----
                string cubePath = Path.Combine(outDir, "test-pattern.cube");
                WriteTestCube(cubePath, 5);
                LutBaker.Cube cube = LutBaker.ReadCube(cubePath);
                Check("cube parse", cube.Size == 5 && cube.Rows.Count == 125, "size " + cube.Size);
                byte[] blob = LutBaker.MakeS5L(cube, "Test Pattern", 17, cube.PhotoStyle);
                string s5lPath = Path.Combine(outDir, "test.S5L");
                File.WriteAllBytes(s5lPath, blob);
                Check("S5L size", blob.Length == Consts.S5L17Size, blob.Length + " B");
                LutBaker.InspectResult info = LutBaker.Inspect(s5lPath);
                Check("S5L inspect", info.Ok, info.Text);
                byte[] again = LutBaker.MakeS5L(LutBaker.ReadCube(cubePath), "Test Pattern", 17, 0);
                Check("S5L deterministic", Fs.EqualsHash(Fs.Sha256Bytes(blob), Fs.Sha256Bytes(again)), Fs.ShortHash(Fs.Sha256Bytes(blob)));

                // ---- card operations on a fake card root ----
                string card = Path.Combine(outDir, "fake-sd");
                if (Directory.Exists(card)) Directory.Delete(card, true);
                Fs.EnsureDir(card);
                File.WriteAllText(Path.Combine(card, "GX9LDR.BIN"), "old-ldr");
                File.WriteAllText(Path.Combine(card, "NOVAUI.BIN"), "old-ui");
                File.WriteAllText(Path.Combine(card, "NOVAUI.CFG"), "legacy");
                string backupDir = Path.Combine(outDir, "backup");
                List<string> manifest;
                List<string> copied = CardOps.Backup(card, backupDir, true, out manifest);
                Check("card backup", copied.Count == 2 && File.Exists(Path.Combine(backupDir, "GX9LDR.BIN")), copied.Count + " item(s)");
                List<string> removed = CardOps.CleanLegacy(card);
                Check("card cleanup", removed.Count == 1 && !File.Exists(Path.Combine(card, "NOVAUI.CFG")), string.Join(",", removed.ToArray()));
                List<WrittenFile> written = CardOps.WriteRuntime(card);
                Check("runtime write", written.Count == 2 &&
                    Fs.EqualsHash(written[0].Sha, Consts.LdrSha) && Fs.EqualsHash(written[1].Sha, Consts.UiSha),
                    Fs.ShortHash(written[0].Sha) + " / " + Fs.ShortHash(written[1].Sha));
                CardOps.WriteS5L(card, 3, blob);
                string lutPath = Path.Combine(card, "LUTS", "3.S5L");
                Check("LUT write", File.Exists(lutPath) && new FileInfo(lutPath).Length == Consts.S5L17Size, "");
                CardOps.WriteLutManifest(card);
                Check("LUT manifest", File.ReadAllText(Path.Combine(card, "LUTS", "S5L.TXT")).Contains("3.S5L"), "");
                Check("occupied slots", CardOps.OccupiedSlots(card).Contains(3), "");

                // ---- read-only guard + transaction backup / rollback / restore ----
                string guardErr;
                bool guardOk = CardGuard.CanWrite(card, out guardErr);
                Check("read-only card guard (fixed dir rejected, no probe file)",
                    !guardOk && !File.Exists(Path.Combine(card, "NOVA_WRITE_TEST.TMP")), guardErr);

                CardTx.TxRootOverride = Path.Combine(outDir, "tx-backups");
                try
                {
                    File.WriteAllText(Path.Combine(card, "GX9LDR.BIN"), "before-tx");
                    File.WriteAllText(Path.Combine(card, "NOVAUI.CFG"), "legacy-before-tx");
                    string skip = Path.Combine(card, "LUTS", "9.S5L");
                    if (File.Exists(skip)) File.Delete(skip);
                    CardTx tx = CardTx.Begin(card, "selftest 写卡事务", true);
                    tx.WriteBytes("GX9LDR.BIN", Encoding.UTF8.GetBytes("tx-new-ldr"));
                    tx.WriteBytes("LUTS/9.S5L", blob);
                    tx.Delete("NOVAUI.CFG");
                    tx.Commit();
                    Check("tx write + commit",
                        File.ReadAllText(Path.Combine(card, "GX9LDR.BIN")) == "tx-new-ldr" &&
                        File.Exists(skip) && !File.Exists(Path.Combine(card, "NOVAUI.CFG")) &&
                        Directory.Exists(tx.Dir), tx.Dir);

                    CardTx tx2 = CardTx.Begin(card, "selftest 回滚", true);
                    tx2.WriteBytes("GX9LDR.BIN", Encoding.UTF8.GetBytes("will-rollback"));
                    tx2.WriteBytes("LUTS/10.S5L", blob);
                    List<string> rbErr = tx2.Rollback();
                    Check("tx rollback restores old bytes",
                        rbErr.Count == 0 &&
                        File.ReadAllText(Path.Combine(card, "GX9LDR.BIN")) == "tx-new-ldr" &&
                        !File.Exists(Path.Combine(card, "LUTS", "10.S5L")),
                        rbErr.Count == 0 ? "ok" : string.Join(";", rbErr.ToArray()));

                    string restoreMsg;
                    bool restored = CardTx.Restore(tx.Dir, card, out restoreMsg);
                    Check("restore to pre-tx state",
                        restored &&
                        File.ReadAllText(Path.Combine(card, "GX9LDR.BIN")) == "before-tx" &&
                        File.ReadAllText(Path.Combine(card, "NOVAUI.CFG")) == "legacy-before-tx" &&
                        !File.Exists(skip), restoreMsg);

                    Check("whitelist rejects unknown paths",
                        !CardTx.IsWhitelisted("..\\evil.txt") &&
                        !CardTx.IsWhitelisted("GX9CFG.TXT") &&
                        CardTx.IsWhitelisted("LUTS/64.S5L") &&
                        CardTx.IsWhitelisted("GX9LDR.BIN"), "");
                    Check("JP boot filenames whitelisted",
                        CardTx.IsWhitelisted("GX9__V15.bin") &&
                        CardTx.IsWhitelisted("GX7M3V15.bin") &&
                        !CardTx.IsWhitelisted("GX9__V16.bin"), "");
                    CardTx jpTx = CardTx.Begin(card, "selftest JP 引导固件写入", true);
                    jpTx.WriteBytes("GX7M3V15.bin", new byte[] { (byte)'G', (byte)'X', (byte)'L', (byte)'D' });
                    jpTx.Commit();
                    Check("JP boot firmware write target",
                        File.Exists(Path.Combine(card, "GX7M3V15.bin")) &&
                        File.ReadAllText(Path.Combine(card, "GX9LDR.BIN")) == "before-tx", "");
                    Check("payload fallback is embedded when no update installed",
                        Payload.GetLdrInfo().Data != null &&
                        Payload.GetLdrInfo().Source.Length > 0, Payload.GetLdrInfo().Source);
                }
                finally
                {
                    CardTx.TxRootOverride = "";
                }

                // ---- integrated LUT naming / style rules ----
                string cube2 = Path.Combine(outDir, "naming-test.cube");
                File.Copy(cubePath, cube2, true);
                string rawCube = File.ReadAllText(cube2, Encoding.UTF8);
                rawCube = rawCube.Replace("Test Pattern", "Warm (STD)");
                File.WriteAllText(cube2, rawCube, new UTF8Encoding(false));
                LutTitlePlan meta = LutNaming.ReadCubeMeta(cube2);
                Check("LUT name/style meta", meta.DefaultTitle == "Warm (STD)" && meta.AutoStyle == LutBaker.StyleFromToken("STD"),
                    meta.DefaultTitle + " style=" + meta.AutoStyle);
                Dictionary<string, string> noOverrides = new Dictionary<string, string>();
                Dictionary<string, string> clearStyle = new Dictionary<string, string>();
                clearStyle[LutNaming.Key(cube2)] = "NONE";
                List<LutTitlePlan> clearPlans = LutNaming.BuildPlans(new List<string>(new string[] { cube2 }), noOverrides, clearStyle);
                Check("LUT style none clears title suffix", clearPlans[0].Title == "Warm" && clearPlans[0].StyleCode == 0,
                    clearPlans[0].Title + " style=" + clearPlans[0].StyleCode);
                string cube3 = Path.Combine(outDir, "naming-test2.cube");
                File.Copy(cube2, cube3, true);
                Dictionary<string, string> dupTitles = new Dictionary<string, string>();
                dupTitles[LutNaming.Key(cube2)] = "SameName";
                dupTitles[LutNaming.Key(cube3)] = "SameName";
                List<LutTitlePlan> dupPlans = LutNaming.BuildPlans(new List<string>(new string[] { cube2, cube3 }), dupTitles, noOverrides);
                Check("LUT duplicate titles get -2", dupPlans[0].Title == "SameName" && dupPlans[1].Title == "SameName-2",
                    dupPlans[0].Title + " / " + dupPlans[1].Title);
                string longTitle = "很长的中文机内名称测试超过二十三个字节";
                Dictionary<string, string> longTitles = new Dictionary<string, string>();
                longTitles[LutNaming.Key(cube2)] = longTitle;
                List<LutTitlePlan> longPlans = LutNaming.BuildPlans(new List<string>(new string[] { cube2 }), longTitles, noOverrides);
                Check("LUT title truncates to 23 UTF-8 bytes",
                    Encoding.UTF8.GetByteCount(longPlans[0].Title) <= 23 && longPlans[0].Title.Length > 0,
                    longPlans[0].Title + " bytes=" + Encoding.UTF8.GetByteCount(longPlans[0].Title));

                // ---- firmware classification (only when a payload is present) ----
                string note;
                string boot = Locator.FindBootFirmware(out note);
                if (boot != "")
                {
                    Check("boot firmware found", Locator.Classify(boot) == "boot", Fs.ShortPath(boot));
                }
                else
                {
                    log.Add("[INFO] boot firmware not next to exe: " + note);
                    Console.WriteLine("[INFO] boot firmware not next to exe: " + note);
                }

                log.Add("");
                log.Add(fails == 0 ? "ALL CHECKS PASSED" : ("FAILED CHECKS: " + fails));
                File.WriteAllText(Path.Combine(outDir, "selftest.log"), string.Join("\r\n", log.ToArray()) + "\r\n", new UTF8Encoding(false));
                Console.WriteLine(fails == 0 ? "ALL CHECKS PASSED" : ("FAILED CHECKS: " + fails));
                return fails == 0 ? 0 : 1;
            }
            catch (Exception ex)
            {
                Console.WriteLine("SELFTEST EXCEPTION: " + ex);
                try
                {
                    File.WriteAllText(Path.Combine(outDir, "selftest-exception.txt"), ex.ToString());
                }
                catch { }
                return 2;
            }
        }

        static void WriteTestCube(string path, int n)
        {
            StringBuilder sb = new StringBuilder();
            sb.AppendLine("TITLE \"Test Pattern\"");
            sb.AppendLine("# comment line");
            sb.AppendLine("LUT_3D_SIZE " + n);
            sb.AppendLine("DOMAIN_MIN 0.0 0.0 0.0");
            sb.AppendLine("DOMAIN_MAX 1.0 1.0 1.0");
            for (int b = 0; b < n; b++)
            {
                for (int g = 0; g < n; g++)
                {
                    for (int r = 0; r < n; r++)
                    {
                        double rf = r / (double)(n - 1);
                        double gf = g / (double)(n - 1);
                        double bf = b / (double)(n - 1);
                        // non-linear so interpolation is exercised
                        sb.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture,
                            "{0:F6} {1:F6} {2:F6}",
                            Math.Min(1.0, rf * 1.08), Math.Min(1.0, gf * gf * 1.05), Math.Min(1.0, Math.Sqrt(bf) * 0.97)));
                    }
                }
            }
            File.WriteAllText(path, sb.ToString(), new UTF8Encoding(false));
        }
    }

    static class UiTest
    {
        public static int Run(string[] args)
        {
            string outDir = args.Length > 1 ? args[1] : Path.Combine(Fs.WorkDir, "uitest");
            Fs.EnsureDir(outDir);
            Application.ThreadException += delegate (object s, ThreadExceptionEventArgs e)
            {
                LogException(outDir, "ThreadException", e.Exception);
            };
            AppDomain.CurrentDomain.UnhandledException += delegate (object s, UnhandledExceptionEventArgs e)
            {
                LogException(outDir, "UnhandledException", e.ExceptionObject as Exception);
            };
            string boot = "";
            try
            {
                string note;
                boot = Locator.FindBootFirmware(out note);
            }
            catch { }

            try
            {
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Shoot(InstallMode.Upgrade, outDir, "upgrade", boot);
                Shoot(InstallMode.FirstInstall, outDir, "first", boot);
                Console.WriteLine("UI TEST DONE -> " + outDir);
                return 0;
            }
            catch (Exception ex)
            {
                Console.WriteLine("UI TEST FAILED: " + ex);
                LogException(outDir, "UiTest", ex);
                return 1;
            }
        }

        static void LogException(string dir, string tag, Exception ex)
        {
            try
            {
                Fs.EnsureDir(dir);
                File.WriteAllText(Path.Combine(dir, "uitest-exception-" + tag + ".txt"),
                    tag + "\r\n" + (ex == null ? "(null)" : ex.ToString()), new UTF8Encoding(false));
            }
            catch { }
        }

        static string DumpBounds(Control parent)
        {
            StringBuilder sb = new StringBuilder();
            foreach (Control c in parent.Controls)
            {
                sb.Append(c.GetType().Name).Append("[").Append(c.Bounds).Append("] ");
            }
            return sb.ToString();
        }

        static void Shoot(InstallMode mode, string outDir, string prefix, string boot)
        {
            using (MainForm f = new MainForm())
            {
                CardInfo card = new CardInfo();
                card.Root = "D:\\";
                card.Letter = "D:";
                card.Label = "LUMIX";
                card.Format = "exFAT";
                card.Total = 64L * 1024 * 1024 * 1024;
                card.Free = 30L * 1024 * 1024 * 1024;
                card.Removable = true;
                f.PrepareForTest(mode, card, boot);
                f.Show();
                Application.DoEvents();
                Thread.Sleep(250);
                try
                {
                    File.AppendAllText(Path.Combine(outDir, "layout.txt"),
                        prefix + " ClientSize=" + f.ClientSize + " Size=" + f.Size +
                        " Controls=" + DumpBounds(f) + "\r\n", new UTF8Encoding(false));
                }
                catch { }
                try
                {
                    f.Header.ToolsButton.ForceHover(true);
                    f.Header.HelpButton.ForceHover(true);
                    for (int k = 0; k < 5; k++)
                    {
                        f.Header.ToolsButton.Invalidate();
                        f.Header.HelpButton.Invalidate();
                        Application.DoEvents();
                        Thread.Sleep(40);
                    }
                    using (Bitmap bmp = new Bitmap(f.Width, f.Height))
                    {
                        f.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                        bmp.Save(Path.Combine(outDir, prefix + "-hover.png"), ImageFormat.Png);
                    }
                    f.Header.ToolsButton.ForceHover(false);
                    f.Header.HelpButton.ForceHover(false);
                    Application.DoEvents();
                }
                catch { }
                for (int i = 0; i < f.StepCount; i++)
                {
                    try
                    {
                        f.S.Card = card;
                        f.Go(i);
                        Application.DoEvents();
                        Thread.Sleep(220);
                        if (i == 0)
                        {
                            File.AppendAllText(Path.Combine(outDir, "layout-detail.txt"),
                                prefix + " normal:\r\n" + f.DumpCurrentPage(), new UTF8Encoding(false));
                        }
                        using (Bitmap bmp = new Bitmap(f.Width, f.Height))
                        {
                            f.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                            bmp.Save(Path.Combine(outDir, prefix + "-" + i + ".png"), ImageFormat.Png);
                        }
                    }
                    catch (Exception ex)
                    {
                        LogException(outDir, prefix + "-step-" + i, ex);
                        throw;
                    }
                }
                try
                {
                    using (ToolsDialog td = new ToolsDialog(f))
                    {
                        td.Show();
                        Application.DoEvents();
                        Thread.Sleep(300);
                        using (Bitmap bmp = new Bitmap(td.Width, td.Height))
                        {
                            td.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                            bmp.Save(Path.Combine(outDir, prefix + "-tools.png"), ImageFormat.Png);
                        }
                        td.Close();
                    }
                }
                catch (Exception ex)
                {
                    LogException(outDir, prefix + "-tools", ex);
                }
                try
                {
                    using (LutBatchForm lf = new LutBatchForm())
                    {
                        lf.Show();
                        Application.DoEvents();
                        Thread.Sleep(250);
                        using (Bitmap bmp = new Bitmap(lf.Width, lf.Height))
                        {
                            lf.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                            bmp.Save(Path.Combine(outDir, prefix + "-luttool.png"), ImageFormat.Png);
                        }
                        lf.Close();
                    }
                }
                catch (Exception ex)
                {
                    LogException(outDir, prefix + "-luttool", ex);
                }
                f.Close();
            }

            // tall capture of the start page so the consent block is visible in review
            if (mode == InstallMode.Upgrade)
            {
                using (MainForm f2 = new MainForm())
                {
                    CardInfo card = new CardInfo();
                    card.Root = "D:\\"; card.Letter = "D:"; card.Label = "LUMIX"; card.Format = "exFAT";
                    card.Total = 64L * 1024 * 1024 * 1024; card.Free = 30L * 1024 * 1024 * 1024;
                    f2.ClientSize = new Size(1120, 940);
                    f2.PrepareForTest(mode, card, boot);
                    f2.Show();
                    Application.DoEvents();
                    Thread.Sleep(300);
                    f2.Go(0);
                    Application.DoEvents();
                    Thread.Sleep(250);
                    using (Bitmap bmp = new Bitmap(f2.Width, f2.Height))
                    {
                        f2.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                        bmp.Save(Path.Combine(outDir, prefix + "-start-tall.png"), ImageFormat.Png);
                    }
                    File.AppendAllText(Path.Combine(outDir, "layout-detail.txt"),
                        prefix + " tall:\r\n" + f2.DumpCurrentPage(), new UTF8Encoding(false));
                    f2.ScrollCurrentToBottom();
                    Application.DoEvents();
                    Thread.Sleep(200);
                    using (Bitmap bmp = new Bitmap(f2.Width, f2.Height))
                    {
                        f2.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                        bmp.Save(Path.Combine(outDir, prefix + "-start-bottom.png"), ImageFormat.Png);
                    }
                    f2.Close();
                }
            }
        }
    }
}
