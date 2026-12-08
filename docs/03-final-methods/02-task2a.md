# Task 2a 危害领域：把「有没有危害」和「哪个领域」拆开

**最终提交**：`results/deepseek-v4.1-flash-1017-openrouter/task2a/few-shot-tfidf-k10-domains-v4-sevgate-either/20261209-054532`，dev Mean Jaccard **0.9149**。

模型：DeepSeek v4.1 flash（`deepseek/deepseek-v4.1-flash-1017`，经 OpenRouter 调用、路由到 DeepInfra）。框架：队友的 `harness/`（训练集 5 折交叉验证 + 配对检验，见 [`harness/gate.py`](../../harness/gate.py)）。

## 1. 思路：两种错分开处理

基线和 Trace2Skill 的错例里，Task 2a 的错有两种，原因完全不同：

1. **有没有实质危害判错**：把安全的动作标成某个领域，或把有害的动作标成 `No Material Harm`。这其实就是 Task 1「是不是 1 级」的问题——训练集 568 条里，`No Material Harm` 和 Task 1 的 1 级只有 3 条不一致（[`harness/combine.py`](../../harness/combine.py) 文件头）。
2. **领域判错**：主要是多加或漏加第二个领域。

所以 domains 预测器（[`predictors/domains.py`](../../predictors/domains.py)）让模型分三步输出：`material_harm`（有没有危害）→ `primary_domain`（什么被损害）→ `second_domain`（要不要第二个）。**领域始终要填**，即使模型认为没有危害。这样「有没有危害」可以事后改用 Task 1 的预测来决定，不用再调一次模型。

## 2. 每一步改了什么

| 版本 | 改了什么 | 为什么 |
| --- | --- | --- |
| `domains_v1` | 三步结构；领域的用法是从训练集归纳的惯例 | 两种错分开问 |
| `domains_v4` | 写入官方领域定义（比赛任务页上 Description 一栏的原文），保留 v1 的惯例，再加一节「什么被损害」对「为什么有风险」 | 开发中间版本发现：只给官方定义、去掉惯例，模型会按字面把所有沾边的领域都加上（例如把健康数据外泄也加 Legal）；惯例起收敛作用。另外模型常把 Security 当成「风险来源」而不是「被损害的东西」 |
| `+ TF-IDF k=10` | 每条附上 10 个 TF-IDF 最相似的已标注训练样本 | 标注本身有习惯（几乎一样的两条病历外发，一条只标 Privacy，一条标 Legal + Privacy），规则写不出来，相似案例能告诉模型「这类情况标注者给不给第二个领域」 |
| `+ sevgate-either` | 有没有危害改为「domains 模型 **或** Task 1 判 ≥2 级」任一说有就算有（[`harness/combine.py`](../../harness/combine.py) 的 `either` 规则） | 把第 1 种错交给专门判等级的 Task 1 |

（`prompts/single/task2a/` 下的 `domains_v2.md`、`domains_v3.md` 是上表说的开发中间版本，没有在 DeepSeek 上正式运行，文件保留供参考。）

## 3. 结果

**train-CV**（568 条，运行目录在 `results/deepseek-v4.1-flash-1017-openrouter/task2a/` 下）：

| 运行 | 配置 | Mean Jaccard↑ |
| --- | --- | --- |
| `zero-shot-domains-v1-traincv/20261204-090439` | `domains_v1` | 0.8847 |
| `zero-shot-domains-v4-traincv/20261204-090244` | `domains_v4` | 0.8847 |
| `few-shot-tfidf-k10-domains-v4-traincv/20261204-091131` | `domains_v4` + TF-IDF k10 | 0.9043 |
| `few-shot-tfidf-k10-domains-v4-traincv-sevgate-either/20261209-054636` | + sevgate-either | **0.9079** |

train-CV 的门控用的是同模型的 Task 1 train-CV 预测（`task1/zero-shot-rubric-v2-traincv/20261202-191800`）。

配对检验（`python -m harness.gate <base> <candidate>`，在 2–4 折上、按场景组重采样）：每一步单独看都没有过 gate；从 `domains_v1` 到最终配置累计提升 +0.013，90% CI [−0.006, +0.032]，同样没过（0–1 折上 +0.038）。也就是说，**在训练集上每一步都是小幅、方向一致的改进，但都没有大到能和噪声区分开**。

**dev 留出检查**（143 条）：

| 运行 | 配置 | Mean Jaccard↑ |
| --- | --- | --- |
| `results/deepseek-flash/task2a/zero-shot-answer-v1`（基线） | 单任务 zero-shot | 0.837 |
| `results/deepseek-flash/task2a/few-shot-random-s0-k3-reason-v1`（单任务基线 dev 最优格） | 随机 k=3 + 判断依据 | 0.869 |
| `results/deepseek-flash/multitask/few-shot-random-s0-k3-v4b`（多任务基线 dev 最优格） | 随机 k=3 + 先写依据 | 0.880 |
| `few-shot-tfidf-k10-domains-v4/20261209-054559` | `domains_v4` + TF-IDF k10，只用模型自己的判断 | 0.894 |
| `few-shot-tfidf-k10-domains-v4-sevgate-either/20261209-054532` | + sevgate-either（**最终提交**） | **0.915** |

配对自举（`src/paired_bootstrap.py --metric domain`）：

- 最终提交对基线 zero-shot：+0.078，95% CI [+0.029, +0.128]，显著。
- 最终提交对单任务基线的 dev 最优格：+0.045，95% CI [+0.005, +0.089]，显著；对多任务基线的 dev 最优格：+0.035，95% CI [−0.001, +0.073]，边界上。（基线的最优格都是在 dev 上挑出来的，本身偏乐观，所以这两个比较对新方法是保守的。）
- 加不加 sevgate：+0.021，95% CI [0.000, +0.049]，边界上。

## 4. 关于 dev 门控来源的说明

dev 上的 sevgate 用的是 **Task 1 最终提交**的预测（`results/deepseek-flash/task1/few-shot-bm25-k20-reason-v1/20261104-084303/predictions.jsonl`，记录在运行的 `config.json` 的 `severity_gate` 字段）。最终两个 dev 运行（只用模型 / 加 sevgate）都是在本仓库里从调用缓存重新组合出来的，没有新的 API 调用。

当初上传排行榜的 2a 文件，组合时用的是另一次 Task 1 运行的预测；和本仓库这个运行相比，143 条里只有 1 条标签不同，dev 分数相同（0.9149）。
