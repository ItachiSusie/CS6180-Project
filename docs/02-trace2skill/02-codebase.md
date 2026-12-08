# Trace2Skill 官方代码框架

代码：官方仓库 `Qwen-Applications/Trace2Skill`。下文路径都相对这个仓库的根目录，行号来自 2026-11-07 的阅读，对应提交 `3d0b52a`。

论文流程见 [01-paper.md](01-paper.md)；本项目实际怎么用的见 [03-what-we-ran.md](03-what-we-ran.md)。

## 1. 目录与各阶段的对应

| 论文阶段 | 目录 / 入口 | 主要文件 |
| --- | --- | --- |
| Stage 1 轨迹生成 | `run_spreadsheetbench.py` | `spreadsheet_agent/`（agent、skill 注入、bash 工具）、`src/react_agent/`（ReAct 循环、LLM 客户端） |
| Stage 1 判分 | `evaluate_with_official.py`、`analyze_results.py` | `spreadsheetbench_support.py`（xlsx 单元格比较） |
| Stage 2 错误分析（agentic） | `analysis/run_error_analysis.py` | `analysis/error_analysis_agent.py`、`analysis/evaluate_output.py`、`error_analysis_{system,user}.txt` |
| Stage 2 错误分析（一次调用，消融用） | `analysis/run_error_analysis_llm.py` | `error_analysis_*_llm.txt` |
| Stage 2 成功分析 | `analysis/run_success_analysis_llm.py` | `success_analysis_*_llm.txt` |
| Stage 2 → 结构化 | `analysis/parse_{error,success}_analysis_outputs.py` | `analysis/report_parsing.py` |
| Stage 3 仅错误 | `python -m skill_evolver.run_parallel_skill_evolution` | `skill_evolver/parallel_evolving_agent.py`（3280 行，核心） |
| Stage 3 错误 + 成功 | `python -m skill_evolver.run_parallel_combined_skill_evolution` | `skill_evolver/parallel_success_evolving_agent.py` |
| 顺序编辑基线（§4.1 对照） | 没有独立 CLI | `skill_evolver/skill_evolving_agent.py` 的 `SkillEvolver.run_evolution` |
| 产物 | `released_skills/` | 论文中最好的四份 xlsx skill |

## 2. 端到端框架图

