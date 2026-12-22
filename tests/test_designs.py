"""Closed-corpus checks for the six-topic design comparison."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))

import sol_designs


def test_design_replay_checks_split_and_identity_before_scoring(monkeypatch):
    case = dict(topic="demo", fixture_sha256="old")
    monkeypatch.setattr(sol_designs.harness, "split_of", lambda _: "heldout")
    with pytest.raises(sol_designs.harness.HarnessError, match="development"):
        sol_designs.replay(case)
    monkeypatch.setattr(sol_designs.harness, "split_of", lambda _: "dev")
    monkeypatch.setattr(sol_designs.harness, "load_fixture", lambda _: {"id": "changed"})
    with pytest.raises(sol_designs.harness.HarnessError, match="changed"):
        sol_designs.replay(case)


def test_design_replay_keeps_seeded_counts_and_counts_swaps(monkeypatch):
    fixture = {"as_of": "2019-01-01", "gold_pmids": ["1", "2", "3"], "seeds": ["1"]}
    case = dict(topic="demo", repeat=1, original="A", revised="B", supplement="C")
    records = {"A": {"1", "2"}, "B": {"1", "3"}, "(B) OR (C)": {"1", "2", "3", "4"}}

    def matching(query):
        assert query.endswith(' AND ("1800/01/01"[edat] : "2019/01/01"[edat])')
        return records[query.split(" AND ")[0][1:-1]]

    class Client:
        def existing(self, ids):
            return set(ids)

        def among(self, query, ids):
            return matching(query).intersection(ids)

        def search(self, query):
            return {"count": len(matching(query)), "issues": []}

    monkeypatch.setattr(sol_designs, "fixture_for", lambda _: fixture)
    monkeypatch.setattr(sol_designs.harness, "client", lambda _: Client())
    pair = sol_designs.replay(case)
    assert pair["scores"]["revised"]["lost"] == ["2"]
    assert pair["scores"]["revised"]["gained"] == ["3"]
    totals = sol_designs.summarize([pair, pair])
    assert totals["challenged"]["retrieved"] == totals["challenged"]["gold_reachable"] == 4
    assert totals["challenged"]["count"] == 8
    assert totals["revised"]["lost"] == totals["revised"]["gained"] == 2
    records["(B) OR (C)"].remove("3")
    with pytest.raises(sol_designs.harness.HarnessError, match="union"):
        sol_designs.replay(case)
