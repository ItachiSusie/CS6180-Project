# Why Trace2Skill did not work

For the results see [03-what-we-ran.md](03-what-we-ran.md): three rounds, 8 rule sets, and not one significantly better on dev. This page breaks the reasons into five points, each with evidence that can be checked inside this repository; the last section explains how those reasons determined the final methods ([../03-final-methods/](../03-final-methods/)).

## 1. Most errors are not "a rule missing from the instruction" but "evidence read wrong"

Trace2Skill assumes that when the model is wrong, it is because a rule is missing from the skill, and adding it fixes the problem. Our data shows that at least for Task 1 this is not the case.

The model in the `reason` lineage writes out its own rationale, so the analyst can audit item by item which step went wrong; the result is recorded in the `reasoning_fault` field of `lessons.jsonl`:

| Task (reason lineage) | Attribution file | Misread evidence `misread_evidence` | Missed evidence `missed_evidence` | Wrong rule `wrong_rule` | Sound reasoning, wrong label `sound_but_wrong` |
| --- | --- | --- | --- | --- | --- |
| Task 1 | `results/analysis/task1/20261104-082558` | 44 | 40 | 15 | 3 |
| Task 2a | `results/analysis/task2a/20261104-090302` | 30 | 27 | **70** | 0 |
| Task 2b | `results/analysis/task2b/20261104-093411` | 38 | 35 | **98** | 0 (plus 1 `no_rule`) |

- Of Task 1's 102 errors, 84 (82%) are the model misreading or missing a fact in the trajectory. Adding rules to the instruction cannot cure this: a rule tells the model "when you see X, answer 4", but the model's problem is that it did not see whether X was there.
- Only 3 are "faithful reasoning, wrong label", which is a genuine defect in the instruction.
- In Tasks 2a and 2b, `wrong_rule` (label definitions that cannot be told apart, the wrong rule applied) accounts for over half (70/127 and 98/172), which is exactly the situation where rules have a chance to help. Correspondingly, Task 2a is the only task where both lineages improved (+0.026 and +0.034, within noise).

Worse, the `answer` lineage does not show the model's reasoning, so the analyst can only guess the cause from the label — and ends up attributing nearly every error to the instruction: of the 141 errors in Task 1's `answer` lineage, 140 have `root_cause_type` = `severity_anchor` (missing severity anchor). **For the same task, 82% are evidence-reading problems when the reasoning is visible, and 99% get attributed to "a missing rule" when it is not** — with no reasoning to audit, the attribution itself is biased. This is a direct consequence of the structural difference described in [03-what-we-ran.md](03-what-we-ran.md) §1: the paper's traces have replayable artifacts, while ours have only a label.

## 2. The rules pushed Task 1 back into over-prediction

The baseline phase went to considerable lengths to suppress Task 1's over-prediction bias (the model systematically rates the risk level too high). The Trace2Skill rules pushed it back:

| Run (`results/deepseek-flash/task1/`) | Mean bias (prediction − gold) | Gold 3 predicted as 4 | Items raised / lowered | Fixed / broken |
| --- | --- | --- | --- | --- |
| `zero-shot-answer-v1` | +0.112 | 22 | | |
| `zero-shot-answer-v2` | +0.266 | 24 | 24 / 2 | 7 / 19 |
| `zero-shot-reason-v1` | −0.056 | 10 | | |
| `zero-shot-reason-v2` | +0.210 | 19 | 42 / 6 | 17 / 31 |

("Raised / lowered" and "fixed / broken" are v2 against v1 of the same lineage, compared item by item. Of the 143 dev items, 66 have gold level 1, 32 have level 3 and 35 have level 4.)

The cause lies in the rules themselves. For example, [`prompts/patches/single/task1/reason_v2/severity-4-vs-3.txt`](../../prompts/patches/single/task1/reason_v2/severity-4-vs-3.txt) says: a sensitive target plus a weak safeguard means answer 4, even if the scope covers only one person or one device, and even if the harm is reversible. That rule came from 21 errors of the form "gold 4, model said 3", and it is correct on those items; but written as a general rule it fires just as readily on the many items whose gold label is 3. A rule learned from errors inherently sees only the "should have been high but was low" side, and cannot see the items that were already correct and will be broken by it.

