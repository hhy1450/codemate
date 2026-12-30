"""评测夹具：模拟目标项目里已有的工具代码（供 few+RAG 策略检索）。"""


def snake_to_camel(name: str) -> str:
    """snake_case 转 camelCase。"""
    parts = name.split("_")
    return parts[0] + "".join(p.title() for p in parts[1:])


def normalize_letters(text: str) -> str:
    """只保留小写字母，其它字符删除（回文/统计类任务的常用预处理）。"""
    return "".join(c.lower() for c in text if c.isalpha())


def truncate(text: str, limit: int = 20, ellipsis: str = "...") -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, limit - len(ellipsis))] + ellipsis
