import tempfile

from app.codeanalysis.lint import lint
from app.codeanalysis.metrics import cc_python, longest_function
from app.codeanalysis.parse import (chunk_python, extract_code, parse_python,
                                    summarize_code)
from app.rag.bm25 import BM25, tokenize
from app.rag.index import ProjectIndex
from pathlib import Path

CODE = '''
import os


def add(a, b):
    """Return a+b."""
    return a + b


class Calc:
    def mul(self, a, b):
        return a * b


def bad(x):
    if x:
        if x > 2:
            for i in x:
                while i:
                    try:
                        pass
                    except:
                        pass
    return x  # TODO fix
'''


def test_parse_python():
    s = parse_python(CODE)
    assert "os" in s.imports
    names = {f.name for f in s.funcs}
    assert {"add", "mul", "bad"} <= names
    assert next(f for f in s.funcs if f.name == "add").doc == "Return a+b."
    assert s.classes[0].name == "Calc"


def test_metrics_and_lint():
    assert cc_python(CODE)["bad"] > 5
    findings = lint(CODE, "python")
    rules = {f["rule"] for f in findings}
    assert "bare-except" in rules and "todo-marker" in rules
    name, _ = longest_function(CODE, "python")
    assert name == "bad"


def test_extract_code():
    md = "说明\n```python\ndef f():\n    return 1\n```\n再见"
    assert extract_code(md, "python") == "def f():\n    return 1"
    assert extract_code("plain code") == "plain code"


def test_chunk_python():
    chunks = chunk_python(CODE)
    syms = [c[0] for c in chunks]
    assert "add" in syms and "Calc" in syms


def test_bm25_tokenize_and_search():
    toks = tokenize("two_sum 判断回文 palindrome")
    assert "two" in toks and "sum" in toks
    docs = [tokenize(t) for t in [
        "def two_sum find pair target",
        "def reverse_string flip chars",
        "class LinkedList append head"]]
    r = BM25(docs).search("find pair with sum target")
    assert r and r[0][0] == 0


def test_project_index_on_repo():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "a.py").write_text("def helper_alpha(x):\n    return x\n", encoding="utf-8")
        (root / "sub").mkdir()
        (root / "sub" / "b.js").write_text("function betaFunc(a) { return a; }",
                                           encoding="utf-8")
        idx = ProjectIndex.build(root)
    assert len(idx.chunks) >= 2
    hits = idx.search("alpha helper", top_k=1)
    assert hits and hits[0]["path"] == "a.py"


def test_fixture_lib_indexable():
    root = Path(__file__).resolve().parents[2] / "eval" / "fixture_lib"
    if root.exists():
        idx = ProjectIndex.build(root)
        assert idx.chunks
