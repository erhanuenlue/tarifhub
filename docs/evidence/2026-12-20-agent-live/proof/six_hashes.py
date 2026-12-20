"""Print the content SHA-256 of the six selections, fixed order and model order (P3), from the repo given."""
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / "tools" / "commentary_rag"))
import evidence_order  # noqa: E402
import test_evidence_order as t  # noqa: E402

for selection in t.SELECTIONS:
    answer = t.doubled(selection)
    with tempfile.TemporaryDirectory() as tmp:
        ordered, facts = t.order(answer, t.Model(t.reverse), Path(tmp))
    print(selection, facts.status, evidence_order.content_sha256(answer), evidence_order.content_sha256(ordered))
