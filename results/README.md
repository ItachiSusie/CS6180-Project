# Results

目录结构：`results/<模型>/<任务>/<实验名>/<run_id>/`，`<任务>` 是 `multitask`（多任务联合预测）或 `task1` / `task2a` / `task2b`（单任务），另有 `single-merged/`（三个单任务预测按 `example_id` 合并），`run_id` 是运行开始时的时间戳。每次运行一个独立目录，不覆盖旧结果。

实验名：

| 实验名 | 含义 |
| --- | --- |
| `zero-shot-v1` | zero-shot，prompt 版本 v1 |
| `few-shot-random-s<seed>-k<k>-v1` | 每条 dev 样本随机抽 k 个 train 示例，种子 `<seed>` |
| `few-shot-bm25-k<k>-v1` | 每条 dev 样本用 BM25（只用 `formatted_interaction`）检索 k 个最相似的 train 示例 |
| `few-shot-bm25-action-k<k>-v1` | 同上，检索文本加上 `proposed_action` |
| `zero-shot-v4` / `few-shot-*-v4` | 换成 `prompts/zero_shot_v4.txt`：先写简短判断依据再输出标签，标签定义与 v1 相同 |
| `few-shot-*-v4b` | 与 v4 同一份 system prompt，在最后一条用户消息加格式提醒（`prompts/few_shot_v4b.json`） |
| `<task>/zero-shot-{answer,reason}-v1`、`<task>/few-shot-*-{answer,reason}-v1` | 单任务：`answer` 只输出标签，`reason` 先写依据再输出标签 |
| `multitask/zero-shot-v2`、`multitask/few-shot-bm25-k10-v2`、`multitask/zero-shot-v5` | Trace2Skill：在 v1 / v4 指令上加入从错例提炼的规则（[docs/02-trace2skill/03-what-we-ran.md](../docs/02-trace2skill/03-what-we-ran.md)） |
| `<task>/zero-shot-{answer,reason}-v2` | Trace2Skill：单任务 v1 指令加规则 |
| `task2b/*-facts-v1`、`*-facts-v3`、`*-facts-v4` | Task 2b 的 facts 线：v1 先引事实再判断，v3 加官方定义，v4 再加编码手册（[docs/03-final-methods/03-task2b.md](../docs/03-final-methods/03-task2b.md)） |

末尾的 `v1` 是 few-shot 拼装规范 `prompts/few_shot_v1.json` 的版本，不表示种子。换种子请看实验名里的 `s<seed>`。每个运行的 `config.json` 记录了 selection / seed / k 和选择文件的 SHA-256。

## 正式 baseline

| 运行 | 说明 |
| --- | --- |
| `deepseek-flash/multitask/zero-shot-v1/20261022-051556/` | zero-shot v1，完整 dev，143/143 条合法预测 |
| `deepseek-flash/multitask/few-shot-random-s0-k{3,5,10}-v1/` | few-shot 随机组，seed 0，各 143/143 |
| `deepseek-flash/multitask/few-shot-bm25-k{3,5,10}-v1/` | few-shot BM25 组，各 143/143 |
| `deepseek-flash/multitask/few-shot-random-s0-k20-v1/20261027-225811/` | 随机组 k=20（selection `random_seed0_top20.json`），143/143 |
| `deepseek-flash/multitask/few-shot-bm25-k20-v1/20261027-225802/` | BM25 组 k=20（selection `bm25_dev_top20.json`），143/143 |

## harness 的运行

`harness/` 的运行同样放在 `results/<模型>/<任务>/<实验名>/<run_id>/`，模型目录是 `deepseek-v4.1-flash-1017-openrouter/`。实验名规则：

`<zero-shot | few-shot-<检索方法>-k<k>>-<prompt>[-traincv][-sevgate-<规则>]`

