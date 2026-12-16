# -*- coding: utf-8 -*-
"""分享包目录自动识别与首次安装就绪状态测试（只读、不使用真实 SD 卡）。"""

import shutil
import tempfile
import unittest
from pathlib import Path

from gx9tool import policy, service
from gx9tool.tests.helpers import write


class SharePackageImportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-share-"))
        self.root = self.tmp / "gx9nova所需文件分享"
        self.root.mkdir()
        write(self.root / "GX9LDR.BIN", b"ldr")
        write(self.root / "NOVAUI.BIN", b"ui")
        boot_dir = self.root / "首次安装-引导层"
        write(boot_dir / "GX9__V15.bin", b"boot-fw")
        write(boot_dir / policy.POLICY_SCRIPT_NAME, b"#!/usr/bin/env python3\n")
        off_dir = self.root / "官方固件-v1.5-原厂（仅相机低于v1.5时需要）"
        write(off_dir / "GX9__V15.bin", b"official-fw")
        cubes = self.root / "★精选胶片模拟Lut（基于标准）小红书@胡子"
        write(cubes / "A.cube", b"cube-a")
        write(cubes / "B.cube", b"cube-b")
        write(self.root / "可选-LUT烘焙工具" / "bake_s5l_gx9.py", b"print('x')")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_import_share_package_maps_all_assets(self):
        ap = service.import_share_package(self.root)
        self.assertEqual(ap.ldr, self.root / "GX9LDR.BIN")
        self.assertEqual(ap.ui, self.root / "NOVAUI.BIN")
        self.assertEqual(ap.bootfw, self.root / "首次安装-引导层" / "GX9__V15.bin")
        self.assertEqual(ap.policy_script, self.root / "首次安装-引导层" / policy.POLICY_SCRIPT_NAME)
        self.assertEqual(ap.official_fw, self.root / "官方固件-v1.5-原厂（仅相机低于v1.5时需要）" / "GX9__V15.bin")
        self.assertEqual(ap.cubes_dir, self.root / "★精选胶片模拟Lut（基于标准）小红书@胡子")

    def test_import_accepts_parent_or_child_folder(self):
        parent = service.import_share_package(self.tmp)
        self.assertEqual(parent.ldr, self.root / "GX9LDR.BIN")
        self.assertEqual(parent.bootfw, self.root / "首次安装-引导层" / "GX9__V15.bin")
        child = service.import_share_package(self.root / "首次安装-引导层")
        self.assertEqual(child.policy_script, self.root / "首次安装-引导层" / policy.POLICY_SCRIPT_NAME)
        self.assertEqual(child.bootfw, self.root / "首次安装-引导层" / "GX9__V15.bin")

    def test_guess_default_assets_uses_share_layout_when_repo_is_share(self):
        ap = service.guess_default_assets(self.root)
        self.assertEqual(ap.ldr, self.root / "GX9LDR.BIN")
        self.assertEqual(ap.ui, self.root / "NOVAUI.BIN")
        self.assertEqual(ap.bootfw, self.root / "首次安装-引导层" / "GX9__V15.bin")
        self.assertEqual(ap.policy_script, self.root / "首次安装-引导层" / policy.POLICY_SCRIPT_NAME)
        self.assertEqual(ap.cubes_dir, self.root / "★精选胶片模拟Lut（基于标准）小红书@胡子")

    def test_verify_assets_reports_first_install_fields_even_if_not_anchor_ok(self):
        ap = service.import_share_package(self.root)
        rep = service.verify_assets(ap)
        self.assertIn("first_install", rep)
        self.assertFalse(rep["first_install"]["ready"])  # 测试文件是合成字节，不在锚点表
        self.assertEqual(rep["cubes_dir"], str(ap.cubes_dir))

    def test_missing_folder_raises(self):
        with self.assertRaises(Exception):
            service.import_share_package(self.tmp / "not-exist")


if __name__ == "__main__":
    unittest.main()
