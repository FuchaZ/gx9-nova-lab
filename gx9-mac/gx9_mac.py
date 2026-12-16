#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NOVA GX9 固件刷入助手（macOS 版）入口。

用法：
  gx9_mac.py                      打开图形向导
  gx9_mac.py --selftest [目录]    离线自测（不碰真实 SD 卡/网络）
  gx9_mac.py --uitest [目录]      界面冒烟测试（遍历所有页面并截图）
  gx9_mac.py --hash 文件
  gx9_mac.py --bake in.cube out.S5L [标题]
  gx9_mac.py --policy GX9F.TXT
  gx9_mac.py --updatecheck | --updatedl
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from gx9mac import assets, consts, fsutil, lut, policy  # noqa: E402


def main(argv=None) -> int:
    try:
        if sys.stdout is not None:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if sys.stderr is not None:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    args = list(sys.argv[1:] if argv is None else argv)
    cmd = args[0].lower() if args else ""

    if cmd in ("--selftest", "/selftest"):
        from gx9mac import selftest
        return selftest.run(args[1:])

    if cmd in ("--uitest", "/uitest"):
        from gx9mac import uitest
        return uitest.run(args[1:])

    if cmd in ("--hash", "/hash") and len(args) > 1:
        try:
            print(fsutil.sha256_file(args[1]))
            return 0
        except Exception as ex:  # noqa: BLE001
            print("ERROR " + str(ex))
            return 1

    if cmd in ("--bake", "/bake") and len(args) > 2:
        try:
            cube = lut.read_cube(args[1])
            title = args[3] if len(args) > 3 else None
            blob = lut.make_s5l(cube, title, 17, cube.photo_style)
            Path(args[2]).parent.mkdir(parents=True, exist_ok=True)
            Path(args[2]).write_bytes(blob)
            print("OK %d" % len(blob))
            return 0
        except Exception as ex:  # noqa: BLE001
            print("ERROR " + str(ex))
            return 1

    if cmd in ("--policy", "/policy") and len(args) > 1:
        try:
            v = policy.verify(args[1])
            loc = policy.locate(args[1])
            for line in v["lines"]:
                print(line)
            print()
            for line in loc["lines"]:
                print(line)
            if not loc["found"]:
                print(loc["verdict"])
            return 0 if v["ok"] else 1
        except Exception as ex:  # noqa: BLE001
            print("ERROR " + str(ex))
            return 1

    if cmd in ("--updatecheck", "/updatecheck"):
        try:
            from gx9mac import update
            rel = update.check_latest()
            avail, detail = update.is_update_available(rel)
            print("tag=" + rel["tag"])
            print("name=" + rel["name"])
            print("published=" + rel["published_at"])
            for a in rel["assets"]:
                print("asset=%s|%d|%s" % (a["name"], a["size"], a["sha"]))
            print("available=" + ("1" if avail else "0"))
            print("detail=" + detail)
            return 0
        except Exception as ex:  # noqa: BLE001
            print("ERROR " + str(ex))
            return 1

    if cmd in ("--updatedl", "/updatedl"):
        try:
            from gx9mac import update
            rel = update.check_latest()
            msg = update.download_payload(rel, lambda s: print(s, flush=True))
            print(msg)
            return 0
        except Exception as ex:  # noqa: BLE001
            print("ERROR " + str(ex))
            return 1

    if cmd in ("--help", "-h", "/?"):
        print(__doc__)
        return 0

    from gx9mac import ui
    return ui.run_gui()


if __name__ == "__main__":
    sys.exit(main())
