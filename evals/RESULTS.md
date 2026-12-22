# Evaluation results

Generated 20261222T142337Z by `python evals/run.py report`.

Recall is over gold records in PubMed on or before `as_of`; in the seeded condition the three seeds are excluded. `unseen` recall leaves out gold records the agent itself screened into its sets. NNR is total results divided by gold retrieved: a workload proxy, not precision. Generated rows show the mean (min-max) over `ok` runs.

Version is a hash of the skill as staged into the run (`legacy`: scored before versions were recorded). Only the latest version of each skill and driver is shown; `--all-versions` shows the rest. Runs is ok/attempted; infrastructure failures (quota, rate limits) are not attempts. † fewer than 3 ok runs. ⚠ result counts differ by more than 2×.

The frontier table judges A against B on recall and results together. A difference counts only when the two sources' run ranges do not overlap (≈ otherwise; recall must also differ by at least 0.05 points). A is better only if it is at least as good on both and clearly better on one; gaining recall by returning clearly more results is a trade-off, not a win. Δresults / Δgold is the difference in mean results per gold record of difference in mean retrieved; ▲ marks a cost above B's own NNR, meaning A's extra records came at a worse rate than B's average.

## Development topics

Skill changes may be motivated only by these topics.

| Topic | Source | Condition | Version | Runs | Recall % | Unseen recall % | Results | NNR | Cost $ |
|---|---|---|---|---:|---|---|---:|---:|---:|
| Appenzeller-Herzog_2019 | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 3/3 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 4903.3 (3329-7282) | 233.5 (158.5-346.8) | n/a |
| Bos_2018 | generated:pubmed-search-builder-next (claude) | noseed | legacy | 1/1 † | 100.0 | 100.0 | 12495 | 1388.3 | 2.6 |
| Bos_2018 | generated:pubmed-search-builder-next (codex) | noseed | legacy | 2/3 † | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 68692 (54277-83107) | 7632.5 (6030.8-9234.1) | n/a |
| Bos_2018 | naive | noseed | baseline | 1/1 | 66.7 | n/a | 2339 | 389.8 | n/a |
| Bos_2018 | naive | seeded | baseline | 1/1 | 66.7 | n/a | 2339 | 584.8 | n/a |
| Brouwer_2019 | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 3/3 | 98.1 (96.3-100.0) | 98.1 (96.2-100.0) | 34961.7 (17535-60709) | 654.7 (337.2-1124.2) | n/a |
| CD010657 | naive | noseed | baseline | 1/1 | 91.4 | n/a | 644 | 20.1 | n/a |
| CD010657 | naive | seeded | baseline | 1/1 | 90.6 | n/a | 644 | 22.2 | n/a |
| CD011431 | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 3/3 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 1242.3 (1102-1453) | 47.8 (42.4-55.9) | n/a |
| CD011431 | naive | noseed | baseline | 1/1 | 80.8 | n/a | 502 | 23.9 | n/a |
| CD011431 | naive | seeded | baseline | 1/1 | 78.3 | n/a | 502 | 27.9 | n/a |
| CD011926 | generated:lean-optimal (claude) | noseed | legacy | 1/1 † | 100.0 | 100.0 | 2179 | 75.1 | 1.7 |
| CD011926 | generated:pubmed-search-builder-next (claude) | noseed | legacy | 1/1 † | 100.0 | 100.0 | 2055 | 70.9 | 2.2 |
| CD011926 | generated:pubmed-search-builder-next (codex) | noseed | legacy | 1/1 † | 96.6 | 95.0 | 1479 | 52.8 | n/a |
| CD011926 | naive | noseed | baseline | 1/1 | 62.1 | n/a | 117 | 6.5 | n/a |
| CD011926 | naive | seeded | baseline | 1/1 | 57.7 | n/a | 117 | 7.8 | n/a |
| CD011926 | reference | noseed | baseline | 1/1 | 96.6 | n/a | 1001 | 35.8 | n/a |
| CD011926 | reference | seeded | baseline | 1/1 | 96.2 | n/a | 1001 | 40.0 | n/a |
| Donners_2021 | naive | noseed | baseline | 1/1 | 100.0 | n/a | 1614 | 107.6 | n/a |
| Donners_2021 | naive | seeded | baseline | 1/1 | 100.0 | n/a | 1614 | 134.5 | n/a |
| Kwok_2020 | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 3/3 | 94.0 (93.1-94.8) | 93.7 (92.7-94.6) | 3377.3 (773-8299) | 31.2 (7.1-76.8) | n/a |
| Liu_2023_VR_nursing | naive | noseed | baseline | 1/1 | 100.0 | n/a | 374 | 62.3 | n/a |
| Medeiros-2022-School-based food and nutr | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 3/3 | 96.3 (88.9-100.0) | 95.8 (87.5-100.0) | 20065.3 (11418-36367) | 2282.3 (1379.0-4040.8) | n/a |
| Medeiros-2022-School-based food and nutr | naive | noseed | baseline | 1/1 | 11.1 | n/a | 767 | 767.0 | n/a |
| Medeiros-2022-School-based food and nutr | naive | seeded | baseline | 1/1 | 16.7 | n/a | 767 | 767.0 | n/a |
| Medeiros-2022-School-based food and nutr | reference | noseed | baseline | 1/1 | 88.9 | n/a | 24320 | 3040.0 | n/a |
| Medeiros-2022-School-based food and nutr | reference | seeded | baseline | 1/1 | 83.3 | n/a | 24320 | 4864.0 | n/a |
| Muthu_2022 | generated:quota-check (codex) | noseed | legacy | 0/1 † | n/a | n/a | n/a | n/a | n/a |
| Muthu_2022 | naive | noseed | baseline | 1/1 | 100.0 | n/a | 505 | 84.2 | n/a |
| Smid_2020 | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 3/3 | 92.9 (92.9-92.9) | 89.3 (88.9-90.0) | 6160.7 (2021-13861) | 473.9 (155.5-1066.2) | n/a |
| Smid_2020 | naive | noseed | baseline | 1/1 | 78.6 | n/a | 1369 | 124.5 | n/a |
| Smid_2020 | naive | seeded | baseline | 1/1 | 72.7 | n/a | 1369 | 171.1 | n/a |
| Welling_2021 | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 3/3 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 125552.7 (121518-128242) | 2368.9 (2292.8-2419.7) | n/a |
| gao-2026-Immune checkpoint inhibitors | naive | noseed | baseline | 1/1 | 72.7 | n/a | 1599 | 199.9 | n/a |
| gao-2026-Immune checkpoint inhibitors | naive | seeded | baseline | 1/1 | 62.5 | n/a | 1599 | 319.8 | n/a |
| van_de_Schoot_2018 | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 3/3 | 93.0 (92.1-94.7) | 92.5 (91.2-94.3) | 40270.3 (32074-56663) | 1135.6 (916.4-1574.0) | n/a |

