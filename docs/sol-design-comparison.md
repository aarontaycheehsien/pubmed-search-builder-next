# Six-topic Sol comparison of PubMed search designs

**Keep the proposed workflow in draft.** Complementary paths retrieved more benchmark papers, but they also increased the screening workload. Across 18 matched searches, the revised queries returned 15,467 more records than the originals. The goal was at least 25% fewer records with no overall decline in non-seed capture. Neither alternative met that goal.

These are controlled tests of query design, conducted on 22 December 2026 UTC. PubMed result counts approximate potential title and abstract screens. The six reviews contributed 206 non-seed benchmark records per repetition. The denominator of 618 counts the same benchmarks three times. All designs retrieved all three supplied seeds on every topic.

## Findings

| Design | Results | Change | Non-seed capture | Lost / gained vs original |
|---|---:|---:|---:|---:|
| Original | 257,553 | — | 585/618 (94.7%) | 0 / 0 |
| Revised | 273,020 | +6.0% | 596/618 (96.4%) | 6 / 17 |
| Challenged | 276,177 | +7.2% | 597/618 (96.6%) | 6 / 18 |

For each topic, cells show the mean number of results per run followed by non-seed hits across all three repeats. The final columns count individual benchmark papers lost and gained against the matched originals, counting each repeat separately.

| Topic | Original | Revised | Challenged | Revised lost / gained | Challenged lost / gained |
|---|---:|---:|---:|---:|---:|
| Small vessel disease and dementia | 12,849 · 18/18 | 14,840 · 18/18 | 14,988 · 18/18 | 0 / 0 | 0 / 0 |
| Depressive relapse | 17,158 · 149/153 | 21,428 · 149/153 | 21,680 · 149/153 | 4 / 4 | 4 / 4 |
| School nutrition | 21,705 · 18/18 | 17,589 · 18/18 | 17,688 · 18/18 | 0 / 0 | 0 / 0 |
| COVID and lifestyle | 14,474 · 139/150 | 10,764 · 137/150 | 10,809 · 137/150 | 2 / 0 | 2 / 0 |
| Long-term CBT outcomes | 11,470 · 163/174 | 18,024 · 170/174 | 18,444 · 171/174 | 0 / 7 | 0 / 8 |
| PTSD trajectories | 8,195 · 98/105 | 8,361 · 104/105 | 8,450 · 104/105 | 0 / 6 | 0 / 6 |

### Variation between runs

Each row combines the same six reviews. Each designer worked on all six topics in one session per repetition.

| Repeat | Original | Revised | Challenged |
|---|---:|---:|---:|
| 1 | 93,462 · 195/206 | 84,552 · 198/206 | 85,176 · 199/206 |
| 2 | 89,026 · 196/206 | 99,409 · 200/206 | 100,492 · 200/206 |
| 3 | 75,065 · 194/206 | 89,059 · 198/206 | 90,509 · 198/206 |

## What the averages hide

