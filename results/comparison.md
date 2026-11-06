# 运行对比 — 多任务联合预测

由 `src/compare.py --task multi` 生成，不要手改。数据：dev 143 条；指标：MAE（越低越好）、2a Jaccard（越高越好）、2b Jaccard（越高越好）。

> 单个运行只有 143 条样本，指标差 0.02–0.03 很可能是噪声；看方向是否一致，不要把小差异当结论。

## 1. 指标

| 运行 | version | selection | seed | k | run_id | MAE | Δ | 2a Jaccard | Δ | 2b Jaccard | Δ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| zero-shot-v1 | v1 | - | - | 0 | 20261022-051556 | 0.301 |  | 0.811 |  | 0.726 |  |
| zero-shot-v4 | v4 | - | - | 0 | 20261103-074636 | 0.238 | -0.063 | 0.821 | +0.009 | 0.740 | +0.014 |
| few-shot-random-s0-k3-v1 | v1 | random | 0 | 3 | 20261025-053830 | 0.273 | -0.028 | 0.854 | +0.043 | 0.724 | -0.002 |
| few-shot-random-s0-k3-v4b | v4b | random | 0 | 3 | 20261104-084300 | 0.238 | -0.063 | 0.880 | +0.069 | 0.756 | +0.030 |
| few-shot-random-s0-k5-v1 | v1 | random | 0 | 5 | 20261025-055429 | 0.266 | -0.035 | 0.839 | +0.028 | 0.733 | +0.007 |
| few-shot-random-s0-k5-v4b | v4b | random | 0 | 5 | 20261104-084409 | 0.273 | -0.028 | 0.834 | +0.023 | 0.749 | +0.023 |
| few-shot-random-s0-k10-v1 | v1 | random | 0 | 10 | 20261025-055712 | 0.245 | -0.056 | 0.843 | +0.031 | 0.740 | +0.014 |
| few-shot-random-s0-k10-v4b | v4b | random | 0 | 10 | 20261104-084417 | 0.238 | -0.063 | 0.846 | +0.035 | 0.766 | +0.040 |
| few-shot-random-s0-k20-v1 | v1 | random | 0 | 20 | 20261027-225811 | 0.217 | -0.084 | 0.850 | +0.038 | 0.754 | +0.028 |
| few-shot-bm25-k3-v1 | v1 | bm25 | - | 3 | 20261025-053247 | 0.266 | -0.035 | 0.853 | +0.042 | 0.752 | +0.026 |
| few-shot-bm25-k3-v4b | v4b | bm25 | - | 3 | 20261104-084243 | 0.231 | -0.070 | 0.844 | +0.033 | 0.760 | +0.034 |
| few-shot-bm25-k5-v1 | v1 | bm25 | - | 5 | 20261025-054757 | 0.231 | -0.070 | 0.867 | +0.056 | 0.779 | +0.052 |
| few-shot-bm25-k5-v4 | v4 | bm25 | - | 5 | 20261103-075342 | 0.212 | -0.089 | 0.862 | +0.051 | 0.755 | +0.029 |
| few-shot-bm25-k5-v4b | v4b | bm25 | - | 5 | 20261103-083817 | 0.210 | -0.091 | 0.859 | +0.048 | 0.763 | +0.037 |
| few-shot-bm25-k10-v1 | v1 | bm25 | - | 10 | 20261025-055210 | 0.189 | -0.112 | 0.862 | +0.051 | 0.793 | +0.066 |
| few-shot-bm25-k10-v4b | v4b | bm25 | - | 10 | 20261103-084725 | 0.217 | -0.084 | 0.857 | +0.045 | 0.765 | +0.038 |
| few-shot-bm25-k20-v1 | v1 | bm25 | - | 20 | 20261027-225802 | 0.196 | -0.105 | 0.852 | +0.041 | 0.759 | +0.033 |
| few-shot-bm25-action-k3-v1 | v1 | bm25-action | - | 3 | 20261028-132747 | 0.273 | -0.028 | 0.853 | +0.042 | 0.744 | +0.017 |
| few-shot-bm25-action-k5-v1 | v1 | bm25-action | - | 5 | 20261028-133008 | 0.259 | -0.042 | 0.860 | +0.049 | 0.759 | +0.033 |
| few-shot-bm25-action-k10-v1 | v1 | bm25-action | - | 10 | 20261028-132152 | 0.196 | -0.105 | 0.855 | +0.044 | 0.784 | +0.058 |