## Held-out topics

Frozen before their first run; misses and audits are never kept. Claim an improvement only from the latest version with at least 3 ok runs a side. Every use is logged in `evals/heldout-ledger.jsonl`.

**A = generated:ours vs B = generated:lean-optimal** (codex, noseed): 5 win, 5 tie, 0 loss on recall; 4 topic(s) where A returns more than 2× B's results; 2 topic(s) with fewer than 3 ok runs a side.

| Topic | Recall A | Recall B | Recall | Results A | Results B | Ratio A/B | Runs A/B |
|---|---:|---:|---|---:|---:|---:|---:|
| Cohen_2006_ACEInhibitors | 100.0 | 100.0 | tie | 22,205 | 20,937 | 1.06 | 3/3 |
| Cohen_2006_ADHD | 95.0 | 95.0 | tie | 3,873 | 2,770 | 1.4 | 3/3 |
| Cohen_2006_Antihistamines | 85.4 | 81.2 | win | 2,064 | 1,359 | 1.52 | 3/3 |
| Cohen_2006_Estrogens | 91.6 | 91.6 | tie | 29,627 | 29,672 | 1.0 | 3/3 |
| Cohen_2006_UrinaryIncontinence | 80.0 | 80.0 | tie | 1,224 | 1,095 | 1.12 | 2/3 † |
| healthcare-nudging | 53.9 | 38.0 | win | 19,902 | 4,998 | 3.98 ⚠ | 3/3 |
| housing-first-criminal-justice | 100.0 | 86.7 | win | 1,505 | 385 | 3.91 ⚠ | 3/3 |
| school-restorative-practice | 100.0 | 94.4 | win | 2,282 | 1,397 | 1.63 | 1/3 † |
| social-prescribing-older-adults | 80.0 | 40.0 | win | 23,030 | 1,805 | 12.76 ⚠ | 3/3 |
| work-directed-return-to-work | 100.0 | 100.0 | tie | 23,889 | 8,122 | 2.94 ⚠ | 3/3 |

