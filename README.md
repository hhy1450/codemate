# CodeMate 🤖

面向开发者的智能代码生成与辅助工具 —— 智能应用系统课程设计 2026 · 题目 32（★★★★☆）

基于千问大模型（阿里云百炼 OpenAI 兼容接口），提供 **Web 平台** 与 **VS Code 插件**
两种形态，覆盖「生成 → 补全 → 审查 → 测试 → 文档 → 修复」完整开发辅助闭环，
并内置可复现的 **自动评测体系**（pass@1 × 策略对比 × 沙箱真实执行）。

## ✨ 功能与题目要求对照

| # | 题目实现要求 | CodeMate 落地 |
|---|---|---|
| 1 | 自然语言→代码 | Streamlit 生成页，SSE 流式输出 |
| 2 | 多语言支持 | Python / Java / JavaScript / C++ 模板化路由 |
| 3 | 代码补全与建议 | VS Code 内联补全：AST 符号 + 窗口裁剪 + BM25 项目检索 |
| 4 | 代码审查与优化 | 两阶段混合审查：规则引擎（圈复杂度等 9 类）→ LLM 语义建议 |
| 5 | 单元测试生成 | 生成 → 沙箱真实执行 → 失败回喂修复（≤3 轮）闭环 |
| 6 | API 文档生成 | AST 结构提取 + LLM 逐函数描述 → Markdown |
| 7 | 错误诊断与修复 | 堆栈分析 → unified diff 补丁 → 沙箱一键验证 |
| 8 | IDE 集成插件 | VS Code 扩展：补全 + 解释/审查/测试/修复 4 命令 |

## 🚀 快速开始

```powershell
git clone https://github.com/hhy1450/codemate.git
cd codemate
.\scripts\setup.ps1        # 建 venv + 装依赖 + 生成 .env
# 编辑 .env，填入 API Key：
#   千问 Token Plan 订阅 Key(sk-sp-) -> OPENAI_BASE_URL=https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1
#                                       CODEMATE_MODEL=qwen3.8-flash
#   普通按量 Key(sk-)              -> OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
#                                       CODEMATE_MODEL=qwen3-coder-plus
.\scripts\start.ps1        # 启动后端 :8300 + Web 平台 :8501
```
> 💡 若 PowerShell 提示"禁止运行脚本"（执行策略限制），直接用批处理版：
> `scripts\setup.cmd` 和 `scripts\start.cmd`（双击或命令行运行均可），或一次性放开：
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## 🖥 Web 界面

- **新版原生工作台（推荐）**：`http://127.0.0.1:8300` —— 由 FastAPI 直接托管的
  纯 HTML/CSS/JS 前端（`web/` 目录，零构建、零外部依赖）：
  Gemini 式引导页、8px 隐形栅格对齐、圆角卡片悬停浮起微交互、
  backdrop-filter 液态玻璃 + 动态光斑背景；六大功能页 + 调用记录侧栏。
- **经典版（备用）**：Streamlit 工作台 `http://127.0.0.1:8501`
  （`python -m streamlit run webui/app.py --global.developmentMode=false`）。

没有 Key 也能跑：`.env` 中设 `CODEMATE_PROVIDER=mock` 即离线演示全部流程。

### VS Code 插件

```powershell
cd extension
npm.cmd install   # 注意用 npm.cmd（PowerShell 执行策略可能拦 npm.ps1）
npm.cmd run compile
# F5 启动扩展开发宿主；在宿主里 Ctrl+Shift+P → "CodeMate: 索引当前项目"
```

之后在 Python/Java/JS/C++ 文件中编码即出现灰色内联补全（Tab 接受），
编辑器右键 → CodeMate 菜单可用解释/审查/单测/修复。

### 自动评测

```powershell
.venv\Scripts\python eval\run_eval.py --provider mock   # 离线演练管线
.venv\Scripts\python eval\run_eval.py                   # 真实评测（3 策略 × 18 题）
```

结果在 `eval/results/summary.md`（pass@1 对比表 + 失败明细 + 延迟统计）。

## ⚠️ 常见问题

- **网页/插件全部超时，但后端窗口没报错**：很可能是 Windows 控制台"快速编辑模式"
  把进程挂起了——只要用鼠标点过黑色后端窗口，标题栏出现"选择…"字样，进程就会暂停。
  **在窗口里按一下 `Enter` 或 `Esc` 即恢复**；演示时别点后端窗口内部。
- **插件补全无反应**：`Ctrl+Shift+U` → 输出频道选 "CodeMate" 看日志；
  先跑命令面板 "CodeMate: 测试后端连通性"。
- **灰色补全不出现**：原生补全弹窗会占通道，按 `Esc` 关掉它或按 `Alt + \` 强制触发。
- **C++ 执行验证跳过**：本机需安装 MinGW g++；Java 需 javac。缺失时仅执行环节跳过，
  生成/审查/文档不受影响。

## 🧪 运行测试

```powershell
cd backend
..\\.venv\Scripts\python -m pytest tests -q
```

## 📁 目录结构

```
backend/          FastAPI 服务（services: generate/complete/review/testgen/docgen/fix）
webui/            Streamlit 六页工作台
extension/        VS Code 插件（TypeScript）
eval/             基准集 bench.json(18 题) + run_eval.py + fixture 语料
docs/             架构 / 三段算法伪代码 / 开发计划 / 报告清单
scripts/          setup / start / stop
```

## 📄 License

MIT
