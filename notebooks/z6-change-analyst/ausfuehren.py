"""Execute the notebook from a fresh kernel (nbclient) and report errors.

Without --out the executed notebook replaces the file it was read from. With --out it is written
there and the tracked file stays as it is; the data are read from this folder either way.
"""

import argparse
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

path = Path(__file__).with_name("TarifHub_ChangeAnalyst_Z6.ipynb")
parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument(
    "--out",
    type=Path,
    default=path,
    help="file for the executed notebook (default: the notebook itself, in place)",
)
out = parser.parse_args().out

notebook = nbformat.read(path, as_version=4)
NotebookClient(
    notebook,
    timeout=600,
    kernel_name="python3",
    resources={"metadata": {"path": str(path.parent)}},
).execute()
out.parent.mkdir(parents=True, exist_ok=True)
nbformat.write(notebook, out)
errors = [
    o
    for c in notebook.cells
    if c.cell_type == "code"
    for o in c.outputs
    if o.output_type == "error"
]
counts = [c.execution_count for c in notebook.cells if c.cell_type == "code"]
print("execution counts", counts, "errors", len(errors))
sys.exit(1 if errors else 0)
