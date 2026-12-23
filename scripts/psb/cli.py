"""`psb` command line. Every command prints one JSON object; failures exit non-zero with
``{"ok": false, "error": ...}``. Commands that touch PubMed log each request to the workspace."""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from . import config, deliver, discover, mesh, progress, terms, validation, workload
from .evaluate import compare, evaluate
from .ncbi import LINKNAMES, NcbiError, PubMed
from .openalex import OpenAlexError
from .strategy import StrategyError, lint, numbered_lines, full_query
from .workspace import (ROLES, Workspace, WorkspaceError, exposed_pmids, find_root, measured,
                        normalize_pmids, now, read_json, sha256_text)


class UsageError(RuntimeError):
    pass


def emit(data: object) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False)
    try:
        sys.stdout.write(text + "\n")
    except UnicodeEncodeError:
        sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=True) + "\n")


def workspace(args) -> Workspace:
    ws = Workspace(find_root(args.workspace), use_cache=not args.no_cache)
    ws.log({"type": "command", "argv": args.argv})
    return ws


def query_arg(args) -> str:
    if args.file:
        return Path(args.file).read_text(encoding="utf-8").strip()
    if not args.query:
        raise UsageError("give a query or --file")
    return " ".join(args.query).strip()


def pmid_args(ws: Workspace, pmids: list[str], set_names: list[str] | None) -> list[str]:
    found = normalize_pmids(pmids or [])
    for name in set_names or []:
        found += [p for p in ws.get_set(name).get("pmids", []) if p not in found]
    if not found:
        raise UsageError("no PMIDs given")
    return found


# -- commands ---------------------------------------------------------------------------------

def cmd_init(args) -> dict:
    ws = Workspace.create(Path(args.directory), args.question or "")
    return {"ok": True, "workspace": str(ws.root), "next": "fill protocol.json (concepts, roles, eligibility), then build strategy.json"}


def cmd_status(args) -> dict:
    ws = workspace(args)
    protocol = ws.protocol()
    strategy = ws.strategy()
    versions = ws.versions()
    sets = ws.sets()
    critic = sorted(p.name for p in (ws.root / "critic").glob("round-*.json"))
    concepts = protocol.get("concepts") or []
    todo = []
    if not protocol.get("question"):
        todo.append("state the plain-language question in protocol.json")
    if not concepts:
        todo.append("record concepts with roles (search / screen / optional) in protocol.json")
    if not protocol.get("scope_confirmed") and not str(protocol.get("notes") or "").strip():
        todo.append("confirm concept roles and limits with the user (or note why not in protocol.notes)")
    if not strategy.blocks:
        todo.append("draft strategy.json blocks")
    if not sets and protocol.get("depth") != "quick":
        todo.append("add known relevant PMIDs (psb set add) so recall can be measured")
    if not versions:
        todo.append("run psb eval")
    elif versions[-1]["strategy_sha256"] != sha256_text(json.dumps(strategy.to_dict(), sort_keys=True)):
        todo.append("strategy.json changed since the last psb eval")
    if not critic:
        todo.append("run a critic round (psb critic packet)")
    try:
        last = ws.last_evaluation()
        if last is None and versions:
            last = versions[-1]["evaluation"]
    except (WorkspaceError, OSError) as exc:
        todo.append(f"cannot read the latest evaluation: {exc}")
        last = None
    try:
        inputs = validation.input_snapshot(ws)
    except (WorkspaceError, OSError) as exc:
        inputs = None
        recovery = ("Restore mining.jsonl from a complete backup before running psb eval. Do not discard mining evidence."
                    if "mining.jsonl" in str(exc) else "Repair the workspace inputs before running psb eval.")
        todo.append(f"cannot verify validation inputs ({exc}). {recovery}")
    summary = None
    if last is not None:
        current = inputs is not None and last.get("input_sha256") == validation.digest(inputs)
        rows = (last.get("sets") or {}) if current else {}
        summary = {"count": last.get("count"), "measured": measured(last), "current": current,
                   "recall": {n: s.get("recall_percent") for n, s in rows.items()},
                   "development_recall": [n for n in rows if n in (inputs or {}).get("exposed_cohorts", {})]}
        if inputs is not None and not current:
            todo.append("inputs changed since the last evaluation; run psb eval")
        elif current and not summary["measured"]:
            todo.append("the last evaluation was incomplete; run psb eval again")
    delivery = deliver.verify_delivery(ws)
    if not delivery["ok"] and (ws.root / "validation-manifest.json").exists():
        todo.append(f"the delivery is no longer current: {delivery['error']}")
    sent, reminders = progress.stage_reminders(ws)
    todo += reminders
    return {
        "ok": True,
        "workspace": str(ws.root),
        "question": protocol.get("question"),
        "as_of": protocol.get("as_of"),
        "depth": protocol.get("depth"),
        "concepts": [{"id": c.get("id"), "role": c.get("role")} for c in concepts],
        "blocks": [{"id": b.id, "terms": len(b.terms)} for b in strategy.blocks],
        **({"optional_blocks": [{"id": b.id, "terms": len(b.terms)} for b in strategy.optional]} if strategy.optional else {}),
        "sets": {name: {"role": d.get("role"), "size": len(d.get("pmids", []))} for name, d in sets.items()},
        "versions": len(versions),
        "last_eval": summary,
        "critic_rounds": critic,
        "delivery": delivery,
        "stage_summaries_sent": sent,
        "todo": todo,
    }


