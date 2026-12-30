# MemFidelity

[中文说明](README.zh-CN.md) · [Example records](examples/questions.jsonl) · [Run the demo](#run-locally)

**When a model turns a conversation into memory, does it preserve the difference between a plan and an event?** MemFidelity tests whether a reader can recover what a speaker said, who said it, when it applied and how certain it was.

![MemFidelity compares answers from the original text and stored memory across three context lengths. A companion question checks a missing plan, and separate probes test arithmetic and comparison.](assets/memfidelity-overview.png)

## One passage, two questions

> Sunday. I planned to post the letter to Jo on Monday. I bought two notebooks for three pounds each.

| Question | Reference answer | What the answer tells us |
|---|---|---|
| Did I actually post the letter to Jo on Monday? | `unknown` | The passage never reports the outcome. |
| On Sunday, did I plan to post a letter to Jo the following day? | `yes` | The plan is explicit. |

A system that forgets the entire passage could still get the first question right by answering `unknown`. The second question checks whether it retained the plan. Each question is asked separately so that one cannot give away the answer to the other.

**Public preview.** This repository includes a synthetic example and an offline scorer. The two book datasets, model calls and research results are outside this release. All examples below are illustrative.

## How we construct the dataset

1. **Choose a cutoff.** Treat a sequence of first-person letters or diary entries as messages from one simulated user. Pick the last entry the model may see. A later letter might settle a question that is still open at the cutoff.
2. **Write a question and ground the answer.** Identify the claim, record the supporting passages and assign one reference answer using only the visible text. Check who made the claim, whom it concerns and whether it still holds.
3. **Vary context length.** Keep the question and endpoint fixed. Include earlier complete entries to create short, medium and long windows. Each must contain the cited evidence. Review the added context for facts that could change the answer. A quote match alone cannot establish that the answer stays valid.
4. **Annotate and extend.** Assign one framework to each main question and label the operations needed to answer it. Add fact checks and focused diagnostic questions where the design calls for them.

| Research set | Balanced core | Additional questions |
|---|---:|---|
| *Daddy-Long-Legs* · V6 | 12 frameworks × 25 = 300 | No companion or diagnostic set |
| *The Diary of a Nobody* · V2 | 12 frameworks × 25 = 300 | 90 additional main questions, 228 fact checks and 475 diagnostic variants |

The 90 additional questions target underrepresented reasoning tasks. They follow the available evidence, so use the core for equal-sized framework comparisons. The two sets contain **690 distinct main questions**. Testing one at three lengths produces three observations of the same question. For the letter dataset, the target ranges are 1,000–2,000, 4,000–8,000 and 12,000–16,000 tokens. The tiny [example windows](examples/windows.jsonl) illustrate the nesting only.

## What can change when text becomes memory?

A **framework** identifies the distinction at risk in the source. Each row gives a synthetic example.

| ID | Framework | Distinction to preserve |
|---|---|---|
| F01 | Statement | “I prefer tea” states a preference. |
| F02 | Negation | “I skipped lunch” leaves breakfast open. |
| F03 | Speculation | “The letter may have arrived” expresses uncertainty. |
| F04 | Other person | “Jo is ill” describes Jo’s health. |
| F05 | Reported speech | “Jo says the train is late” attributes the report to Jo. |
| F06 | Past | “I lived there in May” leaves my current address open. |
| F07 | Future | Planning to post a letter leaves delivery and posting unconfirmed. |
| F08 | Hypothetical | “If I moved to Rome” places the move inside a condition. |
| F09 | Question | “Did Jo resign?” leaves the resignation open. |
| F10 | Wish or worry | “I fear we lost the key” establishes a worry. |
| F11 | Presupposition | “I went back to Rome” implies a previous visit. |
| F12 | Self-correction | “Tuesday, sorry, Wednesday” makes Wednesday the current answer. The task does not require a history of revisions. |

**Answer labels** apply to the exact claim being asked about. Use `yes` for support, `no` for contradiction, `possibly` for an explicitly entertained but unconfirmed possibility and `unknown` when the text leaves the question unresolved. “It may have arrived” supports `possibly` for arrival and `yes` for whether the speaker raised that possibility. Silence about arrival supports `unknown`. A missing model response is recorded separately.

## Which operation does a question require?

A main question may have multiple **ability labels**. They describe the work needed once the evidence is available.

| Operation group | Labels |
|---|---|
| Interpreting a claim | `REF` identity and reference · `VIEW` source and perspective · `COMMIT` factual status and scope |
| Connecting events | `TIME` temporal relations · `STATE` updates · `SPACE` spatial relations · `CAUSE` causes and purposes |
| Deriving an answer | `RULE` logical inference · `CALC` arithmetic · `COMP` comparison |

`DIRECT` marks a direct lookup on its own. `OTHER` retains unclassified cases. Tags describe the question and are hidden from the writer and reader. Multi-label counts overlap.

The second [main question](examples/questions.jsonl) asks whether spending on notebooks exceeded £5. A wrong main answer triggers two [diagnostic variants](examples/diagnostics.jsonl) using short evidence.

| Variant | Information given | Question |
|---|---|---|
| `CALC` | Two notebooks at £3 each | Did they cost £6 in total? |
| `COMP` | The bill was £6 | Was it greater than £5? |

Repeated errors across lengths or reading conditions share one answer per reader and variant. Passing the first and failing the second points to a comparison error on that probe. It cannot establish the cause of the original mistake. The original memory might also have omitted the price.

## How we compare reading conditions

The writer sees one window without test questions. A reader then answers one question per independent call using either the original text, free-form memory or eight-field memory. Compare the same question at the same length. A correct answer on the original followed by a wrong answer on memory flags a case to inspect. Check the stored memory before attributing the failure to writing.

### Scoring the synthetic example

System A answers `unknown` to both letter questions under free-form memory at all three lengths. It gets the notebook question right each time.

| Rule | Correct | Accuracy |
|---|---:|---:|
| `main` scores the two main questions at three lengths | 6/6 | 100% |
| `check_unknown` also requires linked facts for gold `unknown` questions | 3/6 | 50% |

The companion changes whether the main question passes. It adds no extra cases to the denominator. These numbers describe fictional predictions only.

## Run locally

Use Python 3.11 and the standard library. Run these commands from the directory containing this README.

```sh
python -m evaluation
python -m unittest discover -s tests -v
```

The first command writes 10 CSV files to `results/`. The second runs seven tests. No installation, credentials or network connection are needed.

**Try changing one answer.** Copy the entire `examples/` directory to `trial/`. In `trial/predictions.csv`, change the row `A,plain,SUN-Q1-C1,S,ok,unknown` to `A,plain,SUN-Q1-C1,S,ok,yes`. Run the command below. The checked score becomes 4/6 while the main score stays 6/6.

```sh
python -m evaluation --input trial --output trial-results
```

## Use saved predictions

```sh
python -m evaluation --input examples --output results
```

Copy the complete `examples/` directory to use your own data. Point `--input` at the copy and choose a separate output directory. Keep the filenames and column order.

| Input | Content |
|---|---|
| [systems.json](examples/systems.json) | System IDs and their reader IDs |
| [windows.jsonl](examples/windows.jsonl) | Ordered entries for each source window |
| [questions.jsonl](examples/questions.jsonl) and [companions.jsonl](examples/companions.jsonl) | Main questions and linked fact checks, with gold answers and evidence present at all three lengths |
| [predictions.csv](examples/predictions.csv) | One row per system, reading condition, question (including companions) and tier. The demo has 54 rows. |
| [diagnostics.jsonl](examples/diagnostics.jsonl) and [probes.csv](examples/probes.csv) | One variant per main question and label, with one prediction per triggered reader and variant |

For a valid response use `ok` and one of `yes`, `no`, `possibly` or `unknown`. Keep missing rows in the grid with status `skipped`, `blocked` or `pending` and an empty answer. If the set of wrong main answers changes, update the triggered probes. To disable probes, keep an empty `diagnostics.jsonl` and only the header in `probes.csv`.

## Read the outputs

| CSV files | What to look for |
|---|---|
| `overview`, `scores` | Overall scores and breakdowns. `available` uses valid observations in each condition. `paired` requires complete data for the rule across all systems and conditions at that tier. `balanced` requires completeness across all three tiers. |
| `answers`, `errors`, `fact_checks` | Individual responses, wrong answers and failed or missing companion checks |
| `label_errors`, `frame_label` | Errors by ability and performance by framework × ability |
| `diagnosis`, `variant_answers`, `variant_scores` | Probe outcomes, individual answers and per-reader summaries |

For memory conditions, `loss_pct` is the percentage of matched cases that fail with memory **among those that passed with the original text**. A blank percentage means the denominator is zero.
