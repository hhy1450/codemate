"""错误诊断与修复（要求7）：报错定位 → LLM 补丁 → 沙箱验证 → unified diff。"""
from __future__ import annotations

import ast
import difflib

from ..codeanalysis.parse import extract_code
from ..prompts.registry import LANGS, build_messages, normalize_lang, user_prompt_for
from ..sandbox import runner


def _explain_python(error: str) -> str:
    m = error.strip().splitlines()
    if m:
        last = m[-1].strip()
        return f"最后一行报错：`{last}`"
    return ""


def fix_code(code: str, language: str, error: str, *, provider, tests: str | None = None,
             verify: bool = True, temperature: float = 0.2,
             max_tokens: int = 2048) -> dict:
    lang = normalize_lang(language)
    ext = LANGS[lang].ext
    messages = build_messages("fix", lang,
                              user_prompt_for("fix", error=error, code=code,
                                              lang_ext=ext, tests=tests))
    reply = provider.complete(messages, temperature=temperature, max_tokens=max_tokens)
    fixed = extract_code(reply, ext) or code
    explanation = extract_code(reply, None) if "```" not in reply else \
        reply
    # 说明文字 = 原回复去掉代码块
    import re
    explanation = re.sub(r"```[\w+#]*\n.*?```", "", reply, flags=re.S).strip() \
        or "（模型未输出说明文字）"
    diff = "\n".join(difflib.unified_diff(
        code.splitlines(), fixed.splitlines(),
        fromfile="before", tofile="after", lineterm=""))
    verification = {"ran": False, "passed": None, "output": ""}
    if verify and lang == "python":
        try:
            ast.parse(fixed)
            syntax_ok = True
        except SyntaxError as e:
            syntax_ok = False
            verification["output"] = f"修复后仍存在语法错误：{e}"
        if syntax_ok:
            if tests:
                r = runner.run_python(fixed.rstrip() + "\n\n# tests\n" + tests)
            else:
                r = runner.run_python(fixed)
            verification = {"ran": True, "passed": r.ok, "output": r.tail(1500),
                            "mode": "tests" if tests else "execute"}
    return {"language": lang, "fixed_code": fixed, "explanation": explanation,
            "diff": diff, "verification": verification,
            "error_analysis_hint": _explain_python(error)}