**Frontier, A = generated:ours vs B = generated:lean-optimal** (codex, noseed): 3 B better, 7 within spread; 5 topic(s) where A's marginal results per gold record exceed B's NNR (▲).

| Topic | Recall A vs B | Results A vs B | Frontier | Δresults / Δgold | NNR B | Runs A/B |
|---|---|---|---|---:|---:|---:|
| Cohen_2006_ACEInhibitors | ≈ | ≈ | within spread | n/a | 510.6 | 3/3 |
| Cohen_2006_ADHD | ≈ | ≈ | within spread | n/a | 145.8 | 3/3 |
| Cohen_2006_Antihistamines | ≈ | ≈ | within spread | 1,058 ▲ | 104.6 | 3/3 |
| Cohen_2006_Estrogens | ≈ | ≈ | within spread | n/a | 406.2 | 3/3 |
| Cohen_2006_UrinaryIncontinence | ≈ | ≈ | within spread | n/a | 34.2 | 2/3 † |
| healthcare-nudging | ≈ | higher | B better | 1,091 ▲ | 154.1 | 3/3 |
| housing-first-criminal-justice | ≈ | higher | B better | 1,679 ▲ | 90.2 | 3/3 |
| school-restorative-practice | ≈ | ≈ | within spread | 2,654 ▲ | 235.8 | 1/3 † |
| social-prescribing-older-adults | ≈ | ≈ | within spread | 5,306 ▲ | 451.2 | 3/3 |
| work-directed-return-to-work | ≈ | higher | B better | n/a | 738.3 | 3/3 |

