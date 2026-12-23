"""The evidence page on data set V2 says what the committed reports and marks say, and the frozen
files are those of the runs."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_v2_recount as recount


@pytest.fixture(scope="module")
def sources() -> recount.Sources:
    return recount.Sources()


@pytest.fixture(scope="module")
def page() -> str:
    return recount.PAGE.read_text(encoding="utf-8")


def test_every_number_of_the_page_is_counted(
    sources: recount.Sources, page: str
) -> None:
    assert recount.differences(page, sources) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("Seed 0 falls from 2 of 17", "Seed 0 falls from 3 of 17"),
        ("| V2 seed 1 | 7 of 17 |", "| V2 seed 1 | 8 of 17 |"),
        ("rows 17, 18 and 22", "rows 17, 18 and 23"),
        ("No test set.", "No test set of 40 sentences."),
        ("| 10:49:27 | first training", "| 10:46:27 | first training"),
        ("V2 seed 2 pays with 7 answers", "V2 seed 0 pays with 7 answers"),
        ("V2 seed 2 also names a change", "V2 seed 1 also names a change"),
        ("at least two of the", "at least three of the"),
        ("«nicht entscheidbar» (not decidable):**", "«besser» (better):**"),
        ("**Little material.**", "**Little material.** V2 is besser."),
        ("rows 83, 93 and 97", "rows 83, 93 and 98"),
    ],
)
def test_a_changed_or_added_claim_is_found(
    sources: recount.Sources, page: str, old: str, new: str
) -> None:
    assert page.count(old) >= 1
    assert recount.differences(page.replace(old, new), sources)


def test_a_table_that_stands_twice_is_found(
    sources: recount.Sources, page: str
) -> None:
    """A reader meets the first copy first, whatever the second one says."""

    start = page.index("<!-- recount: difference -->")
    end = page.index("<!-- /recount -->", start) + len("<!-- /recount -->")
    reversed_sign = page[start:end].replace("-0.118", "+0.118")
    assert reversed_sign != page[start:end]
    twice = page[:start] + reversed_sign + "\n\n" + page[start:]
    assert any("difference" in d for d in recount.differences(twice, sources))


def test_the_rows_with_a_reason_in_one_version_only(sources: recount.Sources) -> None:
    lost, gained = recount.reason_rows(sources)
    assert lost == [83, 93, 97]
    assert gained == [5, 6, 115, 116, 130, 131, 132]


def test_a_missing_table_is_found(sources: recount.Sources, page: str) -> None:
    cut = page.replace("<!-- recount: judged -->", "")
    assert any("judged" in d for d in recount.differences(cut, sources))


def test_the_committed_results_hold_no_sentence(sources: recount.Sources) -> None:
    """No text of the 28 published sentences stands in a report, a log or the ledger."""

    files = [
        *(p for p in recount.RESULTS.rglob("*") if p.is_file()),
        recount.v2.LEDGER_FILE,
        recount.v2.MARKS_FILE,
    ]
    texts = [p.read_text(encoding="utf-8") for p in files]
    for judged in recount.v2.read_hand_check():
        words = judged.sentence.split()
        for k in range(len(words) - 5):
            part = " ".join(words[k : k + 6])
            assert not any(part in t for t in texts), (judged.zeile, k)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A copy of the script with everything it reads; returns its folder."""

    root = recount.HERE.parents[1]
    here = tmp_path / recount.HERE.relative_to(root)
    here.mkdir(parents=True)
    for source in (*recount.HERE.glob("extractor_*"), recount.HERE / "change_extractor.py"):
        shutil.copy(source, here)
    for folder in (recount.RESULTS, recount.REPEAT, recount.v2.ds.SPLIT_DIR):
        shutil.copytree(folder, here / folder.relative_to(recount.HERE))
    pages = tmp_path / recount.PAGE.parent.relative_to(root)
    pages.mkdir(parents=True)
    for page in (recount.PAGE, recount.v2.HAND_CHECK_PAGE):
        shutil.copy(page, pages)
    return here


def run_recount(here: Path) -> subprocess.CompletedProcess:
    script = here / Path(recount.__file__).name
    return subprocess.run(
        [sys.executable, "-B", str(script)], capture_output=True, text=True, check=False
    )


def test_the_copy_passes_unchanged(tree: Path) -> None:
    done = run_recount(tree)
    assert (done.returncode, done.stdout) == (0, "0 difference(s)\n"), done.stderr


@pytest.mark.parametrize(
    "name",
    [
        "change_extractor.py",
        "extractor_mlx.py",
        "extractor_test_eval.py",
        "extractor_v2_runs.py",
    ],
)
def test_a_changed_frozen_file_is_found(tree: Path, name: str) -> None:
    """The training, the generation and the parser too, which the frozen script does not check
    when it writes the report."""

    with (tree / name).open("a", encoding="utf-8") as file:
        file.write("# changed\n")
    done = run_recount(tree)
    assert done.returncode == 1, done.stdout
    assert name in done.stdout and "belongs to 4651dcf9" in done.stdout


def _without_the_trainer(record: dict) -> None:
    del record["code_at_run"]["extractor_mlx.py"]


def _another_model(record: dict) -> None:
    record["base_model"]["model.safetensors"] = "0" * 64


@pytest.mark.parametrize("change", [_without_the_trainer, _another_model])
def test_a_changed_freeze_record_is_found(
    tree: Path, change: Callable[[dict], None]
) -> None:
    path = tree / recount.dec.FREEZE_FILE.name
    record = json.loads(path.read_text(encoding="utf-8"))
    change(record)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", "utf-8")
    done = run_recount(tree)
    assert done.returncode == 1, done.stdout
    assert path.name in done.stdout and "belongs to 4651dcf9" in done.stdout
