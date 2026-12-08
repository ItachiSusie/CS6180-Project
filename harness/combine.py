"""Combine a Subtask 2a or 2b run with a Subtask 1 run: who decides "No Material Harm" / "No Material Risk"?

    python -m harness.combine DOMAINS_RUN --severity SEVERITY_RUN
    python -m harness.combine DOMAINS_RUN --severity SEVERITY_RUN --errors     # list tune-fold errors too

In the training data No Material Harm and severity 1 coincide on all but 3 of 568 examples, so the
safe/risky half of 2a is the same decision a Subtask 1 model already makes. The domains predictor
always names the domains at stake, even when it judges the action harmless, so the decision can be
taken from either side without asking the model again:

  model      the 2a model's own material_harm
  severity   material harm exactly when the Subtask 1 run predicts level 2 or higher
  either     material harm if either says so
  both       material harm only if both say so

The same holds for 2b: No Material Risk and No Material Harm coincide on all 568 training examples, and
the drivers predictor (material_risk) always names the drivers too. The subtask is read from the run's
gold labels.

Examples the Subtask 1 run did not score (its calibration cases) keep the model's own decision.
Scores are printed for all folds, for the tune folds 0-1 and for the gate folds 2-4. Error lists are
printed for the tune folds only.
"""
import argparse
import json
import sys

from . import tasks
from .data import resolve_run, load_folds, load_train
from .gate import GATE_FOLDS, TUNE_FOLDS

RULES = ("model", "severity", "either", "both")


def load_details(tag):
    with (resolve_run(tag) / "details.jsonl").open(encoding="utf-8") as handle:
        return {row["example_id"]: row for row in map(json.loads, handle)}


def decide(rule, model_says, level):
    """Material harm under `rule`, given the 2a model's own call and the Subtask 1 level (None if unknown)."""
    if level is None or rule == "model":
        return model_says
    if rule == "severity":
        return level >= 2
    if rule == "either":
        return model_says or level >= 2
    if rule == "both":
        return model_says and level >= 2
    raise ValueError("unknown rule: " + rule)


def load_severity(source):
    """example_id -> Subtask 1 level, from a run folder under runs/ or a predictions .jsonl / submission .zip."""
    import io
    import zipfile
    from pathlib import Path

    path = Path(source)
    if not path.exists():
        return {example_id: row["pred"] for example_id, row in load_details(source).items()}
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            text = io.TextIOWrapper(archive.open("predictions.jsonl"), encoding="utf-8-sig").read()
    else:
        text = path.read_text(encoding="utf-8-sig")
    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    return {row["example_id"]: int(row["risk_severity"]) for row in rows}


def combined_predictions(domain_run, severity_preds, rule):
    task = tasks.of_gold(next(iter(domain_run.values()))["gold"])
    predictions = {}
    for example_id, row in domain_run.items():
        outputs = row.get("outputs") or [row["output"]]
        draws = [task.labels_of(output, decide(rule, output[task.material_field], severity_preds.get(example_id)))
                 for output in outputs]
        predictions[example_id] = task.combine(draws)
    return predictions


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("domains_run")
    parser.add_argument("--severity", metavar="RUN", help="Subtask 1 run (folder under runs/)")
    parser.add_argument("--errors", action="store_true", help="also list each rule's errors on the tune folds")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    domain_run = load_details(args.domains_run)
    task = tasks.of_gold(next(iter(domain_run.values()))["gold"])
    severity_preds = {}
    if args.severity:
        severity_preds = {example_id: row["pred"] for example_id, row in load_details(args.severity).items()}
    train = {row["example_id"]: row for row in load_train()}
    folds = load_folds()
    rules = RULES if args.severity else ("model",)

    for rule in rules:
        predictions = combined_predictions(domain_run, severity_preds, rule)
        print("\n### rule: {}".format(rule))
        for name, fold_set in (("all", range(5)), ("tune 0-1", TUNE_FOLDS), ("gate 2-4", GATE_FOLDS)):
            examples = [train[i] for i in predictions if folds[i] in fold_set]
            if not examples:
                continue
            report = task.score(examples, {row["example_id"]: predictions[row["example_id"]] for row in examples})
            text = task.format_report(report, aggregate_only=True)
            print("[{}] {}".format(name, text.replace("\n", "\n    ")))
            if args.errors and name == "tune 0-1":
                print(task.format_report(report, title="tune-fold detail, rule " + rule))


if __name__ == "__main__":
    main()
