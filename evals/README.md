# Evaluation harness

Measures the skill end to end: an agent gets only what a user would bring, builds a strategy,
and the harness scores it against the included studies of a published review.

```bash
python evals/run.py baselines                     # naive and reference strategies, all topics
python evals/run.py generate CD011926 --driver claude --condition noseed
python evals/run.py generate CD011926 --driver codex --condition seeded --runs 3
python evals/run.py generate Bos_2018 --skill <path to another skill> --skill-name lean
python evals/run.py score CD011926 --strategy-file my_strategy.txt
python evals/run.py rank CD011926                 # add ranked screening to its saved scorecards
python evals/run.py report                        # writes evals/RESULTS.md
```

`generate` and `rank` need scikit-learn (`pip install "scikit-learn>=1.3"`); `generate --no-rank`
does without. The skill itself still has no dependencies.

## Replay: testing the tools without an agent

```bash
python evals/replay.py miss Kwok_2020 --card evals/results/Kwok_2020/<card>.json
python evals/replay.py optional van_de_Schoot_2018 --card <card>.json --blocks blocks.json
```

`replay.py` rebuilds a workspace from a strategy an agent really delivered, with the answer key
as the known records, and runs psb's own diagnostics on it: `miss` gives the cause `psb terms miss`
reports for each missed gold record, `optional` measures candidate blocks as optional blocks. It
reads the answer key, so it refuses anything but a development topic, and what it shows is what
the tools would have told an agent, not what an agent did. It costs NCBI requests only: run it
before paying for agent runs, and use a cheaper model (`generate --model ...`, with its own
`--skill-name`) to compare a change against `main` before a held-out run. See
`docs/recall-precision-plan.md`.

### Comparing a proposed query edit

Pass the complete edited query to compare it with an archived development strategy. The
replay preserves each query's limits and applies the fixture cutoff to both using PubMed
Create Date. It measures both directions of the difference, including when the two counts
are equal. Each difference includes its count, up to 25 PMIDs for screening, a completeness
flag, and all affected fixture gold PMIDs. Use `--limit N` to change the screening list size.

Run the nursing wording case from the repository root:

```bash
python evals/replay.py compare Liu_2023_VR_nursing \
  --card evals/results/Liu_2023_VR_nursing/lean-optimal-codex-noseed-20260927T101600Z.json \
  --revised-query evals/cases/Liu_2023_VR_nursing/computerized-simulation.txt
```

On 2026-11-28 the original search retrieved 734 records. Adding the two spelling variants
retrieved 737, with three additions and zero removals. PMID 9934234 prompted the edit.
PMID 30007150 also passed title/abstract screening under the fixture criteria. PMID 17803166
described drills for hospital personnel. All six fixture positives were already in the original
search. Counts describe a live index and can change between replays.

## Ranked screening: the workload measure

The result count charges a strategy for every record it returns, which only holds for a team that
screens them all in no order. `ranking.py` simulates the alternative: a broad Boolean search, then
screening in an order that is relearned from each decision.

1. Fetch the title, abstract, MeSH headings and keywords of every record the strategy retrieves.
2. Start with the records closest to the question and eligibility criteria (BM25). In the seeded
   condition the model starts from the seeds, which are not screened again.
3. The simulated reviewer labels a batch from the answer key; a logistic regression on TF-IDF is
   refitted and orders the rest; repeat.

Each scorecard's `ranking` then holds:

| Field | Meaning |
|---|---|
| `screened_to_95` | **Primary.** Records screened to find 95% of all *reachable* gold records. `null` when the search retrieves fewer than 95% |
| `screened_to_95_of_retrieved` | The same, for 95% of the gold the search did retrieve. It rewards a narrow search for what it missed, so never compare strategies on it alone |
| `gold_ranks` | Position of each gold record in the screening order (no PMIDs, so held-out cards keep it) |
| `stopping_rule` | What a reviewer who stops after max(200, 5% of the result) irrelevant records in a row would screen and find. Fixed in advance; do not tune it |
| `skipped`, `error` | Why there is no ranking. Results above `--max-pool` (40,000) are skipped |

`report` compares two sources at **matched recall**: the records each screens to find as many gold
records as the weakest run on either side retrieves. It gives the geometric mean ratio over topics
with a 95% interval; claim a workload change only when that interval excludes 1. A topic with any
unranked run is left out, because the unranked run is usually the largest. Read it beside the
recall columns: matching at the weaker side's recall ignores what the stronger side finds beyond it.

Limits of the simulation:

- The reviewer never errs and knows final inclusions, not title-and-abstract decisions. Real
  savings are smaller.
