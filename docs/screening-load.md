# Where to save screening work without sacrificing known papers

**Test two searches that make different mistakes.** For a large result, give records two ways to qualify. Allow a precise description of the intervention or method to match broad population terms. Allow a weak description of the method only alongside stronger evidence for the population or context. If an alternative finds just a few hundred new records, consider screening the difference in full. Preserve the broad search and measure which records each edit removes.

This is a development study of the PubMed Search Builder. I replayed the searches against live NCBI services on 22 December 2026 UTC. The counts measure potential title and abstract screens and capture of known included records. True eligibility of the other results, hours saved and absolute recall remain unknown. This retrospective study predates the [search path workflow](../references/search-paths.md).

## What recovered the most for the least work

* **Look at disagreements even when the recall percentages tie.** In Kwok both queries found 102 of 113 non-seed papers. They disagreed about ten. Combining them found 107 for 100 extra screens over the builder. Keeping only their overlap lost five of the builder's papers. On Meijboom the second search and Similar Articles together added seven papers for 382 screens.
* **Use Similar Articles as a separate supplement.** Across the 16 topics with seeds, one hop from the three supplied PMIDs added 10 papers for 2,849 extra distinct screens over the builder. This included a CD011926 paper both queries missed. Similar Articles alone found 210 of 496 non-seed papers on these topics. Preserve the exact IDs and dates because the links change.
* **Spend the design effort on exceptionally large searches.** Six topics accounted for 93% of first-run screens. The second archived query added no benchmark papers on those six. On the other twelve it added thirteen. The largest searches are where I would test changes to the Boolean structure first.
* **Check the date field before adding vocabulary.** In Welling, [PMID 33105275](https://pubmed.ncbi.nlm.nih.gov/33105275/) already matched the revised wording and the fixture's Create Date window. The archived publication-date restriction excluded it. Removing just that restriction took the revised search from 40,975 to 41,929 and from 52/53 to 53/53. Keep any genuine publication-date requirement. An index cutoff and an eligibility date answer different questions.

## Test 1 · two pre-existing searches on all 18 development topics

I replayed the first successful unseeded Codex query from the builder and the first from lean-optimal on every topic. I then used the fixture seeds to simulate a choice made after drafting. The 48 eligible seeds are excluded from both screens and recall throughout this comparison. Two topics had no seeds and no Similar Articles supplement. All 508 remaining benchmark records count, including records the original agents might have seen.

| Approach | Screens | Retrieved / 508 | Lost vs builder | Gained vs builder |
|---|---:|---:|---:|---:|
| Builder | 345,036 | 471 (92.7%) | 0 | 0 |
| Always take the smaller query | 98,176 | 439 (86.4%) | 37 | 5 |
| Prefer more seed hits, then fewer results | 233,228 | 466 (91.7%) | 10 | 5 |
| Same choice plus Similar Articles | 236,301 | 480 (94.5%) | 5 | 14 |
| Also keep the other query if it adds at most 500 | 238,067 | 488 (96.1%) | 1 | 18 |
| Also keep it if it adds at most 1,000 instead | 239,525 | 489 (96.3%) | 0 | 18 |
| Both queries in full plus Similar Articles | 362,930 | 489 (96.3%) | 0 | 18 |

The allowance applies to the entire difference per topic, before adding Similar Articles. If the difference fits, take it all. No arbitrary first 1,000 records were selected. Similar Articles were deduplicated against the chosen results. At the 1,000 allowance, omitting Similar Articles would have saved 2,950 screens but lost six of the 489 captures. The comparison counts different visits to the same PMID on different reviews separately.

**The 30.6% pooled reduction is concentrated.** Only six topics had fewer screens, twelve had more and the median ratio was 1.05. Bos and van de Schoot saved 101,879 screens between them, 96.6% of the net reduction. Excluding them leaves 226,698 vs 230,330 screens, just 1.6% saved. The 1,000 example was identified on these data. Treat it as a sensitivity analysis. A real allowance depends on the review team’s capacity.

As a check I switched to the last successful archived run in each family. Only eight builder queries changed. The same 1,000 example found 488 vs 480, retained all 480 and required 104,574 vs 181,145 screens. Only five topics had fewer screens. This is a repeat on overlapping historical data. Neither replay measures the current skill end to end.

### Why three seeds cannot protect a cut

In Welling, the two searches had 44 of 53 benchmark papers in common. A different draw of three seeds could easily have landed entirely within these 44. For three randomly drawn benchmark papers that happens in 56.5% of draws, using 44 choose 3 divided by 53 choose 3. The smaller search missed eight papers the builder found. In van Dis, 36 of 61 were common, so three seeds would all match both 19.8% of the time despite 21 builder papers being absent from the smaller search. Closely related seeds could make the problem worse. The example rule caught these two problems with this particular seed draw. It could easily fail on another.

### Topic-level check of the 1,000 example with Similar Articles

Each pair gives distinct screens and retrieved non-seed papers. The comparison chooses by seed count with ties broken on raw query size. For a real review, check seed identities and every known loss before considering a smaller search.

| Topic | Eligible | Builder | Comparison | Screens saved |
|---|---:|---:|---:|---:|
| Bos 2018 | 6 | 82,950 · 6 | 5,702 · 6 | +77,248 |
| van de Schoot 2018 | 35 | 31,756 · 32 | 7,125 · 32 | +24,631 |
| CD011431 | 23 | 6,071 · 23 | 1,951 · 23 | +4,120 |
| Liu 2023 VR nursing | 6 | 2,601 · 6 | 734 · 6 | +1,867 |
| Medeiros 2022 | 6 | 25,011 · 5 | 23,274 · 5 | +1,737 |
| CD010657 | 32 | 2,054 · 32 | 1,076 · 32 | +978 |
| Donners 2021 | 12 | 230 · 12 | 305 · 12 | -75 |
| Muthu 2022 | 6 | 574 · 6 | 661 · 6 | -87 |
| Appenzeller-Herzog 2019 | 19 | 4,050 · 19 | 4,257 · 19 | -207 |
| Oud 2018 | 14 | 1,857 · 14 | 2,097 · 14 | -240 |
| Kwok 2020 | 113 | 816 · 102 | 1,077 · 107 | -261 |
| CD011926 | 26 | 1,475 · 25 | 1,850 · 26 | -375 |
| Meijboom 2021 | 32 | 440 · 23 | 822 · 30 | -382 |
| Welling 2021 | 50 | 149,724 · 49 | 150,216 · 49 | -492 |
| van Dis 2020 | 58 | 15,648 · 54 | 16,319 · 55 | -671 |
| Smid 2020 | 11 | 849 · 6 | 1,538 · 10 | -689 |
| Brouwer 2019 | 51 | 17,347 · 49 | 18,093 · 49 | -746 |
| Gao 2026 | 8 | 1,583 · 8 | 2,428 · 8 | -845 |

## Test 2 · redesigning the six searches above 10,000 records

This separate experiment includes seeds in **every** column. Each cell gives the full result count and benchmark papers found. The first draft drew on existing development notes and strategies. I measured a focused primary query, added an alternative route with OR, then inspected misses and edited again. The final column deliberately uses the answer key to show what is possible in hindsight. The [exact clauses](../evals/cases/screening.json) retain the original dates. No record identifiers were added to the queries.

| Topic | Builder | Primary | First combined search | After diagnosis |
|---|---:|---:|---:|---:|
| Bos | 82,953 · 9/9 | 10,295 · 9 | 13,156 · 9 | 10,295 · 9 |
| Brouwer | 17,350 · 52/54 | 9,451 · 52 | 35,153 · 54 | 15,430 · 54 |
| Medeiros 2022 | 25,014 · 8/9 | 20,603 · 9 | 25,845 · 9 | 20,603 · 9 |
| Welling | 149,727 · 52/53 | 16,672 · 48 | 39,459 · 51 | 40,975 · 52 |
| van Dis | 15,651 · 57/61 | 7,016 · 53 | 15,203 · 58 | 15,345 · 61 |
| van de Schoot | 31,759 · 35/38 | 423 · 34 | 3,399 · 37 | 3,560 · 38 |
| **Total** | **322,454 · 213/224** | **64,460 · 205** | **132,215 · 218** | **106,208 · 223** |

The primary queries lost nine builder papers and gained one. The first combined searches still lost two and gained seven. The last edits retained every builder paper and gained ten. The observed 67.1% reduction after diagnosis is optimistic. Small denominators, particularly nine papers in Bos, provide little protection against missing different terminology.

### Which edits mattered

1. **van de Schoot** illustrates the strongest pattern. A PTSD block missed papers described as distress or acute stress. A trajectory requirement missed a [military cohort](https://pubmed.ncbi.nlm.nih.gov/26681368/) that described mixed models and multiple assessments. Allow broader stress wording when a trajectory method is explicit. Allow less specific descriptions of change alongside explicit PTSD wording and a time signal. The last edit added 161 records and recovered that cohort.
2. **Brouwer** illustrates why an alternative route needs context. Adding remission, recovery and episodes broadly more than doubled the count. For that route, requiring depression in the title plus psychological and course terminology retained 54/54 here. Title requirements are risky and apply only to this extra route.
3. **Welling** illustrates a poor fit between the benchmark and searchable wording. A [metabolic paper](https://pubmed.ncbi.nlm.nih.gov/32242089/) lacks conventional lifestyle language. Including metabolic terms in a pandemic context recovered it during revision. Check whether such papers are genuinely in scope before treating their terminology as general evidence.
4. **van Dis** illustrates when to spend most of the original budget. Requiring follow-up language lost four previously retrieved papers. Allowing therapy variants and a separate path for trials of clearly named disorders recovered those four and found another four, saving only 306 screens.
5. **Bos and Medeiros** had no extra benchmark hits from the supplementary routes in this trial. The primary searches used cognitive outcomes for Bos and specific food, diet or nutrition language with school and intervention terms for Medeiros. In a new review, a lack of known hits alone cannot justify deleting a plausible route.

## What I would change first

1. Use the existing `combine` support to test a focused query and a separate route for plausible missing wording. For example, `(broad_population AND explicit_method) OR (specific_population AND proxy_method AND time_signal)`. Apply limits once around the whole expression. Keep direct, named members of the scope. Do not attach a weak condition to every branch.
2. Show the cost of both differences, the exact known records lost and gained, and a sample from each. Check old terminology, records without abstracts, recent records without MeSH and unfamiliar journals. Count the work of checking differences and deduplicate across databases. Keep the full comparison as a fallback. The existing `evals/replay.py compare` measures both differences on development topics.
3. At small marginal cost, screen the full difference. At high cost, screen the focused search and relevant citation or similarity leads first. Ranking alone changes order. To claim fewer screens requires an explicit, tested stopping rule or a justified change to the search. Exclusion by low rank, a run of negatives or agreement between two queries can conceal an entire subtopic.
4. Before adoption, fix the query generation procedure, acceptable loss and screening budget. Run paired, repeated evaluations on fresh topics under the existing split policy. Keep a final set untouched by wording and branch selection. Measure unique previous papers lost, new papers gained, unseen recall, topic-level failures, screening time including audits, and search construction cost. A small pooled improvement can hide a large loss on one review.

### How much random checking would be enough?

Suppose 50 relevant records have already been confirmed and 10,000 records remain. To be at least 95% complete within that pool, no more than two relevant records can remain. If three remain, the probability of seeing none in a simple random sample of size *n* is the number of ways to place all three among the 10,000 − *n* unchecked records divided by the number of ways to place them among 10,000. A single prespecified test at 5% significance requires **6,316 random screens with zero positives**. At 99% recall even one miss is too many, so it takes **9,500**. With 100 confirmed and a 95% target it takes **3,930**.

This calculation assumes correct decisions, a frozen pool and one random draw without replacement. A positive fails the zero-hit test. Continuing to retest until a sample passes would invalidate the error rate. The check says nothing about records outside the pool. A sample of 25 can diagnose a bad term but cannot certify high recall. Track database retrieval and screening losses separately. Even 98% retrieval followed by 98% retention of the eligible hits gives only 96.04% end-to-end capture.

## Sources and limits

* In systematic review updates, Sampson et al. [[15]](https://doi.org/10.1016/j.jclinepi.2016.03.004) found recall of 0.69 from the clinical query, 0.66 from related articles and 0.91 combined. The [prospective LOCATE evaluation](https://pubmed.ncbi.nlm.nih.gov/33875014/) found just one of four new trials with Similar Articles alone. These results support testing complementary retrieval and retaining the main search.
* Callaghan and Müller-Hansen [[1]](https://doi.org/10.1186/s13643-020-01521-4) reported 17% average work reductions with statistical stopping in their tests. Repke et al. [[7]](https://doi.org/10.1002/cesm.70068) tested 15 stopping methods on 81 datasets and found only one reliably met the target, conservatively. Neither result guarantees a particular saving here.
* [Replay code and instructions](../evals/README.md#screening-load-experiments) cover card selection, limits and output. I used archived queries and left the frozen fixtures untouched. Live indexing, link lists and translations can change. The two query families have different internal limits. Seventeen first-run lean queries returned phrase warnings. The replays measure execution as returned by PubMed, without adjudicating those warnings for delivery. The branch queries returned no translation issues. These research comparisons would need full validation before use in a review.
