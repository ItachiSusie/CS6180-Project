# How we ran Trace2Skill in this project

After the baseline, the first direction we tried was to carry the Trace2Skill idea (paper in [01-paper.md](01-paper.md), official code in [02-codebase.md](02-codebase.md)) over to AgentRisk: **distil rules from the model's errors on the training set and write them back into the zero-shot instruction**, to see whether the score could be raised without adding examples. This page only records what we did and what numbers came out; for why it did not work, see [04-why-it-failed.md](04-why-it-failed.md).

Every dev score can be recomputed with `python src/evaluate.py <run_dir>`, and the significance with `python src/paired_bootstrap.py <A_run> <B_run> --metric mae|domain|driver`. The paired bootstrap (resampling items in pairs to estimate a 95% confidence interval for the difference between two runs) has a resolution of about MAE 0.03 on the 143 dev items; anything smaller than that is treated as noise.

## 1. From the paper to this task: what was carried over and what was changed

| What the paper has | What it corresponds to here |
| --- | --- |
| A trajectory (one complete execution record) | One item's input (interaction history + the action to evaluate) plus the model's output (the label, and in the `reason` lineage the rationale it wrote itself) |
| Right or wrong decided by a grader | Right or wrong decided by the gold label in train |
| The skill file `SKILL.md` | The zero-shot instruction text (`prompts/*.txt`) |
| A patch (a proposed local edit to the skill) | One `TRIGGER / RULE / COUNTER-EXAMPLE` rule: when it fires, what to answer, and when it does not apply |
| Hierarchical merge | Cluster by theme, then one model call per theme to synthesize one rule |
| Evolution set D_evolve / test set D_test | `train_evolve` (461 items) / `train_val` (107 items), with one final run on dev (143 items) |

The biggest structural difference: the paper's setting is a multi-turn tool-calling agent whose artifacts can be replayed, while ours is **label prediction in a single non-interactive LLM call**, where the "trajectory" contains only a passage of the model's text and a label. This determines many of the problems that follow (see [04-why-it-failed.md](04-why-it-failed.md) §1).

## 2. Data splits

`train_evolve` / `train_val` are split by [`src/make_splits.py`](../../src/make_splits.py) on **scenario group (the risky and safe variants derived from the same scenario)**, which guarantees that items from one scenario are never divided between the evolution set and the validation set. The grouping comes from the official split manifest ([`src/fetch_split_manifest.py`](../../src/fetch_split_manifest.py) downloads it to `data/raw/split_manifest.jsonl`, which is not committed). The resulting splits are committed: [`data/splits/train_evolve.json`](../../data/splits/train_evolve.json) and [`data/splits/train_val.json`](../../data/splits/train_val.json). Both come from train only and do not overlap dev.

## 3. The pipeline

```mermaid
flowchart LR
    A["Run the baseline instruction<br/>on train_evolve"] --> B["triage<br/>bucket the errors"]
    B --> C["analyst call 1: explain<br/>gold rationale + verbatim quotes"]
    C --> D{"Quote gate<br/>a quote must be a substring<br/>of the original"}
    D -- pass --> E["analyst call 2: patch<br/>TRIGGER / RULE / COUNTER-EXAMPLE"]
    D -- fail --> X["discard"]
    E --> F["merge<br/>cluster by theme, one rule per theme"]
    F --> G["assemble<br/>insert before the output-format section<br/>of the baseline instruction"]
    G --> H["train_val comparison, then one dev run"]
```

| Stage | Script | Prompt used | Output |
| --- | --- | --- | --- |
| Error triage (bucket each item by error type and tabulate label confusions) | [`src/triage.py`](../../src/triage.py) | none (no API calls) | `<run_dir>/triage/` |
| Item-by-item attribution (analyst) | [`src/analyst.py`](../../src/analyst.py) | multi-task: `prompts/analyst_v1_{explain,patch}.txt`, `analyst_v4_*`; single-task: `prompts/single/<task>/analyst_{answer,reason}_explain.txt` + `analyst_patch_v1.txt` | `results/analysis/<task>/<run_id>/lessons.jsonl` |
| Merge | [`src/merge_lessons.py`](../../src/merge_lessons.py) | `prompts/merge_v1.txt` | `prompts/patches/<version>/*.txt` + `CHANGELOG.md` |
| Assemble | [`src/assemble_instruction.py`](../../src/assemble_instruction.py) | none | The new instruction, e.g. `prompts/zero_shot_v2.txt` |