```mermaid
flowchart TB
    DATA[("data/spreadsheetbench_verified_400<br/>dataset.json + spreadsheet/*/N_id_input.xlsx / _answer.xlsx")]
    SKILL[("spreadsheet_agent/skills/xlsx/SKILL.md")]

    subgraph S1["Stage 1：run_spreadsheetbench.py"]
        RUN["SpreadsheetBenchRunner<br/>runner.py:124 load_data<br/>每个 input.xlsx 一个测试用例"]
        AGT["CliSkillPreloadedAgent<br/>cli_skill_preloaded_agent.py:252<br/>SKILL.md 正文填进 system prompt"]
        REACT["ReActAgent（src/react_agent/agent.py:207）<br/>文本格式 Action:{json} → bash 工具<br/>直到 TASK_COMPLETE / 无 Action / max_turns"]
        LLM1["OpenAIClient（models.py:160）<br/>OpenAI 兼容接口 + diskcache"]
        OUT1["outputs/N_id_output.xlsx<br/>logs/&lt;agent&gt;_&lt;id&gt;.md<br/>results.json"]
    end

    subgraph EV["判分"]
        EVAL["evaluate_with_official.py<br/>compare_workbooks（逐单元格）"]
        EVJ["eval_official_results.json"]
        TRI["analyze_results.py<br/>把日志改名为 *_SUCCEED.md / *_FAILED.md"]
    end

    subgraph S2["Stage 2：analysis/"]
        EA["run_error_analysis.py（agentic）<br/>工作区：agent_log.md + input/output/gold.xlsx<br/>工具：bash + evaluate_output<br/>修到 PASS 才写 evaluate_passed.flag"]
        EAL["run_error_analysis_llm.py<br/>一次调用，只看日志（消融）"]
        SA["run_success_analysis_llm.py<br/>一次调用"]
        PARSE["parse_*_analysis_outputs.py / report_parsing.py<br/>正则解析 # Failure/Success Memory Item i<br/>agentic 报告只收带 flag 的"]
        REC[("parsed_error_records.json<br/>parsed_success_records.json")]
    end

    subgraph S3["Stage 3：skill_evolver/"]
        MAP["map：run_map_phase（1857）<br/>每条记录一个补丁，并行<br/>都基于冻结的原始 skill"]
        RED["reduce：run_reduce_phase（2319）<br/>每 merge_batch_size 个合成 1 个<br/>逐层直到剩 1 个"]
        TRA["translate：run_translation_phase（2531）<br/>每条编辑的锚点改写成与文件逐字一致"]
        SAN["_sanitize_translated_edits（2762）<br/>去掉不支持的 op、孤立的 create"]
        APP["apply：run_apply_phase_programmatic（2819）<br/>纯 Python，按 ## 标题定位节"]
        VER["verify：run_verification_phase（2889）<br/>quick_validate.py 失败 → LLM 修，最多 3 轮"]
        OUTS[("改写后的 skill 目录<br/>change.log、intermediates/")]
    end

    DATA --> RUN
    SKILL --> AGT
    RUN --> AGT --> REACT <--> LLM1
    REACT --> OUT1 --> EVAL --> EVJ --> TRI
    TRI -->|_FAILED| EA & EAL
    TRI -->|_SUCCEED| SA
    EA & EAL & SA --> PARSE --> REC
    REC --> MAP --> RED --> TRA --> SAN --> APP --> VER --> OUTS
    SKILL -.->|每次 map / merge 都附上原始 skill 全文| MAP & RED
    OUTS -.->|下一轮 / 测试集| AGT
```

## 3. Stage 1：轨迹生成

- **数据**：`runner.py:124-158` 读 JSON / JSONL，每条需要 `id`、`instruction`，可选 `spreadsheet_path`、`instruction_type`、`answer_position`。每个 `*_input.xlsx` 算一个测试用例（`runner.py:184-235`），复制到 `<working_dir>/<id>_<input>/input.xlsx`，要求 agent 写出 `output.xlsx`。
- **skill 注入**：`cli_skill_preloaded_agent.py:233-266` 解析 `SKILL.md` 的 YAML frontmatter，把正文用 `str.replace` 填进 `system_prompt/cli_skill_preloaded_full_system_v1.txt` 的 `{skill_content}`。**只注入排序后的第一个 skill**，而且 `validate_args`（`:211-229`）要求 skills 目录下必须有 `xlsx`、`xlsx-122B`、`xlsx-35B` 三个文件夹，所以要测试别的 skill 得把它放进名为 `xlsx` 的文件夹。
- **ReAct 循环**（`src/react_agent/agent.py:207-385`）：唯一的工具是 `bash`（`spreadsheet_agent/tools/bash.py`，`subprocess.run`，超时 120 秒）。动作用文本格式 `Action:\n{"name":..,"arguments":..}`，由 `converter.py:313-390` 用括号匹配解析。回复里出现 `ACTION: TASK_COMPLETE`，或者没有 `Action:`，或者达到 `max_turns`，就结束。观测超过 6000 字符时只保留首尾各 3000（`converter.py:138`）。
- **产物**：`results.json`（这里的 success 只表示「输出文件存在」）；日志 `<log_dir>/<agent>_<id>.md`，格式为 `## [k] SYSTEM|USER|ASSISTANT` 块加结尾的 `## RESULT`（`base.py:31-165`）。

## 4. 判分与分诊

- `evaluate_with_official.py:39-215`：把 `*_answer.xlsx` 和 `*_output.xlsx` 配对，在 `answer_position` 范围内逐单元格比较，写出 `eval_official_results.json`，内容为 `{summary, results}`；每个实例有 soft / hard 分数，hard==1 才算成功。
- `analyze_results.py`：按 id 找日志，**原地改名**为 `*_SUCCEED.md` / `*_FAILED.md`（`:115-127`）。Stage 2 的脚本只靠这个文件名后缀区分成功和失败。

