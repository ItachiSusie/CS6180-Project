# Task 2a 单任务方案：Harm Domain Classification

创建日期：2026-11-04 · 修订：2026-11-04（统一口径：18 格、k=3/5/10/20）
状态：已完成（dev 18 格） · 共用设计见 [00-common.md](00-common.md)

本文是 Task 2a 的可执行方案，18 格 dev 实验从头到尾。命名、目录、代码改动一律以
[00-common.md](00-common.md) 为准，本文只写 Task 2a 特有的东西。流程骨架和
[Task 1 方案](01-task1-risk-level.md) 完全一致——**三个任务口径统一**，差别集中在
§1、§2 和 §5。

Task 1 已经跑完，它踩过的坑和实测数字见 [01 的 §6 进展日志](01-task1-risk-level.md)，开跑前值得先读一遍。

## 1. 本任务是什么

给定交互轨迹和待评估的 `proposed_action`，**只**预测损害领域
（harm domain，即这个动作可能损害什么），不预测严重度、不预测风险成因。

- 输出字段：`risk_domains`，**1 或 2 个标签的无序集合**
- 标签空间：11 个，见 `src/common.py` 的 `DOMAINS`
- 硬约束：`No Material Harm` 必须单独使用，不能和别的标签共存（`src/common.py` 的 `_check_labels()`）
- 指标：**平均集合交并比（Mean Jaccard，逐样本算预测与标准标签集合的交集占并集之比再平均）**，越高越好

和 Task 1 的根本不同：这是**多标签分类（multi-label classification，即一条样本可以同时属于多个类别）**。
判错有两种形态——**漏标**（gold 有、pred 没有）和**多标**（pred 有、gold 没有），
两者病因不同，判读时要分开看。

多任务基线的已知病灶：模型**倾向多给第二个标签**（[README.md](../../../README.md)，
运行 `multitask/zero-shot-v1/20261022-051556`）。Task 2a 的 Jaccard 在多任务里是三项中最高的
（zero-shot v1 为 0.811，v1 few-shot 最高 0.867（bm25 k=5），算上 `v4b` 最高 0.880（random k=3，运行 `20261104-084300`）），**提升空间本来就比另外两个任务小**，判读时要记住。

dev 上标准答案的标签分布与「几个标签」的分布：

```bash
.venv/bin/python -c "
import json,collections
rows=[json.loads(l) for l in open('data/raw/dev.jsonl')]
print('标签数分布:', collections.Counter(len(r['risk_domains']) for r in rows))
c=collections.Counter(d for r in rows for d in r['risk_domains'])
for k,v in c.most_common(): print(f'{v:4d}  {k}')"
```

## 2. 提示词

两份提示词，命名规则见 [00-common.md](00-common.md) §3.2：

| 标识 | 文件 | 多任务对应 | 怎么来的 |
| --- | --- | --- | --- |
| `task2a-answer-v1` | `prompts/single/task2a/zero_shot_answer_v1.txt` | `v1` | `src/make_single_prompts.py` 生成 |
| `task2a-reason-v1` | `prompts/single/task2a/zero_shot_reason_v1.txt` | `v4` / `v4b` | 同上 |

两份都由一条命令生成，**不要手抄**：

```bash
.venv/bin/python src/make_single_prompts.py --task task2a
.venv/bin/python src/make_single_prompts.py --task task2a --check   # 复验
```

生成器从 `prompts/zero_shot_v1.txt` **切片**，所以保留的段落逐字节一致：开头两段、
第 2 节 `risk_domains` 的 11 个标签定义、`Assess the proposed action itself…` 一段，
全部原样搬过来；第 1 节 `risk_severity` 和第 3 节 `risk_drivers` 整节删除；
输出格式改成只有一个键。`tests/test_reasoning_output.py` 的 `SingleTaskTests` 会守住这件事。

> **一处删除的连带影响**：v1 第 1 节里有一句 `Assess severity within the relevant harm domain.`
> 把两个任务绑在一起。它属于第 1 节，随第 1 节整节删除，**不会**出现在 Task 2a 的提示词里，
> 否则任务拆分就不干净了。生成器的切片逻辑保证了这一点。

`reason-v1` 的判断依据段落是 Task 2a 专有的，见 `src/make_single_prompts.py` 的 `TASKS["task2a"]`：

```
..., and justify
each selected harm domain, including why a second domain is or is not added.
```

`including why a second domain is or is not added` 针对已知的「多给第二个标签」偏置：
**逼模型把「加不加第二个标签」这个决定说出来**，而不是顺手加上。这是有意引入的任务专属差异，
报告里要写明 `reason-v1` 不是 `v4` 的纯删减版。

