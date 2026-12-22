#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NOVA GX9 固件刷入助手（macOS 版）入口。

用法：
  gx9_mac.py                      打开图形向导
  gx9_mac.py --preview            打开预览/演示模式（不写卡）
  gx9_mac.py --selftest [目录]    离线自测（不碰真实 SD 卡/网络）
  gx9_mac.py --uitest [目录]      界面冒烟测试（遍历所有页面并截图）
  gx9_mac.py --hash 文件
  gx9_mac.py --policy GX9F.TXT
  gx9_mac.py --payloadinfo [lite|max]
  gx9_mac.py --updatecheck [lite|max]
  gx9_mac.py --updatedl [lite|max]
  gx9_mac.py --bootdl
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from gx9mac import consts, fsutil, policy, route as route_mod  # noqa: E402


def _route_arg(args) -> str:
    return route_mod.MAX if (len(args) > 1 and "max" in args[1].lower()) else route_mod.LITE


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

    if cmd in ("--payloadinfo", "/payloadinfo", "--payload-info"):
        try:
            from gx9mac import payload
            route = _route_arg(args)
            spec = route_mod.get(route)
            infos = payload.get_route_infos(route)
            print("route=%s version=%s tag=%s lut_limit=%d" % (spec.label, spec.version, spec.tag, spec.lut_limit))
            for pi in infos:
                print("%s|%s|%s|%d|%s|%s|%s" % (
                    pi.name, pi.source, pi.tag, pi.size, pi.sha,
                    "ready" if pi.data else "missing",
                    "verified" if pi.verified else "unverified"))
            return 0
        except Exception as ex:  # noqa: BLE001
            print("ERROR " + str(ex))
            return 1

    if cmd in ("--updatecheck", "/updatecheck"):
        try:
            from gx9mac import update
            route = _route_arg(args)
            rel = update.check_latest(route)
            avail, detail = update.is_update_available(route, rel)
            print("route=" + route_mod.get(route).label)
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
            route = _route_arg(args)
            rel = update.check_latest(route)
            msg = update.download_payload(route, rel, lambda s: print(s, flush=True))
            print(msg)
            return 0
        except Exception as ex:  # noqa: BLE001
            print("ERROR " + str(ex))
            return 1

    if cmd in ("--bootdl", "/bootdl"):
        try:
            from gx9mac import bootdownload
            path = bootdownload.download(
                lambda pct, nbytes: print("bootdl %d%%" % pct, flush=True) if pct % 10 == 0 else None)
            print("OK %s %s" % (path, fsutil.sha256_file(path)))
            return 0
        except Exception as ex:  # noqa: BLE001
            print("ERROR " + str(ex))
            return 1

    if cmd in ("--help", "-h", "/?"):
        print(__doc__)
        return 0

    from gx9mac import ui
    return ui.run_gui(preview=(cmd in ("--preview", "/preview")))


if __name__ == "__main__":
    sys.exit(main())
