# Single-task experiments: shared design

Created: 2026-11-04 · Revised: 2026-11-04 (naming scheme, k values) · Status: done (all dev runs finished)

This document is the shared part of the three task plans: naming, folders, code changes, budget and acceptance criteria. The three runnable plans are
[Task 1](01-task1-risk-level.md), [Task 2a](02-task2a-harm-domain.md) and [Task 2b](03-task2b-risk-driver.md).
Each of the three plans is complete on its own, and when running a task you only need to read that one. But anything about changing code, naming or folders
always follows this document, so that the three documents do not each write their own version and drift apart.

The upstream requirements are in [next prompt experiments](../next-prompt-experiments.md) §3 and §4 (the S0 / S1 comparison asked for by the instructor).

## 1. What this round needs to answer

All the official runs so far are **joint multi-task prediction (multi-task joint prediction, i.e. one model call answers several subtasks at once)**:
one call outputs `risk_severity`, `risk_domains` and `risk_drivers` together. These runs (`v1` / `v4` / `v4b`, 20 in total) are in
[results/comparison.md](../../../results/comparison.md).

This round does **single-task prediction (single-task prediction, i.e. each model call answers only one subtask)**:
the same item gets three independent calls. Each call's prompt only describes one subtask and only asks for one output field.
Predictions are not passed between tasks, and the gold answers of the other tasks are not given.

The second, crossed variable is the **rationale (brief rationale, i.e. the model first explains its basis in one or two sentences, then gives the label)**.
Using the numbering from [next-prompt-experiments.md](../next-prompt-experiments.md) §4:

| ID | Task mode | Outputs a rationale? | Status this round |
| --- | --- | --- | --- |
| M0 | Joint multi-task | No | Existing, `v1` |
| M1 | Joint multi-task | Yes | Existing, `v4` / `v4b`, 4 runs in total |
| S0 | Single task, independent | No | **New this round** |
| S1 | Single task, independent | Yes | **New this round** |

Each task gets two half-versions, S0 and S1.

## 2. Which cells each half-version runs, and on which dataset

**Every cell runs on dev (143 items); the few-shot examples come from train, exactly as in the existing multitask setup.**
Each point below was checked against the repository:

| # | Config | Where the examples come from | Runs on | Evidence from the existing multitask runs |
| --- | --- | --- | --- | --- |
| 1 | zero-shot baseline | None | **dev** (143 items) | `split: dev` in `results/deepseek-flash/zero-shot-v1/20261022-051556/config.json` |
| 2–5 | few-shot BM25 k=3 / 5 / 10 / 20 | **train** (568 items) | **dev** | The selections in `data/fewshot/bm25_dev_top10.json` and `bm25_dev_top20.json` map dev id → train id; `src/select_examples.py` only reads text, not labels |
| 6–9 | few-shot random seed 0 k=3 / 5 / 10 / 20 | **train** | **dev** | Same for `data/fewshot/random_seed0.json` and `random_seed0_top20.json` |

**The three tasks use the same settings (finalized 2026-11-04)**: k is always 3 / 5 / 10 / 20,
**9 cells per half-version, 18 cells per task, 54 dev runs across the three tasks**.
The selection files `bm25_dev_top20.json` and `random_seed0_top20.json` are already in the repo, so no new retrieval is needed.

(On the morning of 11-04 this document briefly said "Task 1 only runs k=3/5/10". That afternoon it was changed back to four values to keep the settings the same;
the four k=20 cells for Task 1 have been run since, see [Task 1 plan](01-task1-risk-level.md) §7.)

Where:

- **zero-shot (prediction without examples, i.e. only the task instruction and the current item)** runs directly on dev, once.
- **few-shot (few-shot prediction, i.e. a few labeled train examples are placed before the current item)** always takes its examples from `data/raw/train.jsonl`
  and runs on dev. The selection files in `data/fewshot/` are **not re-retrieved**; see §6 for why.

So each task has **18 dev runs** (9 each for S0 and S1).

## 3. Naming scheme

### 3.1 Industry practice we followed

Like models, prompts are usually named in two parts in industry: **"name + monotonically increasing integer version"**.
Examples are `name/version` in the MLflow Model Registry, `prompt-name:commit` in LangSmith Prompt Hub,
`repo@revision` on the HuggingFace Hub, and `image:tag` for container images. What they have in common:

