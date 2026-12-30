#!/usr/bin/env python3
"""test_navv4_novahold_nonpixel.py -- the novahold suites that still apply to the Luminol UI.

WHY THIS EXISTS
---------------
novahold's `test_novahold_unicorn.py` re-renders the OLD 720x480 Interface page with
port/gx9/nova_ui/ui_oracle.py and asserts title/rows/pixels against it.  navv4 has shipped the
Luminol 864x480 three-column page since navv6/navv7, with the LUT page first, so those assertions
describe a different product and cannot pass by design (a full build used to stop there).

The other two suites are page-agnostic and DO apply:
  * test_novahold_repair.py   a damaged frozen frame is repaired on the next sample tick
  * test_novahold_idxflip.py  idxflips= stays 0 while the freeze holds
They need the same KEYADDR=0 patch as the original regression runner (the measured key word is not
mapped by the novahold harness).  Rather than fork that patch, this script imports the protected
runner and narrows its SUITES tuple; nothing under port/gx9/novanav/ or port/gx9/novahold/ changes.

usage: python port/gx9/navv4/test_navv4_novahold_nonpixel.py [--bin out/navv4.bin]
exit 0 = both page-agnostic suites passed with keys off.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "novanav"))

import test_novanav_regression as R
import test_navv4_reloc                      # noqa: E402

R.SUITES = ("test_novahold_repair.py", "test_novahold_idxflip.py")


if __name__ == "__main__":
    sys.exit(R.main())
