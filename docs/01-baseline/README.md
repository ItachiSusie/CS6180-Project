# 阶段 1：基线（期中汇报内容）

模型 `deepseek-flash`（DeepSeek 官方 API），框架 `src/`，全部在完整 dev（143 条）上运行。比较了：

- **zero-shot**（零样本，prompt 中只有指令、不给已标注示例）与 **few-shot**（少样本，在输入中提供从 train 选出的已标注示例）；
- few-shot 示例的两种选择方式：随机抽样（random）与 BM25 文本检索（BM25，一种基于词频的相似度排序），k=3/5/10/20；
- 输出格式：只输出标签（v1）与「先写简短判断依据、再输出标签」（v4 / v4b）；
- 预测方式：一个 prompt 同时预测三个字段的**多任务联合预测**，与每个子任务单独一个 prompt 的**单任务预测**。

本目录的文档：

| 文档 | 内容 |
| --- | --- |
| [llm-in-context-learning-solution.md](llm-in-context-learning-solution.md) | 基线方案：任务、prompt 设计、示例选择 |
| [reasoning-answer-experiment.md](reasoning-answer-experiment.md) | v4：先写依据再给标签 |
| [next-prompt-experiments.md](next-prompt-experiments.md) | 「先写依据」与单任务对照的实验计划（11-01） |
| [single-task/](single-task/) | 拆成三个单任务：共用设计与每个任务的方案、结果 |

下面是这一阶段的结果汇总。

### 多任务联合预测

Zero-shot v1 的正式运行是 `results/deepseek-flash/multitask/zero-shot-v1/20261022-051556/`。主要问题：模型整体高估风险（标准答案为 3 的样本里 20/32 被预测成 4），并倾向多给第二个标签，详见该目录下的 `report.html`。

Few-shot（每条 dev 样本各自选 k 个 train 示例，其余和 zero-shot 完全一致）的 v1 结果如下，均 143/143 合法预测。v4 / v4b（先写依据）和 bm25-action 的结果见完整对比 [results/comparison.md](../../results/comparison.md)；早期错误分析草稿见 [results/few-shot-error-analysis.md](../../results/few-shot-error-analysis.md)。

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

**结果看这一份：[results/SUMMARY.md](../../results/SUMMARY.md)** —— 每个任务一张表，
一行一个配置，指标 / `Δ` / `run_id` 都写成「无推理 / 有推理」的配对，
Δ 统一以同一条输出格式线的 zero-shot 为基准（`python src/make_summary.py` 生成）。
逐条样本的细表在 [comparison-task1.md](../../results/comparison-task1.md)、
[comparison-task2a.md](../../results/comparison-task2a.md)、
[comparison-task2b.md](../../results/comparison-task2b.md)；
方案、关卡判读与进展日志见 [single-task/](single-task/)，总结见
[00-common.md §11](single-task/00-common.md)。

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
