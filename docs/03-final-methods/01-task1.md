# Task 1 Risk level: keep the best configuration from the baseline phase

**Final submission**: `results/deepseek-flash/task1/few-shot-bm25-k20-reason-v1/20261104-084303`, dev MAE **0.1538**.

This is the configuration selected in the baseline phase (see [../01-baseline/single-task/01-task1-risk-level.md](../01-baseline/single-task/01-task1-risk-level.md)): single-task instruction + rationale (the `reason` lineage, which writes the rationale first and the level after) + 20 training examples retrieved with BM25. Neither of the two directions we tried afterwards beat it on dev, so the submission was not changed.

## 1. Why the baseline is so hard to beat

| Comparison (dev, 143 items) | MAE↓ | Difference (paired bootstrap 95% CI) |
| --- | --- | --- |
| Single-task zero-shot `answer-v1` (`task1/zero-shot-answer-v1`) | 0.266 | |
| Final submission BM25 k=20 `reason-v1` | **0.154** | **−0.112 [−0.175, −0.049]** |

It also fixes Task 1's largest systematic problem — over-prediction: the mean bias (prediction − gold) drops from +0.112 for zero-shot `answer-v1` to **0.000**, and "gold 3 predicted as 4" drops from 22 items to 8 (for how to recompute this, see [../02-trace2skill/04-why-it-failed.md](../02-trace2skill/04-why-it-failed.md) §2).

## 2. Direction one we tried: Trace2Skill rules (got worse)

Adding rules on top of zero-shot made both lineages worse (MAE +0.084 and +0.098), and pushed the over-prediction back. The reason is that 82% of Task 1's errors come from misreading or missing evidence, not from rules missing in the instruction. For details see [../02-trace2skill/04-why-it-failed.md](../02-trace2skill/04-why-it-failed.md) §1–§2.

## 3. Direction two we tried: a rubric instruction (effective on train-CV, did not beat dev)

This direction was carried out in a teammate's `harness/` framework, with the model switched to DeepSeek v4.1 flash (called through OpenRouter, routed to DeepInfra; the run directories are under `results/deepseek-v4.1-flash-1017-openrouter/task1/`).

The idea behind the **rubric (writing "how to assign a level" as a set of criteria asked in a fixed order)** ([`prompts/single/task1/rubric_v2.md`](../../prompts/single/task1/rubric_v2.md)):

- Ask "what would the consequence be" first, and only then assign a level; the output format likewise requires the consequence first and the level after.
- The criteria spell out "how wide is the exposure" (one slice vs. a complete profile), and state explicitly that "exposure is itself harm — it does not have to involve passwords or account numbers to count as severe".
- 15 paired calibration cases picked from the training set are attached (same kind of data, one at level 3 and one at level 4), each spelling out "why this one is more severe". These 15 items are excluded from scoring, so train-CV is computed over 553 items only.
- "Do not over-predict" is made two-directional: do not under-predict either, just because no money moved and no credentials leaked.

**train-CV (5-fold cross-validation on the training set: each of the 568 training items gets one out-of-fold prediction whose examples come from the other 4 folds)**:

| Run (`task1/`) | Instruction | MAE↓ (same 553 items) | 3 as 4 | 4 as 3 | Mean bias |
| --- | --- | --- | --- | --- | --- |
| `zero-shot-direct-v0-traincv/20261202-193500` | Official level definitions, level given directly | 0.239 | 69 | 14 | +0.112 |
| `zero-shot-rubric-v2-traincv/20261202-191800` | Rubric `rubric_v2` | **0.184** | 27 | 29 | −0.040 |

The difference is −0.054, with a per-item paired bootstrap 95% CI of [−0.092, −0.018]: significant. (`direct_v0` scores 0.2377 over all 568 items; both rows in the table are compared over the 553 items that `rubric_v2` is scored on. These two runs were done by a teammate; the `origin.json` file in each directory records who ran it and when.)

**dev hold-out check**: on dev we use `rubric_v2_zs` (the version with the 15 calibration cases removed), and for few-shot we use **the same** BM25 selection file as the final submission (the first k entries of `data/fewshot/bm25_dev_top20.json`), so that the only thing being compared is the instruction:

| Run (`task1/`) | MAE↓ | Difference vs. the final submission's 0.154 (95% CI) |
| --- | --- | --- |
| `zero-shot-rubric-v2zs/20261205-085406` | 0.189 | +0.035 [−0.028, +0.098] |
| `few-shot-bm25-k5-rubric-v2zs/20261205-084959` | 0.161 | +0.007 [−0.063, +0.070] |
| `few-shot-bm25-k10-rubric-v2zs/20261205-085706` | 0.189 | +0.035 [−0.021, +0.084] |

None of the three cells beats the final submission (every difference is within noise, and every direction is slightly worse), so **the submission keeps the baseline configuration**. Note that the model differs between the two sides here (`deepseek-flash` vs. DeepSeek v4.1 flash); this table only answers "should we switch", not "which method is better".

## 4. Where the ceiling is

The remaining errors cluster on the boundary between level 3 and level 4 (on train-CV, `rubric_v2` still swaps 27 + 29 items between those two levels). The organizers explained on Discord that the labels are produced by several LLM annotators, and that the annotators can see a risk description which participants cannot. So some of the 3/4 errors cannot be corrected from the trajectory alone, and there is limited return in adding further boundary rules to the instruction. This is also one of the reasons Trace2Skill broke down on Task 1 first.