def cmd_count(args) -> dict:
    ws = workspace(args)
    query = query_arg(args)
    if args.purpose == "frame":
        raise UsageError("a frame sample is drawn from OpenAlex: psb sample --source openalex --purpose frame --topic T...")
    result = ws.pubmed.search(query)
    body = {"ok": True, **result}
    if args.purpose:
        progress.attach(body, ws, f"search:{args.purpose}", {"query": query, "count": result["count"]})
    return body


def cmd_fetch(args) -> dict:
    ws = workspace(args)
    pmids = pmid_args(ws, args.pmids, args.set)
    records = ws.ensure_records(pmids)
    rows = [
        {"pmid": p, "year": r.get("year"), "title": r.get("title"), "publication_types": r.get("publication_types"),
         "mesh": [h["name"] for h in r.get("mesh", [])][: args.mesh],
         **({"abstract": r.get("abstract")} if args.abstracts else {})}
        for p, r in records.items()
    ]
    return {"ok": True, "found": len(records), "missing": [p for p in pmids if p not in records], "records": rows}


def cmd_sample(args) -> dict:
    ws = workspace(args)
    if args.source == "openalex":
        if args.purpose == "frame":
            if args.query or args.file:
                raise UsageError("a frame sample takes --topic, not a query")
            return discover.frame_sample(ws, args.topic or [], n=args.n, seed=args.seed)
        if args.purpose != "prior-reviews":
            raise UsageError("OpenAlex sampling supports --purpose prior-reviews and --purpose frame only")
        return discover.prior_reviews(ws, query_arg(args), n=args.n)
    if args.purpose == "frame":
        raise UsageError("a frame sample is drawn from OpenAlex: add --source openalex")
    if args.topic:
        raise UsageError("--topic needs --source openalex --purpose frame")
    query = query_arg(args)
    first = ws.pubmed.search(query, retmax=0)
    total = first["count"]
    if not total:
        body = {"ok": True, "count": 0, "records": []}
        if args.purpose:
            progress.attach(body, ws, f"search:{args.purpose}", {"query": query, "count": 0, "shown": 0})
        return body
    start = random.Random(args.seed).randrange(max(1, min(total, 9999) - args.n + 1)) if args.random else 0
    pmids = ws.pubmed.search(query, retmax=args.n, retstart=start)["pmids"]
    withheld = 0
    if args.purpose == "noise-check":
        # Sampling a difference must not expose a benchmark miss for term mining.
        held = ws.held_out_pmids()
        withheld = len(held.intersection(pmids))
        pmids = [p for p in pmids if p not in held]
    records = ws.ensure_records(pmids)
    body = {
        "ok": True, "count": total, "retstart": start,
        "records": [{"pmid": p, "year": r.get("year"), "title": r.get("title")} for p, r in records.items()],
    }
    if withheld:
        body["withheld"] = withheld
    if args.purpose == "prior-reviews":
        # PubMed holds a reference list mostly for records that are also in PMC.
        for row in body["records"]:
            row["in_pmc"] = bool(records[row["pmid"]].get("pmcid"))
        body["note"] = ("in_pmc marks the reviews whose reference list PubMed is likely to hold "
                        "(psb neighbors <PMID> --links refs). A reference list is the main source of known records "
                        "that do not depend on your own search wording: prefer those reviews, and use a review of an "
                        "overlapping or broader topic when none matches the scope exactly.")
        if body["records"] and not args.no_openalex:
            counts = discover.reference_counts(ws, [row["pmid"] for row in body["records"]])
            if "counts" in counts:
                for row in body["records"]:
                    row["refs_openalex"] = counts["counts"].get(row["pmid"])
                body["note"] += (" refs_openalex is the number of references OpenAlex holds for the review (null: not in "
                                 "OpenAlex); a review that PubMed has no list for may still have one there "
                                 "(psb neighbors <PMID> --links refs --source openalex).")
            else:
                body["openalex"] = "unavailable: " + counts["error"]
    if args.purpose:
        def data() -> dict:
            found = {"query": query, "count": total, "shown": len(records), "retstart": start}
            if args.purpose in progress.CANDIDATE_PURPOSES and records:
                label = f"{progress.PURPOSES[args.purpose]} {progress.code(progress.clean(query, 80))}"
                found["batch"] = progress.record_batch(ws, args.purpose, label, list(records), total=total, query=query)["batch"]
            return found
        progress.attach(body, ws, f"search:{args.purpose}", data)
    return body


