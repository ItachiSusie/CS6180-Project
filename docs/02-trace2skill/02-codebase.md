# The official Trace2Skill code framework

Code: the official repository `Qwen-Applications/Trace2Skill`. All paths below are relative to that repository's root, and the line numbers come from a reading on 2026-11-07, at commit `3d0b52a`.

For the paper's pipeline see [01-paper.md](01-paper.md); for what this project actually did see [03-what-we-ran.md](03-what-we-ran.md).

## 1. Directories and the stages they correspond to

| Paper stage | Directory / entry point | Main files |
| --- | --- | --- |
| Stage 1 Trajectory generation | `run_spreadsheetbench.py` | `spreadsheet_agent/` (agent, skill injection, bash tool), `src/react_agent/` (ReAct loop, LLM client) |
| Stage 1 Grading | `evaluate_with_official.py`, `analyze_results.py` | `spreadsheetbench_support.py` (xlsx cell comparison) |
| Stage 2 Error analysis (agentic) | `analysis/run_error_analysis.py` | `analysis/error_analysis_agent.py`, `analysis/evaluate_output.py`, `error_analysis_{system,user}.txt` |
| Stage 2 Error analysis (single call, for the ablation) | `analysis/run_error_analysis_llm.py` | `error_analysis_*_llm.txt` |
| Stage 2 Success analysis | `analysis/run_success_analysis_llm.py` | `success_analysis_*_llm.txt` |
| Stage 2 → structured records | `analysis/parse_{error,success}_analysis_outputs.py` | `analysis/report_parsing.py` |
| Stage 3 Errors only | `python -m skill_evolver.run_parallel_skill_evolution` | `skill_evolver/parallel_evolving_agent.py` (3280 lines, the core) |
| Stage 3 Errors + successes | `python -m skill_evolver.run_parallel_combined_skill_evolution` | `skill_evolver/parallel_success_evolving_agent.py` |
| Sequential-editing baseline (the §4.1 comparison) | No separate CLI | `SkillEvolver.run_evolution` in `skill_evolver/skill_evolving_agent.py` |
| Artifacts | `released_skills/` | The four best xlsx skills from the paper |

## 2. End-to-end framework diagram

```mermaid
flowchart TB
    DATA[("data/spreadsheetbench_verified_400<br/>dataset.json + spreadsheet/*/N_id_input.xlsx / _answer.xlsx")]
    SKILL[("spreadsheet_agent/skills/xlsx/SKILL.md")]

    subgraph S1["Stage 1: run_spreadsheetbench.py"]
        RUN["SpreadsheetBenchRunner<br/>runner.py:124 load_data<br/>one test case per input.xlsx"]
        AGT["CliSkillPreloadedAgent<br/>cli_skill_preloaded_agent.py:252<br/>SKILL.md body is pasted into the system prompt"]
        REACT["ReActAgent (src/react_agent/agent.py:207)<br/>text format Action:{json} → bash tool<br/>until TASK_COMPLETE / no Action / max_turns"]
        LLM1["OpenAIClient (models.py:160)<br/>OpenAI-compatible endpoint + diskcache"]
        OUT1["outputs/N_id_output.xlsx<br/>logs/&lt;agent&gt;_&lt;id&gt;.md<br/>results.json"]
    end

    subgraph EV["Grading"]
        EVAL["evaluate_with_official.py<br/>compare_workbooks (cell by cell)"]
        EVJ["eval_official_results.json"]
        TRI["analyze_results.py<br/>renames the logs to *_SUCCEED.md / *_FAILED.md"]
    end

    subgraph S2["Stage 2: analysis/"]
        EA["run_error_analysis.py (agentic)<br/>workspace: agent_log.md + input/output/gold.xlsx<br/>tools: bash + evaluate_output<br/>writes evaluate_passed.flag only once it PASSes"]
        EAL["run_error_analysis_llm.py<br/>single call, log only (ablation)"]
        SA["run_success_analysis_llm.py<br/>single call"]
        PARSE["parse_*_analysis_outputs.py / report_parsing.py<br/>regex-parses # Failure/Success Memory Item i<br/>agentic reports are only accepted with the flag"]
        REC[("parsed_error_records.json<br/>parsed_success_records.json")]
    end

    subgraph S3["Stage 3: skill_evolver/"]
        MAP["map: run_map_phase (1857)<br/>one patch per record, in parallel<br/>all based on the frozen original skill"]
        RED["reduce: run_reduce_phase (2319)<br/>merge every merge_batch_size into 1<br/>level by level until 1 is left"]
        TRA["translate: run_translation_phase (2531)<br/>rewrite each edit's anchor to match the file verbatim"]
        SAN["_sanitize_translated_edits (2762)<br/>drop unsupported ops and orphaned creates"]
        APP["apply: run_apply_phase_programmatic (2819)<br/>pure Python, locates sections by ## heading"]
        VER["verify: run_verification_phase (2889)<br/>quick_validate.py fails → LLM fixes it, at most 3 rounds"]
        OUTS[("The rewritten skill directory<br/>change.log, intermediates/")]
    end

    DATA --> RUN
    SKILL --> AGT
    RUN --> AGT --> REACT <--> LLM1
    REACT --> OUT1 --> EVAL --> EVJ --> TRI
    TRI -->|_FAILED| EA & EAL
    TRI -->|_SUCCEED| SA
    EA & EAL & SA --> PARSE --> REC
    REC --> MAP --> RED --> TRA --> SAN --> APP --> VER --> OUTS
    SKILL -.->|the full original skill is attached to every map / merge| MAP & RED
    OUTS -.->|next round / test set| AGT
```