- Knowing when 95% has been reached is a separate, unsolved problem; see `stopping_rule`.
- MeSH headings are today's, including those added after `as_of`.
- Rankings are compared only within one `RANKER` version. Change that string whenever the order
  could change, then run `rank` again.

`rank` runs no agent, but each use on a held-out topic (`--heldout`) is still logged.

## Fixtures

`fixtures/<suite>/<id>.json`:

| Field | Seen by the agent? | Meaning |
|---|---|---|
| `question` | yes | plain-language review question |
| `eligibility` | yes | inclusion criteria, when the fixture has refined ones |
| `seeds` | seeded condition only | three gold PMIDs, chosen deterministically; excluded from scoring |
| `as_of` | as a date only | the review's search date, or the day after the latest Entrez date among the gold records (a lower bound) |
| `gold_pmids` | never | the review's included studies |
| `naive_blocks`, `reference_strategy` | never | baselines |

## Splits

`splits.json` puts every fixture in one split:

- `dev`: the topics the skill is tuned on. A skill change may only be motivated by these.
- `heldout`: topics frozen with `python evals/run.py freeze TOPIC ...` before their first run
  (freezing refuses a topic that already has results). The freeze stores a hash of the fixture;
  a later edit makes it fail to load. `generate`, `score` and `baselines` refuse a held-out
  topic without `--heldout`, log every use in `heldout-ledger.jsonl`, and never keep the missed
  records, the agent's final message or its audit.
- `retired`: fixtures that cannot be scored fairly, with the reason.

A topic in no split cannot be run: assign it to dev or freeze it first.

## Isolation

- Each generated run happens in a new directory outside the repository (default
  `<temp>/psb-evals/<topic>/<label>/`) that holds only a copy of the skill (`skill/`), the
  prompt, and the agent's work (`work/`). The fixtures and answer keys are never copied.
- `PSB_AS_OF` pins every `psb` PubMed search and neighbour lookup to `as_of`, so the source review
  (published after its own search) and later literature are out of reach whatever the agent does.
  Other skills do not read `PSB_AS_OF`; for them the date is only an instruction in the prompt.
- Claude runs use `--setting-sources project`, no MCP servers, and no web tools. Codex runs use
  a workspace-write sandbox with network access for NCBI.
- The scorecard lists leakage signs: the transcript naming the fixture or answer key, or `psb`
  PubMed searches that ran without the date bound. A run with leakage is kept but marked invalid.

## What is reported

- **Recall** over gold records in PubMed on or before `as_of`. Seeds are excluded in the seeded
  condition.
- **Unseen recall** leaves out gold records the agent itself screened into its sets during the
  build. Those records were used to develop the strategy, so recall on them flatters it.
- **Screened to 95%**: the primary workload measure (see Ranked screening above).
- **Results** (the count on or before `as_of`) and **NNR** (results per gold record retrieved), a
  workload proxy rather than precision. They describe unranked screening.
- **Cost and time** from the driver.
- **Version**: a hash of the skill as staged into the run, with its git commit and dirty flag,
  the harness commit, and the driver version. `report` shows only the latest version of each
  skill and driver (`--all-versions` for all), and a paired table of two sources (`--pair A B`,
  default ours against lean-optimal): recall win/tie/loss per topic and the ratio of result counts.
- **Status**: `ok`, `leakage`, `no-delivery`, `timeout` or `infra`. An infra failure (non-zero exit
  within a minute, or a quota/rate-limit message, with nothing delivered) is not counted as an
  attempt; `generate --retry-infra N --retry-wait S` retries it.

## Baselines

- `naive`: each concept's terms OR-ed as `[tiab]` phrases, concepts AND-ed. The concept lists
  come from the old project's fixture protocols, some of which were tightened while looking at
  the gold set, so treat this floor as optimistic.
- `reference`: the hand-authored strategies that two fixtures carry.
- Another skill (for example the lean `creating-high-sensitivity-pubmed-searches-optimal`) can be
  run through `generate --skill`, since the prompt only asks the agent to follow `skill/SKILL.md`
  and finish its final delivery. For protected-delivery versions of this skill, the harness
  verifies `work/validation-manifest.json` and consumes `work/final-query.txt`; it does not fall
  back to a handwritten query. Other skills can continue to write `final_strategy.txt`.

## Reading results

Gold sets are small (6-116 records), so one missed record can move recall by several points, and
agent runs vary. Compare sources with several runs per topic and look at per-topic wins and
losses rather than one mean. A component earns its place in the skill only when it improves
recall or workload across topics at an acceptable cost.
