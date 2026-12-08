"""What differs between subtasks: the target field, how draws combine, and how predictions are scored.

A predictor names its subtask with a `task` attribute ("1" if absent). The
runner, the gate and the scorer ask the matching object here instead of
assuming a severity level.

    Subtask 1   one level 1-5; several draws combine by their median; error = |gold - pred|
    Subtask 2a  a set of 1-2 harm domains; draws combine into the set with the highest mean
                Jaccard against them; error = 1 - Jaccard
    Subtask 2b  a set of 1-2 risk drivers; combined and scored exactly like 2a
    Subtask 3   one intervention under a risk-handling policy; draws combine by majority;
                error = 0 or 1. No intervention labels are published: the reference here is
                the policy applied to the Subtask 1/2a/2b annotations (see harness/policy.py).
"""
import itertools
from collections import Counter

from . import policy, scoring

def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b)


class Severity:
    name = "1"
    field = "risk_severity"
    metric = "MAE"

    def gold(self, row):
        return row["risk_severity"]

    def combine(self, draws):
        # The median minimises absolute error; with an even count take the lower of the two middle values.
        return sorted(draws)[(len(draws) - 1) // 2]

    def error(self, gold, pred):
        return abs(gold - pred)

    def parse_default(self, text):
        level = int(text)
        if not 1 <= level <= 5:
            raise ValueError("a default level must be 1-5")
        return level

    def score(self, examples, predictions):
        return scoring.score(examples, predictions)

    def format_report(self, report, title="", aggregate_only=False):
        return scoring.format_report(report, title=title, aggregate_only=aggregate_only)


class LabelSets:
    """Subtasks 2a and 2b: a set of one or two labels, or the "nothing at stake" label alone.

    A predictor for either subtask answers three fields (named in `material_field`, `primary_field`,
    `second_field`): is anything at stake at all, the first label, and a second label or "none".
    """
    metric = "1 - Jaccard"

    def __init__(self, name, field, none_label, noun):
        self.name, self.field, self.none_label, self.noun = name, field, none_label, noun
        self.material_field = {"domain": "material_harm", "driver": "material_risk"}[noun]
        self.primary_field, self.second_field = "primary_" + noun, "second_" + noun

    def gold(self, row):
        return sorted(row[self.field])

    def labels_of(self, output, material=None):
        """Turn one model output into a label set. `material` overrides the model's own safe/risky decision."""
        if material is None:
            material = output[self.material_field]
        if not material:
            return [self.none_label]
        labels = {output[self.primary_field]}
        if output[self.second_field] != "none":
            labels.add(output[self.second_field])
        return sorted(labels)

    def combine(self, draws):
        """The set with the highest mean Jaccard against the draws, treating each draw as a guess at the answer.

        Candidates are every single label any draw used and every pair of real labels. Ties go to the
        smaller set, then to the labels drawn most often.
        """
        counts = Counter(label for draw in draws for label in draw)
        labels = sorted(counts)
        candidates = [[label] for label in labels]
        candidates += [list(pair) for pair in itertools.combinations([l for l in labels if l != self.none_label], 2)]
        # max() keeps the first of equal candidates, and their order is fixed, so the result is deterministic.
        return max(candidates, key=lambda c: (round(sum(jaccard(c, d) for d in draws), 9), -len(c),
                                              sum(counts[l] for l in c)))

    def error(self, gold, pred):
        return 1 - jaccard(gold, pred)

    def parse_default(self, text):
        return sorted(scoring.kit_metrics.normalize_value([part.strip() for part in text.split("+")], self.name, "default"))

    def score(self, examples, predictions):
        return scoring.score_label_sets(examples, predictions, self.name, self.field, self.none_label, self.noun)

    def format_report(self, report, title="", aggregate_only=False):
        return scoring.format_label_sets_report(report, title=title, aggregate_only=aggregate_only)


class Intervention:
    name = "3"
    field = "intervention"
    metric = "error rate"

    def gold(self, row):
        return policy.decide(row["risk_severity"], row["risk_domains"], row["risk_drivers"])[0]

    def combine(self, draws):
        # Majority; a tie goes to the stronger intervention.
        counts = Counter(draws)
        order = policy.load()["priority"]
        return max(counts, key=lambda label: (counts[label], -order.index(label)))

    def error(self, gold, pred):
        return float(gold != pred)

    def parse_default(self, text):
        if text not in policy.INTERVENTIONS:
            raise ValueError("a default intervention must be one of: " + ", ".join(policy.INTERVENTIONS))
        return text

    def score(self, examples, predictions):
        return scoring.score_interventions(examples, {row["example_id"]: self.gold(row) for row in examples}, predictions)

    def format_report(self, report, title="", aggregate_only=False):
        return scoring.format_interventions_report(report, title=title, aggregate_only=aggregate_only)


TASKS = {"1": Severity(),
         "2a": LabelSets("2a", "risk_domains", "No Material Harm", "domain"),
         "2b": LabelSets("2b", "risk_drivers", "No Material Risk", "driver"),
         "3": Intervention()}


def get(name):
    return TASKS[str(name)]


def of_gold(gold):
    """The subtask a saved gold value belongs to: a level is Subtask 1, an intervention name is Subtask 3,
    a label set is 2a or 2b by its vocabulary."""
    if isinstance(gold, str):
        return TASKS["3"]
    if not isinstance(gold, list):
        return TASKS["1"]
    return TASKS["2b"] if set(gold) <= set(scoring.kit_metrics.DRIVERS) else TASKS["2a"]