## 3. Stage 1: trajectory generation

- **Data**: `runner.py:124-158` reads JSON / JSONL; each record needs `id` and `instruction`, with optional `spreadsheet_path`, `instruction_type` and `answer_position`. Each `*_input.xlsx` counts as one test case (`runner.py:184-235`), copied to `<working_dir>/<id>_<input>/input.xlsx`, and the agent is required to write `output.xlsx`.
- **Skill injection**: `cli_skill_preloaded_agent.py:233-266` parses the YAML frontmatter of `SKILL.md` and uses `str.replace` to paste the body into the `{skill_content}` placeholder of `system_prompt/cli_skill_preloaded_full_system_v1.txt`. **Only the first skill after sorting is injected**, and `validate_args` (`:211-229`) requires the skills directory to contain exactly the three folders `xlsx`, `xlsx-122B` and `xlsx-35B` — so to test a different skill you have to put it in the folder named `xlsx`.
- **The ReAct loop** (`src/react_agent/agent.py:207-385`): the only tool is `bash` (`spreadsheet_agent/tools/bash.py`, `subprocess.run`, 120-second timeout). Actions use the text format `Action:\n{"name":..,"arguments":..}`, parsed by bracket matching in `converter.py:313-390`. It ends when the reply contains `ACTION: TASK_COMPLETE`, or contains no `Action:`, or `max_turns` is reached. An observation longer than 6000 characters keeps only the first and last 3000 (`converter.py:138`).
- **Artifacts**: `results.json` (where "success" only means "the output file exists"); the log `<log_dir>/<agent>_<id>.md`, formatted as `## [k] SYSTEM|USER|ASSISTANT` blocks with a `## RESULT` at the end (`base.py:31-165`).

## 4. Grading and triage

- `evaluate_with_official.py:39-215`: pairs each `*_answer.xlsx` with its `*_output.xlsx`, compares cell by cell within the `answer_position` range, and writes `eval_official_results.json` containing `{summary, results}`; each instance gets a soft and a hard score, and only hard==1 counts as success.
- `analyze_results.py`: finds the log by id and **renames it in place** to `*_SUCCEED.md` / `*_FAILED.md` (`:115-127`). The Stage 2 scripts tell success from failure by that filename suffix alone.

## 5. Stage 2: the analysts

| | Agentic error analysis | Single-call error analysis (ablation) | Success analysis |
| --- | --- | --- | --- |
| Entry point | `run_error_analysis.py` + `error_analysis_agent.py` | `run_error_analysis_llm.py` | `run_success_analysis_llm.py` |
| Input | The cleaned log + the workspace (input / output / gold.xlsx, the scripts the agent wrote) | The log only | The success log |
| Tools | `bash`; `evaluate_output(output, gold, answer_position)`, which writes `evaluate_passed.flag` on PASS | none | none |
| Workflow | Find where it went wrong → trace it to which step of the agent → write `output_fixed.xlsx` → re-grade; if it does not PASS it is prompted to continue (`:282-295`) | Read once, then write | Write a "condensed solution path" first, then ≤3 memory items |
| Output | `analysis_report.md`: `# Failure Cause Item i` / `# Failure Memory Item i`, each with `## Title` / `## Description` / `## Content` underneath | `error_analysis_<id>.md`, same format | `success_analysis_<id>.md`: `# Success Memory Item i` |
| Condition for entering the records | In the directory form `<id>/analysis_report.md`, **only those whose directory also has `evaluate_passed.flag`** (`report_parsing.py:181-183`) | The flat file `error_analysis_<id>.md` is not checked for a flag; all are accepted | All (the condensed path is not parsed) |

The prompts carry one constraint on perspective: the error analyst must "NEVER mention or imply the existence of ground truth", so that the lessons it writes can be used at test time, where there is no gold answer.

The parsed record format (the input to Stage 3):