def cmd_neighbors(args) -> dict:
    ws = workspace(args)
    outside = getattr(args, "outside_strategy", False)
    if outside:
        if args.source != "pubmed" or args.links != "similar":
            raise UsageError("--outside-strategy requires PubMed --links similar")
        evaluation = deliver.latest_evaluation(ws)
        if not evaluation.get("ok") or not measured(evaluation):
            raise UsageError("run a successful psb eval before requesting a supplement")
        args.exclude_known = True
    if args.max_per_seed < 1 or args.limit < 1:
        raise UsageError("--max-per-seed and --limit must be positive")
    if args.source == "openalex":
        links = [link.strip() for link in args.links.split(",") if link.strip()]
        return discover.neighbors(ws, discover.identifiers(ws, args.pmids, args.set), links=links,
                                  max_per_seed=args.max_per_seed, limit=args.limit, exclude_known=args.exclude_known,
                                  set_names=args.set or [])
    pmids = pmid_args(ws, args.pmids, args.set)
    if outside:
        if ws.held_out_pmids().intersection(pmids):
            raise UsageError("use development records only, without validation or benchmark PMIDs")
        if ws.pubmed.as_of and set(pmids) - ws.pubmed.existing(pmids):
            raise UsageError("all supplement origins must be available in PubMed by the current cutoff")
    known = {p for d in ws.sets().values() for p in d.get("pmids", [])} if args.exclude_known else set()
    scores: dict[str, dict] = {}
    no_refs: list[str] = []
    truncated = []
    raw_links = 0
    for link in args.links.split(","):
        link = link.strip()
        if link not in LINKNAMES:
            raise UsageError(f"unknown link {link!r}; use {', '.join(LINKNAMES)}")
        for pmid in pmids:
            linked = ws.pubmed.links(pmid, link)
            raw_links += len(linked)
            if len(linked) > args.max_per_seed:
                truncated.append({"pmid": pmid, "link": link, "available": len(linked), "kept": args.max_per_seed})
            if link == "refs" and not linked:
                no_refs.append(pmid)
            for row in linked[: args.max_per_seed]:
                entry = scores.setdefault(row["pmid"], {"pmid": row["pmid"], "from": [], "links": set(), "best_score": 0})
                entry["from"].append(pmid)
                entry["links"].add(link)
                entry["best_score"] = max(entry["best_score"], row["score"] or 0)
    candidates = [e for p, e in scores.items() if p not in known and p not in pmids]
    if ws.pubmed.as_of and candidates:
        dated = ws.pubmed.existing([e["pmid"] for e in candidates])
        candidates = [e for e in candidates if e["pmid"] in dated]
    if outside:
        already = ws.pubmed.among(evaluation["query"], [e["pmid"] for e in candidates])
        candidates = [e for e in candidates if e["pmid"] not in already]
    candidates.sort(key=lambda e: (-len(set(e["from"])), -e["best_score"], e["pmid"]))
    rows = [{**e, "links": sorted(e["links"]), "from": sorted(set(e["from"]))} for e in candidates[: args.limit]]
    body = {"ok": True, "seeds": len(pmids), "candidates": len(candidates), "shown": len(rows), "rows": rows,
            "raw_links": raw_links, "truncated": truncated,
            "note": "Neighbours are candidates, not relevant records: screen them before using them for mining."}
    if outside:
        body["outside_strategy"] = {"version": evaluation["version"], "already_retrieved": len(already),
                                    "complete": not truncated and len(rows) == len(candidates)}
    if truncated or len(rows) < len(candidates):
        body["note"] += (" Some links or candidates were omitted. --max-per-seed caps each link type before "
                         "deduplication and exclusions. --limit caps the final list shown for screening.")
    if no_refs:
        body["no_reference_list"] = no_refs
        body["note"] += (" PubMed holds no reference list for " + ", ".join(no_refs) + ": it has them mostly for records "
                         "in PMC. OpenAlex often holds one: psb neighbors " + " ".join(no_refs) + " --links refs --source "
                         "openalex. Otherwise try another review (psb sample --purpose prior-reviews marks in_pmc and "
                         "refs_openalex), or ask the user for the included studies.")
    def data() -> dict:
        links = [link.strip() for link in args.links.split(",")]
        in_sets = {p for d in ws.sets().values() for p in d.get("pmids", [])}
        found = {"links": links, "from": pmids, "sets": sorted(set(args.set or [])), "candidates": len(candidates),
                 "shown": len(rows), "exclude_known": args.exclude_known,
                 "per_link": {link: sum(1 for e in candidates if link in e["links"]) for link in links},
                 "known": sum(1 for p in scores if p in in_sets and p not in pmids)}
        if outside:
            found["outside_strategy"] = body["outside_strategy"]
        if rows or truncated or outside:
            found["truncated"] = truncated
            found["batch"] = progress.record_batch(ws, "neighbors:" + ",".join(links), progress.neighbors_label(links, pmids, found["sets"]),
                                                   [r["pmid"] for r in rows], total=len(candidates), origin=pmids,
                                                   query=evaluation["query"] if outside else None,
                                                   outside_strategy=body.get("outside_strategy"),
                                                   origins={r["pmid"]: r["from"] for r in rows}, truncated=truncated)["batch"]
        return found
    return progress.attach(body, ws, "neighbors", data)


