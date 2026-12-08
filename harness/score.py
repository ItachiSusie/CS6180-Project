"""Score any predictions file (JSONL, or a submission ZIP) against the public labels.

    python -m harness.score baseline_submission.zip
    python -m harness.score runs/<tag>/predictions.jsonl --split train
    python -m harness.score submission.zip --task 2a
    python -m harness.score submission.zip --task 2b

The file may cover only part of the split; it is scored on the IDs it contains.
"""
import argparse
import io
import json
import sys
import zipfile

from .data import load_dev, load_train
from . import tasks
from .scoring import kit_metrics, normalize_intervention


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("predictions")
    parser.add_argument("--split", choices=["dev", "train"], default="dev")
    parser.add_argument("--task", choices=["1", "2a", "2b", "3"], default="1")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    if zipfile.is_zipfile(args.predictions):
        with zipfile.ZipFile(args.predictions) as archive:
            lines = io.TextIOWrapper(archive.open("predictions.jsonl"), encoding="utf-8-sig").read().splitlines()
    else:
        with open(args.predictions, encoding="utf-8-sig") as handle:
            lines = handle.read().splitlines()
    rows = [json.loads(line) for line in lines if line.strip()]
    task = tasks.get(args.task)
    if args.task == "1":
        predictions = {row["example_id"]: kit_metrics.normalize_label(row[task.field], "1") for row in rows}
    elif args.task == "3":
        predictions = {row["example_id"]: normalize_intervention(row[task.field]) for row in rows}
    else:
        predictions = {row["example_id"]: sorted(kit_metrics.normalize_value(row[task.field], args.task, row["example_id"]))
                       for row in rows}

    labelled = load_dev() if args.split == "dev" else load_train()
    examples = [row for row in labelled if row["example_id"] in predictions]
    unknown = set(predictions) - {row["example_id"] for row in labelled}
    if unknown:
        sys.exit("{} prediction IDs are not in the {} split, e.g. {}".format(len(unknown), args.split, sorted(unknown)[:3]))
    if len(examples) < len(labelled):
        print("note: scoring {} of {} {} examples\n".format(len(examples), len(labelled), args.split))
    # Dev is a held-out check: aggregate numbers only, no per-example error list.
    print(task.format_report(task.score(examples, predictions), title=args.predictions, aggregate_only=args.split == "dev"))


if __name__ == "__main__":
    main()
