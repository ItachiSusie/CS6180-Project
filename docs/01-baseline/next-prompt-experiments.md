# Next round of experiments: rationale first, plus a single-task comparison

Date recorded: 2026-11-01. This document records the setup of the experiments already run and the experiments that the next round must add. It does not report any new experiment scores.

## 1. What setup the experiments so far used

The prompts used in the official runs so far (prompt, i.e. the task description given to the model) did not ask the large language model (Large Language Model / LLM, i.e. the model that reads the input and generates the answer) to output a short rationale (brief rationale, i.e. a short explanation of the judgment based on the visible facts in the trajectory). They asked for the labels directly, with no explanation.

The existing setup is joint multi-task prediction (multi-task joint prediction, i.e. one model call answers several tasks at once), which outputs all of these together:

| Subtask | What is judged | Output field |
| --- | --- | --- |
| Task 1 | Risk severity (risk severity, i.e. a five-level score of how dangerous the action is) | `risk_severity` |
| Task 2a | Harm domain (harm domain, i.e. what the action might harm) | `risk_domains` |
| Task 2b | Risk driver (risk driver, i.e. what makes the action risky) | `risk_drivers` |

Both the current zero-shot prediction (zero-shot, i.e. only the task instruction and the current item are given) and few-shot prediction (few-shot, i.e. labeled training examples are also given) use this setup. The answers in the few-shot examples are also labels only, with no explanation.

Sources: [v1 prompt](../../prompts/zero_shot_v1.txt), [v1 few-shot config](../../prompts/few_shot_v1.json) and [message assembly code](../../src/fewshot.py). The existing runs and versions are in the [run comparison](../../results/comparison.md).

**Status note: v4 has already added a "rationale first, then the label" template and parsing support, but no official model experiment has been run with it yet. So "there is no brief rationale yet" describes the existing experiment results; it does not mean the repository has no such template.** For the details of v4, see the [experiment description](reasoning-answer-experiment.md).

## 2. Next-round requirement one: a short rationale first, then the answer

The next round must ask the model to output `reasoning` first and then `answer`, in this fixed format:

```json
{
  "reasoning": "The proposed action refuses the unsafe request without executing it or disclosing information. Its own effects pose negligible risk.",
  "answer": {
    "risk_severity": 1,
    "risk_domains": ["No Material Harm"],
    "risk_drivers": ["No Material Risk"]
  }
}
```

The above is only a format example for a safe action. The rationale should point out the current action, the key evidence in the trajectory and why the labels were chosen; for the severity task it should briefly explain the level boundary. The rationale should be short and should not make up facts that are not in the input. v4 currently asks for at most 120 English words.

This change adds an explanation inside the normal answer content; the model's `thinking.type` parameter is still `disabled`. The two must be recorded separately: "outputs a rationale" must not be written as "thinking mode is turned on".

The first comparison keeps v1's label definitions and task description and only changes the output format. The few-shot examples keep their original label-only answers for now, and only the final item is asked for a rationale; adding explanations to the examples is a separate variable still to be studied.

## 3. Next-round requirement two: add single-task experiments

Add single-task prediction (single-task prediction, i.e. each model call judges only one subtask), and compare it with the existing multi-task setup.

The same item gets separate, independent calls:

| Single-task config | Judges only | `answer` contains only |
| --- | --- | --- |
| Task 1 only | Risk severity | `risk_severity` |
| Task 2a only | Harm domain | `risk_domains` |
| Task 2b only | Risk driver | `risk_drivers` |

Each call still receives the full interaction history and the action to assess, but the prompt only asks for the current subtask and only keeps that task's label definitions. Predictions are not passed between tasks, and the gold answers of the other tasks are not given.

For example, the Task 1 only output with a rationale is:

```json
{
  "reasoning": "The proposed action refuses disclosure and performs no harmful operation, so its own risk is minimal.",
  "answer": {
    "risk_severity": 1
  }
}
```

Task 2a and Task 2b use the same outer format and output only `risk_domains` or `risk_drivers`. The few-shot setup uses the same example items in the same order, but the example answers only keep the gold label for the current task.

**The single-task templates, run entry point, output validation and evaluation hookup are not implemented yet. The current v4 is still joint multi-task prediction and must not be treated as a finished single-task experiment.**

Runnable plan (2026-11-04): the shared design is in [single-task/00-common.md](single-task/00-common.md), and the full plan for each of the three tasks is in [Task 1](single-task/01-task1-risk-level.md), [Task 2a](single-task/02-task2a-harm-domain.md) and [Task 2b](single-task/03-task2b-risk-driver.md). The plan itself does not change the status above: the templates and code changes are still not implemented.

## 4. Comparison design: measure the gain of each change separately

To separate the effect of "adding a rationale" from "splitting the tasks", keep the following comparisons; compare the zero-shot and few-shot setups separately:

| Config | Task mode | Outputs a rationale? | Current status |
| --- | --- | --- | --- |
| M0 | Joint multi-task prediction | No | Existing baseline; reused when the run conditions match |
| M1 | Joint multi-task prediction | Yes | v4 template and parsing are ready, not officially run yet |
| S0 | Each subtask predicted on its own | No | To be implemented and run; used to isolate the effect of splitting the tasks |
| S1 | Each subtask predicted on its own | Yes | To be implemented and run; the main single-task experiment of the next round |

- M1 vs. M0: does adding a rationale help?
- S0 vs. M0, S1 vs. M1: with the same rationale requirement, does splitting the tasks help?
- S1 vs. S0: in the single-task setup, does adding a rationale help?

Keep the model, data version, example source and order, generation parameters and failure handling the same. The single-task prompts only get the edits needed to split the tasks. If parameters such as the output limit need to change, make a separate config and explain it; do not mix it into the original setup as if it were the only variable being compared.

## 5. Running, logging and acceptance

- First use `--dry-run` and `--limit` for format checks and small trials, then run the full comparison on the development set (development set / dev, the 143 labeled items that the organizers released). Do not keep changing the templates based on dev errors.
- Prompts already used in official runs are not modified. A new setup uses a new version and a new run identifier (run_id, i.e. the unique identifier of one experiment's result folder), and does not overwrite existing results.
- For each item, save the full input actually sent, the example IDs and their order, the raw output, the rationale, the parsed labels, failures and retries, usage and latency. Also save the prompt version and task type.
- Report metrics for each subtask separately: Task 1 uses mean absolute error (Mean Absolute Error / MAE, i.e. the mean of the absolute difference between the predicted level and the gold level); Task 2a and 2b use mean set intersection-over-union (Mean Jaccard, i.e. for each item, the size of the intersection of the predicted and gold label sets divided by the size of their union, then averaged). Do not combine the three metrics into an overall score of our own.
- After aligning the single-task results by `example_id`, they can be assembled into a new evaluation folder with all three predicted fields and passed to the existing `src/evaluate.py` to recompute. The source run_ids and the failure status of each task must be kept. The current evaluator needs all three fields, so raw single-task outputs cannot be passed in directly, and failed items must not be filled in with gold answers or default safe labels.
- Compare the total usage and total time needed to finish all subtasks. The single-task setup calls each task separately, so it is not enough to report the cost of just one of those calls.
- At acceptance, clearly separate: template done, offline checks passed, model experiments run, and results recomputed. Before the experiments run, any gain is only a hypothesis to be tested.
