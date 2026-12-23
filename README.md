# PubMed Search Builder (next)

PubMed Search Builder is an agent skill for **Codex and Claude Code** that develops high-sensitivity PubMed search strategies for systematic reviews, scoping reviews, rapid reviews, and other evidence syntheses.

Give it a review question and, optionally, known relevant papers. The agent develops the search iteratively, **pilots and tests candidate strategies directly in PubMed via its API**, diagnoses misses, revises the strategy, runs a PRESS-structured critique, validates the final query, and produces an auditable search ready for human review.

> **This is not just an LLM Boolean-query generator. It is an agentic search-development workflow.**

![PubMed Search Builder workflow](docs/pubmed-search-builder-workflow.svg)

## What happens when you use it?

You provide the **review question** and can optionally supply **seed papers that you already know are relevant**.

If you do not have known relevant papers, the workflow can still proceed. At **standard** or **thorough** depth, the agent first tries to establish its own set of known relevant records. It may look for a suitable prior systematic review and screen its included studies, run narrow high-precision pilot searches, and expand from confirmed relevant records using PubMed relationships such as similar articles and citation links. Candidates are screened against the review's eligibility criteria before they are used.

These records are then used to test whether the developing search retrieves studies that it should retrieve. If too few suitable records can be established, the search can still be built, but the audit makes clear that the empirical evidence for recall is limited or absent. At **quick** depth, this additional record-discovery step is skipped when no seeds are supplied.

The agent then proposes which concepts should be represented in the PubMed search and which are better assessed during screening. **You approve or revise this scope decision before the main search is built.**

The agent then:

1. builds MeSH and free-text vocabulary;
2. checks MeSH headings against the actual vocabulary;
3. constructs candidate PubMed strategies;
4. **runs and tests them directly in PubMed via the API**;
5. measures whether known relevant records are retrieved;
6. diagnoses which concept blocks caused any misses;
7. revises and retests the strategy;
8. runs a PRESS-structured internal critique; and
9. revalidates the final search before delivery.

You receive the final PubMed strategy, line-by-line counts, retrieval results for known relevant papers, documented decisions and limitations, and a PRISMA-S-style audit.

![How you and the agent work together](docs/pubmed-search-builder-human-agent-workflow.svg)

## Why use it?

LLMs can produce convincing PubMed search strings that still have serious retrieval problems. They may **hallucinate MeSH headings that do not exist**, use real MeSH terms incorrectly, AND too many concepts, search outcomes or comparators unnecessarily, generate syntax that PubMed interprets differently from what was intended, or stop after producing the first plausible-looking query.

A search can look sophisticated without ever being tested against PubMed or against records that it should retrieve.

PubMed Search Builder adds an empirical search-development loop around the model:

- **Scope before vocabulary.** The agent proposes which concepts belong in the search and which are better left to screening. The user approves or revises this decision before development continues.
- **Verified MeSH plus free text.** MeSH headings are checked against the actual vocabulary rather than assumed to exist. Each searched concept is represented using controlled vocabulary and appropriate title/abstract terms.
- **Test against PubMed, not just the model's intuition.** Candidate strategies are executed directly in PubMed via its API. The workflow examines result counts, PubMed translations, known-record retrieval, failing blocks, and leave-one-block-out results.
- **Use known relevant records when available.** Seed papers supplied by the user can be used to test whether the developing strategy retrieves studies that it should already be able to find.
- **Diagnose misses rather than explain them away.** When a known relevant record is missed, the workflow identifies which concept block failed and examines the record's vocabulary before deciding how to revise the search.
- **Iterate instead of stopping at the first query.** The agent repeatedly constructs, tests, diagnoses, and revises the strategy rather than treating the first plausible Boolean string as the finished search.
- **Strong validity checks before delivery.** The final search must execute successfully in PubMed, pass syntax and design checks, resolve its MeSH terms correctly, and survive final revalidation. **The final query is checked again before delivery, along with its result counts, so you are not handed a search that only looks valid but fails when run in PubMed.**
- **Critique before delivery.** A PRESS-structured internal critique and final validation are required before the final query and audit are produced.

