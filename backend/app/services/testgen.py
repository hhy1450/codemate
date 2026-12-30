"""单元测试生成闭环（要求5）——报告伪代码③：生成→执行→修复迭代。"""
from __future__ import annotations

from ..codeanalysis.parse import extract_code
from ..prompts.registry import LANGS, build_messages, normalize_lang, user_prompt_for
from ..sandbox import runner

MAX_ROUNDS = 3


def _compose(code: str, tests: str, language: str) -> str:
    if language in ("python", "javascript"):
        # 拼接执行：被测代码在前，断言顺序执行
        prelude = "globalThis.assert = require('assert');\n" if language == "javascript" else ""
        return code.rstrip() + "\n\n# ===== CodeMate 生成测试 =====\n" + prelude + tests
    return tests  # java/cpp：模型输出完整可运行程序


def generate_tests(code: str, language: str, *, provider, rounds: int = MAX_ROUNDS,
                   temperature: float = 0.2, max_tokens: int = 2048,
                   run_tests: bool = True) -> dict:
    lang = normalize_lang(language)
    ext = LANGS[lang].ext
    messages = build_messages("testgen", lang,
                              user_prompt_for("testgen", code=code, lang_ext=ext))
    tests = extract_code(provider.complete(messages, temperature=temperature,
                                           max_tokens=max_tokens), ext)
    history = [{"round": 1, "stage": "generated"}]
    if not run_tests:
        return {"language": lang, "test_code": tests, "rounds": history,
                "passed": None, "output": "（未执行）"}

    result = runner.run_code(lang, _compose(code, tests, lang))
    history.append({"round": 1, "stage": "executed", "ok": result.ok,
                    "note": result.note, "tail": result.tail(800)})
    rnd = 1
    while not result.ok and result.exit_code >= 0 and rnd < rounds:
        rnd += 1
        fix_messages = build_messages(
            "testgen", lang,
            user_prompt_for("testgen_fix", failure=result.tail(2500), code=code,
                            lang_ext=ext) +
            f"\n\n上一轮测试代码：\n```{ext}\n{tests}\n```")
        tests = extract_code(provider.complete(fix_messages, temperature=temperature,
                                               max_tokens=max_tokens), ext)
        history.append({"round": rnd, "stage": "regenerated"})
        result = runner.run_code(lang, _compose(code, tests, lang))
        history.append({"round": rnd, "stage": "executed", "ok": result.ok,
                        "note": result.note, "tail": result.tail(800)})
    return {"language": lang, "test_code": tests, "rounds": history,
            "passed": bool(result.ok), "output": result.tail(2000),
            "toolchain_note": result.note}
