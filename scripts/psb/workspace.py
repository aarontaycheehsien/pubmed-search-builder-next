"""A run workspace: the single source of truth for one search build.

    protocol.json    scope: question, concepts and their roles, eligibility, limits, as_of
    strategy.json    the current strategy (see strategy.py)
    sets/<name>.json PMID sets with a role
    records.jsonl    fetched PubMed records, one per line, keyed by PMID
    mining.jsonl     PMIDs studied for vocabulary and the holdouts they exposed
    history/         each evaluated strategy version with its evaluation
    critic/          critic packets and rounds
    log.jsonl        every command and NCBI request, appended automatically
    .cache/          NCBI and OpenAlex responses for this workspace only

Everything else (reports, audits) is derived from these files and never read back as input.
"""

from __future__ import annotations

import datetime as dt
import errno
import hashlib
import json
import os
import tempfile
import time
import uuid
from pathlib import Path

from .cache import Cache
from .config import read_env
from .ncbi import PubMed
from .openalex import OpenAlex
from .strategy import Strategy

MARKER = "protocol.json"
ROLES = {
    "seed": "user-supplied known relevant records; used for development, not independent",
    "relevant": "records screened relevant during the build; used for development, not independent",
    "validation": "relevant records held out from term mining; semi-independent",
    "benchmark": "included studies of a prior review; external benchmark",
}
MINING_ROLES = {"seed", "relevant"}

PROTOCOL_TEMPLATE = {
    "question": "",
    "framework": "",
    "concepts": [],
    "eligibility": {"include": [], "exclude": []},
    "limits": [],
    "as_of": None,
    "depth": "standard",
    "screening_budget": None,
    "scope_confirmed": False,
    "notes": "",
}
STRATEGY_TEMPLATE = {"blocks": [], "combine": None, "limits": []}


class WorkspaceError(RuntimeError):
    pass


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def measured(evaluation: dict) -> bool:
    """A count can arrive before an outage interrupts known-record checks."""
    if evaluation.get("count") is None or "sets" not in evaluation:
        return False
    if evaluation["sets"] and not {"known_in_pubmed", "retrieved_known"} <= evaluation.keys():
        return False
    return not any(b["code"] in {"validation_unavailable", "inputs_changed"}
                   for b in evaluation.get("validation", {}).get("blockers", []))


def read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise WorkspaceError(f"missing {path.name}") from None
    except ValueError as exc:
        raise WorkspaceError(f"{path.name} is not valid JSON: {exc}") from None


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def find_root(start: str | Path | None = None) -> Path:
    explicit = start or os.environ.get("PSB_WORKSPACE")
    if explicit:
        root = Path(explicit).expanduser().resolve()
        if not (root / MARKER).is_file():
            raise WorkspaceError(f"{root} is not a workspace (no {MARKER}); run `psb init` first")
        return root
    here = Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / MARKER).is_file():
            return candidate
    raise WorkspaceError("no workspace found; run `psb init <dir>` or pass --workspace")


def normalize_pmids(values) -> list[str]:
    pmids: list[str] = []
    for value in values:
        for piece in str(value).replace(",", " ").split():
            piece = piece.strip()
            if not piece.isdigit() or not piece.strip("0"):
                raise WorkspaceError(f"not a PMID: {piece!r}")
            piece = piece.lstrip("0")
            if piece not in pmids:
                pmids.append(piece)
    return pmids


def exposed_pmids(inputs: dict) -> set[str]:
    """A miss is selected by outcome. Removing just that PMID would favour the hits."""
    exposed = set(inputs.get("mined_pmids", []))
    for cohort in inputs.get("exposed_cohorts", {}).values():
        exposed.update(cohort["pmids"])
    return exposed


def _mining_entry(line: bytes) -> tuple[set[str], dict]:
    """Validate a whole event, including any membership or baseline saved with it."""
    def checked(ids):
        if not isinstance(ids, list) or not ids or not all(
            isinstance(p, str) and p.isascii() and p.isdigit() and int(p) > 0 and not p.startswith("0") for p in ids
        ):
            raise ValueError
        return set(ids)

    entry = json.loads(line)
    ids = checked(entry["pmids"])
    cohorts = entry.get("cohorts", {})  # Older entries contain only PMIDs.
    if not isinstance(cohorts, dict):
        raise ValueError
    for cohort in cohorts.values():
        if ids.isdisjoint(checked(cohort["pmids"])):
            raise ValueError
        if "baseline" in cohort:
            base = cohort["baseline"]
            hits, total = base["retrieved"], base["in_pubmed"]
            if not (isinstance(base["version"], int) and isinstance(hits, int) and isinstance(total, int)
                    and 0 <= hits <= total <= len(cohort["pmids"])
                    and base["recall_percent"] == (round(100 * hits / total, 1) if total else None)):
                raise ValueError
    return ids, cohorts


