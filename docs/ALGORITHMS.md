# 核心算法伪代码（课程设计报告"四、算法伪代码"素材）

## 伪代码① 上下文增强补全（对应 services/complete.py）

```
算法 AssembleContext(prefix, suffix, lang, projectIndex):
 输入: 光标前文本 prefix、光标后文本 suffix、项目索引
 输出: 组装后的补全上下文 C
 1. Pw ← prefix 末尾 MAX_PREFIX_LINES 行        ▷ 窗口裁剪控预算
 2. Sw ← suffix 开头 MAX_SUFFIX_LINES 行
 3. S ← ParseCode(prefix, lang)                  ▷ Python 走 AST，其余正则
 4. symbols ← S.imports ∪ S.funcs签名 ∪ S.classes  ▷ 全文件符号，压缩表示
 5. R ← ∅
 6. IF projectIndex ≠ ∅:
 7.     q ← prefix 末尾 8 行
 8.     R ← BM25.Search(projectIndex, q, topk=3, lang) ▷ 轻量 RAG
 9. C ← ⟨symbols, R, Pw, Sw⟩                    ▷ 结构化 Prompt 拼装
10. raw ← LLM.Complete(SystemPrompt[complete] + C)
11. text ← StripFences(raw)
12. text ← Truncate(text, MAX_COMPLETE_LINES)   ▷ 截断防越权改写
13. text ← RemoveDuplicateTail(text, prefix)    ▷ 去掉与前缀重复行
14. RETURN text
```

## 伪代码② 两阶段混合代码审查（对应 services/review.py + codeanalysis/lint.py）

```
算法 HybridReview(code, lang):
 输入: 源代码、语言      输出: 结构化审查报告
 1. summary ← ParseCode(code, lang)              ▷ 结构解析
 2. F ← ∅                                        ▷ 确定性规则层
 3. FOR EACH f ∈ summary.funcs:
 4.     IF CC(f) > 10: F ← F ∪ {high-complexity} ▷ 圈复杂度
 5.     IF len(f) > 80行: F ← F ∪ {long-function}
 6.     IF args(f) > 6: F ← F ∪ {many-args}
     …（missing-docstring / bare-except / TODO / 深嵌套 / 长行）
 7. G ← LLM.Complete(SystemPrompt[review],        ▷ 大模型语义层
       prompt = code + Serialize(F))              ▷ 规则结果作为已知事实注入
 8. RETURN ⟨F, G, CountBySeverity(F)⟩            ▷ 报告先定量后定性

要点：规则层发现"可判定问题"（可复现、零成本），LLM 层负责
"语义级建议"（可读性/设计/重构方向），两层互为输入输出。
```

## 伪代码③ 单测生成-执行-修复闭环（对应 services/testgen.py）

```
算法 TestGenLoop(code, lang, MAX_ROUNDS=3):
 输入: 被测代码      输出: 通过沙箱验证的测试代码
 1. T ← ExtractCode(LLM.Complete(PromptTestGen(code)))   ▷ 首轮生成
 2. r ← 1
 3. LOOP:
 4.     run ← Sandbox.Run(Compose(code, T, lang))         ▷ 真实执行
 5.     IF run.ok: RETURN (T, passed=True, rounds=r)
 6.     IF r = MAX_ROUNDS OR run 为编译级失败:
 7.         RETURN (T, passed=run.ok, rounds=r)
 8.     feedback ← Tail(run.stdout + run.stderr, 2500)    ▷ 报错回喂
 9.     T ← ExtractCode(LLM.Complete(PromptTestFix(
            code, T, feedback)))                           ▷ 只许改测试
10.     r ← r + 1
11. RETURN (T, False, r)

Compose 规则: Python/JS 拼接为单文件顺序执行；Java/C++ 由模型输出
完整可运行程序。沙箱: 临时目录 + 最小环境变量 + 超时强杀。
```

## 评测协议（对应 eval/run_eval.py，报告"七、结果分析"数据源）

```
算法 PassAt1(bench, strategies):
 FOR task ∈ bench: FOR s ∈ {zero, few, few+RAG}:
   code ← Generate(task.prompt, s)
   pass ← Sandbox.Run(code + task.tests).ok
 汇总 pass@1(s) = Σpass / |有效题| ；另记延迟分布 P50/P95
```
