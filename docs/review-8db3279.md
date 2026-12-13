# Review of commit 8db3279

Branch: `fix/pubmed-query-grouping-recall-and-request-reuse`
Commit reviewed: `8db3279` "Fix PubMed query grouping, protect recall measurements and reuse requests"
Reviewed: 13 December 2026. No code was changed in this review.

## Verdict

Mostly correct. The three main fixes do what the commit message claims, and nothing found here
should stop a merge. Two gaps remain in keeping held-out records independent. Both are worth
fixing before anyone relies on validation-set recall as an independent figure.

Tests: 281 pass on `main` and 325 pass on this branch (one skipped on each).

## What was checked and holds

- **Query grouping.** On `main`, a limit such as `english[la] OR spanish[la]` was shown in the
  numbered search lines as `#7 AND english[la] OR spanish[la]`. PubMed reads that left to right
  as `(#7 AND english[la]) OR spanish[la]`, which is not the query that ran. `Limit.parts()`
  (`scripts/psb/strategy.py:45`) and `wrap_term` now produce `#7 AND (english[la] OR spanish[la])`,
  so the lines match the executed query. The same holds for `NOT` limits that contain operators.
- **Recall bound.** The rewritten `loss_upper_bound` (`scripts/psb/evaluate.py:79`) was compared
  with an exact Clopper-Pearson bound computed at 60-digit precision, for sizes from 1 to 2,000
  records. It matched in every case. The version on `main` was off by up to 1.9 percentage points
  at larger sizes (for example 50.0% against an exact 51.9% for 1,000 lost of 2,000).
- **Request reuse.** Searches are reused only within one evaluation, keyed by the full
  date-bounded query string (`scripts/psb/evaluate.py`, `_measure`). The date bound in the query
  is equivalent to the date parameters it replaces. NCBI responses are now checked before they
  are cached, and malformed cached responses are discarded. The cache key used by
  `PubMed.among()` when it discards an inconsistent UID response matches the key used to store it.
- **Stricter strategy parsing.** Limits that are not a list of objects now raise an error
  instead of being dropped without warning. A `combine` expression that leaves out a search block
  is now an error.

## Problems

### 1. Studying missed validation records is not recorded as mining

- Where: `scripts/psb/cli.py:410` (`psb terms miss`), and `SKILL.md:161`.
- What happens: `psb terms miss` reads the records the strategy missed in every set, including
  `validation` and `benchmark` sets, and shows their words so the agent can fix the failing
  block. Nothing is written to `mining.jsonl`. `SKILL.md:161` tells the agent to run it on every
  missed record.
- Why it matters: once a validation miss has been studied and its words added to the strategy,
  that record is no longer independent. The new `mining.jsonl` tracking only covers
  `psb terms rank`, so recall on the validation set can still be reported as held-out after it
  has shaped the strategy. This gap existed on `main`, but the commit message says the change
  protects held-out sets.
- Suggested fix: when `psb terms miss` reports on a record from a non-mining set, call
  `ws.record_mining()` for those PMIDs, or require an explicit `--allow-held-out` flag, as
  `terms rank` does. Update `SKILL.md:161` to say that studying a validation miss moves that
  record into development.

### 2. Validation-set recall still counts records used for mining

- Where: `scripts/psb/evaluate.py:545` (per-set `recall_percent`).
- What happens: when records in a validation or benchmark set have been mined, the set gains a
  `development_pmids` list and its `independence` label changes. The `recall_percent`,
  `retrieved` and `in_pubmed` figures for that set still include those records.
- Why it matters: the recall table in the audit and progress messages shows one recall figure
  per set. A reader will take the validation row as independent recall, but it is inflated by
  records the strategy was built on.
- Suggested fix: report the set's recall on its records minus `development_pmids` (keep the full
  figure alongside if useful), or show the validation row as not independent when any of its
  records were mined.

## Smaller points

- **Lowercase `not` in a limit** (`scripts/psb/strategy.py:45`). `main` treated a clause starting
  `not ` as NOT. `Limit.parts()` only recognises uppercase `NOT`, so `not animals[mh]` is now
  combined with AND, which reverses the limit. Lint reports it as a `lowercase_operator` error, so
  it will not pass unnoticed. Either accept any case here or keep relying on the lint error.
- **Earlier deliveries become stale** (`scripts/psb/deliver.py:590` and `:594`). Workspaces
  delivered before this change whose limits contain operators will now fail delivery
  verification and need `psb report` run again. This is intended, since their old line text was
  wrong, but users should be told.
- **`psb status` and a damaged `mining.jsonl`** (`scripts/psb/cli.py:96`). The input digest is
  computed outside the `try` block, and `mined_pmids()` raises on a bad line, so a damaged file
  crashes `psb status` instead of adding a to-do item.
- **Hard links in `split_set`** (`scripts/psb/workspace.py:272`). `os.link` fails on some file
  systems (for example some network and FAT volumes). A fallback using an exclusive create
  (`open(target, "x")`) would keep the no-overwrite guarantee.
- **Unbalanced brackets in a term.** `wrap_term` no longer wraps a malformed term such as
  `a) OR (b`, which `main` did. Lint already flags the syntax error, so this is minor.

## Not checked

Live E-utilities queries could not be run, because the review environment could not reach NCBI.
The NCBI response checks were reviewed by reading the code and running the offline tests. Worth
confirming live: that PubMed `esearch` returns `querytranslation` for zero-hit queries, and that
UID searches for deleted or merged PMIDs do not trip the new consistency check in
`PubMed.among()` (`scripts/psb/ncbi.py`).