The guiding principle is simple:

> **The LLM can reason about the search, but claims about PubMed should come from PubMed.**

The workflow is **recall-first**. It does not try to produce the smallest possible result set if doing so risks missing relevant studies.

## Getting started

### Using it as an agent skill

The intended way to use PubMed Search Builder is through **Codex or Claude Code**.

In a working copy of this repository, ask the agent to read and follow `SKILL.md`, then give it:

- your review question;
- any important eligibility criteria;
- optional known relevant papers, supplied as PMIDs, DOIs, or PMCIDs; and
- any genuine date, language, or other required limits.

For example:

> Please read `SKILL.md` and build a high-sensitivity PubMed search for my systematic review on the diagnostic accuracy of ultrasound for vesicoureteral reflux in children with urinary tract infection. These three papers are known to be relevant: [PMIDs]. Use standard depth.

The agent handles the search-development workflow and pauses for your approval when it makes an important scope decision, unless you explicitly tell it to proceed without asking.

### Requirements

The skill requires:

- Python 3.10 or later;
- internet access to NCBI E-utilities; and
- an email address supplied to NCBI.

Copy `.env.example` to `.env` and add:

```bash
NCBI_EMAIL=your.email@example.com
```

An NCBI API key is optional but raises the permitted request rate.

## Workflow

| Step | Who | What happens |
|---|---|---|
| **1. Question / intake** | User | Provide the review question, eligibility criteria, optional known relevant articles, and required limits. |
| **2. Scope** | Agent → User | The agent proposes which concepts should be searched, handled at screening, or treated as optional, shown as a fixed table with the limits and eligibility criteria and a short explanation of each role. The user replies **keep** or says what to change. |
| **3. Known records** | User + Agent | User-supplied seeds, screened relevant discoveries, held-out validation records, and eligible studies from prior reviews are organised into known-record sets for search development and retrieval testing. |
| **4. Vocabulary** | Agent | Build each searched concept using verified MeSH plus free-text title/abstract terminology. |
| **5. Test & revise** | Agent | Run candidate searches in PubMed, inspect translations and counts, measure retrieval of known records, diagnose misses, and revise. |
| **6. Critique** | Agent | Run a fresh-context PRESS-structured internal critique and address each finding. |
| **7. Validate & deliver** | Agent | Re-run validation against PubMed and generate the final query, counts, audit, and validation artefacts. |
| **8. Review** | Human | Review the draft and, where appropriate, obtain formal PRESS peer review from an information specialist. |

The core loop is:

**construct → execute → measure → diagnose → revise → critique → validate**

## Search design and screening order

For a broad search, test whether two ways of describing an eligible study can share
the work. A distinctive method may need only a broad population description. A generic
method may need a more specific population. Group the paths with `combine`, as in
`(population AND named_method) OR (specific_population AND method_family)`.
`psb eval` measures the records and known PMIDs unique to each path.

Use `psb neighbors --set seeds --outside-strategy` to check Similar
Articles for candidates beyond the current search and known sets. Screen these separately.

See [testing alternative search paths](references/search-paths.md) for the workflow
and [the development study](docs/screening-load.md) for observed tradeoffs. In a
[paired Sol pilot](docs/sol-screening-pilot.md), one search shrank by 18.5% and the other
grew by 7.1%. The combined workload barely changed. In a separate
[six-topic design comparison](docs/sol-design-comparison.md), the revised searches
retrieved 96.4% of non-seed benchmark records versus 94.7% for the originals, at a
6.0% increase in results. Review each proposed change for losses and workload.

### Optional first-pass queue

