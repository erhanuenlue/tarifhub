"""Every recorded claim that carries one of Erhan's labels (S2, S3, S1 rows labelled by him), with
the words, citations and positions that make a label directly applicable. Prints JSON."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path("tools/commentary_rag").resolve()))
import decision_export as de

known = de._Labels()
out = []
for (run, index), (label, source) in known.known.items():
    erhan = source.startswith(("S2 ", "S3 ")) or (source.startswith("S1 ") and ", erhan" in source)
    if not erhan:
        continue
    c = known.claims[run, index]
    out.append({"run_id": run, "index": index, "text": c["text"], "citations": c["citations"],
                "positions": c["positions"], "label": label, "source": source})
print(json.dumps(out, ensure_ascii=False, indent=1))