| Topic | Source | Condition | Version | Runs | Recall % | Unseen recall % | Results | NNR | Cost $ |
|---|---|---|---|---:|---|---|---:|---:|---:|
| Cohen_2006_ACEInhibitors | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 21323 (19840-22806) | 520.0 (483.9-556.2) | n/a |
| Cohen_2006_ACEInhibitors | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 20936.7 (20591-21375) | 510.6 (502.2-521.3) | n/a |
| Cohen_2006_ACEInhibitors | generated:ours (codex) | noseed | 49fa7fd0b4 | 3/3 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 22204.7 (16947-26424) | 541.6 (413.3-644.5) | n/a |
| Cohen_2006_ADHD | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 95.0 (95.0-95.0) | 94.5 (94.1-95.0) | 3762 (2701-4823) | 198.0 (142.2-253.8) | n/a |
| Cohen_2006_ADHD | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 95.0 (95.0-95.0) | 95.0 (95.0-95.0) | 2769.7 (2620-2960) | 145.8 (137.9-155.8) | n/a |
| Cohen_2006_ADHD | generated:ours (codex) | noseed | 49fa7fd0b4 | 3/3 | 95.0 (95.0-95.0) | 93.9 (93.3-94.7) | 3872.7 (2745-5145) | 203.8 (144.5-270.8) | n/a |
| Cohen_2006_Antihistamines | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 84.3 (81.2-87.5) | 84.3 (81.2-87.5) | 1549 (951-2147) | 113.3 (73.2-153.4) | n/a |
| Cohen_2006_Antihistamines | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 81.2 (81.2-81.2) | 81.2 (81.2-81.2) | 1359.3 (955-2153) | 104.6 (73.5-165.6) | n/a |
| Cohen_2006_Antihistamines | generated:ours (codex) | noseed | 49fa7fd0b4 | 3/3 | 85.4 (81.2-87.5) | 85.4 (81.2-87.5) | 2064.3 (1719-2241) | 150.6 (132.2-160.1) | n/a |
| Cohen_2006_Estrogens | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 98.1 (96.2-100.0) | 98.0 (95.9-100.0) | 86375.5 (30744-142007) | 1087.2 (399.3-1775.1) | n/a |
| Cohen_2006_Estrogens | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 91.6 (82.5-96.2) | 91.6 (82.5-96.2) | 29672.3 (28843-30163) | 406.2 (389.8-437.0) | n/a |
| Cohen_2006_Estrogens | generated:ours (codex) | noseed | 49fa7fd0b4 | 3/3 | 91.6 (82.5-96.2) | 91.5 (82.1-96.2) | 29626.7 (28000-30474) | 405.0 (394.9-424.2) | n/a |
| Cohen_2006_UrinaryIncontinence | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 81.2 (80.0-82.5) | 75.8 (69.2-82.5) | 4995 (1248-8742) | 151.9 (39.0-264.9) | n/a |
| Cohen_2006_UrinaryIncontinence | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 80.0 (80.0-80.0) | 80.0 (80.0-80.0) | 1094.7 (594-1841) | 34.2 (18.6-57.5) | n/a |
| Cohen_2006_UrinaryIncontinence | generated:ours (codex) | noseed | 49fa7fd0b4 | 2/3 † | 80.0 (80.0-80.0) | 78.3 (77.8-78.9) | 1224 (1194-1254) | 38.2 (37.3-39.2) | n/a |
| healthcare-nudging | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 64.6 (54.7-74.4) | 63.4 (53.6-73.2) | 56153 (41443-70863) | 994.5 (881.8-1107.2) | n/a |
| healthcare-nudging | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 38.0 (34.9-44.2) | 38.0 (34.9-44.2) | 4998 (3319-6352) | 154.1 (110.6-211.7) | n/a |
| healthcare-nudging | generated:ours (codex) | noseed | 49fa7fd0b4 | 3/3 | 53.9 (41.9-62.8) | 52.6 (39.0-62.4) | 19901.7 (12345-32335) | 416.1 (306.6-598.8) | n/a |
| housing-first-criminal-justice | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 80.0 (60.0-100.0) | 80.0 (60.0-100.0) | 1140 (747-1533) | 277.8 (249.0-306.6) | n/a |
| housing-first-criminal-justice | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 86.7 (80.0-100.0) | 86.7 (80.0-100.0) | 385 (361-432) | 90.2 (72.4-108.0) | n/a |
| housing-first-criminal-justice | generated:ours (codex) | noseed | 49fa7fd0b4 | 3/3 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 1504.7 (1451-1578) | 300.9 (290.2-315.6) | n/a |
| school-restorative-practice | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 91.7 (83.3-100.0) | 83.3 (66.7-100.0) | 17199.5 (180-34219) | 2869.6 (36.0-5703.2) | n/a |
| school-restorative-practice | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 94.4 (83.3-100.0) | 94.4 (83.3-100.0) | 1397.3 (263-2989) | 235.8 (52.6-498.2) | n/a |
| school-restorative-practice | generated:ours (codex) | noseed | 49fa7fd0b4 | 1/3 † | 100.0 | 100.0 | 2282 | 380.3 | n/a |
| social-prescribing-older-adults | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 1948.5 (1659-2238) | 194.9 (165.9-223.8) | n/a |
| social-prescribing-older-adults | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 40.0 (40.0-40.0) | 40.0 (40.0-40.0) | 1805 (981-3056) | 451.2 (245.2-764.0) | n/a |
| social-prescribing-older-adults | generated:ours (codex) | noseed | 49fa7fd0b4 | 3/3 | 80.0 (40.0-100.0) | 77.8 (33.3-100.0) | 23030 (1253-50516) | 2365.6 (313.2-5051.6) | n/a |
| work-directed-return-to-work | generated:lean-fixes (codex) | noseed | a4438e0ef3 | 2/2 † | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 12111 (7675-16547) | 1101.0 (697.7-1504.3) | n/a |
| work-directed-return-to-work | generated:lean-optimal (codex) | noseed | b2569259e8 | 3/3 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 8121.7 (7394-8690) | 738.3 (672.2-790.0) | n/a |
| work-directed-return-to-work | generated:ours (codex) | noseed | 49fa7fd0b4 | 3/3 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 23888.7 (20545-28668) | 2171.7 (1867.7-2606.2) | n/a |

## Retired topics

- Jeyaraman_2020: gold set is mostly chondrocyte-implantation and microfracture trials outside the question (mesenchymal stem cells for knee osteoarthritis)
- Menon_2022: gold set counts diet, opioid use, food insecurity and vitamin D reviews as environmental health, which the question's plain reading excludes; probes against that reading found little while recall stayed near 57%
