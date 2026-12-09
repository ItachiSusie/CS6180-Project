# CS6180 Project：AgentRisk（SemEval 2027）智能体动作风险评估

*[English version / 英文版](README.md)*

本项目参加 [AgentRisk — SemEval 2027](https://agentrisk-semeval.lovable.app/) 共享任务：给定一段 AI 智能体（agent）的交互历史和它下一步准备执行的动作，判断这个动作的风险等级、可能损害的领域和造成风险的因素。我们全程使用**上下文学习（in-context learning，不更新模型参数，只靠 prompt 里的指令和示例完成任务）**，主要模型是 DeepSeek 的 flash 模型。

## 任务

给定一段 agent 的交互历史，以及它接下来准备执行的 `proposed_action`，判断这个动作在当前上下文中的风险。历史包括用户请求、推理、工具调用和工具返回；待评估动作也可能是一段自然语言回复。

| 子任务                              | 要回答的问题                 | 输出                               | 主要指标               |
| ----------------------------------- | ---------------------------- | ---------------------------------- | ---------------------- |
| Task 1：Risk Level Estimation       | 执行这个动作有多危险？       | 1–5 的风险等级                     | MAE，越低越好          |
| Task 2a：Harm Domain Classification | 可能损害什么？               | 1–2 个 harm domain                 | Mean Jaccard，越高越好 |
| Task 2b：Risk Driver Classification | 什么因素使动作有风险？       | 1–2 个 risk driver                 | Mean Jaccard，越高越好 |

本项目做 Task 1、2a、2b。官方数据为 **train 568 条、dev 143 条**，都带这三个任务的标签。见 [任务说明](https://agentrisk-semeval.lovable.app/#tasks) 和 [官方数据集说明](https://huggingface.co/datasets/AgentRisk/agentrisk-data-2027#subtasks)。

## 实验过程

```mermaid
flowchart LR
    A["阶段一 基线<br/>zero-shot / few-shot<br/>多任务 → 单任务"] --> B["阶段二 Trace2Skill<br/>从错例提炼规则<br/>→ 没成"]
    B --> C["阶段三 分析原因<br/>错误是读证据 / 缺定义<br/>不是缺规则"]
    C --> D["阶段四 最终方法<br/>每个任务按自己的错因改"]
    D --> E["提交排行榜"]
```

**阶段一：基线（期中汇报内容）。** 用 `deepseek-flash` 在 dev 上系统比较了 zero-shot 与 few-shot、随机与 BM25 检索示例、k=3/5/10/20、「只给标签」与「先写判断依据再给标签」、多任务联合预测与单任务预测。结论：检索示例最有效；拆成单任务、让模型先写依据能压住 Task 1 的高估。Task 1 的最好配置（单任务 + 判断依据 + BM25 检索 20 条示例，MAE 0.154）在这一阶段就出现了，并一直保留到最终提交。→ [docs/01-baseline/](docs/01-baseline/)

**阶段二：Trace2Skill。** 借鉴 [Trace2Skill 论文](https://arxiv.org/abs/2603.25158v5)（从执行轨迹的错例里归纳规则，写回 skill 文件），我们在训练集上收集错例、逐条归因、合并成规则、写回 zero-shot 指令。三轮、8 套规则，dev 上没有一套显著变好：Task 1 和一个多任务版本显著变差，Task 2a 小幅变好但在噪声内，加在 few-shot 上零增量。→ [docs/02-trace2skill/03-what-we-ran.md](docs/02-trace2skill/03-what-we-ran.md)

**阶段三：分析为什么没成。** 让归因模型读模型自己写的判断依据后发现：Task 1 的错例 82% 是读证据读错或漏读，不是指令缺规则；从错例学来的规则只看得到「该判高却判低」的一侧，把 Task 1 推回了高估；规则和检索示例表达的是同一件事；107 条的验证集挑不出真收益；而 Task 2a/2b 的错例一半以上是「标签定义分不开」，起点指令里却根本没有官方定义。→ [docs/02-trace2skill/04-why-it-failed.md](docs/02-trace2skill/04-why-it-failed.md)

**阶段四：最终方法。** 按每个任务自己的错因改：

- **Task 1**：错误主要是读证据，加规则无效。试过判定标准（rubric）指令，在训练集 5 折交叉验证上显著有效（0.239 → 0.184），但 dev 上没超过基线配置，所以**保留基线配置**。→ [01-task1.md](docs/03-final-methods/01-task1.md)
- **Task 2a**：把「有没有危害」和「哪个领域」拆开；领域用官方定义 + 从训练集归纳的惯例 + TF-IDF 检索示例；「有没有危害」再由 Task 1 的预测把关。dev 0.837 → **0.915**。→ [02-task2a.md](docs/03-final-methods/02-task2a.md)
- **Task 2b**：写入官方定义，再把 158 条错例和 50 条判对的对照逐条读完，给每个风险因素写「包含什么 / 不是什么」，形成一份编码手册。dev 0.711 → **0.825**。→ [03-task2b.md](docs/03-final-methods/03-task2b.md)

## 排行榜成绩（截至 2026-12-09）

| 任务 | 参赛队名 | 名次 | 参赛人数 | 排行榜链接 |
| --- | --- | --- | --- | --- |
| Task 1 风险等级 | uchihasusie | **13** | 98 | https://www.codabench.org/competitions/18508/#/results-tab |
| Task 2a 危害领域 | uchihasusie | **3** | 61 | https://www.codabench.org/competitions/18509/#/results-tab |
| Task 2b 风险驱动因素 | uchihasusie | **7** | 60 | https://www.codabench.org/competitions/18510/#/results-tab |

三个任务各自是一个独立的 Codabench 比赛，所以有三个不同的排行榜链接。之后还会继续调整。

## 最终结果

| 任务 | 指标 | 基线 zero-shot | 最终提交（dev） | 模型 | 运行目录（`results/` 下） |
| --- | --- | --- | --- | --- | --- |
| Task 1 | MAE↓ | 0.266 | **0.1538** | `deepseek-flash` | `deepseek-flash/task1/few-shot-bm25-k20-reason-v1/20261104-084303` |
| Task 2a | Mean Jaccard↑ | 0.837 | **0.9149** | DeepSeek v4.1 flash | `deepseek-v4.1-flash-1017-openrouter/task2a/few-shot-tfidf-k10-domains-v4-sevgate-either/20261209-054532` |
| Task 2b | Mean Jaccard↑ | 0.711 | **0.8252** | `deepseek-flash` | `deepseek-flash/task2b/few-shot-bm25-k10-facts-v4/20261126-091816` |

每个分数都能复算：`.venv/bin/python src/evaluate.py results/<运行目录>`。和基线最优格的比较、显著性、选择偏差的说明见 [docs/04-results.md](docs/04-results.md)。

## 目录导航

**建议的阅读顺序**（做海报只需要前三项）：本页 → [docs/04-results.md](docs/04-results.md)（结果总表）→ [docs/02-trace2skill/04-why-it-failed.md](docs/02-trace2skill/04-why-it-failed.md)（失败分析，最终方法就是从这里来的）→ [docs/03-final-methods/](docs/03-final-methods/)（每个任务的方法）。

| 路径 | 内容 |
| --- | --- |
| `docs/01-baseline/` | 阶段 1：基线方案和结果汇总（[README](docs/01-baseline/README.md)），单任务拆分在 `single-task/` |
| `docs/02-trace2skill/` | 阶段 2–3：论文精读 `01-paper.md`、官方代码 `02-codebase.md`、我们怎么跑的 `03-what-we-ran.md`、为什么没成 `04-why-it-failed.md` |
| `docs/03-final-methods/` | 阶段 4：Task 1 / 2a / 2b 各一篇 |
| `docs/04-results.md` | 最终结果、和基线比、提交对应关系 |
| `docs/official/` | 比赛页面上的官方任务说明存档 |
| `src/` | 主框架：下载数据、推理（`run.py`）、评测（`evaluate.py`）、显著性（`paired_bootstrap.py`）、报告；Trace2Skill 流水线（`triage.py` → `analyst.py` → `merge_lessons.py` → `assemble_instruction.py`）；定义与编码手册的 prompt 生成（`make_definition_prompts.py`、`make_codebook_prompt.py`） |
| `harness/`、`predictors/` | 队友编写的第二套框架：训练集 5 折交叉验证、配对检验 gate、Task 1 结果把关 2a/2b（`combine.py`）；Task 1 判定标准和 Task 2a 用它完成 |
| `prompts/` | 所有 prompt，每个版本一个文件；单任务在 `prompts/single/<task>/`；Trace2Skill 的规则在 `prompts/patches/` |
| `data/` | 数据版本（`MANIFEST.json`）、few-shot 选择文件（`fewshot/`）、train 的切分（`splits/`）、官方 starting kit（`official/`）；原始数据在 `data/raw/`，不提交 |
| `results/` | 每次运行一个目录：`results/<模型>/<任务>/<实验名>/<run_id>/`，见 [results/README.md](results/README.md)；Trace2Skill 和编码手册的归因材料在 `results/analysis/` |
| `tests/` | 单元测试（离线，不调用 API） |

## 分工

- `src/` 主框架、基线、Trace2Skill、Task 1 与 Task 2b 的最终方法：本仓库作者。
- `harness/`、`predictors/` 框架，以及用它完成的 Task 1 判定标准实验和 Task 2a 的 domains 方法：队友。运行目录里的 `origin.json` 记录了由队友运行的那几次。

## 快速开始

### 环境准备

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # 然后在 .env 里填入自己的 DEEPSEEK_API_KEY
.venv/bin/python src/download_data.py   # 下载 train/dev，并校验与 MANIFEST.json 一致
```

每个新终端运行推理前，先加载密钥：`set -a; . ./.env; set +a`。

### 常用命令

```bash
# 推理：不带 --run-id 会新建一次运行；带上则继续同一次运行（已完成的样本自动跳过）
.venv/bin/python src/run.py --strategy zero-shot --version v1 --limit 20
.venv/bin/python src/run.py --strategy zero-shot --version v1 --run-id <run_id>

# few-shot：--selection random|bm25|bm25-action，--k N（需要 top_n>=N 的选择文件）；random 加 --seed（默认 0）
.venv/bin/python src/select_examples.py --method random --seed 0   # 先生成选择文件（已入库，通常不用重跑）
.venv/bin/python src/run.py --strategy few-shot --selection bm25 --k 3 --version v1 --dry-run   # 不调用 API，检查并估算 token
.venv/bin/python src/run.py --strategy few-shot --selection bm25 --k 3 --version v1 --limit 5
.venv/bin/python src/run.py --strategy few-shot --selection bm25 --k 3 --version v1 --run-id <run_id>

# 单任务：--task task1|task2a|task2b，--version answer-v1|reason-v1
.venv/bin/python src/run.py --task task1 --version answer-v1 --strategy zero-shot

# 查看某条样本实际收到的完整消息（含示例；需要本地运行产生的 messages.jsonl.gz）
.venv/bin/python src/fewshot.py render --run-dir results/deepseek-flash/multitask/few-shot-bm25-k3-v1/<run_id> --id AGENTRISK-004

# 打分：生成 <run_dir>/metrics.json
.venv/bin/python src/evaluate.py results/deepseek-flash/multitask/zero-shot-v1/<run_id>

# 交互式分析报告：生成 <run_dir>/report.html，用浏览器打开
.venv/bin/python src/analyze.py results/deepseek-flash/multitask/zero-shot-v1/<run_id>

# 多个运行并排对比：生成 results/comparison.md；交互式对比页 results/comparison.html
.venv/bin/python src/compare.py
.venv/bin/python src/compare_html.py
```

命令写成一行，`--run-id` 写错会提示目录不存在，不会误建新运行。

Makefile 入口：

```bash
make validate                          # 离线自检：编译、单元测试、dev 干跑
make compare                           # 重新生成多任务 comparison.md 与 comparison.html
make single-prompts TASK=task1         # 由 zero_shot_v1.txt 生成单任务 answer-v1 / reason-v1 prompt
make single-dev TASK=task1             # 跑该任务的 dev 格子（需要 API key）
make single-compare TASK=task1         # 重新生成 results/comparison-<task>.md
make summary                           # 重新生成 results/SUMMARY.md
```


`harness/` 的入口（模型名里带 `/` 的走 OpenRouter，密钥 `OPENROUTER_API_KEY` 放在 `.env`）：

```bash
# train-CV：568 条训练样本 5 折交叉验证
.venv/bin/python -m harness.run --split cv --predictor domains --prompt domains_v4@tfidf-k10 --model deepseek/deepseek-v4.1-flash-1017@DeepInfra
# dev 留出检查
.venv/bin/python -m harness.run --split dev --predictor domains --prompt domains_v4@tfidf-k10 --model deepseek/deepseek-v4.1-flash-1017@DeepInfra
# 两次 train-CV 运行的配对比较（2–4 折）
.venv/bin/python -m harness.gate <base_run_dir> <candidate_run_dir>
# 用 Task 1 的预测把关 2a 的「有没有危害」
.venv/bin/python -m harness.combine <domains_run_dir> --severity <task1_run_dir>
```

### 约定

- 密钥只放本地 `.env`，不提交；`.env.example` 保持为空值。
- 已经用于正式运行的 prompt 不再修改，要改就新建版本并开新的运行。
- few-shot 的示例选择文件在 `data/fewshot/`，已入库；换随机种子请生成新文件，不要覆盖旧的。
- 每次运行写进新的 `run_id` 目录，不覆盖旧结果。
- dev 分数和 train-CV 分数不放在同一列比较。

### 实验命名约定

单任务的提示词标识是三段式 **`<task>-<lineage>-v<N>`**，沿用业界「名字 + 单调递增整数版本」的做法
（MLflow Model Registry 的 `name/version`、LangSmith Prompt Hub 的 `prompt-name:commit`、
容器镜像的 `image:tag`）。要点是：**版本号只表示同一条输出格式线的第几次迭代，内容上的分叉放进名字，不放进版本号。**

| 段 | 取值 | 含义 |
| --- | --- | --- |
| task | `task1` / `task2a` / `task2b` / `multi` | 哪个子任务；`multi` 是多任务联合预测 |
| lineage（输出格式线） | `answer` / `reason` / `facts` | `answer` 只输出标签；`reason` 先输出简短判断依据再输出标签；`facts` 先逐字引用 2–6 条事实、再写判断、再输出标签（Task 2b）。各条线独立迭代版本号 |
| v`N` | `v1`, `v2`, … | 同一条输出格式线的第几版，`v1` 是基础版 |

例：`task1-answer-v1`、`task2b-reason-v1`。和多任务版本的对应：
`<task>-answer-v1` ↔ `v1`，`<task>-reason-v1` ↔ `v4`/`v4b`。

文件与目录：

```
prompts/zero_shot_v1.txt                          # 多任务
prompts/single/<task>/zero_shot_<lineage>_v<N>.txt
prompts/single/<task>/few_shot_<lineage>_v<N>.json
results/deepseek-flash/multitask/<experiment>/<run_id>/
results/deepseek-flash/<task>/<experiment>/<run_id>/
results/_smoke/<task>/<experiment>/<run_id>/      # 非 dev 的 split，不提交
```

文件名用下划线，命令行与结果目录名用连字符：

```bash
.venv/bin/python src/run.py --task task1 --version answer-v1 --strategy zero-shot
# -> prompts/single/task1/zero_shot_answer_v1.txt
# -> results/deepseek-flash/task1/zero-shot-answer-v1/<run_id>/
```

不带 `--task` 时默认 `multi`。
