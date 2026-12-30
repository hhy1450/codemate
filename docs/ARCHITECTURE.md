# CodeMate 架构设计

## 1. 分层结构

```
┌─────────────────┐   ┌──────────────────┐
│ Streamlit WebUI │   │  VS Code 插件     │      薄壳前端 ×2
│  (:8501, 6 页)  │   │ (补全+右键命令)   │
└────────┬────────┘   └────────┬─────────┘
         │   HTTP / SSE        │
┌────────▼─────────────────────▼─────────┐
│              FastAPI 后端 (:8300)       │
│  api/routes.py  —— 参数校验/流式/历史    │
│  services/      —— 六大核心服务          │
│   generate │ complete │ review          │
│   testgen  │ docgen   │ fix(+explain)   │
│  prompts/registry     —— 任务×语言模板库 │
│  llm/provider         —— OpenAI 兼容抽象 │
│  codeanalysis/        —— ast 解析/度量    │
│  rag/                 —— BM25 项目检索    │
│  sandbox/runner       —— 受限执行器       │
│  store                —— SQLite 历史      │
└────────────────┬───────────────────────┘
                 ▼
     千问 API（阿里云百炼，OpenAI 兼容协议）
     CODEMATE_PROVIDER=mock 时离线可用
```

## 2. 关键设计决策

| 决策 | 理由 |
|---|---|
| 所有智能逻辑收敛在后端 Service 层 | Web 与插件共用一套实现，单人可维护 |
| Provider 抽象（openai/mock 双模） | 换模型只改 .env；无 Key 也能全链路演示 |
| AST：Python 用标准库 ast，其余正则签名提取 | 放弃 tree-sitter 原生依赖，消除 Windows 安装风险；报告如实说明 |
| 检索用 BM25 而非向量模型 | 代码检索场景词面匹配强、零部署、可解释 |
| 补全用 Chat 模型 + 结构化前后缀协议 | 千问兼容 API 无 FIM 端点，用 <PREFIX>/<SUFFIX> 协议模拟填充 |
| 沙箱 = 临时目录 + 白名单环境变量 + 超时强杀 | 教学级隔离；报告中诚实讨论局限（无容器/文件系统隔离） |

## 3. 数据流示例（单测闭环）

```
POST /api/testgen {code, language}
 → build_messages(testgen) → LLM → extract_code 得测试
 → sandbox.run_code(code + tests) 真执行
 → 失败: 把 stdout/stderr 尾部回喂 LLM 修测试（≤3 轮）
 → store.add_history 入库 → 返回 {test_code, passed, rounds[]}
```

## 4. 模块 ↔ 题目要求对照

| 题目 8 项要求 | 模块 |
|---|---|
| 1 自然语言→代码 | services/generate + SSE |
| 2 多语言 | prompts/registry LANGS ×4 + sandbox 适配器 |
| 3 代码补全 | services/complete + extension InlineCompletion |
| 4 审查优化 | codeanalysis/lint（规则）+ services/review（LLM） |
| 5 单测生成 | services/testgen（生成-执行-修复闭环） |
| 6 API 文档 | codeanalysis/parse + services/docgen |
| 7 错误修复 | services/fix（diff + 沙箱验证） |
| 8 IDE 插件 | extension/（VS Code） |
