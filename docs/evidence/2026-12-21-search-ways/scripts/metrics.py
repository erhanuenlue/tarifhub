"""Recount product-page measurements using only the saved bodies and the standard library.

H1 uses every card, including the checks. Retrieval has a different denominator:
one shown commentary approval per question, as in analyst_api._shown. A sentence
can need several passages. A search can be warranted without finding any of them.
"""

from __future__ import annotations

from collections import Counter
from itertools import product
from statistics import mean, median

QUESTIONS = ("pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00")
ROUTES = ("local", "claude")
WAYS = ("einfach", "agent")
ROUNDS = (1, 2, 3)


def identity(record):
    """Same revision 2 and same rendered cards, ignoring only the two per-answer identifiers."""
    answer = record["answer"]
    return {
        "body": {k: v for k, v in answer.items() if k not in ("answer_id", "created_at")},
        "rendered": record["state"]["units"],
    }


def _shown(answer):
    cards = list(answer["notices"])
    checks = {}
    for block in answer["positions"] + ([answer["pair"]] if answer["pair"] else []):
        cards.extend(block["elements"])
        if block.get("check"):
            checks[block.get("position", "pair")] = block["check"]["state"]
            cards.append({"kind": "check"})
    parts = {}
    for card in cards:
        if card["kind"] == "commentary":
            ids = {s["passage_id"] for s in card["segments"]}
            if not ids or parts.setdefault(card["approval"], ids) != ids:
                raise ValueError("Inconsistent segments of a shown sentence")
    kinds = [c["kind"] for c in cards]
    return parts, kinds, checks


def _ids(ranks):
    ids = [r["passage_id"] for r in ranks]
    if ([r["rank"] for r in ranks] != list(range(1, len(ids) + 1))
            or len(set(ids)) != len(ids) or len(ids) > 10):
        raise ValueError("Expected an ordered top 10 without duplicates")
    return ids


def _simple(answer):
    search = answer["search"]
    if answer["revision"] != 2 or search["state"] != "ausgeführt" or len(search["runs"]) != 1:
        raise ValueError("Missing simple search in revision 2")
    ids = _ids(search["runs"][0]["ranks"])
    if len(ids) != 10:
        raise ValueError("Incomplete simple top 10")
    return ids


def _coverage(parts, ranking):
    """First occurrence in chronological rank slots. A repeated ID still uses a slot."""
    ranks = {}
    for i, pid in enumerate(ranking, 1):
        ranks.setdefault(pid, i)
    first, complete = {}, {}
    for name, ids in parts.items():
        hits = [ranks[pid] for pid in ids if pid in ranks]
        first[name] = min(hits, default=None)
        complete[name] = max(hits) if len(hits) == len(ids) else None
    return {
        "first": first,
        "complete": complete,
        "sentences": len(parts),
        "fully_found": sum(r is not None for r in complete.values()),
        "mrr": _mrr(first.values()),
    }


def _mrr(ranks):
    reciprocal = [1 / rank if rank else 0 for rank in ranks]
    return mean(reciprocal) if reciprocal else None


def offline(answers, rankings):
    """Use the full *simple* ranking to prove that a missing part is actually beyond 10.

    first/complete are absolute ranks here. fully_found and mrr use only the first ten.
    """
    if answers.keys() != rankings.keys():
        raise ValueError("Different question sets")
    results = {}
    for selection, answer in answers.items():
        parts, kinds, checks = _shown(answer)
        initial, full = _simple(answer), rankings[selection]
        if full[:10] != initial or len(full) != len(set(full)):
            raise ValueError(f"{selection}: offline ranking does not reproduce the API top 10")
        ranks = _coverage(parts, full)
        if ranks["fully_found"] != len(parts):
            raise ValueError(f"{selection}: a needed passage is absent from the offline ranking")
        counts = _coverage(parts, initial)
        results[selection] = {
            **counts, "first": ranks["first"], "complete": ranks["complete"],
            "units": len(kinds), "kinds": dict(Counter(kinds)), "checks": checks,
            "beyond_10": len(parts) - counts["fully_found"],
        }
    return results


