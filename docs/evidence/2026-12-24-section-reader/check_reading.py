"""Compare the committed copies with the stored comparison they were taken from, read only.

    python3 docs/evidence/2026-12-24-section-reader/check_reading.py <store.db>

reading.json: every role of the 24 change groups at each of their positions, and the text of every
sentence. A sentence that no role quotes is checked too: the key of a stored reading covers the whole
section. links.json: what the model answered per section, before code gave the roles. The last line is
the content hash by which the console knows the judged reading (tools/commentary_rag/judged_reading.py).
``--write-links`` writes links.json from the store instead of comparing it. Any difference ends with 1.
"""

import hashlib
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools" / "commentary_rag"))
sys.dont_write_bytecode = True

import judged_reading  # noqa: E402 - from the path above

READING, LINKS = HERE / "reading.json", HERE / "links.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dumped(body) -> bytes:
    return json.dumps(body, ensure_ascii=False).encode()


def main(arguments: list[str]) -> int:
    store = Path(next(a for a in arguments if not a.startswith("--")))
    reading = json.loads(READING.read_text(encoding="utf-8"))
    bad: list[tuple] = []

    def same(what: str, copied, stored) -> None:
        if copied != stored:
            bad.append((what, copied, stored))

    same("the store's bytes", reading["store_sha256"], sha(store.read_bytes()))
    db = sqlite3.connect(f"file:{store}?mode=ro&immutable=1", uri=True)
    ((key, summary),) = db.execute("SELECT comparison_key, summary FROM comparison").fetchall()
    summary = json.loads(summary)
    payloads = {code: json.loads(p) for code, p in db.execute("SELECT code, payload FROM position_brief")}
    same("comparison", reading["comparison_key"], key)
    same("prompt and model", (reading["prompt"], reading["model"]),
         (summary["reading"]["prompt_version"], summary["reading"]["model"]))
    groups = {g["gid"]: g for g in summary["reading"]["groups"]}
    texts = {(n, s["sid"]): s for n, listed in reading["sentences"].items() for s in listed}
    for place, s in texts.items():
        same(f"hash of {place}", s["sha256"], sha(s["text"].encode()))
    same("groups", sorted(reading["groups"]), sorted(groups))
    changes = quotes = 0
    for gid, g in reading["groups"].items():
        same(f"{gid} positions", g["positions"], groups[gid]["positions"])
        for code in g["positions"]:
            (stored,) = [c for c in payloads[code]["reason"]["changes"] if c["gid"] == gid]
            changes += 1
            same(f"{gid} {code}", [g[k] for k in ("kind", "label", "status")], [stored[k] for k in ("kind", "label", "status")])
            for role in judged_reading.ROLES:
                same(f"{gid} {code} {role}", g["roles"][role], [[q["section"], q["sid"]] for q in stored[role]])
                for q in stored[role]:
                    quotes += 1
                    s = texts[q["section"], q["sid"]]
                    same(f"{gid} {code} {q['sid']}", (s["page"], s["text"], reading["document_sha256"]),
                         (q["page"], q["text"], q["document_sha256"]))
    same("changes", changes, sum(len(p["reason"]["changes"]) for p in payloads.values()))

    def group_key(g: dict) -> str:  # section_reader.ChangeGroup.key
        return sha(dumped([g["kind"], g["field"], g["before"], g["after"], g["positions"], g["removed"], g["inserted"]]))

    titles = {s["key"]: s["title"] for s in summary["reading"]["sections"]}
    readings = {r["section"]: r for r in summary["reading"]["readings"]}
    for number, listed in reading["sentences"].items():  # section_reader.cache_key over the copied text
        name = f"{summary['to']}/s{number}"
        body = "\n".join(f"{s['sid']}|{s['page']}|{s['text']}" for s in listed)
        parts = [readings[name]["model"], readings[name]["prompt_version"], name, sha(f"{number}|{titles[name]}\n{body}".encode()),
                 *(gid + group_key(groups[gid]) for gid in readings[name]["offered"])]
        same(f"text of section {number}", sha("\n".join(parts).encode()), readings[name]["cache_key"])

    links = {
        "schema": "section-reader-links/1",
        "comparison_key": key,
        "sections": {
            name.split("/s")[1]: {"offered": r["offered"], "links": r["links"], "problems": r["problems"]}
            for name, r in readings.items()
        },
    }
    if "--write-links" in arguments:
        LINKS.write_text(json.dumps(links, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    same("links.json", json.loads(LINKS.read_text(encoding="utf-8")), links)
    content = judged_reading.digest(summary["reading"]["groups"], {c: p["reason"]["changes"] for c, p in payloads.items()})
    same("content hash", judged_reading.JUDGED, content)
    for difference in bad:
        print("DIFFERENCE", *difference, sep="\n  ")
    print(f"{len(groups)} groups, {len(payloads)} positions, {changes} changes, {quotes} quoted sentences, "
          f"{len(texts)} sentences in {len(readings)} sections: {len(bad)} difference(s)")
    print(f"content hash {content}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
