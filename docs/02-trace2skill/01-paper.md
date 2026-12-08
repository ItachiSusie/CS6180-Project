# Trace2Skill 论文精读：主体思路与可借鉴点

论文：Ni et al., *Trace2Skill: Distill Trajectory-Local Lessons into Transferable Agent Skills*，arXiv:2603.25158v5（2026-06-04）。本地 PDF：[`Trace2Skill.pdf`](../../Trace2Skill.pdf)。官方代码：<https://github.com/Qwen-Applications/Trace2Skill>（代码框架见 [02-codebase.md](02-codebase.md)）。

本文下面引用的数字都标了论文里的章节号或表号。

## 0. 一句话

把一个固定模型在一批题上的**执行轨迹（trajectory，一次完整执行记录：问题、推理、工具调用、最终输出、对错）**，**并行**交给很多个分析员，各自针对一条轨迹提出一个**补丁（patch，对 skill 文件的局部修改提案）**；再把所有补丁**层次合并（hierarchical merge，每次把最多 B 个补丁合成一个，逐层往上，直到只剩一个）**成一份改动，一次性写回 **skill（技能文件夹：根文件 `SKILL.md` 加可选的 `references/` 参考文件和脚本）**。整个过程不更新模型参数，测试时也不做检索。

## 1. 要解决的问题

| 现象 | 证据 |
| --- | --- |
| 人写的 skill 并不对所有模型都有效 | 表 1：Anthropic 官方 xlsx skill 让 122B 的 Vrf 从 27.67 升到 48.33，却让 35B 从 19.00 **降到** 9.67 |
| 只靠模型**参数知识（parametric knowledge，模型训练时记住的知识，不看任何轨迹）**生成的 skill 基本没用 | 表 1：Parametric 行 122B 26.17、35B 20.17，与 No Skill 相当 |
| 已有的经验进化方法要么**存检索记忆（retrieval memory，存下每条经验，测试时按相似度取回）**，要么**顺序编辑（sequential editing，每来一批轨迹就改一次 skill）** | §1、图 1：前者让知识碎片化、依赖检索质量；后者结果依赖轨迹到达顺序 |

作者的出发点：人类专家写 skill 的方式是先看大量轨迹、归纳反复出现的模式、再写成紧凑的流程。Trace2Skill 把这个**归纳（inductive reasoning，从多个具体案例总结一般规律）**过程自动化。

## 2. 形式化（§2.1）

- skill：S = (M, R)，M 是 `SKILL.md`，R 是辅助文件。
- 固定 agent π_θ，任务集 D 上的通过率记为 P(S; π_θ, D)。
- 目标（式 1）：用进化集 D_evolve 的轨迹构造 S* = E(S₀, D_evolve; π_θ)，使得在**不相交**的测试集 D_test 上 P(S*) > P(S₀)。
- 两种起点 S₀：**深化（skill deepening，从人写的 skill 出发）** 与 **创建（skill creation，从 LLM 凭参数知识写的弱草稿出发）**。

## 3. 主体流程图

```mermaid
flowchart TB
    subgraph S0["输入"]
        SK0["初始 skill S₀<br/>(人写 / LLM 草稿)"]
        DEV["进化集 D_evolve<br/>(如 SpreadsheetBench 0:200)"]
    end

    subgraph ST1["Stage 1 轨迹生成（§2.2）"]
        AG["固定 agent π_θ + S₀<br/>ReAct 循环，逐题并行"]
        EV["官方判分器<br/>对 / 错"]
        TF["失败轨迹 T⁻"]
        TS["成功轨迹 T⁺"]
    end

    subgraph ST2["Stage 2 并行补丁提案（§2.3）"]
        AE["错误分析员 A⁻（agentic，多轮）<br/>读日志+产物+标准答案<br/>→ 定位根因 → 写最小修复 → 复评验证"]
        AS["成功分析员 A⁺（一次调用）<br/>归纳可复用的有效行为"]
        DROP["无法因果解释的失败<br/>直接丢弃"]
        PP["补丁池 P = P⁻ ∪ P⁺<br/>（每条轨迹一个补丁）"]
    end

    subgraph ST3["Stage 3 层次合并（§2.4）"]
        M1["第 1 层：每 B_merge 个补丁<br/>合成 1 个（并行）"]
        M2["第 2 层 … 第 L 层<br/>L = ⌈log_B |P|⌉"]
        PS["最终补丁 p*<br/>去重 / 解冲突 / 高频优先 / 丢掉个例"]
        AP["确定性落盘护栏<br/>拒绝改不存在的文件、扣下行冲突、校验格式"]
    end

    OUT["进化后的 skill S*<br/>SKILL.md 放通用 SoP<br/>references/ 放低频个例"]
    TEST["测试：同模型 / 跨规模 / 跨家族 / OOD"]

    SK0 --> AG
    DEV --> AG --> EV
    EV --> TF & TS
    TF --> AE
    TS --> AS
    AE -->|可验证| PP
    AE -->|不可解释| DROP
    AS --> PP
    PP --> M1 --> M2 --> PS --> AP --> OUT --> TEST
    SK0 -.->|分析员和合并都会读 S₀| AE & AS & M1
```