def _decisions(facts, parts, ranking):
    searches = facts["searches"]
    if (not searches or _ids(searches[0]["ranks"]) != ranking
            or searches[0]["status"] != "ranked" or facts["model_requests"] != len(searches) - 1
            or not 0 <= facts["model_requests"] <= facts["allowed_searches"] == 2):
        raise ValueError("Invalid starting ranking or search count")
    counts = Counter()
    for search in searches[1:]:
        ids = _ids(search["ranks"])
        status = search["status"]
        if status == "ranked":
            gap = any(not p.issubset(ranking) for p in parts.values())
            counts["necessary" if gap else "unnecessary"] += 1
            ranking.extend(ids)
        elif not ids and status.startswith("refused_"):
            counts["refused"] += 1
        elif not ids and status == "tool_error":
            counts["tool_errors"] += 1
        else:
            raise ValueError("Unknown or inconsistent search status")
    if counts["necessary"] + counts["unnecessary"] != facts["model_searches"]:
        raise ValueError("Executed searches disagree with the recorded count")
    # No remaining capacity at searches_used. A technical interruption is not a decision.
    if (facts["outcome"] == "finished" and facts["model_requests"] < 2
            and any(not p.issubset(ranking) for p in parts.values())):
        counts["missed"] = 1
    for row in facts["after"]:
        ids = parts[row["approval"]]
        expected = ("alle Teile" if ids.issubset(ranking)
                    else "einzelne Teile" if ids.intersection(ranking) else "kein Teil")
        if row["found"] != expected:
            raise ValueError("Recorded search result disagrees with passage IDs")
    if [r["approval"] for r in facts["after"]] != list(parts):
        raise ValueError("Missing, duplicated or out-of-order search result")
    return counts


def _usage(facts):
    steps = facts["steps"] if facts else []
    if facts:
        basis = "usage" if facts["route"] == "claude" else "lokal, keine Kosten"
        if not steps or not facts["cost_complete"] or any(s["cost_basis"] != basis for s in steps):
            raise ValueError("Missing priced usage")
    cost = round(sum(s["cost_usd"] for s in steps), 6)
    if facts and (cost != facts["cost_usd"] or (facts["route"] == "local" and cost != 0)):
        raise ValueError("Step costs differ from reported cost, or nonzero local cost")
    return {
        "steps": len(steps), "cost_usd": cost,
        **{field: sum(s[field] for s in steps) for field in (
            "input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"
        )},
    }


def measure(record):
    """One successful run, including dry runs when called directly."""
    if record.get("failure") or record["order"] != "fest" or record["way"] not in WAYS:
        raise ValueError("Expected one successful run in fixed order")
    parts, kinds, checks = _shown(record["answer"])
    if kinds != [u["kind"] for u in record["state"]["units"]]:
        raise ValueError("Rendered cards do not match the answer")
    facts = record["agent"]
    if (facts is None) != (record["way"] == "einfach"):
        raise ValueError("Search way and agent response disagree")
    if facts is not None and (facts["route"] != record["route"] or facts["technical"]):
        raise ValueError("Unexpected route or technical failure")
    ranking = _simple(record["answer"])
    initial = _coverage(parts, ranking)["fully_found"]
    counts = _decisions(facts, parts, ranking) if facts is not None else Counter()
    final = _coverage(parts, ranking)
    return {
        **final, **_usage(facts), "units": len(kinds), "kinds": dict(Counter(kinds)), "checks": checks,
        "initial": initial, "beyond_10": len(parts) - initial,
        "improved": final["fully_found"] > initial,
        "passages": sorted(set(ranking)), "searches": facts["model_searches"] if facts else 0,
        "requested": facts["model_requests"] if facts else 0,
        **{k: counts[k] for k in ("necessary", "unnecessary", "missed", "refused", "tool_errors")},
        "server_ms": record["server_ms"], "client_ms": record["elapsed_ms"],
    }


def _stats(values):
    return {"n": len(values), "total": round(sum(values), 6), "min": min(values),
            "median": round(median(values), 7), "max": max(values)}


