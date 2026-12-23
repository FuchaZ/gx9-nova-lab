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
                Check("boot download target", BootDownload.TargetPath.EndsWith(Path.Combine("素材", "引导固件-修改版", Consts.BootName), StringComparison.OrdinalIgnoreCase) &&
                    BootDownload.DirectUrl.EndsWith("/v0.1.0/GX9__V15.bin", StringComparison.Ordinal), BootDownload.TargetPath);
                Check("embedded policy script", Assets.Has(Assets.ResPolicy) && Assets.Get(Assets.ResPolicy).Length == 15743, "");
                Check("embedded usage text", Assets.Has(Assets.ResHelp), "");
                string liteHelp = Assets.Has(Assets.ResHelpLite) ? Encoding.UTF8.GetString(Assets.Get(Assets.ResHelpLite)) : "";
                string maxHelp = Assets.Has(Assets.ResHelpMax) ? Encoding.UTF8.GetString(Assets.Get(Assets.ResHelpMax)) : "";
                Check("route-specific usage texts",
                    liteHelp.Contains("NOVA Lite") && liteHelp.Contains("LUT 浮窗 v2") &&
                    maxHelp.Contains("NOVA Max") && maxHelp.Contains("NOVALUTS.BIN") &&
                    liteHelp.IndexOf("固件版本：NOVA GX9 v15.4", StringComparison.Ordinal) >= 0 &&
                    maxHelp.IndexOf("固件版本：NOVA GX9 v15.4", StringComparison.Ordinal) >= 0,
                    "lite " + liteHelp.Length + " chars / max " + maxHelp.Length + " chars");
                List<ReleaseNoteEntry> releaseNotes = ReleaseNotes.All();
                string versions = "";
                bool notesOk = releaseNotes.Count >= 6;
                string[] needVersions = new string[] { "v12.0", "v14.1", "v15.0", "v15.2", "v15.3", "v15.4" };
                foreach (ReleaseNoteEntry rn in releaseNotes)
                {
                    if (versions != "") versions += " ";
                    versions += rn.Version;
                    if (string.IsNullOrEmpty(rn.Body) || rn.Body.Length < 20) notesOk = false;
                }
                foreach (string need in needVersions)
                {
                    bool found = false;
                    foreach (ReleaseNoteEntry rn in releaseNotes)
                        if (rn.Version == need) found = true;
                    if (!found) notesOk = false;
                }
                Check("embedded changelog versions", notesOk, versions);
                RouteSpec rl = RouteSpec.For(NovaRoute.Lite);
                RouteSpec rm = RouteSpec.For(NovaRoute.Max);
                Check("route specs (lite/max)",
                    rl.Files.Length == 2 && rm.Files.Length == 3 &&
                    rl.LutLimit == 96 && rm.LutLimit == 24 &&
                    rl.FindFile(Consts.LdrName) != null && rl.FindFile(Consts.UiName) != null &&
                    rm.FindFile(Consts.LdrName) != null && rm.FindFile(Consts.UiName) != null && rm.FindFile(Consts.LutsName) != null &&
                    RouteSpec.MaxDownloadUrl(Consts.LutsName).EndsWith("/" + RouteSpec.MaxTag + "/" + Consts.LutsName),
                    "lite 2 files / 96 LUT, max 3 files / 24 LUT");
                Check("route lite payload matches embedded",
                    Fs.EqualsHash(Fs.Sha256Bytes(Assets.Get(Assets.ResLdr)), rl.FindFile(Consts.LdrName).Sha) &&
                    Fs.EqualsHash(Fs.Sha256Bytes(Assets.Get(Assets.ResUi)), rl.FindFile(Consts.UiName).Sha) &&
                    Assets.Get(Assets.ResLdr).Length == rl.FindFile(Consts.LdrName).Size &&
                    Assets.Get(Assets.ResUi).Length == rl.FindFile(Consts.UiName).Size, "");
                Check("route hash recognition",
                    RouteSpec.DescribeHash(RouteSpec.MaxLdrSha).Contains("NOVA Max") &&
                    RouteSpec.DescribeHash(RouteSpec.MaxLutsSha).Contains("NOVALUTS.BIN") &&
                    RouteSpec.DescribeHash(Consts.LdrSha).Contains("NOVA Lite") &&
                    RouteSpec.DescribeHash(new string('0', 64)) == "", "");
                int[] parsedVer;
                string vErr;
                Check("dynamic payload version + structure rules",
                    PayloadRules.TryParseVersion("gx9-nova-v15.4", out parsedVer) &&
                    parsedVer[0] == 15 && parsedVer[1] == 4 &&
                    !PayloadRules.TryParseVersion("v1.5", out parsedVer) &&
                    PayloadRules.ValidateFile(Consts.LdrName, Assets.Get(Assets.ResLdr), out vErr) &&
                    PayloadRules.ValidateFile(Consts.UiName, Assets.Get(Assets.ResUi), out vErr) &&
                    PayloadRules.DefaultLutLimit(NovaRoute.Lite, new int[] { 15, 4 }) == 96 &&
                    PayloadRules.DefaultLutLimit(NovaRoute.Max, new int[] { 15, 4 }) == 24, "");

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

                // ---- .cube direct LUT (v15.2 firmware reads LUTS\*.cube / *.CUB) ----
                string cubePath = Path.Combine(outDir, "test-pattern.cube");
                WriteTestCube(cubePath, 5);
                CubeInfo cube = CubeFile.Read(cubePath);
                Check("cube parse", cube.Size == 5 && cube.Rows == 125 && cube.Title == "Test Pattern",
                    "size " + cube.Size + " title=" + cube.Title);
                byte[] titled = CubeFile.WithTitle(File.ReadAllBytes(cubePath), "My Warm Look");
                string titledPath = Path.Combine(outDir, "test-titled.cube");
                File.WriteAllBytes(titledPath, titled);
                CubeInfo titledInfo = CubeFile.Read(titledPath);
                Check("cube title replace", titledInfo.Title == "My Warm Look" && titledInfo.Size == 5 && titledInfo.Rows == 125,
                    titledInfo.Title);
                string titledText = Encoding.UTF8.GetString(titled);
                int titleCount = 0;
                for (int ti = titledText.IndexOf("TITLE \"", StringComparison.Ordinal); ti >= 0; ti = titledText.IndexOf("TITLE \"", ti + 1, StringComparison.Ordinal))
                    titleCount++;
                Check("cube title line is unique", titleCount == 1, titleCount + " line(s)");
                string noTitlePath = Path.Combine(outDir, "no-title.cube");
                string noTitleText = Encoding.UTF8.GetString(File.ReadAllBytes(cubePath))
                    .Replace("TITLE \"Test Pattern\"\r\n", "").Replace("TITLE \"Test Pattern\"\n", "");
                File.WriteAllText(noTitlePath, noTitleText, new UTF8Encoding(false));
                byte[] inserted = CubeFile.WithTitle(File.ReadAllBytes(noTitlePath), "Inserted");
                string insertedPath = Path.Combine(outDir, "inserted.cube");
                File.WriteAllBytes(insertedPath, inserted);
                Check("cube title insert", CubeFile.Read(insertedPath).Title == "Inserted", "");
                Check("cube title insert keeps data bytes",
                    inserted.Length == File.ReadAllBytes(noTitlePath).Length + "TITLE \"Inserted\"\n".Length,
                    inserted.Length + " B");
                string longName = "很长的中文机内名称测试超过二十五个字节";
                string expectedTitle = CubeFile.ExpectedTitle(longName);
                Check("cube title truncates to 25 UTF-8 bytes",
                    Encoding.UTF8.GetByteCount(expectedTitle) <= CubeFile.TitleMaxBytes && expectedTitle.Length > 0,
                    expectedTitle + " bytes=" + Encoding.UTF8.GetByteCount(expectedTitle));
                Check("cube card filename rules",
                    CubeFile.IsValidCardName("1.cube") && CubeFile.IsValidCardName("Kodak 2383.CUB") &&
                    CubeFile.IsValidCardName("1.CUB") &&
                    CubeFile.IsValidCardName(new string('a', 50) + ".cube") &&
                    !CubeFile.IsValidCardName(".cube") && !CubeFile.IsValidCardName("x.txt") &&
                    !CubeFile.IsValidCardName("a/b.cube") &&
                    !CubeFile.IsValidCardName(new string('a', 52) + ".cube"),
                    "");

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
                PayloadInfo curLiteLdr = Payload.GetLdrInfo();
                PayloadInfo curLiteUi = Payload.GetUiInfo();
                List<WrittenFile> written = CardOps.WriteRuntime(card);
                Check("runtime write", written.Count == 2 &&
                    Fs.EqualsHash(written[0].Sha, curLiteLdr.Sha) && Fs.EqualsHash(written[1].Sha, curLiteUi.Sha),
                    Fs.ShortHash(written[0].Sha) + " / " + Fs.ShortHash(written[1].Sha));
                Fs.EnsureDir(Path.Combine(card, "LUTS"));
                string lutPath = Path.Combine(card, "LUTS", "3.cube");
                File.WriteAllBytes(lutPath, titled);
                Check("LUT write", File.Exists(lutPath) && CubeFile.Read(lutPath).Title == "My Warm Look", "");
                int cubeCount, s5lCount;
                CardOps.LutCounts(card, out cubeCount, out s5lCount);
                Check("LUT counts", cubeCount == 1 && s5lCount == 0, cubeCount + " cube / " + s5lCount + " s5l");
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
                    string skip = Path.Combine(card, "LUTS", "9.cube");
                    if (File.Exists(skip)) File.Delete(skip);
                    CardTx tx = CardTx.Begin(card, "selftest 写卡事务", true);
                    tx.WriteBytes("GX9LDR.BIN", Encoding.UTF8.GetBytes("tx-new-ldr"));
                    tx.WriteBytes("LUTS/9.cube", titled);
                    tx.Delete("NOVAUI.CFG");
                    tx.Commit();
                    Check("tx write + commit",
                        File.ReadAllText(Path.Combine(card, "GX9LDR.BIN")) == "tx-new-ldr" &&
                        File.Exists(skip) && !File.Exists(Path.Combine(card, "NOVAUI.CFG")) &&
                        Directory.Exists(tx.Dir), tx.Dir);

                    string autoDirCard = Path.Combine(outDir, "fake-sd-autodir");
                    if (Directory.Exists(autoDirCard)) Directory.Delete(autoDirCard, true);
                    Fs.EnsureDir(autoDirCard);
                    CardTx autoTx = CardTx.Begin(autoDirCard, "selftest 自动建 LUTS 目录", true);
                    autoTx.WriteBytes("LUTS/1.cube", titled);
                    autoTx.Commit();
                    Check("LUTS dir auto-created on write", File.Exists(Path.Combine(autoDirCard, "LUTS", "1.cube")), "");

                    CardTx tx2 = CardTx.Begin(card, "selftest 回滚", true);
                    tx2.WriteBytes("GX9LDR.BIN", Encoding.UTF8.GetBytes("will-rollback"));
                    tx2.WriteBytes("LUTS/10.cube", titled);
                    List<string> rbErr = tx2.Rollback();
                    Check("tx rollback restores old bytes",
                        rbErr.Count == 0 &&
                        File.ReadAllText(Path.Combine(card, "GX9LDR.BIN")) == "tx-new-ldr" &&
                        !File.Exists(Path.Combine(card, "LUTS", "10.cube")),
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
                        !CardTx.IsWhitelisted("LUTS/notes.txt") &&
                        !CardTx.IsWhitelisted("LUTS/.cube") &&
                        CardTx.IsWhitelisted("LUTS/64.S5L") &&
                        CardTx.IsWhitelisted("LUTS/3.cube") &&
                        CardTx.IsWhitelisted("LUTS/My Warm Look.CUB") &&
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
                    Check("route lite payload resolves via route API",
                        Payload.GetInfo(NovaRoute.Lite, Consts.LdrName).Data != null &&
                        Payload.GetInfo(NovaRoute.Lite, Consts.UiName).Data != null &&
                        Payload.GetInfo(NovaRoute.Lite, Consts.LutsName) == null, "");
                    PayloadInfo maxLdr = Payload.GetInfo(NovaRoute.Max, Consts.LdrName);
                    PayloadInfo maxUi = Payload.GetInfo(NovaRoute.Max, Consts.UiName);
                    PayloadInfo maxLuts = Payload.GetInfo(NovaRoute.Max, Consts.LutsName);
                    bool maxReady = maxLdr != null && maxLdr.Data != null &&
                                    maxUi != null && maxUi.Data != null &&
                                    maxLuts != null && maxLuts.Data != null;
                    bool maxAllMissing = maxLdr != null && maxLdr.Data == null &&
                                         maxUi != null && maxUi.Data == null &&
                                         maxLuts != null && maxLuts.Data == null;
                    Check("route max payload lookup", maxAllMissing || maxReady, maxLdr == null ? "null" : maxLdr.Source);
                    if (maxReady)
                    {
                        string e1, e2, e3;
                        Check("route max payload structure",
                            PayloadRules.ValidateFile(Consts.LdrName, maxLdr.Data, out e1) &&
                            PayloadRules.ValidateFile(Consts.UiName, maxUi.Data, out e2) &&
                            PayloadRules.ValidateFile(Consts.LutsName, maxLuts.Data, out e3) &&
                            maxLdr.Source != "内置", maxLdr.Source);
                        string maxCard = Path.Combine(outDir, "fake-sd-max");
                        if (Directory.Exists(maxCard)) Directory.Delete(maxCard, true);
                        Fs.EnsureDir(maxCard);
                        List<WrittenFile> mw = CardOps.WriteRuntime(maxCard, NovaRoute.Max);
                        Check("route max runtime write",
                            mw.Count == 3 &&
                            File.Exists(Path.Combine(maxCard, Consts.LdrName)) &&
                            File.Exists(Path.Combine(maxCard, Consts.UiName)) &&
                            File.Exists(Path.Combine(maxCard, Consts.LutsName)),
                            mw.Count + " files");
                    }
                }
                finally
                {
                    CardTx.TxRootOverride = "";
                }

                // ---- dynamic local payload discovery (new versions without rebuilding exe) ----
                string dynRoot = Path.Combine(outDir, "dyn-payloads");
                try
                {
                    if (Directory.Exists(dynRoot)) Directory.Delete(dynRoot, true);
                    string liteDir = Path.Combine(dynRoot, "NOVA Lite v15.4");
                    Fs.EnsureDir(liteDir);
                    byte[] baseLdr = Assets.Get(Assets.ResLdr);
                    byte[] marker = Encoding.ASCII.GetBytes("v15.4\0");
                    byte[] dynLdr = new byte[baseLdr.Length + marker.Length];
                    Array.Copy(baseLdr, dynLdr, baseLdr.Length);
                    Array.Copy(marker, 0, dynLdr, baseLdr.Length, marker.Length);
                    int dl = dynLdr.Length;
                    dynLdr[4] = (byte)(dl & 0xff); dynLdr[5] = (byte)((dl >> 8) & 0xff);
                    dynLdr[6] = (byte)((dl >> 16) & 0xff); dynLdr[7] = (byte)((dl >> 24) & 0xff);
                    File.WriteAllBytes(Path.Combine(liteDir, Consts.LdrName), dynLdr);
                    byte[] baseUi = Assets.Get(Assets.ResUi);
                    File.WriteAllBytes(Path.Combine(liteDir, Consts.UiName), baseUi);
                    string sums = Fs.Sha256Bytes(dynLdr) + "  " + Consts.LdrName + "\r\n" +
                                  Fs.Sha256Bytes(baseUi) + "  " + Consts.UiName + "\r\n";
                    File.WriteAllText(Path.Combine(liteDir, "SHA256SUMS.txt"), sums, new UTF8Encoding(false));
                    PayloadResolver.ExtraSearchRoots.Add(dynRoot);
                    Payload.Refresh();
                    PayloadInfo dynInfo = Payload.GetLdrInfo();
                    Check("local payload auto-detect (Lite v15.4)",
                        dynInfo.Data != null && dynInfo.Source.IndexOf("邻近目录", StringComparison.Ordinal) >= 0 &&
                        dynInfo.Tag == "v15.4" && dynInfo.Verified && dynInfo.Size == dynLdr.Length &&
                        RouteSpec.For(NovaRoute.Lite).LutLimit == 96,
                        dynInfo.Source + " · " + dynInfo.Tag + " · LUT " + RouteSpec.For(NovaRoute.Lite).LutLimit);

                    string maxDir = Path.Combine(dynRoot, "NOVA Max v15.4");
                    Fs.EnsureDir(maxDir);
                    File.WriteAllBytes(Path.Combine(maxDir, Consts.LdrName), dynLdr);
                    File.WriteAllBytes(Path.Combine(maxDir, Consts.UiName), baseUi);
                    byte[] nl = new byte[8 + 2212];
                    nl[0] = (byte)'N'; nl[1] = (byte)'L'; nl[2] = (byte)'U'; nl[3] = (byte)'T';
                    nl[4] = 1; nl[5] = 0; nl[6] = 2212 & 0xff; nl[7] = (2212 >> 8) & 0xff;
                    File.WriteAllBytes(Path.Combine(maxDir, Consts.LutsName), nl);
                    Payload.Refresh();
                    PayloadInfo maxDyn = Payload.GetInfo(NovaRoute.Max, Consts.LdrName);
                    Check("local payload auto-detect (Max v15.4)",
                        maxDyn.Data != null && maxDyn.Source.IndexOf("邻近目录", StringComparison.Ordinal) >= 0 &&
                        maxDyn.Tag == "v15.4" && RouteSpec.For(NovaRoute.Max).LutLimit == 24,
                        maxDyn.Source + " · " + maxDyn.Tag);
                }
                finally
                {
                    PayloadResolver.ExtraSearchRoots.Clear();
                    Payload.Refresh();
                    try { if (Directory.Exists(dynRoot)) Directory.Delete(dynRoot, true); } catch { }
                }
                Check("payload refresh restores embedded Lite",
                    Payload.GetLdrInfo().Source == "内置" && RouteSpec.For(NovaRoute.Lite).LutLimit == 96,
                    Payload.GetLdrInfo().Source);

                // ---- LUT title naming rules (25-byte UTF-8, -2/-3 disambiguation) ----
                string cube2 = Path.Combine(outDir, "naming-test.cube");
                File.Copy(cubePath, cube2, true);
                string rawCube = File.ReadAllText(cube2, Encoding.UTF8);
                rawCube = rawCube.Replace("Test Pattern", "Warm (STD)");
                File.WriteAllText(cube2, rawCube, new UTF8Encoding(false));
                LutTitlePlan meta = LutNaming.ReadMeta(cube2);
                Check("LUT name meta", meta.DefaultTitle == "Warm (STD)", meta.DefaultTitle);
                Dictionary<string, string> noOverrides = new Dictionary<string, string>();
                List<LutTitlePlan> plainPlans = LutNaming.BuildPlans(new List<string>(new string[] { cube2 }), noOverrides);
                Check("LUT default title", plainPlans[0].Title == "Warm (STD)", plainPlans[0].Title);
                string cube3 = Path.Combine(outDir, "naming-test2.cube");
                File.Copy(cube2, cube3, true);
                Dictionary<string, string> dupTitles = new Dictionary<string, string>();
                dupTitles[LutNaming.Key(cube2)] = "SameName";
                dupTitles[LutNaming.Key(cube3)] = "SameName";
                List<LutTitlePlan> dupPlans = LutNaming.BuildPlans(new List<string>(new string[] { cube2, cube3 }), dupTitles);
                Check("LUT duplicate titles get -2", dupPlans[0].Title == "SameName" && dupPlans[1].Title == "SameName-2",
                    dupPlans[0].Title + " / " + dupPlans[1].Title);
                string longTitle2 = "很长的中文机内名称测试超过二十五个字节";
                Dictionary<string, string> longTitles = new Dictionary<string, string>();
                longTitles[LutNaming.Key(cube2)] = longTitle2;
                List<LutTitlePlan> longPlans = LutNaming.BuildPlans(new List<string>(new string[] { cube2 }), longTitles);
                Check("LUT title truncates to 25 UTF-8 bytes",
                    Encoding.UTF8.GetByteCount(longPlans[0].Title) <= 25 && longPlans[0].Title.Length > 0,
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
                Shoot(InstallMode.Restore, outDir, "restore", boot);
                ShootPreview(outDir);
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

        static void ShootPreview(string outDir)
        {
            using (MainForm f = new MainForm())
            {
                f.EnterPreview();
                f.Show();
                Application.DoEvents();
                Thread.Sleep(150);
                InstallMode[] modes = new InstallMode[] { InstallMode.Upgrade, InstallMode.FirstInstall, InstallMode.Probe, InstallMode.Restore };
                WalkPreview(f, modes, "preview", "", outDir);
                f.PreviewSelectRoute(NovaRoute.Max);
                Application.DoEvents();
                WalkPreview(f, modes, "previewmax", "max ", outDir);
                f.Close();
            }
        }

        static void WalkPreview(MainForm f, InstallMode[] modes, string prefix, string walkLabel, string outDir)
        {
            foreach (InstallMode mode in modes)
            {
                f.PreviewSelectMode(mode);
                Application.DoEvents();
                for (int i = 0; i < f.StepCount; i++)
                {
                    f.Go(i);
                    Application.DoEvents();
                    Thread.Sleep(100);
                    if (!f.NextEnabled) throw new Exception(walkLabel + "preview step Next disabled: " + mode + " #" + i);
                    using (Bitmap bmp = new Bitmap(f.Width, f.Height))
                    {
                        f.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                        bmp.Save(Path.Combine(outDir, prefix + "-" + mode.ToString().ToLowerInvariant() + "-" + i + ".png"), ImageFormat.Png);
                    }
                }
                File.AppendAllText(Path.Combine(outDir, "preview-walk.txt"),
                    walkLabel + mode + ": " + f.StepCount + " steps, all Next enabled\r\n", new UTF8Encoding(false));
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

        static string ProbeRichText(Control root)
        {
            StringBuilder sb = new StringBuilder();
            ProbeRichText(root, sb);
            return sb.ToString();
        }

        static void ProbeRichText(Control root, StringBuilder sb)
        {
            RichTextBox box = root as RichTextBox;
            if (box != null)
            {
                string first = box.TextLength > 0 ? box.Text.Substring(0, Math.Min(36, box.TextLength)).Replace("\r", "").Replace("\n", " ") : "";
                sb.Append("len=").Append(box.TextLength).Append(" first=").Append(first).Append("; ");
            }
            foreach (Control c in root.Controls) ProbeRichText(c, sb);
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
                    using (HelpDialog hd = new HelpDialog(f.S.Route))
                    {
                        hd.Show();
                        Application.DoEvents();
                        Thread.Sleep(200);
                        using (Bitmap bmp = new Bitmap(hd.Width, hd.Height))
                        {
                            hd.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                            bmp.Save(Path.Combine(outDir, prefix + "-help.png"), ImageFormat.Png);
                        }
                        File.AppendAllText(Path.Combine(outDir, "dialogs-probe.txt"),
                            prefix + " help " + ProbeRichText(hd) + "\r\n", new UTF8Encoding(false));
                        hd.Close();
                    }
                    using (ChangelogDialog cd = new ChangelogDialog())
                    {
                        cd.Show();
                        Application.DoEvents();
                        Thread.Sleep(200);
                        using (Bitmap bmp = new Bitmap(cd.Width, cd.Height))
                        {
                            cd.DrawToBitmap(bmp, new Rectangle(0, 0, bmp.Width, bmp.Height));
                            bmp.Save(Path.Combine(outDir, prefix + "-changelog.png"), ImageFormat.Png);
                        }
                        File.AppendAllText(Path.Combine(outDir, "dialogs-probe.txt"),
                            prefix + " changelog " + ProbeRichText(cd) + "\r\n", new UTF8Encoding(false));
                        cd.Close();
                    }
                }
                catch (Exception ex)
                {
                    LogException(outDir, prefix + "-help", ex);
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
