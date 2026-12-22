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
- **Frontier** (same `--pair`): A against B on recall and results together, so that a recall
  gain bought with more results cannot read as an improvement. See below.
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

## The frontier comparison

The paired table's recall win/tie/loss looks at one axis. A Boolean strategy can almost always
gain recall by returning more records, so a "win" there may only be a move along the same
recall-workload curve. The frontier table judges both axes at once.

- **Is a difference real?** For each axis it asks whether the two sources' run ranges overlap.
  A difference counts only when every run of one side is above every run of the other (and, for
  recall, the means differ by at least the tie threshold). With three runs a side that is what an
  exact one-sided Mann-Whitney test needs to reach p = 0.05, so it is the least a difference must
  clear before it is more than run-to-run variation. Anything else shows as ≈.
- **Verdict.** *A better* means A is at least as good on both axes and clearly better on one
  (more recall, or fewer results); *B better* is the reverse. Clearly more recall for clearly
  more results is a *trade-off*, and so is clearly fewer results for clearly less recall. Neither
  is an improvement. *Within spread* means neither axis separates.
- **Marginal cost.** Δresults / Δgold is the difference in mean results divided by the
  difference in mean gold records retrieved: the extra records screened for each extra gold
  record (or, when A is smaller, records saved per gold record lost). It is set beside B's own
  NNR, taken as B's mean results over its mean gold retrieved (not the mean of per-run NNRs, so
  both sides are aggregated the same way), and ▲ marks a marginal cost above it, meaning A's extra gold came at a worse rate than B's
  average. That is the usual shape of widening an unranked set. A marginal cost below B's NNR is
  the same as A having the lower NNR overall, and so a higher expected recall if a screener
  could read only B's number of records, chosen at random from A's set. It shows n/a when the
  mean gold retrieved is equal or the two differences point in opposite directions (the verdict
  then says which side is ahead).

Why not recall at a fixed budget: strategies are unranked sets, so there is no rank cutoff to
cut at. Randomly sampling a larger set down to the smaller one's size gives an expected recall,
but that reduces to comparing NNR, which the marginal cost already shows, and real screening
with a ranker would do better than random order. The verdict uses only stored scorecards
(recall, count, gold retrieved and NNR), so it reads nothing a held-out card does not already
keep.

