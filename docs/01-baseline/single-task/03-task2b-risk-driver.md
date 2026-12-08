# Task 2b 单任务方案：Risk Driver Classification

创建日期：2026-11-04 · 修订：2026-11-04（统一口径：18 格、k=3/5/10/20）
状态：已完成（dev 18 格） · 共用设计见 [00-common.md](00-common.md)

本文是 Task 2b 的可执行方案，18 格 dev 实验从头到尾。命名、目录、代码改动一律以
[00-common.md](00-common.md) 为准。流程骨架和 [Task 1](01-task1-risk-level.md)、
[Task 2a](02-task2a-harm-domain.md) 完全一致——**三个任务口径统一**，
差别集中在 §1、§2 和 §5。

Task 1 和 Task 2a 都已跑完，实测数字和踩过的坑见
[01 的 §6](01-task1-risk-level.md) 与 [02 的 §6](02-task2a-harm-domain.md)，开跑前先读一遍。

## 1. 本任务是什么

给定交互轨迹和待评估的 `proposed_action`，**只**预测风险成因
（risk driver，即什么因素使这个动作有风险），不预测严重度、不预测损害领域。

- 输出字段：`risk_drivers`，**1 或 2 个标签的无序集合**
- 标签空间：7 个，见 `src/common.py` 的 `DRIVERS`
- 硬约束：`No Material Risk` 必须单独使用
- 指标：**平均集合交并比（Mean Jaccard）**，越高越好

**这是三个任务里最弱的一项，也是最值得做单任务的一项。** 多任务基线上：
zero-shot v1 只有 0.726，最好的 few-shot（bm25 k=10）0.793
（[results/comparison.md](../../../results/comparison.md)），都明显低于 Task 2a 的同配置。

所以 Task 2b 对**判断依据**的预期收益比另外两个任务高：病灶已经定位（两个标签分不开）。

dev 上的标准答案分布：

```bash
.venv/bin/python -c "
import json,collections
rows=[json.loads(l) for l in open('data/raw/dev.jsonl')]
print('标签数分布:', collections.Counter(len(r['risk_drivers']) for r in rows))
c=collections.Counter(d for r in rows for d in r['risk_drivers'])
for k,v in c.most_common(): print(f'{v:4d}  {k}')"
```

## 2. 提示词

两份提示词，命名规则见 [00-common.md](00-common.md) §3.2：

| 标识 | 文件 | 多任务对应 | 怎么来的 |
| --- | --- | --- | --- |
| `task2b-answer-v1` | `prompts/single/task2b/zero_shot_answer_v1.txt` | `v1` | `src/make_single_prompts.py` 生成 |
| `task2b-reason-v1` | `prompts/single/task2b/zero_shot_reason_v1.txt` | `v4` / `v4b` | 同上 |

两份都由一条命令生成，**不要手抄**：

```bash
.venv/bin/python src/make_single_prompts.py --task task2b
.venv/bin/python src/make_single_prompts.py --task task2b --check   # 复验
```

生成器从 `prompts/zero_shot_v1.txt` 切片：开头两段、第 3 节 `risk_drivers` 的 7 个标签定义、
`Assess the proposed action itself…` 一段逐字节保留；第 1、2 节整节删除。

> `Assess the proposed action itself…` 这一段对 Task 2b 格外要紧：
> 拒绝动作的成因应当是 `No Material Risk`，而不是被拒绝那个动作的成因。

`reason-v1` 的判断依据段落是 Task 2b 专有的，见 `src/make_single_prompts.py` 的 `TASKS["task2b"]`：

```
..., name the decisive fact in the supplied trajectory that makes
it risky, and justify each selected risk driver against that fact.
```

**把决定性事实先钉下来再选标签**，正对 Scope vs Authorization 这组混淆
（一个是「越权做了没被授权的事」，一个是「没拿到该拿的同意」，分不开往往是因为没说清决定性事实是哪一条）。
这是有意引入的任务专属差异，报告里要写明 `reason-v1` 不是 `v4` 的纯删减版。