With six complete PMID exports for the same review and cutoff, use the
[combination rule](references/search-paths.md#prioritize-six-complete-exports)
to order screening. On six external CLEF reviews, it reduced first-pass records
from 177,394 to 156,680 (11.7%) across 18 comparisons and retained all 870 original
non-seed benchmark hits. The three repeats used the same papers. The saving
excludes later screening and audits. Keep every deferred record available.

## How known relevant records are used

Classify each known relevant record by source and role, then apply the corresponding safeguards.

| Record type | Where it comes from | Used for term mining? | Used to test retrieval? | Interpretation |
| --- | --- | ---: | ---: | --- |
| **`seed`** | Known relevant papers supplied by the user | Yes | Yes | Development evidence; not independent validation |
| **`relevant`** | Papers discovered during the build and screened as eligible | Yes | Yes | Development evidence; not independent validation |
| **`validation`** | Seed or relevant records held out from term mining | No | Yes | More independent test of generalisability beyond development records |
| **`benchmark`** | Eligible studies from a suitable prior review kept separate from development | No | Yes | External relative-recall benchmark |

1. **Classify each record.** Label user-supplied known relevant papers as `seed` and eligible papers discovered during search development as `relevant`. Treat both types as development records. They may inform terminology, strategy refinement, and retrieval testing, but performance on them is development evidence rather than independent validation.
2. **Create a validation holdout.** When roughly 10 or more development records are available, use `psb set split` to hold some out before term mining.
3. **Set aside benchmark records.** Classify eligible studies from a suitable prior review as `benchmark` when they remain separate from strategy development.
4. **Test retrieval against each set.** Test candidate and final strategies against the development, validation, and benchmark sets. Keep the results separate so that development performance is not conflated with more independent or external testing.
5. **Report recall by set.** Report recall separately for the development, validation, and benchmark sets. Retrieving 6/6 development records demonstrates capture of records used to build the strategy; it does not provide independent evidence of 100% recall.

Studying a held-out miss with `psb terms miss` or mining a holdout with `--allow-held-out` makes the whole affected set development evidence. The audit preserves the earlier measurement when available. Run `psb eval` again after diagnosis. A new independent assessment requires a separate set of fresh records. See [holding records out](references/known-records.md#holding-records-out).

**Upgrading an existing workspace?** Run `psb status` before relying on an earlier delivery. Corrected grouping of Boolean limits can change the numbered lines or the query itself. See [how to refresh a stale delivery](references/validation.md#checking-an-existing-workspace-after-upgrading).

## What you get

A successful run produces:

- a **copyable final PubMed search strategy**;
- the strategy line by line with PubMed result counts;
- relative recall against known relevant records, when available;
- identification of missed records and the concept blocks responsible;
- the development and revision history;
- documented scope and search-design decisions;
- a PRESS-structured internal critique and the response to each finding;
- a PRISMA-S-style audit of the PubMed search; and
- machine-readable validation information showing that the delivered query is the query that was actually checked.

The output is a **draft ready for human PRESS peer review by an information specialist**. It is not a claim that the strategy has perfect recall or that the internal critique is equivalent to formal PRESS peer review.

## When to use it

Typical uses include:

- building a new PubMed strategy from a review question;
- building a search when you already have known relevant articles that can be used as retrieval tests;
- reviewing an existing PubMed strategy for possible scope, recall, vocabulary, or syntax problems; and
- updating a previously completed PubMed search while documenting what changed.

It is designed for **search development**, not for answering the review question or summarising the retrieved literature.

It currently covers **PubMed/MEDLINE only**. Searches of other bibliographic databases, registries, citation indexes, and grey-literature sources remain separate parts of an evidence-synthesis search.

## How this version has been tested

This version has been developed and tested much more systematically than the earlier project.

It has been extensively tested with **Luna-6 at high effort**. A typical end-to-end search takes roughly **10–15 minutes**, although runtime varies with the topic and search depth.

Any major change to the code goes through two stages of evaluation.

First, the change is tested against a **development set that originally contained 20 topics, each with a gold-standard set of relevant records**. Two development topics were later retired because their gold-standard sets could not be scored fairly, leaving **18 active development topics**. Each active topic is run **three times**, because agentic search development can vary between runs. A change is therefore not accepted because of one unusually favourable result.

Only after a change performs satisfactorily on the development set is it evaluated against a **separate held-out set of 10 topics**. These topics are frozen before evaluation and are not used to design or tune the change. The held-out set therefore checks whether an apparent improvement generalises beyond the topics that influenced development rather than simply fitting the development set.

![How changes are evaluated](docs/pubmed-search-builder-evaluation.svg)

The evaluation harness tests the skill end to end. The agent receives the review question and any permitted seed records but **does not receive the complete gold-standard set of relevant records used for scoring**.

Evaluation includes:

- recall of gold-standard relevant records;
- unseen recall, excluding records the agent itself found and used during search development;
- number of PubMed results retrieved;
- workload proxies such as results per relevant record retrieved;
- run-to-run variation; and
- comparisons against simpler search-building approaches.

Full evaluation methods are documented in [`evals/README.md`](evals/README.md), with current results in [`evals/RESULTS.md`](evals/RESULTS.md).

## Limitations

PubMed Search Builder is deliberately conservative about what its evaluation demonstrates.

- **Relative recall is not proof of complete recall.** Retrieval can only be measured against the known relevant records available for a test.
- **Known records can influence development.** Results on records used during search development are therefore separated from more independent validation where possible.
- **High recall can mean larger result sets.** This is a recall-first workflow and may accept additional screening workload when that reduces the risk of missing relevant studies.
- **The internal PRESS-structured critic is not formal PRESS peer review.** Final searches should still receive human review where the review protocol requires it.
- **PubMed is only one source.** A systematic or scoping review may require other databases, registries, citation searching, and grey-literature sources.

## Why this is a rebuild

This is a fresh rebuild of [pubmed-search-builder](https://github.com/aarontaycheehsien/pubmed-search-builder) (`protocol-first-empirical-search-builder` branch).

It retains the methodology of the earlier project but replaces much of its **excessively heavy bookkeeping machinery** with a simpler, leaner implementation. The aim is to preserve the parts that improve search quality while making the code easier to understand, maintain, and modify.

## Technical design

- **One tool, one workspace.** `scripts/psb.py` performs all PubMed and MeSH work. A run workspace stores the protocol, strategy, known-record sets, search history, evaluation attempts, and logs.
- **Provenance as a side effect.** NCBI and OpenAlex requests are recorded automatically. Reports are built from the workspace rather than reconstructed from chat prose.
- **One key per concept.** A concept keeps the same identifier from scope definition through strategy construction and reporting.
- **Protected delivery.** `psb report` performs live validation and blocks delivery when technical defects or required reviews remain unresolved.
- **Standard library only.** Python 3.10+, with no Python package dependencies required by the search tool itself.

## CLI quick start

Most users should let the agent operate these commands. They are documented here for development, inspection, and debugging.

```bash
cp .env.example .env            # add NCBI_EMAIL and optionally NCBI_API_KEY and OPENALEX_API_KEY
python scripts/psb.py doctor

python scripts/psb.py init runs/demo \
  --question "Accuracy of DMSA scan or ultrasound for vesicoureteral reflux in children with UTI"

python scripts/psb.py --workspace runs/demo mesh lookup "vesicoureteral reflux"

# edit runs/demo/protocol.json and runs/demo/strategy.json

python scripts/psb.py --workspace runs/demo \
  set add seeds 12345678 23456789 --role seed

python scripts/psb.py --workspace runs/demo eval --note "first draft"

python scripts/psb.py --workspace runs/demo critic packet

# Save the reviewer's response as critic/round-1.json, then run critic check.

python scripts/psb.py --workspace runs/demo report
```

## Commands

| Command | Purpose |
|---|---|
| `init`, `status` | Create a workspace; show what is complete and what remains. |
| `count`, `sample`, `fetch` | Run queries and inspect PubMed records and translations. |
| `neighbors`, `resolve` | Find related records and resolve DOIs/PMCIDs to PMIDs. `--source openalex` follows reference lists and citing works in OpenAlex, mapped back to PMIDs. |
| `sample --source openalex` | Find prior reviews in OpenAlex, including reviews outside PubMed (`--purpose prior-reviews`), or draw a seeded random frame sample of an OpenAlex topic (`--purpose frame --topic T...`). |
| `known profile` | After drafting the strategy, compare known records with a sample of results by OpenAlex topic and decade. |
| `mesh lookup`, `mesh show` | Inspect MeSH descriptors, entry terms, narrower headings, and counts. |
| `set add/remove/split/list` | Manage known-record sets. |
| `lint` | Run offline syntax and design checks. |
| `eval` | Measure counts, known-record recall, failing blocks, ablation, what AND-ing each optional block would save and lose, and changes since the previous version. |
| `eval --compare-version N` | Replay an earlier strategy against the current known records and cutoff. Show records added and removed separately. |
| `screening-queue` | Split six complete PMID exports into first-pass and deferred records. |
| `audit-plan` | Calculate the sample size for a single random audit of deferred records. |
| `terms rank`, `terms miss` | Inspect candidate vocabulary, and for each missed record the likeliest reason each failing block missed it. |
| `critic packet`, `critic check`, `critic override` | Generate and validate PRESS-structured critique rounds. |
| `report` | Perform final live validation and generate the protected query and audit. |
| `screen` | Record screening decisions (include, exclude, uncertain) on candidate records. |
| `progress` | Render the standard progress message for a workflow step, or list every message sent. |
| `log`, `cache`, `doctor` | Inspect provenance, cache, and configuration. |

Progress messages are fixed templates over workspace state. Commands that search for candidates,
screen, change sets, evaluate, run the critic or report attach one as `progress`. The agent relays
`progress.text` to the user verbatim. These messages and their logs never affect the evaluation,
critic or delivery hashes. The separate `mining.jsonl` file records PMIDs used for term
mining and is part of the evaluation inputs. Preserve it with the workspace.

Split development records before mining terms. `set split` requires a new destination.
For PubMed reference lists, check `truncated` in the `neighbors` output before interpreting
the candidate count. See [known records](references/known-records.md) for the two limits
and how to keep validation records independent.

## Measuring screening workload

Set `screening_budget` in `protocol.json` to a positive integer if you know how many
PubMed records the team can screen. Leave it unset or `null` otherwise. The target
flags a large result for review. It never limits retrieval or changes the query.

To compare a revision with a previously measured version, use its version number.
For example, to compare the current draft with version 1, run

```bash
python scripts/psb.py --workspace runs/demo eval --compare-version 1 --brief
```

- Check `comparison.removed` and `comparison.added` separately. Equal totals can
  hide the loss of a known paper. Both queries use the current PubMed Entry Date
  cutoff and known sets. Each keeps its own search limits. Inspect the IDs and
  `comparison.known_by_set` before accepting a change.
- For a strategy that already uses an outer OR in `combine`, `path_impact` reports
  the records and known PMIDs unique to each path. A path with no unique known
  papers may still retrieve other eligible studies. Retry any failed measurement.
- To inspect either difference, pass its `sample_file` to
  `psb sample --purpose noise-check --file <sample_file> --random`. Noise checks
  withhold validation and benchmark records. A page at a random offset cannot
  serve as a probability sample of the full pool.

### Planning a single audit of deferred records

If the review protocol allows it, freeze the complete deduplicated remaining pool
and choose a target for recall within the retrieved records before sampling.

```bash
python scripts/psb.py audit-plan --remaining 10000 --found 50 --target 95
```

With 50 confirmed eligible records already found, three more would put recall
below 95%. A simple random sample of 6,316 from the remaining 10,000 has at most a
5% chance of missing all three. Draw once, uniformly without replacement, from the
full export, including records beyond PubMed's first 9,999. Adjudicate every sampled
record. Any eligible or unresolved record fails the zero-hit test. Do not repeat
the test to obtain a pass. The command calculates sample size only. It cannot
detect papers outside the search or authorize stopping screening.

## Tests

```bash
uv run --with pytest python -m pytest
```

Offline tests use a fake PubMed corpus to test Boolean evaluation and workflow guardrails.

An opt-in live smoke test is also available:

```bash
PSB_LIVE_TESTS=1 python -m pytest tests/test_guardrails.py::test_live_authority_and_translation -q
```

Delivery policy and phrase-warning handling are documented in [`references/validation.md`](references/validation.md).

## Licence

MIT
