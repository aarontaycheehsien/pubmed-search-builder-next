# Evaluation harness

Measures the skill end to end: an agent gets only what a user would bring, builds a strategy,
and the harness scores it against the included studies of a published review.

```bash
python evals/run.py baselines                     # naive and reference strategies, all topics
python evals/run.py generate CD011926 --driver claude --condition noseed
python evals/run.py generate CD011926 --driver codex --condition seeded --runs 3
python evals/run.py generate Bos_2018 --skill <path to another skill> --skill-name lean
python evals/run.py score CD011926 --strategy-file my_strategy.txt
python evals/run.py report                        # writes evals/RESULTS.md
```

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
- **Results** (the count on or before `as_of`) and **NNR** (results per gold record retrieved), a
  workload proxy rather than precision.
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

## Screening load experiments

[Findings, topic results and limitations](../docs/screening-load.md)

```bash
python evals/screening.py --summary
python evals/screening.py --latest --summary
python evals/screening.py --branches --summary
python evals/screening.py Bos_2018 Kwok_2020
```

These are live NCBI replays on development topics only. Omit `--summary` for one JSON object per
topic with card names, diagnostic counts, matched benchmark PMIDs and distinct screen counts.
Search and link responses share a cache in `evals/.cache/screening` for 24 hours.

The default uses the first successful unseeded Codex card by run timestamp from each of
`ours` (including the earlier `pubmed-search-builder-next` label) and `lean-optimal`.
`--latest` uses the last instead. The queries retain their internal limits. Like
`replay.py compare`, this adds the same PubMed Create Date cutoff to both. This can give
different counts and denominators from the original Entrez Date scorecards.

The seed comparison takes the search matching more fixture seeds, breaking ties by fewer
results and then preferring the builder. For each allowance, include the entire second
search if the number of additional non-seed records fits. The Similar Articles variant adds
all distinct, date-eligible PubMed neighbours of the eligible seeds, once. ELink uses
present-day links. The two fixtures without seeds get no supplement. Seed PMIDs count
towards neither workload nor recall here.

`--branches` replays the six hand-edited development examples in
[`cases/screening.json`](cases/screening.json). The primary query runs alone, with the initial
supplement OR-ed in, and with the revised supplement instead (null keeps the primary alone).
Apply the archived limit to the whole expression. This comparison includes the full benchmark,
including seeds. The extra Welling row in JSON isolates the publication-date effect.
The examples use knowledge of the answer key and are unsuitable for independent evaluation.

## Sol screening pilot

[Four direct Sol runs](../docs/sol-screening-pilot.md) compare the original builder with
the search path workflow on two development topics. The saved strategies and measurements
are in [the pilot file](cases/sol-screening-pilot.json). These runs are separate from
driver-generated scorecards. The exploratory posthoc queries used the answer keys.

Run `python evals/sol_pilot.py` with PubMed configured to recheck the exact result counts,
benchmark hits, paired losses and gains, and additional reference-list hits. This uses
the current PubMed index and the harness cache. It does not regenerate the strategies.
Only development fixtures with the same hash as the original pilot can be replayed.

## Six-topic Sol design comparison

[The controlled comparison](../docs/sol-design-comparison.md) tests search wording and
structure across three repetitions of six development questions. The [saved designs](cases/sol-designs.json)
include the prompts and three query components per pair. Each challenged query is the union
of the revised search and its matched supplement.

Run `python evals/sol_designs.py > sol-scores.json` from the repository root with PubMed configured.
The output includes counts, benchmark retrieval, seed hits, translation issue codes, and PMIDs
lost or gained relative to the original search in each pair. The replay uses the current
PubMed index and harness cache. The script checks fixture hashes and refuses non-development
topics. It does not regenerate drafts or issue a validated search for clinical use.
