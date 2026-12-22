import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))

import screening
from psb import syntax
from psb.ncbi import NcbiError


def test_replay_requires_dev_before_accessing_cards(monkeypatch):
    monkeypatch.setattr(screening.harness, "split_of", lambda _: "heldout")
    with pytest.raises(screening.harness.HarnessError, match="not a development topic"):
        screening.select_cards("frozen")


def test_seed_preference_overlap_budget_and_deduplication():
    # 1 is supplied. 2 is in both queries. 3 is unique to lean. 4 is only a neighbour.
    cutoff = '"1800/01/01"[crdt] : "2019/01/01"[crdt]'
    answers = {f"(A) AND ({cutoff})": ["1", "2", "5", "6"],
               f"(B) AND ({cutoff})": ["2", "3", "7"],
               f"((A) OR (B)) AND ({cutoff})": ["1", "2", "3", "5", "6", "7"]}

    class Client:
        def among(self, query, pmids):
            assert query == cutoff
            return set(pmids) - {"8"}

        def links(self, pmid, kind):
            assert (pmid, kind) == ("1", "similar")
            return [{"pmid": p} for p in ("1", "2", "3", "4", "4", "8")]

        def search(self, query, retmax):
            ids = answers[query]
            return {"count": len(ids), "pmids": ids[:retmax], "issues": []}

    fixture = dict(id="test", as_of="2019-01-01", gold_pmids=["1", "2", "3", "4", "8"], seeds=["1", "8"])
    result = screening.compare(Client(), fixture, {"builder": "A", "lean": "B"})
    assert result["gold"] == ["2", "3", "4"]
    assert result["smaller"] == "lean" and result["guided"] == "builder"
    assert screening.selection(result, "both") == (1, {"2"})
    assert screening.selection(result, "guided", 1) == (3, {"2"})
    assert screening.selection(result, "guided", 2) == (5, {"2", "3"})
    assert screening.selection(result, "guided", 1, True) == (5, {"2", "3", "4"})
    assert screening.selection(result, "guided", 2, True) == (6, {"2", "3", "4"})


def test_truncated_search_checks_membership_past_first_page():
    class Client:
        def search(self, query, retmax):
            assert retmax == 9999
            return {"count": 10001, "pmids": list(map(str, range(1, 10000))), "issues": []}

        def among(self, query, pmids):
            assert query == "(original) AND (limit)"
            assert pmids == {"10001", "99999"}
            return {"10001"}

    n, hits, _ = screening.measure(Client(), "original", "limit", {"1", "10001", "99999"})
    assert n == 10001 and hits == {"1", "10001"}


@pytest.mark.parametrize("ids", [["1"], ["1", "1"]])
def test_rejects_incomplete_or_duplicate_results(ids):
    class Client:
        def search(self, query, retmax):
            return {"count": 2, "pmids": ids, "issues": []}

    with pytest.raises(NcbiError, match="incomplete or duplicate"):
        screening.checked_search(Client(), "topic", 2)


def test_branch_comparisons_preserve_limits_and_measure_both_directions(monkeypatch, capsys):
    fixture = dict(id="test", gold_pmids=["1", "2"], as_of="2020-12-31")
    case = dict(primary="A", supplement="B", revised_supplement="C", limit="(D)", card="example")

    def measure(pm, query, cutoff, probes):
        assert cutoff == '"1800/01/01"[crdt] : "2020/12/31"[crdt]'
        assert set(probes) == {"1", "2"}
        found = {"original": {"1"}, "(A) AND (D)": {"1"}, "(A OR B) AND (D)": {"1", "2"},
                 "(A OR C) AND (D)": {"2"}}
        return 10, found[query], {}

    class Client:
        def among(self, query, pmids):
            return set(pmids)

    monkeypatch.setattr(screening, "measure", measure)
    result = screening.branches(Client(), fixture, "original", case)
    screening.summary([result], branches_only=True)
    assert "| Revised | 10 | 1 / 2 | 1 | 1 | 0 |" in capsys.readouterr().out


def test_exploratory_cases_reference_dev_queries_and_retain_their_date_limits():
    cases = json.loads((screening.harness.EVALS / "cases" / "screening.json").read_text(encoding="utf-8"))
    for topic, case in cases.items():
        path = screening.select_cards(topic)["builder"]
        assert case["card"] == path.name
        assert json.loads(path.read_text(encoding="utf-8"))["strategy"].endswith(" AND " + case["limit"])
        for field in ("primary", "supplement", "revised_supplement"):
            if case[field]:
                assert not syntax.problems(case[field])


def test_sol_replay_refuses_heldout_and_changed_fixtures(monkeypatch):
    import sol_pilot
    case = {"topic": "example", "fixture_sha256": "stale"}
    monkeypatch.setattr(sol_pilot.harness, "split_of", lambda _: "heldout")
    with pytest.raises(sol_pilot.harness.HarnessError, match="development topics"):
        sol_pilot.replay(case)
    monkeypatch.setattr(sol_pilot.harness, "split_of", lambda _: "dev")
    monkeypatch.setattr(sol_pilot.harness, "load_fixture", lambda _: {"id": "example"})
    with pytest.raises(sol_pilot.harness.HarnessError, match="fixture changed"):
        sol_pilot.replay(case)


def test_sol_replay_scores_both_directions_and_keeps_supplementary_sources_separate(monkeypatch):
    import sol_pilot
    fixture = {"seeds": ["1"], "gold_pmids": ["1", "2", "3"]}
    hits = {"old": {"1", "2", "4"}, "new": {"1", "3", "4", "5"},
            "probe": {"1", "2", "3"}, "(new) OR (probe)": {"1", "2", "3", "4", "5"}}

    class Client:
        def existing(self, ids):
            return set(ids)

        def among(self, query, ids):
            return hits[query] & set(ids)

        def search(self, query):
            return {"count": len(hits[query]), "issues": []}

    monkeypatch.setattr(sol_pilot.harness, "split_of", lambda _: "dev")
    monkeypatch.setattr(sol_pilot.harness, "load_fixture", lambda _: fixture)
    monkeypatch.setattr(sol_pilot.harness, "client", lambda _: Client())
    case = {"topic": "example", "fixture_sha256": sol_pilot.harness.fixture_hash(fixture),
            "original": {"query": "old"}, "revised": {"query": "new"},
            "posthoc": {"query": "probe", "restore_revised": True},
            "cross_check": {"pmids_by_run": {"original": ["4"], "revised": ["4", "5"]}}}
    result = sol_pilot.replay(case)
    assert result["lost"] == ["2"] and result["gained"] == ["3"]
    assert result["rows"]["original"]["of"] == 2
    assert result["rows"]["posthoc"]["other_reference_hits"] == 0
    assert result["rows"]["after_fallback"]["other_reference_hits"] == 2
