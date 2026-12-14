import errno
import json
import os
from pathlib import Path

import pytest

from psb import cli
from psb.workspace import Workspace, WorkspaceError, normalize_pmids


def test_normalize_pmids():
    assert normalize_pmids(["001", "2, 3", "1"]) == ["1", "2", "3"]
    with pytest.raises(WorkspaceError):
        normalize_pmids(["12a"])
    with pytest.raises(WorkspaceError):
        normalize_pmids(["000"])


def test_mining_excludes_held_out_records(tmp_path):
    ws = Workspace.create(tmp_path / "w", "Q")
    ws.save_set("seeds", "seed", ["1", "2", "3"])
    ws.save_set("found", "relevant", ["3", "4"])
    out = ws.save_set("validation", "validation", ["2"])
    assert out["overlap_with_other_roles"] == {"seeds": ["2"]}
    assert ws.mining_pmids() == ["1", "3", "4"]
    with pytest.raises(WorkspaceError):
        ws.save_set("x", "gold", ["1"])


def test_create_refuses_existing_workspace(tmp_path):
    Workspace.create(tmp_path / "w", "Q")
    with pytest.raises(WorkspaceError):
        Workspace.create(tmp_path / "w", "Q")


def run(capsys, *argv):
    code = cli.main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def test_cli_offline_flow(tmp_path, capsys):
    root = str(tmp_path / "run")
    code, out = run(capsys, "init", root, "--question", "Asthma in children?")
    assert code == 0 and out["ok"]
    code, out = run(capsys, "--workspace", root, "set", "add", "seeds", "1", "2", "3", "4", "--role", "seed")
    assert out["pmids"] == ["1", "2", "3", "4"]
    code, out = run(capsys, "--workspace", root, "set", "split", "seeds", "--fraction", "0.5", "--seed", "3")
    assert out["development"] == 2 and out["validation"] == 2
    strategy = {"blocks": [{"id": "asthma", "name": "Asthma", "terms": ['"Asthma"[Mesh]', "asthma*[tiab]"]}]}
    (tmp_path / "run" / "strategy.json").write_text(json.dumps(strategy), encoding="utf-8")
    code, out = run(capsys, "--workspace", root, "lint")
    assert code == 0 and out["lines"][-1]["text"] == "#1 OR #2"
    code, out = run(capsys, "--workspace", root, "status")
    assert "run psb eval" in out["todo"] and out["sets"]["validation"]["role"] == "validation"
    code, out = run(capsys, "--workspace", root, "terms", "rank", "--set", "validation")
    assert code == 1 and "held out" in out["error"]
    log = (tmp_path / "run" / "log.jsonl").read_text(encoding="utf-8")
    assert '"type": "command"' in log


