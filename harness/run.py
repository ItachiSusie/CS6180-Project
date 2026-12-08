"""Run a predictor over a split and score it.

    python -m harness.run --split cv --limit 20             # quick check on 20 examples per fold
    python -m harness.run --split cv                        # the development run
    python -m harness.run --split cv --model claude-opus-5-5 --fallback-model claude-opus-5 claude-sonnet-5-5
    python -m harness.run --split dev                       # held-out check
    python -m harness.run --predictor intervention --prompt facts_v1 --model claude-opus-4-8    # Subtask 3

--split cv (default) scores all 568 training examples out-of-fold on 5 frozen,
    scenario-group-disjoint folds. All tuning happens here: prompts, rules,
    examples and calibration are chosen from these results. Everything is saved
    under results/<model>/<task>/<experiment>/<run_id>/ (predictions, per-example
    reasoning, report, config.json for src/evaluate.py), and model responses are
    cached so reruns are free. Runs with --limit go under results/_smoke/ instead
    (not committed).

--split dev scores the 143 dev examples as a held-out check. Dev is never
    tuning data, so the printed report has aggregate numbers only. Following the
    repository rule that every run is kept, a dev run is saved like a
    cv run (earlier versions of the harness saved nothing for dev). Model
    calls are cached outside the project folder (llm.DEV_CACHE), so that one
    refused or failed example can be retried (--retry-refused) without asking
    for all 143 again. --write-submission also saves the Codabench upload
    archive (predictions only) to the path you name.

A model can refuse an example (its safety classifiers decline the request).
Refusals are counted and left unanswered unless --fallback-model names a
second model to ask instead. The score then covers answered examples only.
"""
import argparse
import importlib
import json
import sys
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import llm, tasks
from .data import RESULTS, evaluation_sets, experiment_name, run_dir_for, subsample, write_config


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--predictor", default="zero_shot", help="module name under predictors/")
    parser.add_argument("--prompt", default="direct_v0", help="prompt name: the file prompts/<task>/<name>.md, given without folder or .md")
    parser.add_argument("--model", default="claude-sonnet-5-5")
    parser.add_argument("--fallback-model", nargs="+", default=[], metavar="MODEL",
                        help="model(s) to ask, in order, when --model refuses an example")
    parser.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"])
    parser.add_argument("--split", choices=["cv", "dev"], default="cv")
    parser.add_argument("--limit", type=int, help="score only this many examples per evaluation set")
    parser.add_argument("--workers", type=int, default=4, help="parallel Claude Code calls")
    parser.add_argument("--folds", type=int, nargs="+", help="cv only: score just these folds (0-4)")
    parser.add_argument("--samples", type=int, default=1,
                        help="independent draws per example; the prediction is their median")
    parser.add_argument("--retry-refused", action="store_true", help="ask again for examples a model refused before")
    parser.add_argument("--refused-default", metavar="VALUE",
                        help="prediction when every model refuses an example: a level for Subtask 1 (3 is the median "
                             "level of risky training examples), labels joined by '+' for 2a/2b, an intervention "
                             "name for 3; without it such examples stay unanswered")
    parser.add_argument("--write-submission", metavar="ZIP", help="dev only: save the Codabench upload archive here")
    parser.add_argument("--severity-gate", metavar="SOURCE",
                        help="2a/2b only: take the safe/risky decision (partly) from Subtask 1 predictions: a run "
                             "folder under runs/, or a predictions .jsonl / submission .zip; see harness/combine.py")
    parser.add_argument("--gate-rule", choices=["model", "severity", "either", "both"], default="either",
                        help="with --severity-gate: how the model's own safe/risky answer and the level combine")
    parser.add_argument("--tag", help="run name; default is built from the settings")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    held_out = args.split == "dev"
    if args.write_submission and (not held_out or args.limit):
        parser.error("--write-submission needs a full --split dev run")

    short = lambda name: name.replace("claude-", "").split("/")[-1].replace("@", "-")  # OpenRouter: vendor/model@Provider
    tag = args.tag or "-".join(filter(None, [
        args.predictor, args.prompt, short(args.model),
        "fb-" + "+".join(map(short, args.fallback_model)) if args.fallback_model else None,
        args.effort, args.split, "s{}".format(args.samples) if args.samples > 1 else None,
        "gate-" + args.gate_rule if args.severity_gate else None,
        "n{}".format(args.limit) if args.limit else None]))
    predictor = importlib.import_module("predictors." + args.predictor).Predictor(prompt=args.prompt)
    models = [args.model] + args.fallback_model
    task = tasks.get(getattr(predictor, "task", "1"))
    refused_default = task.parse_default(args.refused_default) if args.refused_default else None
    severity_gate = None
    if args.severity_gate:
        if task.name not in ("2a", "2b"):
            parser.error("--severity-gate is for the 2a domains and 2b drivers predictors")
        from .combine import decide, load_severity
        severity_gate = load_severity(args.severity_gate)

    # Examples written into the prompt are not scored: the model has seen their answers.
    shown_in_prompt = set(getattr(predictor, "exclude_ids", ()))
    scored, details, refused, failures, skipped_draws = [], [], [], [], []
    for set_name, pool, examples in evaluation_sets(args.split):
        if args.folds and set_name not in {"fold{}".format(index) for index in args.folds}:
            continue
        examples = [example for example in subsample(examples, args.limit) if example["example_id"] not in shown_in_prompt]
        predictor.fit(pool)
        requests = {example["example_id"]: predictor.request(example) for example in examples}

        def work(example):
            """Ask --samples times; each draw is an independent call, cached under its own sample index."""
            request = requests[example["example_id"]]
            replies, values, used = [], [], []
            for sample in range(args.samples):
                reply = None
                for model in models:
                    try:
                        reply = llm.call(request["system"], request["user"], request["schema"], model, effort=args.effort,
                                         sample=sample, retry_refused=args.retry_refused,
                                         cache_dir=llm.DEV_CACHE if held_out else None)
                    except llm.Refusal as refusal:
                        last = refusal
                        continue  # try the next model
                    except RuntimeError as error:
                        last = error  # the call kept failing after its retries; give up on this draw only
                        skipped_draws.append(example["example_id"])
                    break
                if reply is None:
                    continue  # refused by every model, or failed: the other draws still count
                replies.append(reply)
                value = predictor.parse(reply["output"])  # also validates the output
                if severity_gate is not None:
                    output = reply["output"]
                    value = task.labels_of(output, decide(args.gate_rule, output[task.material_field],
                                                          severity_gate.get(example["example_id"])))
                values.append(value)
                used.append(model)
            if not replies:
                raise last  # refused on every draw
            return replies, values, used

        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = {executor.submit(work, example): example for example in examples}
            for done, future in enumerate(as_completed(futures), 1):
                example = futures[future]
                try:
                    replies, values, used = future.result()
                except llm.Refusal:
                    refused.append(example)
                    if refused_default is not None:
                        # Every model in the chain declined. A submission needs a prediction for every example,
                        # so use the fixed default; it is scored like any other prediction.
                        scored.append(example)
                        details.append({"example_id": example["example_id"], "set": set_name,
                                        "gold": task.gold(example), "pred": refused_default,
                                        "samples": [refused_default] * args.samples, "model": "refused-default",
                                        "output": {}, "outputs": [], "meta": {}, "cached": True, "calls": []})
                except Exception as error:  # keep going; cached successes make a cv rerun cheap
                    failures.append((example["example_id"], str(error)))
                else:
                    scored.append(example)
                    details.append({"example_id": example["example_id"], "set": set_name,
                                    "gold": task.gold(example), "pred": task.combine(values), "samples": values,
                                    "model": used[0], "output": replies[0]["output"],
                                    "outputs": [reply["output"] for reply in replies],
                                    "meta": replies[0]["meta"], "cached": replies[0]["cached"],
                                    "calls": [{"meta": reply["meta"], "cached": reply["cached"]} for reply in replies]})
                if done % 10 == 0 or done == len(examples):
                    print("[{}] {}/{}".format(set_name, done, len(examples)), flush=True)

    if failures:
        print("\n{} call(s) failed; nothing was scored.".format(len(failures)))
        for example_id, message in failures:
            print("  {}: {}".format("a dev example" if held_out else example_id, message))
        sys.exit(1)
    if not scored:
        sys.exit("every example was refused; nothing to score")

    predictions = {row["example_id"]: row["pred"] for row in details}
    report = task.score(scored, predictions)
    calls = [call for row in details for call in row["calls"]]
    fresh = [call["meta"] for call in calls if not call["cached"]]
    usage = {
        "calls": len(calls), "from_cache": len(calls) - len(fresh),
        "input_tokens": sum(m["input_tokens"] or 0 for m in fresh),
        "output_tokens": sum(m["output_tokens"] or 0 for m in fresh),
        "list_price_usd": round(sum(m["list_price_usd"] or 0 for m in fresh), 4),
        "answered_by": dict(Counter(row["model"] for row in details)),
    }
    coverage = {
        "answered": len(details) - (len(refused) if refused_default is not None else 0), "refused": len(refused),
        "refused_gold": dict(sorted(Counter(str(task.gold(example)) for example in refused).items())),
    }
    details.sort(key=lambda row: row["example_id"])
    payload = "".join(json.dumps({"example_id": row["example_id"], task.field: row["pred"]}) + "\n" for row in details)

    text = task.format_report(report, title=tag, aggregate_only=held_out)
    if args.samples > 1:
        n = len(details)
        # A refused draw is skipped, so an example can have fewer than --samples draws; reuse its last one for this table.
        draw = lambda row, s: row["samples"][min(s, len(row["samples"]) - 1)]
        each = [sum(task.error(row["gold"], draw(row, s)) for row in details) / n for s in range(args.samples)]
        unanimous = sum(len({json.dumps(s) for s in row["samples"]}) == 1 for row in details)
        report["sampling"] = {"per_sample_mae": each, "unanimous": unanimous, "n": n}
        text += "\n\nsampling: {} draws per example, combined\n  {} of each single draw: {}  (mean {:.4f})\n  all draws agree on {} of {} examples".format(
            args.samples, task.metric, " ".join("{:.4f}".format(v) for v in each), sum(each) / len(each), unanimous, n)
    if skipped_draws:
        text += "\n\n{} draw(s) failed after retries and were left out; their examples use the remaining draws".format(len(skipped_draws))
    unanswered = [] if refused_default is not None else refused
    if refused and refused_default is not None:
        text += "\n\nREFUSED: {} example(s) refused by every model were given the default {} and are included in the score".format(
            len(refused), refused_default)
    elif refused:
        text += "\n\nNOT SCORED: {refused} example(s) refused by the model; gold levels of those: {refused_gold}".format(**coverage)
    if refused and not held_out:
        text += "\n  " + " ".join(sorted(example["example_id"] for example in refused))
    print("\n" + text)
    print("\nusage: {calls} calls ({from_cache} from cache), {input_tokens} input + {output_tokens} output tokens, "
          "list-price equivalent ${list_price_usd}, answered by {answered_by}".format(**usage))

    if held_out:
        if args.write_submission and unanswered:
            print("submission NOT written: {} example(s) have no prediction; rerun with --refused-default".format(len(unanswered)))
        elif args.write_submission:
            with zipfile.ZipFile(args.write_submission, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("predictions.jsonl", payload)
            print("submission written to " + args.write_submission)
        print("held-out dev run: model calls are cached outside the project, in " + str(llm.DEV_CACHE))

    settings = {key: getattr(args, key) for key in ("predictor", "prompt", "model", "fallback_model", "effort", "split", "limit", "samples")}
    coverage["refused_ids"] = sorted(example["example_id"] for example in refused)
    experiment = args.tag or experiment_name(args.prompt, args.split, args.samples, args.limit,
                                             args.gate_rule if args.severity_gate else None, args.effort,
                                             args.fallback_model, args.folds)
    out = run_dir_for(args.model, task.name, experiment)
    if args.limit:
        out = RESULTS / "_smoke" / out.relative_to(RESULTS)
    out.mkdir(parents=True, exist_ok=False)
    write_config(out, task=task.name, split=args.split, model=args.model, prompt=args.prompt, settings=settings,
                 excluded_ids=shown_in_prompt,
                 extra={"severity_gate": args.severity_gate, "gate_rule": args.gate_rule if args.severity_gate else None,
                        "title": tag})
    (out / "predictions.jsonl").write_text(payload, encoding="utf-8")
    (out / "details.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in details), encoding="utf-8")
    (out / "report.json").write_text(json.dumps(
        {"settings": settings, "coverage": coverage, "usage": usage, "report": report}, indent=1), encoding="utf-8")
    (out / "report.txt").write_text(text + "\n", encoding="utf-8")
    print("saved to " + str(out))


if __name__ == "__main__":
    main()
