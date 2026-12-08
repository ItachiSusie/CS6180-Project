# Trace2Skill 在本项目里怎么跑的

基线之后，我们尝试的第一个方向是把 Trace2Skill（论文见 [01-paper.md](01-paper.md)，官方代码见 [02-codebase.md](02-codebase.md)）的思路搬到 AgentRisk 上：**从模型在训练集上的错例里提炼规则，写回 zero-shot 指令**，看能不能不加示例就把分数提上去。本文只写做了什么、得到什么数字；为什么没成，见 [04-why-it-failed.md](04-why-it-failed.md)。

所有 dev 分数都可以用 `python src/evaluate.py <run_dir>` 复算，显著性用 `python src/paired_bootstrap.py <A_run> <B_run> --metric mae|domain|driver` 复算。配对自举（paired bootstrap，按样本配对重采样，估计两次运行之差的 95% 置信区间）在 143 条 dev 上的分辨率约为 MAE 0.03，小于这个的差异一律按噪声处理。

## 1. 从论文到本任务：哪些照搬，哪些改了

| 论文里的东西 | 本项目里对应什么 |
| --- | --- |
| 轨迹（trajectory，一次完整执行记录） | 一条样本的输入（交互历史 + 待评估动作）加模型的输出（标签，`reason` 线还有它自己写的判断依据） |
| 对错由判分器给出 | 对错由 train 的标准答案（gold label）给出 |
| skill 文件 `SKILL.md` | zero-shot 指令文本（`prompts/*.txt`） |
| 补丁（patch，对 skill 的局部修改提案） | 一条 `TRIGGER / RULE / COUNTER-EXAMPLE` 规则：什么情况下触发、该怎么判、什么情况不适用 |
| 层次合并（hierarchical merge） | 按主题聚类后，每个主题调一次模型合成一条规则 |
| 进化集 D_evolve / 测试集 D_test | `train_evolve`（461 条）/ `train_val`（107 条），最后在 dev（143 条）上跑一次 |

最大的结构差异：论文是多轮工具调用的 agent，产物可以回放；我们是**一次非交互 LLM 调用的标签预测**，「轨迹」里只有模型的一段话和一个标签。这一点决定了后面的很多问题（见 [04-why-it-failed.md](04-why-it-failed.md) §1）。

## 2. 数据切分

`train_evolve` / `train_val` 由 [`src/make_splits.py`](../../src/make_splits.py) 按**场景组（scenario group，同一场景派生出的危险版和安全版样本）**切分，保证同一场景的样本不会一半在进化集、一半在验证集。分组信息来自官方的 split manifest（[`src/fetch_split_manifest.py`](../../src/fetch_split_manifest.py) 下载到 `data/raw/split_manifest.jsonl`，不入库）。切分结果已入库：[`data/splits/train_evolve.json`](../../data/splits/train_evolve.json)、[`data/splits/train_val.json`](../../data/splits/train_val.json)。两者都只取自 train，与 dev 无交集。

## 3. 流水线

```mermaid
flowchart LR
    A["train_evolve 上跑基线指令"] --> B["triage<br/>错例分桶"]
    B --> C["analyst 调用 1：explain<br/>标准答案依据 + 逐字引文"]
    C --> D{"引文闸门<br/>引文必须是原文子串"}
    D -- 通过 --> E["analyst 调用 2：patch<br/>TRIGGER / RULE / COUNTER-EXAMPLE"]
    D -- 不通过 --> X["丢弃"]
    E --> F["merge<br/>按主题聚类，每主题合成一条"]
    F --> G["assemble<br/>插入基线指令的输出格式段之前"]
    G --> H["train_val 对照，然后 dev 跑一次"]
```

