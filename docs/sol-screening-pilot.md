# What changed in four Sol searches

**Keep the alternative paths and check losses by source. The pilot found no meaningful overall saving from changing the instructions alone.** The revised builder retrieved 47 fewer records across two reviews (0.17%). Both builders found 81 of 85 non-seed benchmark papers. The COVID searches disagreed about two of those papers.

## Matched searches before inspecting the answers

Each cell gives all PubMed results and the number of reachable non-seed benchmark papers found. Both builders also retrieved the three supplied seeds on each topic. Counts approximate title and abstract workload. They exclude the separate work of constructing the search, checking references and assessing full text.

| Review | Planning target | Original builder | Revised builder | Change in results | Benchmark lost / gained |
|---|---:|---:|---:|---:|---:|
| PTSD symptom trajectories | 5,000 | 7,880 · 33/35 | 6,423 · 33/35 | −1,457 (−18.5%) | 0 / 0 |
| COVID, lifestyle and well-being | 20,000 | 19,730 · 48/50 | 21,140 · 48/50 | +1,410 (+7.1%) | 1 / 1 |
| **Total** | | **27,610 · 81/85** | **27,563 · 81/85** | **−47** | **1 / 1** |

The PTSD revision added 358 records and removed 1,815. Both searches missed papers on [distress after burns](https://pubmed.ncbi.nlm.nih.gov/20061839/) and [resilience after cancer diagnosis](https://pubmed.ncbi.nlm.nih.gov/20836603/). Both studies used trajectory methods. Neither matched the searched PTSD vocabulary.

The COVID revision added 6,307 and removed 4,897. It gained a [school closure and obesity paper](https://pubmed.ncbi.nlm.nih.gov/32640077/) but lost a [paper on obesity and immune status](https://pubmed.ncbi.nlm.nih.gov/33105275/). Both searches missed a [metabolic paper](https://pubmed.ncbi.nlm.nih.gov/32242089/). Check the eligibility of these indirect outcomes before broadening a real review.

**A repeat check with less overlap** removed every benchmark paper entered into a known set by either agent. Both arms found 32/34 on PTSD and 48/50 on COVID. Excluding even the papers in either workspace's fetched records or candidate lists left 31/33 and 47/49 respectively for both arms. The COVID swap remained. These checks cannot establish a complete record of what an agent saw.

## The biggest risk in cutting search paths

The small PTSD path accepted broader descriptions of traumatic stress alongside specific trajectory methods. It added 321 records. **It uniquely retrieved none of the 42 papers available during development but rescued seven of the 35 benchmark papers.** All seven survived the stricter overlap check. Screening the other path alone would have found 26/35. Screening the smaller path alone would have found 32/35 and missed a [longitudinal cohort](https://pubmed.ncbi.nlm.nih.gov/26681368/).

| Revised path | Records matching | Records unique to path | Unique papers known during build | Unique non-seed benchmark papers |
|---|---:|---:|---:|---:|
| Explicit PTSD × broad follow-up | 6,102 | 5,287 | 24 | 1 |
| Broader stress × trajectory methods | 1,136 | 321 | 0 | 7 |
| COVID × lifestyle or well-being | 14,064 | 11,034 | 2 | 20 |
| COVID × restrictions | 8,042 | 5,012 | 0 | 2 |
| Restrictions × lifestyle or well-being | 5,094 | 2,064 | 0 | 0 |

Unique means absent from every other path for the same review. The COVID build had only three known records. The last row is a candidate for further testing. A zero in either evidence column is weak grounds for deletion.

A separate one-hop PubMed Similar Articles check used all available links from the three seeds per topic, deduplicated by PMID, within the cutoff, excluding known sets and Boolean matches. It would have added 107 and 46 screens to the original searches, or 125 and 56 to the revisions. Neither supplement recovered further benchmark papers. Other relevant papers in those candidate lists remain possible. These counts are separate from the main table.

## What happened after reading the misses

These are retrospective experiments with access to answers. They have no protected delivery or independent validation. They show why it helps to check other sources before adopting a reduction.

* For PTSD, I paired broader distress and resilience terms with explicit trajectory models. I paired explicit PTSD terms with repeated measurements or mixed models. I kept the existing trajectory path.
* For COVID, I paired specific COVID terms with the lifestyle block or weight and metabolic proxies. A broader coronavirus or pandemic label required both restrictions and outcome language.

The two smaller searches together returned **18,529 records and 85/85 benchmark papers**. That apparently successful 32.9% reduction failed another check. I pooled the extra papers the agents had screened into their sets, deduplicated them and removed every paper in the fixture. The resulting 56 PTSD and 58 COVID records are candidate positives from overlapping reviews, with agent eligibility judgments. They are a sensitivity check, not an adjudicated second gold standard.

| Search | PTSD results | PTSD extra references | COVID results | COVID extra references |
|---|---:|---:|---:|---:|
| Original builder | 7,880 | 55/56 | 19,730 | 58/58 |
| Revised builder | 6,423 | 56/56 | 21,140 | 58/58 |
| Smaller redesign after seeing misses | 3,225 | **25/56** | 15,304 | 58/58 |
| Restore the revised query wherever extra references were lost | 8,138 | 56/56 | 15,304 | 58/58 |

**The last row is a hypothesis for a future test.** Restoring the PTSD fallback with OR brought the total to 23,442 records, 15.1% below the original. It covered all 85 non-seed benchmark papers, six seeds and 114 additional references. All the workload saving came from COVID. That decision used both sources of answers. Do not forecast a 15% saving or perfect recall for another review.

## How to use the result

Save a broad version. Test a focused path alongside another for a plausible gap in vocabulary. Keep each reference source in a separate set and run `psb eval --compare-version N --brief` with every set present. Check lost PMIDs by source even if total recall is unchanged. Sample both differences and each substantial unique path. Restore the broad fallback or address and recheck any losses before proposing the narrower search. Keep a final independent set for evaluation. See the [workflow](../references/search-paths.md).

## Trial design and limits

- One seeded quick-depth GPT-6.2 Sol run per builder per topic on 22 December 2026 UTC. Subjects were deliberately selected development cases from the [earlier study](screening-load.md). No frozen evaluation topics were scored. These are small, stochastic comparisons with different vocabularies and discovery behavior. They cannot isolate the effect of the path logic.
- Both agents in each pair received the same question, three deterministic seed PMIDs, approximate screening target and historical PubMed Entry Date cutoff (2016-01-24 or 2020-11-22). The targets were chosen for this pilot. Current indexing and similarity links can differ from those at the historical dates. The earlier study also used a Create Date check in its replay. Its totals are separate.
- The local Codex driver failed authentication before generation. Direct Sol agents used separate staged directories with the skill, scripts and references. No scoring keys, study notes or other agents' work were staged with them. A launcher pinned the cutoff and shared PubMed request pacing. The scorer verified the four delivery receipts and found no unbounded searches in the logs. No driver transcripts were available for a full leakage check. These runs are kept outside the standard driver leaderboard.
- Each search had a fresh first critic. The original COVID and revised PTSD runs used the documented same-context fallback for the closing review. Human PRESS peer review remains pending. The four validated searches produced no translation issues when scored. The two hindsight proposals were checked for counts and membership only.
- The original skill was commit `bc0190f`. The revised runs used the first implementation of the search path workflow. Further changes added holdout protection, path sampling files, clearer per-source comparison and date reporting, and test isolation. Both final revised queries were replayed with the final code. Counts matched and the five unique-path and four version-difference sample queries reproduced their measured counts.
- [Exact queries, staged hashes and measurements](../evals/cases/sol-screening-pilot.json) and [replay instructions](../evals/README.md#sol-screening-pilot) are available. The saved scoring keys stay out of future builder runs.
