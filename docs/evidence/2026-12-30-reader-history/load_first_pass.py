"""Puts the 25 readings of the repetition's first pass (July 2026) into a store, so that its next import shows them.

    python load_first_pass.py <store.db>

The program is the one of 29 December (../2026-12-29-reviewed-reader/load_first_pass.py) with the readings of this folder.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("load_first_pass_of_29_december", HERE.parent / "2026-12-29-reviewed-reader/load_first_pass.py")
_before = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_before)
_before.FIRST_PASS, _before.JOB = HERE / "readings/first-pass-july.json", "first-pass-of-the-repetition"
load = _before.load

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print("%d readings written, %d identical readings there already" % load(Path(sys.argv[1])))