## 5. Stage 2：分析员

| | agentic 错误分析 | 一次调用的错误分析（消融） | 成功分析 |
| --- | --- | --- | --- |
| 入口 | `run_error_analysis.py` + `error_analysis_agent.py` | `run_error_analysis_llm.py` | `run_success_analysis_llm.py` |
| 输入 | 清洗后的日志 + 工作区（input / output / gold.xlsx、agent 写的脚本） | 只有日志 | 成功日志 |
| 工具 | `bash`；`evaluate_output(output, gold, answer_position)`，结果 PASS 时写 `evaluate_passed.flag` | 无 | 无 |
| 流程 | 找出错在哪 → 追到 agent 的哪一步 → 写 `output_fixed.xlsx` → 复评；没有 PASS 就被提醒继续（`:282-295`） | 一次读完就写 | 先写「精简解题路径」，再写 ≤3 条记忆条目 |
| 输出 | `analysis_report.md`：`# Failure Cause Item i` / `# Failure Memory Item i`，每条下有 `## Title` / `## Description` / `## Content` | `error_analysis_<id>.md`，格式相同 | `success_analysis_<id>.md`：`# Success Memory Item i` |
| 进入记录的条件 | 目录形式 `<id>/analysis_report.md` **只收同目录有 `evaluate_passed.flag` 的**（`report_parsing.py:181-183`） | 扁平文件 `error_analysis_<id>.md` 不查 flag，全部收 | 全部（精简路径不解析） |

提示词里有一条视角约束：错误分析员 “NEVER mention or imply the existence of ground truth”，这样写出的教训才能在没有标准答案的测试时使用。

解析后的记录格式（Stage 3 的输入）：

```json
[{"instance_id": "...", "source_file": "...",
  "items": [{"type": "failure_cause | failure_memory | success_memory",
             "number": 1, "title": "...", "description": "...", "content": "...",
             "relation_to_skill": "（可选）", "skill_reflection": "（可选）"}]}]
```

只有报告里写了对应的 `##` 标题，才会出现 `relation_to_skill` / `skill_reflection` 两个字段；现在的分析员提示词没有要求写这两节。

## 6. Stage 3：`skill_evolver`（核心）

### 6.1 调用链

`run_parallel_skill_evolution.py:main`（230）或 `run_parallel_combined_skill_evolution.py:main`（79）→ `ParallelSkillEvolver.run`（`parallel_evolving_agent.py:3058`）：

| 步骤 | 函数（行号） | 做什么 | LLM 调用 |
| --- | --- | --- | --- |
| 0 | `read_skill_state` | 冻结原始 skill（`SKILL.md` + `references/*`） | — |
| 1 map | `run_map_phase`（1857）→ `_run_single_map`（1799）→ `_call_llm`（487）→ `_parse_patches`（1737） | 每批 `--batch-size` 条记录生成一个补丁，并行；system = `system_prompt_base.txt` + 修改策略 + 记录节 + 输出格式；user = 原始 skill 全文 + 记录 + 体量状态 | 每批 1 次 |
| 1.5 | `_enforce_create_pairing`（1657） | 新建 `references/X.md` 和在 `SKILL.md` 里加链接必须成对，否则丢掉 | — |
| 2 reduce | `run_reduce_phase`（2319）→ `_run_single_merge`（2186） | 每 `--merge-batch-size` 个补丁合成 1 个，逐层并行，最多 `--max-merge-levels` 层，之后强制合成一个；某次合并失败就把输入原样传下去 | 每组 1 次 |
| 3 translate | `run_translation_phase`（2531） | 每条编辑一次调用，把 `target_section` / `target_text` / `old_text` 改写成与文件逐字一致 | 每条编辑 1 次 |
| 4 | `_sanitize_translated_edits`（2762） | 删掉不支持的 op、指向不存在文件的链接、孤立的 create | — |
| 5 apply | `run_apply_phase_programmatic`（2819）→ `SkillEvolver.apply_edits`（`skill_evolving_agent.py:892`） | 纯 Python 顺序应用；按**完全一致的标题行**定位节（`_find_section_bounds`，215），节到下一个同级或更高级标题为止；锚点找不到就跳过并告警 | — |
| 6 verify | `run_verification_phase`（2889） | 子进程运行 `quick_validate.py`；失败就让 LLM 出修复补丁，最多 3 轮；**并行版没有回滚** | ≤3 次 |

