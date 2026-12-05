"""Offline tests of the comparison driver's pure parts (tools/commentary_rag/ocr_compare/ocr_driver.py):
the page specs it accepts, the sealed material it refuses, and the resource figures it reads from
/usr/bin/time. No parser runs here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from ocr_driver import SpecError, load_specs, parse_time

HERE = Path(__file__).resolve().parent

MACOS_TIME = """        2.61 real         5.12 user         0.88 sys
          1932132352  maximum resident set size
                   0  average shared memory size
          1024589824  peak memory footprint
"""

GNU_TIME = """\tCommand being timed: "python run_docling.py"
\tElapsed (wall clock) time (h:mm:ss or m:ss): 1:02.50
\tMaximum resident set size (kbytes): 1886848
"""


def test_the_shipped_specs_load_and_name_only_development_pages():
    specs = load_specs(HERE / "pages.json")
    ids = [p["id"] for p in specs["pages"]]
    assert ids == [
        "2026-07-p25-4700.00",
        "2026-07-p11-1368.00",
        "2023-11-p2-1734.01",
        "2022-08-p57-6203.60",
    ]
    assert all(d["edition"] < "2027" for d in specs["documents"].values())


def write_specs(tmp_path, **document):
    base = {
        "role": "aenderung",
        "edition": "2026-07-01",
        "path": "x.pdf",
        "sha256": "0" * 64,
        "source_url": "https://www.bag.admin.ch/x.pdf",
    }
    spec = {
        "documents": {"d": {**base, **document}},
        "pages": [
            {
                "id": "p",
                "document": "d",
                "page": 1,
                "code": "4700.00",
                "old": "21.6",
                "new": "16.6",
            }
        ],
    }
    path = tmp_path / "pages.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "document",
    [
        {"edition": "2027-01-01"},
        {"role": "vorpublikation"},
        {
            "source_url": "https://www.bag.admin.ch/dam/de/sd-web/x/Analysenliste%20per%201.%20Januar%202027.pdf"
        },
        {"path": "data/raw/bag/al/2027-01-01/x.pdf"},
    ],
)
def test_sealed_2027_material_is_refused_before_anything_runs(tmp_path, document):
    with pytest.raises(SpecError, match="sealed"):
        load_specs(write_specs(tmp_path, **document))


def test_a_page_with_malformed_gold_or_an_unknown_document_is_refused(tmp_path):
    path = write_specs(tmp_path)
    spec = json.loads(path.read_text(encoding="utf-8"))
    spec["pages"][0]["old"] = 21.6
    path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(SpecError, match="gold"):
        load_specs(path)
    spec["pages"][0]["old"] = "21.6"
    spec["pages"][0]["document"] = "missing"
    path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(SpecError, match="unknown document"):
        load_specs(path)


def test_resource_figures_come_from_macos_and_gnu_time():
    assert parse_time(MACOS_TIME) == {"wall_s": 2.61, "max_rss_bytes": 1932132352}
    assert parse_time(GNU_TIME) == {"wall_s": 62.5, "max_rss_bytes": 1886848 * 1024}
    assert parse_time("no figures") == {"wall_s": None, "max_rss_bytes": None}