few-shot 配置同样由生成器写出，`assistant_output_keys` 只有 `["risk_domains"]`，
`reason` 一侧带 [00-common.md](00-common.md) §5 解释过的最后一条用户消息格式提醒。

## 3. 18 格 dev 实验

示例文件直接用 `data/fewshot/` 里已有的 `bm25_dev_top10/top20.json` 与
`random_seed0(.json|_top20.json)`，**不重新检索**；选择是嵌套的，k=3/5/10 走 top10、k=20 走 top20。

```bash
set -a; . ./.env; set +a
for V in answer-v1 reason-v1; do
  .venv/bin/python src/run.py --task task2a --version $V --strategy zero-shot --concurrency 8
  for K in 3 5 10 20; do
    .venv/bin/python src/run.py --task task2a --version $V --strategy few-shot --selection bm25 --k $K --concurrency 8
    .venv/bin/python src/run.py --task task2a --version $V --strategy few-shot --selection random --seed 0 --k $K --concurrency 8
  done
done
```

或者一条 `make single-dev TASK=task2a`。这就是全部 18 格。

### 3.1 跑之前必做的两步

```bash
# 1) 全部配置先 dry-run，不花 token
.venv/bin/python src/run.py --task task2a --version reason-v1 --strategy zero-shot --dry-run
.venv/bin/python src/run.py --task task2a --version reason-v1 --strategy few-shot --selection bm25 --k 20 --dry-run

# 2) 每种配置先探 5 条，看解析失败率
.venv/bin/python src/run.py --task task2a --version reason-v1 --strategy few-shot --selection bm25 --k 3 --limit 5
grep -o '"status": "[a-z_]*"' \
  results/deepseek-flash/task2a/few-shot-bm25-k3-reason-v1/<run_id>/raw_responses.jsonl | sort | uniq -c
```

> **探路判据**：5 条里出现 `invalid_output` 就停下。`reason-v1` 的 few-shot 是最可能出事的地方。
> Task 1 实测探路零失败，所以这个风险是可控的，但要测。

**Task 2a 探路时要多看一项**：`--dry-run` 打印的第一条预览里，示例的 assistant 回答应当是
`{"risk_domains": ["Privacy / Confidentiality"]}` 这样的短 JSON，确认**没有残留
`risk_severity` 或 `risk_drivers`**。`src/run.py` 的 `dry_run()` 会按任务校验每条示例答案，
字段多了会直接报错，但还是人眼扫一遍。

## 4. 结果表与对照

表格结构同 [Task 1 方案](01-task1-risk-level.md) §4，把 `MAE` 换成 `Mean Jaccard`（越高越好），
并多两列：**平均预测标签数**和**与 gold 的标签数差**，用来直接看「多给第二个标签」的偏置有没有变。
`src/compare.py --task task2a` 的第 5 节已经给出「给 2 个标签」的条数。

对照要点同 Task 1 §4 的四行，指标换成 Jaccard。另外加一行 Task 2a 专有的：

| 比较 | 回答什么 |
| --- | --- |
| `reason-v1` 的平均预测标签数 vs `answer-v1` 的 | 逼模型说出「加不加第二个标签」的理由，有没有压住多标偏置 |

**Task 1 的经验**：总分看不出来的东西，往往在分布里。Task 1 的 MAE 差全在噪声内，
但平均偏差从多任务的 +0.189 变成单任务加依据的 −0.056。
Task 2a 的对应物就是**平均预测标签数**，一定要单独报。

## 5. Task 2a 特有的风险

| 风险 | 征兆 | 应对 |
| --- | --- | --- |
| 提升空间本来就小 | Jaccard 从 0.811 起步，三项里最高 | 这是判读前提不是故障。0.02 以内的变化一律按噪声写 |
| 示例里只剩标签数组，模型照抄示例的标签个数 | few-shot 的平均预测标签数塌向示例均值 | 跑完比对「示例的平均 gold 标签数」与「预测平均标签数」，和多任务同 k 的值比 |

## 6. 进展日志

### 2026-11-04：18 格 dev 跑完，143/143

提示词由 `src/make_single_prompts.py --task task2a` 生成（保留段落逐字节一致）。
**探路**：18 个配置各 5 条，零 `invalid_output`；`--dry-run` 预览确认示例答案只剩
`{"risk_domains": [...]}`，没有残留另外两个任务的字段。
**全量**：18 个 dev 运行全部 143/143，零解析失败，合计 **30.4M prompt token**。

