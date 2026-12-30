"""LLM Provider 抽象层。

CODEMATE_PROVIDER=openai  -> 任意 OpenAI 兼容 API（默认：阿里云百炼千问）
CODEMATE_PROVIDER=mock    -> 离线演示模式，无需 API Key，按 Prompt 中的
                             [TASK:xxx][LANG:yyy] 标记返回确定性回答
"""
from __future__ import annotations

import re
import time
from typing import Iterator, Protocol

Message = dict  # {"role": str, "content": str}


class LLMError(RuntimeError):
    """LLM 调用失败。"""


class BaseProvider(Protocol):
    name: str

    def complete(self, messages: list[Message], *, temperature: float = 0.2,
                 max_tokens: int = 1024, stop: list[str] | None = None) -> str: ...

    def stream(self, messages: list[Message], *, temperature: float = 0.2,
               max_tokens: int = 1024, stop: list[str] | None = None) -> Iterator[str]: ...


class OpenAICompatProvider:
    name = "openai"

    def __init__(self, api_key: str, base_url: str, model: str, timeout: float = 60.0):
        if not api_key:
            raise LLMError(
                "未设置 OPENAI_API_KEY：请在项目根目录 .env 中填入百炼 API Key，"
                "或改用 CODEMATE_PROVIDER=mock 离线体验。")
        from openai import OpenAI  # 延迟导入，mock 模式不依赖
        self.model = model
        self._client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)

    def _create(self, messages, temperature, max_tokens, stop, stream):
        try:
            return self._client.chat.completions.create(
                model=self.model, messages=messages, temperature=temperature,
                max_tokens=max_tokens, stop=stop, stream=stream)
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"LLM 调用失败: {e}") from e

    def complete(self, messages, *, temperature=0.2, max_tokens=1024, stop=None) -> str:
        resp = self._create(messages, temperature, max_tokens, stop, False)
        return resp.choices[0].message.content or ""

    def stream(self, messages, *, temperature=0.2, max_tokens=1024, stop=None):
        resp = self._create(messages, temperature, max_tokens, stop, True)
        try:
            for chunk in resp:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"LLM 流式调用中断: {e}") from e


_TASK_RE = re.compile(r"\[TASK:([a-z_]+)\]")
_LANG_RE = re.compile(r"\[LANG:([A-Za-z+#]+)\]")

_GENERATE_SNIPPETS = {
    "python": ("```python\n"
               "def solve(data):\n"
               '    """（mock 回答）把输入整理为排序后的列表。"""\n'
               "    return sorted(data)\n```"),
    "java": ("```java\n"
             "public class Solution {\n"
             "    public static int[] solve(int[] data) {\n"
             "        java.util.Arrays.sort(data);\n"
             "        return data;\n"
             "    }\n}\n```"),
    "javascript": ("```javascript\n"
                   "function solve(data) {\n"
                   "  return [...data].sort((a, b) => a - b);\n}\n```"),
    "cpp": ("```cpp\n#include <algorithm>\n#include <vector>\n\n"
            "std::vector<int> solve(std::vector<int> data) {\n"
            "    std::sort(data.begin(), data.end());\n"
            "    return data;\n}\n```"),
}


class MockProvider:
    """离线演示：确定性回答，用于无 Key 时跑通全链路 + 单元测试。"""

    name = "mock"

    def complete(self, messages, *, temperature=0.2, max_tokens=1024, stop=None) -> str:
        return "".join(self.stream(messages, temperature=temperature,
                                   max_tokens=max_tokens))

    def stream(self, messages, *, temperature=0.2, max_tokens=1024, stop=None):
        joined = "\n".join(m.get("content", "") for m in messages)
        tm = _TASK_RE.search(joined)
        task = tm.group(1) if tm else "explain"
        lang_m = _LANG_RE.search(joined)
        lang = lang_m.group(1).lower() if lang_m else "python"
        for piece in self._answer(task, lang, joined):
            yield piece
            time.sleep(0)  # 让出事件循环，模拟流式

    # -- 各任务的 canned 回答 ----------------------------------------
    def _answer(self, task: str, lang: str, prompt: str):
        if task == "generate":
            yield _GENERATE_SNIPPETS.get(lang, _GENERATE_SNIPPETS["python"])
        elif task == "complete":
            m = re.findall(r"def\s+(\w+)\s*\(([^)]*)\)", prompt)
            if m:
                name, args = m[-1]
                yield f"    # TODO: 实现 {name}（mock 模式）\n    return None\n"
            else:
                yield "    # mock 补全\n"
        elif task == "testgen":
            names = re.findall(r"def\s+(\w+)\s*\(", prompt)
            lines = ["# CodeMate mock 生成的冒烟测试：断言符号存在\n",
                     "_names = " + repr(names) + "\n",
                     "for _n in _names:\n",
                     "    assert _n in globals(), f'缺少定义: {_n}'\n",
                     "print('ALL MOCK TESTS PASSED')\n"]
            yield "".join(lines)
        elif task == "review":
            yield ("CodeMate（mock）审查意见：\n"
                   "1. [中] 建议为核心函数补充文档字符串与类型标注；\n"
                   "2. [低] 魔法数字可提取为命名常量；\n"
                   "3. [低] 可配置真实 API Key 以获得深度重构建议。")
        elif task == "fix":
            m = re.search(r"```[a-zA-Z+#]*\n(.*?)```", prompt, re.S)
            code = m.group(1) if m else prompt
            yield ("### 修复说明（mock）\n已在可疑处补充防御性检查。\n\n"
                   "```" + lang + "\n" + code + "```")
        elif task == "docgen":
            names = re.findall(r"def\s+(\w+)\s*\(", prompt)
            for n in names:
                yield f"{n}: （mock）该函数执行核心处理逻辑。"
        else:  # explain / 其他
            yield "CodeMate（mock 模式）：配置真实 API Key 后获得完整回答。"


def get_provider(settings=None, *, force_mock: bool = False) -> BaseProvider:
    """按配置构造 Provider；openai 模式缺 Key 时自动降级 mock 并告警。"""
    from ..config import get_settings
    s = settings or get_settings()
    if force_mock or s.provider == "mock":
        return MockProvider()
    if s.provider == "openai":
        if not s.api_key:
            return MockProvider()
        return OpenAICompatProvider(s.api_key, s.base_url, s.model, s.timeout)
    raise LLMError(f"未知 provider: {s.provider}（支持 openai / mock）")


_cache_key: tuple | None = None
_cache: BaseProvider | None = None


def get_cached_provider() -> BaseProvider:
    """进程级缓存：HTTP 请求复用同一个 provider 实例。"""
    global _cache_key, _cache
    from ..config import get_settings
    s = get_settings()
    key = (s.provider, s.model, s.base_url, bool(s.api_key))
    if _cache is None or _cache_key != key:
        _cache = get_provider(s)
        _cache_key = key
    return _cache