def _publish_split(dev: Path, original: Path, validation: Path, target: Path) -> None:
    """Never overwrite a concurrent split or remove a destination another writer replaced."""
    created = None
    try:
        try:
            staged = validation.stat()
            os.link(validation, target)
            created = staged
        except OSError as exc:
            unsupported = {"EPERM", "ENOSYS", "ENOTSUP", "EOPNOTSUPP", "EXDEV"}
            # Windows also reports ERROR_INVALID_FUNCTION or ERROR_NOT_SUPPORTED on FAT.
            if errno.errorcode.get(exc.errno) not in unsupported and getattr(exc, "winerror", None) not in {1, 50}:
                raise
            # Some volumes cannot hard-link. Close the exclusive copy before touching the source.
            with target.open("xb") as handle:
                created = os.fstat(handle.fileno())
                handle.write(validation.read_bytes())
        dev.replace(original)
    except OSError:
        if created is not None:
            try:
                if os.path.samestat(created, target.lstat()):
                    target.unlink()
            except FileNotFoundError:
                pass
        raise


class Workspace:
    def __init__(self, root: Path, *, use_cache: bool = True) -> None:
        self.root = root
        self.use_cache = use_cache and read_env("PSB_CACHE", "on").lower() not in {"off", "0", "false"}
        self._pubmed: PubMed | None = None
        self._openalex: OpenAlex | None = None

    # -- creation ------------------------------------------------------------------------

    @classmethod
    def create(cls, root: Path, question: str) -> "Workspace":
        root = root.expanduser().resolve()
        if (root / MARKER).exists():
            raise WorkspaceError(f"{root} already has a {MARKER}")
        root.mkdir(parents=True, exist_ok=True)
        protocol = dict(PROTOCOL_TEMPLATE, question=question.strip())
        write_json(root / MARKER, protocol)
        write_json(root / "strategy.json", STRATEGY_TEMPLATE)
        for name in ("sets", "history", "critic"):
            (root / name).mkdir(exist_ok=True)
        (root / ".gitignore").write_text(".cache/\n", encoding="utf-8")
        workspace = cls(root)
        workspace.log({"type": "init", "question": question.strip()})
        return workspace

    # -- files ---------------------------------------------------------------------------

    def protocol(self) -> dict:
        data = read_json(self.root / MARKER)
        if not isinstance(data, dict):
            raise WorkspaceError("protocol.json must be an object")
        budget = data.get("screening_budget")
        if budget is not None and (type(budget) is not int or budget < 1):
            raise WorkspaceError("protocol.screening_budget must be a positive integer or null")
        return data

    def strategy_text(self) -> str:
        return (self.root / "strategy.json").read_text(encoding="utf-8")

    def strategy(self) -> Strategy:
        return Strategy.from_dict(read_json(self.root / "strategy.json"))

    def log(self, entry: dict) -> None:
        self._append("log.jsonl", entry)

    def _append(self, filename: str, entry: dict) -> None:
        # A buffered text-mode append can split into more than one underlying write, so two
        # `psb` processes running at once (the agent backgrounding commands, or a second
        # terminal) can interleave and corrupt a line. A single os.write of the encoded bytes to
        # an O_APPEND descriptor is one kernel call, which the OS does not interleave with
        # another process's own single call to the same file.
        line = (json.dumps({"ts": now(), **entry}, ensure_ascii=False) + "\n").encode("utf-8")
        fd = os.open(self.root / filename, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            if os.write(fd, line) != len(line):
                raise WorkspaceError(f"incomplete write to {filename}")
        finally:
            os.close(fd)

    def log_entries(self) -> list[dict]:
        path = self.root / "log.jsonl"
        if not path.exists():
            return []
        entries = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue  # a line torn by a concurrent write; skip rather than fail the reader
        return entries

    @property
    def pubmed(self) -> PubMed:
        if self._pubmed is None:
            # PSB_AS_OF (set by the eval harness) overrides the protocol, so a run cannot see
            # literature added after the source review's search, whatever the agent writes.
            as_of = os.environ.get("PSB_AS_OF") or self.protocol().get("as_of") or None
            cache = Cache(self.root / ".cache", enabled=self.use_cache)
            self._pubmed = PubMed(cache=cache, log=self.log, as_of=as_of)
        self._pubmed.as_of = os.environ.get("PSB_AS_OF") or self.protocol().get("as_of") or None
        return self._pubmed

    @pubmed.setter
    def pubmed(self, client: PubMed) -> None:
        self._pubmed = client

    @property
    def openalex(self) -> OpenAlex:
        if self._openalex is None:
            self._openalex = OpenAlex(cache=Cache(self.root / ".cache", enabled=self.use_cache), log=self.log)
        return self._openalex

    @openalex.setter
    def openalex(self, client: OpenAlex) -> None:
        self._openalex = client

    def as_of(self) -> str | None:
        return os.environ.get("PSB_AS_OF") or self.protocol().get("as_of") or None

    # -- sets ----------------------------------------------------------------------------

    def set_path(self, name: str) -> Path:
        if not name.replace("-", "_").isidentifier():
            raise WorkspaceError(f"invalid set name {name!r}")
        return self.root / "sets" / f"{name}.json"

    def sets(self) -> dict[str, dict]:
        found = {}
        for path in sorted((self.root / "sets").glob("*.json")):
            data = read_json(path)
            if isinstance(data, dict):
                found[path.stem] = data
        return found

    def get_set(self, name: str) -> dict:
        path = self.set_path(name)
        if not path.exists():
            raise WorkspaceError(f"no set named {name!r}")
        return read_json(path)  # type: ignore[return-value]

    def save_set(self, name: str, role: str, pmids: list[str], *, source: str = "", note: str = "") -> dict:
        if role not in ROLES:
            raise WorkspaceError(f"role must be one of {', '.join(ROLES)}")
        overlap = {
            other: sorted(set(pmids) & set(data.get("pmids", [])))
            for other, data in self.sets().items()
            if other != name and data.get("role") != role
        }
        data = {"role": role, "pmids": pmids, "source": source, "note": note, "updated": now()}
        write_json(self.set_path(name), data)
        self.log({"type": "set", "name": name, "role": role, "size": len(pmids)})
        return {"name": name, **data, "overlap_with_other_roles": {k: v for k, v in overlap.items() if v}}

    def split_set(self, name: str, into: str, held: list[str], *, source: str) -> None:
        """Publish the holdout before removing anything from the development set."""
        original, target = self.set_path(name), self.set_path(into)
        data = self.get_set(name)
        if data["role"] not in MINING_ROLES:
            raise WorkspaceError("split a seed or relevant set only")
        if target.exists():
            raise WorkspaceError(f"set {into!r} already exists; choose a new name with --into")
        selected = set(held)
        remaining = [p for p in data["pmids"] if p not in selected]
        if not selected or not remaining or not selected.issubset(data["pmids"]):
            raise WorkspaceError("split requires nonempty development and validation subsets")
        stamp = now()
        with tempfile.TemporaryDirectory(dir=original.parent) as staging:
            dev, validation = Path(staging) / "dev.json", Path(staging) / "validation.json"
            write_json(dev, {**data, "pmids": remaining, "updated": stamp})
            write_json(validation, {"role": "validation", "pmids": held, "source": source, "note": "", "updated": stamp})
            _publish_split(dev, original, validation, target)
        self.log({"type": "set", "name": name, "role": data["role"], "size": len(remaining)})
        self.log({"type": "set", "name": into, "role": "validation", "size": len(held)})

    def held_out_pmids(self) -> set[str]:
        return {p for d in self.sets().values() if d.get("role") not in MINING_ROLES for p in d["pmids"]}

    def mining_pmids(self, names: list[str] | None = None, *, allow_held_out: bool = False) -> list[str]:
        """A named development set must respect holdouts in every other set too."""
        sets = self.sets()
        for name in names or []:
            if name not in sets:
                raise WorkspaceError(f"no set named {name!r}")
        held = self.held_out_pmids()
        chosen = set()
        for name, data in sets.items():
            if names and name not in names:
                continue
            if data["role"] in MINING_ROLES:
                chosen.update(set(data["pmids"]) - held)
            elif names and allow_held_out:
                chosen.update(data["pmids"])
        return sorted(chosen, key=int)

    def record_mining(self, pmids: list[str], *, via: str = "terms rank", evaluation: dict | None = None) -> list[str]:
        """Record actual disclosures and freeze each affected holdout before returning vocabulary."""
        if not pmids:
            return []
        sets = self.sets()
        evidence = self.mining_snapshot(sets)
        shown = set(pmids)
        affected = {n: d for n, d in sets.items() if d["role"] not in MINING_ROLES and shown.intersection(d["pmids"])}
        if affected and evaluation is None:
            evaluation = self.last_evaluation(measured_only=True)
        cohorts = {}
        for name, data in affected.items():
            cohort = {"pmids": data["pmids"]}
            # Never substitute a post-exposure measurement for a missing baseline.
            if (name not in evidence.get("exposed_cohorts", {}) and evaluation and measured(evaluation)
                    and evaluation.get("inputs", {}).get("sets", {}).get(name) == data and name in evaluation["sets"]):
                row = evaluation["sets"][name]
                cohort["baseline"] = {"version": evaluation["version"], "run_date": evaluation["run_date"],
                                      "input_sha256": evaluation["input_sha256"], "retrieved": row["retrieved"],
                                      "in_pubmed": row["in_pubmed"], "recall_percent": row["recall_percent"]}
            cohorts[name] = cohort
        self._append("mining.jsonl", {"via": via, "pmids": pmids, "cohorts": cohorts})
        return sorted(affected)

    def mined_pmids(self) -> set[str]:
        return set(self.mining_snapshot({}).get("mined_pmids", []))

    def mining_snapshot(self, sets: dict) -> dict:
        """Fail closed on incomplete mining evidence: an omitted PMID could look independent."""
        path = self.root / "mining.jsonl"
        try:
            handle = path.open("rb")
        except FileNotFoundError:
            return {}
        mined, members, baselines = set(), {}, {}
        with handle:
            for number, line in enumerate(handle, 1):
                try:
                    ids, cohorts = _mining_entry(line)
                except (KeyError, TypeError, ValueError) as exc:
                    raise WorkspaceError(f"invalid mining.jsonl entry on line {number}") from exc
                mined.update(ids)
                for name, cohort in cohorts.items():
                    members.setdefault(name, set()).update(cohort["pmids"])
                    if "baseline" in cohort:
                        baselines.setdefault(name, cohort["baseline"])
        if not mined:
            raise WorkspaceError("mining.jsonl is empty")
        # Retain original members across removals and renames. This also covers older
        # PMID-only logs and sets created after their records were mined.
        exposed = mined.union(*members.values())
        for name, data in sets.items():
            if data["role"] not in MINING_ROLES and (name in members or exposed.intersection(data["pmids"])):
                members.setdefault(name, set()).update(data["pmids"])
        snapshot = {"mined_pmids": sorted(mined, key=int)}
        if members:
            snapshot["exposed_cohorts"] = {name: {"pmids": sorted(group, key=int)} for name, group in members.items()}
            for name, baseline in baselines.items():
                snapshot["exposed_cohorts"][name]["baseline"] = baseline
        return snapshot

    # -- records -------------------------------------------------------------------------

    def records(self) -> dict[str, dict]:
        path = self.root / "records.jsonl"
        if not path.exists():
            return {}
        found = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                found[str(record.get("pmid"))] = record
        return found

    def ensure_records(self, pmids: list[str]) -> dict[str, dict]:
        """Records for ``pmids``, fetching and storing any not yet in records.jsonl."""
        stored = self.records()
        missing = [p for p in pmids if p not in stored]
        if missing:
            fetched = self.pubmed.fetch(missing)
            with (self.root / "records.jsonl").open("a", encoding="utf-8") as handle:
                for record in fetched:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                    stored[str(record["pmid"])] = record
        return {p: stored[p] for p in pmids if p in stored}

    # -- history -------------------------------------------------------------------------

    def versions(self) -> list[dict]:
        return [read_json(p) for p in sorted((self.root / "history").glob("v*.json"))]  # type: ignore[misc]

    def measurement_history(self) -> list[dict]:
        """Use the first measured retry for a version whose original attempt failed."""
        versions = self.versions()
        pending = {v["version"]: v for v in versions if not measured(v["evaluation"])}
        if pending:
            for attempt in self.attempts():
                ev = attempt["evaluation"]
                if ev.get("version") in pending and measured(ev):
                    pending.pop(ev["version"])["evaluation"] = ev
                if not pending:
                    break
        return versions

    def last_evaluation(self, *, measured_only: bool = False) -> dict | None:
        """Read newest first, usually only one file even in long builds."""
        for path in sorted((self.root / "attempts").glob("*.json"), reverse=True):
            ev = read_json(path)["evaluation"]
            if not measured_only or measured(ev):
                return ev
        return None

    def save_version(self, evaluation: dict, note: str) -> dict:
        versions = self.versions()
        number = len(versions) + 1
        entry = {
            "version": number,
            "created": now(),
            "note": note,
            "strategy_sha256": sha256_text(json.dumps(self.strategy().to_dict(), sort_keys=True)),
            "protocol_sha256": sha256_text(json.dumps(self.protocol(), sort_keys=True)),
            "strategy": self.strategy().to_dict(),
            "evaluation": evaluation,
        }
        write_json(self.root / "history" / f"v{number:03d}.json", entry)
        self.log({"type": "version", "version": number, "note": note})
        return entry


    def save_attempt(self, evaluation: dict, *, purpose: str = "eval") -> dict:
        attempt_id = f"{time.time_ns()}-{uuid.uuid4().hex[:8]}"
        entry = {"attempt_id": attempt_id, "created": now(), "purpose": purpose, "evaluation": evaluation}
        write_json(self.root / "attempts" / f"{attempt_id}.json", entry)
        self.log({"type": "evaluation_attempt", "attempt_id": attempt_id, "ok": evaluation.get("ok")})
        return entry

    def attempts(self) -> list[dict]:
        return [read_json(p) for p in sorted((self.root / "attempts").glob("*.json"))]