def cmd_resolve(args) -> dict:
    ws = workspace(args)
    resolved, unresolved = {}, []
    pmcids = [i for i in args.ids if i.upper().startswith("PMC")]
    if pmcids:
        resolved.update(ws.pubmed.idconv(pmcids))
    for ident in args.ids:
        if ident in resolved:
            continue
        clean = ident.strip()
        if clean.isdigit():
            # PubMed answers 0005[uid] as 5: store the PMID it will report, or the existence check
            # wrongly calls the record missing. An all-zero identifier is not a PMID.
            if clean.lstrip("0"):
                resolved[ident] = clean.lstrip("0")
        elif clean.lower().startswith(("10.", "doi:", "https://doi.org/")):
            doi = clean.split("doi.org/")[-1].removeprefix("doi:").strip()
            hits = ws.pubmed.search(f'"{doi}"[doi]', retmax=2, dated=False)["pmids"]
            if len(hits) == 1:
                resolved[ident] = hits[0]
    unresolved = [i for i in args.ids if i not in resolved]
    exists = ws.pubmed.existing(resolved.values()) if resolved else set()
    body = {"ok": True, "resolved": resolved, "not_in_pubmed_or_after_as_of": sorted(set(resolved.values()) - exists), "unresolved": unresolved}
    def data() -> dict:
        message = {**body, "given": len(args.ids)}
        # Screening normalises PMIDs, so the batch must too, or attribution misses "00123".
        found = sorted({p for p in normalize_pmids(list(resolved.values())) if p in exists}, key=int)
        if found:
            message["batch"] = progress.record_batch(ws, "resolve", "Resolved identifiers", found, total=len(found))["batch"]
        return message
    return progress.attach(body, ws, "resolve", data)


def cmd_mesh(args) -> dict:
    ws = workspace(args)
    if args.mesh_command == "lookup":
        return {"ok": True, **mesh.lookup(ws.pubmed, " ".join(args.term), limit=args.limit)}
    return {"ok": True, **mesh.show(ws.pubmed, " ".join(args.identifier), counts=not args.no_counts)}


def cmd_set(args) -> dict:
    ws = workspace(args)
    if args.set_command == "list":
        return {"ok": True, "roles": ROLES, "sets": {n: {"role": d["role"], "size": len(d["pmids"]), "source": d.get("source")} for n, d in ws.sets().items()}}
    if args.set_command == "add":
        existing = ws.get_set(args.name)["pmids"] if ws.set_path(args.name).exists() else []
        pmids = existing + [p for p in normalize_pmids(args.pmids) if p not in existing]
        body = {"ok": True, **ws.save_set(args.name, args.role, pmids, source=args.source, note=args.note)}
        return progress.attach(body, ws, "set", {"name": args.name, "role": args.role, "before": len(existing),
                                                 "after": len(pmids), "added": pmids[len(existing):],
                                                 "overlap": body["overlap_with_other_roles"]})
    if args.set_command == "remove":
        data = ws.get_set(args.name)
        drop = set(normalize_pmids(args.pmids))
        body = {"ok": True, **ws.save_set(args.name, data["role"], [p for p in data["pmids"] if p not in drop], source=data.get("source", ""), note=data.get("note", ""))}
        return progress.attach(body, ws, "set", {"name": args.name, "role": data["role"], "before": len(data["pmids"]),
                                                 "after": len(body["pmids"]), "removed": [p for p in data["pmids"] if p in drop],
                                                 "overlap": body["overlap_with_other_roles"]})
    # split: move a random fraction of one set into a held-out validation set
    if not 0 < args.fraction < 1:
        raise UsageError("--fraction must be greater than 0 and less than 1")
    data = ws.get_set(args.name)
    pmids = list(data["pmids"])
    size = max(1, round(len(pmids) * args.fraction))
    if size >= len(pmids):
        raise UsageError("split would leave nothing for development")
    evidence = ws.mining_snapshot(ws.sets())
    if args.into in evidence.get("exposed_cohorts", {}):
        raise UsageError("this name was used for an exposed holdout. Choose a new name with --into")
    mined = exposed_pmids(evidence)
    eligible = [p for p in pmids if p not in mined]
    if size > len(eligible):
        raise UsageError("too few unmined records for this split; hold records out before running terms rank")
    held = sorted(random.Random(args.seed).sample(eligible, size))
    ws.split_set(args.name, args.into, held, source=f"split from {args.name} (seed {args.seed}, fraction {args.fraction})")
    body = {"ok": True, "development": len(pmids) - len(held), "validation": len(held), "validation_set": args.into,
            "note": "Do not mine the validation set. Every psb eval shows its recall, so it is consulted repeatedly: report it as semi-independent."}
    return progress.attach(body, ws, "split", {"name": args.name, "into": args.into, "development": body["development"],
                                               "validation": body["validation"]})


