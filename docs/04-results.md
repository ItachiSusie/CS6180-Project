# Final results

## 0. Leaderboard standings (as of 2026-12-09)

| Task | Team name | Rank | Participants | Leaderboard link |
| --- | --- | --- | --- | --- |
| Task 1 Risk level | uchihasusie | **13** | 98 | https://www.codabench.org/competitions/18508/#/results-tab |
| Task 2a Harm domain | uchihasusie | **3** | 61 | https://www.codabench.org/competitions/18509/#/results-tab |
| Task 2b Risk driver | uchihasusie | **7** | 60 | https://www.codabench.org/competitions/18510/#/results-tab |

Each of the three tasks is a separate Codabench competition, hence the three different leaderboard links. We will keep tuning.

## 1. The configurations submitted to the AgentRisk leaderboard

| Task | Metric | dev score | Run directory (under `results/`) | Model | Method |
| --- | --- | --- | --- | --- | --- |
| Task 1 Risk level | MAE↓ | **0.1538** | `deepseek-flash/task1/few-shot-bm25-k20-reason-v1/20261104-084303` | `deepseek-flash` | Single-task instruction + rationale + 20 examples retrieved with BM25 (the configuration from the baseline phase) |
| Task 2a Harm domain | Mean Jaccard↑ | **0.9149** | `deepseek-v4.1-flash-1017-openrouter/task2a/few-shot-tfidf-k10-domains-v4-sevgate-either/20261209-054532` | DeepSeek v4.1 flash (OpenRouter) | `domains_v4` with official definitions + induced conventions + 10 examples retrieved with TF-IDF + gating by Task 1 |
| Task 2b Risk driver | Mean Jaccard↑ | **0.8252** | `deepseek-flash/task2b/few-shot-bm25-k10-facts-v4/20261126-091816` | `deepseek-flash` | facts format + official definitions + codebook + 10 examples retrieved with BM25 |

- Every score can be recomputed: `python src/evaluate.py results/<directory from the table above>`.
- `deepseek-flash` is the flash model on DeepSeek's own API (temperature 0, thinking mode off, see `src/run.py`); DeepSeek v4.1 flash is `deepseek/deepseek-v4.1-flash-1017`, called through OpenRouter and routed to DeepInfra (see `harness/llm.py`).
- The dev scores are development feedback, not a generalization result: all three configurations were selected on dev and are therefore optimistic (each is discussed in [03-final-methods/](03-final-methods/)).

## 2. Compared with the baseline

| Task | Baseline zero-shot | Best baseline cell on dev | Final submission | vs. baseline zero-shot (95% CI) | vs. best baseline cell (95% CI) |
| --- | --- | --- | --- | --- | --- |
| Task 1 MAE↓ | 0.266 (single-task `answer-v1`) | 0.154 (the final submission itself) | 0.154 | −0.112 [−0.175, −0.049] | — |
| Task 2a J↑ | 0.837 (single-task `answer-v1`) | 0.880 (multi-task random k=3 `v4b`) | 0.915 | +0.078 [+0.029, +0.128] | +0.035 [−0.001, +0.073] |
| Task 2b J↑ | 0.711 (single-task `answer-v1`) | 0.793 (multi-task BM25 k=10 `v1`) | 0.825 | +0.114 [+0.062, +0.167] | +0.033 [−0.005, +0.072] |

Significance is computed with `src/paired_bootstrap.py` (`--metric mae|domain|driver`). The comparison against the "best baseline cell" is conservative: that cell was itself picked on dev out of several dozen.

## 3. What each phase contributed to the final result

| Phase | Task 1 | Task 2a | Task 2b |
| --- | --- | --- | --- |
| Baseline ([01-baseline/](01-baseline/)) | **The final configuration comes from here** | Single-task split, retrieved examples | Single-task split, retrieved examples, rationale |
| Trace2Skill ([02-trace2skill/](02-trace2skill/)) | Got worse, dropped; confirmed the errors are mostly about reading evidence | Improved within noise, dropped; confirmed the errors are mostly about definitions | No gain, dropped; confirmed what was missing is definitions |
| Final methods ([03-final-methods/](03-final-methods/)) | The rubric worked on train-CV but did not beat the baseline on dev, so no switch | Split "is there harm" from "which domain" + retrieval + gating by Task 1 | Official definitions + a codebook written by reading every error |

## 4. What is not included here

- The uploaded submission files themselves are not in this repository; they were checked item by item against the `predictions.jsonl` in the run directories above, and Task 1 and 2b match exactly.
- The uploaded Task 2a file was combined using the predictions of a different Task 1 run; it differs from this repository's dev run on 1 label and has the same dev score (see [03-final-methods/02-task2a.md](03-final-methods/02-task2a.md) §4).
- The runs on `train_val` are not included (`results/_smoke/` is not committed); every number cited from them is marked as "cannot be recomputed in this repository".
