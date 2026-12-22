"""Part 5: the recorder of the inherited search, writing beside the fixture's folder, never over it.

    HF_HUB_OFFLINE=1 <venv>/bin/python docs/evidence/2026-12-23-search-library/scripts/inherited_search.py \
        .scratch/<new file>.json

The recorder's own self-check decides: it writes its file only when both runs reproduce the
published MRR@5 and Recall@5. Needs data/raw/eal/analysenliste_2026-01-01.xlsx (SHA-256 f0e748748f3b...),
the same bytes as the January workbook of data/manifests/bag-al.json.
"""

import importlib.util
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RECORDER = ROOT / "services/serving/tests/fixtures/record_e5_eval_corpus.py"


def main():
    out = Path(sys.argv[1]).resolve()
    if ROOT / ".scratch" not in out.parents or out.exists():
        raise SystemExit("refused: name a new file under .scratch/")
    spec = importlib.util.spec_from_file_location("recorder", RECORDER)
    recorder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recorder)
    recorder._OUT = out
    for name in ("transformers", "tokenizers", "sentence-transformers", "torch"):
        print(name, metadata.version(name))
    recorder.main()


if __name__ == "__main__":
    main()