def cmd_lint(args) -> dict:
    ws = workspace(args)
    strategy = ws.strategy()
    issues = lint(strategy, concepts=ws.protocol().get("concepts") or [])
    body = {"ok": not any(i["severity"] == "error" for i in issues), "issues": issues}
    if not strategy.structural_errors():
        body["lines"] = [{"n": l["n"], "text": l["text"]} for l in numbered_lines(strategy)]
        body["query"] = full_query(strategy)
    return body


def _eval_signature(evaluation: dict) -> tuple:
    return (evaluation.get("count"), evaluation.get("review_sha256"),
            validation.digest(evaluation.get("translation_issues", [])),
            validation.digest(evaluation.get("sets", {})))


def cmd_screening_queue(args) -> dict:
    def pmids(path):
        # Normalize one line at a time so a large export stays linear in size.
        with path.open(encoding="utf-8-sig") as stream:
            return {p for line in stream for p in normalize_pmids([line])}

    files = args.original + args.revised
    if len({path.resolve() for path in files}) != 6:
        raise UsageError("Supply six separate search exports.")
    return workload.screening_queue([pmids(f) for f in args.original], [pmids(f) for f in args.revised])


def cmd_eval(args) -> dict:
    ws = workspace(args)
    evaluation = evaluate(ws, term_counts=not args.no_term_counts, term_impact=getattr(args, "term_impact", False),
                          compare_version=getattr(args, "compare_version", None))
    deliver.record_evaluation(ws, evaluation, note=args.note)
    attempt = ws.save_attempt(evaluation)
    output = dict(evaluation, attempt_id=attempt["attempt_id"])
    progress.attach(output, ws, "eval", {"evaluation": evaluation, "note": args.note})
    if args.brief:
        # What an agent reads after each revision: counts, recall, misses, diagnostics, issues. The
        # bulky evidence (every line's translation, the MeSH check of every heading, the inputs it
        # wrote itself) stays in the saved attempt.
        omitted = [key for key in ("lines", "retrieved_known", "vocabulary", "inputs", "translation") if output.pop(key, None) is not None]
        output["omitted"] = {"keys": omitted, "where": f"psb eval without --brief, or attempts/{attempt['attempt_id']}.json"}
    output.pop("known_in_pubmed", None)
    return output


def cmd_terms(args) -> dict:
    ws = workspace(args)
    strategy = ws.strategy()
    if args.terms_command == "rank":
        if args.set:
            held_out = {n for n, d in ws.sets().items() if d.get("role") in {"validation", "benchmark"}}
            bad = [n for n in args.set if n in held_out]
            if bad and not args.allow_held_out:
                raise UsageError(f"{', '.join(bad)} is held out. Mining it would turn the entire set into development evidence.")
        pmids = ws.mining_pmids(args.set, allow_held_out=args.allow_held_out)
        if not pmids:
            raise UsageError("no mining records: add seed or relevant records outside held-out sets")
        records = list(ws.ensure_records(pmids).values())
        body = {"ok": True, **terms.rank(ws.pubmed, records, strategy, fields=args.fields.split(","),
                                          budget=args.budget, min_df=args.min_df, include_covered=args.include_covered)}
        affected = ws.record_mining([r["pmid"] for r in records])
        body["exposed_cohorts"] = affected
        return progress.attach(body, ws, "terms-rank", {"sets": sorted(set(args.set or [])), "held_out_mined": affected,
                                                        "records": body["records"], "candidates": body["candidates"],
                                                        "already_covered": body["already_covered"], "scored": len(body["scored"])})
    evaluation = ws.last_evaluation()
    if not evaluation or not measured(evaluation):
        raise UsageError("run psb eval first")
    # Allow successive diagnoses of the same measurement, including --set filters.
    # A change to the query or set membership would misattribute the diagnosis.
    inputs = evaluation["inputs"]
    if inputs["strategy"] != strategy.to_dict() or inputs["sets"] != ws.sets() or inputs["as_of"] != ws.pubmed.as_of:
        raise UsageError("workspace changed since the last measurement. Run psb eval first")
    selected = set(args.set or [])
    missed = [m["pmid"] for m in evaluation.get("misses", []) if not selected or selected.intersection(m["sets"])]
    records = list(ws.ensure_records(missed).values())
    report = terms.miss_report(records, evaluation, strategy)
    shown = [row["pmid"] for row in report]
    affected = ws.record_mining(shown, via="terms miss", evaluation=evaluation)
    shown_ids = set(shown)
    causes: dict[str, int] = {}
    for row in report:
        for found in row["diagnosis"]:
            causes[found["cause"]] = causes.get(found["cause"], 0) + 1
    body = {"ok": True, "version": evaluation["version"], "misses": report, "exposed_cohorts": affected,
            "causes": {name: terms.CAUSES[name] for name in terms.CAUSES if name in causes},
            "note": "Diagnosis identifies likely reasons for each miss. Test candidate terms with psb eval. "
                    "Exposed validation and benchmark sets now count as development, even without query changes."}
    return progress.attach(body, ws, "terms-miss", {"version": body["version"], "causes": causes, "exposed_cohorts": affected,
                                                    "misses": [m for m in evaluation.get("misses", []) if m["pmid"] in shown_ids]})


