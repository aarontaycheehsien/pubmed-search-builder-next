"""Replay two archived PubMed strategies and a supplementary Similar Articles search on dev topics."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import harness
from psb.cache import Cache
from psb.ncbi import NcbiError, PubMed


def select_cards(topic: str, *, latest: bool = False) -> dict[str, Path]:
    """Select the first (or last) successful pair without selecting by recall or size."""
    if harness.split_of(topic) != "dev":
        raise harness.HarnessError(f"{topic} is not a development topic")
    directory = harness.RESULTS / re.sub(r"[^A-Za-z0-9_.-]", "_", topic)
    candidates = {}
    files = directory.glob("*-codex-noseed-*.json")
    for path in sorted(files, key=lambda p: p.stem.split("-")[-1], reverse=latest):
        card = json.loads(path.read_text(encoding="utf-8"))
        if card["topic"] != topic or harness.run_status(card) != "ok" or not card.get("strategy"):
            continue
        if card["source"] in ("generated:ours", "generated:pubmed-search-builder-next"):
            name = "builder"
        elif card["source"] == "generated:lean-optimal":
            name = "lean"
        else:
            continue
        candidates.setdefault(name, path)
    if set(candidates) != {"builder", "lean"}:
        raise harness.HarnessError(f"missing pair for {topic}")
    return candidates


def checked_search(pm, query, limit=0):
    result = pm.search(query, retmax=limit)
    if any(i["severity"] == "error" for i in result["issues"]):
        raise NcbiError(f"PubMed error: {result['issues']}")
    ids = result["pmids"]
    if len(ids) != min(limit, result["count"]) or len(set(ids)) != len(ids):
        raise NcbiError("incomplete or duplicate PMID list")
    return result


def measure(pm, query, cutoff, probes):
    """Full result count and exact membership for all probed PMIDs, including beyond rank 9,999."""
    bounded = f"({query}) AND ({cutoff})"
    result = checked_search(pm, bounded, 9999)
    hits = set(result["pmids"]) & probes
    if result["count"] > len(result["pmids"]):
        hits |= pm.among(bounded, probes - hits)
    return result["count"], hits, dict(Counter(i["code"] for i in result["issues"]))


def date_filter(fixture):
    date = fixture["as_of"].replace("-", "/")
    return f'"1800/01/01"[crdt] : "{date}"[crdt]'


def compare(pm, fixture, strategies):
    """Measure distinct new screens, keeping seeds out of both the workload and the denominator."""
    cutoff = date_filter(fixture)
    gold = pm.among(cutoff, set(map(str, fixture["gold_pmids"])))
    seeds = gold.intersection(map(str, fixture["seeds"]))
    related = {row["pmid"] for p in sorted(seeds) for row in pm.links(p, "similar")} - seeds
    related = pm.among(cutoff, related)
    probes = gold | related
    sizes, hits, issues = {}, {}, {}
    for name, q in strategies.items():
        sizes[name], hits[name], issues[name] = measure(pm, q, cutoff, probes)
    a, b = strategies
    union = checked_search(pm, f'(({strategies[a]}) OR ({strategies[b]})) AND ({cutoff})')
    sizes["either"] = union["count"]
    hits["either"] = hits[a] | hits[b]
    sizes["both"] = sizes[a] + sizes[b] - sizes["either"]
    hits["both"] = hits[a] & hits[b]
    if not len(hits["both"]) <= sizes["both"] <= min(sizes[a], sizes[b]):
        raise NcbiError("inconsistent intersection size")
    if any(len(hits["either"] - hits[k]) > sizes["either"] - sizes[k] for k in (a, b)):
        raise NcbiError("inconsistent union size")
    # Tie goes to the builder. A different policy can keep the larger query if it covers more seeds.
    smaller = min(strategies, key=lambda k: (sizes[k], k))
    guided = min(strategies, key=lambda k: (-len(hits[k] & seeds), sizes[k], k))
    sizes["similar"] = len(related)
    hits["similar"] = related
    rows = {}
    for name, n in sizes.items():
        found = (hits[name] & gold) - seeds
        extra = related - hits[name]
        rows[name] = dict(screens=n - len(hits[name] & seeds), seed_hits=len(hits[name] & seeds),
                          found=sorted(found), extra_screens=len(extra), extra_found=sorted(extra & gold))
    return dict(topic=fixture["id"], as_of=fixture["as_of"], gold=sorted(gold - seeds), seeds=sorted(seeds),
                smaller=smaller, guided=guided, issues=issues, rows=rows)


def branches(pm, fixture, original, case):
    """Compare the primary query and two revisions against the exact same eligible records."""
    cutoff = date_filter(fixture)
    gold = pm.among(cutoff, fixture["gold_pmids"])
    primary, limit = case["primary"], case["limit"]
    initial = f"({primary} OR {case['supplement']})"
    revised = case["revised_supplement"]
    final = f"({primary} OR {revised})" if revised else f"({primary})"
    queries = {"builder": original, "primary": f"({primary}) AND {limit}", "initial": f"{initial} AND {limit}",
               "revised": f"{final} AND {limit}"}
    if fixture["id"] == "Welling_2021":
        queries["without_publication_limit"] = final
    rows = {}
    for name, q in queries.items():
        n, found, issues = measure(pm, q, cutoff, gold)
        rows[name] = dict(screens=n, found=sorted(found), issues=issues)
    return dict(topic=fixture["id"], card=case["card"], as_of=fixture["as_of"], gold=sorted(gold), rows=rows)


def selection(result, mode, budget=None, similar=False):
    """Count the union only when the other query adds at most the specified number of screens."""
    rows = result["rows"]
    name = result[mode] if mode in ("guided", "smaller") else mode
    if budget is not None and rows["either"]["screens"] - rows[name]["screens"] <= budget:
        name = "either"
    row = rows[name]
    count, found = row["screens"], set(row["found"])
    if similar:
        count += row["extra_screens"]
        found.update(row["extra_found"])
    return count, found


def summary(results, *, branches_only=False):
    """Report both directions of change. Net recall can hide losses."""
    options = [("Builder", "builder", None, False)]
    if branches_only:
        options.extend((name.capitalize(), name, None, False) for name in ("primary", "initial", "revised"))
    else:
        options.extend([("Smaller", "smaller", None, False), ("Seed coverage", "guided", None, False),
                        ("Builder + similar", "builder", None, True), ("Union", "either", None, False),
                        ("Union + similar", "either", None, True)])
        for budget in (0, 250, 500, 1000, 2000, 5000):
            for similar in (False, True):
                label = f"Seed coverage + up to {budget:,}" + (" + similar" if similar else "")
                options.append((label, "guided", budget, similar))

    print("| Strategy | Screens | Found / eligible | Lost | Gained | Smaller topics |")
    print("|---|---:|---:|---:|---:|---:|")
    total = sum(len(r["gold"]) for r in results)
    for label, mode, budget, similar in options:
        screens = found = lost = gained = smaller = 0
        for result in results:
            n, hits = selection(result, mode, budget, similar)
            base_n, base = selection(result, "builder")
            screens += n
            found += len(hits)
            lost += len(base - hits)
            gained += len(hits - base)
            smaller += n < base_n
        print(f"| {label} | {screens:,} | {found} / {total} | {lost} | {gained} | {smaller} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topics", nargs="*", help="default: all development topics")
    parser.add_argument("--summary", action="store_true", help="emit a Markdown table instead of JSON lines")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--latest", action="store_true", help="change to the last successful pair")
    modes.add_argument("--branches", action="store_true", help="compare hand-edited queries on six large topics")
    args = parser.parse_args()
    cases = {}
    if args.branches:
        cases = json.loads((harness.EVALS / "cases" / "screening.json").read_text(encoding="utf-8"))
    pm = PubMed(cache=Cache(harness.EVALS / ".cache" / "screening"))
    results = []
    for topic in dict.fromkeys(args.topics or cases or harness.load_splits()["dev"]):
        paths = select_cards(topic, latest=args.latest)
        fixture = harness.load_fixture(topic)
        cards = {name: json.loads(path.read_text(encoding="utf-8")) for name, path in paths.items()}
        if fixture["id"] != topic or any(card["as_of"] != fixture["as_of"] for card in cards.values()):
            parser.error(f"fixture or cutoff mismatch for {topic}")
        strategies = {name: card["strategy"] for name, card in cards.items()}
        if args.branches:
            if topic not in cases or paths["builder"].name != cases[topic]["card"]:
                parser.error(f"no matching branch comparison for {topic}")
            result = branches(pm, fixture, strategies["builder"], cases[topic])
        else:
            result = compare(pm, fixture, strategies)
            result["cards"] = {name: path.name for name, path in paths.items()}
        if args.summary:
            results.append(result)
        else:
            print(json.dumps(result, sort_keys=True), flush=True)
    if args.summary:
        summary(results, branches_only=args.branches)


if __name__ == "__main__":
    main()
