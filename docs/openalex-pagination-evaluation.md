# Evaluation of PR #6: OpenAlex Search and Sample Pagination Fix

Target reviewed: PR #6 (`fix/openalex-frame-pagination`, commit `4ad0c8a`, merged in `04669e4`).
Files changed in PR #6: `scripts/psb/openalex.py`, `tests/test_openalex.py`.
Verification: offline test suite (`pytest -q`) passes with **281 passed, 1 skipped**.

## Summary

PR #6 fixes the core bug cleanly: OpenAlex's supported `per-page` maximum is `100` (200 is
deprecated legacy behavior), so single-page calls in `OpenAlex.search()` and `OpenAlex.sample()`
failed or truncated whenever `n > 100` (notably `frame_sample`, which allows up to
`FRAME_MAX = 200`, and `prior_reviews` with large `--n`).

The core pagination implementation in `OpenAlex._take_pages()` is sound for the intended
`n <= 200` frame-sample workflow, with no blockers for that path. However, code review
identified **four follow-up issues** around unbounded pagination, test-double fidelity,
anonymous forward-citation calls, and cross-page deduplication.

## What PR #6 Gets Right

- **Supported page ceiling**: Lowering `PER_PAGE` from `200` to `100` (`scripts/psb/openalex.py:29`)
  matches OpenAlex's documented maximum across all list endpoints.
- **Stable offset-paging parameters**: `OpenAlex._take_pages()` (`scripts/psb/openalex.py:194-204`)
  fixes `page_size = min(PER_PAGE, max(1, n))` and reuses it unchanged on pages `2+`. Keeping
  `per-page` constant is essential because OpenAlex basic paging computes offset
  `(page - 1) * per_page`; shrinking `per-page` on the final page would shift the window and
  repeat page-1 records.
- **Stable sampling parameters**: Keeping `filter`, `sample`, and `seed` identical across pages
  ensures subsequent pages walk the same seeded OpenAlex sample rather than drawing a new one.
- **Cache compatibility and stopping conditions**: Page 1 omits `"page"`, keeping existing
  single-page (`n <= 100`) cache keys intact. The loop terminates when
  `len(rows) >= min(n, total)` or `len(page) != page_size`, avoiding an extra empty request
  when `available == n == 100`.
- **Safe interaction with `OpenAlex.works()`**: `ID_CHUNK = 50` (`scripts/psb/openalex.py:28`)
  remains well within `PER_PAGE = 100`, and tightening the `count > PER_PAGE` ambiguity guard
  (`scripts/psb/openalex.py:157`) prevents silent truncation.

## Findings

### 1. Unbounded pagination in `_take_pages()` and unvalidated `n` in `prior_reviews()` (Medium)

- `OpenAlex.citing()` (`scripts/psb/openalex.py:173-192`) caps requests at `MAX_PAGES = 25`
  (`scripts/psb/openalex.py:30`), but `OpenAlex._take_pages()` (`scripts/psb/openalex.py:194-204`)
  has **no page cap** and no guard for OpenAlex's 10,000-result basic-paging limit
  (`page * per_page <= 10_000`, which returns HTTP 400 past page 100) or OpenAlex's `sample`
  maximum of 10,000.
- `discover.frame_sample()` validates `1 <= n <= FRAME_MAX` (`200`)
  (`scripts/psb/discover.py:184-185`), but `discover.prior_reviews()`
  (`scripts/psb/discover.py:156-161`, invoked from `cmd_sample` in `scripts/psb/cli.py:146`)
  does **not** validate `n` at all.
- Before PR #6, an oversized `--n` on `prior-reviews` could only ever send one request. After
  PR #6, passing `--n 15000` (or calling `OpenAlex.search` / `OpenAlex.sample` directly with
  large `n`) will issue 100 budgeted search requests before failing on page 101 with HTTP 400.
- Passing `n <= 0` to `prior_reviews()` or directly to `_take_pages()` still performs a wasted
  `per-page=1` API call (and sends `sample<=0` to OpenAlex in `sample()`, which fails with
  HTTP 400).

### 2. `FakeOpenAlex.request()` ignores `page`, leaving CLI/integration flows untested past 100 (Medium)

- In `tests/conftest.py:186-187`, `FakeOpenAlex.request()` slices `rows[:per]` without reading
  `params.get("page")`.
- Any test calling `psb sample --source openalex --purpose frame --n 150` or `prior-reviews`
  with `n > 100` against `FakeOpenAlex` receives page 1 again on page 2; because
  `discover.frame_sample()` keys works by PMID (`scripts/psb/discover.py:191`), duplicates
  collapse and the command silently returns 100 records instead of 150.
- In `tests/test_openalex.py:263-283`, all four parametrized cases in
  `test_search_and_sample_respect_page_size_and_requested_count` terminate when
  `len(rows) >= min(n, total)`, so the short/empty-page guard (`len(page) == page_size`) is
  never exercised independently of `min(n, total)`.

### 3. Anonymous `OpenAlex.citing()` calls now fail above 100 citing works (Low)

- Lowering `PER_PAGE` to `100` means `OpenAlex.citing()` (`scripts/psb/openalex.py:173-192`)
  now follows `next_cursor` to page 2 whenever `limit > 100` (previously up to 200 fit in the
  initial `cursor=*` request).