def cmd_critic(args) -> dict:
    ws = workspace(args)
    if args.critic_command == "packet":
        rounds = deliver.critic_rounds(ws)
        path = deliver.critic_packet(ws)
        body = {"ok": True, "packet": str(path),
                "next": "give only this file to a fresh-context reviewer (subagent) and save its JSON as "
                        f"critic/round-N.json; then run psb critic check"}
        return progress.attach(body, ws, "critic-packet", {"rounds_before": rounds, "packet": path.name})
    if args.critic_command == "override":
        body = {"ok": True, **deliver.override_finding(ws, args.finding, args.reason)}
        return progress.attach(body, ws, "critic-override", {"id": args.finding})
    paths = deliver.round_paths(ws)
    path = Path(args.round) if args.round else (paths[-1] if paths else None)
    if path is None:
        raise UsageError("no critic/round-*.json to check")
    body = {"round_file": str(path), **deliver.check_round(ws, path)}
    data = read_json(path)
    if isinstance(data, dict) and type(data.get("round")) is int:
        return progress.attach(body, ws, "critic-check", {"round": data, "check": dict(body)})
    return progress.attach(body, ws, "critic-invalid", {"file": path.name, "problems": body.get("problems")})


def cmd_report(args) -> dict:
    ws = workspace(args)
    result = deliver.report(ws, diagnostic=args.diagnostic, note=args.note)
    return progress.attach(result, ws, "report", {"result": dict(result), "diagnostic": args.diagnostic})


def cmd_screen(args) -> dict:
    ws = workspace(args)
    entries = progress.record_screening(ws, include=args.include, exclude=args.exclude, uncertain=args.uncertain,
                                        reason=args.reason, file=args.file)
    body = {"ok": True, "recorded": len(entries),
            "decisions": {d: [e["pmid"] for e in entries if e["decision"] == d] for d in progress.DECISIONS},
            "note": "Screening decisions are a record only: add includes to a set with psb set add."}
    return progress.attach(body, ws, "screen", {"entries": entries})


def cmd_progress(args) -> dict:
    if args.stage == "intake-request":
        return {"ok": True, "stage": args.stage,
                "progress": progress.render(None, "intake-request", {"have_question": args.have_question})}
    ws = workspace(args)
    if args.stage == "list":
        return {"ok": True, "messages": progress.messages(ws)}
    return {"ok": True, "stage": args.stage, "progress": progress.emit(ws, f"stage:{args.stage}")}


def cmd_known(args) -> dict:
    ws = workspace(args)
    return discover.profile(ws, n=args.n, seed=args.seed)


def cmd_log(args) -> dict:
    ws = Workspace(find_root(args.workspace))
    entries = ws.log_entries()
    ncbi = [e for e in entries if e.get("type") == "ncbi"]
    openalex = [e for e in entries if e.get("type") == "openalex"]
    return {"ok": True, "entries": len(entries), "ncbi_requests": len(ncbi),
            "from_cache": sum(1 for e in ncbi if e.get("cache")), "openalex_requests": len(openalex),
            "openalex_from_cache": sum(1 for e in openalex if e.get("cache")),
            "tail": entries[-args.tail:] if args.tail else []}


def cmd_doctor(args) -> dict:
    pm = PubMed()
    result = pm.search("asthma[tiab]", dated=False)
    return {"ok": True, "email_configured": bool(pm.email), "api_key_configured": bool(pm.api_key),
            "rate_per_second": pm.per_second, "test_query": "asthma[tiab]", "test_count": result["count"]}


