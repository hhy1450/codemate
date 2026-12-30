"""API 文档生成（要求6）：结构提取（确定性）+ LLM 逐函数描述。"""
from __future__ import annotations

import re

from ..codeanalysis.parse import summarize_code
from ..prompts.registry import build_messages, normalize_lang, user_prompt_for


def _parse_descriptions(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*[-*\d.]*\s*([\w.<>]+)\s*[:：]\s*(.+)$", line)
        if m and len(m.group(1)) < 60:
            out[m.group(1).split(".")[-1]] = m.group(2).strip()
    return out


def gen_docs(code: str, language: str, *, provider=None, use_llm: bool = True,
             max_tokens: int = 1024) -> str:
    lang = normalize_lang(language)
    s = summarize_code(code, lang)
    desc: dict[str, str] = {}
    missing = [f for f in s.funcs if not f.doc and not f.name.startswith("_")]
    if use_llm and provider is not None and missing:
        messages = build_messages("docgen", lang,
                                  user_prompt_for("docgen", code=code,
                                                  lang_ext=language))
        desc = _parse_descriptions(provider.complete(messages, temperature=0.2,
                                                    max_tokens=max_tokens))
    lines = [f"# API 文档（{s.language}）", ""]
    if s.imports:
        lines += [f"**依赖**：`{'`, `'.join(s.imports[:12])}`", ""]
    rendered = set()
    for c in s.classes:
        lines.append(f"## class {c.name}")
        if c.doc:
            lines.append(f"> {c.doc}")
        lines.append("")
        for m in c.methods:
            f = next((x for x in s.funcs if x.name == m and x.class_name == c.name), None)
            if f and f.doc:
                lines.append(f"- `{m}({','.join(f.args)})` — {f.doc}")
            elif m in desc:
                lines.append(f"- `{m}()` — {desc[m]}")
            rendered.add(m)
        lines.append("")
    for f in s.funcs:
        if f.name in rendered or f.class_name:
            continue
        sig = f"{f.name}({', '.join(f.args)})"
        text = f.doc or desc.get(f.name, "（无描述）")
        lines.append(f"- `{sig}` — {text}  <!-- L{f.lineno} -->")
    lines.append("")
    lines.append(f"统计：函数 {len(s.funcs)} 个 / 类 {len(s.classes)} 个 / 共 {s.loc} 行")
    return "\n".join(lines)