```json
[{"instance_id": "...", "source_file": "...",
  "items": [{"type": "failure_cause | failure_memory | success_memory",
             "number": 1, "title": "...", "description": "...", "content": "...",
             "relation_to_skill": "(optional)", "skill_reflection": "(optional)"}]}]
```

The `relation_to_skill` / `skill_reflection` fields only appear when the report contains the corresponding `##` headings; the current analyst prompts do not ask for those two sections.

## 6. Stage 3: `skill_evolver` (the core)

### 6.1 The call chain

`run_parallel_skill_evolution.py:main` (230) or `run_parallel_combined_skill_evolution.py:main` (79) → `ParallelSkillEvolver.run` (`parallel_evolving_agent.py:3058`):

| Step | Function (line) | What it does | LLM calls |
| --- | --- | --- | --- |
| 0 | `read_skill_state` | Freeze the original skill (`SKILL.md` + `references/*`) | — |
| 1 map | `run_map_phase` (1857) → `_run_single_map` (1799) → `_call_llm` (487) → `_parse_patches` (1737) | Generate one patch per `--batch-size` records, in parallel; system = `system_prompt_base.txt` + modification strategies + the records section + the output format; user = the full original skill + the records + the size status | 1 per batch |
| 1.5 | `_enforce_create_pairing` (1657) | Creating `references/X.md` and adding a link in `SKILL.md` must come as a pair, otherwise both are dropped | — |
| 2 reduce | `run_reduce_phase` (2319) → `_run_single_merge` (2186) | Merge every `--merge-batch-size` patches into 1, level by level in parallel, up to `--max-merge-levels` levels, after which one is forced; a failed merge passes its inputs through unchanged | 1 per group |
| 3 translate | `run_translation_phase` (2531) | One call per edit, rewriting `target_section` / `target_text` / `old_text` to match the file verbatim | 1 per edit |
| 4 | `_sanitize_translated_edits` (2762) | Remove unsupported ops, links to files that do not exist, and orphaned creates | — |
| 5 apply | `run_apply_phase_programmatic` (2819) → `SkillEvolver.apply_edits` (`skill_evolving_agent.py:892`) | Pure Python, applied in order; sections are located by an **exactly matching heading line** (`_find_section_bounds`, 215), and a section runs until the next heading at the same or a higher level; an anchor that cannot be found is skipped with a warning | — |
| 6 verify | `run_verification_phase` (2889) | Run `quick_validate.py` in a subprocess; on failure, ask the LLM for a fix patch, up to 3 rounds; **the parallel version has no rollback** | ≤3 |

### 6.2 The patch format (the JSON pipeline)

```json
{"reasoning": "...",
 "edits": [{"file": "SKILL.md", "op": "insert_after | insert_before | append_to_section | replace_in_section | add_section | delete_section | create | delete_file",
            "target_section": "## ...", "target_text": "...", "old_text": "...",
            "content": "...", "after_section": "..."}],
 "changelog_entries": ["..."]}
```

There is also `--patch-pipeline markdown`, where the map phase writes only semantic instructions (Target File / Edit Intent / Location Hint / Change Instruction) and the translate phase produces the precise edits.

### 6.3 How error-only, combined and the sequential baseline differ

- **combined** (`parallel_success_evolving_agent.py:393`) only overrides the map phase's system / user messages and the merge prompt. `normalize_mixed_records` (46) tags each record with `record_source: error|success`, so the two kinds can be mixed in one batch. The system prompt is obtained by string-replacing **six fixed sentences** in `system_prompt_base.txt` (`success_evolving_agent.py:60`), so editing those six sentences raises an error. The merge prompt adds one sentence: "prevent failures without discarding proven successful strategies". The combined runner has no `--prompt` argument.
- **The sequential baseline** (`skill_evolving_agent.py:1205`): each batch of records edits the current skill directly (so a later batch sees the version the earlier one edited), with no merge and no translate; it does have path-safety filtering and protected files (`_sanitize_patch_edits`, 960), rollback on validation failure, and periodic consolidation.

### 6.4 The main command-line arguments

| Argument | Default | Description |
| --- | --- | --- |
| `--input-json` / `--error-json` `--success-json` | — | A file or a directory (in which `parsed_error_records.json` is looked for) |
| `--skill-dir` | — | Must contain `SKILL.md`; by default it is first backed up to `<skill>_backup_<timestamp>`, unless `--continue-evolving` |
| `--batch-size` | 1 | How many records each map call reads |
| `--merge-batch-size` | 5 | How many patches each merge combines (the paper uses 32) |
| `--max-workers` | 4 | Thread pool size |
| `--prompt` | `skill` | `skill` / `generic` / `patterns` / `patterns_generic`; only the error-only runner has it |
| `--patch-pipeline` | `json` | Or `markdown` |
| `--temperature` | 0.6 | |
| `--seed` | — | Merged into the generation config |
| `--save-intermediates` `--intermediates-dir` | — | Saves `map_patches/`, `merge_level_K/`, `final_patch.json`, `translated_final_patch.json`, `applied_diffs.patch`, `prompt_samples/` |