- OpenAlex requires an API key to follow `next_cursor` past page 1 (anonymous calls receive
  HTTP 401 on page 2), whereas basic `page=2` works anonymously up to 10,000 results.
- Default CLI usage (`--max-per-seed 50`, `scripts/psb/cli.py:522`) and keyed runs are
  unaffected, but anonymous `psb neighbors ... --links citedin --source openalex --max-per-seed 150`
  will now fail with HTTP 401.

### 4. No cross-page deduplication in `_take_pages()` (Low)

- OpenAlex documents that relevance-ranked `search=` pagination can swap tied-score works across
  adjacent page requests.
- `discover.frame_sample()` deduplicates by PMID (`scripts/psb/discover.py:191`), but
  `discover.prior_reviews()` builds `[brief(w) for w in works]` directly
  (`scripts/psb/discover.py:162`), so a boundary shift across pages can surface duplicate works
  in `"records"`.

## Proposed Fix

### 1. Bound `_take_pages()`, deduplicate works, and validate `n` (`scripts/psb/openalex.py`, `scripts/psb/discover.py`)

In `scripts/psb/openalex.py`:

- Define explicit limits alongside `PER_PAGE` and `MAX_PAGES`:
  - `BASIC_PAGING_MAX = 10_000` (OpenAlex hard cap on `page * per_page` and `sample`).
- In `OpenAlex._take_pages(self, params, n)`:
  - Reject `n < 1` with `OpenAlexError` (or return `([], 0)` if zero is intentionally allowed;
    raising `OpenAlexError` matches `frame_sample` and prevents invalid `sample=0` calls).
  - Cap pages at `max_pages = min(MAX_PAGES, BASIC_PAGING_MAX // page_size)` so neither
    runaway loops nor HTTP 400 past result 10,000 can occur.
  - Deduplicate works across pages by `work.get("id")` (preserving order) while checking raw
    `len(page) == page_size` for pagination termination:

```python
BASIC_PAGING_MAX = 10_000  # OpenAlex cap on page * per-page and sample

def _take_pages(self, params: dict[str, str], n: int) -> tuple[list[dict], int]:
    if n < 1:
        raise OpenAlexError(f"requested count must be at least 1, got {n}")
    page_size = min(PER_PAGE, n)
    max_pages = min(MAX_PAGES, BASIC_PAGING_MAX // page_size)
    params = {**params, "per-page": str(page_size), "select": LIST_FIELDS}
    page, total = self._list(params)
    rows: list[dict] = []
    seen: set[str] = set()

    def add(items: list[dict]) -> None:
        for item in items:
            key = str(item.get("id") or "")
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            rows.append(item)

    add(page)
    number = 1
    while len(rows) < min(n, total) and len(page) == page_size and number < max_pages:
        number += 1
        page, _ = self._list({**params, "page": str(number)})
        add(page)
    return rows[:n], total
```

In `scripts/psb/discover.py`:

- Add a reasonable upper bound for `prior_reviews()` (e.g., `PRIOR_REVIEWS_MAX = 200`, matching
  `FRAME_MAX`), validating `1 <= n <= PRIOR_REVIEWS_MAX` and raising `OpenAlexError` with a
  clear message just like `frame_sample()`.

### 2. Support `page` in `FakeOpenAlex` and expand tests (`tests/conftest.py`, `tests/test_openalex.py`)

In `tests/conftest.py`:

- Update `FakeOpenAlex.request()` to honour `page` (default `1`):

```python
per = int(params.get("per-page", 25))
page_num = max(1, int(params.get("page", 1)))
start = (page_num - 1) * per
return {"meta": {"count": len(rows), "next_cursor": None}, "results": rows[start:start + per]}
```

In `tests/test_openalex.py`:

- Add unit tests for:
  - Short/empty page termination when `meta.count > n` (exercises `len(page) == page_size`
    independently of `min(n, total)`).
  - Deduplication when a work ID repeats across pages.
  - `MAX_PAGES` cap enforcement and `n < 1` rejection.
- Add an integration test exercising `psb sample --source openalex --purpose frame --topic T2 --n 150`
  through `FakeOpenAlex` (with >100 works) to verify 150 distinct PMIDs are returned.

### 3. Keep anonymous `OpenAlex.citing()` working past 100 works (Optional, `scripts/psb/openalex.py`)

- When `not self.api_key` and `limit <= BASIC_PAGING_MAX` (or whenever `limit <= min(MAX_PAGES * PER_PAGE, BASIC_PAGING_MAX)`),
  `OpenAlex.citing()` can use `_take_pages({"filter": ",".join(filters), "sort": "cited_by_count:desc"}, limit)`
  instead of `cursor=*` / `next_cursor`, avoiding the anonymous HTTP 401 on page 2 while
  preserving `cited_by_count:desc` ordering. Note that because `MAX_PAGES * PER_PAGE = 2,500`
  is strictly below `10,000`, `citing()` never reaches deep-cursor territory anyway.

## Verification Plan for the Proposed Fix

1. Run `pytest -q` and confirm all existing 281+ tests and the new unit/integration tests pass.
2. Run a live anonymous sanity check (when network allows) for:
   - `OpenAlex.sample(..., n=150, seed=42)` → 150 distinct works across 2 pages.
   - `OpenAlex.search(..., n=150)` → 150 distinct works across 2 pages.
   - `OpenAlex.citing(..., limit=150)` → 150 works without HTTP 401 when `OPENALEX_API_KEY` is unset.
