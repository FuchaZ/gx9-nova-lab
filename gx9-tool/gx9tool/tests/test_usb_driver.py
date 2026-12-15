# -*- coding: utf-8 -*-
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from gx9tool import usb_driver as ud
from gx9tool.errors import ConfirmationError, Gx9ToolError, SafetyError


def _dev(status="OK", pc=0, svc="WinUSB", cls="USBDevice"):
    return {"Status": status, "Class": cls, "FriendlyName": "Lumix DC-GX9 (service)",
            "ProblemCode": pc, "Service": svc}


class ClassifyTest(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(ud.classify_devices([]).code, "absent")
        st = ud.classify_devices([_dev()])
        self.assertEqual(st.code, "ready")
        self.assertTrue(st.is_ready)
        self.assertFalse(st.can_install)

        st = ud.classify_devices([_dev("Error", 28, "")])
        self.assertEqual(st.code, "missing_driver")
        self.assertTrue(st.can_install)
        self.assertTrue(any("Zadig" in h for h in st.hints))

        st = ud.classify_devices([_dev("Unknown", 0, "")])
        self.assertEqual(st.code, "missing_driver")

        st = ud.classify_devices([_dev("OK", 0, "usbccgp", cls="USB")])
        self.assertEqual(st.code, "other_driver")
        self.assertFalse(st.can_install)
        self.assertTrue(any("不要盲目替换" in h for h in st.hints))

        st = ud.classify_devices([_dev("OK", 0, "SomeVendorDriver")])
        self.assertEqual(st.code, "other_driver")

        st = ud.classify_devices([_dev("Error", 10, "WinUSB")])
        self.assertEqual(st.code, "device_error")

        st = ud.classify_devices([_dev(), _dev()])
        self.assertEqual(st.code, "multiple")
        self.assertEqual(st.device_count, 2)

        d = ud.classify_devices([]).to_dict()
        json.dumps(d)

    def test_none_and_string_problem_codes(self):
        st = ud.classify_devices([{"Status": "Error", "ProblemCode": "28", "Service": None,
                                   "Class": "", "FriendlyName": ""}])
        self.assertEqual(st.code, "missing_driver")
        self.assertEqual(st.problem_code, 28)
        st2 = ud.classify_devices([{"Status": "OK", "ProblemCode": None, "Service": "winusb"}])
        self.assertEqual(st2.code, "ready")

    def test_parse_pnp_json_and_strip_instance_id(self):
        self.assertEqual(ud.parse_pnp_json(""), [])
        self.assertEqual(ud.parse_pnp_json("[]"), [])
        one = {"Status": "OK", "Class": "USBDevice", "FriendlyName": "GX9", "ProblemCode": 0,
               "Service": "WinUSB", "InstanceId": "USB\\VID_04DA&PID_2370\\SECRETSERIAL"}
        parsed = ud.parse_pnp_json(json.dumps(one))
        self.assertEqual(len(parsed), 1)
        self.assertNotIn("InstanceId", parsed[0])
        self.assertNotIn("SECRETSERIAL", json.dumps(parsed))
        parsed2 = ud.parse_pnp_json(json.dumps([one, one]))
        self.assertEqual(len(parsed2), 2)
        with self.assertRaises(ValueError):
            ud.parse_pnp_json("not json")


class DetectTest(unittest.TestCase):
    def test_detect_uses_powershell_and_classifies(self):
        seen = {}

        def runner(cmd, timeout):
            seen["cmd"] = cmd
            seen["timeout"] = timeout
            return 0, json.dumps([_dev()]), ""

        st = ud.detect_usb_driver(runner=runner, platform="nt")
        self.assertEqual(st.code, "ready")
        joined = " ".join(seen["cmd"])
        self.assertIn("Get-PnpDevice", joined)
        self.assertIn("VID_04DA&PID_2370", joined)
        for forbidden in ("Set-", "Remove-", "Disable-", "pnputil"):
            self.assertNotIn(forbidden, joined)
        self.assertNotIn("InstanceId", json.dumps(st.to_dict()))

    def test_absent_and_unknown_cases(self):
        st = ud.detect_usb_driver(runner=lambda c, t: (0, "[]", ""), platform="nt")
        self.assertEqual(st.code, "absent")
        st = ud.detect_usb_driver(runner=lambda c, t: (1, "", "boom"), platform="nt")
        self.assertEqual(st.code, "unknown")
        st = ud.detect_usb_driver(runner=lambda c, t: (0, "not json", ""), platform="nt")
        self.assertEqual(st.code, "unknown")

        def raising(cmd, timeout):
            raise OSError("powershell missing")

        st = ud.detect_usb_driver(runner=raising, platform="nt")
        self.assertEqual(st.code, "unknown")

    def test_non_windows_unsupported(self):
        called = []
        st = ud.detect_usb_driver(runner=lambda c, t: called.append(1) or (0, "[]", ""), platform="linux")
        self.assertEqual(st.code, "unsupported")
        self.assertEqual(called, [])

    def test_format(self):
        text = ud.format_driver_status(ud.classify_devices([]))
        self.assertIn("04DA:2370", text)


class ZadigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-zadig-"))
        self.repo = self.tmp / "repo"
        (self.repo / "tools" / "zadig").mkdir(parents=True)
        self.cache = self.tmp / "cache"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _norm(self, c):
        self.assertIsNotNone(c)
        self.assertEqual(c.sha256, hashlib.sha256(c.path.read_bytes()).hexdigest())
        self.assertEqual(c.size, c.path.stat().st_size)

    def test_find_order(self):
        tools_exe = self.repo / "tools" / "zadig" / "zadig.exe"
        tools_exe.write_bytes(b"tools-zadig")
        self._norm(ud.find_zadig(repo_root=self.repo, env={}, cache_dir=self.cache))
        env_exe = self.tmp / "env_zadig.exe"
        env_exe.write_bytes(b"env-zadig")
        c = ud.find_zadig(repo_root=self.repo, env={"GX9TOOL_ZADIG": str(env_exe)}, cache_dir=self.cache)
        self.assertEqual(c.path, env_exe)
        self.assertIn("环境变量", c.source)
        explicit = self.tmp / "explicit.exe"
        explicit.write_bytes(b"explicit-zadig")
        c2 = ud.find_zadig(repo_root=self.repo, explicit=explicit, env={"GX9TOOL_ZADIG": str(env_exe)},
                           cache_dir=self.cache)
        self.assertEqual(c2.path, explicit)
        with self.assertRaises(Gx9ToolError):
            ud.find_zadig(repo_root=self.repo, explicit=self.tmp / "missing.exe")
        self.cache.mkdir(parents=True, exist_ok=True)
        cache_exe = self.cache / "zadig.exe"
        cache_exe.write_bytes(b"cache-zadig")
        tools_exe.unlink()
        c3 = ud.find_zadig(repo_root=self.repo, env={}, cache_dir=self.cache)
        self.assertEqual(c3.path, cache_exe)
        cache_exe.unlink()
        self.assertIsNone(ud.find_zadig(repo_root=self.repo, env={}, cache_dir=self.cache))

    def test_manifest_validation(self):
        good = {"sources": [{"url": "https://example.test/zadig.exe", "sha256": "a" * 64,
                             "size": 1234, "note": "test"}]}
        p = self.tmp / "good.json"
        p.write_text(json.dumps(good), encoding="utf-8")
        srcs = ud.load_zadig_manifest(p)
        self.assertEqual(len(srcs), 1)
        self.assertEqual(srcs[0]["sha256"], "a" * 64)
        for bad in (
            {"sources": [{"url": "http://example.test/z.exe", "sha256": "a" * 64}]},
            {"sources": [{"url": "https://example.test/z.exe", "sha256": "xyz"}]},
            {"sources": []},
            [],
        ):
            bp = self.tmp / "bad.json"
            bp.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(Gx9ToolError):
                ud.load_zadig_manifest(bp)
        with self.assertRaises(Gx9ToolError):
            ud.load_zadig_manifest(self.tmp / "absent.json")

    def test_download_hash_and_guards(self):
        data = b"zadig-binary-content" * 100
        sha = hashlib.sha256(data).hexdigest()
        dest = self.tmp / "drivers"
        # 未确认
        with self.assertRaises(ConfirmationError):
            ud.download_zadig("https://example.test/z.exe", sha, dest_dir=dest, confirmed=False,
                              opener=lambda u: io.BytesIO(data))
        # 非 https
        with self.assertRaises(SafetyError):
            ud.download_zadig("http://example.test/z.exe", sha, dest_dir=dest, confirmed=True,
                              opener=lambda u: io.BytesIO(data))
        # 哈希不符 → 丢弃
        wrong = "0" * 64
        with self.assertRaises(SafetyError):
            ud.download_zadig("https://example.test/z.exe", wrong, dest_dir=dest, confirmed=True,
                              opener=lambda u: io.BytesIO(data))
        self.assertFalse((dest / "zadig.exe").exists())
        self.assertFalse((dest / "zadig.exe.part").exists())
        # 匹配
        c = ud.download_zadig("https://example.test/z.exe", sha, dest_dir=dest, confirmed=True,
                              opener=lambda u: io.BytesIO(data), expected_size=len(data))
        self.assertEqual(c.sha256, sha)
        self.assertEqual((dest / "zadig.exe").read_bytes(), data)
        self.assertIn("下载", c.source)
        # 超出大小上限
        with self.assertRaises(SafetyError):
            ud.download_zadig("https://example.test/z.exe", sha, dest_dir=self.tmp / "d2", confirmed=True,
                              opener=lambda u: io.BytesIO(data), max_bytes=10)
        # 大小不符
        with self.assertRaises(SafetyError):
            ud.download_zadig("https://example.test/z.exe", sha, dest_dir=self.tmp / "d3", confirmed=True,
                              opener=lambda u: io.BytesIO(data), expected_size=len(data) + 1)


class InstallFlowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gx9tool-test-install-"))
        self.zadig = self.tmp / "zadig.exe"
        self.zadig.write_bytes(b"fake-zadig-for-orchestration-test")
        self.sha = hashlib.sha256(self.zadig.read_bytes()).hexdigest()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _missing(self):
        return ud.classify_devices([_dev("Error", 28, "")])

    def _ready(self):
        return ud.classify_devices([_dev()])

    def test_confirmation_and_state_guards(self):
        with self.assertRaises(ConfirmationError):
            ud.install_driver_via_zadig(self._missing(), self.zadig, confirmed=False)
        launched = []
        res = ud.install_driver_via_zadig(self._ready(), self.zadig, confirmed=True,
                                          launcher=lambda p: launched.append(p))
        self.assertTrue(res.ok)
        self.assertEqual(res.code, "already_ready")
        self.assertFalse(res.launched)
        self.assertEqual(launched, [])
        with self.assertRaises(SafetyError):
            ud.install_driver_via_zadig(ud.classify_devices([]), self.zadig, confirmed=True)
        with self.assertRaises(SafetyError):
            ud.install_driver_via_zadig(ud.classify_devices([_dev("OK", 0, "usbccgp")]), self.zadig, confirmed=True)
        with self.assertRaises(SafetyError):
            ud.install_driver_via_zadig(self._missing(), self.zadig, confirmed=True, expected_sha256="0" * 64,
                                        launcher=lambda p: launched.append(p))
        self.assertEqual(launched, [])

    def test_launch_and_poll_until_ready(self):
        events = []

        def launcher(p):
            events.append(("launch", Path(p).name))

        seq = iter([self._missing(), self._missing(), self._ready()])

        def probe():
            events.append(("probe", None))
            return next(seq)

        res = ud.install_driver_via_zadig(self._missing(), self.zadig, confirmed=True, launcher=launcher,
                                          probe=probe, sleep_fn=lambda s: events.append(("sleep", s)),
                                          wait_seconds=10, poll_interval=1.0)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(res.code, "ready")
        self.assertTrue(res.launched)
        self.assertEqual(res.zadig_sha256, self.sha)
        self.assertEqual(events[0], ("launch", "zadig.exe"))
        self.assertEqual(sum(1 for e in events if e[0] == "probe"), 3)
        self.assertEqual(sum(1 for e in events if e[0] == "sleep"), 2)

    def test_poll_timeout(self):
        res = ud.install_driver_via_zadig(self._missing(), self.zadig, confirmed=True,
                                          launcher=lambda p: None, probe=self._missing,
                                          sleep_fn=lambda s: None, wait_seconds=0.2, poll_interval=0.1)
        self.assertFalse(res.ok)
        self.assertEqual(res.code, "timeout")
        self.assertTrue(res.launched)
        self.assertGreater(res.waited_seconds, 0)

    def test_launch_failure(self):
        def launcher(p):
            raise OSError("cannot start")

        res = ud.install_driver_via_zadig(self._missing(), self.zadig, confirmed=True, launcher=launcher,
                                          probe=self._ready, sleep_fn=lambda s: None)
        self.assertFalse(res.ok)
        self.assertEqual(res.code, "launch_failed")
        self.assertFalse(res.launched)

    def test_missing_zadig_file(self):
        with self.assertRaises(Gx9ToolError):
            ud.install_driver_via_zadig(self._missing(), self.tmp / "nope.exe", confirmed=True)

    def test_driver_steps_include_hash(self):
        cand = ud.find_zadig(repo_root=self.tmp, explicit=self.zadig, cache_dir=self.tmp / "c")
        steps = ud.driver_steps(self._missing(), cand)
        self.assertTrue(any(self.sha[:16] in s for s in steps))


if __name__ == "__main__":
    unittest.main()
