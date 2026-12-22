"""Replay matched Sol query designs on development topics only. Does not generate or tune searches."""
from __future__ import annotations

import json
from pathlib import Path

import harness
from psb.strategy import effective_query

DESIGNS = Path(__file__).parent / "cases" / "sol-designs.json"
ARMS = ("original", "revised", "challenged")


def fixture_for(case: dict) -> dict:
    topic = case["topic"]
    if harness.split_of(topic) != "dev":
        raise harness.HarnessError("Sol design replay is restricted to development topics")
    fixture = harness.load_fixture(topic)
    if harness.fixture_hash(fixture) != case["fixture_sha256"]:
        raise harness.HarnessError(f"{topic} fixture changed since generation")
    return fixture


def replay(case: dict) -> dict:
    fixture = fixture_for(case)
    pm = harness.client(fixture)
    seeds = set(fixture["seeds"])
    if pm.existing(seeds) != seeds:
        raise harness.HarnessError("Seed availability changed")
    revised = case["revised"]
    queries = {"original": case["original"], "revised": revised,
               "challenged": f"({revised}) OR ({case['supplement']})"}
    scores, missed, seed_hits = {}, {}, {}
    for name, query in queries.items():
        bounded = effective_query(query, fixture["as_of"])
        result = harness.score(fixture, bounded, exclude=seeds, pm=pm)
        missed[name] = set(result["missed"])
        score = {k: result[k] for k in ("count", "retrieved", "gold_reachable", "translation_issues")}
        seed_hits[name] = pm.among(bounded, seeds)
        score["seed_hits"] = len(seed_hits[name])
        if score["retrieved"] + score["seed_hits"] > score["count"]:
            raise harness.HarnessError("Known hits exceed the total count")
        score["lost"] = sorted(missed[name] - missed["original"])
        score["gained"] = sorted(missed["original"] - missed[name])
        scores[name] = score
    if len({v["gold_reachable"] for v in scores.values()}) != 1:
        raise harness.HarnessError("Benchmark availability changed during the comparison")
    if (not missed["challenged"] <= missed["revised"]
            or not seed_hits["revised"] <= seed_hits["challenged"]
            or scores["challenged"]["count"] < scores["revised"]["count"]):
        raise harness.HarnessError("Supplement union does not contain the revised strategy")
    return {"topic": case["topic"], "repeat": case["repeat"], "scores": scores}


def summarize(pairs: list[dict]) -> dict:
    out = {}
    for arm in ARMS:
        rows = [pair["scores"][arm] for pair in pairs]
        totals = {k: sum(row[k] for row in rows) for k in ("count", "retrieved", "gold_reachable", "seed_hits")}
        totals.update({k: sum(len(row[k]) for row in rows) for k in ("lost", "gained")})
        totals["queries_with_issues"] = sum(bool(row["translation_issues"]) for row in rows)
        out[arm] = totals
    return out


def main():
    cases = json.loads(DESIGNS.read_text(encoding="utf-8"))["cases"]
    topics = sorted({case["topic"] for case in cases})
    keys = {(case["topic"], case["repeat"]) for case in cases}
    if len(cases) != 18 or len(topics) != 6 or keys != {(t, n) for t in topics for n in (1, 2, 3)}:
        raise harness.HarnessError("Expected three complete paired repeats on each of six topics")
    pairs = [replay(case) for case in cases]
    by_topic = {topic: summarize([p for p in pairs if p["topic"] == topic]) for topic in topics}
    print(json.dumps({"totals": summarize(pairs), "by_topic": by_topic, "pairs": pairs}, indent=2))


if __name__ == "__main__":
    main()