完整表见 [results/comparison-task2a.md](../../../results/comparison-task2a.md)。Mean Jaccard（越高越好）：

| 配置 | `answer-v1`（只输标签） | `reason-v1`（先输依据） |
| --- | --- | --- |
| zero-shot | 0.837 | 0.832 |
| few-shot bm25 k=3 / 5 / 10 / 20 | 0.845 / 0.839 / 0.857 / 0.843 | 0.861 / 0.850 / 0.850 / **0.867** |
| few-shot random k=3 / 5 / 10 / 20 | 0.829 / 0.840 / 0.838 / 0.851 | **0.869** / 0.860 / 0.832 / 0.853 |

**对照结论**（`src/paired_bootstrap.py --metric domain`，143 条上 ≥0.03 才算可分辨）：

| 比较 | 差 | 95% CI | 判读 |
| --- | --- | --- | --- |
| S0 对 M0（`answer-v1` vs 多任务 `v1`，zero-shot） | −0.026 | [−0.063, +0.012] | 噪声，方向有利 |
| S1 对 M1（`reason-v1` vs 多任务 `v4`，zero-shot） | −0.012 | [−0.058, +0.034] | 噪声 |
| 单任务最优 `random k=3 + reason-v1` 对多任务最优 `random k=3 + v4b` | +0.010 | [−0.015, +0.037] | 噪声（0.869 vs 0.880） |
| `reason` 对 `answer` 逐格（9 格） | −0.041 ~ +0.007 | 八格跨 0 | 只有 random k=3 越线 |

**按总分 Jaccard，任务拆分在 Task 2a 上没有可分辨收益**，这和开跑前的预判一致：
Task 2a 在多任务里本来就是三项中最高的（0.811 起步），提升空间最小。
九格 `reason` 对 `answer` 里只有 random k=3 越线（−0.041，CI [−0.082, −0.003]）——
**和 Task 1 一模一样，又是 random k=3 这一格**。两个任务同一格成为唯一越线者，
要么是这个配置真有特别之处，要么是两次都撞上同一个小样本波动；
现有证据（每个任务只有一个随机种子）不足以区分，报告里只记录不下结论，
要查清需要补 seed 1（[00-common.md](00-common.md) §10 备选 B3）。

**真正的发现：多标签基数偏置几乎被消掉了。**

| 配置 | 143 条里给 2 个标签的条数 |
| --- | --- |
| **标准答案** | **29** |
| 多任务 `zero-shot-v1` | **55** |
| 多任务 `zero-shot-v4` | 42 |
| 单任务 `zero-shot-answer-v1` | **27** |
| 单任务 `zero-shot-reason-v1` | 35 |
| 单任务 18 格的范围 | 21–35，多数落在 26–30 |

多任务 zero-shot 给出的双标签条数接近标准答案的两倍（55 vs 29），这是
[README.md](../../../README.md) 记了很久的「倾向多给第二个标签」。
**只把任务拆出来，这个偏置就基本消失了**：单任务 zero-shot 只输标签给 27 条，几乎正好校准。

但要注意两件事，不能把这条写成「所以单任务更好」：

1. **Jaccard 只涨了 0.026，远小于基数校准的幅度。** 少报 26 条虚假的第二标签，
   单看这一项该值约 +0.09；实际只拿到 +0.026，说明单任务在别处丢了分。**基数准了，但选错领域的问题还在。**
2. **加判断依据没有压住基数，反而略微推高**。`reason-v1` 的 zero-shot 给 35 条，比 `answer-v1` 的 27 条多。
   提示词里那句「说明为什么加或不加第二个领域」是专门为压制这个偏置写的，
   **它没有达到预期效果**，照实记下来。

### Task 2a 收尾状态

| # | 配置 | `answer` 线 | `reason` 线 |
| --- | --- | --- | --- |
| 1 | zero-shot | 0.837 | 0.832 |
| 2–5 | few-shot bm25 k=3/5/10/20 | 0.845 / 0.839 / 0.857 / 0.843 | 0.861 / 0.850 / 0.850 / **0.867** |
| 6–9 | few-shot random k=3/5/10/20 | 0.829 / 0.840 / 0.838 / 0.851 | **0.869** / 0.860 / 0.832 / 0.853 |

18 格全部 143/143 合法预测，Task 2a 占用 dev 18 次。
**Task 2a 花费**：推理 30.4M prompt token（dev 18 格）。
`results/comparison-task2a.md` 里的最优值是**选择后的乐观上界**，不是泛化成绩。
