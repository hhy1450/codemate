"""Prompt 模板注册表：任务 × 语言 二维组织。

每条系统 Prompt 内嵌 [TASK:xxx][LANG:yyy] 标记，供 MockProvider 路由，
也便于在评测与日志中追溯任务类型。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LangSpec:
    key: str
    name: str
    ext: str
    test_hint: str


LANGS: dict[str, LangSpec] = {
    "python": LangSpec("python", "Python", "py",
                       "Python：测试用裸 assert 顺序执行（运行器会把被测代码与测试拼接为一个文件）"),
    "java": LangSpec("java", "Java", "java",
                     "Java：输出包含被测代码与 main 断言的完整可运行 public class"),
    "javascript": LangSpec("javascript", "JavaScript", "js",
                           "JavaScript：测试用 require('assert') 断言，可被 node 直接执行"),
    "cpp": LangSpec("cpp", "C++", "cpp",
                    "C++：输出含 main 的完整可运行程序，断言用 <cassert>"),
}

_LANG_ALIASES = {
    "py": "python", "python3": "python",
    "js": "javascript", "node": "javascript", "nodejs": "javascript",
    "typescript": "javascript", "ts": "javascript",
    "c++": "cpp", "cc": "cpp", "c": "cpp", "cxx": "cpp",
    "java8": "java",
}


def normalize_lang(name: str) -> str:
    k = (name or "python").strip().lower()
    k = _LANG_ALIASES.get(k, k)
    return k if k in LANGS else "python"


TASK_DESCS = {
    "generate": "根据自然语言需求生成完整可执行代码。只输出一个代码块，"
                "命名清晰、附中文注释与 docstring，不输出解释性文字。",
    "complete": "补全开发者正在编写的代码。只输出接下来要输入的 1~8 行代码本身："
                "不要解释、不要 markdown 围栏、不要重复 <PREFIX> 中已有内容。",
    "review": "代码审查。基于给出的静态检查结果，逐条输出问题定位、风险说明与"
              "可执行的重构建议；最后给出一段总体评价。用 Markdown 编号列表。",
    "testgen": "为给定代码生成单元测试。覆盖正常路径、边界值与异常输入；"
               "只输出测试代码，不要解释。{test_hint}。",
    "docgen": "为给定代码生成逐函数中文描述。输出格式：每行 `函数名: 一句话描述`，"
              "不要输出其它内容。",
    "fix": "诊断并修复代码错误。先给出修复说明，再输出一个完整的修复后代码块"
           "（保持原有接口不变）。",
    "explain": "用通俗的中文解释代码的功能与执行流程，指出关键逻辑。",
}

SYSTEM_FMT = ("你是 CodeMate，一个面向开发者的智能代码助手，输出风格专业、简洁。"
              "\n当前任务：{task_desc}\n目标语言：{lang_name}"
              "\n[TASK:{task_key}]\n[LANG:{lang_key}]")

# few-shot 示例（按任务组织，示例统一用 Python，其余语言靠系统 Prompt 切换）
FEWSHOTS: dict[str, dict[str, list[tuple[str, str]]]] = {
    "generate": {
        "python": [
            ("写一个函数，返回列表中最大的偶数，没有则返回 None。",
             "```python\n"
             "def max_even(nums: list[int]) -> int | None:\n"
             '    """返回列表中最大的偶数，不存在时返回 None。"""\n'
             "    evens = [n for n in nums if n % 2 == 0]\n"
             "    return max(evens) if evens else None\n```"),
            ("写一个函数，统计一段英文文本中出现次数最多的单词（忽略大小写与标点）。",
             "```python\n"
             "import re\n"
             "from collections import Counter\n\n"
             "def most_common_word(text: str) -> str | None:\n"
             '    """返回出现次数最多的单词，忽略大小写与标点。"""\n'
             '    words = re.findall(r"[a-zA-Z]+", text.lower())\n'
             "    if not words:\n"
             "        return None\n"
             "    return Counter(words).most_common(1)[0][0]\n```"),
        ],
    },
    "testgen": {
        "python": [
            ("def is_palindrome(s):\n    return s == s[::-1]",
             "assert is_palindrome('aba') is True\n"
             "assert is_palindrome('abc') is False\n"
             "assert is_palindrome('') is True\n"
             "assert is_palindrome('aa') is True\n"),
        ],
    },
}


def build_messages(task: str, language: str, user: str, *,
                   fewshots: bool = False, context: str | None = None) -> list[dict]:
    """组装 ChatML messages：system(+task/lang 标记) + few-shot + 可选检索上下文 + user。"""
    lang = LANGS[normalize_lang(language)]
    task_desc = TASK_DESCS.get(task, TASK_DESCS["explain"]).format(test_hint=lang.test_hint)
    system = SYSTEM_FMT.format(task_desc=task_desc, lang_name=lang.name,
                               task_key=task, lang_key=lang.key)
    messages = [{"role": "system", "content": system}]
    if fewshots:
        for q, a in FEWSHOTS.get(task, {}).get("python", []):
            messages.append({"role": "user", "content": q})
            messages.append({"role": "assistant", "content": a})
    if context:
        messages.append({"role": "user",
                         "content": f"<PROJECT_CONTEXT>\n{context}\n</PROJECT_CONTEXT>\n"
                                    "（以上为项目内相关代码片段，生成时请参考其命名与风格。）"})
        messages.append({"role": "assistant", "content": "已理解项目上下文，请给出任务输入。"})
    messages.append({"role": "user", "content": user})
    return messages


def user_prompt_for(task: str, **kw) -> str:
    """各任务的用户 Prompt 组装（集中管理，便于迭代）。"""
    if task == "generate":
        return ("请根据以下需求编写代码，只输出一个代码块：\n\n"
                f"需求：{kw['description']}")
    if task == "review":
        findings = kw.get("findings_text") or "（静态检查未发现问题）"
        return ("请审查以下代码。\n\n先给出静态检查结果（已由 CodeMate 规则引擎产出）：\n"
                f"{findings}\n\n待审查代码：\n```{kw['lang_ext']}\n{kw['code']}\n```")
    if task == "testgen":
        return ("请为以下代码生成单元测试：\n\n"
                f"```{kw['lang_ext']}\n{kw['code']}\n```")
    if task == "testgen_fix":
        return ("上一轮生成的测试运行失败，请修正测试代码（只输出修正后的完整测试代码，"
                "不要修改被测代码）。\n\n失败输出：\n"
                f"```\n{kw['failure']}\n```\n\n被测代码：\n```{kw['lang_ext']}\n{kw['code']}\n```")
    if task == "docgen":
        return ("请为以下代码的每个公开函数/方法生成一句话中文描述：\n\n"
                f"```{kw['lang_ext']}\n{kw['code']}\n```")
    if task == "fix":
        tests = kw.get("tests")
        extra = f"\n\n可用于验证的测试代码：\n```{kw['lang_ext']}\n{tests}\n```" if tests else ""
        return ("以下代码运行报错，请分析原因并给出修复。\n\n报错信息：\n```\n"
                f"{kw['error']}\n```\n\n代码：\n```{kw['lang_ext']}\n{kw['code']}\n```{extra}")
    if task == "explain":
        return f"请解释以下代码：\n```{kw['lang_ext']}\n{kw['code']}\n```"
    raise ValueError(f"未知任务: {task}")
