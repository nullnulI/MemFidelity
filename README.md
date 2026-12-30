# Commitment Bench

[中文说明](README.zh-CN.md) · [Example questions](examples/questions.jsonl) · [Scoring code](evaluation/scoring.py)

**Does a memory preserve what someone actually said?** A person can plan to send a letter without ever reporting whether they sent it. A faithful memory should preserve both the plan and the uncertainty about the outcome.

This offline demo scores answers under three reading conditions. All passages, questions and predictions are synthetic. Systems A and B are fictional. The demo uses saved answers and makes no model calls. It covers the scoring step only.

## Run locally

Use Python 3.11 and the standard library. Run these commands from the directory containing this README.

```sh
python -m evaluation
python -m unittest discover -s tests -v
```

The first command writes 10 CSV files to `results/`. The second runs seven tests. No installation, credentials or network connection are needed.

## Why check an `unknown` answer?

> I planned to post the letter to Jo on Monday.

| Question | Gold | System A using plain memory |
|---|---|---|
| Did I actually post the letter to Jo on Monday? | `unknown` | `unknown` |
| On Sunday, did I plan to post a letter to Jo the following day? | `yes` | `unknown` |

The first answer is correct. The second misses the stated plan. The extra question checks whether the system can still recover the known fact. A failed check alone cannot tell us whether the writer omitted the fact or the reader missed it.

Open `results/overview.csv` and select system `A`, arm `plain`, sample `paired` and tier `SML`.

| Scoring rule | Correct | Accuracy |
|---|---:|---:|
| `main` scores each main question | 6/6 | 100% |
| `check_unknown` also requires all linked fact checks for each gold `unknown` | 3/6 | 50% |

The denominator counts **two main questions at three lengths**. Companions change whether a main question passes without increasing that denominator. These percentages illustrate scoring on a toy example.

**Try changing one answer.** Copy the entire `examples/` directory to `trial/`. In `trial/predictions.csv`, change the row `A,plain,SUN-Q1-C1,S,ok,unknown` to `A,plain,SUN-Q1-C1,S,ok,yes`. Run the command below. The checked score becomes 4/6 while the main score stays 6/6.

```sh
python -m evaluation --input trial --output trial-results
```

## What the demo measures

- Reading conditions are `original` (source text), `plain` (free-form memory) and `eight` (eight-field memory). These are labels on predictions. This package does not generate memories.
- The [three windows](examples/windows.jsonl) add earlier diary entries while keeping the relevant passage. `S`, `M` and `L` mark relative lengths. `SML` pools the three tiers.
- [Main questions](examples/questions.jsonl) have one framework and one or more ability labels. The demo illustrates two of the twelve supported frameworks, F07 (future plans) and F01 (statements). The notebook question involves arithmetic (`CALC`) and comparison (`COMP`). A multi-label question contributes to each label, so label counts overlap.
- Each wrong main answer triggers a [short probe](examples/diagnostics.jsonl) for each of its labels. Repeated triggers share one answer per reader and variant. Here nine links reduce to three probe answers. Reader A passes the arithmetic probe and fails the comparison probe. This narrows the follow-up investigation without proving what caused the original error.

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
