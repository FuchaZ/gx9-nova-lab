using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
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
                Check("embedded NOVALUTS.BIN", Assets.Has(Assets.ResLuts) &&
                    Fs.EqualsHash(Fs.Sha256Bytes(Assets.Get(Assets.ResLuts)), Consts.LutsSha) &&
                    Assets.Get(Assets.ResLuts).Length == Consts.LutsSize, "");
                string helpText = Assets.Has(Assets.ResHelp) ? Encoding.UTF8.GetString(Assets.Get(Assets.ResHelp)) : "";
                Check("embedded usage text",
                    helpText.Contains("NOVA GX9") && helpText.Contains("NOVALUTS.BIN"),
                    helpText.Length + " chars");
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
                RouteSpec spec = RouteSpec.Current;
                Check("single firmware spec",
                    RouteSpec.RequiredFiles.Length == 2 &&
                    RouteSpec.FindFile(Consts.LdrName) != null && RouteSpec.FindFile(Consts.UiName) != null &&
                    RouteSpec.FindFile(Consts.LutsName) != null &&
                    RouteSpec.LutLimit == 96 && RouteSpec.LutLimitWithBuiltin == 40 &&
                    RouteSpec.SlotBase(false) == 1 && RouteSpec.SlotBase(true) == 57,
                    "2 required files + optional NOVALUTS; LUT 96 / builtin 40");
                Check("firmware payload matches embedded",
                    Fs.EqualsHash(Fs.Sha256Bytes(Assets.Get(Assets.ResLdr)), RouteSpec.FindFile(Consts.LdrName).Sha) &&
                    Fs.EqualsHash(Fs.Sha256Bytes(Assets.Get(Assets.ResUi)), RouteSpec.FindFile(Consts.UiName).Sha) &&
                    Fs.EqualsHash(Fs.Sha256Bytes(Assets.Get(Assets.ResLuts)), RouteSpec.FindFile(Consts.LutsName).Sha) &&
                    Assets.Get(Assets.ResLdr).Length == RouteSpec.FindFile(Consts.LdrName).Size &&
                    Assets.Get(Assets.ResUi).Length == RouteSpec.FindFile(Consts.UiName).Size, "");
                Check("firmware hash recognition",
                    RouteSpec.DescribeHash(Consts.LutsSha).Contains("NOVALUTS.BIN") &&
                    RouteSpec.DescribeHash(Consts.LdrSha).Contains("NOVA GX9") &&
                    RouteSpec.DescribeHash(new string('0', 64)) == "", "");
                int[] parsedVer;
                string vErr;
                Check("dynamic payload version + structure rules",
                    PayloadRules.TryParseVersion("gx9-nova-v15.4", out parsedVer) &&
                    parsedVer[0] == 15 && parsedVer[1] == 4 &&
                    !PayloadRules.TryParseVersion("v1.5", out parsedVer) &&
                    PayloadRules.ValidateFile(Consts.LdrName, Assets.Get(Assets.ResLdr), out vErr) &&
                    PayloadRules.ValidateFile(Consts.UiName, Assets.Get(Assets.ResUi), out vErr) &&
                    PayloadRules.ValidateFile(Consts.LutsName, Assets.Get(Assets.ResLuts), out vErr) &&
                    PayloadRules.DefaultLutLimit(new int[] { 15, 4 }) == 96 &&
                    PayloadRules.DefaultLutLimit(new int[] { 15, 3 }) == 64, "");

                string extracted = Assets.EnsurePayloadExtracted();
                Check("extract payload", File.Exists(Path.Combine(extracted, Consts.LdrName)) &&
                    File.Exists(Path.Combine(extracted, Consts.UiName)) &&
                    File.Exists(Path.Combine(extracted, Consts.LutsName)), extracted);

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

                // ---- tool-side .cube resampler: byte-identical to firmware gx9_cube_resample_file() ----
                {
                    StringBuilder rsb = new StringBuilder();
                    rsb.Append("TITLE \"Resample 20\"\nLUT_3D_SIZE 20\n");
                    for (int rb = 0; rb < 20; rb++)
                        for (int rg = 0; rg < 20; rg++)
                            for (int rr = 0; rr < 20; rr++)
                            {
                                int k1 = (rr * 3 + rg * 5 + rb * 7) % 80;
                                int k2 = (rr * 5 + rg * 3 + rb * 11) % 80;
                                int k3 = (rr * 7 + rg * 11 + rb * 3) % 80;
                                rsb.Append((k1 / 64.0).ToString("F6", CultureInfo.InvariantCulture)).Append(' ');
                                rsb.Append((k2 / 64.0).ToString("F6", CultureInfo.InvariantCulture)).Append(' ');
                                rsb.Append((k3 / 64.0).ToString("F6", CultureInfo.InvariantCulture)).Append('\n');
                            }
                    byte[] rsIn = Encoding.ASCII.GetBytes(rsb.ToString());
                    int rsOrig;
                    byte[] rs17 = CubeResample.Resample(rsIn, 17, out rsOrig);
                    byte[] rs9 = CubeResample.Resample(rsIn, 9, out rsOrig);
                    Check("cube resample 20->17 matches firmware",
                        rs17 != null && rsOrig == 20 && rs17.Length == 132686 &&
                        Fs.EqualsHash(Fs.Sha256Bytes(rs17), "d254140aa8a1b3651eb2713ec5464f55a241ff2ec88d1bf53df2acedb61eec34"),
                        rs17 == null ? "null" : Fs.ShortHash(Fs.Sha256Bytes(rs17)));
                    Check("cube resample 20->9 matches firmware",
                        rs9 != null && rsOrig == 20 && rs9.Length == 19717 &&
                        Fs.EqualsHash(Fs.Sha256Bytes(rs9), "2b3e46d34aee265eede420a72c404fea5caaefefafb546ee8c6324555817f8cc"),
                        rs9 == null ? "null" : Fs.ShortHash(Fs.Sha256Bytes(rs9)));
                    if (rs17 != null)
                    {
                        string rsPath = Path.Combine(outDir, "resample_17.cube");
                        File.WriteAllBytes(rsPath, rs17);
                        CubeInfo rsInfo = CubeFile.Read(rsPath);
                        Check("cube resample readable + skip on <= target",
                            rsInfo.Size == 17 && rsInfo.Rows == 4913 && rsInfo.Title == "Resample 20" &&
                            CubeResample.Resample(rs17, 17, out rsOrig) == null && rsOrig == 17,
                            rsInfo.Title + " size " + rsInfo.Size);
                    }
                    Check("cube resample limits match firmware",
                        CubeResample.MaxInputPoints(17) == 45 && CubeResample.MaxInputPoints(9) == 64, "");
                }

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
                List<WrittenFile> written = CardOps.WriteRuntime(card, false);
                Check("runtime write without builtin LUTs", written.Count == 2 &&
                    Fs.EqualsHash(written[0].Sha, curLiteLdr.Sha) && Fs.EqualsHash(written[1].Sha, curLiteUi.Sha) &&
                    !File.Exists(Path.Combine(card, Consts.LutsName)),
                    Fs.ShortHash(written[0].Sha) + " / " + Fs.ShortHash(written[1].Sha));
                List<WrittenFile> written3 = CardOps.WriteRuntime(card, true);
                Check("runtime write with builtin LUTs", written3.Count == 3 &&
                    Fs.EqualsHash(written3[2].Sha, Consts.LutsSha) &&
                    File.Exists(Path.Combine(card, Consts.LutsName)), written3.Count + " files");
                List<WrittenFile> written2 = CardOps.WriteRuntime(card, false);
                Check("runtime write removes old NOVALUTS when unchecked",
                    written2.Count == 2 && !File.Exists(Path.Combine(card, Consts.LutsName)), "");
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
                    string renameCard = Path.Combine(outDir, "fake-sd-rename");
                    if (Directory.Exists(renameCard)) Directory.Delete(renameCard, true);
                    Fs.EnsureDir(renameCard);
                    File.WriteAllText(Path.Combine(renameCard, "GX9__V15.bin"), "boot-rename-bytes");
                    string renameTx = CardOps.RenameBootFile(renameCard, "GX9__V15.bin", "GX7M3V15.bin", true);
                    Check("auto rename boot firmware to JP filename",
                        File.Exists(Path.Combine(renameCard, "GX7M3V15.bin")) &&
                        !File.Exists(Path.Combine(renameCard, "GX9__V15.bin")) &&
                        File.ReadAllText(Path.Combine(renameCard, "GX7M3V15.bin")) == "boot-rename-bytes" &&
                        Directory.Exists(renameTx), renameTx);
                    string renameTx2 = CardOps.RenameBootFile(renameCard, "GX7M3V15.bin", "GX9__V15.bin", true);
                    Check("auto rename boot firmware back to standard filename",
                        File.Exists(Path.Combine(renameCard, "GX9__V15.bin")) &&
                        !File.Exists(Path.Combine(renameCard, "GX7M3V15.bin")) &&
                        File.ReadAllText(Path.Combine(renameCard, "GX9__V15.bin")) == "boot-rename-bytes" &&
                        Directory.Exists(renameTx2), renameTx2);
                    Check("payload fallback is embedded when no update installed",
                        Payload.GetLdrInfo().Data != null &&
                        Payload.GetLdrInfo().Source.Length > 0, Payload.GetLdrInfo().Source);
                    Check("payload resolves embedded single firmware",
                        Payload.GetInfo(Consts.LdrName).Data != null &&
                        Payload.GetInfo(Consts.UiName).Data != null &&
                        Payload.GetInfo(Consts.LutsName).Data != null &&
                        Payload.GetInfo(Consts.LutsName).Source == "内置", Payload.GetInfo(Consts.LutsName).Source);
                    string lutsCard = Path.Combine(outDir, "fake-sd-luts");
                    if (Directory.Exists(lutsCard)) Directory.Delete(lutsCard, true);
                    Fs.EnsureDir(lutsCard);
                    List<WrittenFile> lw = CardOps.WriteRuntime(lutsCard, true);
                    Check("runtime write with NOVALUTS",
                        lw.Count == 3 &&
                        File.Exists(Path.Combine(lutsCard, Consts.LdrName)) &&
                        File.Exists(Path.Combine(lutsCard, Consts.UiName)) &&
                        File.Exists(Path.Combine(lutsCard, Consts.LutsName)),
                        lw.Count + " files");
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
                    string newDir = Path.Combine(dynRoot, "NOVA GX9 v15.5");
                    Fs.EnsureDir(newDir);
                    byte[] baseLdr = Assets.Get(Assets.ResLdr);
                    byte[] marker = Encoding.ASCII.GetBytes("v15.5\0");
                    byte[] dynLdr = new byte[baseLdr.Length + marker.Length];
                    Array.Copy(baseLdr, dynLdr, baseLdr.Length);
                    Array.Copy(marker, 0, dynLdr, baseLdr.Length, marker.Length);
                    int dl = dynLdr.Length;
                    dynLdr[4] = (byte)(dl & 0xff); dynLdr[5] = (byte)((dl >> 8) & 0xff);
                    dynLdr[6] = (byte)((dl >> 16) & 0xff); dynLdr[7] = (byte)((dl >> 24) & 0xff);
                    File.WriteAllBytes(Path.Combine(newDir, Consts.LdrName), dynLdr);
                    byte[] baseUi = Assets.Get(Assets.ResUi);
                    byte[] baseLuts = Assets.Get(Assets.ResLuts);
                    File.WriteAllBytes(Path.Combine(newDir, Consts.UiName), baseUi);
                    File.WriteAllBytes(Path.Combine(newDir, Consts.LutsName), baseLuts);
                    string sums = Fs.Sha256Bytes(dynLdr) + "  " + Consts.LdrName + "\r\n" +
                                  Fs.Sha256Bytes(baseUi) + "  " + Consts.UiName + "\r\n" +
                                  Fs.Sha256Bytes(baseLuts) + "  " + Consts.LutsName + "\r\n";
                    File.WriteAllText(Path.Combine(newDir, "SHA256SUMS.txt"), sums, new UTF8Encoding(false));
                    PayloadResolver.ExtraSearchRoots.Add(dynRoot);
                    Payload.Refresh();
                    PayloadInfo dynInfo = Payload.GetLdrInfo();
                    PayloadInfo dynLuts = Payload.GetLutsInfo();
                    Check("local payload auto-detect (v15.5 + optional NOVALUTS)",
                        dynInfo.Data != null && dynInfo.Source.IndexOf("邻近目录", StringComparison.Ordinal) >= 0 &&
                        dynInfo.Tag == "v15.5" && dynInfo.Verified && dynInfo.Size == dynLdr.Length &&
                        dynLuts.Data != null && dynLuts.Size == Consts.LutsSize &&
                        RouteSpec.Current.Version == "NOVA GX9 v15.5 移植版",
                        dynInfo.Source + " · " + dynInfo.Tag + " · " + RouteSpec.Current.Version);

                    // 旧上游 Max 目录名应被忽略，避免未移植版覆盖本项目固件
                    string legacyMax = Path.Combine(dynRoot, "NOVA Max v15.9");
                    Fs.EnsureDir(legacyMax);
                    File.WriteAllBytes(Path.Combine(legacyMax, Consts.LdrName), dynLdr);
                    File.WriteAllBytes(Path.Combine(legacyMax, Consts.UiName), baseUi);
                    File.WriteAllBytes(Path.Combine(legacyMax, Consts.LutsName), baseLuts);
                    Payload.Refresh();
                    Check("legacy Max dir ignored", !Payload.GetLdrInfo().Source.Contains("NOVA Max"), Payload.GetLdrInfo().Source);
                }
                finally
                {
                    PayloadResolver.ExtraSearchRoots.Clear();
                    Payload.Refresh();
                    try { if (Directory.Exists(dynRoot)) Directory.Delete(dynRoot, true); } catch { }
                }
                Check("payload refresh restores embedded firmware",
                    Payload.GetLdrInfo().Source == "内置" &&
                    Payload.GetLutsInfo().Source == "内置" &&
                    RouteSpec.Current.Version == Consts.NovaVersion,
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
                f.PreviewSelectIncludeLuts(true);
                Application.DoEvents();
                WalkPreview(f, modes, "previewluts", "builtin-luts ", outDir);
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
                    using (HelpDialog hd = new HelpDialog())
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
