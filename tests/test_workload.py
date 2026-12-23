"""Alternative search paths, version comparisons and screening budgets on a closed corpus."""

import json
import math
from pathlib import Path

import pytest

from psb import cli, deliver, progress, workload
from psb.evaluate import evaluate
from psb.ncbi import NcbiError
from psb.workspace import WorkspaceError, write_json
from test_guardrails import review, snapshot

ATOMS = {
    "alpha[tiab]": {"1", "2", "3", "7"}, "beta[tiab]": {"2", "3", "4", "5"},
    "gamma[tiab]": {"1", "2", "4", "6", "7"}, "delta[tiab]": {"2", "5", "6", "7"},
    "english[la]": {"1", "2", "3", "4", "5", "6"},
}
LIMIT = {"clause": "english[la]", "rationale": "explicit requirement"}


def draft(ws, ids="abcd", combine="(a AND c) OR (b AND d)", limits=()):
    blocks = [{"id": i, "terms": [list(ATOMS)[ord(i) - ord("a")]]} for i in ids]
    write_json(ws.root / "strategy.json", {"blocks": blocks, "combine": combine, "limits": list(limits)})
    concepts = [dict(id=i, name=i, role="search", rationale="scope") for i in ids]
    write_json(ws.root / "protocol.json", dict(ws.protocol(), concepts=concepts, scope_confirmed=True))


@pytest.mark.parametrize("combine", [None, "a AND (b OR c)", "a AND b OR c AND d", "(a OR b) NOT c"])
def test_no_invented_paths_or_operator_precedence(combine):
    assert workload.paths(combine) == []


def test_default_and_search_is_identical_with_or_without_a_budget(make_ws):
    ws, pm = make_ws(ATOMS)
    draft(ws, "ab", None)
    ws.save_set("seeds", "seed", ["1", "2", "3"])
    legacy = ws.protocol()
    legacy.pop("screening_budget", None)
    write_json(ws.root / "protocol.json", legacy)
    original = evaluate(ws)
    queries = list(pm.queries)
    assert original["query"] == "(alpha[tiab]) AND (beta[tiab])"
    assert original["count"] == 2 and original["retrieved_known"] == ["2", "3"]
    assert "screening_budget" not in original and "large_result" not in original
    pm.queries.clear()
    write_json(ws.root / "protocol.json", dict(legacy, screening_budget=1))
    limited = evaluate(ws)
    assert limited["screening_budget"] == {"target": 1, "over_by": 1}
    assert limited["large_result"]["threshold"] == 1
    assert not {"comparison", "path_impact"} & limited.keys()
    assert pm.queries == queries
    for key in ("query", "count", "retrieved_known", "sets", "misses", "ablation"):
        assert limited[key] == original[key]


def test_exact_path_hits_limits_overlapping_sets_and_live_report(make_ws):
    ws, _ = make_ws(ATOMS)
    draft(ws, combine="(((a AND c) OR (b AND d)))", limits=[LIMIT])
    write_json(ws.root / "protocol.json", dict(ws.protocol(), screening_budget=2, as_of="2020-02-01"))
    ws.save_set("seeds", "seed", ["1", "2", "3", "7"])
    ws.save_set("check", "benchmark", ["1", "5"])
    ev = snapshot(ws)
    assert ev["ok"] and ev["count"] == 3
    assert ev["screening_budget"] == {"target": 2, "over_by": 1}
    assert ev["large_result"]["threshold"] == 2
    assert ev["path_impact"]["shared"] == 1
    a, b = ev["path_impact"]["paths"]
    assert a["count"] == b["count"] == 2
    assert a["unique"] == b["unique"] == 1
    assert a["known_only_here"] == ["1"]
    assert a["unique_by_set"] == {"seeds": ["1"], "check": ["1"]}
    assert b["known_only_here"] == ["5"]
    for row in (a, b):
        difference = Path(row["sample_file"]).read_text().strip()
        assert difference.count('"2020/02/01"') == 1
        assert ws.pubmed._evaluate(difference) == set(row["known_only_here"])
    assert ev["retrieved_known"] == ["1", "2", "5"]
    missed = next(m for m in ev["misses"] if m["pmid"] == "7")
    assert missed["lost_to_limits"] and not missed["failing_blocks"]
    assert "Alternative search paths" in deliver.critic_packet(ws).read_text()
    review(ws, ev)
    assert deliver.report(ws)["ok"]
    assert (ws.root / "final-query.txt").read_text().strip() == ev["query"]
    audit = (ws.root / "audit.md").read_text()
    assert 'Entry Date filter `AND ("1800/01/01"[edat] : "2020/02/01"[edat])`' in audit
    assert "Records in more than one path · 1" in audit
    assert "screening target" in audit