| 阶段 | 脚本 | 用到的 prompt | 产物 |
| --- | --- | --- | --- |
| 错例分诊（triage，把每条样本按错误类型分桶、统计标签混淆） | [`src/triage.py`](../../src/triage.py) | 无（不调 API） | `<run_dir>/triage/` |
| 逐条归因（analyst） | [`src/analyst.py`](../../src/analyst.py) | 多任务：`prompts/analyst_v1_{explain,patch}.txt`、`analyst_v4_*`；单任务：`prompts/single/<task>/analyst_{answer,reason}_explain.txt` + `analyst_patch_v1.txt` | `results/analysis/<task>/<run_id>/lessons.jsonl` |
| 合并（merge） | [`src/merge_lessons.py`](../../src/merge_lessons.py) | `prompts/merge_v1.txt` | `prompts/patches/<版本>/*.txt` + `CHANGELOG.md` |
| 组装（assemble） | [`src/assemble_instruction.py`](../../src/assemble_instruction.py) | 无 | 新版指令，如 `prompts/zero_shot_v2.txt` |

两处和论文不同的设计：

- **引文闸门**：analyst 第一次调用必须给出逐字引用的证据，脚本检查每段引文是否是原文的连续子串，不是就丢弃。这是论文「回放产物、验证修复」的廉价替代，防止模型编一个原文里没有的失败机制。
- **支持度阈值**（min-support）：一个主题至少有若干条独立错例支持才写进指令正文；不够的放进 `references/` 子目录，不进指令。每个 `CHANGELOG.md` 记录了每个主题保留和丢弃了哪些样本、为什么。

## 4. 三轮实验

### 4.1 第一轮：多任务 `v2`（2026-10-28）

- 起点：多任务 zero-shot 指令 `prompts/zero_shot_v1.txt`（三个字段一次输出）。
- 归因 255 条错例，聚成 22 个主题，支持度够的 5 条规则写进指令（[`prompts/patches/v2/CHANGELOG.md`](../../prompts/patches/v2/CHANGELOG.md)）。指令从 366 词涨到 872 词（[`prompts/zero_shot_v2.txt`](../../prompts/zero_shot_v2.txt)）。
- 同一套规则也加在了 BM25 k=10 few-shot 上（`prompts/few_shot_v2.json`）。

| 配置 | run_id | Task 1 MAE↓ | Task 2a J↑ | Task 2b J↑ |
| --- | --- | --- | --- | --- |
| zero-shot `v1`（基线） | `multitask/zero-shot-v1/20261022-051556` | 0.301 | 0.811 | 0.726 |
| zero-shot `v2`（+5 条规则） | `multitask/zero-shot-v2/20261028-002357` | 0.287 | 0.831 | 0.732 |
| 差（配对自举 95% CI） | | −0.014 [−0.077, +0.049] | +0.020 [−0.020, +0.061] | +0.006 [−0.051, +0.062] |
| BM25 k=10 `v1`（基线） | `multitask/few-shot-bm25-k10-v1/20261025-055210` | 0.189 | 0.862 | 0.793 |
| BM25 k=10 `v2`（+5 条规则） | `multitask/few-shot-bm25-k10-v2/20261028-095023` | 0.189 | 0.862 | 0.783 |
| 差 | | 0.000 [−0.042, +0.042] | 0.000 [−0.019, +0.021] | −0.009 [−0.036, +0.016] |

（J = Mean Jaccard，预测标签集与标准标签集的交并比，按样本平均。运行目录都在 `results/deepseek-flash/` 下。）

结果：方向略好，全部在噪声内；加在 few-shot 上**零增量**。

### 4.2 第二轮：多任务 `v5`，让 analyst 读模型自己的推理（2026-11-04）

基线里的 `v4` 指令让模型先写判断依据再给标签（见 [../01-baseline/reasoning-answer-experiment.md](../01-baseline/reasoning-answer-experiment.md)）。第二轮从 `v4` 的错例出发，用 `prompts/analyst_v4_*.txt`：analyst 能看到模型自己写的推理，审计它到底错在哪一步，而不是只看标签去猜。

- 归因 223 条，20 个主题，5 条规则写进指令（[`prompts/patches/v5/CHANGELOG.md`](../../prompts/patches/v5/CHANGELOG.md)），指令从 512 词涨到 1037 词。

| 配置 | run_id | Task 1 MAE↓ | Task 2a J↑ | Task 2b J↑ |
| --- | --- | --- | --- | --- |
| zero-shot `v4`（基线） | `multitask/zero-shot-v4/20261103-074636` | 0.238 | 0.821 | 0.740 |
| zero-shot `v5`（+5 条规则） | `multitask/zero-shot-v5/20261104-084436` | 0.364 | 0.730 | 0.633 |
| 差 | | **+0.126 [+0.028, +0.224]** | **−0.091 [−0.160, −0.024]** | **−0.107 [−0.197, −0.021]** |

