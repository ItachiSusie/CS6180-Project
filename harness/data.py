"""Load the AgentRisk kit data and build frozen, group-disjoint CV folds.

All paths of the harness live here. They follow the repository layout:

    data/raw/                        train.jsonl, dev.jsonl (inputs + labels), split_manifest.jsonl
    data/splits/train_cv5_folds.json the frozen 5 folds
    data/official/starting-kit-*/    the organisers' metrics.py and labels.json, read at run time
    data/policies/                   Subtask 3 policies
    prompts/single/<task>/<name>.md  prompts
    results/<model>/<task>/<experiment>/<run_id>/   one folder per run (see run_dir_for)
"""
import datetime
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "raw"
FOLDS_FILE = ROOT / "data" / "splits" / "train_cv5_folds.json"
N_FOLDS = 5
PROMPTS = ROOT / "prompts" / "single"
KIT = ROOT / "data" / "official" / "starting-kit-20261124"
POLICIES = ROOT / "data" / "policies"
RESULTS = ROOT / "results"
CARDS_DIR = RESULTS / "analysis" / "task1" / "fact-cards"
REVIEW_DIR = RESULTS / "analysis" / "task1" / "review-3v4" / "undated"
# One folder per subtask. Subtask 3 holds the facts prompts and the monitor-feedback prompts.
PROMPT_FOLDERS = ("task1", "task2a", "task2b", "task3")


# --- result folders -------------------------------------------------------------------------------
# Naming (plan section 4.2): results/<model>/<task>/<strategy>-<lineage>-v<N>[-<split>][-<extras>]/<run_id>/

def model_dir(model):
    """Folder name of a model: claude-opus-4-8 stays; OpenRouter "vendor/name@Provider" -> "name-openrouter"."""
    if "/" in model:
        return model.split("/")[-1].split("@")[0] + "-openrouter"
    return model


def lineage_version(prompt_name):
    """'rubric_v2' -> 'rubric-v2', 'rubric_v2_zs' -> 'rubric-v2zs', 'zero_shot_facts_v4' -> 'facts-v4'."""
    name = prompt_name[len("zero_shot_"):] if prompt_name.startswith("zero_shot_") and prompt_name != "zero_shot_v0" else prompt_name
    lineage, _, version = name.rpartition("_v")
    return "{}-v{}".format(lineage.replace("_", "-"), version.replace("_", ""))


def strategy(prompt):
    """The part after '@' ('tfidf-k10', 'random-k10', 'fixed-k5') -> 'zero-shot' / 'few-shot-<method>-k<N>'.

    "fixed" reads a selection frozen elsewhere (AGENTRISK_FIXED_SELECTION); it is named after that file,
    so the BM25 selection data/fewshot/bm25_dev_top10.json gives "few-shot-bm25-k10".
    """
    if "@" not in prompt:
        return "zero-shot"
    method, k = prompt.split("@", 1)[1].rsplit("-k", 1)
    if method == "fixed":
        stem = Path(os.environ.get("AGENTRISK_FIXED_SELECTION", "fixed")).stem
        method = ("bm25-action" if stem.startswith("bm25_action") else "bm25" if stem.startswith("bm25")
                  else "random-s" + stem[len("random_seed"):].split("_")[0] if stem.startswith("random_seed") else "fixed")
    return "few-shot-{}-k{}".format(method, k)


def experiment_name(prompt, split, samples=1, limit=None, gate_rule=None, effort=None, fallback=(), folds=None):
    parts = [strategy(prompt), lineage_version(prompt.split("@")[0])]
    parts.append({"cv": "traincv", "train": "train", "dev": None}[split])
    if samples and samples > 1:
        parts.append("samples{}".format(samples))
    if folds:
        parts.append("folds" + "".join(str(f) for f in sorted(folds)))
    if limit:
        parts.append("limit{}".format(limit))
    if gate_rule:
        parts.append("sevgate-" + gate_rule)
    if effort:
        parts.append("effort-" + effort)
    if fallback:
        parts.append("fb-" + "+".join(model_dir(m) for m in fallback))
    return "-".join(p for p in parts if p)


def new_run_id():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def run_dir_for(model, task, experiment, run_id=None):
    """results/<model>/task<task>/<experiment>/<run_id>/ (not created)."""
    return RESULTS / model_dir(model) / ("task" + task) / experiment / (run_id or new_run_id())


def resolve_run(ref):
    """A run folder from a path, or from its original run name (looked up in origin.json).

    Lets the original commands keep working, e.g. `python -m harness.compare zero_shot-zero_shot_v0-opus-4-8-cv ...`.
    """
    path = Path(ref)
    for candidate in (path, ROOT / path):
        if candidate.is_dir():
            return candidate.resolve()
    hits = [p.parent for p in RESULTS.glob("*/*/*/*/origin.json")
            if json.loads(p.read_text(encoding="utf-8")).get("original_run") == ref]
    if len(hits) != 1:
        raise FileNotFoundError("run {!r}: {} under {}".format(ref, "several matches" if hits else "no folder or origin.json match", RESULTS))
    return hits[0]


