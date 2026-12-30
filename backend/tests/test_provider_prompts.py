from app.llm import get_provider
from app.llm.provider import MockProvider
from app.config import Settings
from app.prompts.registry import (LANGS, build_messages, normalize_lang,
                                  user_prompt_for)


def test_get_provider_mock_and_auto_degrade():
    assert isinstance(get_provider(Settings(provider="mock")), MockProvider)
    # openai 模式缺 key 自动降级 mock（保证无 Key 也能全链路演示）
    assert isinstance(get_provider(Settings(provider="openai", api_key="")), MockProvider)


def test_mock_generate_returns_code_block():
    p = MockProvider()
    msgs = build_messages("generate", "python",
                          user_prompt_for("generate", description="排序"))
    out = p.complete(msgs)
    assert "```python" in out and "def " in out


def test_mock_respects_language():
    p = MockProvider()
    markers = {"java": "public class", "javascript": "function", "cpp": "std::"}
    for lang, marker in markers.items():
        msgs = build_messages("generate", lang,
                              user_prompt_for("generate", description="排序"))
        out = p.complete(msgs)
        assert "```" in out and marker in out, (lang, out)
        # extract_code 应能取回该语言代码
        from app.codeanalysis.parse import extract_code
        assert extract_code(out, LANGS[lang].ext)


def test_normalize_lang():
    assert normalize_lang("Py") == "python"
    assert normalize_lang("C++") == "cpp"
    assert normalize_lang("typescript") == "javascript"
    assert normalize_lang("未知语言") == "python"


def test_build_messages_fewshot_and_context():
    msgs = build_messages("generate", "python", "需求", fewshots=True,
                          context="def helper(): ...")
    roles = [m["role"] for m in msgs]
    assert roles[:2] == ["system", "user"]
    assert "[TASK:generate]" in msgs[0]["content"]
    assert "[LANG:python]" in msgs[0]["content"]
    joined = "".join(m["content"] for m in msgs)
    assert "PROJECT_CONTEXT" in joined
    assert msgs[-1]["content"] == "需求"
