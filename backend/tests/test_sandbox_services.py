import pytest
import tempfile
from pathlib import Path

from app.config import Settings
from app.llm.provider import MockProvider
from app.sandbox.runner import run_python
from app.services.complete import assemble_context, clean_completion, complete
from app.services.docgen import gen_docs
from app.services.fix import fix_code
from app.services.review import review
from app.services.testgen import generate_tests

PY_CODE = "def add(a, b):\n    return a + b\n"


def test_sandbox_python_pass_fail_timeout():
    assert run_python("print(1+1)").stdout.strip() == "2"
    bad = run_python("assert 1 == 2")
    assert not bad.ok and bad.exit_code != 0
    slow = run_python("import time; time.sleep(5)", timeout=0.5)
    assert not slow.ok and "超时" in slow.stderr


def test_assemble_context_pure():
    prefix = "import math\n\n\ndef helper(a, b):\n    return a + b\n\n\n" \
             "def main(x):\n    "
    ctx = assemble_context(prefix, "print(1)", "python")
    assert ctx["language"] == "python"
    assert any("helper" in s for s in ctx["symbols"])
    assert "def main" in ctx["prefix_window"]
    assert ctx["retrieved"] == []  # 无索引时为空


def test_clean_completion():
    got = clean_completion("```python\nreturn x + 1\n\n后面不要\n```", "def f(x):\n    ")
    assert got.startswith("return x") and "后面不要" not in got


def test_complete_with_mock_and_rag():
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "lib.py").write_text("def get_user(uid):\n    return {'id': uid}\n",
                                         encoding="utf-8")
        from app.rag.index import ProjectIndex
        idx = ProjectIndex.build(td)
        out = complete("def get_user(uid):\n    return {'id': uid}\n\n\ndef fetch(name):\n    ",
                       "", "python", provider=MockProvider(), index=idx)
    assert "completion" in out
    assert out["context_used"]["retrieved"]  # RAG 命中


def test_review_two_stage():
    code = "def f(x):\n    if x:\n        try:\n            print(1)\n        except:\n            pass\n"
    out = review(code, "python", provider=MockProvider())
    assert any(f["rule"] == "bare-except" for f in out["static_findings"])
    assert "mock" in out["ai_review"] or out["ai_review"]


def test_testgen_loop_passes_with_mock():
    out = generate_tests(PY_CODE, "python", provider=MockProvider())
    assert out["passed"] is True
    assert "add" in out["test_code"]


def test_testgen_recovers_failing_rounds():
    class BadThenGood(MockProvider):
        def __init__(self):
            self.calls = 0

        def complete(self, messages, **kw):
            self.calls += 1
            joined = "".join(m["content"] for m in messages)
            if "失败" in joined:
                return "assert add(1, 2) == 3"
            return "assert add(1, 2) == 999"

    out = generate_tests(PY_CODE, "python", provider=BadThenGood())
    assert out["passed"] is True and len(out["rounds"]) > 2


def test_docgen_mechanical_and_llm():
    md = gen_docs("def ping(x):\n    return x\n", "python")  # 无 provider：纯结构
    assert "`ping(x)`" in md
    md2 = gen_docs("def ping(x):\n    return x\n", "python", provider=MockProvider())
    assert "mock" in md2


def test_fix_produces_diff_and_verify():
    broken = "def parse(n):\n    return n / 0\n"
    out = fix_code(broken, "python", "ZeroDivisionError: division by zero",
                   provider=MockProvider())
    assert out["fixed_code"]
    assert "diff" in out and "verification" in out


def test_settings_placeholder_key():
    import os
    os.environ["OPENAI_API_KEY"] = "sk-请填入你的百炼APIKey"
    s = Settings.from_env()
    assert s.api_key == ""
    os.environ.pop("OPENAI_API_KEY")
