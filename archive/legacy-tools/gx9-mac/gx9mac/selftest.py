# -*- coding: utf-8 -*-
"""离线自测：不接触真实 SD 卡、相机或网络（除非显式调用网络命令）。"""

from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

from . import assets, cardops, consts, fsutil, lut, policy, update, volumes
from .fsutil import ToolError, equals_hash, sha256_bytes, sha256_file, short_hash
from .safety import CardGuard, CardTx, set_tx_root_override

_log: list[str] = []
_fails = 0


def _out(text: str) -> None:
    """在无控制台/非 UTF-8 终端也不抛异常的打印。"""
    try:
        print(text, flush=True)
    except Exception:  # noqa: BLE001
        try:
            enc = getattr(sys.stdout, "encoding", None) or "ascii"
            sys.stdout.write(str(text).encode(enc, "replace").decode(enc, "replace") + "\n")
            sys.stdout.flush()
        except Exception:  # noqa: BLE001
            pass


def _check(name: str, ok: bool, detail: str = "") -> None:
    global _fails
    line = ("[PASS] " if ok else "[FAIL] ") + name + (("  " + str(detail)) if detail else "")
    _log.append(line)
    _out(line)
    if not ok:
        _fails += 1


def write_test_cube(path: str | Path, n: int) -> None:
    lines = [
        'TITLE "Test Pattern"',
        "# comment line",
        "LUT_3D_SIZE %d" % n,
        "DOMAIN_MIN 0.0 0.0 0.0",
        "DOMAIN_MAX 1.0 1.0 1.0",
    ]
    for b in range(n):
        for g in range(n):
            for r in range(n):
                rf = r / float(n - 1)
                gf = g / float(n - 1)
                bf = b / float(n - 1)
                lines.append("%.6f %.6f %.6f" % (
                    min(1.0, rf * 1.08),
                    min(1.0, gf * gf * 1.05),
                    min(1.0, math.sqrt(bf) * 0.97),
                ))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(args=None) -> int:
    global _fails
    args = list(args or [])
    _log.clear()
    _fails = 0
    out_dir = Path(args[0]) if args else (fsutil.work_dir() / "selftest")
    try:
        fsutil.ensure_dir(out_dir)
        _out("NOVA GX9 assistant (macOS) self-test -> %s" % out_dir)

        # ---- 内置资源 ----
        _check("embedded GX9LDR.BIN",
               assets.has_asset(consts.LDR_NAME)
               and equals_hash(sha256_bytes(assets.asset_bytes(consts.LDR_NAME)), consts.LDR_SHA)
               and len(assets.asset_bytes(consts.LDR_NAME)) == consts.LDR_SIZE)
        _check("embedded NOVAUI.BIN",
               assets.has_asset(consts.UI_NAME)
               and equals_hash(sha256_bytes(assets.asset_bytes(consts.UI_NAME)), consts.UI_SHA)
               and len(assets.asset_bytes(consts.UI_NAME)) == consts.UI_SIZE)
        _check("JP boot filename helpers",
               consts.boot_name(False) == "GX9__V15.bin"
               and consts.boot_name(True) == "GX7M3V15.bin"
               and consts.is_boot_filename("GX9__V15.bin")
               and consts.is_boot_filename("GX7M3V15.bin")
               and not consts.is_boot_filename("GX9__V16.bin")
               and not consts.is_boot_filename("GX9LDR.BIN"))
        cand_dir = out_dir / "boot-candidates"
        fsutil.ensure_dir(cand_dir)
        for nm in ("GX9__V15.bin", "GX7M3V15.bin", "GX9__V16.bin"):
            (cand_dir / nm).write_bytes(b"x")
        candidates = []
        assets._collect_bin_candidates(cand_dir, 0, candidates)
        cand_names = sorted(p.name for p in candidates)
        _check("JP boot candidate discovery", cand_names == ["GX7M3V15.bin", "GX9__V15.bin"], str(cand_names))
        _check("embedded policy script",
               assets.has_asset(assets.policy_script_name()) and len(assets.policy_script_bytes()) == 15743,
               assets.policy_script_name())
        _check("embedded bake script",
               assets.has_asset(consts.BAKE_SCRIPT_NAME) and len(assets.asset_bytes(consts.BAKE_SCRIPT_NAME)) == 15388)
        _check("embedded usage text", assets.has_asset("usage.txt"))
        extracted = assets.ensure_payload_extracted()
        _check("extract payload",
               (extracted / consts.LDR_NAME).is_file() and (extracted / consts.UI_NAME).is_file(), str(extracted))

        # ---- policy tool ----
        fix_path = out_dir / "GX9F.TXT"
        fix_path.write_bytes(policy.build_synthetic_fix_dump())
        v = policy.verify(fix_path)
        _check("policy verify synthetic", v["ok"], v["lines"][-1] if v["lines"] else "")
        loc = policy.locate(fix_path)
        _check("policy locate", loc["found"] and loc["word_index"] == 0xC00D and loc["policy_byte"] == 0,
               ("word 0x%x byte 0x%02x" % (loc["word_index"], loc["policy_byte"])) if loc["found"] else loc["verdict"])
        unlocked = out_dir / "GX9F_unlocked.TXT"
        er = policy.emit_edited(fix_path, unlocked)
        loc2 = policy.locate(unlocked)
        _check("policy emit", loc2["found"] and loc2["policy_byte"] == 1, "changed bytes %d" % er["changed_bytes"])
        _check("policy byte diff count", er["changed_bytes"] == 1, "%d byte(s)" % er["changed_bytes"])
        _check("policy length preserved", fix_path.stat().st_size == unlocked.stat().st_size)

        # ---- LUT baker ----
        cube_path = out_dir / "test-pattern.cube"
        write_test_cube(cube_path, 5)
        cube = lut.read_cube(cube_path)
        _check("cube parse", cube.size == 5 and len(cube.rows) == 125, "size %d" % cube.size)
        blob = lut.make_s5l(cube, "Test Pattern", 17, cube.photo_style)
        s5l_path = out_dir / "test.S5L"
        s5l_path.write_bytes(blob)
        _check("S5L size", len(blob) == consts.S5L17_SIZE, "%d B" % len(blob))
        info = lut.inspect_s5l(s5l_path)
        _check("S5L inspect", info["ok"], info["text"])
        blob_again = lut.make_s5l(lut.read_cube(cube_path), "Test Pattern", 17, 0)
        _check("S5L deterministic", equals_hash(sha256_bytes(blob), sha256_bytes(blob_again)),
               short_hash(sha256_bytes(blob)))
        _out("[INFO] test.S5L sha256=" + sha256_bytes(blob))

        # ---- 假 SD 卡上的文件操作 ----
        card = out_dir / "fake-sd"
        if card.exists():
            shutil.rmtree(card)
        fsutil.ensure_dir(card)
        fake = volumes.FakeVolumeBackend()
        fake.register(card, label="TESTCARD", fs_type="EXFAT", uuid="TEST-UUID-0001")
        volumes.set_test_backend(fake)
        set_tx_root_override(out_dir / "tx-backups")
        try:
            (card / "GX9LDR.BIN").write_text("old-ldr", encoding="utf-8")
            (card / "NOVAUI.BIN").write_text("old-ui", encoding="utf-8")
            (card / "NOVAUI.CFG").write_text("legacy", encoding="utf-8")
            backup_dir = out_dir / "backup"
            copied, manifest = cardops.backup(card, backup_dir, True)
            _check("card backup", len(copied) == 2 and (backup_dir / "GX9LDR.BIN").is_file(),
                   "%d item(s)" % len(copied))
            removed = cardops.clean_legacy(card)
            _check("card cleanup", len(removed) == 1 and not (card / "NOVAUI.CFG").exists(), ",".join(removed))
            written = cardops.write_runtime(card)
            _check("runtime write", len(written) == 2
                   and equals_hash(written[0]["sha"], consts.LDR_SHA)
                   and equals_hash(written[1]["sha"], consts.UI_SHA),
                   short_hash(written[0]["sha"]) + " / " + short_hash(written[1]["sha"]))
            cardops.write_s5l(card, 3, blob)
            lut_path = card / "LUTS" / "3.S5L"
            _check("LUT write", lut_path.is_file() and lut_path.stat().st_size == consts.S5L17_SIZE)
            cardops.write_lut_manifest(card)
            _check("LUT manifest", "3.S5L" in (card / "LUTS" / "S5L.TXT").read_text(encoding="utf-8"))
            _check("occupied slots", 3 in cardops.occupied_slots(card))

            # ---- 只读 guard 不写探测文件 ----
            before = sorted(p.name for p in card.rglob("*"))
            ok_guard, err_guard = CardGuard.can_write(card)
            after = sorted(p.name for p in card.rglob("*"))
            _check("read-only guard accepts registered volume without probe file",
                   ok_guard and before == after and not (card / "NOVA_WRITE_TEST.TMP").exists(), err_guard)
            other = out_dir / "not-a-card"
            fsutil.ensure_dir(other)
            ok_other, err_other = CardGuard.can_write(other)
            _check("read-only guard rejects non-removable folder",
                   not ok_other and not (other / "NOVA_WRITE_TEST.TMP").exists(), err_other)
            fake.volumes.clear()
            ok_bad_fs, err_bad_fs = CardGuard.can_write(card)
            _check("read-only guard rejects unregistered volume", not ok_bad_fs, err_bad_fs)
            fake.register(card, label="TESTCARD", fs_type="EXFAT", uuid="TEST-UUID-0002")
            ok_new_id, err_new_id = CardGuard.can_write(card)
            _check("guard still ok after re-registering", ok_new_id, err_new_id)

            # ---- 事务：提交 / 回滚 / 恢复 ----
            (card / "GX9LDR.BIN").write_text("before-tx", encoding="utf-8")
            (card / "NOVAUI.CFG").write_text("legacy-before-tx", encoding="utf-8")
            skip = card / "LUTS" / "9.S5L"
            if skip.exists():
                skip.unlink()
            tx = CardTx.begin(card, "selftest 写卡事务")
            tx.write_bytes("GX9LDR.BIN", "tx-new-ldr".encode("utf-8"))
            tx.write_bytes("LUTS/9.S5L", blob)
            tx.delete("NOVAUI.CFG")
            tx.commit()
            _check("tx write + commit",
                   (card / "GX9LDR.BIN").read_text(encoding="utf-8") == "tx-new-ldr"
                   and skip.is_file() and not (card / "NOVAUI.CFG").exists()
                   and Path(tx.dir).is_dir(), tx.dir)

            tx2 = CardTx.begin(card, "selftest 回滚")
            tx2.write_bytes("GX9LDR.BIN", "will-rollback".encode("utf-8"))
            tx2.write_bytes("LUTS/10.S5L", blob)
            rb_err = tx2.rollback()
            _check("tx rollback restores old bytes",
                   not rb_err and (card / "GX9LDR.BIN").read_text(encoding="utf-8") == "tx-new-ldr"
                   and not (card / "LUTS" / "10.S5L").exists(),
                   "ok" if not rb_err else ";".join(rb_err))

            ok_restore, restore_msg = CardTx.restore(tx.dir, card)
            _check("restore to pre-tx state",
                   ok_restore and (card / "GX9LDR.BIN").read_text(encoding="utf-8") == "before-tx"
                   and (card / "NOVAUI.CFG").read_text(encoding="utf-8") == "legacy-before-tx"
                   and not skip.exists(), restore_msg)

            # 恢复身份不匹配拒绝
            other_card = out_dir / "fake-sd-other"
            fsutil.ensure_dir(other_card)
            fake.register(other_card, label="OTHER", fs_type="EXFAT", uuid="OTHER-UUID")
            try:
                CardTx.restore(tx.dir, other_card)
                rejected = False
            except ToolError:
                rejected = True
            _check("restore rejects different volume identity", rejected)

            _check("whitelist rejects unknown paths",
                   not CardTx.is_whitelisted("..\\evil.txt")
                   and not CardTx.is_whitelisted("GX9CFG.TXT")
                   and CardTx.is_whitelisted("LUTS/64.S5L")
                   and CardTx.is_whitelisted("GX9LDR.BIN")
                   and CardTx.is_whitelisted("GX9__V15.bin")
                   and CardTx.is_whitelisted("GX7M3V15.bin"))
            jp_tx = CardTx.begin(card, "selftest JP boot write")
            jp_tx.write_bytes("GX7M3V15.bin", b"GXLD")
            jp_tx.commit()
            _check("JP boot firmware write target",
                   (card / "GX7M3V15.bin").is_file()
                   and (card / "GX9LDR.BIN").read_text(encoding="utf-8") == "before-tx")
            _check("payload fallback is embedded when no update installed",
                   assets.get_ldr_info().data is not None and bool(assets.get_ldr_info().source),
                   assets.get_ldr_info().source)
        finally:
            set_tx_root_override(None)
            volumes.set_test_backend(None)

        # ---- LUT 命名 / 格调规则 ----
        cube2 = out_dir / "naming-test.cube"
        raw_cube = cube_path.read_text(encoding="utf-8").replace("Test Pattern", "Warm (STD)")
        cube2.write_text(raw_cube, encoding="utf-8")
        meta = lut.read_cube_meta(cube2)
        _check("LUT name/style meta",
               meta["default_title"] == "Warm (STD)" and meta["auto_style"] == lut.style_from_token("STD"),
               "%s style=%d" % (meta["default_title"], meta["auto_style"]))
        clear_plans = lut.build_plans([cube2], {}, {lut.key(cube2): "NONE"})
        _check("LUT style none clears title suffix",
               clear_plans[0]["title"] == "Warm" and clear_plans[0]["style_code"] == 0,
               "%s style=%d" % (clear_plans[0]["title"], clear_plans[0]["style_code"]))
        cube3 = out_dir / "naming-test2.cube"
        cube3.write_text(raw_cube, encoding="utf-8")
        dup_titles = {lut.key(cube2): "SameName", lut.key(cube3): "SameName"}
        dup_plans = lut.build_plans([cube2, cube3], dup_titles, {})
        _check("LUT duplicate titles get -2",
               dup_plans[0]["title"] == "SameName" and dup_plans[1]["title"] == "SameName-2",
               "%s / %s" % (dup_plans[0]["title"], dup_plans[1]["title"]))
        long_title = "很长的中文机内名称测试超过二十三个字节"
        long_plans = lut.build_plans([cube2], {lut.key(cube2): long_title}, {})
        _check("LUT title truncates to 23 UTF-8 bytes",
               len(long_plans[0]["title"].encode("utf-8")) <= 23 and len(long_plans[0]["title"]) > 0,
               "%s bytes=%d" % (long_plans[0]["title"], len(long_plans[0]["title"].encode("utf-8"))))

        # ---- macOS 卷探测（用假的 diskutil 输出验证解析与过滤规则） ----
        _check("filesystem normalize",
               volumes.normalize_fs("exfat", "ExFAT") == "EXFAT"
               and volumes.normalize_fs("msdos", "MS-DOS FAT32") == "FAT32"
               and volumes.normalize_fs("apfs", "APFS") == "")
        vol_dir = fsutil.ensure_dir(out_dir / "mac-volume")
        mb = volumes.MacVolumeBackend()
        orig_is_macos = volumes.is_macos
        volumes.is_macos = lambda: False  # 测试目录不在 /Volumes 下，临时绕过挂载点限制
        base_info = {
            "MountPoint": str(vol_dir), "VolumeName": "CARD", "FilesystemType": "exfat",
            "FilesystemName": "ExFAT", "VolumeUUID": "UUID-TEST", "TotalSize": 64 * 1024 * 1024,
            "FreeSpace": 32 * 1024 * 1024, "RemovableMedia": True,
            "RemovableMediaOrExternalDevice": True, "Ejectable": True, "Internal": False,
            "BusProtocol": "USB", "DeviceIdentifier": "disk9s1",
        }
        mb._diskutil = lambda _path: dict(base_info)
        v1, why1 = mb.probe_with_reason(vol_dir)
        _check("mac diskutil probe exFAT volume",
               v1 is not None and v1.fs_type == "EXFAT" and v1.uuid == "UUID-TEST"
               and v1.removable and v1.bus == "USB", why1)
        mb._diskutil = lambda _path: dict(base_info, FilesystemType="apfs", FilesystemName="APFS")
        _check("mac diskutil rejects APFS volume", mb.probe_with_reason(vol_dir)[0] is None)
        mb._diskutil = lambda _path: dict(base_info, RemovableMedia=False, RemovableMediaOrExternalDevice=False,
                                          Ejectable=False, Internal=True, BusProtocol="PCI-Express")
        _check("mac diskutil rejects internal disk", mb.probe_with_reason(vol_dir)[0] is None)
        mb._diskutil = lambda _path: None
        _check("mac diskutil missing info rejected", mb.probe_with_reason(vol_dir)[0] is None)
        volumes.is_macos = orig_is_macos

        # ---- 更新解析 ----
        sums_text = ("%s  GX9LDR.BIN\n%s *NOVAUI.BIN\n" % (consts.LDR_SHA, consts.UI_SHA))
        _check("SHA256SUMS parse",
               update.parse_sum_file(sums_text, "GX9LDR.BIN") == consts.LDR_SHA
               and update.parse_sum_file(sums_text, "NOVAUI.BIN") == consts.UI_SHA)
        rel_same = {"tag": consts.EMBEDDED_RELEASE_TAG, "name": "same",
                    "assets": [{"name": consts.LDR_NAME, "size": consts.LDR_SIZE, "url": "x", "sha": consts.LDR_SHA},
                               {"name": consts.UI_NAME, "size": consts.UI_SIZE, "url": "y", "sha": consts.UI_SHA}]}
        avail_same, detail_same = update.is_update_available(rel_same)
        _check("update check detects same payload", not avail_same, detail_same)
        rel_new = {"tag": "gx9-nova-v99.0", "name": "new",
                   "assets": [{"name": consts.LDR_NAME, "size": 1, "url": "x", "sha": "0" * 64},
                              {"name": consts.UI_NAME, "size": 1, "url": "y", "sha": "1" * 64}]}
        avail_new, detail_new = update.is_update_available(rel_new)
        _check("update check detects newer payload", avail_new, detail_new)
        rel_old = {"tag": "gx9-nova-v15.0", "name": "old",
                   "assets": [{"name": consts.LDR_NAME, "size": 1, "url": "x", "sha": "2" * 64},
                              {"name": consts.UI_NAME, "size": 1, "url": "y", "sha": "3" * 64}]}
        avail_old, detail_old = update.is_update_available(rel_old)
        _check("update check ignores older tag", not avail_old, detail_old)

        # ---- 引导固件（存在时） ----
        boot, note = assets.find_boot_firmware()
        if boot:
            _check("boot firmware found", assets.classify_file(boot) == "boot", fsutil.short_path(boot))
        else:
            _log.append("[INFO] boot firmware not next to app: " + note)
            _out("[INFO] boot firmware not next to app: " + note)

        _log.append("")
        _log.append("ALL CHECKS PASSED" if _fails == 0 else ("FAILED CHECKS: %d" % _fails))
        (out_dir / "selftest.log").write_text("\n".join(_log) + "\n", encoding="utf-8")
        _out("ALL CHECKS PASSED" if _fails == 0 else ("FAILED CHECKS: %d" % _fails))
        return 0 if _fails == 0 else 1
    except Exception as ex:  # noqa: BLE001
        import traceback
        _out("SELFTEST EXCEPTION: " + str(ex))
        _out(traceback.format_exc())
        try:
            (out_dir / "selftest-exception.txt").write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        return 2