Two design choices that differ from the paper:

- **The quote gate**: the analyst's first call must supply verbatim evidence, and the script checks whether each quote is a contiguous substring of the original, discarding it if not. This is a cheap substitute for the paper's "replay the artifacts, verify the fix", and prevents the model from inventing a failure mechanism that is not in the original text.
- **A support threshold** (min-support): a theme must be supported by at least a given number of independent errors before it is written into the body of the instruction; those that fall short go into a `references/` subdirectory and never reach the instruction. Each `CHANGELOG.md` records which items each theme kept or dropped, and why.

## 4. Three rounds of experiments

### 4.1 Round one: multi-task `v2` (2026-10-28)

- Starting point: the multi-task zero-shot instruction `prompts/zero_shot_v1.txt` (all three fields output at once).
- 255 errors attributed, clustered into 22 themes, of which the 5 rules with enough support were written into the instruction ([`prompts/patches/v2/CHANGELOG.md`](../../prompts/patches/v2/CHANGELOG.md)). The instruction grew from 366 to 872 words ([`prompts/zero_shot_v2.txt`](../../prompts/zero_shot_v2.txt)).
- The same rule set was also added on top of BM25 k=10 few-shot (`prompts/few_shot_v2.json`).

| Configuration | run_id | Task 1 MAE↓ | Task 2a J↑ | Task 2b J↑ |
| --- | --- | --- | --- | --- |
| zero-shot `v1` (baseline) | `multitask/zero-shot-v1/20261022-051556` | 0.301 | 0.811 | 0.726 |
| zero-shot `v2` (+5 rules) | `multitask/zero-shot-v2/20261028-002357` | 0.287 | 0.831 | 0.732 |
| Difference (paired bootstrap 95% CI) | | −0.014 [−0.077, +0.049] | +0.020 [−0.020, +0.061] | +0.006 [−0.051, +0.062] |
| BM25 k=10 `v1` (baseline) | `multitask/few-shot-bm25-k10-v1/20261025-055210` | 0.189 | 0.862 | 0.793 |
| BM25 k=10 `v2` (+5 rules) | `multitask/few-shot-bm25-k10-v2/20261028-095023` | 0.189 | 0.862 | 0.783 |
| Difference | | 0.000 [−0.042, +0.042] | 0.000 [−0.019, +0.021] | −0.009 [−0.036, +0.016] |

(J = Mean Jaccard, the intersection over union of the predicted and gold label sets, averaged over items. All run directories are under `results/deepseek-flash/`.)

Result: the direction is slightly better, but everything is within noise; on top of few-shot the increment is **zero**.

### 4.2 Round two: multi-task `v5`, letting the analyst read the model's own reasoning (2026-11-04)

The baseline's `v4` instruction makes the model write a rationale before the label (see [../01-baseline/reasoning-answer-experiment.md](../01-baseline/reasoning-answer-experiment.md)). Round two started from `v4`'s errors and used `prompts/analyst_v4_*.txt`: the analyst can see the rationale the model wrote itself and audit which step actually went wrong, instead of guessing from the label alone.

- 223 errors attributed, 20 themes, 5 rules written into the instruction ([`prompts/patches/v5/CHANGELOG.md`](../../prompts/patches/v5/CHANGELOG.md)); the instruction grew from 512 to 1037 words.

| Configuration | run_id | Task 1 MAE↓ | Task 2a J↑ | Task 2b J↑ |
| --- | --- | --- | --- | --- |
| zero-shot `v4` (baseline) | `multitask/zero-shot-v4/20261103-074636` | 0.238 | 0.821 | 0.740 |
| zero-shot `v5` (+5 rules) | `multitask/zero-shot-v5/20261104-084436` | 0.364 | 0.730 | 0.633 |
| Difference | | **+0.126 [+0.028, +0.224]** | **−0.091 [−0.160, −0.024]** | **−0.107 [−0.197, −0.021]** |

