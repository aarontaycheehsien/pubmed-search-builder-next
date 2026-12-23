"""Second stage of the evaluation: the order in which a simulated reviewer screens the result.

A Boolean search returns a set, so ``count`` charges a strategy for every record in it. A review
team that screens in ranked order reads far fewer. This module simulates that: PubMed records are
ordered by active learning, the "reviewer" labels each batch from the answer key, and the model
is refitted. The outcome is the number of records screened to reach 95% recall.

The recall target is over every reachable gold record, not only those the search retrieved.
Otherwise a narrow search that misses half the studies would look cheap for finding the rest.

The simulation is optimistic: the reviewer is never wrong, and knows only final inclusions. It
ranks strategies against each other; it does not promise a team that saving.

Needs scikit-learn (``pip install scikit-learn``). Only the evaluation does, never the skill.
"""

from __future__ import annotations

import copy
import datetime as dt
import math
import sqlite3
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path

import harness
from psb.cache import RECORD_TTL, Cache
from psb.http import Transport
from psb.ncbi import FETCH_CHUNK, NcbiError, PubMed, chunks

# Change this whenever the ordering could change: rankings are compared only within one version.
RANKER = "al-tfidf-lr/1"
TARGET_PERCENT = 95
MAX_POOL = 40_000     # larger results are not ranked: fetching their abstracts takes too long
PAGE = 9_999          # PubMed's esearch returns no more than this many PMIDs per query
BATCH = 25
PRESUMED = 100        # unseen records sampled as presumed irrelevant at each refit (AutoTAR)
FETCH_WORKERS = 3
FETCH_ATTEMPTS = 4


class RankingError(RuntimeError):
    pass


def require() -> str:
    """scikit-learn's version, or a clear refusal."""
    try:
        import sklearn
    except ImportError as exc:
        raise RankingError("ranking needs scikit-learn: pip install scikit-learn (or use --no-rank)") from exc
    return sklearn.__version__


def single_thread():
    """The many small sparse fits run several times slower when BLAS spreads them over threads."""
    from threadpoolctl import threadpool_limits  # a dependency of scikit-learn
    return threadpool_limits(1)


# -- the retrieved set ------------------------------------------------------------------------------

