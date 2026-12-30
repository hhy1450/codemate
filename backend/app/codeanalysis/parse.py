"""代码结构解析：Python 用标准库 ast，Java/JS/C++ 用正则启发式。

设计取舍：为避免 tree-sitter 原生依赖在学员机器上的安装风险，
Python 走精度最高的标准库 ast，其余语言走签名级正则提取——
对补全上下文装配与文档骨架提取已经足够（详见 docs/ARCHITECTURE.md）。
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field


@dataclass
class FuncInfo:
    name: str
    args: list[str] = field(default_factory=list)
    lineno: int = 0
    end_lineno: int = 0
    doc: str | None = None
    class_name: str | None = None


@dataclass
class ClassInfo:
    name: str
    methods: list[str] = field(default_factory=list)
    doc: str | None = None
    lineno: int = 0


@dataclass
class FileSummary:
    language: str
    imports: list[str] = field(default_factory=list)
    funcs: list[FuncInfo] = field(default_factory=list)
    classes: list[ClassInfo] = field(default_factory=list)
    loc: int = 0


# ---------- Python (ast) ----------

def parse_python(src: str) -> FileSummary:
    s = FileSummary("python", loc=len(src.splitlines()))
    try:
        tree = ast.parse(src)
    except SyntaxError:
        # 补全场景前缀常是"残缺"代码：退回正则提取 import/def/class 保证鲁棒
        s.imports = re.findall(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))",
                               src, re.M)
        s.imports = [a or b for a, b in s.imports]
        for m in re.finditer(r"^\s*(?:async\s+)?def\s+(\w+)\s*\(([^)]*)\)", src, re.M):
            args = [a.strip() for a in m.group(2).split(",") if a.strip()]
            lineno = src.count("\n", 0, m.start()) + 1
            s.funcs.append(FuncInfo(m.group(1), args, lineno, lineno))
        for m in re.finditer(r"^\s*class\s+(\w+)", src, re.M):
            s.classes.append(ClassInfo(m.group(1), lineno=src.count("\n", 0, m.start()) + 1))
        return s
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                s.imports += [a.name for a in node.names]
            elif node.module:
                s.imports.append(("." * node.level) + node.module)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            s.funcs.append(_func_from_def(node))
        elif isinstance(node, ast.ClassDef):
            cls = ClassInfo(node.name, doc=_doc(node), lineno=node.lineno)
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef | ast.AsyncFunctionDef):
                    f = _func_from_def(sub)
                    f.class_name = node.name
                    s.funcs.append(f)
                    cls.methods.append(sub.name)
            s.classes.append(cls)
    return s


def _func_from_def(node) -> FuncInfo:
    args = [a.arg for a in node.args.posonlyargs + node.args.args]
    if node.args.vararg:
        args.append("*" + node.args.vararg.arg)
    args += [a.arg for a in node.args.kwonlyargs]
    return FuncInfo(node.name, args, node.lineno,
                    getattr(node, "end_lineno", node.lineno) or node.lineno,
                    _doc(node))


def _doc(node) -> str | None:
    d = ast.get_docstring(node)
    return d.strip().splitlines()[0] if d else None


# ---------- Java / JS / C++ (regex) ----------

_SIGN_RE = {
    "java": re.compile(
        r"(?:public|private|protected|static|final|synchronized|\s)+\s+"
        r"[\w<>\[\],\s]+?\s+(\w+)\s*\(([^;{]*)\)\s*(?:throws [\w, .]+)?\s*\{"),
    "javascript": re.compile(
        r"(?:function\s+(\w+)\s*\(([^)]*)\)"
        r"|(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[\w$]+)\s*=>"
        r"|class\s+(\w+))"),
    "cpp": re.compile(
        r"(?:[\w:<>,\*&\s]+?)\s+(\w+)\s*\(([^;{)]*)\)\s*(?:const)?\s*\{"),
}


def parse_generic(src: str, language: str) -> FileSummary:
    s = FileSummary(language, loc=len(src.splitlines()))
    if language == "java":
        for m in re.finditer(r"(?:public|abstract|final)?\s*class\s+(\w+)", src):
            s.classes.append(ClassInfo(m.group(1)))
    elif language == "cpp":
        s.imports = re.findall(r"#include\s*[<\"]([\w/.]+)[>\"]", src)
    elif language == "javascript":
        s.imports = re.findall(r"(?:require\(|from )['\"]([^'\"]+)['\"]", src)
    rx = _SIGN_RE.get(language)
    if not rx:
        return s
    for m in rx.finditer(src):
        if language == "javascript":
            name = m.group(1) or m.group(2) or m.group(3)
            args = m.group(2) if m.group(1) else ""
            if m.group(3):  # class
                s.classes.append(ClassInfo(m.group(3)))
                continue
        else:
            name, args = m.group(1), m.group(2)
        lineno = src.count("\n", 0, m.start()) + 1
        s.funcs.append(FuncInfo(name,
                                [a.strip().split()[-1] for a in args.split(",") if a.strip()],
                                lineno, lineno))
    return s


def summarize_code(src: str, language: str) -> FileSummary:
    if language == "python":
        return parse_python(src)
    return parse_generic(src, language)


# ---------- Markdown 代码块提取 ----------

def extract_code_blocks(md: str) -> list[tuple[str | None, str]]:
    return [(m.group(1) or None, m.group(2).strip("\n"))
            for m in re.finditer(r"```([\w+#]*)\n(.*?)```", md, re.S)]


def extract_code(md: str, prefer_lang: str | None = None) -> str:
    """从模型输出中提取代码：优先指定语言的围栏块，否则取最长块；无围栏则原样返回。"""
    blocks = extract_code_blocks(md)
    if not blocks:
        return md.strip()
    alias = {"py": "python", "js": "javascript", "node": "javascript", "c++": "cpp"}
    if prefer_lang:
        want = alias.get(prefer_lang, prefer_lang)
        for tag, code in blocks:
            if tag and alias.get(tag, tag).lower() == want.lower():
                return code
    return max(blocks, key=lambda b: len(b[1]))[1]


# ---------- RAG 分块 ----------

def chunk_python(src: str) -> list[tuple[str, int, str]]:
    """按顶层 def/class 分块，返回 (symbol, start_line, text)。"""
    lines = src.splitlines()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return [("(whole)", 1, src)] if src.strip() else []
    spans = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = node.lineno - 1
            if start > 0 and lines[start - 1].strip().startswith("@"):
                while start > 0 and lines[start - 1].strip().startswith("@"):
                    start -= 1
            end = getattr(node, "end_lineno", node.lineno)
            spans.append((node.name, start, end))
    if not spans:
        return [("(module)", 1, src)] if src.strip() else []
    return [(n, s + 1, "\n".join(lines[s:e])) for n, s, e in spans]


def chunk_generic(src: str, max_lines: int = 60) -> list[tuple[str, int, str]]:
    """非 Python：按定义行启发式切块，超限则滑窗。"""
    lines = src.splitlines()
    bounds = [i for i, l in enumerate(lines)
              if re.match(r"^\s{0,4}(?:(?:public|private|protected|static|class|function|def|"
                          r"template|struct|enum|export)\b|(?:const|let|var)\s+\w+\s*=)", l)]
    if not bounds:
        bounds = [0]
    chunks, out = [], []
    for bi, start in enumerate(bounds):
        end = bounds[bi + 1] if bi + 1 < len(bounds) else len(lines)
        seg = lines[start:end]
        name_m = re.search(r"(\w+)\s*(?:\(|=)", lines[start])
        symbol = name_m.group(1) if name_m else f"L{start + 1}"
        while len(seg) > max_lines:
            out.append((symbol, start + 1, "\n".join(seg[:max_lines])))
            seg = seg[max_lines:]
        if seg:
            out.append((symbol, start + 1, "\n".join(seg)))
    return out


def chunk_file(src: str, language: str) -> list[tuple[str, int, str]]:
    if not src.strip():
        return []
    return chunk_python(src) if language == "python" else chunk_generic(src)
