# -*- coding: utf-8 -*-
import shutil
import tempfile
import unittest
from pathlib import Path

from gx9tool import assets, service
from gx9tool.tests.helpers import make_anchor, sha256_bytes, write


class AssetsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-assets-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_default_catalog_anchors_sane(self):
        cat = assets.DEFAULT_CATALOG
        shas = set()
        for a in cat.anchors:
            self.assertRegex(a.sha256, r"^[0-9a-f]{64}$")
            self.assertGreater(a.size, 0)
            self.assertTrue(a.key)
            shas.add((a.key, a.sha256))
            self.assertNotIn(a.sha256, shas - {(a.key, a.sha256)})
        self.assertGreaterEqual(len(cat.anchors_for("GX9LDR.BIN")), 5)
        self.assertEqual(len(cat.anchors_for("GX9__V15.bin")), 2)
        runtime = cat.anchors_for("GX9LDR.BIN")
        unified = [a for a in runtime if a.sha256.startswith("1c1fb91e")]
        self.assertEqual(len(unified), 1)
        self.assertFalse(unified[0].requires_novaluts)
        prev = [a for a in runtime if a.sha256.startswith("0989925c")]
        self.assertEqual(len(prev), 1)
        self.assertFalse(prev[0].requires_novaluts)
        v2 = [a for a in runtime if a.sha256.startswith("8448c9ae")]
        self.assertEqual(len(v2), 1)
        self.assertTrue(v2[0].verified_hw)
        self.assertTrue(v2[0].requires_novaluts)
        newest_ldr = [a for a in runtime if a.sha256.startswith("355bb137")]
        self.assertEqual(len(newest_ldr), 1)
        self.assertTrue(newest_ldr[0].verified_hw)
        self.assertFalse(newest_ldr[0].requires_novaluts)
        prev_ldr = [a for a in runtime if a.sha256.startswith("c55b8ddd")]
        self.assertEqual(len(prev_ldr), 1)
        self.assertTrue(prev_ldr[0].verified_hw)
        self.assertFalse(prev_ldr[0].requires_novaluts)
        newest_ui = [a for a in cat.anchors_for("NOVAUI.BIN") if a.sha256.startswith("fbc83da5")]
        self.assertEqual(len(newest_ui), 1)
        self.assertTrue(newest_ui[0].verified_hw)
        kinds = {a.sha256[:8]: a.kind for a in cat.anchors}
        self.assertEqual(kinds["e74d9bc9"], "boot")
        self.assertEqual(kinds["c08354c9"], "official")

    def test_check_file_ok_unknown_missing(self):
        data = b"hello-ldr" * 10
        f = write(self.tmp / "GX9LDR.BIN", data)
        cat = assets.AssetCatalog(anchors=(make_anchor("GX9LDR.BIN", data),))
        chk = assets.check_file("GX9LDR.BIN", f, cat)
        self.assertTrue(chk.ok)
        self.assertEqual(chk.size, len(data))
        self.assertEqual(chk.sha256, sha256_bytes(data))
        self.assertIsNotNone(chk.anchor)

        # 未知内容
        f2 = write(self.tmp / "other.bin", b"other")
        chk2 = assets.check_file("GX9LDR.BIN", f2, cat)
        self.assertEqual(chk2.status, "unknown")
        self.assertEqual(chk2.sha256, sha256_bytes(b"other"))
        self.assertIsNone(chk2.anchor)

        # 缺失
        chk3 = assets.check_file("GX9LDR.BIN", self.tmp / "nope.bin", cat)
        self.assertEqual(chk3.status, "missing")
        self.assertFalse(chk3.exists)

        # 未提供
        chk4 = assets.check_file("NOVAUI.BIN", None, cat)
        self.assertEqual(chk4.status, "missing")

        # 目录不是普通文件
        d = self.tmp / "adir"
        d.mkdir()
        chk5 = assets.check_file("GX9LDR.BIN", d, cat)
        self.assertEqual(chk5.status, "unreadable")

    def test_check_set_and_catalog_find(self):
        a = b"A" * 32
        b = b"B" * 48
        fa = write(self.tmp / "GX9LDR.BIN", a)
        fb = write(self.tmp / "NOVAUI.BIN", b)
        cat = assets.AssetCatalog(anchors=(make_anchor("GX9LDR.BIN", a), make_anchor("NOVAUI.BIN", b, kind="ui")))
        out = assets.check_set({"GX9LDR.BIN": fa, "NOVAUI.BIN": fb, "NOVALUTS.BIN": None}, cat)
        self.assertTrue(out["GX9LDR.BIN"].ok)
        self.assertTrue(out["NOVAUI.BIN"].ok)
        self.assertEqual(out["NOVALUTS.BIN"].status, "missing")
        self.assertEqual(cat.by_sha(sha256_bytes(a)).key, "GX9LDR.BIN")

    @unittest.skipUnless((service.REPO_ROOT / "out" / "card-nova-gx9-v12" / "NOVAUI.BIN").is_file(),
                         "本地 out/ 资产不在")
    def test_default_anchors_match_local_assets(self):
        checks = {
            "NOVAUI.BIN": service.REPO_ROOT / "out" / "card-nova-gx9-v12" / "NOVAUI.BIN",
            "NOVALUTS.BIN": service.REPO_ROOT / "out" / "card-nova-gx9-v12" / "NOVALUTS.BIN",
        }
        unified = service.REPO_ROOT / "out" / "card-s5l-unified-20261215" / "GX9LDR.BIN"
        if unified.is_file():
            checks["GX9LDR.BIN"] = unified
        for key, path in checks.items():
            chk = assets.check_file(key, path)
            self.assertTrue(chk.ok, f"{key}: {chk.message}")


if __name__ == "__main__":
    unittest.main()