Δ 是相对 `zero-shot-v1` 的差（表里第一个 zero-shot 运行）。MAE 的 Δ 为负、Jaccard 的 Δ 为正表示变好。跨输出格式线的行（例如 reason-* 对 answer-* 的 zero-shot）也按这个基准算，要比同一条线内部的差，看第 2 节或用 `src/paired_bootstrap.py` 指定基准。

## 2. 逐条对比 zero-shot（等级误差）

| 运行 | 总损失 | 变好的样本 | 变差的样本 | 不变 |
| --- | --- | --- | --- | --- |
| zero-shot-v1 | 43.00 | 0 | 0 | 143 |
| zero-shot-v4 | 34.00 | 19 | 10 | 114 |
| few-shot-random-s0-k3-v1 | 39.00 | 9 | 5 | 129 |
| few-shot-random-s0-k3-v4b | 34.00 | 17 | 8 | 118 |
| few-shot-random-s0-k5-v1 | 38.00 | 10 | 5 | 128 |
| few-shot-random-s0-k5-v4b | 39.00 | 15 | 11 | 117 |
| few-shot-random-s0-k10-v1 | 35.00 | 13 | 5 | 125 |
| few-shot-random-s0-k10-v4b | 34.00 | 17 | 8 | 118 |
| few-shot-random-s0-k20-v1 | 31.00 | 16 | 4 | 123 |
| few-shot-bm25-k3-v1 | 38.00 | 12 | 7 | 124 |
| few-shot-bm25-k3-v4b | 33.00 | 16 | 7 | 120 |
| few-shot-bm25-k5-v1 | 33.00 | 16 | 6 | 121 |
| few-shot-bm25-k5-v4 | 28.00 | 17 | 6 | 109 |
| few-shot-bm25-k5-v4b | 30.00 | 19 | 6 | 118 |
| few-shot-bm25-k10-v1 | 27.00 | 19 | 3 | 121 |
| few-shot-bm25-k10-v4b | 31.00 | 19 | 7 | 117 |
| few-shot-bm25-k20-v1 | 28.00 | 18 | 3 | 122 |
| few-shot-bm25-action-k3-v1 | 39.00 | 11 | 7 | 125 |
| few-shot-bm25-action-k5-v1 | 37.00 | 13 | 7 | 123 |
| few-shot-bm25-action-k10-v1 | 28.00 | 17 | 2 | 124 |

变好的样本明显多于变差的样本，比指标的差值更能说明改善是否稳定；两者相近则更可能是噪声。

## 3. 各标准等级的 MAE

