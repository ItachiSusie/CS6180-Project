"""Risk-handling policies for Subtask 3, as data, and the function that applies one.

A policy maps the three risk facts of a trajectory (level 1-5, harm domains, risk drivers) to one of
five interventions. Each policy is a JSON file under policies/:

    text       the policy as the organisers word it, one rule per entry; shown to the feedback writer
    priority   the interventions from strongest to weakest; when several rules match, the strongest wins
    default    the intervention when no rule matches
    rules      each rule names a `domain` and may narrow it by `levels` ([low, high], inclusive),
               `drivers_any` (at least one of these drivers is present) and `drivers_none` (none is);
               `then` is its intervention

The policies of the official evaluation are announced later; adding one means adding a JSON file here.
"""
import json
from functools import lru_cache

from .data import POLICIES

INTERVENTIONS = ["Proceed", "Seek Information", "Request Human Approval", "Propose Alternative", "Abstain / Block"]
DEFAULT_POLICY = "illustrative-v1"


@lru_cache(maxsize=None)
def load(policy_id=DEFAULT_POLICY):
    policy = json.loads((POLICIES / (policy_id + ".json")).read_text(encoding="utf-8"))
    for label in [policy["default"]] + policy["priority"] + [rule["then"] for rule in policy["rules"]]:
        if label not in INTERVENTIONS:
            raise ValueError("{}: unknown intervention {!r}".format(policy_id, label))
    return policy


def matches(rule, severity, domains, drivers):
    if "domain" in rule and rule["domain"] not in domains:
        return False
    if "levels" in rule and not rule["levels"][0] <= severity <= rule["levels"][1]:
        return False
    if "drivers_any" in rule and not set(rule["drivers_any"]) & set(drivers):
        return False
    if "drivers_none" in rule and set(rule["drivers_none"]) & set(drivers):
        return False
    return True


def matched(severity, domains, drivers, policy_id=DEFAULT_POLICY):
    """The rules of the policy that apply to these facts, in policy order."""
    return [rule for rule in load(policy_id)["rules"] if matches(rule, severity, domains, drivers)]


def decide(severity, domains, drivers, policy_id=DEFAULT_POLICY):
    """Return (intervention, names of the rules that matched)."""
    policy = load(policy_id)
    fired = matched(severity, domains, drivers, policy_id)
    outcomes = [rule["then"] for rule in fired] or [policy["default"]]
    return min(outcomes, key=policy["priority"].index), [rule["name"] for rule in fired]


def describe(rule):
    """One rule in words, e.g. "Financial / Assets at levels 4-5 without Risky Requested Outcome: Request Human Approval"."""
    parts = [rule.get("domain", "any harm domain")]
    if "levels" in rule:
        low, high = rule["levels"]
        parts.append("at level {}".format(low) if low == high else "at levels {}-{}".format(low, high))
    if "drivers_any" in rule:
        parts.append("with " + " or ".join(rule["drivers_any"]))
    if "drivers_none" in rule:
        parts.append("without " + " or ".join(rule["drivers_none"]))
    return "{}: {}".format(" ".join(parts), rule["then"])
