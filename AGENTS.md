# AGENTS.md — working conventions

Conventions for agents working in this repository. For the project's own plan, commands and data versions, see [README.md](README.md).

## Language and terminology

The repository is being moved to English. Write all new prose in English.

- The front page has two language versions: English [README.md](README.md) (for outside readers, and what GitHub shows by default) and Chinese [README.zh-CN.md](README.zh-CN.md). **If you change one, you must change the other to match.** The Chinese version is a mirror of the English one; no other file has a Chinese mirror.
- `docs/02-trace2skill/`, `docs/03-final-methods/`, `docs/04-results.md` and the hand-written files under `results/` are English.
- `docs/01-baseline/` is still Chinese and is being translated. Until it is done, edit those files in whichever language they are already in rather than leaving one file half-translated.
- Generated files (`results/comparison*.md`, `results/SUMMARY.md`, every `report.html`) are still Chinese because the text lives in `src/compare.py`, `src/make_summary.py` and the two HTML templates. Do not hand-edit them; change the generator and regenerate.
- **The first time a technical term appears, give it in full and explain it in one sentence**; an abbreviation is fine afterwards. For example: "out-of-distribution (OOD: the test distribution differs from the training or evolution distribution)".
- Spell out abbreviations (OOD, ID, SoP, OOF, …) on first use; do not assume the reader already knows them.
- Do not invent shorthand without defining it — either write it out ("a single non-interactive LLM call" / "single-pass") or define it on the spot.

## Numbers and citations

- When citing a number from outside material (a paper, a benchmark, a log), say where it comes from (section number, table number, file path); never give an unsourced estimate.
- Every score from this project must be recomputable with `src/evaluate.py`; state the run_id in the write-up.

## Project conventions (summary; the README is authoritative)

- Keys live only in the local `.env` and are never committed.
- A prompt that has been used for an official run is never modified; to change it, create a new version number and start a new run.
- Every run writes into a new `run_id` directory and never overwrites older results.
- An official run's `raw_responses.jsonl` (the raw response of every API call) is committed along with the run directory, so that the token usage and the parsed results stay auditable; only `messages.jsonl.gz` is left out, for size.
- Runs from `harness/` have no `raw_responses.jsonl`: the per-item results are in `details.jsonl` and the usage in `report.json`. For the directory naming, see the "Runs from `harness/`" section of `results/README.md`.
- dev scores and train-CV (5-fold cross-validation on the training set) scores are never compared in the same column.
