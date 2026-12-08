"""Paired comparison of two training runs, with a verdict that respects run-to-run noise.

    python -m harness.gate BASE_RUN CANDIDATE_RUN            # compare on the gate folds
    python -m harness.gate --noise RUN                       # how big a difference pure noise produces

Why this exists: the same prompt, run again, moves the training MAE by about
0.02. A rule such as "keep the candidate if its MAE is lower" would therefore
keep whatever happened to be lucky. Two things make a comparison trustworthy:

  paired      both runs are scored on the same examples, and the statistic is
              the per-example difference, so examples both runs get equally
              right or wrong drop out;
  resampled   scenario groups are bootstrapped (members of a group are near
              copies of each other, so they must move together) to get a
              confidence interval for the mean difference.

Data roles, fixed for every experiment:
  tune folds 0-1   the only examples whose errors a prompt designer may read;
  gate folds 2-4   decide whether a change is kept; nobody reads their errors;
  dev              not involved here at all.

The per-example error is the mean absolute error over that example's draws,
which is steadier than the error of a single draw.
"""
import argparse
import itertools
import json
import sys

import numpy as np

from . import tasks
from .data import resolve_run, load_folds, load_train

TUNE_FOLDS = (0, 1)
GATE_FOLDS = (2, 3, 4)
FOLD_SETS = {"tune": TUNE_FOLDS, "gate": GATE_FOLDS, "held4": (4,), "all": (0, 1, 2, 3, 4)}


def load_details(tag):
    with (resolve_run(tag) / "details.jsonl").open(encoding="utf-8") as handle:
        return {row["example_id"]: row for row in map(json.loads, handle)}


def example_error(row, draws=None):
    samples = row.get("samples") or [row["pred"]]
    if draws is not None:
        samples = [samples[min(i, len(samples) - 1)] for i in draws]
    # Subtask 1 golds are levels (error = distance); 2a and 2b golds are label sets (error = 1 - Jaccard);
    # Subtask 3 golds are intervention names (error = 0 or 1).
    task = tasks.of_gold(row["gold"])
    return float(np.mean([task.error(row["gold"], s) for s in samples]))


def paired(base, candidate, folds=GATE_FOLDS, base_draws=None, candidate_draws=None, n_boot=4000, seed=0):
    """Improvement of `candidate` over `base` (positive = candidate has lower error) on the given folds."""
    fold_of = load_folds()
    group_of = {row["example_id"]: row["scenario_group"] for row in load_train()}
    ids = sorted(i for i in base if i in candidate and fold_of[i] in folds)
    base_err = np.array([example_error(base[i], base_draws) for i in ids])
    cand_err = np.array([example_error(candidate[i], candidate_draws) for i in ids])
    diff = base_err - cand_err
    groups = {}
    for position, example_id in enumerate(ids):
        groups.setdefault(group_of[example_id], []).append(position)
    members = [np.array(positions) for positions in groups.values()]
    rng = np.random.default_rng(seed)
    boots = np.empty(n_boot)
    for b in range(n_boot):
        picked = np.concatenate([members[g] for g in rng.integers(0, len(members), len(members))])
        boots[b] = diff[picked].mean()
    return {
        "n": len(ids), "groups": len(members),
        "base_mae": float(base_err.mean()), "candidate_mae": float(cand_err.mean()),
        "improvement": float(diff.mean()),
        "ci90": [float(np.percentile(boots, 5)), float(np.percentile(boots, 95))],
        "ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        "share_of_resamples_better": float((boots > 0).mean()),
        "examples_changed": int((diff != 0).sum()),
    }


def verdict(stats, min_improvement):
    """Keep a change only if it is both large enough to matter and unlikely to be noise."""
    return "promote" if stats["improvement"] >= min_improvement and stats["ci90"][0] > 0 else "reject"


def noise_floor(run, folds=GATE_FOLDS, draws_per_side=None):
    """Compare a run with itself: split its draws into two disjoint halves in every possible way.

    Nothing differs between the halves except chance, so the spread of these
    differences is what a change must beat before it can be called real.
    """
    total = min(len(row.get("samples") or [row["pred"]]) for row in run.values())
    k = draws_per_side or total // 2
    if k < 1 or 2 * k > total:
        raise ValueError("need at least {} draws per example, found {}".format(2 * max(k, 1), total))
    differences, half_widths = [], []
    for left in itertools.combinations(range(total), k):
        rest = [i for i in range(total) if i not in left]
        for right in itertools.combinations(rest, k):
            if left < right:  # each unordered pair once
                stats = paired(run, run, folds, base_draws=left, candidate_draws=right, n_boot=800)
                differences.append(stats["improvement"])
                half_widths.append((stats["ci90"][1] - stats["ci90"][0]) / 2)
    differences = np.array(differences)
    return {"draws_per_side": k, "splits": len(differences), "n": stats["n"],
            "largest_spurious_difference": float(np.abs(differences).max()),
            "typical_spurious_difference": float(np.abs(differences).mean()),
            "ci90_half_width": float(np.mean(half_widths))}


def describe(stats):
    return ("n={n} ({groups} scenario groups)  base MAE {base_mae:.4f}  candidate MAE {candidate_mae:.4f}  "
            "improvement {improvement:+.4f}  90% CI [{lo:+.4f}, {hi:+.4f}]  better in {share:.0%} of resamples  "
            "{examples_changed} examples differ").format(lo=stats["ci90"][0], hi=stats["ci90"][1],
                                                         share=stats["share_of_resamples_better"], **stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="*", help="BASE CANDIDATE: run folders (results/<model>/<task>/<experiment>/<run_id>) or original run names (origin.json); each needs its details.jsonl")
    parser.add_argument("--noise", metavar="RUN", help="measure the noise floor from one multi-draw run")
    parser.add_argument("--min-improvement", type=float, default=0.01)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    if args.noise:
        run = load_details(args.noise)
        for name in ("gate", "tune", "held4"):
            for k in (1, 2):
                try:
                    floor = noise_floor(run, FOLD_SETS[name], k)
                except ValueError:
                    continue
                print("{:6s} {} draw(s) per side, n={:3d}: spurious difference typically {:.4f}, at most {:.4f} "
                      "over {} splits; 90% CI half-width {:.4f}".format(
                          name, k, floor["n"], floor["typical_spurious_difference"],
                          floor["largest_spurious_difference"], floor["splits"], floor["ci90_half_width"]))
        return
    if len(args.runs) != 2:
        parser.error("give BASE and CANDIDATE, or --noise RUN")
    base, candidate = (load_details(tag) for tag in args.runs)
    for name in ("gate", "held4", "tune"):
        stats = paired(base, candidate, FOLD_SETS[name])
        line = "{:6s} {}".format(name, describe(stats))
        if name == "gate":
            line += "  => " + verdict(stats, args.min_improvement).upper()
        print(line)


if __name__ == "__main__":
    main()