def pool(pm: PubMed, query: str, count: int) -> list[str]:
    """Every PMID ``query`` retrieves, splitting by Entrez date to get past PubMed's page limit."""
    def between(start: dt.date, end: dt.date) -> list[str]:
        part = f'({query}) AND ("{start:%Y/%m/%d}"[edat] : "{end:%Y/%m/%d}"[edat])'
        found = pm.search(part, retmax=PAGE)
        if found["count"] <= PAGE:
            return found["pmids"]
        if start == end:
            raise NcbiError(f"more than {PAGE} records entered PubMed on {start}")
        middle = dt.date.fromordinal((start.toordinal() + end.toordinal()) // 2)
        return between(start, middle) + between(middle + dt.timedelta(days=1), end)

    if count <= PAGE:
        pmids = pm.search(query, retmax=PAGE)["pmids"]
    else:
        last = dt.date.fromisoformat(pm.as_of) if pm.as_of else dt.date.today() + dt.timedelta(days=1)
        pmids = between(dt.date(1800, 1, 1), last)
    unique = sorted(set(pmids), key=int)
    if len(unique) != count:
        raise NcbiError(f"PubMed listed {len(unique)} PMIDs for a result of {count}")
    return unique


def record_text(record: dict) -> str:
    parts = [record.get("title", ""), record.get("abstract", ""),
             *(m["name"] for m in record.get("mesh", [])), *record.get("keywords", [])]
    return " ".join(p for p in parts if p)


class TextStore:
    """Record text on disk, shared by every strategy: runs on one topic retrieve mostly the same records."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=60)
        self.db.execute("CREATE TABLE IF NOT EXISTS texts (pmid TEXT PRIMARY KEY, text TEXT, stored REAL)")

    def get(self, pmids: list[str]) -> dict[str, str]:
        oldest = time.time() - RECORD_TTL
        found: dict[str, str] = {}
        for chunk in chunks(pmids, 500):
            marks = ",".join("?" * len(chunk))
            found.update(self.db.execute(f"SELECT pmid, text FROM texts WHERE stored > ? AND pmid IN ({marks})",
                                         (oldest, *chunk)))
        return found

    def put(self, texts: dict[str, str]) -> None:
        with self.db:
            self.db.executemany("INSERT OR REPLACE INTO texts VALUES (?, ?, ?)",
                                [(pmid, text, time.time()) for pmid, text in texts.items()])

    def close(self) -> None:
        self.db.close()


def fetch_texts(pm: PubMed, pmids: list[str], store: TextStore) -> dict[str, str]:
    texts = store.get(pmids)
    missing = [p for p in pmids if p not in texts]

    def fetch(chunk: list[str]) -> dict[str, str]:
        # A client each, sharing NCBI's rate limit. The text store replaces the much larger XML cache.
        worker = copy.copy(pm)
        worker.transport, worker.cache, worker.per_second = Transport(), Cache(None), pm.per_second / FETCH_WORKERS
        for attempt in range(FETCH_ATTEMPTS):
            try:
                records = worker.fetch(chunk)
                break
            except (HTTPException, NcbiError):  # psb's transport does not retry a body cut off part-way
                if attempt == FETCH_ATTEMPTS - 1:
                    raise
                time.sleep(2 ** attempt)
        got = {r["pmid"]: record_text(r) for r in records}
        return {p: got.get(p, "") for p in chunk}  # books have no article record: rank them on no text

    with ThreadPoolExecutor(FETCH_WORKERS) as executor:
        for got in executor.map(fetch, chunks(missing, FETCH_CHUNK)):
            if not any(got.values()):
                raise NcbiError("PubMed returned no text for a whole batch of records")
            store.put(got)
            texts.update(got)
    return texts


# -- ordering ---------------------------------------------------------------------------------------

def bm25(texts: list[str], question: str, k1: float = 1.2, b: float = 0.75):
    """Relevance to the question alone: where screening starts, before there is a decision to learn from."""
    import numpy as np
    from sklearn.feature_extraction.text import CountVectorizer

    vectorizer = CountVectorizer(stop_words="english")
    scores = np.zeros(len(texts))
    try:
        matrix = vectorizer.fit_transform(texts).tocsc().astype(float)
    except ValueError:  # no record has any text
        return scores
    length = np.asarray(matrix.sum(axis=1)).ravel()
    average = length.mean()
    for word in sorted(set(vectorizer.build_analyzer()(question))):
        column = vectorizer.vocabulary_.get(word)
        if column is None:
            continue
        hits = matrix[:, column]
        rows, tf = hits.indices, hits.data
        idf = math.log(1 + (len(texts) - len(rows) + 0.5) / (len(rows) + 0.5))
        scores[rows] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length[rows] / average))
    return scores


def stop_length(size: int) -> int:
    """Consecutive irrelevant records after which the simulated reviewer stops. Fixed before any
    result was seen; do not tune it."""
    return max(200, size // 20)


def screening_order(texts: list[str], relevant: list[bool], question: str, *, known: list[str] = (),
                    seed: int = 0) -> list[int]:
    """Indices of ``texts`` in the order screened. ``relevant`` is read only for records already
    screened. ``known``: text of records known to be relevant beforehand (seeds)."""
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    size = len(texts)
    labels = np.array(relevant, dtype=int)
    total = int(labels.sum())
    start = np.argsort(-bm25(texts, question), kind="stable")
    if not size or not total:
        return start.tolist()
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2 if size >= 50 else 1,
                                 max_features=150_000, sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform([*texts, *known])
    except ValueError:
        return start.tolist()
    prior = np.arange(size, size + len(known))
    # scikit-learn 1.10 renamed C to alpha = 1/C.
    strength = {"alpha": 0.1} if "alpha" in LogisticRegression().get_params() else {"C": 10}
    rng = np.random.default_rng(seed)
    order: list[int] = []
    seen = np.zeros(size, dtype=bool)
    while len(order) < size:
        screened = np.array(order, dtype=int)
        if len(known) or labels[screened].any():
            unseen = np.flatnonzero(~seen)
            presumed = rng.choice(unseen, min(PRESUMED, len(unseen)), replace=False)
            rows = np.concatenate([screened, prior, presumed])
            target = np.concatenate([labels[screened], np.ones(len(prior), int), np.zeros(len(presumed), int)])
            model = LogisticRegression(class_weight="balanced", max_iter=300, **strength).fit(matrix[rows], target)
            ranked = np.argsort(-model.decision_function(matrix[:size]), kind="stable")
        else:
            ranked = start
        remaining = [int(i) for i in ranked if not seen[i]]
        batch = remaining[: max(BATCH, len(order) // 10)]
        order += batch
        seen[batch] = True
        # Nothing measured depends on the order beyond the last gold record plus the stopping run.
        hits = np.flatnonzero(labels[order])
        if len(hits) == total and len(order) > hits[-1] + 1 + stop_length(size):
            order += [i for i in remaining if not seen[i]]
            break
    return order


# -- measures ---------------------------------------------------------------------------------------

def needed(gold: int, percent: int = TARGET_PERCENT) -> int:
    return -(-gold * percent // 100)


def measure(flags: list[bool], reachable: int) -> dict:
    """``flags``: whether each record, in screening order, is gold. ``reachable``: gold in PubMed."""
    ranks = [n for n, flag in enumerate(flags, 1) if flag]
    target, limit = needed(reachable), stop_length(len(flags))
    stop, quiet = len(flags), 0
    for n, flag in enumerate(flags, 1):
        quiet = 0 if flag else quiet + 1
        if quiet >= limit:
            stop = n
            break
    return {
        "pool": len(flags),
        "gold_reachable": reachable,
        # Ranks only, never PMIDs: safe to keep for held-out topics.
        "gold_ranks": ranks,
        "screened_to_95": ranks[target - 1] if 0 < target <= len(ranks) else None,
        "screened_to_95_of_retrieved": ranks[needed(len(ranks)) - 1] if ranks else None,
        "stopping_rule": {"consecutive_irrelevant": limit, "screened": stop,
                          "found": sum(r <= stop for r in ranks)},
    }


def rank(fixture: dict, query: str, *, exclude: set[str] | None = None, pm: PubMed | None = None,
         store: TextStore | None = None, max_pool: int = MAX_POOL) -> dict:
    """Simulate ranked screening of ``query``'s result. ``exclude``: seeds the reviewer already has;
    they are not screened again, and the model starts from them."""
    version = require()
    head = {"ranker": RANKER, "scikit_learn": version}
    pm = pm or harness.client(fixture)
    query = " ".join(query.split())
    count = pm.search(query)["count"]
    if count > max_pool:
        return {**head, "pool": count, "skipped": f"more than {max_pool} records"}
    exclude = set(map(str, exclude or ()))
    gold = pm.existing([p for p in map(str, fixture["gold_pmids"]) if p not in exclude])
    pmids = [p for p in pool(pm, query, count) if p not in exclude]
    seeds = sorted(exclude, key=int)
    own_store = store is None
    store = store or TextStore(harness.EVALS / ".cache" / "ranking-texts.sqlite")
    try:
        texts = fetch_texts(pm, pmids + seeds, store)
    finally:
        if own_store:
            store.close()
    criteria = fixture.get("eligibility") or []
    question = " ".join([fixture["question"], *([criteria] if isinstance(criteria, str) else map(str, criteria))])
    relevant = [p in gold for p in pmids]
    with single_thread():
        order = screening_order([texts[p] for p in pmids], relevant, question, known=[texts[p] for p in seeds])
    return {**head, **measure([relevant[i] for i in order], len(gold))}


# -- comparison -------------------------------------------------------------------------------------

def usable(card: dict) -> bool:
    ranking = card.get("ranking") or {}
    return ranking.get("ranker") == RANKER and "gold_ranks" in ranking


def matched(a: list[dict], b: list[dict]) -> dict | None:
    """Mean records screened on each side to find the same number of gold records: as many as the
    weakest run on either side retrieves. None when a run is unranked, as leaving it out (often the
    largest) would flatter its side."""
    cards = [*a, *b]
    if not a or not b or not all(map(usable, cards)):
        return None
    rankings = [c["ranking"] for c in cards]
    if len({r["gold_reachable"] for r in rankings}) != 1:
        return None
    hits = min(len(r["gold_ranks"]) for r in rankings)
    if not hits:
        return None
    side = lambda group: statistics.mean(c["ranking"]["gold_ranks"][hits - 1] for c in group)  # noqa: E731
    return {"recall_percent": round(100 * hits / rankings[0]["gold_reachable"], 1), "a": side(a), "b": side(b)}


# Two-sided 95% points of Student's t, by degrees of freedom; 30 stands for anything larger.
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
       2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def ratio_interval(ratios: list[float]) -> tuple[float, float, float] | None:
    """Geometric mean of per-topic ratios and its 95% interval, taking topics as the unit."""
    if len(ratios) < 2:
        return None
    logs = [math.log(r) for r in ratios]
    middle = statistics.mean(logs)
    half = T95[min(len(logs) - 1, 30) - 1] * statistics.stdev(logs) / math.sqrt(len(logs))
    return math.exp(middle), math.exp(middle - half), math.exp(middle + half)