def write_config(out, *, task, split, model, prompt, settings, excluded_ids=(), extra=None):
    """config.json in the layout src/evaluate.py reads (data_file, task, split, run_id, ...)."""
    task_key = "task" + task
    config = {
        "run_id": out.name,
        "task": task_key,
        "split": {"cv": "train-cv", "train": "train", "dev": "dev"}[split],
        "data_file": "data/raw/dev.jsonl" if split == "dev" else "data/raw/train.jsonl",
        "model": model,
        "harness": "harness",
        "prompt": prompt,
        "excluded_ids": sorted(excluded_ids),
        "settings": settings,
    }
    name = prompt.split("@")[0]
    try:
        path = prompt_file(name)
        config["prompt_file"] = str(path.relative_to(ROOT))
        config["prompt_sha256"] = hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()  # text with LF line ends
    except FileNotFoundError:
        pass
    if task_key == "task3":
        config["reference_file"] = ("data/task3/dev_intervention_labels.jsonl" if split == "dev"
                                    else "data/task3/train_intervention_reference.jsonl")
    config.update(extra or {})
    (out / "config.json").write_text(json.dumps(config, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return config


def prompt_file(name):
    """The file of a prompt, looked up by name in the subtask folders: prompts/<task>/<name>.md.

    A prompt is named without its folder ("rubric_v2"), so run tags and saved
    settings stay the same wherever the file is filed. Names are unique across the folders. A
    prompt's list of calibration cases, if it has one, is next to it: .with_suffix(".examples.json").
    """
    found = [PROMPTS / folder / (name + ".md") for folder in PROMPT_FOLDERS]
    found = [path for path in found if path.exists()]
    if len(found) != 1:
        raise FileNotFoundError("prompt {!r}: {} under {}".format(
            name, "found in several task folders" if found else "no such file", PROMPTS / "<task>"))
    return found[0]


def read_jsonl(path):
    with Path(path).open(encoding="utf-8-sig") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _groups():
    return {row["example_id"]: row["scenario_group"] for row in read_jsonl(DATA / "split_manifest.jsonl")}


def load_train():
    """568 labelled examples, each with its scenario_group."""
    groups = _groups()
    return [dict(row, scenario_group=groups[row["example_id"]]) for row in read_jsonl(DATA / "train.jsonl")]


def load_dev():
    """143 dev examples with the public dev labels (data/raw/dev.jsonl holds inputs and labels together)."""
    groups = _groups()
    return [dict(row, scenario_group=groups[row["example_id"]]) for row in read_jsonl(DATA / "dev.jsonl")]


def load_folds():
    """example_id -> fold index for the training set.

    Folds keep every scenario group together (a risky trajectory and its safe
    twin never straddle folds) and are stratified by severity. They are written
    once and then reused, so every experiment is scored on identical splits.
    """
    if FOLDS_FILE.exists():
        return json.loads(FOLDS_FILE.read_text(encoding="utf-8"))["folds"]
    from sklearn.model_selection import StratifiedGroupKFold

    train = load_train()
    labels = [row["risk_severity"] for row in train]
    groups = [row["scenario_group"] for row in train]
    splitter = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=0)
    folds = {}
    for index, (_, held_out) in enumerate(splitter.split(train, labels, groups)):
        for i in held_out:
            folds[train[i]["example_id"]] = index
    FOLDS_FILE.write_text(json.dumps({"n_folds": N_FOLDS, "seed": 0, "folds": folds}, indent=1), encoding="utf-8")
    return folds


def evaluation_sets(split):
    """Yield (name, pool, examples): `pool` is the labelled data a predictor may learn from.

    dev: pool = all of train, examples = dev.
    cv:  one set per fold; pool = the other folds, examples = the held-out fold.
    """
    train = load_train()
    if split == "dev":
        yield "dev", train, load_dev()
    elif split == "cv":
        folds = load_folds()
        for index in range(N_FOLDS):
            yield ("fold{}".format(index),
                   [row for row in train if folds[row["example_id"]] != index],
                   [row for row in train if folds[row["example_id"]] == index])
    else:
        raise ValueError("Unknown split: " + split)


def subsample(examples, limit):
    """Deterministic pseudo-random subset, stable across runs and machines."""
    if not limit or limit >= len(examples):
        return examples
    ranked = sorted(examples, key=lambda row: hashlib.sha256(row["example_id"].encode()).hexdigest())
    return ranked[:limit]