def test_three_paths_count_triple_overlap_once_without_known_records(make_ws):
    ws, _ = make_ws(ATOMS)
    draft(ws, "abc", "a OR b OR c")
    ev = evaluate(ws)
    assert ev["count"] == 7
    assert ev["path_impact"]["shared"] == 5
    assert [r["unique"] for r in ev["path_impact"]["paths"]] == [0, 1, 1]
    a, b, c = ev["path_impact"]["paths"]
    assert all("known_only_here" not in r for r in (a, b, c))
    assert "sample_file" not in a
    assert ws.pubmed._evaluate(Path(b["sample_file"]).read_text()) == {"5"}
    assert ws.pubmed._evaluate(Path(c["sample_file"]).read_text()) == {"6"}


def test_nested_alternatives_remain_grouped_and_shared_blocks_are_reused(make_ws):
    ws, pm = make_ws(ATOMS)
    draft(ws, combine="(a AND (b OR c)) OR (a AND d)")
    ws.save_set("seeds", "seed", ["1", "2", "7"])
    result = evaluate(ws)
    assert [p["count"] for p in result["path_impact"]["paths"]] == [4, 2]
    assert result["path_impact"]["shared"] == 2
    assert len(pm.queries) == len(set(pm.queries))


def test_path_attribution_change_invalidates_critic_even_if_union_stable(make_ws):
    ws, pm = make_ws(ATOMS)
    draft(ws, "ab", "a OR b")
    ws.save_set("seeds", "seed", ["1"])
    original = evaluate(ws)
    pm.atoms["beta[tiab]"].add("6")
    drift = evaluate(ws)
    assert drift["review_sha256"] == original["review_sha256"]
    pm.atoms["beta[tiab]"].add("1")
    changed = evaluate(ws)
    assert changed["retrieved_known"] == original["retrieved_known"]
    assert changed["review_sha256"] != original["review_sha256"]


def test_unavailable_path_is_not_reported_as_zero(make_ws, monkeypatch):
    ws, pm = make_ws(ATOMS)
    draft(ws)
    search = pm.search

    def offline(query, **kwargs):
        if "alpha" in query and "gamma" in query and "beta" not in query:
            raise NcbiError("busy")
        return search(query, **kwargs)

    monkeypatch.setattr(pm, "search", offline)
    result = evaluate(ws)
    assert result["ok"] and result["count"] == 4
    assert result["path_impact"]["error"] == "busy" and "paths" not in result["path_impact"]


def test_blocking_translation_cannot_support_a_comparison(make_ws, monkeypatch):
    ws, pm = make_ws(ATOMS)
    draft(ws, "a", None)
    snapshot(ws)
    draft(ws, "ab", "a OR b")
    search = pm.search

    def dropped_term(query, **kwargs):
        response = search(query, **kwargs)
        if " OR " in query:
            response["issues"] = [{"code": "truncation_dropped", "severity": "warning"}]
        return response

    monkeypatch.setattr(pm, "search", dropped_term)
    result = evaluate(ws, compare_version=1)
    assert not result["ok"]
    assert "error" in result["comparison"] and "removed" not in result["comparison"]
    assert "error" in result["path_impact"] and "paths" not in result["path_impact"]


