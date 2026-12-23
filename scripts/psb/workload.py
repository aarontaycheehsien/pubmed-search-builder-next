"""Screening diagnostics. Nothing here edits the strategy or excludes a record."""
from __future__ import annotations

import math
from functools import cache

from . import syntax, validation
from .ncbi import NcbiError
from .strategy import Strategy, apply_limits, core_query, effective_query, full_query
from .workspace import Workspace, WorkspaceError, measured


def paths(combine: str | None) -> list[str]:
    """Split only an explicit outer union. Do not assume AND takes precedence in PubMed."""
    words = syntax.tokens(combine or "")
    while words:
        depth, start, parts = 0, 0, []
        for i, word in enumerate(words):
            if word == "(":
                depth += 1
            elif word == ")":
                depth -= 1
            elif depth == 0 and word in syntax.OPERATORS:
                if word != "OR":
                    return []
                parts.append(" ".join(words[start:i]))
                start = i + 1
        if parts:
            return [*parts, " ".join(words[start:])]
        if words[0] != "(":
            return []
        # With validated syntax and no outer operators the entire expression is wrapped.
        words = words[1:-1]
    return []


def _checked_count(response: dict) -> int:
    # Search responses and the evaluated strategy store the same diagnostics under different keys.
    issues = response["translation_issues"] if "translation_issues" in response else response["issues"]
    if (response["count"] and not response.get("translation", "").strip()) or any(
            validation.identify(i)["blocking"] for i in issues):
        raise NcbiError("PubMed could not verify a diagnostic query. Inspect its translation before comparing.")
    return response["count"]


def _by_set(ids: set[str], sets: dict) -> dict:
    return {key: sorted(matched, key=int) for key, data in sets.items()
            if (matched := ids.intersection(data["pmids"]))}


def _difference(left: str, right: str, as_of: str | None) -> str:
    # Keep the date bound outside the complete difference. These are diagnostic queries.
    return effective_query(f"({left}) NOT ({right})", as_of)


def _sample_file(ws: Workspace, query: str, name: str) -> str:
    folder = ws.root / "comparisons" / validation.digest(query)[:20]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.txt"
    path.write_text(query + "\n", encoding="utf-8")
    return str(path)


def path_impact(ws: Workspace, strategy: Strategy, result: dict, search, known_hits,
                known: set[str], in_pubmed: set[str]) -> None:
    """Use leave-one-path-out counts. Even a three-way overlap must count just once."""
    expressions = paths(strategy.combine)
    if not expressions:
        return
    total = _checked_count(result)
    sets = result["inputs"]["sets"]

    @cache
    def run(indices):
        expression = " OR ".join(expressions[i] for i in indices)
        core = core_query(Strategy(strategy.blocks, combine=expression))
        limited = apply_limits(core, strategy.limits)
        query = effective_query(limited, result["as_of"])
        return limited, _checked_count(search(query))

    rows, hits, samples = [], [], []
    for i, expression in enumerate(expressions):
        branch, count = run((i,))
        hits.append(known_hits(effective_query(branch, result["as_of"])))
        other, other_count = run(tuple(j for j in range(len(expressions)) if j != i))
        samples.append(_difference(branch, other, result["as_of"]))
        unique = total - other_count
        if not 0 <= unique <= count <= total or len(hits[-1]) > count:
            raise NcbiError("Inconsistent PubMed path counts. Repeat the evaluation.")
        rows.append(dict(expression=expression, count=count, unique=unique))
    shared = total - sum(row["unique"] for row in rows)
    overlap = [row["count"] - row["unique"] for row in rows]
    if (set.union(*hits) != known or max(overlap) > shared or sum(overlap) < 2 * shared):
        raise NcbiError("The separate paths disagree with the union. Repeat the evaluation.")
    for i, row in enumerate(rows):
        unique = hits[i].difference(*(h for j, h in enumerate(hits) if j != i))
        if len(unique) > row["unique"] or len(hits[i] - unique) > overlap[i]:
            raise NcbiError("A path count is smaller than its known hits.")
        if in_pubmed:
            row.update(known=sorted(hits[i], key=int), known_only_here=sorted(unique, key=int),
                       unique_by_set=_by_set(unique, sets))
    for i, row in enumerate(rows):
        if row["unique"]:
            row["sample_file"] = _sample_file(ws, samples[i], f"path-{i + 1}")
    result["path_impact"] = {"paths": rows, "shared": shared,
                             "reading": "Unique records disappear if this path is removed. Zero unique known hits "
                                        "cannot establish that a path is dispensable."}


def comparison_baseline(ws: Workspace, version: int) -> Strategy:
    for entry in ws.measurement_history():
        if entry["version"] == version and measured(entry["evaluation"]):
            strategy = Strategy.from_dict(entry["strategy"])
            strategy.validate()
            return strategy
    raise WorkspaceError(f"No measured strategy version {version} in this workspace.")


