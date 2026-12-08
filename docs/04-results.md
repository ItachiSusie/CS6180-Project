# 最终结果

## 0. 排行榜成绩（截至 2026-12-09）

参赛队名：**uchihasusie**（Codabench 主页：https://www.codabench.org/user/uchihasusie/ ）

| 任务 | 名次 | 参赛人数 | 排行榜链接 |
| --- | --- | --- | --- |
| Task 1 风险等级 | **13** | 98 | https://www.codabench.org/competitions/18508/#/results-tab |
| Task 2a 危害领域 | **3** | 61 | https://www.codabench.org/competitions/18509/#/results-tab |
| Task 2b 风险驱动因素 | **7** | 60 | https://www.codabench.org/competitions/18510/#/results-tab |

三个任务各自是一个独立的 Codabench 比赛，所以有三个不同的排行榜链接。之后还会继续调整。

## 1. 提交到 AgentRisk 排行榜的配置

| 任务 | 指标 | dev 分数 | 运行目录（`results/` 下） | 模型 | 方法 |
| --- | --- | --- | --- | --- | --- |
| Task 1 风险等级 | MAE↓ | **0.1538** | `deepseek-flash/task1/few-shot-bm25-k20-reason-v1/20261104-084303` | `deepseek-flash` | 单任务指令 + 判断依据 + BM25 检索 20 条示例（基线阶段的配置） |
| Task 2a 危害领域 | Mean Jaccard↑ | **0.9149** | `deepseek-v4.1-flash-1017-openrouter/task2a/few-shot-tfidf-k10-domains-v4-sevgate-either/20261209-054532` | DeepSeek v4.1 flash（OpenRouter） | 官方定义 + 归纳惯例的 `domains_v4` + TF-IDF 检索 10 条 + Task 1 把关 |
| Task 2b 风险驱动因素 | Mean Jaccard↑ | **0.8252** | `deepseek-flash/task2b/few-shot-bm25-k10-facts-v4/20261126-091816` | `deepseek-flash` | facts 格式 + 官方定义 + 编码手册 + BM25 检索 10 条 |

- 每个分数都可以复算：`python src/evaluate.py results/<上表目录>`。
- `deepseek-flash` 是 DeepSeek 官方 API 上的 flash 模型（temperature 0，关闭思考模式，见 `src/run.py`）；DeepSeek v4.1 flash 是 `deepseek/deepseek-v4.1-flash-1017`，经 OpenRouter 调用、路由到 DeepInfra（见 `harness/llm.py`）。
- dev 分数是开发反馈，不是泛化成绩：三项配置都经过在 dev 上的选择，偏乐观（各自的说明见 [03-final-methods/](03-final-methods/)）。

## 2. 和基线比

| 任务 | 基线 zero-shot | 基线 dev 最优格 | 最终提交 | 对基线 zero-shot（95% CI） | 对基线最优格（95% CI） |
| --- | --- | --- | --- | --- | --- |
| Task 1 MAE↓ | 0.266（单任务 `answer-v1`） | 0.154（就是最终提交） | 0.154 | −0.112 [−0.175, −0.049] | — |
| Task 2a J↑ | 0.837（单任务 `answer-v1`） | 0.880（多任务随机 k=3 `v4b`） | 0.915 | +0.078 [+0.029, +0.128] | +0.035 [−0.001, +0.073] |
| Task 2b J↑ | 0.711（单任务 `answer-v1`） | 0.793（多任务 BM25 k=10 `v1`） | 0.825 | +0.114 [+0.062, +0.167] | +0.033 [−0.005, +0.072] |

显著性用 `src/paired_bootstrap.py`（`--metric mae|domain|driver`）。对「基线最优格」的比较是保守的：那一格本身就是在 dev 上从几十格里挑出来的。

## 3. 每一阶段对最终结果的贡献

| 阶段 | Task 1 | Task 2a | Task 2b |
| --- | --- | --- | --- |
| 基线（[01-baseline/](01-baseline/)） | **最终配置来自这里** | 单任务拆分、检索示例 | 单任务拆分、检索示例、判断依据 |
| Trace2Skill（[02-trace2skill/](02-trace2skill/)） | 变差，弃用；确认错误主要是读证据 | 噪声内变好，弃用；确认错误主要是定义 | 没收益，弃用；确认缺的是定义 |
| 最终方法（[03-final-methods/](03-final-methods/)） | 判定标准在 train-CV 有效但 dev 没超过基线，不换 | 拆开「有没有危害」与「哪个领域」+ 检索 + Task 1 把关 | 官方定义 + 读全部错例写成编码手册 |

## 4. 没有收录的内容

- 上传的提交文件本身不在本仓库；它们和上表运行目录里的 `predictions.jsonl` 逐条核对过，Task 1、2b 完全一致。
- Task 2a 上传文件的组合用的是另一次 Task 1 运行的预测，和本仓库的 dev 运行有 1 条标签不同、dev 分数相同（见 [03-final-methods/02-task2a.md](03-final-methods/02-task2a.md) §4）。
- `train_val` 上的运行没有收录（`results/_smoke/` 不提交），引用到的数字都标明了「不能在本仓库复算」。
