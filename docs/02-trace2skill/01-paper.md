# Close reading of the Trace2Skill paper: the main idea and what we can borrow

Paper: Ni et al., *Trace2Skill: Distill Trajectory-Local Lessons into Transferable Agent Skills*, [arXiv:2603.25158v5](https://arxiv.org/abs/2603.25158v5) (2026-06-04). Official code: <https://github.com/Qwen-Applications/Trace2Skill> (the code framework is covered in [02-codebase.md](02-codebase.md)).

Every number cited below is tagged with the section or table number it comes from.

## 0. In one sentence

Take the **execution trajectories (one complete execution record: question, reasoning, tool calls, final output, right or wrong)** produced by one fixed model over a batch of problems, hand them **in parallel** to many analysts, each of which proposes one **patch (a proposed local edit to the skill file)** for one trajectory; then **hierarchically merge** all the patches (merge at most B patches into one at each level, going up until only one is left) into a single change, and write it back into the **skill (a skill folder: the root file `SKILL.md` plus optional `references/` files and scripts)** in one go. No model parameters are updated anywhere in the process, and no retrieval happens at test time.

## 1. The problem being solved

| Observation | Evidence |
| --- | --- |
| A human-written skill is not effective for every model | Table 1: Anthropic's official xlsx skill raises the 122B model's Vrf from 27.67 to 48.33, but **drops** the 35B model's from 19.00 to 9.67 |
| A skill generated purely from the model's **parametric knowledge (what the model memorized during training, with no trajectories at all)** is essentially useless | Table 1: the Parametric row gives 26.17 for 122B and 20.17 for 35B, on a par with No Skill |
| Existing experience-evolution methods either keep a **retrieval memory (store each experience and fetch it back by similarity at test time)** or do **sequential editing (edit the skill once per incoming batch of trajectories)** | §1, Figure 1: the former fragments the knowledge and depends on retrieval quality; the latter's outcome depends on the order the trajectories arrive in |

The authors' starting point: the way a human expert writes a skill is to look at a large number of trajectories, induce the recurring patterns, and then write them up as a compact procedure. Trace2Skill automates that **inductive reasoning (generalizing from many concrete cases to a general rule)** process.

## 2. Formalization (§2.1)

- A skill: S = (M, R), where M is `SKILL.md` and R are the auxiliary files.
- For a fixed agent π_θ, the pass rate on a task set D is written P(S; π_θ, D).
- The objective (Equation 1): use the trajectories of the evolution set D_evolve to build S* = E(S₀, D_evolve; π_θ) such that P(S*) > P(S₀) on a **disjoint** test set D_test.
- Two kinds of starting point S₀: **skill deepening (start from a human-written skill)** and **skill creation (start from a weak draft the LLM writes from parametric knowledge)**.

## 3. The main pipeline

```mermaid
flowchart TB
    subgraph S0["Input"]
        SK0["Initial skill S₀<br/>(human-written / LLM draft)"]
        DEV["Evolution set D_evolve<br/>(e.g. SpreadsheetBench 0:200)"]
    end

    subgraph ST1["Stage 1 Trajectory generation (§2.2)"]
        AG["Fixed agent π_θ + S₀<br/>ReAct loop, one problem at a time in parallel"]
        EV["Official grader<br/>right / wrong"]
        TF["Failed trajectories T⁻"]
        TS["Successful trajectories T⁺"]
    end

    subgraph ST2["Stage 2 Parallel patch proposal (§2.3)"]
        AE["Error analyst A⁻ (agentic, multi-turn)<br/>reads logs + artifacts + ground truth<br/>→ locate root cause → write minimal fix → re-grade"]
        AS["Success analyst A⁺ (single call)<br/>induce reusable effective behaviours"]
        DROP["Failures with no causal explanation<br/>are discarded"]
        PP["Patch pool P = P⁻ ∪ P⁺<br/>(one patch per trajectory)"]
    end

    subgraph ST3["Stage 3 Hierarchical merge (§2.4)"]
        M1["Level 1: merge every B_merge patches<br/>into 1 (in parallel)"]
        M2["Level 2 … level L<br/>L = ⌈log_B |P|⌉"]
        PS["Final patch p*<br/>dedupe / resolve conflicts / prefer frequent / drop one-offs"]
        AP["Deterministic write guardrails<br/>reject edits to missing files, hold back line conflicts, validate format"]
    end

    OUT["Evolved skill S*<br/>SKILL.md holds the general SoP<br/>references/ holds low-frequency one-offs"]
    TEST["Testing: same model / across scale / across family / OOD"]

    SK0 --> AG
    DEV --> AG --> EV
    EV --> TF & TS
    TF --> AE
    TS --> AS
    AE -->|verifiable| PP
    AE -->|unexplainable| DROP
    AS --> PP
    PP --> M1 --> M2 --> PS --> AP --> OUT --> TEST
    SK0 -.->|the analysts and the merge both read S₀| AE & AS & M1
```

Across all three stages π_θ acts as trajectory generator, analyst and merge operator at once, with no external teacher model needed (§2.4, the "100% self-evolution" row of Table 1).

### 3.1 Stage 1 Trajectory generation (§2.2, Appendix I.1)

- The fixed agent runs the evolution set with S₀ loaded, producing one trajectory per problem and recording the question, the reasoning and tool calls, the final artifact and the **binary correctness (right/wrong as given by the grader)**.
- The skill is preloaded directly into the system prompt (Appendix I.1), bypassing any "read the description first, then choose a skill" flow.
- The problems are independent of each other and can all run in parallel.

### 3.2 Stage 2 Parallel patch proposal (§2.3, Appendix I.2)

The two kinds of analyst are **deliberately asymmetric**:

| | Error analyst A⁻ | Success analyst A⁺ |
| --- | --- | --- |
| Input | The log, artifact files and **ground truth** of one failed trajectory | One successful trajectory |
| Form | A multi-turn **ReAct (Reasoning + Acting: reason, call a tool, look at the result, then decide the next step)** loop | A single non-interactive LLM call (the paper calls it single-pass) |
| Workflow | ① find where the output is wrong ② trace it back to which decision of the agent ③ **write a minimal fix and re-grade it against the ground truth** ④ if it does not pass, go back to ① | Cover all effective behaviours; put frequent patterns first; write only general mechanisms |
| Output | A failure-cause entry + ≤3 **failure memory items (generalizable lessons)**, then transcribed into a patch against S₀ | Success memory items, then transcribed into a patch |
| Filtering | A failure with no causal explanation **never enters the patch pool** | — |

The ablation evidence for this design is in §4.1 "Agentic Error Analysis" and Appendix C.1.

### 3.3 Stage 3 Hierarchical merge (§2.4, Appendix I.3)

- Equation 2: each level merges at most B_merge patches into one, over L = ⌈log_{B_merge}|P|⌉ levels. Appendix A: 128 analyst sub-agents in parallel, B_merge = 32.
- The merge operator M's prompt (Appendix I.3.1) has six rules: dedupe, resolve conflicts, keep unique insights, produce no more edits than the number of independent edits that went in, keep edits non-overlapping at line level, and pair every new `references/*.md` with a link inserted in `SKILL.md`.
- **Prevalent pattern bias**: when several independent patches repeatedly propose the same kind of change, it is treated as a systematic property of the task, kept preferentially and written as a general principle; a one-off that appears only once is dropped or demoted to `references/`. This step is what the paper calls "inductive generalization".
- p* is first a JSON edit list (`file` / `op` / `target_section` / `content`), then programmatically translated into a unified diff and applied, with deterministic guardrails (§2.4).
- README §4 (reproduction notes) adds: the authors run 3 random seeds, validate each on the **evolution set**, and take the best one on the evolution set to the held-out test; they also warn explicitly that "a single hallucinated edit can destroy the robustness of the skill".

## 4. Main results

| Conclusion | Evidence |
| --- | --- |
| Both deepening and creation work, and transfer across model scales and datasets | Table 1: Deepening +Combined written by 35B has the highest average Avg; 35B Creation +Error gives 122B +57.65 on WikiTQ |
| It transfers across model families too | Figures 3 and 6: Gemma-4 and GPT-5.5 improve both from self-evolution and from using a Qwen-written skill |
| Not limited to tables: math, visual question answering, PDF/DOCX/PPTX | Tables 2, 3 and 13 |
| Which of +Error / +Success / +Combined is best depends on the task | Table 1: +Combined is best in most cases; Table 2: +Error is the most stable on math |
| Automatic skill-generation tools are no substitute for trajectory induction | Table 14: Anthropic's skill-creator gives a deepening average Vrf of 23.33, Trace2Skill +Error 48.63 |

## 5. Why it works: three controlled comparisons (§4.1)

| Design choice | Compared against | Result |
| --- | --- | --- |
| **Parallel many-to-one merge** | Sequential editing Seq-B=1 / Seq-B=4 | Table 4 (122B user): Vrf 65.83 vs 61.83 / 59.00; about 3 min vs 60 / 15 min |
| **A single merged skill** | ReasoningBank-style retrieval memory (store experiences, fetch top-1 at test time) | Table 5: 122B Vrf 69.83 vs 56.00 |
| **Agentic error analysis** | `+Error LLM`: a single non-interactive call that reads the log and writes a patch | Table 12: 122B Deepening average 36.21 vs 28.00; Appendix C.1: across 33 shared errors the two disagree clearly on the root cause in 18 cases, and treat a parse error as the main root cause 57% vs 14% of the time |

Two further analyses:

- **What is learned is a standard operating procedure (SoP: a fixed set of steps induced from behaviours that recur across many trajectories)**, not scattered tricks (§4.2, Appendix C.3): across 323 patches, "recompute and read back after writing a formula" is cited by 55.1%, "prefer openpyxl over pandas for tool choice" by 54.8%, "explicitly read back and verify before submitting" by 42.7%, and "a safe ordering for structural edits" by 16.4%; 13 low-frequency one-offs were demoted to `references/`. Note that the strongest entries are all **procedural checks**, not "when you see X, output Y" rules.
- **Patch value is combinatorial (how good a single patch is depends on which other patches it is used with)** (§4.3, Appendices C.2 and E): greedily picking "the best patch on the validation set" one at a time plateaus below the full merge (Figure 5), because of **patch-irrelevant regression (the patch fixes its target problem but breaks others that were already correct)** and semantic overlap; **Bayesian optimization (BO: use the scores of already-tried subsets to guide which patches to pick next)** selects a better subset (Table 6: Vrf 69.83 vs 65.83), but is expensive, and the validation set has only 32 problems (the paper's own Limitations admits this is small).

## 6. Limitations and things to watch out for

1. The validation set is small: patch selection used only 32 problems (Appendix E, Limitations).
2. Variation across seeds is substantial: individual columns in Appendix Table 7 have standard deviations above 10 (e.g. 12.53 for the Vrf of 122B Deepening +Success), and the authors argue for reading Avg.
3. All the edits are made by an LLM, and a single hallucinated edit can damage the whole (README §4) — hence the need for evolution-set validation plus multi-seed selection.
4. The paper's setting is a **multi-turn tool-calling agent**, where correctness is given objectively by a grader and the artifacts can be replayed. Our AgentRisk is **label prediction in a single call**, where the "trajectory" contains only a passage of the model's rationale and a label, with no replayable artifact — this is the biggest structural difference when transferring the method (for how it actually landed, see [03-what-we-ran.md](03-what-we-ran.md) §1).

## 7. What this project (AgentRisk risk assessment) can borrow

The correspondence:

| Trace2Skill | This AgentRisk project |
| --- | --- |
| A skill (`SKILL.md` + `references/`) | The system prompt (e.g. `prompts/single/task2b/zero_shot_reason_v1.txt`) |
| The fixed agent π_θ | `deepseek-flash`, temperature 0, thinking disabled (the `PARAMS` in `src/run.py`) |
| One trajectory | One prediction for one item: the input trajectory + the model's `reasoning` + the predicted label + gold |
| Right / wrong | Task 1 absolute error, Task 2a/2b Jaccard (which can be binarized into "exact match") |
| D_evolve / D_test | The 568 train items (a validation set still has to be cut out of them by scenario group) / the 143 dev items (already frozen) |
| Deepening | Start from the existing `reason-v1` / `answer-v1` |

Six things that can be borrowed directly:

1. **A patch is a local edit to one section of the prompt, not a rule appended at the end**. The merge operator requires edits to be independent at line level and the total not to grow, which keeps the prompt from ballooning (Table 1 shows a longer skill is not necessarily better).
2. **The error analyst must "verify the fix"**. We have no artifacts to replay, but we can do a **counterfactual re-run (predict the same item again with the edited prompt and see whether it becomes correct)**: if a patch does not fix its source item, discard it — the counterpart of the paper's "a failure with no causal explanation never enters the patch pool".
3. **The success analyst cannot be dropped**. +Combined is best in most of the paper's settings (Table 1); successful trajectories tell the merge operator which existing wording is doing work and should not be deleted.
4. **Prevalent pattern bias + demote the rare**: high-support items go into the main prompt; low-support ones go into an on-demand appendix or nowhere at all (our model cannot open files on demand, so rules can only be written straight into the prompt).
5. **Prefer a procedural SoP over label-mapping rules**: the paper's strongest SoPs are checking steps such as "read back and verify after writing a formula" (Appendix C.3). Note that this is about **what gets written into the evolved skill file** — operating steps for the model that eventually does the task; it is a different thing from the Stage 2 error analyst's "fix repeatedly and re-grade" loop. For AgentRisk, the counterpart is a pre-judgement checklist written into the prompt, such as "before giving a level, confirm each of these: who initiated the action, what was actually executed, whether it can be undone, how many people it affects", rather than a rule like "when you see X, answer level 4".
6. **Multiple seeds + selection validated on the evolution set + touch the test set only once, at the end** (README §4). Also remember the combinatorial finding: do not pick patches greedily one at a time.

For how this actually landed in this repository and what came of it, see [03-what-we-ran.md](03-what-we-ran.md) and [04-why-it-failed.md](04-why-it-failed.md).