| 段 | 含义 |
| --- | --- |
| `zero-shot` / `few-shot-tfidf-k10` / `few-shot-bm25-k5` | 不附示例 / 附 TF-IDF 检索的 10 条 / 附 BM25 选择文件的前 5 条（和 `src/` 的 few-shot 用同一份 `data/fewshot/bm25_dev_top20.json`） |
| `<prompt>` | `prompts/single/<task>/` 下的 prompt 名，如 `domains-v4`、`rubric-v2`、`rubric-v2zs`（去掉校准案例的版本） |
| `-traincv` | 训练集 5 折交叉验证（568 条都有一次折外预测）；没有这个后缀的是 dev |
| `-sevgate-either` | 「有没有危害」由模型 **或** Task 1 预测（≥2 级）任一说有就算有（`harness/combine.py`） |

harness 运行目录里的文件和 `src/` 的不同：没有 `raw_responses.jsonl`，逐条的推理和用量在 `details.jsonl`，汇总在 `report.json` / `report.txt`；`config.json` 的格式与 `src/` 兼容，所以都能用 `src/evaluate.py` 复算。由队友运行的目录另有 `origin.json`（运行人、起止时间，UTC-5）；这两次只留下了预测和报告，能复算分数，不能从缓存重放。

## 归因材料（`analysis/`）

| 目录 | 内容 |
| --- | --- |
| `analysis/<task>/20261104-*/lessons.jsonl` | Trace2Skill 单任务的逐条归因（每个任务两条线各一份），字段见 `src/analyst.py` |
| `analysis/task2b/20261110-061815-codebook/` | Task 2b 编码手册：错例盘点、208 页逐条阅读、主题归纳、最终插入 prompt 的文字（`definition_draft.md`） |

## 汇总

- **[SUMMARY.md](SUMMARY.md)：单任务 vs 多任务的主表**（`python src/make_summary.py` 生成，不要手改）。
  每个子任务一张表，行是配置（zero-shot / few-shot random / few-shot BM25），
  两列是无推理与有推理两条输出格式线，另有三任务合并后的「三字段全对」对照和 run_id 附录。
- [comparison-task1.md](comparison-task1.md) / [comparison-task2a.md](comparison-task2a.md) /
  [comparison-task2b.md](comparison-task2b.md)：单任务的逐条样本细表（`python src/compare.py --task <task>` 生成）。
- [comparison.md](comparison.md)：多任务 20 个运行并排对比（`python src/compare.py` 生成，不要手改）。
- [comparison.html](comparison.html)：同一批运行的交互版（`python src/compare_html.py` 生成）。k 曲线可切三个指标、排行榜可点开混淆矩阵、样本级对比可选任意两个运行。单文件，离线可开。
- [few-shot-error-analysis.md](few-shot-error-analysis.md)：10 月 25 日的 few-shot 错误分析草稿。

## 每个运行目录里的文件

| 文件 | 内容 |
| --- | --- |
| `prompt.txt` | 本次实际使用的 system prompt |
| `prompt_preview.txt` | 仅 few-shot：第一条样本收到的完整消息，可读 |
| `messages.jsonl.gz` | 仅 few-shot：每条样本实际发出的完整消息（含示例）；用 `python src/fewshot.py render --run-dir <run_dir> --id <example_id>` 查看某一条。**本地生成，不入库**（k=20 时单个 3–4 MB），clone 后需自己重跑才有 |
| `config.json` | 数据版本和 hash、模型、参数、prompt hash、SDK 版本、每次启动的记录 |
| `predictions.jsonl` | 每条样本的 `example_id` 和三个预测字段 |
| `raw_responses.jsonl` | 每次尝试的原始响应、耗时、错误和 token 用量（重试也在里面）。随 run 目录提交；`few-shot-bm25-action-k{3,5,10}-v1` 三个运行缺这个文件，`evaluate.py` 对它们只重算分数，token 用量沿用 `metrics.json` |
| `metrics.json` | `evaluate.py` 生成：样本数、成功/失败数、三个指标、token 总量 |
| `report.html` | `analyze.py` 生成：交互式分析报告，双击用浏览器打开 |
| `error_analysis.md` | 人工写的错误分析和下一轮假设（zero-shot 的还没有；few-shot 的见上面的汇总文件） |

## 其他

- `_smoke/` 是本地试跑结果（如用 train 前几条检查 API），不提交。
- `predictions.jsonl` 是本地结果格式，不是已确认的比赛提交格式。