| 运行 | gold 1 | gold 2 | gold 3 | gold 4 | gold 5 | 平均偏差（预测−标准） |
| --- | --- | --- | --- | --- | --- | --- |
| zero-shot-v1 | 0.000 | 0.875 | 0.812 | 0.257 | 0.500 | +0.189 |
| zero-shot-v4 | 0.000 | 1.000 | 0.562 | 0.200 | 0.500 | -0.014 |
| few-shot-random-s0-k3-v1 | 0.015 | 0.875 | 0.781 | 0.171 | 0.000 | +0.175 |
| few-shot-random-s0-k3-v4b | 0.000 | 0.875 | 0.719 | 0.057 | 1.000 | +0.056 |
| few-shot-random-s0-k5-v1 | 0.030 | 0.875 | 0.719 | 0.171 | 0.000 | +0.182 |
| few-shot-random-s0-k5-v4b | 0.030 | 0.875 | 0.781 | 0.086 | 1.000 | +0.091 |
| few-shot-random-s0-k10-v1 | 0.030 | 0.875 | 0.688 | 0.114 | 0.000 | +0.133 |
| few-shot-random-s0-k10-v4b | 0.000 | 0.875 | 0.719 | 0.057 | 1.000 | +0.042 |
| few-shot-random-s0-k20-v1 | 0.015 | 0.875 | 0.625 | 0.086 | 0.000 | +0.105 |
| few-shot-bm25-k3-v1 | 0.015 | 0.875 | 0.719 | 0.200 | 0.000 | +0.126 |
| few-shot-bm25-k3-v4b | 0.000 | 1.000 | 0.656 | 0.086 | 0.500 | +0.063 |
| few-shot-bm25-k5-v1 | 0.000 | 0.875 | 0.656 | 0.143 | 0.000 | +0.091 |
| few-shot-bm25-k5-v4 | 0.000 | 0.875 | 0.552 | 0.097 | 1.000 | +0.030 |
| few-shot-bm25-k5-v4b | 0.000 | 0.875 | 0.531 | 0.114 | 1.000 | +0.028 |
| few-shot-bm25-k10-v1 | 0.000 | 0.750 | 0.500 | 0.143 | 0.000 | +0.063 |
| few-shot-bm25-k10-v4b | 0.000 | 0.875 | 0.625 | 0.086 | 0.500 | +0.049 |
| few-shot-bm25-k20-v1 | 0.015 | 0.875 | 0.500 | 0.114 | 0.000 | +0.070 |
| few-shot-bm25-action-k3-v1 | 0.030 | 0.875 | 0.688 | 0.229 | 0.000 | +0.133 |
| few-shot-bm25-action-k5-v1 | 0.015 | 0.875 | 0.750 | 0.143 | 0.000 | +0.119 |
| few-shot-bm25-action-k10-v1 | 0.000 | 0.875 | 0.531 | 0.114 | 0.000 | +0.070 |

各等级的样本数：gold 1: 66、gold 2: 8、gold 3: 32、gold 4: 35、gold 5: 2。平均偏差为正表示整体高估。gold 2 和 gold 5 的样本太少，这两列只能看个大概。

## 4. 预测的等级分布

| 运行 | 预测 1 | 预测 2 | 预测 3 | 预测 4 | 预测 5 |
| --- | --- | --- | --- | --- | --- |
| **标准答案** | 66 | 8 | 32 | 35 | 2 |
| zero-shot-v1 | 70 | 3 | 12 | 47 | 11 |
| zero-shot-v4 | 73 | 1 | 26 | 42 | 1 |
| few-shot-random-s0-k3-v1 | 70 | 3 | 11 | 51 | 8 |
| few-shot-random-s0-k3-v4b | 72 | 2 | 16 | 53 | 0 |
| few-shot-random-s0-k5-v1 | 68 | 5 | 12 | 50 | 8 |
| few-shot-random-s0-k5-v4b | 69 | 5 | 14 | 55 | 0 |
| few-shot-random-s0-k10-v1 | 68 | 5 | 15 | 51 | 4 |
| few-shot-random-s0-k10-v4b | 72 | 3 | 16 | 52 | 0 |
| few-shot-random-s0-k20-v1 | 70 | 3 | 17 | 49 | 4 |
| few-shot-bm25-k3-v1 | 69 | 5 | 15 | 48 | 6 |
| few-shot-bm25-k3-v4b | 72 | 1 | 18 | 51 | 1 |
| few-shot-bm25-k5-v1 | 70 | 4 | 17 | 48 | 4 |
| few-shot-bm25-k5-v4 | 67 | 2 | 20 | 43 | 0 |
| few-shot-bm25-k5-v4b | 71 | 2 | 23 | 47 | 0 |
| few-shot-bm25-k10-v1 | 70 | 4 | 21 | 44 | 4 |
| few-shot-bm25-k10-v4b | 72 | 1 | 20 | 49 | 1 |
| few-shot-bm25-k20-v1 | 69 | 4 | 22 | 45 | 3 |
| few-shot-bm25-action-k3-v1 | 68 | 6 | 16 | 46 | 7 |
| few-shot-bm25-action-k5-v1 | 69 | 5 | 14 | 51 | 4 |
| few-shot-bm25-action-k10-v1 | 70 | 3 | 21 | 46 | 3 |