def compare_version(ws: Workspace, result: dict, baseline: Strategy, version: int) -> dict:
    """Replay both strategies on today's known sets, with the same current as-of window."""
    pm = ws.pubmed
    original = full_query(baseline)
    revised = full_query(Strategy.from_dict(result["inputs"]["strategy"]))
    old = effective_query(original, pm.as_of)
    after = _checked_count(result)
    before = _checked_count(pm.search(old, dated=False))
    sets = result["inputs"]["sets"]
    present = set(result.get("known_in_pubmed", []))
    old_hits = pm.among(old, present) if present else set()
    current_hits = set(result.get("retrieved_known", []))
    differences = {}
    for name, a, b, ids in (("added", revised, original, current_hits - old_hits),
                            ("removed", original, revised, old_hits - current_hits)):
        query = _difference(a, b, pm.as_of)
        count = _checked_count(pm.search(query, dated=False))
        if count < len(ids):
            raise NcbiError("A query difference is smaller than its known hits.")
        row = {"count": count, "query": query}
        if present:
            row.update(known=sorted(ids, key=int), by_set=_by_set(ids, sets))
        differences[name] = row
    shared = before - differences["removed"]["count"]
    if shared < len(old_hits & current_hits) or shared != after - differences["added"]["count"]:
        raise NcbiError("Inconsistent PubMed comparison counts. Rerun without the cache.")
    for name, row in differences.items():
        row["sample_file"] = _sample_file(ws, row.pop("query"), name)
    comparison = {"version": version, "before": before, "after": after, "shared": shared,
                  "union": before + after - shared, **differences}
    if present:
        comparison["known_by_set"] = {}
        for name, data in sets.items():
            available = present.intersection(data["pmids"])
            prior, now = available & old_hits, available & current_hits
            comparison["known_by_set"][name] = {
                "available": len(available), "before": len(prior), "after": len(now),
                "lost": len(prior - now), "gained": len(now - prior)}
        comparison["reading"] = (
            "Known records were lost. Check every loss even if gains offset it. Repair the search or retain the fallback."
            if old_hits - current_hits else
            "No losses on the current known records. Check for missing descriptions beyond these records.")
    else:
        comparison["reading"] = "Known-record loss is unmeasured. A smaller result alone cannot justify a cut."
    return comparison


def screening_queue(original: list[set[str]], revised: list[set[str]]) -> dict:
    """Apply the six-draft rule to complete, deduplicated PMID sets. The first original is the baseline."""
    if len(original) != 3 or len(revised) != 3 or not all(original + revised):
        raise ValueError("Supply three nonempty original and three nonempty revised PMID lists.")

    def majority(sets):
        a, b, c = sets
        return (a & b) | (a & c) | (b & c)

    proposed = (set.intersection(*original) | set.intersection(*revised)
                | (majority(original) & majority(revised)))
    baseline = original[0]
    switch = len(baseline) > min(map(len, original)) and len(proposed) < len(baseline)
    first = proposed if switch else baseline
    pool = set.union(*original, *revised)
    return {
        "original_counts": list(map(len, original)), "revised_counts": list(map(len, revised)),
        "baseline": len(baseline), "proposed": len(proposed), "switched": switch,
        "first_pass_count": len(first), "deferred_count": len(pool - first),
        "original_deferred": len(baseline - first), "newly_added": len(first - baseline),
        "first_pass": sorted(first, key=int), "deferred": sorted(pool - first, key=int),
        "reading": "Screening order only. Retain all deferred records for review.",
    }


def zero_hit_plan(remaining: int, found: int, target: int) -> dict:
    """Smallest fixed random sample rejecting too many misses at one-sided 5%, if zero positives."""
    if remaining < 1 or found < 1 or not 1 <= target <= 100:
        raise ValueError("Use positive remaining and found counts and an integer target from 1 to 100.")
    bad = found * (100 - target) // target + 1
    low, high = 0, remaining
    if bad > remaining:
        high = 0
    else:
        # Exact hypergeometric probability of drawing zero of 'bad' positives, without replacement.
        denominator = math.comb(remaining, bad)
        while low < high:
            n = (low + high) // 2
            if 20 * math.comb(remaining - n, bad) <= denominator:
                high = n
            else:
                low = n + 1
    return dict(remaining=remaining, confirmed=found, target_percent=target, confidence_percent=95,
                max_missed=bad - 1, sample_size=high,
                reading="Planning only. Freeze the complete remaining pool. Draw this many uniformly without "
                        "replacement once, and adjudicate every record. Any positive or unresolved decision fails "
                        "the zero-hit test. Do not repeat the test to obtain a pass. This concerns only the retrieved pool.")
