"""Predictors. Each module exposes a `Predictor` class with:

    fit(pool)            learn from labelled examples (may be a no-op)
    request(example)     -> {"system": str, "user": str, "schema": dict}
    parse(output)        -> the prediction: a severity 1..5, or for 2a/2b a sorted list of 1-2 labels
    task                 optional subtask name, "1" (default), "2a" or "2b"; see harness/tasks.py

`pool` never contains the examples being scored: for --split dev it is the
training set, for --split cv it is the other folds.
"""