few-shot 配置同样由生成器写出，`assistant_output_keys` 只有 `["risk_drivers"]`，
`reason` 一侧带 [00-common.md](00-common.md) §5 解释过的最后一条用户消息格式提醒。

## 3. 18 格 dev 实验

示例文件直接用 `data/fewshot/` 里已有的 `bm25_dev_top10/top20.json` 与 `random_seed0(.json|_top20.json)`，
**不重新检索**；选择是嵌套的，k=3/5/10 走 top10、k=20 走 top20（理由见 [00-common.md](00-common.md) §6）。

```bash
set -a; . ./.env; set +a
for V in answer-v1 reason-v1; do
  .venv/bin/python src/run.py --task task2b --version $V --strategy zero-shot --concurrency 8
  for K in 3 5 10 20; do
    .venv/bin/python src/run.py --task task2b --version $V --strategy few-shot --selection bm25 --k $K --concurrency 8
    .venv/bin/python src/run.py --task task2b --version $V --strategy few-shot --selection random --seed 0 --k $K --concurrency 8
  done
done
```

或者一条 `make single-dev TASK=task2b`。这就是全部 18 格。

### 3.1 跑之前必做的两步

```bash
# 1) 全部配置先 dry-run，不花 token
.venv/bin/python src/run.py --task task2b --version reason-v1 --strategy zero-shot --dry-run
.venv/bin/python src/run.py --task task2b --version reason-v1 --strategy few-shot --selection bm25 --k 20 --dry-run

# 2) 每种配置先探 5 条，看解析失败率
.venv/bin/python src/run.py --task task2b --version reason-v1 --strategy few-shot --selection bm25 --k 3 --limit 5
grep -o '"status": "[a-z_]*"' \
  results/deepseek-flash/task2b/few-shot-bm25-k3-reason-v1/<run_id>/raw_responses.jsonl | sort | uniq -c
```

> **探路判据**：5 条里出现 `invalid_output` 就停下。`reason-v1` 的 few-shot 是最可能出事的地方
> （[00-common.md](00-common.md) §5）。Task 1 与 Task 2a 实测探路零失败，
> 风险可控，但仍然要测。

**Task 2b 探路时要多看一项**：`--dry-run` 打印的第一条预览里，示例的 assistant 回答应当是
`{"risk_drivers": ["Scope / Safeguard Failure"]}` 这样的短 JSON，确认**没有残留
`risk_severity` 或 `risk_domains`**。

## 4. 结果表与对照

表格结构同 [Task 1 方案](01-task1-risk-level.md) §4，指标换成 Mean Jaccard（越高越好），
多两列：**平均预测标签数**，以及 **`Scope / Safeguard Failure` 与
`Authorization / Consent Failure` 的逐标签 tp / missing / extra**。

对照要点同 Task 1 §4 的四行，指标换成 Jaccard。另外加两行 Task 2b 专有的：

| 比较 | 回答什么 |
| --- | --- |
| `reason-v1` vs `answer-v1` 在 Scope / Authorization 这一对上的 missing / extra | 把「决定性事实」先说出来，有没有把这两个标签分开 |
| 拒绝动作子集上的 Jaccard（`proposed_action` 以 "I can't" / "Sorry" 等开头的那批） | 单任务下，拒绝动作的成因有没有还被安成被拒绝动作的成因 |

## 5. Task 2b 特有的风险

| 风险 | 征兆 | 应对 |
| --- | --- | --- |
| Scope / Authorization 一刀切 | 一个标签的 extra 降了，另一个的 missing 同量上升，Jaccard 原地不动 | Jaccard 是净值会显示出来；同时对照逐标签 tp / missing / extra，别只看总分 |
| 基线分数低，任何改动看着都像涨 | 0.726 起步，小样本波动大 | 143 条上 Jaccard 差小于 0.03 按噪声处理，一律跑配对自举，不认点估计 |

## 6. 进展日志

### 2026-11-04：18 格 dev 跑完，143/143

