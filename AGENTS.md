# AGENTS.md — 协作约定

给在这个仓库里干活的 agent 看的约定。项目本身的计划、命令、数据版本见 [README.md](README.md)。

仓库首页 README 有两个语言版本：英文 [README.md](README.md)（面向外部读者，GitHub 默认展示）和中文 [README.zh-CN.md](README.zh-CN.md)。**改了其中一个，必须同步改另一个。** `docs/` 下的文档仍按下面的约定写中文。

## 语言与术语（用户明确要求）

- 正文用中文，但**专业名词首次出现必须给出英文原文，并用一句话解释**；同一段内后续可以用中文简称。
- 格式建议：`中文（English, 一句解释）`，例如 `分布外（out-of-distribution / OOD，测试分布与训练/进化分布不同）`。
- 缩写（OOD、ID、SOP、OOF…）第一次出现要给全称；不要假设读者已经知道。
- 不要用「单趟」「跑一轮」这类自造简写而不解释——要么写全（一次非交互 LLM 调用 / single-pass），要么当场定义。

## 数字与引用

- 引用外部材料（论文、benchmark、日志）的数字时，标明出处位置（章节号、表号、文件路径），不要给无来源的估值。
- 本项目内的分数必须能由 `src/evaluate.py` 复算；报告里写清楚 run_id。

## 项目约定（摘要，细节以 README 为准）

- 密钥只放本地 `.env`，不提交。
- 已用于正式运行的 prompt 不再修改，要改就新建版本号并开新 run。
- 每次运行写进新的 `run_id` 目录，不覆盖旧结果。
- 正式运行的 `raw_responses.jsonl`（每次 API 调用的原始响应）随 run 目录一起提交，保证 token 用量和解析结果可复查；只有 `messages.jsonl.gz` 因体积不提交。
- `harness/` 的运行没有 `raw_responses.jsonl`，逐条结果在 `details.jsonl`、用量在 `report.json`；目录命名见 `results/README.md` 的「harness 的运行」一节。
- dev 分数和 train-CV（训练集 5 折交叉验证）分数不放在同一列比较。
