"""Ranked screening: the pool, the measure, the simulation and its place in the report."""

import argparse
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import harness  # noqa: E402
import ranking  # noqa: E402
import run  # noqa: E402
from conftest import FakePubMed  # noqa: E402
from psb.ncbi import NcbiError, PubMed  # noqa: E402
from test_eval_splits import card, evals_dir, write_cards  # noqa: E402,F401


def test_target_counts_gold_the_search_missed():
    flags = [True, False, True, False]
    assert ranking.measure(flags, 2)["screened_to_95"] == 3
    partial = ranking.measure(flags, 4)
    assert partial["screened_to_95"] is None and partial["screened_to_95_of_retrieved"] == 3
    empty = ranking.measure([], 4)
    assert empty["screened_to_95"] is None and empty["screened_to_95_of_retrieved"] is None
    assert ranking.needed(20) == 19 and ranking.needed(40) == 38 and ranking.needed(6) == 6


def test_stopping_rule_can_miss_a_late_record():
    result = ranking.measure([True] + [False] * 250 + [True], 2)
    assert result["stopping_rule"] == {"consecutive_irrelevant": 200, "screened": 201, "found": 1}
    assert result["screened_to_95"] == 252


def test_pool_splits_by_date_past_the_page_limit_and_rejects_a_short_list(monkeypatch):
    monkeypatch.setattr(ranking, "PAGE", 3)
    dates = {str(n): f"20{n:02d}/01/01" for n in range(1, 9)}
    pm = PubMed(as_of="2010-01-01")

    def search(query, *, retmax=0):
        hits = sorted(dates)
        if "[edat]" in query:
            low, high = query.split('"')[1], query.split('"')[3]
            hits = [p for p in hits if low <= dates[p] <= high]
        return {"count": len(hits), "pmids": hits[:retmax]}

    monkeypatch.setattr(pm, "search", search)
    assert ranking.pool(pm, "q", 8) == [str(n) for n in range(1, 9)]
    with pytest.raises(NcbiError, match="listed 8 PMIDs"):
        ranking.pool(pm, "q", 9)


def test_matched_compares_equal_recall_and_refuses_unranked_runs():
    def ranked(*ranks):
        return {"ranking": {"ranker": ranking.RANKER, "gold_ranks": list(ranks), "gold_reachable": 4}}

    # A finds more; B is only charged against A for the two records both find.
    assert ranking.matched([ranked(5, 10, 900)], [ranked(20, 40)]) == {"recall_percent": 50.0, "a": 10, "b": 40}
    skipped = {"ranking": {"ranker": ranking.RANKER, "pool": 99999, "skipped": "too large"}}
    assert ranking.matched([ranked(5, 10), skipped], [ranked(20, 40)]) is None
    assert ranking.matched([ranked(5)], [ranked()]) is None


def test_ratio_interval():
    middle, low, high = ranking.ratio_interval([0.5, 2.0])
    assert middle == pytest.approx(1) and low < 1 < high
    assert ranking.ratio_interval([0.5]) is None


def corpus():
    """300 records, the six gold ones sharing words the question never uses."""
    records = {str(n): {"pmid": str(n), "title": f"cardiac imaging cohort {n % 7}", "abstract": "", "mesh": [], "keywords": []}
               for n in range(1, 301)}
    gold = ["50", "100", "150", "200", "250", "300"]
    for pmid in gold:
        records[pmid]["title"] = "inhaled budesonide trial wheeze"
    records["50"]["title"] += " asthma"
    fixture = {"id": "T1", "question": "Asthma?", "gold_pmids": gold}
    return FakePubMed({"all[tiab]": set(records)}, records), fixture


def test_rank_learns_from_decisions_and_reuses_stored_text(tmp_path, monkeypatch):
    pytest.importorskip("sklearn")
    pm, fixture = corpus()
    store = ranking.TextStore(tmp_path / "texts.sqlite")
    result = ranking.rank(fixture, "all[tiab]", pm=pm, store=store)
    assert result["pool"] == 300 and len(result["gold_ranks"]) == 6
    assert result["gold_ranks"][0] == 1 and result["screened_to_95"] <= 50
    monkeypatch.setattr(FakePubMed, "fetch", lambda *a: pytest.fail("text was fetched twice"))
    assert ranking.rank(fixture, "all[tiab]", pm=pm, store=store) == result
    seeded = ranking.rank(fixture, "all[tiab]", pm=pm, store=store, exclude={"50"})
    assert seeded["pool"] == 299 and seeded["gold_ranks"] == [1, 2, 3, 4, 5]
    assert "skipped" in ranking.rank(fixture, "all[tiab]", pm=pm, store=store, max_pool=10)