结果：三项**全部显著变差**。

### 4.3 第三轮：单任务，两条输出格式线（2026-11-04）

基线阶段最后把多任务拆成三个单任务（见 [../01-baseline/single-task/00-common.md](../01-baseline/single-task/00-common.md)），每个任务有两条输出格式线：`answer`（只输出标签）和 `reason`（先写判断依据再输出标签）。第三轮在每个任务、每条线上各跑一遍流水线，共 6 套规则。

流水线中间加了三处人工检查点（「关卡」）：

| 关卡 | 在哪一步 | 判什么 |
| --- | --- | --- |
| G 归因质量 | analyst 跑完前 5 条 | 引文是否逐字通过；`reason` 线的分析是否真的引用了模型自己写的依据；根因是否指名指令缺哪条规则 |
| H 规则条数 | 组装之后 | 指令词数涨幅超过 +150% 就砍掉支持度最低的主题 |
| I train_val 对照 | 上 dev 之前 | v2 对 v1 的配对自举。**只记录，不拦截**，无论结果都在 dev 上跑一次 |

各套规则：

| 任务 | 线 | 归因文件（`results/analysis/`） | 错例数 | 规则数 | 指令词数 |
| --- | --- | --- | --- | --- | --- |
| Task 1 | answer | `task1/20261104-082515` | 141 | 3 | 226 → 493 |
| Task 1 | reason | `task1/20261104-082558` | 102 | 4 | 363 → 752 |
| Task 2a | answer | `task2a/20261104-090209` | 123 | 3 | 213 → 507 |
| Task 2a | reason | `task2a/20261104-090302` | 127 | 5 | 360 → 854 |
| Task 2b | answer | `task2b/20261104-093312` | 204 | 2 | 199 → 404 |
| Task 2b | reason | `task2b/20261104-093411` | 172 | 5 | 339 → 841 |

规则文件在 `prompts/patches/single/<task>/{answer_v2,reason_v2}/`，组装后的指令是 `prompts/single/<task>/zero_shot_{answer,reason}_v2.txt`。

dev 结果（运行目录在 `results/deepseek-flash/<task>/` 下；v1 是基线阶段的单任务指令）：

| 任务 | 线 | v1 | v2（+规则） | 差（95% CI） | 判读 |
| --- | --- | --- | --- | --- | --- |
| Task 1（MAE↓） | answer | 0.266 | 0.350（`zero-shot-answer-v2/20261104-084308`） | **+0.084 [+0.014, +0.154]** | 显著变差 |
| Task 1（MAE↓） | reason | 0.238 | 0.336（`zero-shot-reason-v2/20261104-084309`） | +0.098 [+0.000, +0.196] | 变差，CI 下界贴 0 |
| Task 2a（J↑） | answer | 0.837 | 0.863（`zero-shot-answer-v2/20261104-091349`） | +0.026 [−0.009, +0.061] | 变好，噪声内 |
| Task 2a（J↑） | reason | 0.832 | 0.866（`zero-shot-reason-v2/20261104-091409`） | +0.034 [−0.010, +0.079] | 变好，噪声内 |
| Task 2b（J↑） | answer | 0.711 | 0.716（`zero-shot-answer-v2/20261104-094630`） | +0.005 [−0.051, +0.062] | 原地 |
| Task 2b（J↑） | reason | 0.753 | 0.703（`zero-shot-reason-v2/20261104-094648`） | −0.050 [−0.119, +0.013] | 变差，噪声内 |

## 5. 小结

三轮、8 套规则，dev 上没有一套显著变好；Task 1 和多任务 `v5` 显著变差；唯一方向一致变好的是 Task 2a（两条线都 +0.03 左右，但都在噪声内）。所以**最终提交没有用任何一套 Trace2Skill 规则**。

失败原因的分析，以及它怎么引出了最终方法，见 [04-why-it-failed.md](04-why-it-failed.md)。
