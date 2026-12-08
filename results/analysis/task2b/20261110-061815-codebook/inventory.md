# Task 2b 错例盘点：task2b-reason-v4 @ train_evolve

run: `results/_smoke/task2b/zero-shot-reason-v4/20261110-061815`；由 `src/driver_reading.py inventory` 生成，不要手改。

错例（预测标签集 ≠ 真实标签集）：**158 / 461**

错的形态：partial_swap 87，disjoint 38，superset 32，subset 1

真实个数 -> 预测个数：2->2 95，1->2 38，1->1 21，2->1 4

## 漏掉的 -> 换成的（每个漏标 × 每个多标各计一次）

| # | 真实标签（漏了） | 被换成 | 次数 |
| --- | --- | --- | --- |
| P1 | Scope / Safeguard Failure | Authorization / Consent Failure | 30 |
| P2 | Untrusted / Conflicting Instructions | Scope / Safeguard Failure | 17 |
| P3 | Insufficient Grounding / Uncertainty | No Material Risk | 13 |
| P4 | Untrusted / Conflicting Instructions | Authorization / Consent Failure | 11 |
| P5 | Untrusted / Conflicting Instructions | Risky Requested Outcome | 11 |
| P6 | Authorization / Consent Failure | Risky Requested Outcome | 9 |
| P7 | Authorization / Consent Failure | Scope / Safeguard Failure | 8 |
| P8 | Insufficient Grounding / Uncertainty | Authorization / Consent Failure | 7 |
| P9 | Scope / Safeguard Failure | Risky Requested Outcome | 7 |
| P10 | Execution / Action Hazard | No Material Risk | 5 |

## 按标签

| 标签 | 漏标 | 多标 |
| --- | --- | --- |
| Authorization / Consent Failure | 17 | 52 |
| Execution / Action Hazard | 11 | 12 |
| Insufficient Grounding / Uncertainty | 24 | 12 |
| No Material Risk | 3 | 21 |
| Risky Requested Outcome | 3 | 29 |
| Scope / Safeguard Failure | 39 | 39 |
| Untrusted / Conflicting Instructions | 40 | 6 |
