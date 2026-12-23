# Testing alternative search paths

A search path is one way for a record to qualify. Use this when an otherwise promising
restriction loses relevant records, one broad term accounts for much of the result, or a
review has several ways to describe its topic. A small, well-supported intersection can
stay simple.

## Draft the alternatives

1. Save a measured broad version with `psb eval` and note its version number. Keep its
   genuine limits. Identify language that is specific on its own, and language that
   needs context. Use eligibility, index terms and development records. Avoid choosing
   wording from the held-out sets.
2. Draft a focused path and a complementary path that covers a different description
   of the same eligibility criteria. For example, in a review of a diagnostic technology,
   authors using the name of a distinctive test may describe the condition broadly.
   Authors using the generic platform name may instead give a precise diagnosis and
   specimen type. One possible `strategy.json` combination is

   ```json
   {"combine": "(condition_family AND named_test) OR (specific_diagnosis AND platform AND specimen)"}
   ```

   Each identifier refers to a normal block in `blocks`, with its own protocol entry
   and rationale. Include core terms in the broader variants where appropriate.
   Parenthesize each path. PubMed evaluates Boolean operators left to right. Use the
   same block ID in both paths when the vocabulary is identical. Keep all actual limits
   in `limits` so they apply to the whole union. No optional block can enter the
   expression until promoted to a searched block. A condition required in every path
   must pass the usual admission test. A fragile label used in one path needs another
   credible route for records that lack that label.
3. Check for unintended omissions. What if both labels are broad, the abstract is missing,
   indexing is pending, or the key event occurs only in a subgroup? Address credible gaps
   with additional vocabulary, a separate search or a return to the broad version.
   Avoid exemptions based on individual PMIDs, authors, journals or a known title.
4. Test whether broad outcome or symptom labels can be paired with a distinctive
   method, or whether a broad proxy can be paired with a well-defined exposure.
   Keep direct wording and a fallback for studies that describe neither the method
   nor the proxy. Do not require the proxy across every path.

## Compare and decide

Run `psb eval --compare-version 1 --brief --note "..."` with the actual broad version
number. This tests the entire current query, including any paths. The comparison replays
both versions under the current cutoff against the same known sets. It preserves each
version's explicit limits. Check that any difference in limits was intended.

- `path_impact.paths` gives each path's count and the number and known PMIDs retrieved
  only by that path. `shared` counts records matching multiple paths just once. This
  diagnostic recognizes an outer OR of grouped clauses, including three or more paths.
  Each path with unique records provides a `sample_file`. Inspect those records with
  `psb sample --purpose noise-check --file <sample_file> --random` before cutting a path.
  It does not distribute nested Boolean logic or guess the grouping of a mixed expression.
- `comparison.added` and `comparison.removed` give both marginal workloads, known PMIDs by
  set, and files for `psb sample --purpose noise-check --file <sample_file> --random`.
  Equal counts can conceal different papers. Check the excluded side for eligible
  vocabulary and dated or unindexed records. Noise checks skip validation and benchmark
  titles, showing a `withheld` count when applicable. If you
  need to inspect a validation miss, follow the exposure procedure in `known-records.md`.
  A contiguous sample is diagnostic only. Unavailable comparisons need a retry.
- Recheck both drafts against **the same records from every source**. Carry forward
  earlier screened inclusions and keep each source in its own set. If a second search
  found different relevant records, add those too, respecting their mining history.
  Use `comparison.known_by_set` and the lost IDs. A perfect result on one source
  can hide substantial losses on another. If a source has uncertain eligibility,
  adjudicate it separately before using it to justify a reduction.
- When the extra records in a credible alternative fit the team's remaining capacity,
  consider screening that entire difference. Do not select an arbitrary first page.
  If the difference is too large to justify, offer it as a separate screening phase.
- Prefer the smallest defensible union that retains previously retrieved relevant
  records and has credible coverage beyond known papers. Repair losses and compare
  against the original version again, even when net recall improved. If an edit is
  only weakly supported, keep the broad version or offer the focused version for
  screening first. No minimum gain, seed count or screening budget proves safety.
- Record the broad count, both differences, known losses and gains, path rationale,
  remaining risks and the fallback version in `narrative.md`. If a draft changes,
  evaluate it again before critique. Only `psb report` publishes the validated query.

## Additional screening options

After a successful evaluation, `psb neighbors --set seeds --links similar --outside-strategy`
returns candidates absent from the current strategy and known sets. Use development seeds
only. Check `outside_strategy.complete` and raise `--max-per-seed` or `--limit` if needed.
Check every candidate you use. A record found from this route is development evidence.
Record the number actually screened and any inclusions separately. Re-evaluate after
changing the sets. This command neither modifies the strategy nor adds its yield to
Boolean recall. Keep a separate search log if the review uses the supplement for inclusion.

If the protocol allows an audit of deferred records, plan one simple random check of the
complete deduplicated remaining pool at 95% confidence. For example, run
`psb audit-plan --remaining 10000 --found 50 --target 95`. With 50 confirmed inclusions,
three more would put recall below 95%. The chance of seeing none of those three in
a simple random sample of 6,316 is at most 5%. Use confirmed eligible records already
screened, never the size of the seed set as a proxy. The plan assumes correct screening.
Draw uniformly without replacement from the full export, including beyond PubMed's
first 9,999 results. A positive or unresolved record fails the zero-hit test.
Do not repeat the test after each negative batch. It cannot assess anything the
search itself missed, and it never stops screening automatically.

## Prioritize six complete exports

Use three conventional searches (A) and three complementary searches (B) for
the same question, limits and cutoff. Choose the original baseline before
comparing results. Export one PMID per line from each full search. Verify each
deduplicated count against PubMed, including results beyond the first 9,999.
Put the baseline first.

```bash
python scripts/psb.py screening-queue --original A1.txt A2.txt A3.txt --revised B1.txt B2.txt B3.txt
```

The proposal includes records found by all three A searches, all three B searches,
or at least two of each. If the baseline is tied for the smallest A count or the
proposal is at least as large as the baseline, the baseline goes first.
Otherwise the proposal goes first. The JSON lists `first_pass` and `deferred`
together cover the deduplicated union of all six exports. Check known papers
in the deferred list before relying on the order. The command never edits the
validated query or makes eligibility decisions.

On six [CLEF TAR 2018](https://github.com/CLEF-TAR/tar/tree/dbc13d02bb3e2f8ebc90e62ff47f5eb591e5ca20/2018-TAR/Task1/Testing)
test reviews, three repeats yielded 873 of 879 non-seed benchmark hits in the
first pass versus 870 originally. Eleven of 18 queues shrank, seven stayed the
same and none lost an original benchmark hit. The 11.7% reduction fell short of
25%. Two complementary drafts found [PMID 16190409](https://pubmed.ncbi.nlm.nih.gov/16190409/)
while the first pass missed it. Agreement alone cannot justify exclusion.