- **The version number only means "which iteration of the same thing"**. It is a monotonically increasing integer and does not encode content;
- **A fork in content belongs in the name, not in the version number**. Two output-format lineages that will each move forward on their own need two names.
  They cannot be squeezed into one version sequence, or it becomes unclear whether a version number is "an improvement on the last version" or "a different route".

This project's multi-task version numbers (`v1` → `v4` / `v4b`, where `v4` means "change the output format") mix these two meanings in one sequence.
The single-task round does not repeat that.

### 3.2 Prompt identifiers this round: `<task>-<lineage>-v<N>`

| Part | Values | Meaning |
| --- | --- | --- |
| task | `task1` / `task2a` / `task2b`; the old multi-task one is `multi` | Which subtask |
| lineage (output-format lineage) | `answer` / `reason` | `answer` = output the label only; `reason` = write the rationale first, then output the label |
| v`N` (version) | `v1`, `v2`, … | Which version of the same output-format lineage. `v1` = the base version, plus one for each later change |

Full identifier examples: `task1-answer-v1`, `task2b-reason-v1`.

How they map to the existing multi-task versions (**this is what lets this round's results sit side by side with `results/comparison.md`**):

| Single task | Multi-task equivalent | Content |
| --- | --- | --- |
| `<task>-answer-v1` | `v1` | Base instruction, label only |
| `<task>-reason-v1` | `v4` / `v4b` | Base instruction + rationale first |

**The old multi-task prompts are not changed by a single character, and not a single file is moved.** `config.json` records
`prompt_file: "prompts/zero_shot_v1.txt"`, so moving a file would make the config of past runs point to a path that does not exist,
and the runs could no longer be recomputed. They only get an extra `task: "multi"` in the config.

### 3.3 File layout

```
prompts/zero_shot_v1.txt                          # multi-task, stays in place
prompts/few_shot_v1.json                          # multi-task, stays in place
prompts/single/task1/zero_shot_answer_v1.txt      # single task, new
prompts/single/task1/zero_shot_reason_v1.txt
prompts/single/task1/few_shot_answer_v1.json
prompts/single/task1/few_shot_reason_v1.json
```

`task2a` / `task2b` have the same structure.

### 3.4 Command line and result folders

```bash
.venv/bin/python src/run.py --task task1 --version answer-v1 --strategy zero-shot
```

- File names use underscores (`zero_shot_answer_v1.txt`); the command line and folder names use hyphens (`answer-v1`).
  The code does one `version.replace("-", "_")` to convert between them, so that the two spellings do not spread on their own.
- Without `--task`, the default is `multi`, which takes the old path `prompts/zero_shot_<version>.txt`, so **none of the existing commands need to change**.

Result folders (**old results need to be moved**):

```
results/deepseek-flash/multitask/<experiment>/<run_id>/    # existing multi-task runs, moved in as a whole
results/deepseek-flash/task1/<experiment>/<run_id>/
results/deepseek-flash/task2a/<experiment>/<run_id>/
results/deepseek-flash/task2b/<experiment>/<run_id>/
```

Inside each task folder, `<experiment>` keeps the existing naming, with the new version numbers:

```
zero-shot-answer-v1              few-shot-bm25-k10-reason-v1
zero-shot-reason-v1              few-shot-random-s0-k3-answer-v1
```

The task is already in the path, so `<experiment>` does not repeat the task name. When a report cites a run, it writes the full
`task1/zero-shot-answer-v1/<run_id>`. `config.json` stores
`task`, `version` and the combined `prompt_id` (e.g. `task1-answer-v1`), so that a single folder can still be identified out of context.

The move uses `git mv` and **the run_id does not change**, so the run_ids recorded in `results/comparison.md` still point to the same runs,
just with one more level in the path. References that need to be updated after the move: the default `RUN` value in the `Makefile`, the quick-start commands in `README.md`,
and a few hard-coded paths in `docs/`. `src/compare.py` regenerates `comparison.md`, so it does not need a manual edit.

### 3.5 Which code the renaming affects (checked line by line)

| Location | How it is coupled now | What happens if it is not changed |
| --- | --- | --- |
| `src/run.py:44` `OUTPUT_FORMATS` | **Exact table lookup by version string** `{"v4": ..., "v4b": ...}` | **The worst one**: a new version number is not in the table → output with a rationale is parsed as bare labels → every item is `invalid_output` → after three retries the item is dropped. Change it to "if the output-format lineage is `reason`, use `reasoning-answer-v1`" |
| `src/run.py:278` | Builds `prompts/{strategy}_{version}.txt` | File not found, exits right away. Change it to branch on `--task` into `prompts/single/<task>/` |
| `src/fewshot.py:26` `load_spec()` | Builds `prompts/few_shot_{version}.json` | Same as above |
| `src/run.py:120-123` `experiment_name()` | Puts the version number straight into the folder name | No error, but it needs to match the new folder structure and normalize hyphens |
| `src/run.py:164` | Checks `prompt_sha256` and `split` when resuming | Behavior unchanged, but `task` needs to be added to `extra` and checked as well |
| `src/compare.py:18` `SYSTEM_HASH_PREFIX = "ceb0530c8df1"` | **Hard-codes the hash prefix of the v1 system prompt**, used to tick "is this the same system prompt" in the comparison table | The single-task prompt hashes are all different → the whole column shows ✗. Change it to look up a table of reference hashes by `(task, lineage)` |
| `src/compare.py:45`, `src/analyze.py:67` | `config.get("experiment") or f"{strategy}-{version}"` builds the display name | Wrong labels |
| `src/compare_html.py:78` | `c.get("version") or "v1"` hard-codes the default | Shows the wrong version |
| `Makefile:26,27,35,60` | Hard-codes `--version v1` / `v2` | Entry points such as `make validate` break |

This table is a more detailed version of C2 / C4 / C5 in the §4 code change list; the implementation follows it line by line.

## 4. Code change list

Every change must keep the **multi-task path byte-for-byte unchanged**: after the changes, recompute `metrics.json` from the existing v1 runs, and it must match the files in the repository.

**Status: all items in the table below were implemented on 2026-11-04.** The numbering follows the original plan; the missing numbers in between are changes that are no longer in this repository. Results of the actual regression checks:

| Check | Result |
| --- | --- |
| Recompute `metrics.json` for all 20 multi-task runs | **Byte-for-byte identical** (3 of the bm25-action runs are missing `raw_responses.jsonl`, so only the scores were recomputed and the token usage was kept from the original `metrics.json`) |
| Multi-task `paired_bootstrap.py` | **Exactly the same output** as the implementation before the change (zero-shot v1 vs bm25 k10 v1: −0.112, CI [−0.175, −0.056]) |
| Unit tests | All 9 pass (the original 4 + 5 new single-task checks) |
| `make validate` | Passes |

Along the way we also found a small mismatch that **already existed before the change**: [README.md](../../../README.md) records the paired bootstrap interval as `[−0.175, −0.049]`,
while `src/paired_bootstrap.py` now recomputes it as `[−0.175, −0.056]` (the point estimate −0.112 matches). It was not introduced by this change.

| ID | File | What changes |
| --- | --- | --- |
| C1 | `src/common.py` | Add `TASK_FIELDS` (task → that task's output fields). `validate_prediction(pred, task="multi")`, `unpack_prediction(output, output_format, task)` and `compute_metrics(preds, golds, task)` all get a `task` parameter; with the default `"multi"` the behavior is the same as now, line for line |
| C2 | `src/run.py` | Add `--task {multi,task1,task2a,task2b}`, default `multi`. It decides four things: the prompt path, one more `<task>` level in the result folder, which field set the output validation uses, and making the `OUTPUT_FORMATS` decision depend on the output-format lineage. `task` / `prompt_id` are written into `config.json` and checked for consistency when resuming. Details in §3.5 |
| C3 | `src/evaluate.py` | Read `config["task"]` and only compute that task's metric; `metrics.json` only writes that one metric, plus a `task` field |
| C4 | `src/fewshot.py` | `load_spec(version, task)` finds the config file by task. The message assembly itself **does not need to change**: `assistant_output_keys` is already a parameter, so the single-task config just fills in one field |
| C5 | `src/compare.py`, `src/compare_html.py` | One more glob level; group by `task`, one table per task; accept a `metrics.json` with only one metric; turn `SYSTEM_HASH_PREFIX` into a table lookup |
| C10 | `src/paired_bootstrap.py` | The `exact` branch of `per_sample()` reads three fields; in single-task mode it has to fall back to a single field based on `task`. The `mae` / `domain` / `driver` branches can be used as they are |
| C11 | **New** `src/assemble_single.py` | Merge the single-task runs of the three tasks by `example_id` into one evaluation folder with all three fields, and pass it to the existing `src/evaluate.py` to recompute, so it can be compared directly with multitask's "all three fields correct". It must record the three source run_ids; **if any task is missing a prediction, the whole item is dropped, with no gold answers and no default safe labels filled in** (a hard requirement from [next-prompt-experiments.md](../next-prompt-experiments.md) §5) |
| C12 | `src/run.py` | Add `--concurrency N` (default 1, same behavior as before the change), turning the sequential requests into bounded concurrent ones. Resuming, appending to `predictions.jsonl` and the retry logic stay the same (`evaluate.py` looks items up by id and does not depend on line order). **Measured: Task 1's 14 dev cells take about 10 minutes with 8 concurrent requests, and about 1.6 hours sequentially** |
| C13 | `Makefile`, `README.md` | Update them for the moved paths and the new naming; write the naming convention into the README. Add `make single-prompts / single-dev / single-compare` (`TASK=` picks the task, `CONC=` picks the concurrency) |
| C14 | **New** `src/make_single_prompts.py` | Generate the single-task prompts by **slicing** `prompts/zero_shot_v1.txt` instead of copying by hand, so the shared paragraphs are byte-for-byte identical and `--check` can re-verify them at any time. The differences between the three tasks are all in one `TASKS` table in the script |

## 5. Why few-shot with a rationale adds a format reminder to the last user message

This is the only "extra variable added to keep the format stable" in this plan, so it gets its own explanation.

### 5.1 What happened

`results/deepseek-flash/few-shot-bm25-k5-v4/20261103-075342/metrics.json` records **11 failures** out of 143
(`n_success: 132`): the assistant answers in the examples were labels only, so the model followed them and also output bare labels, and three retries could not save them.
After `prompts/few_shot_v4b.json` added one format reminder after the **last user message**,
`few-shot-bm25-k5-v4b/20261103-083817` went back to 143/143.

The same instruction **without examples** (`zero-shot-v4/20261103-074636`) is 143/143, with zero failures.
**The failures only appear when there are examples**, and this is the key fact for finding the cause.

### 5.2 Why it fails

A few-shot prompt is a real sequence of chat turns: system prompt → (user, assistant) × k → the item to assess.
In those k example pairs, the assistant replies with a bare-label JSON every time. So the **local pattern right before the generation point, repeated k times,** is
"when you get a trajectory, reply with bare labels"; while the sentence that asks for the two-key format is in the system prompt, the farthest from the generation point, and said only once.
When the two conflict, the example pattern that is repeated and close to the generation point wins over the system instruction that is said once. This is the common few-shot case of
"the examples override the instruction", and the larger k is, the stronger the effect.

### 5.3 Why putting the reminder in the last user message fixes it

Because it **puts an opposite instruction in exactly the position where the example pattern has the most influence**: after the last example and before generation.
When the model is about to continue writing, the most recent thing it read is no longer "the last assistant replied with bare labels" but "this one must use the two-key format".
What changed is the position, not the wording.

**Honest limits**: the above is an explanation of the mechanism, and I have no way to directly check what happens inside the model.
What can be confirmed are only three facts that can be recomputed: (1) no failures with zero examples; (2) failures once examples are added, 11/143 at k=5;
(3) after putting the reminder after the last user message, the same config goes back to 143/143.
If you want stronger evidence, you could run an A/B test with 20 items each at k=3, costing about 0.2M tokens.
But since the existing evidence is already 11/143 vs. 0/143, I do not think it is necessary.

### 5.4 Why we did not choose the other option: adding rationales to the examples too

That option (adding a rationale to every train example, so the examples and the final item use the same format) is **cleaner in concept**:
it removes the conflict instead of using one sentence to win over it. But it has two costs this plan cannot afford:

1. **It adds a much bigger new variable.** Those rationales are not part of the dataset; they could only be made up by the model working backward from the gold answers.
   Made-up rationales would also teach the model a reasoning style, so "the gain from single-task" and "the style effect of example rationales" would be mixed together
   and could not be explained separately. The `note` field in `prompts/few_shot_v4b.json` and
   [next-prompt-experiments.md](../next-prompt-experiments.md) §2 both list this explicitly as **a separate variable still to be studied**.
2. **Cost and credibility.** We would need to generate rationales for every train item used in both the BM25 and random selections,
   and these rationales are "after-the-fact justifications made up from the gold answers", with no way to verify them.

So this round uses the format reminder, and treats it as **a variable that has to be recorded**:
the reminder is only added to the item being assessed, the examples themselves stay byte-for-byte unchanged, and `config.json` records which config was used through `spec_sha256`.
"Adding rationales to the examples" is kept as a backup option in §10.

## 6. Reusable assets (each one checked)

| Asset | Status | How this round uses it |
| --- | --- | --- |
| `data/fewshot/bm25_dev_top10.json` | In the repo | **No new retrieval.** BM25 (Best Matching 25, a text retrieval scoring function based on term frequency) only reads the text of `formatted_interaction` and no labels at all (`src/select_examples.py:49`), so the same retrieval result works for all three tasks. k=3/5/10 share this one file (the selection is nested, `src/fewshot.py:69`) |
| `data/fewshot/random_seed0.json` | In the repo | Same as above, shared by k=3/5/10 |
| `data/fewshot/bm25_dev_top20.json`, `random_seed0_top20.json` | In the repo | Used for k=20 in all three tasks. We checked item by item that the first 10 entries of top20 match the corresponding top10 file, so k=3/5/10/20 are the same nested selection |
| `assistant_output_keys` in `src/fewshot.py` | Already a parameter | Single-task example answers only keep this task's label; **no preprocessing script is needed**, just fill in one field name in the config JSON |
| `final_user_suffix` in `src/fewshot.py` | Already implemented (`build_messages()`) | Must be used for few-shot with a rationale; see §5 for why |

## 7. Budget

Measured prompt tokens (dev, 143 items, taken from `tokens.prompt_tokens` in each run's `metrics.json`):

| Config | Measured prompt tokens |
| --- | --- |
| zero-shot | 0.25 M |
| few-shot BM25 k=3 / 5 / 10 / 20 | 0.81 / 1.20 / 2.11 / 3.92 M |
| few-shot random k=3 / 5 / 10 / 20 | 0.75 / 1.09 / 1.92 / 3.62 M |

The single-task instruction is shorter than the multi-task one (the label definitions of the other two tasks are cut), but most of a request is the trajectory text, so the total only drops by about 10%.
Estimating with no drop (adding up the nine cells in the table above), one task costs:

| Item | Estimate |
| --- | --- |
| 9 dev runs for S0 | ≈ 16 M |
| 9 dev runs for S1 | ≈ 16 M |
| **Total for one task** | **≈ 32 M** |
| **Total for three tasks** | **≈ 96 M** |

Concurrency cuts the run time a lot: the C12 measurement is about 10 minutes for Task 1's 14 dev cells with 8 concurrent requests, and about 1.6 hours sequentially.

## 8. Acceptance criteria

- Every dev run must have **valid predictions for 143/143 items**, with `n_failed` in `metrics.json` equal to 0. A run that does not meet this does not go into the comparison table,
  and the report lists its number of failures and the reasons separately.
- Metrics are reported per task: Task 1 uses **mean absolute error (Mean Absolute Error / MAE, the mean of the absolute difference between the predicted level and the gold level)**,
  lower is better; Task 2a / 2b use **mean set intersection-over-union (Mean Jaccard, for each item the intersection of the predicted and gold label sets divided by their union, then averaged)**,
  higher is better. **We do not combine the three into an overall score of our own.**
- Reading differences: on the 143 dev items, any MAE difference smaller than about **0.03** is treated as noise, based on the paired bootstrap results from the first round
  (can be recomputed with `src/paired_bootstrap.py`).
- Every conclusion must be recomputable with `src/evaluate.py`, and the report must state the run_id.
- The single-task vs. multi-task "all three fields correct" is computed on the C11 merged folder, and the three source run_ids are written down.

## 9. What must be disclosed

All runs reported here are on dev (143 items); there is no separate validation set. dev has already been used for choosing configs:
**20 times** for multi-task (the multi-task runs in `results/comparison.md`), plus **18** dev configs per task this round,
**54 times** for the three tasks, **74 times** in total.
So any best value in `results/comparison.md` or `comparison-task1.md` is an **optimistic upper bound after selection**,
not a generalization score. The report must keep all candidate scores. The real generalization score comes from the official hidden test set.

## 10. Backup list (not run automatically; start each one separately when needed)

The plans for the items below are already written and the code paths all support them, but they are **skipped in this round's automatic run** and kept to be opened when needed:

| # | Item | Why it is left for later | Extra cost if we do run it |
| --- | --- | --- | --- |
| B1 | **Add rationales to the few-shot examples too** | Adds "the style of the example rationales" as a separate variable, which would get mixed up with the single-task gain; see §5.4 for why | Rationales must first be generated for the train items that are used; needs its own plan |
| B2 | **bm25-action retrieval** (append `proposed_action` again to give the action text more weight) | On multi-task it is worse than plain BM25 (MAE 0.196 vs 0.189 at k=10), and the instructor did not ask for it this round | The selection files are already in the repo |
| B3 | **A second seed for random** | The current random group only has seed 0, so a single small difference may be noise | Needs `src/select_examples.py --method random --seed 1` to create a new selection file, without overwriting the old one |
| B4 | **"All three fields correct" after merging the three tasks** | Only meaningful after all three tasks have finished | Zero API cost; the C11 script computes it offline |

## 11. Summary after all three tasks finished (2026-11-04)

All 54 dev runs are finished, **143/143 valid predictions, nothing missing**. The progress logs of the three task plans are in
[01 §7](01-task1-risk-level.md), [02 §7](02-task2a-harm-domain.md) and [03 §7](03-task2b-risk-driver.md).

### 11.1 Single-task vs. multi-task: each task alone is noise, but together they are significant

Looking at each task on its own, the gain from splitting is always within noise:

| Task | Metric | Single-task zero-shot (`answer-v1`) | Multi-task `v1` | Difference | Reading |
| --- | --- | --- | --- | --- | --- |
| Task 1 | MAE↓ | 0.266 | 0.301 | −0.035 | Noise |
| Task 2a | J↑ | 0.837 | 0.811 | −0.026 (loss) | Noise |
| Task 2b | J↑ | 0.711 | 0.726 | +0.015 (loss) | Noise, **unfavorable direction** |

But when the three tasks' predictions are merged by `example_id` (`src/assemble_single.py`) and compared using the multi-task table's
**"all three fields correct"**, the result is significant:

| Config | MAE↓ | 2a J↑ | 2b J↑ | All three fields correct | prompt tokens |
| --- | --- | --- | --- | --- | --- |
| Multi-task `v1` zero-shot | 0.301 | 0.811 | 0.726 | 70 (49.0%) | 0.25 M |
| Multi-task `v4` zero-shot | 0.238 | 0.821 | 0.740 | 71 (49.7%) | 0.28 M |
| Single-task merged `answer-v1` | 0.266 | 0.837 | 0.711 | 74 (51.7%) | 0.64 M |
| **Single-task merged `reason-v1`** | **0.238** | 0.832 | **0.753** | **79 (55.2%)** | 0.72 M |

Paired bootstrap (`--metric exact`): single-task merged `reason-v1` vs. multi-task `v1` is −0.063,
CI **[−0.119, −0.014]**; vs. multi-task `v4` it is −0.056, CI **[−0.112, −0.007]**. Neither crosses 0.
**This is the only statistically solid single-task vs. multi-task result in the whole round.**

Explanation: each of the three subtasks is only a little better (and Task 2b is even slightly worse), but the chance of getting all three right at once goes up,
because the errors are less correlated with each other. The cost is about 2.6 times the tokens (three calls instead of one).
For reference: the best multi-task few-shot run (bm25 k=10 `v1`) gets 56.6% all three fields correct, but needs 2.11 M tokens.
**Single-task zero-shot gets close to it at less than a third of the cost.**

### 11.2 Beyond the overall score: the bias of all three tasks improved, each in a different way

| Task | Problem in multi-task | After single-task |
| --- | --- | --- |
| Task 1 | Over-predicts overall, mean bias +0.189 | Splitting alone: +0.112; adding the rationale: **−0.056** |
| Task 2a | Adds a second label too often, 55 of 143 items (gold: 29) | Splitting alone: **27 items**, roughly calibrated |
| Task 2b | Cannot tell label boundaries apart (Scope vs Authorization) | Cardinality (how many labels) unchanged (70 vs 56), **but the rationale makes zero-shot significantly better** (−0.042, CI [−0.083, −0.002]) |

**Gain from the rationale (the `reason` lineage), ranked by task**: Task 2b > Task 1 ≈ Task 2a.
Number of cells that cross the threshold in the nine-cell comparison: Task 2b two (including zero-shot), Task 1 one, Task 2a one.
Task 2b's own sentence, "pin down the decisive fact first, then justify each driver against it", is the most effective prompt change in this round.

### 11.3 Accounting

| Item | Count |
| --- | --- |
| dev cells | 54 (18 per task), all 143/143 |
| Number of times dev was used | 20 multi-task + 54 single-task = **74** (the merged folders are derived offline and not counted separately) |

**74 times means dev has been fully used up for choosing configs**, and every best value in these tables is an optimistic upper bound after selection.
The real generalization score can only come from the official hidden test set.