def test_cross_version_replay_rechecks_current_sets_and_samples_both_directions(make_ws, monkeypatch, capsys):
    ws, pm = make_ws(ATOMS)
    draft(ws, "a", None, [LIMIT])
    snapshot(ws)
    draft(ws, "b", None, [{"clause": "NOT delta[tiab]", "rationale": "test"}])
    write_json(ws.root / "protocol.json", dict(ws.protocol(), as_of="2010-02-03"))
    ws.save_set("benchmark", "benchmark", ["1", "2", "4", "7"])
    snapshot(ws)  # the first attempt at this same version did not request comparison
    monkeypatch.setattr(cli, "workspace", lambda args: ws)
    assert cli.main(["eval", "--compare-version", "1", "--brief"]) == 0
    result = json.loads(capsys.readouterr().out)
    c = result["comparison"]
    assert c["known_by_set"]["benchmark"] == {"available": 4, "before": 2, "after": 1, "lost": 2, "gained": 1}
    assert "Known records were lost" in c["reading"]
    assert (c["before"], c["after"], c["union"], c["shared"]) == (3, 2, 4, 1)
    for name, ids in (("added", ["4"]), ("removed", ["1", "2"])):
        assert c[name]["count"] == len(ids)
        assert c[name]["known"] == ids and c[name]["by_set"] == {"benchmark": ids}
        query = Path(c[name]["sample_file"]).read_text().strip()
        assert pm._evaluate(query) == set(ids)
        assert query.endswith('"2010/02/03"[edat])') and query.count('"2010/02/03"') == 1
    assert "1 added" in result["progress"]["text"]
    assert "Known PMIDs removed" in result["progress"]["text"]
    assert result["query"].count("NOT") == 1
    # A final diagnostic or regular evaluation omits the optional comparison.
    snapshot(ws)
    assert "Comparison of v2 with v1" in deliver.critic_packet(ws).read_text()
    review(ws, ws.last_evaluation())
    assert deliver.report(ws)["ok"]
    assert "Records added · 1. Removed · 2." in (ws.root / "audit.md").read_text()


def test_equal_size_swap_and_inconsistent_counts(make_ws, monkeypatch):
    ws, pm = make_ws(ATOMS)
    draft(ws, "a", None)
    snapshot(ws)
    draft(ws, "b", None)
    comparison = evaluate(ws, compare_version=1)["comparison"]
    assert comparison["before"] == comparison["after"] == 4
    assert comparison["added"]["count"] == comparison["removed"]["count"] == 2
    assert "known" not in comparison["removed"]
    assert "unmeasured" in comparison["reading"]
    ws.save_set("review", "benchmark", ["1", "2", "4"])
    tied = evaluate(ws, compare_version=1)["comparison"]
    assert tied["known_by_set"]["review"] == {"available": 3, "before": 2, "after": 2, "lost": 1, "gained": 1}
    assert "Known records were lost" in tied["reading"]
    original = pm.search

    def inconsistent(query, **kwargs):
        result = original(query, **kwargs)
        if "NOT" in query and query.index("alpha") < query.index("beta"):
            result["count"] += 1
        return result

    monkeypatch.setattr(pm, "search", inconsistent)
    failed = evaluate(ws, compare_version=1)
    assert "error" in failed["comparison"] and "union" not in failed["comparison"]
    with pytest.raises(WorkspaceError, match="No measured"):
        evaluate(ws, compare_version=-1)


@pytest.mark.parametrize("budget", [0, -3, 2.5, True, "30"])
def test_invalid_screening_budget(make_ws, budget):
    ws, pm = make_ws(ATOMS)
    write_json(ws.root / "protocol.json", dict(ws.protocol(), screening_budget=budget))
    with pytest.raises(WorkspaceError, match="screening_budget"):
        evaluate(ws)
    assert not pm.queries


def test_related_supplement_filters_before_limit_and_requires_current_eval(make_ws, monkeypatch, capsys):
    ws, _ = make_ws(ATOMS, links={("1", "similar"): [("2", 90), ("3", 80), ("4", 70), ("5", 60), ("6", 50)]})
    draft(ws, "a", None)
    ws.save_set("seeds", "seed", ["1"])
    ws.save_set("other", "validation", ["4"])
    monkeypatch.setattr(cli, "workspace", lambda args: ws)
    snapshot(ws)
    for held in (["--set", "other"], ["4"]):
        assert cli.main(["neighbors", "--outside-strategy", *held]) == 1
        assert "development records" in json.loads(capsys.readouterr().out)["error"]
    argv = ["neighbors", "--outside-strategy", "--set", "seeds"]
    assert cli.main(argv + ["--limit", "1"]) == 0
    first = json.loads(capsys.readouterr().out)
    assert first["outside_strategy"] == {"version": 1, "already_retrieved": 2, "complete": False}
    assert first["candidates"] == 2 and first["rows"][0]["pmid"] == "5"
    assert cli.main(argv + ["--max-per-seed", "4"]) == 0
    assert not json.loads(capsys.readouterr().out)["outside_strategy"]["complete"]
    assert cli.main(argv) == 0
    assert json.loads(capsys.readouterr().out)["outside_strategy"]["complete"]
    assert progress.batches(ws)[-1]["pmids"] == ["5", "6"]
    assert progress.batches(ws)[-1]["query"] == ws.last_evaluation()["query"]
    section = " ".join(deliver._citation_section(evaluate(ws)))
    assert "outside v1" in section and "0 of 2 shown (all candidates shown)" in section
    draft(ws, "b", None)
    assert cli.main(argv) == 1
    assert "changed" in json.loads(capsys.readouterr().out)["error"]