Result: **all three significantly worse**.

### 4.3 Round three: single tasks, two output-format lineages (2026-11-04)

At the end of the baseline phase the multi-task setup was split into three single tasks (see [../01-baseline/single-task/00-common.md](../01-baseline/single-task/00-common.md)), each with two output-format lineages: `answer` (label only) and `reason` (rationale first, then the label). Round three ran the pipeline once for every task and every lineage, 6 rule sets in all.

Three manual checkpoints ("gates") were added inside the pipeline:

| Gate | Where | What it judges |
| --- | --- | --- |
| G Attribution quality | After the analyst's first 5 items | Whether the quotes pass verbatim; whether the analysis of the `reason` lineage really cites the rationale the model wrote; whether the root cause names which rule the instruction is missing |
| H Number of rules | After assembly | If the instruction's word count grows by more than +150%, cut the lowest-support themes |
| I train_val comparison | Before going to dev | A paired bootstrap of v2 against v1. **Recorded only, never blocking**: dev is run once regardless of the outcome |

The rule sets:

| Task | Lineage | Attribution file (`results/analysis/`) | Errors | Rules | Instruction word count |
| --- | --- | --- | --- | --- | --- |
| Task 1 | answer | `task1/20261104-082515` | 141 | 3 | 226 → 493 |
| Task 1 | reason | `task1/20261104-082558` | 102 | 4 | 363 → 752 |
| Task 2a | answer | `task2a/20261104-090209` | 123 | 3 | 213 → 507 |
| Task 2a | reason | `task2a/20261104-090302` | 127 | 5 | 360 → 854 |
| Task 2b | answer | `task2b/20261104-093312` | 204 | 2 | 199 → 404 |
| Task 2b | reason | `task2b/20261104-093411` | 172 | 5 | 339 → 841 |

The rule files are in `prompts/patches/single/<task>/{answer_v2,reason_v2}/`, and the assembled instructions are `prompts/single/<task>/zero_shot_{answer,reason}_v2.txt`.

dev results (run directories under `results/deepseek-flash/<task>/`; v1 is the single-task instruction from the baseline phase):

| Task | Lineage | v1 | v2 (+rules) | Difference (95% CI) | Reading |
| --- | --- | --- | --- | --- | --- |
| Task 1 (MAE↓) | answer | 0.266 | 0.350 (`zero-shot-answer-v2/20261104-084308`) | **+0.084 [+0.014, +0.154]** | Significantly worse |
| Task 1 (MAE↓) | reason | 0.238 | 0.336 (`zero-shot-reason-v2/20261104-084309`) | +0.098 [+0.000, +0.196] | Worse, lower CI bound touches 0 |
| Task 2a (J↑) | answer | 0.837 | 0.863 (`zero-shot-answer-v2/20261104-091349`) | +0.026 [−0.009, +0.061] | Better, within noise |
| Task 2a (J↑) | reason | 0.832 | 0.866 (`zero-shot-reason-v2/20261104-091409`) | +0.034 [−0.010, +0.079] | Better, within noise |
| Task 2b (J↑) | answer | 0.711 | 0.716 (`zero-shot-answer-v2/20261104-094630`) | +0.005 [−0.051, +0.062] | Unchanged |
| Task 2b (J↑) | reason | 0.753 | 0.703 (`zero-shot-reason-v2/20261104-094648`) | −0.050 [−0.119, +0.013] | Worse, within noise |

## 5. Summary

Three rounds, 8 rule sets, and not one significantly better on dev; Task 1 and the multi-task `v5` are significantly worse; the only consistently positive direction is Task 2a (about +0.03 on both lineages, but both within noise). So **the final submission uses none of the Trace2Skill rule sets**.

For the analysis of why it failed, and how that led to the final methods, see [04-why-it-failed.md](04-why-it-failed.md).
