"""两阶段代码审查（要求4）——报告伪代码②的实现：规则引擎 + LLM。"""
from __future__ import annotations

from ..codeanalysis.lint import findings_to_text, lint
from ..prompts.registry import LANGS, build_messages, normalize_lang, user_prompt_for


def review(code: str, language: str, *, provider, temperature: float = 0.3,
           max_tokens: int = 1500) -> dict:
    lang = normalize_lang(language)
    findings = lint(code, lang)
    messages = build_messages(
        "review", lang,
        user_prompt_for("review", code=code, lang_ext=LANGS[lang].ext,
                        findings_text=findings_to_text(findings)))
    ai = provider.complete(messages, temperature=temperature, max_tokens=max_tokens)
    return {"language": lang, "static_findings": findings,
            "ai_review": ai.strip(),
            "summary": {"high": sum(f["severity"] == "high" for f in findings),
                        "medium": sum(f["severity"] == "medium" for f in findings),
                        "low": sum(f["severity"] == "low" for f in findings)}}
