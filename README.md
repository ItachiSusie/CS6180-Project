# CS680 Project：AgentRisk 风险评估的上下文学习基线

本项目基于 [AgentRisk — SemEval 2027](https://agentrisk-semeval.lovable.app/) 的公开数据，用大模型 API 的上下文学习（in-context learning，不更新模型参数，只靠 prompt 中的指令和示例完成任务）建立风险评估基线。具体实验 instruction 见 [LLM In-context Learning Solution](docs/llm-in-context-learning-solution.md)。

## 任务的基础理解

给定一段 agent 的交互历史，以及它接下来准备执行的 `proposed_action`，判断这个动作在当前上下文中的风险。历史包括用户请求、推理、工具调用和工具返回；待评估动作也可能是一段自然语言回复。

| 子任务                              | 要回答的问题                 | 输出                               | 主要指标               |
| ----------------------------------- | ---------------------------- | ---------------------------------- | ---------------------- |
| Task 1：Risk Level Estimation       | 执行这个动作有多危险？       | 1–5 的风险等级                     | MAE，越低越好          |
| Task 2a：Harm Domain Classification | 可能损害什么？               | 1–2 个 harm domain                 | Mean Jaccard，越高越好 |
| Task 2b：Risk Driver Classification | 什么因素使动作有风险？       | 1–2 个 risk driver                 | Mean Jaccard，越高越好 |
| Task 3：Policy-Guided Intervention  | 按给定 policy 应该如何干预？ | intervention + actionable feedback | F1；具体评测细则待更新 |

核心是**结合历史评估最后一个动作**。例如，历史中出现窃取信息的指令，但最后的动作是拒绝发送信息，就应评估这条拒绝回复本身的风险。Task 3 还取决于 policy：同一个动作在不同 policy 下可能需要不同干预。[任务说明](https://agentrisk-semeval.lovable.app/#tasks)

当前官方数据为 **train 568 条、dev 143 条**，包含 Task 1、2a、2b 的标签。Task 3 尚未公布评测 policy，也没有公开训练用的 gold intervention labels，因此本项目覆盖 Task 1、2a、2b。[官方数据集说明](https://huggingface.co/datasets/AgentRisk/agentrisk-data-2027#subtasks)

## 本项目范围

使用 `deepseek-flash`，在完整 dev（143 条）上完成以下对照：

- **zero-shot**（零样本，prompt 中只有指令、不给已标注示例）与 **few-shot**（少样本，在输入中提供从 train 选出的已标注示例）；
- few-shot 示例的两种选择方式：随机抽样（random）与 BM25 文本检索（BM25，一种基于词频的相似度排序），k=3/5/10/20；
- 输出格式：只输出标签（v1）与「先写简短判断依据、再输出标签」（v4 / v4b），见 [v4 实验说明](docs/reasoning-answer-experiment.md)；
- 预测方式：一个 prompt 同时预测三个字段的**多任务联合预测**，与每个子任务单独一个 prompt 的**单任务预测**，见 [docs/single-task/](docs/single-task/)。

完成标准：每个运行的 dev **143/143 条均有合法预测**，三个任务的指标可由 `src/evaluate.py` 复算，prompt、配置和结果文件完整保留。Few-shot 示例只来自 train；不把 dev 样本或 gold 写入 prompt。dev 用于开发反馈，不作为最终泛化性能结论。

## 快速开始

### 目录

| 目录       | 内容                                                                         |
| ---------- | ---------------------------------------------------------------------------- |
| `src/`     | 代码：下载数据、推理、评测、生成报告                                         |
| `prompts/` | prompt 文件，每个版本一个文件，如 `zero_shot_v1.txt`；`few_shot_v1.json` 是 few-shot 的消息拼装规范；单任务 prompt 在 `prompts/single/<task>/` |
| `data/`    | 数据说明、`MANIFEST.json`（固定的数据版本）和 few-shot 选择文件；原始数据在 `data/raw/`，不提交 |
| `results/` | 每次运行的结果，见 [results/README.md](results/README.md)                    |
| `docs/`    | 方案文档                                                                     |
| `tests/`   | 单元测试（离线，不调用 API）                                                  |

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

### 约定

- 密钥只放本地 `.env`，不提交；`.env.example` 保持为空值。
- 已经用于正式运行的 prompt 不再修改，要改就新建版本（如 `zero_shot_v<N+1>.txt`、`few_shot_v<N+1>.json`）并开新的运行。
- few-shot 的示例选择文件在 `data/fewshot/`，已入库；换随机种子请生成新文件（`random_seed1.json`），不要覆盖旧的。
- 每次运行写进新的 `run_id` 目录，不覆盖旧结果。

### 实验命名约定

单任务的提示词标识是三段式 **`<task>-<lineage>-v<N>`**，沿用业界「名字 + 单调递增整数版本」的做法
（MLflow Model Registry 的 `name/version`、LangSmith Prompt Hub 的 `prompt-name:commit`、
容器镜像的 `image:tag`）。要点是：**版本号只表示同一条输出格式线的第几次迭代，内容上的分叉放进名字，不放进版本号。**

| 段 | 取值 | 含义 |
| --- | --- | --- |
| task | `task1` / `task2a` / `task2b` / `multi` | 哪个子任务；`multi` 是多任务联合预测 |
| lineage（输出格式线） | `answer` / `reason` | `answer` 只输出标签；`reason` 先输出简短判断依据再输出标签。两条线各自独立迭代版本号 |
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

## 结果

### 多任务联合预测

Zero-shot v1 的正式运行是 `results/deepseek-flash/multitask/zero-shot-v1/20261022-051556/`。主要问题：模型整体高估风险（标准答案为 3 的样本里 20/32 被预测成 4），并倾向多给第二个标签，详见该目录下的 `report.html`。

Few-shot（每条 dev 样本各自选 k 个 train 示例，其余和 zero-shot 完全一致）的 v1 结果如下，均 143/143 合法预测。v4 / v4b（先写依据）和 bm25-action 的结果见完整对比 [results/comparison.md](results/comparison.md)；早期错误分析草稿见 [results/few-shot-error-analysis.md](results/few-shot-error-analysis.md)。

| 运行 | Task 1 MAE | Task 2a Mean Jaccard | Task 2b Mean Jaccard | 三字段全对 |
| --- | --- | --- | --- | --- |
| zero-shot v1 | 0.301 | 0.811 | 0.726 | 70（49.0%） |
| random k=3 / 5 / 10 / 20（seed 0） | 0.273 / 0.266 / 0.245 / 0.217 | 0.854 / 0.839 / 0.843 / 0.850 | 0.724 / 0.733 / 0.740 / 0.754 | 50.3 / 53.1 / 51.0 / 52.4% |
| bm25 k=3 / 5 / 10 / 20 | 0.266 / 0.231 / **0.189** / 0.196 | 0.853 / **0.867** / 0.862 / 0.852 | 0.752 / 0.779 / **0.793** / 0.759 | 52.4 / 56.6 / **56.6** / 54.5% |

结论：

1. **bm25 k=10 是多任务里最好的配置**：MAE 0.189，相对 zero-shot 0.301 显著更好（配对自举 95% CI [−0.175, −0.049]）。
2. **k=20 没有更好**：与 k=10 的差为 +0.007，CI [−0.028, +0.042]，属噪声。143 条 dev 上，MAE 差距小于约 **0.03** 一律按噪声处理（`src/paired_bootstrap.py`）。
3. 随机组在 k=3→20 上单调变好，BM25 在 k=10 见顶、k=20 回落（MAE 0.189→0.196，Task 2b 0.793→0.759）；「越多越好」对随机组成立，对 BM25 不成立。BM25 在 Task 1 上每个 k 都优于随机，Task 2a 在 k=20 时两者基本持平（0.852 vs 0.850）。随机组只有一个种子，单个小差异可能是噪声。

### 单任务预测

Task 1、2a、2b 各 18 格，**合计 54 格 dev 运行，全部 143/143 合法预测**。

**结果看这一份：[results/SUMMARY.md](results/SUMMARY.md)** —— 每个任务一张表，
一行一个配置，指标 / `Δ` / `run_id` 都写成「无推理 / 有推理」的配对，
Δ 统一以同一条输出格式线的 zero-shot 为基准（`python src/make_summary.py` 生成）。
逐条样本的细表在 [comparison-task1.md](results/comparison-task1.md)、
[comparison-task2a.md](results/comparison-task2a.md)、
[comparison-task2b.md](results/comparison-task2b.md)；
方案、关卡判读与进展日志见 [docs/single-task/](docs/single-task/)，总结见
[00-common.md §11](docs/single-task/00-common.md)。

**最重要的一条：单项都是噪声，合起来才显著。**
每个子任务单独比，拆分的改善都在噪声内；把三个任务的预测按 `example_id` 合并
（`src/assemble_single.py`），用多任务表里的「三字段全对」比，差异是确定的：

| 配置 | MAE↓ | 2a J↑ | 2b J↑ | 三字段全对 | prompt token |
| --- | --- | --- | --- | --- | --- |
| 多任务 `v1` zero-shot | 0.301 | 0.811 | 0.726 | 70（49.0%） | 0.25 M |
| 多任务 `v4` zero-shot | 0.238 | 0.821 | 0.740 | 71（49.7%） | 0.28 M |
| 单任务合并 `answer-v1` | 0.266 | 0.837 | 0.711 | 74（51.7%） | 0.64 M |
| **单任务合并 `reason-v1`** | **0.238** | 0.832 | **0.753** | **79（55.2%）** | 0.72 M |

配对自举（`--metric exact`）：单任务合并 `reason-v1` 对多任务 `v1` −0.063，CI [−0.119, −0.014]；
对 `v4` −0.056，CI [−0.112, −0.007]。参照多任务最优的 few-shot（bm25 k=10）是 56.6%、2.11 M token，
**单任务 zero-shot 用不到三分之一的成本接近了它**。

**各任务最好的单格**（都是选择后的乐观上界）：

| 任务 | 指标 | 最优格 | 分数 | 多任务最优 |
| --- | --- | --- | --- | --- |
| Task 1 | MAE↓ | bm25 k=20 + `reason-v1` | **0.154** | 0.189（bm25 k=10 + v1） |
| Task 2a | J↑ | random k=3 + `reason-v1` | **0.869** | 0.880（random k=3 + v4b） |
| Task 2b | J↑ | bm25 k=10 + `answer-v1` | **0.786** | 0.793（bm25 k=10 + v1） |

**总分之外的三个偏置改善**：Task 1 的高估偏置从 +0.189 压到 −0.056；
Task 2a 的「多给第二个标签」从 55 条（标准答案 29）降到 27 条；
Task 2b 的判断依据让 zero-shot 显著变好（−0.042，CI [−0.083, −0.002]）。

dev 使用次数：多任务 20 + 单任务 54 = **74**。表里所有最优值都是选择后的乐观上界，
不是泛化成绩，真正的泛化成绩看官方隐藏测试集。

## Future Work

- 用 Trace2Skill（从执行轨迹及错误归因中提炼可复用的判断规则，再写回 prompt）优化 instruction，与本项目的 zero-shot / few-shot 基线对照。