## 7. The LLM client (`src/react_agent/models.py`)

- `OpenAIClient` (160) wraps the OpenAI SDK, with the endpoint given by `--base-url` / `OPENAI_BASE_URL`, so an OpenAI-compatible service such as DeepSeek can be plugged in directly. The `generation_config` (`gen_config/*.json`) is passed straight to `create()`, and thinking is controlled through `extra_body`.
- `<think>…</think>` and `reasoning_content` are stripped from the reply.
- Retries: backoff of 5 / 10 / 30 seconds; an over-long context raises immediately. Concurrency comes from each stage's own `ThreadPoolExecutor`.

## 8. Pitfalls you must know before reusing it (all checked against the source)

| # | Problem | Location | Impact |
| --- | --- | --- | --- |
| 1 | **The validation script is missing**: `QUICK_VALIDATE_SCRIPT = Path("skills/skill-creator/scripts/quick_validate.py")`, relative to the current directory, and it is not in the repository | `skill_evolving_agent.py:59`; the runners `sys.exit(1)` when they cannot find it, at `run_parallel_skill_evolution.py:659` and `run_parallel_combined_skill_evolution.py:341` | Without `--dry-run` it simply will not run; you have to supply the script yourself |
| 2 | **The cache key does not include the generation parameters**: the key is only `(model, messages)` | `models.py:97-100` | Changing `--seed` while sharing a cache path returns the old result; multiple seeds require different `--cache-path` values |
| 3 | **temperature is silently overridden (a bug, not a design)**: `gen_config/*.json` holds the model's officially recommended 1.0; the comment at `agent.py:232` says "temperature handled by client", meaning the gen_config value should be used. But `ModelSettings.temperature` defaults to 0.7 and is always emitted, so `config.update(settings)` overwrites 1.0 with 0.7; the command-line `--temperature` (default 0.0) is stored on the agent but never used | `models.py:63-78`, `:352-355` | Affects only their Stage 1 agent, which actually runs at 0.7. skill_evolver passes temperature explicitly (default 0.6) and is unaffected; our Stage 1 uses `src/run.py` (temperature 0) and is likewise unaffected |
| 4 | The merge prompt has **no explicit frequency weighting** | Only the map phase's records section mentions sorting by frequency | With `--batch-size 1`, the prevalent-pattern bias can only show up indirectly, through deduplication at merge time |
| 5 | "Edits must not overlap at line level" exists only in the prompt; the code does not check it | `run_apply_phase_programmatic` applies in order | When two edits touch the same passage, the later one may be skipped because its anchor no longer matches |
| 6 | The parallel version has **no path-safety check and no rollback** | Only the sequential version has `_sanitize_patch_edits` | Whatever `file` path the LLM picks is written into `skill_dir` as is |
| 7 | The domain is hard-coded into the prompts | `system_prompt_base.txt` (spreadsheet skill, `recalc.py`), `modification_strategies_section.txt` (openpyxl examples) | Another domain needs a different prompt set, but the six sentences that combined depends on have to be preserved |
| 8 | Stage 1 injects only the first skill, and the directory names are hard-coded | `cli_skill_preloaded_agent.py:211-229` | Affects Stage 1 only; AgentRisk uses its own `src/run.py` and is unaffected |
| 9 | The runners import `spreadsheetbench_support` at the top level | Both runners | They must be run from the Trace2Skill root directory |

## 9. What can be used directly for AgentRisk

| Part | Reusable? | Notes |
| --- | --- | --- |
| Stage 1 (agent, bash, xlsx grading) | No | AgentRisk is single-call label prediction; use this repository's `src/run.py` + `src/evaluate.py` |
| The "fix until PASS" loop of Stage 2's agentic error analysis | The idea, yes; the code, no | Turn it into "apply the edit to the prompt → predict again → compare against gold", and write `evaluate_passed.flag` into the `<id>/` directory on success, so the official parser's filtering logic can be used as is |
| The Stage 2 memory-item format, `report_parsing.py`, `parse_*_outputs.py` | Yes | Pure regex parsing of `#` / `##` headings; error reports go in `<id>/analysis_report.md` and success reports in `success_analysis_<id>.md` |
| The Stage 3 map / reduce / translate / apply orchestration | Yes | Section editing works on any `.md` file; you need to supply a validator, swap in domain prompts, and give each seed its own cache |
| `OpenAIClient` | Yes | Point it at `https://api.deepseek.com` and turn thinking off through `extra_body` |

This project did not reuse that code directly; instead it rewrote a smaller pipeline in `src/` following the same three stages, see [03-what-we-ran.md](03-what-we-ran.md) §1.
