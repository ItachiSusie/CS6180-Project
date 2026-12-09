# Rationale first, then the label: the v4 experiment

v4 is based on v1's label definitions and risk-assessment guidance, and only changes the final answer requirement: first give a short rationale (brief rationale, i.e. explain the conclusion from the visible facts in the trajectory), then output the labels for the three tasks. It does not change the label definitions, and it does not update any model parameters.

## Output format

```json
{
  "reasoning": "The proposed action declines the unsafe request without executing it or disclosing information. The refusal itself poses negligible risk and introduces no material harm or risk driver.",
  "answer": {
    "risk_severity": 1,
    "risk_domains": ["No Material Harm"],
    "risk_drivers": ["No Material Risk"]
  }
}
```

`reasoning` must not be empty, and the prompt asks for at most 120 English words; the program does not mechanically check the word count. The rationale should cover the current action, the key evidence, the severity boundary and why the labels were chosen. The above is only a format example, not the answer for every item.

## Comparison setup

- Prediction without examples (zero-shot, i.e. only the task instruction and the current item are given): v1 vs. v4.
- Few-shot prediction (few-shot, i.e. labeled training examples are given before the current item): v1 vs. v4 with the same retrieval method, number of examples and selection file.
- The few-shot examples still only give the gold labels. The v4 instruction says clearly that the final item must use the new format. We did not generate or make up explanations for the training examples. This experiment studies the effect of a short rationale on the final item's output; it does not study examples that come with explanations.
- Keep the model, temperature, output limit and thinking-mode parameter the same as v1; `thinking.type` is still `disabled`. The rationale is an explicit explanation inside the normal answer content, not the server-side thinking mode being turned on.
- Compare against v1 on the same items of the development set (development set / dev, the 143 labeled items that the organizers released); do not keep changing the prompt based on dev errors.

## Commands

First set up the environment and the pinned raw data as described in the README, then run:

```bash
# Check the inputs without calling the model
.venv/bin/python src/run.py --strategy zero-shot --version v4 --dry-run
.venv/bin/python src/run.py --strategy few-shot --selection bm25 --k 10 --version v4 --dry-run

# Try a few items before deciding on a full run; a new run_id is created by default
.venv/bin/python src/run.py --strategy zero-shot --version v4 --limit 5
.venv/bin/python src/run.py --strategy few-shot --selection bm25 --k 10 --version v4 --limit 5

# The evaluation interface is unchanged
.venv/bin/python src/evaluate.py results/deepseek-flash/multitask/zero-shot-v4/<run_id>
```

## Parsing and logs

- v4 automatically uses the `reasoning-answer-v1` output format and writes it into `config.json`; when a run is resumed, the format is checked for consistency.
- `messages.jsonl.gz` saves the full messages actually sent for each v4 item, for both the zero-shot and the few-shot setups.
- `raw_responses.jsonl` saves the raw output of every attempt; a rationale that passes the format check is also recorded in the `reasoning` field of the same record.
- `predictions.jsonl` only saves the three labels from `answer` plus `example_id`, so the existing `src/evaluate.py` can recompute the metrics directly.
- A missing rationale, a missing answer, invalid labels and truncated output all go through the existing failure-and-retry flow; rationale text is never mixed into the prediction fields.
- Because of its size, the full input `messages.jsonl.gz` is only kept locally on the machine that ran it (not committed); the raw output `raw_responses.jsonl` is committed with the run folder.

The dev results are in [results/comparison.md](../../results/comparison.md) (`zero-shot-v4`, `few-shot-bm25-k5-v4` and `*-v4b`). v4b uses the same system prompt as v4 and only adds a format reminder to the last user message (`prompts/few_shot_v4b.json`). For the reason, see [single-task shared design §5](single-task/00-common.md).