@pytest.mark.parametrize("found, target, expected", [(50, 95, 6316), (50, 99, 9500), (100, 95, 3930),
                                                     (100, 100, 9500), (200000, 95, 0)])
def test_exact_audit_size(found, target, expected):
    assert workload.zero_hit_plan(10000, found, target)["sample_size"] == expected


def test_plan_is_minimal_for_small_pools():
    for n in range(1, 45):
        for found in (2, 12, 38):
            for target in (70, 90, 95, 99):
                plan = workload.zero_hit_plan(n, found, target)
                bad = plan["max_missed"] + 1
                expected = next(i for i in range(n + 1) if 20 * math.comb(n - i, bad) <= math.comb(n, bad))
                assert plan["sample_size"] == expected
    with pytest.raises(ValueError):
        workload.zero_hit_plan(100, 0, 95)


def test_noise_checks_do_not_display_or_fetch_held_out_records(make_ws, monkeypatch, capsys):
    records = {p: {"pmid": p, "title": "Title " + p} for p in ATOMS["alpha[tiab]"]}
    ws, _ = make_ws(ATOMS, records=records)
    ws.save_set("hold", "validation", ["2"])
    ws.save_set("external", "benchmark", ["7"])
    monkeypatch.setattr(cli, "workspace", lambda args: ws)
    assert cli.main(["sample", "alpha[tiab]", "--purpose", "noise-check"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["count"] == 4 and result["withheld"] == 2
    assert [r["pmid"] for r in result["records"]] == ["1", "3"]
    assert "Title 7" not in (ws.root / "records.jsonl").read_text()


def test_zero_supplement_is_logged_and_post_cutoff_origins_are_refused(make_ws, monkeypatch, capsys):
    ws, _ = make_ws(ATOMS)
    draft(ws, "a", None)
    write_json(ws.root / "protocol.json", dict(ws.protocol(), as_of="2020-02-01"))
    snapshot(ws)
    monkeypatch.setattr(cli, "workspace", lambda args: ws)
    assert cli.main(["neighbors", "1", "--outside-strategy"]) == 0
    assert json.loads(capsys.readouterr().out)["candidates"] == 0
    assert progress.batches(ws)[-1]["outside_strategy"]["complete"]
    assert cli.main(["neighbors", "999", "--outside-strategy"]) == 1
    assert "cutoff" in json.loads(capsys.readouterr().out)["error"]


def test_audit_plan_is_an_offline_cli_command(capsys):
    assert cli.main(["audit-plan", "--remaining", "10000", "--found", "50", "--target", "95"]) == 0
    assert json.loads(capsys.readouterr().out)["sample_size"] == 6316
    assert cli.main(["audit-plan", "--remaining", "10000", "--found", "0", "--target", "95"]) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]


def test_screening_queue_preserves_every_pmid(tmp_path, capsys):
    files = []
    for i, ids in enumerate(["1 2 3 4 5 05", "1 2", "1 6", "2 6 7", "2 7", "7 8"]):
        path = tmp_path / f"{i}.txt"
        path.write_text(ids.replace(" ", "\n"), encoding="utf-8-sig")
        files.append(str(path))
    argv = ["screening-queue", "--original", *files[:3], "--revised", *files[3:]]
    assert cli.main(argv) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["switched"] and result["baseline"] == 5
    assert result["first_pass"] == ["1", "2", "7"]
    assert result["deferred"] == ["3", "4", "5", "6", "8"]
    assert result["original_deferred"] == 3 and result["newly_added"] == 1
    assert cli.main(argv[:-1] + [files[0]]) == 1
    assert "separate" in json.loads(capsys.readouterr().out)["error"]
    for invalid in ("", "not-a-pmid"):
        Path(files[-1]).write_text(invalid)
        assert cli.main(argv) == 1
        assert not json.loads(capsys.readouterr().out)["ok"]


@pytest.mark.parametrize("other,proposal", [("12", "1"), ("1", "12"), ("1", "123")])
def test_screening_queue_keeps_smallest_baseline_or_no_saving(other, proposal):
    original = [set("12"), set(other), set("34")]
    result = workload.screening_queue(original, [set(proposal)] * 3)
    assert not result["switched"]
    assert result["first_pass"] == ["1", "2"] and result["deferred"] == ["3", "4"]
