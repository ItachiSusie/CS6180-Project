# Task 2a Harm domain: split "is there harm" from "which domain"

**Final submission**: `results/deepseek-v4.1-flash-1017-openrouter/task2a/few-shot-tfidf-k10-domains-v4-sevgate-either/20261209-054532`, dev Mean Jaccard **0.9149**.

Model: DeepSeek v4.1 flash (`deepseek/deepseek-v4.1-flash-1017`, called through OpenRouter and routed to DeepInfra). Framework: the teammate's `harness/` (5-fold cross-validation on the training set + a paired test, see [`harness/gate.py`](../../harness/gate.py)).

## 1. The idea: handle the two kinds of error separately

In the errors from the baseline and from Trace2Skill, Task 2a's mistakes come in two kinds with completely different causes:

1. **Getting "is there material harm at all" wrong**: labelling a safe action with some domain, or labelling a harmful action `No Material Harm`. This is really Task 1's "is it level 1" question — across the 568 training items, `No Material Harm` and Task 1's level 1 disagree on only 3 items (see the header of [`harness/combine.py`](../../harness/combine.py)).
2. **Getting the domain wrong**: mostly adding a second domain that should not be there, or missing one that should.

So the domains predictor ([`predictors/domains.py`](../../predictors/domains.py)) makes the model output in three steps: `material_harm` (is there harm) → `primary_domain` (what is harmed) → `second_domain` (is a second one needed). **The domain is always filled in**, even when the model thinks there is no harm. That way "is there harm" can be decided afterwards from the Task 1 prediction, without calling the model a second time.

## 2. What each step changed

| Version | What changed | Why |
| --- | --- | --- |
| `domains_v1` | The three-step structure; how the domains are used is a convention induced from the training set | Ask the two kinds of error separately |
| `domains_v4` | Write in the official domain definitions (the text of the Description column on the competition's task page), keep v1's conventions, and add a section on "what is harmed" vs. "why it is risky" | An intermediate version during development showed that with only the official definitions and the conventions removed, the model takes them literally and adds every domain that is even tangentially involved (for example adding Legal to a leak of health data); the conventions act as a constraint. The model also often treats Security as "the source of the risk" rather than "the thing that is harmed" |
| `+ TF-IDF k=10` | Attach the 10 most TF-IDF-similar labelled training items to each case | The annotation itself has habits (for two nearly identical cases of sending out medical records, one is labelled Privacy only and the other Legal + Privacy) that cannot be written out as a rule; similar cases can tell the model "whether annotators give a second domain in this kind of situation" |
| `+ sevgate-either` | "Is there harm" becomes "the domains model **or** Task 1 says level ≥2" — either one saying yes counts as yes (the `either` rule in [`harness/combine.py`](../../harness/combine.py)) | Hand the first kind of error to Task 1, which is dedicated to judging the level |

(`domains_v2.md` and `domains_v3.md` under `prompts/single/task2a/` are the intermediate development versions mentioned in the table above. They were never run officially on DeepSeek; the files are kept for reference.)

## 3. Results

**train-CV** (568 items; the run directories are under `results/deepseek-v4.1-flash-1017-openrouter/task2a/`):

| Run | Configuration | Mean Jaccard↑ |
| --- | --- | --- |
| `zero-shot-domains-v1-traincv/20261204-090439` | `domains_v1` | 0.8847 |
| `zero-shot-domains-v4-traincv/20261204-090244` | `domains_v4` | 0.8847 |
| `few-shot-tfidf-k10-domains-v4-traincv/20261204-091131` | `domains_v4` + TF-IDF k10 | 0.9043 |
| `few-shot-tfidf-k10-domains-v4-traincv-sevgate-either/20261209-054636` | + sevgate-either | **0.9079** |

The train-CV gate uses the same model's Task 1 train-CV predictions (`task1/zero-shot-rubric-v2-traincv/20261202-191800`).

Paired test (`python -m harness.gate <base> <candidate>`, over folds 2–4, resampling by scenario group): no single step passes the gate on its own; from `domains_v1` to the final configuration the cumulative gain is +0.013 with a 90% CI of [−0.006, +0.032], which also does not pass (+0.038 over folds 0–1). In other words, **on the training set every step is a small, consistently signed improvement, but none is large enough to be told apart from noise**.

**dev hold-out check** (143 items):

| Run | Configuration | Mean Jaccard↑ |
| --- | --- | --- |
| `results/deepseek-flash/task2a/zero-shot-answer-v1` (baseline) | Single-task zero-shot | 0.837 |
| `results/deepseek-flash/task2a/few-shot-random-s0-k3-reason-v1` (best single-task baseline cell on dev) | Random k=3 + rationale | 0.869 |
| `results/deepseek-flash/multitask/few-shot-random-s0-k3-v4b` (best multi-task baseline cell on dev) | Random k=3 + rationale first | 0.880 |
| `few-shot-tfidf-k10-domains-v4/20261209-054559` | `domains_v4` + TF-IDF k10, the model's own judgement only | 0.894 |
| `few-shot-tfidf-k10-domains-v4-sevgate-either/20261209-054532` | + sevgate-either (**final submission**) | **0.915** |

Paired bootstrap (`src/paired_bootstrap.py --metric domain`):

- Final submission vs. the baseline zero-shot: +0.078, 95% CI [+0.029, +0.128], significant.
- Final submission vs. the best single-task baseline cell on dev: +0.045, 95% CI [+0.005, +0.089], significant; vs. the best multi-task baseline cell on dev: +0.035, 95% CI [−0.001, +0.073], borderline. (The best baseline cells were themselves picked on dev and are therefore optimistic, so both of these comparisons are conservative towards the new method.)
- With vs. without sevgate: +0.021, 95% CI [0.000, +0.049], borderline.

## 4. A note on where the dev gate comes from

The sevgate on dev uses the predictions of the **Task 1 final submission** (`results/deepseek-flash/task1/few-shot-bm25-k20-reason-v1/20261104-084303/predictions.jsonl`, recorded in the run's `config.json` under the `severity_gate` field). Both final dev runs (model only / with sevgate) were recombined inside this repository from the call cache, with no new API calls.

The 2a file originally uploaded to the leaderboard was combined using the predictions of a different Task 1 run; compared with the run in this repository, only 1 of the 143 labels differs, and the dev score is the same (0.9149).