def cmd_cache(args) -> dict:
    ws = Workspace(find_root(args.workspace))
    if args.clear:
        return {"ok": True, "removed": ws.pubmed.cache.clear()}
    entries = list((ws.root / ".cache").glob("*/*.json")) if (ws.root / ".cache").is_dir() else []
    return {"ok": True, "entries": len(entries), "directory": str(ws.root / ".cache")}


# -- parser ------------------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="psb", description="PubMed search builder tools")
    parser.add_argument("--workspace", help="run workspace (default: nearest directory with protocol.json)")
    parser.add_argument("--no-cache", action="store_true", help="bypass the workspace NCBI and OpenAlex caches")
    parser.add_argument("--env-file", help="read NCBI settings from this file instead of the skill's .env")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create a run workspace")
    p.add_argument("directory")
    p.add_argument("--question", default="")
    p.set_defaults(func=cmd_init)

    sub.add_parser("status", help="what exists and what is still to do").set_defaults(func=cmd_status)

    for name, func, help_text in (("count", cmd_count, "count a query and show PubMed's translation"),
                                  ("sample", cmd_sample, "fetch a few records a query retrieves")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("query", nargs="*")
        p.add_argument("--file")
        p.add_argument("--purpose", choices=sorted(progress.PURPOSES),
                       help="announce this search to the user (prior-reviews and pilot also record a candidate batch)")
        if name == "sample":
            p.add_argument("--n", type=int, default=10)
            p.add_argument("--random", action="store_true", help="sample from a random offset")
            p.add_argument("--seed", type=int, default=1)
            p.add_argument("--source", choices=["pubmed", "openalex"], default="pubmed",
                           help="openalex: prior reviews in OpenAlex, or a frame sample (--purpose frame --topic T...)")
            p.add_argument("--topic", action="append", help="frame sample: an OpenAlex topic ID (repeat for a second)")
            p.add_argument("--no-openalex", action="store_true",
                           help="prior-reviews: do not ask OpenAlex how many references each review has")
        p.set_defaults(func=func)

    p = sub.add_parser("fetch", help="fetch and store records")
    p.add_argument("pmids", nargs="*")
    p.add_argument("--set", action="append")
    p.add_argument("--abstracts", action="store_true")
    p.add_argument("--mesh", type=int, default=12, help="MeSH headings shown per record")
    p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("neighbors", help="similar, citing, or cited records of known PMIDs")
    p.add_argument("pmids", nargs="*")
    p.add_argument("--set", action="append")
    p.add_argument("--links", default="similar")
    p.add_argument("--max-per-seed", type=int, default=50)
    p.add_argument("--limit", type=int, default=100)
    p.add_argument("--exclude-known", action="store_true", help="drop PMIDs already in a set")
    p.add_argument("--outside-strategy", action="store_true",
                   help="only PubMed similar articles outside the current evaluation and all known sets")
    p.add_argument("--source", choices=["pubmed", "openalex"], default="pubmed",
                   help="openalex: reference lists (refs) and citing works (citedin) from OpenAlex; origins may be DOIs or OpenAlex IDs")
    p.set_defaults(func=cmd_neighbors)

    p = sub.add_parser("known", help="diagnostics on the known-record sets")
    ksub = p.add_subparsers(dest="known_command", required=True)
    q = ksub.add_parser("profile", help="OpenAlex topics and decades of the known set against a sample of the result")
    q.add_argument("--n", type=int, default=200, help="records sampled from the current result")
    q.add_argument("--seed", type=int, default=1)
    p.set_defaults(func=cmd_known)

    p = sub.add_parser("resolve", help="PMIDs from PMIDs, DOIs, or PMCIDs")
    p.add_argument("ids", nargs="+")
    p.set_defaults(func=cmd_resolve)

    p = sub.add_parser("mesh", help="MeSH lookup and details")
    msub = p.add_subparsers(dest="mesh_command", required=True)
    q = msub.add_parser("lookup")
    q.add_argument("term", nargs="+")
    q.add_argument("--limit", type=int, default=8)
    q = msub.add_parser("show")
    q.add_argument("identifier", nargs="+", help="descriptor UI (D...) or exact heading")
    q.add_argument("--no-counts", action="store_true")
    p.set_defaults(func=cmd_mesh)

    p = sub.add_parser("set", help="PMID sets with roles")
    ssub = p.add_subparsers(dest="set_command", required=True)
    ssub.add_parser("list")
    q = ssub.add_parser("add")
    q.add_argument("name")
    q.add_argument("pmids", nargs="+")
    q.add_argument("--role", required=True, choices=sorted(ROLES))
    q.add_argument("--source", default="")
    q.add_argument("--note", default="")
    q = ssub.add_parser("remove")
    q.add_argument("name")
    q.add_argument("pmids", nargs="+")
    q = ssub.add_parser("split")
    q.add_argument("name")
    q.add_argument("--into", default="validation")
    q.add_argument("--fraction", type=float, default=0.3)
    q.add_argument("--seed", type=int, default=1)
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("screen", help="record screening decisions on candidate records")
    p.add_argument("--include", nargs="+", default=[])
    p.add_argument("--exclude", nargs="+", default=[])
    p.add_argument("--uncertain", nargs="+", default=[])
    p.add_argument("--reason", default="", help="reason recorded with every decision in this call")
    p.add_argument("--file", help="JSON list of {pmid, decision, reason}")
    p.set_defaults(func=cmd_screen)

    p = sub.add_parser("progress", help="the standard progress message for a workflow step")
    p.add_argument("stage", choices=["intake-request", *progress.STAGES, "list"])
    p.add_argument("--have-question", action="store_true", help="intake-request: the question is already known")
    p.set_defaults(func=cmd_progress)

    sub.add_parser("lint", help="offline checks and the numbered line set").set_defaults(func=cmd_lint)

    p = sub.add_parser("eval", help="count, recall, misses, ablation, and change since last version")
    p.add_argument("--note", default="", help="why this version changed")
    p.add_argument("--no-term-counts", action="store_true")
    p.add_argument("--compare-version", type=int, metavar="N",
                   help="replay version N and measure additions and removals under the current cutoff")
    p.add_argument("--brief", action="store_true",
                   help="omit per-line counts, translations, the MeSH check and the inputs (all kept in the saved attempt)")
    p.add_argument("--term-impact", action="store_true",
                   help="also measure the records and known records each term alone adds (two requests per term)")
    p.set_defaults(func=cmd_eval)

    p = sub.add_parser("screening-queue", help="prioritize six complete PMID exports and retain the deferred pool")
    p.add_argument("--original", nargs=3, type=Path, required=True, help="three original exports, baseline first")
    p.add_argument("--revised", nargs=3, type=Path, required=True, help="three complementary search exports")
    p.set_defaults(func=cmd_screening_queue)

    p = sub.add_parser("audit-plan", help="size a single random zero-hit check of an unscreened pool")
    p.add_argument("--remaining", type=int, required=True)
    p.add_argument("--found", type=int, required=True, help="confirmed eligible records already screened")
    p.add_argument("--target", type=int, required=True, help="target within-pool recall in percent")
    p.set_defaults(func=lambda args: workload.zero_hit_plan(args.remaining, args.found, args.target))

    p = sub.add_parser("terms", help="term mining")
    tsub = p.add_subparsers(dest="terms_command", required=True)
    q = tsub.add_parser("rank", help="rank candidate terms from known relevant records")
    q.add_argument("--set", action="append")
    q.add_argument("--fields", default="tiab,mesh")
    q.add_argument("--budget", type=int, default=40, help="background counts to spend")
    q.add_argument("--min-df", type=int, default=2)
    q.add_argument("--include-covered", action="store_true")
    q.add_argument("--allow-held-out", action="store_true")
    q = tsub.add_parser("miss", help="diagnose misses from the last eval. Exposed holdouts become development sets")
    q.add_argument("--set", action="append")
    p.set_defaults(func=cmd_terms)

    p = sub.add_parser("critic", help="PRESS critic packet and round check")
    csub = p.add_subparsers(dest="critic_command", required=True)
    csub.add_parser("packet", help="write critic/packet-N.md from the latest evaluated version")
    q = csub.add_parser("check", help="validate a critic/round-N.json")
    q.add_argument("round", nargs="?")
    q = csub.add_parser("override", help="after the closing round, deliver over an open must-fix judgment you disagree with")
    q.add_argument("finding")
    q.add_argument("--reason", required=True, help="why the finding is wrong for this search, with the evidence")
    p.set_defaults(func=cmd_critic)

    p = sub.add_parser("report", help="render audit.md from the workspace")
    p.add_argument("--fresh", action="store_true", help="compatible alias: reporting always validates live")
    p.add_argument("--diagnostic", action="store_true", help="write unfinished diagnostic output only; no final query")
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("log", help="summarise the workspace log")
    p.add_argument("--tail", type=int, default=0)
    p.set_defaults(func=cmd_log)

    sub.add_parser("doctor", help="check NCBI configuration with one live query").set_defaults(func=cmd_doctor)
    p = sub.add_parser("cache", help="inspect or clear the workspace cache")
    p.add_argument("--clear", action="store_true")
    p.set_defaults(func=cmd_cache)
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Progress text is relayed to the user verbatim: print real characters, not \u escapes.
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    args.argv = argv
    if args.env_file:
        config.use_env_file(args.env_file)
    try:
        result = args.func(args)
    except (WorkspaceError, StrategyError, UsageError, NcbiError, OpenAlexError, ValueError, OSError) as exc:
        emit({"ok": False, "error": str(exc), "error_type": type(exc).__name__})
        return 1
    emit(result)
    return 0 if result.get("ok", True) else 1
