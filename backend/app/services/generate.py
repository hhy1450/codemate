"""自然语言 → 代码（要求1、2）。"""
from __future__ import annotations

from typing import Iterator

from ..prompts.registry import LANGS, build_messages, normalize_lang, user_prompt_for


def generate_stream(description: str, language: str, *, provider,
                    strategy: str = "few", context: str | None = None,
                    temperature: float = 0.2, max_tokens: int = 2048) -> Iterator[str]:
    lang = normalize_lang(language)
    messages = build_messages("generate", lang,
                              user_prompt_for("generate", description=description),
                              fewshots=(strategy == "few"), context=context)
    yield from provider.stream(messages, temperature=temperature, max_tokens=max_tokens)


def generate_once(description: str, language: str, **kw) -> str:
    return "".join(generate_stream(description, language, **kw))


def supported_languages() -> list[str]:
    return sorted(LANGS.keys())
