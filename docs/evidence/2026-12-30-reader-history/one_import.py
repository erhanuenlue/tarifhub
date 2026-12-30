"""One import of an edition through a running API: the program of 29 December, here so that everything stands in one folder.

    python one_import.py <address of the API> <edition> <file>
"""

import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent.parent / "2026-12-29-reviewed-reader/one_import.py"), run_name="__main__")
