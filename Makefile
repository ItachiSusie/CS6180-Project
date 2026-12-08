# CS6180 Project — one entry point per stage. Run `make` for the list.
PY       := .venv/bin/python

.PHONY: help validate compare single-prompts single-dev single-compare summary

help:
	@echo 'make validate   offline: compile src, run unit tests, dry-run dev zero-shot + few-shot'
	@echo 'make compare    regenerate results/comparison.md AND comparison.html (multi-task)'
	@echo ''
	@echo 'single-task (TASK=task1|task2a|task2b, docs/01-baseline/single-task/):'
	@echo 'make single-prompts  generate that task'"'"'s answer-v1 / reason-v1 prompts from zero_shot_v1.txt'
	@echo 'make single-dev      run its dev cells (zero-shot + bm25/random k=3/5/10, both lineages)'
	@echo 'make single-compare  regenerate results/comparison-<task>.md'
	@echo 'make summary         regenerate results/SUMMARY.md (the three main tables)'

validate:
	$(PY) -m compileall -q src
	$(PY) -m unittest discover -s tests -q
	$(PY) src/run.py --strategy zero-shot --version v1 --dry-run | head -1
	$(PY) src/run.py --strategy few-shot --selection bm25 --k 10 --version v1 --dry-run | head -1

compare:
	$(PY) src/compare.py
	$(PY) src/compare_html.py

# ---- single-task (docs/01-baseline/single-task/) -------------------------------------------------
TASK ?= task1
CONC ?= 8

single-prompts:
	$(PY) src/make_single_prompts.py --task $(TASK)
	$(PY) src/make_single_prompts.py --task $(TASK) --check

single-dev:
	@test -n "$$DEEPSEEK_API_KEY" || { echo 'load the key first: set -a; . ./.env; set +a'; exit 1; }
	for V in answer-v1 reason-v1; do \
	  $(PY) src/run.py --task $(TASK) --version $$V --strategy zero-shot --concurrency $(CONC); \
	  for K in 3 5 10; do \
	    $(PY) src/run.py --task $(TASK) --version $$V --strategy few-shot --selection bm25 --k $$K --concurrency $(CONC); \
	    $(PY) src/run.py --task $(TASK) --version $$V --strategy few-shot --selection random --seed 0 --k $$K --concurrency $(CONC); \
	  done; \
	done
	for d in results/deepseek-flash/$(TASK)/*/*/; do $(PY) src/evaluate.py $$d > /dev/null; done
	$(MAKE) single-compare

single-compare:
	$(PY) src/compare.py --task $(TASK)

summary:
	$(PY) src/make_summary.py