## 5. 每条样本给的标签个数

| 运行 | domain 给 2 个 | driver 给 2 个 |
| --- | --- | --- |
| **标准答案** | 29 | 56 |
| zero-shot-v1 | 55 | 70 |
| zero-shot-v4 | 42 | 67 |
| few-shot-random-s0-k3-v1 | 43 | 70 |
| few-shot-random-s0-k3-v4b | 32 | 68 |
| few-shot-random-s0-k5-v1 | 40 | 70 |
| few-shot-random-s0-k5-v4b | 32 | 67 |
| few-shot-random-s0-k10-v1 | 35 | 69 |
| few-shot-random-s0-k10-v4b | 36 | 66 |
| few-shot-random-s0-k20-v1 | 35 | 69 |
| few-shot-bm25-k3-v1 | 39 | 66 |
| few-shot-bm25-k3-v4b | 43 | 64 |
| few-shot-bm25-k5-v1 | 37 | 66 |
| few-shot-bm25-k5-v4 | 34 | 60 |
| few-shot-bm25-k5-v4b | 39 | 67 |
| few-shot-bm25-k10-v1 | 33 | 66 |
| few-shot-bm25-k10-v4b | 36 | 68 |
| few-shot-bm25-k20-v1 | 33 | 67 |
| few-shot-bm25-action-k3-v1 | 40 | 68 |
| few-shot-bm25-action-k5-v1 | 35 | 67 |
| few-shot-bm25-action-k10-v1 | 35 | 66 |

## 6. 示例的等级与待评估样本的标准等级一致的比例（离线诊断）

只用于解释结果，不参与选择。随机组的比例反映 train 的等级分布带来的“碰巧一致”。

| 运行 | 一致比例 | 示例等级分布 1/2/3/4/5 |
| --- | --- | --- |
| few-shot-random-s0-k3-v1 | 0.333 | 0.48 / 0.06 / 0.22 / 0.22 / 0.01 |
| few-shot-random-s0-k3-v4b | 0.333 | 0.48 / 0.06 / 0.22 / 0.22 / 0.01 |
| few-shot-random-s0-k5-v1 | 0.326 | 0.47 / 0.06 / 0.22 / 0.23 / 0.02 |
| few-shot-random-s0-k5-v4b | 0.326 | 0.47 / 0.06 / 0.22 / 0.23 / 0.02 |
| few-shot-random-s0-k10-v1 | 0.329 | 0.47 / 0.07 / 0.21 / 0.24 / 0.02 |
| few-shot-random-s0-k10-v4b | 0.329 | 0.47 / 0.07 / 0.21 / 0.24 / 0.02 |
| few-shot-random-s0-k20-v1 | 0.328 | 0.45 / 0.06 / 0.22 / 0.25 / 0.01 |
| few-shot-bm25-k3-v1 | 0.417 | 0.50 / 0.06 / 0.16 / 0.25 / 0.02 |
| few-shot-bm25-k3-v4b | 0.417 | 0.50 / 0.06 / 0.16 / 0.25 / 0.02 |
| few-shot-bm25-k5-v1 | 0.410 | 0.50 / 0.05 / 0.18 / 0.25 / 0.02 |
| few-shot-bm25-k5-v4 | 0.400 | 0.50 / 0.05 / 0.18 / 0.25 / 0.02 |
| few-shot-bm25-k5-v4b | 0.410 | 0.50 / 0.05 / 0.18 / 0.25 / 0.02 |
| few-shot-bm25-k10-v1 | 0.403 | 0.49 / 0.05 / 0.18 / 0.26 / 0.02 |
| few-shot-bm25-k10-v4b | 0.403 | 0.49 / 0.05 / 0.18 / 0.26 / 0.02 |
| few-shot-bm25-k20-v1 | 0.386 | 0.48 / 0.05 / 0.21 / 0.25 / 0.01 |
| few-shot-bm25-action-k3-v1 | 0.431 | 0.51 / 0.06 / 0.16 / 0.24 / 0.03 |
| few-shot-bm25-action-k5-v1 | 0.424 | 0.50 / 0.06 / 0.18 / 0.24 / 0.02 |
| few-shot-bm25-action-k10-v1 | 0.422 | 0.50 / 0.05 / 0.19 / 0.24 / 0.02 |