def test_a_download_cut_short_is_retried(tmp_path, monkeypatch):
    from http.client import IncompleteRead
    pm, _ = corpus()
    whole, calls = FakePubMed.fetch, []

    def flaky(self, pmids):
        calls.append(1)
        if len(calls) == 1:
            raise IncompleteRead(b"")
        return whole(self, pmids)
    monkeypatch.setattr(FakePubMed, "fetch", flaky)
    monkeypatch.setattr(ranking.time, "sleep", lambda seconds: None)
    assert ranking.fetch_texts(pm, ["50"], ranking.TextStore(tmp_path / "t.sqlite"))["50"].startswith("inhaled")
    assert len(calls) == 2


def test_order_never_reads_an_unscreened_label():
    pytest.importorskip("sklearn")
    texts = [f"asthma {'budesonide' if n % 5 == 0 else 'imaging'} {n}" for n in range(120)]
    relevant = [n % 5 == 0 for n in range(120)]
    order = ranking.screening_order(texts, relevant, "asthma")
    assert sorted(order) == list(range(120))
    changed = list(relevant)
    changed[order[-1]] = not changed[order[-1]]  # the last label cannot affect anything before it
    assert ranking.screening_order(texts, changed, "asthma")[:-1] == order[:-1]


def test_a_ranking_failure_is_recorded_not_raised(monkeypatch):
    def broken(*args, **kwargs):
        raise NcbiError("down")
    monkeypatch.setattr(ranking, "rank", broken)
    assert run.try_rank({}, "q", set(), 10)["error"] == "NcbiError: down"


def rank_args(**changes):
    return argparse.Namespace(**{"topics": [], "source": None, "force": False, "max_pool": 100, "heldout": False, **changes})


def test_rank_command_fills_cards_once_and_logs_heldout(evals_dir, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ranking, "require", lambda: "x")
    calls = []

    def fake(fixture, query, *, exclude, max_pool):
        calls.append(fixture["id"])
        return {"ranker": ranking.RANKER, **ranking.measure([True, False], 1)}
    monkeypatch.setattr(ranking, "rank", fake)
    fixture = harness.load_fixture("T2")
    harness.SPLITS.write_text(json.dumps({"dev": ["T1"], "heldout": {"T2": {"sha256": harness.fixture_hash(fixture)}},
                                          "retired": {}}), encoding="utf-8")
    write_cards([{**card("T1", "generated:ours", 100.0, 2, "1"), "strategy": "q"},
                 {**card("T2", "generated:ours", 100.0, 2, "1"), "strategy": "q"},
                 card("T1", "generated:ours", None, None, "1")])
    assert run.cmd_rank(rank_args()) == 0 and calls == ["T1"]
    assert not harness.HELDOUT_LEDGER.exists()
    run.cmd_rank(rank_args(heldout=True))
    assert calls == ["T1", "T2"]
    assert json.loads(harness.HELDOUT_LEDGER.read_text(encoding="utf-8"))["command"] == "rank"
    run.cmd_rank(rank_args(force=True))
    assert calls == ["T1", "T2", "T1"]


def test_report_shows_screening_and_counts_runs_that_fall_short(evals_dir):  # noqa: F811
    harness.SPLITS.write_text(json.dumps({"dev": ["T1", "T2"], "heldout": {}, "retired": {}}), encoding="utf-8")

    def ranked(topic, source, ranks):
        base = card(topic, source, 100.0 * len(ranks) / 4, 1000, "1")
        flags = [n in ranks for n in range(1, 1001)]
        return {**base, "ranking": {"ranker": ranking.RANKER, **ranking.measure(flags, 4)}}

    write_cards([ranked("T1", "generated:ours", [1, 2, 3, 100]), ranked("T1", "generated:lean-optimal", [1, 2, 200]),
                 ranked("T2", "generated:ours", [1, 2, 3, 50]), ranked("T2", "generated:lean-optimal", [1, 2, 3, 100])])
    run.cmd_report(argparse.Namespace(all_versions=True, pair=["generated:ours", "generated:lean-optimal"]))
    text = (evals_dir / "RESULTS.md").read_text(encoding="utf-8")
    assert "| 3 | 200 | 0.01 | 75.0 |" in text and "| 50 | 100 | 0.50 | 100.0 |" in text
    assert "1/1 not reached" in text and "over 2 of 2 topics" in text
