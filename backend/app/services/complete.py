"""上下文增强代码补全（要求3）——报告伪代码①的实现。

assemble_context 流程：
  窗口裁剪 → 符号提取(ast/regex) → RAG 检索 → 组 Prompt → 清洗输出
"""
from __future__ import annotations

import re

from ..codeanalysis.parse import summarize_code
from ..prompts.registry import build_messages, normalize_lang

MAX_PREFIX_LINES = 150
MAX_SUFFIX_LINES = 60
MAX_COMPLETE_LINES = 8


def _tail(text: str, n_lines: int) -> str:
    return "\n".join(text.splitlines()[-n_lines:])


def _head(text: str, n_lines: int) -> str:
    return "\n".join(text.splitlines()[:n_lines])


def assemble_context(prefix: str, suffix: str, language: str, *,
                     index=None, path: str | None = None) -> dict:
    """伪代码①：补全上下文装配（纯函数，便于测试与报告展示）。"""
    lang = normalize_lang(language)
    prefix_win = _tail(prefix, MAX_PREFIX_LINES)
    suffix_win = _head(suffix, MAX_SUFFIX_LINES)
    summary = summarize_code(prefix, lang)
    symbols = [f"import {m}" for m in summary.imports[:10]]
    symbols += [f"{f.class_name + '.' if f.class_name else ''}{f.name}({','.join(f.args)})"
                for f in summary.funcs[:30]]
    symbols += [f"class {c.name}" for c in summary.classes[:10]]
    retrieved: list[dict] = []
    if index is not None and prefix.strip():
        query = _tail(prefix, 8)
        retrieved = index.search(query, top_k=3, language=lang)
    return {"language": lang, "prefix_window": prefix_win, "suffix_window": suffix_win,
            "symbols": symbols, "retrieved": retrieved, "path": path}


def clean_completion(text: str, prefix: str) -> str:
    """伪代码①第6-8步：去围栏、截断到 MAX_COMPLETE_LINES、去掉与前缀重复的行。"""
    text = re.sub(r"```[\w+#]*", "", text).replace("```", "")
    lines = text.splitlines()
    prefix_last = prefix.splitlines()[-1].rstrip() if prefix.strip() else ""
    out: list[str] = []
    for ln in lines:
        if ln.rstrip() == prefix_last and not out:
            continue
        if not out and not ln.strip():
            continue
        if out and not ln.strip():
            break  # 已产出内容后遇到空行即视为补全结束
        out.append(ln.rstrip())
        if len(out) >= MAX_COMPLETE_LINES:
            break
    return "\n".join(out).strip("\n")


def complete(prefix: str, suffix: str, language: str, *, provider, index=None,
             path: str | None = None, temperature: float = 0.1,
             max_tokens: int = 96) -> dict:
    ctx = assemble_context(prefix, suffix, language, index=index, path=path)
    parts = [f"<FILE path=\"{ctx['path'] or 'untitled'}\">"]
    if ctx["symbols"]:
        parts.append("<SYMBOLS>\n" + "\n".join(ctx["symbols"]) + "\n</SYMBOLS>")
    if ctx["retrieved"]:
        parts.append("<RETRIEVED>\n" + "\n\n".join(
            f"# {r['path']}::{r['symbol']}\n{r['snippet']}" for r in ctx["retrieved"])
            + "\n</RETRIEVED>")
    parts.append(f"<PREFIX>\n{ctx['prefix_window']}\n</PREFIX>")
    parts.append(f"<SUFFIX>\n{ctx['suffix_window']}\n</SUFFIX>")
    parts.append("请输出光标处应补全的代码：")
    messages = build_messages("complete", ctx["language"], "\n".join(parts))
    raw = provider.complete(messages, temperature=temperature, max_tokens=max_tokens)
    text = clean_completion(raw, prefix)
    return {"completion": text, "context_used": {
        "symbols": len(ctx["symbols"]),
        "retrieved": [f"{r['path']}::{r['symbol']}" for r in ctx["retrieved"]]}}
