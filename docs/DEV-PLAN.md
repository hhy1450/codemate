# 开发计划与进度（M1-M4）

> 更新：2026-12-30 —— M1/M2/M3 代码全部完成，M4 素材就位，待真实 Key 跑评测。

| 阶段 | 内容 | 状态 |
|---|---|---|
| M1 | FastAPI 后端骨架、Provider（千问/mock）、生成服务+4 语言模板+SSE、Streamlit 生成页 | ✅ 已完成 |
| M2 | 沙箱执行器、testgen/fix/docgen/review 四闭环 + 页面 | ✅ 已完成 |
| M3 | VS Code 插件（内联补全+5 命令）、补全上下文装配、轻量 BM25 RAG | ✅ 代码完成（需 npm compile） |
| M4 | 真实评测实验（3 策略 pass@1 + 单测闭环率 + 延迟）、报告/PPT/视频 | ⏳ 需 API Key |

## 待办（按优先级）
1. `.env` 填入百炼 API Key → `python eval/run_eval.py` 出真实数据
2. 报告撰写（结构见 REPORT-CHECKLIST.md）
3. PPT + 3-5 分钟讲解视频（建议顺序：Web 生成 → 补全 → 单测闭环 → 评测数据页收尾）
4. 可选加分项：把千问 qwen3-coder-plus 与备选模型跑同一 bench 对比