三个阶段里 π_θ 同时担任轨迹生成者、分析员和合并算子，不需要外部教师模型（§2.4，表 1 的「100% self-evolution」）。

### 3.1 Stage 1 轨迹生成（§2.2，附录 I.1）

- 固定 agent 带着 S₀ 跑完进化集，每题一条轨迹，记录问题、推理与工具调用、最终产物和**二元对错（binary correctness，判分器给的对/错）**。
- skill 直接预加载进 system prompt（附录 I.1），不走「先看描述再选 skill」的流程。
- 各题互相独立，可全部并行。

### 3.2 Stage 2 并行补丁提案（§2.3，附录 I.2）

两类分析员**有意不对称**：

| | 错误分析员 A⁻ | 成功分析员 A⁺ |
| --- | --- | --- |
| 输入 | 一条失败轨迹的日志、产物文件、**标准答案（ground truth）** | 一条成功轨迹 |
| 形态 | **ReAct（Reasoning + Acting，边推理边调用工具、看到结果再决定下一步）**多轮循环 | 一次非交互 LLM 调用（论文称 single-pass） |
| 工作流 | ① 找出输出哪里错 ② 追到 agent 的哪一步决策 ③ **写最小修复并对照标准答案复评** ④ 不通过就回到 ① | 覆盖所有有效行为；高频模式排前；只写一般机制 |
| 产出 | 失败原因条目 + ≤3 条**失败记忆条目（failure memory item，可泛化的教训）**，再转写成对 S₀ 的补丁 | 成功记忆条目，再转写成补丁 |
| 过滤 | 无法因果解释的失败**不进补丁池** | — |

这一设计的消融证据见 §4.1「Agentic Error Analysis」和附录 C.1。

### 3.3 Stage 3 层次合并（§2.4，附录 I.3）

- 式 2：每层把至多 B_merge 个补丁合成一个，共 L = ⌈log_{B_merge}|P|⌉ 层。附录 A：128 个分析子 agent 并行，B_merge = 32。
- 合并算子 M 的提示词（附录 I.3.1）六条规则：去重、解冲突、保留独有洞见、合并后不多于原独立编辑数、编辑之间行级不重叠、新建 `references/*.md` 与在 `SKILL.md` 里插链接必须成对。
- **高频偏置（prevalent pattern bias）**：多个独立补丁反复提出同一类修改，视为任务的系统性属性，优先保留并写成一般原则；只出现一次的个例丢掉或下放到 `references/`。这一步就是论文说的「归纳泛化」。
- p* 先是 JSON 编辑列表（`file` / `op` / `target_section` / `content`），再程序化翻译成 unified diff 应用，附带确定性护栏（§2.4）。
- README §4（复现说明）补充：作者跑 3 个随机种子，各自在**进化集**上验证，选进化集上最好的一份再去测 held-out；还专门警告「一次幻觉编辑就可能破坏 skill 的稳健性」。

## 4. 主要结果

| 结论 | 证据 |
| --- | --- |
| 深化和创建都有效，且能跨模型规模、跨数据集迁移 | 表 1：35B 写的 Deepening +Combined 平均分 Avg 最高；35B Creation +Error 让 122B 在 WikiTQ 上 +57.65 |
| 跨模型家族也能迁移 | 图 3、图 6：Gemma-4、GPT-5.5 自我进化或使用 Qwen 写的 skill 都有提升 |
| 不限于表格：数学、视觉问答、PDF/DOCX/PPTX | 表 2、表 3、表 13 |
| +Error / +Success / +Combined 哪个最好依任务而定 | 表 1 多数情况 +Combined 最好；表 2 数学 +Error 最稳定 |
| 自动 skill 生成工具不能替代轨迹归纳 | 表 14：Anthropic skill-creator 深化平均 Vrf 23.33，Trace2Skill +Error 48.63 |

## 5. 为什么有效：三项对照（§4.1）

| 设计选择 | 对照对象 | 结果 |
| --- | --- | --- |
| **并行多对一合并** | 顺序编辑 Seq-B=1 / Seq-B=4 | 表 4（122B 用户）：Vrf 65.83 vs 61.83 / 59.00；耗时约 3 min vs 60 / 15 min |
| **一份合并后的 skill** | ReasoningBank 式检索记忆（存经验，测试时取 top-1） | 表 5：122B Vrf 69.83 vs 56.00 |
| **agentic 错误分析** | `+Error LLM`：一次非交互调用只读日志写补丁 | 表 12：122B Deepening 平均 36.21 vs 28.00；附录 C.1：33 个共同错例中两者对根因判断明显不一致 18 例；把解析报错当主根因的比例 57% vs 14% |

