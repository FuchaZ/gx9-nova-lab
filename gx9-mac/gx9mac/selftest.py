# -*- coding: utf-8 -*-
"""离线自测：不接触真实 SD 卡、相机或网络（除非显式调用网络命令）。"""

from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

from . import (
    assets, cardops, consts, fsutil, lut, payload, policy, route as route_mod,
    update, volumes,
)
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
    Path(path).write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def _u32(v: int) -> bytes:
    return bytes([v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF, (v >> 24) & 0xFF])


def _u16(v: int) -> bytes:
    return bytes([v & 0xFF, (v >> 8) & 0xFF])


def fake_gxld(size: int = 256) -> bytes:
    data = bytearray(size)
    data[0:4] = b"GXLD"
    data[4:8] = _u32(size)
    data[8:12] = _u32(0x0D)
    return bytes(data)


def fake_nvui(size: int = 256) -> bytes:
    data = bytearray(size)
    data[0:4] = b"NVUI"
    data[4:8] = _u32(4)
    data[8:12] = _u32(size)
    return bytes(data)


def fake_nlut(count: int = 1, stride: int = 2212) -> bytes:
    return b"NLUT" + _u16(count) + _u16(stride) + bytes(stride * count)


def run(args=None) -> int:
    global _fails
    args = list(args or [])
    _log.clear()
    _fails = 0
    out_dir = Path(args[0]) if args else (fsutil.work_dir() / "selftest")
    old_update_root = assets._update_root_cache
    old_extras = list(payload.PayloadResolver.extra_search_roots)
    try:
        fsutil.ensure_dir(out_dir)
        assets._update_root_cache = str(out_dir / "update-root")
        fsutil.ensure_dir(out_dir / "update-root")
        _out("NOVA GX9 assistant (macOS) self-test -> %s" % out_dir)

        # ---- 内置资源 ----
        ldr_asset = assets.asset_bytes(consts.LDR_NAME)
        ui_asset = assets.asset_bytes(consts.UI_NAME)
        luts_asset = assets.asset_bytes(consts.LUTS_NAME)
        _check("embedded GX9LDR.BIN",
               len(ldr_asset) == consts.LDR_SIZE and equals_hash(sha256_bytes(ldr_asset), consts.LDR_SHA))
        _check("embedded NOVAUI.BIN",
               len(ui_asset) == consts.UI_SIZE and equals_hash(sha256_bytes(ui_asset), consts.UI_SHA))
        _check("embedded NOVALUTS.BIN",
               len(luts_asset) == consts.LUTS_SIZE and equals_hash(sha256_bytes(luts_asset), consts.LUTS_SHA))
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
        for res in ("usage.txt", "changelog.txt"):
            _check("embedded " + res, assets.has_asset(res) and len(assets.asset_bytes(res)) > 100)
        extracted = assets.ensure_payload_extracted()
        _check("extract payload",
               (extracted / consts.LDR_NAME).is_file() and (extracted / consts.UI_NAME).is_file()
               and (extracted / consts.LUTS_NAME).is_file(), str(extracted))

        # ---- 固件规格 ----
        spec = route_mod.get()
        _check("single firmware spec",
               spec.label == "NOVA GX9"
               and len(spec.files) == 2
               and spec.files[0].name == consts.LDR_NAME
               and spec.files[1].name == consts.UI_NAME
               and spec.luts is not None and spec.luts.name == consts.LUTS_NAME
               and spec.effective_lut_limit(False) == 96
               and spec.effective_lut_limit(True) == 40
               and spec.slot_base(False) == 1
               and spec.slot_base(True) == 57)
        _check("firmware describe hash",
               "NOVA GX9" in route_mod.describe_hash(consts.LDR_SHA)
               and "NOVALUTS.BIN" in route_mod.describe_hash(consts.LUTS_SHA))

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

        # ---- .cube 解析 / TITLE / 命名 ----
        cube_path = out_dir / "test-pattern.cube"
        write_test_cube(cube_path, 5)
        cube = lut.read_cube(cube_path)
        _check("cube parse", cube.size == 5 and cube.rows == 125 and cube.title == "Test Pattern",
               "size %d title=%s" % (cube.size, cube.title))
        raw_src = cube_path.read_bytes()
        titled = lut.with_title(b"\xef\xbb\xbf" + raw_src, "新的机内名称")
        titled_path = out_dir / "titled.cube"
        titled_path.write_bytes(titled)
        info = lut.read_cube(titled_path)
        _check("cube WithTitle inserts TITLE and removes old/BOM",
               titled.startswith('TITLE "新的机内名称"\n'.encode("utf-8"))
               and titled.count(b"TITLE ") == 1
               and not titled.startswith(b"\xef\xbb\xbf")
               and b"# comment line" in titled
               and b"0.000000 0.000000 0.000000\n" in titled
               and info.title == "新的机内名称" and info.size == 5,
               info.title)
        _check("cube title truncates to 25 UTF-8 bytes",
               len(lut.expected_title("很长的中文机内名称测试超过二十五个字节").encode("utf-8")) <= 25
               and lut.expected_title("Bad\"Title\nX") == "BadTitleX")
        _check("cube card name rules",
               lut.is_valid_card_name("My LUT.cube") and lut.is_valid_card_name("a.CUB")
               and not lut.is_valid_card_name(".hidden.cube")
               and not lut.is_valid_card_name("bad.vlt")
               and not lut.is_valid_card_name("a" * 56 + ".cube"))
        bad_cube = out_dir / "bad-1d.cube"
        bad_cube.write_text("LUT_1D_SIZE 2\nLUT_3D_SIZE 2\n", encoding="utf-8")
        try:
            lut.read_cube(bad_cube)
            rejected_1d = False
        except ToolError:
            rejected_1d = True
        _check("cube rejects LUT_1D_SIZE", rejected_1d)
        bad_rows = out_dir / "bad-rows.cube"
        bad_rows.write_text("LUT_3D_SIZE 3\n0.0 0.0 0.0\n", encoding="utf-8")
        try:
            lut.read_cube(bad_rows)
            rejected_rows = False
        except ToolError:
            rejected_rows = True
        _check("cube rejects wrong row count", rejected_rows)

        cube2 = out_dir / "naming-test.cube"
        cube2.write_text(raw_src.decode("utf-8").replace("Test Pattern", "Warm (STD)"), encoding="utf-8")
        meta = lut.read_meta(cube2)
        _check("LUT name meta", meta["default_title"] == "Warm (STD)" and meta["title"] == "Warm (STD)",
               meta["default_title"])
        dup_src = raw_src.decode("utf-8").replace("Test Pattern", "SameName")
        cube3 = out_dir / "naming-test2.cube"
        cube3.write_text(dup_src, encoding="utf-8")
        plans = lut.build_plans([cube2, cube3], {lut.key(cube2): "SameName", lut.key(cube3): "SameName"})
        _check("LUT duplicate titles get -2", plans[0]["title"] == "SameName" and plans[1]["title"] == "SameName-2",
               "%s / %s" % (plans[0]["title"], plans[1]["title"]))
        long_plans = lut.build_plans([cube2], {lut.key(cube2): "很长的中文机内名称测试超过二十五个字节"})
        _check("LUT title truncates to 25 UTF-8 bytes",
               len(long_plans[0]["title"].encode("utf-8")) <= 25 and long_plans[0]["shortened"] is True,
               "%s bytes=%d" % (long_plans[0]["title"], len(long_plans[0]["title"].encode("utf-8"))))

        # ---- 载荷结构/版本规则 ----
        _check("payload structure validation",
               payload.validate_file(consts.LDR_NAME, ldr_asset)[0]
               and payload.validate_file(consts.UI_NAME, ui_asset)[0]
               and payload.validate_file(consts.LDR_NAME, b"not-a-gxld")[0] is False
               and payload.validate_file(consts.LUTS_NAME, fake_nlut(1))[0]
               and payload.validate_file(consts.LUTS_NAME, fake_nlut(1) + b"x")[0] is False
               and payload.validate_file(consts.UI_NAME, b"NVUI" + _u32(99) + _u32(12) + bytes(8))[0] is False)
        _check("payload version parsing",
               payload.try_parse_version("gx9-nova-v15.4") == [15, 4, 0]
               and payload.try_parse_version("NOVA GX9 v15.12.3") == [15, 12, 3]
               and payload.try_parse_version("官方固件 Ver. 1.5") is None
               and payload.default_lut_limit([15, 4, 0]) == 96
               and payload.default_lut_limit([15, 3, 0]) == 64)
        _check("payload info embedded",
               payload.get_ldr_info().data == ldr_asset and payload.get_ldr_info().source == "内置"
               and payload.get_ui_info().data == ui_asset
               and payload.get_luts_info().data == luts_asset
               and payload.get_luts_info().source == "内置")

        # ---- 本地目录动态识别（单固件 + 可选 NOVALUTS） ----
        local_new = out_dir / "NOVA GX9 v15.5"
        fsutil.ensure_dir(local_new)
        (local_new / consts.LDR_NAME).write_bytes(ldr_asset)
        (local_new / consts.UI_NAME).write_bytes(ui_asset)
        (local_new / consts.LUTS_NAME).write_bytes(luts_asset)
        (local_new / "SHA256SUMS.txt").write_text(
            "%s  GX9LDR.BIN\n%s *NOVAUI.BIN\n%s *NOVALUTS.BIN\n" % (
                consts.LDR_SHA, consts.UI_SHA, consts.LUTS_SHA), encoding="utf-8")
        payload.PayloadResolver.extra_search_roots = [str(out_dir)]
        payload.refresh()
        c = payload.PayloadResolver.resolve()
        _check("local dir discovered",
               c is not None and c.source.startswith("邻近目录")
               and c.version == [15, 5, 0] and c.verified is True
               and c.files.get(consts.LUTS_NAME) == luts_asset
               and route_mod.get().version == "NOVA GX9 v15.5 移植版"
               and route_mod.get().tag == "v15.5",
               "%s | %s" % (c.source if c else "none", c.version_label if c else ""))

        # 旧上游 Max 目录应被忽略（避免未移植版覆盖本项目固件）
        local_max = out_dir / "NOVA Max v15.9"
        fsutil.ensure_dir(local_max)
        (local_max / consts.LDR_NAME).write_bytes(fake_gxld())
        (local_max / consts.UI_NAME).write_bytes(fake_nvui())
        (local_max / consts.LUTS_NAME).write_bytes(fake_nlut(1))
        _check("legacy Max dir ignored", payload.try_load_dir(local_max) is None)

        # ---- 下载缓存动态识别（带 active 校验） ----
        # ---- 下载缓存动态识别（Max 新版本，带 active 校验） ----
        cache_dir = assets.update_root() / "payload"
        fsutil.ensure_dir(cache_dir)
        cache_ldr = fake_gxld(512)
        cache_ui = fake_nvui(512)
        cache_luts = fake_nlut(2)
        (cache_dir / consts.LDR_NAME).write_bytes(cache_ldr)
        (cache_dir / consts.UI_NAME).write_bytes(cache_ui)
        (cache_dir / consts.LUTS_NAME).write_bytes(cache_luts)
        (assets.update_root() / "active.txt").write_text(
            "tag=nova-gx9-v16.0\nname=NOVA GX9 v16.0\n"
            "ldr_sha=%s\nldr_size=%d\nui_sha=%s\nui_size=%d\nluts_sha=%s\nluts_size=%d\n"
            % (sha256_bytes(cache_ldr), len(cache_ldr), sha256_bytes(cache_ui), len(cache_ui),
               sha256_bytes(cache_luts), len(cache_luts)), encoding="utf-8")
        payload.PayloadResolver.extra_search_roots = []
        payload.refresh()
        c = payload.PayloadResolver.resolve()
        _check("cache discovered",
               c is not None and c.source == "已下载（缓存）" and c.files.get(consts.LDR_NAME) == cache_ldr
               and c.files.get(consts.LUTS_NAME) == cache_luts
               and route_mod.get().tag == "nova-gx9-v16.0"
               and c.version == [16, 0, 0], "%s | %s" % (c.source if c else "none", c.version_label if c else ""))
        # active 校验不通过时不被采用
        (cache_dir / consts.LDR_NAME).write_bytes(fake_gxld(600))
        payload.refresh()
        c_bad = payload.PayloadResolver.resolve()
        _check("cache rejects digest mismatch", c_bad is None or c_bad.files.get(consts.LDR_NAME) != fake_gxld(600))
        (assets.update_root() / "active.txt").unlink()
        payload.refresh()
        payload.PayloadResolver.extra_search_roots = []
        c = payload.PayloadResolver.resolve()
        _check("fallback embedded when no local/cache",
               c is not None and c.source == "内置" and c.embedded
               and c.files.get(consts.LUTS_NAME) == luts_asset
               and route_mod.get().version == consts.NOVA_VERSION,
               "%s | %s" % (c.source if c else "none", c.version_label if c else ""))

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
            fsutil.ensure_dir(card / "LUTS")
            (card / "LUTS" / "2.cube").write_bytes(b"old-cube")
            (card / "LUTS" / "5.S5L").write_bytes(b"old-s5l")
            (card / "LUTS" / ".DS_Store").write_bytes(b"junk")
            backup_dir = out_dir / "backup"
            copied, manifest = cardops.backup(card, backup_dir, True)
            _check("card backup with LUTS (skips .DS_Store)",
                   len(copied) == 3 and (backup_dir / "GX9LDR.BIN").is_file()
                   and (backup_dir / "LUTS" / "2.cube").is_file()
                   and not (backup_dir / "LUTS" / ".DS_Store").exists(),
                   "%d item(s)" % len(copied))
            cubes, s5l = cardops.lut_counts(card)
            _check("LUT counts/occupied slots",
                   cubes == 1 and s5l == 1 and cardops.occupied_slots(card) == [2, 5],
                   "%d cube / %d s5l" % (cubes, s5l))
            removed = cardops.clean_legacy(card)
            _check("card cleanup", len(removed) == 1 and not (card / "NOVAUI.CFG").exists(), ",".join(removed))
            payload.refresh()
            written = cardops.write_runtime(card, False)
            _check("runtime write without builtin LUTs", len(written) == 2
                   and equals_hash(written[0]["sha"], consts.LDR_SHA)
                   and equals_hash(written[1]["sha"], consts.UI_SHA)
                   and not (card / consts.LUTS_NAME).exists(),
                   short_hash(written[0]["sha"]) + " / " + short_hash(written[1]["sha"]))
            written3 = cardops.write_runtime(card, True)
            _check("runtime write with builtin LUTs", len(written3) == 3
                   and equals_hash(written3[2]["sha"], consts.LUTS_SHA)
                   and (card / consts.LUTS_NAME).is_file())
            written2 = cardops.write_runtime(card, False)
            _check("runtime write removes old NOVALUTS when unchecked",
                   len(written2) == 2 and not (card / consts.LUTS_NAME).exists())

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
            tx = CardTx.begin(card, "selftest 写卡事务")
            tx.write_bytes("GX9LDR.BIN", "tx-new-ldr".encode("utf-8"))
            tx.write_bytes("LUTS/9.cube", b"cube-data")
            tx.delete("NOVAUI.CFG")
            tx.commit()
            _check("tx write + commit",
                   (card / "GX9LDR.BIN").read_text(encoding="utf-8") == "tx-new-ldr"
                   and (card / "LUTS" / "9.cube").read_bytes() == b"cube-data"
                   and not (card / "NOVAUI.CFG").exists() and Path(tx.dir).is_dir(), tx.dir)
            tx2 = CardTx.begin(card, "selftest 回滚")
            tx2.write_bytes("GX9LDR.BIN", "will-rollback".encode("utf-8"))
            tx2.write_bytes("LUTS/10.cube", b"rollback")
            rb_err = tx2.rollback()
            _check("tx rollback restores old bytes",
                   not rb_err and (card / "GX9LDR.BIN").read_text(encoding="utf-8") == "tx-new-ldr"
                   and not (card / "LUTS" / "10.cube").exists(),
                   "ok" if not rb_err else ";".join(rb_err))
            ok_restore, restore_msg = CardTx.restore(tx.dir, card)
            _check("restore to pre-tx state",
                   ok_restore and (card / "GX9LDR.BIN").read_text(encoding="utf-8") == "before-tx"
                   and (card / "NOVAUI.CFG").read_text(encoding="utf-8") == "legacy-before-tx"
                   and not (card / "LUTS" / "9.cube").exists(), restore_msg)

            other_card = out_dir / "fake-sd-other"
            fsutil.ensure_dir(other_card)
            fake.register(other_card, label="OTHER", fs_type="EXFAT", uuid="OTHER-UUID")
            try:
                CardTx.restore(tx.dir, other_card)
                rejected = False
            except ToolError:
                rejected = True
            _check("restore rejects different volume identity", rejected)

            _check("whitelist rules",
                   not CardTx.is_whitelisted("../evil.txt")
                   and not CardTx.is_whitelisted("GX9CFG.TXT")
                   and not CardTx.is_whitelisted("LUTS/.hidden.cube")
                   and not CardTx.is_whitelisted("LUTS/bad.vlt")
                   and CardTx.is_whitelisted("LUTS/My LUT.cube")
                   and CardTx.is_whitelisted("LUTS/a.CUB")
                   and CardTx.is_whitelisted("LUTS/64.S5L")
                   and not CardTx.is_whitelisted("LUTS/65.S5L")
                   and CardTx.is_whitelisted("LUTS/S5L.TXT")
                   and CardTx.is_whitelisted("GX9LDR.BIN")
                   and CardTx.is_whitelisted("GX7M3V15.bin"))
            jp_tx = CardTx.begin(card, "selftest JP boot write")
            jp_tx.write_bytes("GX7M3V15.bin", b"GXLD")
            jp_tx.commit()
            _check("JP boot firmware write target",
                   (card / "GX7M3V15.bin").is_file()
                   and (card / "GX9LDR.BIN").read_text(encoding="utf-8") == "before-tx")
            rename_card = out_dir / "fake-sd-rename"
            if rename_card.exists():
                shutil.rmtree(rename_card)
            fsutil.ensure_dir(rename_card)
            fake.register(rename_card, label="RENAMECARD", fs_type="EXFAT", uuid="RENAME-UUID-0003")
            (rename_card / "GX9__V15.bin").write_text("boot-rename-bytes", encoding="utf-8")
            rename_tx = cardops.rename_boot_file(rename_card, "GX9__V15.bin", "GX7M3V15.bin")
            _check("auto rename boot firmware to JP filename",
                   (rename_card / "GX7M3V15.bin").is_file()
                   and not (rename_card / "GX9__V15.bin").exists()
                   and (rename_card / "GX7M3V15.bin").read_text(encoding="utf-8") == "boot-rename-bytes"
                   and Path(rename_tx).is_dir(), rename_tx)
            rename_tx2 = cardops.rename_boot_file(rename_card, "GX7M3V15.bin", "GX9__V15.bin")
            _check("auto rename boot firmware back to standard filename",
                   (rename_card / "GX9__V15.bin").is_file()
                   and not (rename_card / "GX7M3V15.bin").exists()
                   and (rename_card / "GX9__V15.bin").read_text(encoding="utf-8") == "boot-rename-bytes"
                   and Path(rename_tx2).is_dir(), rename_tx2)
        finally:
            set_tx_root_override(None)
            volumes.set_test_backend(None)

        # ---- macOS 卷探测（用假的 diskutil 输出验证解析与过滤规则） ----
        _check("filesystem normalize",
               volumes.normalize_fs("exfat", "ExFAT") == "EXFAT"
               and volumes.normalize_fs("msdos", "MS-DOS FAT32") == "FAT32"
               and volumes.normalize_fs("apfs", "APFS") == "")
        vol_dir = fsutil.ensure_dir(out_dir / "mac-volume")
        mb = volumes.MacVolumeBackend()
        orig_is_macos = volumes.is_macos
        volumes.is_macos = lambda: False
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
        payload.refresh()
        payload.PayloadResolver.extra_search_roots = []
        shutil.rmtree(assets.update_root() / "payload", ignore_errors=True)
        try:
            (assets.update_root() / "active.txt").unlink()
        except OSError:
            pass
        payload.refresh()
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
        rel_missing = {"tag": "gx9-nova-v99.0", "name": "missing",
                       "assets": [{"name": consts.LDR_NAME, "size": 1, "url": "x", "sha": "4" * 64}]}
        avail_missing, detail_missing = update.is_update_available(rel_missing)
        _check("update check requires LDR+UI", not avail_missing and consts.UI_NAME in detail_missing, detail_missing)

        # ---- 更新日志资源 ----
        intro, entries = update and __import__("gx9mac.releasenotes", fromlist=["x"]).read_intro()
        _check("embedded changelog parsed",
               isinstance(intro, str) and len(entries) >= 5
               and any(e["heading"].startswith("v15.4") for e in entries),
               "%d entries" % len(entries))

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
    finally:
        payload.PayloadResolver.extra_search_roots = old_extras
        assets._update_root_cache = old_update_root
        payload.reset_cache_for_tests()
