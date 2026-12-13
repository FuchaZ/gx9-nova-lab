#!/usr/bin/env python3
"""离线解出 postboot1 全长明文，落到 out/openvg-probe/（不进 out/fw15，避免与主会话产物冲突）。

复用 tools/fw15_extract.py 的 records() 与 .nova-src/installer/gx80inst/aes5.py，
用 UPD 目录里签过名的 sha256 自校验 —— 校验不过就报错，绝不"大概能用"。
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / ".nova-src" / "installer" / "gx80inst"))

import fw15_extract as FE  # noqa: E402
import aes5  # noqa: E402

OUT = Path(__file__).resolve().parent


def main():
    data = FE.PKG.read_bytes()
    if not aes5.selftest():
        raise SystemExit("aes5 自检失败")
    ents = FE.records(data)
    key = bytes.fromhex(FE.KEY_HEX)
    want = sys.argv[1:] or ["postboot1"]
    for e in ents:
        if e["name"] not in want:
            continue
        raw = data[e["file_offset"]:e["file_offset"] + e["size"]]
        plain = aes5.cbc(raw, key, bytes.fromhex(e["iv"]), encrypt=False, rounds=5)
        got = hashlib.sha256(plain).hexdigest()
        ok = got == e["sha256"]
        print(f"{e['name']:12} {e['size']:>10,} B  {'OK' if ok else 'BAD'}")
        if not ok:
            print(f"  期望 {e['sha256']}")
            print(f"  实得 {got}")
            return 1
        dst = OUT / f"{e['name']}.bin"
        dst.write_bytes(plain)
        print(f"  -> {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