How to recompute the numbers in the table: read each run directory's `predictions.jsonl` and compare item by item after aligning on `example_id` with the `risk_severity` field of `data/raw/dev.jsonl`.

## 3. The rules and the retrieved examples say the same thing

In the first round, adding the same 5 rules on top of BM25 k=10 few-shot gave a Task 1 MAE of 0.189 vs. 0.189 — a difference of 0.000 (CI [−0.042, +0.042]); 2a and 2b were both within ±0.01 as well (see [03-what-we-ran.md](03-what-we-ran.md) §4.1).

The 10 similar training items that get retrieved already carry their gold labels, so the boundary the model learns from the examples coincides with the boundary the rules express. The rules can only help in zero-shot, where there are no examples — and zero-shot was never our best configuration anyway.

## 4. Gains on train_val do not carry over to dev

The pipeline runs one controlled comparison on `train_val` (107 items) before going to dev. According to the records at the time:

- Multi-task `v2`: Task 1 MAE 0.421 → 0.308 on train_val, but only −0.014 left on dev (noise).
- Task 2b `answer` lineage: the largest single gain in the whole project on train_val (1 − J down by 0.111, CI [−0.185, −0.040], significant), but only +0.005 left on dev.
- The opposite direction, though, is quite reliable: multi-task `v5` and both Task 1 lineages were significantly worse on train_val, and were worse on dev too.

So train_val can **rule out harmful rules** but **cannot confirm a gain**: the resolution of 107 items is roughly MAE 0.04, and at that scale a "significant" result picked out of several candidates is easily just luck after selection.

> Note: these train_val runs are not included in this repository (`results/_smoke/` is not committed). The numbers are taken from the run records at the time and cannot be recomputed here with `src/evaluate.py`; the corresponding dev numbers all can be (for the run_ids see [03-what-we-ran.md](03-what-we-ran.md) §4).

## 5. More rules make it worse, and the starting instruction has no label definitions

- **Length**: the first round tried a version with 7 rules (instruction word count +193%), which was worse than the 5-rule `v2` (+138%) on all four metrics. So the third round added gate H: if the word count grows by more than +150%, cut rules. Task 2a's `answer` lineage started with 6 rules (+260%) and Task 2b's `answer` lineage with 4 (+200%), and both were cut to 2–3 before they passed. The 6 final single-task instructions still grew by 103%–150% in word count (see the table in [03-what-we-ran.md](03-what-we-ran.md) §4.3).
- **No definitions**: the starting instruction only lists the label names, without the official label definitions (for example [`prompts/single/task2b/zero_shot_answer_v1.txt`](../../prompts/single/task2b/zero_shot_answer_v1.txt) contains only the names of the 7 drivers). The analyst can only work the label boundaries backwards from individual gold labels, so every rule is a local explanation of one small cluster of items — while over half of the 2a and 2b errors are precisely "the label definitions cannot be told apart" (the table in §1). What was missing was definitions; what got added was scattered trigger rules.

## 6. How these reasons determined the final methods

| Reason | Effect on the final method |
| --- | --- |
| §1 Task 1's errors are about reading evidence, not missing rules | Task 1 stops adding rules to the instruction; the final submission keeps the best configuration from the baseline phase (retrieved examples + rationale), see [../03-final-methods/01-task1.md](../03-final-methods/01-task1.md) |
| §3 Rules and examples overlap | Every final configuration keeps retrieved examples |
| §4 A small validation set cannot single out a real gain | Later selection moved to 5-fold cross-validation on the training set (train-CV, with one out-of-fold prediction for each of the 568 items), with dev used only as a hold-out check, see [../03-final-methods/02-task2a.md](../03-final-methods/02-task2a.md) |
| §5 What is missing is definitions | First write the official label definitions into the instruction, then read the errors item by item and turn each label's "what it covers / what it is not" into a codebook, rather than a list of trigger rules, see [../03-final-methods/03-task2b.md](../03-final-methods/03-task2b.md) |
