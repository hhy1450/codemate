"""受限沙箱执行器：临时目录 + 超时强杀 + 输出截断。

用于单测闭环、错误修复验证与自动评测。安全边界见 docs/ARCHITECTURE.md：
本项目为本地教学工具，采用进程级隔离（超时/裁剪环境变量），
不做容器级隔离，报告中需诚实说明该局限。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass


@dataclass
class RunResult:
    ok: bool
    exit_code: int
    stdout: str
    stderr: str
    note: str = ""

    def tail(self, n: int = 1500) -> str:
        text = (self.stdout + "\n" + self.stderr).strip()
        return text[-n:]


HAS_NODE = shutil.which("node") is not None
HAS_JAVAC = shutil.which("javac") is not None
HAS_GPP = shutil.which("g++") is not None


def _run(cmd: list[str], cwd: str, timeout: float) -> RunResult:
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG",
                            "PYTHONHOME", "PYTHONPATH", "HOME", "USERPROFILE", "PATHEXT"}}
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        p = subprocess.run(cmd, cwd=cwd, timeout=timeout, env=env,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", creationflags=getattr(
                               subprocess, "CREATE_NO_WINDOW", 0))
        return RunResult(p.returncode == 0, p.returncode,
                         p.stdout[-8000:], p.stderr[-8000:])
    except subprocess.TimeoutExpired:
        return RunResult(False, -1, "", f"执行超时（>{timeout}s），已强制终止")
    except FileNotFoundError as e:
        return RunResult(False, -2, "", f"缺少运行工具: {e}")


def run_python(code: str, timeout: float = 15.0) -> RunResult:
    with tempfile.TemporaryDirectory(prefix="codemate_") as td:
        f = os.path.join(td, "solution_test.py")
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("# -*- coding: utf-8 -*-\n" + code)
        return _run([sys.executable, "-X", "utf8", "solution_test.py"], td, timeout)


def run_javascript(code: str, timeout: float = 15.0) -> RunResult:
    if not HAS_NODE:
        return RunResult(False, -2, "", "", "未检测到 node，无法执行 JavaScript")
    with tempfile.TemporaryDirectory(prefix="codemate_") as td:
        with open(os.path.join(td, "solution_test.js"), "w", encoding="utf-8") as fh:
            fh.write(code)
        return _run(["node", "solution_test.js"], td, timeout)


def run_java(code: str, timeout: float = 60.0) -> RunResult:
    if not HAS_JAVAC:
        return RunResult(False, -2, "", "", "未检测到 javac，无法执行 Java")
    import re
    m = re.search(r"class\s+(\w+)", code)
    cls = m.group(1) if m else "Main"
    with tempfile.TemporaryDirectory(prefix="codemate_") as td:
        with open(os.path.join(td, cls + ".java"), "w", encoding="utf-8") as fh:
            fh.write(code)
        r = _run(["javac", "-encoding", "UTF-8", f"{cls}.java"], td, timeout)
        if not r.ok:
            return r
        return _run(["java", cls], td, timeout)


def run_cpp(code: str, timeout: float = 60.0) -> RunResult:
    if not HAS_GPP:
        return RunResult(False, -2, "", "", "未检测到 g++，无法执行 C++")
    with tempfile.TemporaryDirectory(prefix="codemate_") as td:
        with open(os.path.join(td, "main.cpp"), "w", encoding="utf-8") as fh:
            fh.write(code)
        r = _run(["g++", "-std=c++17", "-O0", "main.cpp", "-o", "main.exe"
                  if os.name == "nt" else "main"], td, timeout)
        if not r.ok:
            return r
        return _run([os.path.join(td, "main.exe" if os.name == "nt" else "./main")],
                    td, timeout)


def run_code(language: str, code: str, timeout: float = 15.0) -> RunResult:
    fn = {"python": run_python, "javascript": run_javascript,
          "java": run_java, "cpp": run_cpp}.get(language, run_python)
    return fn(code, timeout)


def toolchain_status() -> dict[str, bool]:
    return {"python": True, "javascript": HAS_NODE, "java": HAS_JAVAC, "cpp": HAS_GPP}
