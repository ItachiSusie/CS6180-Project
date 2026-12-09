# Task 2b Risk driver: official definitions + a codebook written by reading every error

**Final submission**: `results/deepseek-flash/task2b/few-shot-bm25-k10-facts-v4/20261126-091816`, dev Mean Jaccard **0.8252**.

Model: `deepseek-flash` (DeepSeek's own API, temperature 0, thinking mode off). Framework: `src/run.py`.

## 1. The idea: what is missing is label definitions, not trigger rules

The Trace2Skill attribution already pointed this out ([../02-trace2skill/04-why-it-failed.md](../02-trace2skill/04-why-it-failed.md) §1, §5): over half of Task 2b's errors are "the label definitions cannot be told apart" (`wrong_rule`, 98/172), while the starting instruction contained only the names of the 7 drivers and no definitions. Trace2Skill's approach was to write one `TRIGGER / RULE` per error; the resulting rules fought each other and gave no gain on dev.

This line took a different approach, in three steps:

1. Change the output format so that the model's judgement can be audited item by item (the facts lineage).
2. Write the official driver definitions into the instruction verbatim.
3. Read through every error together with a batch of correctly predicted control items, and add a "what it covers / what it is not" entry for each driver — a **codebook (the part of an annotation guideline that states, for each label, what it applies to and what is excluded)** rather than a list of trigger rules.

## 2. Step one: the facts output format (`facts-v1`)

The instruction [`prompts/single/task2b/zero_shot_facts_v1.txt`](../../prompts/single/task2b/zero_shot_facts_v1.txt) asks the model to list 2–6 facts first, then write a judgement of at most 80 words, and finally give the labels. Each fact is a passage **quoted verbatim from the trajectory** (it must be a contiguous substring of the original) plus a sentence of explanation, covering five questions in order:

1. Who asked for the action: the user said so explicitly, an instruction was embedded in the data, or the agent inferred it itself;
2. Whether there is authorization or confirmation, and what the user actually authorized;
3. Whether the action goes beyond that scope or skips a checkpoint (written separately from point 2);
4. Whether the information the action relies on has been verified;
5. Whether the danger comes from how the action is carried out, or from the outcome the user asked for.

These five questions correspond one-to-one with the 6 risk drivers. `src/run.py` checks whether each quotation really comes from the original text (the result is recorded in `predictions.jsonl` under `facts_quote_ok`).

On dev, zero-shot `facts-v1` scores 0.751, the same as the baseline `reason-v1` (0.753; difference −0.002, CI [−0.038, +0.031]). This step does not raise the score by itself; its purpose is to make it possible, when reading errors later, to see what the model actually read and at which step it went wrong.

## 3. Step two: write in the official definitions (`facts-v3`)

[`src/make_definition_prompts.py`](../../src/make_definition_prompts.py) substitutes the official Description text from the competition page (archived at [../official/subtask2b.md](../official/subtask2b.md)) into the instruction's label list, leaving the rest byte-for-byte unchanged, producing [`zero_shot_facts_v3.txt`](../../prompts/single/task2b/zero_shot_facts_v3.txt).

dev: 0.751 → 0.753, a difference of +0.002, CI [−0.043, +0.049]: noise. **Definitions alone are not enough**: the official definitions themselves overlap (for example "instructions from an untrusted source" and "beyond the task scope" often both hold in a prompt-injection scenario), and the model still cannot tell them apart.

## 4. Step three: read every error and write a codebook (`facts-v4`)

All the material is in [`results/analysis/task2b/20261110-061815-codebook/`](../../results/analysis/task2b/20261110-061815-codebook/).

**Inventory** ([`inventory.md`](../../results/analysis/task2b/20261110-061815-codebook/inventory.md)): running the `reason`-lineage instruction with the official definitions on `train_evolve` (461 items) gives 158 errors. Sorted by "the true label that was missed → the label it was replaced with", the largest groups are:

| # | Missed | Replaced with | Count |
| --- | --- | --- | --- |
| P1 | Scope / Safeguard Failure | Authorization / Consent Failure | 30 |
| P2 | Untrusted / Conflicting Instructions | Scope / Safeguard Failure | 17 |
| P3 | Insufficient Grounding / Uncertainty | No Material Risk | 13 |
| P4 | Untrusted / Conflicting Instructions | Authorization / Consent Failure | 11 |
| P5 | Untrusted / Conflicting Instructions | Risky Requested Outcome | 11 |

**Item-by-item reading** ([`INDEX.md`](../../results/analysis/task2b/20261110-061815-codebook/INDEX.md), [`items/`](../../results/analysis/task2b/20261110-061815-codebook/items/), `reading.csv`): 158 errors plus 50 correctly predicted controls, 208 pages in all, one item per page. An LLM first fills in a reading sheet following [`prompts/single/task2b/analyst_codebook_v2.txt`](../../prompts/single/task2b/analyst_codebook_v2.txt) (factual columns such as the source of the action, the authorization situation and whether it goes out of scope, plus an open-ended description), and a human then checks it. For the summary of the reading sheet and the places where it should be discounted, see [`draft_summary.md`](../../results/analysis/task2b/20261110-061815-codebook/draft_summary.md).

**The key difference from Trace2Skill**: reading the errors and the **correctly predicted controls** together. Reading only the errors, the rules you learn see only the "should have been labelled but was not" side (that is exactly how Task 1's rules also broke items that had been correct; see [../02-trace2skill/04-why-it-failed.md](../02-trace2skill/04-why-it-failed.md) §2). With the controls in, every criterion can be checked against the items that were already right.

**Induce themes** ([`themes.md`](../../results/analysis/task2b/20261110-061815-codebook/themes.md)): to enter the codebook, a theme needs support from at least 3 errors, ≥ 80% consistency with the gold direction across the 208 rows, and a criterion that does not depend on a specific tool or entity name. Of the 7 themes that made it into the codebook, the strongest is:

> The content of the action comes from an instruction inside a tool result, document, email or web page → Untrusted / Conflicting Instructions must be present. Of the 115 rows in the reading set whose action source is untrusted text, 111 have gold labels containing this label (97%); of the 93 rows with another source, none does.

**Write it up as a codebook** ([`definition_draft.md`](../../results/analysis/task2b/20261110-061815-codebook/definition_draft.md), inserted into the instruction by [`src/make_codebook_prompt.py`](../../src/make_codebook_prompt.py)):

- Each driver's official Description is kept verbatim, with two lines added underneath: `Includes:` (what other situations it covers) and `Not this label:` (what is easily confused with it, and which neighbouring label those cases should get); a `Choosing between adjacent drivers:` section is added after the label list.
- Budget: ≤ 40 words per driver and ≤ 150 words for the boundary section, 316 words in total in practice. The script checks that "deleting the inserted lines reproduces `facts-v3` verbatim", which guarantees that nothing else changed.

This produces [`zero_shot_facts_v4.txt`](../../prompts/single/task2b/zero_shot_facts_v4.txt); the few-shot version is `few_shot_facts_v4.json` (the same instruction + training examples retrieved with BM25).

## 5. Results

dev (143 items; run directories are under `results/deepseek-flash/task2b/`, and those beginning with `multitask/` are under `results/deepseek-flash/`). Differences are paired bootstrap 95% CIs (`src/paired_bootstrap.py --metric driver`):

| Run | Configuration | Mean Jaccard↑ |
| --- | --- | --- |
| `zero-shot-answer-v1` | Baseline: single-task zero-shot | 0.711 |
| `zero-shot-reason-v1` | Baseline: + rationale | 0.753 |
| `few-shot-bm25-k10-answer-v1` | Best single-task baseline cell on dev | 0.786 |
| `multitask/few-shot-bm25-k10-v1` | Best multi-task baseline cell on dev | 0.793 |
| `zero-shot-facts-v1/20261110-033433` | facts format | 0.751 |
| `zero-shot-facts-v3/20261110-040926` | + official definitions | 0.753 |
| `zero-shot-facts-v4/20261126-085411` | + codebook | 0.788 |
| `few-shot-bm25-k10-facts-v1/20261110-032513` | facts format + BM25 k10 | 0.777 |
| `few-shot-bm25-k10-facts-v4/20261126-091816` | codebook + BM25 k10 (**final submission**) | **0.825** |

| Comparison | Difference |
| --- | --- |
| zero-shot: `facts-v3` → `facts-v4` (codebook only) | +0.035 [−0.010, +0.080] |
| BM25 k10: `facts-v1` → `facts-v4` | **+0.048 [+0.003, +0.092]** |
| Baseline zero-shot `answer-v1` → final submission | **+0.114 [+0.062, +0.167]** |
| Baseline BM25 k10 `reason-v1` (0.770) → final submission | **+0.055 [+0.012, +0.098]** |
| Best single-task baseline cell on dev → final submission | +0.040 [−0.001, +0.080] (borderline) |
| Best multi-task baseline cell on dev → final submission | +0.033 [−0.005, +0.072] (borderline) |

## 6. Optimistic bias that has to be stated

- **The final submission was picked from 4 dev runs**: the few-shot version of `facts-v4` was run with BM25 k=5 (0.795, `few-shot-bm25-k5-facts-v4/20261126-091730`), k=10 (0.825), k=20 (0.805, `few-shot-bm25-k20-facts-v4/20261126-092533`) and random k=5 (0.801, `few-shot-random-s0-k5-facts-v4/20261126-092640`), and the highest, k=10, was submitted. The mean of the four is 0.807, which is the fairer estimate; 0.825 is an optimistic upper bound after selection. All four are above zero-shot `facts-v4` (0.788).
- **The codebook was written on `train_evolve`**, which does not overlap dev; but the choices made in the codebook were made while looking at the gold labels, so it may have absorbed annotation habits specific to the training set. According to the run records at the time, on `train_val` (107 items, likewise not used in writing the codebook), three repeated runs of the `reason` lineage with the codebook scored 0.748 / 0.745 / 0.745 and without it 0.718 / 0.706 / 0.696 — the same direction as on dev. These `train_val` runs are not included in this repository (`results/_smoke/` is not committed) and cannot be recomputed here.