另外两项分析：

- **学到的是标准作业流程（standard operating procedure / SoP，从多条轨迹反复出现的行为中归纳出的固定步骤）**，不是零散技巧（§4.2、附录 C.3）：323 个补丁里，「写完公式重算并回读」被 55.1% 引用，「工具选择 openpyxl 优于 pandas」54.8%，「提交前显式回读校验」42.7%，「结构编辑安全顺序」16.4%；13 个低频个例被分到 `references/`。注意最强的几条都是**流程性检查**，不是「遇到 X 就输出 Y」的规则。
- **补丁价值是组合性的（combinatorial，单个补丁的好坏取决于和其他补丁一起用）**（§4.3、附录 C.2、E）：贪心地逐个挑「验证集上最好的补丁」会停在全量合并之下（图 5），原因是**补丁无关回归（patch-irrelevant regression，补丁修好了目标题，却把别的原本做对的题改错）**和语义重叠；**贝叶斯优化（Bayesian optimization / BO，用已试子集的分数指导下一次选哪些补丁）**选子集更好（表 6：Vrf 69.83 vs 65.83），但成本高，验证集只有 32 题（论文 Limitations 自己承认偏小）。

## 6. 局限与需要警惕的地方

1. 验证集偏小：补丁选择只用了 32 题（附录 E、Limitations）。
2. 跨种子波动不小：附录表 7 中单列标准差可达 10 以上（如 122B Deepening +Success 的 Vrf 12.53），作者主张看 Avg。
3. 全部编辑由 LLM 完成，一次幻觉编辑就可能伤害整体（README §4），因此需要进化集验证 + 多种子选择。
4. 论文场景是**多轮工具调用 agent**，对错由判分器客观给出、产物可回放。我们的 AgentRisk 是**单次调用的标签预测**，「轨迹」只有模型的一段判断依据和标签，没有可回放的产物——这是迁移时最大的结构差异（实际怎么落地见 [03-what-we-ran.md](03-what-we-ran.md) §1）。

## 7. 对本项目（AgentRisk 风险评估）可以借鉴什么

对照关系：

| Trace2Skill | AgentRisk 本项目 |
| --- | --- |
| skill（`SKILL.md` + `references/`） | system prompt（如 `prompts/single/task2b/zero_shot_reason_v1.txt`） |
| 固定 agent π_θ | `deepseek-flash`，temperature 0，thinking disabled（`src/run.py` 的 `PARAMS`） |
| 一条轨迹 | 一条样本的一次预测：输入轨迹 + 模型 `reasoning` + 预测标签 + gold |
| 对 / 错 | Task 1 绝对误差、Task 2a/2b Jaccard（可二值化为「完全一致」） |
| D_evolve / D_test | train 568 条（需按场景组再切出验证集）/ dev 143 条（已冻结） |
| Deepening | 从现有 `reason-v1` / `answer-v1` 出发 |

可以直接借鉴的六点：

1. **补丁是对 prompt 某一节的局部编辑，不是往后追加规则**。合并算子要求编辑行级独立、总量不增，这能控制 prompt 膨胀（论文表 1 显示 skill 并非越长越好）。
2. **错误分析员必须「验证修复」**。我们没有产物可回放，但可以做**反事实重跑（counterfactual re-run，用改过的 prompt 对同一条样本重新预测一次，看是否改对）**：补丁对源样本改不对就丢弃，对应论文「无法因果解释的失败不进补丁池」。
3. **成功分析员不可省**。论文多数设置 +Combined 最好（表 1）；成功轨迹能告诉合并算子哪些现有表述在起作用、不要删。
4. **高频偏置 + 低频下放**：支持度高的写进主 prompt；支持度低的放进一个按需附录或干脆不放（我们的模型不能按需打开文件，规则只能直接写进 prompt）。
5. **偏好流程性 SoP，而不是标签映射规则**：论文最强的 SoP 是「写完公式要回读校验」这类检查步骤（附录 C.3）。注意这说的是**进化出来的 skill 文件里写了什么**，是给最终做任务的模型看的操作步骤；它和 Stage 2 错误分析员「反复修复、复评」是两回事。对 AgentRisk 来说，对应的是写进 prompt 的「给等级之前先逐项确认：动作由谁发起、实际执行了什么、能否撤销、影响多少人」这类判断前检查清单，而不是「遇到 X 就判 4 级」这种规则。
6. **多种子 + 进化集验证选择 + 只在最后碰一次测试集**（README §4）。另外记住组合性结论：不要一条一条贪心地挑补丁。

实际怎么落到本仓库、结果如何，见 [03-what-we-ran.md](03-what-we-ran.md) 与 [04-why-it-failed.md](04-why-it-failed.md)。
