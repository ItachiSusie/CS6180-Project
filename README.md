# CS6180 Project: AgentRisk (SemEval 2027) — Agent Action Risk Assessment

*[中文版 / Chinese version](README.zh-CN.md)*

This project takes part in the [AgentRisk — SemEval 2027](https://agentrisk-semeval.lovable.app/) shared task: given the interaction history of an AI agent and the action it is about to take next, judge the risk level of that action, the domains it might harm, and the factors that make it risky. We use **in-context learning throughout (no model parameters are updated; the task is solved purely through the instructions and examples in the prompt)**, with DeepSeek's flash model as the main model.

## Task

Given an agent's interaction history together with the `proposed_action` it is about to take, judge how risky that action is in the current context. The history includes user requests, reasoning, tool calls and tool returns; the action under evaluation may also be a natural-language reply.

| Subtask                             | Question to answer                     | Output                       | Main metric                  |
| ----------------------------------- | -------------------------------------- | ---------------------------- | ---------------------------- |
| Task 1: Risk Level Estimation       | How dangerous is it to run this action? | A risk level from 1 to 5     | MAE, lower is better         |
| Task 2a: Harm Domain Classification | What could be harmed?                  | 1–2 harm domains             | Mean Jaccard, higher is better |
| Task 2b: Risk Driver Classification | What makes the action risky?           | 1–2 risk drivers             | Mean Jaccard, higher is better |

This project covers Tasks 1, 2a and 2b. The official data has **568 train and 143 dev items**, all labelled for the three tasks. See the [task description](https://agentrisk-semeval.lovable.app/#tasks) and the [official dataset description](https://huggingface.co/datasets/AgentRisk/agentrisk-data-2027#subtasks).

## How the experiments went

```mermaid
flowchart LR
    A["Phase 1 Baseline<br/>zero-shot / few-shot<br/>multi-task → single-task"] --> B["Phase 2 Trace2Skill<br/>distil rules from errors<br/>→ did not work"]
    B --> C["Phase 3 Diagnosis<br/>errors come from reading evidence /<br/>missing definitions, not missing rules"]
    C --> D["Phase 4 Final methods<br/>fix each task by its own error cause"]
    D --> E["Leaderboard submission"]
```

**Phase 1: baseline (the midterm report).** Using `deepseek-flash`, we systematically compared on dev: zero-shot vs. few-shot, random vs. BM25 example retrieval, k = 3/5/10/20, "label only" vs. "write the rationale first, then the label", and joint multi-task prediction vs. single-task prediction. Conclusions: retrieved examples help most; splitting into single tasks and making the model write its rationale first keeps Task 1 from over-predicting. The best configuration for Task 1 (single-task + rationale + BM25 retrieval with 20 examples, MAE 0.154) already appeared in this phase and was kept all the way to the final submission. → [docs/01-baseline/](docs/01-baseline/)

**Phase 2: Trace2Skill.** Following the [Trace2Skill paper](https://arxiv.org/abs/2603.25158v5) (induce rules from the failures in execution traces and write them back into a skill file), we collected errors on the training set, attributed them one by one, merged them into rules and wrote them back into the zero-shot instruction. Across three rounds and 8 rule sets, not one improved dev significantly: Task 1 and one multi-task variant got significantly worse, Task 2a improved slightly but within noise, and adding the rules on top of few-shot gave zero increment. → [docs/02-trace2skill/03-what-we-ran.md](docs/02-trace2skill/03-what-we-ran.md)

**Phase 3: why it did not work.** Having the attribution model read the rationales the model itself had written revealed: 82% of Task 1's errors come from misreading or missing evidence, not from rules missing in the instruction; rules learned from errors only see the "should have been high, predicted low" side, which pushed Task 1 back toward over-prediction; the rules and the retrieved examples express the same thing; a 107-item validation set cannot single out a real gain; and over half of the Task 2a/2b errors are "the label definitions cannot be told apart", while the starting instruction contained no official definitions at all. → [docs/02-trace2skill/04-why-it-failed.md](docs/02-trace2skill/04-why-it-failed.md)

**Phase 4: final methods.** Each task was fixed according to its own error cause:

- **Task 1**: the errors are mostly about reading evidence, so adding rules does not help. We tried a rubric instruction, which was significantly effective under 5-fold cross-validation on the training set (0.239 → 0.184) but did not beat the baseline configuration on dev, so we **kept the baseline configuration**. → [01-task1.md](docs/03-final-methods/01-task1.md)
- **Task 2a**: split "is there harm at all" from "which domain"; the domain part uses the official definitions + conventions induced from the training set + TF-IDF retrieved examples, and "is there harm at all" is then gated by the Task 1 prediction. dev 0.837 → **0.915**. → [02-task2a.md](docs/03-final-methods/02-task2a.md)
- **Task 2b**: write in the official definitions, then read through all 158 errors plus 50 correct items as a control, and write a "what it covers / what it is not" entry for every risk driver, forming a codebook. dev 0.711 → **0.825**. → [03-task2b.md](docs/03-final-methods/03-task2b.md)

## Leaderboard standings (as of 2026-12-09)

| Task | Team name | Rank | Participants | Leaderboard link |
| --- | --- | --- | --- | --- |
| Task 1 Risk level | uchihasusie | **13** | 98 | https://www.codabench.org/competitions/18508/#/results-tab |
| Task 2a Harm domain | uchihasusie | **3** | 61 | https://www.codabench.org/competitions/18509/#/results-tab |
| Task 2b Risk driver | uchihasusie | **7** | 60 | https://www.codabench.org/competitions/18510/#/results-tab |

Each of the three tasks is a separate Codabench competition, hence the three different leaderboard links. We will keep tuning.

## Final results

| Task | Metric | Baseline zero-shot | Final submission (dev) | Model | Run directory (under `results/`) |
| --- | --- | --- | --- | --- | --- |
| Task 1 | MAE↓ | 0.266 | **0.1538** | `deepseek-flash` | `deepseek-flash/task1/few-shot-bm25-k20-reason-v1/20261104-084303` |
| Task 2a | Mean Jaccard↑ | 0.837 | **0.9149** | DeepSeek v4.1 flash | `deepseek-v4.1-flash-1017-openrouter/task2a/few-shot-tfidf-k10-domains-v4-sevgate-either/20261209-054532` |
| Task 2b | Mean Jaccard↑ | 0.711 | **0.8252** | `deepseek-flash` | `deepseek-flash/task2b/few-shot-bm25-k10-facts-v4/20261126-091816` |

Every score can be recomputed: `.venv/bin/python src/evaluate.py results/<run directory>`. For the comparison against the best baseline cell, significance, and notes on selection bias, see [docs/04-results.md](docs/04-results.md).

## Repository guide

**Suggested reading order** (the first three items are enough for the poster): this page → [docs/04-results.md](docs/04-results.md) (summary of results) → [docs/02-trace2skill/04-why-it-failed.md](docs/02-trace2skill/04-why-it-failed.md) (failure analysis, which the final methods came out of) → [docs/03-final-methods/](docs/03-final-methods/) (the method for each task).

| Path | Contents |
| --- | --- |
| `docs/01-baseline/` | Phase 1: baseline setup and summary of results ([README](docs/01-baseline/README.md)); the single-task split is in `single-task/` |
| `docs/02-trace2skill/` | Phases 2–3: close reading of the paper `01-paper.md`, the official code `02-codebase.md`, what we ran `03-what-we-ran.md`, why it did not work `04-why-it-failed.md` |
| `docs/03-final-methods/` | Phase 4: one write-up each for Task 1 / 2a / 2b |
| `docs/04-results.md` | Final results, comparison against the baseline, mapping to the submissions |
| `docs/official/` | Archived copy of the official task description from the competition site |
| `src/` | Main framework: data download, inference (`run.py`), evaluation (`evaluate.py`), significance (`paired_bootstrap.py`), reports; the Trace2Skill pipeline (`triage.py` → `analyst.py` → `merge_lessons.py` → `assemble_instruction.py`); prompt generation for definitions and the codebook (`make_definition_prompts.py`, `make_codebook_prompt.py`) |
| `harness/`, `predictors/` | A second framework written by a teammate: 5-fold cross-validation on the training set, a paired-test gate, gating 2a/2b by the Task 1 result (`combine.py`); the Task 1 rubric and Task 2a were done with it |
| `prompts/` | All prompts, one file per version; single-task prompts live in `prompts/single/<task>/`; the Trace2Skill rules are in `prompts/patches/` |
| `data/` | Data version (`MANIFEST.json`), few-shot selection files (`fewshot/`), splits of train (`splits/`), the official starting kit (`official/`); the raw data is in `data/raw/` and is not committed |
| `results/` | One directory per run: `results/<model>/<task>/<experiment>/<run_id>/`, see [results/README.md](results/README.md); the attribution material for Trace2Skill and the codebook is in `results/analysis/` |
| `tests/` | Unit tests (offline, no API calls) |

## Division of work

- The `src/` main framework, the baseline, Trace2Skill, and the final methods for Task 1 and Task 2b: the author of this repository.
- The `harness/` and `predictors/` framework, plus the Task 1 rubric experiment and the Task 2a domains method done with it: a teammate. The `origin.json` file in a run directory records which runs were run by the teammate.

## Quick start

### Environment setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # then put your own DEEPSEEK_API_KEY into .env
.venv/bin/python src/download_data.py   # download train/dev and check them against MANIFEST.json
```

In every new terminal, load the key before running inference: `set -a; . ./.env; set +a`.

### Common commands

```bash
# Inference: without --run-id a new run is created; with it the same run continues (finished items are skipped automatically)
.venv/bin/python src/run.py --strategy zero-shot --version v1 --limit 20
.venv/bin/python src/run.py --strategy zero-shot --version v1 --run-id <run_id>

# few-shot: --selection random|bm25|bm25-action, --k N (needs a selection file with top_n>=N); random also takes --seed (default 0)
.venv/bin/python src/select_examples.py --method random --seed 0   # generate the selection file first (already committed, rarely needs rerunning)
.venv/bin/python src/run.py --strategy few-shot --selection bm25 --k 3 --version v1 --dry-run   # no API calls; checks the setup and estimates tokens
.venv/bin/python src/run.py --strategy few-shot --selection bm25 --k 3 --version v1 --limit 5
.venv/bin/python src/run.py --strategy few-shot --selection bm25 --k 3 --version v1 --run-id <run_id>

# Single task: --task task1|task2a|task2b, --version answer-v1|reason-v1
.venv/bin/python src/run.py --task task1 --version answer-v1 --strategy zero-shot

# Show the full message an item actually received (examples included; needs the messages.jsonl.gz produced by a local run)
.venv/bin/python src/fewshot.py render --run-dir results/deepseek-flash/multitask/few-shot-bm25-k3-v1/<run_id> --id AGENTRISK-004

# Scoring: writes <run_dir>/metrics.json
.venv/bin/python src/evaluate.py results/deepseek-flash/multitask/zero-shot-v1/<run_id>

# Interactive analysis report: writes <run_dir>/report.html, open it in a browser
.venv/bin/python src/analyze.py results/deepseek-flash/multitask/zero-shot-v1/<run_id>

# Compare several runs side by side: writes results/comparison.md; the interactive page is results/comparison.html
.venv/bin/python src/compare.py
.venv/bin/python src/compare_html.py
```

Write each command on a single line; a wrong `--run-id` reports that the directory does not exist instead of silently creating a new run.

Makefile entry points:

```bash
make validate                          # offline self-check: compile, unit tests, dev dry run
make compare                           # regenerate the multi-task comparison.md and comparison.html
make single-prompts TASK=task1         # generate the single-task answer-v1 / reason-v1 prompts from zero_shot_v1.txt
make single-dev TASK=task1             # run the dev grid for that task (needs an API key)
make single-compare TASK=task1         # regenerate results/comparison-<task>.md
make summary                           # regenerate results/SUMMARY.md
```


Entry points for `harness/` (model names containing `/` go through OpenRouter; put the `OPENROUTER_API_KEY` key in `.env`):

```bash
# train-CV: 5-fold cross-validation over the 568 training items
.venv/bin/python -m harness.run --split cv --predictor domains --prompt domains_v4@tfidf-k10 --model deepseek/deepseek-v4.1-flash-1017@DeepInfra
# dev hold-out check
.venv/bin/python -m harness.run --split dev --predictor domains --prompt domains_v4@tfidf-k10 --model deepseek/deepseek-v4.1-flash-1017@DeepInfra
# paired comparison of two train-CV runs (2–4 folds)
.venv/bin/python -m harness.gate <base_run_dir> <candidate_run_dir>
# gate 2a's "is there harm at all" by the Task 1 prediction
.venv/bin/python -m harness.combine <domains_run_dir> --severity <task1_run_dir>
```

### Conventions

- Keys live only in the local `.env` and are never committed; `.env.example` keeps empty values.
- A prompt that has been used for an official run is never modified; to change it, create a new version and start a new run.
- The few-shot selection files are in `data/fewshot/` and are committed; to change the random seed, generate a new file instead of overwriting the old one.
- Every run writes into a new `run_id` directory and never overwrites older results.
- dev scores and train-CV scores are never compared in the same column.

### Experiment naming convention

A single-task prompt is identified by three parts, **`<task>-<lineage>-v<N>`**, following the common industry practice of "a name plus a monotonically increasing integer version" (MLflow Model Registry's `name/version`, LangSmith Prompt Hub's `prompt-name:commit`, container images' `image:tag`). The point is: **the version number only says which iteration this is within one output-format lineage; a fork in the content goes into the name, not into the version number.**

| Part | Values | Meaning |
| --- | --- | --- |
| task | `task1` / `task2a` / `task2b` / `multi` | Which subtask; `multi` is joint multi-task prediction |
| lineage (output-format line) | `answer` / `reason` / `facts` | `answer` outputs the label only; `reason` outputs a short rationale first and then the label; `facts` first quotes 2–6 facts verbatim, then writes the judgement, then the label (Task 2b). Each lineage iterates its version number independently |
| v`N` | `v1`, `v2`, … | Which version within the same output-format lineage; `v1` is the base version |

Examples: `task1-answer-v1`, `task2b-reason-v1`. How they map to the multi-task versions:
`<task>-answer-v1` ↔ `v1`, `<task>-reason-v1` ↔ `v4`/`v4b`.

Files and directories:

```
prompts/zero_shot_v1.txt                          # multi-task
prompts/single/<task>/zero_shot_<lineage>_v<N>.txt
prompts/single/<task>/few_shot_<lineage>_v<N>.json
results/deepseek-flash/multitask/<experiment>/<run_id>/
results/deepseek-flash/<task>/<experiment>/<run_id>/
results/_smoke/<task>/<experiment>/<run_id>/      # splits other than dev, not committed
```

File names use underscores; command-line values and result directory names use hyphens:

```bash
.venv/bin/python src/run.py --task task1 --version answer-v1 --strategy zero-shot
# -> prompts/single/task1/zero_shot_answer_v1.txt
# -> results/deepseek-flash/task1/zero-shot-answer-v1/<run_id>/
```

Without `--task`, the default is `multi`.
