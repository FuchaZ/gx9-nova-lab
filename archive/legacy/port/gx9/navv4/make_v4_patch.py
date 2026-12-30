#!/usr/bin/env python3
"""make_v4_patch.py -- regenerate port/gx9/navv4/v4-edits.patch (the navv3 -> navv4 hop).

Same reason as navv3/make_v3_patch.py: the diff on this box emits inconsistent hunks, so the
provenance check wants a difflib-unified diff instead.  Five files carry the whole navv4 delta --
navanav.c / ui.c / ui.h from navv3, nav_pages_v4.c / nav_pages_v4.h from navlib -- everything else
in navv4 is its own new file (nav_store_v4.*, the LUT modules, the tests).

    python port/gx9/navv4/make_v4_patch.py          # writes v4-edits.patch and prints the counts
    python port/gx9/navv4/make_v4_patch.py --check  # exit 1 if the file on disk differs

check_navv4.py's provenance group pins the per-file hunk counts; when this generator reports new
numbers, update those pins in the same change.
"""
from __future__ import annotations

import argparse
import difflib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V3 = HERE.parent / "navv3"
NAVLIB = HERE.parent / "navlib"
OUT = HERE / "v4-edits.patch"

# (base directory, base name, name)
FILES = (
    (V3, "navanav.c", "navanav.c"),
    (V3, "ui.c", "ui.c"),
    (V3, "ui.h", "ui.h"),
    (NAVLIB, "nav_pages.c", "nav_pages_v4.c"),
    (NAVLIB, "nav_pages.h", "nav_pages_v4.h"),
)


def build() -> str:
    parts: list[str] = []
    for base_dir, base_name, name in FILES:
        a = (base_dir / base_name).read_text(encoding="utf-8").splitlines(keepends=True)
        b = (HERE / name).read_text(encoding="utf-8").splitlines(keepends=True)
        parts.extend(difflib.unified_diff(
            a, b,
            fromfile="port/gx9/" + base_dir.name + "/" + base_name,
            tofile="port/gx9/navv4/" + name,
            n=3))
    return "".join(parts)


def counts(text: str) -> dict[str, int]:
    out: dict[str, int] = {}
    cur = None
    for line in text.split("\n"):
        if line.startswith("+++ "):
            cur = line[4:].strip()
            out[cur] = 0
        elif line.startswith("@@") and cur is not None:
            out[cur] += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = build()
    if args.check:
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if old != text:
            print("v4-edits.patch is stale -- run make_v4_patch.py")
            return 1
        print("v4-edits.patch is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="")
    for k, v in counts(text).items():
        print(f"{v:3d} hunks  {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
