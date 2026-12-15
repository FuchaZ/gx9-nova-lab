# -*- coding: utf-8 -*-
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gx9tool import policy, service
from gx9tool.errors import SafetyError
from gx9tool.tests.helpers import make_eeprom_dump, make_structural_txt, write

REAL_SCRIPT = policy.find_policy_script(service.REPO_ROOT)


class PolicyUnitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-policy-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_parse_policy_byte(self):
        self.assertEqual(policy.parse_policy_byte("    policy byte : 0x01  (1 = accept unsigned)"), 1)
        self.assertEqual(policy.parse_policy_byte("    policy byte : 0x00  (factory)"), 0)
        self.assertIsNone(policy.parse_policy_byte("nothing"))

    def test_sanitize_filters_dump_rows_and_paths(self):
        text = "\n".join([
            "file          : C:\\Users\\alice\\docs\\GX9F.TXT",
            "H000 0001,0002,0003,0004,0005,0006,0007,0008,0009,000a,000b,000c,000d,000e,000f,0010,",
            "    area        : FIX",
            "    policy byte : 0x01  (1 = accept unsigned)",
            "VERDICT: policy word located.",
            "L0 L1 L2 L3 L4 L5",
        ])
        out = policy.sanitize_policy_output(text)
        joined = "\n".join(out)
        self.assertNotIn("H000 0001", joined)
        self.assertNotIn("L0 L1", joined)
        self.assertNotIn("alice", joined)
        self.assertIn("policy byte", joined)
        self.assertIn("VERDICT", joined)
        self.assertIn("area", joined)

    def test_find_script_explicit_and_env(self):
        fake = write(self.tmp / "custom_policy.py", b"print('x')")
        self.assertEqual(policy.find_policy_script(self.tmp, explicit=fake), fake)
        self.assertIsNone(policy.find_policy_script(self.tmp, explicit=self.tmp / "missing.py"))
        with mock.patch.dict(os.environ, {"GX9TOOL_POLICY_SCRIPT": str(fake)}):
            self.assertEqual(policy.find_policy_script(self.tmp), fake)

    def test_script_info_unknown_and_missing(self):
        fake = write(self.tmp / "whatever.py", b"print('stub')")
        info = policy.script_info(fake)
        self.assertEqual(info["size"], len(b"print('stub')"))
        self.assertFalse(info["known"])
        with self.assertRaises(SafetyError):
            policy.script_info(self.tmp / "nope.py")

    def test_missing_script_raises(self):
        dump = make_structural_txt(self.tmp / "GX9F.TXT")
        with self.assertRaises(SafetyError):
            policy.verify_dump(self.tmp / "nope.py", dump)


@unittest.skipUnless(REAL_SCRIPT is not None, "找不到外部 policy 解锁脚本（用户自备，不在本仓库）")
class PolicyIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-policy-real-"))
        self.master = make_eeprom_dump(self.tmp / "master" / "GX9F.TXT", policy_word=0x0000)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_verify_locate_emit_flow(self):
        res = policy.verify_dump(REAL_SCRIPT, self.master)
        self.assertTrue(res.ok, res.message + " | " + " / ".join(res.details))
        loc = policy.locate_policy(REAL_SCRIPT, self.master)
        self.assertTrue(loc.ok, loc.message)
        self.assertEqual(loc.policy_value, 0)
        out = self.tmp / "GX9F_policy1.txt"
        em = policy.emit_edited(REAL_SCRIPT, self.master, out)
        self.assertTrue(em.ok, em.message)
        self.assertTrue(out.is_file())
        self.assertEqual(em.policy_value, 1)
        a, b = self.master.read_bytes(), out.read_bytes()
        self.assertEqual(len(a), len(b))
        diff = sum(1 for x, y in zip(a, b) if x != y)
        self.assertGreater(diff, 0)
        self.assertLessEqual(diff, 4)
        loc2 = policy.locate_policy(REAL_SCRIPT, out)
        self.assertEqual(loc2.policy_value, 1)

    def test_prepare_unlocked_gx9f(self):
        out_dir = self.tmp / "out"
        res = policy.prepare_unlocked_gx9f(REAL_SCRIPT, self.master, out_dir)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(res.policy_value, 1)
        self.assertEqual(res.output_path.name, "GX9F_policy1.txt")
        self.assertTrue(res.output_path.is_file())
        joined = "\n".join(res.details)
        # 摘要里不包含 EEPROM 数据行
        for line in res.details:
            stripped = line.lstrip()
            if stripped.startswith("H") and "," in stripped:
                self.assertLess(stripped.count(","), 4, line)

    def test_prepare_refuses_unlocked_or_uncovered_master(self):
        unlocked = make_eeprom_dump(self.tmp / "unlocked" / "GX9F.TXT", policy_word=0x0001)
        res = policy.prepare_unlocked_gx9f(REAL_SCRIPT, unlocked, self.tmp / "o2")
        self.assertFalse(res.ok)
        self.assertIn("0x01", res.message)
        small = make_eeprom_dump(self.tmp / "small" / "GX9F.TXT", nwords=0x100)
        loc = policy.locate_policy(REAL_SCRIPT, small)
        self.assertFalse(loc.ok)
        res2 = policy.prepare_unlocked_gx9f(REAL_SCRIPT, small, self.tmp / "o3")
        self.assertFalse(res2.ok)


if __name__ == "__main__":
    unittest.main()
