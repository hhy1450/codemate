"""代码度量：圈复杂度 / 嵌套深度 / 函数长度（Python 精确，其余近似）。"""
from __future__ import annotations

import ast
import re


def cc_python(src: str) -> dict[str, int]:
    """返回 {函数名: 圈复杂度}。cc = 1 + 分支点数量。"""
    out: dict[str, int] = {}
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return out

    class V(ast.NodeVisitor):
        def __init__(self):
            self.cc = 1

        def visit_If(self, n): self.cc += 1; self.generic_visit(n)
        def visit_For(self, n): self.cc += 1; self.generic_visit(n)
        def visit_While(self, n): self.cc += 1; self.generic_visit(n)
        def visit_ExceptHandler(self, n): self.cc += 1; self.generic_visit(n)
        def visit_IfExp(self, n): self.cc += 1; self.generic_visit(n)
        def visit_comprehension(self, n): self.cc += 1 + len(n.ifs); self.generic_visit(n)
        def visit_BoolOp(self, n): self.cc += len(n.values) - 1; self.generic_visit(n)

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            v = V()
            v.visit(node)
            out[node.name] = v.cc
    return out


def nesting_depth(src: str, language: str) -> int:
    if language == "python":
        try:
            tree = ast.parse(src)
        except SyntaxError:
            return 0
        best = 0
        branchy = ast.If, ast.For, ast.While, ast.Try, ast.With
        for node in ast.walk(tree):
            d, cur = 0, node
            while isinstance(cur, branchy):
                d += 1
                kids = [c for c in ast.iter_child_nodes(cur) if isinstance(c, branchy)]
                cur = kids[0] if kids else None  # 取最浅一条链即可近似最大值
                if cur is None:
                    break
            best = max(best, d)
        # 更稳的方式：递归
        def depth(n) -> int:
            if not isinstance(n, branchy):
                return max([depth(c) for c in ast.iter_child_nodes(n)] or [0])
            return 1 + max([depth(c) for c in ast.iter_child_nodes(n)] or [0])
        return max([depth(f) for f in ast.walk(tree)
                    if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef)] or [0])
    # 花括号语言：跟踪 {} 深度
    d = best = 0
    for ch in re.sub(r'"[^"]*"|\'[^\']*\'|//[^\n]*|/\*.*?\*/', " ", src, flags=re.S):
        if ch == "{":
            d += 1; best = max(best, d)
        elif ch == "}":
            d = max(0, d - 1)
    return best


def longest_function(src: str, language: str) -> tuple[str, int]:
    """(函数名, 行数)：Python 用 ast；其余按大括号配对粗算。"""
    if language == "python":
        try:
            tree = ast.parse(src)
        except SyntaxError:
            return ("", 0)
        best = ("", 0)
        for n in ast.walk(tree):
            if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef):
                length = (getattr(n, "end_lineno", n.lineno) - n.lineno + 1)
                if length > best[1]:
                    best = (n.name, length)
        return best
    # 粗算：每个匹配到的函数起始行到下一个同级起始行
    starts = [(m.group(1), src.count("\n", 0, m.start()) + 1)
              for m in re.finditer(r"(\w+)\s*\([^;{)]*\)\s*\{", src)]
    if not starts:
        return ("", 0)
    starts.append(("", len(src.splitlines())))
    pairs = [(starts[i][0], starts[i + 1][1] - starts[i][1]) for i in range(len(starts) - 1)]
    return max(pairs, key=lambda p: p[1])