def test_cli_reports_missing_workspace(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PSB_WORKSPACE", raising=False)
    code, out = run(capsys, "status")
    assert code == 1 and "no workspace found" in out["error"]


def test_env_as_of_overrides_protocol(tmp_path, monkeypatch):
    ws = Workspace.create(tmp_path / "w", "Q")
    monkeypatch.setenv("PSB_AS_OF", "2015-06-30")
    assert ws.pubmed.as_of == "2015-06-30"


def test_log_entries_skips_a_line_torn_by_a_concurrent_writer(tmp_path):
    ws = Workspace.create(tmp_path / "w", "Q")
    ws.log({"type": "command", "argv": ["one"]})
    # Simulate two processes' single os.write calls landing back to back with no newline between
    # them, which tears the JSON on the shared boundary line.
    with (ws.root / "log.jsonl").open("a", encoding="utf-8") as handle:
        handle.write('{"ts": "x", "type": "ncbi", "para')
        handle.write('ms": {"term": "asthma"}}\n')
    ws.log({"type": "command", "argv": ["two"]})
    entries = ws.log_entries()
    assert [e["argv"] for e in entries if e.get("type") == "command"] == [["one"], ["two"]]


def test_log_write_is_one_os_level_call(tmp_path, monkeypatch):
    ws = Workspace.create(tmp_path / "w", "Q")
    calls = []
    real_write = os.write
    monkeypatch.setattr(os, "write", lambda fd, data: calls.append(data) or real_write(fd, data))
    ws.log({"type": "command", "argv": ["x"]})
    assert len(calls) == 1


def test_read_json_accepts_a_byte_order_mark(tmp_path):
    # Windows PowerShell's Out-File/Set-Content write UTF-8 with a BOM; an agent saving a critic
    # round that way must not turn a passing report into finalization_failed.
    from psb.workspace import read_json
    path = tmp_path / "round-1.json"
    path.write_bytes(b"\xef\xbb\xbf" + b'{"round": 1}')
    assert read_json(path) == {"round": 1}


@pytest.mark.parametrize("args", [
    (), ("--into", "seeds"), ("--into", "bad.name"),
    ("--into", "new", "--fraction", "0"), ("--into", "new", "--fraction", "1.2"),
])
def test_rejected_split_preserves_both_sets(tmp_path, capsys, args):
    ws = Workspace.create(tmp_path / "run", "Q")
    ws.save_set("seeds", "seed", ["1", "2", "3"])
    ws.save_set("validation", "validation", ["4"])
    before = ws.sets()
    code, out = run(capsys, "--workspace", str(ws.root), "set", "split", "seeds", *args)
    assert code == 1 and not out["ok"]
    assert ws.sets() == before


def unsupported_link(source, target):
    raise OSError(errno.EOPNOTSUPP, "no hard links")


def test_split_without_hard_links_uses_exclusive_create(tmp_path, monkeypatch):
    ws = Workspace.create(tmp_path / "run", "Q")
    ws.save_set("seeds", "seed", ["1", "2", "3"])
    monkeypatch.setattr(os, "link", unsupported_link)
    ws.split_set("seeds", "validation", ["2"], source="test")
    assert ws.get_set("seeds")["pmids"] == ["1", "3"]
    assert ws.get_set("validation")["pmids"] == ["2"]

    def concurrent(source, target):
        ws.save_set("other", "validation", ["4"])
        unsupported_link(source, target)

    monkeypatch.setattr(os, "link", concurrent)
    with pytest.raises(FileExistsError):
        ws.split_set("seeds", "other", ["3"], source="test")
    assert ws.get_set("other")["pmids"] == ["4"]
    assert ws.get_set("seeds")["pmids"] == ["1", "3"]


@pytest.mark.parametrize("fallback", [False, True])
def test_interrupted_split_keeps_source_and_rolls_back_destination(tmp_path, monkeypatch, fallback):
    if fallback:
        monkeypatch.setattr(os, "link", unsupported_link)

    ws = Workspace.create(tmp_path / "run", "Q")
    ws.save_set("seeds", "seed", ["1", "2", "3"], note="keep this note")
    before = ws.sets()
    replace = Path.replace

    def interrupt(path, target):
        if target == ws.set_path("seeds"):
            assert ws.get_set("validation")["pmids"] == ["2"]
            raise OSError("interrupted")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", interrupt)
    with pytest.raises(OSError, match="interrupted"):
        ws.split_set("seeds", "validation", ["2"], source="test")
    assert ws.sets() == before


def test_split_without_hard_links_removes_incomplete_copy(tmp_path, monkeypatch):
    ws = Workspace.create(tmp_path / "run", "Q")
    ws.save_set("seeds", "seed", ["1", "2", "3"])
    before = ws.sets()

    def interrupted(path):
        assert ws.set_path("validation").exists()
        raise OSError("read error")

    monkeypatch.setattr(os, "link", unsupported_link)
    monkeypatch.setattr(Path, "read_bytes", interrupted)
    with pytest.raises(OSError, match="read error"):
        ws.split_set("seeds", "validation", ["2"], source="test")
    assert ws.sets() == before


def test_rollback_preserves_concurrently_replaced_destination(tmp_path, monkeypatch):
    ws = Workspace.create(tmp_path / "run", "Q")
    ws.save_set("seeds", "seed", ["1", "2"])
    replace = Path.replace

    def interrupt(path, target):
        if target == ws.set_path("seeds"):
            ws.save_set("validation", "validation", ["3"])
            raise OSError("interrupted")
        return replace(path, target)

    monkeypatch.setattr(os, "link", unsupported_link)
    monkeypatch.setattr(Path, "replace", interrupt)
    with pytest.raises(OSError, match="interrupted"):
        ws.split_set("seeds", "validation", ["2"], source="test")
    assert ws.get_set("seeds")["pmids"] == ["1", "2"]
    assert ws.get_set("validation")["pmids"] == ["3"]


def test_split_cannot_recycle_uninspected_hits_from_an_exposed_cohort(tmp_path, capsys):
    ws = Workspace.create(tmp_path / "run", "Q")
    ws.save_set("trial", "validation", ["1", "2"])
    ws.record_mining(["2"], via="terms miss")
    ws.save_set("trial", "relevant", ["1", "2", "3"])
    code, _ = run(capsys, "--workspace", str(ws.root), "set", "split", "trial")
    assert code == 0 and ws.get_set("validation")["pmids"] == ["3"]


def test_split_only_uses_unmined_records(tmp_path, capsys):
    ws = Workspace.create(tmp_path / "run", "Q")
    ws.save_set("seeds", "seed", ["1", "2", "3"], source="user")
    ws.record_mining(["1", "2"])
    code, _ = run(capsys, "--workspace", str(ws.root), "set", "split", "seeds")
    assert code == 0 and ws.get_set("validation")["pmids"] == ["3"]
    assert ws.get_set("seeds")["source"] == "user"
    before = ws.sets()
    code, out = run(capsys, "--workspace", str(ws.root), "set", "split", "seeds", "--into", "other")
    assert code == 1 and "unmined" in out["error"] and ws.sets() == before