def _summary(runs):
    """For a way within a question or route. Denominators are runs or sentence occurrences."""
    sums = ("units", "sentences", "initial", "fully_found", "beyond_10", "searches", "requested",
            "necessary", "unnecessary", "missed", "refused", "tool_errors", "improved")
    distributions = ("steps", "cost_usd", "input_tokens", "output_tokens", "cache_creation_input_tokens",
                     "cache_read_input_tokens", "server_ms", "client_ms")
    return {
        "runs": len(runs),
        **{k: sum(r[k] for r in runs) for k in sums},
        "gaps_closed": sum(r["fully_found"] - r["initial"] for r in runs),
        **{k: _stats([r[k] for r in runs]) for k in distributions},
        "mrr": _mrr(rank for r in runs for rank in r["first"].values()),
        "search_counts": [sum(r["searches"] == i for r in runs) for i in range(3)],
        "kinds": dict(sum((Counter(r["kinds"]) for r in runs), Counter())),
        "checks": dict(Counter(state for r in runs for state in r["checks"].values())),
    }


def _stability(runs):
    # Compare sets, ignoring rank and repetitions of a passage across different searches.
    return {
        "runs": len(runs),
        "searches": [r["searches"] for r in runs],
        "fully_found": [r["fully_found"] for r in runs],
        "distinct_passage_sets": len({tuple(r["passages"]) for r in runs}),
    }


def _h1(records, references):
    mismatches = [r["tag"] for r in records if identity(r) != references[r["selection"]]]
    return {"pass": not mismatches, "runs": len(records), "mismatches": mismatches,
            **{way: sum(r["way"] == way and r["tag"] not in mismatches for r in records) for way in WAYS}}


def _route(records, references):
    questions = {}
    by_way = {way: [] for way in WAYS}
    for q in QUESTIONS:
        group = sorted((r for r in records if r["selection"] == q), key=lambda r: r["round"])
        runs = {way: [measure(r) for r in group if r["way"] == way] for way in WAYS}
        for way in WAYS:
            by_way[way].extend(runs[way])
        gap = runs["einfach"][0]["beyond_10"] > 0
        improved = sum(r["improved"] for r in runs["agent"])
        no_request = sum(r["requested"] == 0 for r in runs["agent"])
        questions[q] = {
            **{way: _summary(runs[way]) for way in WAYS},
            "stability": _stability(runs["agent"]),
            "H1": _h1(group, references),
            "H2": {"pass": improved >= 2, "improved": improved, "runs": len(ROUNDS)} if gap else None,
            "H3": None if gap else {"pass": no_request == len(ROUNDS), "zero_requests": no_request,
                                   "runs": len(ROUNDS)},
        }
    result = {"questions": questions, "H1": _h1(records, references),
              **{way: _summary(by_way[way]) for way in WAYS}}
    stability = [q["stability"] for q in questions.values()]
    result["stable_questions"] = {
        "questions": len(stability),
        "passage_sets": sum(s["distinct_passage_sets"] == 1 for s in stability),
        **{k: sum(len(set(s[k])) == 1 for s in stability) for k in ("searches", "fully_found")},
    }
    for h, key in [("H2", "improved"), ("H3", "zero_requests")]:
        eligible = [v[h] for v in questions.values() if v[h] is not None]
        result[h] = {
            "questions": len(eligible), "met": sum(r["pass"] for r in eligible),
            "pass": all(r["pass"] for r in eligible) if eligible else None,
            key: sum(r[key] for r in eligible), "runs": sum(r["runs"] for r in eligible),
        }
    result["H4"] = {way: {k: result[way][k] for k in ("server_ms", "client_ms", "cost_usd")} for way in WAYS}
    return result


def aggregate(records):
    """Accept exactly the counted grid. Reject missing data separately from refutations of H1."""
    grid = set(product(ROUTES, QUESTIONS, WAYS, ROUNDS))
    references = {}
    tags = set()
    for r in records:
        key = r["route"], r["selection"], r["way"], r["round"]
        if (key not in grid or r["tag"] in tags or r.get("failure")
                or r["label"] != ("LIVE" if r["way"] == "agent" else "ohne Modell")):
            raise ValueError(f"Unexpected, duplicate, failed or dry run: {r['tag']}")
        grid.remove(key)
        tags.add(r["tag"])
        if r["route"] == "local" and r["way"] == "einfach" and r["round"] == 1:
            references[r["selection"]] = identity(r)
    if grid:
        raise ValueError(f"Missing {len(grid)} planned runs")
    routes = {route: _route([r for r in records if r["route"] == route], references) for route in ROUTES}
    return {
        "routes": routes, "H1": _h1(records, references),
        "cost_usd": round(sum(r["agent"]["cost_usd"]["total"] for r in routes.values()), 6),
    }
