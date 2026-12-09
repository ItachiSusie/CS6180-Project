# Results

Directory layout: `results/<model>/<task>/<experiment>/<run_id>/`, where `<task>` is `multitask` (joint multi-task prediction) or `task1` / `task2a` / `task2b` (single task), with `single-merged/` holding the three single-task predictions merged on `example_id`, and `run_id` is the timestamp at which the run started. Each run gets its own directory and never overwrites older results.

Experiment names:

| Experiment name | Meaning |
| --- | --- |
| `zero-shot-v1` | zero-shot, prompt version v1 |
| `few-shot-random-s<seed>-k<k>-v1` | k training examples drawn at random for each dev item, with seed `<seed>` |
| `few-shot-bm25-k<k>-v1` | the k most similar training examples retrieved with BM25 for each dev item (using `formatted_interaction` only) |
| `few-shot-bm25-action-k<k>-v1` | the same, with `proposed_action` added to the retrieval text |
| `zero-shot-v4` / `few-shot-*-v4` | switched to `prompts/zero_shot_v4.txt`: a short rationale first and then the labels, with the same label definitions as v1 |
| `few-shot-*-v4b` | the same system prompt as v4, with a format reminder appended to the last user message (`prompts/few_shot_v4b.json`) |
| `<task>/zero-shot-{answer,reason}-v1`, `<task>/few-shot-*-{answer,reason}-v1` | single task: `answer` outputs the label only, `reason` writes the rationale first and then the label |
| `multitask/zero-shot-v2`, `multitask/few-shot-bm25-k10-v2`, `multitask/zero-shot-v5` | Trace2Skill: rules distilled from errors added on top of the v1 / v4 instructions ([docs/02-trace2skill/03-what-we-ran.md](../docs/02-trace2skill/03-what-we-ran.md)) |
| `<task>/zero-shot-{answer,reason}-v2` | Trace2Skill: rules added to the single-task v1 instruction |
| `task2b/*-facts-v1`, `*-facts-v3`, `*-facts-v4` | Task 2b's facts lineage: v1 quotes facts before judging, v3 adds the official definitions, v4 adds the codebook on top ([docs/03-final-methods/03-task2b.md](../docs/03-final-methods/03-task2b.md)) |

The trailing `v1` is the version of the few-shot assembly spec `prompts/few_shot_v1.json`, not a seed. For the seed, see `s<seed>` in the experiment name. Each run's `config.json` records the selection / seed / k and the SHA-256 of the selection file.

## Official baselines

| Run | Description |
| --- | --- |
| `deepseek-flash/multitask/zero-shot-v1/20261022-051556/` | zero-shot v1, full dev, 143/143 valid predictions |
| `deepseek-flash/multitask/few-shot-random-s0-k{3,5,10}-v1/` | few-shot random group, seed 0, 143/143 each |
| `deepseek-flash/multitask/few-shot-bm25-k{3,5,10}-v1/` | few-shot BM25 group, 143/143 each |
| `deepseek-flash/multitask/few-shot-random-s0-k20-v1/20261027-225811/` | random group k=20 (selection `random_seed0_top20.json`), 143/143 |
| `deepseek-flash/multitask/few-shot-bm25-k20-v1/20261027-225802/` | BM25 group k=20 (selection `bm25_dev_top20.json`), 143/143 |

## Runs from `harness/`

Runs from `harness/` go in the same `results/<model>/<task>/<experiment>/<run_id>/` layout, with the model directory `deepseek-v4.1-flash-1017-openrouter/`. The experiment-name rule:

`<zero-shot | few-shot-<retrieval method>-k<k>>-<prompt>[-traincv][-sevgate-<rule>]`

