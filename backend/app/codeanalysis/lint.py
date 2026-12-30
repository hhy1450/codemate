"""规则引擎：确定性静态检查（审查功能第一阶段，见 docs/ALGORITHMS.md 伪代码②）。"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from . import metrics
from .parse import parse_python, summarize_code


@dataclass
class Finding:
    rule: str
    severity: str  # high / medium / low
    line: int
    message: str


def _py_findings(src: str) -> list[Finding]:
    out: list[Finding] = []
    summary = parse_python(src)
    cc = metrics.cc_python(src)
    for f in summary.funcs:
        if f.name.startswith("_"):
            continue
        if not f.doc:
            out.append(Finding("missing-docstring", "low", f.lineno,
                               f"函数 {f.name} 缺少 docstring"))
        if cc.get(f.name, 0) > 10:
            out.append(Finding("high-complexity", "high", f.lineno,
                               f"函数 {f.name} 圈复杂度 {cc[f.name]}（>10），建议拆分"))
        if f.end_lineno - f.lineno > 80:
            out.append(Finding("long-function", "medium", f.lineno,
                               f"函数 {f.name} 超过 80 行（{f.end_lineno - f.lineno + 1} 行）"))
        if len(f.args) > 6:
            out.append(Finding("many-args", "medium", f.lineno,
                               f"函数 {f.name} 参数过多（{len(f.args)} 个），考虑用数据类聚合"))
    for i, line in enumerate(src.splitlines(), 1):
        if re.search(r"\bTODO\b|\bFIXME\b", line):
            out.append(Finding("todo-marker", "low", i, line.strip()[:80]))
        if re.search(r"^\s*print\(", line) and "test" not in src[:200].lower():
            out.append(Finding("debug-print", "low", i,
                               f"疑似调试输出: {line.strip()[:60]}"))
        if re.search(r"except\s*:", line):
            out.append(Finding("bare-except", "high", i, "裸 except 会吞掉包括 Ctrl+C 在内的一切异常"))
        if len(line) > 120:
            out.append(Finding("long-line", "low", i, f"第 {i} 行长度 {len(line)} 超过 120 字符"))
    depth = metrics.nesting_depth(src, "python")
    if depth > 4:
        out.append(Finding("deep-nesting", "medium", 1, f"嵌套深度 {depth} 层，建议提前 return/抽取函数"))
    return out


def _generic_findings(src: str, language: str) -> list[Finding]:
    out: list[Finding] = []
    summary = summarize_code(src, language)
    for f in summary.funcs:
        if len(f.args) > 6:
            out.append(Finding("many-args", "medium", f.lineno,
                               f"{f.name} 参数过多（{len(f.args)} 个）"))
    for i, line in enumerate(src.splitlines(), 1):
        if re.search(r"(//|/\*|#)\s*(TODO|FIXME)", line):
            out.append(Finding("todo-marker", "low", i, line.strip()[:80]))
        if len(line) > 120:
            out.append(Finding("long-line", "low", i, f"第 {i} 行长度 {len(line)} 超过 120 字符"))
    name, length = metrics.longest_function(src, language)
    if name and length > 80:
        out.append(Finding("long-function", "medium", 1, f"函数 {name} 约 {length} 行，建议拆分"))
    depth = metrics.nesting_depth(src, language)
    if depth > 5:
        out.append(Finding("deep-nesting", "medium", 1, f"大括号嵌套深度 {depth} 层"))
    return out


def lint(src: str, language: str) -> list[dict]:
    findings = _py_findings(src) if language == "python" else _generic_findings(src, language)
    return [asdict(f) for f in findings]


def findings_to_text(findings: list[dict]) -> str:
    if not findings:
        return ""
    sev = {"high": "高", "medium": "中", "low": "低"}
    return "\n".join(f"- [{sev.get(f['severity'], f['severity'])}] "
                     f"L{f['line']} {f['rule']}: {f['message']}" for f in findings)