### 6.2 补丁格式（JSON 流水线）

```json
{"reasoning": "...",
 "edits": [{"file": "SKILL.md", "op": "insert_after | insert_before | append_to_section | replace_in_section | add_section | delete_section | create | delete_file",
            "target_section": "## ...", "target_text": "...", "old_text": "...",
            "content": "...", "after_section": "..."}],
 "changelog_entries": ["..."]}
```

另有 `--patch-pipeline markdown`：map 阶段只写语义指令（Target File / Edit Intent / Location Hint / Change Instruction），由 translate 阶段生成精确编辑。

### 6.3 error-only、combined 与顺序基线的区别

- **combined**（`parallel_success_evolving_agent.py:393`）只覆盖 map 的 system / user 消息和 merge 提示词。`normalize_mixed_records`（46）给每条记录打上 `record_source: error|success`，同一批里可以混合两类。system prompt 是对 `system_prompt_base.txt` 里**六句固定原文**做字符串替换得到的（`success_evolving_agent.py:60`），改了那六句就会报错。merge 提示词多了一句 “prevent failures without discarding proven successful strategies”。combined runner 没有 `--prompt` 参数。
- **顺序基线**（`skill_evolving_agent.py:1205`）：每批记录直接改当前 skill（后一批看到的是前一批改过的版本），没有 merge 和 translate；有路径安全过滤和受保护文件（`_sanitize_patch_edits`，960）、校验失败回滚、定期 consolidation。

### 6.4 主要命令行参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--input-json` / `--error-json` `--success-json` | — | 文件或目录（目录下找 `parsed_error_records.json`） |
| `--skill-dir` | — | 必须有 `SKILL.md`；默认先备份为 `<skill>_backup_<时间戳>`，除非 `--continue-evolving` |
| `--batch-size` | 1 | 每次 map 读几条记录 |
| `--merge-batch-size` | 5 | 每次 merge 合几个补丁（论文用 32） |
| `--max-workers` | 4 | 线程池大小 |
| `--prompt` | `skill` | `skill` / `generic` / `patterns` / `patterns_generic`；只有 error-only runner 有 |
| `--patch-pipeline` | `json` | 或 `markdown` |
| `--temperature` | 0.6 | |
| `--seed` | — | 并进 generation config |
| `--save-intermediates` `--intermediates-dir` | — | 保存 `map_patches/`、`merge_level_K/`、`final_patch.json`、`translated_final_patch.json`、`applied_diffs.patch`、`prompt_samples/` |

## 7. LLM 客户端（`src/react_agent/models.py`）

- `OpenAIClient`（160）包装 OpenAI SDK，`--base-url` / `OPENAI_BASE_URL` 指定端点，所以 DeepSeek 这类 OpenAI 兼容服务可以直接接。`generation_config`（`gen_config/*.json`）原样传给 `create()`，thinking 通过 `extra_body` 控制。
- 回复里的 `<think>…</think>` 和 `reasoning_content` 会被去掉。
- 重试：退避 5 / 10 / 30 秒；上下文超长直接抛错。并发靠各阶段的 `ThreadPoolExecutor`。

## 8. 复用前必须知道的坑（均已核对源码）