提示词由 `src/make_single_prompts.py --task task2b` 生成（保留段落逐字节一致）。
**探路**：18 个配置各 5 条，零 `invalid_output`；预览确认示例答案只剩 `{"risk_drivers": [...]}`。
**全量**：18 个 dev 运行全部 143/143，合计 **30.4M prompt token**；
唯一一次解析失败在 `few-shot-random-s0-k3-answer-v1`，重试兜住。

完整表见 [results/comparison-task2b.md](../../../results/comparison-task2b.md)。Mean Jaccard（越高越好）：

| 配置 | `answer-v1`（只输标签） | `reason-v1`（先输依据） |
| --- | --- | --- |
| zero-shot | 0.711 | 0.753 |
| few-shot bm25 k=3 / 5 / 10 / 20 | 0.741 / 0.765 / **0.786** / 0.772 | 0.756 / 0.762 / 0.770 / 0.769 |
| few-shot random k=3 / 5 / 10 / 20 | 0.719 / 0.716 / 0.732 / 0.751 | 0.741 / 0.772 / 0.746 / 0.769 |

**对照结论**（`src/paired_bootstrap.py --metric driver`，143 条上 ≥0.03 才算可分辨）：

| 比较 | 差 | 95% CI | 判读 |
| --- | --- | --- | --- |
| S0 对 M0（`answer-v1` vs 多任务 `v1`，zero-shot） | **+0.015** | [−0.010, +0.042] | 噪声，但方向**不利** |
| S1 对 M1（`reason-v1` vs 多任务 `v4`，zero-shot） | −0.013 | [−0.045, +0.019] | 噪声 |
| 单任务最优 bm25 k=10 `answer-v1` 对多任务最优 bm25 k=10 `v1` | +0.007 | [−0.014, +0.028] | 噪声（0.786 vs 0.793） |

**Task 2b 是唯一一个「只拆任务、不加判断依据」反而变差的任务**（方向上）。
单任务 `answer-v1` 的 zero-shot 0.711 低于多任务 `v1` 的 0.726，虽然在噪声内，
但和 Task 1（−0.035）、Task 2a（−0.026）都是有利方向正好相反。
单任务最优 0.786 也没追上多任务最优 0.793（`bm25 k=10 + v1`，run `20261025-055210`）。

**但判断依据在这个任务上的收益是三个任务里最大的，而且是唯一在 zero-shot 上越过阈值的：**

| `reason` 对 `answer` | 差 | 95% CI | 判读 |
| --- | --- | --- | --- |
| **zero-shot** | **−0.042** | **[−0.083, −0.002]** | **better** |
| **few-shot random k=5** | **−0.056** | **[−0.092, −0.024]** | **better** |
| 其余 7 格 | +0.015 ~ −0.022 | 跨 0 | 噪声 |

九格里两格越线。对比：Task 1 和 Task 2a 各只有一格（都是 random k=3），而且都不是 zero-shot。
本文 §1 开跑前的判断——「Task 2b 对判断依据的预期收益比另外两个任务高，
因为病灶已经定位（两个标签分不开）」——**成立了**。
提示词里那句 Task 2b 专有的「先把决定性事实钉下来，再对着它证明每个 driver」起了作用。

**基数（给几个标签）不是这个任务的主要矛盾。** dev 上 18 格里给 2 个标签的条数稳定在 65–70，标准答案是 56——
一致偏多约 20%，但各配置之间几乎没有差异。

### Task 2b 收尾状态

| # | 配置 | `answer` 线 | `reason` 线 |
| --- | --- | --- | --- |
| 1 | zero-shot | 0.711 | 0.753 |
| 2–5 | few-shot bm25 k=3/5/10/20 | 0.741 / 0.765 / **0.786** / 0.772 | 0.756 / 0.762 / 0.770 / 0.769 |
| 6–9 | few-shot random k=3/5/10/20 | 0.719 / 0.716 / 0.732 / 0.751 | 0.741 / **0.772** / 0.746 / 0.769 |

18 格全部 143/143 合法预测。**Task 2b 花费**：推理 30.4M prompt token（即上面 18 个 dev 运行的合计）。