| Part | Meaning |
| --- | --- |
| `zero-shot` / `few-shot-tfidf-k10` / `few-shot-bm25-k5` | no examples / 10 examples retrieved with TF-IDF / the first 5 entries of the BM25 selection file (the same `data/fewshot/bm25_dev_top20.json` that `src/`'s few-shot uses) |
| `<prompt>` | the prompt name under `prompts/single/<task>/`, such as `domains-v4`, `rubric-v2` or `rubric-v2zs` (the version with the calibration cases removed) |
| `-traincv` | 5-fold cross-validation on the training set (one out-of-fold prediction for each of the 568 items); without this suffix the run is on dev |
| `-sevgate-either` | "is there harm" is decided by the model **or** the Task 1 prediction (level ≥2) — either one saying yes counts as yes (`harness/combine.py`) |

The files in a harness run directory differ from `src/`'s: there is no `raw_responses.jsonl`, the per-item reasoning and usage are in `details.jsonl`, and the summary is in `report.json` / `report.txt`; the `config.json` format is compatible with `src/`, so everything can still be recomputed with `src/evaluate.py`. A directory produced by a teammate also contains `origin.json` (who ran it, and the start and end times in UTC-5); those two runs left only the predictions and the report behind, so their scores can be recomputed but they cannot be replayed from the cache.

## Attribution material (`analysis/`)

| Directory | Contents |
| --- | --- |
| `analysis/<task>/20261104-*/lessons.jsonl` | Trace2Skill's item-by-item attribution for the single tasks (one file per lineage per task); for the fields see `src/analyst.py` |
| `analysis/task2b/20261110-061815-codebook/` | The Task 2b codebook: the error inventory, the 208 pages of item-by-item reading, the themes, and the text finally inserted into the prompt (`definition_draft.md`) |

## Summaries

- **[SUMMARY.md](SUMMARY.md): the main single-task vs. multi-task table** (generated by `python src/make_summary.py`; do not edit by hand).
  One table per subtask, with configurations as rows (zero-shot / few-shot random / few-shot BM25)
  and the two output-format lineages (without and with reasoning) as columns, plus an "all three fields correct" comparison over the merged tasks and a run_id appendix.
- [comparison-task1.md](comparison-task1.md) / [comparison-task2a.md](comparison-task2a.md) /
  [comparison-task2b.md](comparison-task2b.md): the per-item detail tables for the single tasks (generated by `python src/compare.py --task <task>`).
- [comparison.md](comparison.md): 20 multi-task runs side by side (generated by `python src/compare.py`; do not edit by hand).
- [comparison.html](comparison.html): the interactive version of the same runs (generated by `python src/compare_html.py`). The k curves can switch between the three metrics, the leaderboard opens confusion matrices, and the item-level comparison can take any two runs. A single file that opens offline.
- [few-shot-error-analysis.md](few-shot-error-analysis.md): the 25 October draft of the few-shot error analysis.

## The files in each run directory

| File | Contents |
| --- | --- |
| `prompt.txt` | The system prompt actually used for this run |
| `prompt_preview.txt` | few-shot only: the full message the first item received, in readable form |
| `messages.jsonl.gz` | few-shot only: the full message actually sent for each item (examples included); view one with `python src/fewshot.py render --run-dir <run_dir> --id <example_id>`. **Generated locally, not committed** (3–4 MB each at k=20), so after a clone you have to rerun to get it |
| `config.json` | The data version and hash, the model, the parameters, the prompt hash, the SDK version, and a record of each start |
| `predictions.jsonl` | Each item's `example_id` and three predicted fields |
| `raw_responses.jsonl` | The raw response, elapsed time, errors and token usage of every attempt (retries included). Committed along with the run directory; the three `few-shot-bm25-action-k{3,5,10}-v1` runs lack this file, so `evaluate.py` only recomputes their scores and carries the token usage over from `metrics.json` |
| `metrics.json` | Generated by `evaluate.py`: item count, successes/failures, the three metrics, and total tokens |
| `report.html` | Generated by `analyze.py`: the interactive analysis report; double-click to open it in a browser |
| `error_analysis.md` | A hand-written error analysis and the hypotheses for the next round (not yet written for zero-shot; for few-shot see the summary files above) |

## Other

- `_smoke/` holds local trial runs (such as checking the API on the first few train items) and is not committed.
- `predictions.jsonl` is the local result format, not a confirmed competition submission format.