- **Use complementary searches selectively.** The revised search was smaller in eight of 18 pairs. Six were smaller without losing an original benchmark hit. Four of those saved at least 25%. Results improved on some topics and deteriorated on others.
- **PTSD showed the strongest recall gain for the workload.** The revisions found six more benchmark hits for 498 more results across three repeats. For long-term cognitive behavioral therapy (CBT) outcomes, seven more hits required 19,661 more results.
- **The largest savings need scrutiny.** School nutrition averaged 19.0% fewer results with every benchmark hit preserved, although only six non-seed papers were available per repetition. COVID averaged 25.6% fewer results, but the third repeat lost [32227671](https://pubmed.ncbi.nlm.nih.gov/32227671/) and [32959000](https://pubmed.ncbi.nlm.nih.gov/32959000/).
- **Matching recall can hide repeated losses.** Depressive relapse had identical pooled capture. All three revised searches lost [14691361](https://pubmed.ncbi.nlm.nih.gov/14691361/) and the first also lost [16840843](https://pubmed.ncbi.nlm.nih.gov/16840843/). Four gains elsewhere in the three repeats offset those losses. Across the six topics the six lost hits represent four distinct papers.
- **An independent challenge is useful for review, but adding every suggestion is costly.** The supplements added 3,157 records to the revised searches. Only one extra benchmark paper appeared, [10883554](https://pubmed.ncbi.nlm.nih.gov/10883554/) in the first CBT repeat. Its supplement added only three records. The other 17 supplements added 3,154 records and no further benchmark hits. They did not repair the losses relative to the originals. There could be eligible records missing from the benchmarks.

I would keep the comparison tools available for review and test a narrower instruction to inspect the marginal yield of each proposed addition before adopting it. This experiment cannot tell us prospectively which small additions will pay off. Check each source independently and preserve the fallback for any unresolved loss.

## Technical limits

The tables retain the result of every frozen query as executed. One original query, no revised queries and 12 challenged queries had PubMed translation diagnostics. The challenged search for depressive relapse in repeat three triggered a dropped truncation, which would block delivery. Of 133 distinct controlled-vocabulary labels checked, two were noncanonical. They were `Food Habits` in the original nutrition search and `selective mutism` in the CBT supplement, both in repeat two. These problems were identified after the masked revisions. The affected drafts were left unchanged for scoring and cannot be treated as validated strategies.

As a sensitivity check, excluding the nutrition pair with the original heading problem left 17 original versus revised comparisons. Revised results still grew by 5.4% (250,924 versus 238,006), with 590/612 versus 579/612 benchmark hits. Excluding all three pairs with known blocking problems from the challenged comparison left 15 pairs. Workload was nearly equal (210,838 versus 211,074), with 484/503 versus 473/503 hits. These exclusions were exploratory. Other phrase warnings still require review.

## How the comparison was run

The six questions were the high-workload development cases in the [earlier study](screening-load.md). Each had three supplied seed papers. All designers saw the same question, eligibility details if available, seed records with abstracts and indexing, historical PubMed Entry Date cutoff, and a planning target of 10,000 results. No frozen evaluation topics were used.

Three repetitions used separate GPT-6.2 Sol sessions for each of three roles. Each session designed six searches, one per topic. In total nine sessions supplied the material for **54 evaluated queries in 18 matched comparisons**. The initial design sessions had the assigned instructions, builder files and question packets. The original and revised arms differ in the drafting instructions as well as the skill revision.

- **Original** used the search-design guidance at `bc0190f`, with intersection of searched concepts and synonyms within concepts.
- **Revised** used `4ee6530` and at least two complementary routes. The experiment explicitly requested grouped paths on these large topics. The general workflow allows a simpler search when appropriate.
- **Challenged** took the exact revised query and added a separate search with OR. The third designer first drafted a supplement blind to the main draft. It then saw the matching revised strategy and challenged it for missed terminology or populations. Keeping every supplement measures how much an inclusive approach costs. By construction, it can only grow the revised query or leave it unchanged.

Each designer had one revision using PubMed counts, seed matches, syntax checks and translation feedback. No other benchmark papers were supplied. The designs were fixed before scoring non-seed retrieval. The harness executed the queries on PubMed with the topic cutoff on the entire expression and checked PMID membership independently of ranking. Workload counts include seeds. Capture counts exclude them. A lost paper is one the matched original found and the comparison missed, even if it gained a different one.

The local Codex driver could not refresh its login. Direct Sol sessions produced the drafts and the central Python harness ran the PubMed checks. This controlled experiment covers search design. It omits iterative reference discovery, full search validation, PRESS review and protected delivery. The [earlier four-run pilot](sol-screening-pilot.md) tested delivery on two topics. Neither experiment establishes absolute recall. Repeats reuse the same benchmark papers, and six searches in each session share context. The totals are descriptive. They do not represent independent studies or reviewer hours.

[Exact designs and prompts](../evals/cases/sol-designs.json) · [Reproduction instructions](../evals/README.md#six-topic-sol-design-comparison)
