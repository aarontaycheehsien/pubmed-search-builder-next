"""Recheck the saved Sol pilot queries on development topics only. No agent or generation."""
from __future__ import annotations

import json
from pathlib import Path

import harness

PILOT = Path(__file__).parent / "cases" / "sol-screening-pilot.json"


def replay(case: dict) -> dict:
    topic = case["topic"]
    if harness.split_of(topic) != "dev":
        raise harness.HarnessError("Sol pilot replay is restricted to development topics")
    fixture = harness.load_fixture(topic)
    if harness.fixture_hash(fixture) != case["fixture_sha256"]:
        raise harness.HarnessError(f"{topic} fixture changed since the pilot")
    pm = harness.client(fixture)
    seeds = set(fixture["seeds"])
    records = case["cross_check"]["pmids_by_run"]
    references = pm.existing(set(records["original"]) | set(records["revised"]))
    queries = {k: case[k]["query"] for k in ("original", "revised", "posthoc")}
    if case["posthoc"]["restore_revised"]:
        queries["after_fallback"] = f"({queries['revised']}) OR ({queries['posthoc']})"
    else:
        queries["after_fallback"] = queries["posthoc"]
    rows, missed = {}, {}
    for name, query in queries.items():
        result = harness.score(fixture, query, exclude=seeds, pm=pm)
        missed[name] = set(result["missed"])
        rows[name] = {
            "count": result["count"], "retrieved": result["retrieved"], "of": result["gold_reachable"],
            "seed_hits": len(pm.among(query, seeds)), "other_reference_hits": len(pm.among(query, references)),
            "other_references": len(references), "translation_issues": result["translation_issues"],
        }
    return {"topic": topic, "rows": rows, "lost": sorted(missed["revised"] - missed["original"]),
            "gained": sorted(missed["original"] - missed["revised"])}


if __name__ == "__main__":
    cases = json.loads(PILOT.read_text(encoding="utf-8"))["cases"]
    print(json.dumps([replay(case) for case in cases], indent=2))
