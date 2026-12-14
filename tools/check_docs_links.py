#!/usr/bin/env python3
"""Check relative Markdown links in this repository.

Usage: python tools/check_docs_links.py
Exit code 0 = all relative links resolve; 1 = broken links found.
External URLs, pure anchors, and ignored trees (.git/.nova-src/repo) are skipped.
"""
from __future__ import annotations

import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {".git", ".nova-src", "repo", "__pycache__"}
LINK_RE = re.compile(r'\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')


def main() -> int:
    broken: list[tuple[str, str]] = []
    for path in ROOT.rglob("*.md"):
        if set(path.relative_to(ROOT).parts) & EXCLUDE_DIRS:
            continue
        text = path.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                continue
            target_path = target.split("#", 1)[0].rstrip("/")
            if not target_path:
                continue
            resolved = path.parent / urllib.parse.unquote(target_path)
            if not resolved.exists():
                broken.append((str(path.relative_to(ROOT)), target))

    print(f"checked {sum(1 for _ in ROOT.rglob('*.md'))} markdown files; broken: {len(broken)}")
    for source, target in broken:
        print(f"{source}\t{target}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