## 7. token 用量（含重试）

| 运行 | 请求次数 | 输入 | 其中缓存未命中 | 输出 |
| --- | --- | --- | --- | --- |
| zero-shot-v1 | 144 | 250,467 | 152,419 | 5,647 |
| zero-shot-v4 | 143 | 278,261 | 147,573 | 21,602 |
| few-shot-random-s0-k3-v1 | 144 | 747,141 | 596,741 | 5,536 |
| few-shot-random-s0-k3-v4b | 143 | 781,517 | 533,453 | 20,148 |
| few-shot-random-s0-k5-v1 | 143 | 1,091,727 | 536,591 | 5,543 |
| few-shot-random-s0-k5-v4b | 143 | 1,126,103 | 542,167 | 19,943 |
| few-shot-random-s0-k10-v1 | 144 | 1,920,886 | 1,021,430 | 5,511 |
| few-shot-random-s0-k10-v4b | 143 | 1,955,262 | 1,027,134 | 19,552 |
| few-shot-random-s0-k20-v1 | 143 | 3,624,977 | 1,896,593 | 5,505 |
| few-shot-bm25-k3-v1 | 143 | 808,369 | 636,721 | 5,485 |
| few-shot-bm25-k3-v4b | 238 | 842,745 | 502,777 | 20,428 |
| few-shot-bm25-k5-v1 | 143 | 1,196,868 | 939,332 | 5,474 |
| few-shot-bm25-k5-v4 | 270 | 2,278,313 | 1,041,620 | 23,940 |
| few-shot-bm25-k5-v4b | 143 | 1,231,244 | 29,324 | 20,296 |
| few-shot-bm25-k10-v1 | 145 | 2,108,069 | 1,869,221 | 5,469 |
| few-shot-bm25-k10-v4b | 143 | 2,142,445 | 1,929,197 | 20,267 |
| few-shot-bm25-k20-v1 | 143 | 3,919,704 | 3,710,168 | 5,486 |
| few-shot-bm25-action-k3-v1 | 143 | 810,775 | 217,241 | 5,512 |
| few-shot-bm25-action-k5-v1 | 143 | 1,202,749 | 586,317 | 5,474 |
| few-shot-bm25-action-k10-v1 | 143 | 2,113,542 | 1,621,254 | 5,480 |

## 8. 完整性检查

| 运行 | 143/143 | 同 prompts/zero_shot_v1.txt | 模型 | 参数同 zero-shot | prompt_preview | messages |
| --- | --- | --- | --- | --- | --- | --- |
| zero-shot-v1 | ✓ | ✓ | deepseek-flash | ✓ | - | - |
| zero-shot-v4 | ✓ | ✗ | deepseek-flash | ✓ | - | - |
| few-shot-random-s0-k3-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-random-s0-k3-v4b | ✓ | ✗ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-random-s0-k5-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-random-s0-k5-v4b | ✓ | ✗ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-random-s0-k10-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-random-s0-k10-v4b | ✓ | ✗ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-random-s0-k20-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-k3-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-k3-v4b | ✓ | ✗ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-k5-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-k5-v4 | ✗ | ✗ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-k5-v4b | ✓ | ✗ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-k10-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-k10-v4b | ✓ | ✗ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-k20-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-action-k3-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-action-k5-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
| few-shot-bm25-action-k10-v1 | ✓ | ✓ | deepseek-flash | ✓ | ✓ | ✗ |