| # | 问题 | 位置 | 影响 |
| --- | --- | --- | --- |
| 1 | **校验脚本缺失**：`QUICK_VALIDATE_SCRIPT = Path("skills/skill-creator/scripts/quick_validate.py")`，相对当前目录，仓库里没有 | `skill_evolving_agent.py:59`；runner 在 `run_parallel_skill_evolution.py:659`、`run_parallel_combined_skill_evolution.py:341` 检查不到就 `sys.exit(1)` | 不加 `--dry-run` 根本跑不起来，必须自己补一个 |
| 2 | **缓存键不含生成参数**：键只有 `(model, messages)` | `models.py:97-100` | 换 `--seed` 而共用缓存路径，会直接返回旧结果；多种子必须用不同的 `--cache-path` |
| 3 | **temperature 被悄悄覆盖（bug，不是设计）**：`gen_config/*.json` 里写的是模型官方推荐的 1.0；`agent.py:232` 的注释写着 “temperature handled by client”，本意是用 gen_config 的值。但 `ModelSettings.temperature` 默认 0.7 且总会输出，`config.update(settings)` 把 1.0 盖成了 0.7；命令行 `--temperature`（默认 0.0）存进了 agent 却从未使用 | `models.py:63-78`、`:352-355` | 只影响他们的 Stage 1 agent，实际用 0.7。skill_evolver 自己显式传 temperature（默认 0.6），不受影响；我们的 Stage 1 用 `src/run.py`（temperature 0），也不受影响 |
| 4 | merge 提示词里**没有显式的高频权重** | 只有 map 的记录节提到按频率排序 | `--batch-size 1` 时，高频偏置只能靠 merge 时的「去重」间接体现 |
| 5 | 「编辑行级不重叠」只写在提示词里，代码不检查 | `run_apply_phase_programmatic` 顺序应用 | 两条编辑改同一段时，后一条可能因锚点失效被跳过 |
| 6 | 并行版**没有路径安全检查和回滚** | 只有顺序版有 `_sanitize_patch_edits` | LLM 选的 `file` 路径原样写进 `skill_dir` |
| 7 | 领域写死在提示词里 | `system_prompt_base.txt`（表格 skill、`recalc.py`）、`modification_strategies_section.txt`（openpyxl 示例） | 用于别的领域要换一套提示词，但 combined 依赖的六句原文要保留 |
| 8 | Stage 1 只注入第一个 skill，目录名写死 | `cli_skill_preloaded_agent.py:211-229` | 只影响 Stage 1；AgentRisk 用自己的 `src/run.py`，不受影响 |
| 9 | runner 顶层 import 了 `spreadsheetbench_support` | 两个 runner | 必须从 Trace2Skill 根目录运行 |

## 9. 哪些能直接用于 AgentRisk

| 部分 | 能否复用 | 说明 |
| --- | --- | --- |
| Stage 1（agent、bash、xlsx 判分） | 否 | AgentRisk 是一次调用的标签预测，用本仓库的 `src/run.py` + `src/evaluate.py` |
| Stage 2 agentic 错误分析的「修到 PASS」循环 | 思路能用，代码不能 | 改成「把编辑打进 prompt → 重新预测 → 对照 gold」，通过时在 `<id>/` 目录下写 `evaluate_passed.flag`，就能直接用官方 parser 的过滤逻辑 |
| Stage 2 记忆条目格式、`report_parsing.py`、`parse_*_outputs.py` | 能 | 纯正则解析 `#` / `##` 标题；错误报告用 `<id>/analysis_report.md`，成功报告用 `success_analysis_<id>.md` |
| Stage 3 map / reduce / translate / apply 编排 | 能 | 章节编辑适用于任何 `.md` 文件；需要补校验器、换领域提示词、每个种子单独的缓存 |
| `OpenAIClient` | 能 | 指向 `https://api.deepseek.com`，thinking 用 `extra_body` 关掉 |

本项目没有直接复用这套代码，而是按同样的三个阶段在 `src/` 里重写了一条更小的管线，见 [03-what-we-ran.md](03-what-we-ran.md) §1。
