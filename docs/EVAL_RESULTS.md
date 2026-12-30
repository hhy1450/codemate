# CodeMate 真实评测结果（样例）

- **时间**：2026-12-30 11:48
- **模型 / 网关**：`qwen3.8-flash`（千问 Token Plan MaaS 网关，OpenAI 兼容）
- **基准集**：`eval/bench.json` —— 12 道 Python + 6 道 JavaScript，每题自带断言测试，沙箱真实执行判分
- **provider**：live（非 mock/dry）

## pass@1（按 Prompt 策略）

| 策略 | 通过 | 有效题数 | pass@1 |
|---|---|---|---|
| zero-shot | 18 | 18 | **100.0%** |
| few-shot | 18 | 18 | **100.0%** |
| few-shot + RAG | 18 | 18 | **100.0%** |

## 延迟

- 平均调用延迟 **3.59s**，P95 **5.91s**（含网络往返，本地执行沙箱另计 <1s）。

## 说明与局限

- 本样例题集规模较小（18 题），100% 主要反映该模型在**常规算法题**上的强能力，
  不代表复杂真实工程场景；答辩/报告中应结合"未通过明细"与更大规模 HumanEval 说明。
- 复现：填好 `.env` 后运行 `python eval/run_eval.py --provider live`，
  结果写入 `eval/results_live/summary.md`；无 Key 用 `--provider mock` 演练全管线。
- 推理型模型（deepseek-v4-pro / glm-5.3 等）需 `CODEMATE_MAX_TOKENS>=1024`，
  否则可能只产出思考链而无正文。
